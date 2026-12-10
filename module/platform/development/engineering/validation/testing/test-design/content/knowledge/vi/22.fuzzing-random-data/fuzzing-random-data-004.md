# Biến đổi dữ liệu thô so với sinh dữ liệu theo cấu trúc

## Mục tiêu

Fuzzing kiểm tra độ bền của chương trình bằng cách cung cấp nhiều đầu vào khác nhau và quan sát lỗi, hành vi bất thường hoặc vi phạm thuộc tính. Có hai cách tạo đầu vào thường gặp. **Biến đổi dữ liệu thô (raw mutation)** sửa trực tiếp byte hoặc ký tự của các mẫu có sẵn. **Sinh dữ liệu theo cấu trúc (structured generation)** tạo hoặc thay đổi đầu vào dựa trên grammar, schema, AST hay mô hình dữ liệu mà chương trình hiểu.

Hai cách tiếp cận có điểm mạnh khác nhau. Raw mutation dễ bắt đầu, không cần hiểu đầy đủ định dạng và có thể tạo ra nhiều trường hợp sai cú pháp để kiểm tra parser. Tuy nhiên, nhiều đầu vào có thể bị từ chối rất sớm, trước khi chạm tới logic sâu. Structured generation tạo được đầu vào giữ cấu trúc và thường đi sâu hơn vào xử lý nghiệp vụ, nhưng cần mô hình đúng và có thể bỏ qua những lỗi ở tầng parser nếu chỉ sinh dữ liệu hợp lệ.

Trong phạm vi `VALIDATION_TESTING_TEST_DESIGN`, người thiết kế test cần chọn cách tạo dữ liệu theo mục tiêu, ranh giới hệ thống và rủi ro. Bài học này phân biệt raw mutation, grammar/schema-aware generation và structure-aware mutation; hướng dẫn chọn seed, thiết kế mutator, kết hợp hai cách, xây dựng oracle, đo coverage, tái lập lỗi và áp dụng vào JSON, CSV, API cùng dữ liệu nghiệp vụ.

## 1. Fuzzing và hai cách tạo đầu vào

Fuzzing là kỹ thuật kiểm thử tự động trong đó một harness cung cấp đầu vào cho chương trình nhiều lần, sau đó quan sát kết quả. Mỗi lần chạy có thể phát hiện crash, exception không được xử lý, timeout, tiêu thụ tài nguyên bất thường, lỗi assertion hoặc vi phạm một property.

Một vòng fuzzing cơ bản gồm:

1. Chọn hoặc sinh đầu vào.
2. Đưa đầu vào vào target thông qua harness.
3. Thu kết quả, log, coverage và trạng thái tiến trình.
4. Phát hiện lỗi hoặc hành vi đáng ngờ.
5. Lưu đầu vào gây lỗi và thông tin tái lập.
6. Rút gọn đầu vào để dễ chẩn đoán.
7. Thêm trường hợp đã xác nhận vào corpus hồi quy.

Khác biệt quan trọng giữa hai phương pháp nằm ở cách tạo đầu vào:

- Raw mutation sửa dữ liệu ở mức byte hoặc ký tự mà không nhất thiết hiểu cấu trúc.
- Structured generation tạo dữ liệu từ mô hình cấu trúc, hoặc sửa một node/field trong cấu trúc đã parse.

### 1.1. Ví dụ trực quan

Giả sử target nhận một tài liệu JSON mô tả đơn hàng.

Seed ban đầu:

```json
{
  "orderId": "ORD-001",
  "quantity": 2,
  "unitPrice": 15000,
  "currency": "VND"
}
```

Raw mutation có thể lật một bit, xóa dấu ngoặc, chèn byte ngẫu nhiên, lặp một đoạn hoặc thay một ký tự trong chuỗi. Kết quả có thể không còn là JSON hợp lệ.

Structured generation có thể tạo một object mới theo schema hoặc parse seed thành cây rồi thay `quantity`, `unitPrice`, `currency` hay trường tùy chọn. JSON vẫn có thể parse được, nhưng dữ liệu có thể hợp lệ hoặc cố tình vi phạm quy tắc nghiệp vụ.

Hai đầu vào có mục tiêu khác nhau: một đầu vào sai cú pháp giúp kiểm tra parser; một đầu vào có cấu trúc nhưng `quantity = 0` giúp kiểm tra validation hoặc logic đơn hàng.

## 2. Biến đổi dữ liệu thô (raw mutation)

Raw mutation thao tác trực tiếp trên biểu diễn đầu vào. Mutator không cần hiểu đầy đủ ý nghĩa của byte, field hoặc token. Nó thường nhận một seed và tạo biến thể bằng cách chèn, xóa, thay thế hoặc kết hợp các đoạn dữ liệu.

### 2.1. Các phép biến đổi phổ biến

- **Bit flip:** đảo một hoặc một nhóm bit.
- **Byte overwrite:** thay byte hiện tại bằng byte khác.
- **Byte insertion:** chèn byte hoặc chuỗi byte tại một vị trí.
- **Byte deletion:** xóa một đoạn.
- **Duplication:** lặp lại một byte hoặc một đoạn.
- **Block swap:** đổi vị trí hai đoạn.
- **Truncation:** cắt đầu vào tại nhiều độ dài khác nhau.
- **Splicing:** ghép các phần từ hai seed.
- **Dictionary replacement:** thay đoạn bằng token hoặc từ khóa đã biết.
- **Arithmetic mutation:** tăng/giảm một giá trị byte hoặc word theo các delta thường có ích.

Các mutator này hoạt động ở mức biểu diễn. Chúng không bảo đảm kết quả vẫn tuân theo grammar hoặc schema.

### 2.2. Ví dụ raw mutation trên JSON

Từ seed:

```json
{"quantity":2,"currency":"VND"}
```

