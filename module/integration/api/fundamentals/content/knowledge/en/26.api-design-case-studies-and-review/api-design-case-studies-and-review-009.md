# Rà soát một hợp đồng về bảo mật, độ tin cậy, hiệu năng và tương thích

Thiết kế API là thiết kế **hợp đồng giao tiếp giữa các hệ thống**: bên gọi cần biết cách gửi request, cách diễn giải response, điều kiện thành công, lỗi có thể xuất hiện và việc nâng cấp sẽ ảnh hưởng thế nào tới ứng dụng đã tích hợp. Một API trả JSON đúng schema vẫn có thể nguy hiểm nếu để lộ dữ liệu khách hàng, tạo đơn trùng khi retry, xử lý quá chậm dưới tải hoặc thay đổi hành vi khiến đối tác cũ ngừng hoạt động.

Bài học này thực hành **rà soát một hợp đồng API xuyên suốt bốn khía cạnh**: bảo mật, độ tin cậy, hiệu năng và tương thích. Thay vì xem chúng như bốn danh sách rời rạc, ta dùng một tình huống tích hợp đơn hàng để chỉ ra mỗi quyết định tác động đến các phần còn lại. Những giá trị thời gian, giới hạn và định danh dưới đây là **giả định minh họa**, cần thay bằng dữ liệu đo, chính sách và năng lực thực tế của hệ thống khi triển khai.

## 1. Bối cảnh và bản hợp đồng đầu tiên

Một nền tảng bán hàng mở API tạo đơn để đối tác ERP gửi đơn hàng từ hệ thống riêng. ERP có thể mất kết nối và phải thử lại. Một đối tác khác có thể đồng thời gửi hàng trăm đơn trong đợt cao điểm. Các đơn cần kiểm tra giá, quyền sử dụng địa chỉ giao hàng, tình trạng sản phẩm và tồn kho trước khi được xác nhận.

Nhóm phát triển đưa ra bản hợp đồng ban đầu:

```http
POST /v1/orders?api_key=key_example_123 HTTP/1.1
Content-Type: application/json

{
  "customerId": "customer-887",
  "items": [
    { "sku": "SKU-101", "quantity": 2, "unitPrice": 125000 }
  ],
  "shippingAddressId": "address-41"
}
```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "success": true,
  "orderId": "order-901",
  "message": "Created"
}
```

Tài liệu hiện chỉ ghi: “Gửi lại request nếu lỗi; trả danh sách tối đa 10.000 đơn khi gọi GET; khi có trường mới sẽ cập nhật JSON”. Không có đặc tả cho lỗi, timeout, quyền theo khách hàng, kiểm soát request trùng hay cách chuyển phiên bản.

Thoạt nhìn, endpoint dễ hiểu. Nhưng khi rà soát theo **tình huống vận hành thật**, ít nhất bốn nhóm rủi ro xuất hiện:

| Khía cạnh | Phát hiện từ hợp đồng ban đầu | Hệ quả có thể xảy ra |
| --- | --- | --- |
| **Bảo mật** | API key trong query string; client tự gửi `customerId` và `unitPrice` nhưng chưa có quy tắc xác minh | Bí mật có thể xuất hiện trong log; truy cập chéo tenant; giá bị thao túng |
| **Độ tin cậy** | `POST` có thể được gửi lại không có idempotency; `200` không nói rõ đơn đã lưu hay chỉ được tiếp nhận | Tạo đơn trùng, trạng thái mơ hồ khi mất response |
| **Hiệu năng** | Không giới hạn kích thước body/số dòng đơn; danh sách trả tối đa 10.000 bản ghi không phân trang rõ | Tăng bộ nhớ, thời gian phản hồi và tải database |
| **Tương thích** | Chỉ có cờ `success` và chuỗi `message`; không mô tả enum, lỗi, chính sách thay đổi và vòng đời phiên bản | Mỗi đối tác tự suy đoán; sửa một chi tiết có thể gây breaking change |

Một bản review tốt cần đưa ra **thay đổi hợp đồng cụ thể**, cách chứng minh thay đổi đó có hiệu quả và người chịu trách nhiệm. Chỉ ghi “cần bảo mật hơn” hay “nên nhanh hơn” là chưa đủ để triển khai và kiểm thử.

## 2. Xác định hợp đồng và những quyết định phải giữ nguyên

Trước khi thay đổi endpoint, thống nhất **nghĩa vụ mà API cần bảo đảm**:

1. Đối tác chỉ có thể tạo hoặc xem đơn trong phạm vi tenant và quyền được cấp.
2. Giá bán, tình trạng hàng và điều kiện đặt hàng được xác nhận bằng dữ liệu có thẩm quyền ở dịch vụ nghiệp vụ; không chấp nhận giá tùy ý do đối tác gửi.
3. Khi đối tác gửi lại **cùng một ý định tạo đơn** vì timeout/mất response, hệ thống không tạo thêm đơn ngoài ý muốn.
4. Bên gọi phân biệt được **đã tiếp nhận yêu cầu**, **đang xử lý**, **đã tạo đơn** và **thất bại**.
5. Một lỗi phụ thuộc không biến thao tác chưa hoàn tất thành đơn “thành công”; dữ liệu phải đủ nhất quán để quyết định giao dịch.
6. API có giới hạn lưu lượng, thời gian, kích thước và truy vấn đủ rõ để các đối tác dự tính tải.
7. Client đã tích hợp với hợp đồng được công bố tiếp tục hoạt động khi server nâng cấp theo chính sách tương thích.

Trong tình huống này, quyết định dùng **tiếp nhận bất đồng bộ** vì xác minh đơn có thể phụ thuộc các hệ thống khác và vượt thời hạn HTTP mong muốn. Đây là **lựa chọn của ví dụ**, không phải yêu cầu bắt buộc cho mọi API tạo đơn. Nếu dịch vụ có thể xác nhận và tạo tài nguyên ngay trong request, `201 Created` cùng `Location` có thể là hợp đồng phù hợp hơn.

Hợp đồng được tách thành hai tài nguyên: yêu cầu gửi đơn (*order submission*) và đơn hàng đã xác nhận (*order*). Sự tách này làm rõ trạng thái tạm thời khi xử lý chưa hoàn tất:

```mermaid
flowchart LR
    ERP["ERP đối tác"] -->|"POST /v1/orders"| GW["Gateway"]
    GW --> API["Order API"]
    API --> STORE["Lưu submission bền vững"]
    STORE --> WORKER["Order workflow"]
    WORKER --> INV["Inventory"]
    WORKER --> PRICE["Pricing"]
    WORKER --> ORDER["Đơn hàng khi hợp lệ"]
    ERP -->|"GET /v1/order-submissions/{id}"| GW
