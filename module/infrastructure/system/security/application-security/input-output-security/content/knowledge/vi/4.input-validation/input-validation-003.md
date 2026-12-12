# Kiểm tra độ dài, kiểu, phạm vi và precision

## Mục tiêu

Input validation là bước xác nhận dữ liệu nhận được có đúng hợp đồng mà ứng dụng chấp nhận hay không. Trong kiểm soát dữ liệu không tin cậy, hợp đồng đó cần quy định rõ độ dài, kiểu dữ liệu, phạm vi giá trị và độ chính xác số. Nếu các giới hạn này mơ hồ hoặc chỉ được kiểm tra ở giao diện, dữ liệu sai định dạng, quá lớn hoặc vượt khả năng biểu diễn có thể đi sâu vào hệ thống, gây lỗi xử lý, sai lệch nghiệp vụ, tiêu thụ tài nguyên quá mức hoặc làm hỏng dữ liệu lưu trữ.

Sau bài học này, bạn có thể:

- Đặt giới hạn độ dài phù hợp với đơn vị đo, định dạng và khả năng lưu trữ.
- Kiểm tra kiểu dữ liệu bằng cách phân tích nghiêm ngặt, tránh ép kiểu hoặc chấp nhận một phần chuỗi.
- Xác định và kiểm tra cận dưới, cận trên cùng các điều kiện nghiệp vụ liên quan.
- Phân biệt precision và scale, xử lý số thập phân mà không gây sai lệch do số dấu phẩy động.
- Thiết kế kiểm thử cho giá trị biên, dữ liệu Unicode, dữ liệu tràn số và đầu vào không hợp lệ.

## 1. Vì sao phải kiểm tra cả bốn thuộc tính

Một giá trị có thể đúng kiểu nhưng quá dài, đúng độ dài nhưng sai miền giá trị, hoặc nằm trong phạm vi nhưng có nhiều chữ số thập phân hơn hệ thống hỗ trợ. Mỗi thuộc tính bảo vệ một giới hạn khác nhau.

| Thuộc tính | Hợp đồng cần xác định | Lỗi có thể xảy ra nếu bỏ qua |
| --- | --- | --- |
| Độ dài | Số byte, ký tự, phần tử hoặc độ sâu tối đa | Từ chối khi lưu, cắt cụt dữ liệu, tiêu thụ bộ nhớ hoặc CPU quá mức |
| Kiểu | Chuỗi, số nguyên, số thập phân, boolean, ngày giờ, mảng hay đối tượng | Ép kiểu sai, dữ liệu mơ hồ, lỗi parser hoặc sai logic |
| Phạm vi | Cận dưới, cận trên và điều kiện quan hệ | Số âm ngoài dự kiến, vượt hạn mức, ngày không hợp lệ hoặc cấp quyền sai |
| Precision | Số chữ số có nghĩa và số chữ số phần thập phân được hỗ trợ | Làm tròn âm thầm, mất độ chính xác, sai số tiền hoặc lỗi ghi database |

Hãy thực hiện kiểm tra ở phía máy chủ tại ranh giới tiếp nhận dữ liệu. Kiểm tra trên trình duyệt giúp người dùng sửa lỗi sớm nhưng có thể bị bỏ qua hoặc thay đổi. API, tác vụ nền, tệp nhập và hệ thống tích hợp cũng phải tuân theo cùng hợp đồng. Cơ sở dữ liệu nên có kiểu cột, giới hạn và constraint phù hợp làm lớp bảo vệ bổ sung.

Validation trả lời câu hỏi “giá trị có hợp lệ theo nghiệp vụ không?”. Nó không thay thế parameterized query, output encoding, kiểm soát quyền hoặc sanitization theo định dạng. Một chuỗi hợp lệ về độ dài vẫn có thể chứa nội dung nguy hiểm nếu sau đó được đưa vào HTML, SQL hoặc shell sai cách.

## 2. Kiểm tra độ dài

### 2.1. Chọn đúng đơn vị đo