Raw mutation có thể tạo:

```text
{"quantity":2,"currency":"VND"
{"quantity":, "currency":"VND"}
{"quantity":999999999999999999999,"currency":"VND"}
<một chuỗi byte bị thay đổi ở giữa token>
```

Một số biến thể không còn cú pháp JSON hợp lệ; một số vẫn parse được nhưng có kiểu hoặc giá trị bất thường. Raw mutation không kiểm soát được tỷ lệ giữa các nhóm này trừ khi có chiến lược bổ sung.

### 2.3. Ưu điểm

- Dễ triển khai và có thể dùng cho định dạng chưa biết rõ.
- Không cần xây dựng grammar hoặc schema đầy đủ.
- Tạo nhiều trường hợp hỏng, bị cắt cụt, encoding lỗi và token bất thường.
- Phù hợp để kiểm tra parser, decoder, thư viện xử lý byte và ranh giới tin cậy.
- Có thể tìm lỗi do giả định sai về độ dài, offset, con trỏ, buffer hoặc giới hạn.
- Dễ dùng lại seed corpus từ các tệp hoặc thông điệp đã có.

### 2.4. Hạn chế

- Nhiều biến thể bị parser từ chối ngay ở bước đầu.
- Khó đi tới logic sâu cần một cấu trúc hợp lệ hoặc nhiều điều kiện nghiệp vụ.
- Khó điều khiển một field cụ thể mà vẫn giữ các field liên quan nhất quán.
- Kết quả thường khó đọc và khó giải thích nếu không có công cụ rút gọn.
- Không bảo đảm tạo được những trạng thái hợp lệ nhưng hiếm.
- Nếu seed nghèo nàn, mutation có thể chỉ tạo nhiều biến thể gần giống một đầu vào.

Raw mutation vẫn có thể tìm lỗi sâu nếu parser chấp nhận dữ liệu linh hoạt, định dạng đơn giản hoặc seed đủ gần những đường đi cần thiết. Hạn chế là xác suất tạo đúng tổ hợp cấu trúc có thể thấp.

## 3. Sinh dữ liệu theo cấu trúc (structured generation)

Structured generation dùng một mô hình về định dạng hoặc miền dữ liệu để tạo đầu vào. Mô hình có thể là grammar, schema, AST, protocol model, data model hoặc các builder có ràng buộc.

### 3.1. Các nguồn mô hình

- **Grammar:** mô tả cú pháp và quy tắc tạo token hoặc cấu trúc.
- **Schema:** mô tả field, kiểu, required/optional, enum, giới hạn và quan hệ.
- **AST:** cây cú pháp sau khi parse, cho phép thay đổi node cụ thể.
- **Protocol model:** mô tả thông điệp, thứ tự trao đổi và trạng thái phiên.
- **Data model:** mô tả entity, quan hệ, bất biến và dữ liệu miền.
- **Builder hoặc factory:** tạo object hợp lệ theo quy tắc đã đóng gói trong mã.

### 3.2. Sinh theo grammar

Grammar mô tả cách tạo đầu vào có cú pháp hợp lệ. Ví dụ đơn giản:

```text
Order      ::= "{" OrderId "," Lines "," Currency "}"
OrderId    ::= String
Lines      ::= "[" Line ("," Line)* "]"
Line       ::= "{" Sku "," Quantity "," UnitPrice "}"
Quantity   ::= Integer
UnitPrice  ::= Number
Currency   ::= "VND" | "USD"
```

Grammar này chỉ minh họa cấu trúc; schema thực tế cần quy định escaping, kiểu và giới hạn chính xác. Grammar có thể tạo nhiều chuỗi khác nhau nhưng vẫn parse được.

### 3.3. Sinh theo schema

Schema thường cung cấp kiểu và giới hạn. Generator có thể tạo:

- Field bắt buộc với giá trị đúng kiểu.
- Field tùy chọn có hoặc không có.
- Giá trị enum.
- Số trong miền hợp lệ.
- Chuỗi đúng format.
- Array trong giới hạn kích thước.
- Object lồng nhau theo schema.

Schema-aware generator có thể tạo dữ liệu hợp lệ theo cú pháp và cấu trúc. Tuy nhiên, schema chưa chắc chứa mọi business rule. Một đơn có thể hợp lệ về JSON schema nhưng không hợp lệ về nghiệp vụ vì tổng tiền không khớp dòng hàng.

### 3.4. Sinh theo AST hoặc cây dữ liệu

Với AST, chương trình parse seed thành cây, thay đổi một node hoặc một nhánh rồi serialize lại. Ví dụ, thay giá trị `quantity` từ 2 thành 0 mà vẫn giữ dấu ngoặc, dấu phẩy và các field khác.

Ưu điểm là mutator hiểu vị trí và kiểu node, nên có thể tạo nhiều biến thể vẫn giữ cú pháp. Nó cũng có thể nhắm vào node cụ thể theo loại hoặc độ sâu.

### 3.5. Ưu điểm

- Tạo được nhiều đầu vào parse thành công.
- Có thể điều khiển field, kiểu, quan hệ và trạng thái cụ thể.
- Đi sâu vào logic nghiệp vụ sau parser.
- Dễ gắn nhãn dữ liệu với scenario hoặc rule.
- Có thể tạo dữ liệu hợp lệ, near-valid hoặc cố tình vi phạm một invariant.
- Dữ liệu thường dễ đọc và dễ thu nhỏ hơn raw byte.

### 3.6. Hạn chế

- Cần hiểu và duy trì grammar, schema hoặc data model.
- Mô hình không đầy đủ có thể bỏ sót cú pháp hoặc trường hợp thực tế.
- Generator có thể tự loại bỏ dữ liệu bất thường trước khi đưa vào SUT.
- Constraint phức tạp có thể khiến generator chậm hoặc chỉ tạo một tập dữ liệu hẹp.
- Nếu generator và SUT dùng chung logic, cùng một lỗi có thể xuất hiện ở cả hai.
- Dữ liệu hợp lệ theo schema chưa chắc hợp lệ theo nghiệp vụ hoặc an toàn.

