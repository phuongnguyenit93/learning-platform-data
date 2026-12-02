# Kiểm tra giới hạn độ dài, miền giá trị, định dạng và quan hệ giữa các trường

## 1. Validation là một phần của hợp đồng API, không chỉ là kiểm tra dữ liệu đầu vào

Một hệ thống bán hàng gửi yêu cầu giao hàng sang đối tác vận chuyển. Body là JSON hợp lệ, nhưng có thể chứa những dữ liệu không thể sử dụng:

- Tên người nhận dài hàng chục nghìn ký tự trong khi hệ thống in nhãn chỉ hỗ trợ tối đa 80 ký tự.
- Khối lượng là `0`, `-1` hoặc `"1000"` thay vì số nguyên dương tính bằng gram.
- Số điện thoại có ký tự không hợp lệ, hoặc thời điểm giao hàng không có múi giờ.
- Chọn phương thức **giao tận nhà** nhưng không cung cấp địa chỉ.
- Mỗi kiện đều nhẹ hơn giới hạn, nhưng **tổng khối lượng** của các kiện lại vượt mức mà dịch vụ hỗ trợ.

Đây là bốn nhóm kiểm tra cần phân biệt:

1. **Giới hạn độ dài và kích thước:** bao nhiêu ký tự, phần tử, byte hoặc bản ghi được phép?
2. **Miền giá trị:** giá trị nhỏ nhất, lớn nhất, tập giá trị hoặc điều kiện số học nào hợp lệ?
3. **Định dạng:** giá trị có đúng kiểu, cấu trúc, mẫu ký tự và quy ước thời gian/mã định danh không?
4. **Quan hệ giữa các trường:** lựa chọn ở trường A có quyết định trường B bắt buộc, bị cấm hay phải thỏa một ràng buộc với trường C không?

Nếu không mô tả và thực thi các quy tắc này, hai bên có thể trao đổi thông điệp thành công qua HTTP nhưng vẫn xử lý khác nhau về **ý nghĩa dữ liệu**. Trong mô-đun nền tảng API tích hợp, validation là một phần của **hợp đồng cú pháp, ngữ nghĩa và hành vi**: bên gọi phải biết request hợp lệ là gì, còn bên cung cấp phải từ chối request không hợp lệ theo cách nhất quán, an toàn và có thể kiểm thử.

| Nhóm kiểm tra | Ví dụ hợp lệ | Ví dụ không hợp lệ | Hậu quả nếu bỏ qua |
| --- | --- | --- | --- |
| Độ dài | Tên có 1–80 ký tự | Tên 81 ký tự; mảng quá 10 kiện | Dữ liệu bị cắt, lỗi lưu trữ, tải xử lý quá lớn |
| Miền giá trị | Khối lượng 1–30.000 gram/kiện | 0, -5, 30.001 hoặc số ngoài giới hạn | Tính phí sai, trạng thái không có nghĩa |
| Định dạng | `+84901234567`; thời gian RFC 3339 | `090-ABC`; ngày 30/02 | Hai hệ thống phân tích giá trị khác nhau |
| Quan hệ trường | Giao tận nhà có địa chỉ | Chọn giao tận nhà nhưng chỉ có mã điểm nhận | Request mâu thuẫn, không thể thực hiện đúng |

**Nguyên tắc:** request vượt qua JSON Schema chưa chắc có quyền thực hiện hoặc còn phù hợp với trạng thái hiện tại của hệ thống. Cần tách kiểm tra cấu trúc khỏi kiểm tra nghiệp vụ và phân quyền.

## 2. Một hợp đồng API mẫu xuyên suốt bài

Giả sử API tiếp nhận yêu cầu giao hàng qua `POST /v1/shipment-requests`. Trong ví dụ học tập này, client chọn một trong hai phương thức:

- `HOME_DELIVERY`: giao tới địa chỉ khách hàng.
- `PICKUP`: người nhận đến điểm lấy hàng có mã định danh.

Ví dụ yêu cầu giao tận nhà:

```http
POST /v1/shipment-requests HTTP/1.1
Host: shipping.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json
Idempotency-Key: shipment-ORD-5831-v1

{
  "orderId": "ORD-5831",
  "fulfillmentMethod": "HOME_DELIVERY",
  "recipient": {
    "name": "Nguyễn An",
    "phone": "+84901234567"
  },
  "packages": [
    {"weightGrams": 1200},
    {"weightGrams": 800}
  ],
  "deliveryAddress": {
    "line1": "12 Nguyễn Trãi",
    "city": "Hồ Chí Minh",
    "countryCode": "VN",
    "postalCode": "700000"
  },
  "readyAt": "2026-12-01T09:00:00+07:00",
  "deliverBefore": "2026-12-02T18:00:00+07:00"
}
```

Các tên tài nguyên, trạng thái, giới hạn và thời điểm trong bài **chỉ là hợp đồng minh họa**, không đại diện cho một dịch vụ giao vận đang hoạt động. Miền `example.test` là tên dùng cho ví dụ.

### 2.1. Quy tắc cấu trúc của request

| Đường dẫn JSON | Kiểu | Bắt buộc | Ràng buộc minh họa |
| --- | --- | --- | --- |
| `orderId` | `string` | Có | `ORD-` theo sau bởi 4–12 chữ hoa hoặc chữ số |
| `fulfillmentMethod` | `string` | Có | Chỉ `HOME_DELIVERY` hoặc `PICKUP` |
| `recipient` | `object` | Có | Có `name` và `phone` |
| `recipient.name` | `string` | Có | 1–80 ký tự theo cách đếm của JSON Schema |
| `recipient.phone` | `string` | Có | Bắt đầu `+`, tổng 2–15 chữ số sau dấu cộng theo mẫu E.164-like |
| `packages` | `array` | Có | 1–10 kiện |
| `packages[i].weightGrams` | `integer` | Có trong từng kiện | 1–30.000 gram |
| `deliveryAddress` | `object` | Có nếu `HOME_DELIVERY` | `line1` 1–160, `city` 1–80, `countryCode` hai chữ hoa; `postalCode` tùy chọn 1–16 |
| `pickupPointId` | `string` | Có nếu `PICKUP` | `PUP-` và 4–12 ký tự chữ hoa hoặc số |
| `readyAt` | `string` | Có | Chuỗi ngày giờ RFC 3339 có thông tin offset |
| `deliverBefore` | `string` | Không | Nếu có, cũng phải là RFC 3339 date-time |

Ví dụ đặt thêm những **quy tắc liên trường và nghiệp vụ**:

- `HOME_DELIVERY` **bắt buộc** có `deliveryAddress` và **không được gửi** `pickupPointId`.
- `PICKUP` **bắt buộc** có `pickupPointId` và **không được gửi** `deliveryAddress`.
- Tổng `weightGrams` của tất cả kiện **không vượt 50.000 gram**, dù mỗi kiện riêng lẻ có thể tới 30.000 gram.
- `recipient.name` sau khi áp dụng chính sách chuẩn hóa của ứng dụng **không được chỉ gồm khoảng trắng**.
- `readyAt` không được trước thời điểm server đánh giá và không được xa hơn 7 ngày; `deliverBefore`, nếu có, phải **sau** `readyAt` và không quá 14 ngày sau `readyAt`.
- Bên gọi phải có quyền tạo yêu cầu giao cho `orderId`; đơn phải ở trạng thái được phép tạo giao hàng.

Một số quy tắc thuộc JSON Schema, một số **phải kiểm tra bằng logic ứng dụng** hoặc qua dịch vụ nghiệp vụ. Không nên cố ép mọi điều kiện có trạng thái hoặc thời gian động vào một regex.

## 3. Kiểm tra giới hạn độ dài: chọn đúng đơn vị đo

“Tối đa 80 ký tự” nghe đơn giản nhưng có nhiều cách đếm:

- **Byte UTF-8:** kích thước khi mã hóa để truyền hoặc lưu trữ.
- **Unicode code point:** đơn vị mà JSON Schema dùng cho `minLength`/`maxLength`; không đồng nghĩa số byte.
- **Grapheme cluster (ký tự người dùng nhìn thấy):** ví dụ một emoji gồm nhiều code point có thể hiển thị như một ký tự.
- **Code unit trong runtime:** ví dụ `String.length` của JavaScript đếm UTF-16 code unit, không phải luôn đếm Unicode code point.

Trong JSON Schema, `minLength` và `maxLength` đếm số ký tự Unicode theo ngữ nghĩa của đặc tả. Một ký tự tiếng Việt có dấu hoặc emoji có thể có số byte, code unit và grapheme cluster khác nhau. Nếu hợp đồng yêu cầu “80 ký tự hiển thị” thì cần định nghĩa cách đo phù hợp; **không thể tự coi giới hạn JSON Schema là giới hạn độ rộng hiển thị trên nhãn**.

### 3.1. Kiểm tra các biên của tên người nhận

Với `recipient.name` có `minLength: 1`, `maxLength: 80`:

| Dữ liệu | Kết quả theo schema | Cần xét thêm |
| --- | --- | --- |
| Trường không có | Không hợp lệ | `name` nằm trong `required` |
| `null` | Không hợp lệ | Không phải `string` |
| `""` | Không hợp lệ | Dưới độ dài tối thiểu |
| `"A"` | Hợp lệ | Biên dưới một code point |
| Chuỗi 80 code point | Hợp lệ | Biên trên |
| Chuỗi 81 code point | Không hợp lệ | Vượt `maxLength` |
| `"   "` | Hợp lệ về độ dài | **Sai quy tắc nghiệp vụ** nếu cấm chỉ khoảng trắng |
| Chuỗi Unicode có dấu tổ hợp | Tùy số code point | Cần thống nhất quy tắc chuẩn hóa nếu muốn so sánh nhất quán |

Ví dụ với JavaScript:

```javascript
const name = "😀";
console.log(name.length);             // 2 UTF-16 code unit
console.log([...name].length);        // 1 Unicode code point
console.log(new TextEncoder().encode(name).length); // 4 byte UTF-8
```

Các công cụ trên minh họa đơn vị đo, **không phải một validator JSON Schema đầy đủ**. Trong môi trường đa ngôn ngữ, nên dùng thư viện schema phù hợp và thống nhất chính sách Unicode; khi cần giới hạn số grapheme cluster, dùng cơ chế tách grapheme thích hợp, không tự cắt chuỗi theo byte.

### 3.2. Giới hạn độ dài khác giới hạn kích thước HTTP

Schema có thể giới hạn `name` ở 80 code point và `packages` ở 10 phần tử, nhưng request vẫn có thể rất lớn do dữ liệu lặp, trường bất thường hoặc nesting nếu thiết kế không ràng buộc. API nên có **giới hạn số byte của body**, số mức lồng, thời gian parse và tài nguyên dành cho mỗi request. Request vượt giới hạn nội dung có thể được trả `413 Content Too Large` theo chính sách.

**Không nên xử lý dữ liệu quá lớn rồi mới kiểm tra tổng kích thước**: chi phí parse đã phát sinh. Kiểm soát ở gateway/server và giới hạn schema bổ sung cho nhau.

## 4. Kiểm tra miền giá trị: kiểu đúng chưa đủ

`weightGrams` là số nguyên từ 1 đến 30.000, tính cả hai đầu:

```json
{
  "type": "integer",
  "minimum": 1,
  "maximum": 30000
}
```

Những trường hợp cần kiểm thử:

| Giá trị gửi | Hợp lệ schema? | Giải thích |
| --- | --- | --- |
| `-1` | Không | Nhỏ hơn mức tối thiểu |
| `0` | Không | Ngoài miền số dương |
| `1` | Có | **Biên dưới** |
| `2` | Có | Ngay trên biên dưới |
| `29999` | Có | Ngay dưới biên trên |
| `30000` | Có | **Biên trên** |
| `30001` | Không | Lớn hơn mức tối đa |
| `1500.5` | Không | Giá trị không nguyên |
| `"1500"` | Không | `string`, không phải `integer` |
| `null` | Không | Không phải `integer` |

**Chi tiết:** `integer` trong JSON Schema biểu thị số có giá trị toán học nguyên; `1.0` hoặc `1e0` có thể được validator xem là nguyên theo ngữ nghĩa này. Không nên tự cấm cách viết số hợp lệ chỉ dựa vào dấu thập phân trong JSON nếu hợp đồng không yêu cầu. Khi thiết kế số lớn, còn phải chú ý giới hạn độ chính xác của runtime nhận dữ liệu.

### 4.1. Miền giá trị dạng enum

`fulfillmentMethod` chỉ nhận:

```json
{
  "type": "string",
  "enum": ["HOME_DELIVERY", "PICKUP"]
}
```

Các giá trị `"pickup"`, `"PICK-UP"`, `""` hoặc `null` không khớp enum. Server không nên tự đổi chữ hoa/thường hoặc đoán từ đồng nghĩa nếu hợp đồng yêu cầu các giá trị cố định. Với response, việc thêm một giá trị enum mới cũng có thể ảnh hưởng client cũ đang xử lý enum như tập đóng.

### 4.2. Đừng nhầm giới hạn trường với giới hạn tổng hợp

Một request có hai kiện, mỗi kiện 30.000 gram, **đều hợp lệ theo giới hạn từng kiện**; nhưng tổng là 60.000 gram, vượt quy tắc 50.000 gram của dịch vụ. Đây là **ràng buộc tổng hợp giữa nhiều phần tử**, không thể kết luận từ `maximum` của từng phần tử.

Tương tự, một API chuyển tiền có thể giới hạn mỗi giao dịch ở 10 triệu nhưng còn phải kiểm tra tổng giao dịch trong ngày; một API bán hàng có thể giới hạn mỗi dòng là 100 sản phẩm nhưng tổng đơn không quá 300. **Cần đặt tên từng mức giới hạn và phân biệt kiểm tra cấu trúc với trạng thái nghiệp vụ động.**

