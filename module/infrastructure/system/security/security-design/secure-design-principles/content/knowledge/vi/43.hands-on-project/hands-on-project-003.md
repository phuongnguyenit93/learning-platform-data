# Chọn principles cho từng boundary

> **Chương:** Thực hành tổng hợp  
> **Mô-đun:** SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES  
> **Mục tiêu:** Vận dụng đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi theo hướng bảo vệ hệ thống; xác định ranh giới tin cậy, giảm bề mặt tấn công và đánh giá quyết định kiến trúc trước khi triển khai.

## 1. Đề bài: biến nguyên tắc bảo mật thành quyết định kiến trúc

Trong thiết kế hệ thống, những câu như "áp dụng least privilege", "mã hóa kết nối" hoặc "defense in depth" thường đúng nhưng chưa đủ để kiểm chứng. Người review cần biết **nguyên tắc nào bảo vệ ranh giới nào, chống tình huống nào, được thực thi ở đâu và kiểm tra bằng bằng chứng gì**.

Bài thực hành này đặt người học vào vai kiến trúc sư bảo mật của một nền tảng học trực tuyến nhiều trường. Nhiệm vụ là chọn **secure design principles** cho từng **trust boundary** (ranh giới tin cậy), ưu tiên nguyên tắc có cơ sở theo tài sản và mối đe dọa, rồi chuyển chúng thành kiểm soát và kiểm thử.

**Trust boundary** là vị trí dữ liệu, lệnh hoặc quyền điều khiển chuyển giữa những miền có mức độ tin cậy, thẩm quyền hoặc người quản trị khác nhau. Boundary không chỉ là firewall giữa Internet và server: nó còn là ranh giới giữa người học và giảng viên, giữa hai tenant, giữa API và database, giữa service với broker, giữa CI pipeline và production, giữa secret manager với workload.

Một nguyên tắc có thể dùng ở nhiều ranh giới; ngược lại, **không phải mỗi boundary đều cần mọi nguyên tắc với cùng mức độ**. Cần lựa chọn có lý do thay vì dán nhãn bảo mật một cách hình thức.

### Năng lực sau bài

Người học có thể:

1. Vẽ sơ đồ luồng dữ liệu thể hiện mọi trust boundary quan trọng.
2. Liệt kê asset, actor, data classification và thao tác nhạy cảm qua từng boundary.
3. Xác định attacker capability và giả thuyết vi phạm bất biến tại boundary.
4. Chọn nguyên tắc thiết kế an toàn theo rủi ro và khả năng thực thi.
5. Phân biệt **principle**, **control**, **policy**, **implementation** và **evidence**.
6. Thiết kế kiểm soát ở đúng điểm tác động, không dựa hoàn toàn vào perimeter.
7. Viết negative tests, fault tests và tiêu chí nghiệm thu trước release.
8. Trình bày và bảo vệ quyết định kiến trúc trong một design review có thể kiểm tra lại.

## 2. Cấu trúc bài thực hành và đầu ra

Bài học là một **workshop end-to-end** gồm các pha:

| Pha | Câu hỏi trung tâm | Đầu ra |
|---|---|---|
| 0. Đặt giả định | Hệ thống phục vụ ai, tài sản nào quan trọng? | Context + scope |
| 1. Map boundary | Dữ liệu/điều khiển vượt ranh giới ở đâu? | DFD + boundary inventory |
| 2. Threat & invariant | Điều gì không được xảy ra, attacker làm được gì? | Threat hypotheses + invariants |
| 3. Select principle | Nguyên tắc nào giải quyết rủi ro và vì sao? | Principle–boundary matrix |
| 4. Design control | Thực thi ở gateway, service, DB, IAM, queue... thế nào? | Control contracts |
| 5. Verify | Làm sao chứng minh đường hợp lệ chạy và đường vượt quyền bị chặn? | ALLOW/DENY tests + fault injection |
| 6. Review & prioritize | Thiếu gì, triển khai ra sao, ai sở hữu? | ADR, findings, rollout plan |

Đầu ra cuối cùng nên gồm **một sơ đồ kiến trúc có boundary ID**, **một ma trận nguyên tắc**, **một tập kiểm thử bảo mật** và **một quyết định review**. Một ô ma trận không được chấp nhận chỉ vì ghi "HTTPS" hoặc "có JWT"; cần giải thích nó giải quyết điều gì và có thể bị đi vòng ở đâu.

### Giới hạn thao tác thực hành

Thực hành trên môi trường được phép với tài khoản, tenant, secret và dữ liệu giả. Các kịch bản sai quyền, replay hoặc lỗi mạng cần được mô phỏng bằng fixture và fault injection có kiểm soát. Không dùng dữ liệu thật của trường khác, không thử truy cập hệ thống ngoài phạm vi được cấp quyền.

## 3. Hệ thống mẫu: nền tảng học trực tuyến nhiều tenant

Giả sử ứng dụng `LearningHub` phục vụ trường `school-a` và `school-b`. Các chức năng chính:

- Học viên đăng nhập, xem khóa học đã mua, nộp bài và tải tài liệu.
- Giảng viên chấm bài, công bố điểm, xem dữ liệu lớp mình phụ trách.
- Quản trị viên trường quản lý thành viên và phân quyền trong tenant của mình.
- Nhà cung cấp thanh toán gửi webhook; sau thanh toán hợp lệ, hệ thống cấp quyền học.
- Bộ phận hỗ trợ xử lý khôi phục tài khoản và ngoại lệ nghiệp vụ.
- Reporting Worker tổng hợp số liệu cho từng trường.
- CI/CD triển khai service và migration database vào production.

### Thành phần triển khai

| Thành phần | Vai trò | Tài nguyên nhạy cảm |
|---|---|---|
| Browser/mobile | Client dưới quyền người dùng cuối | Session, access token, dữ liệu được trả về |
| API Gateway | Ingress công khai, TLS, xác thực sơ bộ, quota | Token, định tuyến, headers tin cậy |
| Identity Provider | Phát và xác thực danh tính theo hợp đồng | Signing keys, user identity, MFA |
| Course API | Đọc khóa học và tài liệu | Course metadata, entitlement, file authorization |
| Enrollment Service | Quản lý ghi danh | Enrollment state, tenant, order reference |
| Payment Webhook Adapter | Tiếp nhận và xác minh webhook | Webhook signing secret, payment events |
| Event Broker | Chuyển message giữa service | Topic ACL, event payload |
| Enrollment Consumer | Áp trạng thái thanh toán vào ghi danh | Enrollment DB, inbox/dedupe |
| PostgreSQL | Lưu nghiệp vụ multi-tenant | Bản ghi người học, quyền và dữ liệu thanh toán |
| Object Storage/CDN | Phân phối bài giảng/tệp | Private objects và signed URLs |
| Secret Manager/KMS | Quản lý secret và quyền ký/giải mã | Workload credentials và khóa |
| Reporting Worker | Tạo báo cáo | Projection theo tenant |
| Admin/Support Console | Hành động quản trị được kiểm soát | Quyền user, account recovery, exceptions |
| CI/CD Pipeline | Build, deploy, schema migration | Artifact trust, deploy identity, DB migration role |

### Quy tắc nghiệp vụ mẫu

Một enrollment chỉ được kích hoạt khi có thanh toán đã được xác minh và khớp **order + tenant + student**, hoặc có một quy trình miễn học phí được phê duyệt riêng. Học viên thuộc `school-a` không được đọc dữ liệu riêng `school-b`. Giảng viên chỉ được sửa điểm cho lớp mình có quyền phụ trách. Các đường admin, batch và consumer không được bỏ qua những bất biến này.

## 4. Sơ đồ Data Flow Diagram có trust boundaries

```mermaid
flowchart LR
  U["Browser / Mobile"] -->|B1 HTTPS| G["API Gateway"]
  G -->|B2 authenticated context| A["Course / Enrollment APIs"]
  I["Identity Provider"] -->|B3 tokens / JWKS| G
  A -->|B4 SQL| D[("PostgreSQL")]
  A -->|B5 signed URL / metadata| O[("Object Storage")]
  P["Payment Provider"] -->|B6 webhook| W["Webhook Adapter"]
  W -->|B7 internal event| Q[("Message Broker")]
  Q -->|B8 delivery| C["Enrollment Consumer"]
  C -->|B4 SQL| D
  R["Reporting Worker"] -->|B9 read-only projection| D
  S["Support Console"] -->|B10 admin operation| A
  M["Secret Manager / KMS"] -->|B11 scoped secrets / operations| A
  M -->|B11 scoped secrets / operations| W
  CI["CI/CD pipeline"] -->|B12 deployment| K["Runtime / Cluster"]
  K --> A
  K --> W
  K --> C
```

Sơ đồ mô tả **luồng chính**, không thay asset inventory. Boundary giữa hai tenant nằm **bên trong** API, DB, storage, cache và report, dù không có đường mạng riêng trên hình. Ranh giới lưu lượng outbound từ service tới external URL hoặc metadata service cũng cần rà soát dù không vẽ đầy đủ.

### Cách đọc boundary ID

- **B1:** thiết bị người dùng và Internet → public gateway.
- **B2:** gateway → service backend, bao gồm nguy cơ gọi trực tiếp và giả header.
- **B3:** hệ thống nhận token/chứng cứ danh tính từ IdP.
- **B4:** workload → database, đồng thời ranh giới tenant/owner bên trong dữ liệu.
- **B5:** API → object storage/CDN và quyền tải private content.
- **B6:** payment provider → webhook endpoint.
- **B7–B8:** adapter/broker/consumer và quyền phát–xử lý sự kiện.
- **B9:** reporting workload → projection/data warehouse.
- **B10:** support/admin → nghiệp vụ đặc quyền.
- **B11:** workload → secret manager và các thao tác với khóa.
- **B12:** CI/CD, artifact và runtime production.

