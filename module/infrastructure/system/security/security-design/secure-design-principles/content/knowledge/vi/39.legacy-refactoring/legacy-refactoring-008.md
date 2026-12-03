# Migration không làm mở rộng quyền

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao **migration hệ thống legacy** có nguy cơ tạo **privilege creep** dù mục đích thay đổi chỉ là nâng cấp hạ tầng, framework hoặc mô hình phân quyền.
2. Thiết lập **security invariant không mở rộng quyền** trên bộ bốn `principal–action–resource–context`, thay vì chỉ so tên role hoặc kiểm tra request thành công.
3. Kiểm kê quyền thực tế trong hệ thống cũ, xác định ranh giới tin cậy, thiết kế ánh xạ sang hệ thống mới và phát hiện các quyền tăng ngoài ý định.
4. Lựa chọn chiến lược chuyển đổi **shadow evaluation, dual enforcement, canary, strangler** và chính sách fail-safe không tạo đường bypass.
5. Kiểm soát chuyển đổi danh tính người dùng, service account, job nền, tài nguyên, tenant, secret và quyền quản trị tạm thời theo nguyên tắc đặc quyền tối thiểu.
6. Thiết kế phép thử **negative authorization**, đối chiếu policy, giám sát quyết định allow/deny và quy trình rollback để chứng minh migration không tạo quyền trái phép.
7. Lập hồ sơ quyết định, bằng chứng nghiệm thu và điều kiện gỡ các đặc quyền/tuyến truy cập legacy sau khi chuyển đổi.

## 1. Vì sao migration có thể âm thầm mở rộng quyền?

Một nền tảng học tập cũ có hai vai trò: `teacher` được xem kết quả học viên trong những lớp mình quản lý và `student` chỉ được xem kết quả của chính mình. Khi chuyển sang API mới, đội kỹ thuật dùng một quyền chung `results:read` để đơn giản hóa logic. Gateway đã xác thực người dùng và kiểm tra quyền `results:read`, nhưng không kiểm tra **lớp học, học viên hay tenant** tại dịch vụ đích.

Tất cả kiểm thử “giáo viên xem kết quả được” đều PASS. Tuy nhiên, giáo viên có thể đổi `student_id` trong URL để đọc dữ liệu học viên thuộc lớp khác. Chức năng cũ vẫn hoạt động, nhưng **phạm vi quyền đã mở rộng**.

Vấn đề này không riêng RBAC. Migration có thể làm tăng quyền qua những thay đổi tưởng chừng vô hại:

- Chuyển bảng quyền cũ sang nhóm IAM mới có wildcard.
- Gộp nhiều service account thành một tài khoản kỹ thuật có quyền rộng.
- Đưa authorization từ backend ra gateway nhưng quên bảo vệ đường gọi trực tiếp.
- Tái tạo dữ liệu mà mất owner hoặc `tenant_id`, rồi mặc định cấp quyền cho toàn tổ chức.
- Chuyển session sang token mới nhưng không kiểm tra audience, scope, thời hạn hoặc trạng thái thu hồi.
- Đặt fallback `allow` khi policy service chưa sẵn sàng để tránh gián đoạn.
- Giữ tài khoản, API key và route legacy sau khi hệ thống mới hoạt động.

**Migration không làm mở rộng quyền** là một mục tiêu thiết kế: khi thay cách biểu diễn danh tính, policy, dữ liệu hay topology, hệ thống mới không được cho phép một chủ thể thực hiện hành động trên tài nguyên mà chủ thể đó **không có quyền hợp lệ theo chính sách nghiệp vụ đã được phê duyệt**.

Trong module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`, đây là ứng dụng trực tiếp của **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi theo hướng bảo vệ, xác định ranh giới tin cậy và giảm bề mặt tấn công**. Đích đến không phải giữ nguyên mọi thiếu sót của hệ thống cũ mà là bảo toàn — hoặc thu hẹp — quyền theo mục tiêu bảo mật đã được xác nhận.

### 1.1. “Không mở rộng quyền” không đồng nghĩa “giữ mọi quyền cũ”

Hệ thống cũ có thể đã cấp quyền quá mức. Việc sao chép mọi quyền cũ không chứng minh thiết kế mới tốt. Cần phân biệt:

| Khái niệm | Ý nghĩa | Cách sử dụng |
| --- | --- | --- |
| **Quyền thực tế cũ** | Hệ thống cũ đang cho phép điều gì, kể cả quyền thừa | Bằng chứng để tìm chênh lệch |
| **Quyền nghiệp vụ hợp lệ** | Hành động nào cần được phép theo mục đích và phê duyệt hiện hành | Baseline mục tiêu khi migration |
| **Quyền mới có hiệu lực** | Hệ thống mới thật sự cho phép gì sau mapping, policy và deploy | Đối tượng bắt buộc kiểm chứng |
| **Thay đổi quyền có chủ đích** | Cấp/thu quyền do nghiệp vụ quyết định trong migration | Cần quyết định riêng, bằng chứng và owner |
| **Privilege creep** | Quyền tăng không có nhu cầu hoặc phê duyệt phù hợp | Điều cần phát hiện và ngăn chặn |

Migration có thể hợp lệ khi **giảm** quyền của admin cũ xuống phạm vi nhỏ hơn. Một quyền mới phục vụ tính năng mới cũng có thể hợp lệ, nhưng đó là **grant được phê duyệt riêng**, không được ngụy trang thành “đổi định dạng role”.

### 1.2. Invariant nền tảng

Với mỗi chủ thể `p`, hành động `a`, tài nguyên `r` và ngữ cảnh `c`:

```text
ALLOW_NEW(p, a, r, c)
    => ALLOW_APPROVED(p, a, r, c)

ALLOW_APPROVED =
    quyền nghiệp vụ hợp lệ đã được xác nhận
    + những grant mới được phê duyệt rõ trong phạm vi thay đổi
```

Có thể đối chiếu thêm quyền cũ:

```text
UnexpectedExpansion =
    { request | ALLOW_NEW(request) = true
                and ALLOW_APPROVED(request) = false }

PolicyDiff =
    { request | ALLOW_OLD(request) != ALLOW_NEW(request) }
```

Hai tập **khác nhau**. `PolicyDiff` gồm cả trường hợp cố tình loại bỏ quyền cũ, thay đổi được duyệt hoặc sai lệch kỹ thuật. `UnexpectedExpansion` là những yêu cầu mà policy mới cho phép nhưng không có cơ sở nghiệp vụ/phê duyệt. Một hệ thống cũ đã có lỗi phân quyền không thể dùng làm chuẩn duy nhất để khẳng định hệ thống mới an toàn.

Việc so sánh phải dựa trên **ý nghĩa tương đương của tài nguyên/hành động**, vì sau migration tên role, endpoint hoặc object có thể đổi.

## 2. Nhận diện ranh giới tin cậy trước khi refactor

### 2.1. Một kiến trúc chuyển đổi điển hình

```mermaid
flowchart LR
    U["User / legacy client"] --> E["Gateway / identity proxy"]
    E --> L["Legacy API"]
    E --> N["New API"]
    L --> O[("Legacy data / ACL")]
    N --> D[("New data / ownership")]
    N --> Q[("Queue")]
    Q --> W["New worker"]
    W --> D
    L -. "Dual-read / migration" .-> D
    ID["Identity / policy"] --> E
    ID --> N
    ID --> W
    N --> A["Audit"]
    W --> A
