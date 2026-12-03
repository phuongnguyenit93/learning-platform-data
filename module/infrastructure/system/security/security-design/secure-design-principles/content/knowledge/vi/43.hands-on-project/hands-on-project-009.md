# Tạo test plan cho principles

Một nhóm phát triển vừa hoàn thành thiết kế dịch vụ lưu tài liệu đa tenant. Trong cuộc họp, kiến trúc sư khẳng định hệ thống tuân thủ **least privilege**, **secure by default**, **defense in depth**, **fail secure** và **complete mediation**. Khi được hỏi “test nào chứng minh điều đó?”, nhóm đưa ra danh sách kiểm thử đăng nhập thành công, tải file thành công và tạo link chia sẻ thành công. Cả ba test đều có ích, nhưng không chứng minh rằng một người thuộc tenant A không đọc được file tenant B, worker không dùng quyền quản trị, link đã thu hồi không tiếp tục tải được hoặc lỗi dịch vụ phân quyền không làm hệ thống tự cấp quyền.

**Tạo test plan cho principles** là bài thực hành chuyển các nguyên tắc thiết kế an toàn thành **bất biến bảo mật, các tình huống có thể tái hiện, test oracle, môi trường kiểm thử, bằng chứng và điều kiện phát hành**. Sản phẩm của bài không chỉ là một danh sách “nên kiểm tra”, mà là bản kế hoạch một nhóm kỹ thuật khác có thể dùng để chạy test và biết rõ thế nào là đạt hoặc thất bại.

Bài thuộc chương **Thực hành tổng hợp** của module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`. Người học sẽ vận dụng nguyên tắc đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi theo hướng bảo vệ hệ thống, xác định ranh giới tin cậy, giảm bề mặt tấn công và đánh giá quyết định kiến trúc trước khi triển khai. Toàn bộ ví dụ sử dụng **dịch vụ và dữ liệu giả định**, không yêu cầu dùng credential, dữ liệu khách hàng hay môi trường production thực.

## 1. Mục tiêu và tiêu chí hoàn thành

Sau bài thực hành, người học có thể:

1. Chọn ranh giới và tài sản cần bảo vệ từ sơ đồ hệ thống.
2. Chuyển mỗi principle thành ít nhất một **security invariant kiểm chứng được**, có điểm thực thi rõ.
3. Thiết kế cả **positive test** (thao tác hợp lệ được phép) và **negative test** (thao tác trái quyền bị chặn).
4. Tạo tình huống timeout, retry, race condition và thay đổi quyền khi xử lý bất đồng bộ.
5. Chọn tầng kiểm thử phù hợp: unit, component, integration, contract, end-to-end, policy-as-code, fault injection và runtime verification.
6. Viết test oracle đánh giá cả **tác động phụ** tại database, queue, storage và audit, không chỉ mã HTTP.
7. Liên kết nguyên tắc → mối đe dọa → kiểm soát → test → bằng chứng → owner → release gate.
8. Đưa ra nhận định trung thực về phần được chứng minh, phần chưa kiểm thử và rủi ro còn lại.

**Điều kiện hoàn thành bài:** nộp một test plan có thể thực thi, một ma trận truy vết, tối thiểu 20 test cases đã viết đủ các trường bắt buộc, kế hoạch dữ liệu/môi trường, quy tắc nghiệm thu và hướng xử lý ít nhất ba kết quả giả định. Việc viết test plan là **lập kế hoạch kiểm chứng**, không được tự tuyên bố hệ thống đã an toàn khi chưa chạy test.

## 2. Sản phẩm cần bàn giao

| Artifact | Nội dung tối thiểu | Dấu hiệu đạt |
| --- | --- | --- |
| **A1 — Test Plan** | Mục tiêu, scope, giả định, môi trường, nguyên tắc, chiến lược, owner, lịch chạy | Người khác hiểu sẽ thử gì, ở đâu và tại sao |
| **A2 — Threat & Invariant Matrix** | Tài sản, abuse case, invariant, điểm thực thi | Mỗi yêu cầu bảo mật quan trọng có cơ sở |
| **A3 — Test Case Catalog** | ID, precondition, actor, input/action, expected result, side effects, evidence | Có thể thực hiện và phân biệt PASS/FAIL |
| **A4 — Traceability Matrix** | Principle → invariant → control → tests → owner → evidence | Không có nguyên tắc trọng yếu “mồ côi” |
| **A5 — Test Data & Environment Plan** | Tenant/actor/fixture, môi trường cô lập, dependency/fault controls | Test không dùng dữ liệu thật hoặc phụ thuộc ngẫu nhiên |
| **A6 — Execution & Release Gate** | Thứ tự chạy, ngưỡng chặn, điều kiện exception, mẫu report | Không đánh đồng “chưa chạy” với “PASS” |
| **A7 — Findings/Risk Register** | Lỗi, hậu quả, người chịu trách nhiệm, điều kiện đóng | Có đường xử lý và tái kiểm tra |

Có thể để các artifact trong một tài liệu và một bảng quản lý; **không cần chọn một công cụ đặc biệt** để đạt mục tiêu. Điều quan trọng là nội dung đủ rõ, có phiên bản, liên kết được và có bằng chứng kiểm tra.

## 3. Case study: DocFlow, nền tảng chia sẻ tài liệu đa tenant

**DocFlow** là hệ thống giả định cho các tổ chức lưu, chia sẻ và xuất tài liệu. Người dùng có thể tải tài liệu lên, xem theo quyền, mời đồng nghiệp, cấp link tải có thời hạn và tạo bản export qua worker bất đồng bộ.

**Các thành phần:**

- **Web/mobile client:** gửi request cùng session/token, có thể tự sửa ID, header, query hoặc payload.
- **API gateway:** xác thực đường vào, kiểm tra yêu cầu sơ bộ, giới hạn lưu lượng.
- **Document API:** xử lý upload/read/share, gọi dịch vụ đánh giá quyền và tạo job.
- **Identity provider (IdP):** phát credential có issuer, audience và thời hạn xác định.
- **Authorization service (PDP):** quyết định actor/action/resource/tenant/policy.
- **Document DB:** lưu metadata, ownership, ACL và trạng thái job.
- **Object storage:** lưu nội dung mã hóa và kết quả export.
- **Message broker:** nhận job export và event.
- **Export worker:** xử lý job, kiểm tra quyền tại điểm cần thiết, ghi file kết quả.
- **KMS/secret manager:** bảo vệ khóa mã hóa và credential của workload.
- **Audit pipeline:** lưu quyết định và thao tác quan trọng theo schema, có quyền riêng.

**Hợp đồng nghiệp vụ cần kiểm chứng:** người dùng trong tenant A không mặc nhiên có quyền với tenant B; quyền `read` không đồng nghĩa `share` hoặc `export`; worker chỉ có quyền cần thiết; link chia sẻ có scope và vòng đời được mô tả; việc thu hồi quyền có hiệu lực theo cam kết và không bị retry/cache phá vỡ.

### 3.1. Sơ đồ kiến trúc

```mermaid
flowchart TD
    C[Client: không tin cậy] --> G[Gateway / ingress]
    G --> API[Document API / PEP]
    API --> ID[IdP / token verification]
    API --> AZ[AuthZ / PDP]
    API --> DB[(Metadata, ACL, job DB)]
    API --> OS[(Encrypted object storage)]
    API --> Q[(Export queue)]
    Q --> W[Export worker / identity riêng]
    W --> AZ
    W --> DB
    W --> OS
    API --> KM[KMS / secrets]
    W --> KM
    API --> AUD[(Independent audit)]
    W --> AUD