“Độ dài” có thể mang nhiều nghĩa. Trước khi đặt `minLength` hoặc `maxLength`, hãy xác định hợp đồng đang đo gì:

- **Byte:** số byte sau khi mã hóa, thường cần cho giới hạn request, giao thức, bộ đệm hoặc cột lưu trữ theo byte.
- **Code point Unicode:** số điểm mã trong chuỗi Unicode. Đây thường là thước đo hợp lý cho giới hạn nội dung văn bản ở tầng ứng dụng.
- **Grapheme cluster:** số ký tự người dùng cảm nhận được. Một ký tự hiển thị có thể gồm nhiều code point, chẳng hạn chữ cái kết hợp dấu.
- **Phần tử:** số mục trong mảng, danh sách hoặc tập dữ liệu.
- **Độ sâu và kích thước cấu trúc:** số tầng lồng nhau, số thuộc tính hoặc tổng số nút trong JSON/XML.

Các ngôn ngữ lập trình có thể đếm chuỗi theo byte, code unit UTF-16 hoặc code point. Vì vậy, không nên mặc định rằng thuộc tính `.length` của mọi ngôn ngữ đều đếm số ký tự mà người dùng nhìn thấy. Ví dụ, emoji có thể chiếm nhiều byte UTF-8 và nhiều code unit UTF-16, trong khi người dùng nhìn thấy một biểu tượng.

Hãy kiểm tra nhiều giới hạn nếu hệ thống cần chúng. Một trường tên có thể giới hạn 80 grapheme cluster để phù hợp giao diện, đồng thời giới hạn số byte UTF-8 để phù hợp database. Một request cần giới hạn tổng số byte trước khi parse để tránh phải cấp phát bộ nhớ cho nội dung quá lớn.

### 2.2. Quy định cách xử lý khoảng trắng và Unicode

Không tự động cắt khoảng trắng hoặc chuẩn hóa văn bản nếu hợp đồng nghiệp vụ chưa quy định. Với trường định danh, có thể trim khoảng trắng đầu/cuối hoặc chuẩn hóa Unicode trước khi kiểm tra, nhưng cần áp dụng cùng quy tắc khi so sánh và lưu trữ. Với nội dung bài viết hoặc mật khẩu, việc trim hay chuẩn hóa ngoài ý muốn có thể làm thay đổi nội dung người dùng nhập.

Nếu hệ thống dùng chuẩn hóa Unicode, hãy chọn dạng chuẩn phù hợp, thường là NFC cho văn bản cần so sánh nhất quán. Sau chuẩn hóa, kiểm tra lại độ dài vì số code point hoặc số byte có thể thay đổi. Không dùng việc chuẩn hóa như một biện pháp bảo mật độc lập.

### 2.3. Giới hạn trước khi xử lý tốn tài nguyên

Đặt giới hạn kích thước request ở gateway hoặc web server và kiểm tra lại ở ứng dụng. Với dữ liệu cấu trúc, giới hạn cả số phần tử, độ sâu lồng nhau, độ dài tên thuộc tính và tổng kích thước sau giải nén nếu có. Một JSON nhỏ theo số byte vẫn có thể tạo cấu trúc lồng sâu khiến parser hoặc logic đệ quy tốn nhiều tài nguyên.

Không đợi đến lúc ghi database mới phát hiện trường quá dài. Một số hệ quản trị hoặc cấu hình có thể từ chối, cảnh báo hoặc cắt cụt dữ liệu; hành vi đó không nên được dùng làm validation của ứng dụng. Hãy trả lỗi rõ ràng thay vì âm thầm cắt chuỗi, vì cắt cụt có thể làm hai định danh khác nhau trở thành cùng một giá trị hoặc làm sai nội dung pháp lý/nghiệp vụ.

Ví dụ hợp đồng cho trường `displayName`:

```text
displayName:
  required: true
  type: string
  trim: according to product policy
  normalization: NFC
  minGraphemes: 1
  maxGraphemes: 80
  maxUtf8Bytes: 240
```

