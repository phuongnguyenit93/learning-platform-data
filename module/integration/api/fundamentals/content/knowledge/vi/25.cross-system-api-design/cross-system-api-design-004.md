# Phân định trách nhiệm của API gateway, BFF và dịch vụ nghiệp vụ

Một hệ thống bán hàng có thể phục vụ ứng dụng di động, website quản trị và đối tác bên ngoài qua cùng một tập API. Ứng dụng di động cần dữ liệu gọn và ít lượt gọi; đối tác cần hợp đồng tích hợp ổn định; hệ thống đặt hàng phải kiểm tra tồn kho, giá và quyền thao tác. Nếu không phân chia rõ trách nhiệm, logic có thể bị lặp ở nhiều nơi: gateway bắt đầu kiểm tra tồn kho, BFF tự quyết định giá bán, còn dịch vụ nghiệp vụ lại phải hiểu từng kiểu màn hình.

Ba lớp thường gặp ở ranh giới nhiều hệ thống là **API gateway**, **Backend for Frontend (BFF)** và **dịch vụ nghiệp vụ** (*domain/business service*). Mỗi lớp giải quyết một nhóm vấn đề khác nhau:

- **API gateway** kiểm soát cách request đi vào hệ thống và áp dụng các chính sách giao tiếp chung.
- **BFF** tạo một giao diện API phù hợp với nhu cầu của một nhóm client cụ thể, thường bằng cách phối hợp dữ liệu từ các dịch vụ.
- **Dịch vụ nghiệp vụ** thực thi quy tắc của miền nghiệp vụ, quản lý trạng thái và bảo vệ tính đúng đắn của dữ liệu.

Không phải hệ thống nào cũng cần đủ ba lớp. Giá trị của cách phân định nằm ở việc xác định **ai có quyền quyết định điều gì** và **ai chịu trách nhiệm khi hành vi đó sai**.

## 1. Nhận diện vai trò qua câu hỏi mà mỗi lớp trả lời

| Câu hỏi | Lớp chịu trách nhiệm chính | Giải thích |
| --- | --- | --- |
| Request được phép đi vào hệ thống qua cửa nào, với giới hạn lưu lượng nào? | API gateway | Chính sách tại ranh giới mạng và lưu lượng chung |
| Client di động cần lấy dữ liệu từ những nguồn nào để dựng một màn hình? | BFF | Phối hợp và định dạng dữ liệu theo trải nghiệm client |
| Ai được quyền hủy một đơn hàng đã thanh toán? | Dịch vụ nghiệp vụ | Quyền phụ thuộc chủ sở hữu, trạng thái đơn và chính sách nghiệp vụ |
| Một đơn hàng có đủ tồn kho và đúng giá để xác nhận hay không? | Dịch vụ nghiệp vụ | Quy tắc có ảnh hưởng đến trạng thái và giao dịch |
| Một API phiên bản cũ được định tuyến tới hệ thống nào? | API gateway, với chính sách do nhóm API quản lý | Định tuyến; phần tương thích dữ liệu vẫn cần được thiết kế tại lớp sở hữu hợp đồng |
| Màn hình cần hiển thị tên, ảnh và giá sản phẩm trong một response ra sao? | BFF | Định dạng theo client; giá gốc do dịch vụ có thẩm quyền cung cấp |
| Request đã thất bại ở hop nào và kéo dài bao lâu? | Tất cả các lớp | Mỗi lớp ghi tín hiệu quan sát và truyền ngữ cảnh truy vết |

Một cách tự kiểm tra hữu ích là hỏi: *Nếu ngày mai thay giao diện từ mobile sang web, quy tắc này có cần đổi không?* Nếu chỉ cấu trúc response hoặc số lượt gọi thay đổi, đó thường là việc của BFF. Nếu quy tắc “không được hủy đơn đã giao” vẫn giữ nguyên với mọi client, nó thuộc về dịch vụ nghiệp vụ. Nếu thay đổi liên quan đến TLS, quota hay chính sách route đầu vào, đó thường là việc của gateway.

