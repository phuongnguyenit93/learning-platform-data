# Giữ tương thích API giữa client, gateway và dịch vụ

Trong một hệ thống được phát hành liên tục, client, API gateway và các dịch vụ phía sau thường không được nâng cấp cùng một thời điểm. Ứng dụng mobile cũ có thể vẫn được người dùng sử dụng nhiều tuần; gateway có thể được cập nhật trước backend; một service mới có thể gọi tới service khác vẫn đang chạy phiên bản trước. Vì vậy, mỗi thay đổi API cần được đánh giá theo khả năng các thành phần phiên bản cũ và mới tiếp tục giao tiếp đúng trong giai đoạn chuyển tiếp.

Bài học này thuộc chương **Tương thích phiên bản** của `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, module so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và rủi ro. Nội dung tập trung vào hợp đồng API giữa client, gateway và service; cách thay đổi request/response an toàn; chiến lược versioning và negotiation; kiểm thử contract; deprecation; định tuyến nhiều phiên bản; cùng thực hành phát hành API mà không buộc mọi thành phần nâng cấp đồng thời.

## 1. Vì sao cần giữ tương thích API?

Một API là hợp đồng giữa bên gọi (consumer) và bên cung cấp (provider). Hợp đồng bao gồm đường dẫn, method, header, schema request/response, mã trạng thái, lỗi, xác thực, giới hạn và ý nghĩa nghiệp vụ. Thay đổi một phần của hợp đồng có thể làm hỏng client dù ứng dụng server vẫn chạy khỏe.

Ví dụ, `checkout-web:v1` gửi `POST /orders` với trường `shipping_address`. Backend `v2` đổi tên trường thành `delivery_address` và xóa trường cũ. Nếu web client chưa được tải bản mới, request cũ có thể bị từ chối. Tương tự, nếu backend thêm một giá trị enum mới mà client cũ không xử lý được, client có thể crash khi parse response.

Các thành phần có nhịp phát hành khác nhau:

- **Client:** web browser, mobile app, desktop app, partner integration hoặc thiết bị IoT. Một số client có thể nâng cấp chậm hoặc không thể ép buộc cập nhật.
- **API gateway:** tiếp nhận request, xác thực, rate limit, định tuyến, quan sát và đôi khi chuyển đổi giao thức/format.
- **Service provider:** thực thi nghiệp vụ, đọc/ghi dữ liệu và gọi các service nội bộ.
- **Service consumer nội bộ:** gọi API của service khác; thường được deploy độc lập.

```text
Web / Mobile / Partner client
             |
             | API contract v1 hoặc v2
             v
        API Gateway
     auth / routing / policy
             |
       +-----+------+
       |            |
       v            v
   Service v1   Service v2
       |            |
       +-----+------+
             |
       Database / Events
