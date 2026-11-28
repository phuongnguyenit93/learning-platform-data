# Phân biệt header chuẩn, header mở rộng và metadata của ứng dụng

Khi xây dựng HTTP API, nhiều người thấy các dòng như `Content-Type`, `Authorization`, `X-Request-Id` và `X-Tenant-Id` đều có dạng `Tên: giá trị`, rồi mặc định chúng có vai trò tương đương. Thực ra cần phân biệt **header field được chuẩn hóa**, **header field do một hệ thống/nhà cung cấp quy ước** và **metadata của ứng dụng** — loại thông tin có thể được đặt trong header, URI hoặc body tùy ý nghĩa nghiệp vụ.

Trong **INTEGRATION_API_FUNDAMENTALS**, mục tiêu là thiết kế API như **hợp đồng giao tiếp giữa các hệ thống**. Bài thuộc chương **Nền tảng HTTP và cấu trúc thông điệp**: từ một request–response cụ thể, ta sẽ học nhận diện thông tin thuộc giao thức, thông tin mở rộng của tích hợp và thông tin nghiệp vụ; đồng thời cân nhắc bảo mật, độ tin cậy, hiệu năng và khả năng tương thích.

Ví dụ xuyên suốt: **ứng dụng bán hàng** gửi yêu cầu giữ hàng đến **API dịch vụ kho**. Tất cả endpoint, tên header dành riêng và ID trong bài là minh họa, không phải cấu hình bắt buộc của HTTP.

## 1. Ba khái niệm: khác nhau về nguồn gốc và trách nhiệm

| Khái niệm | Bản chất | Ví dụ | Cần thống nhất điều gì? |
| --- | --- | --- | --- |
| **Header chuẩn** | Trường HTTP có tên và ngữ nghĩa được đặc tả bởi tiêu chuẩn hoặc tài liệu quy phạm tương ứng. | `Content-Type`, `Accept`, `Authorization`, `Cache-Control`, `ETag`, `If-Match`, `Location` | Áp dụng đúng ngữ nghĩa và cú pháp đã được định nghĩa; không tự gán ý nghĩa trái chuẩn. |
| **Header mở rộng/đặc thù** | Trường HTTP do một hệ thống, nhà cung cấp hoặc giao thức ứng dụng định nghĩa thêm; không mặc định mọi HTTP client/proxy đều hiểu. | `X-Request-Id`, `Warehouse-Client-Version`, `Warehouse-Request-Context` | Ai tạo, ai được tin, định dạng, phạm vi, phiên bản, cách xử lý khi vắng mặt/sai, cách truyền qua proxy. |
| **Metadata của ứng dụng** | Thông tin bổ sung để mô tả ngữ cảnh xử lý, nguồn giao dịch hoặc đối tượng nghiệp vụ; **không phải một loại thành phần HTTP riêng**. | `salesChannel`, `externalOrderId`, tenant, mã correlation, phiên bản client | Ý nghĩa nghiệp vụ và **vị trí truyền** thích hợp: header, path/query hay body. |

**Phân biệt quan trọng:** cả header chuẩn lẫn header mở rộng đều xuất hiện trên đường truyền dưới dạng **HTTP field**. Giao thức không có một vùng “header chuẩn” tách rời khỏi vùng “header tự tạo”. Sự khác biệt chủ yếu nằm ở **nguồn quy định ngữ nghĩa và mức độ tương tác giữa các hệ thống**.

Metadata của ứng dụng lại là **khái niệm dữ liệu**, không phải cú pháp HTTP. Một mã đơn trong JSON body, một bộ lọc trên query và một request ID trong header đều có thể là metadata theo nghĩa rộng, nhưng cách truyền khiến chúng được xử lý rất khác.

### 1.1. Đọc một request mẫu

```http
POST /v1/reservations HTTP/1.1
Host: api.warehouse.example
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json
Idempotency-Key: checkout-1042
X-Request-Id: req-7b91
Warehouse-Client-Version: seller-backend/3.2.0

{
  "externalOrderId": "order-1042",
  "warehouseId": "WH-HCM",
  "salesChannel": "web",
  "items": [
    { "sku": "SKU-101", "quantity": 2 }
  ]
}
```

Nhóm thông tin trong request:

- `Host`, `Authorization`, `Content-Type`, `Accept` là các header HTTP được biết rộng rãi, có ngữ nghĩa riêng.
- `Idempotency-Key` biểu diễn một khả năng chống trùng **chỉ hữu ích khi API quy định và triển khai**; dù tên trường được công bố/chuẩn hóa ở mức nào, hành vi cụ thể không thể suy ra chỉ từ việc header tồn tại.
- `X-Request-Id` và `Warehouse-Client-Version` là các ví dụ về **header theo quy ước tích hợp**: không phải mọi server đều hiểu hoặc cần chúng.
- `externalOrderId`, `warehouseId`, `salesChannel`, `items` là **dữ liệu nghiệp vụ trong body**. Trong ví dụ, `salesChannel` ảnh hưởng đến nguồn đơn, vì thế được đặt ở body theo hợp đồng.

Request này cũng có **method** `POST` và **request target** `/v1/reservations`. Chúng **không phải header**. Dòng trống ngăn phần đầu và body trong biểu diễn HTTP/1.1.

## 2. Hiểu đúng header chuẩn HTTP

### 2.1. Header chuẩn mang ngữ nghĩa tái sử dụng

