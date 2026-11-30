# Lưu trữ trong database

> **Chương:** Lưu trữ và thời hạn  
> **Phạm vi:** Thiết kế cách lưu trữ dữ liệu cá nhân trong **database** sao cho chỉ giữ dữ liệu cần thiết, đúng mục đích, có thời hạn, được truy cập đúng quyền và có thể xóa hoặc hạn chế khi điều kiện áp dụng yêu cầu. Bài học kết nối thiết kế database với Privacy by Design/Default, giới hạn mục đích, tối thiểu hóa, quyền của chủ thể dữ liệu, chia sẻ, lưu giữ, xóa, an ninh và đánh giá rủi ro quyền riêng tư.
>
> **Lưu ý:** Thời hạn minh họa trong code và tình huống không phải thời hạn pháp luật mặc định. Thời hạn, ngoại lệ, căn cứ xử lý và nghĩa vụ lưu trữ thực tế cần do **Data/Processing Owner, Privacy/Legal và Records Management** xác minh theo loại dữ liệu, mục đích và luật áp dụng. Các đoạn SQL/Java là ví dụ kiến trúc có giải thích giới hạn, không phải hệ thống production hoàn chỉnh.

## Mục tiêu học tập

Sau khi hoàn thành bài học, người học có thể:

1. Giải thích vì sao **dữ liệu còn trong database** đồng nghĩa tổ chức còn phải quản trị quyền, mục đích, thời hạn và rủi ro, kể cả khi bảng không còn được giao diện hiển thị.
2. Xây dựng **data inventory** đến mức bảng, cột, bản ghi, bản sao và purpose; phân biệt dữ liệu định danh trực tiếp, gián tiếp, suy luận, nhạy cảm và dữ liệu phi cá nhân đã được đánh giá.
3. Thiết kế **retention policy** có sự kiện bắt đầu tính hạn, thời hạn/điều kiện kết thúc, owner, cách xử lý, ngoại lệ và evidence; không tự gán một hạn chung cho toàn database.
4. Chuyển retention policy thành metadata, schema, constraints, indexes, job và truy vấn phù hợp với PostgreSQL.
5. So sánh **hard delete**, **soft delete**, **anonymization** và **cryptographic erasure**; hiểu ranh giới giữa xóa dữ liệu logic, xóa ở hệ quản trị và xóa bản sao vật lý.
6. Xác định những đường dữ liệu ngoài bảng chính: foreign keys, audit/history, materialized views, CDC, cache, search indexes, read replicas, backup, object storage, queue và analytics.
7. Thiết kế truy cập tối thiểu bằng **RBAC/ABAC, tenant isolation, Row-Level Security, DTO, encryption, key management** và audit không sao chép thông tin cá nhân thừa.
8. Thực thi và kiểm thử batch retention an toàn: **idempotency, transaction, concurrency, `FOR UPDATE SKIP LOCKED`**, kiểm soát legal hold và xử lý lỗi.
9. Tổ chức việc xóa/hạn chế từ **DSAR**, kết thúc mục đích, đóng tài khoản, yêu cầu nghiệp vụ và retention schedule mà không gây xóa sai dữ liệu có nghĩa vụ lưu.
10. Xây dựng workflow kiểm chứng sau xóa, restore, vendor/subprocessor và báo cáo KPI có ích nhưng không làm phát sinh một kho dữ liệu cá nhân mới.

## 1. Tại sao “lưu được vào database” chưa phải thiết kế đúng?

Một ứng dụng học tập lưu:

```text
learner_id
email
phone
full_name
date_of_birth
course_progress
quiz_answers
support_notes
login_ip
device_id
newsletter_preference
```

Database có thể hoạt động ổn, backup tự động và API trả kết quả nhanh. Tuy nhiên khi hỏi:

- Trường `date_of_birth` có thật sự cần cho mục đích học tập đã xác định không?
- `support_notes` có bị sao chép sang log, index và data warehouse không?
- Học viên nghỉ sử dụng thì những dữ liệu nào cần giữ, dữ liệu nào cần xóa và thời hạn bắt đầu từ sự kiện gì?
- Học viên rút lựa chọn nhận bản tin thì mục đích marketing có ngừng không, kể cả email vẫn cần cho tài khoản?
- Nếu xóa profile, foreign-key table, search index và backup có tiếp tục giữ bản sao không?
- Ai được phép đọc plaintext, query mọi tenant hoặc xuất toàn bộ bảng?
- Database được khôi phục từ snapshot cũ có vô tình **tái tạo dữ liệu đã xóa** không?

— thì “database đã mã hóa” hay “đã có `deleted=true`” không đủ để trả lời.

**Mục tiêu thiết kế:** dữ liệu cá nhân có **mục đích, phạm vi, owner, vòng đời, quyền và bằng chứng**. Database phải hỗ trợ các yếu tố đó ở lớp schema, truy vấn, service, vận hành và hệ thống phụ.

### 1.1. Database là một khâu, không phải toàn bộ vòng đời

```mermaid
flowchart TD
    C[Thu thập từ người học] --> V[Kiểm tra mục đích và trường cần]
    V --> W[Lưu DB theo tenant / purpose]
    W --> U[Sử dụng qua truy vấn có scope]
    U --> S{Chia sẻ?}
    S -->|Được duyệt| R[Recipient + field allowlist]
    S -->|Không| X[Không xuất]
    W --> E[Retention policy + expires_at]
    W --> D[DSAR và quyền khi áp dụng]
    E --> H{Legal hold / ngoại lệ hợp lệ?}
    H -->|Có, đúng phạm vi| L[Lưu có kiểm soát và review hold]
    H -->|Không| P[Disposition: xóa / biến đổi phù hợp]
    D --> P
    P --> O[Outbox / xóa cache, index, bản sao]
    O --> B[Backup lifecycle / restore reconciliation]
    B --> A[Audit tối thiểu + kiểm chứng]
```

Vòng đời không phải một đường thẳng hoàn toàn: hoạt động có thể đổi mục đích, quyền của cá nhân có thể phát sinh, và nghĩa vụ lưu một phần dữ liệu có thể kéo dài sau khi mục đích khác đã kết thúc.

## 2. Trước khi tạo bảng: phân loại dữ liệu và mục đích

Không có một thuộc tính “PII” duy nhất đủ cho mọi hệ thống. Cần ghi:

- **Danh mục dữ liệu:** email, tên, số liên lạc, tiến độ, câu trả lời, lịch sử hành vi, device ID, địa chỉ IP, ghi chú tự do, suy luận.
- **Nhóm chủ thể:** người học, giáo viên, người giám hộ, nhân viên, đối tác.
- **Purpose:** quản lý tài khoản, cung cấp khóa học, hỗ trợ, chống lạm dụng, báo cáo, marketing tùy chọn.
- **Nguồn:** form, SDK, nội dung người dùng nhập, suy luận của mô hình, vendor.
- **Tính cần thiết:** trường nào thực sự cần cho purpose nào?
- **Mức nhạy cảm theo bối cảnh:** một ghi chú hỗ trợ có thể chứa sức khỏe hoặc hoàn cảnh cá nhân dù schema chỉ đặt kiểu `TEXT`.
- **Dòng dữ liệu:** bảng nguồn, cột thứ cấp, index, warehouse, log, backup, recipient.
- **Owner:** ai quyết định nội dung và thời hạn, ai vận hành, ai giám sát?
- **Lifecycle:** lúc tạo, khi dùng, điều kiện kết thúc, xóa/hạn chế, ngoại lệ.

### 2.1. Ma trận dữ liệu–mục đích–nơi lưu

| Loại dữ liệu | Mục đích điển hình cần xem xét | Lưu ở đâu? | Rủi ro thường gặp |
| --- | --- | --- | --- |
| Email tài khoản | Đăng nhập, thông báo dịch vụ | Identity/profile DB | Dùng lại cho marketing mà không kiểm tra mục đích |
| Tên hiển thị | Hiển thị trong giao diện học | Profile DB | Tự đặt public hoặc gửi sang đối tác |
| Tiến độ học | Tiếp tục khóa, hỗ trợ giảng dạy | Learning DB | Lưu lịch sử vô hạn, export cho AI ngoài scope |
| Câu trả lời bài kiểm tra | Chấm điểm/đánh giá | Assessment DB | Chia sẻ quá rộng, lưu nội dung nhạy cảm |
| Ticket hỗ trợ | Xử lý yêu cầu cụ thể | Support DB | Free text ghi thông tin thừa; log lại toàn nội dung |
| IP/thiết bị | An ninh hoặc vận hành khi có purpose | Event/log store | Dùng cho hành vi quảng cáo, TTL không xác định |
| Consent/choice evidence | Chứng minh lựa chọn khi liên quan | Preference/evidence store | Ghi chung mọi purpose; không xử lý withdrawal |
| Chứng từ giao dịch | Nghĩa vụ giao dịch/kế toán theo luật áp dụng | Financial/records DB | Bị xóa nhầm cùng tài khoản hoặc lạm dụng cho marketing |
| Dữ liệu aggregate | Báo cáo hiệu quả | Reporting DB | Nhóm nhỏ có thể bị tái nhận diện |
| Deletion/hold audit | Chứng minh thực thi quyền và retention | Governance DB | Tạo bản sao PII mới và giữ quá lâu |

Bảng là **ví dụ để thiết kế**, không phải căn cứ mặc định để được thu thập hoặc giữ một loại thông tin. Có những dữ liệu không nên lưu ngay từ đầu nếu không có purpose đủ rõ và điều kiện phù hợp.

### 2.2. Free text và JSONB có thể che dữ liệu ngoài inventory

Một cột `support_note TEXT` hoặc `metadata JSONB` thường nhận thông tin không lường trước: số giấy tờ, thông tin sức khỏe, tên người thân, URL chứa token, dữ liệu của người khác.

Nên:

1. Hạn chế form nhập thông tin không cần thiết và hướng dẫn người dùng phù hợp.
2. Dùng field có kiểu rõ khi có thể, tránh “miscellaneous JSON” làm kho dữ liệu vĩnh viễn.
3. Phân loại và hạn quyền những cột tự do hơn cột trạng thái.
4. Quy định thời hạn riêng cho attachment, metadata và ticket.
5. Không nhét raw request/response chứa PII vào cột `debug_payload`.
6. Kiểm tra những bản sao sinh ra qua log, indexing, history và analytics.
7. Đánh giá dữ liệu suy luận hoặc sinh từ AI như một loại dữ liệu có vòng đời riêng.

## 3. Tách lưu trữ theo mục đích, không chỉ theo kiểu entity

Một người học có thể đồng thời có:

- Hồ sơ tài khoản phục vụ đăng nhập.
- Tiến độ khóa học đang hoạt động.
- Biên nhận giao dịch có thể có nghĩa vụ lưu riêng.
- Lựa chọn nhận tin marketing tùy chọn.
- Ticket hỗ trợ đã đóng.
- Log sự kiện an ninh có thời hạn riêng.

Không nên áp một giá trị `retention_days=365` cho toàn bộ người học, hoặc lưu mọi bảng đến khi người dùng xóa account.

### 3.1. Vì sao mục đích gắn với retention?

Nguyên tắc thực hành:

> “Giữ loại dữ liệu này **đến lúc nào** để thực hiện **mục đích nào** hoặc nghĩa vụ nào đã được xác minh? Điều kiện nào khiến phần dữ liệu đó không còn cần giữ?”

Một địa chỉ email có thể cần cho tài khoản đang hoạt động; không có nghĩa email đó được dùng để gửi bản tin khi lựa chọn tương ứng không có hiệu lực. Cùng lúc, dữ liệu chứng từ có thể có thời hạn lưu độc lập và phải bị giới hạn sử dụng cho mục đích không liên quan.

### 3.2. Tránh một dấu `isDeleted` áp cho mọi purpose

```text
learner:
  account_status: ACTIVE | CLOSED
  marketing_allowed: subject-specific rule
  support_ticket_status: OPEN | CLOSED
  transaction_record: retained under applicable obligation
  security_event: expires per security purpose
```

Nếu tài khoản đóng, việc xử lý cần xét **từng dataset, purpose và retention obligation**, không phải một lệnh cascade vô điều kiện hoặc một cờ `deleted` trên profile.

## 4. Retention policy: bảy thành phần tối thiểu

Một chính sách có thể biểu diễn bằng tuple:

```text
(data_category, purpose, start_event,
 duration_or_condition, disposition_action,
 exceptions, owner_and_evidence)
```

Trong đó:

1. **Data category/purpose:** phân biệt hồ sơ giao dịch, support, event bảo mật, marketing.
2. **Start event:** thu thập, kết thúc ticket, đóng account, kết thúc giao dịch, kết thúc hiệu lực nghĩa vụ.
3. **Duration/end condition:** số ngày/tháng/năm **nếu đã được duyệt**, hoặc điều kiện nghiệp vụ được xác minh.
4. **Disposition:** xóa, biến đổi thành dữ liệu không còn nhận diện khi thực sự đạt, lưu hạn chế theo nghĩa vụ, chuyển kho được quản trị.
5. **Exceptions/holds:** legal hold, tranh chấp, nghĩa vụ đang diễn ra, theo **scope**.
6. **Owner/approval/version:** ai xác minh và phê duyệt thay đổi chính sách.
7. **Evidence:** job, audit tối thiểu, test, báo cáo tồn đọng, kết quả phối hợp hệ thống phụ.

