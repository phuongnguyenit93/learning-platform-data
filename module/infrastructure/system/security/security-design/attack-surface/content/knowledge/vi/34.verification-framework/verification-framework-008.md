# Request và response mapping

Trong module **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE**, bài học này thuộc chương **Verification framework**. Bài học hướng dẫn cách lập bản đồ request và response của API hoặc giao diện dịch vụ để xác định dữ liệu đi vào, dữ liệu được xử lý, thông tin được trả ra và các kiểm soát bảo mật cần xác minh. Mapping rõ ràng giúp tìm trường đầu vào không được kiểm tra, quyền bị suy diễn từ dữ liệu client, thông tin nhạy cảm bị trả thừa và sai lệch giữa hợp đồng API với hành vi thực tế.

## 1. Request và response mapping là gì?

**Request mapping** mô tả cách một yêu cầu đi từ client qua các lớp trung gian đến service xử lý: endpoint, method, path parameter, query, header, cookie, body, danh tính, quyền và dữ liệu được chuyển đổi ở từng bước.

**Response mapping** mô tả dữ liệu và trạng thái mà hệ thống trả về: HTTP status, header, body, trường dữ liệu, thông tin lỗi, cache behavior và cách kết quả được chuyển qua gateway hoặc client.

Mapping có thể áp dụng cho REST, GraphQL, gRPC, WebSocket, webhook và message-based API. Với luồng bất đồng bộ, request có thể tạo message hoặc job, còn response là trạng thái nhận việc, callback hoặc event hoàn tất.

Mục tiêu bảo mật của mapping là trả lời:

- Ai có thể gửi request và danh tính được xác minh ở đâu?
- Trường nào do client kiểm soát, trường nào được lấy từ nguồn tin cậy?
- Dữ liệu đi qua những trust boundary và service nào?
- Quyền được kiểm tra trên tài nguyên và hành động nào?
- Response chứa dữ liệu gì, dành cho principal nào và có thể bị cache ở đâu?
- Lỗi hoặc trạng thái bất thường có làm lộ thông tin nội bộ không?
- Có bằng chứng nào chứng minh request và response thực tế tuân theo hợp đồng đã duyệt?

## 2. Vì sao cần mapping đầy đủ?

Một endpoint có thể được bảo vệ ở lớp gateway nhưng vẫn có lỗi trong service hoặc response serializer. Nếu chỉ kiểm tra URL và method, reviewer có thể bỏ sót trường ẩn trong body, header được tin cậy, dữ liệu do downstream service trả về hoặc thông tin nhạy cảm bị đưa vào log.

| Thiếu sót trong mapping | Rủi ro có thể phát sinh |
|---|---|
| Không phân loại nguồn của từng field | Client có thể sửa `userId`, `tenantId`, `role` hoặc trạng thái nghiệp vụ |
| Không mô tả authorization | Truy cập trái phép đối tượng hoặc chức năng của người khác |
| Không theo dõi field qua service trung gian | Dữ liệu bị biến đổi, mất kiểm tra hoặc truyền sang sai tenant |
| Không kiểm kê response field | Lộ dữ liệu cá nhân, token, nội bộ hoặc thuộc tính không cần thiết |
| Không ghi rõ lỗi và status code | Lộ stack trace, tên bảng, thông tin triển khai hoặc trạng thái tài khoản |
| Không xem cache và header | Response riêng tư có thể bị lưu hoặc chia sẻ ngoài dự kiến |
| Không đối chiếu contract với runtime | Schema thực tế khác tài liệu, tạo đường xử lý không được kiểm thử |

Mapping cũng giúp xác định phạm vi kiểm thử. Mỗi field, trạng thái và đường biến đổi có thể được liên kết với yêu cầu bảo mật, test case và bằng chứng xác minh.

## 3. Xác định phạm vi API và nguồn bằng chứng

Trước khi lập mapping, xác định service, phiên bản API, môi trường, owner và loại client. Thu thập các nguồn phù hợp:

- OpenAPI/Swagger, GraphQL schema, Protocol Buffers hoặc API contract.
- Route và cấu hình của API gateway, reverse proxy, ingress và WAF.
- DTO, request validator, controller, middleware, serializer và handler.
- Authorization policy, role/scope, tenant mapping và service identity.
- Log, trace, telemetry và mẫu request/response đã loại bỏ dữ liệu nhạy cảm.
- Hợp đồng với đối tác, webhook specification và message schema.
- Kiểm thử integration, contract test, security test và kết quả runtime.