Một header được chuẩn hóa giúp nhiều thành phần — client, proxy, gateway, server, cache — **hiểu cùng quy tắc** mà không cần mỗi nhóm tự nghĩ ra cách diễn giải. Ví dụ, `Content-Type: application/json` mô tả media type của nội dung kèm theo; `Cache-Control: no-store` yêu cầu cache không lưu thông điệp theo ngữ nghĩa HTTP liên quan.

Tuy nhiên, **header chuẩn không có nghĩa header bắt buộc trên mọi request**. `Authorization` chỉ có ý nghĩa khi tài nguyên dùng cơ chế xác thực tương ứng. `If-Match` chỉ cần khi muốn áp điều kiện cập nhật. `Location` có vai trò phù hợp ở những response nhất định. Tính bắt buộc phụ thuộc vào **giao thức và hợp đồng của endpoint**.

### 2.2. Các nhóm header chuẩn dễ gặp

| Nhóm | Header | Ý nghĩa chính | Lỗi thiết kế cần tránh |
| --- | --- | --- | --- |
| Địa chỉ đích | `Host` trong HTTP/1.1 | Xác định authority đích của request | Tin host tùy ý để dựng URL hoặc quyết định quyền truy cập. |
| Xác thực | `Authorization`, `WWW-Authenticate` | Chuyển thông tin xác thực; mô tả thách thức xác thực | Ghi token vào log; trả `401` mà không mô tả cơ chế xác thực khi cần. |
| Định dạng | `Content-Type`, `Content-Encoding` | Loại dữ liệu và cách mã hóa bổ sung của representation | Nhầm media type với nén, hoặc xem `Content-Type` là loại response mong nhận. |
| Thương lượng nội dung | `Accept`, `Accept-Language`, `Accept-Encoding` | Kiểu, ngôn ngữ, content coding client có thể nhận | Đặt `Accept` nhưng vẫn parse response mà không kiểm tra `Content-Type` thực tế. |
| Cache | `Cache-Control`, `Vary`, `ETag` | Quy tắc lưu/tái sử dụng representation và bộ kiểm tra phiên bản | Cache dữ liệu theo người dùng như dữ liệu công khai. |
| Request có điều kiện | `If-Match`, `If-None-Match` | Tiền điều kiện dựa trên validator | Ghi đè dữ liệu mới vì bỏ qua ETag đã đổi. |
| Định vị/phản hồi | `Location`, `Retry-After` | Tham chiếu tài nguyên/đích chuyển hướng và gợi ý thời gian chờ | Sinh `Location` trỏ vào IP nội bộ không truy cập được. |
| Framing ở HTTP/1.1 | `Content-Length`, `Transfer-Encoding` | Xác định cách đóng khung nội dung theo luật HTTP/1.1 | Tạo thông điệp có thông tin độ dài mâu thuẫn. |
| Trung gian/đường nối | `Connection`, `Via` | Quản lý tùy chọn kết nối ở HTTP/1.1 và dấu vết trung gian theo luật liên quan | Chuyển tiếp header hop-by-hop như thể metadata cuối–cuối. |

Danh sách chỉ nhằm giúp phân loại; không phải bảng yêu cầu mọi endpoint phải hỗ trợ toàn bộ. Khi cần xác định một field đã được đăng ký hay chưa, nơi tra cứu phù hợp là **IANA HTTP Field Name Registry** cùng tài liệu đặc tả của field đó. Cần đọc đúng **ngữ nghĩa, cú pháp và trạng thái tiêu chuẩn** của field, thay vì đoán từ tên.

### 2.3. `Content-Type` khác `Accept`

```http
POST /v1/reservations HTTP/1.1
Host: api.warehouse.example
Content-Type: application/json
Accept: application/json, application/problem+json

{"externalOrderId":"order-1042","warehouseId":"WH-HCM","items":[{"sku":"SKU-101","quantity":2}]}
```

- `Content-Type` mô tả **dữ liệu mà phía gửi đang chuyển**; ở đây body request là JSON.
- `Accept` mô tả **những media type mà client có thể nhận**; ở đây bao gồm JSON thông thường hoặc Problem Details.
- Nếu request dùng media type API không hỗ trợ, `415 Unsupported Media Type` có thể phù hợp.
- Nếu server không thể cung cấp representation được client chấp nhận, `406 Not Acceptable` có thể phù hợp theo cơ chế thương lượng nội dung.

Đừng đặt `Content-Type: application/json` rồi kết luận response luôn là JSON. Response có **status**, headers và body riêng; ví dụ `204 No Content` không có body, còn response lỗi có thể là `application/problem+json`.

### 2.4. `Authorization` không thay thế phân quyền tài nguyên

`Authorization` là cách truyền thông tin xác thực theo cơ chế được chọn, **không phải cam kết caller được làm mọi việc**. Sau khi xác minh token, provider vẫn phải đối chiếu tenant, quyền kho, loại thao tác và đối tượng cụ thể trong path/body.

Ví dụ: token của cửa hàng A có thể hợp lệ nhưng không được giữ hàng ở kho chỉ dành cho cửa hàng B. Hợp đồng thường phân biệt `401 Unauthorized` cho trường hợp xác thực thiếu/không hợp lệ và `403 Forbidden` cho trường hợp người gọi đã được nhận diện nhưng không có quyền thực hiện; việc lựa chọn phản hồi còn phụ thuộc chính sách che giấu tài nguyên.

### 2.5. Validator, cache và điều kiện cập nhật

Giả sử API trả representation:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-cache
ETag: "reservation-v3"