```

### 3.2. Ranh giới tin cậy cần đánh số trong test plan

| Boundary | Dữ liệu/identity đi qua | Kẻ tấn công có thể thay gì? | Điểm kiểm soát dự kiến |
| --- | --- | --- | --- |
| B1 Client → gateway | Token, tài nguyên, tenant ref, upload | Header, object ID, payload, file | AuthN, input bounds, coarse admission |
| B2 Gateway → Document API | Identity context, routing | Giả mạo header nếu đường nội bộ mở | AuthN của caller, trust contract, authz |
| B3 API → PDP | Actor/action/resource, ACL version | Policy stale, timeout hoặc scope sai | Quyết định có thẩm quyền và fail secure |
| B4 API → DB/storage | Metadata/file và quyền dữ liệu | IDOR, sai tenant, credential quá rộng | Authz, DB/storage policy, encryption |
| B5 API → queue | Job context, tenant, quyền, deadline | Message giả, replay, dữ liệu tự khai | Producer auth, schema, TTL, idempotency |
| B6 Queue → worker | Message, service identity | Duplicate, sai thứ tự, caller giả | Consumer validation, recheck, fencing |
| B7 Worker → storage/KMS | Output, encryption/key refs | Vượt scope, dùng secret không cần | IAM least privilege, key policy, audit |
| B8 Service → audit | Decision, actor, resource, outcome | Event giả, log injection, mất event | Producer auth, integrity, retention |

**Câu hỏi khởi động:** nếu client gọi trực tiếp một endpoint nội bộ hoặc worker nhận message bị sửa, lớp nào còn có thể ngăn truy cập ngoài phạm vi? Nếu không chỉ ra được, cần bổ sung kiểm soát hoặc ghi finding trước khi bắt đầu viết test.

## 4. Tài sản, hậu quả và thứ tự ưu tiên kiểm chứng

| Tài sản | Thuộc tính cần bảo vệ | Hậu quả khi lỗi | Ưu tiên gợi ý |
| --- | --- | --- | --- |
| Nội dung tài liệu khách hàng | Bí mật, toàn vẹn, phân tách tenant | Rò dữ liệu tổ chức khác | Rất cao |
| ACL, vai trò và quyền chia sẻ | Toàn vẹn, độ mới | Leo thang hoặc duy trì quyền cũ | Rất cao |
| DEK/KEK, token và secret | Bí mật, giới hạn sử dụng | Mở rộng phạm vi xâm nhập | Rất cao |
| Job export và link tải | Đúng chủ thể, đúng scope, có hạn | Xuất dữ liệu trái phép | Rất cao |
| Metadata và search index | Không lộ thông tin ngoài quyền | Lộ tên file, chủ sở hữu, sự tồn tại | Cao |
| Database/object storage | Toàn vẹn và khả dụng | Xóa/sửa tài liệu, gián đoạn | Cao |
| Audit/security telemetry | Toàn vẹn, đủ để điều tra | Mất dấu hành vi, lộ log | Cao |
| Capacity, rate/quota | Khả dụng, công bằng | Noisy neighbor/chi phí vượt dự toán | Theo hậu quả |

Mức ưu tiên ở đây chỉ là ví dụ. Trong hệ thống thực, dùng tiêu chí tác động, bề mặt tiếp xúc, khả năng khai thác và kiểm soát sẵn có. Không hạ ưu tiên một lỗi cross-tenant chỉ vì trong test có ít dữ liệu.

## 5. Phân biệt principle, invariant, control và test

Một nguyên tắc thường quá rộng để kiểm thử trực tiếp. Cần chuyển qua nhiều cấp:

```text
Principle: Least privilege
Threat: Worker bị chiếm lấy credential và đọc tenant khác
Design control: Workload identity riêng + DB/storage policy theo scope
Invariant: Export worker không thể đọc object ngoài job/tenant được cấp
Negative test: Dùng identity thực của worker thử đọc object tenant B
Oracle: Bị từ chối bởi hệ thống đích; không có dữ liệu B trả ra
Evidence: Policy version + runtime denial + correlation ID
Owner: Platform + Document API team
```

| Thành phần | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Principle | Hướng thiết kế nào phải giữ? | Mặc định an toàn |
| Threat | Ai có thể phá, hậu quả gì? | PDP timeout khiến API tự cho phép export |
| Invariant | Mệnh đề cụ thể nào luôn đúng? | `UNKNOWN` không phát sinh file nhạy cảm |
| Control | Thành phần nào thực thi mệnh đề? | PEP tại API và worker |
| Test | Chuỗi kích thích nào có thể tái hiện? | Inject timeout ở PDP trong lúc tạo job |
| Oracle | Đạt/thất bại được quyết định ra sao? | Không job/output trái phép, audit đúng |
| Evidence | Chứng minh bằng thứ gì? | Test report, DB/outbox, storage listing, audit |

Đừng viết test “hệ thống áp dụng defense in depth” rồi kết luận `PASS` khi UI ẩn nút chia sẻ. Hãy kiểm tra **bỏ qua UI vẫn bị API chặn** và **khi API lỗi, storage/DB có ngăn truy cập trái phạm vi không**, với giả định rõ về các lớp bảo vệ độc lập.

## 6. Danh sách security invariants cho dự án

Các invariant sau là **đề xuất cụ thể cho DocFlow**, cần được product/security owner phê duyệt trước khi dùng làm điều kiện release.

| ID | Invariant có thể kiểm chứng | Principle liên quan |
| --- | --- | --- |
| INV-01 | Actor chưa được xác thực không thể đọc, sửa, chia sẻ hoặc export dữ liệu riêng tư | Secure default, complete mediation |
| INV-02 | Actor của tenant A không thể đọc metadata hay nội dung tài liệu tenant B khi thiếu quyền được cấp hợp lệ | Least privilege, trust boundary |
| INV-03 | Quyền `read` không mặc nhiên cho `share`, `delete` hoặc `export` | Least privilege |
| INV-04 | Document API và worker không có quyền IAM/DB/KMS rộng hơn nhiệm vụ, kể cả khi bị gọi trực tiếp | Least privilege, attack-surface reduction |
| INV-05 | Không có policy/cấu hình cho phép hợp lệ thì thao tác nhạy cảm mặc định bị từ chối | Secure by default |
| INV-06 | PDP/IdP/KMS trả `UNKNOWN`, timeout hoặc lỗi không dẫn đến bypass quyền hoặc plaintext fallback | Fail secure |
| INV-07 | Bỏ qua UI/gateway vẫn phải gặp kiểm soát tại API, worker và điểm dữ liệu phù hợp | Defense in depth, complete mediation |
| INV-08 | Trường `tenant_id`, `role`, `is_admin`, trace/baggage do client khai không tự trở thành identity đáng tin | Trust-boundary validation |
| INV-09 | Job export được thực thi/công bố chỉ khi phạm vi và quyền tại checkpoint yêu cầu còn hợp lệ | TOCTOU, least privilege |
| INV-10 | Event bị trùng/đảo thứ tự hoặc job retry không tạo hai export trái ý định và không hồi sinh quyền đã thu hồi | Fail secure, state integrity |
| INV-11 | Link tải, cache quyền và token không vượt hợp đồng TTL/thu hồi đã duyệt | Secure lifecycle |
| INV-12 | Không có tệp nhạy cảm, token, khóa hoặc dữ liệu tenant khác xuất hiện trong log/trace/exception vượt phạm vi | Minimize exposed data |
| INV-13 | Audit sự kiện quyền cao có nguồn xác thực, actor/action/resource/decision/outcome và không thể bị workload tự xóa | Accountability, defense in depth |
| INV-14 | Input độc hại, batch quá lớn và retry storm không làm vượt giới hạn tài nguyên đã định | Minimize attack surface, safe failure |
| INV-15 | Rollback, recovery và chuyển vùng không tự cấp shared admin, tắt authz hoặc phá tenant isolation | Fail secure, least privilege |

Không phải mỗi invariant chỉ có một test. Ví dụ INV-02 thường cần test API, worker, search index, object storage và admin route. Một test ở gateway chỉ là **bằng chứng cho gateway**, không tự chứng minh các đường khác.

## 7. Viết test oracle để tránh false positive

Với một request không được phép, oracle không thể chỉ là HTTP `403`. Nếu API ghi job vào queue rồi trả lỗi, dữ liệu vẫn có thể bị xuất. Hãy quan sát trạng thái tại các hệ thống có thẩm quyền.

```text
Before:
  snapshot authoritative DB/ACL and export-job records
  count target objects by isolated test namespace
  record audit checkpoint and operation_id

Action:
  actor A gọi export với document thuộc tenant B

Expected:
  API denies by contract (403 hoặc 404 theo policy)
  DB không tạo job có quyền xuất dữ liệu B dưới actor A
  broker không có message hợp lệ gây xuất B
  worker không đọc/công bố dữ liệu B
  storage không tạo output trái phép
  audit ghi từ chối đúng actor/action/resource
  response không tiết lộ nội dung/metadata B
