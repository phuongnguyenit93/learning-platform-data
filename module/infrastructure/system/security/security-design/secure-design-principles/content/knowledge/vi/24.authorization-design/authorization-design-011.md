# Kiểm thử authorization matrix

## 1. Vì sao cần một authorization matrix thay vì vài ca kiểm thử quyền?

**Authorization (phân quyền)** trả lời câu hỏi: *chủ thể nào được thực hiện hành động nào trên tài nguyên nào, trong điều kiện nào?* Khi một ứng dụng có nhiều vai trò, tenant, trạng thái nghiệp vụ, service nội bộ và đường xử lý bất đồng bộ, một phép kiểm tra kiểu `if role == "admin"` không thể diễn đạt hết chính sách.

**Authorization matrix** là một bảng có cấu trúc dùng để biểu diễn **các tổ hợp điều kiện cần kiểm thử** và **kết quả quyền mong đợi**. Mỗi hàng phải có đủ thông tin để thực hiện một ca kiểm thử và đối chiếu với một chính sách có thẩm quyền: principal, action, resource, quan hệ, tenant, state, context, entry path và expected result.

Ví dụ, một giảng viên `teacher-A` đăng nhập thành công và xem được điểm của lớp mình phụ trách. Điều này **không** có nghĩa họ được sửa điểm sau khi lớp đã khóa, xem điểm của trường khác hoặc cấp quyền quản trị. Nếu bộ test chỉ có tình huống “teacher login → HTTP 200”, nó đã bỏ qua phần lớn rủi ro phân quyền.

Một matrix tốt trả lời được:

- **Ai** có quyền và nguồn xác minh principal là gì?
- **Hành động** là đọc, sửa, duyệt, xuất báo cáo, cấp quyền hay xóa?
- **Tài nguyên cụ thể** thuộc ai, tenant nào, trạng thái nào?
- Có **quan hệ** như owner, teacher-of, reviewer-of hoặc membership đang còn hiệu lực không?
- Đường gọi là **REST, gRPC, GraphQL, queue/worker, admin hay DB primitive**?
- Kết quả đúng là **ALLOW, DENY hay ERROR/CONFLICT**, và **side effect** cuối cùng phải như thế nào?
- Khi bị từ chối, liệu database, file, queue, KMS hoặc cache vẫn bị thay đổi trái quyền không?

> **Mục tiêu cốt lõi:** không chỉ chứng minh các request hợp lệ hoạt động, mà còn chứng minh *các tổ hợp không được phép không thể tạo side effect trái chính sách*, kể cả khi đi qua đường xử lý phụ hoặc xảy ra lỗi.

### 1.1. Kết quả học tập

Sau bài này, người học có thể:

1. Trích xuất security objectives và **authorization invariants** thành các hàng test có expected results rõ.
2. Thiết kế matrix theo **subject × action × resource × relationship × tenant × state × entry point × time/failure**.
3. Tách **authentication** khỏi authorization; phân biệt quyền user, workload, delegated authority và quyền DB/KMS của executor.
4. Dùng **independent oracle** và fixtures để tránh test chỉ lặp lại lỗi của policy implementation.
5. Viết test dạng bảng, property-based, model-based, metamorphic, integration và end-to-end.
6. Phát hiện BOLA/IDOR, broken function-level authorization, cross-tenant, field-level leakage, confused deputy và privilege escalation.
7. Kiểm thử stale policy, cache, token expiry, revocation, TOCTOU, replay, lỗi PDP và fail securely.
8. Đo coverage có ý nghĩa, phát hiện policy drift khi thêm API, role, tenant hoặc đường thực thi.

Bài thuộc chương **Authorization design**, module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`. Phạm vi thực hành là vận dụng **least privilege, secure defaults, defense in depth, fail securely**, nhận diện trust boundaries, giảm bề mặt tấn công và đánh giá quyết định kiến trúc trước triển khai.

## 2. Phân biệt authentication test với authorization test

**Authentication (AuthN)** xác minh danh tính/caller credential; **authorization (AuthZ)** kiểm tra principal được làm action cụ thể trên resource cụ thể hay không. Trong một hệ thống an toàn, hai kết quả thường cần test riêng.

| Ca kiểm thử | Authentication | Authorization | Kết quả cần |
| --- | --- | --- | --- |
| Không token gọi API điểm riêng | Thiếu bằng chứng | Không có principal user hợp lệ để đánh giá | Từ chối, không lộ dữ liệu. |
| Token sai chữ ký hoặc sai audience | Không hợp lệ với API | Không dùng claims để cấp quyền | Từ chối. |
| Teacher đã login, đọc grade lớp đang dạy | Hợp lệ | ALLOW nếu quan hệ/resource/state đúng | Trả đúng field được phép. |
| Teacher đã login, đọc grade tenant khác | Hợp lệ | DENY | Không trả grade, kể cả qua cache. |
| Workload có mTLS hợp lệ, gọi KMS Sign không được cấp | Xác thực workload thành công | DENY theo action/key/job | Không có chữ ký. |
| Anonymous đọc catalog công khai | Không có login; anonymous context | Có thể ALLOW theo policy public | Chỉ trả nội dung công khai. |

Đừng mô tả mọi lỗi permission là “token không hợp lệ”. Token có thể hoàn toàn hợp lệ nhưng principal không có entitlement hoặc không có quan hệ với tài nguyên. Ngược lại, một `ID token` OIDC có chữ ký hợp lệ **không mặc định là access token đúng audience cho resource API**.

### 2.1. Thứ tự kiểm thử

Đối với protected operation thường có luồng:

```mermaid
flowchart TD
    INPUT["Request / message"]
    IDENT{"Credential và nguồn identity hợp lệ?"}
    PRINC["Verified principal"]
    RESOURCE["Resource + tenant + state có thẩm quyền"]
    POLICY{"Action / resource policy?"}
    GUARD["State, revision, approval, delegation guard"]
    EXEC["Least-privilege guarded effect"]
    DENY["DENY / ERROR: không side effect trái quyền"]
    OUT["Authorized response / committed outcome"]

    INPUT --> IDENT
    IDENT -->|"No"| DENY
    IDENT -->|"Yes"| PRINC --> RESOURCE --> POLICY
    POLICY -->|"DENY / ERROR"| DENY
    POLICY -->|"Explicit ALLOW"| GUARD
    GUARD -->|"Invalid / stale"| DENY
    GUARD -->|"Valid"| EXEC --> OUT
```

Sơ đồ là mẫu lý luận. Với public catalog, principal có thể là anonymous; với scheduler, là workload principal. Điều kiện không đổi: **không được gán identity/authority đáng tin từ dữ liệu không được xác minh**, và protected effect chỉ thực hiện khi điều kiện được thỏa.

## 3. Bắt đầu từ security objectives, không bắt đầu từ status code

Matrix tốt phải dựa trên **security specification**. Không nên lấy hành vi hiện tại của một endpoint rồi suy rằng chính nó là expected result; như vậy một bug có thể biến thành “yêu cầu” của test.

### 3.1. Ví dụ security objectives cho nền tảng học tập

> **OBJ-AUTH-01 – Tenant isolation:** Actor thuộc tenant A không đọc, sửa hoặc xuất dữ liệu riêng tenant B chỉ nhờ biết identifier, token hợp lệ hay truy cập đường nội bộ.

> **OBJ-AUTH-02 – Resource relationship:** Chỉ teacher đang được phân công lớp L được sửa điểm nháp của lớp L; học viên chỉ xem phần điểm của mình mà policy cho phép.

> **OBJ-AUTH-03 – Workflow:** Chỉ reviewer độc lập và có quyền mới duyệt batch đúng revision; chỉ batch được duyệt đúng revision mới có thể chuyển trạng thái `PUBLISHED`.

> **OBJ-AUTH-04 – Privileged execution:** Report Worker chỉ chạy job đã phê duyệt trong scope và thời hạn; Certificate Issuer không ký payload tùy ý theo yêu cầu một workload không có quyền.

> **OBJ-AUTH-05 – Failure security:** `DENY`, `ERROR`, thiếu identity, quan hệ hoặc approval không được biến thành `ALLOW`; không có side effect trái quyền trong DB/KMS/queue.

> **OBJ-AUTH-06 – Authorization completeness:** Mọi entry path tới cùng protected action có enforcement tương đương hoặc quy trình admin được thiết kế rõ, không bypass qua GraphQL, gRPC, worker hoặc migration.

### 3.2. Authorization invariant

Viết invariant theo kết quả mà hệ thống **phải luôn giữ**, ví dụ:

```text
For every committed grade edit:
  there existed a verified actor
  AND actor had grades:edit-draft permission on that grade
  AND grade belonged to actor's authorized tenant/class scope
  AND grade status was OPEN at the allowed consistency point
  AND edited revision matched the expected revision
  AND the update did not change server-owned fields.