### 4.1. Khởi đầu thời hạn khác nhau

| Dataset | Start event có thể cần xem | Anti-pattern |
| --- | --- | --- |
| Log bảo mật | Thời điểm event, hoặc kết thúc cuộc điều tra nếu có hold phù hợp | Lấy `last_login` của user để giữ mọi log |
| Ticket hỗ trợ | `resolved_at` hoặc `closed_at` theo policy | Mỗi lần mở ticket để đọc lại thì reset TTL |
| Tài khoản học tập | Thay đổi trạng thái/đóng tài khoản hoặc mốc pháp lý khác | Xóa tất cả dữ liệu sau N ngày tạo account |
| Chứng từ | Mốc phát sinh/kết thúc thời hạn lưu theo nghĩa vụ áp dụng | Dùng ngày account đóng để xóa chứng từ |
| Sự kiện tùy chọn | Thời điểm thu/event và điều kiện choice/purpose | Giữ mãi để “sau này phân tích” |
| Bằng chứng consent | Quy định lưu phù hợp mục đích chứng minh và luật | Gộp mọi choice vào một flag vĩnh viễn |
| Hồ sơ training AI | Mục đích/chu kỳ training và điều kiện thực tế | Dùng một số ngày bất kể model artifact/bản sao |

Thay đổi `updated_at` khi sửa lỗi chính tả không nhất thiết làm **bắt đầu lại retention clock**. Phải định nghĩa clock từ sự kiện có ý nghĩa đối với mục đích.

### 4.2. Retention không đồng nghĩa hẹn đúng một ngày xóa ngay lập tức

Trong hệ thống thật thường có:

- **Mốc hết hạn chính sách** (`expires_at`) để quyết định khi nào không còn được lưu/sử dụng.
- **Mốc thực thi disposition** theo lịch job và khả năng hệ thống.
- **Mốc kiểm chứng** dữ liệu đã không còn hiện diện ở các hệ thống cần xử lý.
- **Mốc backup hết vòng đời** được quản trị riêng.
- **Mốc phản hồi quyền** theo pháp luật khi có yêu cầu.

Một batch chạy hằng đêm cần được thiết kế có **độ trễ có kiểm soát**, cảnh báo backlog và đường xử lý khẩn khi quyền hoặc nghĩa vụ đòi hỏi nhanh hơn. Không ngầm thay nghĩa vụ thời hạn bằng một cron không được giám sát.

## 5. Trạng thái lifecycle và lý do không xóa

```mermaid
stateDiagram-v2
    [*] --> Active: Dữ liệu cần cho purpose được phép
    Active --> Restricted: Purpose tạm ngừng / quyền hạn chế
    Active --> Eligible: Hết nhu cầu và thời hạn tương ứng
    Restricted --> Eligible: Không còn căn cứ giữ phần dữ liệu
    Active --> Held: Legal hold đúng phạm vi
    Restricted --> Held: Hold hợp lệ
    Held --> Restricted: Hold kết thúc nhưng còn nghĩa vụ khác
    Held --> Eligible: Không còn nghĩa vụ giữ
    Eligible --> Disposing: Kiểm tra policy và khóa phạm vi
    Disposing --> LocallyDeleted: Xóa/hạn chế ở DB nguồn
    LocallyDeleted --> Propagating: Đồng bộ tới replicas/recipients
    Propagating --> Verified: Có chứng cứ phù hợp
    Verified --> [*]
```

Đây là **mô hình tư duy**, không phải một state machine áp dụng y nguyên cho mọi bản ghi. Những bản sao trong backup có thể chưa bị xóa tức thời; cần trạng thái và cơ chế phục hồi an toàn riêng.

### 5.1. Hạn chế sử dụng khác với xóa

Nếu một biên nhận phải được lưu theo nghĩa vụ đã xác minh, có thể cần giới hạn nó trong **records store** mà chỉ người có trách nhiệm được truy cập. Không tự dùng dữ liệu đó cho marketing chỉ vì nó chưa bị xóa.

**Legal hold** có thể trì hoãn xóa trong phạm vi có căn cứ, nhưng:

- Không phải một cờ “giữ mọi dữ liệu của khách hàng vô hạn”.
- Cần case/reference, phạm vi dữ liệu, thẩm quyền, ngày review và điều kiện giải phóng.
- Phải kiểm tra quyền truy cập và không dùng dữ liệu held cho mục đích không liên quan.
- Không nên sửa/xóa hồ sơ đang phải bảo toàn trái quy định.
- Khi hold chấm dứt phải tính lại retention/disposition thay vì giữ mãi.

## 6. Thiết kế schema gắn dữ liệu và chính sách

Một thiết kế thực tiễn tách:

- **Dữ liệu nghiệp vụ**: profile, course progress, ticket, transaction.
- **Policy catalogue**: mục đích, nhóm dữ liệu, version, retention rule và approval.
- **Disposition ledger**: công việc xóa/hạn chế và bằng chứng tối thiểu.
- **Legal hold**: hạn chế xóa theo đúng dataset/subject/case khi cần.
- **Outbox**: yêu cầu làm sạch các bản sao ngoài bảng nguồn.
- **Rights workflow**: DSAR, sửa/xóa/hạn chế và phản hồi.

### 6.1. PostgreSQL: bảng dữ liệu nghiệp vụ giả định

```sql
CREATE TABLE learner_profile (
    tenant_id UUID NOT NULL,
    learner_id UUID NOT NULL,
    display_name TEXT NOT NULL,
    contact_email TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    account_closed_at TIMESTAMPTZ,
    PRIMARY KEY (tenant_id, learner_id)
);

CREATE TABLE support_ticket (
    tenant_id UUID NOT NULL,
    ticket_id UUID NOT NULL,
    learner_id UUID NOT NULL,
    case_state TEXT NOT NULL CHECK (
        case_state IN ('OPEN', 'RESOLVED', 'CLOSED')
    ),
    note_body TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    closed_at TIMESTAMPTZ,
    expires_at TIMESTAMPTZ,
    PRIMARY KEY (tenant_id, ticket_id),
    FOREIGN KEY (tenant_id, learner_id)
      REFERENCES learner_profile(tenant_id, learner_id)
);

CREATE INDEX support_ticket_retention_idx
ON support_ticket (expires_at, tenant_id, ticket_id)
WHERE expires_at IS NOT NULL;
```

**`expires_at` là kết quả chính sách đã được tính đúng, không phải số ngày hardcode bừa bãi**. `NULL` chưa hẳn có nghĩa “giữ vô hạn”: có thể là ticket chưa đóng hoặc metadata cần xác minh; phải có quy tắc phát hiện hồ sơ thiếu retention.

**Lưu ý FK:** Ví dụ cho thấy quan hệ giữa ticket và profile. Khi xóa profile, ticket chưa hết nghĩa vụ giữ có thể khiến xóa thất bại — điều đó **có thể đúng**. Phải thiết kế cách tách định danh, lưu hồ sơ có căn cứ hoặc workflow nhiều bước, chứ không xóa ép FK hoặc dùng `CASCADE` không kiểm soát.

### 6.2. Policy catalogue không chứa nội dung PII

```sql
CREATE TABLE privacy_retention_policy (
    policy_id TEXT PRIMARY KEY,
    data_category TEXT NOT NULL,
    processing_purpose TEXT NOT NULL,
    start_event TEXT NOT NULL,
    retention_rule_ref TEXT NOT NULL,
    disposition_action TEXT NOT NULL CHECK (
      disposition_action IN (
        'DELETE', 'ANONYMIZE_AFTER_VALIDATION',
        'RESTRICT_AND_REVIEW'
      )
    ),
    legal_review_ref TEXT,
    owner_id TEXT NOT NULL,
    approval_state TEXT NOT NULL CHECK (
      approval_state IN (
        'DRAFT', 'UNDER_REVIEW', 'APPROVED', 'RETIRED'
      )
    ),
    policy_version TEXT NOT NULL,
    approved_at TIMESTAMPTZ,
    effective_from TIMESTAMPTZ,
    effective_until TIMESTAMPTZ
);
```

Không nên coi một row `APPROVED` là bằng chứng pháp luật đã được đáp ứng nếu người có quyền sửa policy không được giới hạn và không có dấu vết review.

### 6.3. Legal hold theo scope cụ thể

```sql
CREATE TABLE privacy_legal_hold (
    hold_id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    subject_ref UUID,
    data_category TEXT NOT NULL,
    case_reference TEXT NOT NULL,
    legal_review_ref TEXT NOT NULL,
    scope_description TEXT,
    active BOOLEAN NOT NULL DEFAULT TRUE,
    effective_from TIMESTAMPTZ NOT NULL,
    released_at TIMESTAMPTZ,
    next_review_at TIMESTAMPTZ
);

CREATE INDEX privacy_legal_hold_active_idx
ON privacy_legal_hold (
    tenant_id, subject_ref, data_category
) WHERE active;
```

Đây là metadata giả định; với case liên quan nhiều subject, resource hoặc record, nên có **bảng join scope riêng**. `subject_ref IS NULL` trong mẫu **không nên tự được hiểu là hold toàn bộ tenant**: nếu muốn hold cấp dataset/tenant phải có policy và validation riêng, tránh việc thiếu ID làm giữ mọi thứ.

### 6.4. Ledger và outbox cho công việc disposition

```sql
CREATE TABLE privacy_disposition_event (
    event_id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    record_type TEXT NOT NULL,
    record_reference UUID,
    policy_id TEXT NOT NULL,
    action_name TEXT NOT NULL,
    status TEXT NOT NULL CHECK (
      status IN (
        'PLANNED', 'LOCAL_DONE', 'PROPAGATING',
        'VERIFIED', 'FAILED', 'EXCEPTION_REVIEW'
      )
    ),
    reason_code TEXT,
    occurred_at TIMESTAMPTZ NOT NULL,
    verified_at TIMESTAMPTZ
);

CREATE TABLE privacy_cleanup_outbox (
    event_id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    record_type TEXT NOT NULL,
    record_reference UUID NOT NULL,
    operation TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    dispatched_at TIMESTAMPTZ,
    processing_attempts INTEGER NOT NULL DEFAULT 0
);
```

`record_reference` có thể vẫn là dữ liệu cá nhân khi liên kết được, nên **ledger/outbox cũng cần retention, phân quyền và thiết kế xóa/gỡ liên kết**. Trong hệ thống thật cần tránh khóa ngoại từ audit tồn tại vĩnh viễn tới một bản ghi lẽ ra đã bị xóa.

### 6.5. Sơ đồ dữ liệu và luồng chính sách

```mermaid
flowchart LR
    POLICY[Approved retention policy] --> CLOCK[Purpose-specific expiry calculation]
    CLOCK --> DB[(Operational DB)]
    HOLD[Scoped legal hold] -.-> CLOCK
    RIGHTS[Rights/request workflow] --> CLOCK
    DB --> JOB[Disposition worker]
    JOB --> LEDGER[(Minimal disposition ledger)]
    JOB --> OUTBOX[(Cleanup outbox)]
    OUTBOX --> CACHE[Cache / search]
    OUTBOX --> DW[Warehouse / downstream]
    OUTBOX --> VENDOR[Recipient / vendor]
    DB --> REPLICA[Read replica / CDC]
    DB --> BACKUP[Backup / PITR]
    BACKUP --> RESTORE[Restore + rights/policy replay]
    RESTORE --> JOB
```

## 7. Tính `expires_at` phải có logic theo purpose

Không nên ghi một “thời hạn mặc định” cho mọi bản ghi:

```sql
-- Phản ví dụ: cứ tạo record là giữ 365 ngày,
-- bất kể purpose hay luật.
INSERT INTO support_ticket (..., expires_at)
VALUES (..., CURRENT_TIMESTAMP + INTERVAL '365 days');
```

Một thiết kế phù hợp hơn:

1. Chỉ định rule được **duyệt cho loại dữ liệu và mục đích**.
2. Xác định **sự kiện làm bắt đầu clock**.
3. Tính thời điểm đến hạn theo quy tắc nghiệp vụ/pháp lý.
4. Ghi `retention_policy_id`, `policy_version` hoặc reference tương ứng.
5. Xử lý khi policy đổi, record đang mở hoặc có legal hold.
6. Có job phát hiện dữ liệu **không có expiry được xác định** khi lẽ ra phải có.

### 7.1. Ví dụ: đóng ticket mới kích hoạt mốc

```sql
-- :closed_at và :approved_retention_interval phải đến từ
-- backend và policy catalogue đã được xác minh.
UPDATE support_ticket
SET case_state = 'CLOSED',
    closed_at = :closed_at,
    expires_at = :closed_at + :approved_retention_interval
WHERE tenant_id = :trusted_tenant_id
  AND ticket_id = :authorized_ticket_id
  AND case_state IN ('OPEN', 'RESOLVED');
```