```

Trong thời gian rollout, request có thể đi từ client cũ qua gateway mới tới service mới; hoặc client mới qua gateway cũ tới service cũ. Vì thế, không chỉ kiểm tra từng phiên bản riêng lẻ. Cần xác định các tổ hợp phiên bản có thể cùng tồn tại và bảo đảm những tổ hợp đó tương thích.

## 2. Phân biệt tương thích ngược và tương thích xuôi

Hai khái niệm này mô tả hai hướng kiểm tra khác nhau:

- **Backward compatibility (tương thích ngược):** provider mới vẫn phục vụ được consumer cũ.
- **Forward compatibility (tương thích xuôi):** consumer mới có thể làm việc với provider hoặc dữ liệu cũ, hoặc có thể xử lý những phần mở rộng mà nó chưa biết.

Trong thực tế, cần ghi rõ đang nói về chiều nào và thành phần nào. Ví dụ, server mới nhận request của mobile app cũ là kiểm tra backward compatibility ở provider. Mobile app mới gọi server cũ là kiểm tra forward compatibility ở client.

| Consumer | Provider | Câu hỏi tương thích |
| --- | --- | --- |
| Client cũ | Gateway mới | Gateway có giữ endpoint, auth và semantics mà client cũ đang dùng không? |
| Client mới | Gateway cũ | Gateway cũ có chuyển tiếp header, path và media type mà client mới cần không? |
| Gateway mới | Service cũ | Gateway có gọi đúng contract mà service cũ hỗ trợ không? |
| Gateway cũ | Service mới | Service mới có tiếp tục nhận request cũ và giữ response cũ không? |
| Service A mới | Service B cũ | A có dùng đúng API/version mà B cũ cung cấp không? |
| Service A cũ | Service B mới | B có tiếp tục phục vụ consumer A cũ không? |

Một thay đổi có thể tương thích ở một chiều nhưng phá vỡ chiều còn lại. Ví dụ, thêm trường response tùy chọn có thể không làm server mới từ chối request cũ, nhưng client cũ có parser nghiêm ngặt vẫn có thể lỗi khi gặp field lạ. Cần kiểm tra cách triển khai thực tế của consumer, không chỉ suy luận từ JSON schema.

## 3. Thay đổi API nào thường an toàn và thay đổi nào dễ phá vỡ?

Không có quy tắc “thêm field luôn an toàn” áp dụng cho mọi client. Tuy vậy, có thể dùng bảng sau làm điểm bắt đầu cho review.

| Thay đổi | Mức rủi ro thường gặp | Điều kiện cần kiểm tra |
| --- | --- | --- |
| Thêm field tùy chọn vào response | Thường thấp | Client có bỏ qua field không biết hay dùng parser strict? Có làm tăng payload đáng kể không? |
| Thêm field tùy chọn vào request | Thường thấp với provider cũ nếu provider bỏ qua field lạ | Gateway/schema validator có từ chối field chưa khai báo không? |
| Thêm endpoint mới | Thường thấp | Gateway, auth, rate limit, routing và tài liệu đã cập nhật chưa? |
| Thêm giá trị enum vào response | Có thể cao | Client cũ có nhánh fallback cho giá trị không biết không? |
| Thêm giá trị enum vào request | Có thể cao | Provider cũ có từ chối giá trị mới không? |
| Đổi tên hoặc xóa field | Cao | Cần giai đoạn song song, deprecation và migration client |
| Đổi kiểu dữ liệu hoặc format | Cao | Kiểu cũ/new parser, độ chính xác, nullability và serialization |
| Đổi ý nghĩa của field nhưng giữ nguyên tên | Rất cao | Có thể gây sai nghiệp vụ mà không tạo lỗi parse |
| Đổi mã HTTP hoặc cấu trúc lỗi | Trung bình đến cao | Client có phụ thuộc status/error shape cũ không? |
| Làm field tùy chọn thành bắt buộc | Cao | Client cũ có gửi field đó không? |
| Thay đổi pagination/sort/filter semantics | Có thể cao | Client có dựa vào thứ tự, cursor hoặc cách tính page không? |
| Thay đổi auth scope hoặc token claims | Cao | Token đang tồn tại và client cũ có còn được chấp nhận không? |

Điểm nguy hiểm nhất đôi khi không phải thay đổi schema mà là thay đổi ngữ nghĩa. Ví dụ, trường `amount` trước đây tính bằng đồng nhưng phiên bản mới hiểu là đơn vị xu; cả hai phía vẫn parse được số nguyên nhưng kết quả nghiệp vụ sai nghiêm trọng. Hợp đồng cần mô tả đơn vị, phạm vi, timezone, rounding, null semantics và quy tắc nghiệp vụ.

## 4. Thiết kế thay đổi theo hướng additive trước, destructive sau

Một nguyên tắc thực tế là **mở rộng hợp đồng trước, chuyển consumer sau, loại bỏ hợp đồng cũ cuối cùng**. Đây là cách áp dụng expand–migrate–contract ở tầng API.

Ví dụ muốn đổi `shipping_address` thành `delivery_address`:

### Giai đoạn 1 — Expand

Provider chấp nhận cả field cũ và mới. Response có thể trả cả hai trong giai đoạn chuyển tiếp nếu cần. Nếu client gửi cả hai, hợp đồng phải xác định rõ field nào được ưu tiên và cách xử lý khi hai giá trị khác nhau.

```json
{
  "shipping_address": "12 Nguyen Hue, Ho Chi Minh City",
  "delivery_address": "12 Nguyen Hue, Ho Chi Minh City"
}
```

Không nên duy trì hai nguồn giá trị độc lập mà không có quy tắc đồng bộ. Ứng dụng cần một giá trị chuẩn trong domain model, sau đó serialize ra các tên field cần hỗ trợ.

### Giai đoạn 2 — Migrate

Phát hành client mới để đọc `delivery_address`, nhưng vẫn có thể fallback sang `shipping_address` trong thời gian chuyển tiếp. Provider ghi nhận telemetry để biết còn bao nhiêu consumer gửi/đọc field cũ.

### Giai đoạn 3 — Contract

Chỉ loại bỏ field cũ khi:

- Các client được hỗ trợ đã nâng cấp hoặc đã hết thời hạn hỗ trợ.
- Partner integration đã xác nhận chuyển đổi.
- Gateway và service nội bộ không còn tham chiếu field cũ.
- Metric/log cho thấy không còn request sử dụng field cũ trong cửa sổ quan sát đủ dài.
- Có thông báo deprecation, thời hạn và phương án hỗ trợ phù hợp.

Với mobile app, việc người dùng chưa cập nhật có thể kéo dài nhiều tháng. Có thể cần duy trì API cũ lâu hơn hoặc đặt chính sách minimum supported version rõ ràng. Không xóa field chỉ vì client mới đã được phát hành.

## 5. Quản lý request và response schema

Schema API cần mô tả không chỉ tên và kiểu dữ liệu mà cả yêu cầu bắt buộc, nullability, giá trị mặc định, giới hạn, enum và semantics.

Ví dụ response JSON:

```json
{
  "order_id": "ord_123",
  "status": "confirmed",
  "total_amount": 250000,
  "currency": "VND",
  "estimated_delivery_at": "2026-12-02T09:00:00Z"
}
```

Hợp đồng cần nói rõ `total_amount` là đơn vị nhỏ nhất hay đơn vị hiển thị, `currency` theo chuẩn nào, `estimated_delivery_at` có thể null không và timestamp dùng UTC hay offset địa phương. Nếu thêm trạng thái mới, client cần xử lý giá trị chưa biết bằng fallback an toàn thay vì giả định chỉ có các giá trị đã biết.

### Các quy tắc schema nên thống nhất

- Phân biệt field **missing** và field có giá trị `null`; chúng có thể mang ý nghĩa khác nhau.
- Không đổi kiểu số nguyên sang số thực hoặc string nếu consumer cũ không hỗ trợ.
- Xác định rõ enum có thể mở rộng; client nên có nhánh `unknown/default`.
- Định nghĩa độ dài tối đa, pattern, range và quy tắc chuẩn hóa.
- Mô tả pagination cursor có ổn định qua lần gọi không và cursor có được gắn với filter/sort không.
- Giữ nguyên semantics của status code, error code và retryability.
- Quy định idempotency cho request ghi để retry không tạo giao dịch trùng.
- Xác định timeout, rate limit và kích thước payload tối đa.

### Ví dụ xử lý enum mở rộng

Client nên tránh giả định enum chỉ chứa những giá trị được biết tại thời điểm build:

```typescript
type OrderStatus = "pending" | "confirmed" | "cancelled";