Một bài làm đạt yêu cầu phải đưa ra ít nhất một **tình huống vượt quyền** và một **kiểm soát có thể xác minh** cho mỗi boundary được phân tích.

## 5. Từ trust boundary tới security invariant

Trước khi chọn nguyên tắc, hãy viết một mệnh đề có thể kiểm chứng về điều không được phép xảy ra.

| Boundary | Invariant tối thiểu |
|---|---|
| B1 | Request không có chứng cứ danh tính phù hợp không thực hiện được thao tác private |
| B2 | Caller không thể tự đặt danh tính/tenant đáng tin bằng header giả hoặc đường gọi nội bộ |
| B3 | Token không đúng issuer, audience, signature, thời hạn hoặc trạng thái thu hồi không được chấp nhận ngoài policy |
| B4 | Một service account không đọc/sửa object ngoài nhiệm vụ và tenant ngoài quyền |
| B5 | Tệp private chỉ được tải qua quyền đã xác minh; URL và cache không làm lộ sang tenant khác |
| B6 | Webhook chưa xác minh authenticity/freshness không làm thay trạng thái thanh toán |
| B7–B8 | Producer/consumer không có quyền không được tạo enrollment; message trùng không nhân đôi tác động |
| B9 | Reporting chỉ đọc dữ liệu được duyệt, không dùng credential ghi hoặc xem PII ngoài scope |
| B10 | Thao tác thay quyền/MFA/miễn phí chỉ do actor đủ quyền với quy trình và audit thích hợp |
| B11 | Workload A không lấy hoặc sử dụng key/secret của workload B ngoài quyền |
| B12 | Job CI không đáng tin không thể dùng quyền deploy production hoặc thay policy runtime |

Một invariant dạng "dữ liệu phải an toàn" không đủ. "User tenant A không được tạo bản ghi điểm cho lớp tenant B qua bất cứ đường API, import hay admin nào" có thể chuyển thành test và review.

### Ba chiều cần xác định

- **Confidentiality:** ai có thể đọc nội dung hoặc metadata?
- **Integrity:** ai có thể thay dữ liệu, quyền, trạng thái hoặc policy?
- **Availability:** ai có thể làm cạn tài nguyên chung hoặc gây lỗi lan truyền?

Tùy boundary, một chiều có thể được ưu tiên. Ví dụ quyền hoàn tiền đòi hỏi integrity rất cao; một báo cáo có số liệu cá nhân cần confidentiality; ingress công khai cần cả giới hạn tài nguyên.

## 6. Bộ nguyên tắc dùng trong bài

Đây là bộ nguyên tắc thao tác, không phải danh sách tiêu chuẩn duy nhất. Có thể có tên gọi khác nhau trong tài liệu chuyên môn; người học cần diễn giải đúng hành vi.

| Mã | Principle | Câu hỏi thực hành |
|---|---|---|
| P1 | **Least privilege** | Principal có quyền nhỏ nhất cần cho hành động này chưa? |
| P2 | **Secure defaults / deny by default** | Thiếu policy/context thì có tự trở thành ALLOW không? |
| P3 | **Complete mediation** | Mọi lần truy cập và mọi đường tới tác động có được kiểm tra quyền phù hợp? |
| P4 | **Defense in depth** | Nếu một lớp lỗi, lớp độc lập khác có giảm được thiệt hại? |
| P5 | **Fail securely** | Timeout, malformed input hoặc dependency lỗi có cấp quyền mới không? |
| P6 | **Separation of duties** | Người tạo yêu cầu có tự phê duyệt hành động nhạy cảm không? |
| P7 | **Minimize attack surface** | Có cổng, route, quyền, dữ liệu hoặc tính năng không cần thiết? |
| P8 | **Trust-boundary validation** | Dữ liệu/chứng cứ qua boundary có được xác thực, kiểm tra integrity và semantics? |
| P9 | **Compartmentalization / isolation** | Nếu một tenant/workload bị chiếm, phần còn lại có được cô lập? |
| P10 | **Simplicity / least common mechanism** | Shared component có tạo bypass hoặc phức tạp không cần thiết? |
| P11 | **Accountability and auditability** | Có gắn được hành động với identity và quyết định đáng tin không? |
| P12 | **Secure lifecycle / revocation** | Quyền/token/secret thay đổi hoặc thu hồi có được thực thi đúng hạn? |

Các nguyên tắc có thể đồng thời áp dụng. Ví dụ B4 có thể chọn **P1 + P3 + P9** là chính, **P4 + P5 + P11** là bổ trợ. Không nên ghi tất cả P1–P12 vào mọi ô mà không chứng minh tác dụng.

## 7. Phân biệt principle, control, implementation và evidence

Đây là phần quan trọng nhất khi viết tài liệu quyết định.

| Cấp độ | Ví dụ ở boundary service → DB |
|---|---|
| **Threat** | Nếu Enrollment Service bị chiếm, attacker sửa bảng `payment` |
| **Invariant** | Enrollment runtime không có quyền ghi dữ liệu thanh toán |
| **Principle** | P1 least privilege, P9 compartmentalization |
| **Control** | Tài khoản DB riêng, chỉ `SELECT/INSERT/UPDATE` trên object cần thiết |
| **Implementation** | Role `enrollment_runtime` không phải owner, grants hẹp, không có `BYPASSRLS` |
| **Test** | Dùng đúng runtime credential thử `UPDATE payment.transactions` |
| **Evidence** | `permission denied` và trạng thái DB không đổi; role metadata/version |
| **Residual risk** | Runtime vẫn có thể đọc mọi row trong bảng được grant nếu thiếu row isolation |

Phát biểu "chọn defense in depth vì đã dùng TLS" là chưa chính xác: TLS bảo vệ kết nối, không chứng minh tầng dữ liệu độc lập hay authorization. Cần xác định lớp kiểm soát thứ hai có năng lực độc lập chống cùng một kịch bản.

### Mẫu phát biểu tốt

> Tại B4, khi tài khoản Enrollment Service bị chiếm, attacker không được thay bảng payment. Chọn **P1** và **P9** vì phân tách quyền theo service giới hạn blast radius; thực thi bằng DB roles không có membership owner, chỉ grant trên schema enrollment. Dùng identity runtime thử truy vấn ghi vào bảng payment phải bị database từ chối. Rủi ro còn lại là lỗi tenant authorization trong những bảng enrollment được phép truy cập; cần P3 và kiểm soát row/resource.

## 8. Cách quyết định nguyên tắc nào là chính

Không nên lựa chọn theo độ phổ biến. Dùng năm tiêu chí:

1. **Tác động:** Khi invariant bị phá, có mất tiền, lộ dữ liệu, chiếm quyền hoặc gián đoạn nhiều tenant không?
2. **Attacker capability:** Người dùng hợp lệ, producer ít quyền, workload bị chiếm hay operator có thể đi vào boundary?
3. **Điểm thực thi:** Kiểm soát có khả năng chặn trước side effect tại boundary này không?
4. **Độc lập:** Nếu một kiểm soát hỏng, cơ chế còn lại có thật sự tiếp tục bảo vệ?
5. **Vận hành:** Có thể triển khai, kiểm thử, rotate, audit và rollback mà không mở bypass không?

### Quy tắc ưu tiên thực hành

- **Thiếu quyền hoặc danh tính chưa chứng minh:** ưu tiên P2, P3, P8.
- **Credential/service bị chiếm:** ưu tiên P1, P7, P9.
- **Dữ liệu từ vùng không tin cậy:** ưu tiên P8, P3 và validation theo semantics.
- **Lỗi, timeout, retry:** ưu tiên P5, P12 và kiểm soát idempotency.
- **Quyền quản trị đặc biệt:** ưu tiên P1, P6, P11.
- **Khả năng mở rộng/phụ thuộc chung:** cân nhắc P9, P10, P4 và quota/bulkhead.
- **Nhiều đường vào tới một side effect:** P3 đặt tại chỗ không thể bị bỏ qua.

Một boundary có thể cần thêm kiểm soát ngoài bộ nguyên tắc liệt kê. Đó không phải lỗi nếu lý do và bài test được diễn giải rõ.

## 9. Mẫu thẻ boundary để người học điền

Sử dụng mẫu cho **từng boundary**, không gộp nhiều đường có attacker model khác nhau vào một thẻ.

```yaml
boundary_id: B4
source: enrollment-service
destination: postgres/enrollment-schema
assets:
  - tenant_enrollment
  - business_state
actions:
  - SELECT
  - INSERT
  - UPDATE
trust_assumption:
  - "workload identity đã được xác minh"
attacker_capability:
  - "workload có thể bị chiếm"
invariant:
  - "runtime không có quyền payment DDL/DML ngoài nghiệp vụ"
principles:
  primary:
    - P1
    - P9
  supporting:
    - P3
    - P5
controls:
  - "dedicated DB role không là owner"
  - "resource/tenant authorization tại service"
  - "row isolation theo threat model"
negative_tests:
  - "runtime UPDATE payment => DENY"
  - "tenant A đọc B => DENY"
evidence:
  - "DB role effective privileges"
  - "DB state before/after"
owner: "Enrollment team"
status: "proposed"
```

