# Tìm lỗi parser bằng fuzzing rồi tạo test hồi quy tối thiểu

## Mục tiêu

Parser thường nhận dữ liệu từ nhiều nguồn và phải xử lý cả input đúng, input sai, dữ liệu cũ, ký tự biên và các tổ hợp cú pháp hiếm gặp. Một bộ test chỉ dùng vài ví dụ viết tay có thể kiểm tra luồng phổ biến nhưng bỏ sót lỗi ở chuỗi escape, dấu phân cách lồng nhau, encoding, độ dài lớn hoặc chuyển trạng thái parser.

Fuzzing là kỹ thuật tự động tạo hoặc biến đổi input để khám phá những trường hợp mà người viết test khó nghĩ tới. Khi fuzzing tìm được lỗi, công việc chưa kết thúc ở việc lưu nguyên input ngẫu nhiên. Cần tái lập lỗi, xác định điều kiện kích hoạt, thu nhỏ input đến mức tối thiểu còn giữ lỗi, sửa nguyên nhân và tạo test hồi quy ổn định.

Bài học này thực hành toàn bộ chu trình trên một parser CSV minh họa. Parser hỗ trợ dấu phẩy phân tách field, field đặt trong dấu ngoặc kép, dấu ngoặc kép kép để biểu diễn dấu quote bên trong field và newline theo contract đã chọn. Fuzzer sẽ tạo các record hợp lệ theo grammar, đồng thời biến đổi chúng để tìm input lỗi. Một lỗi giả định được dùng xuyên suốt: parser xử lý sai dấu quote kép bên trong field được quote. Từ input do fuzzing tìm thấy, ta thu nhỏ thành reproducer tối thiểu rồi viết test kiểm tra chính xác kết quả parse.

Trong phạm vi VALIDATION_TESTING_TEST_DESIGN, bài học kết hợp phân lớp tương đương, giá trị biên, mô hình trạng thái, property-based testing, mutation-based fuzzing, oracle, seed corpus, coverage, triage, shrinking, regression và traceability. Các nguyên tắc có thể áp dụng cho JSON, XML, protocol message, log parser, configuration parser, compiler front end và các bộ đọc dữ liệu khác.

## 1. Kết quả cần đạt

Sau bài thực hành, người học có thể:

- Mô tả contract và grammar của parser trước khi fuzz.
- Chọn input domain và phân biệt input hợp lệ, không hợp lệ, biên và đặc biệt.
- Xây dựng seed corpus có giá trị.
- Chọn generation-based, mutation-based hoặc grammar-aware fuzzing.
- Thiết kế oracle để phát hiện sai kết quả, crash, hang và vi phạm invariant.
- Giữ được tính tái lập bằng seed, input bytes và cấu hình chạy.
- Phân loại failure và phân biệt product defect với harness/environment failure.
- Shrink input nhưng vẫn giữ nguyên failure predicate.
- Xác định nguyên nhân gốc và viết test hồi quy tối thiểu.
- Liên kết test mới với requirement, parser rule, defect và bằng chứng.

## 2. Xác định contract trước khi fuzz

Fuzzer có thể tạo hàng triệu input, nhưng nếu không biết parser phải làm gì thì rất khó phân biệt bug với behavior hợp lệ. Bước đầu tiên là xác định contract.

### 2.1. Mô tả input và output

Với parser CSV minh họa:

- Input là chuỗi hoặc byte sequence theo encoding được quy định.
- Dấu phẩy phân tách các field ngoài vùng quoted.
- Field có thể được bao bởi dấu quote.
- Dấu quote bên trong quoted field được biểu diễn bằng hai dấu quote liên tiếp.
- Newline có thể kết thúc record; newline nằm trong quoted field được xử lý theo grammar đã công bố.
- Parser trả về danh sách field hoặc lỗi có loại và vị trí nếu input không hợp lệ.

Đây là một grammar minh họa, không phải tuyên bố rằng mọi CSV implementation đều có cùng semantics. Hãy dùng RFC, format specification hoặc contract của sản phẩm làm nguồn chuẩn cho parser thực tế.

### 2.2. Viết grammar đủ rõ

Một grammar rút gọn cho record có thể mô tả bằng lời:

1. Record gồm một hoặc nhiều field, phân cách bằng dấu phẩy.
2. Field không quote không chứa dấu phẩy hoặc newline theo quy tắc của format.
3. Field quote bắt đầu và kết thúc bằng dấu quote.
4. Trong field quote, hai dấu quote liên tiếp biểu diễn một dấu quote literal.
5. Sau dấu quote kết thúc, chỉ chấp nhận delimiter, record terminator hoặc phần kết thúc input theo contract.
6. Quote chưa đóng, quote xuất hiện sai vị trí hoặc ký tự theo sau quote không hợp lệ phải tạo parse error.

Nếu parser hỗ trợ BOM, whitespace, comment, empty record hoặc nhiều kiểu newline, ghi chúng thành rule riêng. Không để generator tự giả định semantics.

### 2.3. Định nghĩa behavior khi lỗi

Với input không hợp lệ, contract cần xác định:

- Parser từ chối hay cố phục hồi?
- Có trả error code hoặc error category không?
- Vị trí lỗi tính theo byte, code point hay character index?
- Có trả một phần kết quả không?
- Có tiếp tục parse record tiếp theo không?
- Có giới hạn độ dài hoặc độ sâu không?

Nếu contract không quy định chi tiết error message, test nên kiểm tra error category hoặc invariant thay vì khóa vào nguyên văn thông báo.

### 2.4. Phân biệt parser behavior và wrapper behavior

Một parser có thể được gọi qua file loader, HTTP endpoint hoặc import service. Những lớp wrapper có thể xử lý encoding, giới hạn kích thước và exception khác nhau.

Chọn đúng entry point:

- Unit fuzz target: hàm parse nhận bytes/string và trả kết quả.
- Component fuzz target: adapter đọc stream, xử lý encoding và gọi parser.
- API fuzz target: endpoint nhận payload theo request contract.

Không dùng API wrapper nếu mục tiêu là cô lập lỗi trong parser core. Ngược lại, nếu requirement bao gồm encoding hoặc stream boundary, chỉ fuzz hàm parse chuỗi có thể bỏ sót phần đó.

## 3. Xây dựng input model

Input model giúp fuzzer đi vào sâu các nhánh cú pháp và tạo ra dữ liệu có ý nghĩa.

### 3.1. Phân lớp tương đương

Với từng thành phần input, xác định các lớp:

| Thành phần | Lớp hợp lệ | Lớp không hợp lệ hoặc đặc biệt |
|---|---|---|
| Field thường | Chữ, số, khoảng trắng hợp lệ | Byte không hợp lệ theo encoding |
| Field rỗng | Field rỗng theo grammar | Representation rỗng bị cấm nếu contract quy định |
| Field quoted | Quote mở/đóng đúng | Quote thiếu hoặc sai vị trí |
| Quote literal | Hai quote liên tiếp trong quoted field | Quote đơn lẻ ở vị trí không cho phép |
| Delimiter | Dấu phẩy ngoài quoted field | Delimiter bị đặt sai ngữ cảnh |
| Newline | Record terminator hợp lệ | Newline không được phép trong field |
| Encoding | UTF-8 hợp lệ nếu được hỗ trợ | Sequence UTF-8 lỗi hoặc bị cắt |
| Độ dài | Trong giới hạn | Vượt max length hoặc max record size |