## 5. Kiểm tra định dạng: pattern, date-time và định danh

Một giá trị có kiểu `string` chưa chắc đúng định dạng. JSON Schema có keyword `pattern` cho biểu thức chính quy, và `format` cho các kiểu chuỗi được mô tả như ngày giờ, email, URI.

### 5.1. Pattern giúp kiểm tra hình dạng, không chứng minh giá trị tồn tại

Ví dụ với mã đơn:

```json
{
  "type": "string",
  "pattern": "^ORD-[A-Z0-9]{4,12}$"
}
```

| Dữ liệu | Kết quả pattern | Lý do |
| --- | --- | --- |
| `ORD-5831` | Đúng | 4 chữ số sau tiền tố |
| `ORD-ABC123` | Đúng | Chữ hoa và số hợp lệ |
| `ORD-123` | Sai | Chỉ có 3 ký tự hậu tố |
| `ORD-ABC1234567890` | Sai | Quá 12 ký tự hậu tố |
| `ord-5831` | Sai | Sai chữ hoa |
| `ORD-58_1` | Sai | Dấu gạch dưới không thuộc tập |

Ngay cả `ORD-5831` đúng pattern cũng có thể không tồn tại trong hệ thống; kiểm tra tồn tại, trạng thái và quyền là **một bước riêng**.

### 5.2. Số điện thoại cần nhiều lớp xác minh

Pattern minh họa:

```json
{
  "type": "string",
  "pattern": "^\\+[1-9][0-9]{1,14}$"
}
```

Pattern này yêu cầu `+`, chữ số đầu khác 0 và tổng 2–15 chữ số phía sau. Nó mô phỏng **hình dạng quốc tế kiểu E.164**, nhưng **không xác nhận** mã quốc gia, độ dài thực tế của từng vùng hay số đang hoạt động. Muốn xác thực số điện thoại thật, có thể dùng thư viện metadata quốc gia và quy trình xác minh quyền sở hữu số khi nghiệp vụ yêu cầu.

| Chuỗi | Hợp lệ theo pattern minh họa? |
| --- | --- |
| `+84901234567` | Có |
| `0901234567` | Không, thiếu tiền tố `+` và mã quốc gia |
| `+084901234567` | Không, bắt đầu bằng 0 sau `+` |
| `+84 901234567` | Không, chứa khoảng trắng |
| `+84-901234567` | Không, chứa dấu nối |
| `+999999999999999` | Có thể đúng pattern nhưng **không bảo đảm số điện thoại thật** |

Không nên dùng kiểu số JSON cho số điện thoại, mã bưu chính hay ID: những giá trị này có thể chứa `+`, số 0 ở đầu hoặc dài quá khả năng biểu diễn an toàn.

### 5.3. Ngày giờ phải có quy tắc múi giờ và thứ tự

`readyAt` và `deliverBefore` dùng chuỗi theo **RFC 3339**, ví dụ:

```json
{
  "readyAt": "2026-12-01T09:00:00+07:00",
  "deliverBefore": "2026-12-02T18:00:00+07:00"
}
```

Ví dụ `2026-02-30T10:00:00Z` không phải ngày tồn tại; `2026-12-01T09:00:00` thiếu offset theo quy tắc hợp đồng này. Hai chuỗi dùng offset khác nhau vẫn có thể cùng chỉ **một thời điểm**. Vì vậy, so sánh “sau/trước” phải dựa trên **instant đã parse và chuẩn hóa**, không so chuỗi theo thứ tự chữ cái.

**Cẩn thận với `format` trong JSON Schema:** Draft 2020-12 có tách biệt `format` làm annotation và format assertion. Một validator có thể **không từ chối** ngày sai nếu chỉ xử lý `format` như annotation. API phải kiểm tra cấu hình validator hoặc thực hiện kiểm tra thời gian bổ sung nếu điều này là bắt buộc trong hợp đồng.

Đối với thời gian động như “`readyAt` phải nằm trong 7 ngày tới tính từ đồng hồ server”, JSON Schema thông thường không thể tự biết `now`; cần kiểm tra phía ứng dụng với đồng hồ tin cậy và ghi quy tắc chính xác.

### 5.4. Mã quốc gia và mã bưu chính

Pattern `^[A-Z]{2}$` kiểm tra `countryCode` có **hai chữ cái viết hoa**, nhưng không chứng minh đó là mã quốc gia được dịch vụ hỗ trợ. Chọn `ZZ` vẫn vượt qua pattern; kiểm tra tập mã quốc gia được chấp nhận là bước riêng.

Không áp dụng một regex mã bưu chính toàn cầu cho mọi quốc gia. Có quốc gia không dùng mã bưu chính trong mọi địa chỉ, có nước dùng chữ, có nước cần giữ số 0 đầu. Nếu API giao nhiều quốc gia, quy tắc `postalCode` có thể **phụ thuộc `countryCode`**; phải mô tả và kiểm thử từng trường hợp hỗ trợ.

## 6. Kiểm tra quan hệ giữa các trường

Đây là nhóm khó hơn vì **mỗi trường riêng lẻ có thể hợp lệ nhưng cả request lại mâu thuẫn**.

### 6.1. Trường bắt buộc hoặc bị cấm theo lựa chọn

Với `fulfillmentMethod`:

| Phương thức | `deliveryAddress` | `pickupPointId` | Hợp lệ? |
| --- | --- | --- | --- |
| `HOME_DELIVERY` | Có và đúng schema | Không có | Có |
| `HOME_DELIVERY` | Không có | Không có | Không: thiếu địa chỉ |
| `HOME_DELIVERY` | Có | Có | Không: thông tin điểm nhận không được phép |
| `PICKUP` | Không có | Có và đúng pattern | Có |
| `PICKUP` | Có | Có | Không: hai phương án mâu thuẫn |
| `PICKUP` | Không có | Không có | Không: thiếu điểm nhận |

Ví dụ **hợp lệ cho `PICKUP`**:

```json
{
  "orderId": "ORD-5831",
  "fulfillmentMethod": "PICKUP",
  "recipient": {"name": "Nguyễn An", "phone": "+84901234567"},
  "packages": [{"weightGrams": 1200}],
  "pickupPointId": "PUP-HCM01",
  "readyAt": "2026-12-01T09:00:00+07:00"
}
```

Ví dụ **không hợp lệ** dù mỗi trường có kiểu đúng:

```json
{
  "orderId": "ORD-5831",
  "fulfillmentMethod": "PICKUP",
  "recipient": {"name": "Nguyễn An", "phone": "+84901234567"},
  "packages": [{"weightGrams": 1200}],
  "pickupPointId": "PUP-HCM01",
  "deliveryAddress": {
    "line1": "12 Nguyễn Trãi",
    "city": "Hồ Chí Minh",
    "countryCode": "VN"
  },
  "readyAt": "2026-12-01T09:00:00+07:00"
}
```

