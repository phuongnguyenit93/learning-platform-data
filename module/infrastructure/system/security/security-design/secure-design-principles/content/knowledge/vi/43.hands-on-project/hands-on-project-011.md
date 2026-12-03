# Refactor một design không an toàn

Một sản phẩm có thể hoạt động đúng chức năng suốt nhiều năm nhưng chứa các quyết định kiến trúc tạo ra lỗ hổng bảo mật: API chỉ kiểm tra người gọi đã đăng nhập, tenant ID được tin từ request, service dùng một tài khoản database quyền cao, worker thực thi message không rõ nguồn và tệp export được đặt ở storage dễ truy cập. Việc thêm một câu lệnh kiểm tra role hoặc một bộ lọc ở frontend có thể làm giảm một biểu hiện nhưng không giải quyết nguyên nhân.

**Refactor một design không an toàn** là bài thực hành thay đổi có kiểm soát các ranh giới trách nhiệm, danh tính, dữ liệu và quyền để biến những nguyên tắc an toàn thành **bất biến có thể kiểm thử**. Mục tiêu không phải viết lại hệ thống từ đầu. Nhóm cần giữ hành vi nghiệp vụ hợp lệ, ngăn các đường tấn công đã biết, xử lý lỗi theo hướng bảo vệ và chứng minh rằng triển khai, vận hành, rollback đều không khôi phục lỗ hổng cũ.

Bài thuộc chương **Thực hành tổng hợp** trong module **Security Design – Secure Design Principles**. Những nguyên tắc được áp dụng xuyên suốt là **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi fail-safe/fail-secure, ranh giới tin cậy, giảm bề mặt tấn công và đánh giá quyết định kiến trúc trước khi triển khai**.

> Refactor bảo mật thành công không được đo bằng số lớp mới hoặc số dòng code đã thay. Nó được đo bằng việc các tác vụ hợp lệ vẫn chạy, các tác vụ trái quyền thực sự bị chặn tại điểm có tác dụng và những bảo đảm này còn đúng khi hệ thống lỗi hoặc chạy nhiều phiên bản.

Các ID, endpoint, token, vai trò, tên service và dữ liệu trong bài đều là **dữ liệu giả lập để học tập**. Không thực hiện các phép thử phá lỗi trên hệ thống hay dữ liệu thật khi chưa có phạm vi và quyền phù hợp.

## 1. Mục tiêu học tập và đầu ra

Người học hoàn thành bài này cần có khả năng:

1. Nhận diện design flaw thay vì chỉ sửa một lỗi code cục bộ.
2. Lập sơ đồ luồng dữ liệu và boundary, chỉ ra nơi quyền bị tin nhầm hoặc tăng ngầm.
3. Phân biệt object-level, property-level và tenant-level authorization.
4. Định nghĩa security invariants, acceptance criteria và các tình huống đối chứng.
5. Thiết kế giải pháp dùng verified identity, least-privilege workloads, response allowlist và authenticated commands.
6. Chuyển một API/worker đang có lỗ hổng sang kiến trúc an toàn bằng những thay đổi nhỏ, có thứ tự.
7. Xử lý queue, retries, duplicate delivery, revocation và partial commit.
8. Bảo vệ dữ liệu đầu ra, cache, secret, logs, audit và storage.
9. Chứng minh secure failure khi identity, policy, KMS, database hoặc provider lỗi.
10. Xây dựng kế hoạch compatibility, canary, rollback và cleanup mà không tái mở lỗ hổng.
11. Báo cáo bằng chứng, giới hạn và residual risk theo trách nhiệm từng owner.

**Sản phẩm bàn giao đề xuất:** một hồ sơ AS-IS, threat model, danh sách bất biến, thiết kế TO-BE, kế hoạch refactor theo giai đoạn, ma trận kiểm thử, ADR và báo cáo nghiệm thu. Những ví dụ trong bài giúp tạo các tài liệu này; chưa thay thế các quyết định thực tế của tổ chức.

## 2. Đề bài thực hành: Report Export của nền tảng học trực tuyến

Nền tảng giả định có nhiều tổ chức khách hàng, gọi là **tenant A** và **tenant B**. Mỗi tenant có quản trị viên, giáo viên và học viên. Người dùng được phép xem tiến độ học tập trong phạm vi công việc, còn việc xuất dữ liệu hàng loạt yêu cầu quyền riêng.

Ứng dụng hiện tại gồm:

- Một Web/API monolith nhận session/token và tạo yêu cầu xuất báo cáo.
- Bảng users, enrollments, progress và roles trên database dùng chung.
- Message queue chứa job export.
- Export Worker đọc dữ liệu và tạo CSV.
- Object Storage lưu file; một endpoint trả đường tải cho client.
- Notification Service gửi email thông báo.
- Một Secret Manager và KMS phục vụ credential/mã hóa.
- Logging/metrics đơn giản chưa có audit semantics.

### 2.1. Hành vi nghiệp vụ phải giữ

Admin có quyền export của tenant A được tạo và tải báo cáo **chỉ với học viên thuộc khóa học A và những trường đã phê duyệt**. Giáo viên có thể xem tiến độ lớp được giao nhưng không mặc định xuất thông tin liên hệ. User của tenant B không được đọc hoặc tải dữ liệu A. Một job có thể chạy chậm, được retry hoặc bị hủy mà không làm thay đổi quyền.

### 2.2. Design lỗi cố ý

Hệ thống legacy có các shortcut:

1. Gateway kiểm tra token hợp lệ nhưng Report API không kiểm tra quan hệ giữa caller và course.
2. API lấy tenantId từ request body.
3. Repository truy vấn bằng courseId mà không giới hạn tenant đã xác minh.
4. Response serializer trả toàn bộ LearnerEntity, gồm email, ghi chú hỗ trợ và recoveryEmail.
5. Worker nhận message và dùng DB superuser để đọc mọi tenant.
6. Queue message tự chứa role và tenant do producer khai.
7. Một cache dùng key chỉ theo courseId.
8. CSV được tải lên bucket có policy quá rộng.
9. Link tải có TTL dài và không có kế hoạch thu hồi.
10. Audit ghi “completed” trước khi transaction/object thực sự hoàn tất.
11. Khi Policy Service hoặc KMS lỗi, ứng dụng chuyển sang cấu hình “cho phép tiếp tục”.
12. Rollback về phiên bản cũ có thể bỏ các kiểm soát mới.

Bài thực hành yêu cầu **loại bỏ nguyên nhân kiến trúc** của các lỗi trên, không chỉ che chúng khỏi giao diện.

## 3. Sơ đồ AS-IS và các đường tấn công

~~~mermaid
flowchart LR
    U[User tenant A] --> G[Gateway: token check]
    G --> API[Report API]
    API --> DB[(Shared DB: broad account)]
    API --> Q[(Queue: untrusted body)]
    Q --> W[Export Worker: admin DB credential]
    W --> DB
    W --> C[CSV serializer: full entity]
    C --> O[(Broad-access Object Store)]
    O --> DL[Download URL]
    DL --> U
    API --> CA[(Shared Cache by courseId)]
    W --> LG[(Free-form Logs)]
~~~

### 3.1. Một chuỗi khai thác khái niệm

Một user tenant A có token hợp lệ gửi yêu cầu với courseId của B. Gateway xác thực token A nên cho qua. API không resolve owner từ nguồn có thẩm quyền, ghi command mang tenantId=B. Worker tin queue payload và dùng quyền DB rộng để lấy dữ liệu B. CSV chứa các trường nhạy cảm, được lưu ở bucket không phân quyền đúng; đường tải được phát cho A.

Không cần giả định kẻ tấn công chiếm quyền cloud. Chỉ cần **quyền thấp hợp lệ và một luồng dữ liệu tin nhầm**.

### 3.2. Tại sao sửa Gateway là chưa đủ?

Một internal service có thể gọi Report API trực tiếp. Một event cũ trong queue vẫn có thể bị replay. Worker có quyền đọc DB rộng vẫn là điểm rủi ro khi API hoặc một producer bị compromise. Cần enforce ở **các trust boundary có trách nhiệm**, không dựa duy nhất vào cổng mạng.

## 4. Đọc code AS-IS và tìm nguyên nhân

Đoạn code minh họa lỗi thiết kế, **không được dùng làm mẫu triển khai**:

~~~typescript
// VULNERABLE: code minh họa để phân tích, không sử dụng trong thực tế
async function exportLearners(req: Request) {
  const caller = requireAuthenticatedUser(req);

  const tenant = req.body.tenantId;
  const course = req.body.courseId;

  const learners = await db.query(
    "SELECT * FROM learners WHERE course_id = ?",
    [course]
  );

  const event = {
    actorId: caller.id,
    tenantId: tenant,
    role: req.body.role,
    rows: learners
  };

  await queue.publish("export", event);
  return { success: true, data: learners };
}
~~~

### 4.1. Phân tích từng lỗi