Không gộp mọi malformed input thành một lớp nếu parser phải trả các lỗi khác nhau hoặc có behavior khác nhau.

### 3.2. Phân lớp theo cấu trúc

Các cấu trúc đáng fuzz:

- Một field và nhiều field.
- Field đầu, giữa và cuối.
- Field rỗng ở đầu, giữa và cuối record.
- Quoted field đứng một mình hoặc xen với unquoted field.
- Nhiều quote literal liên tiếp.
- Delimiter liền nhau.
- Record kết thúc bằng LF, CRLF hoặc kiểu được hỗ trợ.
- Quoted field có newline.
- Unicode nhiều byte.
- Record có độ dài sát giới hạn.

### 3.3. Phân lớp theo trạng thái parser

Với parser dựa trên state machine, input cần đưa parser qua:

- Start of field.
- Unquoted field.
- Quoted field.
- Sau một quote bên trong quoted field.
- Sau closing quote.
- Sau delimiter.
- Sau record terminator.
- End of input.
- Error state.

Một corpus chỉ chứa chuỗi ASCII đơn giản có thể không đi qua các state quote và escape quan trọng.

### 3.4. Giá trị biên

Rà các giới hạn:

- Input rỗng.
- Một byte hoặc một ký tự.
- Field rỗng.
- Một delimiter.
- Một quote.
- Cặp quote.
- Quote mở nhưng không đóng.
- Quote đóng ngay trước delimiter.
- Quote đóng ngay trước EOF.
- Độ dài max - 1, max và max + 1.
- Số field max - 1, max và max + 1.
- UTF-8 code point ở sát vị trí cắt buffer.
- CR ở cuối chunk và LF ở đầu chunk tiếp theo nếu parser stream.

Giá trị biên phải theo đơn vị của contract. Với parser nhận byte stream, ranh giới buffer có thể quan trọng hơn ranh giới ký tự.

### 3.5. Input nhiều record

Nếu parser đọc nhiều record, thêm các lớp:

- Một record.
- Nhiều record.
- Record rỗng giữa hai record.
- Record cuối không có newline.
- Record lỗi trước/sau record hợp lệ.
- Record rất dài xen giữa record ngắn.
- Dữ liệu có newline bên trong quoted field.

Kiểm tra parser có giữ state giữa các record đúng cách và không để lỗi record trước làm nhiễm state record sau.

## 4. Thiết kế seed corpus

Seed corpus là tập input ban đầu dùng để khởi động fuzzer. Seed tốt giúp fuzzer nhanh chóng khám phá các nhánh có ý nghĩa.

### 4.1. Seed nhỏ nhưng đa dạng

Ví dụ corpus ban đầu:

~~~text
alpha,beta
"alpha",beta
alpha,"two,parts"
"say ""hello""",world
,empty-middle,
"line one
line two",tail
one
"unterminated
~~~

Các seed gồm cả trường hợp hợp lệ và không hợp lệ. Hãy ghi rõ expected classification của từng seed theo contract.

### 4.2. Seed từ requirement và defect cũ

Nguồn seed có thể là:

- Ví dụ trong specification.
- Sample payload thực tế đã được ẩn dữ liệu nhạy cảm.
- Test case hiện có.
- Regression test của defect cũ.
- Input từ hệ thống upstream.
- Boundary value do tester thiết kế.

Không đưa dữ liệu production chứa secret hoặc thông tin cá nhân vào corpus nếu chưa được phép và chưa xử lý an toàn.

### 4.3. Seed tối giản và seed phức tạp

Seed tối giản giúp khám phá grammar cơ bản. Seed phức tạp có thể đưa parser qua nhiều state và tương tác. Giữ cả hai nhóm.

### 4.4. Loại bỏ seed trùng lặp

Có thể dùng hash hoặc coverage feedback để phát hiện seed trùng nội dung hoặc không đóng góp state/branch mới. Tuy nhiên, hai input có cùng code coverage vẫn có thể bảo vệ hai rule khác nhau; không xóa regression test chỉ dựa trên coverage bitmap.

### 4.5. Lưu metadata

Mỗi seed nên có:

- ID.
- Nguồn.
- Phân lớp hoặc scenario.
- Hợp lệ/không hợp lệ theo contract.
- Encoding.
- Expected behavior.
- Requirement hoặc defect liên quan.

## 5. Chọn chiến lược fuzzing

Mỗi chiến lược có điểm mạnh riêng. Có thể kết hợp chúng theo mục tiêu và độ phức tạp của grammar.

### 5.1. Generation-based fuzzing

Generator tạo input mới từ grammar hoặc model. Với CSV, generator có thể tạo danh sách field rồi serialize theo quy tắc quote.

Ưu điểm:

- Tạo nhiều input hợp lệ.
- Kiểm soát phân bố value và cấu trúc.
- Dễ gắn metadata và expected result.

Hạn chế:

- Generator có thể chỉ tạo input quá sạch.
- Nếu grammar generator sai, fuzzer có thể không bao phủ behavior cần kiểm tra.
- Cần có generator riêng cho malformed input.

### 5.2. Mutation-based fuzzing

Mutation fuzzer lấy seed có sẵn rồi biến đổi:

- Chèn hoặc xóa byte.
- Thay byte.
- Nhân đôi quote.
- Xóa quote đóng.
- Di chuyển delimiter.
- Đổi newline.
- Cắt input tại vị trí ngẫu nhiên.
- Nối hai đoạn input.

Ưu điểm là tận dụng corpus và dễ tích hợp coverage-guided engine. Hạn chế là mutation ngẫu nhiên có thể phá grammar quá sớm khiến parser chỉ trả lỗi ở đầu input.

### 5.3. Grammar-aware mutation

Grammar-aware mutation thay đổi cấu trúc có chủ đích:

- Thêm field.
- Chuyển unquoted field thành quoted field.
- Thêm quote literal.
- Thay delimiter trong hoặc ngoài quote.
- Di chuyển closing quote.
- Chèn newline trong quoted field.
- Tạo chuỗi escape lồng hoặc lặp.

Kỹ thuật này giữ nhiều input đủ hợp lệ để đi sâu vào logic parser.

### 5.4. Coverage-guided fuzzing

Coverage-guided fuzzer dùng thông tin nhánh hoặc edge được thực thi để ưu tiên input mở rộng đường đi mới. Nó hữu ích khi parser có nhiều state hoặc nhánh xử lý.

Code coverage không đồng nghĩa requirement coverage. Fuzzer có thể đạt edge coverage cao nhưng chưa kiểm tra semantics của từng lớp hoặc boundary.

### 5.5. Differential fuzzing

Chạy cùng input qua parser đang kiểm tra và một implementation tham chiếu có semantics tương thích. So sánh kết quả parse hoặc loại lỗi.

Chỉ dùng differential oracle khi:

- Hai parser hỗ trợ cùng grammar/version.
- Cùng quy tắc encoding và newline.
- Cùng semantics với malformed input cần so sánh.

Nếu parser tham chiếu có behavior khác specification, kết quả khác nhau chưa chắc là defect.