```

Gateway áp dụng chính sách đầu vào, dịch vụ Order xác thực quyền theo tài nguyên và chịu trách nhiệm quy tắc nghiệp vụ, cơ chế chống trùng và tính nhất quán. Nếu có BFF phục vụ mobile/web, BFF chỉ điều chỉnh hình dạng giao tiếp cho từng loại client; không thay Order service quyết định đã tạo đơn hay chưa.

## 3. Rà soát bảo mật: ai gọi, được làm gì, dữ liệu nào đáng tin?

### 3.1. Xác thực và giữ bí mật thông tin truy cập

Tránh đưa access token hay API key vào URL, vì URL có thể bị ghi trong access log, lịch sử, công cụ phân tích hoặc thông tin chẩn đoán. Ví dụ chuyển sang HTTPS với `Authorization: Bearer`:

```http
POST /v1/orders HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: 7350b34b-8c65-4aa5-8a2e-1e04d389e49a
```

Đây là ví dụ dùng bearer token, **không mặc định mọi hệ thống phải chọn cùng một loại token**. Hợp đồng cần nêu rõ cơ chế cấp/đổi token, thời hạn, audience, phạm vi quyền (*scope*), cách thu hồi và yêu cầu TLS. Nếu dùng JWT, thành phần xác thực phải kiểm tra chữ ký bằng thuật toán/khóa được cho phép, issuer, audience, thời hạn và các điều kiện liên quan; không chỉ giải mã payload rồi tin nội dung.

Không đưa secret vào body lỗi, log, metric, trace hoặc ví dụ tài liệu dùng dữ liệu thật. Giá trị `key_example_123` ở hợp đồng ban đầu chỉ mang tính minh họa và không phải một khóa thật.

### 3.2. Ủy quyền theo tenant và tài nguyên

Kiểm tra token hợp lệ **không** chứng minh người gọi được tạo đơn cho mọi `customerId`. Trong môi trường nhiều tenant:

- Tenant phải được ràng buộc với danh tính tin cậy sau xác thực; không tin một header `X-Tenant-Id` do caller tùy ý điền.
- Dịch vụ nghiệp vụ xác minh đối tác có quyền tạo đơn cho khách hàng và sử dụng `shippingAddressId` được chỉ định.
- Phân quyền theo hành động: quyền `orders:create` không tự động bao gồm `orders:read:any` hoặc quyền truy vấn đơn của tenant khác.
- Các endpoint truy vấn submission phải xác thực người gọi có quyền xem chính submission đó; việc biết `submissionId` không phải giấy phép truy cập.
- Phản hồi từ chối nên nhất quán với chính sách không để lộ tài nguyên của tenant khác, có thể dùng `403` hoặc `404` khi phù hợp.

Đặc biệt phải kiểm tra **quyền theo đối tượng** (*object-level authorization*), không chỉ scope tổng quát ở gateway. Gateway có thể xác thực bước đầu; Order service là nơi có ngữ cảnh để ra quyết định nghiệp vụ cuối cùng.

### 3.3. Phân biệt dữ liệu người gọi cung cấp và dữ liệu có thẩm quyền

Đối tác chỉ gửi SKU, số lượng và tham chiếu giao hàng; `unitPrice` không được dùng làm giá bán cuối cùng. Dịch vụ nghiệp vụ lấy báo giá có hiệu lực và kiểm tra quyền, giới hạn số lượng, trạng thái sản phẩm, tồn kho trước khi xác nhận đơn.

Ví dụ request mới:

```http
POST /v1/orders HTTP/1.1
Authorization: Bearer <access-token>
Idempotency-Key: 7350b34b-8c65-4aa5-8a2e-1e04d389e49a
Content-Type: application/json