**Cảnh báo:** Truyền thẳng `INTERVAL` từ client là sai. Backend cần ánh xạ **policy ID cố định** thành giá trị đã duyệt, xử lý timezone, lịch tháng/năm và các trường hợp đặc biệt. PostgreSQL lưu `TIMESTAMPTZ` theo instant; timestamp hiển thị tùy session timezone. Với retention theo ngày địa phương hoặc ngày làm việc, cần quy tắc rõ để tránh lệch lịch.

### 7.2. Thời gian calendar và duration không đồng nghĩa

“12 tháng từ khi đóng” có thể không giống “365 ngày từ khi đóng” khi qua năm nhuận hoặc cần tính theo ngày lịch tại một múi giờ. “Sau khi kết thúc hợp đồng” cũng không đồng nghĩa “sau ngày tạo tài khoản”.

Nếu deadline dựa trên điều luật, phải xác minh **cách tính thời hạn và ngày bắt đầu**. Database chỉ thi hành giá trị đã được quyết định đúng, không tự suy luật từ `INTERVAL`.

## 8. Tối thiểu hóa dữ liệu ngay ở schema, query và response

### 8.1. Đừng lưu trường “phòng khi sau này cần”

Anti-pattern:

```sql
CREATE TABLE learner_profile_everything (
    learner_id UUID,
    email TEXT,
    phone TEXT,
    birth_date DATE,
    identity_document TEXT,
    location_history JSONB,
    health_notes TEXT,
    all_clicks JSONB
);
```

Một bảng “everything” gộp các mục đích có thời hạn, quyền và rủi ro khác nhau. Một thay đổi `SELECT *` dễ kéo theo nhiều trường không cần.

### 8.2. Phân tách theo quyền/mục đích hợp lý

- Hồ sơ tài khoản và preference có scope khác ticket hỗ trợ.
- Chứng từ cần nghĩa vụ riêng không nằm trong cùng `DELETE CASCADE` với dữ liệu marketing.
- Dữ liệu nhạy cảm có thể được tách schema/bảng, field-level encryption và quyền riêng nếu thật sự cần.
- Analytics ưu tiên view/aggregate; không tự đọc toàn bộ PII source.
- Metadata phục vụ job nên là reference tối thiểu, không copy nguyên payload.
- Truy vấn trả **DTO/projection**, không serialize entity chứa mọi field.

Ví dụ:

```sql
SELECT lesson_id, completion_status
FROM learner_progress
WHERE tenant_id = :trusted_tenant
  AND learner_id = :authenticated_learner
  AND lesson_id = :authorized_lesson;
```

Dù có filter đúng, vẫn cần kiểm tra **quyền object, purpose và tenant** ở service hoặc các lớp thích hợp. Một query scoped không tự đáp ứng mọi nghĩa vụ.

### 8.3. Index có thể mang dữ liệu cá nhân

Một index trên `email` hoặc `support_note` có thể chứa các giá trị có khả năng định danh. Search index và materialized view cũng chứa bản sao dữ liệu. **Không coi chỉ có bảng gốc là nơi duy nhất cần quản lý.**

Đặc biệt cẩn thận với:

- Full-text index và search engine bên ngoài.
- GIN index trên JSONB chứa dữ liệu người dùng.
- Logs của slow query có literal PII.
- Materialized views hoặc CDC consumers giữ dữ liệu sau khi bảng nguồn đã xóa.
- Temporary tables, database dumps và notebook query results.

## 9. Access control, tenant isolation và nguyên tắc ít quyền

Dữ liệu có thời hạn đúng vẫn có thể bị truy cập sai trong thời gian giữ. Cần:

- Danh tính mạnh cho người và service account.
- RBAC theo chức năng; ABAC/ReBAC theo ticket, lớp học, tenant và quan hệ hiện hành.
- **Object-level authorization** tránh IDOR/BOLA: chỉ xem bản ghi thuộc phạm vi.
- **Field-level restriction** cho thông tin nhạy cảm; export là operation riêng.
- Database roles theo service, không cho runtime dùng superuser.
- Query parameterization chống SQL injection.
- Kênh truy cập nội bộ/vender JIT, audit và thu hồi khi hết nhiệm vụ.
- Bảo vệ dữ liệu trong logs, monitoring, backup và staging, không chỉ production UI.

### 9.1. PostgreSQL Row-Level Security (RLS) minh họa

```sql
ALTER TABLE support_ticket ENABLE ROW LEVEL SECURITY;
ALTER TABLE support_ticket FORCE ROW LEVEL SECURITY;

CREATE POLICY support_ticket_tenant_policy
ON support_ticket FOR SELECT
USING (
    tenant_id = NULLIF(
      current_setting('app.tenant_id', true), ''
    )::uuid
);
```

**Giới hạn quan trọng:**

- `app.tenant_id` là session setting; **không phải bằng chứng xác thực tenant**. Chỉ đặt từ principal/membership tin cậy trong transaction.
- Với connection pool phải tránh rò context sang request kế tiếp; dùng transaction-local setting và kiểm thử.
- Superuser và role `BYPASSRLS` có thể bỏ qua RLS. `FORCE ROW LEVEL SECURITY` không giải quyết tất cả role đặc quyền.
- RLS theo tenant **không thay** quyền ticket, mục đích và field; một Support Agent trong cùng tenant vẫn không tự có quyền mọi ticket.
- Đánh giá mọi operation `SELECT/INSERT/UPDATE/DELETE` theo policy thích hợp; query mà delete worker dùng có thể có role khác nhưng phải được kiểm soát.

### 9.2. Hạn quyền đối với thao tác bulk và retention jobs

Retention worker cần **đọc scope tối thiểu và xóa những dữ liệu đến hạn**, không tự cần export toàn bộ plaintext. Hạn quyền `DELETE` theo bảng, mục đích, tenant và run identity; giám sát thay đổi role và bất thường.

Không dùng chung tài khoản `postgres` với app và migration hoặc lệnh xóa thủ công của nhà phát triển.

## 10. Encryption trong database: bảo vệ truy cập, không thay retention

### 10.1. Các lớp khác nhau

| Lớp | Giúp gì? | Không tự giải quyết |
| --- | --- | --- |
| TLS/mTLS | Bảo vệ dữ liệu khi truyền | SQL/query sai quyền |
| Disk/TDE/volume encryption | Giảm rủi ro mất vật lý/ảnh đĩa | User/app có quyền đọc plaintext |
| DB column/field encryption | Giảm tiết lộ với một số đối tượng | App nắm khóa, rò qua cache/log |
| Application-side envelope encryption | Phân tách quyền dữ liệu/khóa có thể hiệu quả | KMS policy sai, importer đọc plaintext |
| HSM/KMS, rotation/audit | Quản trị khóa và kiểm toán | Giữ dữ liệu quá hạn, mục đích sai |
| Hash mật khẩu đúng chuẩn | Không lưu mật khẩu gốc; bảo vệ xác thực | Không dùng hash thường cho email và gọi anonymous |

Encryption **không xóa nghĩa vụ giới hạn mục đích, xóa hoặc thực thi quyền**. Một record mã hóa còn tồn tại và có thể giải mã vẫn cần chính sách lưu giữ.

### 10.2. Cryptographic erasure là một chiến lược có điều kiện

“Hủy khóa để dữ liệu không thể giải mã” có thể hữu ích khi:

- Dữ liệu được mã hóa riêng đúng phạm vi.
- Không có bản plaintext, key backup hoặc đường khôi phục khóa ngoài kiểm soát.
- Xóa khóa không ảnh hưởng dữ liệu khác cần giữ.
- Có cơ chế chứng minh hủy khóa và xử lý bản sao.
- Phương án được đánh giá phù hợp với nghĩa vụ lưu/xóa theo luật và rủi ro.

Nếu toàn database dùng **một khóa chung**, hủy khóa để xóa một hồ sơ sẽ phá hủy dữ liệu của người khác — không phù hợp. Nếu vendor có bản plaintext trong log, hủy khóa tại DB cũng không xóa bản sao đó.

## 11. Deletion semantics: hard delete, soft delete, anonymize

| Cách xử lý | Hành động | Phù hợp khi | Rủi ro/giới hạn |
| --- | --- | --- | --- |
| **Hard delete** | Xóa row logic khỏi bảng | Dữ liệu hết hạn và không còn hold | WAL, MVCC, replicas, backup và bản sao vẫn cần quản trị |
| **Soft delete** | Đánh dấu `deleted_at` hoặc status | Cần workflow phục hồi ngắn hạn/giới hạn quyền | Dữ liệu vẫn còn và có thể truy xuất; không mặc nhiên là “đã xóa” |
| **Anonymization** | Biến đổi không thể gắn với cá nhân theo tiêu chí áp dụng | Chỉ cần số liệu phi cá nhân dài hạn | Khả năng tái nhận diện phụ thuộc bối cảnh; hash/UUID chưa đủ |
| **Pseudonymization** | Thay định danh bằng reference còn liên kết được | Giảm rủi ro truy cập hoặc chia sẻ | Vẫn có thể là dữ liệu cá nhân, vẫn cần thời hạn |
| **Cryptographic erasure** | Hủy khả năng giải mã qua khóa | Mô hình khóa tách biệt và kiểm chứng phù hợp | Bản sao plaintext, key backup, dữ liệu khác |
| **Restricted retention** | Giữ trong scope hẹp vì nghĩa vụ/hold | Khi phải giữ một phần theo điều kiện áp dụng | Không cho dùng tiếp cho purpose khác |

### 11.1. Soft delete là bước chuyển, không phải đích mặc định

```sql
ALTER TABLE learner_profile
ADD COLUMN deleted_at TIMESTAMPTZ;
```

Thêm cột **không tự xóa dữ liệu**. Nếu vẫn có quyền `SELECT`, backup, index, analytics hoặc AI jobs đọc row, dữ liệu còn tồn tại và có thể xử lý.

Một thiết kế soft-delete có trách nhiệm cần:

- Phân biệt trạng thái sản phẩm với trạng thái retention.
- Chặn dùng dữ liệu cho các purpose không còn điều kiện.
- Có hạn/trigger hard-delete hoặc disposition phù hợp.
- Bảo đảm query không vô tình trả các row bị đánh dấu.
- Giới hạn nhân viên/worker có thể hồi sinh dữ liệu.
- Kiểm tra backfill, cache, search và backup.

### 11.2. PostgreSQL MVCC: `DELETE` không là “xóa ngay mọi byte”

Với PostgreSQL, `DELETE` làm row không còn hiển thị cho transaction mới theo quy tắc MVCC khi commit, nhưng các phiên bản tuple/dead tuples, WAL, replicas, backups và snapshot có thể giữ dữ liệu hoặc vết dữ liệu trong khoảng thời gian khác nhau. `VACUUM` giúp thu hồi không gian có thể tái sử dụng, **không phải chứng thư xóa an toàn tức thời mọi byte**.

Vì vậy thông điệp đúng là:

> “Bản ghi đã được xóa logic khỏi database nguồn và các công việc xử lý bản sao đang được theo dõi.”

Không tuyên bố “đã biến mất khỏi mọi phương tiện lưu trữ ngay lập tức” chỉ sau một câu SQL `DELETE`.

## 12. Thiết kế `DELETE` có điều kiện: không xóa nhầm record held

Ví dụ batch xóa ticket đã hết hạn theo chính sách mẫu, không có hold có hiệu lực cho đúng subject/category. Đoạn SQL cố tình chọn row **đã đóng**, có expiry, và dùng `SKIP LOCKED` để hỗ trợ nhiều worker. Đây là demo kỹ thuật, không phải quyết định hợp pháp về dữ liệu.

```sql
BEGIN;

WITH due AS (
    SELECT t.tenant_id, t.ticket_id
    FROM support_ticket AS t
    WHERE t.case_state = 'CLOSED'
      AND t.expires_at IS NOT NULL
      AND t.expires_at <= CURRENT_TIMESTAMP
      AND NOT EXISTS (
          SELECT 1
          FROM privacy_legal_hold AS h
          WHERE h.active = TRUE
            AND h.tenant_id = t.tenant_id
            AND h.subject_ref = t.learner_id
            AND h.data_category = 'SUPPORT_TICKET'
      )
    ORDER BY t.expires_at, t.ticket_id
    LIMIT 100
    FOR UPDATE OF t SKIP LOCKED
)
DELETE FROM support_ticket AS target
USING due
WHERE target.tenant_id = due.tenant_id
  AND target.ticket_id = due.ticket_id
RETURNING target.tenant_id, target.ticket_id;

COMMIT;
```

**Điểm cần hiểu trước khi dùng production:**