### 5.6. Property-based fuzzing

Tạo input theo property và kiểm tra invariant. Ví dụ, với danh sách field hợp lệ, serializer tạo record; parser phải trả lại đúng danh sách field.

~~~text
forAll fields in validFieldLists:
    encoded = serializeCsv(fields)
    actual = parseCsv(encoded)
    assert actual == fields
~~~

Property này tạo oracle mạnh mà không cần viết expected output thủ công cho từng input.

## 6. Thiết kế oracle

Oracle là cơ chế xác định output có đúng hay không. Fuzzing không hữu ích nếu chỉ chạy parser mà không kiểm tra kết quả.

### 6.1. Round-trip property

Với serializer và parser dùng cùng contract:

~~~text
parse(serialize(fields)) == fields
~~~

Property này đặc biệt hữu ích cho quote, delimiter, Unicode và empty field.

Không dùng property này nếu serializer và parser không được quy định là hai phép biến đổi nghịch đảo. Ví dụ serializer có thể canonicalize newline hoặc normalize Unicode; khi đó cần so sánh theo semantics đã định.

### 6.2. Parse/serialize canonicalization

Với input hợp lệ, có thể kiểm tra:

~~~text
parse(serialize(parse(input))) == parse(input)
~~~

Điều này kiểm tra dữ liệu đã parse có thể được serialize và parse lại mà không đổi semantics.

### 6.3. Determinism

Cùng input và cùng configuration phải cho cùng kết quả. Nếu parser phụ thuộc locale, timezone hoặc configuration, đưa các yếu tố đó thành input tường minh của test và cố định chúng khi fuzz.

### 6.4. Error behavior

Với malformed input theo contract:

- Parser trả parse error.
- Không crash process.
- Không treo vô hạn.
- Không vượt giới hạn tài nguyên được định nghĩa.
- Không trả dữ liệu thành công một phần nếu contract cấm.
- Không giữ state làm ảnh hưởng lần parse tiếp theo.

### 6.5. Differential oracle

So sánh parsed fields của parser mục tiêu với parser tham chiếu. Khi kết quả khác:

1. Xác minh cả hai parser dùng cùng dialect.
2. Kiểm tra encoding và newline.
3. Tái lập với input cố định.
4. Đối chiếu specification.
5. Chỉ tạo defect khi có bằng chứng một implementation vi phạm contract.

### 6.6. Metamorphic property

Khi không có expected output dễ viết, biến đổi input theo quan hệ đã biết:

- Thêm một field rỗng ở cuối phải tăng số field đúng một nếu grammar cho phép.
- Thay field thường bằng quoted representation tương đương không đổi giá trị parse.
- Thay một quote literal bằng representation hai quote tương ứng phải giữ nội dung field.
- Thay newline record bằng kiểu newline khác chỉ giữ kết quả nếu cả hai được contract hỗ trợ.

Không áp dụng biến đổi nếu nó làm thay đổi semantics hoặc nằm ngoài grammar.

### 6.7. Oracle độc lập với implementation

Expected result nên đến từ specification, model hoặc implementation tham chiếu đã được xác minh. Không viết oracle bằng cách gọi lại chính hàm parse cần kiểm tra; như vậy test có thể lặp lại cùng bug và vẫn pass.

## 7. Instrumentation và harness

Fuzz harness là chương trình đưa input vào target, thu kết quả và xác định failure. Harness cần nhỏ, ổn định và không làm sai semantics của parser.

### 7.1. Một lần gọi nên độc lập

Nếu parser được kỳ vọng stateless, mỗi input cần được parse trong một context sạch. Nếu parser giữ state giữa các record hoặc stream chunk, harness phải mô phỏng đúng lifecycle được công bố.

Không tái sử dụng buffer hoặc parser instance theo cách tạo side effect ngoài contract.

### 7.2. Giới hạn tài nguyên

Đặt giới hạn phù hợp cho:

- Kích thước input.
- Số record và số field.
- Thời gian chạy mỗi input.
- Memory hoặc allocation.
- Độ sâu lồng nhau nếu grammar có nesting.
- Số lần retry hoặc phục hồi.

Giới hạn phải đủ rộng để kiểm tra behavior sản phẩm, đồng thời ngăn một input duy nhất làm cạn tài nguyên của fuzz worker.

### 7.3. Thu thập kết quả

Harness nên phân loại:

- Parse success.
- Parse error theo category.
- Crash hoặc uncaught exception.
- Timeout/hang.
- Memory/resource limit.
- Oracle mismatch.
- Harness/environment error.

Không gộp mọi failure thành một exit code nếu việc phân loại có thể thực hiện an toàn.

### 7.4. Sanitizer và runtime check

Khi công nghệ hỗ trợ, chạy fuzz target với memory sanitizer, address sanitizer, undefined behavior sanitizer hoặc runtime assertion tương ứng. Những công cụ này có thể phát hiện lỗi bộ nhớ hoặc hành vi không xác định ngay cả khi parser trả output có vẻ hợp lệ.

Sanitizer không thay thế oracle nghiệp vụ. Parser có thể không crash nhưng vẫn parse sai một field.

### 7.5. Logging không làm thay đổi kết quả

Log input có thể rất lớn hoặc chứa dữ liệu nhạy cảm. Lưu raw bytes vào artifact có kiểm soát; log thông thường chỉ nên ghi hash, kích thước, seed và failure category. Nếu cần chia sẻ input, kiểm tra và loại bỏ secret hoặc dữ liệu cá nhân.

## 8. Tổ chức fuzz run có thể tái lập

Fuzzing thường tạo input phụ thuộc random seed, thứ tự mutation và phiên bản engine. Muốn tái lập, cần lưu đủ metadata.

### 8.1. Metadata tối thiểu

Mỗi failure cần ghi:

- Fuzz engine và version.
- Target build hoặc commit.
- Seed hoặc random state nếu engine hỗ trợ.
- Raw input bytes.
- Encoding và cách chuyển input thành chuỗi.
- Harness configuration.
- Timeout và resource limit.
- Sanitizer/configuration.
- Platform/runtime.
- Oracle và phiên bản reference implementation nếu có.

### 8.2. Lưu raw bytes

Không chỉ lưu input đã copy vào text editor. Một file có thể chứa byte không hợp lệ, NUL, BOM hoặc newline khác nhau. Chuyển thành text có thể làm mất byte gây lỗi.

Giữ bản raw bytes làm artifact gốc và có bản escaped/hex để đọc.

### 8.3. Seed và replay command

Lưu command hoặc cấu hình đủ để replay một input đơn lẻ. Replay phải bỏ qua random generation và chạy trực tiếp raw input đã lưu.

### 8.4. Chạy song song

Nếu chạy nhiều worker:

- Mỗi worker ghi artifact vào thư mục riêng hoặc dùng tên file duy nhất.
- Không để corpus bị ghi đè.
- Ghi rõ worker count và scheduling.
- Giữ input gốc trước khi shrink.
- Có thể chạy lại failure trên một worker đơn để xác nhận.

### 8.5. Thời lượng và budget

Fuzz run cần có time budget và mục tiêu rõ:

- Smoke fuzz trong mỗi pull request.
- Nightly fuzz với budget dài hơn.
- Continuous fuzz cho parser rủi ro cao.
- Replay corpus regression trong pipeline.