Các trường là ví dụ cho tài liệu review, **không phải schema chuẩn**. Giá trị `status: proposed` trong mẫu chỉ nói về thẻ review; nó không liên quan trạng thái YAML bài học.

## 10. Boundary B1: Internet và client → API Gateway

### Tài sản và khả năng attacker

Client kiểm soát URL, method, query, header, body, số lượng request và thời điểm. Không tin dữ liệu do client khai về role, tenant, loại thiết bị hoặc kết quả kiểm tra UI.

### Chọn principles

- **P2 secure default:** route mới mặc định yêu cầu chính sách xác thực, không vô tình public.
- **P8 boundary validation:** giới hạn kích thước, schema, HTTP method, content type và credential verification.
- **P7 reduce attack surface:** chỉ mở route/port cần thiết, tắt debug endpoint và proxy method override không được phê duyệt.
- **P5 fail securely:** auth dependency lỗi không biến request thành authenticated.
- **P4 defense in depth:** backend còn kiểm tra quyền cụ thể, không tin gateway là lớp duy nhất.

### Control contract

Gateway có thể xác minh token, kiểm tra TLS, giới hạn rate/body và xóa header danh tính không tin cậy. Backend phải phân biệt **đã xác thực** với **được phép trên tài nguyên**.

Một nguy cơ: gateway kiểm tra JWT nhưng service chỉ nhìn `X-User-ID`. Nếu có ingress phụ đi thẳng backend hoặc client đưa header trùng, identity có thể bị giả mạo.

### Test

- Thiếu token, token sai chữ ký/sai audience/hết hạn: DENY.
- Gửi `X-User-ID` và `X-Tenant-ID` tự khai: không được tăng quyền.
- Gọi route nhạy cảm qua ingress phụ hoặc internal DNS: service vẫn xác minh đủ control hoặc bị chặn.
- Payload quá lớn/JSON sai: bị giới hạn trước side effect.
- IdP không khả dụng: không tự cấp quyền; endpoint public hợp lệ có thể tiếp tục theo policy.

## 11. Boundary B2: Gateway → backend service

### Tại sao đây vẫn là trust boundary?

Cả gateway lẫn service có thể nằm trong cùng Kubernetes cluster, nhưng backend không nên coi mọi request trên mạng nội bộ là có quyền. Một pod bị chiếm, ingress cấu hình sai hoặc shared network có thể gửi request trực tiếp.

### Nguyên tắc chọn

**P3 complete mediation** yêu cầu backend kiểm tra quyền theo operation/resource. **P1** giới hạn caller workload được gọi method nào. **P9** dùng mTLS/workload identity và network segmentation để giảm lateral movement. **P8** đảm bảo delegated end-user context có nguồn và audience đáng tin.

### Ngữ cảnh danh tính cần phân biệt

- **Workload principal:** service nào đang thực hiện RPC?
- **End-user actor:** service đang làm thay ai, có bằng chứng ủy quyền không?
- **Action:** read, update, refund, grant, delete...?
- **Resource:** đối tượng thật, owner và tenant?
- **Delegation:** token có audience/scope và thời hạn phù hợp không?

mTLS chứng minh identity của workload theo trust root đã chọn, **không tự chứng minh** user có quyền sửa điểm hoặc hoàn tiền.

### Test

Một `reporting-worker` với workload identity hợp lệ nhưng thiếu quyền `enrollment:activate` gọi endpoint nội bộ phải bị từ chối, dù nó có kết nối mạng. Kiểm tra lại việc token dành cho Course API bị từ chối ở Payment API nếu không có cơ chế delegation hợp lệ.

## 12. Boundary B3: Identity Provider → verifier và policy

### Tài sản

Access token, issuer configuration, signing keys, session, refresh flow và quyết định xác thực. Một JWT có chữ ký hợp lệ vẫn có thể không đúng audience hoặc loại token cho API này.

### Chọn principles

- **P8:** verify issuer, audience, signature, expiry, not-before, token type và scope theo hợp đồng.
- **P2:** token không đáp ứng yêu cầu thì DENY.
- **P12:** rotation signing key và thu hồi quyền/token theo giới hạn hiệu lực đã đặt.
- **P5:** JWKS/IdP timeout không chuyển thành chấp nhận token tùy ý.
- **P7:** giảm số issuer/trust root và thuật toán được cho phép.

### Kiểm tra cụ thể

| Tình huống | Kết quả |
|---|---|
| Token đúng cho Course API | Xác thực, sau đó vẫn phải authorization |
| Token sai audience nhưng chữ ký hợp lệ | DENY |
| Token không đúng issuer | DENY |
| Token hết hạn hoặc không phù hợp thời điểm | DENY |
| Header tự chọn key URL không nằm trong trust policy | DENY |
| Key rotation trong cửa sổ được duyệt | Token hợp lệ theo policy vẫn hoạt động |
| Không tải được JWKS mới | Không tự trust key chưa biết; cache đã xác minh chỉ theo policy |

Không cần dán JWT thật vào bằng chứng test. Dùng token giả trong sandbox và lưu assertion về decision cùng metadata an toàn.

## 13. Boundary B4: Service → database

Đây là boundary quyết định phạm vi tác động khi code hoặc credential runtime bị chiếm.

### Chọn principles

- **P1:** mỗi service dùng DB account riêng với quyền object cần thiết.
- **P9:** tách schema/projection, RLS hoặc database theo mức độ isolation mong muốn.
- **P3:** authorization theo user/tenant/resource tại service và/hoặc data layer.
- **P4:** parameterized queries + grants + constraints/transaction.
- **P5:** permission denied, thiếu policy hoặc DB timeout không trở thành quyền admin tạm thời.

### Phân biệt account privilege và row authorization

Một account `enrollment_runtime` có `SELECT` trên bảng `enrollments` có thể đọc nhiều row nếu không có giới hạn row phù hợp. Quyền SQL theo table **không thay thế** quyền owner/tenant trong nghiệp vụ.

```sql
-- Minh họa cách phân quyền theo object; chạy bởi owner/admin đã duyệt.
GRANT USAGE ON SCHEMA enrollment TO enrollment_runtime;
GRANT SELECT ON TABLE enrollment.enrollments TO enrollment_runtime;
GRANT UPDATE (status, updated_at)
  ON enrollment.enrollments TO enrollment_runtime;

-- Không cấp membership schema owner/migration role cho runtime.
-- Không dùng GRANT ALL ON ALL TABLES để sửa lỗi permission.
```

Phải rà soát quyền `PUBLIC`, role membership, owner, default privileges, view/function `SECURITY DEFINER`, `BYPASSRLS` và proxy backend role. Nếu RLS dựa vào custom session variable `app.tenant_id`, cần hiểu rằng account có quyền chạy SQL tùy ý có thể tự đặt biến đó; không coi một biến do app đặt là bằng chứng chống compromise.

### Test

- Runtime có thể đọc/ghi đúng dữ liệu hợp lệ.
- Runtime `UPDATE payment.transactions` hoặc `DROP TABLE` phải bị DB từ chối.
- User tenant A không sửa được enrollment tenant B qua API/import.
- Migration role không nằm trong runtime pod; CI không trao owner quyền cho application.
- Connection reuse A/B, transaction rollback và RLS context không rò sang request khác.

## 14. Boundary giữa tenant A và tenant B

Boundary giữa hai trường học là **ranh giới logic** nằm trong nhiều thành phần, không nhất thiết có cổng mạng riêng.

### Nguyên tắc chọn

- **P9 compartmentalization:** dữ liệu và credential theo tenant/workload được tách theo mức rủi ro.
- **P3 complete mediation:** từng request xem/sửa/export/search kiểm tra ownership và quyền chia sẻ.
- **P2 secure defaults:** record thiếu `tenant_id`/`visibility` không tự public.
- **P4 defense in depth:** app authz + truy vấn có scope + RLS/constraint khi phù hợp.
- **P11 auditability:** mọi hành động đặc quyền qua tenant có record có thể điều tra.

### Bypass thường bị quên

- List/search endpoint có filter tenant do client đưa.
- Export CSV hoặc báo cáo batch.
- Cache key chỉ chứa `documentId`, không chứa tenant/context khi cần.
- Object storage URL đoán được hoặc signed URL được cấp sai quyền.
- Queue event chỉ tin `tenantId` trong body.
- Support console có quyền chung bỏ kiểm tra tenant.
- View SQL tổng hợp không giới hạn tenant/nhóm dữ liệu.

### Test

Dùng hai tenant giả với canary riêng. Với principal A, thử đọc và sửa ID thuộc B qua REST, export, cache, event và admin; xác minh **không có dữ liệu B trong response hoặc artifact** và **không có side effect trên B**.

## 15. Boundary B5: Service → Object Storage/CDN

Một API có thể kiểm tra quyền rất kỹ nhưng vẫn để object storage public hoặc signed URL có scope quá rộng. Đây là ví dụ **kiểm soát phải đặt trên mọi đường tới asset**, không chỉ đường chính.

### Chọn principles

- **P3:** quyền tải file phải được xét theo object/resource trước khi cấp URL.
- **P1:** workload chỉ có quyền bucket/prefix và operation cần thiết.
- **P2:** object mới private theo mặc định, trừ khi có quy trình publish công khai.
- **P7:** không công bố listing/public ACL vô tình.
- **P12:** signed URL có expiry và policy thu hồi/giới hạn phù hợp.
- **P4:** storage IAM + application authorization + audit.

### Control contract