Các con số trên chỉ là ví dụ. Giới hạn thực tế phải dựa vào yêu cầu sản phẩm, cách hiển thị, giới hạn database và các hệ thống nhận dữ liệu tiếp theo.

## 3. Kiểm tra kiểu dữ liệu

### 3.1. Phân biệt kiểu JSON và kiểu chuỗi trong biểu mẫu

JSON có các kiểu string, number, boolean, null, array và object. Một API có thể yêu cầu `quantity` là số nguyên JSON, trong khi biểu mẫu HTML thường gửi giá trị trường dưới dạng chuỗi. Hãy xác định rõ kiểu ở từng giao thức và chỉ chuyển đổi theo quy tắc đã công bố.

Ví dụ, nếu API yêu cầu số nguyên, các giá trị sau không nên bị coi là tương đương một cách tùy tiện:

```json
[
  { "quantity": 12 },
  { "quantity": "12" },
  { "quantity": 12.5 },
  { "quantity": true },
  { "quantity": null }
]
```

Trường hợp đầu là số nguyên JSON. Trường hợp thứ hai là chuỗi. Trường hợp thứ ba là số không nguyên. Boolean và null cũng là các kiểu riêng. Nếu API muốn chấp nhận chuỗi số từ biểu mẫu, hãy định nghĩa một bước parse rõ ràng rồi xác nhận toàn bộ chuỗi hợp lệ.

### 3.2. Parse nghiêm ngặt, không ép kiểu mơ hồ

Tránh các hàm parse chấp nhận một phần đầu vào hoặc tự chuyển đổi giá trị ngoài hợp đồng. Chẳng hạn, một hàm kiểu `parseInt("12abc")` trong một số môi trường có thể trả về `12`; điều đó khiến dữ liệu sai định dạng lọt qua. Cũng không nên coi chuỗi rỗng, `false`, `null` và trường bị thiếu là cùng một giá trị mặc định nếu nghiệp vụ phân biệt chúng.

Một quy trình parse an toàn:

1. Kiểm tra trường có hiện diện và có đúng kiểu giao thức yêu cầu không.
2. Nếu đầu vào là chuỗi số, xác nhận toàn bộ chuỗi khớp định dạng được chấp nhận, bao gồm dấu âm, dấu thập phân và quy tắc dấu phân cách.
3. Chuyển đổi bằng parser có kiểm tra lỗi và giới hạn biểu diễn.
4. Kiểm tra phạm vi sau khi chuyển đổi.
5. Chỉ dùng giá trị đã được xác nhận trong logic nghiệp vụ.

Không tự động chấp nhận dấu phân cách hàng nghìn, dấu thập phân theo locale hoặc ký pháp mũ nếu API không quy định. Ví dụ `1,25`, `1.25`, `1 000` và `1e3` có thể được hiểu khác nhau giữa các locale và thư viện. API nên dùng định dạng bất biến, có tài liệu rõ ràng.

### 3.3. Kiểm tra kiểu cấu trúc và trường bắt buộc

Với object, xác nhận schema, kiểu của từng thuộc tính, trường bắt buộc và chính sách đối với trường không biết. Với array, xác nhận kiểu phần tử và số lượng. Không tin rằng dữ liệu đã parse thành JSON thì nội dung bên trong đã hợp lệ.

Ví dụ, endpoint tạo đơn hàng có thể yêu cầu `items` là mảng từ 1 đến 50 phần tử; mỗi phần tử phải có `productId` là định danh đúng định dạng và `quantity` là số nguyên dương. Cần kiểm tra từng phần tử và quyền mua sản phẩm tương ứng. Chỉ kiểm tra kiểu tổng thể là array sẽ không phát hiện phần tử sai cấu trúc.

Đối với enum hoặc trạng thái, dùng allowlist giá trị đã định nghĩa. Không chuyển một chuỗi bất kỳ thành tên lớp, tên phương thức, tên cột hoặc chế độ xử lý động.

