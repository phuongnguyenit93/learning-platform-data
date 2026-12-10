# Thiết kế test cho parser và kiểm tra giữ nguyên ý nghĩa khi chuyển đổi

## Mục tiêu

Parser nhận dữ liệu ở một cú pháp nhất định, phân tích cấu trúc và chuyển dữ liệu thành biểu diễn mà hệ thống có thể xử lý. Trong nhiều sản phẩm, dữ liệu còn được chuyển giữa các định dạng hoặc phiên bản: CSV sang JSON, XML sang mô hình nội bộ, chuỗi ngày giờ sang kiểu thời gian, cấu hình cũ sang cấu hình mới hoặc biểu thức người dùng sang cấu trúc thực thi. Một parser có thể chấp nhận cú pháp nhưng vẫn diễn giải sai ý nghĩa; một bước chuyển đổi có thể tạo ra đầu ra hợp lệ về cú pháp nhưng làm mất thông tin quan trọng.

Trong phạm vi `VALIDATION_TESTING_TEST_DESIGN`, thiết kế test cho parser cần xác minh cả việc nhận diện cú pháp và cách diễn giải dữ liệu theo quy tắc. Khi chuyển đổi, trọng tâm là bảo toàn những thuộc tính ngữ nghĩa mà hợp đồng yêu cầu, đồng thời làm rõ những thay đổi được phép như chuẩn hóa định dạng, đổi tên trường hoặc làm tròn theo quy tắc đã phê duyệt.

Bài học này trình bày cách xác định hợp đồng parser, phân biệt lỗi cú pháp với lỗi ngữ nghĩa, xây dựng lớp dữ liệu hợp lệ và không hợp lệ, kiểm tra chuyển đổi mà không nhầm tính tương đương ngữ nghĩa với giống hệt từng byte, sử dụng round-trip, metamorphic và differential testing, và thiết lập oracle cùng bằng chứng có thể truy vết.

## 1. Parser và chuyển đổi dữ liệu trong phạm vi kiểm thử

Parser là thành phần đọc đầu vào theo một ngữ pháp hoặc định dạng, sau đó tạo ra cấu trúc dữ liệu hoặc kết quả phân tích. Parser có thể xử lý JSON, XML, CSV, YAML, biểu thức, ngôn ngữ truy vấn, định dạng ngày giờ, cấu hình hoặc giao thức riêng của sản phẩm.

Một luồng xử lý dữ liệu thường có các giai đoạn:

1. Nhận byte hoặc ký tự đầu vào.
2. Giải mã encoding và xử lý dấu phân cách hoặc token.
3. Phân tích cú pháp theo grammar.
4. Tạo cấu trúc trung gian như AST, object hoặc record.
5. Kiểm tra kiểu, miền giá trị và quy tắc nghiệp vụ.
6. Chuyển đổi hoặc chuẩn hóa dữ liệu.
7. Tuần tự hóa thành định dạng đích.
8. Gửi hoặc lưu kết quả.

Không phải hệ thống nào cũng tách riêng tất cả giai đoạn. Tuy nhiên, khi thiết kế test, việc phân biệt chúng giúp xác định lỗi nằm ở đâu và expected result cần kiểm tra ở lớp nào.

### 1.1. Phân biệt parser, validator và converter

- **Parser:** xác định cấu trúc đầu vào theo cú pháp và tạo biểu diễn có cấu trúc.
- **Validator:** kiểm tra kiểu, giới hạn, quan hệ và quy tắc áp dụng cho dữ liệu đã phân tích.
- **Converter:** ánh xạ dữ liệu từ biểu diễn hoặc định dạng này sang biểu diễn hoặc định dạng khác.
- **Serializer:** biến cấu trúc dữ liệu thành chuỗi hoặc byte theo định dạng đích.

Một thư viện có thể kết hợp nhiều vai trò. Test case vẫn nên xác định mục tiêu cụ thể: chuỗi có được phân tích đúng không, giá trị có được xác thực đúng không, hay ý nghĩa có được giữ nguyên sau chuyển đổi không.

### 1.2. Cú pháp đúng chưa đảm bảo ý nghĩa đúng

Ví dụ, chuỗi JSON sau có cú pháp hợp lệ:

```json
{
  "quantity": "12",
  "price": 15000
}
```

Nhưng nếu hợp đồng yêu cầu `quantity` là số nguyên, giá trị chuỗi `"12"` có thể không hợp lệ về kiểu. Ngược lại, parser có thể tự chuyển chuỗi thành số, nhưng việc chuyển đổi ngầm đó chỉ đúng nếu hợp đồng cho phép.

Tương tự, ngày `03/04/2026` có thể được hiểu là ngày 3 tháng 4 hoặc ngày 4 tháng 3 tùy quy ước. Chuỗi có định dạng nhìn hợp lệ nhưng không đủ thông tin để xác định ý nghĩa nếu locale hoặc format chưa được chỉ định.

### 1.3. Đầu ra hợp lệ chưa chứng minh dữ liệu được bảo toàn

Một converter có thể tạo JSON hợp lệ sau khi đọc CSV nhưng làm mất số 0 ở đầu mã sản phẩm, biến chuỗi rỗng thành `null`, làm tròn số tiền hoặc đổi múi giờ. Cú pháp đầu ra vẫn đúng, nhưng dữ liệu nghiệp vụ đã thay đổi.

Vì vậy, kiểm thử cần xác định những thuộc tính nào phải được giữ nguyên, những thuộc tính nào được phép chuẩn hóa và những tổn thất nào phải được công bố hoặc từ chối.

## 2. Xác định hợp đồng cú pháp và ngữ nghĩa

Trước khi viết test, cần biết parser chấp nhận định dạng nào và kết quả được diễn giải ra sao. Hợp đồng nên mô tả:

- Encoding, BOM và quy tắc giải mã.
- Grammar, token, dấu phân cách, dấu ngoặc và cách escape.
- Kiểu dữ liệu và miền giá trị của từng trường.
- Trường bắt buộc, tùy chọn, mặc định, `null` và trường bị thiếu.
- Quy tắc xử lý khoảng trắng, thứ tự trường và trường lặp.
- Locale, múi giờ, đơn vị và độ chính xác.
- Cách xử lý dữ liệu không hợp lệ, không đầy đủ hoặc không hỗ trợ.
- Quy tắc chuẩn hóa và chuyển đổi.
- Giới hạn kích thước, độ sâu, số bản ghi và thời gian xử lý nếu được quy định.