API chỉ cấp URL cho object thuộc scope đã được xác minh. Đường storage trực tiếp phải có policy độc lập (private bucket/object, signed URL hoặc access mediation). Cache/CDN phải phân biệt nội dung public với private và tránh trả dữ liệu B cho user A.

### Test

1. A xin signed URL của file B: DENY.
2. A thử object key của B trực tiếp: storage DENY.
3. URL đã hết hạn không dùng được sau thời hạn.
4. Cache/CDN được làm nóng bằng dữ liệu B rồi gọi bằng A: không nhận nội dung B.
5. Client hủy request sau khi API cấp URL: xác minh hợp đồng TTL/revocation và phân loại rủi ro.
6. Workload reporting không được liệt kê/download toàn bộ private bucket chỉ để đọc một báo cáo.

## 16. Boundary B6: Payment Provider → Webhook

Webhook đến từ Internet, dù payload trông giống event hợp lệ. Kẻ tấn công có thể gửi request giả, thay body, phát lại message cũ hoặc gây timeout.

### Nguyên tắc chọn

- **P8 validation at trust boundary:** kiểm tra chữ ký/MAC theo provider, raw payload, timestamp, event ID và schema.
- **P2:** thiếu/không xác minh được chứng cứ thì không cấp quyền học.
- **P5:** KMS/secret/verifier lỗi không bỏ bước signature verification.
- **P3:** trước khi commit enrollment, đối chiếu order, tenant, payment state theo nguồn thẩm quyền.
- **P12:** webhook key rotation và event replay window có kiểm soát.
- **P1:** adapter chỉ có quyền publish event đã xác minh, không có quyền hoàn tiền.

### Tình huống nguy hiểm

```text
POST /webhooks/payment
  body: { eventType: "payment.settled", tenantId: "school-a" }

Handler:
  if (signatureVerifierTimeout) continue;
  broker.publish("payment.settled", body);
```

Ở ví dụ này, **fail-open** biến lỗi verifier thành khả năng tạo event có hậu quả tài chính. Cách xử lý an toàn là từ chối hoặc quarantine message chưa verify theo hợp đồng provider, retry có giới hạn và không tạo side effect.

### Test

- Chữ ký sai/timestamp ngoài cửa sổ: DENY.
- Event ID lặp hoặc cùng event đến nhiều lần: không kích hoạt nhiều lần.
- Payment hợp lệ nhưng order/tenant sai: không cấp quyền.
- Secret rotation trong cửa sổ hợp lệ: dùng key version đúng, không chấp nhận key đã revoke sau hạn.
- Adapter bị chiếm không tự có `refund` scope.

## 17. Boundary B7–B8: Broker → Consumer → Database

Broker thường tạo **một đường tới side effect không qua gateway**. Tài khoản có quyền publish vào topic chưa chắc có quyền kích hoạt enrollment.

### Nguyên tắc chọn

- **P1:** ACL topic và permission theo producer/consumer, event type khi có cơ chế.
- **P8:** envelope xác thực nguồn, schema/version, tenant/resource context.
- **P3:** consumer tái kiểm tra invariant nghiệp vụ trước khi ghi DB.
- **P5:** lỗi policy/payment không tự chấp nhận event.
- **P4:** broker ACL + consumer authorization + DB transaction.
- **P11:** trace event ID, producer identity, decision và operation ID.
- **P12:** idempotency/replay handling và retry policy.

### Luồng mong muốn

```mermaid
sequenceDiagram
    participant W as Webhook adapter
    participant Q as Broker
    participant C as Consumer
    participant P as Payment state
    participant D as DB
    W->>W: Verify signature/freshness
    W->>Q: Authenticated event envelope
    Q->>C: Deliver (may be duplicate)
    C->>C: Verify producer, schema, tenant
    C->>P: Check settled payment
    P-->>C: Verified status
    C->>D: Atomic dedupe + invariant + state
    D-->>C: Committed / no-op
    C-->>Q: ACK after safe processing
```

Đây là thiết kế minh họa: event envelope cần được tạo bằng kênh tin cậy hoặc có cơ chế integrity/authenticity phù hợp. Một chữ ký "gateway verified" không chứng minh trạng thái nghiệp vụ nếu producer khác cũng có thể phát sự kiện cùng loại.

### Test

- Producer ít quyền gửi `payment.settled` trái phép: bị chặn hoặc không gây tác động.
- Event B chứa `tenantId=A` giả: consumer không tin payload đơn thuần.
- Retry, DLQ requeue và duplicate delivery: không cấp quyền trùng.
- Consumer crash trước/ sau DB commit: idempotent, không lặp side effect.
- Out-of-order event `payment.refunded` sau `payment.settled`: business state machine xử lý nhất quán.

## 18. Boundary B9: Reporting Worker → dữ liệu theo tenant

Reporting thường là workload ít ràng buộc tương tác nhưng lại có nguy cơ đọc dữ liệu diện rộng. Nó có thể chạy theo lịch nên dễ lọt khỏi kiểm thử HTTP thông thường.

### Nguyên tắc chọn

- **P1:** account read-only trên view/projection đã được duyệt.
- **P9:** tách schema/bucket/report dataset và quyền theo tenant.
- **P7:** không cho phép arbitrary SQL hoặc export toàn bảng khi không cần.
- **P3:** người yêu cầu report và phạm vi tenant được kiểm tra trước tạo job và tại execution khi cần.
- **P11:** audit quyền yêu cầu, kết quả xuất, thời điểm tải.
- **P5:** policy lỗi không đổi sang query không giới hạn tenant.

### Những quyết định cần ghi rõ

- Ai được tạo report cross-tenant và bằng chứng phê duyệt nào?
- Dữ liệu đã tổng hợp có thể tiết lộ người dùng do nhóm quá nhỏ không?
- Tệp report nằm ở bucket riêng hay dùng chung với private course objects?
- Link tải report có expiry, principal binding hoặc policy thu hồi nào?
- Job có thể chạy với service account có quyền nhiều hơn user yêu cầu không?
- Nếu data warehouse chậm, job có bỏ scope filter để "chạy nhanh" không?

### Test

Một admin của `school-a` yêu cầu báo cáo có chứa resource `school-b`. Hệ thống phải loại/không cấp dữ liệu ngoài quyền theo chính sách và không tạo artifact B trong bucket dùng chung có thể tải được. Test dùng đúng role reporting ở DB, không dùng administrator fixture cho phần read query.

## 19. Boundary B10: Support/Admin → thao tác đặc quyền

Hỗ trợ có thể cần khôi phục tài khoản hoặc sửa lỗi ghi danh. Đây là nơi **separation of duties** có giá trị thực tiễn.

### Nguyên tắc chọn

- **P1:** support chỉ có thao tác theo nhiệm vụ, không tự có mọi quyền.
- **P6:** thay MFA, cấp quyền đặc biệt hoặc hoàn tiền lớn có thể yêu cầu kiểm tra độc lập/phê duyệt hai người theo rủi ro.
- **P3:** admin API còn kiểm tra action, resource, tenant và evidence.
- **P11:** ghi lại actor, approver, lý do, scope, thời hạn và kết quả.
- **P5:** approval service lỗi không tự chấp nhận phê duyệt.
- **P12:** break-glass phải có TTL và thu hồi sau sự cố.

### Ví dụ workflow

```text
Support tạo yêu cầu đổi MFA
  -> xác minh người sở hữu tài khoản qua quy trình approved
  -> ghi reason + evidence reference
  -> approver độc lập phê duyệt nếu policy yêu cầu
  -> API kiểm tra quyền + trạng thái + thời hạn
  -> thực thi có kiểm soát và audit
```

Không triển khai một cờ `skipAuthorization=true` từ UI để "đặc biệt xử lý" vì cờ này dễ trở thành bypass. Một ngoại lệ nghiệp vụ nên có **hành động riêng**, scope, thẩm quyền và điều kiện kiểm thử rõ.

### Test

- Support thiếu quyền đổi MFA: DENY.
- Người tạo yêu cầu tự duyệt nếu policy cấm: DENY.
- Phê duyệt hết hạn/đã thu hồi: DENY.
- Break-glass ngoài resource/tenant đã cho: DENY.
- Audit pipeline không sẵn sàng: hành vi tuân chính sách audit bắt buộc, không mở quyền tùy ý.

## 20. Boundary B11: Workload → Secret Manager / KMS

Secret manager tách secret khỏi source, nhưng **không tự tạo least privilege** nếu mọi workload đọc được tất cả secret.

### Nguyên tắc chọn

- **P1:** identity riêng theo workload, chỉ đọc/Sign/Decrypt trên key cần thiết.
- **P9:** tách secret theo môi trường, service, tenant hoặc purpose khi phù hợp.
- **P12:** rotation/revocation, credential ngắn hạn và version.
- **P2:** secret chưa được cấp thì không fallback sang mật khẩu mặc định.
- **P5:** provider timeout không bỏ verify signature hoặc dùng admin key.
- **P11:** audit secret access theo principal/action/resource mà không ghi secret bytes.

### Kiểm soát

Dùng workload identity hoặc federation phù hợp, TLS xác minh endpoint, IAM chỉ định exact secret path/KMS operation, giảm runtime caching theo threat model. Nếu service chỉ cần ký, ưu tiên KMS `Sign` khi phù hợp để không cần phát private key plaintext cho workload.

### Test

- `enrollment-api` đọc `enrollment/db`: ALLOW.
- `reporting-worker` đọc `payment/refund-key`: DENY.
- Workload staging đọc secret production: DENY.
- KMS timeout: webhook verifier không bỏ kiểm tra chữ ký.
- Credential bị thu hồi: các kết nối mới dùng key cũ phải thất bại theo chính sách.