Structured generation cần được review như một phần của test design. Không coi dữ liệu do generator tạo ra mặc nhiên là đúng.

## 4. Phân biệt sinh theo cấu trúc và biến đổi có nhận biết cấu trúc

Hai kỹ thuật thường được gọi chung là structure-aware fuzzing nhưng có điểm xuất phát khác nhau.

| Kỹ thuật | Cách tạo đầu vào | Ví dụ |
|---|---|---|
| Grammar-based generation | Sinh mới từ grammar | Tạo một tài liệu JSON theo production rules |
| Schema-based generation | Sinh mới theo schema | Tạo object API với kiểu, required field và enum |
| AST-based mutation | Parse seed rồi sửa node | Thay `quantity` trong AST từ 2 thành 0 |
| Model-based generation | Sinh chuỗi sự kiện theo mô hình | Tạo chuỗi tạo đơn, thanh toán, hủy |
| Raw mutation | Sửa byte/ký tự trực tiếp | Xóa dấu ngoặc hoặc thay byte trong JSON |

Sinh mới theo grammar có thể tạo nhiều cấu trúc khác nhau. AST mutation thường giữ phần lớn cấu trúc của seed và thay một phần. Cả hai có thể tạo đầu vào hợp lệ hoặc cố tình tạo đầu vào sai, tùy mục tiêu.

### 4.1. Structure-aware không đồng nghĩa valid-only

Một generator theo schema có thể tạo dữ liệu đúng kiểu nhưng vi phạm business rule. AST mutator có thể đổi `quantity` thành 0, bỏ một field bắt buộc hoặc tạo enum không biết. Điều quan trọng là mục tiêu của từng generator được ghi rõ:

- Syntax-valid.
- Schema-valid.
- Business-valid.
- Near-valid: chỉ vi phạm một hoặc một số quy tắc được chọn.
- Malformed: cố tình vi phạm cú pháp hoặc encoding.

Không gộp các nhóm này thành một tỷ lệ “valid” chung.

## 5. So sánh raw mutation và structured generation

| Tiêu chí | Raw mutation | Structured generation / mutation |
|---|---|---|
| Hiểu định dạng | Không cần hoặc rất ít | Cần grammar, schema, AST hoặc model |
| Khả năng giữ cú pháp | Không bảo đảm | Có thể bảo đảm theo mô hình |
| Dữ liệu malformed | Tạo dễ | Cần cấu hình hoặc mutator chuyên biệt |
| Đi sâu logic nghiệp vụ | Khó hơn nếu parser nghiêm ngặt | Thường hiệu quả hơn |
| Điều khiển field cụ thể | Hạn chế | Tốt hơn |
| Chi phí ban đầu | Thấp | Cao hơn |
| Bảo trì | Ít mô hình, nhưng corpus có thể khó hiểu | Phải cập nhật model khi schema thay đổi |
| Khả năng tái lập | Cần seed và phép mutation | Cần seed, model, strategy và phiên bản generator |
| Trường hợp phù hợp | Parser, decoder, byte format, robustness | API, protocol, business object, AST và logic sâu |

Không có kỹ thuật nào tốt nhất cho mọi target. Chọn theo nơi cần kiểm tra và loại lỗi cần phát hiện.

## 6. Chọn phương pháp theo mục tiêu kiểm thử

### 6.1. Khi ưu tiên raw mutation

Raw mutation phù hợp khi:

- Target nhận byte hoặc định dạng có grammar phức tạp/chưa biết.
- Cần kiểm tra parser xử lý đầu vào bị cắt, hỏng hoặc sai encoding.
- Rủi ro nằm ở buffer, độ dài, offset, decoder hoặc xử lý token lỗi.
- Chưa có schema đáng tin cậy.
- Cần tìm lỗi crash hoặc lỗi an toàn ở ranh giới phân tích đầu vào.

Ví dụ: parser đọc tệp nhị phân, decoder ảnh, bộ giải mã nén, parser header hoặc thư viện đọc gói dữ liệu.

### 6.2. Khi ưu tiên structured generation

Structured generation phù hợp khi:

- Target cần dữ liệu có cấu trúc để đi sâu vào logic.
- Nhiều field có quan hệ hoặc phụ thuộc.
- Có schema hoặc grammar ổn định.
- Cần kiểm tra tổ hợp trạng thái, quyền, cấu hình hoặc điều kiện nghiệp vụ.
- Đầu vào malformed thường bị từ chối quá sớm và không tạo coverage sâu.

Ví dụ: API tạo đơn, quy trình phê duyệt, protocol nhiều bước, AST transformation hoặc dữ liệu cấu hình.

### 6.3. Khi cần kết hợp

Kết hợp hai cách khi target có cả parser và logic sau parser. Raw mutation có thể tìm lỗi ở tầng cú pháp và xử lý byte; structured generation có thể tìm lỗi ở tầng schema và nghiệp vụ.

Ví dụ với API nhận JSON:

1. Raw mutation kiểm tra parser, decoder, giới hạn body và xử lý JSON malformed.
2. Structured generation tạo request đúng schema để kiểm tra validation và business logic.
3. Structure-aware mutation thay đổi một field hoặc quan hệ để kiểm tra nhánh near-valid.
4. Một số test end-to-end kiểm tra kết quả qua các dependency quan trọng.

### 6.4. Ma trận quyết định nhanh

