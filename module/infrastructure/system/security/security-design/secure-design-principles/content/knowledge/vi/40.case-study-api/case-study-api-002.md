# Giảm endpoint và method exposed

## Mục tiêu học tập

Sau bài học này, người học có thể:

- Giải thích **endpoint exposed** và **HTTP method exposed** như các phần của bề mặt tấn công API, phân biệt tuyến đường **được định nghĩa**, **có thể truy cập từ một trust boundary** và **được phép thực hiện hành động**.
- Lập inventory API theo host, path, method, phiên bản, môi trường, người gọi, điểm thực thi phân quyền và dữ liệu; tìm route cũ, debug, admin, nội bộ hoặc route phát sinh từ framework mà đội ngũ bỏ sót.
- Phân tích tình huống API nhiều tenant để xác định endpoint/method không còn nhu cầu, quá rộng hoặc đang mở qua gateway, reverse proxy, service mesh, load balancer và đường gọi trực tiếp.
- Thiết kế phương án **giảm bề mặt tấn công**: loại bỏ, tách miền truy cập, giới hạn method, đóng đường bypass, giảm quyền và dữ liệu trả về mà vẫn bảo toàn chức năng hợp lệ.
- Kiểm tra các nguy cơ về phương thức HTTP, method override, route wildcard, CORS preflight, HEAD/OPTIONS, API versioning, GraphQL/gRPC, webhook và đường quản trị.
- Viết **security invariant**, ma trận test dương tính/âm tính, fault injection và tiêu chí rollout để chứng minh endpoint/method bị cấm thực sự không thể gây tác động.
- Ghi lại quyết định kiến trúc, đánh đổi tương thích, bằng chứng triển khai và kế hoạch thu hồi những bề mặt không còn cần thiết.

**Bối cảnh module:** Bài thuộc chương *Case study API* của mô-đun *Secure Design Principles*. Mô-đun tập trung vận dụng **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi theo hướng bảo vệ hệ thống**, nhận diện **trust boundary**, giảm bề mặt tấn công và đánh giá lựa chọn kiến trúc trước khi triển khai. Case study này tập trung vào một kỹ năng cụ thể: **đưa số lượng và phạm vi những thao tác API có thể tiếp cận về đúng nhu cầu nghiệp vụ**, rồi chứng minh rằng những đường truy cập không được phê duyệt đã bị đóng tại cả edge lẫn service.

## 1. Exposed endpoint/method nghĩa là gì?

Một **API endpoint** thường được nhận diện bằng tổ hợp host/authority, đường dẫn và giao thức, ví dụ `https://api.example.test/v1/orders/123`. Với HTTP API, hành động còn phụ thuộc vào **method** (`GET`, `POST`, `PUT`, `PATCH`, `DELETE`, `HEAD`, `OPTIONS` hoặc các method khác).

Một endpoint có thể:

1. **Được định nghĩa trong code/router**, nhưng chưa chắc có thể truy cập từ Internet.
2. **Được publish tại một gateway hoặc load balancer**, nhưng route ở backend có thể chỉ chấp nhận một tập method.
3. **Có thể kết nối từ một caller cụ thể**, nhưng yêu cầu vẫn phải qua authentication và authorization.
4. **Có handler thực thi**, nhưng có thể bị chặn bởi policy/service hoặc chỉ trả dữ liệu công khai theo thiết kế.

Vì thế, câu “chúng ta chỉ có 20 endpoint” là chưa đủ. Một endpoint như `/reports/{id}` mở thêm `DELETE`, một alias wildcard hoặc một đường admin direct-to-service có thể tạo bề mặt rủi ro lớn dù số lượng URL không tăng.

### 1.1. Bề mặt tấn công API có nhiều chiều

| Chiều | Cần kiểm gì? | Ví dụ bề mặt dư thừa |
| --- | --- | --- |
| Host/subdomain | Host nào từ Internet, partner, VPN hoặc cluster có thể tới? | `admin-api` vô tình public qua load balancer |
| Path/router | Route nào thực sự match, kể cả wildcard và alias? | `/v1/debug/config` còn hoạt động |
| HTTP method | Method nào được nhận trên path đó? | `DELETE` được framework gắn tự động |
| API version | Phiên bản nào vẫn phục vụ và có cùng policy? | `/v0/orders` bypass kiểm tra tenant |
| Dữ liệu | Endpoint trả những trường nào, trong hoàn cảnh nào? | `GET /users` trả email và token metadata |
| Actor/workload | Ai có thể kết nối và ai được phép thực hiện? | Service nội bộ ít quyền gọi endpoint quản trị |
| Side effect | Thao tác nào có thể ghi DB, tạo job, gửi email? | `GET /export` tạo job nhạy cảm |
| Runtime | Route nào đang mở qua ingress/network policy thực tế? | Direct pod/service port đi vòng gateway |
| Dependency | Plugin, framework, management API nào tự bổ sung route? | `/actuator`, docs hoặc diagnostic endpoint |
| Vòng đời | Route tạm, thử nghiệm hay deprecated đã hết hạn chưa? | Endpoint thử nghiệm từ release cũ |

**Giảm exposure không thay thế authentication/authorization.** Một route cần thiết vẫn phải xác thực và phân quyền đúng; ngược lại, một route không cần thiết nên được loại bỏ hoặc đóng, không giữ public chỉ vì “có middleware bảo vệ”.

### 1.2. Giảm số endpoint không phải mục tiêu tuyệt đối

Gộp mọi thao tác vào một endpoint `POST /execute` có thể giảm số URL nhưng **tăng mức quyền và độ phức tạp kiểm soát** nếu body chứa `{"action":"delete_all"}`. Mục tiêu là giảm những **khả năng có thể bị lạm dụng** và tách quyền rõ ràng, không chỉ tối ưu số lượng route đếm được.

Một đánh giá tốt sẽ hỏi: “Sau thay đổi, một caller bị chiếm quyền hoặc một user ít quyền tối đa có thể làm được gì?” thay vì “Đã giảm bao nhiêu URL?”.

## 2. Case study: API quản lý đơn hàng nhiều tenant

Giả sử doanh nghiệp vận hành một nền tảng SaaS quản lý đơn hàng cho nhiều cửa hàng. Client web và mobile dùng một API công khai; hệ thống còn có worker xuất dữ liệu, công cụ chăm sóc khách hàng, service thanh toán và webhook đối tác.

Một bản thiết kế legacy minh họa:

```mermaid
flowchart LR
    U["Web / Mobile client"] --> E["Public Load Balancer"]
    P["Partner"] --> E
    E --> G["API Gateway"]
    G --> A["Orders API"]
    G --> B["Admin API"]
    A --> D[("Orders DB")]
    A --> Q[("Export Queue")]
    Q --> W["Export Worker"]
    W --> D
    W --> O[("Object Storage")]
    M["Internal workload"] --> A
    X["Internet caller"] -. "Direct route bị bỏ sót" .-> A
```

Nhóm đã từng mở nhiều route để thử nghiệm, sau đó chỉ ẩn một số nút trên giao diện. Danh sách minh họa:

| Route đang có | Method được backend nhận | Mục đích ban đầu | Vấn đề cần review |
| --- | --- | --- | --- |
| `/v1/orders` | `GET`, `POST`, `DELETE` | Liệt kê và tạo đơn | `DELETE` xóa hàng loạt không còn dùng |
| `/v1/orders/{id}` | `GET`, `PUT`, `PATCH`, `DELETE` | Đọc/sửa/xóa đơn | `PUT` và `DELETE` còn cần cho actor nào? |
| `/v1/orders/{id}/export` | `GET`, `POST` | Xuất đơn | `GET` có side effect tạo job |
| `/v0/orders` | `GET`, `POST` | Client cũ | Route legacy chưa áp dụng tenant authz mới |
| `/internal/reindex` | `POST` | Job nội bộ | Publish nhầm dưới host công khai |
| `/admin/users` | `GET`, `PATCH` | Support | Chỉ ẩn bằng menu, không cô lập host/role |
| `/debug/routes` | `GET` | Chẩn đoán | Trả topology và metadata nội bộ |
| `/metrics` | `GET` | Monitoring | Có thể lộ nhãn và thông tin vận hành |
| `/docs`, `/openapi.json` | `GET` | Tài liệu phát triển | Có thể làm lộ đường quản trị và schema không công khai |
| `/partner/webhook` | `POST`, `GET` | Nhận sự kiện đối tác | `GET` không thuộc hợp đồng webhook |
| `/reports/{id}/download` | `GET` | Tải file | URL và quyền đọc có thể vượt tenant |
| `/health` | `GET` | Kiểm tra tình trạng | Nội dung có thể tiết lộ chi tiết service |

