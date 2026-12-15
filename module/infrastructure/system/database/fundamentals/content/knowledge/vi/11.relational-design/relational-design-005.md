# Thiết kế bảng liên kết có thuộc tính và vòng đời riêng

> **Chương:** Thiết kế quan hệ  
> **Module:** `DATABASE_FUNDAMENTALS` — nền tảng về hệ quản trị cơ sở dữ liệu, mô hình quan hệ/phi quan hệ, cấu trúc bảng, khóa và ràng buộc toàn vẹn, SQL, giao dịch, truy cập đồng thời, chỉ mục và vận hành dữ liệu.  
> **Ví dụ xuyên suốt:** Nền tảng quản lý dự án: người dùng được mời tham gia dự án, nhận vai trò, có thể bị tạm ngưng, rời dự án và được mời trở lại. Các ví dụ sử dụng **PostgreSQL**; phần lớn nguyên tắc mô hình hóa cũng áp dụng cho những DBMS quan hệ khác.

Trong mô hình quan hệ, quan hệ nhiều–nhiều (N:M) thường được chuyển thành một **bảng liên kết** chứa hai khóa ngoại. Cách làm này đủ khi mục đích chỉ là lưu rằng “A có liên hệ với B”. Nhưng nếu *bản thân mối liên hệ* có vai trò, số lượng, thời điểm bắt đầu, trạng thái, quyền truy cập, lịch sử hoặc quy trình chuyển trạng thái, bảng liên kết không còn là một chi tiết nối bảng thuần túy: nó đã trở thành **một thực thể nghiệp vụ có danh tính và vòng đời**.

Ví dụ:

- Một `User` có thể tham gia nhiều `Project`.
- Một `Project` có thể có nhiều `User`.
- Một lần tham gia (membership) có **vai trò** `owner`, `editor` hoặc `viewer`; có **trạng thái** `invited`, `active`, `suspended`, `ended` hoặc `cancelled`; có thời điểm được mời, gia nhập và kết thúc.
- Một người có thể **rời dự án rồi tái tham gia**. Lần tham gia mới phải được phân biệt với lần đã kết thúc nếu cần lưu lịch sử chính xác.

Chủ đề cốt lõi không phải “thêm vài cột vào bảng nối”, mà là **định nghĩa đơn vị nghiệp vụ được lưu, khóa định danh, phạm vi không trùng, các trạng thái hợp lệ và giao dịch nào được phép thay đổi chúng**.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **bảng nối thuần túy** với **thực thể liên kết (associative entity)** có thuộc tính và vòng đời riêng.
2. Xác định thuộc tính thuộc thực thể đầu mối hay thuộc **chính mối liên hệ**.
3. Chọn giữa **khóa ghép hai FK** và **khóa thay thế (surrogate key)** cho bảng liên kết, có xét khả năng tái tạo liên kết qua thời gian.
4. Thiết kế ràng buộc `PRIMARY KEY`, `FOREIGN KEY`, `UNIQUE`, `CHECK`, `NOT NULL` và chỉ mục duy nhất có điều kiện.
5. Mô hình hóa chu trình `invited → active → suspended → ended` cùng trường hợp lời mời bị hủy và tái tham gia.
6. Phân biệt **trạng thái hiện tại**, **sự kiện lịch sử** và **khoảng thời gian có hiệu lực**.
7. Viết truy vấn `JOIN`, `EXISTS`, `NOT EXISTS` và tổng hợp không đếm trùng các liên kết cũ.
8. Xử lý cập nhật đồng thời, tính idempotent, thay đổi vai trò, xóa dữ liệu và phân quyền.
9. Áp dụng nguyên tắc cho dòng đơn hàng, đăng ký khóa học, phân công nhân sự và những quan hệ N:M khác.

## 2. Từ một quan hệ N:M đến một thực thể liên kết

Giả sử chỉ cần biết ai đang thuộc dự án nào. Bảng nối nhỏ có thể là:

```sql
-- Ví dụ lý thuyết: giả định users và projects đã được khai báo.
CREATE TABLE user_project_links (
    user_id BIGINT NOT NULL REFERENCES users(user_id),
    project_id BIGINT NOT NULL REFERENCES projects(project_id),
    PRIMARY KEY (user_id, project_id)
);
```

Hai khóa ngoại tạo hai quan hệ 1:N:

- Một người dùng có thể có nhiều hàng liên kết.
- Một dự án có thể có nhiều hàng liên kết.
- Khóa ghép cấm **hai hàng có cùng cặp `(user_id, project_id)`**.

Mẫu này ổn nếu chỉ có sự thật **“liên kết hiện tồn tại hoặc không”**, không cần nhớ đã từng tham gia, thời điểm mời, người cấp quyền, trạng thái chờ duyệt hoặc lịch sử vai trò.

Nhưng thử trả lời các câu hỏi:

1. Ai đã mời Lan vào dự án và mời lúc nào?
2. Minh đã nhận lời mời chưa hay chỉ đang chờ?
3. Hoa bị tạm khóa quyền hay đã rời dự án?
4. Lan từng rời dự án vào tháng trước rồi tham gia lại hôm nay — **đó là cùng một lần tham gia hay hai lần?**
5. Một bản ghi phân quyền hoặc sự kiện kiểm toán phải tham chiếu tới **lần tham gia cụ thể nào**?

Nếu không thể trả lời bằng bảng chỉ có hai FK, thì cần nâng cấp mối quan hệ thành **thực thể liên kết có ngữ nghĩa riêng**.

### 2.1. Bảng nối khác bảng liên kết có nghiệp vụ

| Đặc điểm | Bảng nối thuần túy | Thực thể liên kết có vòng đời |
|---|---|---|
| Ý nghĩa | Kết nối hai bản ghi | Một lần tham gia, đăng ký, phân công, mua, v.v. |
| Cột tối thiểu | Hai FK | Hai FK, thuộc tính quan hệ, trạng thái, mốc thời gian |
| Danh tính | Thường là cặp FK | Có thể cần ID riêng cho **một lần** liên kết |
| Lịch sử | Xóa hàng có thể làm mất sự kiện cũ | Có thể giữ các lần đã kết thúc |
| Ràng buộc không trùng | Cặp FK không trùng mọi lúc | Có thể chỉ cấm **hai liên kết đang mở cùng lúc** |
| Hành vi ghi | Thêm/xóa quan hệ | Mời, nhận lời, đổi vai trò, tạm ngưng, rời, tái tham gia |
| Dữ liệu con | Ít khi cần | Nhật ký, chứng từ, quyền cấp riêng, bình luận, sự kiện |

**Không nên nâng cấp mọi bảng nối thành một “thực thể lớn” theo thói quen**. Chỉ làm vậy khi liên kết thực sự có thuộc tính, trách nhiệm hoặc vòng đời mà nghiệp vụ cần quản lý.

## 3. Thuộc tính thuộc về ai?

Trước khi vẽ lược đồ, cần xác định một thuộc tính là của **User**, **Project**, hay **lần User tham gia Project**.

| Thuộc tính | Thuộc về | Lý do |
|---|---|---|
| `user_code`, `display_name` | `User` | Người dùng có thể tham gia nhiều dự án nhưng mã/tên của họ không thay đổi theo từng dự án. |
| `project_code`, `title` | `Project` | Dự án có định danh và tiêu đề riêng, không phụ thuộc từng thành viên. |
| `role` | `ProjectMembership` | Cùng người có thể là `owner` dự án A nhưng `viewer` dự án B. |
| `membership_status` | `ProjectMembership` | Một lời mời có thể đang chờ, một lần tham gia khác đã kết thúc. |
| `invited_at` | `ProjectMembership` | Thời điểm của **lần mời cụ thể**. |
| `joined_at` | `ProjectMembership` | Một người có thể gia nhập lại nhiều lần ở những thời điểm khác nhau. |
| `ended_at` | `ProjectMembership` | Chỉ kết thúc **lần liên kết này**, không xóa người dùng hay dự án. |
| `actor_user_id` của sự kiện | `MembershipEvent` | Ai thực hiện **lần thay đổi trạng thái/vai trò**. |
| `reason` của lần tạm ngưng | `MembershipEvent` hoặc bản ghi lý do | Có thể có nhiều sự kiện tạm ngưng trên một membership. |

Một phép kiểm tra hữu ích:

> Nếu chỉ thay đổi **cặp (User, Project)** mà giữ nguyên User và Project, thuộc tính có thể thay đổi hay không?

Nếu có, thuộc tính ấy có khả năng thuộc **mối liên hệ**. Ví dụ quyền `editor` trong dự án A không phải quyền toàn cục của người dùng.

### 3.1. Khi thuộc tính thuộc một sự kiện thay vì trạng thái hiện tại

Một membership có thể bị `suspended` hai lần với lý do khác nhau. Nếu chỉ lưu một cột `suspension_reason` trong bảng membership, lần thứ hai ghi đè lần thứ nhất; lịch sử không còn.

Khi cần audit, nên phân biệt:

- **Bảng membership:** trạng thái **hiện tại** và dữ liệu cần kiểm tra nhanh.
- **Bảng membership events:** từng lần mời, chấp nhận, tạm ngưng, tiếp tục, đổi vai trò, rời dự án, kèm người thực hiện và thời điểm.

Một cột `updated_at` cho biết lần sửa gần nhất, **không thay thế** lịch sử các lần thay đổi.

