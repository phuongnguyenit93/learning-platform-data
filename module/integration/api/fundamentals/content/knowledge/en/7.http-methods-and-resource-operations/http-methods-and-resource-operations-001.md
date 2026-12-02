# GET và yêu cầu đọc dữ liệu không gây thay đổi nghiệp vụ

## 1. GET trong hợp đồng giao tiếp giữa các hệ thống

Khi một ứng dụng bán hàng cần hiển thị tên và giá sản phẩm từ hệ thống quản lý danh mục, hoặc một ứng dụng vận chuyển cần xem trạng thái đơn hàng từ hệ thống quản lý đơn, hai bên phải thống nhất **cách yêu cầu dữ liệu** và **điều gì sẽ xảy ra khi yêu cầu được gửi**. HTTP cung cấp phương thức **GET** cho mục đích truy xuất biểu diễn của một tài nguyên.

Ví dụ, hệ thống tích hợp có thể gọi:

```http
GET /v1/products/p_204 HTTP/1.1
Host: api.example.test
Accept: application/json
```

API phản hồi bằng dữ liệu hiện có của sản phẩm:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60
ETag: "product-p_204-v7"

{
  "id": "p_204",
  "name": "Bình giữ nhiệt 500 ml",
  "price": 249000,
  "currency": "VND",
  "available": true
}
```

Ở đây, hợp đồng không chỉ quy định đường dẫn và cấu trúc JSON; nó còn ngầm cam kết rằng việc xem sản phẩm **không đặt hàng, trừ tiền, thay đổi tồn kho hoặc sửa thông tin sản phẩm**. Cam kết về hành vi là nền tảng để các hệ thống tích hợp có thể gọi lại yêu cầu khi mạng gặp sự cố, lưu bộ nhớ đệm khi thích hợp và hiển thị liên kết đến tài nguyên mà không gây ra tác động nghiệp vụ ngoài ý muốn.

Sau bài này, người học có thể:

- Giải thích ý nghĩa của GET, tính **an toàn** (*safe*) và tính **idempotent** trong HTTP.
- Thiết kế đường dẫn, tham số truy vấn, phản hồi và mã trạng thái cho API đọc tài nguyên.
- Phân biệt việc đọc với hành động làm thay đổi nghiệp vụ, kể cả khi cả hai đều có vẻ “chỉ là mở một URL”.
- Đánh giá khi nào nên dùng bộ nhớ đệm, yêu cầu có điều kiện, phân trang và kiểm soát quyền truy cập.
- Phát hiện các cách triển khai GET không an toàn trong một hệ thống tích hợp.

## 2. Ngữ nghĩa cốt lõi: yêu cầu đọc, không yêu cầu sửa đổi

Theo ngữ nghĩa HTTP, GET yêu cầu máy chủ chuyển biểu diễn hiện tại của tài nguyên đích. Tài nguyên có thể là một sản phẩm, đơn hàng, danh sách sản phẩm, báo cáo đã tồn tại hoặc một góc nhìn dữ liệu do máy chủ tính toán. Tài nguyên không nhất thiết tương ứng với một hàng trong cơ sở dữ liệu.

Đặc tính quan trọng nhất của GET là **safe**: phía khách không yêu cầu và không kỳ vọng thao tác đó làm thay đổi trạng thái nghiệp vụ của hệ thống. “Safe” là một cam kết về **ý định và ngữ nghĩa của thao tác**, không phải lời khẳng định rằng máy chủ tuyệt đối không ghi một byte nào.

Ví dụ về tác động phụ thường chấp nhận được khi xử lý GET:

- Ghi access log, dấu vết truy vết (*trace*) và số liệu thời gian đáp ứng.
- Tăng bộ đếm kỹ thuật để quan sát lưu lượng hoặc làm ấm bộ nhớ đệm.
- Thực hiện truy vấn đọc, tính toán dữ liệu tổng hợp và kiểm tra quyền xem dữ liệu.

Những tác động đó không phải mục tiêu nghiệp vụ mà khách hàng đang yêu cầu. Ngược lại, nếu GET làm giảm tồn kho, tạo đơn hàng, đánh dấu hóa đơn đã thanh toán, gửi email xác nhận hoặc cập nhật một trạng thái có giá trị nghiệp vụ, endpoint đã vi phạm ngữ nghĩa an toàn của GET. Cần thận trọng với “lượt xem”: nếu số lượt xem chỉ là telemetry thì có thể phù hợp; nếu mỗi lượt xem quyết định thanh toán, giới hạn quyền lợi hoặc trạng thái mà nghiệp vụ sử dụng thì GET có thể gây tác động nghiệp vụ và cần thiết kế lại.

### Safe khác idempotent như thế nào?

Một phương thức **idempotent** khi nhiều yêu cầu giống nhau có cùng tác động dự kiến lên trạng thái máy chủ như một yêu cầu. Vì đọc không có tác động sửa đổi nghiệp vụ được yêu cầu, **GET vừa safe vừa idempotent**.

| Thuộc tính | Câu hỏi cần trả lời | Ý nghĩa với GET |
|---|---|---|
| Safe | Khách có yêu cầu thay đổi trạng thái nghiệp vụ không? | Không. GET dùng để đọc tài nguyên. |
| Idempotent | Gửi cùng yêu cầu một hay nhiều lần có làm thay đổi kết quả tác động lên trạng thái không? | Không có tác động sửa đổi nghiệp vụ được yêu cầu, dù gọi bao nhiêu lần. |
| Có thể cache | Phản hồi có thể được lưu và tái sử dụng theo quy tắc HTTP không? | GET phù hợp với cache, nhưng **không phải mọi phản hồi GET đều được cache**. |

Đừng hiểu idempotent là “mỗi lần gọi luôn nhận JSON giống hệt”. Nếu kho hàng cập nhật giá từ 249.000 VND lên 259.000 VND bởi một hoạt động khác, hai lần GET cùng URL có thể nhận hai giá khác nhau. GET vẫn idempotent vì **bản thân hai lần đọc không yêu cầu đổi giá**.

Trong các phương thức quen thuộc, GET và HEAD là safe; PUT và DELETE được định nghĩa idempotent nhưng không safe vì yêu cầu thay đổi tài nguyên; POST và PATCH không được HTTP bảo đảm idempotent mặc định. Việc chọn phương thức phải dựa trên **hành vi được yêu cầu**, không dựa vào việc thao tác có dễ lập trình bằng một URL hay không.

## 3. Xác định tài nguyên và thiết kế URL đọc dữ liệu

URL định danh tài nguyên hoặc tập hợp tài nguyên; GET cho biết thao tác cần làm với đích đó là đọc. Thiết kế thường dùng danh từ cho tài nguyên, tham số đường dẫn cho định danh và chuỗi truy vấn cho cách lựa chọn biểu diễn hoặc tập kết quả.

| Yêu cầu nghiệp vụ | Đề xuất GET | Nội dung đọc |
|---|---|---|
| Xem một sản phẩm | `GET /v1/products/p_204` | Biểu diễn sản phẩm `p_204` |
| Liệt kê sản phẩm | `GET /v1/products` | Một tập sản phẩm |
| Lọc theo danh mục | `GET /v1/products?category=bottles` | Sản phẩm thuộc danh mục được chỉ định |
| Xem đơn hàng | `GET /v1/orders/o_1045` | Đơn hàng mà người gọi được quyền xem |
| Xem các dòng đơn hàng | `GET /v1/orders/o_1045/items` | Tập mục trong đơn hàng |
| Đọc trạng thái giao hàng | `GET /v1/shipments/s_901/status` | Biểu diễn trạng thái hiện tại |

Lựa chọn tên URL cần **ổn định, dễ hiểu và không nhúng mệnh lệnh sửa đổi**. Các đường dẫn như `/v1/orders/o_1045/cancel`, `/v1/payments/pay_42/capture` hoặc `/v1/users/u_12/activate` thể hiện hành động. Chúng không nên chạy bằng GET nếu lời gọi làm thay đổi trạng thái.

### Tham số truy vấn để lọc, tìm kiếm, sắp xếp và phân trang

Một endpoint tập hợp thường cần cơ chế thu hẹp dữ liệu trả về:

```http
GET /v1/products?category=bottles&available=true&sort=price:asc&limit=20&cursor=eyJpZCI6InBfMTk5In0 HTTP/1.1
Host: api.example.test
Accept: application/json
```

Ví dụ trên chỉ minh họa hợp đồng phân trang bằng cursor; chuỗi `cursor` do API phát hành và khách phải xem nó như giá trị opaque, không tự tạo hoặc diễn giải từ dữ liệu bên trong. Một phản hồi có thể là:

```json
{
  "items": [
    { "id": "p_204", "name": "Bình giữ nhiệt 500 ml", "price": 249000 },
    { "id": "p_207", "name": "Bình giữ nhiệt 750 ml", "price": 319000 }
  ],
  "page": {
    "limit": 20,
    "nextCursor": "eyJpZCI6InBfMjA3In0",
    "hasMore": true
  }
}
```

Để hai hệ thống tích hợp chính xác, hợp đồng cần quy định cụ thể:

1. **Tên, kiểu và mặc định** của các bộ lọc (`available=true`, `limit=20`), khoảng giá trị hợp lệ và cách xử lý tham số không được hỗ trợ.
2. **Quy tắc sắp xếp**, đặc biệt một khóa phụ ổn định như `id` khi nhiều sản phẩm trùng giá, để hạn chế bỏ sót hoặc lặp mục giữa các trang.
3. **Cách phân trang** (`offset`/`limit` hoặc `cursor`/`limit`), giới hạn kích thước trang và ý nghĩa của `nextCursor`.
4. **Ý nghĩa của giá trị rỗng, không có kết quả và trường bị thiếu**. Danh sách rỗng hợp lệ thường trả `200 OK` cùng `items: []`, thay vì mặc định là lỗi `404`.
5. **Quy ước mã hóa URL**: ký tự đặc biệt, dấu cách, dấu `&` nằm trong giá trị phải được percent-encode đúng cách; tránh nối chuỗi URL thủ công từ dữ liệu người dùng.

Phân trang cursor hỗ trợ đọc tập dữ liệu lớn, nhưng không tự bảo đảm snapshot nhất quán nếu dữ liệu thay đổi trong lúc duyệt. Nếu nghiệp vụ đòi hỏi một ảnh chụp dữ liệu tại cùng thời điểm, API cần công bố cơ chế snapshot hoặc dấu mốc phiên bản riêng.

### Có nên gửi JSON body trong GET?

Trong HTTP, nội dung phần thân của yêu cầu GET **không có ngữ nghĩa được định nghĩa chung** và một số trung gian hoặc thư viện có thể từ chối hoặc xử lý khác nhau. Vì vậy, nên truyền bộ lọc thông thường trong URL và tránh dựa vào GET có request body như một hợp đồng tích hợp phổ thông. Khi truy vấn quá phức tạp hoặc dài, có thể thiết kế endpoint tìm kiếm riêng dùng POST với request body, đồng thời công bố rõ ngữ nghĩa, cách retry và caching của endpoint đó. Đừng giả định POST được HTTP bảo đảm safe hoặc idempotent như GET chỉ vì logic hiện tại chủ yếu đọc dữ liệu.

## 4. Cấu trúc request và response GET

Một yêu cầu đọc thường gồm URL, các header mô tả dạng dữ liệu mong muốn và thông tin xác thực nếu tài nguyên được bảo vệ:

```http
GET /v1/orders/o_1045 HTTP/1.1
Host: api.example.test
Accept: application/json
Authorization: Bearer <access_token>
```

Máy chủ xác thực và kiểm tra **quyền trên chính đơn hàng `o_1045`**, sau đó mới cung cấp biểu diễn:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Cache-Control: private, no-store

{
  "id": "o_1045",
  "status": "PROCESSING",
  "totalAmount": 568000,
  "currency": "VND",
  "updatedAt": "2026-11-20T08:30:00Z"
}
```