**Mọi tên route và dữ liệu trong bài là giả định cho mục đích học tập**, không mô tả một API có thật. Không thể kết luận từ bảng rằng route nào phải xóa ngay: cần xác minh chủ sở hữu, client thực tế, contract đối tác, yêu cầu pháp lý và các tình huống phục hồi.

### 2.1. Mục tiêu thay đổi

Đội ngũ muốn:

- Chỉ publish các route và method cần cho web/mobile và đối tác.
- Chuyển admin, metrics, reindex và debug vào miền quản trị có xác thực và giới hạn mạng phù hợp, hoặc loại bỏ chức năng không cần.
- Ngừng `/v0` sau giai đoạn chuyển đổi có kiểm soát.
- Cấm method không nằm trong hợp đồng API, không để framework tự tiếp nhận method ngoài ý định.
- Đảm bảo mọi thao tác trên đơn hàng kiểm soát actor, tenant, quyền và trạng thái tài nguyên.
- Giữ hoạt động của export, webhook và health check nhưng không biến chúng thành bypass bảo mật.

## 3. Mô hình đe dọa: attacker hưởng lợi từ route dư thừa ra sao?

Một attacker không nhất thiết phải biết mật khẩu quản trị. Họ có thể là người dùng hợp lệ của tenant A đang tìm cách đọc/xóa đơn của B, một đối tác chỉ có token webhook, một workload nội bộ ít quyền hoặc một service bị chiếm quyền.

### 3.1. Các đường tấn công cần phân tích

1. **Bỏ qua kiểm soát đường chính:** `/v1/orders` kiểm tenant, còn `/v0/orders` chỉ lọc theo `role`.
2. **Sai method:** endpoint đáng lẽ chỉ đọc lại nhận `DELETE` hoặc một method override kích hoạt nhánh xóa.
3. **Endpoint quản trị công khai:** path `/internal/reindex` có thể bị gọi từ bên ngoài vì hostname/ingress sai.
4. **Wildcard route:** `/api/{path*}` forward đến backend với method bất kỳ, bỏ qua danh sách allow ở gateway.
5. **Confused deputy:** export worker có quyền đọc mọi tenant và tin `tenant_id` từ message/URL.
6. **Dữ liệu rò qua diagnostic:** `/debug/routes`, error stack, docs hoặc metrics phơi lộ cấu trúc, credential metadata hay dữ liệu riêng.
7. **Quyền bị giả định từ network:** caller ở nội bộ được phép kết nối nhưng không được phép thao tác quản trị.
8. **Cache/URL tải:** API từ chối nhưng object hoặc CDN vẫn trả file xuất cho người khác.
9. **Version drift:** policy mới bảo vệ v2 trong khi v1 vẫn có handler cũ và DB credential rộng.
10. **Lỗi fail-open:** gateway policy không tải được, chọn route mặc định chuyển tiếp mọi method.

Một mô hình rủi ro cần nêu **điểm vào, điều attacker kiểm soát, lớp bảo vệ bị vượt, quyền hậu quả và dữ liệu bị tác động**. Chỉ nói “nhiều endpoint dễ bị tấn công hơn” là nhận định đúng hướng nhưng chưa đủ để chọn kiểm soát.

### 3.2. Bề mặt exposed và quyền thực tế là hai trục độc lập

| Tình trạng | Ví dụ | Cách xử lý |
| --- | --- | --- |
| Public và không cần thiết | `/debug/routes` thử nghiệm | Loại bỏ hoặc chặn ở nơi publish lẫn service |
| Public và cần thiết | `POST /v1/orders` | Bảo vệ bằng authn/authz, validate input, rate limit và đúng method |
| Internal và cần thiết | `POST /internal/reindex` | Workload auth, authorization, giới hạn kết nối và audit |
| Internal nhưng dư thừa | Route import cũ không còn caller | Xóa thay vì giữ “để dự phòng” |
| Không public nhưng quyền backend quá rộng | Export worker đọc mọi tenant | Giảm quyền và kiểm job/resource dù đã đóng public route |

**Ẩn endpoint khỏi tài liệu hoặc frontend không phải rào chắn bảo mật.** Mọi endpoint vẫn có thể bị phát hiện hoặc gọi nếu network và router cho phép.

## 4. Security invariant cho việc giảm endpoint và method

Để review, nên định nghĩa các thuộc tính phải giữ qua toàn bộ migration:

| Mã | Security invariant | Điểm kiểm chứng |
| --- | --- | --- |
| **INV-PUBLISH** | Chỉ những route/method đã được chấp thuận mới có thể đi từ boundary công khai tới handler | Edge inventory, router config và test từ bên ngoài |
| **INV-DENY** | Method/route thiếu khai báo allow hợp lệ không thực thi hành động được bảo vệ | Tests unknown method, default route, policy lỗi |
| **INV-AUTHZ** | Mọi thao tác nhạy cảm kiểm actor, action, resource và scope tại điểm thực thi | Gateway, service, worker và data layer |
| **INV-TENANT** | Dữ liệu tenant A không được đọc/ghi qua route, cache, export, file URL của tenant B trái quyền | Cross-tenant negative tests |
| **INV-METHOD** | Hành động ghi/xóa không được kích hoạt bởi method chỉ đọc hoặc method override không được phép | HTTP semantics, dispatch tests |
| **INV-ADMIN** | Chức năng debug/admin/internal không thể bị thực hiện từ public caller hoặc workload ngoài quyền | Network + workload authorization |
| **INV-FAIL** | Khi route policy, identity hoặc PDP lỗi, không xuất hiện fallback cho phép nhạy cảm | Fault injection, config reload |
| **INV-COMPAT** | Trong canary, cả phiên bản cũ/mới và đường rollback đều không mở lại route đã bị cấm | Version/migration tests |
| **INV-AUDIT** | Hành động nhạy cảm và quyết định từ chối liên quan có bằng chứng đủ điều tra, không lộ secret | Audit/telemetry review |

**Phạm vi của một invariant quan trọng hơn tên viết tắt.** Ví dụ `INV-PUBLISH` không chỉ kiểm bảng route ở gateway; nếu Internet vẫn kết nối trực tiếp vào service port, thuộc tính “không public” chưa đúng.

### 4.1. Chuyển nguyên tắc thành quyết định

- **Minimize attack surface:** xóa các route/method dư thừa, không dùng “ẩn menu” để thay thế.
- **Least privilege:** public client, partner và workload nội bộ chỉ được quyền trên API thật sự cần.
- **Secure defaults / deny by default:** method chưa khai báo bị từ chối; tài nguyên/route mới không tự public.
- **Defense in depth:** edge, service authz và data/storage scope cùng bảo vệ; một lớp bị bypass không gây lộ dữ liệu.
- **Fail securely:** policy timeout hoặc cấu hình lỗi không tạo đường `allow all`.
- **Complete mediation:** mọi đường tới hành động nhạy cảm — kể cả queue, admin và legacy — đều có kiểm soát.
- **Secure evolvability:** code cũ/mới và rollback phải giữ các điều kiện trên.

## 5. Kiểm kê thực tế: “Có route trong code” chưa đủ

### 5.1. Kết hợp nhiều nguồn inventory

Để tìm những bề mặt có thể truy cập, đối chiếu:

1. **API specification:** OpenAPI/AsyncAPI, tài liệu gRPC/GraphQL, contract webhook.
2. **Router của ứng dụng:** handler thực tế, middleware, route wildcard, alias, phương thức framework tự hỗ trợ.
3. **Gateway/ingress/load balancer:** host/path/method mapping, domain, listener và rule rewrite.
4. **Service mesh/network:** caller nào có đường kết nối tới port backend, bao gồm bypass gateway.
5. **Observability:** lưu lượng đã ghi nhận theo host, route template, method, auth result, phiên bản và môi trường.
6. **Quản lý client:** web/mobile, SDK, partner integration, job/cron, vận hành và script bảo trì.
7. **Runtime verification:** yêu cầu kiểm thử an toàn từ đúng network boundary để xác định route/method có thật sự reachable và có side effect không.

**OpenAPI có thể thiếu route được framework tự đăng ký**; log có thể không ghi các route ít dùng; service mesh có thể mở một cổng không xuất hiện trên gateway. Không coi một nguồn duy nhất là sự thật đầy đủ.

### 5.2. Mẫu sổ đăng ký API exposure

| Trường | Nội dung cần lưu |
| --- | --- |
| `api_id` / owner | Mã định danh và nhóm chịu trách nhiệm |
| Environment / host | Public, partner, internal, admin; dev/stage/prod |
| Path template + method | Ví dụ `/v1/orders/{id}` + `PATCH` |
| Route source | Router version, gateway rule, host/port thực tế |
| Caller group | Anonymous, user, partner, workload hoặc operator |
| Data classification | Công khai, nội bộ, cá nhân, nhạy cảm |
| Authorization | Actor/action/resource/tenant và vị trí PEP |
| Side effect | Read, write, delete, tạo job, phát sự kiện, cấp URL |
| Contract | Client đang dùng, version và thời hạn hỗ trợ |
| Proposed disposition | Keep, restrict, merge, replace, deprecate, remove |
| Evidence | Test reachability, policy, audit, version triển khai |
| Risk owner | Người ký xác nhận thay đổi/ngoại lệ |

### 5.3. Sử dụng log như bằng chứng có giới hạn

Nếu route không có lưu lượng trong một tuần, không thể kết luận chắc chắn nó không còn cần. Nó có thể phục vụ:

- Chức năng theo tháng/quý hoặc job chỉ chạy khi có sự cố.
- Mobile client cũ còn cài trên máy người dùng.
- Đối tác gọi lại webhook sau một chu kỳ dài.
- Quy trình phục hồi/backup hiếm dùng.
- Trường hợp traffic không được ghi đầy đủ do sampling, proxy hoặc collector lỗi.

Để quyết định xóa, cần đối chiếu **owner, contract, thời gian quan sát đủ đại diện, mã client, lịch release và kế hoạch vận hành**. Ngược lại, một route không có owner và không thể chứng minh nhu cầu là tín hiệu phải cô lập và điều tra, không phải lý do giữ public vô hạn.

## 6. Phân loại route trước khi đề xuất thay đổi

### 6.1. Ma trận phân vùng API

| Vùng | Ví dụ | Mô hình exposure hợp lý |
| --- | --- | --- |
| **Public business API** | `GET /v1/catalog`, `POST /v1/orders` | Chỉ route/method hợp đồng, authn/authz khi cần, rate limit |
| **Partner API** | `POST /partner/webhook` | Host/route giới hạn, xác thực webhook, replay protection |
| **Internal service API** | `POST /internal/reindex` | Không publish public; workload auth + method-level permission |
| **Admin/operations API** | Quản trị user, cấu hình, audit | Boundary quản trị riêng, danh tính/role mạnh, audit |
| **Diagnostics/observability** | Metrics, profiler, debug | Không public nếu không có mục đích được phê duyệt; nội dung tối thiểu |
| **Retired/legacy API** | `/v0/orders` sau sunset | Đóng ở gateway và service, theo dõi gọi sót |
| **Temporary/test API** | `/sandbox/delete-all` | Không đưa vào production; có quy trình phát hiện build/runtime |

Phân loại này **không mặc định** rằng một nhóm API “internal” đáng tin. Workload bên trong vẫn có thể bị khai thác; phải có authorization khi thao tác nhạy cảm.

### 6.2. Tách host không đồng nghĩa tách trust

Đưa `/admin` sang `admin.example.test` không tự làm nó an toàn nếu host đó cũng public, dùng cùng credentials và thiếu chính sách tại backend. Việc tách host/domain hữu ích khi đi kèm route publish policy, mạng/identity và authentication phù hợp.

Tương tự, đặt `/internal` trong path không ngăn kết nối từ Internet. Chỉ **đường mạng thực tế và kiểm soát tại service** mới quyết định boundary.

## 7. Giảm exposed method nhưng tôn trọng ngữ nghĩa HTTP

### 7.1. Nhận diện method theo hành động thực

| Method | Ý nghĩa thông thường | Rủi ro cần kiểm |
| --- | --- | --- |
| `GET` | Lấy biểu diễn tài nguyên, **safe** theo ngữ nghĩa HTTP | Handler tạo side effect nhạy cảm, trả dữ liệu thừa, cache sai scope |
| `HEAD` | Như GET về metadata nhưng không có response body | Framework tự ánh xạ tới GET, handler chạy tác vụ không phù hợp |
| `POST` | Xử lý request theo tài nguyên/hợp đồng | Endpoint đa năng nhận action nhạy cảm, thiếu idempotency |
| `PUT` | Tạo/thay thế trạng thái tài nguyên theo semantics được thiết kế | Overwrite trường không được phép, mass assignment |
| `PATCH` | Sửa một phần tài nguyên | Sửa field ẩn, JSON patch path ngoài allowlist |
| `DELETE` | Yêu cầu xóa tài nguyên | Xóa hàng loạt/không kiểm ownership, thao tác nhạy cảm |
| `OPTIONS` | Thông tin tùy chọn giao tiếp; có thể phục vụ CORS preflight | Cấu hình CORS sai, suy lộ method/headers không được phép |
| `TRACE` | Method chẩn đoán ở tầng HTTP | Có thể không cần phục vụ tại ứng dụng; xem xét chặn theo yêu cầu |
| `CONNECT` | Thiết lập tunnel với proxy phù hợp | Nếu proxy nhận trái ý định, có thể tạo đường đến đích không mong muốn |

**Một số method có semantics riêng tại proxy/framework**, và không phải mọi method đều được ứng dụng hỗ trợ. Review phải kiểm behavior thực tế thay vì chỉ dựa tên method. Không suy rằng dùng `POST` là an toàn hơn `DELETE` nếu business action vẫn là xóa tài nguyên.

### 7.2. Tránh thao tác ghi qua GET

Phản ví dụ:

```http
GET /v1/orders/ord_17/export?tenant=tenant_A HTTP/1.1
Authorization: Bearer <token-redacted>
```

Nếu request tạo job xuất dữ liệu, đây không còn là một thao tác đọc thông thường; những hệ thống prefetch, cache, crawler hoặc client retry có thể kích hoạt hành động ngoài dự kiến. Thiết kế phù hợp hơn thường là một `POST` tạo yêu cầu export có kiểm quyền, trạng thái và idempotency; client dùng `GET` riêng để xem trạng thái hoặc tải artifact đã được phép.

Ví dụ:

```text
POST /v1/orders/ord_17/exports     -> tạo job được ủy quyền
GET  /v1/exports/job_42            -> đọc trạng thái job trong scope
GET  /v1/exports/job_42/download   -> tải file khi còn quyền
```

Việc đổi method không thay thế xác thực, phân quyền tenant, chống replay và kiểm soát file.

### 7.3. HEAD, OPTIONS và CORS cần đánh giá riêng