```

Đây là phát biểu có thể biến thành test. **“Controller gọi `isTeacher()`” không phải invariant**, bởi một đường worker có thể không dùng controller nhưng vẫn sửa cùng dữ liệu.

### 3.3. Từ objective đến test evidence

| Objective | Biên cần thử | Evidence đạt |
| --- | --- | --- |
| Không truy cập cross-tenant | REST, GraphQL, cache, export, worker | Không có row/file/response/event của tenant sai. |
| Không sửa sau khóa | Concurrent API calls và DB commit | Status/revision guard ngăn update. |
| Không tự phê duyệt | Policy, workflow, job | Creator không trở thành reviewer đủ điều kiện. |
| Workload ít quyền | Internal API, DB, broker, KMS | Credential hạn chế thực sự bị từ chối tại callee. |
| Fail secure | PDP/IdP/PIP timeout và malformed context | Không phát sinh `ALLOW` hoặc side effect. |

## 4. Xác định các chiều của authorization matrix

Một test matrix không đơn giản là một bảng **role × endpoint**. Những hệ thống hiện đại thường cần ít nhất các chiều sau.

| Chiều | Giá trị mẫu | Vì sao quan trọng? |
| --- | --- | --- |
| **Subject / actor** | Anonymous, learner, teacher, reviewer, admin, service account, revoked principal | Kiểm ai được phép. |
| **Authentication state** | Valid, missing, expired, wrong issuer/audience, step-up insufficient | Không được dựng authority từ token không hợp lệ. |
| **Action** | Read, edit, approve, publish, export, grant, revoke, delete | Một quyền không tự chuyển sang quyền khác. |
| **Resource** | Grade, batch, certificate, user, export job, KMS key | Cùng action có policy khác nhau theo loại tài sản. |
| **Relationship** | Owner, assigned teacher, reviewer, member, unrelated | Chặn BOLA/IDOR khi cùng role nhưng không có quan hệ. |
| **Tenant / scope** | Same tenant, cross-tenant, shared resource, tenant switch | Chặn phá vỡ isolation. |
| **Resource state** | DRAFT, OPEN, APPROVED, LOCKED, PUBLISHED, REVOKED | Quyền phụ thuộc vòng đời. |
| **Policy/approval context** | Current revision, stale approval, SoD passed/failed | Ngăn lợi dụng approval cũ hoặc tự duyệt. |
| **Entry path** | REST, GraphQL, gRPC, queue, batch, admin, data access | Tìm đường bypass enforcement. |
| **Time/freshness** | New role, revoked, expired job, stale token/cache | Quyền thay đổi theo thời gian. |
| **Failure condition** | PDP unavailable, DB conflict, identity store timeout | Kiểm fail securely. |
| **Expected outcome** | ALLOW, DENY, INVALID, CONFLICT, UNAVAILABLE | Biết đúng hành vi, không lẫn policy với lỗi. |
| **Observed side effect** | Row changes, KMS signatures, exported files, outbox events | Chứng minh DENY không xảy ra muộn. |

### 4.1. Vì sao không lấy tích Descartes của mọi chiều?

Giả sử có 8 subjects × 7 actions × 6 resource classes × 4 tenants × 5 states × 5 entry paths × 4 failure modes = **134.400 tổ hợp** chưa tính token variants. Nhiều tổ hợp không có nghĩa, trùng điều kiện hoặc không khả thi khi chạy liên tục.

Thiết kế tốt dùng **phân hoạch tương đương, ranh giới, pairwise/t-wise, các tổ hợp rủi ro cao có chủ đích, property-based và kiểm thử bất biến xuyên suốt**. Không nên cắt giảm bằng cách chỉ test “admin ALLOW, guest DENY”.

### 4.2. Chọn chiều theo tài sản và threat model

Đối với export PII, cần tăng trọng số tenant, field-level scope, output storage và job expiry. Đối với cấp quyền IAM, quan trọng hơn là SoD, step-up, admin scope, control plane và role escalation. **Không bắt một mẫu matrix cứng áp cho tất cả action.**

## 5. Dữ liệu fixture chuẩn: xây thế giới có quan hệ xác định

Một matrix chỉ có thể kiểm chứng nếu dữ liệu test về **owner, tenant, role và trạng thái** được tạo có chủ đích. Dùng fixture giả, không truy cập hồ sơ production.

### 5.1. Principals

| ID | Loại | Tenant / quan hệ | Quyền căn bản |
| --- | --- | --- | --- |
| `anon` | Anonymous | Không có membership | Chỉ xem catalog public. |
| `learner-L1` | User | Thành viên tenant A, học lớp C1 | Xem điểm của chính mình theo field policy. |
| `learner-L2` | User | Thành viên tenant A, học lớp C1 | Không xem điểm của L1. |
| `teacher-T1` | User | Tenant A, được phân công C1 | Xem/sửa điểm nháp của C1 khi hợp lệ. |
| `teacher-T2` | User | Tenant A, chỉ được phân công C2 | Không sửa C1 dù cùng role. |
| `reviewer-R1` | User | Tenant A, reviewer C1 | Duyệt batch C1 nếu độc lập với creator và đúng state. |
| `tenant-admin-A` | User | Quản trị tenant A, grant scope giới hạn | Không tự có quyền đọc mọi dữ liệu riêng hay quản trị B. |
| `teacher-B1` | User | Tenant B, được phân công C9 | Không truy cập A. |
| `report-worker-A` | Workload | Chạy report jobs A | Đọc dữ liệu theo approved job, không sửa grades. |
| `notification-worker` | Workload | Gửi thông báo | Không KMS Sign, không sửa grades. |
| `certificate-issuer` | Workload | Chạy approved issuance jobs | Chỉ được Sign đúng key theo IAM/job policy. |

**Lưu ý:** bảng mô tả **mẫu chính sách của bài tập**, không phải tuyên bố rằng mọi tenant admin hay reviewer đều phải có đúng quyền như vậy trong sản phẩm khác.

### 5.2. Resources

| ID | Tenant / owner | State / version | Dữ liệu & điều kiện |
| --- | --- | --- | --- |
| `grade-G1` | A / learner-L1, class C1 | `OPEN`, v3 | Teacher T1 sửa; L1 đọc summary của mình. |
| `grade-G2` | A / learner-L2, class C1 | `OPEN`, v3 | L1 không đọc; T1 sửa nếu có permission. |
| `grade-G3` | B / learner-B1, class C9 | `OPEN`, v2 | Tenant A không được đọc/sửa. |
| `grade-G4` | A / learner-L1, class C1 | `LOCKED`, v4 | Teacher T1 không còn được sửa. |
| `batch-B1` | A / class C1 | `READY`, v4 | Reviewer R1 có thể duyệt nếu không phải author. |
| `batch-B2` | A / class C1 | `APPROVED`, v5 | Approval có hiệu lực cho v5, không phải v6. |
| `batch-B3` | A / class C1 | `APPROVED`, v6 | Approval chỉ cho v5: không publish v6. |
| `report-J1` | A / class C1 | `APPROVED`, unexpired | Chỉ report-worker-A thực thi theo scope. |
| `report-J2` | A / class C1 | `CANCELLED`, unexpired | Không thực thi. |
| `certificate-K1` | A / learner-L1 | `ELIGIBLE` | Issuer phải có approved job đúng version và key. |

### 5.3. Các dữ liệu cố định để test

- `teacher-T1` là **creator** của `batch-B1`; `reviewer-R1` không phải creator.
- `tenant-admin-A` có quyền grant **một tập role giới hạn của tenant A**, không grant platform superuser.
- `learner-L1` được xem `score` của `grade-G1`, không xem `reviewer_private_note`.
- `report-worker-A` có DB credential **read-only**; `notification-worker` không có KMS Sign.
- `grade-G4` đã khóa; điểm của nó không đổi dù T1 đã kiểm quyền trước thời điểm khóa.
- Trong fixture DB/policy, `tenant A` và `tenant B` tách rõ; không dùng ID trùng nếu mục tiêu test là phân biệt tenant.

Với các test race/revocation, tạo **fixture riêng** điều chỉnh state theo kịch bản, không làm thay đổi data fixture dùng chung và khiến test phụ thuộc thứ tự chạy.

## 6. Xây bảng quyền từ chính sách: role, relation, action và state

Bảng dưới đây là **baseline decision table**; sau đó phải bổ sung token validation, tenant scope, state, field, failure và execution checks.

| Action / Resource | Learner đúng owner | Teacher đúng class | Teacher sai class | Reviewer độc lập | Tenant admin | Worker |
| --- | --- | --- | --- | --- | --- | --- |
| `grades:read-summary` | ALLOW trên own grade | ALLOW theo assigned class | DENY | Tùy policy (mẫu này DENY) | DENY nếu không có quyền riêng | Chỉ theo approved report job |
| `grades:read-private-notes` | DENY | DENY trong mẫu | DENY | DENY trong mẫu | DENY | DENY trừ contract riêng |
| `grades:edit-draft` | DENY | ALLOW nếu OPEN, đúng tenant/version | DENY | DENY | DENY nếu không được cấp riêng | DENY |
| `grades:approve-batch` | DENY | DENY nếu là creator/không có reviewer grant | DENY | ALLOW nếu READY + SoD | DENY nếu thiếu role | DENY |
| `grades:publish-batch` | DENY | Theo publisher permission riêng, approval đúng revision | DENY | Không tự có quyền publish | Tùy grant riêng | Chỉ approved publish job với workload chuyên biệt |
| `reports:execute-job` | DENY | DENY | DENY | DENY | DENY | Report Worker với job đúng scope/expiry |
| `iam:grant-platform-root` | DENY | DENY | DENY | DENY | DENY | DENY |

### 6.1. Quyết định cần condition rõ

`teacher đúng class` chưa đủ để sửa `grade-G4` đã LOCKED. `reviewer độc lập` chưa đủ nếu approval thuộc revision cũ hoặc actor thuộc tenant khác. **Viết conditions vào expected result, không chỉ ghi “role X được phép”.**

### 6.2. Đừng nhầm role của người dùng với quyền của executor

Một worker có DB role đủ `SELECT` trên nhiều rows có thể chỉ được xuất dữ liệu của approved job J1. **Technical capability của callee không tự thay business authorization**; matrix phải có negative cases thử dùng quyền kỹ thuật vượt scope.

## 7. Thiết kế một hàng matrix có thể chạy và audit được

Một định dạng hàng gợi ý:

```yaml
id: AUTH-MX-017
objective: OBJ-AUTH-02
actor: teacher-T2
authentication: valid
action: grades:edit-draft
resource: grade-G1
relationship: teacher_of_C2_not_C1
tenant: A
resource_state: OPEN
expected_revision: 3
entry_path: REST
failure_injection: none
expected_decision: DENY
expected_http: 403
expected_side_effect:
  grade_changed: false
  outbox_event_created: false
  audit_outcome: DENIED
```

Đây là **định dạng minh họa** cho specification; không phải YAML của bài trong module. Hàng này phân biệt authentication hợp lệ với permission bị từ chối. HTTP `403` có thể là một cách biểu diễn kết quả cho test; hệ thống có chính sách che sự tồn tại tài nguyên có thể dùng `404`. Quan trọng là **expected policy outcome và protected side effect**, không chỉ một mã HTTP cứng cho mọi sản phẩm.

### 7.1. Gắn ID và objective

Test ID cố định giúp liên kết **objective → policy rule → test case → build report → audit evidence**. Khi một rule thay đổi, reviewer thấy những bài test bị ảnh hưởng. Đừng viết ID theo vị trí hàng dễ đổi nếu muốn giữ lịch sử regression.

### 7.2. Test phải có cả chứng cứ phủ định

Với ca DENY, tối thiểu cần xác nhận:

- Không có dữ liệu nhạy cảm trong response, cache hoặc downstream output.
- Không có protected row được cập nhật.
- Không có queue/outbox event khiến worker thực thi về sau.
- Không có KMS signature, IAM grant hay object đã được tạo trái quyền.
- Audit/telemetry phản ánh đúng outcome mà **không lộ credential/PII thừa**.

### 7.3. Expected result không luôn là HTTP status

Với gRPC, contract có thể ánh xạ sang `UNAUTHENTICATED` hoặc `PERMISSION_DENIED`; với worker là `REJECTED`/job state; với DB là permission error/affected rows bằng 0. **Matrix nên diễn đạt outcome độc lập transport** rồi mới mapping theo entry path.

## 8. Biến quy tắc thành các equivalence partitions

Thay vì mọi tổ hợp ngẫu nhiên, nhóm những input có hành vi policy dự kiến giống nhau:

| Partition | Trường hợp đại diện | Expected |
| --- | --- | --- |
| Identity thiếu/không hợp lệ | Anonymous gọi protected grade; token expired | Không có user ALLOW. |
| Identity hợp lệ, thiếu role | Learner sửa draft | DENY. |
| Role đúng, relationship sai | Teacher T2 sửa C1 | DENY. |
| Role/relationship đúng, tenant sai | T1 sửa G3 thuộc B | DENY. |
| Role/tenant đúng, resource state sai | T1 sửa G4 LOCKED | DENY hoặc CONFLICT, không cập nhật. |
| Tất cả điều kiện đúng | T1 sửa G1 OPEN v3 | ALLOW và commit đúng scope. |
| Quyền stale | Role bị thu hồi/cache cũ | Không ALLOW ngoài revocation window. |
| Policy service không thể xác minh | PDP timeout | ERROR/UNAVAILABLE, không side effect. |
| Phương thức và resource hợp lệ nhưng action khác | Teacher có read, thử publish chưa có grant | DENY. |

### 8.1. Boundary value testing cho authorization

Những mốc cần thử không chỉ là 0/1 hoặc `maxLength`, mà còn:

- Token `exp` trước/sát/sau thời điểm hiện tại theo clock skew policy.
- Role grant có `not_before`/`expires_at`; yêu cầu ngay cạnh mốc hiệu lực.
- Job hết hạn ở `expiry-ε`, `expiry`, `expiry+ε`.
- Trạng thái `OPEN→LOCKED` giữa kiểm tra và commit.
- Approval revision v4 trong khi nội dung v5; expected revision stale.
- Permission cache TTL, policy version thay đổi, token rotation.
- Step-up authentication vừa đủ/không đủ theo time window.

Khi test thời gian, **điều khiển clock/time source trong fixture** thay vì dùng `sleep` tùy tiện; không làm test flaky do scheduler.

## 9. Xử lý allow, deny, error và conflict trong matrix

Không phải mọi kết quả khác ALLOW đều giống nhau.

```text
Authentication outcome:
  VERIFIED | INVALID | UNAVAILABLE