function renderOrderStatus(status: string): string {
  switch (status) {
    case "pending":
      return "Đang xử lý";
    case "confirmed":
      return "Đã xác nhận";
    case "cancelled":
      return "Đã hủy";
    default:
      return "Trạng thái đơn hàng";
  }
}
```

Ví dụ dùng `string` ở ranh giới parse để cho phép fallback. Trong code domain, có thể chuyển sang kiểu đã kiểm tra và giữ nguyên raw value nếu cần hiển thị hoặc log. Không nên tự động coi trạng thái chưa biết là `confirmed` hoặc trạng thái thành công khác.

## 6. Chọn chiến lược versioning API

Versioning giúp nhiều hợp đồng có thể cùng tồn tại khi thay đổi không thể giữ tương thích. Không phải thay đổi nào cũng cần tăng major version; thêm endpoint hoặc field tùy chọn thường có thể phát hành trong cùng version nếu contract policy cho phép.

| Cách versioning | Ví dụ | Ưu điểm | Đánh đổi |
| --- | --- | --- | --- |
| URI/path | `/api/v1/orders`, `/api/v2/orders` | Dễ nhìn, dễ định tuyến, log và cache theo path | Có thể nhân đôi route; client phải thay URL |
| Header | `X-API-Version: 2` | URL ổn định, version là metadata request | Khó quan sát hơn nếu log không ghi header; cache cần vary đúng |
| Media type / content negotiation | `Accept: application/vnd.example.order-v2+json` | Version gắn với representation | Phức tạp hơn với client, gateway và tooling |
| Query parameter | `/orders?api-version=2` | Dễ thử nghiệm và tương thích một số nền tảng | Cache, signature và routing cần xử lý cẩn thận |
| Endpoint theo capability | `/orders` cùng response/feature negotiation | Có thể tránh nhân đôi API version khi thay đổi nhỏ | Cần thiết kế rõ capability và fallback |

Chọn một quy ước nhất quán cho API public và internal. Tránh trộn nhiều cơ chế versioning mà không có precedence rõ ràng. Nếu request vừa có path `/v1` vừa có header `X-API-Version: 2`, gateway cần từ chối hoặc xác định quy tắc ưu tiên; không để từng service tự diễn giải khác nhau.

### Khi nào cần version mới?

Thường cân nhắc major version mới khi thay đổi phá vỡ contract và không thể duy trì hành vi cũ hợp lý, chẳng hạn xóa field bắt buộc, đổi semantics hoặc thay authentication model. Với thay đổi additive, có thể giữ version hiện tại và phát hành theo chính sách tương thích đã công bố.

Version trong URL không phải phiên bản image hoặc release của service. `API v1` có thể được phục vụ bởi nhiều release nội bộ khác nhau; một release `checkout-api:v2.8.1` có thể tiếp tục phục vụ contract `/api/v1` và `/api/v2` cùng lúc.

## 7. Client capability và negotiation

Không phải lúc nào client cũng cần gửi version tường minh. Với một số API, gateway/provider có thể suy ra capability từ path, media type, header hoặc version của client. Điều quan trọng là negotiation phải xác định được hợp đồng thực sự được hỗ trợ.

Ví dụ request:

```http
GET /api/v2/orders/ord_123 HTTP/1.1
Host: api.example.com
Accept: application/json
X-Client-Version: 5.4.0
X-API-Capabilities: order-delivery-window,refund-reason
Authorization: Bearer <access-token>
```

`X-Client-Version` mô tả bản client; `X-API-Capabilities` là ví dụ header nội bộ/public do hệ thống định nghĩa để trao đổi capability. Đây không phải header chuẩn HTTP. Không nên tin capability do client tự khai báo để cấp quyền; nó chỉ nên giúp chọn representation/hành vi đã được xác thực và hỗ trợ.

Một cách đơn giản hơn là server trả capability metadata hoặc version trong response:

```json
{
  "api_version": "v2",
  "capabilities": [
    "order-delivery-window",
    "refund-reason"
  ]
}
```

Client chỉ sử dụng capability khi server xác nhận hỗ trợ. Khi capability không có, client cần fallback theo hợp đồng. Không nên yêu cầu mọi client gửi một danh sách capability dài nếu API có thể duy trì tương thích bằng cách thêm field tùy chọn.

## 8. Vai trò của API gateway trong tương thích phiên bản

Gateway là điểm phù hợp để thực hiện một số chính sách chung, nhưng không nên biến gateway thành nơi che giấu mọi khác biệt nghiệp vụ.

Gateway có thể:

- Định tuyến path/header/media type tới backend hỗ trợ version tương ứng.
- Xác thực token, scope, client identity và áp dụng rate limit theo client/version.
- Kiểm tra schema ở mức cơ bản và từ chối request không hợp lệ.
- Ghi telemetry theo API version, client version, backend release và route.
- Thêm hoặc chuẩn hóa header correlation ID, trace context và deprecation metadata.
- Áp dụng adapter đơn giản giữa format cũ/mới khi mapping rõ ràng và đã kiểm thử.
- Duy trì route cũ trong thời hạn deprecation và điều phối shutdown có kiểm soát.

Gateway không nên:

- Tự đoán ý nghĩa nghiệp vụ của field hoặc tự điền giá trị có thể làm thay đổi kết quả.
- Chuyển đổi kiểu dữ liệu gây mất độ chính xác mà không có quy tắc rõ.
- Biến lỗi từ service thành response thành công để che giấu vấn đề.
- Làm mất header idempotency, authorization, trace hoặc metadata cần thiết.
- Duy trì vô thời hạn quá nhiều adapter khiến không ai biết contract nào là chuẩn.

Nếu cần adapter, đặt tên, version, owner và thời hạn. Ưu tiên giữ canonical domain model ở service; gateway chỉ xử lý việc chuyển đổi ở ranh giới giao tiếp.

## 9. Định tuyến nhiều API version tới nhiều backend

Gateway có thể route `/api/v1` tới backend tương thích cũ và `/api/v2` tới backend mới. Cũng có thể cả hai route đi tới cùng một service release nếu service hỗ trợ song song hai contract.

Ví dụ `HTTPRoute` Gateway API:

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: orders-api
  namespace: commerce
spec:
  parentRefs:
    - name: public-gateway
  hostnames:
    - api.example.com
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /api/v1/orders
      backendRefs:
        - name: orders-v1
          port: 8080
    - matches:
        - path:
            type: PathPrefix
            value: /api/v2/orders
      backendRefs:
        - name: orders-v2
          port: 8080
```

