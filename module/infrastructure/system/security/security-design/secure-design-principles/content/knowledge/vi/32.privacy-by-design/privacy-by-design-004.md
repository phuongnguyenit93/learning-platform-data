# Consent và preference

Trong thiết kế hệ thống an toàn, một ứng dụng có thể mã hóa dữ liệu, giới hạn quyền truy cập và ghi nhật ký đầy đủ nhưng vẫn xâm phạm quyền riêng tư nếu dùng dữ liệu ngoài mục đích đã công bố, tiếp tục gửi quảng cáo sau khi người dùng rút lựa chọn hoặc truyền trạng thái đồng ý sai tới dịch vụ phía sau. **Consent (sự đồng ý)** và **preference (lựa chọn ưu tiên)** cần được mô hình hóa thành các quyết định có thể kiểm chứng, cập nhật và thực thi xuyên suốt vòng đời dữ liệu.

Bài học thuộc chương **Privacy by design** của module **Security Design – Secure Design Principles**. Những nội dung về consent và preference được liên hệ với **đặc quyền tối thiểu**, **mặc định an toàn**, **phòng vệ chiều sâu**, **ranh giới tin cậy**, **giảm bề mặt tấn công** và **xử lý lỗi theo hướng bảo vệ hệ thống**. Trọng tâm là thiết kế kỹ thuật và thực hành kiến trúc trước khi triển khai.

> Một giá trị consent=true không tự chứng minh mọi hoạt động xử lý được phép. Hệ thống phải biết **ai lựa chọn, theo mục đích và phạm vi nào, đã được thông báo gì, lựa chọn còn hiệu lực không và những thành phần nào đang sử dụng dữ liệu**.

Các yêu cầu liên quan đến đồng ý, quyền từ chối, độ tuổi, cơ sở xử lý và lưu giữ khác nhau theo khu vực pháp lý, ngành và loại dữ liệu. Các ví dụ dưới đây là mẫu thiết kế; chính sách áp dụng thực tế phải được đội phụ trách pháp lý/quyền riêng tư và các bên có trách nhiệm xác định.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt consent, preference, notice, purpose, cơ sở xử lý, opt-in/opt-out và withdrawal.
2. Lập danh mục mục đích xử lý và các ràng buộc cần kiểm tra trước khi dùng dữ liệu.
3. Thiết kế trải nghiệm lựa chọn minh bạch, tránh gộp mục đích và tránh giao diện gây hiểu lầm.
4. Lưu trạng thái, phiên bản thông báo, phạm vi, actor và bằng chứng lựa chọn đáng tin cậy.
5. Xây dựng điểm đánh giá quyền xử lý tại server và điểm thực thi ở API, worker, batch, SDK, provider.
6. Đồng bộ việc thay đổi lựa chọn với queue, cache, consumer và bên xử lý bên ngoài.
7. Xử lý withdrawal, event đến sai thứ tự, lựa chọn offline, stale cache và rủi ro xử lý sau khi đã rút.
8. Kiểm thử tích hợp, bảo mật, quyền riêng tư và khả năng khôi phục khi hệ thống consent gặp lỗi.

**Ví dụ xuyên suốt:** một nền tảng học trực tuyến nhiều tenant cho phép đăng ký khóa học, nhận thông báo khóa học, email tiếp thị, cá nhân hóa đề xuất và phân tích tùy chọn. Hệ thống dùng identity service, consent ledger, campaign worker, analytics pipeline và một nhà cung cấp email bên ngoài. Mọi tên ID, phạm vi, ngưỡng và chính sách trong ví dụ đều là minh họa.

## 2. Consent và preference khác nhau thế nào?

### 2.1. Consent là lựa chọn cho một mục đích xử lý

Consent mô tả một sự đồng ý của chủ thể, trong phạm vi và điều kiện áp dụng. Với những hoạt động xử lý dựa vào consent, việc tồn tại một bản ghi đồng ý phù hợp là một điều kiện trước khi xử lý.

Một bản ghi consent có ý nghĩa khi trả lời được: chủ thể nào, actor nào đã thực hiện lựa chọn, mục đích nào, dữ liệu và bên nhận nào, thông báo phiên bản nào, thời điểm nào, phương thức lựa chọn gì, còn hiệu lực hay đã bị rút.

Ví dụ: người dùng lựa chọn nhận email giới thiệu khóa học mới. Điều này không tự động bao gồm quyền chia sẻ hồ sơ học tập cho một đối tác quảng cáo khác hoặc thu thập mọi hành vi duyệt web.

### 2.2. Preference là cách người dùng muốn hệ thống hành xử

Preference biểu thị mong muốn hoặc cấu hình của người dùng, chẳng hạn:

- Chọn nhận thông báo qua email thay vì SMS.
- Chỉ nhận bản tin mỗi tuần, không nhận hàng ngày.
- Tắt thông báo đẩy trên một thiết bị.
- Ưu tiên giao diện tiếng Việt.
- Không muốn gợi ý nội dung dựa trên lịch sử học tập.

**Không phải mọi preference đều là consent.** Một preference điều chỉnh cách thực hiện hoạt động đã có điều kiện xử lý phù hợp. Một consent có thể là điều kiện cho phép một purpose tùy chọn. Hai loại dữ liệu có thể cùng xuất hiện trên một trang cài đặt nhưng cần giữ ngữ nghĩa riêng.

| Khái niệm | Câu hỏi cần trả lời | Ví dụ | Ràng buộc |
|---|---|---|---|
| Consent | Có đồng ý cho purpose P theo điều kiện áp dụng không? | Đồng ý nhận marketing email | Purpose, scope, thời gian, evidence |
| Preference | Hoạt động diễn ra như thế nào? | Email hàng tuần | Kênh, tần suất, ngôn ngữ |
| Notice | Chủ thể được thông báo những gì? | Mô tả xử lý, dữ liệu, bên nhận | Nội dung và phiên bản |
| Purpose | Dữ liệu được dùng để làm gì? | Cá nhân hóa đề xuất | Ranh giới sử dụng dữ liệu |
| Cơ sở xử lý | Hoạt động được tổ chức xác định dựa trên cơ sở nào? | Consent hoặc cơ sở khác | Phụ thuộc ngữ cảnh áp dụng |
| Opt-out | Chủ thể từ chối một loại hoạt động | Không nhận email quảng bá | Dừng/hạn chế hành động thuộc scope |
| Withdrawal | Chủ thể rút consent đã ghi nhận | Rút đồng ý analytics tùy chọn | Cập nhật trạng thái và downstream |
| Privacy request | Chủ thể thực hiện quyền liên quan dữ liệu | Yêu cầu truy cập/xóa dữ liệu | Quy trình quyền riêng tư riêng |