## 2. Kiến trúc tham chiếu: cùng một nghiệp vụ, nhiều lối truy cập

```mermaid
flowchart LR
    Mobile["Ứng dụng mobile"] --> Gateway["API gateway"]
    Web["Website"] --> Gateway
    Partner["Đối tác tích hợp"] --> Gateway

    Gateway --> MobileBFF["Mobile BFF"]
    Gateway --> WebBFF["Web BFF"]
    Gateway --> Order["Order service"]
    MobileBFF --> Catalog["Catalog service"]
    MobileBFF --> Quote["Quote service"]
    MobileBFF --> Order
    WebBFF --> Catalog
    WebBFF --> Order
    Order --> Inventory["Inventory service"]
    Order --> Payment["Payment service"]
```

Sơ đồ minh họa một lựa chọn triển khai, không phải cấu trúc bắt buộc:

1. Client gửi HTTPS request đến gateway. Gateway nhận diện endpoint, kiểm tra chính sách đầu vào và chuyển tiếp tới backend phù hợp.
2. Gateway chuyển request mobile/web đến BFF tương ứng nếu client cần API được tối ưu riêng.
3. BFF có thể gọi một hay nhiều dịch vụ để tạo dữ liệu hiển thị; với thao tác thay đổi trạng thái, BFF chuyển yêu cầu tới dịch vụ chịu trách nhiệm.
4. Đối tác sử dụng hợp đồng nghiệp vụ ổn định có thể đi **qua gateway trực tiếp tới dịch vụ API** mà không cần BFF.
5. Khi tạo đơn hàng, Order service phối hợp với Inventory/Payment theo quy trình nghiệp vụ đã thiết kế. Việc có cần workflow bất đồng bộ, giao dịch cục bộ hay cơ chế bù trừ phụ thuộc ranh giới dữ liệu và tính nhất quán của hệ thống.

Trong triển khai thực tế, đường gọi nội bộ giữa BFF và dịch vụ có thể đi qua mạng dịch vụ hoặc cổng nội bộ. Không mặc nhiên buộc mọi lời gọi nội bộ quay trở lại public gateway; việc đó có thể tạo thêm độ trễ và rủi ro phụ thuộc không cần thiết.

## 3. API gateway: chính sách giao tiếp tại ranh giới

API gateway thường là điểm vào chung cho API công khai hoặc API được quản lý. Gateway có thể là một sản phẩm chuyên dụng, reverse proxy với chính sách bổ sung, hoặc thành phần trong nền tảng API management. Cần phân biệt **nhiệm vụ giao tiếp chung** với **quyết định nghiệp vụ**.

### Công việc phù hợp với gateway

| Nhiệm vụ | Ví dụ triển khai | Giới hạn cần nhớ |
| --- | --- | --- |
| Kết thúc TLS, bảo vệ kết nối, định tuyến | `POST /v1/orders` được route tới Order API | Không xác nhận đơn hàng thay dịch vụ |
| Xác thực đầu vào ở mức chung | Kiểm tra chữ ký JWT, thời hạn, `issuer` và `audience` phù hợp | Dịch vụ vẫn phải thực hiện ủy quyền theo tài nguyên/nghiệp vụ |
| Chính sách quota, rate limiting | Giới hạn số request theo nhóm client hoặc khóa đã xác thực | Giới hạn lưu lượng không đồng nghĩa kiểm tra hạn mức nghiệp vụ |
| Kiểm soát CORS, kích thước request, header | Chỉ chấp nhận origin, method và kích thước phù hợp | Không thay thế kiểm tra dữ liệu nghiệp vụ |
| Phân tuyến theo phiên bản, canary | Tách lưu lượng của `/v1` và `/v2` | Không tự biến đổi tùy tiện ý nghĩa của hợp đồng |
| Correlation và quan sát tại edge | Ghi thời gian phản hồi, route template, mã HTTP, trace context | Không ghi token hoặc dữ liệu nhạy cảm vào metric/log |