Đây là cấu hình minh họa. Gateway, listener, controller và hai Service phải tồn tại; controller phải hỗ trợ Gateway API version và các rule đã khai báo. Cần xác minh trạng thái route được chấp nhận, backend healthy và request thực tới đúng service.

Nếu route theo header thay vì path, cần ghi header version vào access log và bảo đảm cache key phân biệt representation. Với HTTP caching, khi response phụ thuộc vào header như `Accept` hoặc `X-API-Version`, cấu hình `Vary` phù hợp; nếu không, cache có thể trả response của version này cho client version khác.

### Không route chỉ theo client version nếu không cần

Client version có thể hữu ích để quan sát hoặc áp dụng policy, nhưng không nên giả định mọi bản client cùng hỗ trợ một contract. Một ứng dụng mobile có thể giữ nguyên app version nhưng thay đổi capability qua remote config; một web client có thể được cập nhật ngay khi tải lại trang. Hãy ưu tiên API contract/capability thực tế và chính sách hỗ trợ được công bố.

## 10. Tương thích giữa gateway và service nội bộ

Gateway không phải ranh giới duy nhất. Các service nội bộ cũng có consumer và provider độc lập. Ví dụ `checkout-api` gọi `pricing-service`; khi pricing thay response, checkout có thể lỗi dù public API không đổi.