Không coi tài liệu API là bằng chứng duy nhất về hành vi thực tế. Cần đối chiếu contract với code và quan sát runtime. Nếu contract và runtime khác nhau, ghi nhận sai lệch và xác định phiên bản, consumer cùng tác động trước khi sửa.

## 4. Mô hình hóa đường đi của request và response

Request thường đi qua nhiều lớp trước khi đến dữ liệu; response đi ngược lại và có thể được biến đổi ở từng lớp. Sơ đồ sau minh họa một API tạo đơn hàng:

```mermaid
flowchart LR
    C[Browser / Mobile client]
    G[API gateway / WAF]
    A[Order API]
    Z[Authentication and authorization]
    B[Business service]
    D[(Order database)]
    C -->|HTTP request| G --> A --> Z --> B --> D
    D --> B -->|Domain result| A -->|Response mapping| G --> C
```

Với mỗi crossing, ghi lại dữ liệu được nhận, danh tính được truyền, policy được áp dụng và dữ liệu được trả về. Gateway có thể xác thực token hoặc giới hạn tốc độ, nhưng service vẫn phải kiểm tra quyền trên tài nguyên và tính hợp lệ nghiệp vụ. Response cần được lọc ở lớp sở hữu dữ liệu hoặc serializer phù hợp; không nên dựa vào client để ẩn trường nhạy cảm.

Một mapping nên mô tả ít nhất bốn lớp:

1. **External contract:** request/response mà client hoặc đối tác nhìn thấy.
2. **Edge mapping:** header, path, route, authentication, rate limit và transformation tại gateway.
3. **Service mapping:** DTO, validation, principal, authorization, domain operation và response serializer.
4. **Downstream mapping:** truy vấn, message, service call, dữ liệu lưu trữ và event phát ra.

## 5. Lập request mapping

### Thông tin endpoint và giao thức

Ghi endpoint, method, version, content type, authentication scheme, audience, timeout, giới hạn kích thước và các header liên quan. Xác định route công khai hay nội bộ, nguồn gọi được phép và các phiên bản còn hoạt động.

### Path, query, header và cookie

Mỗi tham số cần có kiểu, miền giá trị, tính bắt buộc, nguồn dữ liệu và cách sử dụng. Đặc biệt kiểm tra các giá trị có thể ảnh hưởng đến quyền hoặc định tuyến:

- `userId`, `accountId`, `tenantId`, `ownerId` và resource identifier.
- `role`, `scope`, `isAdmin`, `approved` hoặc các claim do client gửi.
- Header như `X-Forwarded-For`, `X-Forwarded-Host`, `Host`, `Origin` và correlation ID.
- Cookie phiên, CSRF token và token ủy quyền.
- URL, callback target hoặc tên host được dùng cho outbound request.

Chỉ tin header do proxy tin cậy tạo và đã được cấu hình xóa hoặc ghi đè giá trị do client tự gửi. Không dùng một header tùy ý làm bằng chứng danh tính hoặc quyền.

### Request body

Với từng field, ghi kiểu, độ dài, format, miền giá trị, quy tắc validation, độ nhạy cảm và liệu client có quyền gửi field đó hay không. Phân biệt:

- **Client-controlled:** dữ liệu do client gửi và phải được coi là không đáng tin cậy.
- **Server-derived:** dữ liệu server lấy từ principal, database hoặc cấu hình có thẩm quyền.
- **Server-generated:** ID, timestamp, trạng thái hoặc giá trị do server tạo.
- **Trusted integration data:** dữ liệu từ đối tác hoặc service khác nhưng vẫn cần xác minh nguồn, schema và quyền.

Không nhận các field đặc quyền như `role`, `ownerId`, `tenantId`, `price` hoặc `status` từ client nếu nghiệp vụ yêu cầu server tự xác định. Dùng DTO/allowlist để chỉ cho phép field cần thiết; tránh mass assignment từ object request vào entity.

## 6. Lập response mapping

Response mapping cần ghi rõ status code, content type, header, body schema và điều kiện trả về. Với mỗi field, xác định nguồn, mức nhạy cảm, principal được phép xem và lý do cần trả.

Kiểm tra các nhóm dữ liệu:

- ID công khai, ID nội bộ, tenant ID và liên kết đến tài nguyên.
- Thông tin cá nhân, liên hệ, tài chính, hồ sơ hoặc dữ liệu nghiệp vụ.
- Quyền, vai trò, trạng thái xác minh và thông tin bảo mật.
- Token, session identifier, secret, API key và dữ liệu xác thực.
- Stack trace, SQL error, file path, hostname nội bộ, version và debug metadata.
- Thông tin của tenant khác, đối tượng khác hoặc trường chỉ dành cho quản trị.

Response chỉ nên chứa dữ liệu cần cho mục đích của request. Ẩn trường ở giao diện không bảo vệ dữ liệu nếu API vẫn trả trường đó cho client. Dùng response DTO riêng theo loại principal hoặc chức năng, tránh serialize toàn bộ database entity.

### Status code và error mapping

Xác định rõ status code cho từng điều kiện: thành công, request không hợp lệ, chưa xác thực, không đủ quyền, không tìm thấy, xung đột trạng thái, giới hạn tốc độ và lỗi server. Nội dung lỗi cần đủ để client xử lý nhưng không tiết lộ chi tiết nội bộ.

Không dùng thông báo phân biệt quá chi tiết để tiết lộ tài khoản có tồn tại, trạng thái xác minh hoặc dữ liệu của đối tượng khác nếu điều đó tạo rủi ro. Log nội bộ có thể lưu chi tiết hơn nhưng phải giới hạn quyền truy cập và loại bỏ secret.

### Header và cache behavior

Rà soát `Cache-Control`, `Vary`, `ETag`, `Location`, `Set-Cookie`, CORS và security headers. Response chứa dữ liệu cá nhân hoặc theo tài khoản thường cần policy cache phù hợp, ví dụ `private` hoặc `no-store` theo yêu cầu. Kiểm tra CDN, reverse proxy và browser cache để tránh response của người dùng này được phục vụ cho người dùng khác.

## 7. Bảng mapping request/response

Ví dụ mapping rút gọn cho endpoint xem hồ sơ:

| Thành phần | Request mapping | Kiểm soát cần xác minh | Response mapping |
|---|---|---|---|
| Endpoint | `GET /v1/profile/{profileId}` | Route đúng version và không có route cũ bỏ kiểm soát | `200` khi được phép |
| Credential | `Authorization: Bearer ...` | Chữ ký, issuer, audience, expiry và scope | Không trả lại access token |
| `profileId` | Path parameter do client cung cấp | Kiểm tra quyền trên đúng profile | Có thể trả ID công khai cần thiết |
| `tenantId` | Không nhận từ query/body nếu server đã xác định từ principal | Ràng buộc profile với tenant của principal | Không lộ tenant nội bộ nếu không cần |
| `includePrivate` | Query flag nếu chức năng cho phép | Chỉ role có quyền mới được yêu cầu trường riêng tư | Response DTO thay đổi theo quyền |
| Error | Request lỗi hoặc thiếu quyền | Không bỏ qua authorization khi trả lỗi | Schema lỗi ổn định, không có stack trace |
| Cache | Request có thể đi qua CDN/proxy | Không cache chéo người dùng | Header cache phù hợp với dữ liệu riêng tư |

Một bảng mapping chi tiết nên có thêm field ID, data type, required/optional, source of truth, transformation, validation rule, authorization rule, data classification, downstream destination và test reference.

## 8. Theo dõi field qua các lớp chuyển đổi

Một field có thể đổi tên hoặc ý nghĩa khi đi qua gateway, service, database và response serializer. Cần lập lineage để biết field nào được giữ, tính lại, loại bỏ hoặc suy ra.

Ví dụ `profileId` từ URL được dùng để tìm bản ghi. Server lấy `tenantId` từ principal, sau đó truy vấn theo cả hai điều kiện. Không được dùng `tenantId` do client gửi để thay thế tenant trong principal. Khi tạo response, serializer chọn một tập field được phép và loại bỏ trường nội bộ.

Mapping có thể ghi như sau:

| Field | Nguồn | Biến đổi / xử lý | Đích hoặc output | Ràng buộc |
|---|---|---|---|---|
| `profileId` | Path parameter | Parse và kiểm tra format | Query profile | Authorization trên object |
| `principalId` | Verified token/session | Resolve principal | Policy và audit | Không lấy từ body |
| `tenantId` | Server-side identity context | Resolve tenant membership | Query scope | Không tin tenant do client khai báo |
| `displayName` | Request body | Normalize và validate | Profile record | Độ dài và ký tự hợp lệ |
| `accountStatus` | Database/domain state | Server-controlled transition | Response DTO | Client không được tự cập nhật |
| `internalNotes` | Database | Không đưa vào public DTO | Không xuất ra client | Chỉ role nội bộ được phép truy cập qua API riêng |

Với dữ liệu được chuyển qua queue hoặc event, ghi cả schema version, producer identity, consumer và cách kiểm tra message. Một message nội bộ vẫn có thể cũ, trùng hoặc bị gửi bởi producer có quyền quá rộng.

## 9. Các điểm yếu cần tìm khi review mapping

### Broken object/function authorization

Thay ID trong path hoặc body có thể cho phép truy cập đối tượng của người khác. Gọi trực tiếp route quản trị có thể bỏ qua nút giao diện bị ẩn. Kiểm tra authorization ở server theo principal, resource, tenant và action.

### Mass assignment và trust confusion

Request body có thể chứa field không được tài liệu công bố như `isAdmin`, `ownerId` hoặc `verified`. Nếu service bind trực tiếp body vào entity, client có thể sửa trạng thái hoặc quyền. Dùng schema allowlist và mapping tường minh.

### Injection và parser ambiguity

Dữ liệu path, query, header và body có thể đi vào SQL, template, shell, parser hoặc URL fetcher. Validation phải theo ngữ cảnh; truy vấn tham số hóa và encoding đầu ra vẫn cần thiết. Nếu proxy và backend diễn giải request khác nhau, kiểm tra chuẩn hóa path, content length, transfer encoding và giới hạn parser.

### SSRF và outbound mapping

Nếu request có URL hoặc hostname khiến server tạo outbound request, ghi rõ cách xác thực scheme, host, DNS result, redirect, port và địa chỉ IP. Chặn truy cập mạng nội bộ và metadata endpoint theo policy; không tin URL chỉ vì field có format hợp lệ.

### Sensitive data exposure

Response có thể trả thừa email, số điện thoại, token, nội bộ ID hoặc trường quản trị. Kiểm tra serializer, error path, export, pagination và response của các role khác nhau.

### Cache, CORS và session

Kiểm tra response riêng tư không bị cache công khai, CORS chỉ cho origin cần thiết, cookie có thuộc tính phù hợp và thao tác dựa trên cookie có biện pháp chống CSRF khi cần.

## 10. Ví dụ: mapping endpoint tạo đơn hàng

Client gửi yêu cầu tạo đơn hàng với mã sản phẩm, số lượng và địa chỉ giao hàng. Server phải xác minh principal, quyền đặt hàng, sản phẩm còn bán, tồn kho, giá và chính sách khuyến mãi. Client không quyết định tổng tiền hoặc trạng thái thanh toán.

Request minh họa:

```http
POST /v1/orders
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: 7c9f...e21a

{
  "items": [
    {"productId": "prd-104", "quantity": 2}
  ],
  "shippingAddressId": "addr-28"
}
```

Server-side mapping:

1. Xác minh token và lấy `principalId`, `tenantId` từ identity context.
2. Kiểm tra quyền tạo đơn và quyền sử dụng địa chỉ giao hàng.
3. Validate `productId`, `quantity` và giới hạn số item.
4. Lấy giá, thuế, khuyến mãi và tồn kho từ nguồn dữ liệu có thẩm quyền.
5. Tính tổng tiền ở server, tạo đơn trong transaction và áp dụng idempotency.
6. Trả response DTO chỉ gồm các trường cần thiết.

Response minh họa:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Cache-Control: no-store
Location: /v1/orders/ord-572