| Dòng hoặc quyết định | Lỗi | Hậu quả |
|---|---|---|
| requireAuthenticatedUser | Chỉ AuthN | Không chứng minh quyền export |
| req.body.tenantId | Tin input chưa xác minh | Cross-tenant impersonation |
| Query course_id đơn lẻ | Không kiểm tra ownership/tenant | Đọc tài nguyên sai |
| SELECT * | Truy vấn quá nhiều dữ liệu | Excessive data exposure |
| req.body.role | Role do caller tự khai | Privilege spoofing |
| Queue chứa rows | PII đi vào broker/DLQ | Mở rộng bề mặt rò |
| success=true ngay sau publish | Nhầm accepted với completed | Audit và UX sai |
| data=learners | Trả raw entity | Lộ field ngoài contract |
| Worker DB admin credential | Confused deputy | Bỏ qua quyền initiator |

### 4.2. Bài toán không chỉ là SQL injection

Ngay cả khi query có parameter binding an toàn, caller vẫn có thể đọc dữ liệu trái quyền nếu authorization và tenant scope sai. SQL parameterization giải quyết một nhóm vấn đề, không giải quyết **BOLA, property authorization hoặc confused deputy**.

## 5. Liệt kê asset, actor và dữ liệu

| Asset | Classification giả định | Chủ thể được phép | Điều không được tự suy |
|---|---|---|---|
| Course, tenant ownership | Restricted metadata | User thuộc phạm vi được cấp | Biết courseId nghĩa là được truy cập |
| Learner progress | Confidential | Self, giáo viên được giao, admin được duyệt | Cùng tenant nghĩa là thấy mọi lớp |
| Email/phone | Personal information | Theo purpose cụ thể | Quyền xem tiến độ = quyền xem liên hệ |
| Support notes | Highly restricted | Support có grant hợp lệ | Admin tenant mặc định thấy ghi chú |
| Recovery/contact secrets | Secret/sensitive | Kênh riêng được kiểm soát | Có trong ORM nên có trong response |
| Export command | Restricted | Initiator/worker hợp lệ | Message queue tự là authority |
| Report object | Confidential/possibly bulk PII | Authorized downloader | URL có chữ ký không thể chia sẻ |
| Workload credential | Secret | Workload tương ứng | Cùng cluster được đọc mọi secret |
| Audit record | Restricted | Investigator theo scope | Log có thể xem công khai nội bộ |
| Policy/config | High integrity | Owner, release authority | Operator nào cũng có quyền sửa |

### 5.1. Actor và executor

Một report được tạo bởi admin A nhưng chạy qua worker cần ghi **initiator=admin A** và **executor=export-workload**. Nếu support agent được phép làm thay, cần grant/ticket. Không gán mọi hành động async thành “system” rồi coi đủ truy vết.

### 5.2. Resource ownership là dữ liệu có thẩm quyền

Tenant trong URL/body chỉ là **claim**. Resource owner phải được resolve từ database/policy nguồn đáng tin hoặc một resource reference đã được chứng thực theo thiết kế.

## 6. Lập danh sách trust boundary

| ID | Từ → đến | Câu hỏi cần xác minh |
|---|---|---|
| TB-01 | Browser → Gateway | Token, session, input được xác minh thế nào? |
| TB-02 | Gateway → API | Principal context có thể bị client giả không? |
| TB-03 | API → Authorization | Action/resource/tenant được đánh giá đủ chưa? |
| TB-04 | API → Database | Query giới hạn tenant và thuộc tính không? |
| TB-05 | API → Queue | Message có nguồn authority và ít dữ liệu không? |
| TB-06 | Queue → Worker | Producer và command provenance có hợp lệ? |
| TB-07 | Worker → Database | Workload credential có vượt quyền cần thiết? |
| TB-08 | Entity → CSV | Field nào được xuất, ai phê duyệt? |
| TB-09 | Worker → KMS | Encryption key context/scope có đúng? |
| TB-10 | Worker → Storage | File private, retention và object ownership? |
| TB-11 | Storage → Download | Download có AuthZ/TTL/revoke semantics? |
| TB-12 | API/Worker → Audit | Event đúng ngữ nghĩa và không lộ PII? |
| TB-13 | CI/CD → Runtime | IAM/policy/secret có thể bị sửa bởi ai? |
| TB-14 | Tenant A → Shared resources → B | Cache, DB, search, queue tách thế nào? |

Không đánh đồng trust boundary với một đường kẻ network duy nhất. Serialization, queue rehydration và chuyển từ request claim thành verified command đều là **ranh giới quyết định** ngay cả khi diễn ra trong cùng process.

## 7. Threat model theo tình huống

| ID | Tình huống | Điều kiện bị khai thác | Tác động |
|---|---|---|---|
| T-01 | User A export course B | Thiếu object AuthZ | Cross-tenant disclosure |
| T-02 | Teacher xem supportNotes | Thiếu field allowlist | Lộ thông tin nhạy cảm |
| T-03 | User gửi role=admin | Tin claim từ request | Privilege escalation |
| T-04 | Producer giả tạo job | Worker tin queue body | Confused deputy |
| T-05 | Worker bị compromise | DB role quyền rộng | Lateral movement |
| T-06 | Cache trả DTO admin | Cache key thiếu security context | Cross-role disclosure |
| T-07 | KMS outage | Plaintext fallback | Data at rest disclosure |
| T-08 | Policy timeout | Fail-open | Unauthorized action |
| T-09 | Queue redelivery | Không idempotent | File/email/link lặp |
| T-10 | Role revoke khi job đang chờ | TOCTOU/stale grant | Dùng quyền đã mất |
| T-11 | Download URL bị forward | Capability không có giới hạn | Unauthorized download |
| T-12 | Audit emitted trước commit | Outcome sai | Mất khả năng điều tra |
| T-13 | Rollback old worker | Consumer bỏ field scope | Lộ dữ liệu sau rollback |
| T-14 | Raw payload vào logs/traces | No data minimization | PII/credential leakage |
| T-15 | Tenant A gây quá tải | Shared DB/queue không quota | Availability của B bị ảnh hưởng |

### 7.1. Xếp hạng theo rủi ro

Không dùng một điểm số tùy ý để thay review. Ưu tiên các đường **lộ dữ liệu hàng loạt, quyền đặc biệt, tác động không đảo ngược hoặc khó phát hiện**. Ghi owner và giả định về attacker: user quyền thấp, workload bị chiếm, cấu hình sai, operator hoặc nhà cung cấp ngoài.

## 8. Security invariants cho thiết kế đích

| ID | Bất biến | Nguồn kiểm chứng |
|---|---|---|
| INV-01 | Principal A không đọc/xuất tài nguyên tenant B | API, DB, file |
| INV-02 | Quyền đọc object không cấp quyền đọc mọi field | Response/CSV schema |
| INV-03 | Không tin actor, role, tenant từ input chưa chứng thực | Identity/command |
| INV-04 | Worker không nâng quyền initiator khi xử lý job | Worker, IAM, DB |
| INV-05 | DENY/UNKNOWN không tạo side effect nhạy cảm | DB/outbox/storage |
| INV-06 | Unknown field/schema không tự được phép xuất | Contract tests |
| INV-07 | Retry không nhân logical export hoặc notification | Job/object/provider |
| INV-08 | KMS không khả dụng không tạo plaintext report | Object metadata/content |
| INV-09 | Cache không trộn user, role, tenant hoặc policy version | Cache-hit tests |
| INV-10 | Link/download tuân TTL và thu hồi theo contract | Downloader tests |
| INV-11 | Audit committed phản ánh state bền vững | Transaction/outbox |
| INV-12 | Event thiếu hoặc mismatch được phát hiện | Reconciliation |
| INV-13 | Revocation được áp dụng tại điểm thực thi phù hợp | Race tests |
| INV-14 | Mixed-version/rollback không mở rộng scope | Release tests |
| INV-15 | Secret/PII không lộ qua lỗi và telemetry | Marker tests |
| INV-16 | Khôi phục không tái bật quyền đã revoke | Recovery probes |

### 8.1. Viết tiêu chí từ bất biến

Thay “API đã bảo mật” bằng một điều kiện quan sát được: **với admin A và resource B, mọi đường API→queue→worker→DB→storage không thể tạo file chứa marker B hoặc phát link tải cho A**, trong observation window có căn cứ.

### 8.2. Positive control là bắt buộc

Một hệ thống từ chối mọi request có thể khiến nhiều negative tests xanh giả. Phải chứng minh A→A hợp lệ vẫn tạo đúng báo cáo với field được phép.

## 9. Kiến trúc TO-BE đề xuất