{"id":"res_8472","status":"reserved","note":"Giao buổi chiều"}
```

Ở đây `ETag` nhận diện một phiên bản của **representation do server chọn**; không phải số phiên bản HTTP, ứng dụng client hoặc IP máy chủ. `Cache-Control: private, no-cache` cho phép cache riêng lưu nhưng yêu cầu tái xác nhận trước khi tái sử dụng (nếu cache tuân quy tắc); **`no-cache` không đồng nghĩa `no-store`**.

Client có thể cập nhật có điều kiện:

```http
PATCH /v1/reservations/res_8472 HTTP/1.1
Host: api.warehouse.example
If-Match: "reservation-v3"
Content-Type: application/merge-patch+json

{"note":"Khách yêu cầu giao buổi sáng"}
```

Nếu representation đã đổi và precondition không còn đúng, server có thể trả `412 Precondition Failed`, ngăn thao tác cập nhật dựa trên dữ liệu cũ. Đây là **ngữ nghĩa chuẩn của `If-Match`**; không nên thay nó bằng header `X-Version` tự định nghĩa mà không có lý do rõ ràng.

## 3. Header mở rộng: khi nào cần một field riêng?

### 3.1. Header mở rộng là một phần của hợp đồng

API có thể cần truyền thông tin mà các header phổ biến không diễn đạt được, chẳng hạn mã liên kết log hoặc phiên bản ứng dụng tích hợp. Lúc đó một trường riêng có thể hữu ích.

Ví dụ:

```http
X-Request-Id: req-7b91
Warehouse-Client-Version: seller-backend/3.2.0
Warehouse-Request-Context: checkout
```

Các header trong ví dụ **không có ý nghĩa phổ quát**. Provider cần định nghĩa chúng trong hợp đồng; gateway có thể quyết định tạo lại, chuyển tiếp hoặc xóa theo chính sách. Không nên coi mọi trường bắt đầu bằng `X-` đều giống nhau.

**Tên tùy biến không đồng nghĩa chưa chuẩn hóa mãi mãi.** Một field có thể được chuẩn hóa hoặc đăng ký sau này; một tên không có tiền tố `X-` cũng vẫn có thể là đặc thù. Ngược lại, một tên đã được chuẩn hóa bởi tổ chức khác không tự nhiên trở thành cơ chế nghiệp vụ chung của mọi API.

### 3.2. Không mặc định gắn tiền tố `X-` cho field mới

`X-Request-Id`, `X-Correlation-Id`, `X-Tenant-Id` là những tên lịch sử thường gặp. Tuy nhiên, thực hành khuyến nghị hiện đại **không dùng `X-` chỉ để đánh dấu “phi chuẩn”** (tinh thần RFC 6648): khi một field được dùng rộng rãi, tiền tố này có thể trở thành gánh nặng lúc chuẩn hóa.

Để chọn tên trường mới:

1. **Tìm field đã có** cùng ý nghĩa trong chuẩn HTTP hoặc các quy ước được hệ thống sử dụng.
2. **Chỉ tạo field riêng khi thật sự thiếu** ngữ nghĩa tương ứng.
3. **Đặt tên có ý nghĩa rõ** và tránh va chạm; tên theo phạm vi nhà cung cấp như `Warehouse-Client-Version` là một ví dụ minh họa, nhưng bản thân tiền tố không tạo quyền sở hữu tên toàn cục.
4. **Tài liệu hóa toàn bộ cú pháp và hành vi** để client/proxy khác có thể xử lý nhất quán.
5. **Có kế hoạch di chuyển** nếu về sau chọn một field hoặc cơ chế chuẩn thay thế.

### 3.3. Mẫu đặc tả cho một header mở rộng

Ví dụ hai bên thống nhất trường `Warehouse-Client-Version`:

| Hạng mục | Quy ước minh họa |
| --- | --- |
| Tên field | `Warehouse-Client-Version` |
| Chiều sử dụng | Request từ backend bán hàng sang API kho |
| Mục đích | Hỗ trợ phân tích khả năng tương thích và điều tra sự cố |
| Giá trị | `<client-name>/<version>`, ví dụ `seller-backend/3.2.0` |
| Bắt buộc? | Không với `v1`; khi thiếu ghi nhận `unknown`, không từ chối mặc định |
| Giới hạn | Giá trị tối đa 128 byte, ký tự được cho phép theo hợp đồng |
| Bảo mật | Là khai báo từ client, **không dùng làm danh tính hoặc phân quyền** |
| Gateway | Truyền tiếp khi giá trị hợp lệ hoặc áp chính sách chuẩn hóa được công bố |
| Tương thích | Thêm tùy chọn không được làm client cũ đột ngột thất bại |

Những quy tắc trên là **ví dụ thiết kế**, không phải hành vi tự động của HTTP. Nếu header thực sự trở thành bắt buộc, cần có kế hoạch nâng cấp consumer và kiểm thử triển khai.

Một mẫu mô tả field nên trả lời: **ai tạo; ai đọc; có bắt buộc không; cú pháp, giá trị cho phép, độ dài; có chứa dữ liệu nhạy cảm không; có được forward/log/cache không; lỗi khi thiếu/sai; vòng đời và phiên bản**.

### 3.4. Cú pháp và giới hạn của field không phải tùy ý

HTTP field name **không phân biệt chữ hoa/chữ thường**: `Content-Type`, `content-type` cùng tên. Nhưng giá trị field có cú pháp riêng; không được tự lower-case token, chữ ký, ID hoặc dữ liệu khác khi đặc tả không cho phép.

- **Không đặt JSON lớn trong một header** chỉ để tránh dùng body: gateway và server thường giới hạn kích thước của phần đầu, có thể từ chối request quá lớn.
- **Không cho phép ký tự xuống dòng không hợp lệ** trong giá trị do người dùng cung cấp, để tránh header injection hoặc lỗi phân tích thông điệp.
- **Không coi mọi header trùng tên là danh sách**: một số field có quy tắc kết hợp bằng dấu phẩy, một số không; `Set-Cookie` là ví dụ quan trọng không thể tùy tiện gộp kiểu đó.
- **Không tự giả định thứ tự header là ngữ nghĩa nghiệp vụ**; HTTP không bảo đảm ứng dụng luôn nhận chúng theo cùng một thứ tự qua nhiều proxy.
- Với các hệ thống hỗ trợ **Structured Fields** (RFC 8941), có thể dùng kiểu cú pháp đó cho field phù hợp, nhưng không được khai báo một field là structured field nếu giao thức của nó không quy định như vậy.

HTTP/2 và HTTP/3 yêu cầu tên trường HTTP dạng chữ thường trong biểu diễn của chúng, và dùng **pseudo-headers** như `:method`, `:scheme`, `:authority`, `:path` cho dữ liệu điều khiển. Đây **không phải nơi để ứng dụng tạo thêm `:warehouse-id`**.

## 4. Metadata của ứng dụng nên đặt ở đâu?

Đây là câu hỏi thiết kế quan trọng nhất. Không phải cứ là “metadata” thì phải nằm trong header; cần nhìn vào **vai trò của thông tin đối với tài nguyên và quá trình xử lý**.

| Loại thông tin | Ví dụ | Nơi truyền thường phù hợp | Lý do |
| --- | --- | --- | --- |
| Định danh tài nguyên | `reservationId=res_8472` | **Path** `/v1/reservations/res_8472` | Chọn đối tượng cần đọc/cập nhật. |
| Điều kiện chọn representation | `status=reserved`, `limit=50` | **Query** | Lọc, sắp xếp, phân trang hoặc điều khiển truy vấn theo hợp đồng. |
| Dữ liệu cần ghi vào tài nguyên | `externalOrderId`, `warehouseId`, `items` | **JSON body** | Là nội dung nghiệp vụ của thao tác tạo/cập nhật. |
| Nguồn đơn cần được lưu/audit | `salesChannel=web` | **Body**, trong ví dụ giữ hàng | Có ý nghĩa nghiệp vụ và có thể thay đổi kết quả xử lý. |
| Kiểu dữ liệu gửi/nhận | `Content-Type`, `Accept` | **Header chuẩn** | Có ngữ nghĩa HTTP để client, server và trung gian cùng hiểu. |
| Credential | `Authorization: Bearer ...` | **Header theo cơ chế xác thực được chọn** | Tránh đặt bí mật trong URL hoặc body nếu không được cơ chế xác thực quy định. |
| Điều kiện cập nhật | `If-Match` | **Header chuẩn** | Áp precondition theo ngữ nghĩa HTTP. |
| Mã liên kết kỹ thuật | `X-Request-Id` hoặc `traceparent` | **Header**, nếu hợp đồng/stack dùng | Truy vết xuyên chặng, không phải dữ liệu doanh nghiệp. |
| Thông tin vận hành về client | `Warehouse-Client-Version` | **Header mở rộng**, nếu thật sự cần | Hỗ trợ debug/compatibility, không làm thay đổi bản ghi nghiệp vụ. |
| Danh tính tenant hoặc phạm vi quyền | Tenant ID, account | **Danh tính đã xác minh + kiểm tra quyền**; có thể có path/body theo ngữ nghĩa | Header do client khai báo **không đủ để tin cậy hay cấp quyền**. |

Không có một quy tắc chọn vị trí áp dụng được cho mọi API. Ví dụ, tenant có thể nằm trên hostname riêng, route, token hoặc một trường request theo quy ước, nhưng **server phải kiểm tra tính nhất quán với danh tính và quyền được xác minh**.

### 4.1. Cùng từ “channel” nhưng hai ý nghĩa khác nhau

**Trường hợp A — `salesChannel` là dữ liệu nghiệp vụ.** Doanh nghiệp dùng kênh bán để tính khuyến mại, đối soát và báo cáo. Khi tạo đơn/giữ hàng, nó là thuộc tính cần ghi vào tài nguyên; body thường là lựa chọn dễ mô hình hóa và kiểm thử.

```json
{
  "externalOrderId": "order-1042",
  "salesChannel": "web",
  "warehouseId": "WH-HCM",
  "items": [
    {"sku": "SKU-101", "quantity": 2}
  ]
}
```

**Trường hợp B — `Warehouse-Request-Context` chỉ để theo dõi vận hành.** Giá trị `checkout` giúp tìm log nhưng **không thay đổi logic giữ hàng**. Nếu cần field này, một header mở rộng có thể hợp lý.

Không nên có ba “nguồn sự thật” cho cùng dữ liệu, chẳng hạn `salesChannel` ở cả query, header và body mà không định nghĩa ưu tiên. Nếu chúng mâu thuẫn, provider có thể quyết định khác với consumer. Hợp đồng phải chọn **nguồn giá trị chính** hoặc công bố quy tắc kiểm tra/xử lý mâu thuẫn.

### 4.2. Khi metadata trở thành một phần của kết quả nghiệp vụ

Nếu thông tin phải được trả về khi gọi `GET`, lưu bền vững, dùng để kiểm tra trạng thái hay trao đổi qua sự kiện, nó thường phù hợp với **schema tài nguyên** hơn là một header request tạm thời.

Ví dụ, mã `externalOrderId` phải có thể đối soát khi response tạo giữ hàng bị mất. Nếu chỉ có mã ấy trong header không được lưu, một lần client timeout có thể khiến provider không thể tìm lại giao dịch theo mã đơn. Đây là **vấn đề của hợp đồng nghiệp vụ**, không phải do HTTP không truyền được header.

## 5. Ví dụ đầy đủ: bán hàng tích hợp với kho

### 5.1. Request tạo giữ hàng

```http
POST /v1/reservations HTTP/1.1
Host: api.warehouse.example
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json, application/problem+json
Idempotency-Key: checkout-1042
X-Request-Id: req-7b91
Warehouse-Client-Version: seller-backend/3.2.0