{
  "externalReference": "erp-2026-00125",
  "items": [
    { "sku": "SKU-101", "quantity": 2 }
  ],
  "shippingAddressId": "address-41"
}
```

Hợp đồng phải quy định validate bắt buộc: `items` không rỗng, `sku` đúng định dạng và giới hạn độ dài, `quantity` là số nguyên trong khoảng cho phép, `externalReference` có giới hạn ký tự và độ dài, số dòng đơn không vượt trần, body không vượt kích thước tối đa. Những giá trị giới hạn cần được công bố và đồng bộ giữa gateway, schema và dịch vụ.

Với URI hoặc tham chiếu tài nguyên mà client gửi, server không nên dùng chúng để tự động truy xuất URL nội bộ không có kiểm soát. Nếu hệ thống cần tải tài nguyên bên ngoài, phải có chính sách allowlist/kiểm tra đích để tránh SSRF.

## 4. Rà soát độ tin cậy: biết request đã được nhận đến đâu

### 4.1. Response phản ánh đúng trạng thái thực

Khi server đã **lưu yêu cầu bền vững** để xử lý tiếp nhưng đơn chưa được xác nhận, ví dụ trả:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/order-submissions/sub-125
Cache-Control: no-store

{
  "submissionId": "sub-125",
  "state": "accepted",
  "statusUrl": "/v1/order-submissions/sub-125"
}
```

`202 Accepted` biểu thị hệ thống đã chấp nhận xử lý, **không cam kết rằng kết quả nghiệp vụ cuối cùng sẽ thành công**. Nếu không lưu được yêu cầu trong giới hạn bảo đảm đã công bố thì không trả `202` như thể đã nhận.

Client truy vấn trạng thái:

```http
GET /v1/order-submissions/sub-125 HTTP/1.1
Authorization: Bearer <access-token>
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "submissionId": "sub-125",
  "state": "succeeded",
  "orderId": "order-901",
  "orderUrl": "/v1/orders/order-901"
}
```

Vòng đời ví dụ: `accepted → processing → succeeded` hoặc `accepted/processing → failed`. Với `failed`, response cung cấp một mã lỗi nghiệp vụ ổn định và thông tin an toàn để đối tác xử lý hoặc đối soát. API cần công bố thời hạn giữ submission, tần suất polling và các tình huống yêu cầu bị hủy hoặc hết hạn (nếu có).

### 4.2. Idempotency chống tạo trùng khi retry

Client có thể bị timeout sau khi server đã nhận và lưu submission. Không được suy ra “không nhận được response” nghĩa là “chưa tạo gì”. Hợp đồng này yêu cầu `Idempotency-Key` cho `POST /v1/orders`.

Quy tắc ví dụ cần công bố và thực thi:

1. Khóa được kiểm tra trong phạm vi **tenant đã xác thực + operation + key**; không dùng một không gian khóa chung khiến hai tenant ảnh hưởng lẫn nhau.
2. Server lưu khóa cùng **dấu vết payload đã chuẩn hóa** và kết quả tiếp nhận, trong cơ chế nguyên tử với việc tạo submission hoặc một cấu trúc bảo đảm tương đương.
3. Hai request có cùng khóa và payload tương đương trong thời hạn lưu được ánh xạ về **cùng một submission**, không tạo thêm yêu cầu nghiệp vụ mới.
4. Nếu tái sử dụng khóa đó với payload khác, trả lỗi xác định, chẳng hạn `409 Conflict` cùng `code="IDEMPOTENCY_KEY_REUSED"`.
5. Hợp đồng nêu **thời hạn giữ khóa**, ví dụ 24 giờ trong hệ thống giả định, và cách xử lý sau khi hết hạn. Sau thời hạn đó, việc dùng lại khóa có thể không còn chống trùng; client cần đối soát bằng `externalReference` hoặc status endpoint theo chính sách đã định nghĩa.
6. Khi hai request đồng thời gửi cùng khóa, cơ chế lưu khóa phải xử lý race nguyên tử. Không chỉ SELECT “khóa có tồn tại chưa” rồi INSERT riêng mà không có unique constraint hoặc giao dịch.

`Idempotency-Key` không phải cơ chế xác thực, không thay khóa nghiệp vụ nếu hệ thống yêu cầu `externalReference` duy nhất và không tự làm mọi side effect ở Inventory/Payment trở nên idempotent. Những thành phần này cần cơ chế chống trùng và đối soát phù hợp trong workflow của mình.

### 4.3. Timeout, retry và lỗi dependency

Hợp đồng cần cho bên gọi biết lỗi nào có thể thử lại, sau bao lâu và bằng cách nào:

| Tình huống | Hành vi mong đợi |
| --- | --- |
| `400` do JSON sai cú pháp | Sửa request, không retry nguyên dạng |
| `401` hoặc `403` | Sửa xác thực/quyền, không tự retry vô hạn |
| `409` do khóa idempotency cùng key nhưng khác payload | Dừng và giải quyết xung đột khóa |
| `422` do dữ liệu hợp lệ về cú pháp nhưng vi phạm quy tắc đầu vào | Sửa dữ liệu; không retry nguyên dạng |
| `429 Too Many Requests` | Giảm tốc, tôn trọng `Retry-After` nếu được gửi |
| `503 Service Unavailable` | Có thể backoff rồi thử lại nếu còn deadline và đảm bảo idempotency |
| Timeout hoặc mất kết nối sau `POST` | Truy vấn submission nếu có định danh; nếu không, retry **cùng key, cùng payload** theo chính sách |

Đặt timeout cho từng hop và tổng thời gian xử lý. Retry cần giới hạn số lần, exponential backoff với jitter và ngân sách chung; gateway, BFF và client không nên nhân retry lồng nhau không kiểm soát. Với tác vụ dài, HTTP request chỉ xác nhận việc tiếp nhận bền vững; workflow nội bộ chạy độc lập và có trạng thái theo dõi.