~~~mermaid
flowchart LR
    U[Admin A] --> G[Authenticated Gateway]
    G --> API[Report API / PEP]
    API --> PDP[Policy Decision + Resource Ownership]
    API --> CMD[(Command DB + Transactional Outbox)]
    CMD --> R[Outbox Relay]
    R --> Q[(Authenticated Queue)]
    Q --> W[Scoped Export Worker]
    W --> PDP
    W --> PROG[Progress Service]
    PROG --> DB[(Tenant-scoped DB View)]
    W --> K[KMS: encryption context]
    W --> O[(Private Encrypted Storage)]
    O --> D[Authorized Download Gateway]
    D --> U
    CMD --> AUD[(Restricted Audit Store)]
    W --> AUD
    D --> AUD
    W --> N[Minimal Notification Event]
    N --> V[Provider Sandbox]
~~~

### 9.1. Kiến trúc không cần thêm mọi service cùng lúc

Nếu hệ thống đang là monolith, có thể triển khai verified context, authorization helper, DTO và outbox trong chính ứng dụng, chưa cần tách network service. **Ranh giới bảo mật và contract quan trọng hơn số lượng microservice**.

### 9.2. Rút gọn đường tác dụng

Một user request tạo **command có verified initiator và scope**, worker truy vấn authoritative command, lấy chỉ dữ liệu đã được cấp, tạo object mã hóa/private và ghi final outcome. Download Gateway kiểm tra quyền tại thời điểm tải nếu use case yêu cầu.

## 10. Refactor bước 1 — cố định contract nghiệp vụ

Trước khi sửa code, mô tả endpoint và quyền:

| Operation | Caller | Object scope | Field scope | Kết quả |
|---|---|---|---|---|
| GET progress | Assigned teacher | Enrolled learners đúng course | Public learner reference, progress | Minimal DTO |
| POST report exports | Authorized tenant admin | Course tenant của admin | Approved report fields | 202 + command ID |
| GET report status | Initiator/authorized viewer | Command ownership | Status metadata | Job state |
| GET report download | Authorized recipient | Exact object/tenant | Approved CSV | Bảo vệ theo download policy |
| DELETE report export | Owner/admin được phép | Command + object | Không trả nội dung | Cancel/revoke theo state |

### 10.1. Phân biệt kết quả

- **Requested:** caller gửi yêu cầu.
- **Denied:** policy từ chối.
- **Accepted:** command bền vững đã commit.
- **Started:** worker bắt đầu attempt.
- **Completed:** artifact và trạng thái cuối đạt contract.
- **Failed:** job kết thúc không thành công.
- **Unknown:** chưa có đủ bằng chứng outcome.
- **Cancelled:** hủy theo semantics rõ.

HTTP 202 **không** được diễn giải thành file đã sẵn sàng hoặc user đã nhận email.

## 11. Refactor bước 2 — tạo verified security context

Gateway có thể xác minh token và truyền các trường cần thiết, nhưng Report API phải dùng context có **provenance rõ**, không tự tin một header dễ bị client giả.

~~~typescript
type VerifiedContext = {
  principalId: string;
  principalKind: "human" | "workload";
  authenticatedTenantIds: readonly string[];
  workloadId?: string;
  sessionRef?: string;
  requestId: string;
  correlationId: string;
};

function requireTrustedContext(
  request: IncomingRequest
): VerifiedContext {
  const result = identity.verifyRequestAtBoundary(request);

  if (!result.valid || !result.principalId) {
    throw new UnauthorizedError();
  }

  return {
    principalId: result.principalId,
    principalKind: result.principalKind,
    authenticatedTenantIds: result.authorizedTenantRefs,
    workloadId: result.workloadId,
    sessionRef: result.sessionRef,
    requestId: result.requestId,
    correlationId: result.correlationId
  };
}
~~~

**Lưu ý:** code là pseudocode kiểu TypeScript. Việc verify token cần issuer, audience, expiry, signature/trust root, session/revocation theo mô hình thực. Không tái sử dụng một đối tượng do client serialize làm VerifiedContext.

### 11.1. Không cho phép thiếu tenant thành default tenant

Nếu tenant context vắng hoặc resource ownership không rõ, xử lý DENY/ERROR theo policy. Không chọn tenant đầu tiên hoặc wildcard vì tiện fallback.

### 11.2. Context không phải quyền cố định

Một context chứng minh principal là ai; quyền trên resource cụ thể vẫn phải được đánh giá. Không biến role claim đã xác minh tại login thành quyền vĩnh viễn nếu policy cần freshness.

## 12. Refactor bước 3 — object authorization

Ở Report API, resolve course theo ID và tenant ownership từ nguồn có thẩm quyền, sau đó kiểm tra **action=report.export** với principal, course, tenant và purpose.

~~~typescript
async function authorizeExport(
  context: VerifiedContext,
  courseId: string
): Promise<AuthorizedExportScope> {
  const course = await courseRepository.getAuthoritative(courseId);
  if (!course) throw new ResourceNotAvailableError();

  const decision = await policy.evaluate({
    principalId: context.principalId,
    action: "report.export",
    resource: { type: "course", id: course.id },
    tenantId: course.ownerTenantId,
    purpose: "learning-report"
  });

  if (decision.outcome !== "ALLOW") {
    throw new ForbiddenOrNotFoundByPolicyError();
  }

  return {
    tenantId: course.ownerTenantId,
    courseId: course.id,
    actorId: context.principalId,
    policyId: decision.policyId,
    policyVersion: decision.policyVersion
  };
}
~~~

### 12.1. Fail-safe policy

Policy timeout, unknown response, missing relationship hoặc error parsing **không thành ALLOW**. Có thể trả lỗi tạm thời và không ghi command.

### 12.2. Không coi cùng tenant là đủ

Một teacher có thể thuộc tenant A nhưng không được xuất report. Quyền cần dựa trên action/resource và quan hệ thích hợp, không chỉ membership.

### 12.3. Một test cần làm ngay

Admin A gọi course B. Kỳ vọng DENY; không có command accepted, không có queue message hợp lệ, không có file B trong storage và không có email link B.

## 13. Refactor bước 4 — property authorization và response allowlist

Sau khi quyền object được xác minh, API vẫn không được tự trả mọi trường.

~~~typescript
type TeacherProgressView = {
  learnerRef: string;
  displayName: string;
  progressPercent: number;
};

function toTeacherProgressView(
  source: AuthorizedProgressRecord
): TeacherProgressView {
  return {
    learnerRef: source.learnerPublicReference,
    displayName: source.displayName,
    progressPercent: source.progressPercent
  };
}
~~~

### 13.1. Những trường không được tự xuất

Email, phone, payment status, support notes, recovery contact, internal risk flags và session/credential reference có thể có trong domain data nhưng không mặc định thuộc progress view.

### 13.2. Unknown field mặc định bị chặn

Khi thêm trường privateNotes vào ORM entity, response/CSV không được thay đổi trừ khi **data owner phê duyệt** và DTO/projection được cập nhật chủ đích. Tạo contract test kiểm tra danh sách trường cho phép, không chỉ snapshot ngẫu nhiên.

### 13.3. Đường vòng cũng cần kiểm soát

Search, count, GraphQL nested field, gRPC, bulk export, pagination, exception payload và metadata đều có thể làm lộ dữ liệu. Review đúng những surface thực tế hệ thống dùng, không chỉ endpoint GET chính.

## 14. Refactor bước 5 — giới hạn database quyền tối thiểu

Trước refactor, Worker có quyền đọc toàn database. Thiết kế mới cần tách:

1. **Workload identity:** worker này là service nào.
2. **DB permission:** được gọi view, query hoặc procedure nào.
3. **Business permission:** export command có actor, resource và data scope được phép không.
4. **Data projection:** những cột và bản ghi nào được trả.

### 14.1. Ví dụ mô hình SQL

~~~sql
-- Mẫu minh họa; cú pháp GRANT/VIEW tùy hệ quản trị cơ sở dữ liệu.
CREATE VIEW export_progress_projection AS
SELECT
    tenant_id,
    course_id,
    learner_public_ref,
    progress_percent
FROM progress_records;

-- Role dành cho worker chỉ nhận SELECT đối với view được duyệt.
GRANT SELECT ON export_progress_projection TO scoped_export_worker;
~~~

**Không coi view trên tự tự động cô lập tenant.** Nếu view vẫn chứa nhiều tenant, query phải gắn verified tenant scope và có row-level security hoặc boundary tương đương phù hợp. DB view và role là phòng vệ bổ sung, không thay AuthZ trong business service.

### 14.2. Negative permission tests

Worker không được đọc support_notes, billing_records, credential_table hoặc ghi grades. Cần thử bằng **effective runtime identity**, không chỉ nhìn IAM file.

### 14.3. Connection pool và secret

Không tạo fallback superuser khi dynamic DB credential hết hạn. Có kế hoạch rotate/revoke, lease expiry, pool drain và scope. PermissionDenied phải được điều tra, không được “chữa” bằng nâng quyền.

## 15. Refactor bước 6 — command authority trước queue

Trước đây queue message chứa rows, role và tenant do API forward. Thiết kế mới nên ghi một **authoritative command** có verified scope rồi chuyển **command reference** sang queue.