{
  "externalOrderId": "order-1042",
  "warehouseId": "WH-HCM",
  "salesChannel": "web",
  "items": [
    {"sku": "SKU-101", "quantity": 2}
  ]
}
```

Trong ví dụ:

1. **Gateway** kiểm tra những điều kiện giao thức và chính sách được giao, có thể xác thực token và ghi mã theo dõi.
2. **Dịch vụ kho** kiểm tra quyền đối với `WH-HCM`, schema và quy tắc số lượng, rồi tạo bản giữ hàng.
3. **Idempotency-Key** chỉ hỗ trợ retry an toàn nếu hợp đồng quy định phạm vi khóa, cách lưu kết quả và xử lý khi gửi lại.
4. **Warehouse-Client-Version** được xem là thông tin khai báo của client phục vụ hỗ trợ vận hành; không dùng nó để quyết định một client được quyền truy cập.
5. `salesChannel` được lưu/diễn giải theo schema nghiệp vụ để bên bán và bên kho hiểu thống nhất.

```mermaid
sequenceDiagram
    participant C as Backend bán hàng
    participant G as API Gateway
    participant S as API kho
    participant D as Kho dữ liệu
    C->>G: POST /v1/reservations
    Note over C,G: Header chuẩn + header theo hợp đồng
    Note over C,G: Body JSON = dữ liệu nghiệp vụ
    G->>G: Xác thực, xác định quyền đi tiếp, gắn trace
    G->>S: Chuyển request và context tin cậy
    S->>S: Phân quyền kho, kiểm tra schema/idempotency
    S->>D: Ghi bản giữ hàng
    D-->>S: Commit thành công
    S-->>G: 201 Created + Location + JSON
    G-->>C: Response + correlation theo chính sách