Nếu thanh toán hoặc giữ hàng báo timeout, dịch vụ Order không được mặc định nó đã thất bại hoặc thành công. Phải dùng khóa tương quan, truy vấn trạng thái và/hoặc hành động bù trừ đã thiết kế. Tránh trả `succeeded` trước khi điều kiện nghiệp vụ thực sự được xác nhận.

## 5. Rà soát hiệu năng: giới hạn có thể dự đoán và đo được

### 5.1. Khống chế chi phí của một request

Hai request HTTP cùng tới `POST /v1/orders` có thể có chi phí hoàn toàn khác: một đơn có 2 dòng hàng và một đơn có 50.000 dòng hàng. Schema và lớp thực thi cần giới hạn cả kích thước lẫn độ phức tạp.

| Mục kiểm soát | Hợp đồng minh họa | Ý nghĩa |
| --- | --- | --- |
| Số dòng đơn | `1–100 items` | Không cho một request tạo fan-out quá lớn |
| Số lượng mỗi dòng | Số nguyên `1–1000`, có kiểm tra tổng | Chặn giá trị bất thường |
| Kích thước body | Ví dụ tối đa `256 KiB` | Giới hạn chi phí parse/bộ nhớ |
| Thời hạn HTTP nhận submission | Ví dụ p95 ≤ `300 ms` trong điều kiện tải định nghĩa | Bên gọi chủ động đặt timeout phù hợp |
| Lưu lượng đối tác | Quota/rate-limit theo tenant được công bố | Tránh một tenant chiếm tài nguyên chung |
| Số worker đang xử lý | Giới hạn concurrency/hàng đợi phía server | Chống quá tải dependency khi tăng đột biến |

Các con số chỉ dùng cho bài tập. Trước khi xác nhận SLO phải đo với tải đại diện: tỷ lệ request hợp lệ/lỗi, số item trung bình và cận trên, độ chậm của dependency và mức đồng thời cao điểm. p95 của response `202` là thời gian **tiếp nhận**, không đồng nghĩa p95 thời gian hoàn thành đơn. Phải định nghĩa hai SLI/SLO riêng.

Gateway có thể từ chối payload quá lớn với `413 Content Too Large` và hạn chế request tại edge. Dịch vụ cũng cần validation độc lập vì có thể có đường gọi nội bộ không đi qua public gateway. Khi overload, việc trả `429` hoặc `503` có kiểm soát cùng hướng dẫn retry thường an toàn hơn giữ một hàng đợi vô hạn.

### 5.2. Truy vấn danh sách: không tải 10.000 đơn trong một lần

Thay bản thiết kế “`GET /v1/orders` trả tối đa 10.000 đơn”, công bố phân trang với `limit` có trần, ví dụ tối đa 100:

```http
GET /v1/orders?limit=50&status=confirmed HTTP/1.1
Authorization: Bearer <access-token>
```

```json
{
  "items": [
    { "id": "order-901", "status": "confirmed", "createdAt": "2026-11-27T09:00:00Z" }
  ],
  "nextCursor": "opaque-cursor-example"
}
```

Hợp đồng cần nêu thứ tự ổn định (ví dụ `createdAt DESC, id DESC`), ngữ nghĩa của cursor, hạn dùng cursor, giới hạn bộ lọc và cách trả khi cursor không hợp lệ. Cursor phải được ràng buộc với quyền người gọi và bộ lọc thích hợp; không cho phép thay tenant bằng cách sửa nội dung cursor. Thao tác phân trang trong khi dữ liệu thay đổi vẫn có thể gặp bản ghi mới/xóa; cần mô tả cam kết nhất quán của danh sách và cân nhắc snapshot khi nghiệp vụ yêu cầu.

Sử dụng trường dữ liệu cần thiết cho màn hình và tránh đưa nguyên cả đối tượng khách hàng vào response danh sách. Nếu hỗ trợ lọc/sắp xếp, chỉ nhận các tên trường được phép, có index/giới hạn chi phí tương ứng; không truyền trực tiếp chuỗi điều kiện do client nhập vào SQL.

### 5.3. Cache, nén và tải tổng hợp

Thông tin đơn hàng theo tenant là dữ liệu nhạy cảm; không tự bật cache dùng chung cho các response đã xác thực. Ví dụ trạng thái submission dùng `Cache-Control: private, no-store` để tránh lưu thông tin theo đơn ngoài ý muốn. Với dữ liệu công khai không đổi thường xuyên, có thể dùng ETag/cache phù hợp và nén khi lợi ích đủ lớn; cần đo CPU, kích thước payload, băng thông và độ trễ thực tế.

Nếu một BFF gọi Catalog, Pricing và Order service để dựng màn hình, ngân sách timeout, bulkhead và fan-out cần được thiết kế cụ thể. Một lỗi dịch vụ gợi ý có thể được suy giảm có kiểm soát; lỗi định giá bắt buộc cho việc xác nhận đơn thì không thể bỏ qua. Tối ưu hiệu năng không được tạo ra response chứa giá hoặc quyền không còn đáng tin.

## 6. Rà soát tương thích: bảo vệ những client đã tích hợp

Không phải mọi thay đổi JSON đều an toàn. Tính tương thích phụ thuộc cả schema, hành vi, dữ liệu thật và cách client hiện hữu sử dụng.