Áp dụng cùng nguyên tắc cho internal API:

- Xác định consumer/provider owner và danh sách caller.
- Thay đổi additive trước, loại bỏ field cũ sau khi consumer đã chuyển.
- Không giả định service nội bộ có thể deploy đồng thời.
- Giữ contract test giữa service consumer và provider.
- Định nghĩa timeout, retry, circuit breaker và idempotency theo semantics.
- Version hóa event/message schema nếu giao tiếp qua queue hoặc stream.
- Theo dõi request theo service release và contract version.

Với service-to-service, một header `X-API-Version` không thay thế service identity, mTLS hoặc authorization. Không cho phép consumer chọn một version backend mà nó không được cấp quyền sử dụng.

## 11. Lỗi API và semantics cần giữ ổn định

Client thường phụ thuộc vào status code và error body để quyết định hiển thị thông báo, retry hoặc yêu cầu người dùng đăng nhập lại. Thay đổi lỗi có thể phá vỡ client dù response thành công không đổi.

Ví dụ error format:

```json
{
  "type": "https://api.example.com/errors/insufficient-stock",
  "title": "Insufficient stock",
  "status": 409,
  "code": "INSUFFICIENT_STOCK",
  "detail": "The requested quantity is not available.",
  "request_id": "req_abc123"
}
```

Đây là ví dụ định dạng lỗi theo phong cách Problem Details có mở rộng field `code` và `request_id`. Hợp đồng cần giữ ổn định mã lỗi máy đọc được; `detail` có thể thay đổi câu chữ và không nên được client dùng làm điều kiện logic.

Một số quy tắc:

- Dùng status code nhất quán với semantics HTTP và mô tả trong API contract.
- Có error code ổn định để client xử lý, không parse câu chữ thông báo.
- Phân biệt lỗi có thể retry và lỗi không thể retry.
- Không retry request ghi nếu không có idempotency hoặc cơ chế bảo đảm an toàn.
- Không đổi `401` thành `403` hoặc ngược lại tùy tiện nếu client có hành vi khác nhau cho hai trạng thái.
- Giữ correlation/request ID để hỗ trợ điều tra.
- Không trả stack trace, SQL, secret hoặc thông tin nội bộ trong error body.

## 12. Contract testing và kiểm thử ma trận phiên bản