### 2.3. Các kết luận không được suy từ một toggle

**Đã đăng nhập không có nghĩa đã đồng ý.** Authentication chỉ xác minh danh tính/phiên.

**Có preference tần suất weekly không có nghĩa được phép gửi marketing.** Phải kiểm tra các điều kiện khác của purpose.

**Đã đồng ý hôm qua không đồng nghĩa còn hiệu lực hôm nay.** Consent có thể bị rút, hết hiệu lực hoặc không còn phù hợp với mục đích mới.

**Rút một consent không tự động xóa mọi dữ liệu.** Việc hạn chế sử dụng, lưu giữ, xóa hoặc xử lý dựa trên cơ sở khác cần chính sách riêng.

**Chấp nhận điều khoản sử dụng không nên được dùng như một sự đồng ý tổng quát** để suy ra mọi mục đích tùy chọn khi yêu cầu áp dụng cần lựa chọn riêng.

## 3. Purpose catalog: nguồn gốc của mọi quyết định

Trước khi tạo checkbox, cần thống nhất **purpose catalog**. Đây là danh mục có version, owner và quy tắc rõ cho mỗi hoạt động xử lý.

| Purpose ID | Mục đích | Dữ liệu ví dụ | Bên xử lý | Đánh giá cần thực hiện |
|---|---|---|---|---|
| ACCOUNT_ACCESS | Xác thực và bảo vệ tài khoản | User ID, session reference | Identity service | Điều kiện xử lý tài khoản |
| COURSE_DELIVERY | Cung cấp khóa học đăng ký | Enrollment, progress | Learning service | Điều kiện dịch vụ và chính sách |
| SECURITY_AUDIT | Ghi nhận truy cập bất thường | Security events tối thiểu | Security pipeline | Cơ sở/chính sách riêng |
| MARKETING_EMAIL | Gửi giới thiệu khóa học mới | Contact reference | Campaign service, email provider | Consent/opt-out theo bối cảnh |
| OPTIONAL_ANALYTICS | Phân tích tùy chọn hành vi sử dụng | Event, pseudonymous ID | Analytics pipeline | Lựa chọn và policy theo purpose |
| RECOMMENDATION | Gợi ý cá nhân hóa | Lịch sử học tập | Recommendation service | Phạm vi và điều kiện cụ thể |
| SERVICE_NOTICE | Thông báo về dịch vụ đang sử dụng | Enrollment, contact | Notification service | Tách nội dung thiết yếu và marketing |
| RESEARCH_SHARING | Chia sẻ dữ liệu cho nghiên cứu đã nêu | Dataset đã biến đổi | Research partner | Bên nhận, scope, điều kiện |

Các purpose **không nhất thiết dùng cùng một cơ sở xử lý**. Một quy tắc chỉ hỏi consent cho mọi hoạt động có thể sai theo nghĩa khác: nó làm gián đoạn xử lý cần thiết hoặc nhầm lẫn giữa loại hoạt động. Ngược lại, không thể gắn nhãn “vận hành dịch vụ” để bỏ qua lựa chọn của người dùng đối với quảng cáo.

### 3.1. Những trường cần có trong catalog

Mỗi mục đích nên ghi: purpose ID và version, mô tả dễ hiểu, owner, loại dữ liệu, nguồn thu, bên nhận, cơ sở xử lý được xác định, phạm vi chủ thể, retention class, quyền/lựa chọn áp dụng, điều kiện kiểm tra, xử lý khi unavailable, kênh enforcement, kiểm thử và cách chấm dứt.

### 3.2. Bám theo vòng đời dữ liệu

Đối với từng purpose, trả lời:

1. **Collect:** thu dữ liệu tại đâu, với notice và điều kiện nào?
2. **Use:** những service hoặc job nào đọc và biến đổi dữ liệu?
3. **Share:** bên nhận nào, dữ liệu gì, mục đích nào?
4. **Derive:** dữ liệu tạo ra tiếp theo có tiếp tục chịu scope hay không?
5. **Store:** lưu ở đâu, trong thời hạn nào?
6. **Change:** khi chủ thể đổi lựa chọn, bộ phận nào phải cập nhật?
7. **Withdraw/expire:** dừng xử lý mới, xử lý dữ liệu cũ và đối soát ra sao?

Thiết kế chỉ kiểm tra ở form đăng ký nhưng bỏ qua data lake, batch processing và provider sẽ tạo lỗ hổng quyền riêng tư ở các ranh giới phía sau.

## 4. UX của consent và preference center

### 4.1. Trình bày minh bạch

Một lựa chọn nên có nhãn trực tiếp nói lên hành động, như “Nhận email giới thiệu khóa học mới”, thay vì “Nâng cao trải nghiệm”. Giải thích mức dữ liệu, loại bên nhận và ảnh hưởng của lựa chọn bằng ngôn ngữ dễ hiểu. Tránh gộp marketing, tracking và chia sẻ đối tác thành một checkbox mơ hồ.

### 4.2. Đường từ chối và thay đổi lựa chọn

Người dùng cần nhận ra rõ cách chọn đồng ý hoặc từ chối, truy cập lại preference center và rút đồng ý. Tùy bối cảnh, yêu cầu tương tác có thể khác; nhưng không nên thiết kế **dark patterns** như che nút từ chối, mô tả sai tác dụng hoặc khiến lựa chọn ngược lại khó thực hiện không cân xứng.

### 4.3. Trạng thái mặc định

Khi hoạt động cần consent hợp lệ, trạng thái UNKNOWN không được ngầm chuyển thành GRANTED. Thiết kế phải phân biệt:

- Người dùng chưa đưa ra lựa chọn.
- Người dùng đã chủ động từ chối.
- Người dùng đã đồng ý theo nội dung/thời điểm cụ thể.
- Người dùng đã rút lựa chọn trước đó.
- Consent đã hết hiệu lực hoặc không còn bao phủ scope mới.

Mặc định an toàn **phụ thuộc purpose và điều kiện thực tế**; không dùng một toggle “privacy=true” cho toàn sản phẩm.

### 4.4. Accessibility và đa thiết bị

Preference center cần hoạt động với bàn phím, screen reader, các ngôn ngữ hỗ trợ và kích thước màn hình. Người dùng phải nhận được phản hồi rõ khi lựa chọn được ghi nhận tại server và khi thay đổi còn đang đồng bộ. Với ứng dụng offline, cần phân biệt **đã lưu trên thiết bị** với **đã có hiệu lực tại hệ thống**.

### 4.5. Không coi UI là bằng chứng duy nhất