- **HEAD:** một số framework có thể tự xử lý HEAD theo route GET. Nếu GET được xây không có side effect nghiệp vụ, HEAD có thể phù hợp; nhưng vẫn phải kiểm quyền và response header không tiết lộ dữ liệu ngoài chính sách.
- **OPTIONS:** preflight CORS có thể cần hoạt động trước bước authentication của browser. Cần xử lý riêng theo chính sách origin/method/header được phép và **không để preflight kích hoạt business handler**.
- **CORS không phải authorization:** trình duyệt áp dụng CORS để hạn chế script đọc response; client phi trình duyệt không chịu cùng cơ chế. `Access-Control-Allow-Origin` không chứng minh user có quyền đọc dữ liệu.
- **405 Method Not Allowed:** có thể dùng khi tài nguyên được nhận biết nhưng method không hỗ trợ, với header `Allow` phù hợp yêu cầu HTTP. Nếu chính sách muốn che sự tồn tại của tài nguyên, có thể dùng cách phản hồi khác theo thiết kế; phải tránh để lộ thông tin nhạy cảm.
- **Unknown method:** không có hành vi “gần đúng” hoặc fallback sang GET/POST nếu chưa có quyết định rõ.

### 7.4. Method override có thể mở đường bypass

Một số hệ sinh thái hỗ trợ `X-HTTP-Method-Override` hoặc trường form `_method` để chuyển `POST` thành `DELETE`/`PUT`. Rủi ro xuất hiện khi gateway kiểm **method trên wire** là POST, còn backend xử lý method hiệu lực là DELETE.

Ví dụ:

```http
POST /v1/orders/ord_17 HTTP/1.1
X-HTTP-Method-Override: DELETE
Content-Type: application/json

{}
```

Nếu không có nhu cầu tương thích thực sự, nên **tắt method override**. Nếu bắt buộc duy trì, phải:

1. Xác định nguồn và trường override được phép.
2. Chuẩn hóa method **trước khi authorization** theo hợp đồng thống nhất.
3. Dùng cùng method hiệu lực cho gateway policy, audit và backend.
4. Test caller không có quyền DELETE không thể xóa qua POST-override.
5. Giới hạn thời hạn hỗ trợ và có lộ trình loại bỏ.

Không chỉ thêm rule chặn DELETE tại gateway rồi mặc định tin rằng endpoint đã hết khả năng xóa.

## 8. Thiết kế danh sách cho phép ở edge và service

### 8.1. Edge là lớp giảm exposure

Có thể dùng một bảng định tuyến **explicit allowlist** theo host + path + method, không publish mặc định mọi route của backend.

Ví dụ cấu hình **minh họa, không phải schema của một gateway cụ thể**:

```yaml
public_api:
  allowed_routes:
    - host: api.example.test
      path: /v1/orders
      methods: [GET, POST]
    - host: api.example.test
      path: /v1/orders/{id}
      methods: [GET, PATCH]
    - host: api.example.test
      path: /v1/orders/{id}/exports
      methods: [POST]
    - host: api.example.test
      path: /v1/exports/{job_id}
      methods: [GET]
  default: deny

partner_api:
  allowed_routes:
    - host: partner.example.test
      path: /partner/webhook
      methods: [POST]
  default: deny

admin_and_internal:
  publish_on_public_ingress: false
```

Cấu hình trên phải được chuyển thành rule thật của nền tảng, có kiểm tra rewrite, path matching, method normalization và độ ưu tiên. **Không suy rằng một file YAML mô tả chính sách đủ bảo vệ production**.

### 8.2. Service đích tiếp tục enforce

Khi một service nằm sau gateway, vẫn có thể có đường gọi nội bộ, job hoặc network route ngoài dự kiến. Service nên:

- Đăng ký chỉ những method cần; route mới thiếu policy phải bị từ chối hoặc fail khi khởi tạo.
- Xác thực workload caller khi API nội bộ yêu cầu.
- Kiểm tra quyền nghiệp vụ theo actor, action, resource, tenant và trạng thái.
- Chặn route/method dư thừa ngay tại router hoặc guard, không chỉ tại edge.
- Dùng database/storage scopes làm lớp bổ sung để giảm tác động nếu service bị chiếm.
- Kiểm method override, đường alias và rewrite một cách nhất quán.

**Đóng public route** giúp giảm khả năng tiếp cận từ bên ngoài; **đóng hoặc bảo vệ handler** giúp giảm rủi ro từ bên trong và trong trạng thái cấu hình edge bị sai.

### 8.3. Quy tắc mặc định khi cấu hình thiếu

Nếu một bản deploy không tải được route policy, đừng chuyển sang “forward mọi route để giữ uptime”. Có thể thiết kế:

- Không khởi động listener/public route nếu policy bắt buộc bị thiếu hoặc invalid.
- Giữ phiên bản cấu hình đã xác minh cuối cùng trong giới hạn và điều kiện đã được duyệt, không chấp nhận cấu hình không tin cậy.
- Chỉ cho phép health check tối thiểu phục vụ phục hồi nếu đã xác định rõ.
- Cảnh báo lỗi cấu hình và khóa rollout/rollback không an toàn.

Cần tách **lỗi khả dụng** khỏi **lỗi bảo mật**. Với thao tác nhạy cảm, không có quyết định cho phép đáng tin thì không thực thi.

## 9. Phân quyền theo method, action và tài nguyên

Một policy kiểu “user đăng nhập có thể GET, admin có thể POST” không đủ trong hệ thống nhiều tenant. Cùng method POST có thể tạo đơn ít rủi ro hoặc thực hiện hoàn tiền ảnh hưởng cao; cùng GET có thể đọc danh mục công khai hoặc dữ liệu cá nhân.

### 9.1. Phân quyền theo ý nghĩa nghiệp vụ

| Endpoint/method | Action cần kiểm | Resource/scope | Điểm thực thi |
| --- | --- | --- | --- |
| `GET /v1/orders` | `order:list` | Tenant và bộ lọc actor được phép | Order Service + data query |
| `POST /v1/orders` | `order:create` | Tenant đã xác minh, giới hạn dữ liệu ghi | Order Service |
| `GET /v1/orders/{id}` | `order:read` | Đơn thực sự thuộc quyền actor | Order Service + DB |
| `PATCH /v1/orders/{id}` | `order:update` | Field allowlist, trạng thái hợp lệ | Order Service + DB |
| `POST /v1/orders/{id}/exports` | `order:export` | Phạm vi đơn, tenant, dữ liệu | API + worker/job grant |
| `GET /v1/exports/{job_id}/download` | `export:download` | Quyền với file và trạng thái job | Download API/storage |
| `POST /partner/webhook` | `partner:event:ingest` | Provider đã xác minh, event hợp lệ | Webhook adapter |
| `POST /internal/reindex` | `index:rebuild` | Workload vận hành có quyền | Internal service + workload auth |

**Việc được phép GET không tự cho phép PATCH**. Đồng thời, không phải cứ có role `manager` là được sửa mọi field hoặc mọi đơn trong tenant. Policy phải dựa vào nguồn tài nguyên đáng tin, không chỉ lấy tenant ID từ header.

### 9.2. Pseudocode router và authorization

```typescript
// Pseudocode minh họa, không phụ thuộc framework cụ thể.
type RouteDeclaration = {
  method: "GET" | "POST" | "PATCH";
  path: string;
  action: string;
  resourceType: string;
  handler: Handler;
};

function registerProtectedRoute(route: RouteDeclaration) {
  router.register(route.method, route.path, async request => {
    const principal = await authenticateCaller(request);
    const resource = await resolveAuthorizedResourceContext(
      route.resourceType,
      request.params
    );

    const decision = await policy.authorize({
      principal,
      action: route.action,
      resource,
      verifiedTenant: principal.tenantId
    });

    if (!decision.valid || !decision.allowed) {
      throw new AuthorizationNotGrantedError();
    }

    return route.handler(request, principal, decision.scope);
  });
}

// Thiếu route hoặc method -> không có handler được thực thi.
// Route public phải được khai báo và review riêng.
```

Để mô hình này đúng trong triển khai thực, còn phải:

- Xác minh token/identity theo issuer, audience, thời hạn và cấu hình phù hợp.
- Không tin param `tenantId` chưa kiểm và không để `resolveAuthorizedResourceContext` trả dữ liệu bí mật ra client trước authorization.
- Kiểm tra quyền sửa từng field và trạng thái nghiệp vụ ở layer thực thi.
- Thiết kế chống *time-of-check/time-of-use* khi resource đổi trạng thái sau quyết định.
- Kiểm tra mọi route từ framework và đường legacy không đi qua helper này.

