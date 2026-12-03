# Backward compatibility và security

## 1. Mục tiêu bài học và bối cảnh

**Backward compatibility** (tương thích ngược) là khả năng phiên bản mới tiếp tục phục vụ những client, dữ liệu, tích hợp hoặc thành phần cũ trong phạm vi hợp đồng tương thích đã công bố. Trong thực tế, nâng cấp phần mềm thường diễn ra không đồng thời: web app, mobile app, microservice, message consumer, đối tác và database có thể chạy nhiều phiên bản trong một thời gian.

Đối với module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`, thiết kế phải bảo đảm đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi theo hướng bảo vệ hệ thống, xác định ranh giới tin cậy và giảm bề mặt tấn công. Chương **Secure evolvability** nghiên cứu cách hệ thống có thể thay đổi mà vẫn giữ các bảo đảm đó.

Sau bài học, người học có thể:

- Phân biệt **tương thích cú pháp/giao thức, schema, hành vi và ngữ nghĩa bảo mật**.
- Nhận diện những thay đổi “không phá API” nhưng âm thầm phá chính sách xác thực, phân quyền, mã hóa hoặc cô lập tenant.
- Xác định **security invariants** (bất biến bảo mật) phải được giữ trong quá trình nâng cấp.
- Thiết kế lộ trình tương thích ngược có giới hạn, chống downgrade, rollout an toàn, giám sát và kế hoạch ngừng hỗ trợ.
- Viết negative tests chứng minh phiên bản cũ không thể sử dụng đường tương thích để vượt quyền.

**Tình huống mở đầu:** API `GET /api/v1/reports/{id}` từng trả báo cáo cho người có vai trò `analyst`. Phiên bản mới bổ sung kiểm tra người dùng thuộc **đúng tổ chức sở hữu báo cáo**. Đội phát triển lo client cũ sẽ lỗi nên giữ một nhánh: “Nếu request là API v1 thì chỉ kiểm tra role như trước”. API cũ vẫn chạy, nhưng một analyst có thể đọc báo cáo của tổ chức khác. Đây là **tương thích ngược làm mất bất biến bảo mật**.

Điểm mấu chốt: **tương thích ngược không có nghĩa duy trì mọi hành vi cũ**. Hệ thống có thể giữ nguyên hình thức request/response, đồng thời buộc cả phiên bản cũ và mới tuân thủ chính sách bảo mật hiện hành.

## 2. Tương thích loại nào, ở ranh giới nào?

Các bên thường gọi chung “không breaking change”, trong khi đang nói đến các hợp đồng khác nhau.

| Loại tương thích | Câu hỏi | Ví dụ | Rủi ro bảo mật |
| --- | --- | --- | --- |
| Wire/protocol | Client cũ còn gửi và nhận được message không? | HTTP path, TLS, gRPC frame, header | Cho phép giao thức hoặc cipher lỗi thời, downgrade negotiation |
| Schema/data | Payload cũ còn parse được không? | JSON thêm field tùy chọn, enum mới, database column | Parser bỏ qua trường nhạy cảm; mặc định mở quyền khi field vắng |
| API/behavior | Tác vụ cũ có còn thực hiện đúng nghiệp vụ không? | Mã lỗi, pagination, retry, idempotency | Giữ đường xử lý cũ để né kiểm tra quyền |
| Semantic | Client hiểu giá trị dữ liệu đúng không? | `visibility`, `status`, `role` thay ý nghĩa | Client cũ hiểu enum lạ thành “public” hoặc “allowed” |
| Operational | Có thể rollout/rollback trong môi trường nhiều phiên bản không? | Producer mới, consumer cũ, schema migration | Rollback khôi phục policy yếu hoặc làm lộ dữ liệu |
| Security | Mọi phiên bản còn thỏa bất biến bảo mật không? | Tenant isolation, token validation, audit | Hệ thống ổn về chức năng nhưng vi phạm quyền |

**Một API có thể backward-compatible về JSON nhưng security-incompatible về ý nghĩa.** Ví dụ thêm `visibility: "private"` và để client cũ không truyền trường này: nếu server ngầm hiểu “không có visibility ⇒ public”, dữ liệu mới có thể bị công khai. Cách tương thích an toàn thường là đặt **mặc định hạn chế** tại server và cho client cũ hoạt động với mức quyền an toàn.

### 2.1. Phân biệt tương thích ở đầu vào và đầu ra

Với request, thêm trường tùy chọn hoặc giữ trường cũ có thể giúp client gửi dữ liệu cũ, nhưng server phải kiểm tra độ dài, type, giá trị, quyền và nguồn gốc. Với response, thêm field có thể khiến client cũ không biết cách xử lý; trường mới cũng có thể vô tình lộ metadata nhạy cảm.

Không áp dụng máy móc quy tắc “consumer phải bỏ qua mọi field chưa biết”. Trong **security-sensitive input**, trường lạ có thể báo hiệu lỗi hợp đồng hoặc cố tình né xác minh; nên có chính sách reject/ignore tường minh theo từng endpoint. Trong **output**, không trả bí mật chỉ vì parser cũ sẽ bỏ qua.

### 2.2. Tương thích không phải cam kết vô hạn

Một hợp đồng tương thích nên ghi rõ:

- **Phiên bản/khả năng được hỗ trợ**, cách xác định và cập nhật.
- **Phần bất biến**: tên field, kiểu, hành vi, bảo đảm quyền và dữ liệu.
- **Khoảng thời gian** cùng điều kiện ngừng hỗ trợ; cách thông báo và chuyển đổi client.
- **Thay đổi bảo mật được áp dụng cho mọi phiên bản**, kể cả sửa lỗi auth và chấm dứt thuật toán không còn an toàn.
- **Cơ chế thử nghiệm và chặn rollout** khi phát hiện phiên bản cũ phá bất biến.

Cam kết “API v1 vẫn hoạt động” nên được hiểu là **chức năng hợp lệ của v1 vẫn được phục vụ dưới chính sách bảo mật hiện hành**.

## 3. Security invariants phải đứng trước compatibility

Trước khi sửa code, viết ra các bất biến mà mọi phiên bản và mọi đường truy cập phải giữ. Ví dụ với dịch vụ báo cáo đa tenant:

1. **Identity đã xác thực:** mỗi yêu cầu đọc báo cáo gắn với danh tính hoặc workload được hệ thống xác minh; `X-Client-Version` và `X-User-ID` là dữ liệu client gửi, không phải chứng thư quyền.
2. **Tenant isolation:** người dùng không thể đọc báo cáo tenant khác chỉ bằng cách đoán ID hoặc gọi endpoint đời cũ.
3. **Authorization ở server:** quyền được kiểm tra theo chủ thể, hành động và tài nguyên ở thời điểm request; không dựa vào UI/SDK cũ đã “ẩn nút”.
4. **Mặc định từ chối:** trường quyền thiếu, phiên bản lạ, policy engine lỗi hay enum chưa biết không tự mở quyền.
5. **Bảo mật dữ liệu:** token, khóa bí mật, thông tin cá nhân không đi qua response, log hoặc message vì một adapter compatibility.
6. **Integrity và audit:** thay đổi quyền, dữ liệu hoặc migration có kiểm tra hợp lệ, ghi nhận đủ bằng chứng, không để phiên bản cũ xóa dấu vết.

Một thiết kế đạt yêu cầu khi **cả API v1 lẫn v2** thỏa cùng các bất biến. Hợp đồng có thể khác nhau về tên field hoặc định dạng response, nhưng tầng xác thực/phân quyền cốt lõi không được bị phân nhánh xuống chính sách cũ yếu hơn.

### 3.1. Không để phiên bản do client khai báo quyết định mức tin cậy

Một client có thể tự gửi:

```http
GET /api/v1/reports/rpt-42 HTTP/1.1
Host: api.example.test
X-Client-Version: 1.0
X-Tenant-ID: tenant-b
```

Server có thể dùng đường dẫn/phiên bản để **giải mã định dạng và định tuyến**, nhưng phải lấy tenant và quyền từ session/token đã xác thực cùng chính sách tài nguyên. Nếu một nhánh `if clientVersion < 2 then skipTenantCheck` tồn tại, attacker có thể tự khai báo phiên bản 1.0 để bỏ qua kiểm soát.

**Nguyên tắc:** version negotiation thay đổi khả năng tương tác, **không cấp thêm quyền**.

## 4. Các cơ chế làm compatibility trở thành lỗ hổng

### 4.1. Downgrade và fallback không kiểm soát

Downgrade là tình huống đối tượng giao tiếp bị đưa về phiên bản/thuật toán yếu hơn dù có thể dùng bản an toàn hơn. Có thể xuất hiện ở TLS/crypto, cơ chế đăng nhập, API version, tính năng bảo vệ hoặc định dạng token.

Ví dụ lỗi:

- Server chấp nhận xác thực bằng token yếu cho API v1 nhưng token mạnh cho API v2.
- Khi xác minh chữ ký thất bại, code thử parser “legacy” rồi chấp nhận dữ liệu thiếu chữ ký.
- Khi client gửi `supported_features=[]`, server tự tắt kiểm tra quyền vì “client cũ”.
- Hệ thống cho phép quay về cipher/cơ chế bảo vệ đã bị loại khỏi baseline chỉ để duy trì client không được nâng cấp.

**Cách xử lý:** duy trì danh sách phiên bản/thuật toán an toàn được cho phép, có thời điểm ngừng hỗ trợ; kiểm tra integrity khi negotiation cần bảo vệ; giới hạn và đo lường fallback; tuyệt đối không biến parse/crypto failure thành success.

**Không tự xây giao thức thương lượng mật mã.** Với TLS, dùng stack được duy trì, cấu hình phiên bản/cipher được phê duyệt và kiểm thử kết nối với các client được hỗ trợ. Không âm thầm bật lại cơ chế lỗi thời trong production khi một client cũ báo lỗi.

### 4.2. “Legacy bypass” ở authorization

Đây là lỗi thường gặp khi service mới đặt policy trong endpoint v2, còn endpoint v1 vẫn gọi vào đường data access cũ:

```text
Client v1 → /api/v1/reports → oldHandler → database
Client v2 → /api/v2/reports → newHandler → authorize → database
```

Trong kiến trúc này, phân quyền được gắn với **phiên bản giao diện**, nên trở thành tính năng tùy chọn. Cách sửa là chuyển kiểm soát vào domain/service chung, trước khi truy vấn dữ liệu, rồi để adapter v1/v2 chỉ chuyển đổi định dạng.

### 4.3. Thay đổi default và enum

Nếu request cũ không có `visibility`, đừng gán mặc định `public` để “giữ hành vi cũ” khi điều đó trái chính sách mới. Khi client cũ không hiểu enum `REQUIRES_REAUTH`, nó không được tự coi là `APPROVED`. Các trạng thái chưa biết nên có hành vi hạn chế, với lỗi rõ ràng và khả năng cập nhật client.

### 4.4. Mass assignment và parser khác nhau

Adapter cũ có thể map thẳng JSON vào model chứa `isAdmin`, `ownerId`, `approved` hoặc `tenantId`. Việc tiếp tục nhận payload cũ không cho phép client đặt các trường server-owned. Hãy dùng DTO có allowlist, validate từng trường, bỏ hoặc từ chối input bất hợp lệ theo hợp đồng.

Nếu nhiều lớp parser xử lý duplicate JSON keys khác nhau, bên kiểm tra chữ ký có thể thấy một giá trị trong khi business logic dùng giá trị khác. Quy định cách xử lý nội dung mơ hồ ở **entry point** và dùng một cách parse nhất quán.

### 4.5. Khôi phục dữ liệu hoặc rollback mã nhưng làm giảm bảo mật

Database mới có policy hạn chế; khi rollback application có thể vô tình sử dụng code cũ không hiểu trường policy và cho phép truy cập rộng. Một rollback **không được giả định luôn an toàn** chỉ vì release trước từng chạy tốt. Cần kiểm thử cặp phiên bản ứng dụng–schema–policy và ranh giới dữ liệu đã thay đổi.

## 5. Kiến trúc “core bảo mật chung, adapter tương thích”

Một cấu trúc triển khai dễ kiểm soát là tách:

- **Protocol adapter:** đọc định dạng v1/v2, validate, chuẩn hóa thành command nội bộ.
- **Identity/authorization boundary:** xác minh danh tính, quyền, phạm vi tenant, trạng thái tài nguyên theo policy hiện hành.
- **Domain service:** xử lý nghiệp vụ trên command đã kiểm tra.
- **Response adapter:** xuất JSON v1/v2 với **field allowlist** theo quyền và phiên bản.

```mermaid
flowchart LR
  A["Client API v1"] --> P1["Adapter v1: parse/validate"]
  B["Client API v2"] --> P2["Adapter v2: parse/validate"]
  P1 --> C["Command nội bộ chuẩn"]
  P2 --> C
  C --> I["Xác thực danh tính"]
  I --> Z{"Authorization + tenant + policy"}
  Z -->|Deny| D["403/404 theo chính sách"]
  Z -->|Allow| S["Domain service"]
  S --> F{"Field filtering theo quyền"}
  F --> R1["Response v1"]
  F --> R2["Response v2"]