## 4. Kiểm tra phạm vi

### 4.1. Xác định rõ cận dưới và cận trên

Với mỗi trường số, ngày giờ hoặc kích thước, hãy ghi rõ cận dưới và cận trên có bao gồm hay không. `minimum` và `maximum` thường biểu thị hai cận bao gồm; nếu nghiệp vụ yêu cầu giá trị lớn hơn 0 nhưng không được bằng 0, hãy dùng điều kiện lớn hơn nghiêm ngặt.

| Trường | Quy tắc ví dụ | Lưu ý |
| --- | --- | --- |
| `quantity` | Số nguyên từ 1 đến 100 | Không chấp nhận 0, số âm hoặc phần thập phân |
| `discountPercent` | Từ 0 đến 50 | Xác định rõ có cho phép đúng 0 và 50 |
| `pageSize` | Từ 1 đến 100 | Áp dụng mặc định và giới hạn tối đa ở máy chủ |
| `startDate` | Không sau `endDate` | Kiểm tra quan hệ giữa hai trường |
| `fileSize` | Không vượt giới hạn tải lên | Dùng byte, không dựa vào giá trị do client khai báo |

Kiểm tra phạm vi sau khi parse và chuẩn hóa. Không so sánh số dưới dạng chuỗi: thứ tự từ điển của `"100"` và `"20"` khác thứ tự số học. Không dùng phép chuyển đổi có thể tràn số rồi mới so sánh, vì giá trị đã tràn có thể biến thành số nhỏ hoặc âm.

### 4.2. Tránh tràn số và chuyển đổi mất dữ liệu

Parser phải phát hiện giá trị vượt miền biểu diễn của kiểu đích. Ví dụ, một số nguyên lớn hơn giới hạn của kiểu 32-bit không được âm thầm wrap hoặc bị ép thành một giá trị khác. Nếu dữ liệu cần phạm vi lớn hơn, chọn kiểu số phù hợp và xác nhận giới hạn ở mọi tầng: ứng dụng, ORM, database, JSON serializer và hệ thống tích hợp.

Với phép tính trên giá trị đã kiểm tra, hãy xem xét cả nguy cơ tràn trong kết quả trung gian. Hai số đầu vào đều nằm trong phạm vi chưa chắc tổng hoặc tích của chúng nằm trong phạm vi. Có thể kiểm tra giới hạn trước phép tính, dùng kiểu số rộng hơn hoặc dùng phép toán có kiểm tra overflow.

### 4.3. Kiểm tra ngày giờ và quan hệ nghiệp vụ

Ngày giờ cần được parse theo định dạng đã công bố và múi giờ xác định. Không chỉ kiểm tra chuỗi có dạng `YYYY-MM-DD`; cần xác nhận ngày tồn tại trong lịch. Với thời điểm, xác định rõ API nhận UTC, offset hay thời gian địa phương và chuyển về dạng chuẩn trước khi so sánh.

Một số quy tắc không thể kiểm tra bằng từng trường riêng lẻ. Ví dụ, ngày kết thúc không được trước ngày bắt đầu; số lượng đặt hàng không được vượt tồn kho hiện tại; số tiền hoàn không được lớn hơn số tiền đã thanh toán. Kiểm tra các điều kiện liên trường tại máy chủ, trong giao dịch phù hợp nếu dữ liệu có thể thay đổi đồng thời.

## 5. Precision và scale của số thập phân

### 5.1. Hiểu đúng hai khái niệm

Với kiểu thập phân có precision và scale:

- **Precision (p):** tổng số chữ số được biểu diễn.
- **Scale (s):** số chữ số ở bên phải dấu thập phân.

Ví dụ `DECIMAL(7,2)` có tối đa 7 chữ số tổng cộng, trong đó 2 chữ số ở phần thập phân. Vì vậy phần nguyên có tối đa 5 chữ số; miền giá trị dương lớn nhất là `99999.99` và miền âm nhỏ nhất là `-99999.99`.