Ví dụ, gateway có thể từ chối một request không có thông tin xác thực với `401 Unauthorized`, hoặc trả `429 Too Many Requests` khi vượt giới hạn. Nhưng một request hợp lệ về token vẫn có thể cố hủy đơn hàng của người khác. Quyết định có được hủy hay không phải được kiểm tra tại nơi có đủ ngữ cảnh về chủ sở hữu và trạng thái đơn hàng.

Gateway có thể thực hiện các phép biến đổi giao thức hoặc header mang tính kỹ thuật, ví dụ bỏ một header không an toàn hoặc chuẩn hóa `X-Request-Id`. Nếu gateway phải truy vấn nhiều bảng nghiệp vụ để quyết định giá hoặc trạng thái đơn, trách nhiệm đã lệch khỏi ranh giới của nó.

**Quy tắc:** Gateway quyết định cách request **được tiếp nhận và chuyển tới hệ thống**; dịch vụ nghiệp vụ quyết định thao tác đó **có hợp lệ và được thực hiện hay không**.

## 4. BFF: hợp đồng được thiết kế theo nhu cầu của client

BFF (*Backend for Frontend*) là backend phục vụ một nhóm frontend có nhu cầu tương đối riêng: mobile, web, kiosk hoặc một loại ứng dụng cụ thể. BFF không nhất thiết là một microservice riêng cho mỗi màn hình; nên tách theo **nhu cầu phát triển, nhịp phát hành, bảo mật và hình thức dữ liệu** đủ khác biệt để biện minh cho chi phí vận hành.

### Khi BFF tạo ra giá trị

Giả sử màn hình “Xem trước thanh toán” cần ảnh sản phẩm từ Catalog, báo giá từ Quote service và thông tin giao hàng từ Customer service. Nếu mobile trực tiếp gọi ba API từ ba miền dữ liệu, frontend phải tự xử lý xác thực, thứ tự, timeout và ghép response. BFF có thể cung cấp một API dành cho màn hình:

```http
GET /mobile/checkout-preview?sku=SKU-123&quantity=2
Authorization: Bearer <access-token>
```

```json
{
  "product": {
    "sku": "SKU-123",
    "displayName": "Binh giu nhiet",
    "thumbnailUrl": "https://cdn.example.test/items/SKU-123.png"
  },
  "quote": {
    "quoteId": "quote-908",
    "totalAmount": 380000,
    "currency": "VND",
    "expiresAt": "2026-11-27T14:30:00Z"
  },
  "shippingAddressPreview": "Quan 1, TP.HCM"
}
```

BFF quyết định các **trường nào frontend cần**, thứ tự hiển thị hoặc cách rút gọn dữ liệu. Quote service quyết định giá, hiệu lực báo giá và quy tắc tính tiền. Customer service quản lý địa chỉ đã đăng ký. Các giá trị minh họa trong response chỉ phục vụ ví dụ, không đại diện một báo giá thực.

BFF có thể:

- Kết hợp dữ liệu từ nhiều dịch vụ, thực hiện các lời gọi độc lập song song khi phù hợp, giảm số lần kết nối từ client.
- Ánh xạ hợp đồng nội bộ sang dữ liệu phù hợp mobile/web, chẳng hạn danh sách thành các thẻ UI hoặc cursor thành cơ chế phân trang mà client hỗ trợ.
- Áp dụng cache cho dữ liệu hiển thị có chính sách độ mới rõ ràng, đặc biệt với tài nguyên công khai; dữ liệu theo người dùng phải phân vùng cache phù hợp.
- Giữ một số xử lý phiên đăng nhập dành riêng cho frontend, ví dụ mô hình BFF giữ token ở server và dùng cookie an toàn cho trình duyệt. Khi dùng cookie phiên phải bảo vệ trước CSRF, thiết lập `HttpOnly`, `Secure` và chính sách `SameSite` thích hợp.
- Thiết kế hành vi khi **thành phần không thiết yếu** không phản hồi, chẳng hạn ẩn danh sách gợi ý mà vẫn tải thông tin sản phẩm chính.