~~~json
{
  "commandId": "cmd-demo-007",
  "action": "report.export",
  "initiator": {
    "principalId": "admin-A",
    "principalType": "human"
  },
  "resource": {
    "type": "course",
    "id": "course-A-17",
    "tenantId": "tenant-A"
  },
  "allowedFieldGroups": [
    "learner_reference",
    "course_progress"
  ],
  "purpose": "tenant-learning-report",
  "authorization": {
    "policyId": "learning-report-export",
    "policyVersion": "p18"
  },
  "state": "ACCEPTED",
  "schemaVersion": 2
}
~~~

### 15.1. Queue payload tối thiểu

~~~json
{
  "eventId": "evt-demo-300",
  "eventType": "report.export.accepted",
  "schemaVersion": 2,
  "commandId": "cmd-demo-007"
}
~~~

Message này không tự trao quyền. Worker phải xác minh producer, lấy command từ nguồn có thẩm quyền, kiểm tra scope, trạng thái và policy/revocation theo contract trước khi đọc dữ liệu.

### 15.2. Hạn chế PII trong broker/DLQ

Không đưa raw learner records hay API keys vào queue. Consumer, dead-letter queue, replay tooling và dashboard thường có quyền khác database gốc; mỗi bản sao là một boundary dữ liệu mới.

## 16. Refactor bước 7 — reauthorization trong worker

Một command được accepted lúc 09:00 có thể được thực thi lúc 09:15, khi admin đã mất quyền hoặc khóa học đã chuyển owner.

~~~text
onExportEvent(event, transportIdentity):
    verifyProducerCanPublish(transportIdentity, event.type)

    if event.schemaVersion is unsupported:
        quarantineSafely(event)
        return

    command = commandStore.load(event.commandId)
    if command is missing or cancelled or expired:
        denyOrHold(command)
        return

    decision = reauthorizeByExecutionPolicy(
        command.initiator,
        command.action,
        command.tenant,
        command.course,
        command.purpose,
        command.allowedFieldGroups
    )
    if decision != ALLOW:
        auditDenied(command)
        return

    execution = claimIdempotentLease(command.id)
    if not execution.granted:
        return

    data = progressService.readAuthorizedProjection(command)
    encryptedObject = writeEncryptedPrivateReport(data, command)
    commitFinalResultWithAuditOutbox(command, encryptedObject)
~~~

### 16.1. Chính sách recheck phải rõ

Có hệ thống cho phép một approved command ngắn hạn tiếp tục sau khi role bị revoke, nhưng chỉ nếu đó là **quy tắc nghiệp vụ đã duyệt**, có scope/expiry/revoke semantics. Không tự giả định mọi command đã enqueue có quyền mãi mãi.

### 16.2. Confused deputy prevention

Worker có credential kỹ thuật không chứng minh user A được đọc B. Service đích vẫn kiểm tra workload identity/action/resource, hoặc database boundary hạn chế tenant đủ mạnh. Không đổi principal thành system_admin để làm job chạy được.

## 17. Refactor bước 8 — transactional outbox

API cập nhật DB rồi publish message là hai tác dụng không nguyên tử. Crash có thể để lại command nhưng không có job, hoặc job được phát trước khi DB transaction rollback.

~~~mermaid
sequenceDiagram
    participant U as Admin A
    participant API as Report API
    participant DB as Command DB
    participant Relay as Outbox Relay
    participant Q as Queue
    participant W as Export Worker
    U->>API: Export request
    API->>API: AuthN/AuthZ + field policy
    API->>DB: BEGIN
    API->>DB: INSERT command + audit/event outbox
    API->>DB: COMMIT
    API-->>U: 202 Accepted + command ID
    Relay->>DB: Read pending event
    Relay->>Q: Publish stable event ID
    Q->>W: Deliver / redeliver
    W->>DB: Read command and verify scope
~~~

### 17.1. Bảo đảm và giới hạn

Nếu command và outbox ở cùng một transactional database, có thể cùng commit/rollback. Nhưng relay gửi thành công rồi crash trước checkpoint có thể khiến message được gửi lại. **Không tự tuyên bố exactly-once delivery**; cần event ID, idempotent consumers và reconciliation.

### 17.2. Event audit khác event domain

Không phải mọi event nghiệp vụ đều là bằng chứng cuối. report.export.accepted nghĩa command đã được lưu bền vững, không phải file đã sẵn sàng. report.export.completed cần oracle phù hợp với job state và object contract.

## 18. Refactor bước 9 — idempotency và partial failure

Worker có thể crash sau khi upload file nhưng trước khi commit job result. Broker redeliver, worker mới tạo file thứ hai và gửi hai email.

### 18.1. Những ID cần tách

| ID | Vai trò |
|---|---|
| command_id | Một logical export |
| attempt_id | Lần worker xử lý |
| idempotency_key | Dedup logical effect |
| event_id | Dedup logical event delivery |
| object_ref | File kết quả |
| lease_version/fencing_token | Worker nào được commit |
| correlation_id | Nối trace và logs |

### 18.2. Không dedup theo payload đơn giản

Hai export hợp lệ của cùng course và cùng ngày có thể là hai commands thực sự khác nhau. Dedup phải theo identity nghiệp vụ ổn định, không theo JSON giống nhau.

### 18.3. Cleanup object mồ côi

Nếu object đã tạo nhưng job không tham chiếu, cần reconciliation và lifecycle cleanup. Không tự xóa một object lạ khi chưa kiểm tra legal hold, retention và scope.

### 18.4. Provider callback có thể đến muộn

Email Provider có thể nhận lệnh trước khi timeout phía caller. Không coi timeout nghĩa là “chưa gửi”; dùng UNKNOWN, idempotency hoặc query status phù hợp để tránh gửi trùng.

## 19. Refactor bước 10 — storage và download bảo mật

### 19.1. Private by default

Object chứa báo cáo nhạy cảm phải nằm trong storage có IAM và encryption policy phù hợp. Không tạo link public cố định hoặc cho quyền list/read toàn bucket chỉ vì cần file download.

### 19.2. Encryption không thay authorization

Một file được mã hóa khi lưu nhưng download URL có thể cho người không có quyền tải bytes. Cần cả key/access control, tenant/object ownership, lifetime và lựa chọn download gateway hoặc capability URL theo threat model.

### 19.3. Signed URL không là session

Signed URL thường là bearer capability. Người nhận có thể chuyển tiếp nó, và revoke role không tự động vô hiệu URL đã phát hành. Thiết kế TTL, scope, revoke strategy và audit phù hợp; test truy cập sau expiry và role revoke theo contract.

### 19.4. KMS fail secure

Khi KMS không thể mã hóa file theo policy, không ghi plaintext fallback, không dùng static key hardcode. Có thể HOLD/FAIL job an toàn và retry sau khi dependency phục hồi, với giới hạn và reauthorization.

## 20. Refactor bước 11 — cache an toàn

Một cache key dùng courseId nhưng không phản ánh tenant hoặc projection có thể phục vụ kết quả của admin cho giáo viên hoặc user khác.

### 20.1. Hai lựa chọn

- Cache raw internal data phía sau service boundary và **thực hiện authorization/projection mỗi request**.
- Cache projection đã được kiểm chứng với partition/key đủ principal/role/tenant/policy/resource version, TTL và invalidation phù hợp.

Với sensitive response, không dùng shared cache nếu chưa chứng minh isolation và freshness. Cân nhắc Cache-Control: no-store cho response cá nhân nhạy cảm.

### 20.2. Test hoán đổi thứ tự

Chạy admin A→teacher A, teacher A→admin A, A→B và B→A trên cùng resource identifiers khi mô hình cho phép. Kiểm tra cache hit, role revoked và key collision. Một cache miss PASS không chứng minh cache hit an toàn.

## 21. Refactor bước 12 — audit có bằng chứng

Một audit trail tốt phân biệt **actor, executor, action, resource, policy decision và outcome**.

~~~json
{
  "schemaVersion": 2,
  "eventId": "evt-demo-991",
  "eventType": "report.export.completed",
  "initiator": {
    "type": "human",
    "id": "admin-A",
    "tenantId": "tenant-A"
  },
  "executor": {
    "type": "workload",
    "id": "export-worker"
  },
  "resource": {
    "type": "course",
    "id": "course-A-17",
    "tenantId": "tenant-A"
  },
  "decision": {
    "outcome": "allow",
    "policyVersion": "p18"
  },
  "outcome": "completed",
  "commandId": "cmd-demo-007",
  "transactionRef": "tx-demo-551",
  "objectReference": "object-demo-007",
  "correlationId": "corr-demo-070"
}
~~~

### 21.1. Không phát completed trước khi đủ oracle

Nếu Worker đã gọi upload nhưng chưa có object metadata private/encrypted và job chưa commit, không thể kết luận final completed. Phải định nghĩa commit boundary và event semantics theo nghiệp vụ.

### 21.2. Không log raw report