Các trường `status`, `totalAmount` và `updatedAt` là **dữ liệu được trả về**; GET ở đây không làm trạng thái đơn hàng chuyển thành `PROCESSING`. Phản hồi chỉ phản ánh thông tin mà hệ thống đang quản lý tại thời điểm phục vụ yêu cầu. `Cache-Control: private, no-store` là một lựa chọn thận trọng cho ví dụ dữ liệu đơn hàng nhạy cảm; chính sách cache thực tế phải dựa trên độ nhạy và nhu cầu hiệu năng của API.

Một số header cần phân biệt:

| Thành phần | Vai trò | Lưu ý tích hợp |
|---|---|---|
| `Accept` (request) | Kiểu biểu diễn mà khách chấp nhận | Thí dụ `application/json`; máy chủ có thể trả `406` khi không thể đáp ứng cách thương lượng nội dung. |
| `Authorization` (request) | Thông tin xác thực | Không đưa access token vào URL hay query string. |
| `Content-Type` (response) | Kiểu dữ liệu thực tế được gửi | Khách kiểm tra trước khi parse JSON. |
| `Cache-Control` (response) | Chỉ dẫn đối với bộ nhớ đệm | Có thể dùng `no-store`, `private`, `max-age` theo đặc điểm dữ liệu. |
| `ETag` / `Last-Modified` (response) | Thông tin để kiểm tra thay đổi | Dùng trong yêu cầu đọc có điều kiện. |
| `Vary` (response) | Những header request ảnh hưởng tới lựa chọn biểu diễn | Quan trọng khi cache phục vụ nhiều kiểu biểu diễn/ngôn ngữ. |