Unit test của provider có thể pass nhưng client thực tế vẫn lỗi do parser, header, gateway policy hoặc cách serialize. Contract testing giúp xác minh hai phía đồng ý về request/response và semantics.

Các dạng kiểm thử hữu ích:

| Kiểm thử | Nội dung | Phát hiện |
| --- | --- | --- |
| Schema validation | Request/response tuân theo OpenAPI/JSON Schema/Protobuf contract | Field thiếu, kiểu sai, enum hoặc format không hợp lệ |
| Consumer-driven contract | Consumer mô tả interaction cần thiết; provider xác minh đáp ứng | Provider mới phá vỡ nhu cầu của client/service đang tồn tại |
| Provider compatibility | Provider mới chạy với contract của các consumer được hỗ trợ | Thay đổi backend phá vỡ client cũ |
| Consumer compatibility | Client mới chạy với response/provider cũ | Client giả định field hoặc capability mới luôn có |
| Gateway integration | Route, auth, header, transform và cache | Gateway làm mất hoặc thay đổi contract |
| End-to-end workflow | Hoàn tất hành trình thực tế qua nhiều service | Sai semantics giữa nhiều thành phần |
| Rollback test | Quay về phiên bản cũ sau khi version mới đã xử lý dữ liệu | Dữ liệu hoặc event không còn tương thích |

### Ma trận phiên bản cần kiểm tra

Không nhất thiết chạy mọi tổ hợp có thể tồn tại. Hãy xác định các tổ hợp theo cửa sổ rollout và chính sách hỗ trợ:

| Client | Gateway | Service | Kết quả cần xác nhận |
| --- | --- | --- | --- |
| Cũ | Cũ | Cũ | Baseline hiện tại |
| Cũ | Mới | Mới | Client cũ vẫn dùng được khi backend đã nâng cấp |
| Mới | Mới | Cũ | Client mới có fallback khi service chưa nâng cấp không? |
| Cũ | Mới | Cũ | Gateway mới không làm hỏng contract cũ |
| Mới | Cũ | Mới | Gateway cũ có chuyển tiếp đúng request/header không? |
| Partner cũ | Mới | Mới | Tích hợp bên ngoài còn được hỗ trợ không? |

Kiểm thử cần bao gồm trường hợp field missing/null, enum chưa biết, token cũ, pagination, retry, timeout, request body lớn và lỗi dependency. Với mobile client, giữ lại ít nhất các phiên bản đang nằm trong chính sách hỗ trợ thực tế.

## 13. Consumer-driven contract và OpenAPI

OpenAPI giúp mô tả endpoint, schema, authentication và response. Tuy nhiên, file OpenAPI chỉ có giá trị khi được cập nhật và dùng trong pipeline. Consumer-driven contract bổ sung góc nhìn của client: consumer thực sự cần những interaction nào và provider có còn đáp ứng chúng không.

Ví dụ một phần OpenAPI rút gọn:

```yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 2.0.0
paths:
  /api/v2/orders/{orderId}:
    get:
      operationId: getOrder
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
      responses:
        "200":
          description: Order found
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Order"
        "404":
          description: Order not found
components:
  schemas:
    Order:
      type: object
      required: [order_id, status, total_amount]
      properties:
        order_id:
          type: string
        status:
          type: string
        total_amount:
          type: integer
        delivery_window:
          type: [string, "null"]
```

Ví dụ chỉ minh họa cách mô tả một endpoint và field tùy chọn có thể null. Trong API thật cần mô tả thêm currency/unit, enum, format, error response, security scheme, pagination, rate limit và semantics nghiệp vụ. Không dựa vào `info.version` để thay thế version của từng schema nếu nhiều contract được phục vụ song song.

Pipeline có thể:

1. Lint và validate OpenAPI/schema.
2. So sánh contract mới với bản đã phát hành để phát hiện breaking change.
3. Chạy consumer-driven contract tests cho các consumer đang được hỗ trợ.
4. Chạy provider tests với dữ liệu và request mẫu.
5. Deploy lên staging và chạy integration test qua gateway.
6. Chỉ cho phép promote khi các contract quan trọng đạt.

## 14. Deprecation và sunset API cũ

Khi cần loại bỏ API version hoặc field cũ, hãy thực hiện deprecation có kế hoạch. Deprecation nghĩa là thông báo một API/field không còn được khuyến nghị và sẽ bị loại bỏ theo lịch; sunset là thời điểm dự kiến ngừng cung cấp.