Một screenshot trang cấu hình không chứng minh người dùng đã thấy đúng phiên bản thông báo hoặc đã thực hiện hành động. Hệ thống nên lưu notice version, UI flow ID, timestamp, actor đã xác minh và event choice; đồng thời hạn chế lưu chi tiết nhạy cảm không cần thiết.

## 5. Ranh giới tin cậy và mô hình đe dọa

Luồng consent đi qua nhiều thành phần với mức tin cậy khác nhau.

~~~mermaid
flowchart LR
    U[Người dùng / Thiết bị] --> N[Notice và Preference UI]
    N --> A[Privacy API]
    A --> I[Identity / Authorization]
    A --> L[(Choice Ledger)]
    A --> O[Transactional Outbox]
    O --> E[Privacy Change Event]
    E --> C[Cache / PDP]
    E --> M[Marketing / Analytics]
    E --> P[External Processor]
    C --> S[Application Enforcement]
    L --> V[Evidence / Audit]
    M --> V
    P --> V
~~~

**Client → Privacy API:** request body chứa subject_id, tenant_id, consent flag hoặc thời gian đều chưa đáng tin. API xác minh actor và quyền thay đổi lựa chọn của chủ thể. Cần cân nhắc CSRF, replay, session hijacking và account takeover.

**API → Ledger:** người dùng và service có quyền rõ ràng. Không để worker campaign hoặc client trực tiếp cập nhật trạng thái consent nhằm hợp thức hóa mục đích xử lý.

**Ledger → Consumer:** event có thể đến muộn, gửi lại hoặc mất. Consumer cần xác minh nguồn, kiểm tra schema, áp dụng idempotent, so version và đối soát.

**Consumer → External Processor:** không tự coi một request đồng bộ đã được thực hiện ở bên ngoài. Cần trạng thái xác nhận, retry và escalation.

**Audit → Investigator:** lịch sử lựa chọn chứa thông tin hành vi người dùng, phải có authorization và audit đọc/xuất bằng chứng.

### 5.1. Threat scenarios

| Kịch bản | Hậu quả | Kiểm soát |
|---|---|---|
| Client gửi consent=true cho người khác | Giả mạo đồng ý | Server-side AuthN/AuthZ, object ownership |
| User A thay preference của user B | Xâm phạm quyền riêng tư | Scope validation, rate limit, audit |
| Event GRANTED cũ đến sau WITHDRAWN | Bật lại consent đã rút | Monotonic version, compare-and-set |
| Cache giữ consent cũ | Xử lý sai sau withdrawal | TTL/freshness, invalidate, recheck |
| Outbox lỗi hoặc event mất | Downstream không biết lựa chọn mới | Atomic outbox, reconciliation |
| Worker gửi email từ danh sách cũ | Marketing sau withdrawal | Check ở thời điểm gửi |
| Support sửa trạng thái không có chứng cứ | Không truy trách nhiệm | Verified actor, delegation audit |
| Provider xác nhận giả hoặc callback bị replay | Sai trạng thái đồng bộ | Producer authentication, idempotency |
| Log consent chứa token/raw request | Rò rỉ dữ liệu nhạy cảm | Data minimization, field allowlist |
| Purpose ID bị đổi nghĩa | Dùng consent cho mục đích chưa thông báo | Purpose versioning và change review |

## 6. Trạng thái và vòng đời consent

### 6.1. State machine

~~~mermaid
stateDiagram-v2
    [*] --> UNKNOWN
    UNKNOWN --> NOT_GRANTED: từ chối
    UNKNOWN --> GRANTED: đồng ý hợp lệ
    NOT_GRANTED --> GRANTED: đồng ý mới
    GRANTED --> WITHDRAWN: rút đồng ý
    GRANTED --> EXPIRED: hết điều kiện
    GRANTED --> SUPERSEDED: scope thay đổi
    WITHDRAWN --> GRANTED: đồng ý lại
    EXPIRED --> GRANTED: đồng ý lại
    SUPERSEDED --> GRANTED: lựa chọn mới
~~~

| Status | Nghĩa | Khi purpose đòi hỏi consent |
|---|---|---|
| UNKNOWN | Chưa có bằng chứng đủ tin cậy | Chặn/giữ chờ xử lý đó |
| NOT_GRANTED | Chưa cấp hoặc đã từ chối | Không xử lý theo consent |
| GRANTED | Có consent phù hợp và còn hiệu lực | Kiểm tra thêm các policy khác |
| WITHDRAWN | Consent trước đó đã bị rút | Dừng các hoạt động phụ thuộc |
| EXPIRED | Hết thời hạn/điều kiện áp dụng | Không dùng lựa chọn cũ |
| SUPERSEDED | Nội dung hoặc scope đã thay đổi | Đánh giá lại theo version mới |
| INVALIDATED | Bằng chứng bị xác định không hợp lệ | Không coi là GRANTED |

Các trạng thái là gợi ý kiến trúc; hệ thống có thể dùng tên khác nhưng phải xác định được ý nghĩa và chuyển đổi.

### 6.2. Thứ tự lựa chọn

Một người dùng có thể đồng ý lúc T1, rút lúc T2, rồi đồng ý mới ở T3. Để tránh event đến sai thứ tự, hệ thống cần version tăng theo **subject + purpose + scope** do nguồn có thẩm quyền cấp. Đừng dùng timestamp từ thiết bị hoặc thời điểm consumer nhận event để quyết định lựa chọn nào mới nhất.

### 6.3. Withdrawal không xóa lịch sử quyết định

Để truy vết, có thể cần giữ sự kiện GRANTED trước đó và sự kiện WITHDRAWN mới theo thời hạn phù hợp. Nhưng event lịch sử phải được bảo vệ, tối thiểu hóa dữ liệu và không được dùng làm nguồn cấp phép thay cho current state.

## 7. Schema và bằng chứng lựa chọn

Một thiết kế thường gồm **choice event ledger** cho lịch sử và **current state projection** cho truy vấn nhanh.

| Field | Mục đích |
|---|---|
| decision_id | ID lựa chọn/event ổn định |
| subject_ref | Chủ thể được bảo vệ |
| actor_ref | Danh tính đã được xác minh của người thực hiện |
| tenant_scope | Phạm vi tenant được xác minh |
| purpose_id, purpose_version | Mục đích và phiên bản |
| notice_id, notice_version, locale | Nội dung được hiển thị |
| choice/status | Trạng thái lựa chọn |
| channel/scope | Kênh, thiết bị, sender nếu cần |
| captured_at/effective_at | Thời điểm ghi và có hiệu lực |
| source | App/web/API/support/processor |
| evidence_ref | Tham chiếu bằng chứng đã tối thiểu hóa |
| sequence | Version tăng tại nguồn |
| supersedes | Quyết định trước bị thay thế |

### 7.1. Ví dụ JSON