### HTTP status phản ánh điều gì?

Mã trạng thái là một phần của hợp đồng; khách không nên chỉ kiểm tra “có body JSON hay không”.

| Trạng thái | Tình huống GET điển hình | Cách xử lý phía khách |
|---|---|---|
| `200 OK` | Đọc thành công, có biểu diễn tài nguyên hoặc danh sách | Parse theo schema đã thống nhất. |
| `206 Partial Content` | Máy chủ đáp ứng yêu cầu lấy một phần nội dung bằng `Range` | Dùng khi có hợp đồng hỗ trợ range; phân trang JSON thông thường không mặc nhiên là `206`. |
| `304 Not Modified` | Yêu cầu có điều kiện và biểu diễn chưa đổi | Tái sử dụng bản đã lưu trong cache; phản hồi `304` không mang response body biểu diễn. |
| `400 Bad Request` | Tham số sai kiểu, giới hạn hoặc cú pháp | Sửa yêu cầu; tránh retry nguyên xi. |
| `401 Unauthorized` | Thiếu hoặc không hợp lệ thông tin xác thực | Thực hiện quy trình xác thực/refresh phù hợp. |
| `403 Forbidden` | Đã biết danh tính nhưng không có quyền truy cập | Không mặc nhiên tự động thử lại. |
| `404 Not Found` | Tài nguyên không tồn tại hoặc API cố tình che giấu sự tồn tại | Không suy đoán chắc chắn tài nguyên đã bị xóa. |
| `406 Not Acceptable` | Không thể cung cấp biểu diễn phù hợp `Accept` | Kiểm tra định dạng yêu cầu. |
| `429 Too Many Requests` | Vượt giới hạn lưu lượng | Tôn trọng `Retry-After` nếu có; giảm tần suất. |
| `500` / `503` | Lỗi máy chủ hoặc dịch vụ chưa sẵn sàng | Retry có giới hạn và backoff khi thích hợp. |