Không đánh giá chất lượng chỉ bằng thời lượng chạy. Theo dõi unique failure, coverage mới, số input xử lý và thời gian không tìm thêm issue.

## 9. Coverage và mô hình trạng thái

Coverage giúp biết fuzzer đã đi qua phần nào của parser. Nó không tự chứng minh mọi behavior đã đúng.

### 9.1. Các loại coverage

- Edge/branch coverage trong code.
- State coverage trong state machine.
- Transition coverage giữa các trạng thái.
- Grammar production coverage.
- Input class coverage.
- Boundary coverage.
- Requirement/rule coverage.

Một fuzzer có thể đạt branch coverage cao nhưng chưa tạo input có quote literal ở cuối field. Một test thủ công có thể cần thiết dù coverage code không tăng.

### 9.2. State model cho quoted field

Một state machine rút gọn:

~~~text
FIELD_START
  | ordinary char
  v
UNQUOTED_FIELD
  | delimiter
  v
FIELD_START

FIELD_START -- opening quote --> QUOTED_FIELD
QUOTED_FIELD -- ordinary char --> QUOTED_FIELD
QUOTED_FIELD -- quote --> AFTER_QUOTE
AFTER_QUOTE -- quote --> QUOTED_FIELD  (escaped quote)
AFTER_QUOTE -- delimiter --> FIELD_START
AFTER_QUOTE -- record end / EOF --> RECORD_END
AFTER_QUOTE -- invalid char --> ERROR
QUOTED_FIELD -- EOF --> ERROR (unterminated quote)
~~~

Đây là mô hình rút gọn để suy nghĩ về test. Parser thực tế có thể có thêm state cho CRLF, encoding, stream chunk và error recovery.

### 9.3. Transition cần fuzz

Tập trung vào:

- FIELD_START sang QUOTED_FIELD.
- QUOTED_FIELD sang AFTER_QUOTE.
- AFTER_QUOTE quay lại QUOTED_FIELD khi gặp escaped quote.
- AFTER_QUOTE sang FIELD_START khi gặp delimiter.
- AFTER_QUOTE sang RECORD_END.
- QUOTED_FIELD gặp EOF.
- AFTER_QUOTE gặp ký tự không hợp lệ.
- CR và LF xuất hiện ở ranh giới buffer.

### 9.4. Coverage gap dẫn tới seed mới

Nếu transition AFTER_QUOTE quay lại QUOTED_FIELD chưa được đi qua, thêm seed có quote literal. Nếu state ERROR chưa được đi qua, tạo input malformed theo từng loại. Seed bổ sung nên gắn với transition cụ thể.

### 9.5. Đừng tối ưu duy nhất cho code coverage

Coverage-guided engine có thể ưu tiên input tạo branch mới nhưng bỏ qua semantics sai ở một nhánh đã được cover. Kết hợp coverage với property, input class, boundary và requirement map.

## 10. Thực hiện fuzzing theo từng vòng

Một quy trình có kiểm soát giúp biến fuzzing thành hoạt động kiểm thử có thể review.

### 10.1. Vòng 1: xác minh harness

Chạy seed đã biết:

- Input hợp lệ trả đúng output.
- Input không hợp lệ trả đúng error category.
- Empty input xử lý theo contract.
- Timeout và resource limit hoạt động.
- Replay cùng input cho kết quả ổn định.

Nếu seed cơ bản sai, dừng fuzz run và sửa harness hoặc target trước.

### 10.2. Vòng 2: fuzz grammar hợp lệ

Sinh danh sách field ngẫu nhiên gồm:

- Chữ ASCII.
- Unicode.
- Empty string.
- Comma.
- Quote.
- CR/LF nếu được phép.
- Chuỗi dài và chuỗi sát giới hạn.

Serialize theo grammar rồi kiểm tra round-trip property.

### 10.3. Vòng 3: fuzz malformed input

Mutation input hợp lệ để tạo:

- Quote chưa đóng.
- Quote thừa.
- Quote ở giữa unquoted field.
- Ký tự sau closing quote.
- Delimiter bất thường.
- UTF-8 sequence bị cắt.
- Newline không hợp lệ.
- Input bị truncate tại mọi vị trí quan trọng.

Kiểm tra parser từ chối đúng theo contract và không crash/hang.

### 10.4. Vòng 4: fuzz stream boundary

Nếu parser hỗ trợ streaming, chia cùng một record thành nhiều chunk tại vị trí khác nhau:

- Giữa cặp quote escape.
- Giữa CR và LF.
- Giữa hai byte của UTF-8 code point.
- Ngay sau delimiter.
- Ngay trước closing quote.

Kết quả parse phải tương đương với khi đọc toàn bộ input trong một chunk nếu API stream cam kết semantics đó.

### 10.5. Vòng 5: fuzz sequence

Nếu parser instance có thể xử lý nhiều input liên tiếp, fuzz sequence:

1. Parse một record hợp lệ.
2. Parse một record lỗi.
3. Parse lại record hợp lệ.

Kết quả ở bước 3 phải không bị ảnh hưởng bởi lỗi ở bước 2 nếu contract yêu cầu mỗi lần parse độc lập.

### 10.6. Vòng 6: replay corpus

Sau mỗi fix, replay:

- Seed cơ bản.
- Corpus hiện tại.
- Tất cả reproducer đã thu nhỏ.
- Regression test đã thêm.

Giữ corpus regression có version và được chạy tự động.

## 11. Ví dụ fuzz target và property

Pseudocode dưới đây mô tả cách tổ chức test. Tên hàm chỉ mang tính minh họa, cần thay bằng API của parser thực tế.

### 11.1. Generator cho field

~~~text
generateField():
    choose one of:
        asciiText()
        unicodeText()
        emptyString()
        textContainingComma()
        textContainingQuote()
        textContainingNewlineIfSupported()
        longTextNearLimit()

generateValidRecord():
    fields = generateList(generateField(), fieldCountRange)
    return fields, serializeCsv(fields)
~~~

Generator cần tạo đủ tỷ lệ cho các lớp hiếm. Nếu quote literal chỉ xuất hiện với xác suất rất thấp, fuzzer có thể chạy lâu mà không kích hoạt nhánh escape.

### 11.2. Property round-trip

~~~text
property validRecordsRoundTrip:
    fields, input = generateValidRecord()
    result = parseCsv(input)
    assert result.isSuccess
    assert result.fields == fields
~~~

### 11.3. Property malformed input

~~~text
property malformedRecordsFailSafely:
    input = mutateIntoMalformedCsv(validSeed)
    result = parseCsv(input)
    assert result.isParseError
    assert processDidNotCrash()
    assert elapsedTime(input) < configuredTimeout
~~~

Chỉ áp dụng property này cho generator bảo đảm input thật sự malformed theo grammar. Mutation ngẫu nhiên không bảo đảm mọi output đều invalid.

### 11.4. Property determinism

~~~text
property parseIsDeterministic:
    first = parseCsv(input)
    second = parseCsv(input)
    assert first == second
~~~

Nếu parser có configuration hoặc locale, cố định chúng trong test hoặc kiểm tra riêng từng configuration được hỗ trợ.

### 11.5. Fuzz target tối giản