Một quy trình deprecation nên có:

1. Xác định endpoint/field/client bị ảnh hưởng và lý do thay đổi.
2. Công bố API thay thế, hướng dẫn migration và thời hạn hỗ trợ.
3. Đo request theo client/API version để biết ai còn sử dụng.
4. Thông báo trực tiếp cho partner/tenant quan trọng theo quy trình hỗ trợ.
5. Có thể thêm response header deprecation/sunset nếu phù hợp với chính sách và nền tảng.
6. Theo dõi usage và lỗi sau khi client chuyển đổi.
7. Ngừng API cũ khi hết thời hạn và các consumer quan trọng đã được xử lý.

Ví dụ response header minh họa:

```http
Deprecation: @1798761600
Sunset: Tue, 31 Mar 2027 00:00:00 GMT
Link: <https://developer.example.com/migrations/orders-v1-to-v2>; rel="deprecation"
```

Giá trị ngày trong ví dụ chỉ minh họa một thời điểm; khi triển khai cần dùng đúng cú pháp và chính sách header theo tiêu chuẩn/implementation hiện hành. Header không thay thế thông báo chủ động, tài liệu migration hoặc theo dõi consumer.

Với client không thể ép cập nhật, có thể cần duy trì version cũ lâu hơn, giới hạn tính năng mới hoặc áp dụng minimum supported client version có thông báo và lộ trình rõ ràng. Việc chặn client cũ cần được xem xét theo tác động người dùng và cam kết dịch vụ.

## 15. Quan sát tương thích API trong production

Để biết contract cũ còn được sử dụng hay không, telemetry cần phân biệt API version, client version, gateway release và backend release.

Các metric/log hữu ích:

- Request count theo API version, route, method và client type.
- Tỷ lệ 4xx/5xx, timeout và lỗi schema theo version.
- Số request còn gửi field cũ hoặc thiếu field mới.
- Tỷ lệ client gửi enum/capability không nhận diện.
- Request latency và response size theo version.
- Tỷ lệ retry, idempotency conflict và lỗi auth/token.
- Consumer/service nào còn gọi endpoint cũ.
- Thời điểm request cuối cùng của từng client/version.

Tránh đưa user ID, email, access token hoặc toàn bộ URL có dữ liệu nhạy cảm vào metric label. Dùng ID giả danh, sampling và log có kiểm soát để điều tra. Cardinality của label như `client_version` cần được giới hạn theo cách phù hợp.

Khi theo dõi deprecation, không chỉ nhìn tổng request. Một partner có ít request nhưng quy trình kinh doanh quan trọng có thể vẫn phụ thuộc API cũ. Cần kết hợp usage telemetry với danh sách consumer owner và xác nhận chuyển đổi.

## 16. Quy trình phát hành API tương thích

Một quy trình tham khảo khi thay đổi API:

1. **Inventory:** liệt kê client, gateway, service và partner đang dùng contract hiện tại.
2. **Classify:** phân loại thay đổi additive hay breaking; đánh giá backward/forward compatibility.
3. **Design:** chọn cách versioning, schema, fallback, deprecation và thời hạn hỗ trợ.
4. **Test:** chạy schema diff, contract tests, compatibility matrix và end-to-end workflow.
5. **Expand provider:** triển khai provider/gateway có thể phục vụ cả contract cũ và mới.
6. **Migrate consumers:** nâng client/service theo nhóm; quan sát usage và lỗi theo version.
7. **Promote:** mở rộng traffic hoặc capability khi các gate đạt.
8. **Deprecate:** thông báo và ngừng khuyến nghị contract cũ sau khi consumer đã chuyển.
9. **Contract:** loại bỏ route/field cũ khi hết cửa sổ hỗ trợ và có xác nhận.

Với Rolling Update, provider mới có thể cùng chạy với provider cũ; cần giữ contract tương thích giữa các replica và schema. Với Blue-Green, Green phải hỗ trợ các client hiện có ngay khi nhận traffic. Với Canary, cả stable và candidate cần hiểu request/response mà router có thể gửi tới. Với multi-region, các region có thể cập nhật khác thời điểm nên contract phải hỗ trợ version skew trong thời gian dài hơn.

## 17. Thực hành: nâng cấp Orders API từ v1 lên v2