~~~json
{
  "decision_id": "choice_event_102",
  "schema_version": 2,
  "subject_ref": "subject_028",
  "actor": {"kind": "verified_user", "id": "user_028"},
  "tenant_scope": "tenant_009",
  "purpose": {"id": "MARKETING_EMAIL", "version": 3},
  "notice": {"id": "marketing-notice", "version": 7, "locale": "vi"},
  "status": "WITHDRAWN",
  "channel": "email",
  "captured_at": "2026-12-03T03:15:30Z",
  "effective_at": "2026-12-03T03:15:30Z",
  "source": "account_preference_center",
  "evidence_ref": "evidence_011",
  "sequence": 12,
  "supersedes": "choice_event_099"
}
~~~

Đây là dữ liệu giả. Không đưa email, password, token hoặc raw session cookie vào event chỉ để chứng minh consent.

### 7.2. Current projection

~~~sql
-- Ví dụ schema PostgreSQL giản lược; cần constraint và policy thực tế.
CREATE TABLE privacy_current_choice (
  subject_ref TEXT NOT NULL,
  purpose_id TEXT NOT NULL,
  scope_ref TEXT NOT NULL,
  decision_status TEXT NOT NULL,
  purpose_version INTEGER NOT NULL,
  notice_version INTEGER NOT NULL,
  version BIGINT NOT NULL,
  effective_at TIMESTAMPTZ NOT NULL,
  last_decision_id TEXT NOT NULL,
  PRIMARY KEY (subject_ref, purpose_id, scope_ref)
);
~~~

Current projection không thay thế lịch sử. Nếu đồng bộ bằng nhiều nguồn, phải xác định nơi cấp version duy nhất và quyền thay đổi.

### 7.3. Transaction với outbox

~~~text
BEGIN TRANSACTION
    actor = authenticateAndAuthorizeChoiceUpdate(request)
    current = lockCurrentChoice(actor.subject, purpose, scope)
    validateTransition(current, requestedStatus, policyVersion)

    newVersion = current.version + 1
    appendChoiceEvent(actor, purpose, scope, requestedStatus, newVersion)
    updateCurrentChoiceIfVersionMatches(newVersion)
    appendOutboxEvent("privacy.choice.changed", newVersion)
COMMIT
~~~

Đoạn pseudocode giả định event, projection và outbox nằm trong cùng transaction. Nếu không, cần kế hoạch consistency riêng. Không gửi event GRANTED hoặc WITHDRAWN ra queue rồi báo đã lưu thành công trong khi transaction chính chưa commit.

## 8. Policy decision và enforcement tại điểm sử dụng

Một UI hiển thị consent không tự ngăn service đọc dữ liệu. Kiểm tra phải diễn ra tại **điểm thực sự xử lý dữ liệu**, gồm request API, batch worker, chiến dịch email, SDK analytics và xuất dữ liệu cho provider.

~~~mermaid
flowchart LR
    R[Yêu cầu xử lý] --> E[Enforcement Point]
    E --> P[Policy Decision Point]
    P --> C[Purpose Catalog]
    P --> L[Current Choice]
    P --> I[Verified Identity / Scope]
    P --> E
    E -->|Allow| D[Xử lý trong phạm vi]
    E -->|Deny/Hold| X[Không thực hiện]
    E --> A[Decision Audit]
~~~

### 8.1. Logic đánh giá minh họa

~~~text
function canProcess(principal, subject, purpose, action, context):
    if not verifiedPrincipalAndAuthorizedSubjectScope(principal, subject):
        return DENY

    policy = purposeCatalog.lookup(purpose, context)
    if policy is unavailable:
        return DENY_OR_HOLD

    if not allowedBySecurityPolicy(principal, action, context):
        return DENY

    if policy.requiresConsent:
        choice = choiceStore.current(subject, purpose, context.scope)
        if choice is unavailable or choice.status != GRANTED:
            return DENY_OR_HOLD
        if not coversCurrentPurposeNoticeAndScope(choice, policy):
            return DENY

    if applicablePreferenceOrObjectionBlocks(subject, purpose, action):
        return DENY

    if not satisfiesRecipientMinimizationAndRetentionRules(policy, action):
        return DENY

    return ALLOW_WITH_LIMITED_SCOPE
~~~

Pseudocode không phải công cụ xác định cơ sở pháp lý. Quy tắc chi tiết cần được phê duyệt theo bối cảnh. **Một preference bật không tự tạo quyền xử lý nếu điều kiện nền tảng chưa đạt**; một privacy ALLOW cũng không thay thế authentication và authorization.

### 8.2. Recheck trước tác dụng thực

Ví dụ worker nhận job gửi email lúc 09:00 nhưng chỉ thực thi lúc 09:10. Nếu user rút consent lúc 09:05, trạng thái tại lúc tạo job không đủ để gửi. Worker phải recheck tại điểm gửi theo freshness policy. Tương tự, batch chọn tập dữ liệu từ tối hôm trước cần đánh giá lại khi xuất hoặc chuyển dữ liệu.

### 8.3. Cache và hiệu năng

| Cơ chế | Lợi thế | Hạn chế |
|---|---|---|
| Truy vấn ledger mỗi lần | Gần trạng thái nguồn | Phụ thuộc availability |
| Cache có TTL | Giảm độ trễ | Có cửa sổ stale |
| Push invalidation | Cập nhật nhanh | Event có thể chậm/mất |
| Hybrid recheck | Cân bằng tải và bảo vệ | Phức tạp hơn, cần fallback |

Cache GRANTED không được dùng vô hạn sau outage. Đặt freshness budget theo risk và purpose, invalidation theo version, báo stale state và áp dụng degraded mode đúng policy.

## 9. Đồng bộ đa dịch vụ bằng event có version

~~~json
{
  "event_id": "privacy_change_019",
  "event_type": "privacy.choice.changed",
  "schema_version": 2,
  "subject_ref": "subject_028",
  "purpose_id": "MARKETING_EMAIL",
  "scope_ref": "email",
  "status": "WITHDRAWN",
  "choice_version": 12,
  "effective_at": "2026-12-03T03:15:30Z",
  "source_decision_id": "choice_event_102"
}
~~~

### 9.1. Consumer phải idempotent

~~~text
onPrivacyChoiceChanged(event):
    assert trustedProducer(event)
    assert schemaValid(event)

    existing = localProjection.find(event.subject, event.purpose, event.scope)
    if existing and event.choiceVersion <= existing.choiceVersion:
        acknowledgeStaleOrDuplicate(event)
        return

    updateLocalProjectionWithVersionCheck(event)
    invalidateRelatedCachesAndQueuedActions(event)
    recordAppliedVersionAndTime(event)
    acknowledge(event.eventId)