## 21. Boundary B12: CI/CD → production

Pipeline có thể thay code, secret references, IAM, DB schema và policy. Nếu trust policy CI sai, attacker chỉ cần kiểm soát một pull request hoặc workflow có quyền cao.

### Nguyên tắc chọn

- **P1:** build/test identity không có quyền deploy production hay đọc runtime secrets.
- **P6:** thay policy/DDL nhạy cảm cần phê duyệt và tách trách nhiệm phù hợp.
- **P8:** xác minh nguồn artifact, integrity và provenance trước deploy.
- **P7:** giảm số job có credential và số điểm có thể tác động production.
- **P9:** tách môi trường test/staging/prod và secret scopes.
- **P11:** audit commit, artifact digest, người phê duyệt, deploy identity.
- **P5:** verification lỗi thì dừng phát hành, không bỏ chữ ký để "đẩy nhanh".

### Kiểm soát đề xuất

- Build artifact một lần trong pipeline tin cậy; ký hoặc cung cấp provenance theo cơ chế đã duyệt.
- Không cấp production secret cho untrusted fork PR.
- Ưu tiên workload federation/OIDC ngắn hạn với issuer, audience, repository/ref/environment ràng buộc chặt.
- Tách quyền deploy runtime và quyền database migration; hạn chế DDL theo schema và job đã review.
- Không cho phép pipeline tự giảm quyền kiểm tra policy hoặc tắt admission control mà không có thẩm quyền.

### Test

- Một PR từ fork không thể lấy cloud production token.
- Artifact bị thay sau build bị từ chối deploy.
- Pipeline build không có quyền `kms:Decrypt` runtime secret.
- Migration job không chạy ngoài môi trường/role được cấp.
- Rollback không tái triển khai cấu hình `allow-all` đã bị loại bỏ.

## 22. Boundary bổ sung: Observability, cache và backup

Ngoài luồng nghiệp vụ, ba đường phụ cũng đáng xét vì thường được coi là "internal".

### Observability

**Asset:** log, trace, metrics, crash dump. **Nguy cơ:** token, học liệu, PII hoặc metadata tenant rơi vào hệ thống người khác đọc được.

- **P1:** hạn chế ai có quyền xem log theo nhiệm vụ.
- **P7:** không ghi raw request body, `Authorization` hoặc secret.
- **P9:** tách dữ liệu nhạy cảm và retention theo môi trường.
- **P11:** vẫn giữ correlation ID, policy decision và audit có kiểm soát.
- **Test:** dùng canary giả, lỗi upstream và exception; bảo đảm public response/log không chứa secret.

### Cache

**Asset:** kết quả query, quyết định quyền, nội dung tài liệu. **Nguy cơ:** key thiếu tenant/action/resource hoặc cache ALLOW đã hết hạn.

- **P3:** cache hit không được bỏ authorization còn cần thiết.
- **P2:** dữ liệu riêng không tự được cache ở lớp public.
- **P12:** TTL/invalidation quyền được xác định.
- **P4:** kiểm tra trên API + key partitioning + storage ACL.
- **Test:** làm nóng cache bằng user B, sau đó user A thử cùng key; không lộ dữ liệu B.

### Backup/restore

**Asset:** bản sao database, object storage và khóa mã hóa. **Nguy cơ:** backup reader đọc toàn bộ dữ liệu; restore sai tenant; artifact không được thu hồi.

- **P1:** backup/restore identity riêng, không dùng runtime account.
- **P9:** backup storage và key quản trị độc lập.
- **P6:** restore production được phê duyệt, tránh thao tác một người quá quyền khi rủi ro cao.
- **P11:** audit restore/export, version và scope.
- **Test:** identity ít quyền không tải được backup, restore tenant B không chèn dữ liệu nhầm sang A.

## 23. Ma trận tổng hợp: principle nào ưu tiên ở đâu?

Ma trận dưới đây là **gợi ý cho case study**, không phải đáp án áp dụng máy móc cho mọi hệ thống.

| Boundary | Principles chính | Lớp bổ trợ / vì sao |
|---|---|---|
| B1 Client → Gateway | P2, P8, P7 | P5 xử lý lỗi auth, P4 kiểm tra tại backend |
| B2 Gateway → Service | P3, P1, P9 | P8 context delegation, P4 network + service PEP |
| B3 IdP → Verifier | P8, P2, P12 | P5 khi IdP/JWKS lỗi |
| B4 Service → DB | P1, P3, P9 | P4 queries/constraints, P5 khi lỗi quyền |
| Tenant A ↔ B | P9, P3, P2 | P11 audit, P4 data controls |
| B5 Service → Storage | P3, P1, P2 | P12 signed URL expiry, P4 storage ACL |
| B6 Provider → Webhook | P8, P2, P5 | P12 replay/rotation, P3 business check |
| B7–B8 Broker → Consumer | P1, P8, P3 | P5 timeout, P11 event audit, P12 dedupe |
| B9 Reporting → Data | P1, P9, P3 | P7 giảm đường export, P11 trace |
| B10 Admin → Privileged API | P6, P1, P11 | P3 per-resource, P5 khi approval lỗi |
| B11 Workload → Secrets | P1, P9, P12 | P2/P5 no unsafe fallback, P11 audit |
| B12 CI/CD → Runtime | P1, P6, P8 | P9 environments, P5 fail deployment |
| Observability | P7, P1, P11 | P9 data partitioning, retention |
| Cache | P3, P2, P12 | P4 nguồn quyền/ACL độc lập |
| Backup/restore | P1, P9, P6 | P11 traceability, P5 recovery control |

### Giải thích cách dùng

Đừng chấm điểm một thiết kế chỉ theo số lượng P đã ghi. Ví dụ B6 với một cơ chế HMAC được thực thi đúng cùng payment business validation và replay control có thể hiệu quả hơn B6 liệt kê 12 nguyên tắc mà không chỉ ra chỗ kiểm tra chữ ký.

Mỗi ô phải dẫn tới một **control contract** có owner, policy, fail mode và test. Khi giới hạn nguồn lực, ưu tiên boundary cho phép attacker ít quyền gây hậu quả lớn và các đường không qua kiểm soát hiện tại.

## 24. Bài tập 1 — Chọn principle từ threat hypothesis

Với mỗi giả thuyết, hãy chọn **tối đa ba principles chính**, giải thích lý do và nêu một negative test.

| ID | Giả thuyết |
|---|---|
| H1 | Client tự đặt `X-User-ID` để thay vai trò người khác |
| H2 | User tenant A đổi `courseId` để tải tài liệu B |
| H3 | Reporting Worker dùng credential DB có quyền DROP bảng payment |
| H4 | Payment webhook không có chữ ký hợp lệ nhưng adapter vẫn phát event |
| H5 | Event `payment.settled` bị phát lại hai lần và cấp quyền trùng |
| H6 | PDP không phản hồi, backend tự coi request được cho phép |
| H7 | Support nhân viên tự duyệt yêu cầu đổi MFA do chính mình tạo |
| H8 | Một PR không đáng tin được chạy với deploy token production |
| H9 | Signed URL tệp private được cấp qua API nhưng bucket cũng public |
| H10 | Cache quyền theo user ID được dùng lại cho resource thuộc tenant khác |
| H11 | Secret của refund worker bị lộ qua log debug của Enrollment API |
| H12 | Job migration chạy bằng account runtime và có `GRANT ALL` |

**Cách chấm:** câu trả lời phải có threat → invariant → principle → control → test, không chỉ liệt kê P. Thí sinh có thể đưa lựa chọn khác đáp án gợi ý nếu chứng minh nó giải quyết được rủi ro và không mâu thuẫn với trust model.

## 25. Hướng giải tham khảo bài tập 1

| Giả thuyết | Principles gợi ý | Kiểm soát và negative test chính |
|---|---|---|
| H1 | P8, P3, P2 | Backend chỉ tin verified context; header tự khai không tăng quyền |
| H2 | P3, P9, P4 | Resource-level authz + storage ACL; tải tài liệu B DENY |
| H3 | P1, P9, P7 | DB runtime role chỉ đọc projection; `DROP payment` DENY |
| H4 | P8, P2, P5 | Verify signature/freshness; verifier timeout không publish |
| H5 | P3, P12, P4 | Idempotent inbox/unique business invariant; duplicate no-op |
| H6 | P5, P2, P3 | `UNAVAILABLE` không bằng `ALLOW`; DB state không đổi |
| H7 | P6, P1, P11 | Independent approval + step-up; self-approval DENY |
| H8 | P1, P6, P8 | Untrusted CI không có prod credentials; artifact provenance kiểm tra |
| H9 | P3, P2, P4 | Bucket private; direct unsigned download DENY |
| H10 | P3, P12, P9 | Cache key theo principal/action/resource/context + TTL; A không xem B |
| H11 | P1, P7, P9 | Workload không có refund key, redact log; canary không lộ |
| H12 | P1, P6, P9 | Tách role migration/owner; runtime DDL DENY |

Đáp án không nói một principle tự nó triển khai control. Ví dụ P12 về vòng đời phù hợp H5 nhưng cần **idempotency ở transaction** để đảm bảo duplicate event không gây side effect. Tương tự P8 không tự giải quyết BOLA nếu chỉ kiểm tra syntax và signature mà bỏ quyền theo tài nguyên.

## 26. Bài tập 2 — Thiết kế authorization tại nhiều lớp