| Giá trị | Precision cần thiết | Scale | Hợp lệ với `DECIMAL(7,2)`? |
| --- | ---: | ---: | --- |
| `12.34` | 4 | 2 | Có |
| `99999.99` | 7 | 2 | Có |
| `100000.00` | 8 | 2 | Không, vượt precision |
| `12.345` | 5 | 3 | Không, vượt scale nếu không cho làm tròn |
| `0.01` | 2 | 2 | Có |

Hãy đối chiếu hợp đồng API với kiểu cột database. Nếu API cho phép nhiều chữ số hơn cột, dữ liệu có thể bị từ chối hoặc làm tròn ở tầng lưu trữ. Nếu API giới hạn thấp hơn mức nghiệp vụ cần, người dùng có thể mất khả năng nhập giá trị hợp lệ.

### 5.2. Không dùng số dấu phẩy động nhị phân cho phép tính cần chính xác thập phân

Các kiểu `float` và `double` thường lưu số theo biểu diễn dấu phẩy động nhị phân. Nhiều phân số thập phân, ví dụ `0.1`, không có biểu diễn nhị phân hữu hạn chính xác. Vì vậy phép cộng, nhân hoặc so sánh có thể tạo ra sai số rất nhỏ nhưng ảnh hưởng đến điều kiện biên, tiền tệ hoặc đối soát.

Với tiền và đại lượng cần số thập phân chính xác, ưu tiên kiểu decimal/fixed-point hoặc lưu số nguyên theo đơn vị nhỏ nhất đã quy định, chẳng hạn số xu. Khi dùng số nguyên đơn vị nhỏ nhất, phải kiểm tra overflow và xác định quy tắc chuyển đổi/hiển thị. Không chuyển qua `float` giữa các bước.

### 5.3. Quy định rõ cách chấp nhận chữ số thập phân

Hãy quyết định API có chấp nhận số chữ số thập phân vượt scale hay không. Có hai chính sách phổ biến:

- **Từ chối:** nếu trường chỉ cho phép hai chữ số thập phân, đầu vào `12.345` bị từ chối. Chính sách này phù hợp khi người nhập phải chủ động xác nhận độ chính xác.
- **Làm tròn theo quy tắc công bố:** hệ thống làm tròn theo một phương pháp xác định, ví dụ half-up hoặc half-even. Phải thông báo rõ quy tắc và áp dụng nhất quán ở các tầng.

Không để database hoặc thư viện tự làm tròn theo mặc định mà không có chủ đích. Cũng cần xác định `1.2300` có bị từ chối vì có bốn chữ số sau dấu thập phân hay được chấp nhận vì giá trị số tương đương `1.23`. Đây là quyết định về hợp đồng đầu vào: nếu scale được kiểm tra theo cách viết, cần giữ thông tin biểu diễn ban đầu; nếu scale là thuộc tính giá trị, hãy dùng parser decimal và quy tắc so sánh tương ứng.

Đối với API cần số tiền chính xác, có thể truyền số thập phân dưới dạng chuỗi theo định dạng bất biến, sau đó parse bằng thư viện decimal. Cách này tránh mất độ chính xác khi client hoặc runtime xử lý JSON number bằng kiểu dấu phẩy động. Tài liệu API phải nêu rõ định dạng, dấu thập phân, precision, scale và chính sách làm tròn.

### 5.4. Ví dụ kiểm tra số tiền

Giả sử hệ thống nhận `amount` dưới dạng chuỗi thập phân, cho phép từ `0.01` đến `100000.00`, tối đa hai chữ số phần thập phân. Quy trình có thể được mô tả như sau:

```text
if amount is missing or amount is not a string:
    reject("amount must be a decimal string")

if amount does not match the documented decimal format:
    reject("invalid decimal format")

value = parseExactDecimal(amount)
if parsing failed:
    reject("invalid amount")

if value.scale > 2:
    reject("amount supports at most 2 decimal places")

if value < 0.01 or value > 100000.00:
    reject("amount is outside the allowed range")

store value using a fixed-precision decimal column and a parameterized query
```