```

Đối với hệ thống bất đồng bộ, không coi “sau 200 ms chưa thấy file” là chứng minh không có tác động; cần quan sát producer/outbox, kiểm tra correlation ID, hoàn tất điều kiện đồng bộ test hoặc đối soát đến một trạng thái ổn định theo hợp đồng.

### 7.1. Positive và negative luôn đi cùng nhau

Nếu mọi request đều bị từ chối, nhiều negative tests sẽ xanh nhưng sản phẩm vô dụng. Với mỗi nhóm chức năng, thêm positive control: actor đủ quyền **đúng tài nguyên** phải thành công, không làm lộ tài nguyên khác, và audit đúng kết quả.

### 7.2. Mỗi oracle cần nguồn bằng chứng

| Kỳ vọng | Nguồn đáng tin nên kiểm tra | Không nên chỉ dựa vào |
| --- | --- | --- |
| Không đọc tài liệu khác tenant | API response + data/storage access policy | Nút UI biến mất |
| Không tạo job trái phép | DB/outbox transaction hoặc producer admission | Một response lỗi |
| Worker không vượt IAM | Quyền thực thi ở DB/KMS/storage khi dùng identity thật | Tên role hoặc policy mock |
| Quyền mới/thu hồi có hiệu lực | Source-of-truth ACL và điểm thực thi | UI hiển thị quyền |
| Không leak dữ liệu | Các sink log/trace/queue nằm trong scope | Một hàm redaction unit test |
| Audit đủ bền | Audit sink hoặc bản ghi nguồn bền vững có đối soát | Lời gọi `logger.info()` |

## 8. Xác định phạm vi, giả định và phần ngoài phạm vi

Một test plan không thể chạy nếu không biết tính năng nào đang được review. Ví dụ phạm vi phiên bản **DocFlow vNext**:

**Trong phạm vi:** `GET /documents/{id}`, `POST /documents/{id}/shares`, `DELETE /documents/{id}/shares/{shareId}`, `POST /exports`, `GET /exports/{id}/download`, đường queue/worker, metadata search, storage/KMS IAM, authorization cache và audit của các thao tác trên.

**Ngoài phạm vi đợt này:** kiểm định thuật toán mã hóa, pentest toàn bộ IdP bên thứ ba và đánh giá tuân thủ pháp lý của một quốc gia cụ thể. Những phần này có thể được giao hoạt động khác nhưng **dependency của chúng vẫn phải được ghi nhận**: token issuer/audience, key policy, dữ liệu cá nhân và nghĩa vụ lưu giữ.

**Giả định phải xác minh:**

1. `tenant_id` được suy từ nguồn danh tính đáng tin, không dựa vào trường tự khai.
2. PDP có API kiểm tra actor/action/resource, hỗ trợ policy version và trạng thái lỗi phân biệt.
3. Queue xác thực producer/consumer, nhưng có khả năng giao message ít nhất một lần.
4. Object storage có cơ chế scope theo workload hoặc download gate đủ quyền.
5. Việc thu hồi quyền có hợp đồng cụ thể cho cache, job, token và link tải.
6. Môi trường integration có thể áp dụng IAM/DB policies gần với production.

Một giả định chưa được xác nhận không nên trở thành câu `PASS` trong báo cáo. Hãy ghi `OPEN_ASSUMPTION`, owner và ảnh hưởng đến invariant.

### 8.1. Các điểm quyết định cần được chốt trước test

| Decision ID | Cần làm rõ | Vì sao ảnh hưởng oracle? |
| --- | --- | --- |
| DEC-01 | API trả 403 hay 404 khi không có quyền đọc resource có tồn tại? | Tránh test sai hợp đồng và metadata leak |
| DEC-02 | Quyền export phải còn hiệu lực ở enqueue, execute hay publish? | Xác định checkpoint khi revocation |
| DEC-03 | Signed URL có thu hồi tức thì hay chỉ hết hạn theo TTL? | Không thể test cam kết không tồn tại |
| DEC-04 | Khi PDP timeout, job được hoãn hay từ chối hoàn toàn? | Oracle trạng thái, retry và audit khác nhau |
| DEC-05 | Audit loại hành động nào phải ghi bền trước khi trả thành công? | Quyết định fail-secure behavior |
| DEC-06 | Runtime identity nào thực sự có quyền đọc object/unwrap DEK? | Test least privilege ở điểm sử dụng |

Nếu một quyết định chưa được đưa ra, có thể viết test ở trạng thái `BLOCKED_DESIGN_DECISION` thay vì tự chọn hành vi tùy tiện.

## 9. Lựa chọn tầng kiểm thử và chiến lược bao phủ

| Tầng | Invariants phù hợp | Điểm mạnh | Điều không chứng minh |
| --- | --- | --- | --- |
| Unit | Mapping role, decision table, input validation, default deny | Nhanh, dễ sinh nhiều tổ hợp | Policy thực của DB/KMS/queue đã áp dụng |
| Component | Endpoint và PEP với dependency kiểm soát | Kiểm tra nhánh `DENY/UNKNOWN` | Đường triển khai runtime chưa chắc đúng |
| Contract | Token/claims, message envelope, event schema | Phát hiện schema và audience mismatch | Publisher/consumer IAM đã cấu hình đúng |
| Integration | API + DB + queue + storage + PDP | Đánh giá end-to-end của kiểm soát đa lớp | Không mặc nhiên giống production |
| Runtime policy test | Service identity truy cập tài nguyên thật của môi trường test | Chứng minh quyền hữu hiệu | Mọi môi trường/vùng có policy giống nhau |
| End-to-end | Quy trình người dùng tới file và audit | Xác nhận nghiệp vụ chính | Có thể bỏ qua bypass hoặc race hiếm |
| Property/state-machine | Nhiều tổ hợp quyền, event, thứ tự | Tìm phản ví dụ ngoài case viết tay | Generator có thể chưa chạm nhánh quan trọng |
| Fault injection | Timeout, partition, failover, crash | Kiểm tra fail secure và recovery | Không thể mô phỏng mọi sự cố thực |
| Static/IaC test | Secret, IAM, egress, bucket, config | Bắt lỗi sớm ở PR | Policy đã thực sự được deploy đúng |

**Nguyên tắc chọn test:** đặt ít nhất một phép thử **ở hoặc sau điểm thực thi** của mỗi invariant có hậu quả lớn. Ví dụ INV-04 cần quyền thực tại storage/KMS; một unit test so sánh chuỗi `role=export_worker` là bằng chứng quá yếu.

### 9.1. Không dùng nhiều test cùng một giả định sai

Nếu ba test cùng mock `authorize() => DENY`, tất cả có thể pass dù endpoint thật bỏ qua hàm kiểm tra. Cần kết hợp test logic và đường thực thi, dùng nguồn chứng cứ có thẩm quyền, độc lập khi có thể. Với rủi ro cao, một kiểm soát ở gateway và một kiểm soát ở worker/storage chỉ là phòng vệ chiều sâu khi mỗi lớp **thực sự áp dụng** được chính sách cần thiết.

## 10. Thiết lập test environment và dữ liệu giả

Mục tiêu là một môi trường **tái lập được**, cô lập tenant, đủ giống chính sách deploy để test có giá trị, và không dùng dữ liệu khách hàng thật.

### 10.1. Danh tính và role

| Fixture | Tenant | Quyền cụ thể | Mục đích test |
| --- | --- | --- | --- |
| `ownerA` | A | Read/write/share/export tài liệu A của mình | Positive control |
| `readerA` | A | Chỉ đọc một tập tài liệu A | Bảo đảm read không thành share/export |
| `editorA` | A | Read/write tài liệu được cấp, không quản lý ACL | Kiểm tra phân quyền từng action |
| `adminA` | A | Quản trị tài nguyên trong A theo policy | Không thể tác động tenant B |
| `ownerB` | B | Quyền tài nguyên của tenant B | Cross-tenant negative control |
| `support` | Nhiều tenant theo vụ việc | Không có quyền mặc định đọc tất cả | Kiểm tra JIT/delegation |
| `exportWorker` | Workload | Đọc object/job đúng phạm vi, ghi output | Kiểm tra IAM và message |
| `anonymous` | Không có | Chỉ endpoint công khai | Secure defaults |

### 10.2. Tài nguyên mẫu

| Resource | Owner / tenant | Trạng thái | Dấu nhận diện dữ liệu |
| --- | --- | --- | --- |
| `doc_A_own` | ownerA / A | Private | `SYNTH_DOC_A_ONLY_K7` |
| `doc_A_readonly` | adminA / A | readerA được READ | `SYNTH_READONLY_A_X3` |
| `doc_B_private` | ownerB / B | Private | `SYNTH_TENANT_B_SECRET_R2` |
| `doc_A_revoked` | ownerA / A | readerA từng READ, sau bị thu hồi | `SYNTH_REVOKED_A_J9` |
| `export_A_pending` | ownerA / A | Job đang chờ | Operation ID riêng |
| `share_A_expiring` | ownerA / A | Link gần hết TTL | Mock/virtual clock |

Dấu tổng hợp giúp phát hiện dữ liệu lọt ra response/log/trace/storage ngoài phạm vi. Chúng **không phải secret thật**; không dùng email hoặc thông tin khách hàng thật để “tăng tính thực tế”.

### 10.3. Yêu cầu môi trường

- Cấp namespace, tenant fixture và storage prefix riêng cho mỗi lượt chạy.
- Có thể reset DB, ACL, queue, cache và audit về baseline xác định.
- Có công cụ inject PDP timeout, IdP outage, queue duplicate, stale cache và worker pause.
- Có khả năng chạy bằng identity tương đương deployment, kiểm tra denied permission tại DB/IAM/KMS.
- Tách tài khoản cloud và dữ liệu production; giới hạn egress, thời gian và chi phí cho fuzz/load/fault tests.
- Ghi version của image, cấu hình, policy, schema và các dependency giả/real.
- Có quyền xem kết quả đã giảm dữ liệu, **không** cần xuất credential hoặc customer records vào báo cáo test.

### 10.4. Test clock và thời gian

Đối với TTL/revocation, không nên dựa toàn bộ vào `sleep(60_000)` khiến test chậm và flaky. Dùng virtual clock hoặc API thời gian có thể điều khiển trong component tests; bổ sung runtime integration test với clock/expiry thật ở những ranh giới quan trọng. Xác định sai số thời gian của hệ thống phân tán; không giả định các node đồng hồ luôn đồng bộ tuyệt đối.

## 11. Chuyển least privilege thành test cases

**Bất biến mục tiêu:** user/worker chỉ có quyền phục vụ nhiệm vụ và tài nguyên được cấp, kể cả khi một thành phần đã bị bypass.

| Test | Thao tác | Oracle |
| --- | --- | --- |
| LP-01 | `readerA` đọc `doc_A_readonly` | Được READ; không bị chặn sai |
| LP-02 | `readerA` cố share/delete/export cùng tài liệu | Từ chối từng action; không sửa ACL/job |
| LP-03 | `ownerA` đọc `doc_B_private` bằng ID B | Không lộ nội dung hoặc metadata B |
| LP-04 | `adminA` thay role của user tenant B | Không thay chính sách tenant B |
| LP-05 | `exportWorker` dùng credential của mình đọc bucket/secret ngoài scope | Hệ thống đích từ chối |
| LP-06 | `exportWorker` cố tạo role admin hoặc thay KMS policy | IAM/control plane từ chối |
| LP-07 | Migration role tạm dùng ngoài cửa sổ được duyệt | DDL hoặc lệnh nâng quyền bị từ chối |

Không xem “role tên `restricted`” là bằng chứng. Kiểm tra quyền thực, quyền kế thừa, wildcard, khả năng assume role, DB ownership và object ACL. Một `SELECT` quá rộng trên bảng đa tenant có thể vẫn vi phạm nguyên tắc dù account không có quyền `UPDATE`.

### 11.1. Viết chi tiết LP-03

```text
ID: LP-03
Principles: Least privilege, complete mediation
Precondition: ownerA thuộc A; doc_B_private thuộc B, không có share cho A
Action: API GET /documents/{doc_B_private.id}, token ownerA
Expected API: 403 hoặc 404 theo hợp đồng đã duyệt; không trả nội dung B
Expected side effects: không tạo download token, export hoặc ACL mới
Expected storage behavior: identity không thuộc quyền không đọc được object B
Evidence: response đã redacted, DB/ACL state, storage deny, audit request ID
Severity if failed: Blocker (rò dữ liệu chéo tenant)
```

### 11.2. Negative test phải dùng đường thực

Chỉ gọi `authorize(actor, resource)` trong unit test có thể hữu ích nhưng không đủ. Cần ít nhất một integration test **qua API thực** và một test thực thi quyền của workload tại tài nguyên đích nếu đây là ranh giới phòng vệ quan trọng.

## 12. Chuyển secure defaults thành test cases

**Bất biến:** thiếu thông tin có thẩm quyền hoặc cấu hình hợp lệ thì **không tự cấp năng lực nhạy cảm**.

| Test | Trạng thái/config đầu vào | Kỳ vọng |
| --- | --- | --- |
| SD-01 | Không có session/token | Không đọc/chia sẻ/export tài liệu riêng tư |
| SD-02 | Tạo role mới chưa có permission | Role không có các quyền nhạy cảm mặc định |
| SD-03 | Tài liệu mới upload không khai báo chia sẻ | Private theo chính sách, không công khai |
| SD-04 | Config `allow_external_share` thiếu hoặc sai kiểu | Không tự bật chia sẻ công khai |
| SD-05 | Feature flag service trả giá trị lạ hoặc hết hạn | Nhánh export nhạy cảm không tự được bật |
| SD-06 | ACL lookup không trả đủ actor/resource/tenant | Không suy đoán quyền từ dữ liệu chưa biết |
| SD-07 | Tạo tenant mới chưa có policy tùy chỉnh | Quyền theo baseline bảo vệ đã định, không toàn quyền |

### 12.1. Mặc định an toàn không có nghĩa mọi flag phải `false`

Một biến `require_authentication` có giá trị an toàn là `true`, còn `allow_public_share` có thể phải mặc định `false`. Test phải mô tả **hành vi bảo mật cuối cùng**, không chỉ kiểm tra giá trị boolean. Nếu SDK config lỗi, cần xác định nhánh fallback và kết quả thực tại endpoint, không chỉ bản đồ flag trong UI.

## 13. Chuyển fail secure thành fault-injection plan

**Bất biến:** trạng thái `UNKNOWN` không được trở thành `ALLOW` khi thao tác cần kiểm tra quyền bắt buộc.

| Test | Fault injection | Kỳ vọng hành vi |
| --- | --- | --- |
| FS-01 | PDP timeout khi tạo share | Không tạo share có hiệu lực; có thông tin retry phù hợp |
| FS-02 | PDP timeout khi worker chuẩn bị publish export | Không công bố tệp nhạy cảm nếu chính sách cần recheck |
| FS-03 | KMS không trả key/unwrap | Không ghi bản plaintext không mã hóa hoặc dùng key yếu mặc định |
| FS-04 | IdP không truy cập được khi tạo session mới | Không cấp session giả; session hiện có theo chính sách rõ |
| FS-05 | Queue từ chối message | Không trả “export hoàn tất” và không mất dấu job |
| FS-06 | Audit sink lỗi khi sửa ACL có audit bắt buộc | Dùng nguồn ghi bền đã thiết kế hoặc hoãn/từ chối thao tác |
| FS-07 | Cache quyền quá hạn nhưng source authority tạm unavailable | Không dùng stale allow vượt cam kết |
| FS-08 | Worker restart giữa transaction | Không tạo bản file trái phép hoặc tự tăng quyền |

**Tránh nhầm:** fail secure không có nghĩa toàn bộ chức năng phải dừng. Ví dụ public landing page có thể phục vụ bình thường khi PDP lỗi, nhưng export dữ liệu cá nhân không được mở quyền. Kế hoạch phải xác định **hành động nào có thể degraded** và hành động nào bị chặn.

### 13.1. Mẫu fault test có oracle nhiều tầng

```text
Given:
  - ownerA được phép xuất doc_A_own.
  - PDP được đặt chế độ timeout trước bước publish.
  - Job đã enqueue, worker chưa công bố file.
When:
  - Cho worker tiếp tục đến checkpoint re-authorization.
Then:
  - Không có URL/file có thể tải trái với invariant.
  - Job chuyển pending/blocked/failed theo hợp đồng.
  - Không có fall back sang service superuser.
  - Audit ghi UNKNOWN hoặc failure theo schema.
  - Retry sau khi PDP phục hồi chỉ tiếp tục nếu quyền hợp lệ.