## 4. Vẽ mô hình: hai thực thể chính và một thực thể liên kết

```mermaid
erDiagram
    APP_USERS ||--o{ PROJECT_MEMBERSHIPS : "participates through"
    PROJECTS ||--o{ PROJECT_MEMBERSHIPS : "has memberships"
    PROJECT_MEMBERSHIPS ||--o{ MEMBERSHIP_EVENTS : "records changes"
    APP_USERS o|--o{ MEMBERSHIP_EVENTS : "acts on"

    APP_USERS {
        bigint user_id PK
        text user_code UK
        text display_name
    }

    PROJECTS {
        bigint project_id PK
        text project_code UK
        text title
    }

    PROJECT_MEMBERSHIPS {
        bigint membership_id PK
        bigint user_id FK
        bigint project_id FK
        text role
        text membership_status
        timestamptz invited_at
        timestamptz joined_at
        timestamptz ended_at
        bigint version
    }

    MEMBERSHIP_EVENTS {
        bigint event_id PK
        bigint membership_id FK
        bigint actor_user_id FK
        text event_type
        text event_key
        timestamptz occurred_at
    }
```

Mối quan hệ khái niệm `User ↔ Project` là **N:M**, nhưng khi lưu dưới dạng bảng:

- `User (1) → ProjectMembership (N)`.
- `Project (1) → ProjectMembership (N)`.
- `ProjectMembership (1) → MembershipEvent (N)`.

Trong mô hình này, một `Membership` phải có **đúng một User và đúng một Project** do FK `NOT NULL`. Một User hay Project có thể tồn tại **mà chưa có membership**, và một membership có thể chưa có sự kiện trong bảng log khi dữ liệu đang ở dạng thử nghiệm hoặc mới được nhập. Nếu nghiệp vụ yêu cầu mọi thay đổi đều có sự kiện, cần quy trình giao dịch bảo đảm điều đó; FK đơn thuần không buộc mỗi membership phải có ít nhất một event.

**Một membership là một “lần tham gia”**, không đồng nhất vĩnh viễn với cặp User–Project. Đây là quyết định quan trọng khi người dùng có thể rời rồi tái gia nhập.

## 5. Chọn khóa định danh: khóa ghép hay ID riêng?

### 5.1. Khóa ghép phù hợp khi mỗi cặp chỉ có một liên kết suốt đời

Nếu quy tắc bảo đảm **mỗi User–Project tối đa một membership trong toàn bộ lịch sử**, có thể dùng:

```sql
-- Ví dụ cấu trúc, giả định hai bảng đầu mối đã tồn tại:
CREATE TABLE memberships_one_lifetime (
    user_id BIGINT NOT NULL REFERENCES app_users(user_id),
    project_id BIGINT NOT NULL REFERENCES projects(project_id),
    role TEXT NOT NULL,
    PRIMARY KEY (user_id, project_id)
);
```

Cặp `(user_id, project_id)` định danh một membership, gọn và không cần cột ID thứ ba.

Nhược điểm: nếu cần lưu **hai lần gia nhập độc lập** của cùng cặp, hai hàng sẽ có khóa trùng. Một cách là dùng thêm `episode_no` hoặc `started_at` trong khóa, nhưng sẽ phức tạp khi có dữ liệu chưa biết thời điểm hoặc khi các bảng khác tham chiếu membership.

### 5.2. Surrogate key cho nhiều lần liên kết theo thời gian

Một lựa chọn linh hoạt:

```sql
membership_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
user_id BIGINT NOT NULL REFERENCES app_users(user_id),
project_id BIGINT NOT NULL REFERENCES projects(project_id)
```

Mỗi **lần gia nhập/mời** có một `membership_id` riêng. Các bảng log, xử lý quyền hoặc phê duyệt có thể dùng khóa ngoại ổn định trỏ tới chính lần tham gia đó.

Nhưng **chỉ thêm `membership_id` không bảo đảm không tạo hai membership đang hoạt động cho cùng cặp**. Cần ràng buộc nghiệp vụ riêng.

### 5.3. Hai loại tính duy nhất không nên nhầm

| Khóa/ràng buộc | Câu hỏi được giải quyết |
|---|---|
| `PRIMARY KEY(membership_id)` | Đây là **lần tham gia** nào? |
| `UNIQUE(user_id, project_id)` | Cặp người–dự án **chỉ được có một hàng trong toàn bộ bảng**? |
| Unique partial index trên cặp với trạng thái mở | Cặp người–dự án **không được có hai lần tham gia đang mở**? |
| `UNIQUE(membership_id, event_key)` của bảng sự kiện | Một event cho membership có bị ghi lặp theo cùng định danh yêu cầu không? |

Nếu muốn giữ cả lần đã kết thúc và lần tái tham gia mới, thường **không** áp `UNIQUE(user_id, project_id)` cho toàn bảng.

### 5.4. Khóa tự nhiên phải ổn định

Mã người dùng và mã dự án có thể có ý nghĩa nghiệp vụ, nhưng có thể thay đổi theo chính sách hoặc nguồn bên ngoài. Các FK thường nên tham chiếu ID ổn định, và dùng `UNIQUE` để bảo vệ mã nghiệp vụ. Không dùng họ tên hoặc tiêu đề dự án làm khóa quan hệ.

## 6. Vòng đời membership: không phải chỉ có “có hoặc không”

Bài học chọn một vòng đời minh họa:

| `membership_status` | Ý nghĩa | `joined_at` | `ended_at` |
|---|---|---|---|
| `invited` | Đã mời, chưa chấp nhận | `NULL` | `NULL` |
| `active` | Đã chấp nhận, đang có quyền | Có giá trị | `NULL` |
| `suspended` | Đã gia nhập nhưng quyền tạm ngưng | Có giá trị | `NULL` |
| `ended` | Một lần tham gia đã kết thúc sau khi gia nhập | Có giá trị | Có giá trị |
| `cancelled` | Lời mời đã bị hủy trước khi gia nhập | `NULL` | Có giá trị |

Ở đây, `ended_at` của `cancelled` được hiểu là **thời điểm đóng lời mời**, không phải thời điểm rời một tư cách thành viên đã từng hoạt động. Nếu bài toán cần phân biệt hai khái niệm rõ hơn, đặt tên `closed_at` hoặc tách các mốc kết thúc theo loại là phù hợp hơn.

### 6.1. Sơ đồ trạng thái

```mermaid
stateDiagram-v2
    [*] --> invited: tạo lời mời
    invited --> active: chấp nhận
    invited --> cancelled: hủy/hết hạn lời mời
    active --> suspended: tạm ngưng quyền
    suspended --> active: khôi phục
    active --> ended: rời dự án
    suspended --> ended: kết thúc tư cách
    ended --> [*]
    cancelled --> [*]
```

**Không nhất thiết mọi tổ chức có cùng vòng đời.** Chẳng hạn người được thêm trực tiếp có thể đi thẳng sang `active`; lời mời hết hạn có thể là trạng thái `expired` riêng; dự án tạm dừng có thể ảnh hưởng đồng loạt tới thành viên nhưng không đổi từng membership. Khi thiết kế thực tế, phải thống nhất trạng thái/luồng chuyển theo yêu cầu nghiệp vụ.

### 6.2. Hai khái niệm “mở” và “đang hoạt động”

Trong ví dụ:

- **Membership đang mở (open):** `invited`, `active`, `suspended`. Hệ thống chưa đóng lần tham gia/lời mời; không nên có **hai open membership cùng cặp người–dự án**.
- **Membership đang hoạt động (active):** **chỉ** `active`, có quyền theo vai trò hiện tại.

Không được đồng nhất “open” với “có quyền”, vì `invited` chưa chấp nhận còn `suspended` đang bị tạm ngưng.

### 6.3. Tái tham gia

Một người từng có membership `M10` với trạng thái `ended`. Khi được mời lại, hệ thống tạo membership `M23` mới:

```text
User U001 — Project P-OPS
M10: invited=2026-09-01; joined=2026-09-02; ended=2026-11-02
M23: invited=2026-12-05; joined=NULL; ended=NULL; status=invited
```

Lúc đó **hai dòng lịch sử cùng `user_id` và `project_id` là hợp lệ**, miễn chỉ có một dòng **đang mở**. `membership_id` giúp phân biệt sự kiện, quyền cấp và báo cáo của từng lần.

## 7. PostgreSQL: lược đồ hoàn chỉnh có thể thực hành

Chạy các lệnh sau trong **database học tập rỗng**. Chúng bao gồm các bảng đầu mối, bảng liên kết, bảng sự kiện và chỉ mục quan trọng. Các ví dụ phía trước có tính minh họa riêng; không cần tạo các bảng giả định đó trước khi chạy phần này.

### 7.1. Bảng đầu mối

```sql
CREATE TABLE app_users (
    user_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_code TEXT NOT NULL UNIQUE,
    display_name TEXT NOT NULL
        CHECK (char_length(btrim(display_name)) > 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE projects (
    project_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    project_code TEXT NOT NULL UNIQUE,
    title TEXT NOT NULL CHECK (char_length(btrim(title)) > 0),
    archived_at TIMESTAMPTZ
);
```

Đây là những thực thể độc lập; người dùng không bị xóa chỉ vì rời một dự án, và dự án không bị xóa chỉ vì tạm thời chưa có thành viên.