```

### 5.2. Response thành công

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/reservations/res_8472
Cache-Control: no-store
X-Request-Id: req-7b91

{
  "id": "res_8472",
  "externalOrderId": "order-1042",
  "warehouseId": "WH-HCM",
  "salesChannel": "web",
  "status": "reserved"
}
```

`Location` và `Cache-Control` dùng ngữ nghĩa của HTTP. `X-Request-Id` giúp đối chiếu log nếu hệ thống đồng ý trả lại hoặc tạo mã liên kết. `status` và `salesChannel` nằm trong JSON body là thông tin **nghiệp vụ**, không tự trở thành “header” chỉ vì xuất hiện trong response.

### 5.3. Response lỗi validation

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-Id: req-7b91

{
  "type": "https://api.warehouse.example/problems/invalid-reservation",
  "title": "Dữ liệu giữ hàng không hợp lệ",
  "status": 422,
  "detail": "quantity phải là số nguyên dương",
  "invalidParams": [
    {"name": "items[0].quantity", "reason": "must-be-positive"}
  ]
}
```

Đây là ví dụ áp dụng **Problem Details** theo mô hình RFC 9457; `invalidParams` là thành phần mở rộng của **JSON body lỗi**, không phải một header HTTP chuẩn. Nếu hợp đồng cung cấp field này, cần định nghĩa kiểu dữ liệu và quy tắc xử lý. Không đưa thông tin nội bộ, token hoặc stack trace vào body lỗi.

### 5.4. Trường hợp client mất response

Giả sử kho đã commit giữ hàng nhưng kết nối bị ngắt trước khi client nhận `201`. Khi đó:

- `X-Request-Id` có thể giúp đội vận hành tìm trace/log, nhưng **không tự bảo đảm chống trùng**.
- `Idempotency-Key` có thể dùng để retry nếu **provider triển khai** lưu khóa/kết quả đúng chính sách.
- `externalOrderId` trong dữ liệu nghiệp vụ giúp tra cứu hoặc đối soát nếu API hỗ trợ cơ chế đó.
- Việc không nhận response **không chứng minh giao dịch chưa xảy ra**.

Đây là ba cơ chế khác mục đích: **tracing**, **chống xử lý lặp** và **định danh giao dịch để đối soát**. Không thay thế lẫn nhau chỉ vì đều chứa một chuỗi ID.

## 6. Header qua proxy, gateway và các ranh giới tin cậy

### 6.1. Không phải header nào cũng được chuyển tiếp nguyên vẹn

Trong HTTP/1.1 có những field và tùy chọn **hop-by-hop** chỉ áp dụng cho một chặng kết nối. Khi proxy chuyển tiếp, nó phải xử lý chúng theo quy tắc thay vì coi tất cả là metadata đầu–cuối.

```text
Client ----(kết nối 1)----> Reverse proxy ----(kết nối 2)----> Service
           header theo hop                   header theo hop khác

                 Các field dùng cho hợp đồng
        được chuyển tiếp / chuẩn hóa theo chính sách