Server không nên âm thầm chọn một trong hai thông tin mâu thuẫn mà không có quy tắc; trả lỗi validation rõ ràng sẽ giúp consumer sửa request.

### 6.2. Quan hệ số học giữa các phần tử

Giả sử:

```json
{
  "packages": [
    {"weightGrams": 30000},
    {"weightGrams": 30000}
  ]
}
```

Mỗi `weightGrams` đạt giới hạn schema 30.000, `packages` có hai phần tử nên đúng miền 1–10; nhưng tổng 60.000 gram vượt giới hạn 50.000 của nghiệp vụ. Với quy tắc này, server phải kiểm tra tổng trên tập dữ liệu đã parse và xác thực, bảo vệ khỏi tràn số ở runtime có kiểu số hữu hạn.

### 6.3. Quan hệ thời gian

Nếu `deliverBefore` xuất hiện, phải thỏa:

\[
\mathrm{readyAt} < \mathrm{deliverBefore} \le \mathrm{readyAt} + 14\ \text{ngày}
\]

và `readyAt` phải nằm trong khoảng từ **thời điểm server kiểm tra** đến 7 ngày sau đó theo chính sách ví dụ. Những kiểm tra này cần so sánh **giá trị thời gian**, không so độ dài chuỗi hay chữ số giờ.

| Trường hợp | Kết quả |
| --- | --- |
| `deliverBefore` sau `readyAt` một giờ | Hợp lệ về quan hệ thời gian |
| `deliverBefore` đúng bằng `readyAt` | Không hợp lệ nếu quy tắc yêu cầu **sau** |
| `deliverBefore` trước `readyAt` | Không hợp lệ |
| `deliverBefore` hơn `readyAt` 15 ngày | Không hợp lệ |
| `readyAt` đã qua khi server nhận request | Không hợp lệ |
| Cả hai trường đúng RFC 3339 nhưng dùng offset khác nhau | Phải chuẩn hóa thành instant rồi so sánh |

### 6.4. Quan hệ phụ thuộc trạng thái và quyền

Ngoài dữ liệu có trong JSON, server còn phải kiểm tra:

- `pickupPointId` có tồn tại, đang hoạt động và hỗ trợ nhận hàng không?
- `orderId` có thuộc tài khoản mà token của caller được phép tạo giao không?
- Đơn đã hủy, đã giao hoặc đã có yêu cầu giao đang hoạt động chưa?
- Thời gian chọn có nằm trong giờ phục vụ tại địa điểm nhận hàng không?

Các điều kiện này **không thể chứng minh chỉ bằng regex hoặc JSON Schema tĩnh**. Chúng phụ thuộc dữ liệu nghiệp vụ, đồng hồ và chính sách quyền; cần phân biệt với lỗi cú pháp để client đưa ra hành động thích hợp.

## 7. JSON Schema kết hợp các ràng buộc cấu trúc

Sau đây là JSON Schema **Draft 2020-12** đầy đủ hơn cho body của API ví dụ. Nó biểu diễn các giới hạn độ dài, miền giá trị, pattern và quy tắc lựa chọn `HOME_DELIVERY`/`PICKUP`. Các điều kiện tổng trọng lượng, so sánh ngày giờ động và quyền vẫn do ứng dụng kiểm tra.

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "CreateShipmentRequest",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "orderId",
    "fulfillmentMethod",
    "recipient",
    "packages",
    "readyAt"
  ],
  "properties": {
    "orderId": {
      "type": "string",
      "pattern": "^ORD-[A-Z0-9]{4,12}$"
    },
    "fulfillmentMethod": {
      "type": "string",
      "enum": ["HOME_DELIVERY", "PICKUP"]
    },
    "recipient": {
      "type": "object",
      "additionalProperties": false,
      "required": ["name", "phone"],
      "properties": {
        "name": {
          "type": "string",
          "minLength": 1,
          "maxLength": 80
        },
        "phone": {
          "type": "string",
          "pattern": "^\\+[1-9][0-9]{1,14}$"
        }
      }
    },
    "packages": {
      "type": "array",
      "minItems": 1,
      "maxItems": 10,
      "items": {
        "type": "object",
        "additionalProperties": false,
        "required": ["weightGrams"],
        "properties": {
          "weightGrams": {
            "type": "integer",
            "minimum": 1,
            "maximum": 30000
          }
        }
      }
    },
    "deliveryAddress": {
      "type": "object",
      "additionalProperties": false,
      "required": ["line1", "city", "countryCode"],
      "properties": {
        "line1": {
          "type": "string",
          "minLength": 1,
          "maxLength": 160
        },
        "city": {
          "type": "string",
          "minLength": 1,
          "maxLength": 80
        },
        "countryCode": {
          "type": "string",
          "pattern": "^[A-Z]{2}$"
        },
        "postalCode": {
          "type": "string",
          "minLength": 1,
          "maxLength": 16
        }
      }
    },
    "pickupPointId": {
      "type": "string",
      "pattern": "^PUP-[A-Z0-9]{4,12}$"
    },
    "readyAt": {
      "type": "string",
      "format": "date-time"
    },
    "deliverBefore": {
      "type": "string",
      "format": "date-time"
    }
  },
  "if": {
    "properties": {
      "fulfillmentMethod": {"const": "HOME_DELIVERY"}
    },
    "required": ["fulfillmentMethod"]
  },
  "then": {
    "required": ["deliveryAddress"],
    "not": {"required": ["pickupPointId"]}
  },
  "else": {
    "required": ["pickupPointId"],
    "not": {"required": ["deliveryAddress"]}
  }
}
```

### 7.1. Giải thích `if`, `then`, `else`

Schema có `required` trên `fulfillmentMethod` và enum giới hạn hai giá trị. Nhánh `if` kiểm tra nếu phương thức là `HOME_DELIVERY`, khi đó nhánh `then` bắt buộc địa chỉ và cấm trường điểm nhận. Nếu không phải `HOME_DELIVERY`, nhánh `else` bắt buộc điểm nhận và cấm địa chỉ.

**Vì sao thêm `required` bên trong `if`?** Nếu một điều kiện chỉ viết `properties`, việc thiếu trường được xét có thể khiến điều kiện đúng một cách rỗng (*vacuously true*); `required` giúp điều kiện diễn tả đúng ý định. Ở schema này top-level cũng yêu cầu trường, nhưng viết rõ trong nhánh điều kiện giúp tránh hiểu nhầm khi tái sử dụng.

**`not` với `required`** có nghĩa “không được có thuộc tính này”, khác với “thuộc tính được gửi là `null`”. Trong schema, `deliveryAddress: null` và `pickupPointId: null` cũng sai kiểu, không phải cách thay thế cho việc bỏ hẳn trường.

### 7.2. JSON Schema chưa đủ cho mọi ràng buộc

| Quy tắc | JSON Schema ví dụ có kiểm tra được? | Cách xử lý đầy đủ |
| --- | --- | --- |
| `name` 1–80 code point | Có | `minLength`/`maxLength` và chính sách Unicode rõ ràng |
| `weightGrams` nguyên 1–30.000 | Có | `type`/`minimum`/`maximum` |
| Chỉ hai phương thức giao | Có | `enum` |
| `HOME_DELIVERY` cần địa chỉ | Có | `if`/`then`/`else` |
| Tổng khối lượng không quá 50.000 | Không bằng các keyword dùng trong schema này | Logic tổng hợp ở ứng dụng |
| Ngày RFC 3339 đúng định dạng | Có điều kiện | Bật format assertion hoặc kiểm tra date-time thực sự |
| `deliverBefore > readyAt` | Không bằng keyword chuẩn thông thường | Parse thành instant và so sánh phía ứng dụng |
| `readyAt` nằm trong 7 ngày từ hiện tại | Không tĩnh | Dùng đồng hồ server |
| `recipient.name` không chỉ có khoảng trắng | Không ở schema hiện tại | Chính sách trim/normalization được công bố và kiểm tra riêng |
| `orderId` có thật và thuộc quyền caller | Không | Kiểm tra tài nguyên và phân quyền |
| `pickupPointId` đang phục vụ | Không | Kiểm tra trạng thái điểm lấy hàng |

Một công cụ validator có thể thêm **custom keywords**, nhưng khi đó cần quản lý phiên bản và kiểm thử tính nhất quán giữa ngôn ngữ/runtime. Không nên gắn nhãn “JSON Schema chuẩn” cho những quy tắc chỉ một framework tùy biến mới hiểu.

### 7.3. Không tự động cho rằng schema này giống OpenAPI schema mọi phiên bản

Ví dụ trên là JSON Schema Draft 2020-12. Nếu API công bố qua OpenAPI, cần chọn phiên bản và dialect schema được hỗ trợ, đặc biệt vì các phiên bản OpenAPI khác nhau có quan hệ khác nhau với JSON Schema. **Không copy mọi keyword vào một bản OpenAPI cũ rồi mặc định validator sẽ thực thi giống nhau**.

## 8. Quy trình kiểm tra nhiều lớp trên server

Một quy trình ứng dụng dễ kiểm soát gồm nhiều cổng:

```mermaid
flowchart TD
    A["HTTP request từ đối tác"] --> B["Giới hạn body, media type, xác thực sơ bộ"]
    B --> C{"Body giải mã JSON được?"}
    C -->|Không| D["400: JSON không hợp lệ"]
    C -->|Có| E{"Đúng schema và ràng buộc tĩnh?"}
    E -->|Không| F["400/422: lỗi trường"]
    E -->|Có| G{"Ràng buộc liên trường và thời gian hợp lệ?"}
    G -->|Không| H["422: nội dung không thể xử lý theo quy tắc"]
    G -->|Có| I{"Caller có quyền và trạng thái nghiệp vụ phù hợp?"}
    I -->|Không| J["401/403/404/409 tùy nguyên nhân"]
    I -->|Có| K["Thực thi an toàn và ghi trạng thái"]
    K --> L["201 hoặc 202 theo kết quả thực tế"]