{
  "orderId": "ord-572",
  "status": "PENDING_PAYMENT",
  "currency": "VND",
  "totalAmount": 450000,
  "createdAt": "2026-11-28T14:00:00Z"
}
```

Response không trả database key, payment secret, internal risk score hoặc thông tin của tenant khác. Giá trị tổng tiền được server tính và cần đối chiếu với bản ghi order. `201 Created` chỉ xác nhận đơn đã được tạo; không có nghĩa thanh toán đã hoàn tất.

## 11. Xây dựng test case từ mapping

Mỗi dòng mapping nên dẫn đến một hoặc nhiều test case. Kiểm thử cả dữ liệu hợp lệ, dữ liệu sai, principal khác nhau và response theo quyền.

Các tình huống cơ bản:

1. Thiếu credential, token hết hạn, sai audience hoặc scope; endpoint phải từ chối theo contract.
2. Thay `profileId`, `orderId` hoặc `tenantId`; không được truy cập dữ liệu ngoài phạm vi principal.
3. Thêm field đặc quyền như `role`, `ownerId`, `price` hoặc `status`; server phải bỏ qua hoặc từ chối theo schema.
4. Gửi kiểu dữ liệu sai, chuỗi quá dài, số âm, field trùng hoặc content type không được hỗ trợ.
5. Kiểm tra các status code và error body; không có stack trace, SQL detail, secret hoặc account enumeration ngoài chính sách.
6. So sánh response của user, tenant và admin; chỉ trường được phép mới xuất hiện.
7. Gửi request đồng thời hoặc retry với idempotency key; không tạo side effect trùng.
8. Kiểm tra pagination, filter, sort và export để tránh lộ bản ghi ngoài phạm vi.
9. Kiểm tra cache, CORS, cookie, redirect và security headers trên cả response thành công lẫn lỗi.
10. Kiểm tra mapping qua gateway và downstream service để phát hiện field bị đổi nghĩa hoặc bỏ qua kiểm soát.

Khi kiểm thử, dùng dữ liệu thử được phép, ghi correlation ID và tránh lưu token hoặc dữ liệu cá nhân thật vào bằng chứng. Kết quả phải được đối chiếu với response thực tế và trạng thái dữ liệu ở nguồn có thẩm quyền.

## 12. Bằng chứng và duy trì mapping

Mapping cần được quản lý cùng vòng đời API. Mỗi phiên bản nên có owner, ngày review, contract version, test reference và trạng thái triển khai. Khi thêm field, đổi method, thay authentication, thêm downstream call hoặc thay response schema, cần review tác động bảo mật.

Bằng chứng có thể gồm:

- API contract đã duyệt và phiên bản schema.
- Bảng request/response mapping có nguồn và phân loại dữ liệu.
- Authorization policy và kết quả kiểm thử object/function/tenant.
- Mẫu request/response đã loại bỏ dữ liệu nhạy cảm.
- Trace hoặc log có correlation ID và thời điểm.
- Test report, finding, remediation và retest evidence.
- Change record khi contract hoặc route thay đổi.

Không đưa secret, bearer token, session cookie hoặc dữ liệu cá nhân không cần thiết vào mapping. Dùng giá trị giả lập hoặc đã che để chia sẻ tài liệu. Giới hạn quyền đọc mapping vì sơ đồ endpoint, header và downstream service có thể tiết lộ cấu trúc nội bộ.

## 13. Checklist request và response mapping

- [ ] Endpoint, method, version, content type và authentication scheme đã được ghi nhận.
- [ ] Path, query, header, cookie và body field có nguồn dữ liệu rõ ràng.
- [ ] Client-controlled, server-derived và server-generated field được phân biệt.
- [ ] Authentication và authorization được xác minh tại đúng service và tài nguyên.
- [ ] Field đặc quyền không được bind trực tiếp từ client.
- [ ] Request mapping theo dõi biến đổi qua gateway, service và downstream.
- [ ] Response field có nguồn, phân loại dữ liệu và principal được phép xem.
- [ ] Status code, error schema, header và cache behavior được mô tả.
- [ ] Không trả secret, token, stack trace hoặc dữ liệu vượt mục đích.
- [ ] Pagination, filter, export, webhook và async flow được xem xét.
- [ ] Test case bao phủ input validation, authorization, response minimization và replay.
- [ ] Contract, runtime, evidence và owner được đồng bộ khi API thay đổi.

## Kết luận

Request và response mapping làm rõ dữ liệu, danh tính, quyền và trạng thái đi qua từng lớp của API. Bằng cách ghi nguồn của mỗi field, theo dõi biến đổi qua trust boundary, xác minh authorization tại nơi sử dụng tài nguyên và giới hạn response theo mục đích, nhóm phát triển có thể phát hiện sớm lỗi kiểm soát truy cập và lộ dữ liệu. Mapping được duy trì cùng contract và test evidence giúp việc xác minh bảo mật có thể lặp lại khi API thay đổi.