~~~text
fuzzTarget(bytes):
    if bytes.length > MAX_INPUT:
        return

    result = parseCsv(bytes)
    assert noUnexpectedCrash()
    assert noUnboundedRuntime()

    if inputWasGeneratedAsValid(bytes):
        assert result.isSuccess
        assert result.fields == expectedFieldsFor(bytes)
~~~

Trong engine thực tế, oracle thường được viết trực tiếp trong harness. Hàm expectedFieldsFor phải độc lập với parser mục tiêu; không thể chỉ gọi lại parser để lấy expected.

## 12. Triage failure

Một fuzz run có thể tạo rất nhiều failure. Triage xác định failure nào là defect thật, failure nào là duplicate và failure nào đến từ môi trường.

### 12.1. Phân loại failure

| Failure | Dấu hiệu | Hành động |
|---|---|---|
| Crash | Process kết thúc bất thường | Replay, lấy stack trace, kiểm tra sanitizer |
| Wrong result | Parse success nhưng fields sai | So với oracle/specification |
| False acceptance | Input invalid nhưng được chấp nhận | Kiểm tra grammar và error contract |
| False rejection | Input valid bị từ chối | Kiểm tra generator, dialect và parser |
| Hang/timeout | Không kết thúc trong budget | Replay với timeout, profile loop |
| Resource exhaustion | Memory/CPU tăng bất thường | Kiểm tra giới hạn và complexity |
| Harness failure | Oracle/generator/runner lỗi | Sửa harness, không ghi thành product defect |
| Environment failure | Dependency hoặc machine lỗi | Replay ở môi trường sạch |

### 12.2. Replay trước khi phân tích

1. Lấy raw input gốc.
2. Chạy đúng target build.
3. Dùng cùng configuration và timeout.
4. Lặp lại nhiều lần nếu failure không ổn định.
5. Ghi actual result và failure signature.

Không bắt đầu shrink khi chưa xác nhận input tái lập được. Nếu không replay được, điều tra nondeterminism hoặc phụ thuộc môi trường trước.

### 12.3. Nhóm duplicate failure

Nhiều input có thể tạo cùng stack trace hoặc cùng oracle mismatch. Có thể nhóm theo:

- Failure type.
- Stack signature.
- Parser state/branch.
- Error category.
- Root cause đã xác nhận.

Không gộp hai failure chỉ vì cùng dòng code nếu chúng có invariant hoặc nguyên nhân khác nhau.

### 12.4. Xác định severity

Đánh giá:

- Có thể làm process crash không?
- Có thể làm parser trả dữ liệu sai mà không báo lỗi không?
- Có thể làm mất hoặc nhân đôi record không?
- Có thể gây resource exhaustion?
- Có ảnh hưởng tới dữ liệu tài chính, quyền, cấu hình hoặc dữ liệu người dùng không?
- Có thể bị kích hoạt từ input không đáng tin cậy không?

Wrong result âm thầm có thể nghiêm trọng hơn một parse error rõ ràng.

## 13. Shrinking và delta debugging

Shrinking là quá trình đơn giản hóa input mà vẫn giữ failure predicate. Mục tiêu là tạo reproducer nhỏ, dễ hiểu và ổn định.

### 13.1. Failure predicate

Trước khi shrink, định nghĩa chính xác điều gì được coi là vẫn còn lỗi:

- Cùng crash signature.
- Cùng sanitizer violation.
- Cùng wrong output theo oracle.
- Cùng false acceptance.
- Cùng timeout category.

Không chỉ kiểm tra process vẫn exit non-zero nếu nhiều lỗi khác nhau cũng tạo exit code đó.

### 13.2. Delta debugging

Thử loại bỏ từng phần input:

1. Xóa record.
2. Xóa field.
3. Xóa đoạn ký tự.
4. Thay field bằng chuỗi rỗng.
5. Giảm số lượng quote hoặc delimiter.
6. Rút ngắn Unicode hoặc byte sequence.
7. Giảm kích thước đến sát điểm failure.

Sau mỗi lần biến đổi, replay failure predicate. Chỉ giữ biến đổi nếu lỗi vẫn tái lập.

### 13.3. Grammar-aware shrinking

Với input có cấu trúc, shrink theo grammar:

- Giảm số field nhưng giữ field gây lỗi.
- Giảm prefix/suffix không liên quan.
- Thay text thường bằng một ký tự.
- Giữ nguyên cặp quote escape.
- Giảm số record xuống một record.
- Giữ encoding và byte boundary liên quan.

Grammar-aware shrinker thường tạo reproducer dễ hiểu hơn việc cắt byte ngẫu nhiên.

### 13.4. Không shrink mất trigger

Nếu lỗi phụ thuộc vào cặp quote kép, shrinker không được loại một trong hai quote. Nếu lỗi phụ thuộc CRLF bị chia qua chunk, không gộp hai chunk trong lúc shrink. Nếu lỗi phụ thuộc Unicode byte boundary, không normalize input thành text ASCII.

### 13.5. Reproducer tối thiểu không nhất thiết ngắn nhất tuyệt đối

Mục tiêu là nhỏ nhất đủ rõ và ổn định để chứng minh defect. Một input ngắn hơn nhưng cần môi trường phức tạp hoặc phụ thuộc scheduling có thể kém hữu ích hơn reproducer dài thêm một chút nhưng dễ chạy.

## 14. Case study: fuzzer tìm lỗi escaped quote

Ta dùng một lỗi giả định nhưng thực tế thường gặp trong parser state machine. Parser nhận quoted field, nhưng xử lý cặp quote escape như hai lần chuyển trạng thái đóng/mở. Kết quả là dấu quote literal bị mất.

### 14.1. Requirement liên quan

Rule CSV quy định hai dấu quote liên tiếp bên trong quoted field đại diện cho một dấu quote trong giá trị đã parse.

Ví dụ:

~~~text
Input:  "say ""hello"""
Output: say "hello"
~~~

### 14.2. Fuzzer tạo input

Generator tạo danh sách field có chứa quote, sau đó serializer encode quote bằng cách nhân đôi. Một input nhiều field có thể là:

~~~text
order-17,"prefix ""a"" middle",active
~~~

Oracle round-trip phát hiện field thứ hai không khớp với giá trị gốc. Parser trả success nhưng kết quả thiếu dấu quote literal.

### 14.3. Failure ban đầu

Artifact ban đầu có thể chứa nhiều field và text:

~~~text
id,description,category
17,"prefix ""alpha"" and ""beta"" suffix",active
~~~

Expected field thứ hai:

~~~text
prefix "alpha" and "beta" suffix
~~~

Observed field có thể là:

~~~text
prefix alpha and beta suffix
~~~

Đây là wrong result, không phải parser crash. Nếu harness chỉ kiểm tra process exit code, lỗi này có thể bị bỏ qua. Round-trip oracle phát hiện vì giá trị trả về không bằng input field ban đầu.

### 14.4. Shrink theo cấu trúc

Thử bỏ header, record khác và field không liên quan. Sau đó rút ngắn text:

~~~text
"prefix ""alpha"" suffix"
~~~

Tiếp tục thay text bằng một ký tự:

~~~text
"a""b"
~~~

Failure predicate vẫn đúng: parser trả success nhưng field nhận được là ab thay vì a"b.