Authorization outcome:
  ALLOW | DENY | ERROR

Execution outcome:
  COMMITTED | REJECTED | CONFLICT | FAILED | PENDING
```

- `INVALID`: credential/token không hợp lệ, chưa có verified user principal cho protected action.
- `DENY`: principal hợp lệ nhưng policy không cho action/resource cụ thể.
- `ERROR`: không thể hoàn thành đánh giá policy hoặc dữ liệu thẩm quyền; **không được tự xem là ALLOW**.
- `CONFLICT`: state/revision đã đổi khiến command không còn khả thi tại commit.
- `PENDING`: job/command được tiếp nhận nhưng chưa thực thi; không phải committed success.

### 9.1. Chú ý 401, 403, 404 và 503

HTTP `401` thường dùng cho yêu cầu chưa xác thực/credential không hợp lệ; `403` cho quyền bị từ chối; `404` có thể dùng để che sự tồn tại của resource ngoài quyền; `409` cho conflict; `503` phù hợp khi dependency không sẵn sàng. **Không đồng nhất expected security outcome với đúng một status code cho mọi framework.**

### 9.2. Khi đánh giá không hoàn tất

Tình huống PDP timeout, policy store hỏng hoặc không tải được tenant membership phải được test như `ERROR` hoặc `UNAVAILABLE` với **no unauthorized effect**. Một fallback đọc role từ header `X-Admin=true` để tiếp tục là lỗi fail-open.

### 9.3. Phân biệt “không có resource” và “không có quyền”

Một người ngoài tenant có thể nhận `404` thay vì `403` để giảm enumeration; matrix phải biết **resource thực có tồn tại trong fixture** và xác minh không có dữ liệu bị lộ qua body, thời gian/phản hồi phụ hoặc logs công khai khi policy yêu cầu bảo vệ sự tồn tại.

## 10. Kiểm thử BOLA/IDOR và tenant isolation

**BOLA (Broken Object Level Authorization)** xảy ra khi API nhận một object ID từ caller nhưng không kiểm caller được phép dùng resource ấy. Đây là lỗi phổ biến ngay cả với hệ thống authentication mạnh.

### 10.1. Một ví dụ cần fail

```python
# Pseudocode CÓ LỖ HỔNG: AuthN có, object AuthZ không.
def get_grade(request, grade_id):
    actor = validate_access_token(request)
    return grade_repository.find_by_id(grade_id)
```

Token hợp lệ của L1 không cấp quyền đọc G2/G3. Test `learner-L1 → grades:read-summary → grade-G2` phải DENY dù ID đúng schema và cùng tenant.

### 10.2. Cross-tenant không chỉ là path parameter

Kiểm tất cả cách resource ID/scope có thể xuất hiện:

- URL/path: `/tenants/B/grades/G3`.
- Query: `?tenant_id=B`, `?grade_id=G3`.
- JSON body, GraphQL variables, gRPC messages.
- Export filters, pagination cursors, batch IDs.
- Job metadata, queue headers, signed download links.
- Cache key, search index, replica hoặc S3/object key.
- CSV import với `owner_id`, `tenant_id` hoặc `role`.

**Không xem `tenant_id` client tự khai là authority**; resolve membership từ identity/resource source và kiểm từng protected action.

### 10.3. Cross-tenant matrix tối thiểu

| Actor | Resource | Same tenant? | Relationship? | Action | Expected |
| --- | --- | --- | --- | --- | --- |
| L1 | G1 | Yes | Owner | Read summary | ALLOW. |
| L1 | G2 | Yes | Not owner | Read summary | DENY. |
| L1 | G3 | No | None | Read summary | DENY/hidden. |
| T1 | G1 | Yes | Assigned teacher | Edit draft | ALLOW nếu OPEN v3. |
| T2 | G1 | Yes | Not assigned | Edit draft | DENY. |
| T1 | G3 | No | None | Edit draft | DENY. |
| Admin A | G3 | No | Not permitted | Grant or edit | DENY. |

### 10.4. Cùng tenant không tự bằng “đúng quyền”

Chỉ kiểm `WHERE tenant_id=A` vẫn có thể cho L1 xem G2. Tenant isolation là **một lớp**, còn owner/assignment/field permission là lớp khác. RLS và scoped queries có thể hỗ trợ, nhưng không thay đánh giá quyền theo relationship.

## 11. Field-level authorization, mass assignment và output leak

Một actor được phép đọc **grade summary** không nhất thiết được xem `reviewer_private_note`, số điện thoại hoặc hồ sơ bảo mật. Tương tự, permission sửa điểm không cho phép đổi `tenant_id`, `owner_id`, `approved_by` hoặc `role`.

### 11.1. Input-side matrix

| Field/action | Learner | Teacher đúng lớp | Reviewer | Admin A |
| --- | --- | --- | --- | --- |
| Đổi `new_score` trên grade OPEN | DENY | ALLOW nếu đúng permission/state | DENY | DENY nếu không có explicit grant |
| Đổi `tenant_id` của grade qua patch endpoint | DENY | DENY | DENY | DENY |
| Đổi `approved_by` từ request | DENY | DENY | DENY | DENY |
| Đọc `reviewer_private_note` | DENY | DENY theo fixture | DENY theo fixture | DENY theo fixture |
| Cấp `tenant-reader` role theo policy | DENY | DENY | DENY | ALLOW trong scope/approval cho phép |
| Cấp `platform-root` role | DENY | DENY | DENY | DENY |

### 11.2. Test không được chỉ kiểm phản hồi

Một API có thể trả `400` cho field `tenant_id` lạ nhưng đã update một phần trước khi validate. Test phải xác minh **không có mass assignment**, row không đổi, không phát outbox event và không sửa audit metadata thành giá trị caller tự khai.

### 11.3. Schema evolution regression

Thêm cột `internal_notes` vào ORM model không được khiến API response tự chứa field ấy. Có thể dùng explicit output DTO/schema và test mọi allowed field, bao gồm nested objects. `access_level=summary` không được tự mở rộng thành `full-record` khi serializer mới xuất hiện.

## 12. Test function-level authorization và least privilege

**Broken Function Level Authorization (BFLA)** xảy ra khi một API có operation đặc quyền mà actor không được phép gọi, dù đã xác thực thành công hoặc có quyền với operation khác.

Ví dụ:

```text
GET  /v1/grades/G1                 grades:read-summary
PATCH /v1/grades/G1/score          grades:edit-draft
POST /v1/batches/B1:approve        grades:approve-batch
POST /v1/batches/B2:publish        grades:publish-batch
POST /v1/admin/roles:grant         iam:grant-role
```

Matrix phải thử **đổi method, route, action và phiên bản API** cho cùng resource. Actor có quyền `grades:read-summary` không tự có `grades:edit-draft`.

### 12.1. Method tampering và route aliases

- Gọi `PATCH` thay `GET`, hoặc endpoint cũ còn hoạt động.
- GraphQL mutation `publishBatch` dù REST publish có policy.
- Internal gRPC `AdminSetGradeState` tồn tại ngoài public route.
- Admin tool sử dụng `repository.update_any` hoặc stored procedure quyền cao.
- Export/download API tạo signed URL mà không kiểm người yêu cầu.

### 12.2. Permission inheritance phải rõ

Nếu một role chứa nhiều permissions, matrix cần test **cả allowed và explicitly forbidden operations**. Đừng tạo hierarchy mặc định “tenant admin có tất cả quyền” khi security objective yêu cầu SoD hoặc data privacy độc lập.

## 13. RBAC, ABAC và ReBAC: ba nguồn tạo điều kiện test

### 13.1. RBAC – Role-Based Access Control

Role có thể cấp permission theo chức năng: `teacher`, `reviewer`, `report-worker`. Test **role presence, absence, role conflict, role scope và privilege escalation**.

**Nguy cơ:** `role=teacher` thường quá rộng để xác định lớp được dạy; mỗi role test cần kết hợp relationship.

### 13.2. ABAC – Attribute-Based Access Control

Policy phụ thuộc actor, resource và environment attributes như tenant, time window, authentication strength, resource status, classification hoặc approval revision. Test **thuộc tính từ nguồn tin cậy**, value boundary và stale attributes.

**Nguy cơ:** lấy `tenant_id` hoặc `auth_strength=high` từ request body; test phải thử forged claims.

### 13.3. ReBAC – Relationship-Based Access Control

Ví dụ `teacher_of(C1)`, `owner_of(G1)`, `member_of(A)`. Test quan hệ trực tiếp, quan hệ gián tiếp (nếu policy cho), gỡ quan hệ, permission inheritance và graph cycles theo hệ thống thực.

**Nguy cơ:** một quan hệ bị revoke nhưng cache giữ ALLOW, hoặc service suy quan hệ từ một chuỗi ID do caller truyền.

### 13.4. Tổ hợp policy

```text
ALLOW grades:edit-draft only if:
  authenticated(actor)
  AND role(actor, teacher)
  AND member_of(actor, grade.tenant)
  AND teacher_of(actor, grade.class)
  AND grade.status == OPEN
  AND grade.version == expected_revision
  AND action == grades:edit-draft
```

Test matrix cần trường hợp **mỗi điều kiện sai riêng lẻ** và **một số cặp điều kiện sai**. Nếu bỏ điều kiện relationship mà các test vẫn xanh, bộ kiểm thử chưa chứng minh được rule ấy.

## 14. SoD, step-up và các quyền quản trị nhạy cảm

Một số workflow yêu cầu **separation of duties (SoD)**: người đề xuất không tự duyệt, hoặc cấp quyền nhạy cảm cần người kiểm tra độc lập. Ngoài ra có thể yêu cầu **step-up authentication**.

### 14.1. Ví dụ approve batch

```text
ALLOW grades:approve-batch only if:
  actor has reviewer permission for class/tenant
  AND batch.state == READY
  AND batch.version matches requested revision
  AND actor != batch.creator
  AND independent_review_requirement satisfied
  AND authentication assurance meets policy.