```

Sơ đồ mang tính **phân loại logic**. Trình tự kỹ thuật có thể khác: gateway có thể kiểm tra token trước khi đọc body, kiểm tra quota trước khi vào service hoặc từ chối body quá lớn trước khi parse. Điều quan trọng là **không thực hiện tác dụng phụ nghiệp vụ trước khi các điều kiện bảo vệ thiết yếu đã được xác minh**, và giữ được tính nhất quán dưới xử lý đồng thời.

### 8.1. Mã giả thực thi quy tắc liên trường

```text
function validateShipment(request, now):
    violations = []

    // 1. Giả định request đã qua parse và validation schema.
    if request.fulfillmentMethod == "HOME_DELIVERY":
        // Schema đã kiểm tra deliveryAddress có và pickupPointId không có.
        if trimAndNormalize(request.deliveryAddress.line1) is empty:
            add violations("/deliveryAddress/line1", "BLANK_TEXT")

    if trimAndNormalize(request.recipient.name) is empty:
        add violations("/recipient/name", "BLANK_TEXT")

    totalWeight = sum(weightGrams for package in request.packages)
    if totalWeight > 50000:
        add violations("/packages", "TOTAL_WEIGHT_EXCEEDED")

    readyAt = parseRfc3339Instant(request.readyAt)
    if readyAt < now or readyAt > now + 7 days:
        add violations("/readyAt", "READY_AT_OUT_OF_RANGE")

    if request.deliverBefore exists:
        deliverBefore = parseRfc3339Instant(request.deliverBefore)
        if deliverBefore <= readyAt or deliverBefore > readyAt + 14 days:
            add violations("/deliverBefore", "DELIVERY_WINDOW_INVALID")

    return violations
```

Đây là **mã giả**, không thể chạy nguyên văn. Trong code thực tế, phải xử lý **parse thất bại** của date-time bằng lỗi validation thay vì sử dụng một giá trị không hợp lệ; dùng kiểu thời gian có offset/instant rõ và tránh số học tràn; áp dụng quy tắc normalize/trim mà hợp đồng công bố, không tự sửa dữ liệu không được phép.

### 8.2. Kiểm tra sớm, nhưng kiểm tra lại khi trạng thái thay đổi

Giả sử request vượt qua validation, và service đọc được điểm nhận `PUP-HCM01` đang mở. Trước khi ghi yêu cầu giao, điểm nhận bị vô hiệu hóa. Nếu service dựa hoàn toàn vào kết quả kiểm tra trước đó, nó có thể tạo yêu cầu không thực hiện được.

Các bất biến có liên quan trạng thái cần được bảo vệ tại **ranh giới ghi** bằng transaction, điều kiện cập nhật, kiểm tra nguyên tử hoặc cơ chế nhất quán phù hợp. Validation đầu request **không thay thế** bảo vệ race condition và không bảo đảm chính xác một lần khi client retry.

### 8.3. Kiểm tra quan hệ giữa các trường khi cập nhật bằng PUT hoặc PATCH

Trong một API có cập nhật, cần phân biệt **trường vắng mặt trong request tạo mới**, **trường không được nhắc tới trong tài liệu thay đổi** và **trường bị yêu cầu xóa**. Không được áp dụng cơ học quy tắc `required` của toàn bộ tài nguyên cho một body `PATCH` chỉ chứa những trường cần sửa.

Ví dụ một yêu cầu giao đang có `fulfillmentMethod: "HOME_DELIVERY"` và `deliveryAddress`. Nếu nghiệp vụ cho phép đổi sang nhận tại điểm lấy, client có thể gửi JSON Merge Patch:

```http
PATCH /v1/shipment-requests/REQ-7001 HTTP/1.1
Host: shipping.example.test
Authorization: Bearer <access-token>
Content-Type: application/merge-patch+json
If-Match: "req-7001-rev-4"