### 14.5. Reproducer tối thiểu

**Input**

~~~text
"a""b"
~~~

**Expected parsed fields**

~~~text
["a\"b"]
~~~

**Observed result của parser lỗi**

~~~text
["ab"]
~~~

Input này có đủ thành phần cần thiết:

- Quote mở.
- Ký tự thường trước quote literal.
- Hai quote liên tiếp biểu diễn quote literal.
- Ký tự thường sau quote literal.
- Quote đóng.

Nếu bỏ một trong hai quote ở giữa, semantics thay đổi và failure không còn đại diện cùng rule.

### 14.6. Root cause

State machine đúng cần phân biệt quote kết thúc field với cặp quote escape. Sau khi đọc quote trong QUOTED_FIELD, parser chưa thể kết luận field đã đóng. Nó phải xem ký tự tiếp theo:

- Nếu ký tự tiếp theo cũng là quote, thêm một quote literal vào output và quay lại QUOTED_FIELD.
- Nếu là delimiter hoặc record terminator hợp lệ, kết thúc field.
- Nếu là EOF, kết thúc field theo contract.
- Nếu là ký tự không hợp lệ, trả parse error.

Bug giả định xảy ra khi parser coi mỗi quote là thao tác toggle trạng thái ngay lập tức. Hai quote liền nhau vì vậy bị diễn giải thành đóng rồi mở lại, làm mất quote literal.

### 14.7. Sửa lỗi

Sửa logic chuyển trạng thái để AFTER_QUOTE kiểm tra ký tự kế tiếp và chỉ append một quote khi gặp cặp quote escape. Bảo đảm nhánh closing quote vẫn kiểm tra delimiter, record terminator và EOF theo contract.

Sau khi sửa, chạy reproducer tối thiểu trước. Tiếp theo chạy các test quoted field, malformed quote và toàn bộ corpus. Không thay expected result để phù hợp với output sai của parser cũ.

## 15. Viết test hồi quy tối thiểu

Test hồi quy lưu lại defect ở dạng deterministic. Nó phải thất bại trên implementation lỗi và pass sau khi sửa.

### 15.1. Assertion chính

Pseudocode:

~~~text
test "preserves doubled quote inside quoted field":
    input = "\"a\"\"b\""

    result = parseCsv(input)

    assert result.isSuccess
    assert result.fields == ["a\"b"]
~~~

Tên test mô tả behavior. Assertion kiểm tra cả parse success và giá trị field. Nếu chỉ assert parse success, bug mất quote vẫn pass.

### 15.2. Giữ input chính xác

Không để editor hoặc fixture transform thay đổi quote, newline hoặc encoding. Nếu input chứa byte đặc biệt, lưu fixture dưới dạng binary hoặc khai báo byte array để test không phụ thuộc encoding mặc định.

### 15.3. Một test tối thiểu có thể cần precondition

Nếu parser cần dialect, delimiter hoặc encoding cấu hình, khai báo rõ trong test. Không dùng global default có thể thay đổi theo môi trường.

### 15.4. Thêm test lân cận khi cần

Một reproducer tối thiểu bảo vệ đúng defect đã tìm thấy. Có thể thêm test lân cận để bảo vệ semantics liên quan:

| Test | Input concept | Expected |
|---|---|---|
| REG-CSV-01 | Một escaped quote | Giữ một quote literal |
| REG-CSV-02 | Hai escaped quote liên tiếp | Giữ hai quote literal |
| REG-CSV-03 | Escaped quote gần cuối field | Không nhầm với closing quote |
| REG-CSV-04 | Closing quote trước delimiter | Bắt đầu field tiếp theo |
| REG-CSV-05 | Closing quote trước EOF | Kết thúc record theo contract |
| REG-CSV-06 | Quote chưa đóng | Parse error |

Không thêm hàng chục test chỉ khác text thường nếu chúng không bảo vệ rule hoặc boundary mới.

### 15.5. Phân biệt regression test và fuzz seed

Regression test là assertion deterministic được chạy thường xuyên. Fuzz seed là input giúp fuzzer khám phá lại đường đi hoặc failure. Một input có thể được dùng ở cả hai nơi, nhưng hai mục đích khác nhau:

- Regression test chứng minh behavior cụ thể.
- Corpus seed hỗ trợ exploration và giữ coverage.

Không thay test hồi quy bằng việc hy vọng fuzz run ngẫu nhiên sẽ tạo lại input đó.

## 16. Cấu trúc test case và traceability

Một failure từ fuzzer cần được chuyển thành test case có thể review và truy vết.

### 16.1. Trường thông tin cần lưu

- Test ID.
- Requirement hoặc parser rule ID.
- Defect ID.
- Mục tiêu và risk.
- Entry point và parser configuration.
- Input chính xác.
- Preconditions.
- Expected result.
- Assertion.
- Test level.
- Nguồn input: fuzz-generated, minimized hoặc hand-crafted.
- Replay metadata nếu cần.

### 16.2. Ví dụ test case

| Trường | Giá trị minh họa |
|---|---|
| Test ID | REG-CSV-ESC-001 |
| Requirement | CSV-RULE-QUOTE-02 |
| Defect | PARSER-BUG-ESCAPED-QUOTE |
| Mục tiêu | Bảo toàn quote literal trong quoted field |
| Entry point | parseCsv |
| Input | Một field có cặp quote escape |
| Expected | Một field chứa đúng một quote literal |
| Assertion | Parse success và field value bằng expected |
| Level | Unit |
| Priority | Cao nếu parser xử lý dữ liệu người dùng |

ID minh họa phải được thay bằng ID thật của dự án.

### 16.3. Truy vết hai chiều

Từ requirement, tìm test nào bảo vệ quy tắc escaped quote. Từ regression test, xác định defect và requirement đã tạo ra test đó. Khi grammar thay đổi, reviewer biết cần xem lại test nào.

### 16.4. Giữ defect context

Lưu ngắn gọn:

- Fuzzer đã phát hiện thế nào.
- Input gốc nằm ở artifact nào.
- Shrinker đã giảm input ra sao.
- Root cause đã xác nhận.
- Fix đã thay đổi behavior nào.
- Regression test nào khóa behavior.

Không cần lưu toàn bộ hàng triệu input thành test case. Giữ reproducer tối thiểu và metadata cần thiết; corpus fuzz có thể được quản lý riêng.

## 17. Kiểm tra chất lượng shrinker

Shrinker cũng có thể gây sai lệch nếu nó thay đổi input hoặc không bảo toàn failure predicate.

### 17.1. Shrink phải deterministic

Cùng input, predicate và configuration nên tạo ra cùng kết quả hoặc cùng mức tối giản theo thuật toán đã chọn. Ghi rõ shrinker version nếu kết quả được dùng làm artifact.

### 17.2. Shrink phải giữ encoding

Nếu bug xảy ra trên byte sequence lỗi, không decode rồi encode lại bằng replacement character. Nếu bug phụ thuộc BOM hoặc byte order, giữ nguyên byte tương ứng.

### 17.3. Shrink phải giữ context cần thiết

Một parser có thể lỗi chỉ khi record thứ hai xuất hiện sau record đầu. Không loại record đầu nếu nó thiết lập state cần thiết. Với stream parser, giữ chunk boundary khi nó là trigger.