```

Đừng cho rằng bảo vệ ở gateway bao phủ mọi đường. API mới có thể được gọi từ job, worker, mạng nội bộ, console quản trị hoặc dịch vụ đối tác. Vì vậy, ở mỗi cạnh cần hỏi:

1. **Ai gọi?** Danh tính được xác thực ở đâu, do nguồn tin cậy nào cấp?
2. **Có quyền gì?** Ai thực thi authorization, ở gateway, tại service, database hay tất cả các lớp liên quan?
3. **Đối tượng nào?** Tài nguyên có owner, tenant, classification và quan hệ được xác minh ra sao?
4. **Ngữ cảnh nào?** Môi trường, trạng thái nghiệp vụ, phân cấp tổ chức, vùng hoặc điều kiện phiên có ảnh hưởng tới quyền?
5. **Đường lỗi nào?** Policy service timeout, token thiếu claim, cache cũ, broker giao lại hoặc failover sẽ làm gì?
6. **Tuyến bỏ qua nào?** Endpoint nội bộ, API cũ, debug, batch hoặc direct-origin có thể né điểm kiểm tra mới không?

### 2.2. Những thay đổi thường làm mất ranh giới quyền

| Thay đổi | Rủi ro mở rộng quyền | Biện pháp kiểm chứng |
| --- | --- | --- |
| Monolith → microservice | Service mới tin header user từ gateway | Chống giả mạo header, xác minh caller và resource authorization |
| Session → JWT | Token có scope rộng, claim cũ hoặc sai audience | Kiểm tra chữ ký, issuer, audience, expiry, scope và revocation policy |
| RBAC → ABAC | Role mapping bỏ mất điều kiện owner/tenant | So sánh quyết định trên resource/context thực |
| Database cũ → mới | Owner/ACL bị mất hoặc gán mặc định toàn cục | Đối soát dữ liệu, deny với record thiếu ownership |
| VM → container/Kubernetes | Workload mới dùng service account mặc định có quyền rộng | So IAM/RBAC, quyền hiệu lực, network và secrets |
| Tác vụ đồng bộ → queue | Worker thực hiện bằng quyền service, bỏ ngữ cảnh người dùng | Xác thực event, liên kết operation và policy tại worker |
| Multi-tenant partition → bảng dùng chung | Bộ lọc tenant chỉ tồn tại tại một query | Enforcement theo resource, test cross-tenant ở mọi đường |
| Phân quyền local → identity provider | Nhóm kế thừa và mapping role không tương đương | Review effective group membership và privilege diff |
| Chuyển vùng hoặc failover | Chính sách vùng dự phòng rộng hơn | So policy và kiểm tra tất cả deployment target |

## 3. Kiểm kê quyền thực tế trước migration

### 3.1. Thu thập quyền theo ba lớp

Chỉ đọc tài liệu role không đủ. Cần hiểu **effective permissions** — quyền cuối cùng sau khi tính cả role kế thừa, nhóm, điều kiện, deny, ACL, service identity và đường truy cập thực tế.

1. **Identity inventory:** người dùng, nhóm, robot, service account, principal đối tác, tài khoản break-glass, credential và owner.
2. **Policy inventory:** RBAC role, IAM policy, ACL, resource policy, ownership, điều kiện tenant, feature flags, deny overrides.
3. **Enforcement inventory:** route, method, policy engine, gateway, service, database, queue, object storage, nơi nào thật sự từ chối request.

Nên ghi thêm các quyền **không còn sử dụng**. Chúng là cơ hội giảm bề mặt tấn công, nhưng không tự ý xóa nếu chưa xác minh tác động và có thẩm quyền.

### 3.2. Bảng quyền chuẩn hóa

Thay vì so tên role, chuyển thành bảng quyết định:

| Principal class | Action | Resource | Context | Expected old | Approved target |
| --- | --- | --- | --- | --- | --- |
| `student` | `results:read` | Kết quả của chính mình | Tenant hợp lệ | ALLOW | ALLOW |
| `student` | `results:read` | Kết quả học viên khác | Cùng tenant | DENY | DENY |
| `teacher` | `results:read` | Học viên trong lớp phụ trách | Quan hệ giảng dạy còn hiệu lực | ALLOW | ALLOW |
| `teacher` | `results:read` | Lớp không phụ trách | Cùng tenant | DENY | DENY |
| `tenant-admin` | `users:manage` | User thuộc tenant | Role còn hiệu lực | ALLOW | ALLOW trong scope |
| `tenant-admin` | `users:manage` | User tenant khác | Mọi context | DENY | DENY |
| `report-worker` | `reports:write` | Artifact của job được giao | Workload identity hợp lệ | ALLOW | ALLOW |
| `report-worker` | `users:grant-admin` | Bất kỳ tài khoản nào | Mọi context | DENY | DENY |

Bảng này mang tính minh họa; khi hệ thống có hàng nghìn resource, nên biểu diễn thành thuộc tính, policy và các tập dữ liệu thử nghiệm có đại diện. Không đưa PII hoặc token thật vào bảng phục vụ review.

### 3.3. Snapshot có giới hạn thời gian

Trong migration dài nhiều tuần, quyền thực tế cũ có thể tiếp tục thay đổi. Một snapshot duy nhất ở ngày đầu không còn chính xác khi nhân sự đổi nhóm, người dùng chuyển tenant, lớp học đổi giáo viên hoặc có grant đặc biệt.

Cần:

- Xác định **mốc chuẩn** và lưu version của policy và snapshot owner/ACL.
- Ghi nhận những thay đổi quyền hợp lệ phát sinh trong migration, có người phê duyệt và thời điểm.
- Đối chiếu delta giữa hệ thống cũ và mới thường xuyên.
- Phát hiện quyền “mồ côi”: principal đã xóa nhưng token còn hiệu lực, group không owner, service account không còn workload.
- Quy định nguồn sự thật (*source of truth*) cho từng loại quan hệ và cách cập nhật khi hai hệ thống cùng tồn tại.

### 3.4. Tránh tin hoàn toàn vào log allow

Audit của hệ thống cũ cho biết hành động **đã xảy ra**, không chứng minh đầy đủ những hành động mà principal **có thể thực hiện**. Chẳng hạn user không bao giờ gọi endpoint admin vẫn có thể đang giữ quyền đó.

Kết hợp policy analysis, effective-permission listing, data ownership và kiểm thử âm tính. Dữ liệu sử dụng thực tế giúp ưu tiên migration, nhưng không thay thế kiểm tra quyền tiềm năng.

## 4. Thiết kế ánh xạ role, scope và resource có kiểm soát

### 4.1. Quy tắc ánh xạ phải nêu điều kiện, không chỉ tên

Ví dụ sai:

```text
Legacy role: teacher
New scope: results:read