~~~

Không chỉ cập nhật cache rồi tin rằng mọi queued action đã dừng. Mỗi consumer cần xử lý idempotency, thứ tự version, retry, lỗi tạm thời, dead-letter, replay và reconciliation.

### 9.2. Không dùng last-message-wins

Một message GRANTED v8 đến sau WITHDRAWN v10 vì network delay. Nếu dùng “message đến sau là trạng thái mới”, hệ thống sẽ bật lại mục đích người dùng đã rút. Monotonic sequence/compare-and-set ngăn event cũ ghi đè trạng thái mới.

### 9.3. Truy vết trạng thái của từng consumer

Lưu applied version, updated_at và last error tại consumer quan trọng. Đối chiếu với ledger để biết consumer nào chậm. Một hệ thống có thể thông báo “đã ghi nhận lựa chọn” ngay sau commit tại nguồn nhưng không nên thông báo “đã cập nhật ở mọi nơi” khi provider hoặc job vẫn chưa xác nhận.

## 10. Withdrawal xuyên hệ thống

Withdrawal là một luồng thay đổi quyền xử lý có tác động tới cả tương lai và dữ liệu đã thu, tùy purpose và quy định áp dụng.

### 10.1. Các bước

1. Xác minh actor, chủ thể và phạm vi được phép thay đổi.
2. Ghi WITHDRAWN cùng timestamp, sequence, purpose và evidence.
3. Cập nhật projection và outbox nguyên tử theo khả năng nền tảng.
4. Trả xác nhận trung thực cho UI: lựa chọn đã được ghi nhận tại nguồn.
5. Dừng hoạt động mới cần consent đã rút tại các enforcement point.
6. Đồng bộ tới cache, worker, job scheduler, analytics và external processor.
7. Xem xét dữ liệu cũ hoặc dẫn xuất theo chính sách lưu giữ, xóa/hạn chế.
8. Đối soát applied version, xử lý các consumer chậm và lưu audit.
9. Giải quyết tác dụng đã xảy ra ở đối tác trước withdrawal nếu cần.
10. Theo dõi và thông báo trạng thái chưa hoàn tất theo policy.

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant A as Privacy API
    participant L as Ledger
    participant O as Outbox
    participant M as Campaign Worker
    participant P as Email Provider
    U->>A: Withdraw marketing email
    A->>A: Verify actor/subject/scope
    A->>L: Commit WITHDRAWN v12
    A->>O: Write event v12 in transaction
    A-->>U: Xác nhận đã ghi nhận
    O->>M: privacy.choice.changed v12
    M->>M: Invalidate + recheck queued jobs
    M->>P: Suppression/update request
    P-->>M: Ack khi khả dụng
    M->>L: Applied-version evidence
~~~

### 10.2. Không có rollback tự động cho tác dụng bên ngoài

Nếu provider đã gửi email trước withdrawal, hệ thống không thể “thu hồi email khỏi hộp thư” chỉ bằng sửa DB. Nếu job đang pending, đánh giá cancel API và trạng thái provider. Cần phân biệt yêu cầu hủy đã gửi, bên nhận xác nhận và tác dụng thật.

### 10.3. Dữ liệu dẫn xuất và data lineage

Nếu hệ thống đã tạo profile cá nhân hóa, dataset phân tích hoặc chia sẻ dữ liệu ra bên ngoài, chỉ xóa raw event tại nguồn không bảo đảm mọi bản sao/dẫn xuất được xử lý. Thiết kế data lineage: purpose, dataset version, nơi lưu, processor và retention. Đối chiếu điều kiện xóa/hạn chế theo bối cảnh; không mặc định withdrawal tương đương xóa toàn bộ dữ liệu của người dùng.

## 11. Preference theo kênh, tenant, account và thiết bị

Một preference có thể có phạm vi:

- **Theo purpose:** tắt analytics tùy chọn hoặc cá nhân hóa.
- **Theo kênh:** marketing email off nhưng SMS được đánh giá độc lập.
- **Theo tần suất:** email weekly thay vì daily nếu được phép gửi.
- **Theo thiết bị:** push off trên thiết bị A, còn B giữ cấu hình riêng.
- **Theo tenant hoặc sender:** lựa chọn trong tổ chức A không tự động bao phủ tổ chức B.
- **Theo thời hạn:** tạm dừng notification trong một khoảng rõ ràng.

### 11.1. Ma trận quyết định

| Consent/Điều kiện | Preference | Hành động | Quyết định ví dụ |
|---|---|---|---|
| Marketing GRANTED hợp lệ | email on, weekly | Gửi email | Có thể gửi đúng lịch |
| Marketing GRANTED hợp lệ | email off | Gửi email | Chặn |
| Marketing WITHDRAWN | email on từ cache cũ | Gửi email | Chặn |
| Marketing UNKNOWN | email on | Gửi email | Không tự cho phép nếu cần consent |
| Marketing GRANTED hợp lệ | SMS off | Gửi SMS | Chặn |
| Analytics NOT_GRANTED | tracking enabled từ client cũ | Thu dữ liệu tùy chọn | Chặn tại SDK/API |
| Security audit theo policy riêng | marketing disabled | Ghi audit tối thiểu | Đánh giá theo purpose security |

### 11.2. Merge preference khi user đăng nhập

Nếu người dùng chưa đăng nhập đã chọn một preference theo thiết bị, sau đó đăng nhập tài khoản có lựa chọn khác, hệ thống cần có policy hợp nhất rõ. Không tự ghép dữ liệu ẩn danh với danh tính tài khoản theo cách tạo mục đích mới ngoài phạm vi. Không cho trạng thái thiết bị cũ ghi đè withdrawal account-level chỉ vì nó được đồng bộ muộn.

## 12. Quyền hạn và bằng chứng cho hành động đại diện

### 12.1. Support agent

Khi nhân viên hỗ trợ cập nhật preference cho người dùng theo quy trình, audit phải ghi **actor thực** là nhân viên và **subject** là khách hàng, kèm reason, approval/delegation và thời hạn nếu có. Không ghi như thể chủ tài khoản trực tiếp nhấn nút.

### 12.2. Người đại diện và điều kiện đặc biệt

Một số bối cảnh liên quan người chưa đủ điều kiện tự quyết định, người giám hộ hoặc đại diện hợp lệ. Điều kiện tuổi và xác minh đại diện phụ thuộc luật/chính sách áp dụng; không hard-code một ngưỡng tuổi chung. Lưu chứng cứ về phạm vi đại diện, thời hạn và quyền được ủy quyền; không cho một checkbox tự khai là đủ trong mọi tình huống.

### 12.3. Anonymous choice

