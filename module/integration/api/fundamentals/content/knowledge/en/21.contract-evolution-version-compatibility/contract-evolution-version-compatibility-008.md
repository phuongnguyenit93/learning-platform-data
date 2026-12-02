# Cân nhắc version trong URL, header và media type

> **Chương:** Tiến hóa hợp đồng, phiên bản và khả năng tương thích  
> **Học phần:** `INTEGRATION_API_FUNDAMENTALS`

## Mục tiêu học tập

Một hệ thống cấp chứng chỉ công bố API `GET /certificates/{id}`. Ứng dụng di động phiên bản cũ chờ trường `issued` kiểu boolean; ứng dụng mới muốn trường `status` theo tập trạng thái `DRAFT`, `ISSUED`, `REVOKED` và thêm `issuedAt`. Nếu server bỏ trường cũ ngay lập tức, ứng dụng đã cài trên thiết bị người dùng có thể không đọc được phản hồi. Ngược lại, nếu duy trì mọi trường cũ mãi, hợp đồng sẽ phình to, khó kiểm thử, khó bảo mật và tốn công duy trì.

Một hướng là công bố **hai phiên bản hợp đồng** trong thời gian chuyển đổi. Nhưng client nên chọn phiên bản ở đâu?

- Trong **URL**: `GET /v1/certificates/cert_8245` và `GET /v2/certificates/cert_8245`.
- Trong **request header riêng**: `GET /certificates/cert_8245` kèm `Api-Version: 2`.
- Qua **HTTP media type**: `GET /certificates/cert_8245` kèm `Accept: application/vnd.learning.certificate.v2+json`.

Cả ba có thể được thiết kế đúng. Khác biệt không chỉ là cú pháp: chúng ảnh hưởng **khả năng quan sát, bộ nhớ đệm, định tuyến gateway, liên kết tài nguyên, SDK, khả năng thử nghiệm, chính sách ngừng hỗ trợ và rủi ro client đọc nhầm hợp đồng**.

Bài học thuộc `INTEGRATION_API_FUNDAMENTALS`, với mục tiêu thiết kế API như **hợp đồng giao tiếp giữa các hệ thống**, cân nhắc dữ liệu, request–response, HTTP, lỗi, phiên bản, bảo mật, độ tin cậy, hiệu năng và tính tương thích. Bài này không đặt ra một quy tắc “luôn dùng /v1”; thay vào đó xây dựng **khung quyết định có căn cứ** cho từng hệ sinh thái tích hợp.

Sau bài này, bạn có thể:

1. Phân biệt **phiên bản API contract**, **phiên bản biểu diễn dữ liệu**, **phiên bản tài nguyên/ETag** và **phiên bản SDK**.
2. So sánh ba cách chọn version: **URL/path**, **request header**, **media type với Accept/Content-Type**.
3. Giải thích tác động của từng cách lên **caching**, `Vary`, content negotiation, API gateway, logging và tài liệu OpenAPI.
4. Thiết kế phản hồi cho **phiên bản thiếu, không hỗ trợ, mâu thuẫn**, bao gồm cách dùng `400`, `406`, `415` phù hợp ngữ cảnh.
5. Phân biệt thay đổi tương thích ngược với thay đổi **breaking**, kể cả thay đổi ngữ nghĩa không thể nhìn ra chỉ từ JSON Schema.
6. Viết migration plan: **hỗ trợ song song**, thông báo ngừng hỗ trợ, thử nghiệm consumer, giám sát lưu lượng và kế hoạch sunset.
7. Tránh nhầm **schema version** với quyền truy cập, phiên bản dữ liệu, idempotency key hoặc optimistic concurrency.
8. Thiết kế một ví dụ API có hai phiên bản và bộ kiểm thử đủ để vận hành an toàn qua giai đoạn chuyển đổi.

## 1. Versioning giải quyết vấn đề nào?

**API contract** là thỏa thuận mà consumer dựa vào để gửi request và xử lý response: URI, method, status code, headers, media type, schema, ý nghĩa field, validation, cách phân trang, lỗi, authorization, giới hạn và hành vi retry.

Khi provider thay đổi contract theo cách một client đang hoạt động không thể dùng tiếp, provider cần cân nhắc:
- **Tiến hóa tương thích** trong cùng contract;
- **Mở một phiên bản mới** cho client lựa chọn;
- **Giữ hai hành vi song song** trong thời gian migration;
- Hoặc một **thỏa thuận rollout** đặc thù khi toàn bộ client do cùng tổ chức quản lý.

### 1.1. Version không phải biện pháp chữa mọi thay đổi

Nếu muốn thêm một trường tùy chọn vào response, không nhất thiết phải tạo `v2`. Nhiều consumer bỏ qua trường không biết và tiếp tục hoạt động. Nhưng đừng tự kết luận “thêm field luôn tương thích”: client code generation quá chặt, chữ ký payload, parser từ chối unknown field hoặc schema contract cố định có thể phản ứng khác.

Ngược lại, thay đổi ý nghĩa của một field mà **không đổi tên, kiểu hoặc JSON shape** có thể là breaking change nghiêm trọng:

```json
{
  "amount": 1000,
  "currency": "VND"
}
```

Nếu trước đây `amount` biểu diễn **đồng** nhưng sau đó server chuyển sang **đơn vị 1/100 đồng** mà vẫn giữ `number` và cùng field, consumer có thể tính sai tiền dù JSON vẫn parse được.

### 1.2. Mục tiêu của versioning

Một chiến lược version tốt cần:
1. Cho client **biết chắc** mình đang dùng contract nào.
2. Cho server **định tuyến và validate** đúng contract.
3. Hỗ trợ **trải nghiệm migration có dự đoán được**.
4. Cho vận hành **đo mức sử dụng theo version**.
5. Cho phép **ngừng hỗ trợ có kiểm soát** mà không cắt nhầm client quan trọng.
6. Không làm thay đổi ý nghĩa HTTP, phân quyền hoặc tính nhất quán một cách mập mờ.

**Versioning là cơ chế quản trị hợp đồng**, không chỉ là một chuỗi ký tự trong URL.

## 2. Bốn thứ thường bị gọi chung là “version”

| Khái niệm | Ví dụ | Trả lời câu hỏi |
| --- | --- | --- |
| **API contract version** | `/v1/...`, `Api-Version: 2` | Client đang nói theo quy tắc request/response nào? |
| **Representation/media type version** | `application/vnd.learning.certificate.v2+json` | Client mong muốn/cung cấp dạng biểu diễn nào? |
| **Resource state version** | `ETag: "cert_8245-v7"` | Bản ghi/representation đã thay đổi so với lần đọc trước chưa? |
| **SDK/client release version** | `my-sdk/4.2.0` | Phần mềm consumer đang chạy bản phát hành nào? |

### 2.1. API v2 không đồng nghĩa tài nguyên version 2

```http
GET /v2/certificates/cert_8245 HTTP/1.1
Host: api.example.test
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "certificate-state-17"

{
  "id": "cert_8245",
  "status": "ISSUED",
  "issuedAt": "2026-11-27T08:00:00Z"
}
```

Ở đây:
- `v2` là **phiên bản contract**.
- `certificate-state-17` là **validator/ETag của representation được chọn** theo HTTP, không phải “API v17”.
- Người dùng có thể dùng SDK 4.2.0 để gọi API v2, nhưng SDK version cũng không phải API version.

ETag và `If-Match` dùng cho **conditional requests/optimistic concurrency**, không để lựa chọn phiên bản API.

### 2.2. Version của schema dữ liệu nội bộ cũng khác

Database migration version, event schema revision, snapshot version hoặc deployment build ID không nhất thiết phải xuất hiện trên public API. Một deploy có thể hỗ trợ đồng thời v1 và v2, còn một API version có thể được phục vụ qua nhiều bản deploy liên tiếp.

**Đừng buộc client nâng API version mỗi lần server release**, trừ khi thật sự có thay đổi contract không thể tương thích.

## 3. Ba cách chọn phiên bản: bảng so sánh nhanh

| Tiêu chí | Version trong URL | Version trong request header | Version trong media type |
| --- | --- | --- | --- |
| Ví dụ | `/v2/certificates/{id}` | `Api-Version: 2` | `Accept: application/vnd.learning.certificate.v2+json` |
| Dễ nhìn trong liên kết/log URL | **Rất rõ** | Phải xem header | Phải xem Accept/Content-Type |
| Thử bằng trình duyệt/link/curl | Đơn giản | Cần đặt header | Cần đặt header Accept |
| Định tuyến gateway/CDN | Thường thuận tiện | Cần quy tắc header | Cần hiểu content negotiation |
| Cache phân biệt version | URI thường tạo key khác | Cần `Vary`/cache key đúng | Cần `Vary: Accept`/cache key đúng |
| Cùng URI cho nhiều biểu diễn | Thường là URI khác nhau | Có | **Đúng tinh thần negotiation** |
| SDK/OpenAPI phổ thông | Tương đối dễ | Header parameter/config chung | Dễ phức tạp hơn với media types |
| Liên kết/Bookmark | Có version trực tiếp | URL không tự đủ thông tin | URL không tự đủ thông tin |
| Phân biệt request/response media type | Thường không được giải quyết riêng | Chọn contract qua header | Cần thiết kế `Accept` và `Content-Type` |
| Rủi ro cấu hình sai | Version rải trên URL, link và route | Proxy bỏ header, cache thiếu Vary | Parser Accept phức tạp, cache thiếu Vary |
| Phù hợp nổi bật | Public REST APIs, SDK đa dạng | Hạ tầng kiểm soát client/gateway | Nhiều representation, negotiation có chủ đích |

Không có một ô nào xác định tất cả hệ thống phải chọn một phương án. Hãy cân đối **khả năng consumer thật sự sử dụng**, yêu cầu vận hành và khả năng của hạ tầng.

## 4. Version trong URL: cách dễ nhìn và dễ triển khai

Mẫu phổ biến:

```http
GET /v1/certificates/cert_8245 HTTP/1.1
Host: api.example.test
Accept: application/json
```

```http
GET /v2/certificates/cert_8245 HTTP/1.1
Host: api.example.test
Accept: application/json
```

Mỗi URL xác định **một điểm truy cập hợp đồng** khác nhau. Gateway có thể định tuyến `/v1/*` tới adapter v1 và `/v2/*` tới adapter v2; OpenAPI có thể công bố hai cây path rõ ràng.

### 4.1. Ưu điểm của URL versioning

- Người dùng nhìn một URL có thể nhận ra contract dự kiến.
- HTTP logs, gateway metrics, WAF rules, routing và API documentation thường phân nhóm dễ.
- Link, bookmark, copied curl command giữ luôn lựa chọn version.
- URI khác nhau thường tạo **cache key khác nhau** theo cơ chế cache HTTP thông thường.
- SDK có thể đặt một base path cố định, ví dụ `/v2`.
- Có thể rollout hoặc rollback v2 theo tuyến mà không phải phân tích header trước định tuyến.