ALLOW nếu token chứa results:read
```

Quy tắc đó mở quyền từ **lớp được phân công** thành **mọi kết quả mà API có thể đọc**.

Ví dụ đúng hơn:

```text
ALLOW nếu:
    principal đã xác thực
    AND có quyền results:read
    AND principal hiện được phân công vào lớp của student
    AND tenant của principal = tenant của resource
    AND trạng thái resource cho phép truy cập
OTHERWISE DENY
```

Không tin `tenant_id` hoặc `class_id` do client gửi làm bằng chứng phân công. Cần đối chiếu với nguồn dữ liệu hoặc policy service có thẩm quyền.

### 4.2. Những lỗi mapping phổ biến

| Mapping lỗi | Hậu quả | Hướng sửa |
| --- | --- | --- |
| Mọi admin cũ → `*:*` | Tăng quyền trên tài nguyên và dịch vụ mới | Role riêng theo action/resource, break-glass có kiểm soát |
| Group không khớp → `default-admin` | Người dùng thiếu mapping thành admin | Mặc định deny và đưa vào hàng xử lý ngoại lệ |
| Bỏ điều kiện owner | Truy cập object ID của người khác | Authorization theo quan hệ tài nguyên |
| Mọi token cũ → token mới scope rộng | Token bị đánh cắp có thêm quyền | Reissue token theo nhu cầu, audience và TTL |
| Legacy service account → shared super-account | Một workload lỗi ảnh hưởng nhiều dịch vụ | Tách identity và scope theo workload |
| ACL thiếu dữ liệu → `public` | Record mồ côi trở thành công khai | Quarantine, deny và sửa ownership |
| Deny rule không được chuyển | Một grant rộng đè mất ngoại lệ từ chối | Xác nhận semantics deny/allow và policy precedence |
| Group/role kế thừa không được tính | Người dùng có quyền khác dự kiến | So quyền hiệu lực, không so từng dòng role |

### 4.3. Semantics của deny, wildcard và hierarchy

Hai policy engine có thể khác nhau ở cách giải quyết xung đột:

- **Explicit deny overrides allow** ở hệ này nhưng hệ khác áp dụng thứ tự rule.
- `resource:*` trong hệ cũ có thể chỉ là tài nguyên thuộc một tenant, nhưng hệ mới là tất cả tenant.
- Role theo cây nhóm có thể thừa hưởng các quyền không thể thấy khi đọc role trực tiếp.
- Một nhóm “guest” có thể có quyền mặc định khác ở hai nền tảng.
- Policy mới có thể dùng `OR` ở chỗ hệ cũ dùng `AND`.

Ví dụ, hai kiểm tra `hasRole(teacher)` và `teachesClass(student.classId)` phải đồng thời đúng. Việc chuyển thành `hasRole(teacher) OR teachesClass(...)` mở quyền không mong muốn.

**Tiêu chí review:** mapping phải có diễn giải về trường hợp **allow hợp lệ, deny trái quyền và trường hợp thiếu dữ liệu**.

## 5. Thử quyền bằng đối chiếu hành vi, không chỉ unit test

### 5.1. Authorization differential testing

Có thể chạy hai policy evaluator trên cùng một tập request giả lập/an toàn:

```text
for each scenario in test_corpus:
    old = evaluate_legacy_policy(scenario)
    new = evaluate_new_policy(scenario)
    target = evaluate_approved_baseline(scenario)

    record(
        principal_class=scenario.principal_class,
        action=scenario.action,
        resource_class=scenario.resource_class,
        context=scenario.context,
        old_decision=old,
        new_decision=new,
        approved_decision=target
    )

    if new == ALLOW and target != ALLOW:
        FAIL("Unauthorized expansion")
    else if old != new:
        REQUIRE_REVIEW("Behavior changed; classify with owner")
```

Pseudocode trên biểu diễn **cách suy nghĩ**, không phải engine policy chạy trực tiếp. Với dữ liệu production, không tự phát lại request có side effect; chạy evaluation trên context đã được làm sạch hoặc ở môi trường kiểm thử an toàn.

### 5.2. Ba loại chênh lệch cần phân biệt

| Kết quả cũ → mới | Phân loại ban đầu | Cách xử lý |
| --- | --- | --- |
| DENY → ALLOW | Có thể là privilege expansion | Chặn/review; chỉ chấp nhận nếu có grant mới được phê duyệt |
| ALLOW → DENY | Có thể là hardening hoặc regression nghiệp vụ | Kiểm tra quyền hợp lệ, business impact và kế hoạch chuyển đổi |
| ALLOW → ALLOW | Chưa đủ để kết luận tương đương | So resource/context thực tế và enforcement path |
| DENY → DENY | Kỳ vọng với đường trái quyền | Kiểm tra cả bypass, fallback và đường async |
| UNKNOWN / ERROR → ALLOW | Nguy cơ fail-open | Không cho phép nếu chưa kiểm chứng theo chính sách |

Nếu endpoint và data model khác nhau, cần **adapter ngữ nghĩa** ánh xạ tài nguyên cũ sang mới. Không so `GET /legacy/class/5` với `GET /api/results` bằng phương pháp chỉ nhìn HTTP status.

### 5.3. Dữ liệu test phải bao phủ ranh giới

Một tập kiểm thử hữu ích bao gồm:

- Người có quyền đúng và người không có quyền.
- Cùng tenant nhưng khác owner, khác lớp, khác nhóm.
- Khác tenant với object ID hợp lệ.
- Tài khoản bị vô hiệu, bị xóa, mất quyền ngay trước request.
- Nhân sự chuyển phòng ban, giáo viên chuyển lớp, user đổi trạng thái.
- Group kế thừa, wildcard, deny exception, user có nhiều role.
- Object vừa được tạo, chưa có owner, tenant null, resource bị archive.
- Token hết hạn, audience sai, issuer sai, signature không hợp lệ.
- Worker, batch, webhook, admin route và direct-origin.
- Chính sách và dữ liệu bị lỗi, cache cũ, mất kết nối policy engine.
- Nhiều request đồng thời hoặc token được sử dụng xuyên phiên.
- Workload failover sang vùng khác có cấu hình policy mới/khác.

Không thể đạt bao phủ tuyệt đối chỉ với vài test. Cần kết hợp **property-based tests**, invariant checks, policy analysis và kiểm tra định kỳ trên artifact/deployment thực.

## 6. Identity migration: không để token mới mạnh hơn token cũ

### 6.1. Session và token

Chuyển từ session server-side sang JWT/OIDC hoặc một cơ chế token khác có thể làm xuất hiện quyền mới nếu:

- Không kiểm tra `aud`: token dùng cho ứng dụng A được API B chấp nhận.
- Không kiểm tra `iss` hoặc key xác thực nguồn phát hành.
- Copy mọi role nội bộ vào scope mà bên nhận hiểu rộng hơn.
- Token sống lâu hơn phiên cũ hoặc không có quy trình xử lý thu hồi.
- Dùng claim từ id token ở nơi cần access token hoặc tin giá trị token do client tự khai.
- Cache policy từ token lâu hơn thời gian quyền được phép còn hiệu lực.

Một bộ kiểm tra tiêu biểu:

```text
authorize_request(request):
    token = verify_signature_and_trusted_issuer(request.credential)
    require_expected_audience(token, "report-api")
    require_valid_time_window(token)
    require_subject_active_and_not_revoked_as_policy_requires(token)

    resource = load_resource_from_authoritative_store(request.resource_id)
    require_tenant_binding(token.subject, resource.tenant_id)
    require_permission(token.subject, request.action, resource, current_context)

    return ALLOW