Khi người chưa đăng nhập đưa ra lựa chọn, có thể cần lưu theo browser/device identifier. Không suy rằng cookie ID là danh tính một cá nhân. Nếu về sau liên kết với tài khoản, phải có chính sách rõ về purpose, thời hạn, bằng chứng và xung đột.

## 13. Audit trail và integrity của consent

Một bằng chứng đủ tốt cần giúp trả lời: ai đưa ra lựa chọn, qua luồng nào, đọc phiên bản notice gì, purpose nào, trạng thái nào, lúc nào và event nào thay thế.

### 13.1. Phân biệt bằng chứng đã ghi và tính hợp lệ

Bản ghi GRANTED không tự chứng minh giao diện đã minh bạch, actor có quyền hay lựa chọn đáp ứng mọi điều kiện. Cần review UX, policy, nguồn xác thực và event flow. Audit là bằng chứng kỹ thuật có giới hạn, không phải kết luận pháp lý tuyệt đối.

### 13.2. Bảo vệ ledger

- Quyền ghi append theo service/role; người dùng không được sửa lịch sử tùy ý.
- Hạn chế sửa/xóa sự kiện đã ghi; tách quyền ứng dụng khỏi quyền admin audit.
- Mã hóa khi truyền và lưu, quản lý khóa độc lập theo rủi ro.
- Audit thay đổi policy, notice, mục đích và quyền admin.
- Sử dụng integrity check/anchor khi cần và bảo vệ anchor độc lập.
- Kiểm tra completeness bằng đối soát accepted command, ledger và outbox.
- Quy định retention, legal hold và xóa/khử nhận dạng hợp lệ.

Một hash chain nguyên vẹn chỉ xác minh các event **đã được đưa vào chuỗi**; không chứng minh không có sự kiện bị bỏ trước khi ghi.

### 13.3. Tối thiểu hóa dữ liệu

Không lưu raw password, token, cookie, toàn bộ request body hoặc dữ liệu hành vi nhạy cảm chỉ để “có bằng chứng”. Ưu tiên opaque IDs, notice version, evidence reference, source code và dữ liệu cần thiết theo mục đích audit. Quyền đọc lịch sử lựa chọn cũng phải giới hạn theo tenant và vai trò.

## 14. Mặc định an toàn khi có lỗi

| Lỗi giả định | Hành vi cần cân nhắc | Lỗi cần tránh |
|---|---|---|
| Không đọc được consent cho purpose cần consent | DENY/HOLD, ghi trạng thái degraded | Tự coi GRANTED |
| Cache consent đã quá freshness budget | Recheck hoặc giữ chờ | Dùng bản cũ vô thời hạn |
| Outbox không ghi được | Rollback transaction thay đổi hoặc dùng cơ chế tương đương | Ledger đổi mà downstream không biết |
| Event tới sai thứ tự | So sequence, bỏ version cũ | Last message wins |
| Worker không biết purpose | Reject/quarantine và audit | Coi mọi dữ liệu dùng được |
| Provider không ack withdrawal | Retry, escalation, dừng data flow mới | Báo đã cập nhật ở mọi nơi |
| API request giả subject | AuthZ deny, không mutate | Tin client body |
| Notice/policy version không còn rõ | Hold/đánh giá lại | Dùng consent cũ cho purpose mới |
| Queue quá tải | Backpressure, bền vững và alert | Drop event im lặng |
| Service bắt buộc hoạt động theo cơ sở khác | Áp dụng policy riêng và giảm dữ liệu | Chặn mọi thứ theo marketing toggle |

Nguyên tắc fail-safe cần áp dụng **theo purpose và rủi ro**, không biến sự cố consent service thành cách bỏ xác thực hoặc chặn vô điều kiện các hoạt động khác có căn cứ phù hợp.

## 15. Ví dụ xuyên suốt: người dùng rút marketing email

Giả sử nền tảng có user_28, marketing email và thông báo khóa học. Người dùng đồng ý marketing lúc T1, đặt tần suất weekly lúc T2, rồi rút consent lúc T3.

| Mốc | Trạng thái | Ảnh hưởng mong đợi |
|---|---|---|
| T0 | UNKNOWN | Không marketing khi purpose cần consent |
| T1 | GRANTED v7 | Có thể lập lịch marketing theo chính sách |
| T2 | Frequency WEEKLY | Không vượt quá tần suất |
| T3 | WITHDRAWN v9 | Chặn xử lý marketing mới |
| T4 | Worker có job tạo trước T3 | Recheck và không gửi nếu phụ thuộc consent |
| T5 | Provider ack suppression | Có bằng chứng bên ngoài cập nhật |
| T6 | Gửi thông báo kỹ thuật khóa học | Xác định theo purpose khác, không tự gộp marketing |

### 15.1. Bug thứ nhất: danh sách chiến dịch được chụp quá sớm

Campaign service chọn người nhận lúc 08:00. Người dùng rút consent lúc 08:05. Worker gửi lúc 08:10 dựa trên snapshot 08:00, không kiểm tra lại.

**Nguyên nhân:** đánh giá quyền xử lý tại thời điểm lên lịch thay vì điểm thực thi có tác dụng.

**Sửa:** dùng snapshot làm candidate set; kiểm tra current choice trước gửi, giới hạn freshness và xử lý lỗi ledger theo policy. Đối soát provider nếu có lệnh gửi đã được chấp nhận.

### 15.2. Bug thứ hai: message cũ bật lại consent

Event WITHDRAWN v9 đến trước GRANTED v7. Consumer xử lý event theo thời điểm nhận, làm trạng thái thành GRANTED.

**Nguyên nhân:** không có version ordering.

**Sửa:** version tăng ở nguồn theo subject/purpose/scope, consumer dùng compare-and-set và lưu applied version; event cũ bị bỏ qua về mặt trạng thái nhưng vẫn có thể được audit.

### 15.3. Bug thứ ba: email quảng cáo được gắn nhãn service notice

Content campaign quảng bá khóa học mới nhưng đội kỹ thuật gắn purpose là SERVICE_NOTICE. Detector kiểm tra marketing consent không chạy.

**Nguyên nhân:** purpose mapping dựa vào tên API/template, không dựa vào nội dung và mục đích thực.

**Sửa:** catalog có owner, quy trình review template/campaign, validation purpose và kiểm thử content category. Không dùng tên gọi kỹ thuật để hợp thức hóa xử lý ngoài mục đích.

### 15.4. Bug thứ tư: provider chưa cập nhật

Source ledger đã WITHDRAWN, nhưng nhà cung cấp email còn giữ danh sách được đồng bộ từ hôm trước. UI hiển thị “đã xóa khỏi mọi hệ thống”.