### 4.2. Chi phí và giới hạn

- Đường dẫn thay đổi có thể ảnh hưởng **mọi link, client config, callbacks, pagination links**.
- Nếu một resource logic có hai URI, cần thống nhất **ID và danh tính nghiệp vụ** giữa phiên bản.
- Dễ nhân bản tài liệu, gateway rules và route handlers nếu không có tầng adapter tái sử dụng.
- Nếu đưa version vào mọi đường dẫn, URI version cũ có thể tồn tại rất lâu trong hệ thống consumer.
- Các đường URI khác nhau không mặc định chia sẻ **cache invalidation, ETag hay Location**.

**Đừng tạo hai bản ghi nghiệp vụ** chỉ vì có hai URL `/v1/certificates/cert_8245` và `/v2/certificates/cert_8245`. Chúng có thể là hai hợp đồng biểu diễn của **cùng tài nguyên logic**.

### 4.3. URL không nhất thiết phải chứa số version ở mọi path

Các lựa chọn còn có hostname hoặc query parameter, ví dụ `api-v2.example.test` hoặc `?apiVersion=2`, nhưng bài này tập trung vào ba cơ chế **URL path, header và media type**. Hostname/query có trade-off riêng về DNS, routing, cache và tài liệu, không mặc nhiên tương đương với path segment.

### 4.4. URL là một phần của hợp đồng liên kết

Nếu response v2 chứa:

```json
{
  "id": "cert_8245",
  "links": {
    "self": "/v2/certificates/cert_8245",
    "download": "/v2/certificates/cert_8245/download"
  }
}
```

thì server cần phát link đúng version hoặc có **quy tắc liên kết chéo** rõ ràng. Không vô tình trả `/v1/...` từ v2 nếu v1 không cung cấp cùng schema/permission.

## 5. Version qua request header: giữ URI ổn định

Một cách khác cho client gửi version bằng header **do API tự định nghĩa**:

```http
GET /certificates/cert_8245 HTTP/1.1
Host: api.example.test
Api-Version: 2
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Api-Version: 2
Vary: Api-Version

{
  "id": "cert_8245",
  "status": "ISSUED",
  "issuedAt": "2026-11-27T08:00:00Z"
}
```

`Api-Version` là tên header **tùy biến trong ví dụ**, **không phải header chuẩn HTTP tự động được mọi hệ thống hỗ trợ**. Một số sản phẩm dùng `X-API-Version`; khi thiết kế mới, nên tránh mặc nhiên chọn tiền tố `X-` vì lịch sử khuyến nghị hạn chế các tên trường “X-” cho giao thức mới.

### 5.1. Ưu điểm

- URI tài nguyên có thể giữ nguyên qua nhiều phiên bản contract.
- Client có thể cấu hình version ở một HTTP interceptor/middleware chung.
- Version có thể nằm ngoài resource hierarchy, thuận tiện cho một số API muốn URI ổn định.
- Khi provider và consumer cùng kiểm soát gateway/SDK, header có thể được quản trị tập trung.

### 5.2. Rủi ro

- Một URL được sao chép không đủ cho người nhận biết phải gửi version nào.
- Gateway, CDN, reverse proxy và HTTP client phải **forward/whitelist header** chính xác.
- Nếu response khác nhau theo header, shared cache phải phân biệt qua **`Vary: Api-Version` hoặc cache-key policy tương đương**.
- Hệ thống telemetry chỉ nhìn path dễ trộn request v1/v2.
- Nếu header không có, server phải có **chính sách mặc định ổn định** hoặc lỗi rõ; không âm thầm nâng version.
- Client có thể gửi nhiều giá trị/giá trị lỗi định dạng; cần parser và policy nhất quán.

### 5.3. Header version không phải header phân quyền

`Api-Version: 2` **không chứng minh caller được phép sử dụng API**. Server vẫn cần xác thực access token/session, kiểm scope/tenant/resource, validation của contract v2 và rate limit theo policy.

### 5.4. Header bị mất trên đường proxy

Một sự cố phổ biến:
1. Client gửi `Api-Version: 2`.
2. Gateway không chuyển header đến service.
3. Service fallback về v1.
4. Client parse body theo schema v2 và gặp lỗi, hoặc tệ hơn là xử lý sai ngữ nghĩa.

Cần test **end-to-end qua tất cả tầng**, không chỉ unit test của router. Nếu thiếu header là lỗi trong policy, server nên từ chối thay vì âm thầm trả sai phiên bản.

## 6. Version qua media type: đàm phán biểu diễn

HTTP có cơ chế **content negotiation**. Client mô tả những loại biểu diễn mà nó có thể nhận qua `Accept`; server thông báo loại biểu diễn thực trả bằng `Content-Type`.

Một API có thể định nghĩa:

```http
GET /certificates/cert_8245 HTTP/1.1
Host: api.example.test
Accept: application/vnd.learning.certificate.v2+json
```

```http
HTTP/1.1 200 OK
Content-Type: application/vnd.learning.certificate.v2+json
Vary: Accept

{
  "id": "cert_8245",
  "status": "ISSUED",
  "issuedAt": "2026-11-27T08:00:00Z"
}
```

`application/vnd.learning.certificate.v2+json` là **media type minh họa do một API định nghĩa**; không tự được đăng ký hoặc được mọi thư viện hiểu chỉ vì có chuỗi `vnd`. Hậu tố cấu trúc `+json` cho biết biểu diễn dùng cú pháp JSON khi được áp dụng đúng; nó **không** tự định nghĩa ý nghĩa nghiệp vụ của các field.

### 6.1. Ưu điểm

- Một URI có thể cung cấp nhiều **representation** cho cùng tài nguyên logic.
- Kết hợp với content negotiation HTTP thay vì đặt version ở một header không có ngữ nghĩa chọn format.
- Hữu ích nếu đồng thời có nhiều format/representation như bản ngắn, bản đầy đủ hoặc những thế hệ schema khác nhau.
- Phù hợp với các hệ thống đã có cơ chế phân loại `Accept`/`Content-Type` và tooling hiểu media type.

### 6.2. Nhược điểm

- Cấu hình SDK, browser, CLI và API gateway phức tạp hơn URL versioning.
- Log chỉ có URI không cho biết version client đã nhận.
- Shared cache cần phản ánh `Accept` hoặc một cơ chế chọn variant đúng.
- Phải định nghĩa trường hợp client gửi nhiều media ranges, wildcard và quality values.
- Một số client/library mặc định chỉ gửi `Accept: application/json`; có thể cần cấu hình explicit.
- Tài liệu/migration cần giải thích cách gửi request body của phiên bản phù hợp.

**Media type versioning là lựa chọn có chủ đích**, không nên áp dụng chỉ vì nghe có vẻ “RESTful hơn”.

## 7. Một media type có thể chứa version bằng tham số

Một lựa chọn khác ngoài đưa version vào subtype là **tham số media type**:

```http
GET /certificates/cert_8245 HTTP/1.1
Accept: application/vnd.learning.certificate+json; version=2
```