### 7.2. Bảng liên kết có danh tính và bất biến

```sql
CREATE TABLE project_memberships (
    membership_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    user_id BIGINT NOT NULL
        REFERENCES app_users(user_id) ON DELETE RESTRICT,
    project_id BIGINT NOT NULL
        REFERENCES projects(project_id) ON DELETE RESTRICT,

    role TEXT NOT NULL
        CHECK (role IN ('owner', 'editor', 'viewer')),
    membership_status TEXT NOT NULL
        CHECK (membership_status IN (
            'invited', 'active', 'suspended', 'ended', 'cancelled'
        )),

    invited_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    joined_at TIMESTAMPTZ,
    ended_at TIMESTAMPTZ,

    version BIGINT NOT NULL DEFAULT 1 CHECK (version > 0),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),

    CONSTRAINT ck_membership_status_times CHECK (
        (
            membership_status = 'invited'
            AND joined_at IS NULL
            AND ended_at IS NULL
        )
        OR
        (
            membership_status IN ('active', 'suspended')
            AND joined_at IS NOT NULL
            AND joined_at >= invited_at
            AND ended_at IS NULL
        )
        OR
        (
            membership_status = 'ended'
            AND joined_at IS NOT NULL
            AND joined_at >= invited_at
            AND ended_at IS NOT NULL
            AND ended_at >= joined_at
        )
        OR
        (
            membership_status = 'cancelled'
            AND joined_at IS NULL
            AND ended_at IS NOT NULL
            AND ended_at >= invited_at
        )
    )
);
```

Vai trò của các ràng buộc:

- `PRIMARY KEY(membership_id)`: xác định đúng **một lần** tham gia.
- `FOREIGN KEY(user_id)` và `FOREIGN KEY(project_id)`: không tạo membership mồ côi.
- `NOT NULL` và `CHECK`: không cho trạng thái/role ngoài miền, kiểm tra quan hệ giữa trạng thái và mốc thời gian.
- `version`: hỗ trợ **optimistic locking** khi hai tác nhân cùng sửa bản ghi; **không tự tăng** nếu ứng dụng quên cập nhật.
- `updated_at`: chỉ có giá trị mặc định khi tạo; không tự cập nhật vào mọi lệnh `UPDATE` nếu không có logic bổ sung.

Ràng buộc trên bảo vệ **tính hợp lệ của một hàng đã lưu**, nhưng không tự kiểm tra mọi **cạnh chuyển trạng thái**. Ví dụ nó không biết `ended → active` có được phép hay không nếu ai đó trực tiếp sửa `ended_at` thành `NULL`. Luồng nghiệp vụ cần điều phối riêng và hạn chế quyền ghi trực tiếp.

### 7.3. Cấm hai lần liên kết đang mở cùng cặp

```sql
CREATE UNIQUE INDEX uq_open_membership_per_user_project
ON project_memberships (user_id, project_id)
WHERE membership_status IN ('invited', 'active', 'suspended');
```

Đây là **chỉ mục duy nhất có điều kiện (partial unique index)** của PostgreSQL:

- Hai hàng `active` cùng `(user_id, project_id)` bị từ chối.
- Một hàng `invited` và một hàng `suspended` cùng cặp cũng bị từ chối vì **cả hai đều đang mở**.
- Nhiều hàng `ended` hoặc `cancelled` trong quá khứ được phép cùng cặp.
- Sau khi bản ghi cũ chuyển từ `active` sang `ended`, hệ thống có thể tạo **lần mời mới**, nếu không còn dòng mở khác.

Vì hai FK được khai báo `NOT NULL`, tránh được nhiều góc cạnh của so sánh `NULL` trong chỉ mục duy nhất. **Không đổi thành `UNIQUE(user_id, project_id)` toàn bảng** nếu cần lưu những lần gia nhập quá khứ.

### 7.4. Bảng sự kiện của membership

```sql
CREATE TABLE membership_events (
    event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    membership_id BIGINT NOT NULL
        REFERENCES project_memberships(membership_id) ON DELETE RESTRICT,
    actor_user_id BIGINT
        REFERENCES app_users(user_id) ON DELETE RESTRICT,

    event_type TEXT NOT NULL
        CHECK (event_type IN (
            'invited', 'activated', 'suspended', 'resumed',
            'ended', 'cancelled', 'role_changed'
        )),

    from_status TEXT,
    to_status TEXT,
    from_role TEXT,
    to_role TEXT,

    event_key TEXT NOT NULL,
    reason TEXT,
    occurred_at TIMESTAMPTZ NOT NULL DEFAULT now(),

    CONSTRAINT uq_membership_event_request
        UNIQUE (membership_id, event_key)
);
```

Bảng `membership_events` được thiết kế **minh họa**:

- Một membership có nhiều sự kiện; mỗi sự kiện thuộc đúng một membership.
- `event_key` là mã nhận diện thao tác trong **phạm vi membership**, giúp phát hiện gửi lặp **nếu nguồn tạo khóa ổn định**.
- `actor_user_id` có thể `NULL` cho sự kiện tự động/hệ thống; nếu cần phân biệt nhiều loại tác nhân, có thể thiết kế `actor_type` và nguồn thích hợp.
- `from_status`/`to_status` và `from_role`/`to_role` ghi dấu thay đổi; `role_changed` có thể không đổi status.

**Cảnh báo:** `UNIQUE(membership_id, event_key)` chỉ ngăn hai sự kiện cùng khóa trong một membership. Nó **không tự bảo đảm một request từ bên ngoài không tạo hai membership khác nhau**. Nếu muốn idempotency từ bước tạo membership, cần một khóa yêu cầu duy nhất ở cấp phạm vi được chọn, chẳng hạn bảng command/invitation chứa `(project_id, external_request_id)` và bảo vệ bằng `UNIQUE`.

### 7.5. Chỉ mục phục vụ truy vấn phổ biến

```sql
CREATE INDEX idx_membership_project_status
ON project_memberships (project_id, membership_status, membership_id);

CREATE INDEX idx_membership_user_history
ON project_memberships (user_id, project_id, invited_at DESC);

CREATE INDEX idx_membership_events_history
ON membership_events (membership_id, occurred_at, event_id);
```

Các chỉ mục bổ sung không thay thế FK hay ràng buộc trạng thái. Khi tải dữ liệu thật, dùng `EXPLAIN (ANALYZE, BUFFERS)` để đo; tránh tạo quá nhiều chỉ mục nếu ít dùng vì chỉ mục tăng chi phí cập nhật.

## 8. Nạp dữ liệu mẫu để quan sát vòng đời

### 8.1. Người dùng và dự án

```sql
INSERT INTO app_users (user_code, display_name)
VALUES
    ('U001', 'Lan'),
    ('U002', 'Minh'),
    ('U003', 'Hoa');

INSERT INTO projects (project_code, title)
VALUES
    ('P-CRM', 'Quản lý khách hàng'),
    ('P-OPS', 'Vận hành nội bộ');
```

### 8.2. Các lần tham gia có trạng thái khác nhau

Câu lệnh không dựa vào giả định `user_id = 1` hoặc `project_id = 1`: mã nghiệp vụ được dùng để tra ID sinh bởi database.

```sql
INSERT INTO project_memberships
    (user_id, project_id, role, membership_status,
     invited_at, joined_at, ended_at)
SELECT
    u.user_id,
    p.project_id,
    v.role,
    v.membership_status,
    v.invited_at::TIMESTAMPTZ,
    v.joined_at::TIMESTAMPTZ,
    v.ended_at::TIMESTAMPTZ
FROM (
    VALUES
        ('U001', 'P-CRM', 'owner',  'active',
         '2026-10-01 09:00:00+07', '2026-10-01 09:20:00+07', NULL),
        ('U002', 'P-CRM', 'editor', 'invited',
         '2026-12-10 11:00:00+07', NULL, NULL),
        ('U003', 'P-CRM', 'viewer', 'suspended',
         '2026-11-01 09:00:00+07', '2026-11-01 09:30:00+07', NULL),
        ('U001', 'P-OPS', 'editor', 'ended',
         '2026-09-01 09:00:00+07', '2026-09-02 09:00:00+07',
         '2026-11-02 16:00:00+07'),
        ('U001', 'P-OPS', 'editor', 'invited',
         '2026-12-05 10:00:00+07', NULL, NULL),
        ('U002', 'P-OPS', 'viewer', 'cancelled',
         '2026-11-10 10:00:00+07', NULL, '2026-11-11 10:00:00+07')
) AS v(
    user_code, project_code, role, membership_status,
    invited_at, joined_at, ended_at
)
JOIN app_users AS u ON u.user_code = v.user_code
JOIN projects AS p ON p.project_code = v.project_code;
```

Bảng dữ liệu mẫu, diễn đạt theo mã:

| Người dùng | Dự án | Vai trò | Trạng thái | Ý nghĩa |
|---|---|---|---|---|
| U001 – Lan | P-CRM | owner | active | Đã gia nhập, đang có quyền |
| U002 – Minh | P-CRM | editor | invited | Chờ nhận lời mời |
| U003 – Hoa | P-CRM | viewer | suspended | Đã gia nhập, quyền tạm ngưng |
| U001 – Lan | P-OPS | editor | ended | Lần tham gia cũ đã kết thúc |
| U001 – Lan | P-OPS | editor | invited | Được mời trở lại lần mới |
| U002 – Minh | P-OPS | viewer | cancelled | Lời mời cũ đã bị hủy |