| Câu hỏi | Hướng ưu tiên |
|---|---|
| Cần tìm crash do byte hoặc cú pháp hỏng? | Raw mutation |
| Cần đi sâu qua parser để kiểm tra business rule? | Structured generation |
| Cần kiểm tra một field cụ thể mà vẫn giữ phần còn lại? | AST/schema-aware mutation |
| Chưa biết định dạng hoặc thiếu schema? | Raw mutation và seed corpus |
| Có protocol nhiều trạng thái? | Model-based structured generation |
| Cần kiểm tra cả malformed input và logic sâu? | Hybrid fuzzing |

## 7. Seed corpus và cách chuẩn bị đầu vào ban đầu

Seed là đầu vào ban đầu mà fuzzer dùng để tạo biến thể hoặc làm điểm xuất phát cho generation. Chất lượng seed ảnh hưởng đến những vùng hành vi mà fuzzer khám phá.

### 7.1. Nguồn seed

- Ví dụ trong tài liệu định dạng hoặc API contract.
- Request/response mẫu đã được khử dữ liệu nhạy cảm.
- Fixture kiểm thử hiện có.
- Dữ liệu nhỏ do người kiểm thử tự tạo.
- Tệp từng gây lỗi đã được xác nhận.
- Các trường hợp đại diện cho trạng thái và nhánh nghiệp vụ.
- Seed tối thiểu và seed gần giới hạn.

Không đưa bí mật, token thật hoặc dữ liệu cá nhân không cần thiết vào corpus. Dùng dữ liệu tổng hợp hoặc đã được khử nhận dạng theo chính sách.

### 7.2. Seed cần đa dạng về cấu trúc

Với JSON, corpus nên có object tối thiểu, object đầy đủ, array, field tùy chọn, chuỗi Unicode, số lớn và cấu trúc lồng nhau. Với protocol, seed nên đại diện cho các thông điệp và trạng thái phiên. Với CSV, seed nên có quote, delimiter, newline và header khác nhau.

Một corpus gồm nhiều seed gần như giống nhau có thể tạo ít khám phá hơn corpus nhỏ nhưng bao phủ nhiều cấu trúc.

### 7.3. Seed tối thiểu và seed thực tế

Seed tối thiểu dễ mutation và dễ chẩn đoán. Seed thực tế chứa nhiều field và quan hệ, giúp đi qua các nhánh tích hợp. Duy trì cả hai loại.

### 7.4. Quản lý corpus

Mỗi seed nên có:

- ID hoặc tên ổn định.
- Định dạng và phiên bản schema.
- Nguồn và mục tiêu kiểm thử.
- Nhãn lớp dữ liệu hoặc scenario.
- Ghi chú về trạng thái hợp lệ.
- Lịch sử lỗi nếu seed là regression case.

Loại bỏ seed trùng lặp có thể giảm chi phí chạy, nhưng không xóa seed chỉ vì byte giống nhau nếu metadata hoặc mục tiêu kiểm thử khác nhau.

## 8. Raw mutator: thiết kế và kiểm soát

Raw mutator nên tạo nhiều kiểu sai lệch thay vì chỉ thay byte ngẫu nhiên. Một số nhóm biến đổi có thể được lựa chọn theo định dạng và rủi ro.

### 8.1. Thay đổi độ dài

- Cắt ở đầu, giữa hoặc cuối.
- Chèn dữ liệu trước/sau token hoặc header.
- Lặp đoạn để tạo input lớn hơn.
- Tạo độ dài bằng 0 hoặc sát giới hạn.
- Làm độ dài khai báo không khớp kích thước payload.

Nhóm này hữu ích cho parser và bộ xử lý buffer.

### 8.2. Thay đổi giá trị byte

- 0x00 và các byte điều khiển.
- Byte ở sát giới hạn kiểu hoặc giá trị đặc biệt của định dạng.
- Byte có bit cao để kiểm tra signed/unsigned và encoding.
- Thay byte ở vị trí offset hoặc length.

Chọn các giá trị dựa trên cách target diễn giải dữ liệu. Không cần thử mọi byte ở mọi vị trí nếu chi phí quá lớn.

### 8.3. Thay token và dictionary

Với định dạng văn bản, dictionary có thể chứa tên field, từ khóa, dấu phân cách, ký hiệu escape, enum và token thường gặp. Mutator thay hoặc chèn token này vào vị trí khác nhau.

Dictionary có thể giúp raw mutation tạo được một số cấu trúc có ý nghĩa hơn, nhưng không bảo đảm giữ grammar. Nó là cách tăng xác suất tạo token hợp lệ mà không cần xây generator hoàn chỉnh.

### 8.4. Ghép seed (splicing)

Ghép một phần của seed A với seed B có thể tạo cấu trúc mới. Ví dụ, ghép header của một request với body của request khác. Kết quả có thể sai cú pháp hoặc tạo tổ hợp hiếm.

Splicing hiệu quả hơn khi corpus có các seed đa dạng. Với định dạng có checksum hoặc length field, việc ghép thô có thể làm input bị từ chối ngay; có thể kết hợp bước sửa length/checksum có nhận biết cấu trúc.

### 8.5. Kiểm soát mutation intensity

Nếu mỗi vòng thay đổi quá nhiều byte, input dễ trở nên vô nghĩa. Nếu chỉ thay một bit, fuzzer có thể khám phá chậm. Có thể điều chỉnh số phép mutation, độ dài block và xác suất theo feedback coverage.

Ghi lại seed cha và chuỗi phép biến đổi nếu cần tái lập chính xác.

## 9. Structured generator và structure-aware mutator

### 9.1. Grammar-aware generation

Generator chọn production rule để tạo một chuỗi hợp lệ. Có thể điều khiển:

- Độ sâu lồng nhau.
- Số lượng phần tử.
- Loại token.
- Độ dài chuỗi.
- Tỷ lệ chọn từng nhánh grammar.
- Vị trí xuất hiện của optional rule.