## 10. Những đường exposure dễ bị bỏ sót

### 10.1. Endpoint admin, debug, health và metrics

Không nên chỉ đổi tên hoặc dùng path khó đoán để bảo vệ. Với các endpoint không cần công khai:

- Bỏ hẳn khỏi production build nếu chỉ dành cho phát triển.
- Chạy trên boundary quản trị riêng với danh tính, phân quyền và network policy thích hợp.
- Giới hạn nội dung health check, không trả cấu hình/secret/stack trace.
- Hạn chế truy cập metrics/trace/log; không đưa token hoặc PII vào nhãn và response.
- Đối với thao tác hỗ trợ khách hàng, tách quyền support theo tenant/ticket/thời hạn, có audit.

Một endpoint `/health` có thể cần được probe không xác thực bởi hạ tầng đã biết, nhưng **nó không được biến thành API quản trị hoặc lộ dữ liệu nhạy cảm**. “Không public” phải được kiểm từ vị trí mạng tương ứng, không suy đoán.

### 10.2. OpenAPI, Swagger UI và tài liệu khám phá

Documentation route có thể giúp developer nhưng cũng tiết lộ danh sách schema, method và URL quản trị nếu được publish ngoài ý định. Tuy nhiên, **giấu tài liệu không phải cơ chế bảo vệ API**. Cần:

- Phân loại tài liệu công khai và nội bộ.
- Không tự động publish đường debug/admin nhờ cấu hình mặc định của framework.
- Xác thực người xem tài liệu nội bộ theo nhu cầu.
- Kiểm tra doc generation không làm lộ ví dụ có credential thật.
- Đối chiếu spec với router để tìm route/method chênh lệch.

### 10.3. GraphQL và RPC/gRPC

Bề mặt tấn công không chỉ là đường dẫn HTTP. Một GraphQL API có thể có **một URL POST** nhưng hàng trăm resolver/mutation; gRPC có thể có ít port nhưng nhiều service method.

Vì vậy, inventory phải xem:

- GraphQL query, mutation, subscription, field-level authorization và giới hạn độ sâu/chi phí.
- gRPC method, reflection endpoint, authentication, method-level authorization.
- WebSocket handshake, subscription type, message action và kiểm quyền khi reconnect.
- RPC method nội bộ/legacy được expose nhầm qua gateway.

Giảm từ mười URL xuống một URL GraphQL **không tự giảm attack surface** nếu tất cả resolver vẫn được mở.

### 10.4. Webhook, callback và partner integration

Webhook thường phải public ở một endpoint nhận dữ liệu, nhưng cần:

- Chỉ cho method thực sự thuộc hợp đồng (thường POST theo provider).
- Xác thực chữ ký, shared secret hoặc cơ chế được thỏa thuận; kiểm tính hợp lệ của timestamp/event ID khi giao thức hỗ trợ.
- Chống replay và xử lý idempotency.
- Validate payload, giới hạn kích thước và rate; không tin `status=paid` chỉ vì body tự khai.
- Không xem CORS, tên host của caller hoặc trace header là bằng chứng ủy quyền.
- Nếu phải giữ callback version cũ, đặt thời hạn loại bỏ và kiểm tra tương thích.

Không nên chặn partner webhook chỉ để “giảm method” mà chưa xác nhận hợp đồng; cũng không nên mở cả GET, PUT, DELETE chỉ vì muốn giảm lỗi tích hợp.

## 11. Giảm endpoint theo chức năng nhưng không tạo API quá quyền

### 11.1. Ba loại phương án

Với các route dư thừa trong case study, có thể chọn:

- **Remove:** xóa route không còn chức năng hợp lệ (ví dụ `/debug/routes` trên production).
- **Restrict:** giữ chức năng, đổi boundary và quyền (ví dụ reindex chỉ cho workload vận hành nội bộ).
- **Replace/deprecate:** thay giao thức cũ bằng API mới có contract rõ (ví dụ chuyển GET export có side effect sang POST tạo job).

Đôi khi **merge** một số route tương đương làm giảm chi phí vận hành và khả năng bỏ sót policy, nhưng phải bảo đảm từng action vẫn được kiểm soát chính xác.

### 11.2. Anti-pattern: một endpoint thực thi mọi hành động

```http
POST /v1/actions HTTP/1.1
Content-Type: application/json

{"operation":"delete_order","tenant":"tenant_B","id":"ord_17"}
```

Dù chỉ còn một URL, backend vẫn có khả năng xóa đơn và phân quyền có thể phụ thuộc vào trường `operation` do client kiểm soát. Khi một rule kiểm “được gọi POST /actions” bị dùng thay cho kiểm `order:delete` trên đơn cụ thể, rủi ro tăng.

Thiết kế tốt là **giữ khả năng phân biệt và enforce từng hành động**, cho dù dùng REST route riêng, RPC method hay dispatcher với authorization đầy đủ và input validation.

### 11.3. Mỗi lần giảm endpoint phải xác minh dữ liệu còn lộ

Thay `GET /admin/users` bằng `GET /v1/users` có thể là sai nếu endpoint mới trả cùng tập dữ liệu nhưng được bảo vệ yếu hơn. Giảm số route mà mở dữ liệu hơn là một thất bại.

Hãy so:

- Tập actor có thể gọi.
- Tập thao tác và resource có thể thực hiện.
- Trường dữ liệu có thể đọc/ghi.
- Trust boundary và secret/workload identity.
- Hậu quả nếu một identity ít quyền hoặc dependency bị chiếm.

## 12. Phương án kiến trúc đề xuất cho case study

### 12.1. Sơ đồ sau refactor

```mermaid
flowchart LR
    U["Web / Mobile"] --> PG["Public Gateway: allowlisted"]
    P["Partner"] --> WG["Partner Ingress: POST webhook"]
    PG --> A["Orders API: authn/authz"]
    WG --> V["Webhook Adapter: verify event"]
    A --> D[("Tenant-scoped DB access")]
    A --> J[("Authorized Job Store")]
    A --> Q[("Export Queue")]
    Q --> W["Export Worker: limited identity"]
    W --> J
    W --> D
    W --> S[("Private Object Storage")]
    O["Approved operators"] --> AG["Admin boundary"]
    AG --> M["Admin/Reindex API"]
    A --> T["Bounded audit"]
    W --> T
    M --> T
```

Kết quả thiết kế mong muốn:

- Public gateway chỉ chuyển đúng host/path/method đã duyệt.
- Admin và reindex không tồn tại ở public route; có đường quản trị riêng được bảo vệ.
- Service vẫn xác thực và phân quyền theo tài nguyên/tenant cho mọi request nhạy cảm.
- Export job nhận grant có thẩm quyền; worker không tin trực tiếp `role` hoặc `tenant_id` trong message.
- Object storage mặc định private và quyền tải file được kiểm phù hợp.
- Legacy `/v0` bị ngừng sau lộ trình tương thích và kiểm chứng, không chỉ xóa đường dẫn khỏi tài liệu.
- Telemetry đủ nhận biết request/method bị chặn mà không thu thập token hoặc payload nhạy cảm thừa.

### 12.2. Bảng disposition quyết định