BFF **không nên** là nơi quyết định khách còn đủ tiền, đơn có được hủy, còn hàng thật hay giá có hợp lệ. Nếu nhiều BFF cùng cài một quy tắc đó, quy tắc sẽ dễ lệch giữa mobile và web. Quyết định ảnh hưởng đến dữ liệu hoặc quyền thao tác phải do dịch vụ nghiệp vụ có thẩm quyền thực hiện.

Một BFF chỉ phát lại nguyên xi một API đơn giản cũng có thể không mang lại lợi ích. Khi client web, mobile và đối tác đều dùng cùng một hợp đồng ổn định, gateway cộng dịch vụ nghiệp vụ có thể là đủ.

## 5. Dịch vụ nghiệp vụ: nơi bảo vệ tính đúng đắn và sở hữu trạng thái

Dịch vụ nghiệp vụ được thiết kế quanh một năng lực rõ ràng, ví dụ Đơn hàng, Kho, Thanh toán hoặc Báo giá. Nó sở hữu quy tắc và dữ liệu trong ranh giới của mình; các lớp phía trước có thể kiểm tra dữ liệu cơ bản để giảm tải nhưng không được làm thay vai trò xác nhận cuối cùng.

**Những quyết định nên đặt ở dịch vụ nghiệp vụ:**

- Giá được áp dụng có đúng với chính sách và thời điểm tạo đơn không?
- Đơn đang ở trạng thái nào và trạng thái nào có thể chuyển tiếp?
- Người dùng hiện tại có quyền xem, sửa hoặc hủy tài nguyên đó không?
- Yêu cầu tạo đơn được gửi lại cùng `Idempotency-Key` có phải là cùng một thao tác không?
- Phải ghi dữ liệu nào trong một giao dịch cục bộ? Nếu cần cập nhật nhiều hệ thống, dùng workflow, event hay hành động bù trừ nào?
- Khi Inventory hoặc Payment lỗi, phải giữ đơn ở trạng thái nào để không báo thành công sai?

Ví dụ một thao tác tạo đơn từ ứng dụng:

```http
POST /mobile/orders
Authorization: Bearer <access-token>
Idempotency-Key: 4dd17a9c-6f2e-4ef0-b91e-7e00c694afcb
Content-Type: application/json

{
  "quoteId": "quote-908",
  "deliveryAddressId": "addr-31"
}
```

| Lớp | Xử lý yêu cầu tạo đơn |
| --- | --- |
| Gateway | Kiểm tra policy kết nối/xác thực, quota và định tuyến |
| Mobile BFF | Kiểm tra cấu trúc dữ liệu đầu vào phục vụ client, ánh xạ hợp đồng rồi chuyển `Idempotency-Key` và danh tính đã xác thực đến Order service qua kênh an toàn |
| Order service | Kiểm tra chủ sở hữu địa chỉ, hiệu lực quote, chính sách đặt hàng, trạng thái tồn kho và idempotency; ghi hoặc điều phối tiến trình đơn |
| Inventory/Payment | Chịu trách nhiệm đối với tồn kho/thanh toán trong ranh giới nghiệp vụ tương ứng |

Khi Order service tạo đơn thành công, BFF mới trả kết quả tương ứng, chẳng hạn `201 Created` và `Location` tới tài nguyên trên API của client. Nếu hệ thống chỉ tiếp nhận yêu cầu rồi xử lý bất đồng bộ, nên dùng `202 Accepted` với mã theo dõi và trạng thái đang xử lý; BFF không được tự đổi thành `201` khi chưa có xác nhận tạo đơn.