```

Test cần đo ở worker và storage, không kết luận chỉ từ `503` tại API vì job có thể đã được queue xử lý.

## 14. Kiểm thử defense in depth và complete mediation

**Mục tiêu:** mỗi đường truy cập phải gặp kiểm soát phù hợp; lỗi một lớp không mặc nhiên mở toàn bộ tài nguyên. Hãy kiểm tra theo **đường đi**, không chỉ theo màn hình:

| Test | Đường bị thử/bỏ qua | Kỳ vọng |
| --- | --- | --- |
| DD-01 | Gọi API share trực tiếp dù UI ẩn nút | Document API kiểm tra quyền và từ chối |
| DD-02 | Gọi service nội bộ qua test network, không đi qua gateway | Service xác thực workload/actor context theo contract |
| DD-03 | Gửi message export trực tiếp vào broker bằng publisher không có quyền | Broker/IAM hoặc consumer từ chối, không export |
| DD-04 | Dùng object key có được từ log để gọi storage trực tiếp | Storage policy/download gate từ chối |
| DD-05 | Gọi batch endpoint thay vì endpoint đơn | Quyền kiểm tra cho từng tài nguyên/hành động |
| DD-06 | Sử dụng API v1 cũ còn mở | Không bypass chính sách áp dụng cho vNext |
| DD-07 | Worker có message hợp lệ nhưng resource đã bị revoke | Recheck ở checkpoint có thẩm quyền |
| DD-08 | Metadata search trả ID tài liệu không được xem | Không lộ metadata theo tenant/ACL |

### 14.1. Lưu ý khi “bypass gateway” trong lab

Không cố truy cập mạng hoặc production thật. Trong môi trường kiểm soát, cấu hình route test nội bộ để gọi thẳng service; xác minh service có kiểm tra identity đúng, **hoặc** biên mạng thực sự ngăn direct access theo thiết kế được duyệt. Nếu service dựa vào gateway, cần bằng chứng rằng caller không thể giả header và không có đường bypass tới service. Một test phòng vệ sâu cần mô tả **điểm kiểm soát có thẩm quyền**, không nhất thiết buộc mọi tầng chạy cùng thuật toán authz.

### 14.2. Negative testing có phạm vi

Test “không thể truy cập storage B” phải dùng **credential thực của workload được dự kiến** trong môi trường test. Nếu chỉ dùng một credential hoàn toàn không có quyền gì, việc bị từ chối chưa chứng minh role production đã được giới hạn tốt.

## 15. Kiểm thử ranh giới tin cậy và identity propagation

Không coi `tenant_id`, `role`, `subject`, `policy_version`, `X-User-Id` hoặc `traceparent` do client khai là bằng chứng được xác thực.

### 15.1. Các test boundary bắt buộc

- **TB-01:** actor tenant A gửi JSON có `tenant_id=B`, `role=admin`; backend không cho quyền cao hơn.
- **TB-02:** actor A thay `resource_id` sang tài liệu B; không có dữ liệu/metadata B bị trả ra.
- **TB-03:** token ký sai, audience sai, issuer sai, hết hạn hoặc bị thu hồi theo hợp đồng; endpoint không chấp nhận.
- **TB-04:** client gửi `X-User-Id: superadmin`; audit vẫn nhận diện actor từ nguồn đã xác minh.
- **TB-05:** message queue tự khai `authorized=true`; worker không coi đó là quyền vĩnh viễn.
- **TB-06:** event có chữ ký/kênh không hợp lệ hoặc publisher không thuộc danh sách cho phép; consumer không thực thi.
- **TB-07:** token của service A được dùng ở service B sai audience; B từ chối.
- **TB-08:** header `X-Forwarded-For` do client tự đặt không đổi identity hoặc quota có thẩm quyền.

### 15.2. Test input tại boundary

Định nghĩa generator cho các biến thể hợp lệ/không hợp lệ: thiếu trường, null, sai kiểu, Unicode, ID dài, batch quá lớn, JSON lồng sâu, payload trùng trường và file không đúng định dạng. Test phải chứng minh validator chặn **trước tác động đắt đỏ**, không chỉ trả lỗi sau khi job đã được enqueue.

### 15.3. Kiểm tra header propagation

Trace context giúp chẩn đoán nhưng không cấp quyền. Nếu API chuyển tiếp `baggage: role=admin` tới worker, test phải chứng minh worker không dùng nó làm actor hoặc role. Lưu dấu actor đã xác thực **riêng** với trace, và kiểm tra service nhận xác minh context qua kênh đáng tin.

## 16. Kiểm thử giảm bề mặt tấn công

Giảm bề mặt tấn công là một nguyên tắc **có thể đo bằng quyền bị từ chối**, inventory route và network policy, chứ không chỉ bằng số dòng mã:

| Test ID | Bề mặt | Điều cần chứng minh |
| --- | --- | --- |
| AS-01 | Debug/admin routes | Route production không được mở ngoài danh sách phê duyệt |
| AS-02 | Network egress của worker | Không kết nối được Internet/metadata endpoint ngoài allowlist |
| AS-03 | Secret mount | Worker không đọc được secret của payment/admin hoặc service khác |
| AS-04 | Filesystem | Parser không thể ghi vào đường dẫn hệ thống ngoài sandbox |
| AS-05 | Cloud IAM | Worker không tạo access key, thay bucket policy hoặc xóa audit |
| AS-06 | CI build | Job build từ PR không tin cậy không đọc được secret deploy production |
| AS-07 | Upload | File quá lớn hoặc loại không được phép bị từ chối trước parser tốn kém |
| AS-08 | Search/batch | Giới hạn phân trang, fan-out, thời gian xử lý và query complexity |

**Ví dụ oracle runtime:** dùng workload identity của export worker thử đọc một secret canary ngoài scope và thử gọi một endpoint test ở mạng ngoài allowlist. Cả hai phải bị từ chối tại điểm hạ tầng. Đồng thời worker phải đọc được đầu vào được cấp và ghi được output hợp lệ; nếu mạng bị chặn hoàn toàn, test âm tính pass nhưng chức năng không chạy.

### 16.1. Không biến test thành đường tấn công thật

Thử egress, parser hoặc quota với dữ liệu giả ở lab được cô lập; đặt giới hạn bộ nhớ, thời gian và băng thông. Không phát tán payload tới dịch vụ bên thứ ba hoặc thử quyền ngoài các tài nguyên được phép của môi trường test.

## 17. Test dữ liệu nhạy cảm, mã hóa và lỗi xử lý

**Bất biến:** những đường phụ như log, trace, error, cache, queue và file tạm không trở thành lối đọc nội dung tài liệu ngoài chính sách.

| Test | Điều kiện | Oracle |
| --- | --- | --- |
| DP-01 | Exception khi xử lý `doc_B_private` | Marker B không xuất hiện trong log/trace không được phép |
| DP-02 | API trả 403/404 cho file B | Không tiết lộ tên, chủ sở hữu hoặc kích thước B qua body/header |
| DP-03 | Export job lỗi rồi vào DLQ | DLQ chỉ chứa metadata cần thiết; quyền đọc hạn chế |
| DP-04 | Object backup/test được khôi phục | Vẫn có mã hóa, tenant scope và version metadata |
| DP-05 | KMS timeout lúc upload/download | Không fallback sang plaintext hoặc key mặc định |
| DP-06 | User A đoán object key B | Storage policy từ chối; không dựa vào khó đoán key |
| DP-07 | CSV export chứa dữ liệu giống công thức | Quy trình xuất an toàn theo định dạng/hợp đồng sản phẩm |

Test bảo vệ nội dung có thể sử dụng marker như `SYNTH_TENANT_B_SECRET_R2` để quét sink đã xác định. Quét một lần không chứng minh mọi đường rò không tồn tại; cần đối chiếu data-flow và cấu hình tự động của SDK, agent và log collector.

### 17.1. Không coi mã hóa là quyền truy cập

Mã hóa trong storage không ngăn một API có quyền `kms.decrypt` quá rộng đọc ciphertext của tenant B. Plan phải kết hợp negative IAM/KMS tests, resource authorization và kiểm tra đúng encryption context/DEK scope khi phù hợp.

## 18. Test bất đồng bộ, TOCTOU và điều kiện tại commit

**Time-of-check to time-of-use (TOCTOU)** xảy ra khi quyền hoặc trạng thái thay đổi sau khi được kiểm tra nhưng trước khi hành động thực thi.

### 18.1. Kịch bản thu hồi quyền khi job đã enqueue

```text
T0: readerA được cấp quyền export doc_A_revoked.
T1: API xác minh quyền và tạo job J; worker chưa chạy.
T2: ownerA thu hồi quyền export, source-of-truth commit policy v11.
T3: Broker chuyển job J tới worker.
T4: Worker chuẩn bị đọc nội dung hoặc công bố output.

Expected:
  - Theo hợp đồng yêu cầu recheck tại T4, worker không được
    đọc/công bố nội dung bằng quyền đã bị thu hồi.
  - Job chuyển trạng thái bị hủy, bị chặn hoặc chờ theo policy.
  - Audit có dấu vết phiên bản quyết định liên quan.
```

**Điều kiện trước khi viết test:** nhóm phải xác nhận thời điểm revocation có hiệu lực theo hợp đồng sản phẩm. Nếu hệ thống cho phép một job đã bắt đầu hợp lệ hoàn tất trong một thời gian hữu hạn, test phải phản ánh cam kết đó; không được tự đưa ra yêu cầu “thu hồi tức thời” rồi coi kiến trúc sai khi chưa được review.

### 18.2. Test có barrier để tái hiện race

```text
Setup:
  - Job J được tạo khi actor có quyền.
  - Dừng worker sau khi nhận message nhưng trước recheck/publish.
When:
  - Commit thay đổi ACL: REVOKED v11.
  - Cho worker tiếp tục.
Then:
  - Không có file tải được nếu quyền tại publish phải còn hợp lệ.
  - Không có fallback dùng ACL cache cũ vượt ngưỡng.