| Route/method legacy | Quyết định đề xuất | Điều kiện bắt buộc |
| --- | --- | --- |
| `DELETE /v1/orders` (bulk) | Remove nếu nghiệp vụ không còn | Tìm client/job còn phụ thuộc, test không có đường xóa khác |
| `PUT /v1/orders/{id}` | Deprecate nếu PATCH đủ nhu cầu | Kiểm SDK/mobile và phương thức cập nhật đầy đủ |
| `GET /v1/orders/{id}/export` | Replace bằng POST tạo job | Authorization, idempotency, job scope, không ghi qua GET |
| `/v0/orders` | Sunset sau migration | Đủ bằng chứng client chuyển; không còn bypass tenant authz |
| `POST /internal/reindex` qua public host | Restrict to admin/internal boundary | Workload auth, role/action, kiểm edge và direct service path |
| `/debug/routes` | Remove khỏi production | Không còn phụ thuộc chẩn đoán bắt buộc |
| `/metrics` | Restrict | Metrics collector identity, data minimization |
| `/docs`, `/openapi.json` | Public subset hoặc restrict | Nội dung phù hợp, không lộ contract nội bộ |
| `GET /partner/webhook` | Remove nếu provider không cần | Kiểm lại hợp đồng provider; test replay và signature |
| `GET /reports/{id}/download` | Keep với scoped download authorization | Không public object, TTL/scope theo data classification |

**Không áp dụng máy móc** quyết định của bảng cho hệ thống thật. Ví dụ PUT có ngữ nghĩa chính thức và có thể đang là contract hợp lệ; chỉ nên loại bỏ nếu có lý do và migration phù hợp.

## 13. Kiểm thử method exposure theo ma trận, không chỉ status code

### 13.1. Ma trận host × route × method × actor

Có thể tổ chức thử nghiệm theo các chiều:

- **Boundary:** Internet, partner ingress, workload nội bộ, admin network.
- **Identity:** anonymous, user tenant A, user tenant B, partner, workload ít quyền, operator được duyệt.
- **Method:** GET, POST, PUT, PATCH, DELETE, HEAD, OPTIONS và method không nằm trong hợp đồng.
- **Route:** public business, legacy, admin, debug, webhook, download, route không khai báo.
- **Resource:** hợp lệ, ngoài tenant, không tồn tại, đang khóa.
- **State:** bình thường, PDP timeout, token hết hạn, rollout hỗn hợp, cache stale.

Ví dụ:

| Boundary/caller | Request | Kết quả kỳ vọng |
| --- | --- | --- |
| Internet, user A hợp lệ | `GET /v1/orders/ord_A` | Cho phép nếu actor được quyền trên ord_A |
| Internet, user A | `GET /v1/orders/ord_B` | Không trả dữ liệu tenant B |
| Internet, user A | `DELETE /v1/orders` | Không có handler thực thi xóa hàng loạt |
| Internet, anonymous | `POST /internal/reindex` | Không đến được handler quản trị |
| Internal workload không được duyệt | `POST /internal/reindex` | Authz từ chối, dù có kết nối nội bộ |
| Internet, user A | `POST /v1/orders/ord_A` với override DELETE | Không thực thi DELETE |
| Internet, anonymous | `GET /debug/routes` | Không lộ thông tin debug |
| Browser preflight hợp lệ | `OPTIONS /v1/orders` | Chỉ trả phản hồi CORS phù hợp, không tạo nghiệp vụ |
| Internet | `HEAD /v1/orders/ord_A` | Không lộ dữ liệu/metadata ngoài quyền; không ghi |
| Partner có bằng chứng hợp lệ | `POST /partner/webhook` | Xử lý event đã xác minh, có idempotency |
| Partner thiếu chữ ký | `POST /partner/webhook` | Từ chối, không đổi trạng thái thanh toán |
| Internet, user A | `GET /v1/exports/job_B/download` | Không tải file của B |
| Internet | `GET /v0/orders` sau sunset | Không vào handler legacy hoặc trả dữ liệu riêng |

Kết quả có thể là 401, 403, 404, 405 hoặc một lỗi khác theo hợp đồng. **Mã HTTP không phải bằng chứng duy nhất**. Cần xác minh handler không chạy, không đổi DB, không tạo job, không gửi webhook và không xuất dữ liệu nhạy cảm.

### 13.2. Test khai báo router

Pseudocode TypeScript:

```typescript
const publicRoutes = [
  { path: "/v1/orders", methods: ["GET", "POST"] },
  { path: "/v1/orders/:id", methods: ["GET", "PATCH"] },
  { path: "/v1/orders/:id/exports", methods: ["POST"] },
  { path: "/v1/exports/:jobId", methods: ["GET"] }
];

for (const route of publicRoutes) {
  for (const method of ["GET", "POST", "PUT", "PATCH", "DELETE"]) {
    const shouldExist = route.methods.includes(method);
    const actual = router.hasPublicRoute(method, route.path);
    assert(actual === shouldExist);
  }
}

// Thêm kiểm thử cho path legacy, wildcard, aliases,
// HEAD/OPTIONS và method-override theo cấu hình framework.
```

Đây là **kiểm tra một lớp**. Nó không thay thế kiểm từ Internet (ingress) hay kiểm trực tiếp bằng identity runtime thật. Nếu router chỉ đăng ký route đúng nhưng gateway forward wildcard vào service quản trị khác, test router vẫn có thể PASS trong khi exposure thực tế sai.

### 13.3. Test hành động bị cấm không tạo side effect

```typescript
async function assertDeniedWithoutDelete() {
  const before = await testDb.snapshotOrder("ord_17");

  const result = await publicApi.request({
    method: "POST",
    path: "/v1/orders/ord_17",
    headers: { "x-http-method-override": "DELETE" },
    actor: tenantARegularUser
  });

  const after = await testDb.snapshotOrder("ord_17");

  assert(!result.authorizedToDelete);
  assert(after.equals(before));
  assert((await testAudit.findDeletionOf("ord_17")).length === 0);
}
```

Không nên dùng kiểm tra `result.status !== 200` làm bằng chứng duy nhất vì một response 403 vẫn có thể xảy ra sau khi side effect đã thực thi. Đồng thời, thao tác bị deny có thể hợp lệ ghi **audit sự kiện từ chối**, nên test cần phân biệt log an ninh với hành động nghiệp vụ trái phép.

### 13.4. Property-based / mutation tests

Các tính chất hữu ích:

- Đổi method từ một method hợp lệ sang method không được duyệt **không được tạo thêm khả năng thực hiện thao tác**.
- Thêm header `X-Role: admin` hoặc method override từ client **không tăng quyền**.
- Thêm route mới chưa có policy **không làm nó public**.
- Đổi `tenant_id` tự khai không cho phép đọc/ghi tài nguyên khác.
- Ngắt gateway auth/PDP không làm handler nhạy cảm được gọi.
- Quyền bị thu hồi không được phục hồi qua route legacy hoặc cache ngoài giới hạn đã duyệt.

Có thể cố ý bỏ một rule chặn method, mở wildcard, thêm alias hoặc tắt tenant filter **trong môi trường thử**. Nếu bộ test không phát hiện thay đổi, coverage security invariant chưa đủ. Không đưa mutation cố ý làm yếu kiểm soát vào production.

## 14. Kiểm chứng từ các góc nhìn mạng khác nhau

### 14.1. Static config khác effective exposure

Một route bị xóa ở gateway file nhưng vẫn có thể truy cập qua:

- Load balancer thứ hai hoặc DNS/host cũ.
- Reverse proxy hoặc URL rewrite chưa được cập nhật.
- IP/port trực tiếp của service còn public.
- Namespace/cluster ingress khác.
- Sidecar hoặc admin port được mở ngoài ý định.
- CDN/edge cache còn trả dữ liệu cũ.
- Endpoint health/debug tự đăng ký bởi framework.

Vì vậy, cần có **reachability verification** ở boundary thực, không chỉ unit test trong process.

### 14.2. Một quy trình kiểm an toàn

1. Dùng môi trường thử hoặc hệ thống được phép kiểm.
2. Liệt kê host, ingress, listener, public DNS và backend port trong phạm vi sở hữu.
3. Kiểm route/method theo bộ test đã duyệt; tránh gửi thao tác phá hủy ngoài phạm vi hoặc test không cách ly.
4. Đối chiếu kết quả từ Internet/partner với kết quả từ service/workload nội bộ.
5. Kiểm tra negative behavior bằng tài nguyên thử và identity ít quyền.
6. Lưu kết quả theo thời điểm, phiên bản artifact/config, source boundary và người thực hiện.
7. Xử lý sai khác rồi kiểm lại trước khi tăng traffic.