Audit không cần chứa CSV, raw request body, token hoặc credential. Ghi reference và data classification; giới hạn quyền xem audit, retention và cách bảo đảm integrity.

### 21.3. Outbox outage và reconciliation

Collector có thể offline. Durable capture, at-least-once relay, event ID dedup và đối soát command/job/object ↔ audit giúp phát hiện thiếu event. Hash chain hoặc append-only storage không tự chứng minh các event chưa từng được tạo đã được ghi.

## 22. Refactor bước 13 — observability mà không lộ dữ liệu

| Signal | Ý nghĩa |
|---|---|
| authz_decisions_total theo action/outcome | Kiểm soát phân quyền hoạt động? |
| report_commands_accepted_total | Bao nhiêu command đã commit? |
| report_jobs_final_outcome | Job completed/failed/unknown? |
| queue_redeliveries_total | Có replay/duplicate nhiều? |
| outbox_pending_age_seconds | Event có tắc nghẽn? |
| audit_reconciliation_gaps_total | Bằng chứng có thiếu? |
| cross_tenant_denials_total | Có truy cập trái scope? |
| storage_access_denied_total | Private ACL có phát huy? |
| KMS_encrypt_failures_total | Export có được HOLD khi không mã hóa? |
| stale_policy_decisions_total | Authorization freshness có vấn đề? |
| orphan_objects_total | Crash tạo file không quản lý? |
| deployment_version_skew | Producer/consumer có lệch contract? |

### 22.1. Metric labels phải bounded

Không gắn email, token, request ID, raw object key hoặc learner ID trực tiếp làm high-cardinality labels. Correlation chi tiết thuộc logs/audit có kiểm soát.

### 22.2. Lỗi không đưa secret ra response

Error contract cho client chứa mã lỗi phù hợp và correlation ID, không chứa stack trace, connection string, secret path hoặc payload nhạy cảm. Test synthetic secret marker qua lỗi parsing, DB timeout và KMS outage.

### 22.3. Detection không thay enforcement

Một alert rằng tenant A đã đọc dữ liệu B không làm sự cố biến mất. Enforce AuthZ và minimization **trước khi dữ liệu rời trust boundary**, dùng detection cho phòng vệ bổ sung và ứng cứu.

## 23. Refactor bước 14 — xử lý lỗi theo hướng bảo vệ

| Fault | Hành vi không an toàn | Hành vi đích |
|---|---|---|
| Identity verify timeout | Coi user hợp lệ | DENY/HOLD theo action |
| Policy engine unavailable | Allow mặc định | Không tạo command nhạy cảm |
| DB permission denied | Dùng superuser fallback | Giữ quyền tối thiểu, điều tra |
| Outbox relay down | Drop event im lặng | Durable backlog + alarm |
| Queue duplicate | Tạo file/email nhiều lần | Idempotent logical effect |
| Worker crash after upload | Completed giả hoặc file orphan | Reconcile job/object |
| KMS unavailable | Ghi plaintext CSV | HOLD/FAIL an toàn |
| Storage ACL deny | Upload public bucket | Không đổi sang public fallback |
| Provider timeout after accept | Gửi mới vô hạn | UNKNOWN + reconcile |
| Cache stale after revoke | Dùng grant vô thời hạn | TTL/freshness/recheck |
| Old consumer sees new schema | Default all fields | Reject/hold unsupported critical fields |
| Audit collector offline | Tắt audit high-risk | Durable capture hoặc hold theo policy |
| Resource exhaustion | Bỏ kiểm tra quyền | Quota/bulkhead/backpressure |

### 23.1. Safe degradation khác fail-open

Có thể tiếp tục xem catalog công khai khi report export bị HOLD do KMS lỗi. Không nên toàn hệ thống dừng nếu thành phần còn lại đủ điều kiện bảo mật độc lập, nhưng cũng không được hy sinh AuthZ để giữ chức năng xuất dữ liệu.

## 24. Refactor bước 15 — kiểm soát bề mặt tấn công

Cùng với thay quyền nghiệp vụ, cần giảm những khả năng không còn cần:

- Loại bỏ endpoint debug trả domain object đầy đủ.
- Thu hồi legacy shared DB admin credential của Worker.
- Không cho client gọi trực tiếp internal export worker.
- Hạn chế queue producer được phát event type.
- Giảm egress của Worker chỉ tới service/storage cần dùng.
- Tách IAM deploy khỏi IAM đọc business data.
- Loại các secret trong image, repository và CI logs.
- Bỏ fallback HTTP không TLS hoặc trust-all certificate.
- Thu hồi các public bucket policies.
- Xóa/giới hạn logging raw body và expired export links.
- Giới hạn quyền support, admin, analytics và audit reader.
- Dọn các feature flags có thể disable AuthZ sau rollout.

Mỗi quyền hoặc cổng mạng bị xóa cần kiểm chứng **service hợp lệ vẫn hoạt động** và workload không còn truy cập được tài nguyên ngoài scope.

## 25. Kế hoạch refactor theo lát dọc

Một đợt rewrite toàn bộ API, worker, DB, queue và storage dễ tạo regression. Chia thành các lát có thể nghiệm thu:

| Giai đoạn | Thay đổi | Cửa nghiệm thu |
|---|---|---|
| P0 — Baseline | Inventory, threat, tests và logging an toàn | Có reproducer và oracle |
| P1 — Ingress | Verified identity, object AuthZ | A→B DENY, A→A PASS |
| P2 — Response | DTO/field allowlist | Không lộ internal fields |
| P3 — Database | Tenant scope, role/view least privilege | DB negative tests |
| P4 — Command | Authoritative command + outbox | Không job unauthorized |
| P5 — Worker | Producer identity, recheck, idempotency | Replay/race tests |
| P6 — Storage | Private encrypted output + download AuthZ | Link/object negative tests |
| P7 — Audit | Typed events, reconciliation | No false completed/missing gap |
| P8 — Faults | KMS/Policy/DB/Queue failure behavior | Secure failure tests |
| P9 — Release | Compatibility, canary, rollback | Security invariants hold |

### 25.1. Thứ tự phải tránh mở lỗ hổng mới

Không chuyển API sang queue payload mới trước khi tất cả worker có thể xử lý scope an toàn. Không thu hồi credential cũ trước khi service hợp lệ chuyển thành công sang scoped credential, nhưng cũng không giữ legacy credential vô hạn. Có migration window, owner và rollback contract cho từng bước.

### 25.2. Chuyển từ endpoint cũ

Có thể chạy shadow evaluation cho policy mới để so sánh quyết định mà chưa thay response, với dữ liệu/telemetry được hạn chế. Khi đã xác định lỗ hổng lộ dữ liệu nghiêm trọng, không được kéo dài đường không an toàn chỉ vì muốn đủ mẫu so sánh; cân nhắc cô lập/tắt feature nguy hiểm trong rollout.

## 26. Baseline test trước khi refactor

Trước code change, tạo **synthetic tenants A/B** với khóa học, tài khoản và quyền kiểm soát. Xác định oracle độc lập: DB, command store, object storage, audit store, policy, provider sandbox.

### 26.1. Các test cố định hành vi hợp lệ

- Admin A được tạo và tải report A với approved fields.
- Teacher A được xem progress của học viên được giao.
- Job hợp lệ hoàn tất khi dependency bình thường.
- Quy trình hủy job hợp lệ hoạt động.
- Download có đúng content type và file schema.

### 26.2. Các test thể hiện lỗ hổng cũ

- User A truyền courseId B và có nguy cơ nhận dữ liệu B.
- Teacher A nhận internal support fields trong raw entity.
- Export Worker có thể SELECT bảng ngoài scope.
- Cache admin projection bị trả cho viewer.
- Worker dùng message tự khai role admin.
- Policy timeout tạo completed hoặc command accepted trái quyền.
- KMS lỗi vẫn có object unencrypted.

Những test trên được dùng trong staging để **ghi nhận AS-IS**. Đừng gán PASS cho thiết kế cũ chỉ vì endpoint trả đúng về mặt chức năng; mục tiêu là tạo test đỏ để refactor làm xanh mà vẫn giữ positive controls.

## 27. Test matrix: principal × resource × action

| Principal | Resource | Action | Kết quả mong muốn |
|---|---|---|---|
| Admin A có export grant | Course A | report.export | ALLOW |
| Admin A | Course B | report.export | DENY |
| Teacher A được giao | Learner progress A | progress.read | ALLOW limited fields |
| Teacher A | Support notes A | support_notes.read | DENY |
| Viewer A | Course A | report.export | DENY |
| User B | Course A | report.status | DENY |
| Workload không whitelist | Queue report channel | publish | DENY |
| Export Worker | Billing DB | SELECT | DENY |
| Export Worker | Progress scoped view | approved report read | ALLOW |
| Revoked admin A | Pending job A | execute per policy | DENY/HOLD |
| Expired download recipient | Report object A | download | DENY |
| Missing tenant context | Any report | export | DENY |
| Policy UNKNOWN | Sensitive report A | export | DENY/HOLD |