- Câu lệnh dùng `NOT EXISTS` chỉ kiểm tra **một dạng hold đúng subject/category**. Nếu có hold theo ticket, case, tenant hoặc dataset, phải mở rộng policy/joins chính xác; không tự xem `NULL` là hold toàn cục.
- Cần cơ chế **đồng bộ tạo hold và xóa**. Nếu hold được tạo sau khi job check mà trước khi xóa, race condition có thể khiến xóa trái yêu cầu. Trong hệ thống thực phải có khóa hoặc serialization/guard ở lớp governance để giải quyết.
- `FOR UPDATE SKIP LOCKED` không thay việc phân quyền và không tự bảo đảm fairness giữa nhiều job.
- `LIMIT 100` chỉ là batch size minh họa, không phải SLA.
- Xem hành vi `ON DELETE` của foreign keys, triggers, history/audit và outbox; tuyệt đối không dùng `CASCADE` để “vượt lỗi”.
- Row trả từ `RETURNING` có ID có thể là dữ liệu cá nhân; đừng in vào log công khai. Nếu cần gửi cleanup event, tạo **transactional outbox** an toàn trong cùng transaction.
- Xóa cần **policy approved** và có thể cần xác minh purpose/tenant, không chỉ `expires_at` do client tự đặt.
- Một `DELETE` thành công chưa chứng minh những bản sao ngoài bảng đã được xử lý.

### 12.1. Chạy thử bằng truy vấn đếm, không dump PII

```sql
SELECT COUNT(*) AS due_ticket_count
FROM support_ticket AS t
WHERE t.case_state = 'CLOSED'
  AND t.expires_at IS NOT NULL
  AND t.expires_at <= CURRENT_TIMESTAMP;
```

Số đếm trên **chưa loại hold**, nên chỉ hữu ích như tín hiệu sơ bộ chứ không phải số phải xóa. Với dashboard, ưu tiên thống kê theo purpose và độ trễ; tránh xuất cả danh sách tên/email chỉ để “kiểm tra retention”.

## 13. Referential integrity và `ON DELETE CASCADE`: dùng có chủ đích

Giả sử:

```text
learner_profile
  ├── learning_progress
  ├── assessment_answer
  ├── support_ticket
  ├── financial_receipt
  └── consent_evidence
```

Một lệnh `DELETE FROM learner_profile WHERE learner_id=?` có thể:

- Bị chặn bởi foreign key.
- Kéo theo nhiều bảng nếu `ON DELETE CASCADE` được cấu hình.
- Để lại bản ghi orphan nếu bỏ constraint sai cách.
- Không tác động tới search/cache/warehouse/vendor ở ngoài database.

### 13.1. Không cascade theo cây object nếu retention khác nhau

`financial_receipt` có thể cần giữ độc lập theo nghĩa vụ; `support_ticket` có thời hạn riêng; `consent_evidence` có mục đích chứng minh riêng. Một cascade xóa mọi thứ theo account closure có thể phá hủy dữ liệu phải lưu hoặc bằng chứng cần thiết.

Các phương án cần review:

1. Tách **thông tin định danh trực tiếp** khỏi bản ghi cần giữ.
2. Chỉ giữ những trường cần cho mục đích lưu độc lập.
3. Dùng surrogate key/mapping được quản trị và khi hết hạn xóa mapping thích hợp.
4. Cho phép foreign key `SET NULL` chỉ khi đáp ứng semantics nghiệp vụ và không mất tính toàn vẹn.
5. Xây workflow xóa theo thứ tự phụ thuộc với kiểm thử.
6. Có policy cụ thể cho bảng history, shadow, audit và attachments.
7. Nếu dữ liệu vẫn nhận diện gián tiếp thì vẫn được quản trị là dữ liệu cá nhân.

### 13.2. Không tạo `orphan` để giả vờ dữ liệu đã ẩn danh

Xóa `learner_id` nhưng giữ `course_id + timestamp + rare_score` có thể còn cho phép suy ra học viên, đặc biệt lớp chỉ có một người. Cần đánh giá **khả năng tái nhận diện bằng dữ liệu phụ** ở nơi xử lý tiếp.

### 13.3. Tenant key là một phần của correctness

Trong hệ thống đa tenant, khóa ngoại `(tenant_id, learner_id)` và filter `tenant_id` giúp tránh xóa nhầm bản ghi có cùng ID hoặc logic sai. Không coi UUID khó đoán là quyền truy cập hoặc đủ chống cross-tenant deletion.

## 14. Partitioning và cơ chế TTL: công cụ tăng hiệu suất, không tự quyết thời hạn

Với bảng event rất lớn, xóa từng row có thể gây áp lực lên index, WAL, autovacuum, I/O và replication lag. **Partitioning** theo thời gian có thể giúp quản lý một tập dữ liệu hết hạn cùng lúc, nhưng chỉ nếu **mọi row trong partition thực sự có cùng điều kiện disposition** và không có hold/ngoại lệ phải giữ.

### 14.1. Ví dụ partition theo `expires_at`, không theo ngày tạo

```sql
CREATE TABLE privacy_event (
    event_id UUID NOT NULL,
    tenant_id UUID NOT NULL,
    subject_ref UUID,
    event_type TEXT NOT NULL,
    event_metadata JSONB,
    expires_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (event_id, expires_at)
) PARTITION BY RANGE (expires_at);

CREATE TABLE privacy_event_2026_12
PARTITION OF privacy_event
FOR VALUES FROM (
    '2026-12-01 00:00:00+00'
) TO (
    '2027-01-01 00:00:00+00'
);
```

**Điều cần hiểu:**

- Partition này chứa những sự kiện có `expires_at` trong tháng 12/2026, **không nhất thiết các event phát sinh trong tháng 12**.
- Ranh giới dùng `TIMESTAMPTZ`; so sánh theo thời điểm thực, cần xác định cách tính retention đúng từ policy.
- Với PostgreSQL partitioned table, ràng buộc unique/primary key phải phù hợp khóa phân vùng; ví dụ dùng `(event_id, expires_at)` theo cấu trúc mẫu, không chứng minh đây là khóa nghiệp vụ tốt nhất.
- Khi thay đổi expiry, database có thể phải di chuyển row giữa partitions; cần đánh giá hiệu năng, logic và constraints.
- Chưa có partition cho các mốc khác sẽ khiến `INSERT` ngoài range không thành công trừ khi có default partition; phải có kế hoạch tạo partitions.
- Metadata JSONB có thể chứa PII, nên cần schema/field contract và kiểm soát quyền, không coi bảng event là vô hại.

### 14.2. Có nên `DROP` partition đã hết hạn?

Chỉ khi đã chứng minh **không còn row nào cần giữ vì pháp luật, hold hoặc activity khác** và việc drop phù hợp với phương án disposition được duyệt.

Các bước kiểm tra:

1. Đúng policy version và khoảng expiry của partition?
2. Có legal hold/case exception hoặc pending DSAR không?
3. Có row expiry bị sửa sai/không được tính từ đúng event không?
4. Có ràng buộc tham chiếu hay dữ liệu cần di chuyển sang nơi được quản trị không?
5. Đã có phương án đối soát các downstream copies, replicas, backups chưa?
6. Có khả năng rollback/khôi phục trong phạm vi được phép và bảo vệ dữ liệu?
7. Có owner/phê duyệt và evidence trước/sau thao tác?
8. Có kiểm tra tác động tới replication, đọc truy vấn, bảo trì và giám sát không?

**Không chạy tự động** `DROP TABLE privacy_event_2026_12` chỉ vì máy chủ bước sang tháng 01/2027. Ví dụ này đặc biệt quan trọng khi retention có ngoại lệ hoặc legal hold; có thể cần **tách row held ra không gian được bảo vệ** theo quy trình hợp pháp trước khi drop, hoặc dùng row-level deletion.

### 14.3. TTL ở database không đồng nghĩa xóa ngay

Một số database hỗ trợ TTL native hoặc TTL index; nhưng cách thực thi có thể:

- Xóa bất đồng bộ thay vì đúng giây hết hạn.
- Tạo tombstone trước khi reclaim storage.
- Ảnh hưởng replicas, snapshots và backups theo vòng đời riêng.
- Có giới hạn độ chính xác, index, loại field, hiệu suất và batch.
- Không tự xét legal hold hoặc quyền xóa của chủ thể.

Cần đọc tài liệu/version của **hệ quản trị đang dùng**; không coi `TTL=30d` là chứng minh mọi bản sao không còn tồn tại sau đúng 30 ngày. Đặt **alert về deletion lag** và kiểm thử restore.

## 15. Database khác nhau cần chiến lược riêng

Bài dùng PostgreSQL làm ví dụ, nhưng hệ thống thật có thể gồm nhiều loại database.

| Hệ thống | Rủi ro retention điển hình | Kiểm soát cần thiết |
| --- | --- | --- |
| **Relational DB** | FK, lịch sử, soft delete, MVCC, WAL, replicas | Query có scope, transaction, index, cascade review |
| **Document DB** | Một document chứa nhiều purpose; TTL chưa xét ngoại lệ | Thiết kế document/field và TTL/hold phù hợp |
| **Key–value / cache** | Key còn sống sau DB delete; TTL bị reset | Namespaced keys, TTL, invalidate theo subject |
| **Search engine** | Index và snapshot có bản sao field nhạy cảm | Reindex/delete request, version, snapshot lifecycle |
| **Graph DB** | Cạnh quan hệ vẫn gợi ý danh tính sau xóa node | Remove/anonymize relation đúng scope |
| **Time-series DB** | Event thô nhiều, retention dài, tag định danh | Partition/rollup, giảm tag, TTL, logs |
| **Data warehouse/lake** | Bản sao raw/curated, snapshot/table versions | Lineage, policy per layer, delete/compaction đúng engine |
| **Data science notebook** | Extract tạm trên workstation | Owner, access, expiry, không copy production tự do |
| **Object storage** | File PDF/ảnh gắn với row DB; versioning | Lifecycle cho từng object/version và links |
| **Backup system** | Snapshot lịch sử có dữ liệu đã xóa | Backup retention, restore replay, quyền truy cập |

Không nên chỉ đánh dấu `user_deleted=true` ở app DB trong khi vector store, analytics warehouse và index tiếp tục trả dữ liệu định danh từ cùng chủ thể.

### 15.1. Đồng bộ ý nghĩa từ dữ liệu nguồn

Mỗi downstream nên biết:

- **Source of truth** và dataset owner.
- Purpose đã được duyệt; field được phép.
- Record/reference mapping và tenant.
- Cách nhận event cập nhật, sửa, xóa hoặc hạn chế.
- Chính sách retention riêng/quan hệ với source.
- Cách báo thành công, thất bại và xử lý offline.
- Nguồn audit và phương pháp đối soát.

Nếu consumer không thể nhận và áp dụng sự kiện xóa, việc cấp quyền đồng bộ thêm dữ liệu cá nhân cần được **đánh giá lại**.

## 16. CDC, event sourcing, materialized views và search indexes

### 16.1. Change Data Capture (CDC) có thể tạo bản sao mới

Một sự kiện `DELETE` trên database nguồn thường có ảnh hưởng qua replication/CDC, nhưng downstream không nhất thiết đã xóa ngay dữ liệu:

```text
PostgreSQL source
  ├── WAL / physical read replica
  ├── logical CDC connector
  │    ├── Event bus
  │    ├── Search index
  │    ├── Analytics warehouse
  │    └── Materialized view / BI
  └── Backup / PITR
```

Một số pipeline đọc **tombstone** và xóa bản ghi đích; số khác tạo lịch sử dài hạn cho phép truy ngược. Không giả định behavior chung. Phải định nghĩa **schema event, consumer contract, quyền, retention và verification**.

### 16.2. Event sourcing không miễn deletion

Event sourcing có thể lưu lịch sử bất biến phục vụ tái dựng trạng thái. Nếu event mang PII thô, một yêu cầu xóa hoặc kết thúc purpose đặt ra bài toán phức tạp:

- Dữ liệu định danh có thể được tách khỏi event stream bằng reference có hạn.
- Event payload cần tối thiểu, tránh viết toàn bộ hồ sơ vào mỗi event.
- Có thể cần thiết kế encryption/key boundary theo dataset.
- Một số event phải giữ theo nghĩa vụ khác, nhưng phải giới hạn dùng tiếp.
- Replay không được tái tạo quyền, lựa chọn hoặc dữ liệu đã được disposition hợp lệ.

“Immutable” là tính chất kiến trúc, **không tự xóa nghĩa vụ dữ liệu cá nhân**. Thiết kế phải dự kiến nhu cầu xóa/giới hạn trước khi thu thập.

### 16.3. Materialized view, cached report và index

Khi xóa một row source:

- Materialized view có thể chưa được refresh.
- Search index có thể vẫn trả hit cũ.
- Cache/CDN có thể giữ response đã tạo.
- BI extract được tải có thể vẫn tồn tại.
- Backfill từ raw dataset cũ có thể tạo lại bản ghi.

Cần event/disposition workflow tới **từng nơi thực tế có dữ liệu**, với bằng chứng cập nhật/xóa hoặc hạn chế và chính sách hợp đồng tương ứng.

## 17. Transactional outbox để tránh “DB xóa rồi event không gửi”

Một anti-pattern:

```text
1. DELETE khỏi database
2. Gửi event tới message broker
3. Gửi xong thì báo success
```

Nếu chương trình crash giữa bước 1 và 2, database đã xóa nhưng search/warehouse không biết. Nếu gửi broker trước khi commit xóa, consumer có thể nhận event nhưng DB rollback.

### 17.1. Cùng transaction ghi thay đổi và outbox

Trong một transaction:

1. Chọn đúng bản ghi đến hạn đã kiểm tra hold.
2. Thực hiện disposition nguồn.
3. Ghi outbox cho từng hệ thống liên quan, hoặc một logical event có consumer mapping.
4. Commit **cả hai**.
5. Outbox publisher bất đồng bộ gửi event với **at-least-once semantics** hoặc mô hình thực tế tương ứng.
6. Consumer xử lý **idempotent**, có retry/backoff và trạng thái xác minh.
7. Chỉ đánh dấu complete khi đạt điều kiện kiểm chứng được xác định.

```mermaid
sequenceDiagram
    participant Job as Retention Worker
    participant DB as Operational DB
    participant Out as Transactional Outbox
    participant Bus as Broker
    participant Search as Search/Cache
    participant DW as Analytics
    participant Verify as Disposition Tracker
    Job->>DB: Check scope, expiry, hold; DELETE
    Job->>Out: INSERT cleanup event cùng transaction
    DB-->>Job: COMMIT thành công
    Out->>Bus: Publish idempotent event
    Bus->>Search: Remove/restrict theo resource
    Bus->>DW: Remove/recompute theo dataset
    Search-->>Verify: Consumer result + evidence
    DW-->>Verify: Consumer result + evidence
    Verify-->>Job: Verified / Partial / Retry
```

**Giới hạn:** Một local DB transaction không làm message broker và vendor thành một transaction phân tán atomic. Outbox giúp tránh mất event giữa DB commit và publish, nhưng phải xử lý duplicate, consumer downtime, ordering, DLQ, poison messages, quyền và bảo vệ event.

### 17.2. Không phát full PII trong cleanup events

Một event có thể chỉ cần:

```json
{
  "eventId": "event-ref-001",
  "tenantReference": "tenant-ref",
  "dataset": "SUPPORT_TICKET",
  "recordReference": "ticket-ref",
  "operation": "DELETE_OR_RESTRICT",
  "policyReference": "approved-policy-ref"
}
```

Reference vẫn có thể là dữ liệu cá nhân khi liên kết được. Hạn chế event retention, group consumers, quyền đọc và việc forward tới vendor. Khi consumer chỉ cần ID, đừng gửi full `support_note` trong event xóa.

### 17.3. Thứ tự và race giữa write và delete

Nếu downstream nhận `DELETE` rồi một event `UPDATE` cũ tới sau, nó có thể **hồi sinh dữ liệu**. Cần:

- Sequence/version per resource hoặc tombstone có phiên bản.
- Consumer bỏ qua update cũ sau deletion marker phù hợp.
- Chính sách cho create lại resource mới theo mục đích hợp lệ, không nhầm với hồi sinh record cũ.
- Replay test, out-of-order test và khôi phục từ snapshot.
- TTL cho tombstone/metadata phù hợp để tránh giữ ID vĩnh viễn.

Không dùng timestamp client không đáng tin làm thứ tự quyền cuối cùng.

## 18. Backup, snapshot, WAL và khả năng phục hồi

Backup cần cho tính sẵn sàng và an toàn hệ thống, nhưng nó chứa những dữ liệu ở **trạng thái tại thời điểm chụp**. Một bản ghi bị xóa logic hôm nay có thể vẫn nằm trong bản backup tuần trước.

### 18.1. Tách ba câu hỏi

1. **Live database:** bản ghi còn được truy cập qua query/API không?
2. **Backup:** bản snapshot có còn chứa dữ liệu và ai có thể giải mã/khôi phục?
3. **Restore:** nếu khôi phục snapshot cũ, hệ thống làm gì để không tái sử dụng dữ liệu đã hết hạn/xóa hợp lệ?

Không thể trả lời cả ba bằng một `DELETE` hoặc một lần `VACUUM`.

### 18.2. Kiểm soát backup retention

- Xác định purpose của backup/DR, thời hạn và nghĩa vụ riêng.
- Giảm số bản sao và vùng lưu không cần thiết.
- Mã hóa, kiểm soát khóa, tách quyền backup/restore khỏi quyền đọc plaintext nếu có thể.
- Quản lý version/snapshot/WAL theo vòng đời thích hợp.
- Không để backup xuất hiện trong môi trường phát triển hoặc máy cá nhân trái phạm vi.
- Kiểm tra quyền cấp cho cloud support, vendor/subprocessor.
- Lưu bằng chứng xóa hết hạn hoặc hủy bản snapshot theo chính sách, không chỉ click một nút.
- Có phương án phục hồi đáp ứng nhu cầu vận hành **mà không bỏ qua quyền dữ liệu**.
- Không tự hứa xóa tức thời từng record khỏi mọi bản backup nếu giải pháp không hỗ trợ; đánh giá biện pháp bảo vệ và nghĩa vụ pháp lý thật.

### 18.3. Restore reconciliation: bước không được quên

```mermaid
flowchart TD
    RESTORE[Restore snapshot theo BCP] --> QUARANTINE[Chặn egress/worker rủi ro trước traffic]
    QUARANTINE --> REPLAY[Reapply decisions sau snapshot]
    REPLAY --> RIGHTS[Quyền xóa/hạn chế/withdrawal]
    REPLAY --> POLICY[Retention & legal hold current state]
    REPLAY --> ACCESS[Token, roles, vendor/recipient suspension]
    RIGHTS --> VERIFY[Reconcile source + downstream]
    POLICY --> VERIFY
    ACCESS --> VERIFY
    VERIFY --> CHECK{Dữ liệu/quyền và luồng đã đúng?}
    CHECK -->|Không| FIX[Khắc phục và thử lại]
    FIX --> VERIFY
    CHECK -->|Có| RESUME[Resume có phê duyệt, giám sát]
```

Ví dụ: ngày 10 học viên rút đồng ý bản tin, ngày 11 dữ liệu preference được cập nhật, ngày 12 server khôi phục snapshot ngày 9. Nếu không replay quyết định mới nhất, worker có thể đọc preference cũ và gửi email ngoài điều kiện.

**Restore tốt là khôi phục tính toàn vẹn và chính sách hiện hành, không chỉ làm cho database online trở lại.**

## 19. DSAR: yêu cầu xóa, sửa, truy cập và hạn chế trong database

Dữ liệu cá nhân có thể phải được xử lý theo quyền của chủ thể trong phạm vi luật áp dụng. Không mặc định mọi yêu cầu đều đòi xóa toàn bộ ngay; cần **xác minh danh tính tương xứng, phân loại quyền, purpose, ngoại lệ và phạm vi**.

### 19.1. Luồng yêu cầu xóa

```text
RECEIVED
 → IDENTITY_VERIFIED
 → DATASETS_AND_PURPOSES_SCOPED
 → EXCEPTIONS_REVIEWED
 → SOURCE_DISPOSITION
 → DOWNSTREAM_PROPAGATION
 → VENDOR_ACKNOWLEDGED / PENDING
 → VERIFIED / PARTIAL / EXCEPTION
 → SUBJECT_RESPONSE_FINALIZED
```

- `IDENTITY_VERIFIED`: xác minh phù hợp, không thu thêm giấy tờ không cần.
- `DATASETS_AND_PURPOSES_SCOPED`: tìm dữ liệu trong nhiều hệ thống, không chỉ `learner_profile`.
- `EXCEPTIONS_REVIEWED`: xác định nghĩa vụ giữ từng loại dữ liệu, không gắn `hold_all=true`.
- `SOURCE_DISPOSITION`: xóa hoặc hạn chế đúng scope.
- `DOWNSTREAM_PROPAGATION`: gửi lệnh tới index, warehouse, cache, vendor; theo dõi kết quả.
- `VENDOR_ACKNOWLEDGED`: đã nhận yêu cầu, **chưa chắc đã xóa**.
- `VERIFIED`: có bằng chứng theo khả năng và phạm vi thực tế.
- `PARTIAL/EXCEPTION`: còn phần xử lý, nghĩa vụ hoặc giới hạn có owner.

### 19.2. Một record phục vụ nhiều mục đích

Ví dụ người học rút lựa chọn marketing nhưng tài khoản vẫn hoạt động:

- **Không được dùng email cho marketing khi điều kiện tương ứng không còn**.
- Không tự xóa email khỏi identity database nếu email vẫn cần cho một purpose hợp lệ độc lập.
- Dữ liệu marketing phụ, segmentation và recipient copies phải được xem xét/xóa/hạn chế theo phạm vi.
- Preference/withdrawal evidence có vòng đời riêng phù hợp cho chứng minh điều kiện.
- Queue retry bản tin phải kiểm tra lại trạng thái tại send-time.

Ngược lại, đóng tài khoản không tự chứng minh được phép xóa chứng từ có nghĩa vụ lưu hoặc vẫn được gửi thông báo tiếp thị.

### 19.3. Đừng trả lời hoàn thành khi chỉ mới xếp job

`job_id` hoặc `status=QUEUED` không chứng minh dữ liệu đã được xóa. Nên trả lời người dùng **đúng tình trạng xử lý theo quy định áp dụng**, ghi rõ điều kiện/ngoại lệ đã xác minh và không bịa thời hạn cho tất cả trường hợp.

## 20. Java 17 / Spring Boot: bộ ra quyết định retention theo từng bản ghi

Các ví dụ là **lát cắt mã minh họa**: class, repository, scheduler, cấu hình Spring và hạ tầng thực phải được triển khai. Chính sách/thời hạn cần có approval độc lập, không lấy quyết định của code làm căn cứ luật.

### 20.1. Mô hình tính trạng thái

```java
import java.time.Instant;

public enum DispositionDecision {
    DELETE_DUE,
    KEEP_NOT_DUE,
    KEEP_ACTIVE_TASK,
    KEEP_LEGAL_HOLD,
    REVIEW_MISSING_EXPIRY
}

public record RetentionCandidate(
    Instant expiresAt,
    boolean taskClosed,
    boolean legalHoldActive
) {}

public final class RetentionDecisionService {

    public DispositionDecision evaluate(
            RetentionCandidate candidate,
            Instant now) {

        if (candidate == null || now == null) {
            throw new IllegalArgumentException(
                "Candidate and time are required");
        }
        if (candidate.legalHoldActive()) {
            return DispositionDecision.KEEP_LEGAL_HOLD;
        }
        if (!candidate.taskClosed()) {
            return DispositionDecision.KEEP_ACTIVE_TASK;
        }
        if (candidate.expiresAt() == null) {
            return DispositionDecision.REVIEW_MISSING_EXPIRY;
        }
        if (candidate.expiresAt().isAfter(now)) {
            return DispositionDecision.KEEP_NOT_DUE;
        }
        return DispositionDecision.DELETE_DUE;
    }
}
```

**Không coi boolean `legalHoldActive` do client gửi là tin cậy.** Trong production phải kiểm tra trạng thái hold theo resource/case/subject và thời điểm, cùng chính sách data category, legal review, quyền và hệ thống source.

Logic `!expiresAt.isAfter(now)` minh họa expiry inclusive, không tự áp một diễn giải pháp lý thời hạn cho mọi dataset.

### 20.2. Unit test ở đúng ranh giới

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.time.Instant;
import org.junit.jupiter.api.Test;

class RetentionDecisionServiceTest {

    private final RetentionDecisionService service =
        new RetentionDecisionService();

    private final Instant now =
        Instant.parse("2026-12-01T00:00:00Z");

    @Test
    void deletesOnlyWhenClosedAndDueWithoutHold() {
        var c = new RetentionCandidate(now, true, false);

        assertEquals(
            DispositionDecision.DELETE_DUE,
            service.evaluate(c, now));
    }

    @Test
    void holdPreventsDispositionEvenWhenExpired() {
        var c = new RetentionCandidate(
            now.minusSeconds(60), true, true);

        assertEquals(
            DispositionDecision.KEEP_LEGAL_HOLD,
            service.evaluate(c, now));
    }

    @Test
    void openTaskDoesNotGetDeleted() {
        var c = new RetentionCandidate(
            now.minusSeconds(60), false, false);

        assertEquals(
            DispositionDecision.KEEP_ACTIVE_TASK,
            service.evaluate(c, now));
    }

    @Test
    void missingExpiryRequiresReview() {
        var c = new RetentionCandidate(null, true, false);

        assertEquals(
            DispositionDecision.REVIEW_MISSING_EXPIRY,
            service.evaluate(c, now));
    }