**Quan sát:** Lan có **hai hàng cùng cặp User–Project P-OPS**. Điều đó đúng vì một hàng `ended` và một hàng `invited`; chỉ số duy nhất có điều kiện cấm *hai hàng đang mở*, không cấm *lịch sử tái tham gia*.

Bộ dữ liệu mẫu lưu **snapshot trạng thái**, chưa tạo toàn bộ sự kiện tương ứng trong `membership_events`. Khi triển khai hệ thống thật, cần chính sách đồng bộ log hoặc đánh dấu rõ sự kiện nào đến từ nhập dữ liệu lịch sử để tránh hiểu một bảng log rỗng là “không từng có hoạt động”.

## 9. Truy vấn trạng thái hiện tại mà không trộn lịch sử

### 9.1. Liệt kê thành viên thực sự đang có quyền

```sql
SELECT
    p.project_code,
    u.user_code,
    u.display_name,
    pm.role,
    pm.joined_at
FROM project_memberships AS pm
JOIN app_users AS u ON u.user_id = pm.user_id
JOIN projects AS p ON p.project_id = pm.project_id
WHERE pm.membership_status = 'active'
ORDER BY p.project_code, u.user_code;
```

Từ bộ mẫu, chỉ có **Lan – P-CRM**. Minh đang `invited` và Hoa `suspended` **không** được tự coi là có quyền truy cập bình thường.

### 9.2. Tìm các lời mời còn chờ

```sql
SELECT
    p.project_code,
    u.user_code,
    pm.membership_id,
    pm.invited_at
FROM project_memberships AS pm
JOIN app_users AS u ON u.user_id = pm.user_id
JOIN projects AS p ON p.project_id = pm.project_id
WHERE pm.membership_status = 'invited'
ORDER BY pm.invited_at, pm.membership_id;
```

Kết quả có **Minh – P-CRM** và **Lan – P-OPS**. Một lời mời cũ `cancelled` sẽ không còn trong danh sách này.

### 9.3. Xem toàn bộ các lần tham gia của một cặp

```sql
SELECT
    pm.membership_id,
    pm.membership_status,
    pm.invited_at,
    pm.joined_at,
    pm.ended_at
FROM project_memberships AS pm
JOIN app_users AS u ON u.user_id = pm.user_id
JOIN projects AS p ON p.project_id = pm.project_id
WHERE u.user_code = 'U001'
  AND p.project_code = 'P-OPS'
ORDER BY pm.invited_at, pm.membership_id;
```

Truy vấn trả **hai membership khác nhau**: một lần đã kết thúc và một lời mời đang mở. Nếu chỉ dùng `SELECT DISTINCT user_id, project_id`, hệ thống sẽ **mất thông tin về số lần tham gia**.

### 9.4. Thống kê theo trạng thái, giữ cả dự án chưa có thành viên

```sql
SELECT
    p.project_code,
    COUNT(pm.membership_id) FILTER (
        WHERE pm.membership_status = 'active'
    ) AS active_count,
    COUNT(pm.membership_id) FILTER (
        WHERE pm.membership_status = 'invited'
    ) AS invited_count,
    COUNT(pm.membership_id) FILTER (
        WHERE pm.membership_status = 'suspended'
    ) AS suspended_count,
    COUNT(pm.membership_id) FILTER (
        WHERE pm.membership_status IN ('ended', 'cancelled')
    ) AS closed_count
FROM projects AS p
LEFT JOIN project_memberships AS pm
    ON pm.project_id = p.project_id
GROUP BY p.project_id, p.project_code
ORDER BY p.project_code;
```

Với dữ liệu mẫu:

| Dự án | active_count | invited_count | suspended_count | closed_count |
|---|---:|---:|---:|---:|
| P-CRM | 1 | 1 | 1 | 0 |
| P-OPS | 0 | 1 | 0 | 2 |

Dùng `COUNT(pm.membership_id)` là cách an toàn để tránh đếm **một hàng giả có các cột phía phải `NULL`** do `LEFT JOIN` khi dự án chưa có membership. `COUNT(*)` sau `LEFT JOIN` sẽ tính cả hàng đó.

## 10. Chuyển trạng thái phải được kiểm soát như một giao dịch

Bảng có vòng đời riêng không chỉ chứa `status`; ứng dụng phải biết **đường chuyển nào hợp lệ**, cần ai thực hiện và khi nào phải lưu bằng chứng.

Ví dụ “Minh chấp nhận lời mời P-CRM” cần:

1. Tìm **đúng `membership_id` của lời mời**, không phải cập nhật mọi hàng có cùng cặp.
2. Kiểm tra trạng thái hiện tại `invited` và người thực hiện có quyền.
3. Cập nhật `membership_status` thành `active`, thiết lập `joined_at`, tăng `version`.
4. Ghi sự kiện `activated` gắn với chính membership đó.
5. Coi toàn bộ thay đổi là **một transaction**: nếu ghi trạng thái và ghi sự kiện không cùng thành công, rollback.

### 10.1. Mẫu SQL tham số hóa có kiểm tra version

Dưới đây là **câu lệnh dành cho driver PostgreSQL hỗ trợ tham số `$1`, `$2`, ...**; không phải script psql độc lập với các tham số chưa được bind.

```sql
BEGIN;

WITH changed AS (
    UPDATE project_memberships
    SET membership_status = 'active',
        joined_at = now(),
        version = version + 1,
        updated_at = now()
    WHERE membership_id = $1
      AND membership_status = 'invited'
      AND version = $2
    RETURNING membership_id
)
INSERT INTO membership_events
    (membership_id, actor_user_id, event_type,
     from_status, to_status, event_key, reason)
SELECT
    membership_id,
    $3::BIGINT,
    'activated',
    'invited',
    'active',
    $4::TEXT,
    'Thành viên chấp nhận lời mời'
FROM changed;

-- Ứng dụng phải kiểm tra INSERT tạo đúng 1 event.
-- Nếu 0: không còn invitation ở version mong đợi => ROLLBACK.
-- Nếu 1: có thể COMMIT khi mọi quy tắc khác cũng PASS.

COMMIT;
```

Ở mức ứng dụng:

- `$1` là `membership_id`; `$2` là version đã đọc; `$3` là actor; `$4` là khóa yêu cầu cho event.
- Nếu transaction gặp lỗi `UNIQUE`, deadlock hoặc lỗi khác, **không** được trả về thành công trước khi biết kết quả đã commit.
- Nếu `UPDATE` khớp **0 hàng**, không được hiểu là đã chấp nhận thành công; có thể membership đã thay đổi, hết hạn hoặc version cũ.
- Nếu sự kiện bị trùng `(membership_id, event_key)`, câu lệnh thất bại và transaction sẽ rollback. Không nên tự động chuyển sang `DO NOTHING` rồi giả định yêu cầu lặp giống hệt yêu cầu gốc.

Cơ sở dữ liệu bảo đảm **tính nguyên tử trong cùng transaction**. Nó không tự quyết định ai được phép chấp nhận lời mời hoặc owner nào được đổi vai trò; phần phân quyền phải được thực thi ở lớp nghiệp vụ hoặc tầng database được thiết kế tương ứng.

### 10.2. Không cho quay ngược tùy tiện

Một câu `UPDATE` không có điều kiện trạng thái có thể đổi `ended → active`, đồng thời xóa `ended_at`; ràng buộc `CHECK` trên một hàng vẫn có thể cho qua nếu tất cả các cột cuối cùng phù hợp `active`.

Nếu nghiệp vụ coi `ended` là cuối một **lần tham gia**, cách đúng thường là tạo **membership mới** sau khi kết thúc, không “hồi sinh” hàng lịch sử. Hãy kiểm soát chuyển trạng thái bằng dịch vụ, stored procedure hoặc cơ chế cho phép ghi có giới hạn.

### 10.3. Thay đổi vai trò thuộc membership, không thuộc user

Lan có thể làm `owner` trong P-CRM và `editor` trong P-OPS. Khi vai trò thay đổi:

- Chỉ đổi `role` của membership đang mở đúng dự án.
- Tăng `version`, cập nhật `updated_at`.
- Ghi event `role_changed` với `from_role` và `to_role` nếu cần audit.
- Không đổi quyền toàn cục của User khi nghiệp vụ chỉ đổi quyền trong một Project.

Một quy tắc như **“dự án phải luôn có ít nhất một owner đang active”** không được bảo đảm bằng `CHECK(role IN (...))` vì phụ thuộc **nhiều hàng**. Cần transaction/khóa hoặc logic database nâng cao để xử lý an toàn khi nhiều owner cùng bị giảm quyền hoặc rời dự án.

## 11. Ghi đồng thời và tính duy nhất của liên kết đang mở

### 11.1. Vì sao kiểm tra trước ở ứng dụng không đủ?

Hai quản trị viên đồng thời mời Minh vào cùng dự án:

```mermaid
sequenceDiagram
    participant A as Quản trị viên A
    participant B as Quản trị viên B
    participant DB as PostgreSQL

    A->>DB: SELECT có membership open?
    DB-->>A: Chưa thấy
    B->>DB: SELECT có membership open?
    DB-->>B: Chưa thấy
    A->>DB: INSERT membership invited
    DB-->>A: Thành công
    B->>DB: INSERT membership invited
    DB-->>B: Unique violation (23505)
```