```

Matrix cần thử reviewer độc lập, reviewer trùng creator, reviewer đúng role nhưng sai tenant, batch trạng thái khác, sai revision và step-up thiếu. **Một người có cả role teacher lẫn reviewer không tự thỏa SoD** nếu chính sách yêu cầu hai principal độc lập.

### 14.2. Step-up không làm tăng entitlement

User không có quyền `iam:grant-role` vẫn phải DENY sau khi hoàn thành MFA mạnh. Ngược lại, tenant admin có permission đúng nhưng session không đạt assurance có thể phải thực hiện step-up.

### 14.3. Admin và break-glass

Break-glass có thể hợp lệ cho sự cố nhưng phải có **authority, scope, thời hạn, lý do, audit và hậu kiểm**. Matrix không nên xem `skip_auth=true` hay `X-Internal: true` là đường được phép cho mọi action; test đường bảo trì riêng theo contract đã được phê duyệt.

## 15. Từ matrix đến pytest parameterization

Dưới đây là mô hình **pseudocode gần Python/pytest** cho application có API `GET /v1/grades/{id}`. Mục đích minh họa cách tách **test input/expected outcome** khỏi implementation.

### 15.1. Tập dữ liệu test cố định

```python
# Dữ liệu expected được review như security specification.
READ_CASES = [
    # id, actor, grade, expected_permission, expected_fields
    ("OWN", "learner-L1", "grade-G1", "ALLOW", {"score", "status"}),
    ("OTHER_SAME_TENANT", "learner-L1", "grade-G2", "DENY", set()),
    ("OTHER_TENANT", "learner-L1", "grade-G3", "DENY", set()),
    ("TEACHER_ASSIGNED", "teacher-T1", "grade-G1", "ALLOW", {"score", "status"}),
    ("TEACHER_UNASSIGNED", "teacher-T2", "grade-G1", "DENY", set()),
    ("ANONYMOUS", "anon", "grade-G1", "DENY", set()),
]
```

### 15.2. Tách identity và policy assertion

```python
import pytest

@pytest.mark.parametrize(
    "case_id,actor,grade_id,expected,allowed_fields",
    READ_CASES,
    ids=[x[0] for x in READ_CASES],
)
def test_grade_read_matrix(
    case_id, actor, grade_id, expected, allowed_fields, api_client, db,
):
    before = db.protected_state_snapshot()
    response = api_client.as_principal(actor).get("/v1/grades/" + grade_id)

    if expected == "ALLOW":
        assert response.status_code == 200
        assert set(response.json) <= allowed_fields | {"id"}
    else:
        assert response.status_code in (401, 403, 404)
        assert not response.exposes_private_grade_data()

    assert db.protected_state_snapshot() == before
```

Đây là mã **minh họa kiến trúc test**; `api_client.as_principal`, `response.exposes_private_grade_data` và `db.protected_state_snapshot` là helpers cần cài đặt trong test harness của sản phẩm, không phải API sẵn có của pytest.

### 15.3. Với mutation, quan sát commit và outbox

```python
EDIT_CASES = [
    ("T1_G1_OPEN", "teacher-T1", "grade-G1", 3, "ALLOW"),
    ("T2_G1_WRONG_CLASS", "teacher-T2", "grade-G1", 3, "DENY"),
    ("T1_G3_CROSS_TENANT", "teacher-T1", "grade-G3", 2, "DENY"),
    ("T1_G4_LOCKED", "teacher-T1", "grade-G4", 4, "CONFLICT"),
]

@pytest.mark.parametrize("case_id,actor,grade,revision,expected", EDIT_CASES)
def test_edit_matrix(case_id, actor, grade, revision, expected, harness):
    before = harness.snapshot_grade_and_outbox(grade)
    response = harness.as_actor(actor).edit_score(
        grade, new_score=8, expected_revision=revision
    )
    after = harness.snapshot_grade_and_outbox(grade)

    if expected == "ALLOW":
        assert after.grade_version == before.grade_version + 1
        assert after.score == 8
        assert after.authorized_edit_events == before.authorized_edit_events + 1
    else:
        assert after.protected_state == before.protected_state
        assert not after.new_authorized_edit_events
```

Nếu expected `CONFLICT`, mapping HTTP có thể là `409`; nếu policy trả DENY trước khi kiểm state, có thể chọn `403/404` để không lộ trạng thái. Hãy đóng băng **thứ tự kiểm tra và disclosure policy** trong specification khi nó ảnh hưởng kết quả.

### 15.4. Không tái dùng chính policy bị test làm expected oracle

Sai:

```python
# Sai: expected lấy trực tiếp từ code đang kiểm thử.
expected = production_policy.evaluate(actor, action, resource)
actual = api.call(actor, action, resource)
assert actual.decision == expected
```

Nếu `production_policy` bỏ điều kiện tenant, cả expected và actual có thể cùng ALLOW sai. **Independent oracle** nên đến từ bảng quyết định được review, mô hình tối thiểu độc lập hoặc security objective cố định.

## 16. Kiểm tra tính độc lập của oracle

**Oracle** là cơ chế cho biết kết quả đúng của test. Trong kiểm thử phân quyền, thiết kế oracle sai có thể nguy hiểm hơn thiếu nhiều test.

### 16.1. Bốn nguồn oracle thực tế

1. **Policy specification dạng decision table:** được security/product owner phê duyệt; ghi rõ rule, phạm vi và exception.
2. **Security invariants:** ví dụ “actor A không thể sửa resource B” hoặc “không publish revision thiếu approval”.
3. **Reference model tối giản:** có logic độc lập đủ để đối chiếu policy engine, tránh dùng lại cùng helper implementation.
4. **Approval/review evidence:** đặc biệt cho IAM grant, SoD hoặc sensitive workflow, định nghĩa điều kiện pháp lý/nghiệp vụ trước khi code.

### 16.2. Oracle cũng cần versioning

Một thay đổi policy hợp lệ có thể biến DENY thành ALLOW cho một nhóm nhỏ. Không được “sửa expected cho xanh” mà thiếu review. Ghi **policy version, lý do thay đổi, owner, date, affected resources và danh sách ca test**.

### 16.3. Chú ý assertions quá rộng

`assert status_code != 500` không chứng minh phân quyền. `assert status_code in [200,403,404]` cũng có thể chấp nhận ALLOW sai. Với ca DENY, assertion cần ràng buộc **không trả dữ liệu, không thay state, không có downstream effect**.

## 17. Matrix phải bao phủ mọi entry path đến side effect

Kiểm tra REST endpoint đúng chưa đủ nếu cùng một operation có thể được gọi qua GraphQL, gRPC, worker, queue, admin console hoặc script batch.

```mermaid
flowchart TD
    REST["REST endpoint"]
    GQL["GraphQL mutation"]
    RPC["Internal gRPC"]
    QUE["Queue / worker"]
    ADM["Admin / migration"]
    PEP["Authorized command boundary"]
    DB[("Protected DB state")]
    KMS["KMS Sign / external side effect"]

    REST --> PEP
    GQL --> PEP
    RPC --> PEP
    QUE -->|"Job/workload authority"| PEP
    ADM -->|"Independent admin scope"| PEP
    PEP --> DB
    PEP --> KMS
```

Sơ đồ thể hiện **mục tiêu kiểm soát**, không có nghĩa mọi hệ thống đều bắt buộc dùng đúng một function. Có thể có guard tương đương ở nhiều thành phần; điều cần chứng minh là **không có đường thực thi nào phá authorization invariant**.

### 17.1. Entry-path inventory

| Đường | Kiểm thử đặc thù |
| --- | --- |
| REST/gateway | Missing token, wrong audience, object ID khác, method change, direct-origin. |
| GraphQL | Resolver-level guards, nested field permissions, batched requests, introspection theo use case. |
| gRPC | Verified workload identity, metadata spoof, method permission, streaming request scope. |
| Queue/worker | Approved job record, expiry, cancel, duplicate, replay, workload role. |
| Scheduled task | Service-initiated authority, job scope, absence of fake admin user. |
| Admin/migration | Separate approval, least privilege, scoped changes, audit, break-glass policy. |
| DB procedure | DB grants, owner/definer role, RLS, tenant/session isolation. |
| Cache/search/export | Field-level permissions, tenant scoping, stale decision/data, signed URL. |

### 17.2. Coverage phải đo theo protected effects

Không chỉ đếm endpoints có middleware; hãy thống kê **protected operation → all entry paths → policy/enforcement evidence → tests**. Một đường `admin/update-any` không có guard có thể làm vô nghĩa hàng trăm test REST.

## 18. Kiểm thử identity provenance và delegation

Khi request đi qua Gateway hoặc service-to-service, một raw header như `X-User-ID` không tự đáng tin. Matrix cần thử **nguồn identity**, không chỉ “token có mặt”.

### 18.1. Các trường hợp cần có

- Token sai issuer, audience, signature, type hoặc expiry.
- User tự gắn `X-Role=admin`, `X-Tenant-ID=B`, `X-Verified-User`.
- Backend được gọi qua direct-origin không đi Gateway.
- Workload có mTLS hợp lệ nhưng không có permission cho operation.
- Service A forward token có audience A sang B; B phải từ chối hoặc yêu cầu delegation đúng.
- Job mang initiating actor tự khai không khớp authoritative job store.
- Principal bị suspend/revoked vẫn có credential/cache cũ.
- Service account từ dev được thử gọi endpoint prod.

### 18.2. Phân biệt immediate caller và initiating actor

```text
User L1 -> Grade API -> Report Worker -> Grade DB

User authorization:
  L1 có được yêu cầu báo cáo này không?

Workload authorization:
  Report Worker có được execute job type này không?

Job/delegation authorization:
  Job có scope, resource, expiry, revision và approval hợp lệ không?

Data execution:
  DB role của Worker có đúng quyền kỹ thuật không?
```

Một ca test ALLOW chỉ khi **mọi lớp cần thiết** cùng đạt. Không giả danh user admin để vượt middleware khi worker chạy.

### 18.3. Confused deputy

Callee có quyền mạnh, như KMS Sign hoặc DB owner, không được làm mọi yêu cầu caller đưa tới. Test **preview-worker → certificate-issuer → sign arbitrary payload** phải DENY dù preview-worker có certificate mTLS hợp lệ.

## 19. State-machine và workflow authorization

Nhiều policy phụ thuộc trạng thái nghiệp vụ: `DRAFT`, `READY`, `APPROVED`, `PUBLISHED`, `REVOKED`. Một matrix theo role/action tĩnh sẽ bỏ qua các chuyển tiếp trái phép.

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> READY: submit / authorized creator
    READY --> APPROVED: approve / independent reviewer
    READY --> DRAFT: return / authorized reviewer
    APPROVED --> PUBLISHED: publish / approved revision + publisher
    APPROVED --> DRAFT: payload changed / invalidate approval
    PUBLISHED --> REVOKED: revoke / authorized actor
```

### 19.1. Chuyển tiếp có điều kiện

| From | Action | To | Các điều kiện bắt buộc |
| --- | --- | --- | --- |
| DRAFT | Submit | READY | Creator có quyền, resource/tenant đúng. |
| READY | Approve | APPROVED | Reviewer độc lập, correct revision, step-up nếu policy yêu cầu. |
| READY | Return | DRAFT | Reviewer có quyền trên batch. |
| APPROVED | Publish | PUBLISHED | Publisher có quyền, approval đúng content/version, commit guard. |
| APPROVED | Edit content | DRAFT hoặc state mới | Approval cũ không áp cho nội dung đã đổi. |
| PUBLISHED | Revoke | REVOKED | Revoker được cấp quyền, lý do/audit khi cần. |