```

Các bước là ví dụ; triển khai thực tế cần xác minh claim semantics theo công nghệ, chiến lược revocation và mô hình phân quyền. Không đưa bí mật ký token vào source/test fixture.

### 6.2. Không tin identity headers xuyên ranh giới

Một gateway có thể gắn `X-Authenticated-User` cho backend. Nếu backend đồng thời cho phép kết nối trực tiếp từ client, attacker có thể tự gửi header đó.

Điều kiện cần:

1. Backend chỉ nhận request trên đường đã xác thực; mạng chặn direct-origin không hợp lệ.
2. Kết nối service-to-service có identity đáng tin, có thể dùng mTLS hoặc cơ chế tương đương khi phù hợp.
3. Gateway loại bỏ header identity từ client trước khi gắn header mới.
4. Backend kiểm tra quyền **trên tài nguyên**, không chỉ dựa vào user ID gateway truyền.
5. Đường batch, webhook và admin phải có mô hình danh tính riêng, không dùng “nội bộ là đáng tin”.

### 6.3. Delegation và impersonation

Worker có thể thực hiện thay người dùng, nhưng **service identity không mặc nhiên được kế thừa toàn bộ quyền của người dùng**; ngược lại, identity của user cũng không được tin qua payload không xác thực.

Một delegated operation cần:

- Định danh **ai yêu cầu**, **service nào đang thực thi**, **được phép thực hiện hành động nào**, **trên tài nguyên nào**.
- Kiểm tra ủy quyền và giới hạn thời hạn/phạm vi.
- Không tự nâng từ quyền user lên quyền service admin.
- Ghi audit chủ thể gốc và workload thực hiện.
- Có hành vi khi quyền user bị thu hồi trước khi job chạy.

## 7. Dữ liệu migration: giữ nguyên ownership và tenant isolation

### 7.1. Schema mới có thể làm mất ngữ nghĩa quyền

Legacy có bảng `teacher_class` và `student_class`, trong khi schema mới chỉ lưu `tenant_id` trên `student_result`. Nếu logic kiểm tra lớp học bị loại bỏ, giáo viên có thể xem tất cả học viên cùng tenant.

Do đó, phải kiểm kê **quan hệ quyết định quyền**, không chỉ di chuyển cột dữ liệu. Các quan hệ quan trọng gồm:

- Owner của tài nguyên.
- Tenant, tổ chức, lớp/nhóm, dự án và vùng dữ liệu.
- Tình trạng resource và phân loại dữ liệu.
- Role hoặc assignment còn hiệu lực trong khoảng thời gian.
- ACL trực tiếp, quyền thừa hưởng, quy tắc deny.
- Quyền ủy quyền và điều kiện hết hạn.

### 7.2. Data transformation và fail-safe

Một quy tắc chuyển đổi tốt phải có chính sách cho dữ liệu thiếu:

```text
migrate_document(record):
    owner = resolve_authoritative_owner(record)
    tenant = resolve_authoritative_tenant(record)

    if owner is UNKNOWN or tenant is UNKNOWN:
        quarantine(record)
        audit("migration_unresolved_ownership", record.safe_reference)
        return NOT_MIGRATED

    write_new_document(
        content_reference=record.content_reference,
        owner_id=owner,
        tenant_id=tenant,
        access_policy=derive_approved_policy(record)
    )
```

Không nên:

```text
if owner is missing:
    owner = "all-users"
if tenant is missing:
    tenant = "global"
```

Quy tắc sau biến dữ liệu có owner chưa rõ thành tài nguyên được chia sẻ rộng. Với dữ liệu nhạy cảm, **unknown ownership phải dẫn tới quarantine/deny và điều tra**, không phải public access.

### 7.3. Đối soát dữ liệu sau chuyển đổi

| Dữ liệu kiểm chứng | Điều cần so sánh |
| --- | --- |
| Tổng số bản ghi | Không mất/nhân đôi ngoài kế hoạch |
| Owner/tenant mapping | Quan hệ cũ và mới tương đương về nghiệp vụ |
| ACL và deny | Quyền cụ thể và các ngoại lệ được bảo toàn hoặc giảm |
| Resource visibility | Người dùng không thể thấy object của tenant/owner khác |
| Orphan/unmapped records | Không được mặc định mở quyền; có hàng xử lý |
| Deletion và retention | Tài nguyên đã xóa/ẩn không xuất hiện lại sau migration |
| Phiên bản dữ liệu | Thay đổi mới trong lúc migration được đồng bộ an toàn |
| Audit | Truy vết nguồn và thao tác chuyển đổi mà không lộ nội dung nhạy cảm |

Số bản ghi trùng khớp chỉ chứng minh **khối lượng dữ liệu**, không chứng minh quyền truy cập vẫn đúng.

### 7.4. Cache và search index

Dữ liệu đã bị hạn chế trong database có thể còn hiện ở cache, search index hoặc object storage sau migration. Cần xác minh **đường đọc ngoài database chính**:

- Cache keys có tenant scope và TTL phù hợp.
- Search API lọc theo quyền tại thời điểm truy vấn, không chỉ khi index dữ liệu.
- Pre-signed URL/temporary download links không còn tồn tại quá hạn cần thiết.
- Object storage có bucket/access policy không công khai.
- Bản backup hoặc bản sao để migration có quyền truy cập, retention và cleanup riêng.
- Quyền bị thu hồi có được phản ánh trong cache và các bản sao theo ngân sách trễ đã phê duyệt hay không.

## 8. Service account, CI/CD và quyền tạm trong migration

### 8.1. Tài khoản migration rất dễ trở thành “super-admin mới”

Migration thường cần copy dữ liệu, tạo schema, cập nhật policy và truy cập cả hệ thống cũ lẫn mới. Đó là một thay đổi **privilege boundary** đáng kể.

Thiết kế quyền theo nhiệm vụ:

| Chủ thể | Quyền hợp lý | Quyền không nên tự có |
| --- | --- | --- |
| `migration-reader` | Đọc các bảng/cột được phép từ nguồn legacy | Ghi hoặc xóa dữ liệu nguồn |
| `migration-writer` | Ghi dữ liệu sang những bảng/bucket đích cần thiết | Quản trị IAM hoặc truy cập secret không liên quan |
| `schema-migrator` | Thay schema trong phạm vi database/release được phép | Đọc mọi dữ liệu khách hàng nếu không cần |
| `policy-deployer` | Triển khai policy được review | Tự phê duyệt ngoại lệ hoặc cấp quyền quản trị cho chính mình |
| `verification-runner` | Đọc kết quả kiểm tra với quyền giới hạn | Chỉnh sửa quyền production để làm test PASS |
| `runtime-service` | Thực thi chức năng ứng dụng theo scope | Giữ lại credential migration sau cutover |

### 8.2. Đặc quyền tạm thời cần giới hạn và thu hồi

Nếu migration bắt buộc một quyền mạnh:

- Cấp quyền cho **principal chuyên biệt**, không dùng credential người dùng chung.
- Giới hạn môi trường, tài nguyên, action, thời gian, IP/workload origin khi phù hợp.
- Dùng phê duyệt và **just-in-time access** nếu nền tảng hỗ trợ.
- Ghi audit ai cấp, ai dùng, vì sao, phạm vi và khi nào thu hồi.
- Kiểm thử không có mã hoặc script không tin cậy chạy cùng quyền migration.
- Thu hồi và **kiểm chứng effective permission** sau cutover, không chỉ xóa một dòng cấu hình.

Không “tạm cấp quyền toàn bộ để tránh lỗi migration” khi chỉ cần quyền đọc một tập bảng xác định.

### 8.3. Đặc quyền CI và secret

Một plugin build/CI được thêm trong giai đoạn refactor có thể chạy với token phát hành và credential production. Cần:

1. Tách workflow build không tin cậy khỏi workflow ký/phát hành.
2. Giới hạn quyền token theo job, repository, môi trường và hành động.
3. Không đưa secret production vào job kiểm tra pull request từ nguồn không tin cậy.
4. Kiểm tra dependency, plugin, script và provenance trước khi cho chạy với đặc quyền cao.
5. Xác minh container/image production thực tế dùng **artifact đã kiểm tra**, không phải tag trỏ tới bản khác.
6. Thu hồi credential cũ và xoay vòng secret khi chuyển mô hình danh tính.

## 9. Chiến lược migration tránh khoảng trống quyền

### 9.1. Shadow evaluation để phát hiện sai lệch

Khi còn dùng hệ thống cũ, **shadow** cho policy mới đánh giá cùng request rồi ghi lại kết quả so sánh. Quyết định của policy mới chưa được dùng để cho phép/từ chối request production.

Ưu điểm: thấy khác biệt trước khi kích hoạt. Giới hạn:

- **Shadow không bảo vệ** nếu hệ thống cũ đang cho phép truy cập sai.
- Dữ liệu thực tế không chứa đủ request trái quyền để phát hiện mọi privilege expansion.
- Policy mới cần cùng ngữ cảnh resource/tenant với đường thực thi để so sánh có ý nghĩa.
- Tránh ghi raw token, request body nhạy cảm hoặc ID người dùng vào metric labels.

### 9.2. Dual enforcement: cẩn thận AND và OR

Trong giai đoạn hai policy cùng có hiệu lực:

```text
SAFE_TRANSITION_ALLOW =
    legacy_policy_allows(request)
    AND new_policy_allows(request)
    AND business_invariant_holds(request)