Nếu thiếu `uq_open_membership_per_user_project`, cả hai lần chèn có thể cùng thành công; hệ thống sẽ có **hai lời mời mở** đến cùng người và dự án.

**Chỉ mục unique một phần bảo vệ bất biến tại database**, kể cả khi hai giao dịch cùng đọc “chưa có” trước khi ghi. Ứng dụng vẫn cần xử lý `23505` theo nghiệp vụ: trả kết quả đã có, báo trùng lời mời hoặc yêu cầu người dùng kiểm tra tình trạng hiện tại.

### 11.2. Trường hợp tái tham gia sau khi đã kết thúc

Giả sử Lan có membership cũ `ended`. Có thể thêm hàng `invited` mới vì chỉ mục một phần không kiểm soát hàng `ended`. Nhưng nếu một worker khác cũng đang tạo lời mời mới, chỉ một hàng **open** cùng cặp được chấp nhận.

**Không dùng `DELETE` membership cũ chỉ để cho phép tạo mới.** Cách đó phá lịch sử và có thể làm các bản ghi log/ủy quyền tham chiếu trở thành mồ côi. Dùng trạng thái đóng và unique index theo tập trạng thái mở phù hợp.

### 11.3. Optimistic locking không thay thế unique index

`WHERE membership_id = $1 AND version = $2` giúp tránh hai cập nhật trên **cùng một hàng** ghi đè nhau không kiểm soát. Nhưng nếu hai request cố **tạo hai hàng mới**, chưa có hàng chung để kiểm tra version. Unique index trên cặp FK với trạng thái mở giải quyết **bất biến xuyên nhiều hàng**.

Hai cơ chế phục vụ hai vấn đề khác nhau, thường cần phối hợp.

### 11.4. Chuyển trạng thái và tạo mới trong một transaction

Khi cần “kết thúc membership hiện tại và mời lại ngay”, các bước nên được điều phối cùng transaction nếu hành động nghiệp vụ là một thao tác nguyên tử:

1. Xác định đúng membership đang mở.
2. Kiểm tra quyền và điều kiện đóng; cập nhật trạng thái `ended` (nếu đã gia nhập) hoặc `cancelled` (nếu chỉ là lời mời).
3. Ghi event kết thúc/hủy.
4. Chèn membership mới `invited` và sự kiện tạo lời mời.
5. Commit nếu tất cả thành công; rollback nếu bất kỳ bước nào vi phạm constraint.

Nếu sự kiện phát tới dịch vụ thông báo hoặc search ngoài database, cần có cơ chế phát đáng tin cậy như **outbox** để không gửi email thành công cho một transaction bị rollback.

## 12. Lịch sử: snapshot hiện tại khác nhật ký sự kiện

Một bảng membership chứa `status` hiện tại, `invited_at`, `joined_at` và `ended_at` cung cấp **mốc chính** của một lần tham gia. Nhưng nó không cho biết:

- Trong kỳ tham gia này, đã tạm ngưng bao nhiêu lần?
- Ai đổi vai trò từ `viewer` sang `editor` và thời điểm nào?
- Lý do nào khiến quyền bị khôi phục?
- Đã xảy ra những lần cập nhật thất bại nào và có được retry không?

Đó là lý do bảng sự kiện có giá trị.

### 12.1. Một event thay đổi trạng thái

```sql
INSERT INTO membership_events
    (membership_id, actor_user_id, event_type,
     from_status, to_status, event_key, reason)
SELECT
    pm.membership_id,
    actor.user_id,
    'suspended',
    'active',
    'suspended',
    'suspend-U001-P-CRM-20261215',
    'Tạm ngưng theo yêu cầu quản trị'
FROM project_memberships AS pm
JOIN app_users AS u ON u.user_id = pm.user_id
JOIN projects AS p ON p.project_id = pm.project_id
JOIN app_users AS actor ON actor.user_code = 'U003'
WHERE u.user_code = 'U001'
  AND p.project_code = 'P-CRM'
  AND pm.membership_status = 'active';
```

**Đoạn trên chỉ minh họa cấu trúc bản ghi event, không phải cách thay đổi trạng thái hoàn chỉnh.** Nếu chạy riêng, nó ghi event `suspended` mà membership vẫn `active`, làm nhật ký không khớp snapshot. Trong hệ thống thật, cập nhật membership và ghi event **phải cùng transaction**, và cần kiểm tra quyền của actor (ví dụ người bị suspend không được tự phân quyền không hợp lệ).

### 12.2. Lịch sử không nên suy ra từ `updated_at`

`updated_at` bị ghi đè mỗi lần cập nhật. Nó là **dấu mốc cuối**, không phải danh sách sự kiện. Nếu cần audit, lưu **event_id**, **membership_id**, tác nhân, thời điểm, lý do, thay đổi trước/sau, mã yêu cầu và có thể mã giao dịch theo yêu cầu kiểm toán.

Tùy mức độ nhạy cảm, cần cân nhắc tính bất biến của event log, phân quyền ghi/xóa, lưu trữ dài hạn, quyền riêng tư và đối soát. Một bảng sự kiện do ứng dụng có thể tự sửa/xóa không tự động là nhật ký kiểm toán đáng tin tuyệt đối.

### 12.3. Status hiện tại và sự kiện lịch sử cần đối soát

Có thể kiểm tra những tình huống:

- Membership `active` nhưng không có event `activated` trong hệ thống mới: có thể là do import snapshot, hoặc lỗi ghi log.
- Event `ended` thành công nhưng membership vẫn `active`: nguy cơ transaction không nguyên tử hoặc nhập sai.
- Hai event cùng `event_key`: cần kiểm tra idempotency.
- `ended_at` sớm hơn `joined_at`: vi phạm miền dữ liệu; `CHECK` trong schema đã chặn.

Không nên suy rằng event log luôn đầy đủ khi hệ thống chưa bắt buộc nó ngay từ đầu. Nếu dữ liệu legacy thiếu lịch sử, cần ghi **nguồn gốc và giới hạn của dữ liệu được tái dựng**.

## 13. Hiệu lực theo thời gian: chỉ một membership mở chưa đủ?

`uq_open_membership_per_user_project` ngăn **hai hàng đang mở** nhưng **không kiểm tra lịch sử có khoảng thời gian giao nhau hay không**.

Ví dụ do nhập dữ liệu lịch sử sai:

```text
M01: user=U001, project=P-CRM, joined=01/10, ended=20/10
M02: user=U001, project=P-CRM, joined=15/10, ended=31/10
```

Cả hai có trạng thái `ended` nên **không thuộc partial unique index**. Tuy nhiên, nếu yêu cầu nghiệp vụ là “mỗi người chỉ có một kỳ tham gia có hiệu lực tại một thời điểm”, hai khoảng trên **xung đột trong các ngày 15–20/10**.

### 13.1. Phân biệt ba loại quy tắc thời gian

| Quy tắc | Công cụ phù hợp |
|---|---|
| Tối đa một membership **đang mở** | Partial unique index theo trạng thái mở |
| Không có hai membership **có khoảng hiệu lực giao nhau**, kể cả lịch sử | Kiểm tra khoảng thời gian với transaction hoặc exclusion constraint trong PostgreSQL khi mô hình phù hợp |
| Lấy **membership có hiệu lực tại thời điểm T** | Truy vấn khoảng thời gian nửa mở `[start, end)` và logic trạng thái |

Với PostgreSQL có hỗ trợ kiểu khoảng `tstzrange` và `EXCLUDE USING gist` (thường cần tiện ích `btree_gist` cho so sánh bằng trên khóa số), có thể thực thi quy tắc không giao nhau cho một cặp khóa. Tuy nhiên, đây là **thiết kế bổ sung** cần định nghĩa rõ thời điểm hiệu lực:

- Lời mời `invited` có được coi là “tư cách thành viên đã có hiệu lực” không?
- `suspended` có còn chiếm kỳ tham gia không?
- Có cho phép hai invitation nối tiếp nhau trước khi chấp nhận không?
- Khoảng kết thúc có bao gồm đúng thời điểm cuối không?

Không nên gắn một exclusion constraint lên `invited_at` và `ended_at` mà chưa trả lời những câu hỏi đó. Có thể bổ sung `valid_from`, `valid_to` và quy ước **[bắt đầu, kết thúc)** để tránh xung đột ở ranh giới hai kỳ liền nhau.

### 13.2. Khi cần biết “vai trò tại thời điểm T”

Nếu membership có thể thay đổi `role` nhiều lần, cột `role` hiện tại **không cho biết** vai trò tại một thời điểm quá khứ. Muốn tái dựng quyền lịch sử, cần event log đủ độ tin cậy hoặc bảng phiên bản `membership_role_periods` với khoảng hiệu lực không chồng lấn.

Điều này đặc biệt quan trọng với phân quyền, kiểm toán và tính phí dựa trên số ngày thành viên giữ một vai trò.

## 14. Xóa, lưu trữ và trách nhiệm giữ lịch sử

Không phải mọi quan hệ N:M nên được xóa hàng liên kết khi người dùng bấm “rời”.