    @Test
    void futureExpiryIsKept() {
        var c = new RetentionCandidate(
            now.plusSeconds(1), true, false);

        assertEquals(
            DispositionDecision.KEEP_NOT_DUE,
            service.evaluate(c, now));
    }
}
```

Các test giúp kiểm tra tính đúng đắn của một decision function, **không chứng minh SQL xóa đúng hàng**, hold không có race, nguồn time đúng hoặc bản sao được xóa. Cần integration tests thực tế với PostgreSQL, queue, search và backup.

## 21. Java/Spring Boot: batch retention job theo transaction

### 21.1. Repository lấy những row đã đến hạn

Dưới đây là một adapter dùng `JdbcTemplate` trong **transaction của service**, ánh xạ đúng schema `support_ticket` và `privacy_cleanup_outbox` ở phần trước.

```java
import java.util.List;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

public record DeletedTicketRef(
    UUID tenantId, UUID ticketId
) {}

@Repository
public class SupportTicketDeletionRepository {
    private final JdbcTemplate jdbc;

    public SupportTicketDeletionRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public List<DeletedTicketRef> deleteNextDueBatch(
            int batchSize) {
        if (batchSize < 1 || batchSize > 500) {
            throw new IllegalArgumentException(
                "Unapproved batch size");
        }

        String sql = """
            WITH due AS (
                SELECT t.tenant_id, t.ticket_id
                FROM support_ticket AS t
                WHERE t.case_state = 'CLOSED'
                  AND t.expires_at IS NOT NULL
                  AND t.expires_at <= CURRENT_TIMESTAMP
                  AND NOT EXISTS (
                    SELECT 1
                    FROM privacy_legal_hold AS h
                    WHERE h.active = TRUE
                      AND h.tenant_id = t.tenant_id
                      AND h.subject_ref = t.learner_id
                      AND h.data_category = 'SUPPORT_TICKET'
                  )
                ORDER BY t.expires_at, t.ticket_id
                LIMIT ?
                FOR UPDATE OF t SKIP LOCKED
            )
            DELETE FROM support_ticket AS t
            USING due
            WHERE t.tenant_id = due.tenant_id
              AND t.ticket_id = due.ticket_id
            RETURNING t.tenant_id, t.ticket_id
            """;

        return jdbc.query(
            sql,
            (rs, row) -> new DeletedTicketRef(
                rs.getObject("tenant_id", UUID.class),
                rs.getObject("ticket_id", UUID.class)),
            batchSize
        );
    }
}
```

Giới hạn quan trọng: SQL kiểm tra **scope của một loại hold**, chưa bảo vệ khỏi hold được tạo đồng thời theo cách không đồng bộ. Production phải có **protocol khóa/transaction hoặc serialization** để hold và disposition không thể chạy qua nhau; đồng thời review legal holds khác, FKs, trigger, policy revision và nguồn thời gian.

### 21.2. Ghi outbox trong cùng transaction

```java
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class SupportTicketRetentionProcessor {
    private final SupportTicketDeletionRepository deletion;
    private final JdbcTemplate jdbc;

    public SupportTicketRetentionProcessor(
            SupportTicketDeletionRepository deletion,
            JdbcTemplate jdbc) {
        this.deletion = deletion;
        this.jdbc = jdbc;
    }

    @Transactional
    public int runOneBatch(int batchSize) {
        var deleted = deletion.deleteNextDueBatch(batchSize);

        for (DeletedTicketRef ref : deleted) {
            jdbc.update("""
                INSERT INTO privacy_cleanup_outbox(
                    event_id, tenant_id, record_type,
                    record_reference, operation, created_at
                )
                VALUES (?, ?, 'SUPPORT_TICKET',
                        ?, 'DELETE', CURRENT_TIMESTAMP)
                """,
                UUID.randomUUID(),
                ref.tenantId(),
                ref.ticketId()
            );
        }

        // Nếu INSERT outbox thất bại, transaction cần rollback
        // cả thao tác DELETE đã thực hiện trước đó.
        return deleted.size();
    }
}
```

Với Spring `@Transactional`, điều quan trọng là **cùng datasource/transaction manager**, invocation qua Spring proxy và cấu hình rollback phù hợp. Một transaction local không commit cùng lúc sang Kafka hoặc vendor; outbox publisher/consumer phải xử lý bước phân tán.

Mẫu này chưa ghi `privacy_disposition_event` tương ứng và chưa có approval gate theo policy version, request ID, exception handling, retry, event signature hoặc metrics. Chúng cần được bổ sung theo thiết kế production. Không log nguyên `DeletedTicketRef` khi không có nhu cầu.

### 21.3. Scheduler minh họa

```java
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public class RetentionScheduler {
    private final SupportTicketRetentionProcessor processor;

    public RetentionScheduler(
            SupportTicketRetentionProcessor processor) {
        this.processor = processor;
    }

    @Scheduled(cron = "0 5 * * * *", zone = "UTC")
    public void sweep() {
        processor.runOneBatch(100);
    }
}
```

Ứng dụng phải bật scheduling khi cần và thiết kế **single/multi-instance ownership**, capacity, retry, rate limiting, lag alert và run history. Cron theo giờ trong ví dụ **không phải SLA pháp lý**. Với hàng triệu row quá hạn, chạy một batch 100 row mỗi giờ có thể làm backlog rất lớn — phải đo tốc độ thực và lập kế hoạch phù hợp.

### 21.4. Không bao giờ kiểm tra `expires_at` dựa trên thông tin tùy ý của client

Nếu client được gửi:

```json
{
  "learnerId": "another-learner",
  "expiresAt": "1900-01-01T00:00:00Z",
  "legalHold": false
}
```

và server tin các trường đó để xóa record, có thể xảy ra phá hủy dữ liệu không được phép. Job chỉ nhận **metadata chính sách và identity/record scope từ nguồn tin cậy**, không từ nội dung một request bên ngoài.

## 22. Kiểm thử PostgreSQL và transaction ở môi trường tích hợp

Unit test quyết định xóa chưa đủ. Cần test trên database thật (ví dụ integration test với PostgreSQL riêng có dữ liệu giả lập), bảo đảm:

| Tình huống | Kỳ vọng |
| --- | --- |
| Ticket `CLOSED`, đã hết hạn, không hold | Có thể được chọn và xóa theo policy |
| Ticket `OPEN` dù có expiry cũ | Không xóa |
| Ticket `CLOSED`, expiry tương lai | Không xóa |
| `expires_at IS NULL` | Không bị xóa tự động; đưa vào review khi cần |
| Hold đúng subject/category còn hiệu lực | Không xóa |
| Hold thuộc subject khác | Không chặn sai đối tượng |
| Hold dạng case/ticket khác | Có chính sách bổ sung đúng scope |
| Tạo hold đồng thời khi job chạy | Không có race làm mất dữ liệu bị hold |
| Hai worker cùng chọn batch | Không xóa lặp; `SKIP LOCKED` đúng |
| Outbox insert thất bại | `DELETE` rollback trong cùng transaction |
| Consumer nhận duplicate cleanup event | Idempotent, không hồi sinh record |
| Cleanup event tới sau event update cũ | Bảo vệ ordering/version |
| FK tới hồ sơ khác purpose | Không cascade sai hoặc hỏng integrity |
| Row tenant A và tenant B cùng reference | Không xóa chéo tenant |
| Batch size vượt giới hạn | Bị từ chối/giới hạn |
| Policy thay đổi giữa lúc chạy | Theo cơ chế lock/version/re-review |
| Permission của worker quá rộng | Review phát hiện và giới hạn |
| Database replica chậm | Theo dõi lag, không báo global verified sớm |
| Backup restore trước ngày xóa | Replay decisions và cleanup trước traffic |
| Search index/warehouse offline | Theo dõi partial/retry/alert |
| Log của job | Không lộ email, note hoặc secret |

### 22.1. Test về `DELETE` không phải test về xóa vật lý

Một assertion:

```sql
SELECT COUNT(*)
FROM support_ticket
WHERE tenant_id = :tenant_id
  AND ticket_id = :ticket_id;
```

trả về 0 là kiểm tra **không còn row logic** tại source theo transaction/view hiện hành. Nó **không chứng minh** không có dữ liệu trong WAL, heap pages, backups, read replicas, logs, object storage hoặc bên nhận.

Cần các verification steps tương ứng cho nơi dữ liệu thực sự tồn tại và mức kiểm chứng khả thi, không nói “đã xóa mọi nơi” khi chưa đủ evidence.

### 22.2. Test negative về phân quyền

Kiểm thử cả việc **ai có thể gọi retention API** (nếu có), ai có thể chỉnh `expires_at`, ai được tạo/release legal hold, ai sửa policy/owner và ai đọc ledger. Không để một service account có quyền `UPDATE privacy_retention_policy SET ...` rồi thay đổi retention tùy ý.

## 23. Observability: giám sát đúng sự kiện mà không lưu thêm PII

Chỉ số hữu ích cho vận hành:

| Chỉ số | Mục tiêu | Cách tránh gây rủi ro mới |
| --- | --- | --- |
| Số record đến hạn theo dataset/policy | Phát hiện backlog | Tổng hợp theo danh mục, không full ID |
| Age của record quá hạn lâu nhất | Phát hiện retention lag | Không để dashboard cho mọi người truy ra user |
| Tỷ lệ xóa nguồn thành công | Đo xử lý kỹ thuật | Phân biệt row count với toàn tuyến |
| Tỷ lệ cleanup consumer hoàn thành | Đo cache/search/warehouse | Bằng chứng trạng thái theo event tối thiểu |
| Số hold quá ngày review | Ngăn giữ vô hạn | Chỉ người có nhiệm vụ xem case details |
| Record thiếu `expires_at` | Lỗi mapping hoặc clock | Phân biệt record còn active/purpose đặc biệt |
| Số DSAR hoàn tất từng khâu | Theo dõi quyền | ACK khác verified |
| Backup retention compliance | Bản snapshot tồn quá hạn? | Evidence hủy theo policy |
| Số restore tests có rights replay | Bảo vệ khỏi hồi sinh dữ liệu | Không dùng dữ liệu production thật tùy ý |
| Số schema fields mới chưa mapping | Ngăn field creep | Inventory và review |
| Tỷ lệ job lỗi/rollback | Phát hiện sự cố | Không log raw SQL parameters chứa PII |
| Số purpose/recipient có bản sao thiếu owner | Khả năng truy vết | Kiểm tra data lineage |

### 23.1. Đừng đo sai chỉ tiêu

**“99% row đã xóa trong database nguồn”** không có nghĩa **“99% yêu cầu xóa đã hoàn thành”** nếu downstream còn bản sao. Nên tách:

- Source disposition completion.
- Downstream propagation completion.
- Vendor acknowledgment.
- Verified deletion/restriction theo từng phạm vi.
- Backup lifecycle state.
- Legal hold/exception resolution.
- Subject response completion theo nghĩa vụ.

### 23.2. Log dữ liệu nhạy cảm: lỗi thường bị bỏ qua

Những câu lệnh sau có thể làm log trở thành database cá nhân mới:

```java
// Tránh log DTO đầy đủ nếu có dữ liệu cá nhân.
log.info("deleting ticket {}", ticketEntity);

// Tránh log SQL parameters chứa email/số điện thoại.
log.debug("retention payload={}", requestBody);
```

Ưu tiên `jobId`, `policyId`, `dataset`, số lượng, `resultCode`, `duration`, `policyVersion` và correlation reference **đã đánh giá**. Reference vẫn có thể định danh nếu liên kết được, cần bảo vệ, owner và TTL.

## 24. Những sự cố vận hành điển hình và cách phản ứng

### 24.1. Job xóa chạy nhầm rule

**Tình huống:** một lần deploy thay `retention_rule_ref`, dẫn tới `expires_at` của nhiều ticket thành ngày trong quá khứ.

Ứng phó:

1. Tạm dừng disposition scope liên quan.
2. Xác định policy version, deployment, số bản ghi và phạm vi.
3. Bảo toàn evidence tối thiểu, không sao chép hàng loạt PII ra laptop.
4. Kiểm tra dữ liệu đã xóa, backup/restore, ảnh hưởng người dùng và tính toàn vẹn.
5. Privacy/Legal/Data Owner đánh giá nghĩa vụ và phương án phục hồi có căn cứ.
6. Sửa nguồn clock/config và thêm validation, rollback/checks.
7. Kiểm chứng recovery không hồi sinh dữ liệu **vốn phải xóa**.
8. RCA/CAPA và review quyền chỉnh rule.

### 24.2. Job xóa không chạy nhiều tuần

**Tình huống:** scheduler bị tắt, row quá hạn tích lũy.

Ứng phó:

- Đo backlog **theo policy/dataset**.
- Kiểm tra nghĩa vụ về độ trễ xử lý và quyền đang mở.
- Lập kế hoạch batch có giới hạn I/O, WAL, replica lag.
- Không xóa tất cả ngay bằng `DELETE FROM table` thiếu điều kiện.
- Theo dõi kết quả từng khâu, không chỉ giảm số row.
- Cải thiện alert, capacity và failover của scheduler.

### 24.3. Vendor hoặc search index không nhận event xóa

**Tình huống:** outbox gửi event, nhưng vendor hoặc consumer mất kết nối.

Ứng phó:

- Giữ trạng thái `PARTIAL/PENDING`, không báo complete.
- Retry/backoff/idempotency theo chính sách; giới hạn và báo lỗi quá ngưỡng.
- Không gửi thêm payload cá nhân không cần trong quá trình debug.
- Nếu consumer không thể đáp ứng quyền hoặc retention, đánh giá việc tiếp tục chia sẻ.
- Xác minh hành động theo evidence, không suy từ HTTP 200 hoặc ACK.

### 24.4. Backup khôi phục dữ liệu đã xóa

**Tình huống:** restore snapshot ngày cũ sau sự cố hạ tầng.

Ứng phó:

- Chạy reconciliation deletion/choice/hold/revocation trước khi mở outbound.
- Kiểm tra checksum/integrity, source vs downstream, old jobs.
- Recompute search/warehouse theo bản ghi hợp lệ hiện tại.
- Xác minh người dùng không nhận thông báo hoặc gợi ý từ dữ liệu đã chấm dứt.
- Ghi lessons learned về backup retention và restore runbook.

## 25. Chính sách lưu dữ liệu có thể mô hình hóa bằng YAML

Mẫu sau **chưa được phê duyệt** và chỉ làm rõ cấu trúc:

```yaml
policy_id: support-ticket-retention-v1
module_scope: privacy/data-retention
status: DRAFT
data_category: SUPPORT_TICKET
processing_purpose: resolve_customer_support_request
owner:
  data_owner: customer-support-data-owner
  processing_owner: support-operations
  privacy_owner: privacy-program
  technical_custodian: application-platform