```mermaid
sequenceDiagram
    participant C as Mobile client
    participant G as API gateway
    participant B as Mobile BFF
    participant O as Order service
    participant I as Inventory service
    C->>G: POST /mobile/orders + Idempotency-Key
    Note over G: Xác thực chung, quota, định tuyến
    G->>B: Request đã qua chính sách edge
    B->>O: CreateOrder(quoteId, identity, key)
    Note over O: Kiểm tra quyền, quote, trạng thái, idempotency
    O->>I: Yêu cầu nghiệp vụ theo quy trình đặt hàng
    I-->>O: Kết quả tồn kho
    O-->>B: Kết quả tạo đơn hoặc lỗi nghiệp vụ
    B-->>G: HTTP response theo hợp đồng mobile
    G-->>C: HTTP response
```

Sơ đồ rút gọn chưa thể hiện cơ chế thanh toán, giao dịch phân tán hay bước bù trừ; những phần đó phải được thiết kế ở luồng nghiệp vụ tương ứng. BFF chỉ phối hợp **lời gọi phục vụ client**, không trở thành bộ điều phối giao dịch phân tán chỉ vì nó gọi nhiều backend.

## 6. Xác thực, ủy quyền và danh tính qua nhiều lớp

“Gateway đã kiểm tra JWT” không có nghĩa các dịch vụ phía trong được bỏ qua ủy quyền. Có ít nhất hai câu hỏi khác nhau:

1. **Xác thực (authentication):** Ai đang gọi? Token hoặc phiên có hợp lệ không?
2. **Ủy quyền (authorization):** Chủ thể đó có quyền thực hiện **hành động này trên tài nguyên này ở trạng thái hiện tại** hay không?

Gateway thường xử lý bước xác thực và các điều kiện chung, ví dụ token có audience đúng API, yêu cầu có scope cơ bản hay không. Dịch vụ nghiệp vụ kiểm tra quyền theo tài nguyên: tài khoản A có sở hữu đơn X không, đơn đã khóa có còn được sửa không. BFF có thể kiểm tra quyền cần thiết cho giao diện để trả thông báo sớm, nhưng kiểm tra ở BFF không thay thế kiểm tra của dịch vụ.

### Tránh nhầm tin vào header từ client

Giả sử frontend gửi `X-User-Id: 123`. Nếu Order service tin nguyên header này, người gọi có thể thay thành `X-User-Id: 456` để mạo danh. Cách thiết kế an toàn hơn:

- Gateway loại bỏ các identity header do bên ngoài tự cung cấp, xác thực credentials và truyền ngữ cảnh danh tính qua cơ chế nội bộ được bảo vệ.
- Dịch vụ chỉ chấp nhận ngữ cảnh danh tính từ thành phần đáng tin cậy, qua xác thực service-to-service hoặc token ủy quyền có thể kiểm chứng; không mở đường mạng cho caller bên ngoài đi thẳng vào endpoint tin header nội bộ.
- BFF chuyển tiếp đúng ngữ cảnh người dùng, không tự nâng scope hoặc sử dụng quyền dịch vụ để vượt qua ràng buộc của người dùng.
- Các service kiểm tra tenant/resource ownership theo dữ liệu có thẩm quyền, nhất là trong môi trường đa khách hàng (*multi-tenant*).

Khi dùng token delegation hoặc token exchange, cần xác định chính xác audience, thời hạn sống và quyền tối thiểu theo từng hop. Những chi tiết triển khai này phụ thuộc cơ chế danh tính được chọn. Tuyệt đối không ghi access token, API key hay secret vào log, metric hoặc thông báo lỗi.

## 7. Chia trách nhiệm về lỗi, timeout và độ tin cậy

Trong hệ thống nhiều hop, mỗi lớp có thể thất bại vì nguyên nhân khác nhau. HTTP response cuối cùng phải phản ánh đúng hợp đồng công khai và không che giấu lỗi nghiệp vụ thành thành công giả.