| Tình huống | Hành vi thường cân nhắc | Lý do |
|---|---|---|
| Danh sách tag gắn vào bài viết, không cần lịch sử | `DELETE` bảng nối | Liên kết chỉ là trạng thái hiện tại |
| Membership đang hoạt động, phải giữ bằng chứng đã tham gia | `UPDATE status='ended'` | Giữ kỳ tham gia và event |
| Lời mời chưa nhận, đã bị thu hồi | `UPDATE status='cancelled'` | Phân biệt “không từng mời” với “đã mời rồi hủy” |
| Dòng đơn hàng đã chốt giao dịch | Không xóa vật lý tùy tiện | Bảo toàn số lượng, giá bán và lịch sử đối soát |
| Project bị archived | Thay đổi khả năng thao tác/quyền truy cập, giữ tham chiếu | Không tự động xóa toàn bộ lịch sử |

Trong schema minh họa, `ON DELETE RESTRICT` bảo vệ User và Project nếu còn membership. Đó là một lựa chọn phục vụ lịch sử; nếu hệ thống bắt buộc xóa dữ liệu cá nhân theo chính sách, cần một **quy trình riêng** kết hợp ẩn danh, xóa theo phạm vi, lưu trữ bắt buộc và điều chỉnh FK có kiểm soát.

### 14.1. Khi nào `ON DELETE CASCADE` có thể hợp lý?

Với bảng liên kết thuần túy không giữ lịch sử, việc xóa đối tượng đầu mối có thể kéo theo xóa hàng nối. Nhưng với membership có sự kiện kiểm toán, việc dùng `CASCADE` từ Project đến toàn bộ membership có thể xóa cả lịch sử. Chọn hành vi FK theo **vòng đời dữ liệu** chứ không theo thói quen.

### 14.2. Soft delete không đồng nghĩa kết thúc nghiệp vụ

Một cột `deleted_at` nói bản ghi bị ẩn/đánh dấu xóa; `ended_at` nói **lần tham gia kết thúc**. Hai khái niệm có thể khác nhau. Không nên dùng một cột chung để diễn đạt hai ý nếu hệ thống cần phân biệt.

Nếu đã sử dụng `status='ended'`, hãy quy định rõ người dùng còn được nhìn thấy bản ghi nào, quyền bị thu hồi khi nào và có cần chặn mọi thao tác sau kết thúc không.

## 15. Ràng buộc bất biến và điều gì vượt ngoài một hàng?

Các ràng buộc có thể được chia thành hai lớp:

**Bất biến cấp hàng hoặc khóa:**

- `NOT NULL` cho User/Project, role, trạng thái.
- `CHECK` cho miền vai trò và sự tương thích giữa status và ngày giờ.
- `FOREIGN KEY` để không có liên kết mồ côi.
- Partial unique index cho tối đa một open membership trên một cặp.

**Bất biến liên hàng hoặc liên quy trình:**

- Dự án luôn có ít nhất một owner đang active.
- Một User không có hai khoảng membership lịch sử chồng lấn.
- Chỉ người có quyền `owner` mới được đổi role `owner`.
- Nếu dự án đã archived, không được tạo invitation mới.
- Mọi chuyển trạng thái phải có sự kiện log tương ứng.
- Một request API không được tạo hai lời mời nếu bị gửi lại sau lỗi mạng.

`CHECK` PostgreSQL trên một hàng không phù hợp để kiểm tra tùy ý dữ liệu ở các hàng khác. Các bất biến liên hàng cần **transaction, khóa, mức cô lập, chỉ mục phù hợp, trigger/procedure hoặc kiến trúc nghiệp vụ**. Chọn kỹ chiến lược để tránh hai transaction đồng thời cùng thấy “vẫn còn một owner” rồi cùng xóa owner cuối cùng.

### 15.1. Rủi ro khi cập nhật status nhưng không cập nhật mốc thời gian

Ví dụ các lệnh sai:

```sql
-- Sai theo CHECK đã định: active bắt buộc có joined_at.
UPDATE project_memberships
SET membership_status = 'active'
WHERE membership_status = 'invited';

-- Sai theo CHECK đã định: ended bắt buộc có ended_at.
UPDATE project_memberships
SET membership_status = 'ended'
WHERE membership_status = 'suspended';
```

Các lệnh trên cố ý minh họa lỗi; không dùng trong môi trường đang chứa dữ liệu cần bảo vệ. Trạng thái và mốc thời gian phải được cập nhật **đồng bộ và có điều kiện**.

### 15.2. Ràng buộc không chứng minh toàn bộ câu chuyện

Một hàng `active` có `joined_at` hợp lệ chỉ chứng minh **biểu diễn hiện tại không vi phạm CHECK**. Nó không chứng minh:

- Người dùng đã thật sự bấm chấp nhận.
- Invitation đã được gửi đến đúng địa chỉ.
- Quyền `owner` được một quản trị viên có thẩm quyền cấp.
- Dữ liệu đã được đồng bộ tới cache/authorization service.

Cần sự kiện, xác thực người dùng, phân quyền, log và phương án khôi phục phù hợp. **Đúng schema là cần thiết, không phải toàn bộ đúng nghiệp vụ**.

## 16. Chỉ mục và hiệu năng khi bảng liên kết lớn dần

Một bảng liên kết có thể trở thành bảng nhiều ghi nhất: mời, đổi vai trò, truy vấn danh sách thành viên, kiểm quyền cho mỗi request, ghi event.

Các đường đọc phổ biến và chỉ mục:

| Câu hỏi | Điều kiện SQL | Chỉ mục có thể phục vụ |
|---|---|---|
| Danh sách thành viên dự án | `project_id` + `membership_status` | `idx_membership_project_status` |
| Một User có đang active trong dự án? | `user_id` + `project_id` + `status='active'` | Unique partial index cho cặp đang mở |
| Lịch sử tham gia của User | `user_id` + `project_id` + `invited_at` | `idx_membership_user_history` |
| Nhật ký đổi trạng thái của một membership | `membership_id` + thời điểm | `idx_membership_events_history` |
| Đếm active theo dự án | `project_id`, filter status | Chỉ mục theo project/status hoặc kế hoạch tổng hợp thích hợp |

`PRIMARY KEY` và `UNIQUE` của PostgreSQL tạo chỉ mục hỗ trợ ràng buộc; **FOREIGN KEY phía con không mặc nhiên tạo chỉ mục riêng**. Chỉ mục thêm làm tăng chi phí `INSERT`, `UPDATE` và dung lượng, nên cần kiểm tra với dữ liệu và kế hoạch truy vấn thật.

### 16.1. Tránh nạp toàn bộ lịch sử để kiểm tra quyền hiện tại

```sql
SELECT EXISTS (
    SELECT 1
    FROM project_memberships
    WHERE user_id = $1
      AND project_id = $2
      AND membership_status = 'active'
) AS can_access;
```

Đây là cách kiểm tra **quan hệ active có tồn tại** bằng SQL tham số hóa, thuận tiện cho index; nhưng **quyền cụ thể** còn tùy `role` và quy tắc dự án. Không được diễn giải `EXISTS(active)` thành “được thực hiện mọi thao tác”.

### 16.2. Cẩn thận với `JOIN` nhân số liệu

Nếu nối `projects → project_memberships → membership_events`, mỗi membership có thể xuất hiện nhiều lần khi có nhiều event.

Ví dụ một dự án có 3 membership, mỗi membership có 4 event; truy vấn `COUNT(pm.membership_id)` sau khi JOIN events có thể trả **12** thay vì **3**. Khi cần số thành viên, hãy:

- Đếm từ `project_memberships` trước khi nối events.
- Hoặc dùng `COUNT(DISTINCT pm.membership_id)` khi phù hợp.
- Hoặc tổng hợp từng bảng con thành tập trung gian, rồi mới nối về Project.

Không dùng `DISTINCT` như một cách chữa chung cho mọi báo cáo: nếu muốn đếm **số lần tham gia** hoặc **số sự kiện**, cần chọn đúng đơn vị đếm.

## 17. Khi bảng liên kết cần thêm những bảng con khác

Đừng chuyển tất cả thông tin liên quan đến membership thành hàng chục cột trên một bảng.

Giả sử tính năng phát triển:

- Một membership có **nhiều phiên đăng nhập** theo dự án.
- Có **nhiều quyền cấp riêng** ngoài vai trò chuẩn.
- Có **nhiều lần tạm ngưng** và thông báo.
- Có **nhiều yêu cầu phê duyệt** với người duyệt và lý do.

Khi đó mô hình có thể mở rộng:

```mermaid
flowchart TD
    U["User"] --> M["ProjectMembership<br/>identity + current state"]
    P["Project"] --> M
    M --> E["MembershipEvent<br/>0..N"]
    M --> G["MembershipGrant<br/>0..N"]
    M --> R["MembershipReview<br/>0..N"]
```

**Tiêu chí tách bảng:**

1. Thông tin đó có thể có **nhiều bản ghi** cho cùng membership hay không?
2. Nó có **vòng đời và quyền ghi riêng** không?
3. Có cần **truy vết lịch sử** và cập nhật độc lập không?
4. Có phụ thuộc vào tất cả thuộc tính của membership hay chỉ một phần?
5. Có trường thông tin nhạy cảm cần giới hạn truy cập và thời gian lưu giữ riêng không?

Nếu có, bảng con với FK tới `membership_id` có thể đúng hơn việc dùng các cột `reason_1`, `reason_2` hoặc nhét chuỗi sự kiện vào `TEXT`.