### 2.1. Grammar và ví dụ chuẩn

Grammar xác định cấu trúc được phép. Có thể mô tả bằng BNF, EBNF, JSON Schema hoặc tài liệu định dạng. Khi dùng grammar, mỗi nhánh cú pháp quan trọng nên có ví dụ hợp lệ và không hợp lệ.

Ví dụ grammar đơn giản cho số lượng nguyên dương:

```text
quantity  = digit, { digit } ;
digit     = "0" | "1" | "2" | "3" | "4" | "5" | "6" | "7" | "8" | "9" ;
```

Grammar này chỉ mô tả chuỗi chữ số. Quy tắc `quantity > 0` là kiểm tra ngữ nghĩa hoặc miền giá trị riêng. Chuỗi `0` có thể đúng cú pháp nhưng không hợp lệ theo quy tắc số lượng dương.

### 2.2. Phân biệt thiếu, rỗng và null

Với dữ liệu có cấu trúc, ba trạng thái sau có thể mang ý nghĩa khác nhau:

```json
{}
```

```json
{"middleName": ""}
```

```json
{"middleName": null}
```

Trường bị thiếu có thể có nghĩa là không cập nhật; chuỗi rỗng có thể là giá trị rỗng được cung cấp; `null` có thể có nghĩa là xóa giá trị hoặc không xác định. Không gộp chúng nếu hợp đồng không quy định tương đương.

### 2.3. Xác định chính sách với trường không biết hoặc trùng lặp

Một định dạng có thể cho phép trường mở rộng hoặc tên thuộc tính lặp. Hợp đồng cần xác định parser bỏ qua, giữ lại, từ chối hay xử lý theo quy tắc cụ thể. Ví dụ, một số parser JSON xử lý khóa trùng bằng cách giữ giá trị cuối, trong khi parser khác có thể từ chối hoặc giữ cấu trúc đặc biệt. Không lấy hành vi mặc định của một thư viện làm oracle nếu sản phẩm chưa chọn chính sách.

Tương tự, trường không biết có thể được giữ để tương thích phiên bản hoặc bị từ chối để tránh lỗi chính tả bị che giấu. Test phải phản ánh chính sách đã thống nhất.

## 3. Phân lớp dữ liệu cho parser

Phân lớp tương đương giúp chọn dữ liệu đại diện theo hành vi parser. Mỗi lớp cần có điều kiện xác định và kết quả kỳ vọng. Nên phân biệt ít nhất các nhóm sau, rồi tách thêm nếu hợp đồng quy định hành vi khác nhau.

### 3.1. Dữ liệu hợp lệ về cú pháp

Các lớp thường gặp:

- Cấu trúc tối thiểu hợp lệ.
- Cấu trúc đầy đủ với mọi trường tùy chọn.
- Cấu trúc lồng nhau hoặc có danh sách.
- Giá trị chuỗi có ký tự cần escape.
- Giá trị số nguyên, số thập phân, boolean và `null` đúng vị trí.
- Dữ liệu có khoảng trắng, xuống dòng hoặc thứ tự trường khác nhau nếu định dạng cho phép.
- Dữ liệu hợp lệ ở giới hạn kích thước hoặc độ sâu.

Đừng chỉ dùng một ví dụ nhỏ nhất. Parser có thể xử lý đúng object đơn giản nhưng lỗi với mảng rỗng, cấu trúc lồng sâu, ký tự Unicode hoặc chuỗi có dấu phân cách bên trong.

### 3.2. Dữ liệu sai cú pháp

Các lớp sai cú pháp có thể gồm:

- Thiếu dấu ngoặc, dấu nháy hoặc dấu phân cách.
- Token không được phép.
- Chuỗi escape không hợp lệ.
- Kết thúc đầu vào giữa cấu trúc.
- Dấu phân cách thừa hoặc thiếu.
- Encoding không hợp lệ hoặc byte không thể giải mã.
- Cấu trúc lồng nhau không cân bằng.

Mỗi test nên cô lập một nguyên nhân chính nếu mục tiêu là xác minh thông báo lỗi cụ thể. Nếu một đầu vào cùng lúc thiếu dấu ngoặc, sai encoding và vượt kích thước, kết quả có thể chỉ cho biết lỗi đầu tiên được phát hiện.

### 3.3. Cú pháp hợp lệ nhưng kiểu hoặc miền giá trị không hợp lệ

Ví dụ:

- Số lượng là chuỗi trong khi hợp đồng yêu cầu số nguyên.
- Số lượng âm hoặc bằng 0 khi chỉ cho phép số dương.
- Ngày có định dạng đúng nhưng không tồn tại.
- Enum có cú pháp chuỗi hợp lệ nhưng giá trị không được hỗ trợ.
- Mã định danh có độ dài hoặc checksum sai.
- Giá trị vượt giới hạn nghiệp vụ.

Những trường hợp này giúp phân biệt lỗi parser với lỗi validator. Phản hồi cần theo hợp đồng của từng lớp, không nhất thiết dùng cùng mã lỗi cú pháp.

### 3.4. Dữ liệu mơ hồ hoặc phụ thuộc môi trường

Các đầu vào như ngày `04/05/2026`, số `1,234`, dấu thập phân, múi giờ thiếu hoặc ký tự Unicode tổ hợp có thể được diễn giải khác nhau theo locale, cấu hình hoặc encoding.

Nếu hợp đồng yêu cầu một format cố định, test phải xác minh parser không tự đoán theo thiết lập máy chạy. Nếu sản phẩm hỗ trợ nhiều locale, mỗi locale cần có dữ liệu đại diện và expected result rõ.

### 3.5. Dữ liệu có cấu trúc bất thường nhưng hợp lệ

Không nên chỉ kiểm thử dữ liệu “đẹp”. Hãy xem xét:

- Trường tùy chọn bị thiếu.
- Mảng rỗng hoặc object rỗng.
- Chuỗi có dấu phân cách, dấu nháy hoặc xuống dòng được escape.
- Giá trị số rất lớn nhưng vẫn trong giới hạn.
- Unicode ngoài ASCII, ký tự kết hợp và emoji nếu được hỗ trợ.
- Thứ tự thuộc tính thay đổi.
- Bản ghi lặp theo quy tắc được phép.

Những trường hợp này thường phát hiện giả định ngầm trong parser hoặc converter.

## 4. Thiết kế test theo các miền dữ liệu phổ biến

### 4.1. Số nguyên và số thập phân

Xác định kiểu, dấu, độ lớn, độ chính xác và cách biểu diễn. Các giá trị nên xem xét:

- Số nguyên dương, 0 và số âm.
- Số có dấu cộng hoặc dấu trừ nếu format cho phép.
- Số thập phân với số chữ số phần lẻ khác nhau.
- Số rất lớn hoặc rất nhỏ.
- Số mũ nếu định dạng hỗ trợ.
- Dấu phân cách hàng nghìn và dấu thập phân theo locale.
- Giá trị không hữu hạn như `NaN` hoặc `Infinity` nếu parser có thể gặp chúng.
- Tràn số, mất độ chính xác hoặc chuyển kiểu ngoài ý muốn.

Với tiền tệ, nên xác định rõ đơn vị nhỏ nhất, cách làm tròn và kiểu biểu diễn. Không dùng phép so sánh số thực gần đúng để che sai lệch một đơn vị tiền nếu nghiệp vụ yêu cầu độ chính xác theo đơn vị nhỏ nhất.

### 4.2. Chuỗi và Unicode

Kiểm tra:

- Chuỗi rỗng, chuỗi chỉ có khoảng trắng và chuỗi có khoảng trắng đầu/cuối.
- Dấu nháy, dấu gạch chéo ngược và ký tự escape.
- Ký tự xuống dòng, tab và ký tự điều khiển.
- Chữ có dấu, ký tự ngoài ASCII và emoji.
- Unicode dạng ký tự đơn hoặc dạng ký tự cơ sở kết hợp dấu.
- Chuẩn hóa NFC/NFD nếu hợp đồng yêu cầu.
- Giới hạn độ dài tính theo byte, code point hay đơn vị ký tự đã được định nghĩa.

Hai chuỗi có thể hiển thị giống nhau nhưng có biểu diễn Unicode khác nhau. Chỉ chuẩn hóa nếu hợp đồng quy định; nếu không, parser có thể cần giữ nguyên chuỗi gốc.

### 4.3. Ngày, giờ và múi giờ

Một timestamp cần có format, độ chính xác và quy tắc múi giờ. Xem xét:

- Ngày hợp lệ và ngày không tồn tại.
- Năm nhuận và ngày cuối tháng.
- Thời điểm có `Z` hoặc offset rõ ràng.
- Thời điểm không có múi giờ.
- Offset dương và âm.
- Thời điểm gần chuyển ngày hoặc chuyển năm.
- Độ chính xác giây, mili giây hoặc micro giây.
- Thời điểm trong vùng chuyển đổi giờ mùa hè nếu hệ thống hỗ trợ múi giờ có quy tắc này.

Ví dụ, `2026-04-05T10:00:00+07:00` và `2026-04-05T03:00:00Z` biểu diễn cùng một thời điểm. Nếu converter chuẩn hóa về UTC, chuỗi đầu ra có thể khác nhưng instant phải tương đương.

### 4.4. Boolean, enum và giá trị mặc định

Đừng giả định parser coi `true`, `TRUE`, `1`, `yes` và `on` là tương đương. Chỉ chấp nhận những cách biểu diễn mà hợp đồng liệt kê.

Với enum, kiểm tra từng giá trị được hỗ trợ, giá trị không biết, chữ hoa/thường, alias cũ và hành vi khi có giá trị mới từ phiên bản tương lai. Nếu có giá trị mặc định, phân biệt trường bị thiếu với giá trị được truyền tường minh.

### 4.5. Danh sách, object lồng nhau và quan hệ

Kiểm tra mảng rỗng, một phần tử, nhiều phần tử, phần tử lặp, phần tử `null`, thứ tự phần tử và cấu trúc lồng nhau. Nếu thứ tự có ý nghĩa nghiệp vụ, converter phải giữ thứ tự; nếu là tập hợp không thứ tự, oracle có thể so sánh theo thành viên thay vì vị trí.

Với quan hệ tham chiếu, xác minh ID trỏ đến đối tượng hợp lệ, quan hệ cha-con không bị đảo và dữ liệu không bị gắn nhầm đối tượng trong quá trình chuyển đổi.

### 4.6. Encoding và dấu phân cách

Với tệp hoặc luồng byte, xác định encoding được hỗ trợ, cách xử lý BOM, newline `LF`/`CRLF`, dấu phân cách, quote và escape. Cùng một văn bản có thể được mã hóa thành byte khác nhau; test cần xác định parser giải mã đúng và không làm hỏng nội dung.

## 5. Kiểm thử parser theo từng giai đoạn

Nếu có thể quan sát các lớp xử lý, hãy tách test để xác định giai đoạn lỗi. Không phải lúc nào cũng cần kiểm thử từng hàm nội bộ, nhưng các ranh giới quan trọng nên có bằng chứng.

### 5.1. Kiểm tra giải mã đầu vào

Xác minh byte được giải mã đúng theo encoding đã khai báo. Kiểm tra BOM, ký tự ngoài bảng mã, byte không hợp lệ và newline. Nếu encoding không được hỗ trợ, parser phải từ chối hoặc dùng cơ chế fallback được quy định.

### 5.2. Kiểm tra token và grammar

Xác minh parser nhận đúng token, dấu phân cách, quote, escape và cấu trúc lồng nhau. Với mỗi nhánh grammar quan trọng, có ít nhất một ví dụ hợp lệ. Với mỗi lỗi cú pháp quan trọng, có ví dụ sai được cô lập.

### 5.3. Kiểm tra cấu trúc trung gian

Nếu parser tạo AST hoặc object, xác minh node, kiểu và quan hệ được tạo đúng. Ví dụ, một biểu thức `a + b * c` cần phản ánh đúng thứ tự ưu tiên nếu grammar quy định phép nhân trước phép cộng.