```

`Connection`, `Keep-Alive`, `Transfer-Encoding` và một số trường liên quan tới proxy/tunnel không được tùy tiện truyền như field ứng dụng. Trong HTTP/2 và HTTP/3, các trường chỉ dành cho kết nối như `Connection` bị cấm theo các quy tắc giao thức liên quan; `TE` có điều kiện đặc biệt khi dùng giá trị `trailers`. Vì thế, **đừng tạo header nghiệp vụ mang ngữ nghĩa phụ thuộc một hop**.

Trong mạng thực, gateway có thể thay đổi hoặc loại bỏ trường theo chính sách. Nếu một header mở rộng là điều kiện bắt buộc để service xử lý, phải **kiểm thử tuyến end-to-end** và tài liệu hóa hành vi khi gateway không chuyển nó.

### 6.2. Header do client gửi không phải nguồn sự thật đáng tin

Giả sử request có:

```http
X-Tenant-Id: enterprise-vip
X-Forwarded-For: 127.0.0.1
Warehouse-Client-Version: premium/99.0
```

Các dòng đó chỉ là **chuỗi do caller có thể tự khai báo**, trừ khi hệ thống có một ranh giới bảo mật đã xác minh và đảm bảo nguồn phát sinh. Server không được cấp quyền kho `enterprise-vip` chỉ vì header `X-Tenant-Id` nói vậy; không được xem `127.0.0.1` trong `X-Forwarded-For` là IP thật nếu không có chuỗi proxy đáng tin; cũng không nên mở chức năng nhạy cảm chỉ từ phiên bản client tự báo.

Biện pháp:

- Xác minh danh tính bằng cơ chế được chọn (ví dụ token được kiểm tra đúng chữ ký, audience, thời hạn và quyền theo yêu cầu), sau đó kiểm tra quyền **đối tượng cụ thể**.
- Ở ranh giới edge/gateway, loại bỏ hoặc ghi đè những header nội bộ mà client bên ngoài không được phép đặt.
- Chỉ dùng `Forwarded`/`X-Forwarded-*` theo cấu hình **trusted proxies**; tránh tin chuỗi do người dùng kiểm soát.
- Giới hạn kích thước, ký tự và số lượng field; không đưa secret vào header/log không cần thiết.

### 6.3. Tracing là metadata kỹ thuật, không phải bằng chứng xác thực

`traceparent` và `tracestate` thuộc **W3C Trace Context**, một quy ước chuẩn hóa nhằm truyền ngữ cảnh distributed tracing. `X-Request-Id` lại là một tên thường dùng theo **quy ước của hệ thống**. Cả hai giúp đối chiếu sự kiện nhưng **không thay thế danh tính, token hoặc chữ ký**.

Không phải mọi service đều dùng chung một span ID; trace ID giúp nối các span, còn span ID nhận diện một đơn vị công việc trong trace. Khi tiếp nhận trace context từ phía không tin cậy, cần áp dụng chính sách kiểm tra, lấy mẫu, tạo mới và giới hạn giá trị. Mã theo dõi cũng có thể bị giả nếu tin hoàn toàn giá trị do client tự gửi.

```text
Client:             X-Request-Id=req-7b91
Gateway:            correlation=req-7b91; traceId=...
Inventory service:  correlation=req-7b91; traceId=...; spanId=...
Database span:      traceId=...; spanId=...(khác)
```

### 6.4. CORS và header tùy biến trong trình duyệt

Backend-to-backend thường không bị ràng buộc bởi CORS của trình duyệt. Nhưng **frontend chạy trong trình duyệt** có thể thực hiện CORS preflight khi gửi header không thuộc nhóm CORS-safelisted, ví dụ `Warehouse-Client-Version` hoặc `Authorization` trong điều kiện cross-origin phù hợp.

Server cần cấu hình chính sách **origin, method và request headers được phép** (`Access-Control-Allow-Origin`, `Access-Control-Allow-Methods`, `Access-Control-Allow-Headers`) theo yêu cầu an toàn. Nếu mã JavaScript cần đọc **response header đặc thù**, có thể phải dùng `Access-Control-Expose-Headers` theo quy tắc CORS. Đặt tên header mới có thể vì thế ảnh hưởng đến khả năng sử dụng từ browser.

CORS **không phải cơ chế xác thực hoặc phân quyền API**: trình duyệt thực thi giới hạn đọc response theo origin, còn một client server-to-server có thể gửi HTTP request mà không chịu quy trình CORS đó.

## 7. Khả năng tương thích và hiệu năng của header mở rộng

### 7.1. Header tùy chọn, header bắt buộc và phiên bản API

Khi thêm một header mở rộng mới, nên phân biệt:

| Thay đổi | Rủi ro | Cách triển khai có thể chấp nhận |
| --- | --- | --- |
| Bổ sung header request **tùy chọn** để ghi log | Thường thấp nếu server xử lý tốt khi thiếu | Công bố giá trị mặc định và test client cũ. |
| Bắt buộc client cũ phải gửi header mới | **Breaking change** đối với consumer chưa được nâng cấp | Hỗ trợ thời gian chuyển tiếp hoặc phiên bản hợp đồng khác; thông báo và test. |
| Đổi ý nghĩa `Warehouse-Client-Version` | Consumer/proxy có thể gửi giá trị hợp lệ nhưng bị hiểu sai | Version hóa quy tắc hoặc tạo field mới khi cần. |
| Loại bỏ header mà client dùng để đối soát | Mất khả năng tương quan log/monitor | Giữ tương thích hoặc có kế hoạch chuyển sang trace context thay thế. |
| Đổi cách gateway chuyển tiếp `Idempotency-Key` | Retry không còn chống trùng đúng | Test đi qua **toàn bộ tuyến** trước khi triển khai. |
| Gắn phân quyền mới vào một header do client khai báo | Rủi ro bảo mật nghiêm trọng | Thay bằng danh tính/claims đã xác minh và quyền theo tài nguyên. |

**Thêm field không đảm bảo tương thích tuyệt đối.** Một số proxy, CDN, framework hoặc consumer dùng allowlist có thể loại bỏ header chưa biết; một số client kiểm tra schema/headers cứng có thể từ chối response thay đổi. Với header quan trọng, cần kiểm thử theo **hợp đồng consumer thực tế** thay vì chỉ thử trực tiếp service.

### 7.2. Ảnh hưởng hiệu năng

Headers tiêu tốn dung lượng trên kết nối và tài nguyên để xử lý. Mỗi request lặp lại metadata dài có thể ảnh hưởng hiệu năng, nhất là ở lưu lượng lớn hoặc qua nhiều hop. HTTP/2 (HPACK) và HTTP/3 (QPACK) có cơ chế nén trường header, nhưng **nén không khiến dữ liệu trở nên miễn phí** và không thay thế việc thiết kế field gọn, giới hạn dung lượng.

Không gửi toàn bộ hồ sơ khách hàng hoặc danh sách SKU qua header: body thích hợp hơn cho dữ liệu lớn. Header chứa bí mật cần cân nhắc chính sách nén, ghi log và ranh giới bảo mật. Bên cạnh đó, **tự động cache** có thể phụ thuộc vào những header chuẩn như `Cache-Control` và `Vary`; thêm một header tùy chỉnh không làm cache tự hiểu ngữ nghĩa của nó.

Nếu response cá nhân hóa theo tenant hoặc quyền, **không mặc định rằng `Vary: X-Tenant-Id` đủ bảo vệ dữ liệu**. Cần kiểm tra mô hình xác thực, khóa cache, chính sách `private`/`no-store` và khả năng cache chia sẻ. Khi chưa có cơ chế cache an toàn đã thẩm định, tránh cache công khai response chứa dữ liệu riêng tư.

## 8. Chẩn đoán lỗi: header sai hay metadata sai?

| Biểu hiện | Điều nên kiểm tra | Vì sao không nên đoán ngay? |
| --- | --- | --- |
| `415 Unsupported Media Type` | `Content-Type` request, body có đúng định dạng công bố không | JSON body đúng cú pháp nhưng media type được báo sai vẫn có thể bị từ chối. |
| `406 Not Acceptable` | `Accept` có yêu cầu media type server không cung cấp không | `Accept` mô tả loại response, không phải body gửi đi. |
| `401 Unauthorized` | Credential có được gửi/được xác minh đúng cơ chế không | Đổi `X-Tenant-Id` không sửa được token sai. |
| `403 Forbidden` | Quyền trên kho/đối tượng; tenant đã xác minh | Token hợp lệ không có nghĩa được truy cập mọi kho. |
| `412 Precondition Failed` | `If-Match` và ETag hiện tại | Đây có thể là bảo vệ chống ghi đè chứ không phải lỗi mạng. |
| `429 Too Many Requests` | Chính sách rate limit và `Retry-After` nếu có | Không nên retry đồng loạt ngay lập tức. |
| `400 Bad Request` do header không hợp lệ | Cú pháp field, kích thước, định dạng, giá trị trùng/không mong muốn | Header do client thêm có thể bị gateway từ chối trước khi đến service. |
| `400`/`422` do schema body | Thuộc tính JSON như `salesChannel`, `items`, `quantity` | Đổi header không sửa được dữ liệu nghiệp vụ sai. |
| Mất mã correlation ở backend | Gateway có forward/ghi đè `X-Request-Id` hoặc `traceparent` không | Client có gửi header chưa đủ để xác nhận service đã nhận. |
| Retry tạo hai bản giữ hàng | Chính sách `Idempotency-Key` và kiểm tra side effect | Mã request dùng để tracing không tự chống trùng. |

Khi chẩn đoán, cần đối chiếu **request thực sự đi qua gateway**, không chỉ đoạn code dự kiến tạo request. Trình duyệt, SDK, reverse proxy hoặc ingress có thể thêm/bỏ/chuẩn hóa header; log cũng có thể chủ động ẩn credential. Chỉ chia sẻ bản ghi đã xóa token, cookie và dữ liệu nhạy cảm.

### 8.1. Một ví dụ kiểm tra bằng HTTP client

```bash
curl --include --request POST \
  'https://api.warehouse.example/v1/reservations' \
  --header 'Content-Type: application/json' \
  --header 'Accept: application/json, application/problem+json' \
  --header 'X-Request-Id: req-demo-001' \
  --header 'Warehouse-Client-Version: seller-backend/3.2.0' \
  --data '{"externalOrderId":"order-demo-001","warehouseId":"WH-HCM","salesChannel":"web","items":[{"sku":"SKU-101","quantity":2}]}'