{
  "fulfillmentMethod": "PICKUP",
  "pickupPointId": "PUP-HCM01",
  "deliveryAddress": null
}
```

Theo **JSON Merge Patch**, thuộc tính không xuất hiện được giữ nguyên, còn `null` ở vị trí này yêu cầu **xóa thuộc tính** `deliveryAddress`. Phía server cần áp dụng patch vào trạng thái hiện tại một cách an toàn, rồi **kiểm tra lại toàn bộ quan hệ**: sau thay đổi chỉ có `pickupPointId`, không còn `deliveryAddress`. Nếu chỉ gửi `{"fulfillmentMethod":"PICKUP"}`, tài nguyên kết quả có thể còn địa chỉ cũ và thiếu điểm nhận, nên không hợp lệ theo hợp đồng ví dụ.

`If-Match` giúp phát hiện khi phiên bản tài nguyên đã đổi: nếu ETag không khớp, response thường là `412 Precondition Failed`. Nếu đơn đã được giao và nghiệp vụ **cấm thay phương thức**, request có thể bị từ chối bằng lỗi trạng thái như `409 Conflict`, ngay cả khi bản ghi kết quả thỏa schema. Điều kiện cập nhật, phân quyền và validation phải được thực thi phù hợp tại điểm ghi.

Với `PUT`, server thường dùng biểu diễn gửi lên để **tạo/thay thế trạng thái tài nguyên đích** theo hợp đồng; việc bỏ một thuộc tính không mặc nhiên có nghĩa “giữ giá trị cũ” như trong Merge Patch. Vì vậy, **schema cho POST, PUT và từng định dạng PATCH có thể khác nhau**, nhưng những bất biến của **trạng thái cuối cùng** vẫn phải được bảo vệ thống nhất.

## 9. Thông báo lỗi qua HTTP và hợp đồng response

Một client tốt cần biết **lỗi nằm ở trường nào**, **quy tắc nào bị vi phạm** và **nên sửa request hay xử lý trạng thái**.

| Tình huống | HTTP status có thể phù hợp | Ý nghĩa |
| --- | --- | --- |
| JSON sai cú pháp | `400 Bad Request` | Không parse được body |
| `Content-Type` không được hỗ trợ | `415 Unsupported Media Type` | Sai định dạng thông điệp gửi |
| Body quá lớn | `413 Content Too Large` | Vượt giới hạn kích thước của server/gateway |
| Thiếu field hoặc sai kiểu/giới hạn schema | `400` hoặc `422 Unprocessable Content` tùy quy ước | Dữ liệu không khớp hợp đồng |
| Trường liên quan mâu thuẫn dù JSON đúng | `422` hoặc `400` theo quy ước | Nội dung không đáp ứng điều kiện xử lý |
| Thiếu xác thực hợp lệ | `401 Unauthorized` | Không đủ thông tin xác thực |
| Không có quyền với đơn | `403 Forbidden` hoặc `404` để không tiết lộ | Ranh giới phân quyền |
| Đơn đã hủy hoặc có yêu cầu giao xung đột | `409 Conflict` | Trạng thái nghiệp vụ không cho phép |
| Quá hạn mức gọi | `429 Too Many Requests` | Cần điều tiết request |
| Phụ thuộc dịch vụ tạm không sẵn sàng | `503 Service Unavailable` | Sự cố vận hành, không phải sai schema |

**Không có quy tắc phổ quát rằng mọi sai schema phải trả 422.** Hợp đồng ví dụ chọn `400` cho lỗi cú pháp/cấu trúc, `422` cho quy tắc liên trường/thời gian, và `409` cho xung đột trạng thái. Những API khác có thể phân chia khác nhưng phải nhất quán, đủ chi tiết và không khiến client đoán theo thông điệp người đọc.

### 9.1. Ví dụ phản hồi chỉ rõ trường lỗi

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/json
X-Request-Id: req-7731

{
  "error": {
    "code": "INPUT_RELATION_INVALID",
    "message": "Các trường dữ liệu không thỏa điều kiện xử lý",
    "requestId": "req-7731",
    "violations": [
      {
        "path": "/pickupPointId",
        "rule": "FORBIDDEN_FOR_HOME_DELIVERY"
      },
      {
        "path": "/deliverBefore",
        "rule": "MUST_BE_AFTER_READY_AT"
      }
    ]
  }
}
```

`path` trong ví dụ có hình dạng **JSON Pointer**, `rule` là mã máy đọc được do API định nghĩa. Đây là **định dạng lỗi minh họa**, không phải chuẩn duy nhất được HTTP yêu cầu. Có thể chọn cấu trúc khác như Problem Details nếu hợp đồng công bố rõ.

Lỗi nên chỉ rõ trường cần sửa, nhưng **không echo toàn bộ số điện thoại, địa chỉ, token hoặc nội dung nhạy cảm** vào response/log. Các trường nhạy cảm còn có thể cần từ chối chung để tránh tiết lộ quyền tồn tại tài nguyên.

### 9.2. Khi nào nên trả nhiều lỗi cùng lúc?

Với các lỗi cấu trúc độc lập như `name` quá dài và `packages` trống, trả một mảng `violations` có thể giúp client sửa nhanh. Với lỗi nghiệp vụ có dữ liệu nhạy cảm hoặc phụ thuộc vào trạng thái, **không nhất thiết phải trả tất cả**: cần xét bảo mật, chi phí truy vấn và độ nhất quán.

Nếu trả nhiều lỗi, phải có giới hạn số lượng, thứ tự/ưu tiên rõ ràng nếu client dựa vào đó, và không để một request cực lớn buộc server xây response lỗi khổng lồ.

## 10. Ma trận kiểm thử: hợp lệ, biên, sai định dạng và sai quan hệ

Mỗi test cần chuẩn bị dữ liệu nền: quyền của caller, trạng thái đơn, điểm nhận còn hoạt động, đồng hồ kiểm thử và giới hạn dịch vụ. Sau đó phân biệt **kết quả schema** với **kết quả toàn hệ thống**.