Ví dụ kiểm tra AST:

```text
Input: a + b * c

Expected structure:
Add
├── Identifier(a)
└── Multiply
    ├── Identifier(b)
    └── Identifier(c)
```

Nếu AST sai, đầu ra thực thi hoặc kết quả chuyển đổi có thể sai dù chuỗi đầu vào hợp lệ.

### 5.4. Kiểm tra kiểu và quy tắc ngữ nghĩa

Sau khi parse, kiểm tra kiểu trường, miền giá trị, tham chiếu, tính duy nhất và điều kiện liên trường. Ví dụ, hai trường `startDate` và `endDate` có thể đều là ngày hợp lệ nhưng quan hệ `startDate <= endDate` vẫn có thể bị vi phạm.

### 5.5. Kiểm tra thông báo lỗi và phục hồi

Với dữ liệu không hợp lệ, xác minh:

- Hệ thống nhận diện đúng loại lỗi theo hợp đồng.
- Vị trí lỗi, dòng, cột hoặc trường được chỉ ra nếu yêu cầu.
- Thông báo không làm lộ dữ liệu nhạy cảm hoặc chi tiết nội bộ không cần thiết.
- Không tạo trạng thái hoặc bản ghi một phần ngoài quy tắc.
- Parser có tiếp tục xử lý bản ghi sau lỗi hay dừng toàn bộ lô theo chính sách.

Nếu parser hỗ trợ nhiều lỗi trong một lần chạy, xác minh thứ tự và giới hạn số lỗi được báo. Không giả định parser phải thu thập tất cả lỗi nếu hợp đồng chỉ quy định lỗi đầu tiên.

## 6. Kiểm tra giữ nguyên ý nghĩa khi chuyển đổi

Khi chuyển đổi giữa hai định dạng, không phải lúc nào byte đầu ra cũng giống byte đầu vào. Khoảng trắng, thứ tự thuộc tính, quote hoặc biểu diễn ngày có thể được chuẩn hóa. Điều cần bảo toàn là ý nghĩa theo hợp đồng.

### 6.1. Xác định mô hình ngữ nghĩa chuẩn

Trước khi kiểm thử chuyển đổi, xác định một mô hình trung gian hoặc tập thuộc tính ngữ nghĩa làm chuẩn. Ví dụ, một bản ghi sản phẩm có thể gồm:

| Thuộc tính | Kiểu ngữ nghĩa | Điều cần bảo toàn |
|---|---|---|
| `sku` | Chuỗi định danh | Giữ nguyên mọi ký tự, kể cả số 0 đầu |
| `quantity` | Số nguyên | Giữ đúng giá trị nguyên |
| `unitPrice` | Decimal và đơn vị tiền | Giữ giá trị chính xác theo quy tắc tiền tệ |
| `active` | Boolean | Giữ trạng thái đúng/sai |
| `createdAt` | Thời điểm | Giữ cùng instant và độ chính xác được hỗ trợ |
| `description` | Chuỗi Unicode | Giữ nội dung; chuẩn hóa chỉ khi được quy định |

Mô hình ngữ nghĩa giúp so sánh dữ liệu qua các định dạng mà không phụ thuộc vào cách viết chuỗi cụ thể.

### 6.2. Định nghĩa quan hệ tương đương ngữ nghĩa

Hai biểu diễn được xem là tương đương khi mọi thuộc tính quan trọng theo hợp đồng có cùng ý nghĩa. Có thể biểu diễn khái quát:

\[
SemanticEqual(x, y) \iff \forall p \in P,\; normalize_p(x) = normalize_p(y)
\]

Trong đó `P` là tập thuộc tính phải bảo toàn và `normalize_p` chỉ thực hiện phép chuẩn hóa đã được cho phép cho thuộc tính đó.

Ví dụ, timestamp có offset khác nhau có thể tương đương nếu biểu diễn cùng instant. Một chuỗi mã `00123` và số `123` không tương đương nếu mã đó là định danh và số 0 đầu có ý nghĩa.

### 6.3. Xác định thay đổi được phép và mất mát không được phép

Chuyển đổi có thể có chủ đích:

- Đổi tên trường theo schema đích.
- Chuẩn hóa thứ tự hoặc khoảng trắng.
- Chuyển timestamp về UTC.
- Ánh xạ alias enum cũ sang giá trị chuẩn mới.
- Chuyển đơn vị theo công thức chính xác.

Những thay đổi này phải có quy tắc rõ. Các mất mát như bỏ số 0 đầu, cắt phần thập phân, làm mất trường không biết, đổi `null` thành chuỗi rỗng hoặc làm tròn sai không được xem là chuẩn hóa nếu chưa có căn cứ.

### 6.4. So sánh cấu trúc, không chỉ so sánh chuỗi

Khi đầu ra là JSON, XML hoặc object, nên parse đầu ra và so sánh cấu trúc ngữ nghĩa. Không yêu cầu chuỗi JSON giống byte nếu thứ tự thuộc tính và khoảng trắng không thuộc hợp đồng.

Ngược lại, nếu định dạng yêu cầu giữ nguyên thứ tự bản ghi, thứ tự phần tử hoặc chữ ký byte, những thuộc tính đó phải được so sánh chính xác. Cần xác định rõ phần nào là ngữ nghĩa và phần nào là yêu cầu biểu diễn.

## 7. Round-trip testing

Round-trip testing kiểm tra một chuỗi chuyển đổi khứ hồi. Ví dụ:

`Source → Parse → Internal model → Serialize to target → Parse target → Compare`

Hoặc:

`A → Convert A to B → Convert B back to A`

### 7.1. Điều kiện round-trip

Với chuyển đổi không mất mát, kỳ vọng sau vòng khứ hồi là dữ liệu tương đương ngữ nghĩa với dữ liệu ban đầu. Không nhất thiết chuỗi hoặc byte giống hệt.

Trong biểu thức dưới đây, `meaning(...)` là phép diễn giải một biểu diễn thành mô hình ngữ nghĩa chuẩn trước khi so sánh.

\[
SemanticEqual(meaning(x), meaning(roundTrip(x))) = true
\]