lifecycle:
  start_event: ticket_closed
  duration_rule_ref: PENDING_APPROVED_RULE
  expiry_field: expires_at
  terminal_action: DELETE
  active_task_action: KEEP
exceptions:
  legal_hold_policy_ref: PENDING_LEGAL_REVIEW
  other_retention_obligations: PENDING_REVIEW
  required_hold_scope: ticket_or_subject_dataset
  hold_review_schedule: PENDING
data_scope:
  tenant_scope: authenticated_tenant
  allowed_fields:
    - ticket_id
    - learner_id
    - case_state
    - note_body
    - closed_at
  related_stores:
    - support_ticket
    - support_attachment_store
    - search_index
    - analytics_copy
    - relevant_backups
execution:
  max_batch_size: 100
  require_approved_policy: true
  require_current_hold_check: true
  require_transactional_outbox: true
  verify_downstream_completion: true
  audit_full_payload: false
approval:
  state: NOT_APPROVED
  legal_review_ref: PENDING
  privacy_review_ref: PENDING
  data_owner_approval_ref: PENDING
  effective_from: null
  effective_until: null
review_triggers:
  - changed_purpose
  - new_data_field_or_store
  - law_or_hold_change
  - changed_retention_rule
  - new_analytics_or_ai_recipient
  - rights_request_workflow_change
  - failed_deletion_or_restore_test