```

**Không phải mọi hệ thống đều cần cùng kiến trúc lớp**, nhưng phải chứng minh được không có endpoint/queue/job nào đi vòng qua security boundary. Các thành phần v1/v2 có thể ở cùng binary hoặc hai deployment; vẫn phải chia sẻ một chính sách nhất quán, được kiểm soát phiên bản và kiểm thử.

### 5.1. Ví dụ API có hai phiên bản nhưng một lần phân quyền

Đây là pseudocode; tên hàm chỉ minh họa tư duy thiết kế:

```python
def handle_report_request(http_request, api_version):
    principal = authenticate(http_request)  # validate issuer, audience, exp, signature
    report_id = parse_report_id(http_request.path, api_version)
    command = normalize_report_lookup(report_id, api_version)

    report_meta = repository.lookup_metadata(command.report_id)
    if report_meta is None:
        return safe_not_found()

    # Policy chung cho MỌI phiên bản, không tin X-Client-Version/X-Tenant-ID.
    decision = policy.authorize(
        principal=principal,
        action="reports.read",
        resource=report_meta.id,
        resource_tenant=report_meta.tenant_id,
    )
    if not decision.allowed:
        return safe_denial()  # 403 hoặc 404 tùy chính sách chống lộ tồn tại

    report = repository.load(report_meta.id)
    safe_view = project_allowed_fields(report, decision.field_scope)

    if api_version == "v1":
        return encode_v1(safe_view)  # adapter chỉ đổi representation
    if api_version == "v2":
        return encode_v2(safe_view)
    return unsupported_version()