Grammar nên có nhánh cho cấu trúc tối thiểu, cấu trúc phổ biến và cấu trúc gần giới hạn. Nếu chỉ chọn nhánh đơn giản, fuzzer có thể không đi vào các cấu trúc sâu.

### 9.2. Schema-aware generation

Schema-aware generator tạo object theo kiểu và constraint. Ví dụ, schema có `quantity` là integer từ 1 đến 100, `currency` là enum và `items` là array có giới hạn.

Để kiểm tra validation, có thể tạo các profile:

- Schema-valid và business-valid.
- Schema-valid nhưng business-invalid.
- Sai một field bắt buộc.
- Sai một kiểu hoặc enum.
- Vượt một giới hạn.
- Có field không biết.

Việc tách profile giúp phân biệt lỗi parse, lỗi schema và lỗi nghiệp vụ.

### 9.3. AST mutation

AST mutator parse input thành cây, sau đó chọn node để thay đổi. Ví dụ:

- Đổi literal số.
- Thay enum bằng giá trị khác.
- Thêm hoặc bỏ node tùy chọn.
- Đổi thứ tự node nếu ngữ nghĩa cho phép.
- Tăng độ sâu hoặc số lượng phần tử.
- Thay kiểu node bằng kiểu khác để tạo dữ liệu sai có chủ đích.

Sau mutation, serializer tạo lại input. Cần kiểm tra serializer không âm thầm chuẩn hóa mất thông tin mà test đang muốn giữ.

### 9.4. Sinh theo mô hình nghiệp vụ

Với dữ liệu có nhiều quan hệ, generator cần giữ invariant. Ví dụ, tổng đơn hàng phải bằng tổng các dòng; trạng thái thanh toán phải phù hợp với trạng thái đơn; mã giảm giá phải gắn với điều kiện áp dụng.

Để kiểm tra một invariant, có thể sinh object hợp lệ rồi thay đổi đúng một quan hệ để tạo near-valid data. Cách này kiểm tra khả năng phát hiện vi phạm mà không làm toàn bộ object trở nên vô nghĩa.

### 9.5. Rủi ro mô hình hóa quá chặt

Nếu grammar hoặc schema loại mọi giá trị bất thường, fuzzer có thể không kiểm tra được khả năng từ chối dữ liệu lỗi. Nếu generator luôn tạo `quantity` dương, nó sẽ không tìm được lỗi cho phép quantity bằng 0.

Hãy giữ valid generator và invalid generator riêng. Bổ sung raw mutation hoặc mutator có chủ đích để kiểm tra parser và validation.

## 10. Kết hợp raw mutation và structured generation

Hybrid fuzzing kết hợp nhiều nguồn đầu vào và nhiều tầng biến đổi. Mục tiêu là vừa kiểm tra độ bền của parser vừa khám phá logic sâu.

### 10.1. Pipeline minh họa

```text
Seed corpus
   |
   +--> Raw mutation -----------------> malformed / unusual bytes
   |
   +--> Parse seed -> AST mutation ---> syntax-preserving variants
   |
   +--> Schema/grammar generation ----> structured inputs
   |
   +--> Business model generation ---> valid / near-valid scenarios
                    |
                    v
                 Harness
                    |
                    v
             Target + instrumentation
                    |
                    v
          Coverage / oracle / crash triage
                    |
                    v
             Minimized corpus
```

Sơ đồ chỉ ra các nguồn đầu vào có thể chạy qua cùng một harness. Trong thực tế, mỗi nguồn có thể có profile và oracle riêng.

### 10.2. Phân tầng mục tiêu

Một chiến lược thực tế có thể gồm:

1. Raw mutation cho parser và decoder.
2. Grammar/schema generation cho đường đi parse thành công.
3. AST mutation cho biến thể có cấu trúc.
4. Business-aware generation cho quy tắc và trạng thái.
5. Near-valid generation cho validation và invariant.
6. Regression corpus cho lỗi đã xác nhận.

Không bắt buộc chạy mọi tầng với cùng số lượng hoặc cùng tần suất. Ưu tiên theo chi phí và rủi ro.

### 10.3. Điều chỉnh theo feedback

Coverage-guided fuzzer có thể giữ đầu vào mới nếu nó mở rộng đường thực thi. Với structured generation, có thể ưu tiên grammar branch hoặc field combination dẫn đến code mới. Với raw mutation, có thể thay đổi seed hoặc vị trí mutation theo feedback.

Feedback coverage giúp tìm đường code mới, nhưng không chứng minh requirement coverage hoặc chất lượng assertion. Cần đo và báo cáo riêng.

### 10.4. Tránh để một nguồn lấn át nguồn khác

Nếu raw mutation tạo hàng triệu đầu vào malformed bị từ chối ngay, structured generator có thể không được chạy đủ. Nếu structured generator chỉ tạo dữ liệu hợp lệ, lỗi parser có thể bị bỏ sót. Đặt ngân sách hoặc profile riêng và theo dõi tỷ lệ input đến được từng tầng.

## 11. Ví dụ 1: Fuzzing parser JSON

Giả sử target nhận JSON qua một API. Có ba vùng hành vi:

1. Đọc byte và decode encoding.
2. Parse cú pháp JSON.
3. Validate schema và xử lý nghiệp vụ.

### 11.1. Raw mutation cho parser

Seed có thể là JSON nhỏ và JSON lồng nhau. Raw mutator tạo:

- Input bị cắt trước dấu ngoặc đóng.
- Quote không được đóng.
- Escape không hợp lệ.
- Byte encoding sai.
- Số rất dài hoặc exponent bất thường.
- Nhiều dấu phẩy hoặc dấu ngoặc liên tiếp.
- Whitespace hoặc ký tự điều khiển ở vị trí đặc biệt.

Expected behavior ở tầng parser thường là từ chối có kiểm soát, không crash, không treo và không tiêu thụ tài nguyên vượt giới hạn đã đặt.