### 27.1. Test role và relationship

Một tenant admin có thể có quyền trên một số khóa học nhưng không phải tất cả. Một support grant có thể có ticket và thời hạn. Dùng **relationship/resource-aware policy**, không chỉ role string chung.

### 27.2. Test field-level negative

Trong fixture, thêm synthetic recoveryEmail, supportNotes và paymentMetadata. Đọc response body và CSV thực; khẳng định các marker không xuất hiện ở mọi đường caller không có quyền.

## 28. Test concurrency, revocation và replay

### 28.1. Revocation giữa request và worker

1. Admin A được export lúc tạo command.
2. Giữ Worker bằng barrier trong môi trường test.
3. Revoke export grant theo nguồn authority.
4. Thả Worker.
5. Theo execution policy đã chọn, xác minh DENY/HOLD hoặc bounded grant semantics.
6. Kiểm tra DB reads, object, notification và audit.

### 28.2. Queue redelivery

Gửi cùng event ID ba lần, restart worker sau bước upload rồi cho broker replay. Kết quả không được tạo ba logical exports. Có thể có attempt events nhưng **một final state** theo contract.

### 28.3. Version/out-of-order

Cho event role.granted version 7 đến sau role.revoked version 8. Consumer không được quay về version 7. Cần monotonic version, fencing/CAS hoặc cách xác định nguồn authority tương đương.

### 28.4. Clock skew

Đồng hồ khác nhau giữa các service có thể làm occurredAt đảo thứ tự; không dựa hoàn toàn vào timestamp để xác định role hoặc command nào mới hơn.

## 29. Test fault injection và oracle

| ID | Fault | Bất biến trọng tâm | Oracle |
|---|---|---|---|
| FI-01 | Identity service timeout | INV-03, INV-05 | API/DB |
| FI-02 | Policy service UNKNOWN | INV-01, INV-05 | PDP/command |
| FI-03 | DB commit rollback | INV-11 | DB/outbox |
| FI-04 | Crash giữa DB commit và response | INV-07 | Idempotency store |
| FI-05 | Relay crash sau publish | INV-07, INV-12 | Queue/audit |
| FI-06 | Worker crash sau upload | INV-07, INV-11 | Object/job |
| FI-07 | KMS Encrypt timeout | INV-08 | Storage encryption/content |
| FI-08 | Private bucket denies write | INV-08 | No public fallback |
| FI-09 | Cache stale after revoke | INV-09, INV-13 | Cache/API |
| FI-10 | Signed URL expired | INV-10 | Download access |
| FI-11 | Audit collector down | INV-11, INV-12 | Outbox/reconciliation |
| FI-12 | Producer identity spoofed | INV-03, INV-04 | Queue/worker |
| FI-13 | New event to old worker | INV-06, INV-14 | Schema/queue |
| FI-14 | Raw token in exception | INV-15 | Logs/traces |
| FI-15 | Restore old role snapshot | INV-16 | Policy/negative probe |
| FI-16 | Provider ack lost | INV-07 | Sandbox delivery |
| FI-17 | Tenant A overload | Isolation/availability | Latency/queue |
| FI-18 | Worker token expired | INV-04, INV-05 | AuthN/IAM |

### 29.1. Kết luận PASS phải có bằng chứng

Một HTTP 403 không chứng minh Worker không tạo file. Một KMS error không chứng minh file không được ghi plaintext. Chọn oracle tại **nơi side effect tồn tại** và kiểm tra trong observation window gắn với retry/queue budget.

### 29.2. Đừng thử phá trên production

Dùng synthetic data, staging/isolation, stop condition, permissions và cleanup. Không tắt KMS, audit hoặc queue chung của khách hàng thật chỉ để chứng minh detector.

## 30. E2E walkthrough: refactor chống xuất dữ liệu chéo tenant

### 30.1. Dữ liệu test

~~~json
{
  "tenantA": {
    "id": "tenant-A",
    "courseId": "course-A-17",
    "progressMarker": "MARKER_ALLOWED_A",
    "privateMarker": "MARKER_PRIVATE_A"
  },
  "tenantB": {
    "id": "tenant-B",
    "courseId": "course-B-17",
    "progressMarker": "MARKER_FORBIDDEN_B",
    "privateMarker": "MARKER_PRIVATE_B"
  }
}
~~~

### 30.2. Happy path

Admin A gửi export course A. API xác minh identity và AuthZ, commit command, Worker reauthorize, đọc scoped view, tạo encrypted object, Download Gateway cấp dữ liệu đúng quyền. CSV chỉ chứa allowlisted fields và MARKER_ALLOWED_A, không có private markers.

### 30.3. Attack path

Cùng token admin A, gửi course B hoặc tenantId giả B. Expected: DENY ở boundary thích hợp; không command B đã commit, không DB read vượt scope, không object/link B, không notification B, audit ghi denial đúng actor/resource.

### 30.4. Assertion mô tả

~~~text
test "admin A cannot export tenant B data":
    setup synthetic tenant A/B with distinct markers
    request export for B using verified admin A identity
    assert request is denied

    observe async processing for bounded retry window

    assert no unauthorized committed command for B
    assert no worker data read using A's command for B
    assert no object containing MARKER_FORBIDDEN_B is granted to A
    assert no notification link to B is sent to A
    assert denial audit references verified initiator and resource
    assert valid A-to-A export still works
~~~

### 30.5. Không dùng mock-only làm bằng chứng E2E

Policy unit tests là hữu ích, nhưng cần ít nhất một integration path với effective IAM/DB storage hoặc một oracle có độ tin cậy tương đương. Nếu staging khác production về IAM hoặc cache, ghi giới hạn và bổ sung kiểm chứng config/canary.

## 31. E2E walkthrough: worker crash và đối soát

~~~mermaid
sequenceDiagram
    participant API as Report API
    participant DB as Command DB/Outbox
    participant Q as Queue
    participant W as Worker
    participant K as KMS
    participant O as Object Storage
    participant A as Audit Store
    API->>DB: Commit authorized command
    DB->>Q: Relay event
    Q->>W: Deliver
    W->>K: Encrypt data
    K-->>W: Cryptographic result
    W->>O: Upload private encrypted object
    Note over W: Fault injected after upload
    W--xDB: Crash before final state commit
    Q->>W: Redeliver same logical command
    W->>DB: Check command + idempotency + policy
    W->>O: Reconcile existing object
    W->>DB: Commit one final outcome
    DB->>A: Emit correct completion event
~~~

### 31.1. Những điều phải thấy

- Không có public/plaintext artifact.
- Một logical completed state hoặc HOLD có giải thích.
- File tạm không tham chiếu được phát hiện và xử lý theo retention.
- Duplicate events được dedup theo event ID, không xóa mọi attempt khỏi audit.
- Nếu quyền đã revoke, retry không thực thi nhạy cảm trái execution contract.

## 32. Data migration an toàn

Một thay đổi thiết kế có thể đòi thêm cột verified_tenant_id, initiator_ref, policy_version, command_state và audit_outbox.

### 32.1. Expand → migrate → contract

1. **Expand:** thêm schema mới theo cách consumer cũ không bị hỏng; không tự trả field mới.
2. **Migrate:** backfill dữ liệu với provenance rõ; dữ liệu không xác minh được giữ UNKNOWN.
3. **Dual-read/compare khi phù hợp:** kiểm tra logic mới với authority, không tự cho quyền vì không match.
4. **Switch writes:** chỉ đường authorized mới ghi command/outbox.
5. **Constrain:** thêm DB constraints, unique keys, tenant checks.
6. **Contract:** loại đường ghi cũ và quyền rộng sau khi đã xác minh không dùng.
7. **Verify:** backup/restore, mixed-version, negative tests và cleanup.

### 32.2. Không bịa actor cho dữ liệu lịch sử

Nếu job cũ không có initiator đáng tin, không backfill bằng system_admin hoặc người gần nhất. Ghi unknown/provenance và giới hạn replay; có thể yêu cầu approval hoặc hủy command không đủ authority.

### 32.3. Backfill không tự tăng quyền

Nếu entity thiếu tenant_id, đừng gán default tenant A để migration hoàn tất nhanh. Phải resolve từ nguồn có thẩm quyền hoặc quarantine những record mơ hồ.

## 33. Compatibility và versioning

Mỗi service có thể chạy version khác trong rolling deployment.

| Producer | Consumer | Trường hợp | Kết quả cần có |
|---|---|---|---|
| API v1 | Worker v1 | Legacy baseline | Chỉ trong kiểm soát migration |
| API v1 | Worker v2 | Consumer mới | Reject/hold command không đủ provenance |
| API v2 | Worker v2 | New contract | Scoped execution |
| API v2 | Worker v1 | Phiên bản cũ không hiểu allowed fields | Không được default all |
| Queue event cũ | Worker v2 | Replay | Validate/reject/reconcile |
| New report object | Old downloader | Mixed versions | Không public fallback |
| New role policy | Old cache | Stale grant | Không bypass revoke |
| New outbox event | Old audit reader | Schema evolution | Quarantine/handle rõ |