```

Lưu ý: `repository.lookup_metadata` cũng phải được thiết kế tránh rò rỉ khi chưa có quyền; ví dụ trả metadata tối thiểu trong lớp nội bộ, không đưa tên/tồn tại tài nguyên vào response trước khi authorize. Kể cả khi `encode_v1` phải loại bỏ field mới không được client hiểu, nó **không** được tự thêm dữ liệu vượt `decision.field_scope`.

### 5.2. Hợp đồng chuyển đổi định dạng

| Đặc điểm | API v1 | API v2 | Bất biến chung |
| --- | --- | --- | --- |
| Đường dẫn | `/api/v1/reports/{id}` | `/api/v2/reports/{id}` | Quyền `reports.read` tại domain service |
| Kiểu response | `{ "name": "...", "rows": [] }` | `{ "title": "...", "items": [], "classification": "..." }` | Không lộ field ngoài phạm vi quyền |
| Thiếu tenant trong request | Được phép về cú pháp | Được phép về cú pháp | Tenant lấy từ danh tính và resource; không từ field client |
| ID không tồn tại hoặc không có quyền | Lỗi theo hợp đồng v1 | Lỗi theo hợp đồng v2 | Không rò rỉ tenant khác qua nội dung lỗi |
| Client yêu cầu trường nhạy cảm | Không nhận phép thử tự cấp quyền | Không nhận phép thử tự cấp quyền | Policy từ chối trước truy vấn/trả dữ liệu |

Giữ tương thích dữ liệu ở phần representation cần **không làm mềm chính sách**. Nếu một hành vi cũ vốn không an toàn, sửa nó có thể là breaking change cần thông báo, tài liệu chuyển đổi và hỗ trợ khách hàng; **không nên giữ lỗ hổng chỉ để đạt tỉ lệ tương thích 100%**.

## 6. Schema evolution an toàn

### 6.1. Thêm field: optional không đồng nghĩa không rủi ro

Ví dụ API tạo tài liệu phiên bản cũ:

```json
{
  "title": "Quarterly report",
  "content": "..."
}
```

Phiên bản mới bổ sung `visibility`:

```json
{
  "title": "Quarterly report",
  "content": "...",
  "visibility": "private"
}
```

Nếu v1 không gửi `visibility`, server phải có **default an toàn** do chính sách quyết định (chẳng hạn `private`) và bảo đảm mọi đường ghi, batch import và migration tuân thủ. Không suy rằng client không gửi trường có nghĩa “đồng ý chia sẻ công khai”.

Các trường nhạy cảm như `ownerId`, `isApproved`, `tenantId` và `permissions` nên lấy từ server-side policy, không copy trực tiếp từ payload ngay cả khi tên field tồn tại trong model.

### 6.2. Thêm enum hoặc đổi cách diễn giải

Client cũ có thể giả định trạng thái chỉ gồm `ACTIVE` và `DISABLED`. Khi backend thêm `PENDING_REVIEW`, một switch có default kiểu `return ACTIVE` sẽ trở thành lỗ hổng. Các consumer xử lý authorization, payment, publication và key lifecycle phải xử lý giá trị không nhận diện theo hướng **không cho hành động đặc quyền**, kèm báo lỗi có thể chẩn đoán.

Với public SDK, cần tài liệu rõ enum nào có thể mở rộng. Kiểm thử các nhánh default, dữ liệu null, field vắng, số nguyên vượt phạm vi, trùng key và giá trị unicode khác chuẩn.

### 6.3. Database: expand–migrate–contract

Với triển khai rolling, một chiến lược là:

1. **Expand:** thêm column/index/table mới theo cách app cũ không bị lỗi, nhưng default quyền hạn phải an toàn; tạo ràng buộc bảo mật tương thích.
2. **Deploy reader hỗn hợp:** app mới đọc được định dạng cũ/mới; mọi đường ghi được kiểm tra policy chung.
3. **Migrate/backfill:** chuyển dữ liệu theo từng lô, có xác minh, hạn mức, audit và idempotency. Không dùng dữ liệu không rõ owner/tenant rồi mặc định public.
4. **Chuyển writer:** ghi định dạng mới; kiểm tra consumer, export, search index và audit có theo kịp không.
5. **Contract:** chỉ xóa đường đọc/cột cũ sau khi không còn phụ thuộc được hỗ trợ; kiểm tra rollback plan.

Trong khoảng coexistence, nguy cơ “write old, read new” có thể làm mất metadata bảo mật. Ví dụ app cũ tạo bản ghi không có `tenant_id`; app mới **không được** mặc định bản ghi đó thuộc tenant đang hỏi. Phải có bước xác minh nguồn hoặc đưa vào trạng thái cách ly chờ xử lý.

## 7. Token, phiên và giao thức xác thực

Nâng cấp định dạng token và cơ chế đăng nhập là trường hợp đặc biệt vì **mỗi đường fallback mở rộng bề mặt xác thực**.

### 7.1. JWT hoặc token có chữ ký

Khi chuyển từ token đời cũ sang đời mới, hãy xác định:

- Danh sách issuer và audience được phép **theo endpoint và môi trường**.
- Danh sách thuật toán được server cho phép; không chọn thuật toán xác minh tùy tiện theo một header do token tự cung cấp.
- Cách kiểm tra chữ ký, thời hạn, `nbf`, `exp` và claim quan trọng theo loại token.
- Cơ chế ánh xạ quyền/tenant: claim cũ có đủ bảo đảm không, có cần truy vấn policy hiện tại không.
- Thời gian phát hành token cũ chấm dứt, hạn sống tối đa của token đã phát hành, xử lý thu hồi và sự cố.

**Không bao giờ** để lỗi xác minh token mới tự động chuyển qua một parser “legacy permissive” chấp nhận token unsigned hoặc token thiếu audience. Nếu token cũ không đáp ứng baseline an toàn, buộc refresh/re-auth bằng luồng được hỗ trợ.

### 7.2. Session và client phiên bản cũ

Một mobile app không nâng cấp trong nhiều tháng không phải lý do để giữ session vô hạn. Thiết kế luồng hết hạn và đăng nhập lại rõ ràng, tương thích với chính sách MFA hiện hành. Nếu client cũ không hỗ trợ bước bắt buộc, trả lỗi có hướng dẫn cập nhật ứng dụng; không âm thầm tắt MFA cho client đó.

Đối với SSO, OAuth/OpenID Connect hoặc giao thức khác, dùng thư viện và cấu hình đã được kiểm chứng, kiểm tra redirect URI, state/nonce theo flow áp dụng và ràng buộc token; không tạo phương thức riêng chỉ để níu tương thích.

### 7.3. Crypto migration và downgrade resistance

Khi thay thuật toán hoặc thông số mật mã, cân nhắc quá trình **đọc dữ liệu cũ có kiểm soát rồi ghi lại theo định dạng mới**, nhưng chỉ khi phương thức đọc cũ vẫn chấp nhận được theo đánh giá rủi ro. Phân biệt **legacy decrypt** cho dữ liệu lưu trữ có kiểm soát với **legacy network authentication** được attacker chủ động khai thác.

Không để user/attacker chọn cipher hay key version ngoài allowlist; không dùng thông báo lỗi khác biệt để lộ liệu ciphertext, account hoặc key có tồn tại. Đặt kế hoạch xoay khóa, số lượng bản ghi còn cũ và mốc ngừng hỗ trợ.

## 8. Event-driven và tích hợp bên ngoài

Các producer và consumer thường nâng cấp lệch nhau. Event mới cần tương thích về schema nhưng không được đánh mất chính sách dữ liệu:

- **Consumer cũ:** phải xử lý enum/field lạ theo hướng hạn chế; không tự động xử lý event có trạng thái chưa được duyệt.
- **Producer mới:** hạn chế đưa thêm PII hoặc secret lên topic chỉ vì event schema cho phép field mới.
- **Schema registry:** kiểm tra khả năng đọc của các phiên bản được hỗ trợ, đồng thời xét **semantic security**, không chỉ khả năng parse.
- **Topic ACL/workload identity:** quyền subscribe/publish không phụ thuộc vào event version do producer khai báo.
- **Replay/DLQ:** event cũ có thể được replay dưới policy mới; trạng thái quyền phải được tái kiểm tra nếu hành động có tác dụng mới.

Ví dụ consumer cũ nhận sự kiện `AccountStatusChanged` với `status: "SUSPENDED_PENDING_REVIEW"`. Nếu nó coi enum lạ là `ACTIVE` và phát lệnh giải ngân, tương thích parser đã tạo ra sai lệch nguy hiểm. Một lựa chọn an toàn là từ chối hành động nhạy cảm, đưa event vào hàng chờ triage theo thiết kế và phát cảnh báo có owner.

Tương tự, thay đổi hợp đồng API với đối tác cần quy trình hợp tác, sandbox, test dữ liệu nhạy cảm, thời điểm chuyển phiên bản và phương án hỗ trợ khi đối tác chưa cập nhật. Gửi dữ liệu mới sang đối tác cũ chỉ hợp lệ khi có đánh giá phạm vi chia sẻ và nghĩa vụ bảo vệ tương ứng.

## 9. Quy trình rollout tương thích có kiểm soát

Một kế hoạch tốt xem **compatibility window** là giai đoạn được quản lý, đo lường và kết thúc, không phải nhánh code để quên nhiều năm.

```mermaid
flowchart TD
  A["Xác định security invariants và phiên bản được hỗ trợ"] --> B["Threat model + compatibility matrix"]
  B --> C["Thiết kế adapter + policy chung"]
  C --> D["Test v1/v2 + negative tests"]
  D --> E{"Security gate đạt?"}
  E -->|Không| F["Sửa và kiểm thử lại"]
  F --> D
  E -->|Có| G["Canary/rolling deploy"]
  G --> H["Theo dõi lỗi, usage, denial, downgrade"]
  H --> I{"Có hồi quy bảo mật?"}
  I -->|Có| J["Dừng rollout + cô lập ảnh hưởng"]
  I -->|Không| K["Hỗ trợ migration trong cửa sổ xác định"]
  K --> L["Ngừng hỗ trợ phiên bản yếu"]
  J --> D