Nếu chuyển đổi có mất mát được cho phép, xác định tập thuộc tính có thể mất hoặc biến đổi và kiểm tra phần còn lại được bảo toàn. Không dùng round-trip để hợp thức hóa mất mát ngoài hợp đồng.

### 7.2. Round-trip không luôn là phép nghịch đảo hoàn hảo

Một converter có thể chuẩn hóa đầu vào, ví dụ chuyển `2026-04-05T10:00:00+07:00` thành `2026-04-05T03:00:00Z`. Chuyển ngược có thể trả về chuỗi UTC, không khôi phục offset ban đầu. Hai chuỗi khác nhau nhưng cùng instant.

Vì vậy, cần chọn oracle phù hợp:

- So sánh byte khi hợp đồng yêu cầu bảo toàn byte.
- So sánh chuỗi chuẩn hóa khi format chuẩn hóa đã được quy định.
- So sánh object hoặc thuộc tính ngữ nghĩa khi biểu diễn có thể thay đổi.
- So sánh quan hệ hoặc bất biến khi không có một đầu ra duy nhất.

### 7.3. Test từng chiều và cả vòng khứ hồi

Round-trip thành công không chứng minh mỗi chiều đều đúng. Nếu cả hai chiều cùng làm mất một thuộc tính theo cách đối xứng, phép so sánh cuối có thể không phát hiện lỗi.

Vì vậy, nên kiểm tra:

1. Parse nguồn tạo mô hình trung gian đúng.
2. Serialize sang đích tạo cấu trúc đúng.
3. Parse định dạng đích tạo mô hình đúng.
4. Convert ngược giữ các thuộc tính cần bảo toàn.
5. Round-trip hoàn chỉnh thỏa quan hệ tương đương.

### 7.4. Ví dụ: chuyển CSV sang JSON

Giả sử CSV có schema đã thống nhất:

```csv
sku,quantity,unit_price,active
00123,2,12500.50,true
00456,10,0.00,false
```

Mô hình ngữ nghĩa mong đợi:

```json
[
  {
    "sku": "00123",
    "quantity": 2,
    "unitPrice": "12500.50",
    "active": true
  },
  {
    "sku": "00456",
    "quantity": 10,
    "unitPrice": "0.00",
    "active": false
  }
]
```

Trong ví dụ, `sku` là chuỗi định danh nên phải giữ số 0 đầu; `quantity` là số nguyên; `unitPrice` được biểu diễn dưới dạng decimal chính xác theo schema minh họa; `active` là boolean. Nếu schema đích dùng kiểu Decimal riêng hoặc chuỗi tiền tệ, cần theo đúng hợp đồng thực tế.

Các assertion quan trọng:

- Số bản ghi đầu ra bằng số bản ghi dữ liệu đầu vào.
- Giá trị `sku` giữ nguyên chính xác.
- `quantity` là số nguyên và bằng giá trị nguồn.
- `unitPrice` không bị chuyển qua số thực nhị phân gây sai lệch.
- `active` được parse thành boolean đúng.
- Thứ tự bản ghi được giữ nếu hợp đồng yêu cầu.
- Không tự thêm hoặc bỏ bản ghi.

## 8. Metamorphic testing cho parser và converter

Metamorphic testing hữu ích khi khó liệt kê expected output cho mọi đầu vào. Thay vì so sánh một kết quả với giá trị cố định, kiểm tra quan hệ phải được giữ khi đầu vào được biến đổi theo cách không làm đổi ý nghĩa.

### 8.1. Thay đổi khoảng trắng không có ý nghĩa

Nếu grammar cho phép khoảng trắng tùy ý ở vị trí nhất định, thêm hoặc đổi khoảng trắng không được làm thay đổi mô hình ngữ nghĩa.

Ví dụ, hai JSON sau có thể tương đương nếu whitespace không nằm trong chuỗi:

```json
{"name":"Lan","active":true}
```

```json
{
  "name": "Lan",
  "active": true
}
```

Không loại bỏ khoảng trắng bên trong giá trị chuỗi nếu chúng có ý nghĩa.

### 8.2. Thay đổi thứ tự trường

Nếu định dạng và schema không gán ý nghĩa cho thứ tự thuộc tính, đổi thứ tự trường không được làm đổi mô hình sau parse. Quan hệ này không áp dụng tự động cho danh sách, nơi thứ tự có thể quan trọng.

### 8.3. Chuẩn hóa biểu diễn tương đương

Nếu hai timestamp có offset khác nhau nhưng cùng instant, parser/converter phải tạo ra thời điểm tương đương. Nếu schema cho phép alias enum, các alias phải ánh xạ đến cùng giá trị chuẩn đã quy định.

### 8.4. Thêm trường mở rộng không ảnh hưởng

Nếu hợp đồng yêu cầu bỏ qua trường không biết, thêm một trường mở rộng không được làm thay đổi các thuộc tính đã biết. Nếu hợp đồng yêu cầu từ chối trường không biết, quan hệ này không áp dụng.

### 8.5. Chuyển đổi nhiều lần phải ổn định

Với converter chuẩn hóa, sau lần chuyển đổi đầu tiên, chuyển đổi lặp lại không nên tiếp tục làm thay đổi dữ liệu:

\[
normalize(normalize(x)) = normalize(x)
\]

Đây là tính chất idempotent của phép chuẩn hóa. Nó giúp phát hiện việc làm tròn hoặc cắt dữ liệu nhiều lần qua các bước trung gian.

## 9. Differential testing và parser độc lập

Differential testing so sánh kết quả của hai parser hoặc converter trên cùng đầu vào. Cách này hữu ích khi có thư viện tham chiếu, phiên bản cũ đã được xác minh hoặc nhiều triển khai phải tuân thủ cùng một chuẩn.

### 9.1. Khi nào có thể dùng

- So sánh parser mới với parser cũ trong quá trình thay thế.
- So sánh hai serializer phải tạo biểu diễn tương đương.
- So sánh kết quả của hai thư viện tuân thủ cùng grammar.
- Kiểm tra nhiều phiên bản converter trên cùng bộ dữ liệu chuẩn.

### 9.2. Khác biệt không tự động là lỗi

Hai parser có thể khác nhau ở phần mở rộng, trường lặp hoặc lỗi không được chuẩn quy định. Trước khi kết luận, xác định:

- Hai triển khai có dùng cùng phiên bản chuẩn và cấu hình không?
- Đầu vào có thuộc miền được hỗ trợ bởi cả hai không?
- Khác biệt nằm ở cú pháp, kiểu, chuẩn hóa hay thông báo lỗi?
- Triển khai nào là oracle có thẩm quyền và vì sao?

Không dùng parser đang được kiểm thử làm oracle duy nhất cho chính nó. Parser tham chiếu cũng cần được xác minh và phiên bản hóa.

## 10. Fuzzing và kiểm thử thuộc tính

Parser xử lý nhiều dạng đầu vào nên có thể hưởng lợi từ kiểm thử tự động sinh dữ liệu. Fuzzing tạo đầu vào ngẫu nhiên hoặc biến đổi dữ liệu hiện có để tìm lỗi crash, treo, đọc vượt giới hạn hoặc kết quả không nhất quán.

### 10.1. Grammar-based fuzzing

Sinh đầu vào dựa trên grammar giúp tạo nhiều cấu trúc hợp lệ và gần hợp lệ. Có thể thay đổi:

- Số lượng trường hoặc phần tử.
- Độ sâu lồng nhau.
- Độ dài chuỗi.
- Vị trí dấu phân cách và escape.
- Kiểu dữ liệu trong các node.
- Giá trị biên hoặc giá trị đặc biệt.

Đầu vào hợp lệ giúp kiểm tra parser và converter; đầu vào gần hợp lệ giúp kiểm tra xử lý lỗi.

### 10.2. Mutation-based fuzzing

Bắt đầu từ mẫu hợp lệ, sau đó thay đổi một phần như xóa dấu ngoặc, đổi byte, chèn ký tự điều khiển, lặp trường hoặc cắt dữ liệu. Cách này thường tạo ra trường hợp sát với lỗi thực tế hơn dữ liệu hoàn toàn ngẫu nhiên.

### 10.3. Property-based testing

Thay vì chỉ liệt kê ví dụ, xác định thuộc tính phải đúng với nhiều đầu vào được sinh:

- Parser không crash với đầu vào thuộc giới hạn hợp đồng.
- Đầu vào hợp lệ được parse thành cấu trúc thỏa schema.
- Serialize rồi parse lại giữ tương đương ngữ nghĩa.
- Chuẩn hóa lặp lại cho kết quả ổn định.
- Số bản ghi và quan hệ tham chiếu được bảo toàn.
- Dữ liệu vượt giới hạn bị từ chối theo cách kiểm soát.

Fuzzing không thay thế test case có expected result rõ cho các quy tắc nghiệp vụ. Khi tìm được lỗi, lưu đầu vào gây lỗi thành regression test có thể tái lập.

### 10.4. Giới hạn tài nguyên

Parser có thể gặp đầu vào rất lớn hoặc cấu trúc lồng sâu. Nếu hợp đồng có giới hạn, kiểm tra:

- Kích thước byte tối đa.
- Số lượng bản ghi hoặc token.
- Độ sâu lồng nhau.
- Độ dài trường.
- Thời gian và bộ nhớ trong giới hạn đã quy định.
- Hành vi khi vượt giới hạn: từ chối có kiểm soát, không treo hoặc làm hỏng trạng thái.

Không tự đặt ngưỡng kiểm thử nếu chưa có yêu cầu hoặc tiêu chí hiệu năng được phê duyệt. Có thể dùng dữ liệu lớn để quan sát độ ổn định, nhưng kết luận pass/fail cần ngưỡng rõ.

## 11. Thiết kế oracle và expected result

Parser và converter thường có nhiều kết quả hợp lệ về mặt biểu diễn. Oracle cần phản ánh chính xác hợp đồng.

### 11.1. Nguồn oracle

Nguồn phù hợp có thể là:

- Grammar hoặc tiêu chuẩn định dạng được chọn.
- Schema và hợp đồng API.
- Quy tắc nghiệp vụ về kiểu, đơn vị và miền giá trị.
- Mô hình trung gian đã được phê duyệt.
- Bộ dữ liệu chuẩn có kết quả được xác minh độc lập.
- Quan hệ bất biến hoặc metamorphic relation đã xác nhận.

Ghi phiên bản và phạm vi áp dụng. Nếu hai nguồn mâu thuẫn, cần có quyết định của chủ sở hữu trước khi chốt expected result.

### 11.2. Phân biệt các loại kết quả

| Loại kết quả | Ví dụ | Cách đánh giá |
|---|---|---|
| Parse thành công | Tạo object đúng cấu trúc | So sánh node, kiểu và giá trị |
| Lỗi cú pháp | Thiếu dấu ngoặc hoặc escape sai | Kiểm tra loại lỗi và vị trí nếu hợp đồng yêu cầu |
| Lỗi ngữ nghĩa | Giá trị enum không hỗ trợ | Kiểm tra validation result hoặc mã lỗi |
| Chuyển đổi thành công | CSV được ánh xạ sang JSON | So sánh thuộc tính ngữ nghĩa và quan hệ |
| Chuẩn hóa | Timestamp được chuyển về UTC | So sánh instant, không so sánh chuỗi nguyên bản |
| Mất mát được phép | Trường mở rộng bị bỏ theo hợp đồng | Kiểm tra chính sách mất mát đã công bố |
| Mất mát không được phép | Mã `00123` thành `123` | Đánh dấu lỗi bảo toàn dữ liệu |

### 11.3. Assertion nên cụ thể

Tránh expected result chung như “parse thành công” hoặc “chuyển đổi đúng”. Hãy nêu:

- Số lượng node hoặc bản ghi.
- Kiểu của từng trường quan trọng.
- Giá trị và đơn vị.
- Quan hệ giữa các trường.
- Thứ tự nếu có ý nghĩa.
- Trường phải giữ nguyên, được chuẩn hóa hoặc bị loại theo quy tắc.
- Vị trí và loại lỗi nếu đầu vào không hợp lệ.

## 12. Ví dụ bộ test parser và converter CSV sang JSON

Giả sử hợp đồng minh họa quy định:

- CSV dùng dấu phẩy làm dấu phân cách và quote kép để bao giá trị có dấu phẩy hoặc xuống dòng.
- Header bắt buộc gồm `sku`, `quantity`, `unit_price`, `active`.
- `sku` là chuỗi định danh, không được bỏ số 0 đầu.
- `quantity` là số nguyên dương.
- `unit_price` là decimal không âm với tối đa hai chữ số thập phân.
- `active` chỉ nhận `true` hoặc `false` viết thường.
- `description` là cột tùy chọn; nếu có, nội dung phải được giữ nguyên, kể cả dấu phân cách hoặc xuống dòng nằm trong trường được quote.
- Bản ghi sai phải được báo theo chính sách; ví dụ này giả định toàn bộ tệp bị từ chối nếu có một bản ghi sai.
- Thứ tự bản ghi được giữ nguyên.

Các quy tắc này là giả định minh họa. Dự án thực tế cần dùng schema và chính sách lỗi đã phê duyệt.

### 12.1. Ma trận phân lớp

| Trường hợp | Lớp | Dữ liệu đại diện | Kết quả mong đợi |
|---|---|---|---|
| Header đầy đủ | Hợp lệ | Đủ bốn cột theo tên quy định | Parser nhận diện đúng trường |
| Header thiếu cột | Sai schema | Thiếu `quantity` | Từ chối tệp và chỉ ra cột thiếu |
| SKU có số 0 đầu | Hợp lệ | `00123` | Giữ nguyên chuỗi `00123` |
| Quantity dương | Hợp lệ | `2` | Parse thành số nguyên 2 |
| Quantity bằng 0 | Sai miền | `0` | Từ chối theo quy tắc số lượng dương |
| Quantity thập phân | Sai kiểu | `2.5` | Từ chối theo schema số nguyên |
| Unit price có hai số lẻ | Hợp lệ | `12500.50` | Giữ giá trị decimal chính xác |
| Unit price ba số lẻ | Sai miền | `12500.505` | Từ chối theo độ chính xác tối đa |
| Boolean hợp lệ | Hợp lệ | `true` hoặc `false` | Parse thành boolean |
| Boolean viết hoa | Sai enum theo giả định | `TRUE` | Từ chối vì không đúng biểu diễn được phép |
| Trường có dấu phẩy | Hợp lệ khi quote đúng | `"Bút, mực"` | Một trường duy nhất, giữ dấu phẩy trong nội dung |
| Cột mô tả tùy chọn | Hợp lệ khi quote đúng | `description = "Bút, mực"` | Giữ nội dung mô tả, không tách thành cột mới |
| Quote không đóng | Sai cú pháp | `"Bút, mực` | Báo lỗi cú pháp |
| Dòng rỗng | Theo chính sách | Dòng trống giữa dữ liệu | Bỏ qua hoặc từ chối theo hợp đồng |

### 12.2. Test case chi tiết: bảo toàn mã định danh

**TC-CSV-001 — Giữ số 0 đầu của SKU khi chuyển sang JSON**

- **Mục tiêu:** Xác minh parser không diễn giải mã SKU như số học.
- **Nguồn:** Schema CSV/JSON và quy tắc `sku` là chuỗi định danh.
- **Tiền điều kiện:** Converter được cấu hình với schema đúng phiên bản.
- **Dữ liệu:** Một dòng CSV có `sku = 00123`, các trường khác hợp lệ.
- **Hành động:** Parse CSV và serialize sang JSON.
- **Kết quả kỳ vọng:** JSON có `sku` là chuỗi `"00123"`; không phải số `123`.
- **Assertion:** Kiểu trường là string; giá trị khớp chính xác; số bản ghi bằng một.
- **Bằng chứng:** JSON đầu ra đã parse, kiểu và giá trị trường `sku`.

### 12.3. Test case chi tiết: bảo toàn decimal

**TC-CSV-002 — Giữ chính xác giá trị tiền khi chuyển đổi**

- **Mục tiêu:** Xác minh decimal không bị sai lệch do chuyển qua kiểu số thực không phù hợp.
- **Dữ liệu:** `unit_price = 12500.50`.
- **Hành động:** Parse CSV và serialize theo schema đích.
- **Kết quả kỳ vọng:** Giá trị decimal tương đương chính xác `12500.50` theo đơn vị đã quy định.
- **Assertion:** Không bị làm tròn thành `12500.5` nếu scale là một phần của hợp đồng; giá trị số không sai lệch; không nhân hoặc chia sai đơn vị.
- **Bằng chứng:** Giá trị decimal trong mô hình trung gian và JSON sau khi parse lại.

Lưu ý: nếu hợp đồng chỉ quan tâm giá trị số chứ không yêu cầu giữ scale hiển thị, `12500.5` có thể tương đương `12500.50`. Khi đó so sánh theo decimal value, không theo chuỗi. Đây là lý do phải định nghĩa rõ ngữ nghĩa của scale.

### 12.4. Test case chi tiết: ký tự phân cách trong trường

**TC-CSV-003 — Parse đúng dấu phẩy nằm bên trong trường được quote**

- **Dữ liệu:** Một fixture CSV có thêm cột tùy chọn `description`, với giá trị `"Bút, mực"` theo grammar CSV được chọn.
- **Hành động:** Parse bản ghi.
- **Kết quả kỳ vọng:** Dấu phẩy bên trong quote thuộc nội dung trường, không tạo thêm cột.
- **Assertion:** Số cột đúng; giá trị trường giữ nguyên nội dung; các cột sau không bị dịch vị trí.

### 12.5. Test case chi tiết: từ chối tệp có bản ghi sai

**TC-CSV-004 — Không chấp nhận một tệp có quantity bằng 0**

- **Dữ liệu:** Tệp có một bản ghi hợp lệ và một bản ghi có `quantity = 0`.
- **Hành động:** Gửi tệp vào converter.
- **Kết quả kỳ vọng:** Theo giả định all-or-nothing, toàn bộ tệp bị từ chối; không công bố một phần dữ liệu như thể đã nhập hoàn tất.
- **Assertion:** Lỗi chỉ rõ bản ghi/trường sai nếu hợp đồng yêu cầu; không tạo trạng thái nhập một phần; dữ liệu trước đó không bị thay đổi.