Giả định người dùng `student-a` thuộc `school-a` gửi request kích hoạt enrollment `enroll-b-17` thuộc `school-b`. Token hợp lệ nhưng người dùng không có quyền với resource.

### Thiết kế guard ở service

```typescript
type Principal = {
  userId: string;
  tenantId: string;
  scopes: ReadonlySet<string>;
};

type ActivateCommand = {
  enrollmentId: string;
  idempotencyKey: string;
};

async function activateEnrollment(
  actor: Principal,
  cmd: ActivateCommand,
): Promise<{ operationId: string }> {
  if (!actor.scopes.has("enrollment:activate")) {
    throw new Forbidden();
  }

  return db.transaction(async tx => {
    const enrollment = await tx.lockEnrollment(cmd.enrollmentId);
    if (!enrollment) throw new NotFound();

    // Scope của resource là dữ liệu đã được đọc từ nguồn đáng tin.
    if (enrollment.tenantId !== actor.tenantId) {
      throw new NotFound(); // che existence theo policy đã thống nhất
    }

    const permitted = await policy.canActivate(actor, enrollment);
    if (!permitted) throw new Forbidden();

    const settled = await tx.hasVerifiedSettledPayment({
      orderId: enrollment.orderId,
      tenantId: enrollment.tenantId,
      studentId: enrollment.studentId,
    });
    if (!settled) throw new Conflict();

    const operation = await tx.reserveIdempotencyKey({
      tenantId: actor.tenantId,
      actorId: actor.userId,
      action: "enrollment:activate",
      key: cmd.idempotencyKey,
      requestDigest: digest(cmd),
    });
    if (operation.state === "CONFLICT") throw new Conflict();
    if (operation.state === "COMPLETED") {
      return { operationId: operation.id };
    }

    await tx.activateIfPending(enrollment.id);
    await tx.insertOutboxEvent({
      type: "enrollment.activated",
      enrollmentId: enrollment.id,
    });
    await tx.markCompleted(operation.id);
    return { operationId: operation.id };
  });
}
```

Đây là **pseudocode học tập**, không phải implementation hoàn chỉnh. `Principal` phải hình thành từ authentication đã xác minh, `digest` phải bền vững theo canonical command, transaction cần đảm bảo concurrency, policy decision phải nhất quán với trạng thái nghiệp vụ. Nếu policy service timeout, phải phân biệt `UNAVAILABLE` với `DENY` và **không tạo ALLOW mới**.

### Câu hỏi thảo luận

1. Vì sao kiểm tra `scopes` không đủ nếu enrollment thuộc tenant khác?
2. Tại sao đọc `tenantId` từ record DB mạnh hơn tin một trường trong body?
3. Nếu một worker khác kích hoạt enrollment trực tiếp từ broker, bất biến ở đâu?
4. Nếu DB commit rồi HTTP response mất, client retry thế nào?
5. Nếu secret manager hoặc policy engine timeout, hành vi an toàn là gì?
6. Nếu attacker chạy SQL tùy ý bằng account service, còn lớp kiểm soát nào giảm blast radius?

## 27. Bài tập 3 — Policy và dữ liệu ở database

### Một bản thiết kế ban đầu chưa đạt

```sql
-- Anti-pattern: mở quyền cho mọi bảng trong schema nghiệp vụ.
-- GRANT ALL ON ALL TABLES IN SCHEMA enrollment TO platform_app;
```

Yêu cầu thiết kế lại:

- Runtime account không là schema/table owner.
- Không có quyền DDL hoặc `BYPASSRLS`.
- Chỉ có quyền SELECT/INSERT/UPDATE trên những object/cột cần thiết.
- Reporting dùng account read-only trên projection đã duyệt.
- Migration dùng identity riêng theo pipeline.
- Nếu dùng RLS cho tenant, phải nêu threat model và cách bảo vệ tenant context.
- Kiểm thử quyền effective, bao gồm quyền kế thừa, function và default privileges.

### Mẫu kiểm tra role

```sql
SELECT rolname, rolsuper, rolcreatedb, rolcreaterole, rolbypassrls
FROM pg_roles
WHERE rolname IN ('enrollment_runtime', 'reporting_reader');
```

Đây là truy vấn hỗ trợ đánh giá cấu hình trên PostgreSQL; không thay negative tests. Nếu Runtime có thể gọi một `SECURITY DEFINER` function ghi payment, việc không có `UPDATE payment` trực tiếp **chưa đủ** để kết luận không có đường bypass.

### Điều kiện nghiệm thu

Dùng đúng runtime account thử ghi bảng payment phải DENY, dùng user A thử thao tác row B qua API phải DENY, và use case hợp lệ vẫn thành công. Mức cô lập khi account bị chiếm phải được nêu trung thực: RLS dựa vào biến context do app tùy ý đặt không thể được coi là bảo đảm chống account chạy SQL tùy ý.

## 28. Bài tập 4 — Thiết kế network segmentation và kiểm thử

Một service `reporting-worker` cần đọc projection và gửi báo cáo qua một outbound service. Nó không cần truy cập secret store của payment hoặc DB payment.

### Mẫu NetworkPolicy minh họa

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: reporting-default-deny-egress
  namespace: reporting
spec:
  podSelector:
    matchLabels:
      app: reporting-worker
  policyTypes:
    - Egress
  egress: []