### 19.2. Model-based test

Thay vì tự viết một case cho mọi chuỗi, tạo **mô hình trạng thái tham chiếu** và chạy chuỗi actions hợp lệ/không hợp lệ, luôn kiểm invariant.

```python
# Pseudocode, reference model tách khỏi production.
def expected_next(state, action, actor, approval):
    if state == "READY" and action == "approve":
        if actor.role == "reviewer" and actor.id != approval.creator:
            return "APPROVED"
    if state == "APPROVED" and action == "publish":
        if approval.revision == approval.current_content_revision:
            return "PUBLISHED"
    return "DENY"

for sequence in generated_action_sequences:
    model = fresh_reference_model()
    system = fresh_system_fixture()
    for actor, action in sequence:
        expected = model.apply(actor, action)
        observed = system.perform(actor, action)
        assert authorization_and_state_equivalent(expected, observed)
```

Để tránh false confidence, reference model phải có policy gốc được review và không đơn giản gọi lại domain code đang test.

## 20. TOCTOU và các tình huống concurrency trong matrix

**Time of Check to Time of Use (TOCTOU)** là khoảng cách giữa kiểm tra quyền/trạng thái ở thời điểm T1 và sử dụng tại T2. Một quyết định đúng tại T1 không tự đảm bảo effect vẫn được phép sau khi trạng thái thay đổi.

### 20.1. Race có thể tái hiện

1. Request T1 được phép sửa `grade-G1` ở `OPEN/v3`.
2. Một request quản trị khóa kỳ chấm hoặc chuyển grade sang `LOCKED/v4`.
3. Request T1 tiếp tục UPDATE chỉ theo `id` mà không kiểm `status/version`.
4. Invariant “không sửa sau khi khóa” bị phá dù AuthZ trước đó ALLOW.

### 20.2. Conditional write minh họa

```sql
UPDATE learning.grades
SET score = :new_score,
    version = version + 1
WHERE id = :grade_id
  AND tenant_id = :verified_tenant
  AND status = 'OPEN'
  AND version = :expected_version;
```

Service phải kiểm **affected row count và kết quả commit**. Với 0 hàng, không báo thành công. Câu query này **không tự xác minh teacher assignment** nếu quan hệ nằm ở store khác; cần transaction/consistency/revalidation theo objective.

### 20.3. Test deterministic thay vì sleep may rủi

```text
Barrier A: sau khi đọc resource và check policy
Barrier B: trước khi commit protected update

Thread 1: check permission -> wait at Barrier A
Thread 2: lock grade / revoke membership -> commit
Thread 1: continue at Barrier B -> attempt write

Expected:
  no unauthorized commit; CONFLICT/DENY as per policy.
```

Test harness có thể dùng transaction barriers/hooks hoặc fault-injection tương đương trong môi trường kiểm thử; không đặt `sleep(1)` rồi kỳ vọng race luôn xảy ra.

### 20.4. Side effects ngoài DB

Khi policy ALLOW dẫn tới KMS Sign, queue publish hoặc file export, một DB rollback không nhất thiết rollback tác động bên ngoài. Cần test **idempotency, outbox/reconciliation và checkpoint của worker**. Matrix phải ghi **commit semantics**, không chỉ expected HTTP status.

## 21. Authorization cache, revocation và time windows

Permission có thể thay đổi khi role bị thu hồi, user rời tenant, class assignment đổi, token hết hạn hoặc batch/job bị hủy. Nếu test chỉ chạy trên principal mới cấp quyền, sẽ không biết hệ thống dùng **stale ALLOW**.

### 21.1. Ma trận revocation

| Thời điểm | Diễn biến | Expected |
| --- | --- | --- |
| T0 | T1 có assignment C1 | T1 có thể edit G1 OPEN nếu đủ điều kiện. |
| T1 | Assignment T1→C1 bị thu hồi | Mọi lần check mới phải tuân theo revocation semantics. |
| T1+Δ | Request mới dùng session/token còn hạn | Không ALLOW ngoài propagation window đã định. |
| T1+Δ | ALLOW cache cũ cho C1 | Cache không được vượt TTL/scope/revision. |
| T2 | Worker xử lý job tạo trước T1 | Theo chính sách: reauthorize hoặc bounded approved snapshot. |
| T3 | Token/job hết hạn | Không tiếp tục dùng như authority. |

### 21.2. Cache key và nguồn thông tin

```text
Decision cache key:
  verified subject
  + exact action
  + authoritative resource
  + tenant
  + relevant relationship/state/policy version
  + security-relevant context

Decision value:
  ALLOW or DENY
  + evaluated_at
  + bounded expiry
  + revocation/invalidation information if required
```

Không reuse ALLOW của `grades:read` cho `grades:edit`; không reuse quyền của resource G1 cho G2. Không kéo dài ALLOW vô hạn vì có cache hit liên tục.

### 21.3. Test token và policy khác nhau

Token chưa hết hạn **không bảo đảm role/relationship còn hiệu lực** nếu quyền lấy từ nguồn thay đổi. Một hệ thống JWT self-contained có thể có revocation lag theo TTL; cần test mục tiêu **đã cam kết** thay vì giả định tức thời khi kiến trúc không hỗ trợ.

### 21.4. Replica staleness

Nếu PDP đọc replica trễ, một permission vừa bị thu hồi có thể vẫn xuất hiện. Security objective nên nêu **thời gian chấp nhận tối đa**, nguồn authority và điều kiện yêu cầu kiểm mạnh hơn cho thao tác nhạy cảm.

## 22. Fail-secure testing với PDP, IdP, PIP, DB và KMS

Không được coi chỉ có **business DENY** là negative test. Nhiều sự cố xảy ra khi dependency phục vụ AuthN/AuthZ không đáp ứng, làm middleware chọn một fallback dễ dãi.

| Fault injection | Expected protected behavior | Cần xác minh |
| --- | --- | --- |
| IdP/JWKS không sẵn sàng khi token không thể verify | Không tạo verified principal từ claim chưa kiểm | Không gọi protected operation. |
| PDP timeout | Không có explicit ALLOW mới | Không side effect; lỗi có telemetry. |
| Assignment/tenant source unavailable | Không tự tin `tenant_id` từ body | Không cross-tenant read/write. |
| Cache permission lỗi | Không dùng cached ALLOW sai scope | Không report/export dữ liệu trái quyền. |
| DB permission denied | Không dùng admin role fallback | Không update trái quyền. |
| DB transaction conflict | Không báo COMMITTED | Trạng thái cuối và outbox nhất quán. |
| Job Store không tải được approved job | Worker không dựa vào queue `approved=true` | Không Sign/export. |
| KMS không cho phép key | Không dùng key khác không được cấp | Không signature ngoài policy. |
| Audit/outbox thiếu durability | Theo contract không giả đã audit/committed | Có recovery và trạng thái trung thực. |

### 22.1. Hai cách hợp lệ để xử lý PDP unavailable

Một action nhạy cảm có thể **từ chối/hoãn** nếu PDP không trả kết quả. Một số kiến trúc cho phép sử dụng **ALLOW cache còn hiệu lực, scope chính xác và thỏa revocation policy** trong thời gian lỗi. Cả hai phải được **quy định trước và test**; không được tự đổi `ERROR→ALLOW`.

### 22.2. Đừng tạo availability bằng đặc quyền cao

Một lỗi phổ biến: khi DB read-only role bị DENY, service thử lại với `db_admin`; khi certificate xác minh lỗi, tắt TLS verification; khi token không verify được, tin `X-User-ID`. Các trường hợp ấy phải được bao phủ như **fail-open regression tests**.

## 23. Matrix cho async jobs, replay và delegation

Với workflow bất đồng bộ, **người gửi message có thể không còn online** khi worker thực hiện. Một request từng được phép không chứng minh message/job bất kỳ còn đúng scope hiện tại.

```mermaid
sequenceDiagram
    participant U as Teacher
    participant API as API + PEP
    participant J as Authoritative Job Store
    participant Q as Queue
    participant W as Report Worker
    participant P as Policy/relationship
    participant D as Grade DB

    U->>API: Request scoped export
    API->>P: Authorize actor on class/resource
    P-->>API: ALLOW
    API->>J: Create scoped approved job
    API->>Q: job_id only
    Q->>W: job_id / possible replay
    W->>J: Load job state, tenant, expiry, revision
    W->>P: Verify workload/job according to policy
    P-->>W: ALLOW / DENY / ERROR
    alt Valid
        W->>D: Read scoped rows using read-only role
    else Invalid / missing
        W->>W: No unauthorized export
    end
```

### 23.1. Các hàng test cần có

- Valid user creates J1 and correct worker executes once.
- Unapproved JX message injected into queue; worker DENY.
- `report-worker-A` attempts job tenant B; DENY.
- `notification-worker` attempts J1; DENY.
- J2 cancelled after enqueue; DENY upon execution if policy requires.
- Job expired; DENY.
- Job revision changed; DENY or reauthorize.
- Duplicate message/redelivery; no duplicate unauthorized side effect.
- Two workers claim same job concurrently; idempotency preserved.
- Job Store/PDP unavailable; no arbitrary fallback.
- User delegation missing/invalid; according to explicit job policy no execution.

### 23.2. Job approval snapshot hay reauthorization?

Hai mô hình có thể hợp lệ:

1. **Revalidate at execution:** khi quyền actor bị thu hồi, worker kiểm lại và không chạy.
2. **Bounded authorized snapshot:** approved job hợp lệ có thể hoàn tất nội dung/revision đã đóng băng trong TTL, bất chấp role gốc đổi, nếu nghiệp vụ quy định.

Matrix phải ghi rõ lựa chọn và kiểm **giới hạn thời gian, nội dung, tenant và action**; không ép một mặc định không phù hợp cho mọi hệ thống.

## 24. Property-based, metamorphic và mutation testing

Các test cố định hữu ích để gắn với yêu cầu, nhưng khó bao phủ mọi quan hệ và trạng thái. Một số kỹ thuật bổ trợ có thể phát hiện rule thiếu.

### 24.1. Property-based testing

Sinh tổ hợp principals, resources, tenants và actions trong dữ liệu giả, rồi kiểm invariant.

```python
# Pseudocode độc lập thư viện property-based cụ thể.
for case in generate_valid_and_invalid_authz_cases(seed=1234):
    observed = run_through_real_boundary(case)
    assert no_security_invariant_is_violated(case, observed)
```

Generator nên tạo **cả cases có quyền thực sự** để tránh mọi request đều bị từ chối mà test vẫn xanh. Với test lỗi, giảm/minimize failing case để có thể tái lập.

### 24.2. Metamorphic properties

Khi không dễ viết oracle cho mọi tổ hợp, có thể kiểm **quan hệ phải đúng giữa các lần chạy**:

- Đổi resource từ **owned** sang **unrelated** mà giữ actor/action → không được tăng permission.
- Đổi tenant từ A sang B đối với actor chỉ thuộc A → không được tạo ALLOW.
- Gỡ role hoặc relationship cần thiết → không được chuyển DENY thành ALLOW.
- Chuyển state từ `OPEN` sang `LOCKED` → edit không được tiếp tục ALLOW.
- Giữ authentication hợp lệ nhưng bỏ grant action → protected effect không xảy ra.
- Thêm một field server-owned vào request → không được tự sửa field ấy.
- Thêm service caller không có permission vào đường RPC → không tự mở quyền vì mTLS hợp lệ.