```

Lệnh chỉ để minh họa: hostname `.example` không phải dịch vụ thực và lệnh cố ý **không chứa token thật**. Nếu API yêu cầu `Authorization`, request sẽ bị từ chối như hợp đồng quy định. Không chạy thao tác tạo dữ liệu trên môi trường sản xuất chỉ để thử header; sử dụng môi trường kiểm thử được phép.

## 9. Tình huống luyện tập

**Tình huống A — Nhóm tích hợp muốn thêm `X-Order-Id` và bỏ `externalOrderId` khỏi JSON.** Có nên không?

Chưa có cơ sở. Nếu `externalOrderId` là khóa nghiệp vụ phải lưu và đối soát sau timeout, việc đưa nó vào header có thể làm yếu khả năng mô hình hóa, validation và tái hiện tài nguyên. Nếu có lý do kỹ thuật cụ thể để dùng header, phải sửa **toàn bộ hợp đồng**, quy tắc lưu và cơ chế retry; không chỉ đổi vị trí.

**Tình huống B — API công bố `Content-Type: application/json` trong response nhưng trả body là HTML.** Đây là lỗi của ai?

Response không phù hợp với media type đã khai báo. Consumer có thể thất bại khi parse; provider hoặc proxy cần điều tra nơi phát sinh response. Nếu gateway tạo một trang lỗi HTML, nó phải khai báo đúng media type và status, hoặc dùng schema lỗi API đã thống nhất.

**Tình huống C — Client thêm `X-Tenant-Id: tenant-B` dù token thuộc tenant-A.** Service nên làm gì?

Không dựa vào header tự khai để cấp quyền. Xác định tenant từ danh tính/claims đã xác minh và kiểm tra quyền tài nguyên. Nếu hai giá trị mâu thuẫn, từ chối hoặc xử lý theo chính sách đã công bố; tuyệt đối không chuyển dữ liệu tenant-B chỉ vì tên header.

**Tình huống D — Từ khi chuyển sang gateway mới, `Idempotency-Key` biến mất.** Kết quả gì có thể xảy ra?

Consumer gửi lại `POST` có thể tạo bản giữ hàng trùng nếu service không thấy khóa. Cần kiểm thử và sửa chính sách forward ở gateway, giám sát lỗi, bảo vệ giao dịch bằng cơ chế chống trùng bền vững. Việc gọi thẳng IP của service không phải giải pháp an toàn mặc định.

**Tình huống E — Client gửi `If-Match: "reservation-v3"` và nhận `412`.** Có nên xóa header để gửi lại?

Không nên xóa vô điều kiện. `412` báo precondition không còn đạt; client cần tải phiên bản mới, giải quyết xung đột và chỉ gửi lại cập nhật khi chắc chắn không ghi đè dữ liệu quan trọng.

**Tình huống F — API trả `X-Request-Id` nhưng JavaScript frontend không đọc được header đó.** Làm gì?

Nếu response là cross-origin trong trình duyệt, kiểm tra cấu hình CORS **`Access-Control-Expose-Headers`** phù hợp, ngoài chính sách origin và headers yêu cầu. Đồng thời kiểm tra gateway có thực sự trả field hay không. Không dùng CORS làm thay thế xác thực/phân quyền.

## 10. Checklist thiết kế và nghiệm thu

Trước khi công bố hoặc sửa một header, hãy kiểm tra:

1. **Ý nghĩa**: Đây là metadata giao thức, thông tin vận hành hay dữ liệu nghiệp vụ cần lưu?
2. **Tái sử dụng chuẩn**: Có field HTTP được đặc tả sẵn diễn đạt đúng ý nghĩa không?
3. **Vị trí**: Nên đặt trong header, path/query hay JSON body? Có tạo nguồn giá trị trùng lặp không?
4. **Cú pháp**: Tên, kiểu giá trị, giới hạn, quy tắc lặp, trường hợp thiếu/sai được mô tả rõ chưa?
5. **Nguồn tin cậy**: Ai có quyền tạo/ghi đè? Có thể bị client giả mạo không? Có dùng để cấp quyền sai chỗ không?
6. **Trung gian**: Proxy/gateway/CDN có forward hoặc chuẩn hóa đúng field không? Có tương thích HTTP/1.1, HTTP/2, HTTP/3 khi áp dụng không?
7. **Tính bí mật và cache**: Header có chứa credential/PII không? Log, trace, cache và CORS xử lý ra sao?
8. **Khả năng tương thích**: Field mới có tùy chọn không? Consumer cũ, SDK và proxy có cần nâng cấp không?
9. **Độ tin cậy**: Header liên quan idempotency, version hoặc retry có được kiểm chứng bằng side effect và dữ liệu thực không?
10. **Bằng chứng nghiệm thu**: Có test request–response thành công, sai dữ liệu, thiếu field, qua gateway, browser và thao tác gửi lại không?

## Ghi nhớ

**Header chuẩn** mang ngữ nghĩa HTTP được đặc tả và có thể được nhiều thành phần hiểu nhất quán. **Header mở rộng** là cơ chế bổ sung khi tích hợp thật sự cần một trường riêng, nhưng phải có **hợp đồng cú pháp, ngữ nghĩa, bảo mật và cách chuyển tiếp** rõ ràng. **Metadata của ứng dụng** là nội dung cần biểu diễn — không mặc nhiên là header; dữ liệu nghiệp vụ thường thích hợp với body, định danh tài nguyên với path, tham số truy vấn với query và thông tin điều khiển HTTP với header phù hợp.

Đặt đúng thông tin vào đúng lớp giúp API dễ đọc, an toàn khi qua proxy, xử lý retry và cache chính xác, đồng thời giảm rủi ro phá vỡ consumer khi đổi phiên bản. Đó là nền tảng để xây hợp đồng giao tiếp đáng tin cậy giữa các hệ thống.