Server có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: application/vnd.learning.certificate+json; version=2
Vary: Accept
```

Hai chiến lược minh họa:
- **Subtype có version**: `application/vnd.learning.certificate.v2+json`.
- **Tham số có version**: `application/vnd.learning.certificate+json; version=2`.

Cả hai đều cần **định nghĩa và kiểm thử parsing/matching** nhất quán. Không suy ra các thư viện HTTP bên thứ ba đều xử lý tham số `version` như một yêu cầu “v2” nếu chúng chỉ kiểm prefix `application/json`.

### 7.1. Không lạm dụng version trong media type cho mọi thay đổi

Nếu endpoint `GET /health` trả một JSON đơn giản ổn định hoặc một response không có body, media type versioning có thể tăng phức tạp không cần thiết. Phải cân nhắc **phạm vi versioning**: cho một representation, một nhóm resource hay toàn API.

### 7.2. Cẩn thận với Accept wildcard

Client có thể gửi:

```http
Accept: application/json, application/vnd.learning.certificate.v2+json;q=0.9
```

hoặc `Accept: */*`. Quy tắc HTTP về media ranges, specificity và quality có chi tiết; API phải dùng parser đáng tin và định nghĩa **mặc định, ưu tiên và kết quả khi nhiều biến thể cùng được phép**. Không tự kết luận “thấy chữ v2 trong chuỗi header nghĩa client chọn v2”.

## 8. Accept khác Content-Type: phân biệt hai chiều giao tiếp

Một lỗi thiết kế là dùng `Accept` thay cho `Content-Type` hoặc ngược lại.

- **Request `Content-Type`:** biểu diễn của **body client gửi đến** (nếu có).
- **Request `Accept`:** loại representation **client muốn nhận từ server**.
- **Response `Content-Type`:** loại representation **server thực tế trả**.

### 8.1. GET chỉ có Accept vẫn có ý nghĩa

```http
GET /certificates/cert_8245 HTTP/1.1
Host: api.example.test
Accept: application/vnd.learning.certificate.v2+json
```

GET thông thường không có request body, nên không cần `Content-Type` để “chọn v2”; chính `Accept` phục vụ negotiation cho response.

### 8.2. POST có thể cần hai version của body và response

```http
POST /certificates HTTP/1.1
Host: api.example.test
Authorization: Bearer ACCESS_TOKEN_REDACTED
Content-Type: application/vnd.learning.certificate-create.v2+json
Accept: application/vnd.learning.certificate.v2+json
Idempotency-Key: issue-cmp-8245

{
  "completionAttemptId": "cmp_8245",
  "template": {"id": "tmpl_default"}
}
```

Ở ví dụ:
- `Content-Type` nói server phải **parse input theo create-request v2**.
- `Accept` yêu cầu response certificate representation v2.
- Chúng có thể thuộc **hai media type riêng**, vì input và output không luôn có cùng schema.
- `Idempotency-Key` vẫn định danh một ý định nghiệp vụ, **không phải version selector**.

Provider có thể quy định request/response version phải khớp theo chính sách chung, hoặc hỗ trợ một số kết hợp khác nhau. Dù chọn cách nào, cần nói rõ các tổ hợp hợp lệ và từ chối các tổ hợp không được hỗ trợ.

### 8.3. Response 204/304 không mang body

Khi server trả `204 No Content` hoặc `304 Not Modified`, không có representation body thông thường để client parse. Nhưng lựa chọn contract vẫn ảnh hưởng **cách giải thích thao tác, validators, links và cache metadata**. Không dựa vào việc response không có body để cho mọi version thành một endpoint có hành vi khác nhau mà không tài liệu hóa.

## 9. Lỗi chọn phiên bản: 400, 406 và 415 có vai trò khác nhau

Không phải mọi lỗi liên quan version đều nên trả `400`. Hãy phân biệt **thành phần nào không được hỗ trợ**.

| Tình huống | Status cân nhắc | Lý do |
| --- | --- | --- |
| Header `Api-Version` thiếu khi contract bắt buộc | `400 Bad Request` | Chính sách cú pháp/đầu vào của API. |
| Header `Api-Version: banana` sai định dạng | `400 Bad Request` | Giá trị selector không hợp lệ. |
| Header `Api-Version: 9` không được hỗ trợ | `400` hoặc lỗi 4xx được định nghĩa riêng | Header tùy biến, không có HTTP status bắt buộc dành riêng cho giá trị này. |
| `Accept` chỉ yêu cầu media type mà server không sẵn lòng cung cấp | `406 Not Acceptable` | Không có representation đáp ứng negotiation. |
| Request body có `Content-Type` mà server không hỗ trợ xử lý | `415 Unsupported Media Type` | Không hỗ trợ định dạng body gửi tới. |
| URL `/v9/...` không có route | `404 Not Found` hoặc lỗi version routing được công bố | Tuỳ cách provider thể hiện endpoint/version không tồn tại. |
| URL `/v1/...` nhưng `Api-Version: 2` xung đột chính sách | `400` hoặc lỗi conflict phù hợp | Chọn version mâu thuẫn, cần từ chối thay vì đoán. |
| Token không hợp lệ hoặc thiếu quyền | `401`/`403` theo auth contract | Đừng nhầm version parsing với authorization. |

**Không gán tự động `406` cho mọi header version:** `406` có ngữ nghĩa gắn với proactive response content negotiation; nếu dùng custom `Api-Version`, cần chính sách status riêng.

### 9.1. Ví dụ response không hỗ trợ Accept

```http
GET /certificates/cert_8245 HTTP/1.1
Host: api.example.test
Accept: application/vnd.learning.certificate.v9+json
```

```http
HTTP/1.1 406 Not Acceptable
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-Id: req_version_8245

{
  "type": "https://api.example.test/problems/representation-not-supported",
  "title": "Requested representation is not supported",
  "status": 406,
  "code": "UNSUPPORTED_RESPONSE_MEDIA_TYPE",
  "requestId": "req_version_8245"
}
```

`406` là lựa chọn khi server **không sẵn lòng** trả một representation khác ngoài các media type được client chấp nhận. Nội dung `application/problem+json` trong lỗi cần được xác định theo error contract; client không nên xem nó là certificate representation được đàm phán.

### 9.2. Ví dụ input version không được hỗ trợ

```http
POST /certificates HTTP/1.1
Content-Type: application/vnd.learning.certificate-create.v9+json
Accept: application/vnd.learning.certificate.v2+json

{"completionAttemptId":"cmp_8245"}
```

```http
HTTP/1.1 415 Unsupported Media Type
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/unsupported-input-media-type",
  "title": "Request representation is not supported",
  "status": 415,
  "code": "UNSUPPORTED_REQUEST_MEDIA_TYPE"
}
```

Trong ví dụ, server không hỗ trợ **đọc request body** theo input media type v9. Trả `406` ở đây chỉ vì “v9” sẽ nhập nhằng hướng request/response.

### 9.3. Không fallback âm thầm từ v9 về v1

Nếu client chủ động yêu cầu v9 nhưng server lại trả JSON v1 với `200`, client có thể parse sai hoặc dùng sai nghiệp vụ. **Unsupported explicit version nên được báo rõ**. Fallback mặc định, nếu có, chỉ nên áp trong các trường hợp đã thỏa thuận và có kiểm thử tương thích.

## 10. Khi client không gửi version, phải có chính sách ổn định

Một API cho phép `GET /certificates/{id}` không có selector phải quyết định:
- Trả một **version mặc định cố định**?
- Suy ra từ credential, app registration hoặc endpoint?
- Trả lỗi yêu cầu chọn version?
- Dùng content negotiation theo `Accept` với fallback đã công bố?

Không có lựa chọn đúng cho mọi hệ thống, nhưng cần nhất quán.

### 10.1. Nguy cơ “latest” tự thay đổi

Hôm nay, `GET /certificates/cert_8245` không có header trả v1; sau deploy, server mặc định trả v2. Một ứng dụng cũ chưa thay code có thể bị breaking change **dù nó không đổi request**.

Một lựa chọn an toàn hơn là:
- Duy trì default đã công bố trong thời gian hỗ trợ;
- Yêu cầu explicit version cho những consumer cần hợp đồng ổn định;
- Hoặc áp chính sách migration/default change có thông báo và kiểm thử tương thích.

### 10.2. Định nghĩa rõ hành vi duplicate/không hợp lệ

```http
Api-Version: 1
Api-Version: 2
```

hoặc một field có danh sách `Api-Version: 1, 2` không thể được xử lý theo kiểu “chọn phần tử đầu” tùy ý. Header tùy biến phải có grammar rõ (một giá trị hay danh sách), xử lý duplicate và cách báo lỗi an toàn. Gateway, framework, backend phải **parse thống nhất** để tránh request smuggling/mismatch trong điều hướng quyền hoặc schema.

## 11. Caching: vấn đề lớn nhất khi version không nằm trong URL

Với URL versioning:

```text
GET /v1/certificates/cert_8245
GET /v2/certificates/cert_8245
```

Hai URI thông thường tạo các **cache key khác nhau** theo HTTP cache model; client ít gặp nguy cơ v1 được phục vụ vào v2 chỉ vì cùng URI. Tuy nhiên, vẫn cần `Vary` khi response còn phụ thuộc các request header khác, và mọi cache phải được cấu hình đúng.

Với header/media type, cùng URI có thể trả **hai body khác nhau**. Cache phải hiểu yếu tố nào chọn biến thể.

### 11.1. Header version cần Vary tương ứng

```http
HTTP/1.1 200 OK
Content-Type: application/json
Api-Version: 2
Vary: Api-Version
Cache-Control: public, max-age=60

{"id":"cert_8245","status":"ISSUED"}
```

**Đây chỉ là minh họa `Vary`, không phải đề xuất cache public cho chứng chỉ cá nhân.** Với tài nguyên có quyền riêng, cần chính sách `private`/`no-store` hoặc caching có scope phù hợp.

### 11.2. Media type cần Vary: Accept

```http
HTTP/1.1 200 OK
Content-Type: application/vnd.learning.public-course.v2+json
Vary: Accept
Cache-Control: public, max-age=60

{"courseId":"course_101","title":"API Fundamentals"}
```

Khi response được chọn theo `Accept`, `Vary: Accept` giúp cache biết biến thể phụ thuộc Accept. Nếu còn tùy ngôn ngữ, encoding, tenant hoặc cơ chế khác, cần mô hình cache key và chính sách phù hợp; không “quên” những chiều quan trọng chỉ vì đã có Accept.

### 11.3. Shared cache và dữ liệu xác thực

Đừng đặt `Cache-Control: public` cho dữ liệu cá nhân chỉ để minh họa nhanh hơn trong môi trường thật. Với request có Authorization/session/tenant scope:
- Cân nhắc `private` hoặc `no-store` theo tính chất dữ liệu;
- Không cho shared cache phát response của user A cho user B;
- Nếu server-side cache, key/partition phải dựa trên quyền và context đã xác minh;
- Kiểm tra invalidation, permission changes, ETag và tính nhất quán sau ghi.

**Bản v1 và v2 có thể cùng tài nguyên logic nhưng cache representation phải tách đúng**, kể cả khi ETag có cú pháp giống nhau.

### 11.4. CDN có thể không dùng Vary như bạn tưởng

Một số CDN có cache-key configuration riêng hoặc chính sách lọc/normalization headers. Không chỉ nhìn response `Vary` trong unit test để kết luận an toàn. Phải kiểm **request thật qua CDN/gateway**, bao gồm cache hit, proxy stripping, normalization, auth và invalidation.

## 12. Response ETag phải theo representation, không theo “v2 toàn API”

Một ETag là validator cho **selected representation** của tài nguyên, theo HTTP semantics. Nếu v1/v2 trả hai JSON khác nhau, không nên dùng một strong ETag chung một cách không hợp lệ cho cả hai selected representations.

Ví dụ:

```http
GET /v1/certificates/cert_8245 HTTP/1.1
```

```http
HTTP/1.1 200 OK
ETag: "cert_8245-v1-repr-7"
Content-Type: application/json

{"certificateId":"cert_8245","issued":true}
```

và:

```http
GET /v2/certificates/cert_8245 HTTP/1.1
```

```http
HTTP/1.1 200 OK
ETag: "cert_8245-v2-repr-7"
Content-Type: application/json

{"id":"cert_8245","status":"ISSUED","issuedAt":"2026-11-27T08:00:00Z"}
```

**Ví dụ ETag minh họa, không có chuẩn bắt tên ETag phải chứa v1/v2.** Điều quan trọng là validator được sinh và so sánh đúng cho representation và điều kiện HTTP.

### 12.1. If-Match không chọn API v1/v2

Client gửi `If-Match: "cert_8245-v2-repr-7"` để yêu cầu cập nhật có điều kiện, không phải để nói “cho tôi contract v2”. Nếu request dùng URL v1 mà ETag từ v2, server phải xử lý precondition theo representation/resource semantics đúng contract, không suy ra version selector từ ETag.

### 12.2. Schema migration không nhất thiết tăng resource state version

Chuyển serialization từ v1 sang v2 mà underlying certificate không đổi là **thay đổi representation/API contract**, không nhất thiết một ghi nghiệp vụ mới. Ngược lại, cập nhật `status` của certificate là thay đổi resource state dù API vẫn v1.

## 13. Gateway routing và adapter: tránh nhân bản nghiệp vụ

Một kiến trúc hỗ trợ hai hợp đồng:

```mermaid
flowchart LR
    C1[Client v1] --> G[API Gateway / Version Router]
    C2[Client v2] --> G
    G --> A1[Contract Adapter v1]
    G --> A2[Contract Adapter v2]
    A1 --> S[Shared Business Service]
    A2 --> S
    S --> DB[(Authoritative Data)]
    S --> EVT[Events / Outbox]
```

**Contract adapter** chịu trách nhiệm:
- Parse và validate request theo version;
- Chuyển dữ liệu về model nghiệp vụ được kiểm soát;
- Map response/errors/status theo contract;
- Bảo toàn authorization, idempotency và concurrency;
- Không để v1/v2 có hai nghiệp vụ khác nhau ngoài những khác biệt đã công bố.

### 13.1. URL routing

Gateway có thể route dựa trên `/v1/*` hoặc `/v2/*` tương đối đơn giản. Nhưng phải kiểm route matching chặt, tránh `/v10` khớp nhầm `/v1` do dùng prefix không đúng ranh giới.

### 13.2. Header routing

Gateway cần:
- Đọc đúng custom header;
- Áp cùng grammar/normalization với backend;
- Không mất header khi chuyển tới service;
- Định nghĩa duplicate/không có/unsupported;
- Có logging version đã **resolved**, không chỉ giá trị raw không tin cậy.

### 13.3. Media type routing

Gateway có thể route theo `Accept`, nhưng parser phải hiểu media type, parameters, q-values và wildcard; nếu response version phụ thuộc request body, routing còn phải xét `Content-Type`.

Không dùng kiểm tra chuỗi thô:

```ts
// KHÔNG dùng làm logic chọn phiên bản production.
if (acceptHeader.includes("v2")) {
  return useV2();
}
```

Một token trong parameter không liên quan hoặc một media range có quality=0 có thể khiến logic substring chọn sai.

### 13.4. Không để version bypass kiểm soát bảo mật

Một số lỗi nguy hiểm:
- Gateway áp rate limit chỉ cho `/v2/*`, v1 bị bỏ quên.
- Router v1/v2 dùng parser khác khiến một header được hiểu khác.
- v1 có endpoint xuất dữ liệu nhưng không kiểm tenant theo chính sách mới.
- v2 kiểm scope mạnh hơn, nhưng v1 vẫn có đường tắt thực hiện cùng thao tác.
- Một phiên bản cũ lộ field mới thêm do adapter serialize toàn bộ model nội bộ.

**Mọi version đang được phục vụ phải đáp ứng chuẩn bảo mật tối thiểu hiện hành**, ngay cả khi schema đã cũ.

## 14. Logging, metrics và khả năng hỗ trợ consumer

Nếu chọn version trong URL, metric theo path thường dễ đọc; nếu dùng header/media type, cần **chuẩn hóa version sau negotiation** để đo.

Một log kiểm toán kỹ thuật có thể chứa:

```json
{
  "timestamp": "2026-11-27T08:30:00Z",
  "requestId": "req_8245",
  "routeTemplate": "GET /certificates/{id}",
  "selectedApiVersion": "2",
  "versionSelectionMethod": "MEDIA_TYPE",
  "responseStatus": 200,
  "clientClass": "mobile",
  "result": "SUCCESS"
}
```

Không dùng `certificateId`, access token, raw JSON chứa PII hoặc header nhạy cảm làm metric label. Với log, chỉ lưu dữ liệu được phép và có retention phù hợp.

### 14.1. Những điều cần quan sát khi nâng version

- RPS theo version và client class;
- Tỷ lệ lỗi parse/validation của từng version;
- Tỷ lệ `406`, `415` hoặc `400 UNSUPPORTED_VERSION`;
- Tỷ lệ SDK/client còn gọi version cũ;
- p95/p99 latency, goodput và cost theo version;
- Số request dùng implicit default so với explicit version;
- Tỷ lệ cache hit/miss theo variant;
- Số lượng client đã thử/vượt qua compatibility tests.

### 14.2. Số request v1 bằng 0 chưa chắc không còn consumer

Có thể có:
- Batch job chỉ chạy mỗi cuối tháng;
- Offline client chưa kết nối lại;
- Hệ thống backup/DR chưa được kích hoạt;
- SDK đã cài nhưng chỉ dùng vào dịp hiếm;
- Đối tác từng tích hợp nhưng đang tạm ngừng.

Quyết định sunset cần kết hợp telemetry **qua chu kỳ nghiệp vụ đủ dài**, thông tin chủ sở hữu tích hợp, kế hoạch thông báo và ngoại lệ đã phê duyệt.

## 15. SDK, tài liệu API và trải nghiệm của người tích hợp

### 15.1. URL version: SDK dùng base URL

```ts
// Minh họa client application config.
const apiV2Base = "https://api.example.test/v2";

async function getCertificate(id: string, token: string) {
  const response = await fetch(
    apiV2Base + "/certificates/" + encodeURIComponent(id),
    { headers: { Authorization: "Bearer " + token } }
  );
  if (!response.ok) throw new Error("API_REQUEST_FAILED");
  return response.json();
}
```

Ưu điểm: version rõ và dễ copy URL. Đánh đổi: SDK phải tạo đúng link/Location/pagination URL, xử lý thay base URL khi migration.

### 15.2. Header version: SDK dùng interceptor

```ts
const apiBase = "https://api.example.test";

async function getCertificateWithHeader(id: string, token: string) {
  const response = await fetch(
    apiBase + "/certificates/" + encodeURIComponent(id),
    {
      headers: {
        Authorization: "Bearer " + token,
        "Api-Version": "2",
        Accept: "application/json"
      }
    }
  );
  if (!response.ok) throw new Error("API_REQUEST_FAILED");
  return response.json();
}
```

Ưu điểm: cấu hình tập trung. Đánh đổi: nếu một request bỏ qua interceptor, client có thể nhận default version khác. SDK nên có integration tests cho mọi call, bao gồm error paths và file downloads.

### 15.3. Media type: SDK cần gửi Accept rõ ràng

```ts
async function getCertificateWithMediaType(id: string, token: string) {
  const response = await fetch(
    apiBase + "/certificates/" + encodeURIComponent(id),
    {
      headers: {
        Authorization: "Bearer " + token,
        Accept: "application/vnd.learning.certificate.v2+json"
      }
    }
  );
  if (!response.ok) throw new Error("API_REQUEST_FAILED");
  return response.json();
}
```

Ưu điểm: đúng hướng negotiation của response. Đánh đổi: tooling phải xử lý media type của từng resource và `Content-Type` của request khi gửi body. Đừng đặt một Accept v2 của certificate cho mọi endpoint nếu API định nghĩa các media type riêng biệt cho order, export hoặc operation status.

## 16. OpenAPI mô tả ba chiến lược thế nào?

OpenAPI mô tả contract nhưng **không tự bảo đảm compatibility** hoặc routing. Mỗi chiến lược có kiểu biểu diễn phù hợp.

### 16.1. Version trong URL: hai path rõ ràng

```yaml
openapi: 3.1.0
info:
  title: Certificate API
  version: 2.0.0
paths:
  /v1/certificates/{certificateId}:
    get:
      summary: Lấy chứng chỉ theo contract v1
      parameters:
        - name: certificateId
          in: path
          required: true
          schema:
            type: string
      responses:
        "200":
          description: Representation v1
          content:
            application/json:
              schema:
                type: object
                required: [certificateId, issued]
                properties:
                  certificateId:
                    type: string
                  issued:
                    type: boolean
  /v2/certificates/{certificateId}:
    get:
      summary: Lấy chứng chỉ theo contract v2
      parameters:
        - name: certificateId
          in: path
          required: true
          schema:
            type: string
      responses:
        "200":
          description: Representation v2
          content:
            application/json:
              schema:
                type: object
                required: [id, status]
                properties:
                  id:
                    type: string
                  status:
                    type: string
                    enum: [DRAFT, ISSUED, REVOKED]
                  issuedAt:
                    type: [string, "null"]
                    format: date-time
```

Ví dụ rút gọn: chưa mô tả 401/403/404, security scheme hoặc toàn bộ constraints. `info.version: 2.0.0` là **version tài liệu OpenAPI**, không tự chọn path v2 hoặc tự động hóa cách router hoạt động. Một tài liệu có thể chứa v1/v2 hoặc mỗi version có OpenAPI riêng.

### 16.2. Header version: parameter và schema thay đổi theo selector

```yaml
openapi: 3.1.0
info:
  title: Certificate API - Header Version
  version: 1.0.0
paths:
  /certificates/{certificateId}:
    get:
      summary: Lấy chứng chỉ theo header version
      parameters:
        - name: certificateId
          in: path
          required: true
          schema:
            type: string
        - name: Api-Version
          in: header
          required: true
          schema:
            type: string
            enum: ["1", "2"]
          description: Chọn API contract version.
      responses:
        "200":
          description: Representation tương ứng Api-Version
          headers:
            Vary:
              schema:
                type: string
              description: Phải bao gồm Api-Version khi response phụ thuộc header.
          content:
            application/json:
              schema:
                oneOf:
                  - $ref: "#/components/schemas/CertificateV1"
                  - $ref: "#/components/schemas/CertificateV2"
components:
  schemas:
    CertificateV1:
      type: object
      required: [certificateId, issued]
      properties:
        certificateId: {type: string}
        issued: {type: boolean}
    CertificateV2:
      type: object
      required: [id, status]
      properties:
        id: {type: string}
        status: {type: string}
```

**Giới hạn:** `oneOf` mô tả hai shape hợp lệ nhưng **không tự ràng buộc** chúng với giá trị `Api-Version` ở mức biểu diễn đầy đủ của công cụ. Có thể cần tài liệu theo từng version, vendor extension hoặc SDK generator hỗ trợ mapping cụ thể. Không giả định codegen tự chọn đúng response model chỉ từ header enum.

### 16.3. Media type: response content theo từng representation

```yaml
openapi: 3.1.0
info:
  title: Certificate API - Media Type
  version: 1.0.0
paths:
  /certificates/{certificateId}:
    get:
      summary: Trả representation được chọn bằng Accept
      parameters:
        - name: certificateId
          in: path
          required: true
          schema:
            type: string
      responses:
        "200":
          description: Chọn representation qua Accept
          content:
            application/vnd.learning.certificate.v1+json:
              schema:
                $ref: "#/components/schemas/CertificateV1"
            application/vnd.learning.certificate.v2+json:
              schema:
                $ref: "#/components/schemas/CertificateV2"
        "406":
          description: Không có representation phù hợp
components:
  schemas:
    CertificateV1:
      type: object
      required: [certificateId, issued]
      properties:
        certificateId: {type: string}
        issued: {type: boolean}
    CertificateV2:
      type: object
      required: [id, status]
      properties:
        id: {type: string}
        status: {type: string}
```

Trong OpenAPI, thường mô tả `Accept` qua các **response media types**, không tạo một header parameter tên `Accept` rồi kỳ vọng tooling dùng như selector: OpenAPI có quy tắc đặc biệt đối với một số HTTP standard headers như Accept/Content-Type trong parameter definitions.

## 17. Thay đổi thế nào là breaking change?

Không phải chỉ đổi tên field mới breaking. Hãy nhìn từ góc độ **consumer đang hoạt động**.

| Thay đổi | Khả năng tương thích | Điểm cần kiểm |
| --- | --- | --- |
| Thêm field **response tùy chọn** | Thường an toàn với client bỏ qua unknown fields. | Client parse/schema strict, ký payload. |
| Thêm **giá trị enum response** | Có thể breaking nếu client xử lý enum exhaustive. | Có nhánh unknown/fallback không? |
| Đổi tên/xóa field response bắt buộc | Thường breaking. | Generated SDK và mapping UI. |
| Đổi kiểu từ number sang string | Thường breaking. | Parser/validation/currency/precision. |
| Đổi đơn vị đo hoặc timezone | **Có thể breaking nặng dù JSON shape giống.** | Ngữ nghĩa và dữ liệu hiện có. |
| Làm field request từng tùy chọn thành bắt buộc | Breaking. | Existing requests sẽ bị từ chối. |
| Tăng độ chặt validation | Có thể breaking. | Payload cũ hợp lệ có bị loại? |
| Thay default pagination/sort/filter | Có thể breaking. | Consumer dựa vào kết quả mặc định. |
| Đổi 201 thành 202 cho cùng lệnh | Thường breaking. | Consumer có biết polling không? |
| Đổi status code/error shape | Có thể breaking. | Retry logic, SDK, support. |
| Siết quyền/thu hồi khả năng không an toàn | Có thể làm client cũ lỗi nhưng cần thiết cho bảo mật. | Chính sách security/migration. |
| Thêm endpoint mới | Thường không breaking. | Không ảnh hưởng route cũ. |
| Giảm rate limit/page size tối đa | Có thể breaking về vận hành. | SDK pagination, quota, retry. |
| Bỏ version cũ | Breaking đối với client còn dùng. | Migration telemetry và sunset. |

### 17.1. Compatibility phụ thuộc cả điều provider nhận và điều client đọc

- **Request-side compatibility:** request mà client cũ từng gửi vẫn được server chấp nhận với ý nghĩa cũ?
- **Response-side compatibility:** client cũ vẫn hiểu được response được trả về?
- **Behavioral compatibility:** status, side effects, pagination, timeout, retry và consistency có tiếp tục đúng kỳ vọng?
- **Security compatibility:** có duy trì hoặc nâng mức bảo vệ cần thiết mà không tạo lỗ hổng vì adapter cũ?

Chỉ so hai JSON Schema bằng công cụ diff là chưa đủ. Một API có thể giữ shape nhưng đổi “thành công” thành “đã xếp hàng” và gây lỗi nghiệp vụ.

## 18. Major/minor version: quy ước hữu ích nhưng không thần kỳ

Các nhóm thường dùng `v1`, `v2` cho **major contract**, giữ thay đổi tương thích trong cùng major version. Một số API dùng ngày như `2026-11-27`, một số dùng semantic version string.

Điểm cần quyết định:
- Version được đặt cho **toàn API, nhóm resource, một operation hay một media type**?
- Tăng version khi thay đổi nào?
- Thời hạn hỗ trợ version cũ?
- Client có quyền ghim version chính xác hay chỉ major?
- Version có được suy từ app registration/SDK?
- Version mới có hỗ trợ dữ liệu cũ hoặc operation ID cũ không?

**Không có tiêu chuẩn HTTP bắt buộc mọi API dùng SemVer.** Con số `/v2` thường là quy ước provider, không bảo đảm chính sách SemVer tuyệt đối. Đừng hứa “mọi thay đổi trong v1 luôn không phá” nếu chưa có compatibility policy và kiểm thử.

### 18.1. Schema version không phải feature flag

Một feature flag có thể bật tùy tenant/user trong cùng version. Nếu nó thay đổi shape/ngữ nghĩa mà không thể dự đoán, consumer có thể bị phá dù version không đổi. Cần công bố capability/feature negotiation hoặc phiên bản hóa khi thay đổi là breaking, không để feature flags trở thành một hệ version ngầm vô hạn.

### 18.2. Resource version và API version độc lập khi rollback

Rollback code v2 về một deploy trước đó **không nên làm mất dữ liệu nghiệp vụ mới** hoặc khiến v1 xử lý không được tài nguyên đã tạo. Storage/data migration phải có kế hoạch forward/backward compatibility riêng.

## 19. Chọn nơi đặt version theo ngữ cảnh thật

Thay vì tranh luận phong cách, hãy chấm theo yêu cầu:

| Điều kiện của hệ thống | URL thường có lợi | Header thường có lợi | Media type thường có lợi |
| --- | --- | --- | --- |
| Public API phục vụ nhiều SDK/đối tác | Có | Có khi SDK hỗ trợ | Có nếu đối tác quen negotiation |
| URL được copy/share và test thủ công nhiều | **Rất rõ** | Dễ thiếu selector | Dễ thiếu Accept |
| Gateway định tuyến theo path là chính | **Đơn giản** | Cần config thêm | Cần parser negotiation |
| CDN và shared cache dùng HTTP URL key | **Đơn giản hơn** | Cần `Vary`/custom key | Cần `Vary: Accept` |
| Muốn cùng URI có nhiều dạng representation | Không phải ưu tiên | Có thể | **Hợp mô hình** |
| Client hoàn toàn do một nhóm quản lý | Có thể | Có thể đơn giản | Có thể nếu tooling phù hợp |
| Có nhiều input/output media types khác nhau | Có nhưng thêm layer | Có nhưng thêm layer | **Rõ ràng về representation** |
| Đang dùng path version rộng rãi | **Giữ nhất quán thường tốt hơn** | Migration selector tốn công | Migration selector tốn công |

### 19.1. Một quyết định có cơ sở

Với một public API giáo dục có nhiều consumer bên ngoài, SDK nhiều ngôn ngữ, gateway/CDN thông thường và tài liệu OpenAPI cần dễ sử dụng, **URL versioning ở cấp major** thường là lựa chọn dễ vận hành.

Với một hệ thống nội bộ đã có HTTP client wrapper và yêu cầu URI ổn định, **header versioning** có thể hợp lý, miễn proxy/cache/telemetry xử lý đúng.

Với API phục vụ các representation khác nhau qua content negotiation có chủ đích và đội tích hợp đã quen Accept/Content-Type, **media type versioning** có thể nhất quán hơn.

Đây là **khuynh hướng chọn lựa**, không phải chuẩn bắt buộc; quyết định phải gắn với yêu cầu cụ thể.

## 20. Có thể kết hợp các cơ chế không?

Có, nhưng nên tránh tạo **nhiều selector cạnh tranh**.

Ví dụ có thể dùng:
- URL cho **major API contract**: `/v2/certificates/{id}`;
- `Accept: application/pdf` hoặc `application/json` để chọn **format representation**;
- `If-Match`/ETag cho **concurrency**;
- `Idempotency-Key` cho **retry safety**.

Đây là kết hợp rõ ràng vì mỗi thành phần có **một trách nhiệm riêng**.

Ngược lại, nếu API cho phép đồng thời:
- `/v1/` trong URL;
- `Api-Version: 2`;
- `Accept: ...v3+json`;

mà không định nghĩa precedence, cùng request có ba cách hiểu. **Tốt hơn là chọn một nguồn sự thật cho contract version**, hoặc từ chối request mâu thuẫn bằng lỗi rõ ràng.

### 20.1. Format không đồng nghĩa API major

`GET /v2/certificates/{id}` có thể trả JSON metadata hoặc PDF khi các endpoint/headers được thiết kế phù hợp. `application/pdf` là content format, không tự có nghĩa “API v3”.

### 20.2. Bounded context có thể có version độc lập

Một platform lớn có API chứng chỉ, thanh toán và khóa học. Không nhất thiết mọi nhóm phải tăng version cùng lúc nếu contract governance cho phép version theo service/domain. Nhưng cần giúp SDK hiểu ma trận endpoint/version để tránh các tích hợp chéo khó dự đoán.

## 21. Backward compatibility khi hai version chạy trên cùng dữ liệu

Giả sử v1 và v2 biểu diễn certificate khác nhau:

**V1**

```json
{
  "certificateId": "cert_8245",
  "issued": true,
  "issuedTime": "27/11/2026 15:00"
}
```

**V2**

```json
{
  "id": "cert_8245",
  "status": "ISSUED",
  "issuedAt": "2026-11-27T08:00:00Z"
}
```

V2 dùng timestamp có offset/UTC rõ hơn, còn v1 giữ định dạng cũ theo hợp đồng. Dịch vụ nghiệp vụ nên có model có thẩm quyền, rồi **adapter xuất đúng representation** cho từng version.

### 21.1. Không ném dữ liệu vào adapter bằng cách đoán

Nếu v1 `issued: false` không phân biệt `DRAFT` và `REVOKED`, việc map từ v2 sang v1 có thể **mất thông tin**. Cần quyết định v1 sẽ:
- Trả cùng semantics đã công bố (false cho mọi trạng thái chưa được cấp/hết hiệu lực) nếu đúng với nghiệp vụ;
- Bổ sung extension tương thích nếu được chứng minh;
- Hoặc khi có trạng thái không biểu diễn được, dùng lỗi/ràng buộc riêng và migration plan.

Không thay ngầm ngữ nghĩa của v1 để “ép” mọi trạng thái mới vào boolean.

### 21.2. Thay đổi input còn khó hơn output

Nếu v1 POST nhận `learnerId` và v2 nhận `completionAttemptId`, adapter cần phân biệt validation và authorization, không chỉ rename một field. Chuyển đổi có thể cần lookup giữa learner và attempt; nếu không tồn tại quan hệ một-một, không thể map an toàn. Khi đó cần thiết kế migration hoặc giữ hai workflow tương thích.

### 21.3. Idempotency xuyên version

Nếu cùng một **ý định tạo chứng chỉ** được gọi qua v1 và v2, hệ thống cần quyết định phạm vi dedup:
- Có cùng idempotency namespace giữa versions hay không?
- Có chuẩn hóa business intent để so sánh?
- Khi cùng key nhưng payload theo version khác nhau, điều gì là tương đương?
- Operation/resource ID đã tạo có dùng xuyên version không?

Không để hai URL khác nhau mặc định tạo **hai tác dụng phụ** cho cùng ý định vì thiếu quy tắc dedup/đối soát.

## 22. Plan migration v1 → v2 nên có những giai đoạn nào?

Một chu kỳ nâng contract điển hình:

```mermaid
flowchart LR
    D[Thiết kế v2 + compatibility analysis] --> T[Thử nghiệm consumer/SDK]
    T --> L[Ra mắt v2 song song]
    L --> M[Đo sử dụng và lỗi theo version]
    M --> N[Thông báo deprecation v1]
    N --> R[Hỗ trợ migration + hạn chót]
    R --> S[Sunset v1 có kiểm soát]
    S --> V[Xác minh client và dữ liệu]
```

### 22.1. Giai đoạn 1 — Xác định lý do phải có v2

Tạo **change inventory**:
- Các endpoint/field/status/error/validation thay đổi;
- Ràng buộc bảo mật mới;
- Client cụ thể bị ảnh hưởng;
- Có thể làm tương thích trong v1 không;
- Hợp đồng v1 cần giữ trong bao lâu.

Không tạo v2 chỉ vì refactor code hoặc chuyển database nếu public contract không đổi.

### 22.2. Giai đoạn 2 — Chuẩn bị v2 và tài liệu

- OpenAPI/SDK examples cho cả hai;
- Compatibility tests trên responses cũ;
- Mapping v1↔business model↔v2;
- Error taxonomy/migration guide;
- Test gateway/cache/content negotiation;
- Kiểm timeout/retry/idempotency và quyền.

### 22.3. Giai đoạn 3 — Hỗ trợ song song

Triển khai v2 mà không cắt v1 ngay; đánh dấu client/version trong metrics. Có thể rollout cho test clients trước, theo dõi p95/p99, lỗi parse, rate limits và data correctness.

### 22.4. Giai đoạn 4 — Thông báo và hỗ trợ client

Cung cấp:
- Thay đổi cụ thể theo endpoint;
- Hướng dẫn nâng SDK, Accept/header/path;
- Cách chuyển dữ liệu và đối soát;
- Thời hạn hỗ trợ;
- Kênh hỗ trợ khi client không thể chuyển;
- Chứng cứ/tiêu chí công bố deprecated và sunset.

### 22.5. Giai đoạn 5 — Chấm dứt hỗ trợ

Không mặc định ngắt v1 chỉ vì không thấy request trong vài ngày. Xác minh vòng đời client, batch định kỳ, offline clients và sự phụ thuộc pháp lý/nghiệp vụ. Khi sunset:
- Đảm bảo tài liệu/SDK không còn quảng bá v1 như hợp đồng được hỗ trợ;
- Giữ thông báo và status code theo deprecation policy;
- Giám sát lỗi sau cutover;
- Có rollback/contingency nếu đủ điều kiện.

## 23. Deprecation và Sunset: thông báo là một phần của hợp đồng

Provider có thể công bố tài liệu/changelog và sử dụng các cơ chế HTTP phù hợp để báo vòng đời phiên bản.

Ví dụ minh họa một response từ v1 đang được duy trì trong giai đoạn thông báo:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Deprecation: @1780000000
Sunset: Sun, 31 Dec 2028 23:59:59 GMT
Link: <https://docs.example.test/api/version-migration>; rel="deprecation"

{"certificateId":"cert_8245","issued":true}
```

Các giá trị thời gian và URI **chỉ minh họa**. `Deprecation` và `Sunset` có ngữ nghĩa/định dạng riêng; cần theo chuẩn hiện hành và quy tắc phục vụ của API, không chỉ thêm header với giá trị tùy ý. `Deprecation` không đồng nghĩa API đã ngừng hoạt động ngay; `Sunset` thể hiện thời điểm dự kiến không còn sẵn có theo chính sách được công bố.

### 23.1. Version cũ cần bảo trì bảo mật

Không nên giữ v1 mãi trong tình trạng có lỗi nghiêm trọng vì “đối tác chưa kịp migrate”. Có thể cần sửa lỗ hổng, giới hạn quyền hoặc buộc chuyển nhanh trong trường hợp khẩn cấp, kèm truyền thông và phương án xử lý rủi ro. **Backward compatibility không có nghĩa duy trì hành vi không an toàn.**

### 23.2. Cần ràng buộc sunset với khả năng hỗ trợ thật

Nếu đưa deadline nhưng hệ thống không biết còn client nào, quá trình sunset có thể gây gián đoạn lớn. Tạo ownership registry, kiểm các khách hàng tích hợp quan trọng và chu kỳ batch hiếm khi chạy. Không dùng “RPS v1 hôm nay bằng 0” làm chứng cứ duy nhất.

## 24. Canary rollout và contract testing xuyên phiên bản

Một rollout an toàn có thể:
1. Chạy provider contract tests cho v1 và v2.
2. Chạy consumer-driven tests với những consumer quan trọng nếu có thể.
3. Canary một phần traffic **v2** theo nhóm client đã opt-in.
4. So response/error/latency, field semantics, quyền và idempotency.
5. Mở dần traffic v2, giữ v1 trong thời hạn công bố.
6. Theo dõi lỗi theo selected version, không chỉ theo code deploy.

### 24.1. Không “shadow” thao tác ghi có side effect

Có thể shadow/mirror một số GET vào v2 để so response mà không trả cho client, **nếu** không có side effect và dữ liệu được bảo vệ. **Không phát lại POST thanh toán/cấp chứng chỉ sang v2 chỉ để so kết quả**: có thể tạo giao dịch trùng.

Nếu cần so behavior ghi, dùng môi trường/dữ liệu test hoặc mô hình dry-run có ràng buộc nghiệp vụ chính thức.

### 24.2. Phân biệt provider tests và consumer tests

- **Provider contract tests**: endpoint v1/v2, status, schema, security, routing, Vary/cache.
- **Consumer tests**: SDK parse/serialize đúng theo selector và fallback behavior; xử lý lỗi mới, unknown enum.
- **End-to-end**: gateway/CDN thực, tenant, token, idempotency, read-after-write.
- **Operational tests**: số liệu version, deprecation headers, sunset policy, rollback.

Một OpenAPI schema pass **không tự xác minh** migration end-to-end.

## 25. Case study: API cấp chứng chỉ nâng v1 sang v2

**Bối cảnh:** Hệ thống đào tạo dùng API chứng chỉ của một platform. V1 trả `issued: boolean` và thời gian dạng địa phương. V2 cần `status` ba trạng thái, timestamp ISO 8601 với timezone và một luồng cấp chứng chỉ bất đồng bộ.

### 25.1. Lựa chọn version trong URL

```text
GET  /v1/certificates/{id}
GET  /v2/certificates/{id}

POST /v1/certificates
POST /v2/certificate-requests
GET  /v2/certificate-requests/{operationId}
```

Ở v1, giả sử `POST /v1/certificates` trả `201` sau khi cấp xong. Ở v2, `POST /v2/certificate-requests` trả `202` sau khi **tiếp nhận bền vững** và cấp thực tế diễn ra sau.

**Đây là breaking behavioral change**: client v1 không thể tự dùng `202` như `201`. Tách URI/action và công bố operation resource giúp nhìn rõ.

### 25.2. V1 response

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "certificateId": "cert_8245",
  "issued": true,
  "issuedTime": "27/11/2026 15:00"
}
```

### 25.3. V2 response

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "cert_8245",
  "status": "ISSUED",
  "issuedAt": "2026-11-27T08:00:00Z",
  "links": {
    "self": "/v2/certificates/cert_8245"
  }
}
```

Nếu v1 định nghĩa thời gian theo múi giờ Asia/Ho_Chi_Minh, v2 có thể chuyển đúng cùng thời điểm thành UTC với hậu tố Z. Nhưng **không tự phỏng đoán múi giờ v1**: phải dựa trên contract v1, và xử lý các timestamp lịch sử không có offset bằng chính sách di trú rõ.

### 25.4. Vì sao có thể vẫn dùng chung database?

Cùng certificate ID/canonical business resource, nhưng hai adapter trình bày khác nhau. Nếu v1 không biểu diễn được REVOKED, phải có quyết định nghiệp vụ về behavior v1 khi đối tượng bị thu hồi, không chỉ serialize `issued: false` bất kể ý nghĩa.

### 25.5. Thay URL bằng header hoặc media type thì sao?

Với header version, có thể dùng `GET /certificates/{id}` kèm `Api-Version: 1` hoặc `2`. Với media type, dùng `Accept: application/vnd.learning.certificate.v1+json` hoặc `...v2+json`. Nhưng luồng **POST đồng bộ sang POST async** vẫn cần thiết kế input/output và trạng thái hợp đồng riêng, không thể giải quyết chỉ bằng đổi selector.

## 26. Tình huống thực tế: các selector mâu thuẫn nhau

Giả sử gateway nhận:

```http
POST /v1/certificates HTTP/1.1
Host: api.example.test
Api-Version: 2
Content-Type: application/vnd.learning.certificate-create.v2+json
Accept: application/vnd.learning.certificate.v1+json

{"completionAttemptId":"cmp_8245"}
```

Nếu system cho phép cả ba cơ chế như **version selector**, request này không có nghĩa duy nhất.

Một policy nên chọn:
- **Cách A:** URL path là selector contract duy nhất; các header version ngoài phạm vi bị từ chối hoặc dùng chỉ cho format nếu được công bố.
- **Cách B:** API không đưa version vào URL; header selector duy nhất; Accept chỉ định format tương thích với selected contract.
- **Cách C:** Media type định nghĩa representation, URI không mang version contract; input/output media type phải qua ma trận hỗ trợ.
- **Không nên:** ưu tiên ngẫu nhiên “URL nếu có, header nếu không, Accept cuối cùng” mà client không biết.

**Quan trọng:** kiểm version/representation và kiểm quyền phải dùng **cùng kết quả lựa chọn** ở gateway, middleware và business service; không để policy enforcement hiểu v1 còn handler chạy v2.

## 27. Xây một decision record trước khi chọn chiến lược

Một bản quyết định ngắn có thể dùng bảng:

| Câu hỏi | Ví dụ trả lời của Certificate API |
| --- | --- |
| Consumer gồm những ai? | Mobile, web, đối tác backend; nhiều ngôn ngữ. |
| Nhu cầu copy URL/curl? | Cao, nhiều đội hỗ trợ tích hợp thủ công. |
| Gateway/CDN mạnh ở đâu? | Route/path-based, cache key dễ kiểm bằng URI. |
| Cần nhiều response format cùng resource? | JSON metadata, PDF download riêng. |
| Header được forward nhất quán? | Một số proxy đối tác chưa kiểm thử. |
| Công cụ OpenAPI/codegen? | Dùng SDK phổ thông, cần dễ khai báo v1/v2. |
| Ràng buộc bảo mật? | Nhiều tenant, object-level auth và dữ liệu riêng tư. |
| Số version cần song song? | v1 và v2 trong giai đoạn migration. |
| Kết quả sơ bộ | URL major version có vẻ dễ vận hành hơn. |
| Ngoại lệ | Media type vẫn dùng để chọn PDF/JSON, không phải major version. |

Không phải vì “URL là tốt nhất toàn cầu” mà do **yêu cầu cụ thể** dẫn đến kết luận đó. Nếu môi trường khác, quyết định có thể khác.

### 27.1. Trọng số các yếu tố

Nếu chọn một phương pháp scoring, đừng cho “trông đẹp trong URL” trọng số cao hơn an toàn, tương thích và khả năng vận hành thật. Có thể đánh giá:
- Consumer usability;
- Backward compatibility;
- CDN/gateway support;
- SDK/OpenAPI tooling;
- Observability;
- Security isolation;
- Migration/retirement cost;
- Testing complexity;
- Cache correctness.

Với mỗi tiêu chí, ghi **bằng chứng** hoặc **giả định cần xác minh**.

## 28. Ma trận kiểm thử versioning

| Trường hợp | Kết quả mong muốn |
| --- | --- |
| URL v1 nhận request hợp lệ | Response v1 đúng schema/semantics. |
| URL v2 nhận request hợp lệ | Response v2 đúng schema/semantics. |
| Header `Api-Version: 1` và `2` | Đúng representation, đúng `Vary` nếu cacheable. |
| Accept v1 và v2 | Đúng `Content-Type` và body theo negotiation. |
| Không gửi version | Default hoặc lỗi theo policy, không thay đổi âm thầm. |
| Version không hỗ trợ | Lỗi 4xx đúng loại, không fallback tùy ý. |
| Accept chỉ yêu cầu media type không có | `406` khi server không sẵn lòng trả format khác. |
| Content-Type request không hỗ trợ | `415` theo HTTP. |
| URL/header/media type xung đột | Từ chối hoặc chọn đúng theo policy công bố; không chọn ngẫu nhiên. |
| Header bị strip ở gateway | Không âm thầm xử lý sai version. |
| Cache trả v1 rồi request v2 cùng URI | Không trả nhầm body v1 cho v2. |
| Đổi quyền giữa lúc cache còn sống | Không leak dữ liệu user/tenant. |
| V1/V2 cùng business ID | Không tự tạo duplicate resource. |
| Retry POST qua migration | Idempotency/đối soát theo ý định đúng. |
| ETag v1/v2 | Conditional request đúng selected representation. |
| V2 xuất hiện trạng thái enum mới | SDK v2 xử lý theo contract; v1 không sai ngữ nghĩa. |
| Link/Location/pagination | URI/trình tự chọn version nhất quán. |
| Deprecation/sunset | Chỉ phát khi policy áp; thời hạn/cú pháp đúng. |
| Client offline/batch cuối tháng | Được nhận diện trước khi dừng v1. |
| Canary v2 | Không làm thay đổi hành vi client đang ở v1. |

## 29. Tiêu chí chấp nhận Given–When–Then

### AC-01 — URL v1/v2 giữ contract riêng

```gherkin
Given provider hỗ trợ URL /v1/certificates/{id} và /v2/certificates/{id}
When client GET cùng certificate ID qua mỗi URL
Then mỗi response tuân thủ đúng schema và ngữ nghĩa version tương ứng
And hai URL không tự tạo hai certificate nghiệp vụ
```

### AC-02 — Header chọn đúng version

```gherkin
Given API sử dụng header Api-Version làm contract selector
When client gửi Api-Version: 2 hợp lệ
Then server trả representation v2 theo hợp đồng
And proxy không bỏ hoặc sửa selector trên đường đi
```

### AC-03 — Thiếu header không tự nâng default

```gherkin
Given một API đã công bố default version cho request không có header
When provider triển khai thêm v2
Then request không có selector vẫn nhận đúng default theo policy hiện hành
And không âm thầm thay response shape khiến client cũ bị phá
```

### AC-04 — Header trùng hoặc sai bị xử lý nhất quán

```gherkin
Given chỉ chấp nhận một Api-Version value trong một request
When client gửi nhiều version mâu thuẫn hoặc giá trị sai định dạng
Then gateway và service không chọn version khác nhau
And API trả lỗi contract phù hợp
```

### AC-05 — Accept v2 trả đúng media type

```gherkin
Given API hỗ trợ media type v2 cho certificate
When client GET với Accept application/vnd.learning.certificate.v2+json
Then response thành công có Content-Type của representation v2
And body phù hợp schema/semantics v2
```

### AC-06 — Không hỗ trợ Accept trả 406 theo policy

```gherkin
Given server không hỗ trợ representation v9 và không cho fallback khác
When client gửi Accept chỉ chứa media type v9
Then API từ chối bằng 406 Not Acceptable
And không trả 200 với JSON v1 bị gắn nhầm contract
```

### AC-07 — Content-Type input sai trả 415

```gherkin
Given POST yêu cầu media type input nằm trong tập hỗ trợ
When client gửi Content-Type application/vnd.learning.certificate-create.v9+json
Then server không parse body thành một request version khác
And trả 415 Unsupported Media Type theo hợp đồng
```

### AC-08 — CORS và version header qua browser

```gherkin
Given browser frontend cần gửi custom Api-Version cross-origin
And API cho phép frontend theo CORS allowlist
When browser thực hiện preflight và actual request hợp lệ
Then Access-Control-Allow-Headers và route policy hỗ trợ selector như công bố
And authentication/authorization vẫn được kiểm cho actual request
```

### AC-09 — Cache không trả nhầm response giữa header versions

```gherkin
Given GET cùng URI có response v1 và v2 theo Api-Version
And endpoint được phép cache theo hợp đồng
When client v1 rồi client v2 cùng GET resource
Then cache phân biệt representation theo selected version
And không trả v1 body cho request đã chọn v2
```

### AC-10 — Cache không trả nhầm media type

```gherkin
Given GET cùng URI hỗ trợ Accept v1 và Accept v2
And shared cache được cấu hình cho endpoint public
When request v2 theo sau request v1
Then cache tuân thủ Vary Accept hoặc variant key tương đương
And response Content-Type/body khớp Accept được chọn
```

### AC-11 — Thông tin riêng tư không cache public

```gherkin
Given GET certificate trả dữ liệu của user/tenant
When một response cacheable được cân nhắc
Then chính sách không cho shared cache rò dữ liệu giữa các identity
And v1/v2 đều thực thi authorization hiện hành
```

### AC-12 — ETag không được dùng như API selector

```gherkin
Given API v2 trả ETag của certificate representation
When client gửi If-Match cho PATCH có điều kiện
Then server đánh giá precondition theo HTTP/representation semantics
And không suy API major version từ giá trị ETag
```

### AC-13 — OpenAPI nêu rõ lựa chọn version

```gherkin
Given Certificate API hỗ trợ v1 và v2
When developer đọc tài liệu hợp đồng
Then tài liệu mô tả path/header/media type đã chọn và response schemas
And có ví dụ HTTP đủ để client dùng đúng selector
```

### AC-14 — Version selector không bỏ qua quyền

```gherkin
Given user chỉ được đọc certificate trong tenant A
When user thử gọi v1, v2 hoặc media type khác với certificate tenant B
Then mọi version từ chối hoặc ẩn resource theo authorization policy
And không có adapter cũ nào cho phép bypass
```

### AC-15 — V2 có business state mới mà v1 không hiểu

```gherkin
Given certificate ở trạng thái REVOKED trong business model
And v1 chỉ có issued boolean
When client cũ GET certificate qua v1
Then provider áp mapping đã công bố không đánh tráo ngữ nghĩa
And nếu không thể biểu diễn an toàn thì xử lý theo chính sách lỗi/migration
```

### AC-16 — Thay đổi 201 sang 202 là breaking

```gherkin
Given v1 POST cấp chứng chỉ trả 201 khi đã cấp xong
And v2 nhận yêu cầu rồi xử lý bất đồng bộ
When client v2 POST certificate request
Then response 202 nêu operationId và trạng thái PENDING
And consumer không được coi 202 là đã cấp chứng chỉ
```

### AC-17 — Idempotency xuyên migration

```gherkin
Given cùng một business intent có thể được gửi qua adapter v1 và v2
When client retry trong cửa sổ idempotency được hỗ trợ
Then provider tuân thủ scope và quy tắc so khớp ý định đã công bố
And không tạo tác dụng phụ trùng chỉ vì API path/version khác nhau
```

### AC-18 — Link và pagination giữ selector

```gherkin
Given client đang dùng contract v2
When API trả Location, self link hoặc next-page link
Then các liên kết và hướng dẫn request tiếp theo giữ contract version đúng
And client không bị chuyển ngầm về v1
```

### AC-19 — Deprecation không cắt ngay version cũ

```gherkin
Given v1 đã được thông báo deprecated nhưng chưa đến sunset
When client còn được hỗ trợ gọi v1 hợp lệ
Then provider vẫn trả kết quả theo v1 contract
And tài liệu/hệ thống thông báo migration có thông tin cần thiết
```

### AC-20 — Không sunset khi chưa kiểm client hiếm dùng

```gherkin
Given provider dự định ngừng v1
And có đối tác batch chỉ gọi vào cuối tháng
When đánh giá mức sử dụng và kế hoạch sunset
Then nhóm kiểm lịch gọi hiếm, client ownership và chu kỳ dữ liệu
And không dựa duy nhất vào lưu lượng v1 bằng 0 trong một ngày
```

### AC-21 — Canary v2 không ảnh hưởng v1

```gherkin
Given v2 đang rollout cho một nhóm client đã chọn
When provider deploy adapter hoặc gateway rule v2 mới
Then request v1 tiếp tục được xử lý theo contract v1
And version resolution được ghi vào telemetry phục vụ điều tra
```

### AC-22 — Media type parsing không dùng chuỗi thô

```gherkin
Given Accept có nhiều media ranges và quality values
When API chọn representation
Then sử dụng parser/negotiation policy đúng với media type grammar
And không chọn v2 chỉ vì chuỗi header có substring v2 ở vị trí bất kỳ
```

### AC-23 — Version không hỗ trợ có lỗi ổn định

```gherkin
Given một client chọn version không tồn tại bằng cơ chế được hỗ trợ
When request tới gateway và application
Then API trả status/errorCode đúng taxonomy đã công bố
And không fallback im lặng sang version khác
And lỗi có requestId nhưng không lộ secret
```

### AC-24 — Hiệu năng version mới được đo riêng

```gherkin
Given provider chạy song song v1 và v2
When thu thập telemetry performance
Then p95/p99, error rate, goodput và cache hit được tách theo selected version
And không dùng một aggregate thiếu version để kết luận v2 đạt mục tiêu
```

## 30. Bài thực hành: chọn cơ chế versioning cho Certificate API

**Bối cảnh:** Nền tảng học tập có ba loại consumer:
- Ứng dụng mobile đã phát hành, người dùng có thể không nâng ngay;
- Portal web do tổ chức trực tiếp quản lý;
- Đối tác backend dùng SDK hoặc gọi HTTP bằng nhiều ngôn ngữ.

API hiện tại:
- `GET /certificates/{id}` trả `certificateId`, `issued` và timestamp địa phương.
- `POST /certificates` xử lý cấp chứng chỉ đồng bộ.
- `GET /certificates` hỗ trợ filter/pagination.
- Gateway có route-based controls; CDN phục vụ tài nguyên công khai.
- Mỗi certificate có tenant/owner, dữ liệu cá nhân không được cache công khai.

Nhu cầu v2:
- Chuyển `issued` sang `status` có `DRAFT/ISSUED/REVOKED`;
- Thay timestamp thành ISO 8601 có offset;
- Cấp chứng chỉ qua operation bất đồng bộ;
- Giữ v1 để client cũ migrate;
- Có metrics để xác định thời điểm có thể sunset v1.

### 30.1. Nhiệm vụ thiết kế

1. Lập decision record cho **URL path**, **Api-Version header**, **media type** dựa trên consumer/tooling/gateway/cache/observability.
2. Chọn **một selector chính** cho API major version và giải thích vì sao.
3. Viết ba request `GET certificate` tương ứng ba chiến lược để đối chiếu.
4. Nếu chọn media type, chỉ rõ request `Accept`, response `Content-Type`, lỗi `406` và `Vary`.
5. Nếu chọn header, định nghĩa format, default, duplicate header, lỗi unsupported và gateway forwarding.
6. Nếu chọn URL, định nghĩa base paths, link/Location/next cursor, version routing và rollback.
7. Định nghĩa các thay đổi trong schema v1→v2 và chỉ ra phần nào **breaking**.
8. Chọn ngữ nghĩa `POST`: đồng bộ 201 hay async 202, và cách consumer theo dõi operation.
9. Thiết kế adapter mapping v1/v2 với cùng canonical certificate ID, tránh tạo dữ liệu trùng.
10. Mô tả `ETag` và `If-Match` độc lập với version selector.
11. Đề xuất `Cache-Control` cho dữ liệu cá nhân; nếu có public-course endpoint, đưa `Vary` theo selector đúng.
12. Lập migration plan, thời hạn, owner của consumer, telemetry và deprecation messaging.
13. Nêu cách phát hiện client còn dùng v1 hiếm khi chạy.
14. Viết test cho unknown version, conflicting selectors, unknown enum và tenant isolation.
15. Đề xuất điều kiện canary/rollback v2 dựa trên error rate, p95/p99, contract tests và bảo mật.

### 30.2. Đáp án định hướng

Với nhiều consumer bên ngoài và gateway mạnh về path, **URL major version** có thể giảm rủi ro tích hợp:
- `/v1/certificates/{id}` tiếp tục giữ representation cũ trong giai đoạn hỗ trợ.
- `/v2/certificates/{id}` trả status enum/timestamp rõ timezone.
- `POST /v2/certificate-requests` nhận operation bền vững, trả 202 và status URL.
- `Accept`/`Content-Type` có thể tiếp tục chọn JSON/PDF hoặc content format, **không dùng làm major selector thứ hai**.
- Shared cache chỉ dùng khi policy quyền và freshness cho phép; data cá nhân dùng chính sách hạn chế.
- V1/V2 cùng source of truth và kiểm permission/tenant không đổi.

Nếu chọn header/media type, phương án vẫn có thể đúng nhưng phải **chứng minh** cache-key, gateway routing, SDK interoperability và hành vi khi selector thiếu.

### 30.3. Một ví dụ phản hồi v2

```http
GET /v2/certificates/cert_8245 HTTP/1.1
Host: api.example.test
Authorization: Bearer ACCESS_TOKEN_REDACTED
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "cert_8245-v2-repr-7"
Cache-Control: private, no-store

{
  "id": "cert_8245",
  "status": "ISSUED",
  "issuedAt": "2026-11-27T08:00:00Z",
  "links": {
    "self": "/v2/certificates/cert_8245"
  }
}
```

Trong ví dụ, v2 vẫn phải kiểm quyền đọc certificate và version của representation. Đừng coi biết `cert_8245` hoặc dùng URL v2 là đã được phép xem dữ liệu.

## 31. Những hiểu lầm thường gặp

| Hiểu lầm | Hậu quả | Cách hiểu đúng |
| --- | --- | --- |
| “Luôn dùng /v1 là tốt nhất.” | Bỏ qua yêu cầu negotiation/URI ổn định. | Chọn theo consumer/hạ tầng/độ phức tạp. |
| “Media type versioning luôn RESTful hơn.” | Tooling và cache rối không cần thiết. | Là một chiến lược hợp lệ, không bắt buộc. |
| “Header version là chuẩn HTTP tự động hiểu.” | Proxy/cache bỏ qua selector. | Custom header cần policy, forwarding và Vary. |
| “URL version và ETag version là một.” | Nhầm schema với concurrency. | API contract khác resource/representation validator. |
| “SDK version 4 phải gọi API v4.” | Ghép sai vòng đời release. | SDK và API version độc lập. |
| “/v2 là một database mới.” | Nhân bản dữ liệu, tác dụng phụ. | Có thể là hai adapter cho cùng canonical resource. |
| “Thêm field response luôn an toàn.” | Strict parser/client cũ hỏng. | Kiểm consumer tolerance và schema. |
| “Giữ JSON shape là tương thích.” | Đổi ngữ nghĩa đơn vị/timezone gây lỗi. | Compatibility bao gồm semantics/behavior. |
| “Thay 201 bằng 202 không phá client.” | Client coi accepted như completed. | Là thay đổi contract cần migration. |
| “Api-Version thiếu thì cứ trả bản mới nhất.” | Client cũ bị breaking ngầm. | Default cố định hoặc yêu cầu explicit. |
| “Không cần Vary vì chỉ thay header.” | Cache phục vụ nhầm version. | Vary/cache key theo selector khi cacheable. |
| “Accept là Content-Type.” | Parse sai input hoặc output. | Accept chọn response; Content-Type mô tả body. |
| “Mọi lỗi version đều là 406.” | HTTP semantics sai. | 406 cho response negotiation, 415 cho request media type. |
| “Cứ tìm substring v2 trong Accept.” | Q-values/wildcards bị hiểu sai. | Dùng media type parser đúng. |
| “Có nhiều selector thì server tự đoán.” | Gateway/backend chọn lệch, rủi ro bảo mật. | Một nguồn sự thật hoặc policy conflict rõ. |
| “V1 cũ có thể bỏ kiểm quyền mới.” | Lộ dữ liệu qua adapter cũ. | Bảo vệ thống nhất mọi version đang hỗ trợ. |
| “Tách path là xong cache.” | Shared/private cache vẫn có vấn đề. | Kiểm tenant/auth/freshness và header variants. |
| “Canary POST bằng cách mirror sang v2.” | Giao dịch trùng hoặc side effects. | Chỉ shadow safe read, dùng test/dry-run cho writes. |
| “V1 không có RPS hôm nay thì sunset được.” | Batch cuối tháng/offline client bị phá. | Kiểm vòng đời consumer và chu kỳ hiếm. |
| “OpenAPI tự đảm bảo không breaking.” | Runtime semantics và consumer khác spec. | Contract tests + telemetry + migration plan. |
| “Deprecation nghĩa tắt ngay.” | Cắt client đột ngột. | Phân biệt deprecated và sunset. |
| “Version nhiều hơn luôn an toàn hơn.” | Chi phí vận hành, surface area và security debt tăng. | Chỉ tạo version mới khi có lý do contract thực sự. |

## 32. Checklist trước khi công bố một chiến lược versioning

- [ ] Đã nêu **lý do cần version mới**, không chỉ vì thay đổi code nội bộ.
- [ ] Đã xác định scope version: toàn API, domain, operation hay media type.
- [ ] Đã phân biệt API contract version, resource/ETag, SDK release và database schema.
- [ ] Đã kiểm cả request-side, response-side, behavioral và security compatibility.
- [ ] Có danh sách breaking changes về field, type, enum, validation, default, status/error, auth và pagination.
- [ ] Nếu chọn URL, URI, gateway route, Location, self link, cursor và documentation nhất quán.
- [ ] Nếu chọn header, đã định nghĩa grammar, duplicate, thiếu selector, default, unsupported và forwarding.
- [ ] Nếu chọn media type, đã định nghĩa `Accept`, `Content-Type`, input/output mapping, q-values, wildcards và lỗi negotiation.
- [ ] Không dùng nhiều selector major version cạnh tranh mà không có conflict policy.
- [ ] `406` dùng phù hợp cho response negotiation không đáp ứng.
- [ ] `415` dùng phù hợp cho request body media type không hỗ trợ.
- [ ] Unknown/unsupported version không fallback im lặng.
- [ ] Response được phép cache có `Vary`/cache key phân biệt đúng version/Accept.
- [ ] CDN/gateway cache behavior đã kiểm end-to-end, không chỉ bằng unit test.
- [ ] Dữ liệu riêng tư có auth-aware cache policy, không leak giữa tenant/client.
- [ ] ETag/If-Match/conditional requests đúng theo selected representation và concurrency contract.
- [ ] API adapter v1/v2 chia sẻ source of truth và không tạo duplicate business entity.
- [ ] Idempotency key/business intent được xem xét khi retry qua các version.
- [ ] Mọi version đang phục vụ giữ authentication, authorization, input validation và rate limits phù hợp.
- [ ] OpenAPI/SDK examples rõ selector và schema, không chỉ một tài liệu ambiguous.
- [ ] Có consumer contract tests cho cả v1/v2, kể cả status/error semantics.
- [ ] Có migration guide cụ thể theo từng endpoint.
- [ ] Có kế hoạch triển khai v2 song song và rollout/canary có giám sát.
- [ ] Có metrics version resolution, error rate, p95/p99, goodput và usage theo client class.
- [ ] Có danh sách owner/đối tác cùng chu kỳ batch hiếm khi chạy trước sunset.
- [ ] Deprecation/Sunset thông báo đúng cú pháp/chính sách và đủ thời gian.
- [ ] Có runbook và rollback/contingency khi migration gây lỗi.
- [ ] Không shadow các thao tác ghi có side effects sang version mới khi chưa an toàn.
- [ ] Các thay đổi feature flag, default version hoặc media type đều được kiểm compatibility.
- [ ] Đã xem xét chi phí bảo trì, bảo mật và loại bỏ version cũ.
- [ ] Có Given–When–Then kiểm URI, selector, Vary, errors, quyền, idempotency, canary và sunset.

**Ghi nhớ:** **URL path**, **request header** và **media type** đều có thể dùng để lựa chọn phiên bản hợp đồng API, nhưng tạo ra những đánh đổi khác nhau về **dễ dùng, cache, gateway, tài liệu, SDK và khả năng vận hành**. URL dễ thấy và thuận tiện cho nhiều public API; header giữ URI ổn định nhưng cần forwarding/cache policy; media type tận dụng content negotiation nhưng yêu cầu xử lý `Accept` và `Content-Type` chính xác. Điều quan trọng hơn hình thức là một **contract version có nghĩa duy nhất**, giữ tương thích trong phạm vi cam kết, không đánh đổi bảo mật, và có lộ trình migration/deprecation/sunset minh bạch cho consumer.