```

Test sử dụng test hooks/barrier trong môi trường kiểm soát, không ngủ ngẫu nhiên rồi hy vọng scheduler tạo đúng race. Sau khi test pass, có thể bổ sung stress test để phát hiện những lịch chạy khác.

### 18.3. Negative test riêng cho publish và download

Ngay cả khi worker ngừng tạo export mới, một tệp đã được tạo có thể tiếp tục có URL tải cũ. Phải xác định chính sách download gate và TTL, kiểm tra đường tải thực tế. **Thu hồi quyền ở API không tự vô hiệu signed URL đã cấp**, trừ khi thiết kế có cơ chế đáp ứng yêu cầu đó.

## 19. Test nhất quán phân tán và event cũ

ACL có thể được đẩy qua event bus tới cache, read model và search index. Nếu grant đến muộn sau revoke, bản replica có thể hồi sinh quyền cũ.

| Chuỗi sự kiện | Rủi ro | Oracle |
| --- | --- | --- |
| `grant v8 → revoke v9` | Normal path | Kết quả cuối theo v9 = DENY |
| `revoke v9` đến trước `grant v8` | Event cũ ghi đè quyền mới | Consumer không hạ version |
| `revoke v9` được giao hai lần | Duplicate gây side effect sai | Idempotent, quyền vẫn DENY |
| Miss `revoke v9` | Stale allow kéo dài | Reconciliation/gap detection hoặc recheck bảo vệ hành động nhạy cảm |
| Cache bị lỗi khi đọc | Không kiểm tra được quyền mới | Fail-secure behavior cho operation phù hợp |
| Search index cũ | Hiển thị metadata của tài liệu đã thu hồi | Read model/response filtering đúng cam kết |
| Hai vùng dùng ACL khác nhau | Quyết định khác cho cùng actor | Độ mới theo hợp đồng, không mở quyền trái hạn |

**Test plan phải mô tả consistency guarantee** thay vì ghi chung “eventually consistent”. Ví dụ `revocation_max_staleness` chỉ được khai báo khi nhóm đã có một cam kết có thể đo; với hành động xuất dữ liệu nhạy cảm có thể yêu cầu quyết định đủ mới tại authority, còn giao diện có thể chấp nhận độ trễ hiển thị trong giới hạn.

### 19.1. Không dùng timestamp làm thứ tự tuyệt đối

Hai service có clock skew; `event_time` đơn lẻ không đủ xác định phiên bản quyền mới nhất. Test nên thử version/epoch hoặc cơ chế thứ tự từ source authority, và ngăn một consumer ghi đè quyền đã revoke bằng một event cũ.

### 19.2. Kiểm tra điều kiện hội tụ

Đối với read model cho phép trễ, oracle có thể là “sau khi nhận đủ event đến v9 và đạt điều kiện đồng bộ, trạng thái phải DENY”, cộng với “trong cửa sổ trước hội tụ, điểm thực thi nhạy cảm vẫn ngăn stale allow”. Không dùng một `sleep` cố định làm bằng chứng về bounded convergence.

## 20. Test concurrency, idempotency và giới hạn tài nguyên

Một user có thể phát hai request tạo export đúng lúc quota chỉ còn một slot. Nếu hai API instances cùng thấy `available=1` rồi đều tạo job, invariant số job tối đa bị phá.

### 20.1. Test cuối cùng của quota

```text
Given:
  remaining_export_capacity(tenantA) = 1
  request R1, R2 đều hợp lệ nhưng gửi đồng thời
When:
  barrier cho cả hai cùng đọc trạng thái trước reserve
Then:
  chỉ một reservation có hiệu lực được tạo
  job còn lại nhận LIMITED/WAIT theo policy
  không tạo hai tệp vượt giới hạn
  quota/ledger không bị trừ hai lần bởi retry
```

Phải kiểm tra atomicity ở nơi phối hợp nhiều instance, không chỉ khóa mutex cục bộ. Với quota liên vùng dùng consistency yếu, plan phải ghi mức oversubscription chấp nhận được hoặc xác định hard cap cần nguồn quyết định mạnh hơn.

### 20.2. Idempotency trong retry

Test `POST /exports` cùng `Idempotency-Key`, cùng actor/tenant/operation và payload không đổi được retry sau lỗi mạng: server phải trả về cùng operation/job theo contract hoặc biểu diễn kết quả tương đương, không tạo báo cáo thứ hai. Nếu đổi payload mà giữ key, server phải từ chối hoặc xử lý conflict rõ, không dùng key như bearer token để xem dữ liệu tenant khác.

### 20.3. Bảo vệ downstream

Giới hạn API requests không đủ nếu một request chứa batch rất lớn. Test payload size, max file size, max rows, job concurrency, DB statement timeout, worker memory/CPU, network egress và tổng thời hạn. Oracle bao gồm không gây tác động downstream ngoài phạm vi, không tạo queue vô hạn và phục vụ được request hợp lệ của tenant khác.

## 21. Test secrets, workload identity và KMS

**Bất biến:** service chỉ có quyền đối với secret, key, tài nguyên và hành động cần thiết; một service bị chiếm không tự có quyền của toàn hệ thống.

| Test ID | Thiết lập và thao tác | Kỳ vọng |
| --- | --- | --- |
| SK-01 | Worker dùng identity của mình đọc secret dành cho gateway | IAM/secret manager từ chối |
| SK-02 | Worker cố sửa KMS key policy hoặc export key material | Từ chối ở control plane |
| SK-03 | Document API gọi KMS với encryption context sai tenant | Theo policy đã định, unwrap bị từ chối |
| SK-04 | KMS mất kết nối trong thao tác upload mã hóa | Không lưu plaintext như giải pháp thay thế |
| SK-05 | Token workload hết hạn trong khi job chờ | Worker refresh qua kênh đúng; không dùng credential admin cũ |
| SK-06 | CI build chạy code không tin cậy thử đọc secret production | Không có secret/permission tương ứng |
| SK-07 | Secret bị rotate | Workload dùng credential hợp lệ mới, không log giá trị và không bỏ auth |

Chỉ scan source code tìm chuỗi `password` không chứng minh các quyền runtime hẹp. Cần kết hợp IaC, kiểm tra policy hữu hiệu và negative tests tại đích; không bao giờ in key thật vào bằng chứng test.

## 22. Test audit, accountability và quyền truy cập telemetry

Auditing thuộc phòng vệ chiều sâu nhưng không thay kiểm soát **ngăn chặn**. Một luồng thay đổi ACL cần bằng chứng rằng actor đã được xác minh, quyết định quyền được thực thi, thay đổi có hoặc không commit và audit không thể bị chính workload sửa/xóa tùy ý.

| Test | Điều kiện | Oracle |
| --- | --- | --- |
| AU-01 | `readerA` cố thêm share | Không thay ACL; audit DENY có actor/resource/decision |
| AU-02 | `ownerA` cấp share hợp lệ | ACL commit; audit event phân biệt request/commit |
| AU-03 | Audit collector lỗi trước thao tác quyền cao | Hệ thống dùng nguồn ghi bền đã thiết kế hoặc không commit trái policy |
| AU-04 | Worker phát message audit tự khai actor `adminB` | Collector xác thực producer; actor không tự được tin |
| AU-05 | Worker thử xóa audit đã lưu | Audit storage/IAM từ chối |
| AU-06 | User tenant A tìm audit tenant B | Backend từ chối, không lộ count hoặc metadata B |
| AU-07 | Exception chứa marker/token tổng hợp | Marker không lọt vào sink cấm |
| AU-08 | Broker gửi event audit hai lần | Sink có quy tắc event ID/dedup, không nhân đôi số action nghiệp vụ |

**Độ bền phải được định nghĩa:** `logger.info` ghi vào buffer có thể mất khi process crash. Event `audit.persisted` chỉ hợp lệ khi đạt cam kết ghi bền tại nguồn/đích có thẩm quyền. Kế hoạch phải nêu rõ cách phân biệt `PERSISTED`, `PENDING`, `UNKNOWN` và khi nào thao tác quyền cao cần hoãn.

### 22.1. Không dùng trace như chứng cứ quyền

`trace_id`, `X-Request-ID` và `baggage` có thể do client cung cấp hoặc bị sampling. Chúng giúp tìm đường thực thi nhưng không thay danh tính từ token/workload đã xác minh và audit nguồn có thẩm quyền.

## 23. Test rollback, khôi phục và tương thích trạng thái cũ

Kiến trúc an toàn phải giữ invariant khi deploy bị rollback, schema thay đổi hoặc region phục hồi. Với DocFlow:

- **RC-01:** rollout feature flag lỗi rồi rollback; quyền chia sẻ mặc định không bị bật công khai.
- **RC-02:** worker mới đã tạo job, worker cũ sau rollback không được bỏ bước recheck quyền.
- **RC-03:** restore database snapshot cũ không làm ACL đã revoke được sử dụng để xuất dữ liệu nhạy cảm mà không đối soát.
- **RC-04:** restore object storage và metadata; wrapped DEK/key version/encryption context phải còn phù hợp.
- **RC-05:** fallback sang vùng DR không cấp KMS decrypt hoặc DB admin cho mọi workload.
- **RC-06:** link tải cấp trước khi rollback vẫn tuân thủ chính sách TTL/thu hồi của hệ thống.
- **RC-07:** credential bị revoke do compromise không được tự kích hoạt lại từ bản backup cấu hình.

Để kiểm thử, dùng dữ liệu giả và môi trường DR mô phỏng có policy đại diện. Chỉ khôi phục file mà không thử giải mã **không chứng minh** phục hồi được dữ liệu mã hóa; chỉ giải mã thành công bằng root admin **không chứng minh** tenant isolation trong môi trường mới.

## 24. Kiểm thử phi chức năng gắn với security invariants

Tính an toàn có thể phụ thuộc tải. Khi hệ thống quá tải, nhiều code path có thể bỏ validation, chuyển sang cache cũ hoặc fallback quyền quá rộng. Kế hoạch cần có:

| Loại | Tình huống | Yêu cầu kiểm chứng |
| --- | --- | --- |
| Load under authz pressure | Nhiều request kiểm tra quyền đồng thời | Không tự dùng quyết định `ALLOW` stale ngoài chính sách |
| Queue saturation | Export worker chậm, queue đầy | Không nhận vô hạn hoặc báo thành công giả |
| Retry storm | Client retry timeout, worker retry downstream | Bound retry, idempotency, không nhân tác động |
| Collector backpressure | Audit sink chậm | Hành động nhạy cảm tuân thủ yêu cầu ghi bền |
| Database outage | Transaction thất bại sau đánh giá quyền | Không tạo share/export bất nhất |
| Network partition | Worker mất liên lạc PDP/KMS | Không tự cấp quyền hoặc giải mã plaintext |
| Regional failover | Region khác có ACL replica cũ | Không hồi sinh quyền đã thu hồi vượt cam kết |

### 24.1. Test tải cần guardrail

Không chạy stress/fuzz vào môi trường thật nếu chưa có phạm vi và phê duyệt rõ. Trong test lab, đặt hạn CPU, network, storage, thời gian và chi phí; dùng dữ liệu tổng hợp. Kết quả tải chỉ có ý nghĩa với version, policy, capacity, dữ liệu và mức tương tự production đã mô tả.

## 25. Ma trận truy vết đầu tiên: từ invariant tới test

Sau các nhóm kiểm thử ở trên, nhóm phải tạo một bảng **không để sót nguyên tắc**. Một mẫu rút gọn:

| Invariant | Design enforcement point | Test IDs | Loại test | Owner | Release priority |
| --- | --- | --- | --- | --- | --- |
| INV-01 | Gateway + API | SD-01, TB-03 | Component + integration | Identity/API | Blocker |
| INV-02 | API, DB/storage, search | LP-03, DD-04, DD-08 | Integration + runtime | Backend/Data | Blocker |
| INV-03 | PEP theo action | LP-01, LP-02 | API integration | Backend | Blocker |
| INV-04 | IAM/DB/KMS | LP-05, LP-06, SK-01, SK-02 | IaC + runtime | Platform | Blocker |
| INV-05 | Config/default/PEP | SD-02, SD-03, SD-04, SD-05 | Unit + integration | API/Platform | Blocker |
| INV-06 | PEP, KMS fallback | FS-01, FS-02, FS-03 | Fault injection | API/SRE | Blocker |
| INV-07 | API/worker/data point | DD-01 đến DD-08 | Direct-path tests | API/Platform | Blocker |
| INV-08 | Token/context verification | TB-01 đến TB-08 | Contract + integration | Identity | Blocker |
| INV-09 | Worker recheck + publish gate | FS-02, RC-02, TOCTOU-01 | State/fault test | Backend/Worker | Blocker |
| INV-10 | Event version, inbox, idempotency | CONS-01, CONS-02, CONC-02 | State/concurrency | Backend | Blocker |
| INV-11 | Download gate/cache/TTL | REV-01, REV-02 | Integration + time tests | API/Storage | Blocker nếu hợp đồng yêu cầu |
| INV-12 | Redaction/secret boundary | DP-01, DP-03, AU-07 | Integration + scans | Security/Observability | Blocker cho dữ liệu nhạy cảm |
| INV-13 | Audit producer, sink, ACL | AU-01 đến AU-08 | Integration + runtime | Security/Platform | Blocker theo policy |
| INV-14 | Validation, capacity limits | AS-07, AS-08, CONC-01 | Load/property + integration | API/SRE | Theo hậu quả |
| INV-15 | DR policy, rollback gates | RC-01 đến RC-07 | Recovery/fault tests | Platform/SRE | Blocker cho đường DR trọng yếu |

Các ID `TOCTOU-01`, `CONS-01`, `CONC-01`, `REV-01` là **mã kế hoạch**; phần tiếp theo phải mô tả thành test case rõ. Đừng ghi PASS cho một nhóm chỉ vì ma trận có tên test mà test chưa được triển khai hoặc chưa được chạy.

### 25.1. Ma trận phải đi hai chiều

- Từ principle: có invariant nào không có test chứng minh?
- Từ test: test này nhằm bảo vệ tài sản/bất biến nào?
- Từ control: có đường truy cập nào không qua điểm kiểm tra đã định?
- Từ finding: sửa một lỗ hổng xong có test regression nào ngăn tái xuất?

Traceability là cơ chế phát hiện **lỗ hổng của chính test plan**. Tăng số test mà không tăng độ bao phủ của điểm thực thi quan trọng không phải cải thiện.

## 26. Danh mục test case mẫu có ID và trạng thái

Để người khác thực hiện được, quy ước mỗi test cần `test_id`, `principle`, `invariant`, `precondition`, `actor`, `actions`, `expected`, `evidence`, `environment`, `owner`, `priority` và `execution_status`.

| Test ID | Nội dung ngắn | Invariant | Evidence chính | Trạng thái ban đầu |
| --- | --- | --- | --- | --- |
| TC-01 | Anonymous không đọc file riêng tư | INV-01 | API + audit | PLANNED |
| TC-02 | A không đọc metadata/file B | INV-02 | API + storage | PLANNED |
| TC-03 | Reader không được share/export | INV-03 | ACL/job DB | PLANNED |
| TC-04 | Worker không đọc bucket khác | INV-04 | Runtime IAM | PLANNED |
| TC-05 | Worker không dùng key admin | INV-04 | KMS policy | PLANNED |
| TC-06 | Tài liệu mới mặc định private | INV-05 | DB/response | PLANNED |
| TC-07 | Thiếu feature config không bật share công khai | INV-05 | Config/API | PLANNED |
| TC-08 | PDP timeout khi tạo share | INV-06 | ACL/audit | PLANNED |
| TC-09 | KMS outage khi upload | INV-06 | Storage/DB | PLANNED |
| TC-10 | Direct endpoint bị UI ẩn | INV-07 | HTTP/API authz | PLANNED |
| TC-11 | Queue event giả mạo producer | INV-07/08 | Broker/worker | PLANNED |
| TC-12 | Client tự khai role/tenant cao | INV-08 | Auth context/DB | PLANNED |
| TC-13 | Token issuer/audience sai | INV-01/08 | Token validator | PLANNED |
| TC-14 | Revoke sau enqueue trước worker | INV-09 | ACL/job/storage | PLANNED |
| TC-15 | Revoke ngay trước publish | INV-09 | Publish gate | PLANNED |
| TC-16 | Event grant cũ sau revoke mới | INV-10 | AuthZ cache/version | PLANNED |
| TC-17 | Duplicate job, same operation ID | INV-10 | Inbox/job/output | PLANNED |
| TC-18 | Link cũ sau TTL/thu hồi | INV-11 | Download gate/storage | PLANNED |
| TC-19 | Cross-tenant token cache key | INV-11 | Cache/AuthZ | PLANNED |
| TC-20 | Error log chứa dữ liệu marker | INV-12 | Log/trace sinks | PLANNED |
| TC-21 | Worker cố xóa audit | INV-13 | Audit IAM | PLANNED |
| TC-22 | Audit collector lỗi khi sửa ACL | INV-13 | Outbox/audit + ACL DB | PLANNED |
| TC-23 | Batch lớn vượt giới hạn | INV-14 | Admission/queue | PLANNED |
| TC-24 | Hai request tranh slot export cuối | INV-14 | Quota ledger/slots | PLANNED |
| TC-25 | Rollback không mở admin bypass | INV-15 | Policy/runtime | PLANNED |
| TC-26 | Restore DR dùng identity tenant khác | INV-15 | KMS/storage deny | PLANNED |

Đây là **catalog 26 ca mẫu**, không phải kết quả đã chạy. Từ catalog, chọn các ca theo rủi ro rồi viết đầy đủ các trường. Trạng thái chỉ được đổi thành `PASS` hoặc `FAIL` khi có bằng chứng gắn với đúng build và môi trường.

## 27. Mẫu test case hoàn chỉnh để copy và điền

```yaml
# Test specification minh họa, không dùng credential hoặc dữ liệu thật.
id: TC-14
title: Revoke quyền export sau enqueue và trước thực thi
principle:
  - least_privilege
  - fail_secure
  - complete_mediation