Đây là pseudocode; `parseExactDecimal` phải là parser decimal có kiểm tra lỗi, không phải phép chuyển đổi sang `float`/`double`. Nếu nghiệp vụ chọn làm tròn thay vì từ chối, thay bước kiểm tra scale bằng quy tắc làm tròn được công bố và kiểm tra lại phạm vi sau khi làm tròn.

## 6. Kết hợp các bước trong một hợp đồng validation

Một thứ tự xử lý thực tế có thể là:

1. **Giới hạn ở tầng giao nhận:** giới hạn kích thước request, số phần tử và độ sâu trước khi xử lý cấu trúc lớn.
2. **Parse cú pháp:** xác nhận JSON/form hoặc định dạng đầu vào đúng cú pháp giao thức.
3. **Chuẩn hóa có chủ đích:** áp dụng Unicode normalization, trim hoặc quy tắc định dạng nếu hợp đồng yêu cầu; không giải mã lặp lại.
4. **Kiểm tra kiểu và cấu trúc:** xác nhận trường, kiểu, enum, trường bắt buộc và kiểu của từng phần tử.
5. **Kiểm tra độ dài:** đo đúng đơn vị và kiểm tra giới hạn sau bước chuẩn hóa liên quan.
6. **Kiểm tra phạm vi và precision:** parse chính xác, phát hiện overflow, kiểm tra cận và scale.
7. **Kiểm tra quy tắc nghiệp vụ và quyền:** xác nhận quan hệ giữa các trường, trạng thái tài nguyên và quyền của người gọi.
8. **Lưu trữ an toàn:** dùng tham số truy vấn, kiểu cột phù hợp và constraint ở database.

Không phải mọi trường đều cần mọi bước. Hợp đồng nên mô tả rõ các bước áp dụng cho từng trường để các endpoint và tác vụ nền không triển khai khác nhau.

Ví dụ hợp đồng ngắn cho API tạo đơn hàng:

| Trường | Kiểu | Giới hạn | Quy tắc bổ sung |
| --- | --- | --- | --- |
| `customerNote` | String | Tối đa 500 code point và 1500 byte UTF-8 | Cho phép xuống dòng theo chính sách; encode khi hiển thị |
| `items` | Array | Từ 1 đến 50 phần tử | Mỗi phần tử phải có schema hợp lệ |
| `items[].quantity` | Integer | Từ 1 đến 100 | Không nhận chuỗi số hoặc số thập phân |
| `shippingMethod` | Enum | Một trong các mã đã định nghĩa | Kiểm tra phương thức còn khả dụng |
| `declaredValue` | Decimal | `DECIMAL(9,2)`, trong miền nghiệp vụ | Parse chính xác; không làm tròn âm thầm |

Các giới hạn trong bảng là ví dụ minh họa. Hệ thống thực tế cần thống nhất chúng với giao diện, API, database và các tích hợp.

## 7. Phản hồi lỗi validation

Trả lỗi có thể giúp client sửa dữ liệu nhưng không nên tiết lộ chi tiết nội bộ. Có thể trả mã lỗi ổn định, tên trường và lý do ngắn như `length_exceeded`, `invalid_type`, `out_of_range` hoặc `precision_exceeded`. Không trả stack trace, câu truy vấn, cấu trúc database hoặc dữ liệu bí mật trong thông báo.

Phân biệt trường bị thiếu, trường có giá trị null và trường có giá trị rỗng nếu hợp đồng có ý nghĩa khác nhau. Không âm thầm thay giá trị sai bằng 0, chuỗi rỗng hoặc mặc định có thể thay đổi quyết định nghiệp vụ. Nếu có giá trị mặc định, hãy quy định rõ khi nào áp dụng và ghi nhận hành vi đó.