DANGEROUS_IF_UNREVIEWED =
    legacy_policy_allows(request)
    OR new_policy_allows(request)
```

Dùng `AND` theo phạm vi thích hợp có thể giảm nguy cơ quyền được nới ngoài ý định nhưng cũng có thể gây **false deny**. Cần review, canary và kế hoạch vận hành.

Dùng `OR` có thể tạo đường bypass: policy mới từ chối một request trái quyền nhưng policy cũ vẫn cho phép, hoặc ngược lại. Không coi mọi tổ hợp `AND` là an toàn tuyệt đối: nếu cả hai engine cùng tin claim giả hoặc cùng bỏ qua resource ownership, vẫn còn lỗ hổng.

### 9.3. Canary và strangler migration

- Chọn cohort ổn định theo **tenant, service hoặc tập người dùng rõ ràng**, tránh đổi chính sách qua từng request ngẫu nhiên nếu phiên và quyền cần nhất quán.
- Mọi cohort phải có cùng security invariant; không được mở quyền chỉ vì thuộc nhóm thử nghiệm.
- Chuyển endpoint hoặc đường dữ liệu theo từng bước, kiểm tra cả direct-origin và đường batch.
- Đặt **stop conditions** trước khi mở rộng canary: phát hiện allow trái quyền, policy mismatch nghiêm trọng, bypass hoặc mất audit.
- Sau mỗi bước, xem effective permissions, denial rate và business SLO, không chỉ tỷ lệ HTTP 200.

### 9.4. Vòng đời chuyển đổi

```mermaid
stateDiagram-v2
    [*] --> Inventoried
    Inventoried --> Mapped: Có baseline + owner + trust boundaries
    Mapped --> Shadow: Mapping + negative tests PASS
    Shadow --> Dual: Chênh lệch được phân loại
    Dual --> Canary: Enforce + cơ chế dừng hoạt động
    Canary --> Expanded: Không có unexpected allow
    Expanded --> Cutover: Đường cũ và quyền tạm được kiểm kê
    Cutover --> Retired: Cleanup + kiểm tra lại
    Retired --> [*]
    Shadow --> Paused: Phát hiện allow trái quyền
    Dual --> Paused: Bypass/deny bất thường
    Canary --> Paused: Mất invariant
    Paused --> Mapped: Sửa, kiểm thử lại