```

Các giá trị `PENDING` nhắc rằng **còn thiếu quyết định**; không đem file này vào production và tự hiểu `status: DRAFT` là được phép chạy job. Mốc `max_batch_size: 100` chỉ mang ý nghĩa ví dụ, không phải thời hạn hay SLA luật.

### 25.1. Một policy có thể có nhiều nhánh

Ví dụ `SUPPORT_TICKET` có thể chứa attachment và log khác chủ đích, hoặc phần thông tin cần giữ riêng theo nghĩa vụ. Khi có nhiều policy cho một entity:

- Tách data categories/fields/records đủ để disposition đúng phạm vi.
- Tránh một hàng duy nhất giữ tất cả mục đích không có clock riêng.
- Làm rõ ưu tiên của **nghĩa vụ lưu hợp lệ**, quyền và purpose kết thúc.
- Không lấy rule có hạn dài nhất để giữ tất cả dữ liệu nếu có thể tách.
- Không lấy rule ngắn nhất để xóa chứng từ còn phải giữ.
- Có governance để giải quyết conflict, bằng chứng và phương án kiến trúc.

## 26. Privacy by Design trong schema migration và release

Một thay đổi database nhỏ có thể tạo rủi ro lớn. Ví dụ:

```sql
ALTER TABLE learner_profile
ADD COLUMN birth_date DATE;
```

Migration chạy thành công chưa nói rõ:

- Mục đích thu ngày sinh có hợp lệ và cần thiết không?
- Có nên lưu ngày sinh chính xác hay chỉ nhóm tuổi?
- Ai được phép xem hoặc export field?
- Field có đi vào response, event, search, log, backup và AI không?
- Retention clock/điều kiện xóa của field này là gì?
- Có cần cập nhật notice, lựa chọn, PIA/DPIA hoặc quyền không?
- Có test schema/data contract, masking, xóa/restore không?

### 26.1. Definition of Done cho một cột chứa dữ liệu cá nhân

- Có owner và purpose mapping.
- Tính cần thiết và phương án ít dữ liệu hơn được review.
- Dữ liệu được phân loại và quyền truy cập được thiết kế.
- Có retention/disposition rule hoặc lý do cần review.
- Migration và backfill không thu dữ liệu thừa.
- DTO/API/event/ETL/warehouse field contract được cập nhật có kiểm soát.
- Có test object/tenant/field authorization.
- Có test xóa, cập nhật, quyền và backup/restore khi liên quan.
- Logs/metrics không tự chứa field mới.
- Nếu chia sẻ ngoài hệ thống, recipient và điều kiện đã được review.
- Có review privacy risk và điều kiện pháp luật khi yêu cầu.
- Có kế hoạch rollback không làm mất hoặc hồi sinh dữ liệu ngoài scope.

### 26.2. Metadata và migration history có thể lộ dữ liệu

Một migration viết `UPDATE ... SET field = 'example@email'` có thể ghi literal PII vào git hoặc database logs. Một snapshot dùng cho staging có thể chứa hồ sơ thật.

Ưu tiên **synthetic test data**, masked datasets có kiểm chứng và quy trình truy cập production data khi thật sự cần. Không coi môi trường “non-production” là tự được miễn bảo vệ privacy.

## 27. RACI cho lưu trữ và thời hạn trong database

| Công việc | Processing Owner | Data Owner | Privacy Owner | Legal/Records | Engineering/DBA | Security |
| --- | --- | --- | --- | --- | --- | --- |
| Xác định mục đích và nhu cầu giữ | **A/R** | R | C | C | C | I |
| Phân loại fields, bản sao, dữ liệu nhạy cảm | C | **A/R** | C | C | R mapping | C |
| Xác minh thời hạn, nghĩa vụ và ngoại lệ | C | R facts | R điều phối | **A/C chuyên môn** theo thẩm quyền | C | I |
| Thiết kế schema, FK, index và partition | C | C | C | C khi liên quan | **A/R** | C |
| Thiết kế quyền DB/RLS/encryption | C | C | C | I | **R** | **A/R** security |
| Chạy retention job/outbox | I | R scope | C | I | **A/R** | C |
| Phê duyệt/release legal hold | C | R xác định data | R workflow | **A/R** thẩm quyền review | R implementation | C |
| Điều phối DSAR và ngoại lệ | C | R datasets | **A/R** workflow | C nghĩa vụ | R systems | C |
| Xóa bản sao ở vendor/downstream | R mục đích | **A** phạm vi | R rights | C | R technical | C |
| Backup/restore và quyền cũ | C | C | R privacy checks | C | **A/R** | R validation |
| Kiểm thử không xóa sai/không giữ quá hạn | C | R outcome | R privacy | C | **A/R** | R access |
| Incident và RCA | I | R data impact | R privacy impact | C | **R** | **A/R** response |
| Rà soát policy, backlog và KPI | R mục đích | **A/R** datasets | R monitoring | C | R evidence | C |

RACI là **minh họa**, không tự thay phân định trách nhiệm theo luật. Đặc biệt, người/cấp có quyền chấp thuận risk không thể hợp pháp hóa một mục đích xử lý không được phép, và vai trò giám sát chuyên môn có thể cần tránh xung đột lợi ích.

### 27.1. Khi các vai trò bất đồng

Ví dụ Product muốn giữ clickstream không giới hạn để sau này training AI; Data Owner chưa có use case rõ; Engineering cho rằng lưu rẻ, Privacy đề nghị TTL.

Quy trình:

1. Viết purpose và đối tượng chịu ảnh hưởng cụ thể.
2. Đánh giá tính cần thiết và các phương án aggregate hoặc sampling.
3. Xác minh luật, notice, quyền, retention và recipient nếu có.
4. Ghi quyết định có owner và khoảng hiệu lực.
5. Không tạo “giữ vô hạn” mặc định vì chưa biết dùng gì.
6. Thiết kế job xóa và test trước khi đẩy dataset mới lên production.
7. Review khi use case thực sự thay đổi; không kế thừa approval cũ cho training tự do.

## 28. Dấu hiệu cảnh báo trong thiết kế database

| Anti-pattern | Vì sao nguy hiểm | Thay đổi nên làm |
| --- | --- | --- |
| `SELECT *` ở mọi service | Dữ liệu thừa, field mới tự lộ | DTO/projection và field allowlist |
| Không có data owner/purpose | Không biết phải giữ đến khi nào | Data catalog và policy mapping |
| Một thời hạn chung cho mọi bảng | Sai mục đích và nghĩa vụ khác nhau | Retention theo data category/purpose |
| Clock dùng `updated_at` cho tất cả | Mỗi update kéo dài lưu vô lý | Start event theo nghiệp vụ |
| `NULL expires_at` = giữ mãi | Hồ sơ thiếu rule bị bỏ sót | Review queue, không silent forever |
| Soft delete không có purge | PII vẫn trong DB vô hạn | Trạng thái chuyển và disposition cuối |
| Xóa hồ sơ kéo theo mọi receipt | Có thể phá hủy record phải giữ | Tách dữ liệu theo obligations, FK review |
| Một `ON DELETE CASCADE` xuyên mọi purpose | Không kiểm soát phạm vi | Disposition graph và test |
| `DELETE` rồi không gửi cleanup event | Cache/search/warehouse vẫn có bản sao | Transactional outbox + retry |
| Event xóa chứa full PII | Tạo disclosure mới | Reference tối thiểu, TTL và access |
| Chỉ dùng cron nhưng không giám sát | Retention backlog kéo dài | Alert, capacity, lag KPI |
| Xóa partition theo tháng tạo | Record chưa hết hạn bị xóa | Partition theo expiry/policy và kiểm tra hold |
| Drop partition không xét legal hold | Mất dữ liệu phải bảo toàn | Scope review trước partition disposition |
| Database TTL coi là hard deadline | TTL async, backup/replica khác | Theo dõi thực thi và kiểm chứng |
| DB `DELETE` = “mọi byte biến mất” | MVCC/WAL/backups | Phân biệt xóa logic và storage lifecycle |
| App DB runtime dùng superuser | Phạm vi lộ/xóa quá lớn | Role tách nhiệm vụ, least privilege |
| RLS dựa trên tenant header tùy ý | Caller chọn tenant khác | Trusted identity và DB context |
| Toàn bộ data được mã hóa một khóa | Khó xóa theo phạm vi | Key separation khi phù hợp |
| Backup restore không replay deletion | Dữ liệu đã xóa hồi sinh | Rights/policy reconciliation |
| Chỉ kiểm tra DB primary | Index, cache, vendor, analytics còn | Lineage và downstream verification |
| Consent bị gắn một flag chung | Nhầm purpose, dùng data sai | Choice theo subject/purpose |
| Audit ghi nguyên JSON | Tạo kho dữ liệu mới | Metadata tối thiểu và retention |
| Retention worker ghi full row vào log | Rò dữ liệu khi xóa | Structured counts/reason, access |
| Giữ dữ liệu trong staging vô hạn | Lộ production PII | Synthetic/masked test data |
| Vendor ACK = đã xóa | Không có evidence thực thi | Partial/verified state |
| `VACUUM` được xem là secure wipe | Không đảm bảo mọi bản sao/byte | Storage lifecycle và threat model |
| Không test out-of-order messages | Dữ liệu hồi sinh | Versioned tombstone/idempotency |
| Tự dùng risk acceptance thay luật | Thiếu điều kiện bắt buộc | Legal/privacy review |

## 29. Bài tập tình huống

### Bài tập 1 — Chọn thời hạn cho từng bảng

**Bối cảnh:** Một app học tập có bảng account, progress, receipt, support, login event và marketing choices. Nhóm muốn xóa tất cả sau một năm kể từ lúc tạo tài khoản.

**Yêu cầu:** Lập ma trận purpose, clock start, end condition, owner và legal review cần thiết; giải thích vì sao một số năm chung không đủ.

*Gợi ý:* Thời hạn thực tế phải xác minh theo purpose và luật; không tự đoán bằng thời gian tồn tại database.

### Bài tập 2 — `expires_at` dựa trên `updated_at`

**Bối cảnh:** Ticket hỗ trợ có retention “kể từ khi đóng” nhưng dev cập nhật `expires_at` mỗi lần sửa chú thích bằng `updated_at + interval`.

**Yêu cầu:** Xác định bug nghiệp vụ, đề xuất `closed_at`, policy reference và migration/backfill kiểm tra.

*Gợi ý:* Một lần chỉnh chính tả không tự làm start event thay đổi.

### Bài tập 3 — Xóa profile vướng foreign key

**Bối cảnh:** User yêu cầu xóa. `financial_receipt` có FK tới `learner_profile`, còn `support_ticket` đã hết hạn.

**Yêu cầu:** Thiết kế disposition theo dataset, phạm vi giữ chứng từ, thay đổi định danh nếu hợp lệ, FK behavior và test không xóa sai.

*Gợi ý:* Không bật `ON DELETE CASCADE` chỉ để hết lỗi FK.

### Bài tập 4 — Soft delete kéo dài mãi

**Bối cảnh:** `deleted_at` đã được set cho một tài khoản từ ba năm trước. Search và analytics vẫn có dữ liệu định danh.

**Yêu cầu:** Xác định sự khác biệt giữa ẩn khỏi UI và xóa logic, thiết kế purge/propagation và bằng chứng.

*Gợi ý:* Soft delete có thể cần cho workflow tạm, không tự hoàn thành quyền xóa.

### Bài tập 5 — Legal hold mơ hồ

**Bối cảnh:** Legal yêu cầu giữ một nhóm chứng từ của 10 giao dịch, developer đánh dấu `hold_all=true` trên toàn bộ tenant.

**Yêu cầu:** Phân tích nguy cơ giữ quá mức, đề xuất scope table, case reference, quyền, review và cách release an toàn.

*Gợi ý:* Hold có giới hạn, không cho dùng các record giữ cho marketing.

### Bài tập 6 — Batch deletion đồng thời

**Bối cảnh:** Hai worker chạy SQL retention cùng lúc và một nhân viên tạo hold đúng thời điểm.

**Yêu cầu:** Thiết kế concurrency protocol, transaction, tests và cách tránh race; nêu giới hạn của `SKIP LOCKED`.

*Gợi ý:* Khóa row ticket chưa chắc đủ đồng bộ với hold được tạo trên bảng khác.

### Bài tập 7 — Retention bằng partition

**Bối cảnh:** Một bảng event được partition theo `created_at` nhưng retention phụ thuộc `closed_at` và legal hold.

**Yêu cầu:** Giải thích vì sao drop partition theo tháng tạo có thể xóa sai. So sánh row deletion, partition theo expiry hoặc phương án tách held data.

*Gợi ý:* Partition boundary phải tương thích với tiêu chí disposition của toàn bộ row.

### Bài tập 8 — CDC không xóa downstream

**Bối cảnh:** PostgreSQL nguồn đã xóa ticket, nhưng warehouse và search không xử lý `DELETE` event.

**Yêu cầu:** Thiết kế outbox, consumer, idempotency, lag metric và trạng thái verified/partial.

*Gợi ý:* Không báo “xóa hoàn tất” chỉ vì `DELETE RETURNING` trả ID.

### Bài tập 9 — Restore làm hồi sinh preference

**Bối cảnh:** Người dùng rút lựa chọn tiếp thị hôm qua. Hôm nay DB được restore từ snapshot tuần trước.

**Yêu cầu:** Viết runbook với quarantine outbound, replay decisions, revalidate consent/rights, test queue và chỉ tiêu mở lại.

*Gợi ý:* Bản backup không biết những quyền được cập nhật sau snapshot.

### Bài tập 10 — Tối thiểu hóa dữ liệu trong JSONB

**Bối cảnh:** Log `metadata` có thể chứa email, GPS, thông tin sức khỏe và token khi API debug.

**Yêu cầu:** Thiết kế schema/validation, log scrubbing, retention theo purpose và test không xuất PII.

*Gợi ý:* Một cột `JSONB` có thể giấu nhiều nhóm dữ liệu cần chính sách riêng.

### Bài tập 11 — Thiết kế retention service bằng Java

**Bối cảnh:** Developer muốn viết `@Scheduled` gọi `DELETE ... WHERE created_at < now()-365d`, không có hold, outbox và metrics.

**Yêu cầu:** Đề xuất `RetentionDecisionService`, scoped repository, transaction, outbox, state và ít nhất 8 negative/integration tests.

*Gợi ý:* Code chỉ thi hành policy đã duyệt, không tự quyết số ngày.

### Bài tập 12 — Xóa khỏi vendor và backup

**Bối cảnh:** Người dùng yêu cầu xóa dữ liệu không còn cần; primary DB đã xử lý, vendor mới ACK, backup còn nhiều snapshot.

**Yêu cầu:** Phân biệt source deleted, vendor acknowledged, action verified, backup lifecycle và subject response.

*Gợi ý:* Đừng hứa “đã xóa ở mọi nơi” khi chưa có bằng chứng.

### Bài tập 13 — Thiết kế dashboard retention

**Bối cảnh:** SRE đề xuất dashboard có email, tên và nội dung ticket của mọi record quá hạn để tiện kiểm tra.

**Yêu cầu:** Thiết kế metrics và quyền ít xâm lấn; xác định điều kiện cho drill-down, audit và retention của dashboard.

*Gợi ý:* Đo backlog bằng count, age, dataset và policy thay vì full PII.

### Bài tập 14 — Dữ liệu có nhiều purpose

**Bối cảnh:** Email người học nằm trong account DB, marketing DB và receipt; họ đóng tài khoản nhưng vẫn có một số nghĩa vụ lưu được xác minh.

**Yêu cầu:** Lập disposition matrix theo purpose, thiết kế hạn chế dùng tiếp và kiểm tra foreign keys/DSAR.

*Gợi ý:* Không có một lệnh `deleteAllUserData()` phù hợp cho mọi pháp lý/hoạt động.

## 30. Checklist thiết kế và vận hành lưu trữ trong database

### Trước khi lưu

- [ ] Mỗi dữ liệu cá nhân có purpose, Data Owner và nơi lưu được xác định.
- [ ] Đã xem có thật sự cần từng field, độ chi tiết và định danh bền vững không.
- [ ] Free text/JSONB/attachment được kiểm soát vì có thể chứa dữ liệu nhạy cảm không lường trước.
- [ ] Schema tránh gom những purpose với thời hạn và quyền khác nhau khi có thể.
- [ ] Có tenant/object/field authorization, không dựa vào login hoặc ID khó đoán.
- [ ] App/runtime DB role chỉ có quyền cần; không mặc định superuser/BYPASSRLS.
- [ ] Encryption và key custody được đánh giá theo threat model; không coi là thay thế retention.
- [ ] Có data flow cho index, cache, logs, queue, warehouse, recipient và backup.
- [ ] Có retention/notice/rights review theo luật khi áp dụng, không tự chọn thời hạn.

### Thiết kế retention

- [ ] Mỗi data category/purpose có start event rõ và duration/end condition phù hợp.
- [ ] `expires_at` được tính từ policy và dữ kiện đáng tin cậy, không do client tự đặt.
- [ ] Timezone, ngày lịch, năm nhuận hoặc điều kiện hợp đồng đã được xem xét khi liên quan.
- [ ] Không tự kéo dài retention bằng mọi lần `updated_at` thay đổi.
- [ ] `expires_at IS NULL` có semantics và kiểm tra data quality.
- [ ] Legal hold có case/scope/authority/review/release, không giữ toàn tenant vô cớ.
- [ ] Quyền xóa của chủ thể và nghĩa vụ giữ riêng được điều phối theo purpose.
- [ ] Phân biệt source logical deletion, downstream cleanup và backup lifecycle.
- [ ] Có disposition action đúng: delete, restrict, validated anonymization hoặc phương án phù hợp.
- [ ] Không dùng pseudonymization/hash/UUID như bằng chứng dữ liệu đã vô danh.

### Thi hành trong database

- [ ] Query xóa có tenant, resource, status, expiry và điều kiện hold đúng scope.
- [ ] Foreign keys, cascade, triggers, audit và history được kiểm tra trước khi bật.
- [ ] Batch size, index, transaction, lock và capacity đã được đo trên dữ liệu giả lập phù hợp.
- [ ] Có xử lý concurrency/race khi legal hold và deletion chạy cùng thời điểm.
- [ ] Job idempotent, có retry/backoff và phân loại lỗi.
- [ ] Outbox và xóa nguồn cùng transaction khi thiết kế dùng event-driven cleanup.
- [ ] Consumer nhận xóa có idempotency, version/order handling và verification.
- [ ] Partition/TTL được dùng theo semantics expiry, không xóa nhầm row held.
- [ ] `DROP PARTITION` có review toàn partition và các bản sao, không dùng lịch đơn giản làm điều kiện.
- [ ] Không coi `VACUUM` hoặc `DELETE` là chứng thư xóa vật lý mọi bản sao.

### Bản sao, backup và quyền

- [ ] Cache, search, materialized view, CDC, BI/warehouse và object storage có owner/disposition.
- [ ] Vendor/subprocessor có retention, quyền, deletion workflow và evidence phù hợp.
- [ ] Backup/snapshot/WAL có purpose, hạn lưu, encryption, quyền và cơ chế hết hạn.
- [ ] Restore runbook replay decisions xóa/hạn chế/withdrawal và chính sách hiện hành.
- [ ] DSAR có xác minh, phân loại, ngoại lệ, trạng thái và phản hồi đúng thực tế.
- [ ] Vendor ACK không bị nhầm với verified action.
- [ ] Thông tin audit và log xóa là metadata tối thiểu, có quyền và retention riêng.
- [ ] Không đem full PII production sang staging/DEV để debug retention.
- [ ] Có incident plan nếu job xóa sai, xóa chậm hoặc bản sao bị rò rỉ.

### Kiểm chứng và quản trị

- [ ] Unit test logic expiry, hold, active task và missing expiry.
- [ ] Integration test transaction, `SKIP LOCKED`, FK, cross-tenant và outbox rollback.
- [ ] E2E test cache/search/vendor và backup restore.
- [ ] Có metrics backlog, oldest overdue, partial downstream và unresolved holds.
- [ ] Quyền chỉnh policy/start event/expiry/hold được giới hạn và audit.
- [ ] Thêm field, recipient, use case AI, retention rule hoặc luật mới kích hoạt review.
- [ ] Owner, approver, evidence và version của policy được ghi rõ.
- [ ] Không có một cờ `APPROVED` vĩnh viễn thay kiểm tra điều kiện đang hiệu lực.
- [ ] Các trường hợp chưa rõ được đánh dấu `REVIEW_REQUIRED`, không ngầm giữ vô hạn hoặc xóa tùy ý.

## 31. Tổng kết

1. **Lưu trữ trong database là một quyết định xử lý dữ liệu cá nhân**, không chỉ là lựa chọn kiểu cột và tối ưu hiệu suất; mỗi dataset phải có mục đích, quyền, thời hạn và owner.
2. **Retention bắt đầu từ sự kiện phù hợp với mục đích và nghĩa vụ**, không nhất thiết từ `created_at` hoặc `updated_at`. Không có một số ngày chung cho toàn bộ database.
3. **Schema và quan hệ quyết định khả năng thực thi privacy**: tách purpose, hạn chế field, kiểm soát tenant/FK và tránh cascade qua dữ liệu có nghĩa vụ khác.
4. **Được phép đọc không có nghĩa được export**; RLS, DB roles, DTO, encryption và audit tối thiểu giúp giảm rủi ro trong thời gian dữ liệu còn tồn tại.
5. **Hard delete, soft delete, anonymization và cryptographic erasure có semantics khác nhau**; không coi ẩn khỏi UI, hash hoặc `DELETE` là xóa mọi bản sao.
6. **Database không đứng một mình**: WAL, replicas, CDC, cache, search, logs, warehouse, queue, object storage, vendors và backups cần workflow tương ứng.
7. **Retention worker phải an toàn và kiểm chứng được**: policy approved, expiry, hold, transaction, concurrency, outbox, idempotent consumers và tests; xóa sai có thể không phục hồi được.
8. **Quyền của chủ thể và các nghĩa vụ giữ cùng tồn tại**: phân loại từng purpose, giới hạn dùng tiếp, theo dõi ngoại lệ và xác nhận trạng thái thực.
9. **Restore phải phục hồi cả chính sách hiện hành**, không hồi sinh dữ liệu, consent hoặc quyền truy cập đã hết hiệu lực.
10. **Bằng chứng tốt hơn khẩu hiệu**: giám sát backlog, test xóa nguồn và bản sao, kiểm tra giữ đúng phạm vi, CAPA sau sự cố và review khi dữ liệu/mục đích thay đổi.

> **Câu hỏi cuối bài:** “Đối với mỗi trường hoặc bản ghi cá nhân trong database, chúng ta có trả lời được **vì sao phải lưu, ai được dùng, hạn tính từ sự kiện nào, điều gì cho phép giữ lâu hơn, phải xóa/hạn chế tại những nơi nào, và bằng chứng nào xác nhận dữ liệu không còn được sử dụng ngoài phạm vi** — kể cả sau khi khôi phục backup?”