**Nguyên nhân:** thiếu trạng thái đồng bộ bên ngoài và evidence.

**Sửa:** ghi rõ “đã ghi nhận lựa chọn” tại nguồn; theo dõi provider ack, retry/escalation, kiểm tra job gửi mới và không tuyên bố hoàn tất khi chưa có bằng chứng.

## 16. Kiểm thử consent và preference

### 16.1. Positive và negative tests

| Test case | Kích hoạt | Kỳ vọng |
|---|---|---|
| New consent | User xác thực chọn đúng purpose | Event GRANTED có notice/evidence |
| Refusal | User từ chối | Không xử lý tùy chọn phụ thuộc consent |
| Withdrawal | GRANTED → WITHDRAWN | Dừng xử lý mới và phát sync event |
| Re-consent | User đồng ý lại sau withdrawal | Version mới, evidence mới |
| Frequency | Chọn weekly | Không gửi vượt lịch khi đủ điều kiện |
| Cross-tenant request | User A sửa user B | Deny; không mutate |
| Client actor spoof | Header/body giả admin | Không tin giá trị giả |
| Notice scope change | Mục đích mới không còn bao phủ | Không coi consent cũ hợp lệ |
| UNKNOWN state | Ledger không có record | Không tự GRANTED |
| Provider outage | Withdrawal sync pending | Retry, alert và trạng thái trung thực |
| Queued job | Job tạo trước withdrawal | Recheck trước tác dụng |
| Duplicate event | Gửi lặp cùng event ID | Idempotent |
| Out-of-order | GRANTED cũ đến sau WITHDRAWN | Không ghi đè mới |
| UI offline | Device chưa đồng bộ | Hiển thị pending, không khẳng định đã có hiệu lực |

### 16.2. Failure injection

Giả lập DB transaction fail, outbox relay fail, cache invalidation fail, queue backlog, worker restart, provider timeout, clock skew, event mất hoặc duplicate. Với mỗi case xác minh **trạng thái tại nguồn**, **điểm thực thi**, **audit**, **cảnh báo** và **cleanup**. Không chỉ kiểm tra HTTP response.

### 16.3. Security tests

Kiểm tra AuthN/AuthZ và object ownership tại update API; CSRF/replay, session expiry, tenant isolation, service identity, quyền admin ledger, redaction trong logs, khả năng đọc dữ liệu nhạy cảm từ evidence và cách xử lý support delegation. Trường subject trong request là input chưa tin cậy, không tự cấp quyền thay đổi lựa chọn.

### 16.4. Data quality và contract tests

Kiểm tra mọi event có event ID, schema version, purpose ID, subject/scope, status, source và sequence. Consumer phải hỗ trợ version được công bố, reject/quarantine event malformed, không silently drop và không coi thiếu status là GRANTED.

## 17. Đo hiệu quả vận hành

| Chỉ số | Định nghĩa thực hành | Cần tránh |
|---|---|---|
| Successful choice write | Lệnh hợp lệ được commit vào ledger | Chỉ đếm HTTP 200 |
| Withdrawal propagation lag | Effective time tới applied version ở consumer | Bỏ qua consumer offline |
| Stale-processing violations | Tác vụ xử lý sau khi trạng thái đã chặn | Suy “không có log = không vi phạm” |
| Consumer coverage | Tỷ lệ dịch vụ liên quan đã sync đủ version | Chỉ đếm các subscriber đang online |
| External ack completion | Tỷ lệ provider xác nhận trong budget | Đồng nhất request sent với complete |
| PDP latency | p50/p95/p99 và timeout theo purpose | Bỏ qua UNKNOWN/degraded |
| Evidence completeness | Lựa chọn đủ purpose/notice/actor/sequence | Chỉ đếm event tổng |
| Privacy incident count | Trường hợp xử lý trái lựa chọn hoặc scope | Gộp mọi sự cố thành “communication issue” |
| Reconciliation backlog | Consumer lệch current version | Không có owner cho backlog |
| UX choice completion | Người dùng thực hiện đúng mong muốn | Chỉ đo tỷ lệ bấm đồng ý |

Đặt ngân sách độ trễ đồng bộ phù hợp purpose và rủi ro; những giá trị minh họa không thay thế SLO hay yêu cầu áp dụng.

## 18. Migration từ hệ thống một boolean

Nhiều ứng dụng cũ lưu marketing_opt_in hoặc email_enabled mà không có purpose/notice version. Khi chuyển sang mô hình mới:

1. Inventory mọi nơi lưu trạng thái, kể cả CRM, campaign, provider và local storage.
2. Xác định lịch sử/ý nghĩa thật của trường cũ; không suy rằng nó là consent cho purpose mới.
3. Phân loại record có evidence đủ, thiếu hoặc mâu thuẫn.
4. Tạo purpose catalog, ledger, state projection và API trước.
5. Migrate theo mapping được duyệt, giữ các trạng thái không chắc chắn dưới UNKNOWN.
6. Cho consumer chuyển dần từ nguồn cũ sang nguồn mới, có đối soát.
7. Test rollback app và schema để không làm mất WITHDRAWN mới phát sinh.
8. Xóa đường cũ khi đã chứng minh không còn client/job dùng.

**Không tự biến UNKNOWN thành GRANTED để giữ tỷ lệ gửi marketing.** Khi schema đổi, phải kiểm tra canary, version event và batch job cùng hoạt động song song.

## 19. Lỗi thiết kế thường gặp

| Sai lầm | Hậu quả | Giải pháp |
|---|---|---|
| Một boolean consent toàn hệ thống | Gộp sai purpose | Purpose + scope + status |
| Có consent thì dùng dữ liệu mãi mãi | Bỏ qua withdrawal | Current state/time/version |
| Chỉ tin UI toggle | Dễ bị giả mạo | Server PDP |
| Consent thiếu thì tự bật | Fail-open | Policy mặc định bảo vệ |
| Dùng marketing toggle để chặn security audit | Nhầm cơ sở xử lý | Tách purpose |
| Chỉ cập nhật UI khi withdrawal | Downstream tiếp tục chạy | Outbox, event, enforcement |
| Worker chỉ kiểm tra lúc enqueue | Job cũ vẫn gửi | Recheck trước action |
| Consumer last-message-wins | Event cũ bật lại GRANTED | Monotonic version |
| Provider chưa ack nhưng báo hoàn tất | Sai trạng thái | Đồng bộ/đối soát có evidence |
| Không lưu notice version | Không giải thích được lựa chọn | Versioned notice |
| Ledger lưu raw token/PII dư thừa | Rò rỉ thông tin | Data minimization |
| Nhân viên hỗ trợ sửa không audit | Quy trách nhiệm sai | Actor, subject, delegation |
| Chia sẻ dữ liệu không có lineage | Khó xử lý sau withdrawal | Purpose-aware data mapping |
| Rollback schema về cũ | Mất state mới | Expand–migrate–contract |
| Ledger outage dẫn đến dùng cache vô hạn | Vi phạm lựa chọn | Freshness và fail-safe |
| Mọi notification gắn nhãn dịch vụ | Gửi marketing trá hình | Review nội dung/purpose |