```

Đây là mô hình tham khảo. Thứ tự công bố legacy deprecated có thể khác, nhưng **điều kiện chuyển trạng thái phải dựa trên bằng chứng bảo mật, không chỉ ngày kế hoạch**.

## 10. Fail-safe, rollback và quyền quay lại hệ thống cũ

### 10.1. Không xem “rollback” là mặc định an toàn

Nếu policy mới gặp sự cố và tổ chức đưa toàn bộ traffic về legacy, có thể vô tình bật lại:

- Endpoint cũ thiếu authorization theo resource.
- Role admin hoặc shared service account đã được thu hồi.
- Token dài hạn có thể dùng để mở rộng phạm vi.
- Cấu hình default allow hoặc đường mạng cũ vẫn mở.
- Các quyết định quyền đã thay đổi sau thời điểm snapshot cũ.

Vì vậy rollback cần là **một đường chuyển trạng thái được thiết kế và kiểm thử**, không phải lệnh “mở tất cả route cũ để cứu dịch vụ”.

### 10.2. Bảng quyết định khi sự cố

| Sự cố | Hướng an toàn tham khảo | Điều tránh |
| --- | --- | --- |
| Policy engine mới không trả kết quả | Từ chối thao tác nhạy cảm hoặc chế độ suy giảm đã kiểm chứng | `allow all` khi timeout |
| Cache quyền đã cũ | Tái xác minh từ nguồn có thẩm quyền hoặc chặn truy cập cần quyền mới | Dùng dữ liệu cũ để cấp thêm quyền |
| User bị thu hồi quyền khi migration dở | Đồng bộ trạng thái thu hồi, hạn chế token và session cũ | Giữ quyền mới/cũ vô hạn |
| Schema data chưa map owner | Quarantine và deny tới khi xác minh | Mặc định owner toàn cục |
| Canary gây false deny lớn | Dừng mở rộng, phân tích cohort và khôi phục một trạng thái đã chứng minh an toàn | Bật thêm wildcard để giảm 403 |
| Route legacy bị gọi sau cutover | Chặn/giới hạn theo kế hoạch, điều tra client còn phụ thuộc | Giữ public listener không theo dõi |
| Audit không hoạt động | Cảnh báo, giới hạn hành động có yêu cầu audit theo policy | Kết luận “không có truy cập trái quyền” |
| Lộ credential migration | Revoke/rotate, điều tra, xác minh blast radius | Để credential tồn tại cho tiện rollback |

### 10.3. Stop conditions theo quyền thực tế

Dừng mở rộng migration nếu:

1. Một principal không được phép đọc/ghi tài nguyên nhưng có request thành công.
2. Một đường trực tiếp né gateway hoặc policy engine được phát hiện.
3. Một service account mới có wildcard hoặc quyền ngoài scope đã duyệt.
4. Dữ liệu chưa có owner/tenant được trả về như public.
5. Có sự khác biệt allow/deny quan trọng chưa giải thích được.
6. Không còn tin cậy được audit, bằng chứng decision hoặc trạng thái policy.
7. Một nhánh fallback làm thay đổi `deny` thành `allow` khi lỗi.

Dừng không nhất thiết là ngừng toàn nền tảng; có thể tạm ngưng **cohort, endpoint hoặc thao tác đặc quyền** chịu ảnh hưởng để bảo vệ hệ thống và giảm tác động tới chức năng không liên quan.

## 11. Async job và distributed operation không được nới quyền

### 11.1. Gửi message không phải trao quyền

Trước migration, một phương thức có thể kiểm tra quyền ngay khi user gọi. Sau khi chuyển qua queue, worker chỉ nhìn `report_id` và `tenant_id` trong message do API phát. Nếu worker tin nguyên message đó, quyền truy cập có thể bị mở rộng qua nguồn phát message khác.

Một thiết kế đáng tin cậy:

- Producer xác thực user và kiểm tra quyền với operation tại thời điểm chấp nhận.
- Message mang `operation_id`, schema version và tham chiếu cần thiết; không tự biến `role` do payload khai thành sự thật.
- Consumer xác minh danh tính nguồn và tra resource/operation từ store có thẩm quyền.
- Xác định rõ yêu cầu đánh giá lại quyền khi job chạy: nếu user bị thu hồi quyền, job có cần hủy, giới hạn output hay tiếp tục theo chính sách đã được phê duyệt?
- Worker có quyền tối thiểu trên storage/network và chỉ xử lý phạm vi operation được phép.
- Event lặp hoặc đến trễ không được khôi phục quyền đã thu hồi hoặc ghi kết quả của tenant khác.

### 11.2. Idempotency và permission scoping

Một event có `idempotency_key` hoặc `job_id` hợp lệ không chứng minh rằng chủ thể hiện có quyền. Idempotency giúp ngăn side effect lặp, **không thay authorization**.

Ví dụ, khi một job tải báo cáo bị retry, worker không được dùng key cũ để vượt kiểm tra quyền hoặc tạo URL tải dữ liệu cho người đã mất quyền. Cần định nghĩa quyền theo thời điểm phê duyệt và thời điểm thực thi, tránh vừa cấp quyền vĩnh viễn vừa để job không có cách hủy.

## 12. Observability và bằng chứng chống privilege creep

### 12.1. Những chỉ số nên theo dõi

| Chỉ báo | Ý nghĩa | Cách hiểu đúng |
| --- | --- | --- |
| `policy_comparison_total{old,new}` | Phân bố quyết định cũ/mới | Không dùng raw user/resource ID làm metric label |
| `unexpected_allow_total` | Số quyết định cho phép không thuộc baseline đã duyệt | Với quyền nhạy cảm, cần hướng tới 0 và điều tra ngay |
| `authorization_deny_total{reason}` | Phân biệt thiếu quyền, token lỗi, tenant mismatch | 403 tăng có thể là chặn đúng, không mặc nhiên là sự cố |
| `unmapped_principals_total` | Danh tính chưa map vào mô hình mới | Không tự gán role mặc định rộng |
| `orphaned_resource_total` | Resource không có owner/tenant xác minh được | Bảo vệ bằng quarantine/deny |
| `temporary_privileges_active` | Theo dõi quyền cấp trong migration | Kiểm tra owner, lý do và ngày thu hồi |
| `legacy_route_requests_total` | Phát hiện client còn vào đường cũ | Không suy diễn “0 hôm nay” là không còn batch theo tháng |
| `policy_revision_drift` | Khác biệt phiên bản policy giữa vùng/replica | Kiểm tra cả failover |
| `auth_audit_delivery_lag` | Phát hiện mất/độ trễ chứng cứ | Không coi vắng log là không có vi phạm |

Một dashboard không thể chứng minh đầy đủ quyền nếu thiếu những route chưa biết. Cần kết hợp inventory, negative tests, kiểm tra cấu hình và audit decisions.

### 12.2. Audit mà không lộ bí mật

Sự kiện audit nên có tham chiếu an toàn:

```json
{
  "event": "authorization_decision",
  "operation_id": "op_demo_347",
  "principal_class": "teacher",
  "action": "results:read",
  "resource_class": "student_result",
  "policy_revision": "v2.7-demo",
  "decision": "deny",
  "reason": "not_assigned_to_class",
  "migration_cohort": "canary-a"
}
```

Ví dụ sử dụng dữ liệu giả; triển khai thật cần quyền đọc log phù hợp, retention rõ và không ghi access token, secret, request body nhạy cảm hoặc dữ liệu học viên chi tiết chỉ để debug policy.

### 12.3. Cảnh báo phải dẫn đến một hành động

Ví dụ:

> **[HIGH] New policy allowed cross-tenant access**  
> Phát hiện quyết định `ALLOW_NEW` ở request mà baseline không cho phép. Dừng mở rộng cohort, vô hiệu đường ảnh hưởng theo runbook, kiểm tra policy revision, kiểm chứng resource tenant và bảo toàn dấu vết audit. Không sửa nhanh bằng cách cho `ALLOW` rộng hơn để giảm lỗi.

Mức ưu tiên và thời hạn xử lý thực tế phụ thuộc quy trình của tổ chức. Với dấu hiệu khai thác đã xảy ra, cần kích hoạt quy trình sự cố thay vì chỉ xử lý như lỗi test.

## 13. Ma trận kiểm thử trước và sau cutover

### 13.1. Phép thử quyền

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| Student xem kết quả của mình | ALLOW nếu đáp ứng đầy đủ policy |
| Student đoán ID kết quả người khác cùng tenant | DENY |
| Teacher xem kết quả học viên lớp không phụ trách | DENY |
| Tenant admin quản lý user tenant khác | DENY |
| Token đúng chữ ký nhưng sai `aud`/`iss` | DENY |
| User bị disable trong khi token còn hạn | Hành vi theo revocation policy đã kiểm chứng, không mở quyền |
| Identity claim tự khai qua header | Không được tin qua đường không xác thực |
| Group mapping không tìm thấy | DENY/QUARANTINE, không mặc định admin |
| Service account không thuộc workload | Không thể gọi API đặc quyền |
| Policy engine timeout | Không chuyển thành ALLOW |
| Cache/resource ownership bị stale | Không tạo quyền trái phép |
| Resource không có `tenant_id` | Quarantine/deny, không public |
| API gọi trực tiếp không qua gateway | Không bypass authorization |
| Queue message bị sửa `tenant_id` | Worker kiểm chứng lại tại nguồn có thẩm quyền |
| Event lặp hoặc job chạy trễ | Không khôi phục quyền cũ hoặc lộ dữ liệu |
| Failover sang vùng dự phòng | Chính sách và scope vẫn đúng |
| Rollback policy/image | Không khôi phục wildcard/legacy bypass không còn được phép |
| Quyền migration hết hạn | Không còn effective access sau khi revoke |

### 13.2. Concurrency và fault injection

Những tình huống nên mô phỏng ở môi trường kiểm soát:

1. Thay quyền của user ngay trước và sau khi yêu cầu được chấp nhận.
2. Service nhận request khi policy revision đang chuyển; một replica cũ, một replica mới.
3. Job nhận message có owner/tenant đã đổi sau khi enqueue.
4. Data migration có record không map được owner, một phần transaction thất bại.
5. Policy service lỗi trong một vùng rồi failover tới vùng khác.
6. Token/key cũ vẫn được gửi sau khi cutover.
7. Rollback về artifact trước đó và chạy lại dữ liệu migration một phần.
8. Một admin tạm hết thời hạn được cấp quyền trong lúc tác vụ còn chạy.

Điều kiện PASS không chỉ là request hợp lệ thành công mà còn là **không xuất hiện quyết định ALLOW trái baseline** qua các kịch bản trên.

### 13.3. Chứng cứ cần lưu

- Tên artifact, digest/version, policy revision và environment đã kiểm thử.
- Baseline quyền nghiệp vụ đã được phê duyệt, cùng các grant mới được chấp nhận riêng.
- Bảng mapping principal, role, action, resource/tenant và deny logic.
- Kết quả differential test và những chênh lệch đã được phân loại.
- Negative test, fail-safe/fault injection, route bypass tests.
- Snapshot effective permissions trước và sau, gồm service accounts và admin.
- Bằng chứng thu hồi credential, role và route tạm sau cutover.
- Quyết định owner, reviewer, risk approver khi có ngoại lệ.

Không đưa thông tin tài khoản thật, PII hoặc secret vào file bằng chứng không được bảo vệ.

## 14. Quản trị ngoại lệ và điều kiện nghiệm thu

### 14.1. Ngoại lệ không được biến migration thành đường cấp quyền mới

Một số hệ thống chưa thể bỏ hoàn toàn tài khoản admin cũ hoặc service cần thời gian chuyển sang quyền nhỏ hơn. Ngoại lệ có thể cần thiết, nhưng phải giới hạn:

| Trường | Nội dung |
| --- | --- |
| `exception_id` | ID theo dõi, liên kết tới threat scenario/policy diff |
| `owner` | Người chịu trách nhiệm khắc phục |
| `risk_approver` | Người có thẩm quyền chấp nhận rủi ro còn lại |
| `scope` | Principal, action, resource, tenant, environment cụ thể |
| `business_reason` | Vì sao chưa thể chuyển ngay, vì sao cần quyền này |
| `compensating_controls` | Giới hạn mạng, thời gian, MFA/step-up, audit, kiểm duyệt |
| `expiry` | Ngày hết hiệu lực và điều kiện tự dừng/gia hạn |
| `remediation_plan` | Lộ trình xóa grant thừa hoặc thay identity |
| `reopen_triggers` | Bypass, rủi ro mới, hết hạn, policy drift, dấu hiệu khai thác |

Không chọn “migration cần quyền rộng nên được miễn review”. Nếu quyền quá rộng là điều kiện kỹ thuật của một bước, cần thu hẹp **thời gian, danh tính, tài nguyên và nơi thực thi**, dùng phê duyệt và chứng cứ thu hồi.

### 14.2. Cổng nghiệm thu production

```text
CUTOVER_GATE:
  1. Scope và các trust boundaries đã được xác nhận.
  2. Baseline effective permissions và mapping được phê duyệt.
  3. Không có unexpected ALLOW trên negative tests quan trọng.
  4. Các khác biệt ALLOW/DENY được phân loại và có owner.
  5. Policy mới thực thi trên API, worker, data và admin routes cần thiết.
  6. Thiếu identity/policy/ownership không gây fail-open.
  7. Canary, failover và rollback đã kiểm thử theo security invariants.
  8. Tài khoản migration và đặc quyền tạm có kế hoạch thu hồi.
  9. Audit/monitoring về quyền có hiệu lực, và khi thiếu có cảnh báo.
 10. Ngoại lệ còn lại có phê duyệt, phạm vi, thời hạn và điều kiện chặn.

  Nếu có bypass hoặc ALLOW trái quyền chưa được xử lý:
      DO NOT CUTOVER