Để xử lý lỗi ổn định, API nên thống nhất schema, chẳng hạn:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/invalid-query",
  "title": "Invalid query parameter",
  "status": 400,
  "detail": "limit must be between 1 and 100",
  "instance": "/v1/products"
}
```

Ví dụ dùng cấu trúc **Problem Details** (`application/problem+json`); đây là một lựa chọn chuẩn hóa thông tin lỗi, không bắt buộc mọi API đều phải dùng đúng schema này. Tránh trả nguyên stack trace, SQL hoặc dữ liệu nhạy cảm trong thông báo lỗi công khai.

## 5. Những hệ quả thiết kế từ tính an toàn của GET

GET có thể xuất hiện trong nhiều luồng nằm ngoài nút “Xem” mà lập trình viên ban đầu hình dung. Trình duyệt, crawler, công cụ kiểm tra liên kết, proxy cache và cơ chế prefetch có thể truy cập URL; client tích hợp có thể gửi lại GET khi timeout. Vì vậy **bất kỳ URL GET nào cũng phải an toàn ngay cả khi được tự động truy cập nhiều lần**.

Xem một thiết kế sai:

```http
GET /v1/orders/o_1045/cancel HTTP/1.1
Host: api.example.test
```

Giả sử request trên chuyển trạng thái đơn hàng thành `CANCELLED`. Một hệ thống quét URL hoặc lần retry vô tình có thể hủy đơn hàng. Cách thiết kế phù hợp hơn là gửi một yêu cầu thao tác có ngữ nghĩa thay đổi, chẳng hạn:

```http
POST /v1/orders/o_1045/cancellation-requests HTTP/1.1
Host: api.example.test
Content-Type: application/json