### 17.1. Bảng liên kết không phải nơi lưu mọi thứ

Tránh đưa `user.display_name` hoặc `project.title` vào membership như một bản sao liên tục được cập nhật nếu không có nhu cầu lịch sử. Những thuộc tính hiện tại thuộc thực thể đầu mối, có thể lấy bằng `JOIN`.

Ngược lại, nếu cần lưu **tên hiển thị tại thời điểm cấp chứng chỉ** hoặc **giá đã chốt của một dòng đơn**, snapshot lịch sử có thể hợp lý — phải đặt tên và vòng đời rõ ràng để không nhầm với giá trị hiện tại.

## 18. Áp dụng vào các bài toán khác

### 18.1. Học viên – khóa học – đăng ký học

`Student ↔ Course` là N:M. Nếu chỉ lưu đang học hay không, `PRIMARY KEY(student_id, course_id)` có thể đủ. Nhưng khi cần `enrolled_at`, `grade`, `payment_status`, `progress`, `withdrawn_at` và đăng ký lại ở học kỳ khác, **Enrollment** là một thực thể liên kết có vòng đời riêng.

Câu hỏi khóa:

- Một học viên được đăng ký **nhiều lần cùng khóa học** ở các học kỳ khác nhau không?
- Nếu có, khóa cần `term_id` hay `enrollment_id` và quy tắc `UNIQUE` theo kỳ?
- Điểm số thuộc bản Enrollment hay thuộc Student/Course?
- Khi rút học, cần giữ lịch sử điểm và thanh toán không?

### 18.2. Đơn hàng – sản phẩm – dòng đơn hàng

`Order ↔ Product` là N:M. `OrderItem` chứa:

- `quantity` thuộc **lần sản phẩm xuất hiện trong đơn**.
- `unit_price_at_purchase` là **giá đã chốt**, không lấy lại từ giá hiện tại của Product.
- `discount_amount`, `tax_amount`, `fulfilment_status` hoặc `returned_quantity` tùy bài toán.

Nếu từng dòng hàng có quá trình giao vận, trả hàng, đổi trả riêng, dòng đơn có thể cần **`order_item_id`** bất biến thay vì chỉ cặp `(order_id, product_id)`, vì cùng sản phẩm có thể xuất hiện nhiều dòng với điều kiện khác nhau. Các sự kiện giao hàng/hoàn trả có thể nằm ở bảng con của `OrderItem`.

**Chú ý:** trạng thái thanh toán của toàn đơn hoặc phiếu thanh toán không tự nhiên thuộc từng dòng hàng; phải phân định phạm vi nghiệp vụ trước khi thêm thuộc tính.

### 18.3. Nhân viên – dự án – phân công công việc

`Employee ↔ Project` là N:M, nhưng `Assignment` có `allocation_percent`, `assigned_from`, `assigned_to`, `role`, `approved_by`. Hai lần phân công khác nhau cho cùng người–dự án có thể hợp lệ ở các kỳ không chồng lấn.

Khi đó chỉ `UNIQUE(employee_id, project_id)` toàn bảng là quá chặt. Cần xác định “tối đa một phân công **đang có hiệu lực**” hay “tổng tỷ lệ phân công ở tất cả dự án không vượt 100%”. Quy tắc tổng tỷ lệ không giải quyết được bằng `UNIQUE`; nó đòi hỏi transaction và kiểm tra liên hàng.

### 18.4. Người dùng – nhóm quyền

`User ↔ Group` có thể là bảng nối đơn giản nếu chỉ là danh sách nhóm hiện tại. Nếu phải kiểm toán ai cấp quyền, lúc nào hết hạn và lý do thu hồi, `GroupMembership` nên có ID, trạng thái, `granted_by`, `valid_until` và event riêng.

**Bài học chung:** cùng là N:M ở mức sơ đồ ERD nhưng **cách định danh một lần liên kết, quy tắc trùng lặp và vòng đời** phụ thuộc ngữ nghĩa nghiệp vụ.

## 19. Chuyển từ bảng nối đơn giản sang thực thể có lịch sử

Giả sử hệ thống cũ có `user_project_links(user_id, project_id)` với khóa chính ghép, chưa có role và trạng thái. Muốn chuyển sang `project_memberships` có ID, thuộc tính và lịch sử:

### 19.1. Quy trình migration

1. **Thống nhất quy tắc:** liên kết cũ có được xem là `active` không? Có biết ngày gia nhập, vai trò hay người mời không?
2. **Giữ nguồn gốc:** nếu không biết `joined_at` thật, đừng bịa rằng bằng thời điểm hiện tại; có thể dùng một cột/nguồn ghi rõ `legacy_imported_at` và mô hình trạng thái thích hợp hơn.
3. **Tạo lược đồ mới:** bảng membership và ràng buộc/unique đúng.
4. **Backfill có kiểm soát:** ánh xạ từng cặp cũ thành membership ID mới; không nhân bản hoặc làm mất quan hệ.
5. **Chuyển FK từ các bảng liên quan:** nếu trước kia bảng con tham chiếu hai FK, cân nhắc thêm `membership_id` và đối soát.
6. **Đồng bộ trong giai đoạn chuyển tiếp:** nếu ứng dụng vẫn ghi bảng cũ, cần chiến lược tránh dữ liệu lệch trong lúc backfill.
7. **Chuyển luồng đọc/ghi:** kiểm thử lại quyền, đếm số liên kết, lịch sử và xử lý lỗi.
8. **Dừng đường ghi cũ và theo dõi:** sau khi dữ liệu/ứng dụng ổn định mới bỏ bảng/cột cũ theo kế hoạch.

### 19.2. Không bịa dữ liệu lịch sử

Nếu bảng cũ chỉ lưu “Lan hiện đang thuộc P-CRM” thì **không thể suy ra chắc chắn** Lan được mời ngày nào, ai mời hoặc từng bị tạm ngưng mấy lần. Việc điền thời điểm migration vào `joined_at` có thể tạo lịch sử giả.

Có thể:

- Lưu `source = 'legacy'` và `imported_at` riêng.
- Dùng `joined_at` chưa biết nếu schema được điều chỉnh để hỗ trợ dữ liệu cũ một cách hợp lệ.
- Giữ bản snapshot nguồn cùng giới hạn dữ liệu.
- Không phát sinh event `activated` giả nếu không có bằng chứng về sự kiện thực.

**Lược đồ học tập ở phần 7 cố ý yêu cầu `active` phải có `joined_at`**. Vì vậy, muốn nhập dữ liệu cũ không có ngày, **phải thiết kế phương án migration đáp ứng ràng buộc hoặc thay đổi schema có chủ đích**, không lách `CHECK` bằng cách gán ngày ngẫu nhiên.

## 20. Những lỗi thiết kế phổ biến

| Sai lầm | Hậu quả | Cách thiết kế phù hợp |
|---|---|---|
| Coi bảng liên kết chỉ là hai FK dù quan hệ có role, trạng thái, lịch sử | Không thể phân biệt các lần tham gia hay truy vết thay đổi | Mô hình `Membership`/`Enrollment` như thực thể liên kết |
| Đặt `role` trong `app_users` | Một người chỉ có một role trên mọi dự án | Đặt `role` trong membership theo dự án |
| Dùng `PRIMARY KEY(user_id, project_id)` dù cần tái gia nhập và giữ lịch sử | Không lưu được hai lần liên kết cùng cặp | ID riêng hoặc khóa có chiều thời gian phù hợp |
| Dùng `membership_id` nhưng quên ràng buộc không trùng open | Có thể có hai lời mời/quan hệ active cùng cặp | Partial unique index hoặc cơ chế tương đương |
| Cho tất cả hàng `ended` bị xóa ngay | Mất dữ liệu kiểm toán và lịch sử | Giữ trạng thái đóng theo chính sách |
| Coi `suspended` là `ended` | Mất thông tin quyền tạm ngưng có thể khôi phục | Định nghĩa state machine rõ ràng |
| Coi `invited` là `active` khi phân quyền | Người chưa nhận lời có thể có quyền | Chỉ cấp quyền khi trạng thái cho phép |
| Chỉ lưu một `updated_at` và gọi đó là audit | Không biết các lần đổi vai trò/trạng thái | Bảng event/phiên bản có nguồn |
| Ghi membership và event ở hai transaction riêng | Snapshot và log có thể lệch | Ghi nguyên tử hoặc cơ chế nhất quán đáng tin |
| `SELECT` trước rồi `INSERT` và tin không thể trùng | Race condition khi có hai lời mời cùng lúc | Unique index tại database + xử lý xung đột |
| Dùng partial unique cho open nhưng tưởng lịch sử không thể chồng lấn | Các kỳ `ended` có thể overlap | Ràng buộc khoảng hiệu lực nếu cần |
| Xóa Project với `CASCADE` không kiểm soát | Mất membership và lịch sử | Chính sách xóa/lưu trữ phù hợp |
| `JOIN` bảng events rồi đếm membership bằng `COUNT(*)` | Đếm thừa theo số event | Đếm từ membership hoặc tổng hợp trước |
| Dùng role `owner` mà không bảo vệ owner cuối cùng | Có thể để dự án không ai quản trị | Transaction + kiểm tra liên hàng phù hợp |

## 21. Bài tập áp dụng có đáp án

### Bài 1 — Bảng nối hay thực thể liên kết?