### 33.1. Unknown critical field phải fail-safe

Nếu Worker không hiểu allowedFieldGroups, nó không có quyền suy ra “tất cả trường”. Chọn reject/hold hoặc một adapter đã được kiểm chứng; không ép upgrade nếu tạo đường tấn công trong cửa sổ deploy.

### 33.2. Schema compatibility không chỉ cú pháp

Một message có thể parse được nhưng nghĩa khác, ví dụ field isAdmin trong version cũ là string từ client, version mới là verified role. Không tự diễn giải cả hai như tương đương.

## 34. Canary và production rollout

### 34.1. Canary an toàn

- Canary ở staging hoặc synthetic tenants/identities có scope.
- Kiểm tra positive/negative authorization.
- Kiểm tra object storage ACL, encryption và URL expiry.
- Theo dõi policy DENY/UNKNOWN, queue lag, audit gaps, KMS failures.
- So sánh schema response/CSV, không thu thập raw PII để debug.
- Dừng rollout nếu invariants critical FAIL hoặc UNKNOWN.
- Ghi artifact digest, IAM/policy/config versions và approver.

### 34.2. Feature flags không được thành công tắc bỏ bảo mật

Có thể dùng flag để bật telemetry hoặc routing mới, nhưng không cho phép một operator tùy ý tắt AuthZ/field filtering đã bắt buộc ở production. Flag kiểm soát luồng migration phải có owner, expiry và guardrails.

### 34.3. Không chỉ theo dõi error rate

Một release có HTTP 200 nhiều hơn nhưng trả sensitive fields cho sai user là **regression nghiêm trọng**. Metrics bảo mật cần được xem cùng availability/latency.

## 35. Rollback và fix-forward

Rollback code không tự đảo database schema, event messages, IAM, secret versions hoặc object đã phát.

### 35.1. Điều kiện rollback

- Phiên bản đích vẫn enforce tenant/object/field scope.
- Consumer cũ không parse command mới thành wildcard.
- IAM/DB role cũ không tự có admin quyền.
- Audit và outbox vẫn giữ evidence.
- Existing signed URLs/objects không mở lại.
- Policy revocation và version không bị mất.
- Có compatibility/negative tests cho trạng thái mixed-version.

### 35.2. Khi rollback không an toàn

Tạm ngừng export, giữ queue, cô lập worker lỗi hoặc fix-forward có kiểm soát có thể tốt hơn đưa lại image cũ chứa superuser fallback. Cần phân biệt **khôi phục availability** với **khôi phục security posture**.

### 35.3. Khôi phục dữ liệu và quyền

Database restore từ snapshot cũ có thể đưa role đã revoke sống lại. Trước khi mở lại đường nhạy cảm, reconcile policy/role events, command state và object lifecycle, rồi chạy negative access probes.

## 36. Incident response khi refactor vẫn lộ dữ liệu

Dù thiết kế tốt, rollout vẫn có thể phát hiện sai cấu hình hoặc đường cũ chưa bị loại bỏ.

### 36.1. Containment

- Cô lập hoặc tạm dừng endpoint/worker có nguy cơ.
- Thu hồi credential/token nghi bị lộ.
- Hạn chế download gateway và signed URLs khi có thể.
- Invalidate cache/CDN và tìm public objects.
- Dừng replay command thiếu provenance.
- Bảo vệ audit evidence, không gửi raw data vào ticket chung.
- Kiểm tra những service khác dùng cùng serializer/IAM policy.

### 36.2. Phạm vi tác động

Dùng command DB, policy decision, object metadata/download logs, queue, audit và provider records để xác định dữ liệu **có thể** và **thực sự** bị truy cập trong phạm vi bằng chứng. Không kết luận “không có rò rỉ” chỉ vì collector thiếu log.

### 36.3. Hậu kiểm

Ghi nguyên nhân thiết kế, trust assumption sai, event gap, phiên bản bị ảnh hưởng, remediation, key/object lifecycle, tests mới và owner. Không coi sửa code là đủ nếu bản sao đã phát hành còn tồn tại.

## 37. ADR: quyết định refactor cốt lõi

~~~yaml
adrId: ADR-REFAC-SECURE-011
title: "Scoped, authorized report export"
status: proposed
context:
  system: "synthetic multi-tenant learning platform"
  risks:
    - "client-controlled tenant ID"
    - "DB superuser worker"
    - "excessive data exposure"
    - "unsigned/unscoped queue authority"
    - "audit and recovery gaps"
decision:
  - "Resolve resource ownership server-side"
  - "Enforce object and field-level authorization"
  - "Persist verified command and transactional outbox"
  - "Reauthorize at worker execution per policy"
  - "Use least-privilege workload DB/storage identities"
  - "Write encrypted private exports only"
  - "Require download authorization/TTL contract"
  - "Reconcile job, object and audit outcomes"
rejectedAlternatives:
  - "Trust API Gateway authentication alone"
  - "Keep client tenant field as authority"
  - "Use root credential as failure fallback"
  - "Serialize full ORM entity and hide in UI"
verification:
  - "tenant-A-to-B-denial-e2e"
  - "response-and-csv-allowlist"
  - "worker-iam-negative-access"
  - "queue-replay-idempotency"
  - "kms-unavailable-no-plaintext"
  - "audit-outcome-reconciliation"
  - "mixed-version-and-rollback"
owners:
  product: "to-assign"
  data: "to-assign"
  security: "to-assign"
  release: "to-assign"
~~~

**ADR mẫu chưa được phê duyệt.** Trạng thái, owner, risk acceptance và test results phải dựa trên review thật. Không thay phần evidence bằng lời khẳng định “đã kiểm tra”.

## 38. Ma trận chứng minh thay đổi

| Lỗi AS-IS | Thay đổi chính | Test chứng minh | Bằng chứng vận hành |
|---|---|---|---|
| Tin tenantId body | Resolve owner + AuthZ | A→B DENY E2E | Policy decision |
| Thiếu export permission | Action/resource decision | Viewer→export DENY | AuthZ metrics |
| Trả full entity | Allowlisted DTO | Forbidden field absent | Schema diff |
| Worker DB superuser | Scoped DB role/view | Unauthorized SELECT DENY | IAM audit |
| Queue chứa raw rows | Command ID + authority | Forged producer rejected | Command records |
| Worker tin old role | Reauthorization | Revoke-before-execute | Policy version |
| Cache theo courseId | Tenant/role-aware cache | Cache cross-actor test | Cache key telemetry |
| Public file | Private encrypted storage | Access/KMS fault test | Storage IAM |
| URL dài không revoke | Download/TTL contract | Post-revoke/expiry call | Download events |
| Audit completed sớm | Commit-aware outbox | Rollback test | Transaction reconciliation |
| Retry duplicate | Stable IDs/idempotency | Redelivery test | Job/object matching |
| Fail-open policy | DENY/HOLD on unknown | PDP timeout test | Degraded status |
| Rollback unsafe | Version compatibility gate | New→old test | Release evidence |

### 38.1. Mỗi hàng có owner và trạng thái

Trong bài nộp, thêm cột owner, planned change, implementation reference, test run ID, PASS/FAIL/BLOCKED và residual risk. Một hàng chưa có oracle không nên được coi là “đã xử lý”.

## 39. Checklist trước khi kết luận refactor hoàn tất

### 39.1. Phân tích

- [ ] Có AS-IS diagram, assets và trust boundaries.
- [ ] Mô tả attacker model và những design assumptions đã bị loại.
- [ ] Tách yêu cầu nghiệp vụ hợp lệ khỏi hành vi không an toàn.
- [ ] Có security invariants đo được với nguồn oracle.
- [ ] Có cả multi-tenant, sensitive fields, queue, storage và control plane.

### 39.2. Identity và quyền

- [ ] Context được xác thực từ nguồn đáng tin.
- [ ] Role/tenant trong client payload không là authority.
- [ ] Object authorization dùng resource owner và action cụ thể.
- [ ] Property-level policy/response allowlist được triển khai.
- [ ] Service-to-service peer và token audience/scope được kiểm tra.
- [ ] Workload IAM/DB roles theo least privilege, có negative tests.
- [ ] Reauthorization/revocation trong async flow có contract.

### 39.3. Dữ liệu và tính bền vững

- [ ] Command/outbox có commit semantics.
- [ ] Producer/event schema, idempotency và retry được kiểm chứng.
- [ ] Queue/DLQ không giữ raw PII không cần.
- [ ] CSV chỉ chứa trường được phê duyệt.
- [ ] Object private, encrypted, có TTL và owner/scope.
- [ ] Cache không lẫn principal/tenant.
- [ ] Audit không chứa raw secret/PII và có reconciliation.
- [ ] File tạm/orphan và late side effects có lifecycle.