{
  "reason": "CUSTOMER_REQUEST"
}
```

Endpoint POST này biểu diễn yêu cầu tạo một yêu cầu hủy; API cần định nghĩa trạng thái và cơ chế chống xử lý trùng nếu client có thể retry sau timeout, ví dụ idempotency key cho thao tác nghiệp vụ phù hợp.

Các trường hợp tương tự:

| Tình huống | Cách biểu đạt phù hợp hơn | Vì sao |
|---|---|---|
| `GET /v1/invoices/inv_5/pay` thu tiền | `POST /v1/payments` | Thu tiền là hành động thay đổi trạng thái. |
| `GET /v1/alerts/a_9/mark-read` cập nhật trạng thái đã đọc | `PATCH /v1/alerts/a_9` | Đánh dấu đã đọc có thể ảnh hưởng trạng thái nghiệp vụ của người dùng. |
| `GET /v1/users/u_7/send-welcome-email` gửi email | `POST /v1/users/u_7/welcome-messages` | Gửi thông báo tạo tác động ngoài hệ thống. |
| `GET /v1/reports/r_3` đọc báo cáo đã sẵn có | Giữ GET | Đọc hoặc tải một bản báo cáo đã tồn tại là đúng mục đích. |
| `GET /v1/reports/generate` tạo job xuất dữ liệu mới | `POST /v1/report-jobs` rồi `GET /v1/report-jobs/{id}` để xem kết quả | Tạo tác vụ làm thay đổi trạng thái vận hành và có chi phí xử lý. |

Lưu ý, không phải tên đường dẫn có động từ là đủ kết luận hành vi sai; điều quyết định là **hợp đồng tác động thực tế**. Tương tự, GET không “trở nên hợp lệ” chỉ vì kết quả phụ là một trang HTML hoặc một mã `302`: nếu trước khi chuyển hướng máy chủ đã ghi nhận một lệnh thanh toán, sự vi phạm vẫn tồn tại.

## 6. Caching và GET có điều kiện

Với dữ liệu thường xuyên được đọc, cache giúp giảm độ trễ, giảm tải hệ thống nguồn và tăng khả năng chịu tải cho các client tích hợp. Nhưng việc GET có thể được cache về mặt giao thức **không đồng nghĩa** mọi phản hồi đều nên được lưu hoặc đều được máy khách dùng lại. Cần phối hợp HTTP status, các header cache và mức độ nhạy của dữ liệu.

### Ví dụ: kiểm tra phiên bản sản phẩm bằng ETag

Lần đầu, client nhận:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60
ETag: "product-p_204-v7"

{"id":"p_204","name":"Bình giữ nhiệt 500 ml","price":249000}
```

Khi cần kiểm tra lại sau đó, client gửi **conditional GET**:

```http
GET /v1/products/p_204 HTTP/1.1
Host: api.example.test
Accept: application/json
If-None-Match: "product-p_204-v7"
```

Nếu biểu diễn được chọn vẫn phù hợp với ETag trên, máy chủ có thể trả:

```http
HTTP/1.1 304 Not Modified
ETag: "product-p_204-v7"
Cache-Control: public, max-age=60
```

Client giữ bản biểu diễn cũ của chính tài nguyên đó và cập nhật metadata cache theo quy tắc HTTP. Nếu sản phẩm đã thay đổi, máy chủ trả `200 OK` kèm JSON mới và ETag mới. Yêu cầu có điều kiện có thể tiết kiệm băng thông; nó không có nghĩa lúc nào cũng tránh được xử lý phía máy chủ.

`Last-Modified` kết hợp với `If-Modified-Since` là một cách kiểm tra theo thời gian sửa đổi; `ETag` thường hữu ích khi cần định danh phiên bản biểu diễn chính xác hơn. Hệ thống cần triển khai các validator một cách nhất quán với dữ liệu được trả về.

### Chính sách cache phụ thuộc dữ liệu và người gọi

- **Danh mục công khai** thay đổi không thường xuyên: có thể chọn `Cache-Control: public, max-age=60` hoặc thời gian phù hợp với yêu cầu dữ liệu mới.
- **Đơn hàng chứa dữ liệu cá nhân**: có thể chọn `Cache-Control: private, no-store` để không lưu ở cache; không mặc định áp dụng chính sách cache công khai.
- **Biểu diễn phụ thuộc ngôn ngữ hoặc header khác**: cung cấp `Vary` thích hợp, chẳng hạn `Vary: Accept-Language`, để cache không trộn các biến thể.
- **Nội dung phụ thuộc danh tính**: phân tách quyền truy cập và các bản cache theo đúng hợp đồng xác thực; đặc biệt thận trọng với shared cache và header `Authorization`.