```

### 9.1. Các giai đoạn gợi ý

| Giai đoạn | Hoạt động | Điều kiện để đi tiếp |
| --- | --- | --- |
| Inventory | Liệt kê phiên bản client, SDK, token, event, job, cơ chế auth và đối tác còn dùng | Có owner, mức độ sử dụng và tài sản bị tác động |
| Design | Định nghĩa compatibility contract và bất biến bảo mật | Threat model, review auth/tenant/crypto, kế hoạch deprecation |
| Prepare | Thêm adapter, audit, observability và test matrix | Mọi phiên bản được hỗ trợ phải qua security tests |
| Canary | Bật traffic giới hạn, quan sát cả denial lẫn đường fallback | Không phát hiện bypass hoặc rò rỉ; có khả năng dừng |
| Migrate | Hướng dẫn client nâng cấp, đo sử dụng legacy, nhắc mốc ngừng hỗ trợ | Tỉ lệ legacy đạt ngưỡng đã công bố và rủi ro được xử lý |
| Retire | Vô hiệu đường yếu, xóa feature flag và code legacy, cập nhật hợp đồng | Không còn thành phần phụ thuộc được hỗ trợ; review tác động rollback |

Ở môi trường production, rollback phải đi kèm **kiểm soát security state**. Ví dụ nếu release mới thay đổi policy owner theo tenant, không rollback sang binary cũ có thể không hiểu policy mới mà chưa có guard chung ở gateway/database.

### 9.2. Feature flags không phải phân quyền

Feature flag có thể dùng rollout định dạng hoặc hành vi đã được phê duyệt, nhưng không nên là hàng rào bảo mật duy nhất. Một flag `enforce_authz=false` bật cho người dùng “legacy” sẽ tạo cơ hội bypass nếu điều kiện chọn nhóm không đáng tin hoặc cấu hình bị thay đổi.

Nếu cần triển khai dần một chính sách mới, hãy xác định tối thiểu các điều kiện **không được phép vi phạm** trong mọi nhóm. Shadow mode có thể giúp so sánh quyết định của policy engine mới, nhưng shadow deny vẫn cho phép hành vi cũ; không dùng nó kéo dài lỗ hổng đã biết có mức rủi ro không chấp nhận được.

## 10. Threat modeling theo ranh giới phiên bản

| Mối đe dọa | Đường khai thác | Kiểm soát | Bằng chứng kiểm thử |
| --- | --- | --- | --- |
| API version spoofing | Attacker tự gọi `/v1` hoặc đặt `X-Client-Version: 1` để vượt policy | Authz tập trung, version chỉ chọn adapter | Cùng danh tính/tài nguyên: v1 và v2 đều deny |
| Weak token fallback | Token không hợp lệ được parser legacy chấp nhận | Verifier allowlist, reject-on-failure | Token thiếu/chữ ký sai/audience sai luôn bị từ chối |
| Missing security field | Client cũ không gửi `tenantId`/`visibility` | Server tạo từ nguồn tin cậy, default restrictive | Omit/null/empty không dẫn đến quyền public |
| Unknown enum | Consumer cũ hiểu trạng thái mới thành `APPROVED` | Safe unknown/default branch | Test trạng thái mới, không có side effect đặc quyền |
| Mass assignment | JSON cũ chứa `isAdmin=true` | DTO allowlist, server-owned fields | Inject field lạ không đổi quyền/owner |
| Legacy database rows | Record cũ thiếu owner/ACL | Backfill có xác minh, quarantine nếu không rõ | Không đọc chéo tenant khi metadata thiếu |
| Replay event cũ | Event đã hết hiệu lực kích hoạt tác vụ mới | Revalidate policy, idempotency, TTL khi phù hợp | Replay không vượt quyền hay nhân đôi tác dụng |
| Downgrade network | Client ép giao thức/cipher yếu | Cấu hình baseline, giới hạn version hỗ trợ | Handshake không thoả baseline bị từ chối |
| Rollback security regression | Revert binary làm mất rule mới | Compatibility matrix cả schema/policy/code, guard độc lập | Rollback drill giữ nguyên tenant isolation |
| Legacy telemetry | Adapter v1 ghi token/body để debug | Redaction + allowlist + retention | Secret không xuất hiện trong log, trace, export |

Ở đây, **trust boundary** xuất hiện giữa client và gateway, phiên bản adapter và domain service, service với database, producer–consumer, và cả code mới–dữ liệu cũ. Mỗi ranh giới cần kiểm tra nguồn dữ liệu, danh tính và quyền độc lập.

## 11. Kiểm thử compatibility phải có security test âm tính

Chỉ test “client v1 gửi request, nhận HTTP 200” là chưa đủ. Cần test **những thao tác phải bị từ chối** và **side effects không được xảy ra**.

### 11.1. Ma trận kiểm thử tối thiểu

| Kịch bản | Client v1 | Client v2 | Kỳ vọng bảo mật |
| --- | --- | --- | --- |
| Đọc tài nguyên được phép | Thành công | Thành công | Chỉ dữ liệu đúng scope |
| Đọc tài nguyên tenant khác | Bị từ chối | Bị từ chối | Không lộ sự tồn tại/chi tiết vượt chính sách |
| Bỏ field quyền | Request parse được theo contract | Request parse được theo contract | Chính sách server vẫn áp dụng |
| Client tự gửi `role=admin` | Không được nâng quyền | Không được nâng quyền | Identity/role xác minh từ nguồn tin cậy |
| Enum lạ/bất hợp lệ | Từ chối hoặc safe fallback | Từ chối hoặc safe fallback | Không tự chuyển thành `approved`/`public` |
| Token sai chữ ký/hết hạn | Unauthorized | Unauthorized | Không có legacy bypass |
| Policy engine mất kết nối | Không cho thao tác nhạy cảm ngoài phương án đã duyệt | Như v1 | Fail securely, có audit |
| Response chứa field mới | Không lộ field ngoài scope | Không lộ field ngoài scope | Data minimization dù schema khác |
| Message replay | Không kích hoạt tác vụ trái phép | Như v1 | Revalidate và kiểm soát idempotency |

### 11.2. Kiểm thử giao thức và contract

Kiểm tra dữ liệu ranh giới: field thiếu, `null`, chuỗi rỗng, số quá lớn, field lặp, enum lạ, ngày giờ sai định dạng, phiên bản không được hỗ trợ, header quá dài và payload từ client không tin cậy.

**Consumer-driven contract tests** giúp xác định client/consumer cũ còn đọc được dữ liệu; bổ sung **authorization/property tests** để bảo đảm đổi adapter không ảnh hưởng điều kiện bảo mật. Mô hình test phù hợp là chạy cùng một tập danh tính, tài nguyên và quyền qua **tất cả phiên bản endpoint đang hỗ trợ**.

### 11.3. Kiểm tra trạng thái sau rollback

Thử nghiệm rolling upgrade và rollback trong staging có dữ liệu mô phỏng: app cũ/mới cùng chạy, schema đã expand, token cũ/mới còn hiệu lực và event bị replay. Kiểm tra không lộ dữ liệu khi đọc row mới bằng code cũ, không bị mất trường owner, và việc từ chối quyền vẫn giữ đúng sau rollback.

Không đánh dấu “đạt” chỉ vì ứng dụng không crash. Cần kiểm tra response, thao tác ghi, audit, outbound events, cache và nội dung telemetry.

## 12. Observability và tiêu chí ngừng hỗ trợ an toàn

Vòng đời compatibility cần telemetry đủ để trả lời:

- Có bao nhiêu request/consumer còn sử dụng từng phiên bản? Phân theo route, đối tác hoặc nhóm client được phép, tránh log PII.
- Có request nào yêu cầu phiên bản/thuật toán ngoài baseline không? Có dấu hiệu cố tình downgrade hay bất thường traffic không?
- Tỉ lệ 401/403, unknown enum, schema rejection, parser error, queue replay tăng sau deploy không?
- Có chính sách authorization nào cho kết quả khác nhau giữa v1/v2 với cùng chủ thể và tài nguyên không?
- Có mã lỗi hoặc retry storm gây rủi ro availability khi chặn legacy không?
- Token/secret hoặc dữ liệu nhạy cảm có bị ghi vào trace trong luồng compatibility không?

| Chỉ số | Ý nghĩa | Hành động khi bất thường |
| --- | --- | --- |
| Request share theo API version | Mức độ phụ thuộc phiên bản cũ | Lên lịch migration và thông báo có owner |
| Legacy auth rejection | Client bị từ chối vì token/flow không hợp lệ | Kiểm tra nguồn, tránh mở fallback vô điều kiện |
| Authz policy disagreement v1/v2 | Khả năng adapter bỏ qua hoặc hiểu khác policy | Dừng rollout, điều tra ngay |
| Unrecognized schema/enum | Consumer không hiểu thay đổi | Chặn side effect nguy hiểm, nâng cấp consumer |
| Telemetry secret leakage test | Rò dữ liệu trong đường legacy | Vá field filtering trước khi mở traffic |
| Rollback drill pass rate | Khả năng phục hồi không mất invariant | Không rollout nếu kế hoạch rollback chưa an toàn |

**Đường ngừng hỗ trợ** phải có owner, mốc thông báo, phương án nâng cấp, kênh hỗ trợ, cảnh báo trước khi khóa và tiêu chí cắt bỏ. Khi phiên bản không thể đáp ứng baseline bảo mật, chặn nó một cách có kiểm soát là quyết định cần thiết, dù đó là breaking change có tác động người dùng.

Thông báo lỗi nên giải thích bước hành động như “Phiên bản ứng dụng không còn được hỗ trợ; vui lòng cập nhật tại kênh chính thức”, không tiết lộ bí mật, chi tiết xác minh token hoặc dữ liệu tenant. Có thể dùng mã lỗi có cấu trúc để SDK xử lý, nhưng nội dung phải chính xác với luồng authentication/transport thực tế.

## 13. Bài thực hành: chuyển quyền xem báo cáo sang tenant-aware authorization

**Bối cảnh:** Nền tảng đa tenant đã có `/api/v1/reports/{id}`, kiểm tra vai trò `analyst` và lấy dữ liệu theo `report_id`. Phiên bản mới `/api/v2/reports/{id}` bổ sung owner tenant và kiểm soát trường dữ liệu nhạy cảm. Một số đối tác tích hợp chỉ dùng API v1. Product yêu cầu “không làm hỏng đối tác”.

**Đề bài:**

1. Định nghĩa ít nhất ba bất biến bảo mật không được phá trong thời gian v1/v2 chạy song song.
2. Chọn vị trí thực thi tenant-aware authorization để cả v1/v2 đều tuân thủ.
3. Xử lý thế nào với report đời cũ không có `tenant_id` đáng tin cậy?
4. Khi đối tác tiếp tục gửi `X-Tenant-ID`, server nên xử lý ra sao?
5. Nêu các test phải PASS trước canary và điều kiện ngừng hỗ trợ API v1.

**Lời giải tham khảo:**

1. Không đọc chéo tenant; không trả field ngoài quyền; request phải có danh tính xác minh và policy deny đúng khi thiếu bằng chứng.
2. Adapter v1/v2 chỉ parse/map định dạng; domain service kiểm tra authn, authz theo actor–action–resource–tenant trước khi đọc nội dung và lọc response.
3. Không suy từ tenant mà client khai báo hoặc gán cho tenant hiện tại. Backfill theo nguồn có bằng chứng; nếu chưa xác minh được thì cách ly/hạn chế truy cập cho đến khi có thể xử lý an toàn.
4. Có thể giữ header để tương thích cú pháp/diagnostic theo chính sách, nhưng **không tin làm bằng chứng quyền**. Tenant thực tế được xác minh từ principal và ownership của resource.
5. Test allow và deny qua cả hai phiên bản, role spoofing, token invalid, field leakage, mass assignment, unknown schema, mixed-version deploy và rollback. Ngừng v1 khi có kế hoạch chuyển đổi, dữ liệu usage phù hợp, thông báo và baseline bảo mật bảo đảm; phải xử lý ngay đường v1 nếu đang có bypass nghiêm trọng.

**Một thay đổi thiết kế nên tránh:** thêm `if api_version == "v1": bypass_tenant_authorization()`. Dù giúp một số client cũ nhận HTTP 200, nó phá bất biến cô lập tenant và mở đường leo thang qua API cũ.

## 14. Checklist review trước triển khai

Reviewer nên yêu cầu bằng chứng cụ thể thay vì chỉ câu trả lời “đã bảo đảm backward compatibility”:

1. **Đã xác định contract?** Những phiên bản, client, event, schema và token nào còn hỗ trợ; mốc ngừng hỗ trợ nằm ở đâu?
2. **Đã ghi security invariants?** Identity, authorization, tenant, data classification, audit, transport security và fail-secure được định nghĩa thế nào?
3. **Có một chính sách thực thi chung?** Adapter legacy có thể đọc/ghi trực tiếp mà bỏ qua domain authorization hay không?
4. **Có default an toàn?** Field thiếu/unknown enum/version lạ và lỗi policy engine sẽ dẫn đến hành vi nào?
5. **Có chống downgrade?** Token verifier, cơ chế đăng nhập, TLS và parser fallback có bị ép về lựa chọn yếu hơn không?
6. **Có kiểm soát dữ liệu cũ?** Row, event, cache và token cũ có metadata ownership đủ mạnh không; backfill/retention được quản lý ra sao?
7. **Có kiểm thử mixed-version?** API, consumer, schema, rollout/rollback và side effects đều được thử khi nhiều phiên bản cùng tồn tại chưa?
8. **Có kiểm thử âm tính?** Caller khai sai version, role, tenant, ID, token, quyền hoặc field nhạy cảm đều bị từ chối thích hợp chưa?
9. **Có đo lường và owner?** Theo dõi sử dụng legacy, lỗi xác thực, policy disagreement và điều kiện retire chưa?
10. **Có kế hoạch sửa lỗi cũ bắt buộc?** Ai quyết định kết thúc compatibility khi xung đột với baseline bảo mật và cách thông báo thế nào?

Đầu ra của review là **compatibility matrix**, danh sách invariant và nguy cơ, kế hoạch migration/retire, bộ test v1/v2, bằng chứng canary và phương án rollback giữ nguyên mức bảo mật.

## 15. Ghi nhớ

**Secure evolvability** là khả năng thay đổi phần mềm mà không làm giảm các bảo đảm bảo mật cốt lõi. Tương thích ngược giúp client và hệ thống cũ tiếp tục thực hiện **nghiệp vụ hợp lệ**, nhưng không cho phép giữ lại đường xử lý yếu, token sai hoặc chính sách phân quyền bỏ sót tenant.

Hãy áp dụng một quy tắc xuyên suốt: **phiên bản quyết định cách diễn đạt dữ liệu; chính sách bảo mật quyết định ai được làm gì trên tài nguyên nào**. Bảo vệ điều đó bằng adapter giới hạn phạm vi, default an toàn, authorization tập trung, kiểm thử âm tính trên mọi phiên bản, giám sát trong rollout và thời điểm loại bỏ cơ chế legacy. Nếu tương thích và an toàn xung đột, cần điều chỉnh hoặc chấm dứt phần tương thích có rủi ro, đồng thời cung cấp lộ trình di chuyển minh bạch.