| Thay đổi đề xuất | Rủi ro đối với client hiện tại | Cách xử lý |
| --- | --- | --- |
| Đổi tên `orderId` thành `id` và xóa trường cũ | Client đang đọc `orderId` có thể lỗi | Giữ trường cũ trong giai đoạn chuyển đổi hoặc phát hành phiên bản/hợp đồng mới |
| Đổi `status="confirmed"` thành `"succeeded"` | Branch xử lý enum có thể sai | Công bố enum; thêm giá trị mới có thể vẫn làm hỏng client không chịu được giá trị lạ |
| Đổi kiểu `totalAmount` từ number thành string | Có thể làm hỏng parse và tính toán | Xem như breaking change; thiết kế phiên bản mới |
| Bắt buộc trường request mới cho mọi client | Client cũ nhận lỗi dù trước đây hợp lệ | Dùng mặc định an toàn, hỗ trợ quá độ hoặc phiên bản mới |
| Thêm trường response tùy chọn | Thường dễ mở rộng nhưng client parse strict có thể không chịu được | Kiểm thử với consumer thật, truyền thông và không đổi ngữ nghĩa trường cũ |
| Giảm trần `limit` hoặc đổi thứ tự danh sách | Có thể làm hỏng polling/phân trang | Thông báo và hỗ trợ chuyển tiếp theo chính sách |
| Đổi `POST` đang tạo đồng bộ `201` thành bất đồng bộ `202` | Client có thể đợi `orderId` ngay lập tức | Đây là thay đổi hành vi lớn; yêu cầu phiên bản hoặc đồng thuận/chuyển đổi rõ ràng |
| Thay đổi ý nghĩa mã lỗi và retry | Client có thể retry sai hoặc dừng xử lý | Giữ error contract ổn định và test kịch bản lỗi |
| Bổ sung `Idempotency-Key` thành bắt buộc | Client cũ bị từ chối | Cần kế hoạch migration, theo dõi adoption và mốc ngừng hỗ trợ |

Vì vậy, bản hợp đồng mới trong bài học là **thiết kế mục tiêu cho một phiên bản được triển khai theo lộ trình**, không phải thay trực tiếp một API đang có đối tác sử dụng mà không thông báo. Với API đã vận hành, có thể:

1. Lập danh sách đối tác/client và những trường, mã lỗi, thời gian phản hồi họ đang phụ thuộc.
2. Công bố hợp đồng mới cùng OpenAPI, mẫu SDK, cách xử lý `202` và idempotency; giữ phiên bản cũ trong thời hạn hỗ trợ đã thỏa thuận.
3. Cho đối tác thử trên sandbox và xác nhận contract test trước khi chuyển lưu lượng.
4. Theo dõi tỷ lệ sử dụng phiên bản cũ/mới, lỗi theo client và mức độ hoàn tất migration.
5. Chỉ ngừng phiên bản cũ sau thông báo, thời gian chuyển đổi, điều kiện chấp nhận và quy trình rollback phù hợp.

Phiên bản URI như `/v1` hay `/v2` chỉ là cách biểu diễn. Cần một **chính sách tương thích** cho schema, ngữ nghĩa, mã lỗi, các trường yêu cầu và dữ liệu sinh ra; đổi số phiên bản một mình không bảo đảm client tích hợp thành công.

## 7. Bản hợp đồng đã chỉnh sửa: minh họa bằng OpenAPI

Đoạn OpenAPI 3.1 sau tập trung vào các **cam kết chính** của ví dụ. Nó không thay toàn bộ đặc tả production: các response lỗi còn lại, giới hạn bảo mật, schema kết quả cuối cùng, mô tả quyền và ví dụ đặc biệt cần được bổ sung trước khi công bố.

```yaml
openapi: 3.1.0
info:
  title: Partner Order API
  version: 2.0.0
servers:
  - url: https://api.example.test
security:
  - bearerAuth: []
paths:
  /v2/orders:
    post:
      operationId: submitOrder
      summary: Tiếp nhận một yêu cầu tạo đơn
      description: >
        Idempotency-Key bắt buộc. Kết quả 202 xác nhận submission
        đã được tiếp nhận bền vững, chưa xác nhận đơn đã tạo xong.
      parameters:
        - in: header
          name: Idempotency-Key
          required: true
          description: >
            Khóa do client tạo; phạm vi tenant và operation;
            thời hạn giữ khóa được công bố trong tài liệu API.
          schema:
            type: string
            minLength: 1
            maxLength: 128
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/SubmitOrderRequest'
      responses:
        '202':
          description: Đã tiếp nhận để xử lý tiếp
          headers:
            Location:
              description: Đường dẫn trạng thái submission
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Submission'
        '409':
          description: Khóa idempotency bị dùng lại với payload khác
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/ApiProblem'
        '429':
          description: Vượt giới hạn lưu lượng
          headers:
            Retry-After:
              description: Thời điểm hoặc số giây có thể thử lại nếu xác định được
              schema:
                type: string
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/ApiProblem'
  /v2/order-submissions/{submissionId}:
    get:
      operationId: getOrderSubmission
      summary: Kiểm tra trạng thái tiếp nhận đơn
      parameters:
        - in: path
          name: submissionId
          required: true
          schema:
            type: string
      responses:
        '200':
          description: Trạng thái submission hiện tại
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Submission'
        '404':
          description: Không tìm thấy hoặc không được phép nhìn thấy
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    SubmitOrderRequest:
      type: object
      required: [externalReference, items, shippingAddressId]
      properties:
        externalReference:
          type: string
          minLength: 1
          maxLength: 100
        shippingAddressId:
          type: string
          minLength: 1
        items:
          type: array
          minItems: 1
          maxItems: 100
          items:
            type: object
            required: [sku, quantity]
            properties:
              sku:
                type: string
                minLength: 1
                maxLength: 80
              quantity:
                type: integer
                minimum: 1
                maximum: 1000
    Submission:
      type: object
      required: [submissionId, state]
      properties:
        submissionId:
          type: string
        state:
          type: string
          enum: [accepted, processing, succeeded, failed]
        orderId:
          type: string
          description: Chỉ có khi đơn đã tạo thành công
        orderUrl:
          type: string
        code:
          type: string
          description: Mã lỗi nghiệp vụ nếu submission thất bại
    ApiProblem:
      type: object
      required: [type, title, status]
      properties:
        type:
          type: string
          format: uri-reference
        title:
          type: string
        status:
          type: integer
        code:
          type: string
        traceId:
          type: string
```