Cache luôn đặt ra đánh đổi giữa **độ mới** và **hiệu năng**. Trong hệ thống giá/tồn kho biến động nhanh, một trang sản phẩm lưu tạm có thể phù hợp để hiển thị, nhưng bước xác nhận đơn hàng vẫn phải kiểm tra lại giá và tồn kho tại hệ thống chịu trách nhiệm ghi nhận giao dịch. Không coi dữ liệu GET vừa đọc là cam kết giao dịch bất biến.

## 7. Bảo mật và độ tin cậy của GET trong tích hợp

### Đọc không có nghĩa là công khai

GET vẫn cần xác thực và phân quyền như mọi thao tác truy cập dữ liệu. Ví dụ khách `customer_a` gọi `GET /v1/orders/o_1045`: API phải kiểm tra khách đó có quyền với chính đơn hàng này hay không, chứ không chỉ kiểm tra access token hợp lệ. Đây là kiểm soát quyền ở **mức đối tượng tài nguyên**.

Nguyên tắc thực hành:

1. Sử dụng HTTPS để bảo vệ dữ liệu và credential trên đường truyền.
2. Gửi token trong header phù hợp, không đặt token, mật khẩu hay mã bí mật trong query string: URL có thể bị lưu trong log, lịch sử, công cụ theo dõi hoặc cache.
3. Giới hạn dữ liệu trong phản hồi theo quyền và nhu cầu hợp đồng; tránh trả trường nội bộ rồi kỳ vọng frontend tự ẩn.
4. Kiểm tra kiểu, giá trị, độ dài tham số và `limit` tối đa để tránh truy vấn tốn tài nguyên hoặc lọc không kiểm soát.
5. Thực thi rate limit và quan sát lỗi `429`, đặc biệt khi nhiều client cùng đọc một tài nguyên nóng.

### Retry và timeout

Vì GET safe/idempotent theo hợp đồng, client có thể **cân nhắc retry** sau lỗi mạng tạm thời. Tuy nhiên, retry vô hạn có thể khuếch đại sự cố; hãy đặt timeout, số lần thử tối đa, exponential backoff và jitter, đồng thời tôn trọng `Retry-After` khi API cung cấp. Không tự động retry lỗi xác thực hoặc lỗi tham số giống như lỗi hạ tầng.

Một vấn đề khác là **tính nhất quán của dữ liệu**. Nếu API đọc từ bản sao chưa đồng bộ, GET có thể trả trạng thái cũ một thời gian dù mỗi lời gọi đều đúng về mặt HTTP. Hợp đồng tích hợp nên nói rõ yêu cầu độ mới: eventual consistency có chấp nhận được không, thời gian chậm tối đa nếu có, và khi nào client cần đọc từ nguồn có bảo đảm mạnh hơn. Ngữ nghĩa GET không tự bảo đảm tính nhất quán tuyến tính hay dữ liệu tức thời.

### Lược đồ và khả năng tương thích

Với một API được nhiều hệ thống sử dụng, cần công bố và giữ ổn định cấu trúc biểu diễn: kiểu trường, đơn vị tiền tệ, timestamp (ví dụ ISO 8601), tên trạng thái, khả năng trường `null` và các trường bắt buộc. Khi tiến hóa API, thêm trường tùy chọn thường dễ tương thích hơn đổi tên hoặc đổi kiểu trường đang được dùng; client nên tránh phụ thuộc vào thứ tự các thuộc tính JSON. Phiên bản URL như `/v1/...` có thể giúp quản lý thay đổi lớn, nhưng không thay thế việc duy trì hợp đồng và chính sách ngừng hỗ trợ rõ ràng.

## 8. Quy trình lựa chọn GET trong một thiết kế API

```mermaid
flowchart TD
    A[Khách cần thực hiện một thao tác] --> B{Mục tiêu là đọc biểu diễn tài nguyên?}
    B -- Không --> C[Thiết kế thao tác ghi bằng phương thức thích hợp]
    B -- Có --> D{Yêu cầu có gây thay đổi nghiệp vụ không?}
    D -- Có --> C
    D -- Không --> E[Thiết kế GET và URI tài nguyên]
    E --> F[Quy định schema, query, quyền truy cập và status]
    F --> G[Quy định cache, độ mới, phân trang và retry]
    G --> H[Kiểm tra bằng thử nghiệm gọi lặp và truy cập tự động]
```