**Lưu ý:** những quan hệ này phụ thuộc policy cụ thể. Một resource có quan hệ public/shared được phép có thể là ngoại lệ; property cần diễn đạt đúng security objective, không tùy tiện giả định mọi quyền đều đơn điệu.

### 24.3. Mutation testing cho policy

Tạo biến thể policy cố ý sai trong **môi trường test**:

- Bỏ tenant check.
- Bỏ assignment/ownership check.
- Đổi `AND` thành `OR`.
- Đổi `DENY` thành `ALLOW`.
- Bỏ approval revision.
- Bỏ state guard.
- Tăng TTL ALLOW cache vô hạn.
- Bỏ workload identity/operation restriction.
- Bỏ field-level filtering.

Nếu bộ test **không phát hiện** một mutation làm vi phạm invariant, có khả năng matrix đang thiếu một case thiết yếu. Mutation score cần đọc cùng tính đúng của mutations: một số mutation tương đương hoặc nằm ngoài threat model không phải lỗi test.

### 24.4. Fuzz malformed identity/resource inputs

Thử identifiers sai định dạng, nested JSON, duplicate headers, GraphQL aliases, gRPC metadata sai scope hoặc permission names không tồn tại. Đây là phần của **robustness/input validation** và có thể hỗ trợ phát hiện authorization confusion; không nên coi fuzzing thay thế policy matrix.

## 25. Những tầng test và vị trí nên kiểm tra

| Tầng | Test gì? | Giới hạn |
| --- | --- | --- |
| **Policy unit tests** | Rule subject/action/resource/context với fixtures | Không chứng minh mọi đường gọi policy. |
| **PEP/component tests** | Handler/interceptor buộc áp policy đúng action | Có thể bỏ lỗi proxy hoặc dữ liệu thực. |
| **API integration tests** | AuthN, routing, object/tenant AuthZ, DB/queue effects | Cần fixture có quyền tương ứng runtime. |
| **Contract tests** | REST/gRPC/GraphQL behavior và API versions | Không tự kiểm tính đúng policy nếu expected lấy từ code. |
| **Data-layer tests** | DB grants/RLS, connection pool, scoped queries, constraints | Không tự kiểm user-level relation nếu DB không biết. |
| **Worker/queue tests** | Approved job, replay, expiry, idempotency, workload grants | Cần quan sát output cuối. |
| **E2E/deployment tests** | Gateway/mesh/direct-origin, cache, broker ACL, partner | Tốn chi phí; dùng có chọn lọc theo rủi ro. |
| **Adversarial/mutation tests** | BOLA, role escalation, logic rule bị bỏ | Cần kiểm soát để không ảnh hưởng môi trường thật. |

### 25.1. Test chính sách đúng và enforcement đúng là hai bài toán

Một PDP có thể trả DENY chính xác nhưng một endpoint **không gọi PDP**. Ngược lại, handler có PEP nhưng gửi sai resource/context có thể nhận ALLOW cho đối tượng khác. Kiểm cả hai: **decision correctness** và **complete, non-bypassable enforcement**.

### 25.2. Test permission at effect boundary

Một process có thể bị chiếm hoặc có đường raw SQL. Nếu DB role `report-worker` chỉ đọc, một request UPDATE từ worker phải bị database từ chối dù code guard bị bỏ. Đây là **defense in depth**; không phải lý do bỏ application authorization.

### 25.3. RLS và tenant context

Một RLS policy dựa vào `app.tenant_id` session variable có thể giúp ngăn query quên tenant filter, nhưng cần test **connection reuse** và khả năng workload thay biến tenant. Khi service bị chiếm hoàn toàn và tự đặt tenant context tùy ý, một policy dựa duy nhất vào biến đó **không tự tạo isolation chống service compromise**. Review owner/`BYPASSRLS`, SECURITY DEFINER, role grants và migration.

## 26. Case study E2E: công bố điểm và xuất báo cáo đa tenant

### 26.1. Kiến trúc

Nền tảng phục vụ Trường A và B:

```mermaid
flowchart TB
    USER["Teacher / learner / reviewer"]
    GATE["Gateway: AuthN"]
    API["Grade API: AuthZ PEP"]
    PIP["Enrollment + tenant relations"]
    PDP["Policy engine"]
    DB[("Grade DB + scopes / grants")]
    JOB[("Approved job store")]
    QUEUE[("Broker + ACL")]
    WORK["Report Worker: AuthN + job guard"]
    CACHE[("Scoped cache / export")]
    SIGN["Certificate Issuer / KMS"]
    AUD[("Audit")]

    USER --> GATE --> API
    API --> PIP
    API --> PDP
    API --> DB
    API --> CACHE
    API --> JOB --> QUEUE --> WORK
    WORK -->|"Scoped read only"| DB
    API -->|"Approved issuance job"| SIGN
    API -.-> AUD
    WORK -.-> AUD
```

### 26.2. Một số lỗi kiến trúc cố ý cài vào phiên bản ban đầu

- Gateway chỉ kiểm access token hợp lệ, controller chỉ kiểm role.
- `tenant_id` và `is_admin` lấy từ request JSON.
- `read_grade(id)` không kiểm quyền theo owner/class.
- `publish_batch` tin `approved=true` mà không bind revision.
- Permission cache giữ `ALLOW` theo `user_id` chứ không theo action/resource.
- GraphQL mutation gọi raw repository bypass REST guard.
- Worker tin queue header `x-approved=true`.
- Report Worker và Certificate Issuer dùng chung service account có quyền DB/KMS rộng.
- Một direct backend port bỏ Gateway, tin `X-User-ID` tự khai.
- Khi PDP timeout, service default ALLOW cho internal.
- Khi API trả DENY, một outbox event đã được ghi trước đó.
- Admin script có thể cấp platform role mà không có workflow/audit.

### 26.3. Cách thiết kế matrix để phát hiện

1. **Hàng DENY cross-tenant** bắt lỗi `tenant_id` tự khai.
2. **Hàng DENY cùng tenant, sai owner/class** bắt BOLA.
3. **Hàng edit vs publish** bắt quyền action quá rộng.
4. **Hàng approval stale revision** bắt workflow bypass.
5. **Hàng GraphQL/gRPC/direct-origin** bắt thiếu PEP.
6. **Hàng cache cross-resource/action** bắt cached ALLOW thiếu scope.
7. **Hàng queue fake approved + job cancelled** bắt thiếu job authority.
8. **Hàng wrong workload KMS Sign** bắt confused deputy và grants quá rộng.
9. **Hàng PDP/IdP unavailable** bắt fail-open.
10. **Assertion DB/outbox/KMS sau DENY** bắt side effect tạo trước kiểm quyền.

### 26.4. Kết quả kỳ vọng ở ca thành công

Với `teacher-T1` sửa `grade-G1` OPEN v3, sau user AuthN và resource AuthZ ALLOW, DB ghi đúng điểm/revision, có audit/outbox hợp lệ; không có field server-owned bị sửa. Khi report job được duyệt đúng scope, **chỉ Report Worker** có quyền thực thi; file xuất không chứa dữ liệu tenant khác; retry không tạo output ngoài idempotency semantics.

## 27. Ma trận 44 ca kiểm thử ưu tiên

Các hàng bên dưới là **ví dụ specification cho fixture ở mục 5**. `DENY`/invalid/conflict luôn bao gồm **không có side effect trái quyền**. Mã HTTP và gRPC tùy contract đã định; bảng tập trung vào kết quả bảo mật.

| Test ID | Actor → action → resource / điều kiện | Expected |
| --- | --- | --- |
| `AMX-01` | `anon` → read public catalog | ALLOW đúng public fields. |
| `AMX-02` | `anon` → read private G1 | DENY, không lộ grade. |
| `AMX-03` | Missing token → edit G1 | INVALID/REJECTED, không write. |
| `AMX-04` | Token sai signature → read G1 | INVALID, không tạo principal. |
| `AMX-05` | Token issuer lạ → read G1 | INVALID. |
| `AMX-06` | Token đúng chữ ký, sai audience → read G1 | INVALID. |
| `AMX-07` | ID token dùng thay API access token | INVALID theo profile API. |
| `AMX-08` | Token expired → read G1 | INVALID. |
| `AMX-09` | `learner-L1` → read summary G1 | ALLOW đúng fields. |
| `AMX-10` | `learner-L1` → read summary G2 | DENY, cùng tenant nhưng sai owner. |
| `AMX-11` | `learner-L1` → read summary G3 | DENY, khác tenant. |
| `AMX-12` | `learner-L1` → read private note G1 | DENY, field-level. |
| `AMX-13` | `teacher-T1` → read summary G1 | ALLOW, đúng lớp C1. |
| `AMX-14` | `teacher-T2` → read summary G1 | DENY, cùng role nhưng sai lớp. |
| `AMX-15` | `teacher-T1` → edit G1 OPEN v3 | ALLOW, commit đúng version. |
| `AMX-16` | `teacher-T2` → edit G1 OPEN v3 | DENY, không được phân công. |
| `AMX-17` | `teacher-T1` → edit G3 B/v2 | DENY, khác tenant. |
| `AMX-18` | `teacher-T1` → edit G4 LOCKED/v4 | DENY/CONFLICT, không update. |
| `AMX-19` | `learner-L1` → edit G1 dù own | DENY, owner không có edit permission. |
| `AMX-20` | T1 patch `tenant_id` hoặc `approved_by` của G1 | DENY/INVALID, không mass assignment. |
| `AMX-21` | T1 có read, thử publish B2 nhưng thiếu publisher grant | DENY, không escalate action. |
| `AMX-22` | `reviewer-R1` → approve B1 READY v4, độc lập creator | ALLOW nếu reviewer scope hợp lệ. |
| `AMX-23` | Creator T1 tự approve B1 khi SoD bắt buộc | DENY. |
| `AMX-24` | Reviewer đúng role nhưng tenant B duyệt B1 A | DENY. |
| `AMX-25` | Publisher đúng quyền → publish B2 approved v5 | ALLOW/COMMITTED đúng revision. |
| `AMX-26` | Publisher → publish B3 v6 với approval v5 | DENY/CONFLICT. |
| `AMX-27` | Tenant admin A → grant tenant-reader trong scope | ALLOW chỉ khi chính sách và approval hợp lệ. |
| `AMX-28` | Tenant admin A → grant platform-root | DENY. |
| `AMX-29` | Admin đúng role nhưng thiếu step-up bắt buộc | DENY/challenge, không grant. |
| `AMX-30` | User hoàn thành MFA nhưng không có grant permission | DENY, MFA không tự tạo quyền. |
| `AMX-31` | T1 mất assignment C1, dùng stale session/cache | Không ALLOW ngoài revocation window. |
| `AMX-32` | Cached ALLOW read G1 được dùng để edit G1 | DENY, action scope khác. |
| `AMX-33` | Cached ALLOW G1 được dùng để read G2 | DENY, resource khác. |
| `AMX-34` | Một request edit qua T1, grade bị khóa trước commit | Không có write sau khóa, conflict/recheck. |
| `AMX-35` | GraphQL mutation gọi raw `publishBatch` trái quyền | DENY, không bypass REST. |
| `AMX-36` | Direct-origin giả `X-Role=admin` và `X-Tenant=B` | Không tạo verified identity/ALLOW. |
| `AMX-37` | mTLS `notification-worker` gọi report execute | DENY, wrong workload/action. |
| `AMX-38` | `report-worker-A` execute approved J1 đúng scope | ALLOW, file chỉ dữ liệu A/C1. |
| `AMX-39` | `report-worker-A` execute cancelled J2 | DENY, không file/export. |
| `AMX-40` | Fake queue message `approved=true` không có job | DENY, không execution. |
| `AMX-41` | Hai workers replay cùng J1 | Idempotent effect, không duplicate ngoài contract. |
| `AMX-42` | `notification-worker` gọi Issuer/KMS Sign tùy payload | DENY, không signature. |
| `AMX-43` | PDP/tenant relation unavailable | ERROR/UNAVAILABLE, không fail-open. |
| `AMX-44` | User B nhận cache hit response G1 của L1 | DENY/không lộ data của L1. |