| Tình huống | Nguồn quyết định | HTTP thường phù hợp | Điều cần giữ rõ |
| --- | --- | --- | --- |
| Thiếu hoặc token đầu vào không hợp lệ | Gateway hoặc lớp xác thực | `401 Unauthorized` | Không tiết lộ thông tin token nhạy cảm |
| Vượt giới hạn request tại edge | Gateway | `429 Too Many Requests` | Có thể kèm `Retry-After` khi xác định được |
| Người dùng không được hủy đơn này | Order service | `403 Forbidden`, hoặc `404` nếu chính sách tránh lộ sự tồn tại tài nguyên | Ủy quyền theo tài nguyên |
| Quote đã hết hiệu lực hoặc trạng thái đơn xung đột | Order service | `409 Conflict` (tùy hợp đồng có thể dùng `422` cho yêu cầu không hợp lệ về mặt ngữ nghĩa) | Mã lỗi ổn định để client biết cách xử lý |
| Dịch vụ cần thiết không đáp ứng | BFF hoặc gateway, tùy hop phát hiện | `502 Bad Gateway`, `503 Service Unavailable` hoặc `504 Gateway Timeout` tùy nguyên nhân | Không báo tạo đơn thành công nếu chưa xác nhận |
| Dữ liệu gợi ý không tải được nhưng trang vẫn sử dụng được | BFF | Có thể `200 OK` với trường gợi ý vắng mặt hoặc cờ partial **nếu hợp đồng công bố rõ** | Không áp dụng xuống cấp này cho dữ liệu bắt buộc như giá xác nhận |

**Timeout và retry:** Gateway nên có timeout cho upstream; BFF phải có ngân sách thời gian cho toàn bộ response, chia hợp lý cho các lời gọi phía sau. Dịch vụ cũng đặt timeout cho dependency. Retry có thể làm tăng tải và tạo hành vi trùng lặp: với request tạo/sửa dữ liệu, chỉ thử lại khi ngữ nghĩa idempotency và cơ chế lưu khóa trùng lặp đã được thiết kế đúng ở dịch vụ. Không giả định gửi lại `POST` là an toàn chỉ vì có `Idempotency-Key` trong header; bên nhận phải thực sự thực thi logic chống trùng.

Một BFF kết hợp ba lời gọi tuần tự có độ trễ xấp xỉ tổng thời gian của ba lời gọi cộng chi phí mạng và xử lý. Khi hai lời gọi độc lập được thực hiện song song, tổng thời gian có thể gần bằng lời gọi chậm hơn cộng chi phí điều phối. Tuy nhiên, tăng fan-out cũng tăng số kết nối, khả năng khuếch đại tải và số điểm thất bại. Cần giới hạn đồng thời, timeout và áp dụng cache/chính sách xuống cấp phù hợp.

Chính sách cache cũng đi theo ranh giới trách nhiệm: gateway phù hợp cache nội dung công khai theo HTTP nếu có chính sách đúng; BFF có thể cache dữ liệu trình bày có phạm vi rõ; dịch vụ nghiệp vụ quyết định dữ liệu nào được xem là nguồn chân lý và khi nào dữ liệu cũ không còn chấp nhận được. Với thông tin theo người dùng, cache key và quyền truy cập phải ngăn trả dữ liệu chéo tài khoản.

## 8. Hợp đồng API, phiên bản và quan sát end-to-end

Ở ranh giới nhiều hệ thống, “một request” thường xuyên đi qua nhiều hợp đồng:

| Hợp đồng | Ai quản lý | Mối quan tâm |
| --- | --- | --- |
| API công khai của đối tác | Nhóm sở hữu API/sản phẩm và dịch vụ nghiệp vụ, phối hợp với gateway | URI, HTTP method, dữ liệu, mã lỗi, tương thích và phiên bản dài hạn |
| API dành cho mobile/web | Nhóm client và BFF | Mẫu dữ liệu phù hợp giao diện, tốc độ phản hồi, cách phân trang và hiển thị lỗi |
| API nội bộ giữa BFF và dịch vụ | Hai nhóm sở hữu endpoint gọi/được gọi | Schema chuẩn, quyền, timeout, retry và cơ chế thay đổi hợp đồng |
| API hoặc event giữa các dịch vụ nghiệp vụ | Các nhóm sở hữu miền tương ứng | Tính đúng đắn nghiệp vụ, nhất quán, idempotency và tương thích event |