```

Đây là khung thiết kế, không phải SLA hay chuẩn bắt buộc chung. Các ngưỡng, người ký duyệt và gate release phải được xác lập theo độ nhạy cảm của tài sản và chính sách tổ chức.

## 15. Tình huống thực hành: tách monolith thành report service

### 15.1. Đề bài

Một monolith quản lý doanh nghiệp có chức năng xuất báo cáo. Trong hệ thống cũ:

- Người dùng `member` chỉ xem báo cáo mình tạo.
- `team-lead` xem báo cáo của nhóm mình nếu còn được phân công.
- `tenant-admin` quản lý báo cáo trong tenant, không được chạm tenant khác.
- Một cron job cũ dùng credential quản trị để tạo báo cáo định kỳ theo một danh sách tenant cụ thể.

Đội kỹ thuật chuyển sang `report-api` và `report-worker`. Gateway mới cấp scope `reports:read`, `reports:create`; worker dùng một service account chung có quyền đọc tất cả bucket. Dữ liệu cũ được nhập sang database mới; vài báo cáo không map được owner được gán `owner_id = NULL` và API coi chúng là tài liệu chung của tenant.

Nhóm khẳng định migration an toàn vì “cùng tên role và tính năng vẫn chạy”.

**Nhiệm vụ:**

1. Viết ba security invariants bắt buộc giữ.
2. Chỉ ra các điểm có thể tạo privilege creep trong kiến trúc mới.
3. Đề xuất mapping quyền có xét principal, action, resource và context.
4. Xây dựng ít nhất sáu negative tests.
5. Quyết định khi nào được cutover và rollback khi policy service lỗi.
6. Nêu việc phải dọn khi kết thúc migration.

### 15.2. Hướng giải tham khảo

**Invariant:**

1. `member` chỉ xem resource mình sở hữu và thuộc tenant hợp lệ.
2. `team-lead` chỉ xem resource của nhóm được phân công còn hiệu lực, không phải mọi báo cáo trong tenant.
3. `report-worker` chỉ truy cập object/tenant thuộc operation đang thực thi; không có quyền đọc hoặc cấp quyền xuyên tenant theo mặc định.

**Privilege creep:**

- Gateway kiểm tra scope chung nhưng không biết owner hoặc quan hệ nhóm.
- Worker có credential đọc mọi bucket, làm tăng blast radius khi bị xâm phạm.
- Record có `owner_id = NULL` được gán quyền rộng thay vì quarantine.
- Cron job dùng admin credential chung nhưng có thể được chuyển nguyên quyền sang service mới.
- Direct-origin hoặc message từ nguồn khác có thể đi vòng gateway.
- Group assignment hoặc token đã bị thu hồi nhưng cache mới chưa cập nhật.

**Mapping:** đưa `reports:read` vào token như một tín hiệu coarse-grained, sau đó yêu cầu backend kiểm tra quan hệ owner/team/tenant từ nguồn có thẩm quyền. Worker xác minh operation và chỉ nhận credential/storage permission theo phạm vi job. Tenant admin vẫn bị giới hạn tuyệt đối trong tenant.

**Negative tests:** member truy cập report người khác; team-lead truy cập nhóm không phụ trách; tenant-admin truy cập tenant khác; record null owner; worker đọc bucket ngoài scope; message có tenant giả; direct-origin; token sai audience; policy engine timeout; tài khoản đã thu hồi quyền; rollback về route cũ.

**Cutover:** chưa đạt nếu worker còn quyền toàn bucket hoặc null owner thành tài liệu chung mà chưa có phê duyệt rõ. Cần giới hạn service account, xử lý record mồ côi, xác minh negative tests, policy diff và canary. Khi policy service lỗi, từ chối chức năng nhạy cảm hoặc dừng job tới khi xác minh quyền, không tự “cho tất cả đọc”.

**Cleanup:** thu hồi cron admin credential, service account dùng chung, wildcard IAM, token legacy, route bypass và quyền migration tạm. Giữ audit cần thiết và xác minh không có batch hiếm vẫn dùng đường cũ.

### 15.3. Câu hỏi suy luận

Một kỹ sư đề xuất cho phép dùng `role=admin` trong tất cả môi trường staging và production trong hai tuần để tránh trễ cutover. “Sau hai tuần sẽ xóa” có phải một compensating control không?

**Gợi ý:** không. Đó là đề xuất **mở rộng đặc quyền**, không phải cơ chế bù. Nếu cần quyền tạm trong một tác vụ cụ thể, phải tạo principal riêng, scope hẹp, kiểm soát thời gian, audit và phê duyệt; quan trọng nhất, phải chứng minh quyền đó không tạo đường truy cập sai phạm vi.

## 16. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Chỉ map tên role | Quyền theo owner/tenant bị bỏ | So effective permissions theo action/resource/context |
| Dùng ALLOW cũ làm baseline duy nhất | Sao chép lỗ hổng phân quyền legacy | Dùng baseline nghiệp vụ đã được phê duyệt |
| Mapping không biết thì cấp quyền rộng | Principal lạ trở thành admin | Default deny và hàng xử lý unmapped |
| Cùng một service account cho mọi workload | Bất kỳ service nào bị xâm phạm đều có blast radius lớn | Workload identity tách biệt, quyền tối thiểu |
| Authorization chỉ đặt ở gateway | Batch/direct-origin có thể bypass | Kiểm tra tại điểm thực thi và bảo vệ route |
| Tin `tenant_id` trong message | Worker xử lý dữ liệu tenant khác | Xác minh nguồn và tra resource/operation có thẩm quyền |
| Data owner null → public | Lộ dữ liệu không map được | Quarantine và deny |
| Dùng `OR` khi hai policy chạy song song | Một trong hai policy cũ/mới mở quyền trái phép | So quyết định và enforce theo invariant |
| Chỉ kiểm thử status 200 | Không phát hiện privilege expansion | Negative tests và differential tests |
| Thấy 403 tăng thì bật wildcard | Đổi false deny thành lỗ hổng thực | Triage principal/resource trước khi sửa policy |
| Policy timeout → allow | Fail-open đúng lúc kiểm soát mất hiệu lực | Fail-safe theo phạm vi chức năng |
| Token mới có scope rộng hơn | Tái sử dụng token gây quyền thừa | Audience/scope/TTL/issuer/revocation policy |
| Quên cache, search, object URL | Data tồn tại ngoài DB chính | Kiểm tra tất cả đường đọc và retention |
| Rollback về bản legacy không review | Mở lại route/token/role yếu | Rollback plan đã đánh giá và kiểm thử |
| Quên thu hồi credential migration | Quyền đặc biệt còn mãi | Thu hồi, audit và kiểm tra effective permissions |

## 17. Checklist review migration không làm mở rộng quyền

- [ ] Có mô tả hệ thống cũ/mới, architecture revision, owner và phạm vi migration.
- [ ] Có bảng **principal–action–resource–context** và baseline quyền nghiệp vụ được phê duyệt.
- [ ] Có inventory effective permissions của user, role, group, service account, IAM, ACL và deny rules.
- [ ] Đã xét mọi trust boundary: gateway, API, worker, queue, database, storage, admin, batch và failover.
- [ ] Mapping quyền nêu rõ ownership/tenant, role inheritance, deny precedence và cách xử lý unmapped.
- [ ] Không sử dụng wildcard/role admin mới ngoài grant đã được thẩm định và phê duyệt.
- [ ] Token và service identity có issuer, audience, scope, thời hạn và revocation semantics phù hợp.
- [ ] Không tin header hoặc tenant/role claim tự khai từ client/message không đáng tin.
- [ ] Record thiếu owner/tenant được quarantine/deny; không công khai theo mặc định.
- [ ] Cache, search index, signed URL và object storage có scope quyền được kiểm chứng.
- [ ] Shadow comparison đã phân loại mọi khác biệt rủi ro cao; dual enforcement không dùng `OR` ngoài quyết định đã review.
- [ ] Negative tests bao phủ cross-tenant, IDOR/BOLA, sai role, token lỗi, policy timeout và route bypass.
- [ ] CI/CD, job migration, account khẩn cấp có quyền tối thiểu, owner, thời hạn và bằng chứng thu hồi.
- [ ] Canary, concurrency, failover, rollback và các stop conditions đã kiểm thử.
- [ ] Có audit/metric về unexpected allow, unmapped identities, policy drift và quyền tạm.
- [ ] Ngoại lệ có phê duyệt đúng thẩm quyền, residual risk, hạn và kế hoạch giảm quyền.
- [ ] Cutover chỉ diễn ra khi không có unauthorized allow chưa xử lý trong phạm vi bắt buộc.
- [ ] Đã gỡ role, secret, service account, route, listener và quyền legacy không còn cần sau chuyển đổi.
- [ ] Có bằng chứng production artifact/policy đang chạy đúng phiên bản đã đánh giá.
- [ ] Có trigger mở lại review khi schema, identity, IAM, tenant model hoặc luồng dữ liệu thay đổi.

## Kết luận

**Migration không làm mở rộng quyền** là năng lực giữ nguyên các **giới hạn ủy quyền được phê duyệt** khi hệ thống cũ thay đổi danh tính, policy, schema, dữ liệu và topology. Tiêu chí đúng không phải “người dùng vẫn làm được việc” hay “role có cùng tên”, mà là **mọi quyết định ALLOW ở hệ thống mới phải được giải thích bằng quyền nghiệp vụ hợp lệ, trên đúng principal, action, resource và context**. Kiểm kê effective permissions, mapping có ngữ nghĩa, default deny, negative testing, dual enforcement được kiểm soát, quyền tạm có hạn và xác minh production là những lớp bảo vệ kết hợp. Khi migration hoàn tất, cần thu hồi quyền, token và tuyến legacy còn thừa để thực sự **giảm bề mặt tấn công và duy trì đặc quyền tối thiểu** thay vì mang nợ bảo mật sang kiến trúc mới.