**Bối cảnh:** một hệ thống thương mại điện tử có web client, mobile client, API gateway và `orders-service`. API v1 dùng field `shipping_address`; nhóm muốn bổ sung `delivery_address` và endpoint mới để hiển thị khoảng thời gian giao hàng. Mobile client cũ có thể chưa cập nhật trong nhiều tuần.

### Phần A — Lập inventory và compatibility matrix

1. Liệt kê web/mobile/partner client, gateway và service consumer.
2. Ghi API version và các field/status mà mỗi consumer đang dùng.
3. Xác định tổ hợp cũ/mới có thể tồn tại trong rollout.
4. Phân loại field mới là optional; xác định các thay đổi nào sẽ là breaking.

### Phần B — Expand provider

1. Cập nhật `orders-service` để chấp nhận `shipping_address` và `delivery_address`.
2. Xác định quy tắc ưu tiên nếu request có cả hai field và cách xử lý nếu giá trị khác nhau.
3. Trả response có field mới theo chính sách tương thích; giữ field cũ trong giai đoạn chuyển tiếp.
4. Cập nhật gateway để chuyển tiếp field/header và ghi telemetry theo API/client version.
5. Chạy contract tests với client cũ và service consumer cũ.

### Phần C — Migrate consumer

1. Phát hành web client mới đọc `delivery_address` và fallback khi field chưa có.
2. Phát hành mobile client mới theo lịch; giữ hỗ trợ phiên bản cũ theo chính sách.
3. Cập nhật partner/service consumer và theo dõi request còn dùng field cũ.
4. Kiểm tra endpoint mới qua gateway, auth, rate limit, cache và error handling.

### Phần D — Deprecate và contract

1. Công bố thời hạn deprecation và tài liệu chuyển đổi.
2. Theo dõi usage của field/endpoint cũ trong cửa sổ đủ dài.
3. Xác nhận các consumer quan trọng đã chuyển hoặc có kế hoạch hỗ trợ.
4. Chỉ loại bỏ field cũ khi hết thời hạn hỗ trợ và có phê duyệt.
5. Kiểm tra rollback: service cũ có đọc được dữ liệu được tạo bởi client/provider mới không?

### Phiếu ghi kết quả

| Hạng mục | Bằng chứng cần lưu |
| --- | --- |
| Consumer inventory | Client, partner, gateway và service owner |
| Contract | OpenAPI/schema version, request/response và error semantics |
| Compatibility matrix | Các tổ hợp client/gateway/service cũ-mới đã kiểm thử |
| Change classification | Additive/breaking, backward/forward compatibility |
| Versioning | URI/header/media type/capability và quy tắc precedence |
| Gateway | Route, auth, transform, cache/Vary và telemetry |
| Contract tests | Schema diff, consumer/provider tests và E2E result |
| Deprecation | Thông báo, deadline, usage còn lại và xác nhận consumer |
| Rollback | Khả năng tương thích dữ liệu và thời gian quay về contract cũ |

## 18. Tiêu chí hoàn thành bài thực hành

Người học hoàn thành bài khi có thể:

1. Giải thích vì sao client, gateway và service có thể chạy các phiên bản khác nhau cùng lúc.
2. Phân biệt backward compatibility và forward compatibility theo đúng consumer/provider.
3. Nhận diện thay đổi API additive và breaking ở request, response, enum, error và semantics.
4. Áp dụng expand–migrate–contract để đổi field mà không yêu cầu mọi client cập nhật cùng lúc.
5. Chọn chiến lược versioning API và quy tắc negotiation rõ ràng.
6. Xác định vai trò và giới hạn của gateway trong routing, validation, transformation và observability.
7. Thiết kế contract test và ma trận phiên bản cho client/gateway/service.
8. Lập kế hoạch deprecation/sunset dựa trên usage thực tế và chính sách hỗ trợ.
9. Phát hành và rollback API mà không làm mất tương thích dữ liệu hoặc phá vỡ consumer đang được hỗ trợ.

Giữ tương thích API là quản lý một hợp đồng qua nhiều nhịp phát hành. Khi provider mở rộng trước, consumer chuyển đổi có kiểm soát, gateway định tuyến minh bạch và contract cũ chỉ được loại bỏ sau khi có bằng chứng sử dụng, các thành phần có thể nâng cấp độc lập mà vẫn duy trì hoạt động của toàn hệ thống.