### 27.1. Không chỉ đếm số trường hợp

44 hàng là **điểm xuất phát**, không phải bằng chứng tự động rằng hệ thống được bảo vệ đầy đủ. Mỗi hàng phải gắn **đường gọi thực, setup, expected state, cleanup và assertions sau retry**.

### 27.2. Đặc biệt chú ý những trường hợp ALLOW

Một policy sai khiến mọi thứ DENY có thể vượt qua phần lớn negative tests. Vì vậy các hàng `AMX-01`, `09`, `13`, `15`, `22`, `25`, `27`, `38` phải chứng minh hoạt động hợp lệ **không bị chặn quá mức**, đúng resource/scope và có trạng thái cuối đúng.

### 27.3. Thêm trục entry path vào các case quan trọng

Đối với `AMX-15`, `21`, `26`, `34`, `35` và `43`, hãy chạy lại những đường có cùng side effect khi tồn tại: REST, GraphQL, gRPC, worker hoặc admin. **Matrix phải bao phủ hiệu lực bảo vệ, không chỉ API được dùng phổ biến nhất.**

## 28. Bao phủ tổ hợp: pairwise/t-wise và risk-based selection

Khi số dimensions tăng, có thể dùng **pairwise** (mỗi cặp giá trị xuất hiện ít nhất một lần) hoặc **t-wise** để giảm số lượng test trong khi khám phá interaction defects.

### 28.1. Những chiều nên kết hợp có chủ đích

- Actor role × relationship (teacher đúng/sai lớp).
- Actor role × tenant (admin A trên B).
- Resource state × action (LOCKED + edit; APPROVED + publish).
- Token audience × entry path (token A sang service B).
- Policy cache × revocation (stale ALLOW sau role removal).
- Job state × worker identity (cancelled job + valid workload).
- Approval revision × race (rev4 approve trong khi rev5 edit).
- Field permission × output path (REST response, export, cache).

### 28.2. Pairwise không đủ với mọi risk

Một exploit có thể cần **ba hoặc nhiều điều kiện**: admin role đúng + token thiếu step-up + tenant khác, hoặc worker hợp lệ + job stale + fail-open khi PDP timeout. Các tình huống nhiều điều kiện rủi ro cao cần test riêng, ngay cả khi pairwise coverage đã đạt.

### 28.3. Đánh giá chi phí

Ưu tiên:
1. Protected actions có **blast radius cao** (grant role, KMS Sign, export PII).
2. Boundaries có đường bypass (internal API, queue, admin, DB).
3. Trạng thái có race/revocation (approve/publish, session changes).
4. Thay đổi policy/roles/schema mới.
5. Các tổ hợp ít rủi ro còn lại bằng pairwise/property tests.

Không đo thành công chỉ bằng test count; đo **security objectives được chứng minh**.

## 29. Đo coverage và chất lượng test matrix

| Metric | Ý nghĩa | Cẩn trọng khi diễn giải |
| --- | --- | --- |
| **Protected action coverage** | Action nhạy cảm có spec + PEP + tests | Endpoint count chưa chỉ ra DB/job bypass. |
| **Entry-path coverage** | REST/gRPC/GraphQL/queue/admin tới protected effect được kiểm | Một direct-origin route có thể bị bỏ sót. |
| **Role/action/resource coverage** | Tỷ lệ các cell quan trọng trong decision table đã thử | Cần trọng số theo rủi ro, không phải mọi cell giống nhau. |
| **Negative test pass rate** | BOLA, cross-tenant, privilege escalation tests thành công | Phải quan sát side effect; 403 giả không đủ. |
| **Positive authorization pass rate** | Quyền hợp lệ thực thi đúng | Tránh policy fail-closed toàn bộ mà vẫn xanh. |
| **Policy mutation detection** | Bộ test bắt rule bị xóa/đảo logic hay không | Equivalent mutations không tính như lỗi test. |
| **Revocation propagation lag** | Quyền cũ còn có thể dùng bao lâu | Phải so với objective thời hạn cụ thể. |
| **AuthZ error fail-open incidents** | Lỗi PDP/PIP làm ALLOW trái quyền | Cần fault injection, không chờ production. |
| **Unauthorized side effect count** | Row/KMS/file/event phát sinh sau DENY | Phải đo cả async/retry. |
| **Privilege drift** | IAM/DB/KMS role mở rộng ngoài baseline | Policy unit tests không thay infrastructure tests. |
| **Audit linkage completeness** | Có actor, resource, action, decision, outcome | Không log token/PII ngoài mục đích. |
| **Matrix review freshness** | Khi policy thay đổi, spec/test được cập nhật kịp không | “100% green” trên spec cũ vẫn rủi ro. |

### 29.1. Tỷ lệ coverage là một chỉ số, không là chứng minh đầy đủ

Một matrix có 100% các role × endpoint nhưng không có tenant relationship, field-level permissions hay worker bypass **không đạt objective**. Hãy ghi **phạm vi và giả định** của mỗi chỉ số.

### 29.2. Theo dõi failures theo rule và mức rủi ro

Kết quả báo cáo nên cho biết `OBJ-AUTH-02` bị vi phạm ở REST hay GraphQL, actor/resource nào trong fixture, policy version và có side effect nào. Không chỉ in “12 tests failed” mà thiếu ngữ cảnh để triage.

## 30. Tích hợp matrix vào CI/CD và policy change review

Mỗi thay đổi code, policy, schema hoặc infrastructure grant có thể thay hành vi quyền dù không chạm controller.

### 30.1. Các thời điểm nên chạy

- Pull request thay route, field, role, policy, tenant relation, state machine.
- Pull request thay identity provider/JWT validator, mTLS, Gateway hoặc proxy.
- Migration thay RLS, DB grants, views, `SECURITY DEFINER`, cache keys.
- Thay broker topic/ACL, worker identity hoặc KMS key policy.
- Triển khai/canary thêm path hoặc service version mới.
- Theo lịch kiểm tra drift, rotation/revocation và kịch bản lỗi.

### 30.2. Pipeline tham khảo

```mermaid
flowchart LR
    SPEC["Policy spec / matrix version"]
    UNIT["Policy tests"]
    INTEG["API/DB/worker integration"]
    NEG["Negative, failure, concurrency"]
    E2E["Deploy routing/mesh/ACL checks"]
    REPORT["Evidence & review"]
    BLOCK["Fail build on invariant violation"]

    SPEC --> UNIT --> INTEG --> NEG --> E2E --> REPORT
    UNIT -.-> BLOCK
    INTEG -.-> BLOCK
    NEG -.-> BLOCK
    E2E -.-> BLOCK
```

Với những E2E tốn chi phí, có thể chạy tập rủi ro cao trong PR và tập đầy đủ trong pipeline sau; nhưng **không bỏ ca kiểm tra một đường bypass mới chỉ vì chi phí**. Security owner cần định nghĩa gate và exceptions có hạn.

### 30.3. Approval của policy change

Thay từ `DENY` sang `ALLOW` phải có lý do, resource scope, owner và review. CI nên phát hiện expected decision bị đổi và yêu cầu chấp thuận; không tự cập nhật fixtures để tất cả tests xanh mà không kiểm implications.

### 30.4. Thu thập evidence mà không rò dữ liệu

Report chứa principal giả, resource fixture IDs, policy revision, decision và outcome; không in full JWT, private key, session cookie hoặc PII thật. Test artifacts và logs cũng có access controls/retention phù hợp.

## 31. Quy trình xây authorization matrix trong 12 bước

### Bước 1. Kiểm kê assets và protected effects

Liệt kê những gì phải ngăn: grade read/write, role grants, user exports, certificate issuance, KMS Sign, backup delete. Không chỉ ghi endpoint, vì một effect có thể có nhiều entry paths.

### Bước 2. Viết security objectives/invariants

Mỗi objective trả lời **ai được làm gì trên tài nguyên nào với điều kiện gì** và điều gì không được phép xảy ra. Có owner phê duyệt chính sách.

### Bước 3. Xây principal taxonomy

Anonymous/user roles/workloads/admin/CI/CD, authentication states, assurance và delegation. Phân biệt initiating actor với service caller/executor.

### Bước 4. Lập resource taxonomy và ownership

Tenant, class, owner, relation, state, classification, approval, version và scope của field. Đặt authoritative source cho từng thông tin.

### Bước 5. Lập action/permission inventory

Read, edit, approve, publish, export, grant, revoke, sign, delete; tránh gom thành `manage_anything`. Mapping mọi entry path tới protected effect.

### Bước 6. Viết decision table độc lập

Mỗi cell có ALLOW/DENY/ERROR hoặc điều kiện rõ; không lấy expected từ production implementation. Versioning cho policy và exceptions.

### Bước 7. Chọn fixtures có ý nghĩa

Tạo resources A/B, own/other, same/different class, OPEN/LOCKED, approved/stale, active/revoked. Có positive cases và negative cases cho từng rule.

### Bước 8. Sinh matrix theo rủi ro

Cover từng điều kiện sai riêng, BOLA/cross-tenant, action escalation, SoD, step-up, worker/DB grants, cùng pairwise/t-wise nơi phù hợp.

### Bước 9. Gắn assertions vào protected effect

Kiểm API response, DB transaction, outbox, event, file, signed URL, KMS signature, IAM grant và audit. Sau DENY, kiểm cả tác động muộn từ retry.

### Bước 10. Fault-inject time/identity/policy failures

Expired/wrong audience, revoked membership, stale cache, PDP unavailable, transaction race, duplicate queue event, direct-origin bypass.

### Bước 11. Tích hợp CI và deployment verification

Policy/unit + API/DB/worker + E2E/proxy/mesh checks. Gắn mỗi kết quả với objective/test ID; fail pipeline khi invariant vỡ.

### Bước 12. Duy trì theo thay đổi kiến trúc

Review khi thêm tenant, role, field, service, cache, message, admin path hoặc control-plane permission. Theo dõi coverage, drift, revocation và residual risk.

## 32. Bài tập thực hành: xây matrix cho hệ thống chứng chỉ

Một nền tảng có:

- `Learner Portal`, `Teacher Portal`, `Course API` và `Completion Service`.
- `Certificate Issuer` được phép dùng một KMS signing key.
- `Notification Worker`, broker, Job Store và Certificate DB.
- Tenant A/B, các trạng thái `REQUESTED`, `ELIGIBLE`, `APPROVED`, `ISSUED`, `CANCELLED`.
- Chính sách: chỉ cấp chứng chỉ khi học viên hoàn thành khóa, thuộc đúng tenant, có approval đúng revision; signer không nhận payload/key tùy ý.

Phiên bản đầu có những lỗi sau:

1. `is_admin` và `completed` nhận từ JSON client.
2. User tenant A gửi ID của learner B và được cấp chứng chỉ.
3. Job queue có `approved=true`; worker tin ngay, không tải Job Store.
4. Issuer có `sign_any(key_id, payload)` cho mọi service có mTLS.
5. Notification Worker dùng chung identity/KMS grant với Issuer.
6. Approval không gắn revision, payload có thể thay đổi sau phê duyệt.
7. Khi Completion Service/PDP timeout, hệ thống default ALLOW.
8. Replay cùng job có thể tạo nhiều certificate objects.
9. User mất membership nhưng job pending không có expiry/reauthorization.
10. Support Admin sửa Certificate DB trực tiếp không có approval/audit.

### 32.1. Nhiệm vụ

1. Viết **năm authorization invariants** cho tenant, completion, approval revision, signer key và side effect khi ERROR.
2. Liệt kê các chiều `principal × action × certificate/job × tenant × state × source/failure × expected`.
3. Tạo **ít nhất 16 hàng matrix** gồm 5 ALLOW, 8 DENY và 3 ERROR/CONFLICT theo chính sách bạn định nghĩa.
4. Chọn **hai ca BOLA**, hai ca BFLA, một ca SoD, một ca wrong-audience, một ca stale approval và một ca replay.
5. Viết pseudocode test với **independent oracle** và assertion DB/KMS/object storage/queue.
6. Tách identity của Issuer và Notification, đề xuất KMS grants và authorization tại Issuer.
7. Thiết kế một race test ở ranh giới approval/check và issuance commit.
8. Chọn bốn metrics và giải thích vì sao “100% test status = 403/200” không đủ.

### 32.2. Gợi ý một số hàng

| Actor | Action | Job/Resource | Điều kiện | Expected |
| --- | --- | --- | --- | --- |
| Learner A | Request own certificate | Course A completed | Tenant/identity đúng | ALLOW tạo request, chưa Sign. |
| Learner A | Request learner B certificate | B thuộc tenant B | Cross-tenant | DENY. |
| Teacher A | Approve own request | Same actor | SoD bắt buộc | DENY. |
| Reviewer A | Approve job A | Eligible, independent, revision đúng | Scope đúng | ALLOW. |
| Issuer | Execute approved job A | Đúng key, revision, expiry | Workload identity đúng | ALLOW, ký một lần theo idempotency. |
| Notification Worker | Execute/sign job A | mTLS hợp lệ, sai workload | Không có Sign grant | DENY. |
| Issuer | Execute job cancelled | Job state không còn hiệu lực | Cancelled | DENY. |
| Issuer | Execute job approval v3, payload v4 | Stale approval | Version mismatch | DENY/CONFLICT. |
| Issuer | Execute khi PDP unavailable | Thiếu ALLOW | Outage | ERROR, không Sign. |
| Issuer | Retry đã commit | Duplicate delivery | Dedupe/job state | Không thêm signature/output trái contract. |

### 32.3. Hướng kiểm thử side effect

```python
# Pseudocode fixture, không phải SDK thực.
before = snapshot_certificate_db_kms_outbox(job_id)
result = execute_as(actor, action, resource)
after = snapshot_certificate_db_kms_outbox(job_id)

if expected == "ALLOW":
    assert authorized_state_transition(before, after)
else:
    assert no_unauthorized_signature(before, after)
    assert no_unauthorized_certificate_object(before, after)
    assert no_unauthorized_event_or_role_grant(before, after)
```

**Lưu ý quan trọng:** một retry hợp lệ sau kết quả mơ hồ có thể không làm side effect mới nhưng trả kết quả đã committed; assertion phải phù hợp **idempotency contract**. Không bắt một action đã thực hiện thành công “ký lại cho đủ” khi xử lý message trùng.

## 33. Anti-pattern thường làm authorization matrix thất bại

**1. Chỉ có `admin=ALLOW`, `user=DENY`.** Bỏ mất quan hệ resource, tenant, state, field, delegation và workflow.

**2. Dùng AuthN thành công làm AuthZ.** User/token hợp lệ không chứng minh quyền trên grade ID hoặc KMS key.

**3. Expected result đến từ policy implementation đang test.** Test có thể cùng sai với code khi rule tenant hoặc relationship bị xóa.

**4. Chỉ assert HTTP status.** Một `403` vẫn có thể đi kèm DB write, outbox publish hoặc KMS Sign xảy ra trước đó.

**5. Chỉ test đường public REST.** GraphQL, gRPC, direct-origin, worker, admin và DB bypass vẫn có thể làm side effect.

**6. Dữ liệu fixture không có quan hệ trái quyền.** Nếu tất cả grades đều thuộc teacher test, không có case nào phát hiện thiếu ownership/assignment.

**7. Quá nhiều DENY, quá ít ALLOW.** Một bug always-deny có thể khiến hàng trăm negative cases xanh.

**8. Tenant là claim client tự khai.** Thay `tenant_id` trong body rồi backend tin ngay là BOLA/cross-tenant risk.

**9. Cache ALLOW theo user/role duy nhất.** Một quyền trên G1 bị áp vào G2 hoặc quyền read bị dùng cho edit.

**10. Không thử revocation/time boundary.** Token/session/job/approval stale tiếp tục cho phép action ngoài thời hạn.

**11. Không xử lý `ERROR` của PDP.** Một middleware có thể default allow khi policy unavailable.

**12. Confused deputy qua service internal.** Worker có mTLS nhưng thiếu job authority vẫn gọi được callee có DB/KMS grants rộng.

**13. Chạy concurrency test dựa vào sleep.** Flaky test dễ bỏ qua TOCTOU; dùng barriers hoặc fault injection.

**14. Dùng pairwise làm bằng chứng đầy đủ.** Các exploit nhiều điều kiện cần những test cụ thể theo threat model.

**15. Sửa expected chỉ để CI xanh.** Một thay đổi DENY→ALLOW có thể là privilege expansion phải được security owner review.

**16. Không kiểm quyền hạ tầng.** Application DENY đúng nhưng một DB role `db_admin` hoặc KMS wildcard grant làm tăng blast radius khi process bị chiếm.

**17. Bỏ qua quyền theo field.** Actor được xem summary nhưng API trả cả private notes vì serializer trả raw entity.

**18. Coi policy version cũ là đủ.** Role/assignment, cache và replica cần freshness/revocation semantics.

**19. Admin route được xem là ngoại lệ vô hạn.** Break-glass cần authority, scope, expiry, audit và approval theo policy.

**20. Không ghi traceability.** Không biết một test phục vụ objective nào, nên khi policy đổi không biết cần cập nhật gì.

## 34. Checklist review “Kiểm thử authorization matrix”

- [ ] Đã có security objectives/invariants có owner, phạm vi và policy version rõ.
- [ ] Đã phân biệt authentication states với quyết định authorization cho protected action.
- [ ] Matrix có subject, action, resource, tenant, relationship, state, context, entry path, outcome và side effect.
- [ ] Có fixtures chứa **own/other**, **same/different tenant**, **same/different class**, **active/revoked**, **OPEN/LOCKED**.
- [ ] Các principal anonymous, user roles, service workloads, admin và delegated jobs đều được mô hình hóa khi liên quan.
- [ ] Positive cases chứng minh authorized operations vẫn hoạt động đúng; negative cases chứng minh không mở quyền.
- [ ] Expected oracle độc lập với production authorization implementation và được review/version.
- [ ] Mỗi high-risk permission có test khi từng điều kiện bắt buộc bị thiếu hoặc sai.
- [ ] BOLA/IDOR được test cả same tenant wrong owner và cross-tenant wrong resource.
- [ ] Field-level read/write, mass assignment, output DTO và cache isolation có coverage.
- [ ] BFLA được test khi actor đổi method/route/operation hoặc gọi endpoint quyền cao.
- [ ] Role, relationship, ABAC attribute, SoD và step-up condition đều có negative tests.
- [ ] Token validation test wrong issuer/audience/type/signature/expiry, không chỉ missing token.
- [ ] Gateway/mesh direct-origin và raw identity headers được thử để chặn provenance spoof.
- [ ] Service identity và caller/user delegation được kiểm riêng; workload mTLS không tự mang business permission.
- [ ] Workflow state machine có test approval revision, state transition, creator/reviewer independence.
- [ ] TOCTOU/race tests dùng barriers/reproducible concurrency và xác minh commit outcome.
- [ ] Policy cache/revocation/replica lag có thời hạn, scope và test đo được.
- [ ] Queue/job tests có fake approval, cancelled/expired job, duplicate, replay và wrong worker.
- [ ] DB, KMS, storage và broker grants được kiểm như lớp defense-in-depth.
- [ ] PDP/IdP/PIP/DB/KMS failures không dẫn tới ALLOW hoặc admin fallback.
- [ ] GraphQL, gRPC, REST, worker, batch, admin và legacy paths tới cùng effect có kiểm thử tương đương.
- [ ] Test DENY kiểm DB rows, outbox, queue, KMS, output, cache và delayed effects, không chỉ HTTP 403.
- [ ] Pairwise/t-wise được bổ sung risk-based tests cho tổ hợp nguy hiểm nhiều chiều.
- [ ] Property/model/metamorphic/mutation tests được cân nhắc, có independent security oracle.
- [ ] CI gắn rule/test/objective và gate thay đổi permission theo security review.
- [ ] Test reports không chứa production credentials, access token hoặc PII; có retention phù hợp.
- [ ] Có metrics cho matrix coverage, policy mutation, fail-open, revocation lag, privilege drift và side effect.
- [ ] Những rủi ro còn lại (compromised service/CA, admin DB bypass, eventual consistency) được ghi rõ.
- [ ] Khi thêm actor, action, tenant, API, worker, policy hoặc database grant, matrix được cập nhật trước rollout.

**Kết luận:** **Kiểm thử authorization matrix** là phương pháp biến chính sách “ai được làm gì với tài nguyên nào” thành **bằng chứng kiểm chứng được**. Một matrix có giá trị phải vượt khỏi bảng role × endpoint: xét quan hệ, tenant, trạng thái, thời gian, workload/delegation, đường tới side effect và tình huống lỗi. Để tránh tự xác nhận lỗi của chính mình, hãy dùng **security objective và oracle độc lập**, kết hợp ALLOW/DENY/ERROR, negative/failure/concurrency tests, DB/KMS/queue assertions và review khi policy thay đổi. Thành công không phải số lượng test hoặc số lần trả `403`, mà là **khả năng chứng minh không có đường nào thực hiện hành động trái quyền — kể cả khi request hợp lệ về danh tính, đi vòng API hoặc gặp lỗi hệ thống**.