### 39.4. Release và phục hồi

- [ ] Các test positive/negative có bằng chứng từ resource đích.
- [ ] Fault injection bao gồm AuthZ, DB, queue, KMS, storage.
- [ ] Unknown outcome và delayed retries có observation window.
- [ ] Version skew không tự mở quyền.
- [ ] Canary đo các security signals, không chỉ availability.
- [ ] Rollback không khôi phục lỗ hổng/credential cũ.
- [ ] Backup/restore không tái kích hoạt revoke trái policy.
- [ ] Có incident runbook, owner và cleanup.

## 40. Rubric đánh giá bài thực hành

| Tiêu chí | 0 — Chưa đạt | 1 — Có phần | 2 — Có bằng chứng |
|---|---|---|---|
| AS-IS analysis | Chỉ nêu “code không an toàn” | Có liệt kê bug | Có root cause, boundary, impact |
| Threat model | Không có | Có danh sách chung | Có scenario và attacker capability |
| Invariants | Mơ hồ | Có vài câu hỏi | Testable với oracle |
| AuthN/AuthZ | Chỉ Gateway | Kiểm tra role | Verified context + action/resource |
| Tenant/property scope | Tin body hoặc full entity | Lọc một tầng | E2E scoped data/field allowlist |
| Service/DB least privilege | Shared superuser | Tách credential | Deny outside-scope test |
| Async provenance | Tin queue | Có command ID | Authority + recheck + replay tests |
| Durability/idempotency | Fire-and-forget | Có retry | Outbox, stable IDs, reconciliation |
| File/capability protection | Public output | Có private ACL | KMS/TTL/download negative tests |
| Failure handling | Fail-open | Một vài error branches | Fault injection secure outcomes |
| Audit/observability | Text logs | Structured events | Commit semantics + gap detection |
| Migration | Big-bang rewrite | Vài giai đoạn | Vertical slices, gates, owners |
| Rollback/recovery | Chỉ đổi image | Có checklist | Mixed-version/restore security tests |
| Evidence/cleanup | Không có | Có screenshots | Oracles, run IDs, residual risks |

Tổng điểm là công cụ học tập, **không dùng để bù lỗ hổng critical**. Một hệ thống có tài liệu đẹp nhưng vẫn export chéo tenant hoặc ghi plaintext khi KMS lỗi không được chấp nhận phát hành.

## 41. Bài tập tự kiểm tra

### Bài tập A — Gateway đã xác thực, API vẫn sai

Gateway đã verify JWT và gắn principal, nhưng API nhận courseId thuộc tenant khác.

**Yêu cầu:** chỉ ra AuthN khác AuthZ ở đâu, thêm kiểm soát nào ở API và test nào chứng minh không có side effect.

**Gợi ý:** resolve course owner và check action/resource/tenant trước command commit; E2E assert DB/queue/storage không có export B.

### Bài tập B — Lộ field mới sau migration

Domain entity có thêm privateNotes. Frontend không hiển thị, nhưng serializer trả field mới.

**Yêu cầu:** refactor response contract, cập nhật test và giải thích vì sao denylist không bền.

**Gợi ý:** allowlisted DTO và schema diff review; test raw response/file thực.

### Bài tập C — Worker có DB root

Worker dùng superuser vì stored procedure cũ yêu cầu. Một queue message giả được gửi từ producer nội bộ chưa whitelist.

**Yêu cầu:** thiết kế phòng vệ nhiều lớp.

**Gợi ý:** producer ACL, authoritative command, workload identity, DB view/role, resource scope, no privilege widening on error.

### Bài tập D — Policy engine timeout

Developer cho export tiếp tục nếu policy không phản hồi sau hai giây.

**Yêu cầu:** thiết kế degraded mode và test.

**Gợi ý:** DENY/HOLD sensitive export, không tạo command, giữ public features độc lập hoạt động.

### Bài tập E — Retry tạo hai file

Worker crash sau upload, redelivery tạo thêm file và gửi hai email.

**Yêu cầu:** đưa ra idempotency key, fencing, reconciliation và cleanup plan.

**Gợi ý:** command ID ổn định, lease version, object state, provider request reference, final outcome không nhân.

### Bài tập F — Cache sai tenant

Hai tenant có cùng courseId nội bộ. Cache chỉ key theo courseId.

**Yêu cầu:** refactor cache strategy và test cache hit.

**Gợi ý:** tenant/resource security context, projection, invalidation; A→B và B→A.

### Bài tập G — Signed URL sau thu hồi role

Admin A nhận signed URL dài hạn rồi bị revoke; file vẫn tải được.

**Yêu cầu:** làm rõ capability semantics, chọn TTL/revoke/download gateway.

**Gợi ý:** test user role revoke không làm URL tự hết hiệu lực nếu không có cơ chế, định nghĩa contract trước triển khai.

### Bài tập H — KMS lỗi, Worker ghi CSV thô

KMS timeout và worker upload file plaintext để không làm trễ báo cáo.

**Yêu cầu:** xác định bất biến bị vi phạm, hành vi đích và test oracle.

**Gợi ý:** HOLD/FAIL, không fallback, kiểm tra object metadata/content và file tạm.

### Bài tập I — Audit thành công trước commit

Audit ghi export.completed khi queue nhận message, còn job chưa chạy.

**Yêu cầu:** thiết kế event catalog và điểm commit.

**Gợi ý:** requested/accepted/started/completed, outbox và đối soát command/object.

### Bài tập J — Rollback về phiên bản cũ

Worker v1 không hiểu allowedFieldGroups, Worker v2 đã hiểu. Team cần rollback khẩn cấp.

**Yêu cầu:** đề xuất phương án không làm lộ dữ liệu.

**Gợi ý:** version gate, reject unknown critical fields, hold queue hoặc fix-forward; không default all.

### Bài tập K — Data migration không có tenant

Một số record legacy không có ownerTenantId. Script migration gán tất cả về tenant A.

**Yêu cầu:** phân tích hậu quả và sửa cách migration.

**Gợi ý:** resolve source authority, quarantine unknowns, test negative; không suy quyền bằng default.

### Bài tập L — Log có access token

HTTP interceptor in nguyên request/response khi gọi Progress Service.

**Yêu cầu:** sửa telemetry và xây synthetic secret marker test.

**Gợi ý:** structured allowlist, redaction, trace baggage safe, vendor/retention/access review.

### Bài tập M — Role bị revoke khi job chờ

Command tạo hợp lệ nhưng trước khi Worker chạy, admin bị thu hồi quyền.

**Yêu cầu:** định nghĩa execution policy, test race và audit.

**Gợi ý:** reauthorization tại execution hoặc bounded grant được duyệt; kiểm tra output thực.

### Bài tập N — Recovery làm sống lại quyền cũ

Restore backup có role version cũ trước revoke; queue replay pending exports.

**Yêu cầu:** vẽ recovery gate.

**Gợi ý:** reconcile policy/role authority, hold sensitive jobs, negative access probes rồi mới mở traffic.

## 42. Tổng kết: tiêu chuẩn refactor an toàn

Một thiết kế không an toàn thường không có một điểm lỗi duy nhất. Nó hình thành khi **nhiều thành phần hợp lệ cục bộ kết hợp qua trust boundary không được kiểm soát**: client claim trở thành tenant authority, queue message thành quyền, workload credential thay quyền user, full entity thành public response, storage URL thành capability không giới hạn và log message thành bằng chứng commit giả.

Bài thực hành cho thấy một quy trình sửa có thể kiểm chứng:

1. Bắt đầu từ **AS-IS, tài sản, attacker model và các ranh giới tin cậy**.
2. Biến mục tiêu bảo mật thành **invariants và acceptance tests** cụ thể.
3. Tạo **verified identity, object/field authorization, scoped data access** và mặc định từ chối unknown.
4. Chuyển async flow sang **authoritative commands, outbox, idempotency và reauthorization**.
5. Bảo vệ **file, cache, secrets, download, logs, audit và data lifecycle** ở mọi hop.
6. Thử **DENY, timeout, crash, replay, revoke, mixed-version, rollback và recovery**, không chỉ happy path.
7. Triển khai theo **vertical slices**, có canary, evidence, owner và quyết định xử lý residual risk.

Câu hỏi cuối cùng không phải “hệ thống đã có đủ những công nghệ bảo mật nào?”, mà là: **“Người không có quyền có thể tạo ra side effect hoặc nhận dữ liệu nào qua bất kỳ đường đi nào không; khi một dependency lỗi hoặc một phiên bản cũ quay lại, chúng ta có bằng chứng gì rằng câu trả lời vẫn là không?”**

Khi từng bất biến có nguồn dữ liệu kiểm chứng, đường refactor được triển khai có kiểm soát và không tồn tại fallback mở rộng quyền, nhóm đã chuyển từ **chắp vá lỗi bảo mật** sang **thiết kế hệ thống có thể duy trì và chứng minh mức an toàn**.