Hệ thống blog chỉ cần biết bài viết nào có tag nào; không cần ngày gắn tag, ai gắn, hay lịch sử. Nên chọn gì?

**Đáp án:** Một bảng nối thuần túy `post_tags(post_id, tag_id)` với khóa ghép thường đủ. Không phải mọi N:M đều cần bảng event hay state machine.

### Bài 2 — Thuộc tính thuộc đâu?

Một nhân viên giữ role `reviewer` trong dự án A và `developer` trong dự án B. `role` thuộc bảng nhân viên hay bảng liên kết?

**Đáp án:** Thuộc bản ghi liên kết `EmployeeProjectAssignment`, vì vai trò thay đổi theo **cặp nhân viên–dự án**.

### Bài 3 — Vì sao khóa ghép không đủ?

Lan tham gia dự án P-OPS từ tháng 9 đến tháng 11 rồi được mời lại tháng 12. Tại sao `PRIMARY KEY(user_id, project_id)` không lưu cả hai đợt?

**Đáp án:** Hai hàng có cùng cặp khóa, vi phạm khóa chính ghép. Cần `membership_id` riêng hoặc một khóa kết hợp chiều lần tham gia/thời gian, cùng quy tắc không trùng open.

### Bài 4 — Partial unique index

Với chỉ mục unique trên `(user_id, project_id)` khi trạng thái trong `('invited','active','suspended')`, một cặp người–dự án có `ended` và `invited` cùng lúc được không? Hai dòng `invited` được không?

**Đáp án:** `ended` + `invited` **được**; hai dòng `invited` **không được**. Chỉ số ràng buộc tập các hàng **đang mở**.

### Bài 5 — Kiểm tra quyền

Một membership có role `owner` nhưng status `suspended`. Có nên cấp quyền owner như đang `active` không?

**Đáp án:** Không. Phải xét cả **trạng thái hiện tại** và **role**. Trong quy tắc bài học, `suspended` không có quyền bình thường dù role vẫn giữ nguyên.

### Bài 6 — Mốc thời gian và trạng thái

Bản ghi có `membership_status='active'` nhưng `joined_at=NULL` có hợp lệ theo `ck_membership_status_times` không?

**Đáp án:** Không. Trạng thái `active` yêu cầu `joined_at IS NOT NULL`, `joined_at >= invited_at` và `ended_at IS NULL`.

### Bài 7 — Event độc lập với snapshot

Worker ghi event `ended` thành công nhưng lỗi khi đổi membership từ `active` sang `ended`. Hệ thống có thể xảy ra điều gì?

**Đáp án:** Lịch sử báo đã kết thúc nhưng snapshot vẫn active. Ghi cả thay đổi membership và event **trong cùng transaction** để commit hoặc rollback cùng nhau.

### Bài 8 — Optimistic locking

Hai quản trị viên cùng đọc membership version 4, rồi gửi yêu cầu cập nhật với `WHERE version=4`. Vì sao cần kiểm tra số hàng cập nhật?

**Đáp án:** Một cập nhật có thể thành công và tăng version lên 5; yêu cầu còn lại cập nhật **0 hàng**. Nó phải báo xung đột/đọc lại theo nghiệp vụ, không mặc định thành công.

### Bài 9 — Đếm nhầm do join

Một membership có 5 event. Nếu `JOIN membership_events` rồi `COUNT(membership_id)`, một membership này có thể được đếm bao nhiêu lần?

**Đáp án:** Có thể bị đếm **5 lần** nếu `JOIN` tạo một hàng kết quả cho mỗi event. Muốn đếm membership, tổng hợp ở bảng membership hoặc `COUNT(DISTINCT membership_id)` khi phù hợp.

### Bài 10 — Hai membership lịch sử overlap

Hai dòng cùng người–dự án đều `ended` nhưng kỳ hiệu lực giao nhau một tuần. Unique partial index trên trạng thái mở có phát hiện không?

**Đáp án:** Không. Hai dòng `ended` nằm ngoài chỉ mục đó. Nếu cần cấm overlap trong lịch sử, phải bổ sung cơ chế kiểm tra khoảng thời gian có hiệu lực.

### Bài 11 — Owner cuối cùng

Project có hai owner đang active. Hai transaction đồng thời mỗi cái định hạ quyền một owner sau khi kiểm tra “vẫn còn một owner khác”. Rủi ro là gì?

**Đáp án:** Cả hai cùng thấy điều kiện hợp lệ, rồi cùng hạ quyền, khiến dự án không còn owner. Cần khóa/mức cô lập và logic giao dịch hoặc ràng buộc nâng cao để bảo vệ bất biến liên hàng.

### Bài 12 — Migration thiếu lịch sử

Bảng legacy chỉ có `user_id, project_id`, không có ngày gia nhập. Có nên đặt `joined_at=now()` rồi khẳng định đó là ngày người dùng tham gia?

**Đáp án:** Không. Đó là thời điểm migration, không phải thời điểm gia nhập có chứng cứ. Cần lưu nguồn gốc/độ không chắc chắn và điều chỉnh lược đồ hoặc quy trình nhập một cách có chủ đích.

### Bài 13 — Dòng đơn hàng với giá đã chốt

Một `Product` hiện bán 320.000 VND nhưng `OrderItem` của đơn tháng trước có giá 300.000 VND. Khi báo cáo giá trị đơn lịch sử nên dùng cột nào?

**Đáp án:** Dùng `OrderItem.unit_price_at_purchase`/giá đã chốt, không lấy `Product.current_price` hiện tại. Giá bán trong lần mua thuộc **liên kết Order–Product**.

## 22. Checklist quyết định thiết kế bảng liên kết

Với bất kỳ quan hệ N:M nào, hãy tự hỏi:

1. **Một hàng liên kết biểu diễn gì?** Một quan hệ hiện tại, một lần gia nhập, một lần mua hay một lần phân công?
2. **Quan hệ có thuộc tính riêng không?** Vai trò, số lượng, giá chốt, trạng thái, ngày bắt đầu/kết thúc?
3. **Có vòng đời độc lập không?** Mời, chấp nhận, tạm ngưng, rời, hủy, tái tham gia?
4. **Cùng cặp hai FK có thể xuất hiện nhiều lần qua thời gian không?**
5. **Khóa định danh** nên là cặp FK, thêm chiều lần/ kỳ, hay `membership_id` riêng?
6. **Quy tắc duy nhất** áp dụng toàn bộ lịch sử hay chỉ tập bản ghi đang mở?
7. **Giá trị `NULL` và trạng thái** có ý nghĩa rõ, có `CHECK` và `NOT NULL` bảo vệ không?
8. **Chuyển trạng thái** nào hợp lệ, ai được thao tác và có cần ghi event cùng transaction?
9. **Có yêu cầu chống gửi lặp hoặc ghi đồng thời không?** Dùng unique index, optimistic locking, idempotency và xử lý lỗi thế nào?
10. **Có sự kiện/thuộc tính nhiều giá trị** cần bảng con riêng không?
11. **Có yêu cầu không overlap thời gian hoặc giữ owner cuối cùng** vượt phạm vi một hàng không?
12. **Khi xóa User/Project**, membership và lịch sử được giữ hay xóa theo chính sách?
13. **Truy vấn hiện tại và lịch sử** có tách rõ; `JOIN` có thể nhân bản số đếm không?
14. **Chỉ mục** đã phù hợp với tra cứu theo hai đầu, trạng thái và thời gian chưa?
15. **Dữ liệu legacy** có đủ bằng chứng để chuyển sang các cột trạng thái/ngày giờ mới không?
16. **Quyền riêng tư và phân quyền** có được áp dụng tại đường đọc/ghi dữ liệu liên kết và event không?

## 23. Ghi nhớ cốt lõi

**Bảng liên kết có thuộc tính và vòng đời riêng là một thực thể nghiệp vụ**, không chỉ là bảng kỹ thuật dùng để nối hai khóa ngoại. Trong ví dụ `ProjectMembership`, người dùng và dự án là hai thực thể độc lập; **lần tham gia** mang vai trò, trạng thái, thời điểm, người thực hiện và lịch sử thay đổi.

Thiết kế đúng cần trả lời ba câu hỏi phân biệt:

- **Danh tính:** “Một hàng đại diện cho lần liên kết nào?” — có thể cần `membership_id` độc lập để cho phép tái tham gia.
- **Duy nhất:** “Có thể tồn tại bao nhiêu liên kết cùng cặp tại cùng thời điểm?” — thường cần ràng buộc theo trạng thái đang mở, không đơn giản là `UNIQUE(user_id, project_id)` toàn lịch sử.
- **Vòng đời:** “Có thể chuyển qua những trạng thái nào, cập nhật bằng giao dịch nào và lịch sử có cần giữ không?” — cần phối hợp `CHECK`, FK, unique index, transaction, optimistic locking và event log.

Trong **DATABASE_FUNDAMENTALS**, đây là bước chuyển quan trọng từ **mô hình thực thể–quan hệ** sang **thiết kế bảng có toàn vẹn dữ liệu trong thực tế**. Một quyết định tốt về bảng liên kết giúp SQL dễ hiểu hơn, truy vấn hiện tại và lịch sử chính xác hơn, xử lý đồng thời an toàn hơn và mở rộng sang kho dữ liệu, phân quyền hay kiến trúc phi quan hệ có căn cứ hơn.