### 11.2. Structured generation cho schema

Sinh JSON parse được với:

- Các trường bắt buộc.
- Field tùy chọn có/không có.
- Enum hợp lệ và enum không biết.
- Integer ở biên.
- String có Unicode.
- Array rỗng, một phần tử và kích thước tối đa.
- Object lồng nhau.

Sau đó kiểm tra schema validation, business rule, response và side effect.

### 11.3. AST mutation cho near-valid cases

Parse một request hợp lệ thành AST rồi thay một field:

- `quantity: 2` thành `quantity: 0`.
- `currency: "VND"` thành `currency: "XYZ"`.
- Xóa `orderId`.
- Thay `unitPrice` từ number thành string.
- Giữ cú pháp nhưng làm tổng tiền không khớp dòng hàng.

Mỗi biến thể cần nhãn lỗi mục tiêu. Ví dụ, khi kiểm tra `quantity = 0`, các field còn lại nên hợp lệ để assertion tập trung vào quy tắc số lượng.

### 11.4. Oracle

- Parser malformed: lỗi parse có kiểm soát; không crash hoặc treo.
- Schema-invalid: trả lỗi schema theo hợp đồng; không gọi xử lý nghiệp vụ.
- Business-invalid: từ chối theo rule; không tạo đơn hoặc giao dịch.
- Business-valid: tạo kết quả đúng và giữ invariant.

## 12. Ví dụ 2: CSV parser và import dữ liệu

CSV có nhiều trường hợp đặc biệt ở delimiter, quote, newline, encoding và schema cột.

### 12.1. Raw mutation

Raw mutation có thể:

- Cắt giữa một quoted field.
- Thay dấu phẩy bằng byte khác.
- Xóa dấu quote đóng.
- Chèn newline vào giữa record.
- Thay encoding hoặc byte đầu.
- Lặp header hoặc xóa một phần dòng.

Mục tiêu là kiểm tra parser xử lý malformed file có kiểm soát và không làm lệch trạng thái import.

### 12.2. Structured generation

CSV generator có thể tạo record theo schema cột, sau đó serialize với quy tắc quote/escape. Dữ liệu gồm:

- SKU có số 0 đầu.
- Tên có dấu phẩy hoặc quote.
- Cell có newline.
- Chuỗi rỗng và null theo quy ước.
- Decimal theo locale được hỗ trợ.
- Ngày theo format đã công bố.
- Số lượng dòng gần giới hạn.

### 12.3. Kết hợp hai cách

Đầu tiên sinh một CSV hợp lệ theo schema. Sau đó:

- AST/record-aware mutation thay một cell nhưng giữ quote và delimiter.
- Raw mutation làm hỏng byte hoặc cắt file.
- Near-valid mutation tạo một dòng có số cột đúng nhưng SKU không tồn tại hoặc quantity sai.

### 12.4. Property và bằng chứng

Với file hợp lệ, số record và giá trị từng cột sau import phải theo schema. Với file malformed, import phải báo lỗi và xử lý phần đã đọc theo chính sách transaction. Kiểm tra số dòng được ghi, số dòng bị từ chối, file lỗi và trạng thái dữ liệu sau thất bại.

## 13. Ví dụ 3: Fuzzing API và protocol

API thường có nhiều lớp: transport, authentication, parsing, schema validation, authorization và business logic. Chỉ fuzz body có thể bỏ qua rủi ro ở header, token, trạng thái phiên hoặc thứ tự thông điệp.

### 13.1. Raw mutation ở tầng request

Có thể biến đổi:

- Độ dài body.
- Header trùng hoặc thiếu.
- Content-Type không khớp body.
- Encoding hoặc compression flag.
- Token bị cắt hoặc format sai.
- Query parameter trùng.
- Byte trong frame hoặc message length.

Chỉ chạy trong môi trường test được kiểm soát với dữ liệu giả lập. Oracle cần xác định response được phép và bảo đảm không tạo tác động ngoài ý muốn.

### 13.2. Structured generation theo schema API

Sinh request theo OpenAPI hoặc schema nội bộ, sau đó chọn:

- Giá trị phổ biến.
- Biên của number và string.
- Enum hợp lệ/không hợp lệ.
- Optional field.
- Mảng và object lồng nhau.
- Tổ hợp quyền và trạng thái.
- Các quan hệ giữa field.

### 13.3. Sinh chuỗi protocol

Với protocol nhiều bước, generator nên tạo sequence theo state model. Ví dụ, phiên được mở, xác thực, gửi request, nhận response rồi đóng. Các biến thể có thể gửi message sai thứ tự, lặp message, timeout hoặc đóng kết nối ở giữa.

Raw mutation kiểm tra message bị hỏng; model-based generation kiểm tra thứ tự hợp lệ và không hợp lệ.

### 13.4. Assertion cho API

Không chỉ assert status code. Kiểm tra response schema, mã nghiệp vụ, trạng thái tài nguyên, dữ liệu lưu, sự kiện phát ra và việc không có side effect khi request bị từ chối.

## 14. Harness và ranh giới thực thi

Harness là lớp đưa input vào target và quan sát kết quả. Harness yếu có thể làm sai lệch kết quả fuzzing.

### 14.1. Harness cần tối thiểu

- Nhận input theo đúng định dạng target.
- Thiết lập trạng thái ban đầu xác định.
- Gọi target với timeout hoặc giới hạn tài nguyên phù hợp.
- Thu kết quả, exception, crash, log và trạng thái.
- Phân biệt lỗi do target với lỗi do harness.
- Dọn dẹp hoặc reset sau mỗi lần chạy.
- Lưu input và thông tin tái lập khi phát hiện vấn đề.

### 14.2. Giữ harness đơn giản và đáng tin