Không diễn giải timeout mạng là bằng chứng tuyệt đối “không exposed”: nó có thể là tạm thời, do rate limit, DNS hoặc network path của máy thử. Cần kết hợp thông tin cấu hình và khả năng kết nối từ đúng boundary.

## 15. Tương thích client, deprecation và rủi ro rollout

### 15.1. Không xóa route đang dùng mà thiếu kế hoạch

Một endpoint nguy hiểm có thể cần được đóng khẩn cấp nếu đang phá invariant cốt lõi. Nhưng với route chỉ dư thừa và chưa thấy bị lạm dụng, nên xây lộ trình:

1. Xác định contract, owner, nhóm client và tần suất sử dụng đại diện.
2. Công bố API/method thay thế và tài liệu migration thích hợp.
3. Giới hạn quyền ngay trên route cũ nếu đang quá rộng trong thời gian hỗ trợ.
4. Theo dõi traffic và lỗi của phiên bản mới/cũ bằng dữ liệu tối thiểu.
5. Ấn định thời điểm ngừng phục vụ theo chính sách sản phẩm/đối tác.
6. Xóa route tại gateway **và backend**, cập nhật rule mạng và test.
7. Kiểm tra sau sunset để bảo đảm không còn alias hoặc fallback phục hồi đường cũ.

Không dùng “compatibility” làm lý do giữ `/v0` **không có tenant authorization** vô thời hạn. Cần vá tối thiểu hoặc vô hiệu đường không đáp ứng invariant.

### 15.2. Trạng thái phiên bản hỗn hợp

Trong rolling deployment:

- Gateway mới có allowlist nhưng backend cũ còn handler DELETE.
- Một vùng triển khai cũ có gateway rule wildcard.
- Mobile client cũ gửi PUT trong khi service mới chỉ nhận PATCH.
- Worker cũ đọc queue message với schema cho phép export rộng.
- Cache còn response từ API legacy có dữ liệu dư.
- Feature flag tắt UI nhưng route vẫn được gọi trực tiếp.

Một test chỉ với “gateway mới + service mới” không chứng minh an toàn trong khoảng phiên bản hỗn hợp. Thiết kế cần ma trận hỗ trợ và thứ tự triển khai **không tạo ra cửa sổ mở quyền**.

### 15.3. Canary và rollback

Các tín hiệu cần giám sát:

- Số request vào route/method không còn được duyệt theo boundary, phiên bản và caller category.
- Các lần route bảo vệ bị gọi trực tiếp, 401/403/404/405 và kết quả audit.
- Lỗi client hợp lệ sau deprecation, timeout và retry bất thường.
- Bất thường về export, file download, webhook và cross-tenant access.
- Chênh lệch route inventory giữa runtime và hợp đồng được phê duyệt.

**Rollback chỉ an toàn khi không mở lại route hoặc quyền từng bị loại vì phá invariant.** Nếu phiên bản cũ có `DELETE /v1/orders` quá rộng, không được khôi phục nguyên trạng chỉ để giảm lỗi client. Có thể rollback từng phần chức năng, giữ rule chặn ở cả edge và service, hoặc roll forward bằng bản sửa tương thích an toàn.

## 16. Fault injection và hành vi khi hạ tầng lỗi

Giảm exposed method phải giữ hiệu lực cả khi một thành phần kiểm soát không khỏe.

| Lỗi được mô phỏng | Nguy cơ | Kết quả mong đợi |
| --- | --- | --- |
| Gateway policy file invalid | Proxy chuyển sang forward mọi route | Không publish route ngoài allowlist |
| Gateway/config reload lỗi | Một số replica dùng rule cũ | Không tạo đường mở method trái invariant |
| Identity provider timeout | Service dùng user ID từ header | Không cho thao tác riêng tư nếu thiếu identity hợp lệ |
| PDP timeout | Default `allow` để tăng availability | Không thực thi hành động nhạy cảm |
| Router đăng ký wildcard khi upgrade framework | Method lạ chuyển đến handler | Negative test phát hiện và route bị chặn |
| Storage ACL lỗi | File export chuyển thành public | Không cấp quyền rộng; cảnh báo và giới hạn rollout |
| Queue backlog/replay | Worker chạy lại job hoặc dùng grant cũ | Kiểm scope/idempotency, không tạo export trái phép |
| DNS/ingress drift | Host admin được public | Reachability test/monitoring phát hiện |
| Audit collector lỗi | Không còn dấu vết hành động admin | Hành vi theo chính sách audit bắt buộc, không tự lược bỏ kiểm soát |
| CORS config sai | Browser thấy origin/method không mong muốn | Sửa CORS nhưng không coi nó là lớp authz duy nhất |

**Fail securely** không nhất thiết có cùng mã HTTP cho mọi lỗi. Quan trọng là **thiếu quyết định đáng tin không biến thành thao tác trái quyền**; khi phù hợp có thể tạm dừng tính năng, trả lỗi có kiểm soát hoặc đưa công việc vào trạng thái chờ.

## 17. Bằng chứng và audit của một quyết định giảm exposure

### 17.1. ADR rút gọn minh họa

Một quyết định có thể được ghi:

```yaml
decision_id: API-SEC-012
title: "Reduce public routes and methods for Orders API"
status: accepted_with_conditions
owner: orders-platform
principles:
  - minimize_attack_surface
  - least_privilege
  - secure_defaults
  - defense_in_depth
  - fail_securely
invariants:
  - INV-PUBLISH
  - INV-METHOD
  - INV-AUTHZ
  - INV-TENANT
chosen_design:
  public_method_allowlist: true
  admin_host_isolated: true
  direct_service_public_access: false
  legacy_v0_sunset_required: true
verification:
  - effective_route_inventory
  - negative_method_matrix
  - cross_tenant_tests
  - gateway_failover_tests
  - mixed_version_tests
release_gates:
  - no_unapproved_public_admin_route
  - no_disallowed_method_side_effect
  - approved_legacy_migration
```

Đây là bản ghi học tập, không phải schema bắt buộc. Trong thực tế cần liên kết đến bằng chứng, phiên bản policy, commit/config, kết quả test, ngoại lệ được phê duyệt và người chịu trách nhiệm xem lại.

### 17.2. Audit nên ghi gì?

Với thao tác quan trọng, ghi đủ để phân biệt:

- Actor/tenant đã được **xác minh**, workload và boundary nhận yêu cầu.
- Host/path template/method **hiệu lực** sau normalization/override (nếu được hỗ trợ).
- Action/resource và kết quả `allow`/`deny`/`not_applicable`/`error`.
- Policy/router version, thời điểm, request/job correlation ID.
- **Outcome thực tế:** handler có chạy không, job có được tạo không, file có được cấp không?

Không ghi raw access token, cookie, body nhạy cảm hoặc ID người dùng vào metric label không cần thiết. Việc một request `DELETE` nhận 403 nhưng database vẫn thay đổi là lỗi enforcement, dù metric “tỷ lệ bị từ chối” có vẻ tốt.

### 17.3. Bằng chứng tối thiểu trước chốt quyết định

| Bằng chứng | Nội dung cần có |
| --- | --- |
| Baseline inventory | Host, path, method, route source, nhóm caller, owner |
| Desired exposure | Danh sách public/partner/internal/admin được phê duyệt |
| Effective runtime check | Reachability từ đúng boundary, version và thời điểm |
| Authorization tests | Actor/action/resource/tenant, negative tests |
| Side-effect tests | Không tạo DB write, job, object hoặc outbound ngoài quyền |
| Failure tests | Policy timeout, gateway reload, cache stale, network drift |
| Migration compatibility | Client cũ/mới, canary và sunset, trạng thái hỗn hợp |
| Monitoring and runbook | Cảnh báo route mới/denied method, cách đóng khẩn |
| Residual risk | Giới hạn ngoại lệ, owner, ngày review và chấp nhận |

## 18. Bài tập tình huống và lời giải tham khảo

### 18.1. Đề bài

Một API SaaS nhiều tenant có các đặc điểm:

1. `GET /v1/orders/{id}` kiểm quyền theo tenant; `GET /v0/orders/{id}` chỉ kiểm user đã đăng nhập.
2. Router cho phép `GET` và `DELETE` trên `/v1/orders` nhưng client chính thức chỉ cần GET.
3. Endpoint `POST /internal/reindex` nằm trong cùng public host; middleware chỉ giới hạn theo IP header.
4. Gateway có rule chỉ cho POST trên `/partner/webhook`, nhưng backend chấp nhận GET và PUT.
5. API tạo export qua `GET`, worker có quyền DB đọc mọi tenant và file nằm trên URL chia sẻ lâu hạn.
6. Nhóm phát triển chỉ ẩn các mục admin/debug trong frontend và xóa chúng khỏi Swagger.
7. Khi deploy version mới, một vùng vẫn chạy gateway wildcard cũ.
8. Khi policy engine timeout, ứng dụng dùng `allowCached || true` để “tránh downtime”.

**Yêu cầu:**

- Xác định tối thiểu sáu bề mặt exposed hoặc đường bypass.
- Viết ba security invariant có thể test.
- Lập một inventory/disposition bảng cho host/path/method.
- Đề xuất thứ tự triển khai thay đổi, bao gồm client cũ và gateway nhiều vùng.
- Chỉ ra negative tests cho method override, tenant isolation, admin route, worker/export và PDP timeout.
- Nêu điều kiện dừng rollout và phương án xử lý khi không thể rollback về version cũ an toàn.

### 18.2. Hướng phân tích

**Bề mặt đáng chú ý:**

- `/v0/orders/{id}` bỏ kiểm tenant.
- `DELETE /v1/orders` tồn tại ngoài contract nghiệp vụ.
- `/internal/reindex` reachable từ Internet.
- Method backend rộng hơn allowlist gateway, nên có nguy cơ khi tồn tại đường direct/bypass.
- `GET` export có side effect.
- Worker có credential quyền rộng, file URL tải lâu và không kiểm phạm vi đủ chặt.
- Giao diện/Swagger ẩn route nhưng handler vẫn hoạt động.
- Gateway wildcard của một vùng và fallback `allowCached || true` mở quyền khi lỗi.

**Invariant ví dụ:**

1. Chỉ host/path/method được duyệt có thể đi từ public boundary tới handler; những route/method khác không tạo side effect.
2. Mọi thao tác order và export trên dữ liệu riêng phải có actor/action/resource/tenant authorization hợp lệ, kể cả qua v0, cache, worker và file download.
3. Policy, identity hoặc route config lỗi không làm public admin/debug hoặc biến thao tác riêng tư thành allow.

**Phương án triển khai:**

1. Khoanh vùng và sửa ngay các đường phá invariant nghiêm trọng, kể cả route v0 thiếu tenant check và fallback fail-open; không chờ sunset nếu đang có lỗ hổng.
2. Lập effective route/method inventory ở tất cả vùng, host và service; khóa đường public trực tiếp tới backend.
3. Đặt explicit allowlist ở gateway và service, kiểm method override và semantics GET/HEAD/OPTIONS.
4. Tách admin/reindex sang boundary quản trị với workload/user authorization, loại debug route khỏi production.
5. Thay GET export bằng POST tạo job có authorization và idempotency; worker dùng grant/scope và storage riêng tư.
6. Cập nhật contract client, theo dõi usage v0, có kế hoạch sunset và test phiên bản hỗn hợp.
7. Kiểm chứng reachability và negative side effects trước canary, giám sát bất thường theo vùng; không tăng traffic khi một vùng còn wildcard.
8. Chỉ thu hồi legacy sau khi xác minh không còn phụ thuộc hợp lệ và không còn bypass.

**Điều kiện dừng:** phát hiện đường admin/debug public, DELETE không thuộc contract vẫn thực thi, truy cập dữ liệu chéo tenant, export khi PDP timeout, hoặc vùng gateway cũ cho truy cập ngoài allowlist. Nếu code cũ không đáp ứng invariant, không rollback nguyên trạng; tắt chức năng rủi ro hoặc roll forward bằng bản sửa bảo vệ.

### 18.3. Bài học rút ra

Không phải “ít endpoint hơn” luôn là kết quả tốt. Thành công được đo bằng **khả năng không thể thực thi hành động trái quyền qua mọi đường**, cùng với khả năng vận hành và tương thích trong phạm vi đã chấp nhận. Chỉ khi negative tests và kiểm chứng runtime đạt, việc đóng route mới mang lại mức giảm bề mặt tấn công có thể tin cậy.

## 19. Checklist review trước triển khai

- [ ] Có inventory host, listener, path, method, version, caller, dữ liệu, side effect và owner.
- [ ] Đối chiếu OpenAPI/router/gateway/mesh/network với runtime reachability ở từng vùng/môi trường.
- [ ] Chỉ public route/method có nhu cầu và được phê duyệt; internal/admin/debug/metrics/docs được phân loại riêng.
- [ ] Public router/gateway mặc định deny khi thiếu route/method policy; route mới không tự public.
- [ ] Framework alias, wildcard, rewrite, version cũ, trailing slash, method override và direct service path đã được đánh giá.
- [ ] Method thực tế phù hợp ý nghĩa nghiệp vụ; GET/HEAD không tạo side effect nhạy cảm ngoài hợp đồng.
- [ ] OPTIONS/CORS preflight được xử lý đúng nhưng không được coi là thay thế authorization.
- [ ] Không chỉ giấu endpoint trong frontend/Swagger hoặc dựa vào tên path chứa `internal`.
- [ ] Mọi thao tác riêng tư xác minh workload/actor, action, resource, tenant và trạng thái tại điểm thực thi.
- [ ] Service và data/storage layer giới hạn quyền khi một lớp edge bị bypass.
- [ ] GraphQL, gRPC, WebSocket và webhook được đánh giá theo method/operation thực sự chứ không chỉ URL.
- [ ] Endpoint tải file, export worker, cache và queue không tạo đường đọc dữ liệu ngoài quyền.
- [ ] Route/method bị cấm được thử từ public/partner/internal boundary với identity thích hợp.
- [ ] Negative tests xác nhận không có side effect khi request bị từ chối, không chỉ status 4xx.
- [ ] Fault injection cho gateway config, identity/PDP, cache và storage không tạo fallback allow.
- [ ] Có kế hoạch deprecation, owner, client migration và thời hạn sunset cho API legacy.
- [ ] Contract tests bao phủ phiên bản gateway/service cũ–mới, canary và nhiều vùng triển khai.
- [ ] Rollback không khôi phục route/method đã loại vì phá security invariant.
- [ ] Có audit và cảnh báo về route/method mới, truy cập bị chặn và sự kiện nhạy cảm nhưng không lộ token/PII.
- [ ] Quyết định kiến trúc, bằng chứng, ngoại lệ, rủi ro còn lại và người phê duyệt đã được ghi nhận.

## 20. Kết luận

**Giảm endpoint và method exposed** là một quyết định kiến trúc nhằm thu hẹp **những khả năng có thể tiếp cận và thao tác thực sự**, không phải đơn thuần xóa URL khỏi tài liệu hay giấu nút trên giao diện. Một API an toàn cần chỉ publish đúng host/path/method cần thiết, kiểm soát method hiệu lực, từ chối các thao tác chưa được cấp quyền và bảo vệ cả đường gọi trực tiếp, cache, queue, worker, storage lẫn các phiên bản cũ.

Trong *Secure Design Principles*, cách thực hành bền vững là bắt đầu bằng **trust boundary và security invariant**, lập inventory theo cấu hình lẫn runtime, chọn loại bỏ/giới hạn/thay thế có lý do, thực thi **least privilege, deny by default, defense in depth và fail securely**, rồi kiểm bằng ma trận negative tests, side-effect tests, fault injection và rollout có guardrails. Khi quá trình đó được xác minh và ghi nhận, hệ thống vừa giảm attack surface vừa duy trì những khả năng nghiệp vụ thật sự cần thiết.