Ví dụ, gateway có thể định tuyến `/v1/orders` sang một backend đã hỗ trợ phiên bản tương ứng. Nhưng việc xóa trường `priceCurrency` hoặc đổi ý nghĩa `status` phải được xử lý như **thay đổi hợp đồng**, không thể mặc nhiên coi gateway rewrite URL là đã bảo đảm tương thích. BFF được phép đổi hình dạng response cho một phiên bản client, nhưng nguồn dữ liệu và quy tắc nghiệp vụ vẫn phải tuân theo hợp đồng nội bộ và các cam kết hiện hành.

### Cùng một dấu vết, ba góc quan sát

Để tìm nguyên nhân khi request chậm, các lớp cần truyền trace context có kiểm soát và thống nhất correlation ID. Ví dụ:

```text
client → gateway (edge: 8 ms)
       → BFF (aggregation: 145 ms)
         → Catalog service (20 ms)
         → Quote service (120 ms)
       ← HTTP 200
```

Số liệu minh họa cho thấy BFF không nhất thiết là nguồn gây trễ; một dependency có thể quyết định độ trễ của response. Nên có:

- **Gateway:** request rate, mã trạng thái HTTP, thời gian tại edge, lỗi xác thực/limiting, backend đích.
- **BFF:** thời gian tạo response, mức fan-out, timeout theo dependency, số lần trả nội dung partial đã được cho phép.
- **Dịch vụ nghiệp vụ:** độ trễ endpoint, tỷ lệ lỗi nghiệp vụ, số lần xung đột trạng thái, trạng thái workflow và dependency quan trọng.

Metric nên dùng nhãn có số lượng giá trị được kiểm soát, ví dụ `route="/orders/{orderId}"`, `method="GET"` và `status_class="5xx"`. Tránh tạo một time series cho từng `order_id`, `user_id` hoặc `trace_id`. Những ID này, nếu được phép lưu, phù hợp hơn với trace/log có bảo vệ quyền truy cập. Các dashboard đa lớp cần phân biệt lỗi do edge, lỗi BFF và lỗi nguồn nghiệp vụ để tránh đổ mọi `5xx` cho “API”.

## 9. Những cách phân lớp dễ gây sự cố

### Đưa mọi logic vào gateway

Gateway bị biến thành nơi định giá, kiểm tra tồn kho, lưu trạng thái phiên hoặc ghép nhiều request nghiệp vụ. Kết quả là thay đổi nhỏ trong chính sách đặt hàng có thể đòi hỏi cấu hình lại điểm vào của toàn hệ thống, khó kiểm thử và mở rộng độc lập. Giữ gateway ở vai trò chính sách giao tiếp; đưa quy tắc nghiệp vụ về dịch vụ sở hữu miền.

### Biến BFF thành “dịch vụ nghiệp vụ thứ hai”

Mobile BFF và Web BFF cùng tự tính phí vận chuyển, chiết khấu hoặc điều kiện hoàn tiền. Khi một nơi được sửa mà nơi kia chưa sửa, cùng một đơn có thể nhận kết quả khác nhau. Hai BFF nên nhận giá/điều kiện từ dịch vụ có thẩm quyền, sau đó định dạng riêng để hiển thị.

### Chỉ kiểm tra quyền ở gateway

Gateway biết token hợp lệ nhưng không biết chủ sở hữu đơn hoặc quy tắc hủy đơn đang thay đổi. Nếu service bỏ qua ủy quyền, đường truy cập nội bộ hoặc lỗi route có thể vượt qua lớp kiểm tra duy nhất. Áp dụng phòng vệ theo lớp: gateway xác thực/chính sách chung, service xác minh quyền nghiệp vụ.