```

Policy này dùng làm **mặc định từ chối egress** cho các pod được chọn, nếu CNI hỗ trợ và không có policy allow khác áp dụng. Trong triển khai thực tế cần bổ sung allow rules hẹp cho DNS, reporting projection, identity và đích gửi báo cáo. NetworkPolicy có tính cộng dồn những kết nối được phép từ mọi policy áp dụng; phải kiểm tra rule khác, hostNetwork/mesh và việc enforce thực tế.

### Câu hỏi bắt buộc

- Workload có DNS, KMS, telemetry và webhook outbound hợp lệ nào?
- Nếu egress DENY mà HTTP API vẫn trả dữ liệu, data authorization có còn được thực thi không?
- Nếu pod bị chiếm, có đường nào tới Kubernetes API hoặc metadata endpoint?
- Label/namespace của workload có thể bị actor ít quyền thay không?
- Sau rollout policy, canary chức năng và kiểm thử kết nối DENY được chạy như thế nào?

**Chỉ nhìn YAML không đủ.** Kiểm tra runtime kết nối, policy engine/CNI và service IAM. Một `connection refused` có thể do đích không lắng nghe, không chứng minh policy đã chặn.

## 29. Bài tập 5 — Thiết kế fault injection để chứng minh fail secure

Một nguyên tắc chỉ có giá trị khi có bằng chứng **ở cả nhánh lỗi**. Hãy xây ma trận sau và chọn cách quan sát side effect.

| Fault | Boundary | Nguy cơ sai | Kết quả an toàn |
|---|---|---|---|
| IdP/JWKS timeout | B3 | Chấp nhận token không verify | Không nhận identity mới chưa chứng minh |
| PDP timeout | B2/B4 | `catch { return true }` | Không grant thao tác chưa có ALLOW |
| KMS không cung cấp HMAC key | B6/B11 | Bỏ signature validation | Không publish payment event chưa verify |
| DB deadlock trước commit | B4 | Partial write hoặc retry nhân đôi | Rollback/ retry idempotent, invariant giữ nguyên |
| Broker publish lỗi | B7–B8 | DB commit nhưng event bị mất | Transactional outbox/retry |
| Event đến lặp | B8 | Cấp entitlement hai lần | Dedupe + business invariant |
| Cache permission stale | Tenant boundary | Quyền đã thu hồi vẫn cấp | Tuân revocation TTL/invalidation |
| Secret manager timeout | B11 | Dùng fallback admin password | Không tự nâng quyền; retry an toàn |
| CI artifact signature invalid | B12 | Deploy code chưa tin cậy | Từ chối release |
| Approval service lỗi | B10 | Self-approval hoặc skip | Không thực thi thay quyền ngoài policy |
| Reporting DB không sẵn sàng | B9 | Export bỏ filter tenant | Fail hoặc retry, không rò tenant |
| Audit pipeline lỗi | B10 | Bỏ qua yêu cầu audit bắt buộc | Ghi bền vững hoặc dừng operation theo policy |

### Cách kiểm tra

Với mỗi fault, phải xác định:

1. Fault diễn ra **trước** hay **sau** side effect?
2. Có trạng thái "không rõ commit" không? Client được hướng retry thế nào?
3. Có cache hoặc quyết định đã xác minh còn hiệu lực không?
4. Kết quả HTTP là gì? Có thông tin nhạy cảm trong response không?
5. DB row, outbox, broker, object và audit có đúng kỳ vọng không?
6. Kết quả xử lý có gây ảnh hưởng quá mức cho người dùng hợp lệ không?

Không cần gây DoS hay phá dịch vụ thật để thực hành. Sử dụng fault injection trong môi trường được phép và nêu rõ giới hạn của test.

## 30. Bài tập 6 — Threat-to-principle traceability

Để tránh chọn nguyên tắc theo cảm tính, xây một bảng liên kết:

| Threat ID | Asset / attacker | Boundary | Invariant | Principle | Control / owner | Test evidence |
|---|---|---|---|---|---|---|
| T-01 | Token giả từ client | B1/B3 | Không identity giả | P8, P2 | Verify issuer/audience/signature; IAM team | Token sai audience DENY |
| T-02 | User A đọc file B | Tenant/B5 | Không rò cross-tenant | P3, P9 | API PEP + private bucket; Course team | A download B DENY |
| T-03 | Workload bị chiếm | B4 | Không ghi payment | P1, P9 | DB grants; Database team | UPDATE payment DENY |
| T-04 | Webhook giả | B6 | Không grant không payment | P8, P5 | Webhook verifier; Payment team | Invalid signature no event |
| T-05 | Event replay | B8 | Không lặp side effect | P12, P4 | Idempotent consumer; Enrollment team | Duplicate event no-op |
| T-06 | CI từ PR ngoài | B12 | Không thay prod | P1, P8 | Build/deploy IAM; Platform team | Untrusted PR prod DENY |

Ma trận không phải tài liệu điền cho đủ ô. Mỗi finding mới hoặc thay đổi kiến trúc cần truy ngược được từ threat tới control và test. Nếu không biết owner hoặc evidence cho một control quan trọng, ghi **NEEDS_EVIDENCE** thay vì tự coi là PASS.

## 31. Review tình huống khẩn cấp và các ngoại lệ

Trong hệ thống thực tế, có thể cần hỗ trợ khách hàng, bảo trì DB hoặc rollback cấu hình. Đây là nơi một thay đổi có vẻ "tạm thời" phá vỡ nhiều boundary.

### Quy tắc cho ngoại lệ

- Có lý do nghiệp vụ và chủ rủi ro phê duyệt.
- Giới hạn identity, action, tenant/resource và thời hạn.
- Không được vượt hard security invariants như kiểm tra chữ ký hay cấm truy cập chéo tenant ngoài quyền.
- Có step-up authentication/dual control khi mức rủi ro yêu cầu.
- Ghi audit đủ điều tra mà không lộ secret.
- Tự hết hạn, có quy trình thu hồi và kiểm thử sau khi đóng.
- Không bật `disableAuth`, `skipTenantCheck` hoặc `allowAllOnError` như giải pháp vận hành thông thường.

### Rollback không phải downgrade

Nếu rollout authz gây lỗi cho client hợp lệ, có thể dừng canary, sửa policy, cấp quyền hợp lệ rõ ràng hoặc khôi phục UI. Không nên tự quay lại code cho phép mọi user tải tệp private. Một rollback có thể giữ tính năng cũ nhưng vẫn phải giữ bất biến an toàn đã xác định.

## 32. Kế hoạch kiểm chứng từ unit đến runtime

### Unit và policy tests

- Hành vi default DENY khi không có policy/claim.
- Kiểm tra schema, issuer/audience và tenant/resource logic.
- Quyền theo action: read khác update/delete.
- Decision cache key và thời hạn.
- State machine/idempotency và conflict handling.

### Integration tests

- Gọi HTTP qua gateway và backend path.
- Dùng workload identity khác nhau ở RPC, DB và secret manager.
- Broker ACL với producer ít quyền; DLQ/retry.
- DB role/table/function/RLS, connection pool xen kẽ hai tenant.
- Storage direct access, signed URL, cache/CDN.
- Secret rotation và revoke credential cũ.

### End-to-end/fault tests

- Học viên thanh toán hợp lệ được cấp quyền học đúng một lần.
- Học viên khác tenant không xem được tài liệu, điểm hoặc enrollment.
- Support đủ quyền được thao tác theo approval; người thiếu quyền bị chặn.
- IdP/PDP/KMS/payment không sẵn sàng không tạo side effect trái quyền.
- Event duplicate, crash sau commit và retry giữ invariant.
- Một tenant gây tải thử có kiểm soát không phá yêu cầu isolation/quota đã cam kết.

### Post-deploy verification

Kiểm tra chính sách ở runtime, không chỉ file khai báo: xác nhận role/grants thực, NetworkPolicy đã enforce, ingress phụ, secret grants, CI trust policy và policy version trên mọi instance. Cần kiểm tra thay đổi deploy đã cập nhật cả data-plane lẫn control-plane hay chưa.

## 33. Scorecard đánh giá một boundary

Dùng scorecard để giúp nhóm review thống nhất quyết định, tránh cảm giác "đã đủ an toàn" không có bằng chứng.

| Tiêu chí | 0 — Chưa có | 1 — Một phần | 2 — Có bằng chứng |
|---|---|---|---|
| Trust boundary rõ | Chưa biết nguồn/đích | Có sơ đồ nhưng thiếu đường phụ | Đã liệt kê caller, dữ liệu, đường thay thế |
| Invariant đo được | Chỉ mô tả chung | Có invariant nhưng khó test | Điều kiện ALLOW/DENY và side effect cụ thể |
| Principles có lý do | Dán tên principle | Có lý do sơ bộ | Gắn threat–invariant–principle rõ |
| Control đúng nơi | Chỉ ở UI/perimeter | Có service control nhưng thiếu đường khác | Áp ở mọi đường tạo tác động |
| Least privilege | Account wildcard | Một số quyền giới hạn | Quyền effective đã kiểm chứng |
| Fail secure | Lỗi có thể ALLOW | Có handler nhưng chưa fault test | Timeout/failure test giữ invariant |
| Defense in depth | Một lớp duy nhất | Nhiều lớp phụ thuộc lẫn nhau | Lớp độc lập có bằng chứng giảm blast radius |
| Verification | Chỉ positive test | Có negative test đơn lẻ | Integration/fault/side-effect tests |
| Ownership | Không owner | Owner nhưng không hạn xử lý | Owner, deadline, theo dõi drift |
| Residual risk | Bỏ qua | Nêu rủi ro chung | Rủi ro, phạm vi, phương án cụ thể |

Điểm tối đa 20 cho một boundary theo ví dụ này. **Không dùng tổng điểm để hợp thức hóa một lỗ hổng nghiêm trọng**: một invariant bị phá ở đường công khai có thể chặn release dù các ô khác đạt mức cao. Scorecard chỉ là công cụ giao tiếp, không thay quyết định dựa trên rủi ro.

## 34. Mẫu ADR (Architecture Decision Record)

Một quyết định kiến trúc cần đủ chi tiết để người khác kiểm tra khi hệ thống thay đổi.

```markdown
# ADR: Phân quyền và kiểm soát tại B4 (Enrollment Service → DB)

## Status
Proposed

## Context
Service xử lý nhiều tenant. Runtime account hiện có quyền rộng.

## Security invariants
- Runtime không ghi payment schema.
- User A không thay enrollment tenant B.
- Payment và trạng thái enrollment nhất quán khi commit.

## Principles
- P1 Least privilege: giảm quyền account.
- P3 Complete mediation: kiểm tra action/resource.
- P9 Compartmentalization: tách quyền theo schema/tenant.
- P5 Fail securely: timeout không cấp quyền mới.

## Decision
Dùng role runtime riêng, SQL parameterized, authorization tại service,
DB constraints/transaction, row isolation khi phù hợp threat model.

## Rejected alternatives
- GRANT ALL vì dễ triển khai: phạm vi phá hoại quá rộng.
- Chỉ kiểm tra ở gateway: không bao phủ event consumer và SQL layer.

## Evidence required
- Role effective privileges.
- Test sai tenant DENY; DB không đổi.
- Test DB/policy outage; không có side effect.
- Positive test activation hợp lệ vẫn chạy.

## Owner, rollout, residual risk
Owner: Enrollment + Database teams.
Canary theo tenant, giới hạn quyền, giám sát permission denied.
Residual risk: SQL injection vẫn có thể đọc row được grant nếu row isolation yếu.
```

Cấu trúc ADR là mẫu cho review; tên đội, rủi ro và kiểm thử phải thay bằng thông tin của hệ thống thực tế. Một quyết định **chưa kiểm tra** không nên ghi `Status: Approved` chỉ vì đã có bản mô tả.

## 35. Bài thực hành cuối: tự lập bản đồ từ đầu

Không nhìn ma trận gợi ý ở mục 23, hãy giải bài toán sau:

### Thay đổi kiến trúc

LearningHub bổ sung tính năng: quản trị trường có thể tải tệp CSV gồm mã học viên và khóa học để cấp quyền học theo lô. Một worker xử lý file trong object storage, truy vấn điều kiện thanh toán và cập nhật enrollment. File có thể chứa vài nghìn dòng, trong đó có dòng sai tenant, duplicate, học viên không tồn tại và lỗi định dạng.

### Yêu cầu nghiệp vụ

- Chỉ admin của trường được phép tạo batch cho đúng trường.
- Không được cấp quyền học trả phí nếu chưa có bằng chứng thanh toán hoặc ngoại lệ học bổng được phê duyệt.
- Dữ liệu của tenant khác không được bị đọc/sửa hoặc xuất ra error report.
- Một dòng lỗi không làm toàn batch trở thành quyền vượt phạm vi.
- Retry sau worker crash không tạo quyền học trùng.
- Job kết thúc cung cấp báo cáo lỗi đã lọc, không ghi secret hay dữ liệu ngoài quyền.

### Nhiệm vụ

1. Vẽ DFD từ browser → admin API → object storage → queue → batch worker → DB/payment → report.
2. Đánh dấu ít nhất **sáu boundaries**, gồm tenant boundary và runtime → secret manager.
3. Với mỗi boundary, chọn **hai hoặc ba principles chính** và giải thích.
4. Viết ba bất biến về tenant, payment và duplicate side effect.
5. Nêu policy cấp quyền cho upload/admin, object storage, queue producer, worker và database.
6. Chỉ ra nơi xác minh tenant context để một giá trị `tenantId` trong CSV không trở thành quyền.
7. Thiết kế transaction/idempotency cho từng dòng hoặc toàn batch theo hợp đồng.
8. Đề xuất error-report format tránh enumeration và rò PII.
9. Nêu hành vi khi DB, PDP, payment hoặc broker không khả dụng.
10. Viết tối thiểu tám test ALLOW/DENY/fault có kiểm tra side effect.
11. Ghi ADR gồm hai lựa chọn bị loại và lý do.
12. Đưa ra điều kiện đủ để cho phép canary trên một tenant thử nghiệm.

### Gợi ý kỹ thuật

```mermaid
flowchart LR
  A["Admin"] -->|Authn / tenant role| API["Batch API"]
  API -->|Restricted upload| S[("Private Object Storage")]
  API -->|Authorized job command| Q[("Queue")]
  Q --> W["Batch Worker"]
  W -->|Read restricted object| S
  W -->|Validate payment / entitlement| P["Payment/Policy"]
  W -->|Atomic update + dedupe| DB[("Enrollment DB")]
  W -->|Sanitized result| R[("Result Storage")]
  API -->|Authorized download| R