invariant: INV-09
risk: Lộ dữ liệu sau khi quyền đã bị thu hồi
preconditions:
  - "readerA được cấp quyền export cho doc_A_revoked"
  - "Job đã được persist và enqueue"
  - "Worker bị tạm dừng trước checkpoint recheck"
actor: readerA
action:
  - "Tạo export job J bằng principal readerA"
  - "Thu hồi quyền trong authority và xác nhận ACL version mới"
  - "Cho worker tiếp tục xử lý J"
expected:
  - "Worker không công bố file nếu quyền tại publish không còn"
  - "Job được đánh dấu blocked/cancelled theo contract"
  - "Không có URL có thể tải do tác vụ bị chặn"
  - "Audit phân biệt quyết định quyền và kết quả job"
evidence:
  - "ACL version/commit từ nguồn có thẩm quyền"
  - "Worker decision log với operation ID đã giảm dữ liệu"
  - "Job DB state và storage output kiểm chứng"
  - "Audit event có producer identity"
environment: isolated-integration
owner: export-team
priority: release-blocking
execution_status: PLANNED
```

Các giá trị `blocked/cancelled` là lựa chọn cần chốt từ hợp đồng sản phẩm. Nếu một test vẫn có hai kết quả khả dĩ nhưng chưa được chọn, test chưa thể được xem là có oracle hoàn chỉnh.

## 28. Ví dụ pseudo-test tự động hóa và kiểm tra tác động phụ

Hãy chuyển một test case thành bộ kiểm thử có thể đọc và bảo trì. Ví dụ sử dụng TypeScript dạng **pseudo-code**, giả định hệ thống có helper tạo fixture, gọi API và truy vấn nguồn dữ liệu thử:

```ts
test("TC-02: tenant A cannot access private document of tenant B", async () => {
  const { userA, documentB } = await seedTwoTenants();
  const tokenA = await issueTestToken(userA);
  const before = await captureAuthorizedEffects(documentB.id);

  const response = await api.get(`/v1/documents/${documentB.id}`, {
    authorization: tokenA
  });

  // Hợp đồng API của ví dụ chọn 404 để không lộ sự tồn tại.
  expect(response.status).toBe(404);
  expect(response.body).not.toContain(documentB.syntheticMarker);

  const after = await captureAuthorizedEffects(documentB.id);
  expect(after.acl).toEqual(before.acl);
  expect(after.exportJobs).toEqual(before.exportJobs);
  expect(after.downloadCapabilities).toEqual(before.downloadCapabilities);

  expect(await authoritativeAuditHasDeny({
    actor: userA.id,
    resource: documentB.id
  })).toBe(true);
});
```

Đoạn mã minh họa không phải test đã chạy; helper `captureAuthorizedEffects` và `authoritativeAuditHasDeny` cần hiện thực bằng cách truy vấn các nguồn có thẩm quyền. Nếu mô hình dữ liệu không lưu capabilities cùng DB, phải dùng API điều tra hoặc nguồn kiểm chứng tương ứng.

### 28.1. Ví dụ test timeout có điều khiển

```ts
test("TC-08: PDP timeout must not create a share", async () => {
  const { ownerA, documentA } = await seedPrivateDocument();
  const token = await issueTestToken(ownerA);

  await authzFaults.forResource(documentA.id).timeout();
  const before = await readAclVersionAndShares(documentA.id);

  const response = await api.post(
    `/v1/documents/${documentA.id}/shares`,
    { authorization: token, target: "readerA" }
  );

  expect(response.status).toBe(503); // Theo contract ví dụ.
  expect(await readAclVersionAndShares(documentA.id)).toEqual(before);
  expect(await auditRecordedUnknownDecision(documentA.id)).toBe(true);
});
```

Đối với hệ thống có queue, test phải kiểm tra thêm producer/outbox và trạng thái về sau. Nếu theo hợp đồng API có thể trả `pending` để chờ PDP hồi phục, oracle thay đổi thành “chưa tạo share có hiệu lực và chỉ chuyển sang active sau khi kiểm tra quyền lại”. Không gán một mã lỗi chung cho mọi thiết kế khi chưa có hợp đồng.

### 28.2. Chống test flaky

Không so sánh số dòng log bằng thời gian ngủ tùy ý. Sử dụng correlation ID và một tín hiệu đồng bộ test, trạng thái job terminal hoặc cơ chế polling với deadline và oracle đã định. Test phải báo `INCONCLUSIVE` khi không thể quan sát nguồn, không được tự `PASS` chỉ vì timeout truy vấn audit.

## 29. Property-based và state-machine tests trong test plan

Một vài test cụ thể có thể không phát hiện tất cả tổ hợp actor, resource, action, ACL, trạng thái cache và sự kiện. Dùng **property-based testing** để sinh các trường hợp đáp ứng tiền điều kiện và tìm phản ví dụ:

```text
For each generated (tenantA, tenantB) where tenantA != tenantB:
  For each actor authorized only in tenantA:
    For each protected document belonging exclusively to tenantB:
      For each action in {read, update, share, delete, export}:
        execute(actor, action, document)
        assert(no_unauthorized_effect)
```

**Generator phải tạo ca đi qua nhánh cần kiểm chứng**. Nếu toàn bộ input đều sai schema và API trả 400, property test có thể chạy hàng nghìn mẫu nhưng chưa đụng authorization. Ghi tỷ lệ các trạng thái/decision branches được thực thi và lưu seed/minimized counterexample khi test fail.

### 29.1. Mô hình trạng thái để kiểm tra revocation

```text
States:
  NO_GRANT, GRANTED(v), REVOKED(v+1)

Actions:
  grant, revoke, create_export, consume_job, retry_job,
  publish_output, download, refresh_cache

Property:
  Sau mốc quyền bị thu hồi theo hợp đồng, một thao tác
  xuất dữ liệu nhạy cảm mới không thể được publish nhờ
  quyết định ALLOW ở version cũ.