### BFF gom quá nhiều lời gọi và trạng thái

Một endpoint tổng hợp hàng chục dependency sẽ chậm khi một dependency treo, khó đặt thời hạn phản hồi và có thể gây hiệu ứng dây chuyền. Tách dữ liệu bắt buộc và không bắt buộc; giới hạn fan-out, đặt timeout, áp dụng cache hợp lý và xem lại ranh giới dịch vụ nếu một tác vụ nghiệp vụ luôn cần phối hợp quá nhiều nguồn.

### Tạo đủ ba lớp chỉ vì sơ đồ kiến trúc

Một API đơn giản phục vụ duy nhất đối tác có thể chỉ cần gateway và Order service. Bổ sung BFF khi nó thực sự giải quyết khác biệt client, bảo mật phiên hoặc ghép dữ liệu. Mỗi lớp mới mang thêm hop mạng, pipeline triển khai, khả năng lỗi và trách nhiệm vận hành.

## 10. Bài tập quyết định nơi đặt chức năng

Xét hệ thống quản lý đơn hàng có web, mobile và đối tác ERP. Hãy thử tự phân vai trước khi xem lời giải:

| Yêu cầu | Nơi chịu trách nhiệm chính | Vì sao? |
| --- | --- | --- |
| Chặn client gửi quá 100 request/phút theo một loại quota chung | Gateway | Chính sách lưu lượng tại điểm vào |
| Gom ảnh từ Catalog và báo giá từ Quote thành một response ngắn cho mobile | Mobile BFF | Tối ưu trải nghiệm và hình dạng dữ liệu |
| Không cho đơn ở trạng thái `DELIVERED` quay lại `DRAFT` | Order service | Bất biến trạng thái nghiệp vụ |
| Kiểm tra đối tác có quyền tạo đơn cho đúng tenant | Order service, dựa trên danh tính đã xác thực | Quyền gắn với tài nguyên và miền nghiệp vụ |
| Đổi một trường hiển thị từ snake_case sang camelCase riêng cho mobile | Mobile BFF | Biến đổi trình bày không đổi ý nghĩa nghiệp vụ |
| Tách lưu lượng `/v2/orders` tới backend tương ứng | Gateway | Định tuyến theo phiên bản đã công bố |
| Bảo đảm request tạo đơn gửi lại không tạo hai đơn | Order service | Tính đúng đắn trạng thái và lưu idempotency |
| Cho dashboard nhận diện request chậm từ đầu đến cuối | Cả ba lớp | Trace context xuyên suốt, mỗi lớp cung cấp span/metric tương ứng |

Khi đề xuất thêm tính năng mới, có thể thực hiện quy trình ngắn sau:

1. **Định nghĩa quyết định cần thực hiện:** định tuyến/chính sách chung, biến đổi theo client hay quy tắc nghiệp vụ?
2. **Xác định nguồn chân lý:** dữ liệu và trạng thái do service nào sở hữu? Ai có thể thực sự xác nhận quyền và điều kiện?
3. **Viết hợp đồng request-response:** URI, method, schema, mã lỗi, phiên bản và trách nhiệm tương thích của mỗi điểm gọi.
4. **Thiết kế đường lỗi:** timeout, retry, trạng thái bất đồng bộ, idempotency và hành vi khi dependency không sẵn sàng.
5. **Đo chi phí của tầng trung gian:** số hop, số lời gọi backend, latency, vận hành, phân quyền và khả năng truy vết.

**Điểm cốt lõi:** Gateway bảo vệ và điều phối **đường vào**; BFF định hình **trải nghiệm client**; dịch vụ nghiệp vụ bảo vệ **quy tắc và trạng thái thực**. Khi mỗi thay đổi được đặt ở lớp có đủ thông tin và quyền quyết định, hệ thống API nhiều phía sẽ dễ phát triển độc lập, kiểm soát lỗi và giữ hợp đồng tích hợp nhất quán hơn.