### 17.4. Shrink có thể tạo input khác lớp

Nếu failure ban đầu là false acceptance của malformed input, shrinker phải giữ input malformed theo grammar. Nếu nó biến input thành valid input và vẫn thấy một assertion khác fail, đó có thể là defect khác; hãy phân loại riêng.

### 17.5. Xác minh sau shrink

Sau khi có reproducer:

1. Chạy lại raw input gốc.
2. Chạy lại reproducer tối thiểu.
3. Xác nhận cả hai có cùng failure category/root cause.
4. Lưu hash và bytes của reproducer.
5. Chạy test trên bản fix.

## 18. Kiểm tra regression sau khi sửa

Fix chỉ hoàn tất khi behavior được xác minh ở nhiều lớp phù hợp.

### 18.1. Test trực tiếp

Chạy reproducer tối thiểu. Xác minh assertion thất bại trên bản lỗi nếu có thể giữ build cũ, và pass trên bản đã sửa.

### 18.2. Test lân cận

Chạy quoted field, escaped quote lặp, closing quote, delimiter, EOF và malformed quote. Điều này giúp phát hiện fix một nhánh làm hỏng nhánh kế bên.

### 18.3. Replay corpus

Replay seed corpus và toàn bộ minimized reproducer đã biết. Theo dõi failure mới hoặc thay đổi classification ngoài dự kiến.

### 18.4. Fuzz lại

Chạy fuzz campaign với cùng grammar và oracle. Tăng thời lượng khi defect có rủi ro cao hoặc parser có state phức tạp. Không coi một lần fuzz không tìm thêm lỗi là bằng chứng parser không còn bug.

### 18.5. Mutation check

Thử một mutation nhỏ có liên quan, ví dụ thay logic escaped quote bằng logic cũ. Regression test nên fail. Nếu test vẫn pass, assertion chưa đủ nhạy hoặc reproducer chưa kiểm tra đúng rule.

### 18.6. Regression ngoài parser

Nếu parser được dùng trong import service, API hoặc batch pipeline, chạy thêm test ở boundary tương ứng để xác minh lỗi không bị che hoặc chuyển thành behavior sai ở wrapper.

## 19. Fuzzing cho parser streaming

Parser streaming có thêm một chiều input: cùng byte sequence có thể được chia thành nhiều chunk khác nhau. Nếu contract nói kết quả không phụ thuộc chunking, cần kiểm tra invariant đó.

### 19.1. Chunk boundary là một factor

Với input bytes có độ dài N, thử chia tại các vị trí:

- Trước và sau delimiter.
- Giữa hai dấu quote escape.
- Giữa CR và LF.
- Giữa các byte của UTF-8 code point.
- Trước closing quote.
- Ngay tại giới hạn buffer nội bộ.

Không cần thử mọi cách chia cho mọi input dài. Ưu tiên boundary gần token quan trọng và giới hạn buffer.

### 19.2. Chunking invariance

Nếu contract yêu cầu parse stream giống parse toàn bộ buffer:

~~~text
expected = parseAll(input)

for each selected chunking of input:
    actual = parseChunks(chunks)
    assert actual == expected
~~~

Nếu parser có semantics flush hoặc end-of-stream riêng, phải gửi đúng signal kết thúc stream. Chunk cuối cùng và EOF không phải lúc nào cũng tương đương.

### 19.3. Partial token

Một chunk có thể kết thúc ngay sau quote đầu tiên của cặp escape. Parser cần giữ state chờ chunk kế tiếp thay vì kết luận field đã đóng. Tương tự, byte đầu của Unicode code point có thể chưa đủ để decode.

### 19.4. Backpressure và cancellation

Nếu parser đọc từ stream bất đồng bộ, kiểm tra:

- Producer gửi chậm.
- Consumer đọc chậm.
- Stream bị cancel.
- Lỗi I/O giữa token.
- EOF đến khi token chưa hoàn chỉnh.
- Buffer được tái sử dụng sau khi callback hoàn tất.

Những trường hợp này thuộc contract của streaming adapter và cần test ở đúng boundary.

## 20. Các lỗi phổ biến khi thiết kế fuzz test

| Lỗi thiết kế | Hệ quả | Cách khắc phục |
|---|---|---|
| Không định nghĩa grammar | Không biết output nào đúng | Viết contract trước khi fuzz |
| Chỉ tạo random bytes | Parser chỉ reject sớm, ít đi sâu | Dùng grammar-aware generation và mutation |
| Không có oracle | Sai output âm thầm không bị phát hiện | Dùng property, differential hoặc model oracle |
| Oracle gọi lại parser mục tiêu | Lặp cùng defect | Dùng expected độc lập |
| Chỉ kiểm tra crash | Bỏ sót wrong result | Assertion trên output và invariant |
| Seed quá đơn giản | Không đi qua state hiếm | Thêm quote, escape, Unicode và boundary |
| Không lưu raw bytes | Mất encoding/byte trigger | Lưu binary artifact và escaped view |
| Không lưu seed/config | Không replay được | Ghi engine, seed, build và harness config |
| Shrink trước khi replay | Tốn thời gian và có thể mất bằng chứng | Replay raw input trước |
| Predicate quá rộng | Shrink giữ một failure khác | Khóa failure signature/root cause |
| Shrink làm đổi encoding | Không còn tái hiện bug | Shrink theo byte khi cần |
| Chỉ giữ fuzz corpus | Regression không deterministic | Tạo test hồi quy có assertion |
| Chỉ giữ regression test | Fuzzer mất seed hữu ích | Quản lý cả test và corpus |
| Tin branch coverage là đủ | Bỏ sót semantics | Kết hợp requirement, partition và boundary |
| Fuzz không giới hạn | Worker cạn tài nguyên | Đặt input/time/memory budget |
| Không phân loại harness failure | Báo defect giả | Tách target, oracle và environment failure |
| Fuzz dữ liệu nhạy cảm | Rò rỉ qua artifact | Dùng dữ liệu tổng hợp hoặc đã khử nhạy cảm |

## 21. Ưu tiên fuzzing theo rủi ro

Không phải parser nào cũng cần fuzz campaign dài như nhau. Ưu tiên dựa trên nguồn input, hậu quả khi parse sai và khả năng khai thác.

### 21.1. Yếu tố rủi ro

- Input có đến từ người dùng hoặc hệ thống bên ngoài không?
- Parser chạy trong service có quyền cao không?
- Parse sai có làm mất, nhân đôi hoặc diễn giải sai dữ liệu không?
- Có thể gây crash, hang hoặc resource exhaustion không?
- Parser có xử lý file lớn hoặc stream không?
- Format có nhiều state, nesting hoặc escape không?
- Có defect lịch sử hoặc parser implementation phức tạp không?

### 21.2. Ma trận ưu tiên

| Parser use case | Tác động lỗi | Mức fuzz gợi ý |
|---|---|---|
| File import từ người dùng | Sai dữ liệu hoặc resource exhaustion | Cao |
| Parser config nội bộ nhỏ | Khởi động sai hoặc mất cấu hình | Trung bình đến cao tùy criticality |
| Log parser cho analytics | Mất hoặc sai dữ liệu báo cáo | Trung bình |
| Parser protocol public-facing | Crash, sai state hoặc denial of service | Rất cao |
| Parser fixture chỉ dùng trong test | Chủ yếu ảnh hưởng test reliability | Theo chi phí bảo trì |