Trong một buổi review hợp đồng API, đội triển khai có thể dùng các câu hỏi sau:

- Sau khi GET thành công, có bất kỳ bản ghi nghiệp vụ, số dư, tồn kho, trạng thái xử lý hoặc thông báo nào bị thay đổi do chính yêu cầu này không?
- Nếu proxy, crawler hoặc client gọi cùng URL nhiều lần, có phát sinh hành động nghiệp vụ ngoài ý muốn không?
- Cùng một URL có ý nghĩa rõ ràng là một tài nguyên/tập tài nguyên, và tham số truy vấn có được định nghĩa đầy đủ không?
- Người gọi có thể nhận những mã trạng thái nào, body lỗi có nhất quán không, và API xử lý danh sách rỗng ra sao?
- Dữ liệu có thể cache không, cache theo quyền của ai, và dữ liệu phải mới đến mức nào?
- Khi kết quả quá lớn hoặc hệ thống tạm thời lỗi, client có phân trang, timeout và retry có giới hạn không?

## 9. Bài tập áp dụng: hệ thống quản lý đơn hàng

Một cửa hàng trực tuyến kết nối ứng dụng chăm sóc khách hàng với dịch vụ đơn hàng. Đội phát triển đề xuất bốn endpoint:

```text
A. GET  /v1/orders/o_1045
B. GET  /v1/orders?status=PROCESSING&limit=50
C. GET  /v1/orders/o_1045/mark-delivered
D. GET  /v1/orders/o_1045/events
```

**Hãy đánh giá:** yêu cầu nào phù hợp với GET, yêu cầu nào cần thiết kế lại? Những điều khoản nào phải bổ sung để ứng dụng chăm sóc khách hàng sử dụng an toàn?

**Gợi ý đáp án:**

- **A** phù hợp nếu chỉ trả biểu diễn đơn hàng; phải kiểm soát quyền xem theo đơn hàng, định nghĩa trường trả về, lỗi `401`/`403`/`404` và độ mới cần thiết.
- **B** phù hợp nếu chỉ lọc và đọc danh sách; phải định nghĩa giá trị `status`, giới hạn `limit`, thứ tự, phân trang và cơ chế xử lý tập rỗng.
- **C** không phù hợp nếu việc gọi làm trạng thái vận chuyển thành `DELIVERED`. Có thể dùng một thao tác cập nhật được thiết kế riêng, ví dụ `PATCH /v1/orders/o_1045` với nội dung thay đổi trạng thái và kiểm tra quy tắc nghiệp vụ; nếu đây là xác nhận có lịch sử riêng, có thể cân nhắc `POST /v1/orders/o_1045/delivery-confirmations`.
- **D** phù hợp nếu đọc lịch sử sự kiện đã tồn tại. Nếu tên “events” được dùng để phát sinh sự kiện mới thì phải đổi thiết kế theo đúng hành vi ghi.

Khi kiểm thử, không chỉ kiểm tra dữ liệu trả về: hãy ghi lại trạng thái đơn hàng trước và sau một hoặc nhiều yêu cầu GET. Dữ liệu quan sát nghiệp vụ phải giữ nguyên khi không có tác nhân khác tác động. Đồng thời kiểm tra quyền truy cập giữa hai khách hàng, dữ liệu trả về khi `status` không hợp lệ, trang cuối cùng, lỗi tạm thời và header cache để bảo đảm hợp đồng được thực hiện trọn vẹn.

## 10. Ghi nhớ

**GET diễn đạt ý định đọc biểu diễn của tài nguyên, không yêu cầu thay đổi trạng thái nghiệp vụ.** Tính safe làm GET thích hợp cho liên kết, truy cập tự động và tải trước; tính idempotent tạo cơ sở để retry có kiểm soát; caching và conditional GET có thể giúp tiết kiệm tài nguyên khi chính sách cho phép. Một hợp đồng GET tốt còn cần xác định URI, query, schema, mã lỗi, phân quyền, độ mới dữ liệu và khả năng tương thích. Bất kỳ hành động nào như thanh toán, hủy đơn, gửi thông báo hoặc tạo tác vụ đều phải được thiết kế theo ngữ nghĩa thay đổi phù hợp.

**Tham chiếu chuyên môn:** [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) (phương thức GET, safe, idempotent, conditional requests và status); [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111) (cơ chế và chính sách cache); [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457) (cấu trúc lỗi).