Không đưa quá nhiều logic nghiệp vụ vào harness. Nếu harness tự tính expected hoặc sửa dữ liệu theo cùng logic với SUT, có thể che lỗi. Phần tạo dữ liệu, oracle và adapter nên có ranh giới rõ.

### 14.3. Isolate mỗi lần chạy

Fuzzing có thể chạy hàng nghìn hoặc hàng triệu lần. Dữ liệu của một lần chạy không nên làm thay đổi kết quả lần sau. Dùng fixture riêng, reset state, thư mục tạm hoặc database test có kiểm soát.

### 14.4. Giới hạn tài nguyên

Đặt giới hạn cho:

- Kích thước input.
- Thời gian thực thi.
- Bộ nhớ.
- Số bước hoặc độ sâu lồng nhau.
- Số kết nối hoặc request đồng thời.
- Kích thước output và log.

Giới hạn phải phù hợp với hợp đồng và mục tiêu. Timeout quá thấp có thể tạo false positive; giới hạn quá cao có thể khiến một input làm gián đoạn toàn bộ chiến dịch.

## 15. Oracle và tín hiệu phát hiện lỗi

Fuzzing không có giá trị nếu chỉ tạo dữ liệu mà không xác định được điều gì là sai.

### 15.1. Crash và exception

Crash, memory error hoặc exception không được xử lý là tín hiệu rõ. Tuy nhiên, không phải mọi exception đều là bug: một input malformed có thể được từ chối bằng exception được thiết kế và chuyển thành response phù hợp. Cần xác định ranh giới xử lý lỗi theo hợp đồng.

### 15.2. Timeout và tiêu thụ tài nguyên

Input có thể khiến parser chạy quá lâu, tạo đệ quy sâu hoặc dùng bộ nhớ quá mức. Harness cần giới hạn và ghi lại input, thời gian, memory signal cùng môi trường để phân tích.

### 15.3. Assertion và invariant

Property có thể kiểm tra:

- Parser không crash với mọi input trong giới hạn.
- Kết quả parse thành công tuân theo schema.
- Tổng tiền bằng tổng các thành phần.
- Tài nguyên không vượt giới hạn.
- Từ chối request không thay đổi trạng thái.
- Một khóa idempotency không tạo tác động lặp.
- Round-trip giữ dữ liệu theo quy tắc.

### 15.4. Differential oracle

Nếu có hai implementation hoặc hai phiên bản được kỳ vọng tương đương, có thể đưa cùng input vào cả hai và so sánh kết quả đã chuẩn hóa. Khác biệt cần được điều tra; không mặc định implementation tham chiếu luôn đúng.

### 15.5. Metamorphic oracle

Khi không biết output chính xác, kiểm tra quan hệ giữa các input hoặc lần chạy. Ví dụ, parse rồi serialize rồi parse lại phải giữ cấu trúc ngữ nghĩa; thay đổi thứ tự key JSON không nên làm đổi kết quả nếu thứ tự không có ý nghĩa.

### 15.6. Coverage feedback

Coverage-guided fuzzing giữ những input mở rộng đường thực thi. Coverage có thể ở mức edge, block hoặc một dạng instrument khác tùy công cụ. Nó giúp khám phá code nhưng không thay thế requirement coverage, assertion review hoặc risk assessment.

## 16. Giảm trùng lặp và tối ưu corpus

Một chiến dịch fuzzing có thể tạo rất nhiều input. Cần quản lý corpus để giữ đầu vào có ích và giảm chi phí.

### 16.1. Corpus minimization

Loại bỏ seed dư thừa nếu chúng không đóng góp cấu trúc hoặc coverage mới. Giữ các seed đại diện cho:

- Nhánh code mới.
- Cấu trúc grammar khác.
- Lớp dữ liệu quan trọng.
- Trường hợp biên.
- Regression bug đã xác nhận.

Không xóa regression seed chỉ vì một seed khác có coverage giống nhau; chúng có thể đại diện cho lỗi hoặc rủi ro khác.

### 16.2. Input minimization

Khi một input gây lỗi, reducer cố giảm kích thước mà vẫn giữ lỗi. Raw input có thể được rút ngắn theo byte hoặc block. Structured input có thể giảm node, field, phần tử và giá trị.

Reducer phải giữ điều kiện gây lỗi. Nếu lỗi chỉ xảy ra với ba field tương tác, xóa một field có thể làm mất bug.

### 16.3. Deduplication lỗi

Nhiều input có thể tạo cùng một crash hoặc cùng stack trace. Nhóm lỗi theo tín hiệu phù hợp như stack, sanitizer report, exception type hoặc code path. Không chỉ dựa vào thông báo giống nhau nếu root cause có thể khác.

### 16.4. Lưu metadata corpus

Ghi seed cha, mutator, seed/random state, model version, target build và oracle result. Metadata giúp tái lập và đánh giá liệu thay đổi generator có làm mất một vùng coverage quan trọng không.

## 17. Tái lập, phân loại và xử lý lỗi

Fuzzing có yếu tố ngẫu nhiên, nhưng một lỗi được báo cáo phải có thể tái hiện.

### 17.1. Thông tin cần lưu

- Input gây lỗi nguyên bản.
- Input đã minimize nếu có.
- Seed hoặc random state.
- Phiên bản fuzzer và mutator.
- Phiên bản grammar/schema/model.
- Commit hoặc build của SUT.
- Cấu hình harness và giới hạn tài nguyên.
- Môi trường, dependency và trạng thái ban đầu.
- Log, stack trace, sanitizer output hoặc assertion failure.

### 17.2. Phân loại tín hiệu