Nếu sản phẩm hỗ trợ nhập một phần, expected result phải thay đổi theo chính sách: bản ghi hợp lệ có thể được nhận, bản ghi sai được báo riêng và tổng kết số lượng thành công/thất bại phải chính xác.

## 13. Bộ dữ liệu chuẩn và regression corpus

Một bộ dữ liệu chuẩn (golden corpus) gồm các đầu vào và kết quả đã được xác minh. Nó giúp bảo vệ parser và converter khi grammar, thư viện hoặc schema thay đổi.

### 13.1. Thành phần của corpus

- Mẫu hợp lệ tối thiểu và đầy đủ.
- Mẫu cho từng nhánh grammar quan trọng.
- Mẫu sai cú pháp với lỗi đã biết.
- Mẫu biên về độ dài, độ sâu và số lượng phần tử.
- Mẫu Unicode, escape, encoding và newline.
- Mẫu kiểu dữ liệu, locale, decimal và timestamp.
- Mẫu chuyển đổi có nguy cơ mất thông tin.
- Mẫu hồi quy từ lỗi thực tế đã được khử dữ liệu nhạy cảm.

### 13.2. Lưu oracle cùng phiên bản

Mỗi mẫu nên có ID, nguồn, phiên bản schema/grammar, expected semantic model, loại kết quả và ghi chú về chuẩn hóa được phép. Nếu expected output được tạo từ một parser khác, lưu thông tin phiên bản và cách xác minh độc lập.

### 13.3. Tránh golden file dễ vỡ

Nếu khoảng trắng và thứ tự thuộc tính không thuộc hợp đồng, không so sánh toàn bộ file theo byte. Parse đầu ra và so sánh cấu trúc. Với những trường yêu cầu giữ nguyên byte hoặc chữ ký, dùng kiểm tra byte riêng.

## 14. Lỗi thường gặp khi kiểm thử parser và chuyển đổi

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ kiểm tra parse thành công | Bỏ sót kiểu hoặc ý nghĩa sai | Xác minh cấu trúc, kiểu, miền và quy tắc ngữ nghĩa |
| Gộp lỗi cú pháp và lỗi nghiệp vụ | Khó xác định tầng gây lỗi | Tách parser validation và semantic validation |
| So sánh chuỗi đầu ra byte-for-byte trong mọi trường hợp | Test hỏng do whitespace hoặc thứ tự không có ý nghĩa | So sánh cấu trúc hoặc mô hình ngữ nghĩa khi phù hợp |
| Chỉ so sánh số sau chuyển đổi | Mất số 0 đầu hoặc định dạng định danh | Xác định trường là ID, chuỗi hay số theo schema |
| Dùng floating point cho tiền mà không kiểm soát | Sai lệch hoặc làm tròn ngoài quy tắc | Dùng decimal và oracle theo đơn vị tiền |
| Bỏ qua null, missing và empty | Mất khác biệt trong cập nhật dữ liệu | Tạo lớp riêng theo hợp đồng |
| Không kiểm tra Unicode và encoding | Lỗi dữ liệu có dấu hoặc ký tự đặc biệt | Bổ sung corpus encoding và Unicode |
| Dùng một parser tham chiếu chưa xác minh | Lặp lại cùng lỗi ở cả hai phía | Xác minh oracle và phiên bản độc lập |
| Chỉ kiểm tra round-trip cuối | Lỗi đối xứng có thể che mất dữ liệu | Kiểm tra từng giai đoạn và cả vòng khứ hồi |
| Tự đoán locale hoặc timezone | Kết quả khác giữa môi trường | Quy định format, locale và múi giờ tường minh |
| Không lưu đầu vào gây lỗi | Lỗi khó tái lập và dễ quay lại | Lưu regression sample đã khử nhạy cảm |
| Không giới hạn tài nguyên | Parser có thể treo hoặc dùng quá nhiều bộ nhớ | Kiểm tra giới hạn theo hợp đồng và xử lý từ chối an toàn |

## 15. Checklist trước khi chốt bộ test

- [ ] Grammar, schema và phiên bản định dạng được xác định.
- [ ] Encoding, BOM, newline và quy tắc giải mã được làm rõ.
- [ ] Có dữ liệu hợp lệ tối thiểu, đầy đủ, lồng nhau và có ký tự đặc biệt.
- [ ] Có lớp sai cú pháp và lỗi giải mã được cô lập.
- [ ] Lỗi cú pháp được phân biệt với lỗi kiểu, miền và quy tắc ngữ nghĩa.
- [ ] Missing, empty, `null`, trường không biết và trường trùng được xử lý theo hợp đồng.
- [ ] Số, decimal, đơn vị, ngày giờ, locale và timezone có oracle rõ.
- [ ] Unicode, escape, dấu phân cách và newline được kiểm tra.
- [ ] Mô hình ngữ nghĩa chuẩn và các thuộc tính phải bảo toàn được xác định.
- [ ] Những thay đổi chuẩn hóa được phép và mất mát không được phép được ghi rõ.
- [ ] So sánh đầu ra dùng mức byte, chuỗi, cấu trúc hoặc ngữ nghĩa phù hợp.
- [ ] Round-trip được kiểm tra theo từng giai đoạn và toàn bộ vòng.
- [ ] Metamorphic hoặc differential relation có căn cứ và điều kiện áp dụng rõ.
- [ ] Giới hạn kích thước, độ sâu và thời gian được kiểm tra khi có yêu cầu.
- [ ] Đầu vào gây lỗi được lưu thành regression corpus an toàn.
- [ ] Mỗi test case có nguồn oracle, dữ liệu, expected result và bằng chứng truy vết.

Kiểm thử parser cần chứng minh dữ liệu được đọc đúng theo grammar và được diễn giải đúng theo schema, quy tắc nghiệp vụ. Kiểm thử chuyển đổi cần chứng minh những thuộc tính ngữ nghĩa quan trọng được bảo toàn, đồng thời các thay đổi được phép được thực hiện có kiểm soát. Khi tách rõ cú pháp, kiểu, ngữ nghĩa và biểu diễn, nhóm có thể chọn oracle chính xác hơn và phát hiện lỗi mất dữ liệu mà một kiểm tra “đầu ra parse được” không thể nhìn thấy.