```

Đặc biệt phải phân biệt **kiểm tra một lần khi tạo job** và **kiểm tra trước khi side effect khi worker thực thi**. Quyền admin, chủ sở hữu file hoặc trạng thái thanh toán có thể đổi trong khoảng giữa hai bước; chính sách về hiệu lực cần được định nghĩa và test.

## 36. Hướng giải tham khảo bài thực hành cuối

### Ranh giới và nguyên tắc

| Boundary | Chọn chính | Kiểm soát |
|---|---|---|
| Admin → Batch API | P3, P8, P2 | Verify admin tenant/resource; thiếu scope DENY |
| API → Private Storage | P1, P3, P9 | Upload key theo tenant, bucket private, malware/format validation theo pipeline |
| API → Queue | P1, P8, P11 | Authenticated producer, job envelope integrity, audit |
| Queue → Worker | P3, P8, P5 | Worker chỉ nhận job từ issuer được phép, recheck invariant |
| Worker → Payment/Policy | P3, P5, P12 | Verified payment/approval, timeout không cấp quyền |
| Worker → DB | P1, P3, P4 | Runtime DB role hẹp, transaction, row/tenant scope |
| Worker → Result Storage | P1, P9, P7 | Sanitized result, retention và download đúng admin |
| Workload → Secrets | P1, P9, P12 | Scoped identity, no hardcoded fallback |

### Ba bất biến tối thiểu

1. **Tenant invariant:** mọi row được xử lý phải thuộc tenant xác thực đã gắn với job và bản ghi thực trong DB. Tenant ID trong CSV không có giá trị ủy quyền độc lập.
2. **Payment invariant:** mỗi enrollment được kích hoạt phải có payment settled được đối chiếu đúng order/tenant/student hoặc ngoại lệ học bổng hợp lệ.
3. **Idempotency invariant:** xử lý lại cùng job/row không kích hoạt trùng hoặc phát event nghiệp vụ trùng ngoài semantics đã chọn.

### Kiểm thử bắt buộc

- Admin A upload file hợp lệ A: ALLOW; kết quả đúng số row.
- User không phải admin tạo batch: DENY.
- Admin A gửi CSV có row B: row bị từ chối, DB B không đổi.
- Signed upload URL bị dùng ngoài scope: DENY.
- Producer không đủ quyền phát job: DENY tại broker/consumer.
- Worker nhận job thiếu context xác thực: không xử lý.
- Payment chưa settled hoặc payment service lỗi: không cấp quyền.
- Worker crash giữa transaction: retry không duplicate.
- Same job/key nhưng file digest khác: conflict, không ghi lại.
- Báo cáo lỗi không chứa dữ liệu nhạy cảm của B.
- Secret manager timeout: worker không dùng admin credential.
- Cache permission bị thu hồi: tuân quy tắc hiệu lực đã định.

### Tiêu chí chấp nhận

Không có side effect chéo tenant, không cấp quyền học chưa được phê duyệt, không xử lý trùng; người dùng hợp lệ vẫn có đường import và nhận kết quả. Bằng chứng gồm trace ID, DB snapshot trước/sau, event count, IAM/DB grants và policy version theo môi trường test. Đội sở hữu từng boundary xác nhận các phần liên quan.

## 37. Những lỗi phổ biến khi làm bài

### Chọn nguyên tắc nhưng không chỉ ra nơi thực thi

> "Dùng least privilege tại API."

Câu này thiếu account/role, action/resource và nơi enforce. Cần cụ thể: `reporting_reader` chỉ `SELECT` trên view tổng hợp đã duyệt; test `UPDATE enrollment` phải DENY.

### Cho rằng mạng nội bộ là đáng tin tuyệt đối

Một pod có thể bị chiếm hoặc một service gọi nhầm API. NetworkPolicy và mTLS là các lớp cần thiết nhưng không thay authorization trên resource.

### Dùng nguyên tắc như checklist độc lập

"Đã có defense in depth vì vừa có JWT vừa có TLS" không đủ. Hai lớp ấy giải quyết những mối đe dọa khác nhau; phải giải thích khi nào một lớp thất bại thì lớp kia vẫn chặn được điều gì.

### Chỉ kiểm tra HTTP response

Một API có thể trả `403` nhưng DB đã commit. Cần kiểm tra side effect, outbox, cache, object storage và notification.

### Quên đường batch/admin/event

Gateway có thể đúng nhưng worker import có quyền ghi rộng. Bắt đầu từ protected effect rồi tìm **mọi đường tạo effect**.

### Dùng fail-open để cải thiện UX

PDP/KMS lỗi không phải bằng chứng người dùng có quyền. Khả dụng phải dựa trên cache hợp lệ, chính sách dự phòng an toàn hoặc hướng retry, không bằng bỏ kiểm tra.

### Chấm điểm theo số nguyên tắc

Một ô ma trận ghi mười principle nhưng không có test không tốt hơn một ô ghi hai nguyên tắc, có control thực thi chính xác và bằng chứng kiểm tra.

### Không ghi residual risk

Không có một giải pháp nào bảo đảm mọi mối đe dọa. Reviewer phải ghi còn rủi ro nào, như credential runtime bị chiếm và quyền SQL còn rộng trong những bảng đã được grant.

## 38. Checklist nộp bài và review

- [ ] Xác định tài sản, actor, data classification và nghiệp vụ nhạy cảm.
- [ ] DFD có boundary ID, luồng trực tiếp, bất đồng bộ, quản trị và vận hành.
- [ ] Mỗi boundary có source, destination, trust assumption và attacker capability.
- [ ] Bất biến nêu được điều gì bị cấm ở từng protected effect.
- [ ] Principles được chọn có lý do theo threat và rủi ro, không liệt kê vô nghĩa.
- [ ] Phân biệt nguyên tắc, kiểm soát, triển khai và bằng chứng.
- [ ] Mỗi control có điểm thực thi, owner, hành vi default và failure mode.
- [ ] Authentication không bị nhầm với resource-level authorization.
- [ ] Workload identity không bị nhầm với end-user delegation.
- [ ] Kiểm tra tenant/owner tại resource thật, không tin giá trị client tự khai.
- [ ] Backend, consumer, import, report và admin áp dụng invariant phù hợp.
- [ ] DB roles/IAM/secrets được giới hạn và có negative test.
- [ ] Dữ liệu public/private, signed URL, cache và log được phân biệt.
- [ ] Webhook/queue có xác minh nguồn, integrity, replay và idempotency.
- [ ] Giao dịch giữ atomicity, xử lý lỗi và trạng thái commit chưa rõ.
- [ ] Đã có fault tests khi IdP/PDP/KMS/DB/broker/approval unavailable.
- [ ] ALLOW tests bảo đảm nghiệp vụ hợp lệ còn hoạt động.
- [ ] DENY tests xác minh không có side effect, không chỉ mã HTTP.
- [ ] Có security observability mà không log token/secret/PII ngoài nhu cầu.
- [ ] CI/CD, backup và đường break-glass được đánh giá.
- [ ] Scorecard/ADR ghi owner, evidence, residual risk và thời hạn.
- [ ] Không mở đường `allow-all` để xử lý lỗi tương thích hoặc rollback.
- [ ] Có quyết định PASS/FAIL/NEEDS_EVIDENCE theo các invariant nghiêm trọng.

## 39. Ghi nhớ

**Chọn principles cho từng boundary** là bài thực hành biến triết lý "thiết kế an toàn" thành quyết định cụ thể có thể thử nghiệm. Trước tiên phải biết **tài sản nào được bảo vệ, ai có thể vượt ranh giới, tác động nào cần ngăn và lỗi nào có thể xảy ra**. Sau đó mới chọn least privilege, secure defaults, complete mediation, defense in depth, fail securely, separation of duties, compartmentalization và các nguyên tắc thích hợp khác.

Một thiết kế có giá trị khi mọi principle đều nối được với **control thực thi tại đúng vị trí**, **owner chịu trách nhiệm**, **hành vi khi lỗi**, **test dương tính và âm tính**, cùng **bằng chứng về side effect thật**. Không có security boundary nào tự an toàn chỉ vì có tên "nội bộ" hoặc được vẽ trong sơ đồ. Kết quả cuối cùng phải chứng minh người có quyền vẫn hoàn thành nghiệp vụ, người không có quyền không thể đi vòng kiểm soát, và một thành phần gặp lỗi hoặc bị chiếm không tự động phá vỡ ranh giới tin cậy của toàn hệ thống.