| Mã | Đầu vào hoặc thay đổi | Kiểm tra mong đợi |
| --- | --- | --- |
| V01 | `HOME_DELIVERY` đủ địa chỉ, một kiện 1.000 gram | Đúng schema và quan hệ; thành công nếu đủ quyền |
| V02 | `PICKUP` có `pickupPointId`, không có địa chỉ | Đúng lựa chọn theo điều kiện |
| B01 | Tên người nhận rỗng `""` | Sai `minLength` |
| B02 | Tên đúng 1 code point | Hợp lệ về độ dài |
| B03 | Tên đúng 80 code point | Hợp lệ ở biên trên |
| B04 | Tên 81 code point | Sai `maxLength` |
| B05 | Tên chỉ có khoảng trắng | Schema có thể pass; sai quy tắc không được trống sau chuẩn hóa |
| B06 | `packages: []` | Sai `minItems` |
| B07 | `packages` có đúng 10 kiện | Hợp lệ về kích thước mảng |
| B08 | `packages` có 11 kiện | Sai `maxItems` |
| B09 | `weightGrams: 0` | Sai miền giá trị |
| B10 | `weightGrams: 1` | Biên dưới hợp lệ |
| B11 | `weightGrams: 30000` | Biên trên hợp lệ |
| B12 | `weightGrams: 30001` | Sai miền giá trị |
| T01 | `weightGrams: "1200"` | Sai kiểu dữ liệu |
| T02 | `phone: "0901234567"` | Sai pattern quốc tế của hợp đồng ví dụ |
| T03 | `orderId: "ord-5831"` | Sai pattern |
| T04 | `readyAt: "2026-02-30T10:00:00Z"` | Ngày sai; phải bị từ chối nếu format là bắt buộc |
| T05 | `countryCode: "vn"` | Sai pattern hai chữ hoa |
| R01 | `HOME_DELIVERY` thiếu địa chỉ | Sai nhánh `then` |
| R02 | `HOME_DELIVERY` có thêm `pickupPointId` | Trường bị cấm bởi `not` |
| R03 | `PICKUP` thiếu `pickupPointId` | Sai nhánh `else` |
| R04 | `PICKUP` có cả địa chỉ và điểm nhận | Sai quan hệ các trường |
| R05 | Hai kiện, mỗi kiện 30.000 gram | Schema pass nhưng tổng 60.000 > 50.000 |
| R06 | `deliverBefore = readyAt` | Sai quy tắc thời gian |
| R07 | `deliverBefore` sau `readyAt` 15 ngày | Sai giới hạn khoảng thời gian |
| R08 | `readyAt` đã qua | Sai điều kiện thời điểm |
| S01 | Token không có quyền với `orderId` | Lỗi phân quyền, không coi là sai JSON |
| S02 | `pickupPointId` đúng pattern nhưng đã đóng cửa | Lỗi trạng thái/nghiệp vụ |
| S03 | Đơn đã bị hủy | Lỗi trạng thái nghiệp vụ |
| S04 | Cùng ý định bị gửi lại sau timeout | Không tạo hai yêu cầu nếu idempotency được cam kết |

### 10.1. Kiểm thử một thay đổi tại một thời điểm

Với test biên, hãy khởi đầu từ request **hợp lệ đã biết**, chỉ đổi một trường. Ví dụ đang test `weightGrams: 30001` thì không đồng thời làm `phone` sai, nếu không client chỉ thấy một lỗi khác và không chứng minh được kiểm tra maximum hoạt động.

Với test quan hệ trường, cần có cả **ca chấp nhận** và **ca từ chối** cho mỗi nhánh: `HOME_DELIVERY` có địa chỉ hợp lệ, `PICKUP` có điểm nhận hợp lệ, rồi mới test tổ hợp cấm. Cũng cần ca thời gian cùng instant nhưng offset khác để phát hiện code so sánh chuỗi.

### 10.2. Kiểm thử lỗi và tác dụng phụ

Chỉ assert server trả `400` hoặc `422` chưa đủ. Nếu API cam kết “request bị từ chối không tạo shipment request”, phải kiểm tra **không có tài nguyên mới**, không trừ tồn kho, không phát hành sự kiện nghiệp vụ nhầm và idempotency key không bị xử lý sai. Log/audit kỹ thuật vẫn có thể được ghi cho request bị từ chối.

### 10.3. Sinh test theo bảng

```text
base = request HOME_DELIVERY hợp lệ, có quyền, đồng hồ cố định

tests = [
    {path: "/recipient/name", value: "", expect: "minLength"},
    {path: "/recipient/name", value: repeat("x", 81), expect: "maxLength"},
    {path: "/packages/0/weightGrams", value: 0, expect: "minimum"},
    {path: "/packages/0/weightGrams", value: 30001, expect: "maximum"},
    {path: "/recipient/phone", value: "0901234567", expect: "pattern"}
]

for case in tests:
    body = deepCopy(base)
    setJsonPointer(body, case.path, case.value)
    response = callValidationEndpoint(body)
    assert response.error.violations contains rule case.expect
    assert no unintended business side effect
```

Đây là **mã giả**, không chạy nguyên văn. Trong hệ thống thật, validation phải được kiểm thử bằng thư viện/schema thực tế và cả endpoint HTTP; đồng hồ, dữ liệu điểm nhận, quyền, quota và trạng thái đơn cần được cố định hoặc mô phỏng để test không chập chờn.

## 11. Bảo mật và độ tin cậy khi kiểm tra đầu vào

Validation là một lớp bảo vệ cần thiết, nhưng không thay thế các kiểm soát còn lại:

### 11.1. Không tin dữ liệu từ client để xác định quyền

Client có thể gửi `orderId` đúng pattern nhưng trỏ tới đơn của tài khoản khác. Server cần xác thực và **kiểm tra quyền trên chính đơn**; không cho phép tạo yêu cầu giao chỉ vì dữ liệu đúng schema. Tương tự, `pickupPointId` đúng mẫu nhưng không nằm trong khu vực phục vụ vẫn có thể bị từ chối.

### 11.2. Ngăn chi phí xử lý bất cân xứng

Kiểm tra giới hạn body, số phần tử, độ dài, nesting và timeout giúp tránh request quá lớn. Các regex dùng để validate nên được thiết kế để tránh backtracking tốn kém với đầu vào không tin cậy. Dùng thư viện parse/validation an toàn, giới hạn số lỗi trả về và hạn chế log payload nhạy cảm.

### 11.3. Validation không thay thế bảo vệ injection

Ngay cả một chuỗi đúng `minLength`/`maxLength` và không chứa ký tự bị cấm vẫn không tự an toàn khi đưa vào SQL, shell hoặc HTML. Cần dùng **parameterized query**, API truy cập dữ liệu phù hợp và escaping/encoding đúng ngữ cảnh đầu ra. Không dựa vào regex “chặn ký tự nguy hiểm” như biện pháp bảo vệ duy nhất.

### 11.4. Phân biệt retryable và lỗi không thể tự sửa

Một request nhận `400` vì `weightGrams: 0` sẽ không tự hợp lệ khi client gửi lại y nguyên. Ngược lại, `503` khi service phụ thuộc tạm không sẵn sàng là lỗi vận hành có thể cân nhắc retry. Với `POST` tạo tài nguyên, sau timeout **không thể kết luận request chưa được xử lý**; cần cơ chế idempotency/đối chiếu kết quả. Hợp đồng validation phải tương thích với chiến lược retry và mã lỗi của toàn API.

## 12. Tác động của thay đổi validation tới tương thích

Thay một giới hạn có thể là **breaking change** dù URL và schema trường vẫn nhìn tương tự:

| Thay đổi | Tác động đến consumer |
| --- | --- |
| Giảm `name.maxLength` từ 80 còn 60 | Request trước đây hợp lệ có thể bị từ chối |
| Tăng `packages.maxItems` từ 10 lên 20 | Có thể mở rộng phía gửi, nhưng server/consumer nhận kết quả phải chịu tải mới |
| Đổi `weightGrams` thành `weightKg` | Đổi đơn vị/ý nghĩa, phá tương thích nếu không có ánh xạ rõ |
| Bắt đầu yêu cầu `pickupPointId` cho `HOME_DELIVERY` | Thay quan hệ trường, phá client cũ |
| Cho phép `PICKUP` có thêm địa chỉ tùy chọn | Nới điều kiện; vẫn cần thống nhất trường nào có ý nghĩa |
| Đổi quy tắc `postalCode` theo quốc gia | Có thể khiến địa chỉ trước đây hợp lệ trở thành không hợp lệ |
| Bật format assertion cho `date-time` vốn trước đó không kiểm tra | Request ngày sai từng được chấp nhận sẽ bị từ chối; cần thông báo sửa client |
| Từ chấp nhận field lạ sang `additionalProperties: false` | Phá các client đang gửi metadata mở rộng |

Nếu cần siết validation vì yêu cầu an toàn, vẫn nên **đánh giá số consumer bị ảnh hưởng, cảnh báo trước và công bố thời hạn chuyển đổi khi có thể**. “Làm dữ liệu sạch hơn” không phải lý do để âm thầm thay đổi một hợp đồng đang được dùng.

### 12.1. Quy tắc phiên bản không chỉ là đường dẫn `/v2`

Khi đổi từ `/v1` sang `/v2`, cần mô tả chính xác cái gì khác: giới hạn, enum, field tùy chọn, quan hệ, lỗi và cách diễn giải. Nếu giữ nguyên `/v1` nhưng siết miền giá trị, đây vẫn có thể là thay đổi hành vi không tương thích. Một hệ thống tích hợp tốt sử dụng kiểm thử hợp đồng và dữ liệu biên để phát hiện cả **khác biệt cú pháp lẫn khác biệt ngữ nghĩa**.

## 13. Bài tập thực hành: nhận diện bốn loại ràng buộc

Một API tích hợp thanh toán giả định nhận:

```json
{
  "paymentReference": "PAY-1042",
  "currency": "VND",
  "amountMinor": 150000,
  "payerEmail": "customer@example.test",
  "refundRequested": false,
  "refundAmountMinor": null
}
```

Giả sử:

- `paymentReference` là chuỗi 8–32 ký tự, mẫu theo tiền tố `PAY-`.
- `currency` chỉ nhận `VND` hoặc `USD`.
- `amountMinor` là số nguyên dương không quá 1.000.000.000.
- `payerEmail` nếu có phải đúng định dạng email theo chính sách ứng dụng.
- Nếu `refundRequested = true` thì `refundAmountMinor` bắt buộc là số nguyên từ 1 tới `amountMinor`; nếu `false` thì trường hoàn tiền không được có giá trị khác `null` hoặc có thể phải vắng mặt, tùy quy tắc bạn lựa chọn và công bố.
- Client chỉ được tạo giao dịch trong tài khoản mà token cho phép; hoàn tiền bị từ chối nếu thanh toán chưa hoàn tất.

Hãy trả lời:

1. Quy tắc nào là **độ dài**, **miền giá trị**, **định dạng** và **quan hệ giữa các trường**?
2. `amountMinor: 0`, `1`, `1000000000` và `1000000001` sẽ được xử lý thế nào?
3. `payerEmail` đúng pattern có chứng minh mailbox tồn tại và người gửi sở hữu nó không?
4. Nếu `refundRequested = true` nhưng `refundAmountMinor > amountMinor`, có cần kiểm tra hai trường cùng nhau không?
5. Nếu request đúng schema nhưng thanh toán đã hoàn tiền toàn bộ, nên coi đây là lỗi định dạng hay lỗi trạng thái nghiệp vụ?
6. Nếu ứng dụng quyết định `null` và trường không có là hai trạng thái khác nhau, phải thể hiện điều đó bằng schema và ví dụ nào?

**Gợi ý:** `paymentReference` kết hợp độ dài và pattern; `amountMinor` cần integer/minimum/maximum; `currency` cần enum; email có kiểm tra hình dạng nhưng không chứng minh quyền sở hữu; `refundAmountMinor` phụ thuộc cờ và số tiền gốc; trạng thái thanh toán và quyền được kiểm tra ở lớp nghiệp vụ. Mỗi quy tắc cần ca hợp lệ, ca sát biên và ca sai, kèm mã lỗi có thể dự đoán.

## 14. Danh sách kiểm tra trước khi bàn giao hợp đồng

1. **Giới hạn được định lượng:** giới hạn nào tính theo byte, code point, phần tử, số lượng, tiền hay thời gian?
2. **Có ranh giới bao gồm/loại trừ:** `minimum`, `maximum` và dấu so sánh của các điều kiện liên trường được ghi rõ.
3. **Định dạng có ý nghĩa:** pattern, enum, chuẩn ngày giờ, timezone và mã định danh không chỉ dựa vào phép thử sơ sài.
4. **Quan hệ trường tường minh:** trường nào bắt buộc theo lựa chọn, cấm trong nhánh khác, phụ thuộc tổng số hoặc thứ tự thời gian?
5. **Phân biệt thiếu, `null`, chuỗi rỗng và 0:** không dùng truthiness thay cho validation.
6. **Server thực thi cả schema và bất biến nghiệp vụ:** đặc biệt quyền truy cập, trạng thái tài nguyên và điều kiện có thể thay đổi.
7. **Lỗi đủ cụ thể nhưng an toàn:** HTTP status, mã lỗi máy đọc được, vị trí trường, request ID, giới hạn thông tin nhạy cảm.
8. **Kiểm thử trường hợp hợp lệ và biên sát giới hạn:** cả trường riêng lẫn tổ hợp trường, thời gian và race condition.
9. **Có kiểm soát tải:** giới hạn request body, số phần tử, regex, thời gian parse, số lượng lỗi trả về.
10. **Thay đổi validation được quản lý như thay đổi hợp đồng:** kiểm tra tương thích với consumer trước khi triển khai.

## 15. Tổng kết

Để kiểm tra đầu vào API đúng nghĩa, không chỉ hỏi “JSON có parse được không?”. Hãy xác định **độ dài và đơn vị đếm**, **miền giá trị và biên bao gồm**, **định dạng và quy tắc chuẩn hóa**, rồi kiểm tra **quan hệ giữa các trường** như lựa chọn có điều kiện, tổng số và thứ tự thời gian. Sau đó vẫn phải xác thực quyền và những bất biến nghiệp vụ phụ thuộc trạng thái thực tế.

Một hợp đồng API rõ ràng giúp bên tiêu thụ **tạo request hợp lệ ngay từ đầu**, bên cung cấp **từ chối nhất quán và an toàn**, và cả hai phía **kiểm thử được tác động khi schema hoặc quy tắc thay đổi**. Đó là nền tảng của những tích hợp đáng tin cậy, dễ bảo trì và có khả năng mở rộng theo thời gian.