**Điểm cần nhận diện khi review mẫu OpenAPI:** Schema mô tả hình thức dữ liệu nhưng **chưa tự chứng minh** ủy quyền theo tenant, idempotency được lưu nguyên tử, quota thực tế, kiểm tra giá từ nguồn có thẩm quyền hoặc việc trả `202` sau khi lưu bền vững. Các thuộc tính này phải được ghi trong mô tả hành vi, tiêu chí chấp nhận và kiểm thử tích hợp.

Ngược lại, code đã triển khai đúng vẫn chưa đủ nếu tài liệu không nêu rõ response và lỗi; phía đối tác không thể lập trình retry, hiển thị trạng thái hoặc xử lý breaking change dựa trên điều không được công bố.

## 8. Thiết kế lỗi nhất quán để client hành động đúng

Một response lỗi nên dùng HTTP status phù hợp, mã lỗi máy có thể xử lý, thông tin dễ hiểu và ID tương quan đủ an toàn:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/idempotency-key-reused",
  "title": "Khóa yêu cầu đã được dùng cho dữ liệu khác",
  "status": 409,
  "code": "IDEMPOTENCY_KEY_REUSED",
  "traceId": "req-6bc91"
}
```

`application/problem+json` tuân theo mô hình *problem details* của HTTP; `code` và `traceId` là các trường mở rộng do API thiết kế. Giá trị `traceId` có thể giúp đối tác cung cấp thông tin cho hỗ trợ kỹ thuật, nhưng không cho phép tra cứu dữ liệu nhạy cảm công khai chỉ bằng ID đó.

| HTTP status | Ý nghĩa dự kiến trong bài toán | Hành động thường gặp của client |
| --- | --- | --- |
| `202` | Đã nhận submission, chưa hoàn tất nghiệp vụ | Lưu `submissionId` và theo dõi |
| `400` | Cú pháp/định dạng request sai | Sửa request |
| `401` | Chưa có xác thực hợp lệ | Làm mới/thiết lập thông tin xác thực |
| `403` | Có danh tính nhưng không được phép | Không retry nguyên dạng |
| `404` | Không thấy tài nguyên trong phạm vi có quyền | Kiểm tra ID/quyền, tránh tiết lộ chéo tenant |
| `409` | Xung đột idempotency hoặc trạng thái theo hợp đồng | Giải quyết xung đột |
| `422` | Dữ liệu cú pháp hợp lệ nhưng không đáp ứng quy tắc | Sửa dữ liệu theo mã lỗi |
| `429` | Bị giới hạn lưu lượng | Giảm tốc, tuân theo chính sách thử lại |
| `503` | Dịch vụ tạm thời không sẵn sàng | Backoff khi còn deadline; giữ nguyên khóa retry |

Không trả tất cả lỗi bằng `200 {"success": false}` vì bộ công cụ HTTP, hệ thống quan sát và client sẽ khó nhận biết lỗi. Đồng thời không dùng body lỗi chứa SQL, stack trace, token hoặc thông tin của tenant khác. Nếu muốn client không phụ thuộc chuỗi `title`/`detail`, hãy cung cấp `code` có ý nghĩa và vòng đời ổn định.

## 9. Ma trận review: phát hiện, mức độ và tiêu chí hoàn thành

Một lần rà soát cần chuyển kết quả thành hạng mục cụ thể, có mức độ và cách kiểm chứng. Ví dụ bảng sau giả định API đang ở giai đoạn trước khi công bố:

| Phát hiện | Mức ưu tiên | Thay đổi cần thực hiện | Điều kiện chấp nhận |
| --- | --- | --- | --- |
| Khóa xác thực ở URL | **P0** | Chuyển sang cơ chế xác thực qua header, yêu cầu TLS, lọc log | Không có token trong URL/log/trace; endpoint cũ được xử lý theo kế hoạch migration |
| Không kiểm tra tenant, khách hàng và địa chỉ giao hàng | **P0** | Ràng buộc danh tính, kiểm tra quyền tại Order service | Thử truy cập chéo tenant bị từ chối, không lộ tài nguyên |
| Client tự cung cấp giá cuối | **P0** | Server xác nhận giá qua nguồn có thẩm quyền | Sửa `unitPrice` ở request không thay giá thanh toán |
| `POST` retry gây đơn trùng | **P0** | Idempotency có lưu khóa nguyên tử, trạng thái submission | Request lặp trong kỳ hạn dùng cùng một submission và không tạo tác dụng phụ thứ hai |
| `200` không phân biệt đã nhận và hoàn tất | **P0** | `202` + endpoint trạng thái; lỗi và trạng thái cuối rõ | Đối tác phân biệt pending/succeeded/failed qua hợp đồng |
| Không giới hạn body, số dòng và concurrency | **P1** | Schema, quota, giới hạn body, giới hạn xử lý đồng thời | Thử tải/cố tình gửi payload lớn vẫn bảo vệ tài nguyên |
| Danh sách 10.000 đơn, thiếu phân trang | **P1** | Cursor và `limit` có trần, thứ tự ổn định | Truy vấn nhiều trang không vượt trần, xử lý cursor lỗi rõ ràng |
| Thiếu error taxonomy | **P1** | Error contract, mã lỗi và hành vi retry | Contract test bao phủ các lỗi chính |
| Chưa có lộ trình cho client hiện hữu | **P0 trước khi migration** | Phiên bản mới, sandbox, deprecation policy | Đối tác cũ vẫn chạy theo thời hạn hỗ trợ; migration được theo dõi |
| Chưa đo chất lượng theo góc nhìn đối tác | **P1** | Metrics, trace, dashboard và alert | Có số đo p95, tỷ lệ nhận submission, thời gian hoàn tất, lỗi theo route |

Mức ưu tiên P0/P1 là đánh giá **trong bối cảnh giả định**, không phải chuẩn chung cho mọi tổ chức. Nếu hệ thống chưa có người dùng thật và chưa phát hành, nhóm có thể xử lý các mục cần thiết trước khi ra mắt; nếu API đã phục vụ đối tác, thay đổi bắt buộc phải đi kèm kế hoạch tương thích và chuyển đổi.

## 10. Kế hoạch kiểm thử bốn chiều trên cùng một hợp đồng

### Bảo mật và dữ liệu

- Gửi token không hợp lệ/hết hạn/sai audience: phải bị từ chối trước khi xử lý nghiệp vụ.
- Dùng token tenant A gửi `shippingAddressId` của tenant B hoặc truy vấn `submissionId` của B: không được truy cập chéo.
- Gửi `customerId` hoặc `unitPrice` trái hợp đồng: không được dùng chúng để vượt qua quy tắc giá/quyền; cách báo lỗi phải phù hợp schema đã công bố.
- Gửi payload chứa chuỗi dài, số lượng quá giới hạn, kiểu sai: validation hoạt động; không có log lộ secret/PII.

### Độ tin cậy và trạng thái

- Gửi hai `POST` đồng thời với cùng key/payload: chỉ một submission và không có đơn trùng.
- Gửi lại cùng key sau khi response `202` bị mất: nhận lại cùng submission theo chính sách.
- Gửi cùng key khác payload: `409` theo error contract.
- Cho Pricing/Inventory timeout: đơn không bị đánh dấu `succeeded` sai; workflow xử lý pending/failed/đối soát đúng.
- Tạo tải khiến rate limit hoạt động: `429` và hành vi retry không gây bão request.
- Restart worker sau khi đã trả `202`: submission không mất và có đường xử lý tiếp hoặc báo thất bại rõ.

### Hiệu năng và khả năng mở rộng

- Đo p50/p95/p99 nhận submission với payload điển hình và payload sát giới hạn; xác minh tài nguyên CPU/bộ nhớ/connection.
- Đo thời gian **hoàn thành workflow** riêng với thời gian response `202`; kiểm tra hàng đợi, độ sâu queue và recovery khi dependency chậm.
- Gửi phân trang với `limit` vượt trần và cursor sai: lỗi hoặc chuẩn hóa theo hợp đồng; không truy vấn vô hạn.
- Thử nhiều tenant cùng lúc để phát hiện tình huống một tenant chiếm hết worker của tenant khác.

### Tương thích và tiến hóa

- Chạy consumer-driven contract test/sandbox với ít nhất một client hiện hữu.
- Kiểm tra client xử lý trường response bổ sung và enum mới theo cam kết; không suy đoán rằng mọi client đều bỏ qua unknown field.
- Kiểm thử chuyển từ `201` đồng bộ sang `202` bất đồng bộ như một **thay đổi phiên bản**, gồm hỗ trợ cả hai hợp đồng trong thời gian chuyển tiếp.
- Dùng OpenAPI diff để phát hiện thay đổi schema, sau đó review cả những thay đổi ngữ nghĩa mà diff tự động không thể thấy (quyền, thứ tự, mã lỗi, độ trễ, retry).

Chỉ đánh dấu “đạt” khi có bằng chứng: test result, HTTP trace đã lọc dữ liệu nhạy cảm, số đo tải và báo cáo đối tác thử nghiệm. Một endpoint chạy thành công ở môi trường phát triển không chứng minh khả năng chống request trùng, giữ quyền đúng hay tương thích với client đang sử dụng.

## 11. Quan sát API để phát hiện lỗi hợp đồng trong vận hành

Sau khi phát hành, cần đo **hành vi thật của hợp đồng**, không chỉ số lượng request:

| Tín hiệu | Để phát hiện |
| --- | --- |
| Tỷ lệ `2xx`/`4xx`/`5xx` và mã lỗi máy theo route | Client gửi sai, backend lỗi hay chính sách thay đổi bất ngờ |
| p95/p99 response của `POST /orders` | Tiếp nhận submission có đáp ứng deadline không |
| Thời gian từ `accepted` đến `succeeded/failed` | Workflow thực sự mất bao lâu |
| Tỷ lệ submission thất bại theo nguyên nhân | Lỗi dữ liệu đầu vào hay dependency nghiệp vụ |
| Số lần trùng idempotency và xung đột key/payload | Retry của đối tác có bình thường hay gây trùng |
| `429` theo nhóm client và độ sâu queue | Quota/concurrency có cân bằng không |
| Tỷ lệ sử dụng `/v1`/`/v2` | Tình hình chuyển phiên bản và khả năng ngừng hỗ trợ |

Metric nên gắn nhãn có số lượng giá trị được kiểm soát, ví dụ `route="/v2/orders"`, `status_class="4xx"` hoặc `error_code="IDEMPOTENCY_KEY_REUSED"` từ danh mục cố định. Không đưa `orderId`, `submissionId`, `clientId`, token hoặc mã khách hàng vào metric label; khi cần tìm một request cụ thể, dùng log/trace được kiểm soát quyền. ID tương quan được truyền qua các hop, nhưng dữ liệu nghiệp vụ nhạy cảm và token phải được lọc.

Đội vận hành cần thống nhất cách phản ứng: tỷ lệ `409` tăng có thể do client đổi payload khi retry; p95 tiếp nhận tốt nhưng completion chậm có thể do worker/dependency quá tải; `401` tăng sau nâng cấp có thể chỉ ra thay đổi xác thực phá tương thích. Dashboard phải giúp phân biệt những nguyên nhân này thay vì quy tất cả cho “API có lỗi”.

## 12. Bài tập tổng hợp: chọn quyết định đúng

Xét bốn đề xuất trong buổi review:

**Đề xuất A:** “Để API nhẹ hơn, bỏ kiểm tra quyền ở Order service vì gateway đã xác thực token.”

**Nhận xét:** Không chấp nhận. Gateway xác thực danh tính/chính sách chung, nhưng chỉ Order service có đủ ngữ cảnh quyền theo tenant, địa chỉ giao hàng và trạng thái nghiệp vụ. Cần phòng vệ ở nơi ra quyết định.

**Đề xuất B:** “Để retry dễ hơn, gặp timeout thì ERP dùng khóa idempotency mới cho mỗi lần gửi.”

**Nhận xét:** Không chấp nhận. Khóa mới có thể được hiểu như một ý định nghiệp vụ mới và tạo đơn trùng. Với cùng một ý định, dùng cùng khóa và cùng payload trong thời hạn; đối soát nếu trạng thái kết quả chưa rõ.

**Đề xuất C:** “Để response nhanh hơn, trả `202` ngay khi nhận request vào RAM; worker sẽ lưu dữ liệu sau.”

**Nhận xét:** Không đủ an toàn cho hợp đồng đang cam kết tiếp nhận bền vững. Khi tiến trình chết sau `202` nhưng trước khi lưu, yêu cầu có thể mất. Cần lưu bền vững hoặc dùng hàng đợi đáng tin cậy trước khi xác nhận theo cam kết.

**Đề xuất D:** “Để hỗ trợ nhiều trường hơn, đổi enum status và xóa trường cũ trong cùng phiên bản vì OpenAPI mới đã cập nhật.”

**Nhận xét:** Cần review tương thích. Đối tác đang dùng schema cũ có thể lỗi; OpenAPI cập nhật không làm client hiện hữu tự thay đổi. Nên thiết kế hợp đồng phiên bản mới hoặc giai đoạn chuyển đổi rõ ràng, có kiểm thử với consumer.

## 13. Checklist chốt hợp đồng trước khi phát hành

| Nhóm | Câu hỏi cần trả lời | Bằng chứng tối thiểu |
| --- | --- | --- |
| **Bảo mật** | Ai xác thực, kiểm tra quyền theo tenant/tài nguyên ở đâu, có trường nào chứa secret/PII và dữ liệu client nào không đáng tin? | Threat model ngắn, test quyền chéo tenant, cấu hình bảo vệ token/log |
| **Độ tin cậy** | `POST` timeout có thể trùng không, `202` thực sự bảo đảm gì, lỗi và retry ra sao, workflow thất bại được đối soát thế nào? | Test idempotency đồng thời, failover, kịch bản response mất và trạng thái submission |
| **Hiệu năng** | Giới hạn body/item/limit/concurrency là gì, SLO tiếp nhận và hoàn tất đã tách chưa, quá tải trả gì? | Test tải đại diện, p95/p99, giới hạn tài nguyên và hàng đợi |
| **Tương thích** | Client cũ dùng những trường và hành vi nào, thay đổi này breaking không, có kế hoạch migration/rollback không? | OpenAPI diff + consumer test + lịch deprecation |
| **Vận hành** | Có đủ số liệu để phân biệt lỗi client, lỗi dịch vụ và lỗi tích hợp không? | Dashboard/alert, trace xuyên hệ thống và mã lỗi ổn định |

Một hợp đồng chỉ thực sự sẵn sàng khi người gọi có thể lập trình **đúng cách thành công, thất bại và thử lại**; nhà cung cấp API có thể chứng minh các cam kết bằng kiểm thử; và việc thay đổi tiếp theo có lộ trình bảo vệ client đang sử dụng.

**Ghi nhớ:** Bảo mật xác định **ai có quyền và dữ liệu nào đáng tin**; độ tin cậy xác định **request đã đi đến trạng thái nào**; hiệu năng xác định **giới hạn và mức phục vụ có thể dự đoán**; tương thích xác định **những cam kết phải giữ khi hệ thống phát triển**. Rà soát cả bốn trên cùng một hợp đồng giúp phát hiện những lỗi mà việc xem từng HTTP endpoint hoặc từng JSON schema riêng lẻ dễ bỏ sót.