### 21.3. Kết hợp fuzzing với test design

Fuzzing bổ sung cho các kỹ thuật:

- Equivalence partitioning để đảm bảo mọi lớp input có đại diện.
- Boundary value analysis để kiểm tra giới hạn cụ thể.
- State transition testing để nhắm các state/transition.
- Decision table để kiểm tra rule có điều kiện.
- Property-based testing để xác minh invariant trên nhiều input.
- Risk-based testing để phân bổ fuzz budget.

Fuzzing không tự thay thế những kỹ thuật này. Một fuzzer có thể chạy lâu mà không tạo đúng một input ở boundary có ý nghĩa nghiệp vụ.

## 22. Mẫu ghi nhận fuzz finding

Dùng mẫu sau để một finding có thể được chuyển giao cho developer và reviewer:

~~~text
Finding ID:
Parser / component:
Requirement or grammar rule:
Risk:

Fuzz engine and version:
Target build / commit:
Seed / random state:
Raw input artifact:
Input encoding:
Harness configuration:
Oracle:

Failure category:
Failure signature:
Reproduction command:
Reproduction rate:

Minimized input:
Expected result:
Observed result:
Failure predicate:
Root cause:

Fix reference:
Regression test ID:
Corpus seed ID:
Validation evidence:
Related requirements:
Status:
~~~

Mẫu cần giữ cả raw input ban đầu và minimized input. Raw input là bằng chứng nguồn; minimized input là reproducer để đọc và kiểm tra.

## 23. Mẫu test hồi quy cho defect parser

~~~text
Test ID:
Title:
Requirement / parser rule:
Defect ID:
Risk:

Preconditions:
  - Parser version/configuration:
  - Encoding:
  - Input mode (buffer/stream):

Input:
  - Raw bytes or exact text:
  - Expected validity:

Steps:
  1. Invoke parser with the input.
  2. Capture parse result.

Expected result:
  - Success/error category:
  - Parsed fields or error location:
  - No crash or timeout:

Assertions:
  - Primary behavior:
  - Related invariant:

Traceability:
  - Source fuzz finding:
  - Minimized reproducer:
  - Related corpus seed:

Execution:
  - Test level:
  - Pipeline:
  - Latest result:
~~~

Nếu input có byte không in được, lưu fixture binary và ghi hash/hex trong mô tả. Không chỉ copy chuỗi hiển thị vì terminal có thể chuẩn hóa newline hoặc encoding.

## 24. Quy trình tích hợp fuzz finding vào regression suite

1. **Xác nhận target:** xác định đúng parser và entry point cần kiểm tra.
2. **Xác nhận contract:** đối chiếu input và expected behavior với grammar/specification.
3. **Replay:** chạy raw input với build và cấu hình ban đầu.
4. **Phân loại:** xác định crash, wrong result, false acceptance, hang hay harness failure.
5. **Nhóm finding:** kiểm tra duplicate theo root cause và failure signature.
6. **Shrink:** giữ failure predicate và tạo reproducer dễ hiểu.
7. **Xác định nguyên nhân:** tìm state, transition, conversion hoặc boundary gây lỗi.
8. **Sửa defect:** thay đổi logic theo contract và giữ invariant liên quan.
9. **Viết regression test:** dùng minimized input với assertion cụ thể.
10. **Replay corpus:** chạy lại seed cũ và tất cả reproducer.
11. **Fuzz lại:** xác minh fix và tìm biến thể cùng nhóm lỗi.
12. **Truy vết:** liên kết finding, defect, requirement, test và execution evidence.

Không bỏ bước replay hoặc shrink chỉ để đưa một input lớn vào suite. Test hồi quy cần dễ đọc, nhanh và chỉ rõ behavior được bảo vệ.

## 25. Tiêu chí hoàn tất bài thực hành

Bài thực hành được xem là hoàn tất khi có:

- Contract và grammar được ghi rõ.
- Input classes và boundary quan trọng được liệt kê.
- Seed corpus có trường hợp hợp lệ và không hợp lệ.
- Harness chạy được và có oracle.
- Fuzz run có metadata đủ tái lập.
- Ít nhất một finding được replay và phân loại.
- Failure predicate được xác định.
- Reproducer được shrink nhưng vẫn giữ defect.
- Root cause được giải thích theo parser state/rule.
- Regression test deterministic được thêm với assertion cụ thể.
- Corpus và regression suite được replay sau fix.
- Test liên kết với requirement, defect và evidence.

Nếu fuzz campaign không tìm được defect, không tự tạo finding giả. Có thể hoàn tất bài thực hành bằng cách chạy các mutation đã biết hoặc dùng một defect được cung cấp để thực hành replay, shrink và regression; cần ghi rõ nguồn của defect minh họa.

## 26. Checklist review

- [ ] Parser contract và grammar có nguồn chuẩn.
- [ ] Valid, invalid và special input classes được phân biệt.
- [ ] Boundary về quote, delimiter, EOF, encoding và size được xét.
- [ ] State machine có state và transition cần kiểm tra.
- [ ] Seed corpus bao gồm input cơ bản, phức tạp và defect cũ.
- [ ] Generation và mutation phù hợp với grammar.
- [ ] Fuzz target nằm ở đúng entry point.
- [ ] Oracle độc lập và kiểm tra semantics.
- [ ] Round-trip property chỉ dùng khi contract hỗ trợ.
- [ ] Differential oracle dùng parser có cùng dialect.
- [ ] Harness có timeout và resource limit.
- [ ] Raw bytes và metadata được lưu.
- [ ] Failure được replay trước khi shrink.
- [ ] Failure predicate đủ cụ thể.
- [ ] Shrinker giữ trigger, encoding và context cần thiết.
- [ ] Root cause được xác định theo rule/state.
- [ ] Regression test có input chính xác và assertion nhạy.
- [ ] Regression test chạy deterministic trong pipeline.
- [ ] Corpus được replay sau fix.
- [ ] Fuzz campaign được chạy lại theo risk.
- [ ] Finding, requirement, defect, test và evidence có traceability.
- [ ] Artifact không làm lộ secret hoặc dữ liệu cá nhân.

## 27. Kết luận thực hành

Fuzzing mở rộng khả năng khám phá input ngoài dự kiến, nhưng giá trị của nó phụ thuộc vào contract, input model và oracle. Với parser, hãy tạo cả input hợp lệ để đi sâu vào grammar lẫn input malformed để kiểm tra behavior từ chối. Dùng state/transition coverage và boundary để định hướng corpus, đồng thời đặt giới hạn tài nguyên và lưu raw bytes để tái lập.

Khi fuzzer tìm thấy lỗi, replay trước, phân loại failure rồi shrink theo predicate cụ thể. Reproducer tối thiểu giúp giải thích trigger và trở thành regression test deterministic. Giữ lại cả corpus seed và test hồi quy: corpus hỗ trợ exploration, còn test hồi quy bảo vệ behavior đã được xác nhận. Cuối cùng, liên kết finding với parser rule, requirement, defect và execution evidence để bộ test tiếp tục có ý nghĩa khi parser thay đổi.