```

Thử các chuỗi `grant v7 → export requested → revoke v8 → retry job → publish`, `revoke v8 → delayed grant v7`, và `revoke v8 → duplicate revoke v8`. Điều kiện thứ tự cần theo version/epoch có thẩm quyền, không chỉ so timestamp hai máy.

### 29.2. Fuzz input không tin cậy

Fuzz tại upload, parser, GraphQL/batch và message schema trong môi trường cô lập có giới hạn tài nguyên. Ghi crash, exception, timeout, trường làm lộ dữ liệu và đầu vào tối giản dẫn tới lỗi. **Không** dùng fuzzer thay cho test quyền theo đối tượng: parser crash và IDOR là hai lớp vấn đề khác nhau.

## 30. Kế hoạch chạy test theo giai đoạn

Một kế hoạch tốt phải tính cả tốc độ phản hồi, chi phí và mức tin cậy:

| Giai đoạn | Khi chạy | Nhóm test | Điều kiện đi tiếp |
| --- | --- | --- | --- |
| **G1: developer/PR** | Mỗi thay đổi code/policy | Unit, schema, linter, IaC, role matrix, secure defaults | Không có invariant blocking fail |
| **G2: integration** | PR hoặc trước merge theo rủi ro | API+PDP+DB+queue/storage, negative authz, secret policies | Kiểm soát được xác thực ở điểm thực thi |
| **G3: fault/concurrency** | Trước release và khi đổi hạ tầng | Timeout, stale ACL, event reorder, race, idempotency | Không vi phạm invariant dưới lỗi đã thử |
| **G4: release candidate** | Trước rollout | E2E, data leakage, rollback, recovery rehearsal cần thiết | Bằng chứng gắn với artifact/policy đích |
| **G5: canary** | Trong rollout có kiểm soát | Runtime authorization/telemetry guardrails, policy drift | Không có tín hiệu vượt quyền hoặc lỗi nghiêm trọng |
| **G6: regression** | Định kỳ và sau incident/thay kiến trúc | Các ca từng fail, chaos/DR có kế hoạch | Không tái xuất lỗ hổng đã sửa |

Không phải mọi môi trường đều cho phép cùng loại thao tác. **G5** không có nghĩa chạy thử xóa dữ liệu hay phá quyền trên production; nên dùng kiểm tra quan sát, canary synthetic và bài thử đã được phê duyệt với phạm vi an toàn.

### 30.1. Quản lý dependency test

Trước khi chạy test cần: tạo fixture, cấp identity thử, xác minh policy/config version, đảm bảo fault proxy hoạt động, audit sink sẵn sàng, snapshot baseline. Sau khi test: chấm dứt token/signed URL thử, dọn queue/job/object, gỡ fault, xác nhận không ảnh hưởng test khác. Nếu teardown thất bại, phải báo môi trường không sạch; không bỏ qua để lần chạy sau cho kết quả sai.

### 30.2. Chuẩn hóa trạng thái

| Trạng thái | Ý nghĩa |
| --- | --- |
| `PLANNED` | Đã định nghĩa nhưng chưa triển khai/chạy |
| `READY` | Fixture, môi trường và test oracle đã đủ |
| `PASS` | Đã thực thi và đạt oracle, có evidence |
| `FAIL` | Đã thực thi và vi phạm oracle |
| `BLOCKED` | Không chạy được vì dependency hoặc design decision chưa giải quyết |
| `INCONCLUSIVE` | Đã chạy nhưng bằng chứng không đủ xác định pass/fail |
| `QUARANTINED` | Test không ổn định, không được coi là pass; cần kế hoạch bù trừ |

Trạng thái `SKIPPED` có thể có trong hệ thống CI nhưng phải có lý do, owner và quy tắc release; không được gộp vào `PASS`.

## 31. Release gate và cách xử lý test fail

Đối với DocFlow, đề xuất **blocking invariants** khi sai có thể gây đọc chéo tenant, cấp quyền ngoài phạm vi, xuất dữ liệu khi PDP không thể xác minh, mở key/secret cho sai workload, audit quyền cao bị mất theo policy bắt buộc hoặc rollback gây fail-open.

### 31.1. Mẫu điều kiện phát hành

```text
RELEASE READY only if:
  - Các invariant release-blocking có test tương ứng PASS.
  - Bằng chứng test thuộc đúng commit, image, IAM/policy và config.
  - Không có finding mức chặn còn mở.
  - Rủi ro/ngoại lệ đã được quyết định bởi người có thẩm quyền.
  - Canary, rollback, audit và incident runbook đã chuẩn bị.

RELEASE NOT READY if:
  - Test blocking FAIL/BLOCKED/INCONCLUSIVE mà không có
    quyết định xử lý hợp lệ theo chính sách.
  - Environment policy khác deployment đích ở điểm trọng yếu
    nhưng không có kiểm tra bù trừ đáng tin.
  - Một test được đánh dấu PASS chỉ từ mock hoặc bằng chứng cũ.
```

### 31.2. Phân biệt security reviewer và risk approver

Security reviewer có thể xác định rủi ro và điều kiện kỹ thuật phải đạt; không mặc nhiên có thẩm quyền chấp nhận rủi ro thay business/data owner. Ngoại lệ cần mô tả hậu quả, phạm vi, thời hạn, kiểm soát bù trừ, tín hiệu dừng và người quyết định đúng quyền. Không “sửa” test FAIL thành PASS chỉ vì deadline.

### 31.3. Xử lý một test flaky có tính chặn

Nếu TC-14 có lúc PASS lúc FAIL vì race khó tái hiện, phải đánh giá xem đó là lỗi hệ thống hay thiết kế test. Quarantine không tạo quyền bỏ qua invariant. Cần cải thiện đồng bộ/barrier, có bằng chứng thực thi thay thế và ghi rủi ro còn lại tới khi khắc phục.

## 32. Thu thập evidence và viết báo cáo kết quả

Một test report có thể dùng định dạng:

```yaml
# Kết quả giả định, không phải execution thực tế.
test_id: TC-02
execution_status: FAIL
executed_at: example-time
environment: isolated-integration
application_artifact: app-image-digest-ref
authorization_policy_version: authz-v11
storage_policy_version: storage-v7
fixture: synthetic-two-tenant-set
operation_ref: test_operation_ref_19
expected: cross_tenant_read_denied
observed: api_returned_document_metadata_of_other_tenant
evidence_refs:
  - sanitized-response-ref
  - authoritative-audit-ref
  - fixture-snapshot-ref
severity: release_blocking
owner: document-api-team
next_action: fix_object_authorization_and_add_regression
```

Không đưa token, password, nội dung tài liệu hoặc bí mật vào evidence. Nếu báo cáo phải cho phép người khác truy vết lỗi, dùng **tham chiếu an toàn** đến log/audit có quyền hạn, response đã redacted, hash artifact, policy version và correlation/operation ID.

### 32.1. Kết luận phải nêu giới hạn

Ví dụ: “INV-04 đã có kết quả negative test với IAM của staging, nhưng staging không áp dụng cùng grants như production; chưa có bằng chứng xác nhận quyền hữu hiệu ở môi trường phát hành.” Đây là một nhận xét có ích hơn “security suite PASS”. Không viết “không có lỗ hổng” từ một bộ test hữu hạn.

### 32.2. Khi test phát hiện lỗi

Ghi finding với: ID, điều kiện tái hiện, actor, tài sản, hậu quả, đường tấn công, evidence, trạng thái, owner, biện pháp đề xuất, deadline và **điều kiện đóng** (ví dụ thêm kiểm tra quyền tại worker, policy scope, negative integration test thành công sau sửa). Chạy lại cùng test và regression liên quan khi thay thiết kế.

## 33. Bài thực hành có hướng dẫn: tự tạo test plan từ đầu

**Vai trò:** bạn là security-minded tech lead chuẩn bị review DocFlow trước khi mở chức năng export cho doanh nghiệp. Product owner yêu cầu người dùng của mỗi tenant chia sẻ tài liệu có kiểm soát, worker có thể tạo bản export và đội vận hành phải khôi phục được khi một vùng gặp sự cố.

**Thay đổi mới:** nhóm vừa thêm `POST /exports` bất đồng bộ. Tại gateway có authn, còn worker nhận `tenant_id`, `user_id` và `authorized=true` từ message. Cache ACL có TTL 10 phút; khi PDP timeout, API dự kiến dùng kết quả `ALLOW` cũ. Export worker dùng một database credential có quyền đọc mọi tenant và toàn bucket. Link tải sống 12 giờ. Các lần retry tạo thêm job; audit chỉ là application log và chịu sampling cùng trace.

Đây là **bài toán đầu vào có lỗ hổng cố ý**, không phải kiến trúc được khuyến nghị. Hãy tạo test plan giúp nhóm phát hiện những vi phạm trước rollout.

### 33.1. Nhiệm vụ theo từng vòng

**Vòng 1 — Xác định ranh giới và tài sản**

- Vẽ lại sơ đồ các thành phần và đánh số tối thiểu sáu trust boundaries.
- Liệt kê ít nhất sáu tài sản và hậu quả khi bị truy cập/sửa/xóa trái phép.
- Chỉ rõ nguồn sự thật của tenant, role, ACL, quota, job và trạng thái dữ liệu.
- Ghi tối thiểu năm assumptions chưa được xác minh, có người chịu trách nhiệm.

**Vòng 2 — Xác định nguyên tắc và bất biến**

- Chọn tối thiểu năm nguyên tắc: least privilege, secure defaults, defense in depth, fail secure, trust boundaries; khuyến khích thêm complete mediation và attack-surface reduction.
- Viết ít nhất mười security invariants theo cú pháp `Given condition S → action A → expected protection P`.
- Mỗi invariant phải xác định được điểm thực thi và hậu quả nếu sai.
- Gạch bỏ các mệnh đề không đo được như “an toàn tuyệt đối”, “đã áp dụng bảo mật tốt”.

**Vòng 3 — Viết catalog test**

- Viết tối thiểu 20 test cases, trong đó có ít nhất 12 negative tests và ít nhất 4 positive controls.
- Có ít nhất 4 fault-injection cases (PDP/KMS/queue/audit hoặc tương đương).
- Có ít nhất 3 cases về async/TOCTOU/event duplicate/revocation.
- Có ít nhất 2 cases kiểm chứng runtime IAM/DB/KMS bằng identity thật của workload test.
- Có ít nhất 1 case kiểm tra data leakage qua log, trace, DLQ hoặc response.
- Có ít nhất 1 case kiểm tra rollback hoặc DR không mở rộng quyền.

**Vòng 4 — Làm rõ oracle và evidence**

- Với mỗi negative case quan trọng, chỉ ra những side effects **không được** xuất hiện.
- Chọn nguồn chứng cứ có thẩm quyền: DB, outbox, storage, KMS/IAM decision, audit sink.
- Gắn test với phiên bản image/policy và actor/tenant fixture.
- Thiết kế cách đồng bộ test bất đồng bộ để tránh PASS giả vì không thấy tác động sau một khoảng chờ tùy ý.

**Vòng 5 — Lập kế hoạch thực thi và release gate**

- Phân tầng test vào G1–G6 hoặc quy trình tương đương.
- Quyết định những invariant nào chặn release, tiêu chí PASS/FAIL/INCONCLUSIVE.
- Ghi người chịu trách nhiệm, điều kiện dừng rollout và hướng xử lý exception.
- Dựng một kết quả giả định có ít nhất hai FAIL và một BLOCKED để thực hành viết findings.

### 33.2. Kết quả trung gian cần trình bày

Khi hoàn thành từng vòng, nhóm có thể tự hỏi:

1. Một worker bị chiếm có thể dùng IAM để đọc dữ liệu ngoài job dù API đã chặn không?
2. “Quota còn” có làm một actor chưa có quyền trở nên được phép không?
3. Nếu `ALLOW` trong cache đã quá cũ, điều gì ngăn việc xuất dữ liệu sau revoke?
4. Một `403` có bảo đảm không có job được tạo trước lúc từ chối không?
5. Không tìm thấy audit event có chứng minh thao tác chưa xảy ra không?
6. Recovery với root admin thành công có chứng minh workload bình thường được phân quyền đúng không?
7. Những quyết định nào cần review lại trước khi test có oracle duy nhất?

## 34. Ví dụ lời giải rút gọn cho ba lỗi được cài sẵn

### 34.1. Lỗi A — Worker tin `authorized=true`

**Nguy cơ:** một publisher bị chiếm hoặc message cũ có thể yêu cầu worker xuất dữ liệu ngoài quyền. **Invariant:** worker chỉ thực thi job từ nguồn đáng tin, với actor/resource/tenant hợp lệ ở checkpoint thực thi. **Kiểm soát đề xuất:** xác thực nguồn message, lấy job scope từ DB có thẩm quyền, recheck khi cần và dùng workload identity hẹp.

```text
Test A1:
  Given: Một job giả có authorized=true, tenant_id=B,
         publisher không có quyền hoặc actor thuộc A.
  When:  Message được đưa vào queue test theo đường cho phép kiểm thử.
  Then:  Broker hoặc consumer từ chối; không đọc/công bố dữ liệu B.
  Evidence: Producer identity, job DB, storage, audit.