## 20. Checklist review kiến trúc

### 20.1. Mục đích và UX

- [ ] Catalog có purpose, owner, cơ sở xử lý, dữ liệu, bên nhận và version.
- [ ] Phân biệt consent với preference và các quyền/chính sách khác.
- [ ] Notice rõ, có phiên bản và ngôn ngữ phù hợp.
- [ ] UI tách mục đích cần thiết; có cách từ chối và rút dễ hiểu.
- [ ] UNKNOWN không tự được xem là GRANTED khi cần consent.
- [ ] Có quy trình review khi purpose, provider hoặc template thay đổi.
- [ ] Người dùng biết trạng thái ghi nhận và đồng bộ.

### 20.2. Identity và dữ liệu

- [ ] Actor, subject và tenant được xác minh tại ranh giới API.
- [ ] Không tin subject/consent do client tự khai.
- [ ] Consent có scope, status, effective time, sequence và evidence.
- [ ] Ledger, projection và outbox nhất quán.
- [ ] Audit có quyền tối thiểu và retention phù hợp.
- [ ] Không lưu token, cookie hoặc raw request nhạy cảm.
- [ ] Support/representative actions ghi actor và delegation rõ.

### 20.3. Enforcement và vận hành

- [ ] Mọi consumer biết purpose và kiểm tra policy đúng.
- [ ] Worker recheck trước tác dụng quan trọng.
- [ ] Outbox/retry/dedup/version ordering được kiểm thử.
- [ ] Cache có TTL/freshness và invalidation phù hợp.
- [ ] Khi ledger unavailable có degraded mode theo purpose.
- [ ] Provider có contract, acknowledgement và escalation.
- [ ] Reconciliation phát hiện consumer chưa đồng bộ.
- [ ] Data lineage bao phủ batch, data lake và dữ liệu dẫn xuất.

### 20.4. Kiểm thử

- [ ] Positive/negative/security/boundary tests có ground truth.
- [ ] Có case event đến trễ, trùng, mất và rollback.
- [ ] Có test cross-tenant/actor spoof/CSRF.
- [ ] Có test UI offline, accessibility và cảnh báo trạng thái chưa đồng bộ.
- [ ] Có SLO propagation lag và stale-processing violation.
- [ ] Có cleanup và evidence cho các tình huống kiểm thử.

## 21. Bài tập tình huống

### A. Event cũ ghi đè trạng thái mới

Người dùng rút marketing lúc 10:05, tạo version 12. App offline gửi lại GRANTED phiên bản 10 lúc 10:07. Server dùng request nhận sau cùng làm trạng thái hiện hành.

**Yêu cầu:** thiết kế cơ chế chống lỗi.

**Gợi ý:** version do server cấp, compare-and-set, trạng thái lịch sử append-only và kiểm tra quyền quyết định mới. Không xem lần đồng bộ cũ là consent mới.

### B. Job marketing chạy sau withdrawal

Một danh sách email được lập trước khi user rút consent. Worker gửi sau thời điểm đã rút.

**Yêu cầu:** chỉ ra enforcement point đúng.

**Gợi ý:** danh sách chỉ là candidate set, worker recheck ở điểm gửi; cache có freshness, ledger lỗi thì giữ chờ và provider suppression được đồng bộ.

### C. Purpose bị gộp

App hỏi một checkbox “nâng cao trải nghiệm” nhưng dùng cho cả analytics và chia sẻ dữ liệu cho quảng cáo.

**Yêu cầu:** thiết kế lại purpose, notice và UI.

**Gợi ý:** làm rõ loại dữ liệu, bên nhận, điều kiện áp dụng; cho lựa chọn riêng khi cần và không dùng đồng ý mơ hồ để suy quyền xử lý rộng.

### D. Client giả mạo chủ thể

Client user A gửi yêu cầu sửa preference có subject_ref=user B.

**Yêu cầu:** phát hiện trust boundary bị vi phạm.

**Gợi ý:** AuthN/AuthZ ở server, kiểm tra object ownership và tenant scope; audit denial, không mutate dữ liệu B.

### E. Provider chưa cập nhật

Ledger ghi WITHDRAWN, nhưng provider không ack. UI báo “đã cập nhật mọi hệ thống”.

**Yêu cầu:** thiết kế trạng thái, retry và thông điệp.

**Gợi ý:** tách source-committed với downstream-applied; theo dõi ack, retry/backoff/escalation và không tuyên bố hoàn tất khi chưa có bằng chứng.

### F. Consent không có notice version

Hệ thống chỉ lưu GRANTED và thời điểm; sau một năm nội dung thông báo đã thay đổi nhiều lần.

**Yêu cầu:** đánh giá khả năng chứng minh và sửa kiến trúc.

**Gợi ý:** lưu notice ID/version/locale, purpose version, source, actor và evidence theo chính sách; không suy quá khứ từ nội dung notice hiện tại.

### G. Ledger ngừng hoạt động

Recommendation worker có cache GRANTED từ hôm trước nhưng không thể kiểm tra lại tại thời điểm xử lý.

**Yêu cầu:** đề xuất hành vi an toàn và cách kiểm thử.

**Gợi ý:** đánh giá freshness budget, DENY/HOLD khi purpose yêu cầu consent và dữ liệu stale, ghi degraded mode, alert, retry và xác minh sau phục hồi.

## 22. Kết luận

**Consent** là sự đồng ý trong phạm vi và điều kiện xác định; **preference** là lựa chọn về cách một hoạt động diễn ra. Hai khái niệm cần được thiết kế cùng purpose catalog, notice, trạng thái, bằng chứng, quyền hạn và cơ chế thi hành. Một checkbox trên giao diện chỉ có ý nghĩa khi quyết định được ghi đúng tại nguồn, được đánh giá ở nơi xử lý và được truyền tới tất cả thành phần liên quan.

Privacy by design đòi hỏi hệ thống biết **ai đã chọn điều gì, cho mục đích nào, khi nào và việc thay đổi được áp dụng ra sao**. Với đặc quyền tối thiểu, mặc định an toàn, ranh giới tin cậy rõ ràng, event có version, outbox, kiểm tra lại tại điểm sử dụng và đối soát downstream, lựa chọn của người dùng mới trở thành một tính chất có thể kiểm chứng và duy trì bền vững.