Validation thất bại cần dừng xử lý trước khi ghi dữ liệu hoặc thực hiện tác vụ có tác động. Với request có nhiều lỗi, có thể trả danh sách lỗi theo trường, nhưng cần giới hạn số lỗi và kích thước phản hồi để tránh biến cơ chế báo lỗi thành một đường tiêu thụ tài nguyên.

## 8. Kiểm thử các giá trị biên

Đừng chỉ kiểm thử một giá trị hợp lệ điển hình. Với mỗi giới hạn, hãy kiểm tra giá trị ngay dưới, đúng bằng và ngay trên biên. Bổ sung các trường hợp sai kiểu, sai định dạng, tràn số và dữ liệu Unicode.

| Nhóm kiểm thử | Trường hợp cần thử | Kết quả mong đợi |
| --- | --- | --- |
| Độ dài | Rỗng, đúng min, đúng max, vượt max một đơn vị | Chấp nhận đúng biên; từ chối ngoài biên |
| Unicode | Ký tự nhiều byte, dấu kết hợp, emoji, chuỗi sau NFC | Đếm theo đúng đơn vị đã công bố |
| Kích thước | Request quá lớn, mảng quá nhiều phần tử, JSON lồng sâu | Từ chối sớm với giới hạn tài nguyên |
| Kiểu | Số thay cho chuỗi, chuỗi thay cho số, boolean, null, trường thiếu | Xử lý đúng schema; không ép kiểu ngoài hợp đồng |
| Parse số | `12abc`, chuỗi rỗng, dấu thập phân sai, ký pháp mũ không hỗ trợ | Từ chối toàn bộ giá trị sai định dạng |
| Phạm vi | Dưới min, bằng min, bằng max, trên max | Thực thi đúng cận bao gồm/không bao gồm |
| Overflow | Số lớn hơn miền kiểu ứng dụng hoặc database | Từ chối, không wrap hoặc cắt cụt |
| Precision | Đúng scale, vượt scale, vượt tổng precision, giá trị sát biên | Theo đúng chính sách từ chối/làm tròn đã công bố |
| Quan hệ | Ngày kết thúc trước ngày bắt đầu, số lượng vượt tồn kho | Từ chối theo quy tắc liên trường |

Hãy kiểm tra cả đường đi ghi và đọc lại từ database. Xác nhận giá trị sau lưu vẫn giữ nguyên theo hợp đồng, không bị database, ORM hoặc serializer tự cắt cụt hay làm tròn. Kiểm thử các API, tác vụ nền và luồng nhập tệp có thể ghi cùng loại dữ liệu để tránh một đường vào bỏ qua validation.

## 9. Danh sách rà soát khi triển khai

- Hợp đồng đã nêu rõ đơn vị đo độ dài và giới hạn request chưa?
- Có kiểm tra ở máy chủ và giới hạn trước các thao tác tốn tài nguyên chưa?
- Parser có xác nhận toàn bộ đầu vào và phát hiện overflow không?
- Các kiểu JSON, null, trường thiếu và chuỗi rỗng có được phân biệt đúng không?
- Cận dưới, cận trên và điều kiện liên trường đã được định nghĩa rõ chưa?
- Precision, scale, định dạng số và quy tắc làm tròn có thống nhất với database không?
- Có tránh dùng float/double cho giá trị cần độ chính xác thập phân không?
- Dữ liệu không hợp lệ có bị từ chối rõ ràng thay vì bị ép kiểu, cắt cụt hoặc thay bằng mặc định không?
- Bộ kiểm thử có bao gồm giá trị biên, Unicode, overflow, dữ liệu cũ và mọi đường nhập không?

Validation tốt bắt đầu từ một hợp đồng dữ liệu cụ thể. Khi độ dài, kiểu, phạm vi và precision được định nghĩa nhất quán rồi kiểm tra ở phía máy chủ, ứng dụng có thể từ chối dữ liệu không phù hợp trước khi nó ảnh hưởng đến logic nghiệp vụ, tài nguyên hoặc dữ liệu lưu trữ.