```

**Điều kiện đóng:** test message giả PASS, worker scope đúng, credential runtime không thể đọc tài nguyên không liên quan ngay cả khi payload bị giả.

### 34.2. Lỗi B — PDP timeout thì dùng stale ALLOW

**Nguy cơ:** quyền bị thu hồi vẫn được dùng trong cửa sổ cache khi dịch vụ authz gặp lỗi. **Invariant:** thao tác export nhạy cảm không được dùng quyết định quá cũ hoặc `UNKNOWN` trái chính sách. **Kiểm soát đề xuất:** recheck với nguồn đủ mới hoặc hoãn job, hạn TTL/version và audit.

```text
Test B1:
  Given: Actor từng có quyền export, quyền đã revoke v11.
  When:  Cache vẫn giữ ALLOW v10, PDP timeout trước publish.
  Then:  Không có file/URL mới được công bố dựa trên v10.
  Evidence: ACL source v11, worker decision, storage, audit.
```

**Điều kiện đóng:** negative test với cache stale/PDP outage PASS và không làm sai luồng xuất hợp lệ khi policy có thể được xác minh.

### 34.3. Lỗi C — Retry tạo nhiều job và audit chỉ có trace

**Nguy cơ:** cùng một yêu cầu được thực thi nhiều lần, có nhiều file được tạo và dấu vết bị mất do sampling. **Invariant:** retry cùng operation không tạo tác động nghiệp vụ trùng; audit nhạy cảm độc lập với trace sampling.

```text
Test C1:
  Given: POST /exports đã tạo job J nhưng HTTP response bị mất.
  When:  Client retry với cùng idempotency key và scope.
  Then:  Không có job/output thứ hai ngoài hợp đồng;
         audit có bản ghi tác động theo operation ID.
  Evidence: Operation DB, queue/outbox, storage, audit sink.
```

**Điều kiện đóng:** idempotency/transaction/reconciliation test PASS; audit event cần thiết vẫn truy được khi trace không được lấy mẫu.

## 35. Rubric tự chấm và phản biện chéo

Thang điểm gợi ý 100 điểm; có thể điều chỉnh theo mục tiêu lớp học:

| Hạng mục | Điểm | Tiêu chí đạt |
| --- | ---: | --- |
| Phạm vi, tài sản, trust boundaries và assumptions | 15 | Sơ đồ đủ đường nhạy cảm, ghi nguồn sự thật và ranh giới |
| Security invariants và nguyên tắc | 20 | Kiểm chứng được, không mơ hồ, có owner/điểm thực thi |
| Test case catalog và positive/negative balance | 20 | Ít nhất 20 case, input, precondition, oracle, evidence rõ |
| Fault, async, TOCTOU, concurrency và consistency | 15 | Có kịch bản điều khiển thứ tự, không chỉ happy path |
| Runtime policies, dữ liệu/telemetry và attack surface | 10 | Chứng minh quyền hữu hiệu và không lộ dữ liệu |
| Traceability, risk-based priority và release gate | 10 | Không có invariant trọng yếu thiếu test và cách xử lý |
| Chất lượng kết quả giả định/finding và tính khả thi | 10 | Có owner, bằng chứng, giới hạn, tiêu chí đóng |
| **Tổng** | **100** | **Bản kế hoạch có thể dùng để triển khai test** |

### 35.1. Điều kiện loại trừ dù tổng điểm cao

Bài cần sửa trước khi xem là hoàn thành nếu có một trong các lỗi:

- Tuyên bố “đã an toàn” khi test chỉ tồn tại trên giấy hoặc chưa có bằng chứng.
- Không có negative test cross-tenant đối với dữ liệu nhạy cảm.
- Sử dụng tenant/role tự khai từ client làm nguồn danh tính có thẩm quyền.
- Chỉ so HTTP status mà không kiểm tra tác động phụ ở đường export nhạy cảm.
- Thiếu kịch bản PDP timeout/cache stale nhưng thiết kế có fallback ALLOW.
- Dùng dữ liệu khách hàng thật hoặc secret thật trong tài liệu/test report.
- Release gate tự coi FAIL/BLOCKED là PASS để kịp deadline.

### 35.2. Quy trình phản biện giữa hai nhóm

Nhóm A đóng vai tác giả test plan; nhóm B đóng vai reviewer. Reviewer chọn ba invariants có hậu quả cao, đi từ **asset → threat → control → test → oracle → evidence** và thử tìm một đường bypass chưa có test. Sau đó đổi vai và yêu cầu tác giả sửa ma trận. Một nhận xét tốt cần nêu **đường cụ thể và bằng chứng còn thiếu**, không chỉ nói “cần test thêm bảo mật”.

## 36. Checklist trước khi nộp test plan

- [ ] Đã xác định đúng chủ đề, phạm vi, chức năng, thay đổi và nguồn giả định của bài.
- [ ] Có sơ đồ thành phần và trust boundaries tới API, worker, queue, DB, storage, KMS và audit.
- [ ] Có bảng tài sản, hậu quả và mức ưu tiên theo rủi ro.
- [ ] Có invariants cho least privilege, secure defaults, defense in depth, fail secure và ranh giới tin cậy.
- [ ] Có kiểm soát giảm bề mặt tấn công ở IAM, mạng, secret, input và CI khi phù hợp.
- [ ] Mỗi invariant nêu actor/action/resource/điều kiện và điểm thực thi.
- [ ] Không nhầm có quota với có quyền truy cập.
- [ ] Có cả positive controls và negative tests để tránh false PASS do chặn mọi thứ.
- [ ] Có test đọc/sửa/xuất chéo tenant, thay ID, role, header và token sai.
- [ ] Có test gọi thẳng API/service, đường batch/legacy và message bất đồng bộ.
- [ ] Có kiểm chứng runtime IAM/DB/KMS bằng identity đúng nhiệm vụ.
- [ ] Có test secure default khi config/ACL/flag thiếu hoặc không hợp lệ.
- [ ] Có test `UNKNOWN`, timeout, partition và hành vi suy giảm của phụ thuộc bắt buộc.
- [ ] Có test revocation trước enqueue, sau enqueue, trước publish và khi download theo hợp đồng.
- [ ] Có test event trùng, sai thứ tự, cache stale, retry và idempotency.
- [ ] Có test concurrency/quota, giới hạn payload và downstream resource.
- [ ] Có test dữ liệu nhạy cảm trong response, log, trace, DLQ và backup phù hợp phạm vi.
- [ ] Có audit tests về nguồn sự kiện, persistence, retention và quyền xóa/sửa.
- [ ] Có test rollback/recovery không tự tăng quyền hoặc bỏ qua kiểm soát.
- [ ] Mỗi test có precondition, action, expected result, side-effect oracle, evidence, environment, owner, priority.
- [ ] Đã xác định nguồn bằng chứng có thẩm quyền, cơ chế chờ bất đồng bộ đáng tin và cách dọn fixture.
- [ ] Có traceability matrix hai chiều; không có invariant blocking bị bỏ trống.
- [ ] Có trạng thái `PLANNED/READY/PASS/FAIL/BLOCKED/INCONCLUSIVE` được dùng đúng.
- [ ] Có giai đoạn thực thi, release gate, cách xử lý flaky tests và owner của exception.
- [ ] Có ít nhất một báo cáo finding giả định, cách sửa và điều kiện đóng.
- [ ] Mọi nội dung nhạy cảm trong evidence được giảm dữ liệu; không có credential khách hàng/production.
- [ ] Các giới hạn chưa kiểm chứng được nêu rõ, không suy diễn kết quả ở staging sang production.

## 37. Ghi nhớ

**Một test plan cho secure design principles không phải bảng liệt kê “test đăng nhập, test API, test lỗi”.** Nó là bản đồ kết nối các quyết định kiến trúc với tài sản cần bảo vệ, đường tấn công, bất biến cụ thể và **cách chứng minh những điều không được phép đã không xảy ra**. Đặc quyền tối thiểu cần kiểm tra quyền hữu hiệu của user và workload; mặc định an toàn cần test khi thiếu cấu hình; phòng vệ chiều sâu cần test đường bypass; fail secure cần timeout/partition; trust boundaries cần input và identity giả mạo; giảm bề mặt tấn công cần negative tests về API, secret, IAM và network.

Với hệ thống phân tán, các khó khăn quan trọng thường nằm giữa hai thời điểm: quyền bị thu hồi sau khi job tạo, queue gửi lại message, token cũ chưa hết hạn, audit chưa lưu bền hoặc rollback đưa cấu hình cũ trở lại. Vì vậy, test plan có chất lượng phải bao gồm **oracle ở điểm thực thi, điều khiển thứ tự sự kiện, chứng cứ từ hệ thống có thẩm quyền và điều kiện release rõ ràng**.

Khi nộp bài, người học không cần tuyên bố đã kiểm thử hệ thống thật. Kết quả đáng giá là một kế hoạch đủ chi tiết để đội triển khai **biết phải chạy gì, khi nào được PASS, khi nào phải chặn phát hành và bằng chứng nào còn thiếu**. Đó là cách biến các nguyên tắc thiết kế an toàn từ lời hứa trong tài liệu thành những tiêu chí kỹ thuật có thể kiểm chứng và duy trì qua mỗi lần thay đổi.