- **Confirmed defect:** có thể tái lập và vi phạm yêu cầu hoặc thuộc tính.
- **Harness issue:** lỗi nằm trong setup, reset hoặc oracle của harness.
- **Expected rejection:** input không hợp lệ được từ chối theo hợp đồng.
- **Flaky:** không tái lập ổn định; cần giữ dữ liệu và điều tra timing/state.
- **Resource limit hit:** vượt giới hạn được cấu hình; cần phân biệt bug với ngưỡng test quá thấp.
- **Needs clarification:** chưa rõ hành vi được yêu cầu.

### 17.3. Chuyển lỗi thành regression test

Sau khi xác nhận bug:

1. Giữ input tối thiểu tái hiện.
2. Viết test xác định hoặc regression fuzz seed.
3. Gắn requirement, risk hoặc defect ID.
4. Xác định oracle cụ thể.
5. Đảm bảo test chạy ổn định trong pipeline phù hợp.
6. Giữ input trong corpus nếu nó còn đóng góp coverage.

Fuzzing liên tục không thay thế regression test có tên và mục tiêu rõ ràng cho lỗi đã biết.

## 18. Ví dụ lựa chọn chiến lược theo từng target

| Target | Raw mutation hữu ích cho | Structured generation hữu ích cho | Kết hợp đề xuất |
|---|---|---|---|
| JSON parser | Byte hỏng, truncation, escape lỗi | Object lồng nhau, enum, field và giá trị biên | Raw + AST/schema |
| CSV importer | Quote, delimiter, encoding và newline hỏng | Record đúng cột, kiểu dữ liệu và quan hệ | Raw + record-aware generator |
| Binary decoder | Length, offset, byte và header sai | Cấu trúc frame và field hợp lệ | Raw + grammar/structure-aware mutator |
| REST API | Header/body sai, token format lỗi | Request schema, quyền và business rule | Raw ở transport + structured body |
| Protocol nhiều bước | Frame hỏng, message bị cắt | Sequence trạng thái và event | Raw message + model-based sequence |
| Bộ chuyển đổi dữ liệu | Encoding, truncation và byte bất thường | Dữ liệu có kiểu, round-trip và projection | Structured generator + raw mutation |
| Bộ xử lý cấu hình | File malformed | Tổ hợp cờ và dependency giữa field | Grammar/schema + near-valid mutation |

## 19. Quy trình thiết kế chiến dịch fuzzing

1. **Xác định target:** parser, API, protocol, converter hoặc business component.
2. **Xác định rủi ro:** crash, mất dữ liệu, sai trạng thái, resource exhaustion hay vi phạm nghiệp vụ.
3. **Hiểu đầu vào:** định dạng, grammar, schema, giới hạn và các dependency.
4. **Chọn cách tạo:** raw mutation, structured generation, structure-aware mutation hoặc hybrid.
5. **Chuẩn bị seed:** nhỏ, đa dạng, thực tế, biên và regression.
6. **Thiết kế mutator/generator:** có profile malformed, syntax-valid, schema-valid và near-valid.
7. **Xây harness:** setup, reset, timeout, resource limit và thu bằng chứng.
8. **Định nghĩa oracle:** crash, assertion, invariant, differential hoặc metamorphic.
9. **Chọn feedback:** coverage, grammar branch, scenario hoặc risk label.
10. **Chạy chiến dịch:** ngân sách theo tầng và theo dõi tỷ lệ input đến target logic.
11. **Triage:** tái lập, minimize, phân loại và xác nhận root cause.
12. **Hồi quy:** lưu test xác định và corpus seed có giá trị.
13. **Bảo trì:** cập nhật schema, grammar, model và seed theo thay đổi sản phẩm.

## 20. Checklist trước khi chốt fuzzing strategy

- [ ] Target và ranh giới kiểm thử được xác định.
- [ ] Đã hiểu định dạng đầu vào ở mức cần thiết.
- [ ] Raw mutation được dùng khi cần kiểm tra byte, parser hoặc malformed input.
- [ ] Structured generation được dùng khi cần đi sâu vào schema, AST hoặc business logic.
- [ ] Đã phân biệt grammar-based generation, schema-based generation, AST mutation và raw mutation.
- [ ] Valid, schema-invalid, business-invalid, near-valid và malformed inputs được phân loại riêng.
- [ ] Seed corpus đa dạng, nhỏ gọn và không chứa dữ liệu nhạy cảm không cần thiết.
- [ ] Mutator có thay đổi độ dài, token, block hoặc field theo rủi ro.
- [ ] Generator giữ các quan hệ cần thiết hoặc cố tình vi phạm một invariant có nhãn.
- [ ] Có hybrid strategy nếu target có nhiều tầng xử lý.
- [ ] Harness có reset, timeout, resource limit và phân biệt lỗi harness với lỗi target.
- [ ] Oracle kiểm tra crash, assertion, invariant hoặc quan hệ có ý nghĩa.
- [ ] Coverage feedback không bị coi là requirement coverage.
- [ ] Corpus và input lỗi có metadata để tái lập.
- [ ] Input gây lỗi được minimize mà vẫn giữ điều kiện gây lỗi.
- [ ] Lỗi đã xác nhận được chuyển thành regression test.
- [ ] Báo cáo phân biệt confirmed defect, expected rejection, flaky, harness issue và needs clarification.
- [ ] Grammar/schema/model được phiên bản hóa và review khi yêu cầu thay đổi.

Raw mutation và structured generation giải quyết những phần khác nhau của không gian đầu vào. Raw mutation mở rộng khả năng khám phá ở mức byte và cú pháp, đặc biệt hữu ích với parser và decoder. Structured generation tạo được dữ liệu có cấu trúc để đi sâu vào schema, trạng thái và quy tắc nghiệp vụ. Khi kết hợp đúng mục tiêu, seed đa dạng, harness đáng tin cậy và oracle đủ mạnh, fuzzing có thể kiểm tra cả khả năng chịu dữ liệu hỏng lẫn tính đúng đắn của xử lý dữ liệu hợp lệ và gần hợp lệ.
