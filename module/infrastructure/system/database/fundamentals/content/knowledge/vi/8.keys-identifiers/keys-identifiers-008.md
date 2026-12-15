# Phạm vi duy nhất: toàn hệ thống, từng tổ chức hay từng quan hệ

Một nền tảng quản lý dự án phục vụ nhiều công ty có thể gặp ba yêu cầu cùng dùng từ **“không được trùng”**:

- Mỗi **tổ chức** có một mã định danh để hệ thống tìm đúng tổ chức.
- Hai tổ chức khác nhau **được phép cùng tạo dự án** mang mã `WEB`, nhưng **trong cùng một tổ chức** không được có hai dự án mang mã đó.
- Một người dùng có thể là thành viên của nhiều tổ chức, nhưng **mỗi cặp tổ chức–người dùng** chỉ được ghi nhận một lần trong bảng thành viên.

Ba quy tắc trên có **ba phạm vi duy nhất khác nhau**. Nếu đặt `UNIQUE` vào sai tập cột, cơ sở dữ liệu có thể vô tình chặn dữ liệu hợp lệ hoặc cho phép dữ liệu trùng làm sai nghiệp vụ. Điều này càng quan trọng trong ứng dụng đa tổ chức (*multi-tenant*), nơi việc xác định khóa và liên kết còn ảnh hưởng tới cách ly dữ liệu.

Bài học thuộc chương **Khóa và định danh** trong module **DATABASE_FUNDAMENTALS**. Nội dung kết nối mô hình quan hệ, bảng, khóa chính, khóa ngoại, ràng buộc toàn vẹn, SQL cơ bản, chỉ mục và xử lý đồng thời để trả lời câu hỏi: **một giá trị phải duy nhất trong tập đối tượng nào?**

Sau bài học, bạn có thể:

- Phân biệt **định danh toàn cục**, **duy nhất theo tổ chức** và **duy nhất theo mối quan hệ**.
- Thiết kế `PRIMARY KEY`, `UNIQUE` và khóa ghép tương ứng với từng phạm vi.
- Bảo đảm khóa ngoại không vô tình liên kết bản ghi giữa hai tổ chức khác nhau.
- Nhận diện tác động của `NULL`, chữ hoa–thường, xóa mềm, giao dịch đồng thời và hệ phân tán đến quy tắc duy nhất.
- Lựa chọn khóa kỹ thuật và khóa nghiệp vụ, đồng thời kiểm thử các tình huống trùng dữ liệu.

## 1. “Duy nhất” luôn phải đi kèm một tập phạm vi

Định nghĩa ngắn gọn: một bộ giá trị là **duy nhất trong một tập bản ghi** nếu không có hai bản ghi khác nhau trong tập đó cùng mang bộ giá trị ấy theo quy tắc so sánh đã chọn.

Ví dụ hệ thống có các dự án:

| organization_id | project_id | code | name |
| ---: | ---: | --- | --- |
| 10 | 501 | WEB | Website bán hàng |
| 10 | 502 | CRM | Quản lý khách hàng |
| 20 | 503 | WEB | Trang giới thiệu |
| 20 | 504 | CRM | Theo dõi khách hàng |

Có thể đưa ra ba nhận xét khác nhau:

1. **`project_id` duy nhất trong toàn bảng:** các giá trị `501`, `502`, `503` và `504` khác nhau.
2. **`code` không duy nhất trên toàn bảng:** `WEB` xuất hiện hai lần, vì thuộc hai tổ chức khác nhau.
3. **Cặp `(organization_id, code)` duy nhất:** trong tổ chức 10, chỉ có một dự án `WEB`; trong tổ chức 20, cũng chỉ có một dự án `WEB`.

Trong trường hợp này, quy tắc nghiệp vụ đúng là:

> Không tồn tại hai dự án khác nhau có **cùng `organization_id` và cùng `code`**.

Đây là tính duy nhất của **cặp thuộc tính**, không phải của `code` đơn lẻ.

### Ba phạm vi thường gặp

| Phạm vi | Đối tượng được so sánh | Bộ giá trị cần duy nhất | Ví dụ |
| --- | --- | --- | --- |
| **Toàn hệ thống** | Tất cả đối tượng thuộc không gian hệ thống được quản lý | `user_id`, `order_id` hoặc `organization_slug` | Không có hai tài khoản cùng một ID hệ thống. |
| **Từng tổ chức (tenant)** | Những bản ghi thuộc **cùng một tổ chức** | `(organization_id, project_code)` | Hai công ty cùng dùng mã `WEB` được; trong một công ty thì không. |
| **Từng quan hệ/liên kết** | Những cặp hoặc bộ đối tượng có quan hệ với nhau | `(organization_id, user_id)` hoặc `(student_id, course_id)` | Một người không được có hai bản ghi thành viên giống nhau trong cùng tổ chức. |

“Duy nhất toàn hệ thống” phải được hiểu trong **phạm vi cơ sở dữ liệu và cơ chế cấp phát được kiểm soát**. Một ràng buộc `UNIQUE` trên một bảng đơn lẻ **không tự bảo đảm** giá trị không bị trùng trong những database, vùng địa lý, shard hoặc dịch vụ độc lập khác.

## 2. Khóa chính, khóa ứng viên và ràng buộc duy nhất

Trong mô hình quan hệ, **khóa ứng viên** là tập thuộc tính tối thiểu có thể xác định duy nhất một bộ trong quan hệ theo các quy tắc dữ liệu. Một trong các khóa ứng viên được chọn làm **khóa chính (primary key, PK)**; các khóa ứng viên khác có thể trở thành **khóa thay thế (alternate key)**.

Trong SQL, những cơ chế phổ biến là:

- **`PRIMARY KEY`:** định danh chính của một hàng; các cột khóa không `NULL` và bộ giá trị phải duy nhất.
- **`UNIQUE`:** ràng buộc tính duy nhất của một cột hoặc một bộ cột. Cần kết hợp `NOT NULL` nếu muốn mỗi thành phần bắt buộc hiện diện theo mô hình khóa ứng viên.
- **`FOREIGN KEY`:** bảo đảm giá trị tham chiếu tương ứng với khóa được phép tham chiếu ở bảng cha; **không** tự làm các giá trị ở bảng con trở nên duy nhất.
- **Khóa ghép (composite key):** khóa gồm nhiều cột, ví dụ `(organization_id, code)`. Các cột có thể lặp riêng lẻ miễn là **bộ giá trị kết hợp** không lặp.

Ví dụ:

```sql
-- Duy nhất trên toàn bộ bảng projects:
PRIMARY KEY (project_id)

-- Duy nhất theo tổ chức:
UNIQUE (organization_id, code)

-- Duy nhất theo cặp quan hệ tổ chức-người dùng:
PRIMARY KEY (organization_id, user_id)
```

**Cẩn thận:** `UNIQUE (organization_id, code)` không đồng nghĩa cả hai cột đều duy nhất độc lập. Nó không cấm một tổ chức có nhiều dự án và cũng không cấm nhiều tổ chức dùng cùng mã dự án.

### Khóa kỹ thuật và khóa nghiệp vụ

**Khóa kỹ thuật (surrogate key)** như số `project_id` được sinh để nhận diện bản ghi ổn định; **khóa nghiệp vụ (natural/business key)** như `organization_id + code` thể hiện quy tắc của người dùng.

Chúng có thể cùng tồn tại:

```sql
CREATE TABLE projects (
    project_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    organization_id BIGINT NOT NULL,
    code VARCHAR(40) NOT NULL,
    name VARCHAR(200) NOT NULL,
    CONSTRAINT uq_projects_organization_code
        UNIQUE (organization_id, code)
);
```

Đây là ví dụ PostgreSQL; bảng sẽ được bổ sung khóa ngoại đến tổ chức trong lược đồ đầy đủ ở mục sau.

Lợi ích của hai lớp khóa:

- `project_id` ổn định ngay cả khi mã dự án `code` đổi từ `WEB` sang `WEB-V2`.
- `UNIQUE (organization_id, code)` vẫn bảo vệ quy tắc “mỗi tổ chức chỉ có một mã dự án”.
- Ứng dụng có thể tra cứu bằng mã nghiệp vụ nhưng duy trì liên kết nội bộ bằng ID.

**Không có một khóa nào luôn phù hợp cho mọi nghiệp vụ.** Khi chọn khóa, hãy xét khả năng thay đổi, phạm vi duy nhất, cách tham chiếu, dữ liệu lịch sử và hành vi khi chuyển tổ chức.

## 3. Phạm vi toàn hệ thống: ID cần khác nhau ở đâu?

Nếu hệ thống quản lý tất cả tổ chức trong cùng một cơ sở dữ liệu, ta có thể dùng:

```sql
CREATE TABLE organizations (
    organization_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    slug VARCHAR(80) NOT NULL UNIQUE,
    name VARCHAR(200) NOT NULL
);
```

Ở đây:

- `organization_id` là khóa chính định danh từng tổ chức trong bảng.
- `slug` là mã phục vụ đường dẫn hoặc tra cứu, chẳng hạn `acme`; `UNIQUE` ngăn hai tổ chức cùng `slug` trong phạm vi bảng.
- `name` không được yêu cầu duy nhất: hai công ty có thể cùng tên hiển thị.

Giả sử hai tổ chức cùng cố đăng ký `slug = 'acme'`. Nếu ràng buộc được thực thi, DBMS chỉ cho phép dữ liệu đáp ứng quy tắc duy nhất, kể cả khi hai yêu cầu đến gần như đồng thời.

**Toàn hệ thống không đồng nghĩa toàn thế giới.** Khóa `organization_id = 10` ở database A không tự động bảo đảm khác `organization_id = 10` ở database B. Nếu cần ID duy nhất xuyên nhiều nguồn độc lập, phải thiết kế cơ chế tạo ID và quản lý miền cấp phát phù hợp.

### ID tự tăng, UUID và ID phân tán

| Phương án | Điểm mạnh | Điểm cần xét |
| --- | --- | --- |
| **ID số tự tăng/identity/sequence** | Gọn, dễ đọc, thường thuận lợi cho chỉ mục trong một DBMS. | Phạm vi cấp phát là nơi quản lý sequence; nhiều database/shard độc lập có thể sinh cùng số. Không bảo đảm số liên tục không có khoảng trống. |
| **UUID** | Có thể tạo không cần một bộ cấp số tập trung; xác suất trùng rất thấp nếu sinh đúng cách. | Dài hơn số nguyên; ảnh hưởng lưu trữ/chỉ mục; **xác suất rất thấp không phải chứng minh toán học rằng không bao giờ trùng**. |
| **ID có cấu trúc thời gian/nút** | Có thể giúp sắp xếp tương đối theo thời gian hoặc phân phối việc cấp phát. | Cần thiết kế node ID, xử lý lệch đồng hồ, tràn bộ đếm và va chạm. |
| **Mã nghiệp vụ do người dùng chọn** | Dễ nhớ, có thể xuất hiện trên giao diện hoặc hợp đồng. | Dễ đổi, dễ trùng hoặc khác nhau chỉ do hoa–thường; cần chuẩn hóa và ràng buộc phù hợp. |

Dù dùng UUID hoặc một thuật toán sinh ID phân tán, **ràng buộc duy nhất ở nơi lưu dữ liệu vẫn là lớp bảo vệ hữu ích**. Đồng thời, việc ID có vẻ khó đoán **không thay thế kiểm tra quyền truy cập**.

## 4. Phạm vi theo tổ chức: mô hình multi-tenant

Trong ứng dụng đa tổ chức, cùng một mã dự án `WEB` là hợp lệ ở công ty A và công ty B, nhưng không được trùng trong cùng công ty.

Lược đồ PostgreSQL minh họa:

```sql
CREATE TABLE projects (
    project_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    organization_id BIGINT NOT NULL
        REFERENCES organizations(organization_id),
    code VARCHAR(40) NOT NULL,
    name VARCHAR(200) NOT NULL,

    CONSTRAINT uq_projects_organization_code
        UNIQUE (organization_id, code),

    -- Thêm khóa ứng viên ghép để bảng con có thể tham chiếu
    -- cả tổ chức lẫn dự án bằng khóa ngoại ghép.
    CONSTRAINT uq_projects_organization_project
        UNIQUE (organization_id, project_id)
);
```

Lưu ý: Đây là **phiên bản hoàn chỉnh thay cho bản ví dụ ở mục 2**, không phải yêu cầu chạy hai lệnh `CREATE TABLE projects` liên tiếp. Hãy chọn phiên bản đầy đủ khi thực hành.

Một vài hàng hợp lệ:

| project_id | organization_id | code |
| ---: | ---: | --- |
| 501 | 10 | WEB |
| 502 | 10 | CRM |
| 503 | 20 | WEB |

Nếu tiếp tục chèn dự án `(organization_id = 10, code = 'WEB')`, ràng buộc `uq_projects_organization_code` từ chối. Chèn dự án `(20, 'WEB')` trước khi có dự án 503 thì hợp lệ, vì **tổ chức khác nhau**; sau khi đã có dự án 503, thêm lần nữa trong tổ chức 20 cũng sẽ bị từ chối.

### Truy vấn phải mang đúng phạm vi

```sql
-- PostgreSQL: truyền $1 và $2 bằng tham số driver.
SELECT project_id, code, name
FROM projects
WHERE organization_id = $1
  AND code = $2;
```

Nếu chỉ viết `WHERE code = 'WEB'`, truy vấn có thể trả **nhiều tổ chức** và còn có nguy cơ lộ dữ liệu khi ứng dụng quên giới hạn tenant.

Mã `organization_id` dùng để lọc phải được xác định từ **ngữ cảnh xác thực/phân quyền đáng tin**, không chỉ tin giá trị do client gửi. Ràng buộc duy nhất bảo vệ **tính đúng dữ liệu**, không tự bảo vệ **quyền được xem dữ liệu**.

## 5. Phạm vi theo quan hệ: không để một liên kết bị ghi lặp

Một người dùng có thể thuộc nhiều tổ chức; một tổ chức có thể có nhiều người dùng. Đây là quan hệ **nhiều–nhiều (N–N)**.

Để biểu diễn, dùng một **bảng liên kết (junction/association table)**:

```sql
CREATE TABLE users (
    user_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    display_name VARCHAR(120) NOT NULL
);

CREATE TABLE organization_memberships (
    organization_id BIGINT NOT NULL
        REFERENCES organizations(organization_id),
    user_id BIGINT NOT NULL
        REFERENCES users(user_id),
    role VARCHAR(20) NOT NULL
        CHECK (role IN ('owner', 'admin', 'member')),

    CONSTRAINT pk_organization_memberships
        PRIMARY KEY (organization_id, user_id)
);
```

Khóa chính ghép `(organization_id, user_id)` nói rằng **một cặp quan hệ tổ chức–người dùng chỉ có một bản ghi thành viên**.

| organization_id | user_id | role | Hợp lệ? |
| ---: | ---: | --- | --- |
| 10 | 7 | admin | Có |
| 10 | 8 | member | Có |
| 20 | 7 | member | Có: cùng người, tổ chức khác |
| 10 | 7 | owner | **Không nếu chèn thêm hàng**: trùng cặp `(10, 7)` |

Nếu muốn đổi vai trò của người 7 trong tổ chức 10, cần **cập nhật** bản ghi hiện có thay vì thêm bản ghi thành viên thứ hai.

Quy tắc “mỗi thành viên chỉ có một vai trò trong mỗi tổ chức” là một **quyết định thiết kế**. Nếu ứng dụng cho phép **nhiều vai trò** cùng lúc, có thể dùng bảng `membership_roles(organization_id, user_id, role)` với khóa ghép cả ba cột, hoặc mô hình khác phản ánh đúng nghiệp vụ.

### Liên kết 1–1 cũng dùng tính duy nhất

Giả sử mỗi người dùng có **tối đa một** hồ sơ mở rộng:

```sql
CREATE TABLE user_profiles (
    user_id BIGINT PRIMARY KEY
        REFERENCES users(user_id),
    bio TEXT
);
```

`user_id` vừa là PK vừa là FK. Cách này bảo đảm tối đa một hồ sơ cho mỗi người dùng. **Không** bảo đảm mọi người dùng đều phải có hồ sơ; tính bắt buộc của bản ghi ở phía hồ sơ cần giải quyết riêng.

### Bảng liên kết có thuộc tính của chính quan hệ

Bảng `organization_memberships` chứa `role` vì vai trò của một người **phụ thuộc vào tổ chức**. Lưu một cột `users.role` toàn cục sẽ không phản ánh việc người 7 là admin tại tổ chức 10 nhưng chỉ là member tại tổ chức 20.

Đó là dấu hiệu nhận biết một thuộc tính nên nằm trong **bảng quan hệ**: giá trị của nó chỉ có ý nghĩa khi biết **cả hai phía của mối liên kết**.

## 6. Sơ đồ ba phạm vi định danh

```mermaid
erDiagram
    ORGANIZATIONS ||--o{ PROJECTS : "có"
    ORGANIZATIONS ||--o{ ORGANIZATION_MEMBERSHIPS : "gồm"
    USERS ||--o{ ORGANIZATION_MEMBERSHIPS : "tham gia"
    PROJECTS ||--o{ TASKS : "chứa"

    ORGANIZATIONS {
        bigint organization_id PK
        varchar slug UK
        varchar name
    }

    USERS {
        bigint user_id PK
        varchar display_name
    }

    PROJECTS {
        bigint project_id PK
        bigint organization_id FK
        varchar code
        varchar name
    }

    ORGANIZATION_MEMBERSHIPS {
        bigint organization_id PK,FK
        bigint user_id PK,FK
        varchar role
    }

    TASKS {
        bigint task_id PK
        bigint organization_id FK
        bigint project_id FK
        integer task_number
        varchar title
    }
```

Sơ đồ mô tả bội số; những quy tắc **`UNIQUE` ghép** như `(organization_id, code)` và `(organization_id, project_id)` cần được đọc cùng với DDL, vì chú thích `UK` trên một cột trong sơ đồ đơn giản chưa thể thể hiện hết tổ hợp cột của ràng buộc.

Từ sơ đồ này có thể suy ra:

- Mỗi `organization_id` định danh một tổ chức.
- Một tổ chức có nhiều dự án, mỗi dự án có mã `code` **duy nhất trong tổ chức**.
- Một người dùng có thể là thành viên nhiều tổ chức; khóa ghép ngăn lặp **cặp thành viên**.
- Một dự án có thể có nhiều công việc; nếu có số thứ tự công việc hiển thị `task_number`, số đó có thể cần duy nhất **trong từng dự án**.

## 7. Khóa ngoại ghép ngăn liên kết chéo tổ chức

Quy tắc duy nhất theo tổ chức chưa đủ để bảo vệ tính nhất quán. Cần ngăn trường hợp một bản ghi của tổ chức A **tham chiếu nhầm** dự án thuộc tổ chức B.

Giả sử bảng `tasks` chứa:

```text
organization_id = 10
project_id      = 503  -- Dự án 503 thuộc tổ chức 20
```

Nếu chỉ có `FOREIGN KEY (project_id) REFERENCES projects(project_id)`, khóa ngoại kiểm tra dự án 503 **có tồn tại**, nhưng **không kiểm tra nó thuộc cùng tổ chức** với công việc.

Thiết kế có thể dùng **khóa ngoại ghép**:

```sql
CREATE TABLE tasks (
    task_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    organization_id BIGINT NOT NULL,
    project_id BIGINT NOT NULL,
    task_number INTEGER NOT NULL CHECK (task_number > 0),
    title VARCHAR(200) NOT NULL,

    CONSTRAINT fk_tasks_project_in_organization
        FOREIGN KEY (organization_id, project_id)
        REFERENCES projects(organization_id, project_id),

    CONSTRAINT uq_tasks_project_number
        UNIQUE (project_id, task_number)
);
```

Giải thích:

1. Bảng `projects` ở mục 4 có `UNIQUE (organization_id, project_id)`, nên đây là cặp cột được phép tham chiếu bằng FK ghép trong PostgreSQL.
2. Nếu `tasks.organization_id = 10` và `tasks.project_id = 503`, hệ tìm cặp `(10, 503)` ở `projects`. Cặp này **không tồn tại**, nên từ chối ghi.
3. `UNIQUE (project_id, task_number)` cho phép hai dự án khác nhau cùng có công việc số 1, nhưng một dự án không được có hai công việc số 1.
4. Vì `project_id` đã duy nhất toàn bảng `projects`, không cần thêm `organization_id` vào ràng buộc duy nhất số thứ tự **để đạt mục tiêu duy nhất trong từng dự án**. Tuy nhiên, `organization_id` vẫn cần trong FK ghép để xác thực **đúng tổ chức**.

**Lưu ý:** `UNIQUE (organization_id, project_id)` ở bảng `projects` có vẻ dư thừa về khả năng phân biệt bản ghi do `project_id` đã là PK toàn cục. Trong thiết kế này, nó được thêm có chủ đích để tạo **khóa được tham chiếu bởi FK ghép**. Không nên suy ra mọi bảng đều cần ràng buộc dư thừa như vậy.

### Khi liên kết giữa ba đối tượng cần đúng tenant

Nếu có bảng `project_members` để gán người dùng vào dự án, chỉ kiểm tra `user_id` và `project_id` tồn tại chưa đủ để biết người đó **thuộc tổ chức của dự án**.

Có thể mô hình hóa:

```sql
CREATE TABLE project_members (
    organization_id BIGINT NOT NULL,
    project_id BIGINT NOT NULL,
    user_id BIGINT NOT NULL,

    CONSTRAINT pk_project_members
        PRIMARY KEY (organization_id, project_id, user_id),

    CONSTRAINT fk_project_members_project
        FOREIGN KEY (organization_id, project_id)
        REFERENCES projects(organization_id, project_id),

    CONSTRAINT fk_project_members_membership
        FOREIGN KEY (organization_id, user_id)
        REFERENCES organization_memberships(organization_id, user_id)
);
```

Hai FK ghép cùng dùng `organization_id`, bảo đảm:

- Dự án thuộc tổ chức này.
- Người được gán là thành viên của chính tổ chức ấy.
- Cặp gán `(organization_id, project_id, user_id)` không bị lặp.

Lược đồ này **không** tự kiểm tra thành viên có quyền thực hiện một hành động cụ thể như giao công việc hay xem tài liệu bí mật. **Ràng buộc tham chiếu và phân quyền truy cập là hai lớp khác nhau**.

## 8. Cách đọc chính xác khóa ghép và điều kiện SQL

Xét bốn cấu hình ràng buộc khác nhau:

| Ràng buộc | Cấm điều gì? | Điều gì vẫn được phép? |
| --- | --- | --- |
| `UNIQUE (code)` | Bất kỳ hai hàng có cùng mã theo cách so sánh của DBMS. | Không được dùng lại mã `WEB` ở tổ chức khác; thường **quá chặt** cho SaaS multi-tenant. |
| `UNIQUE (organization_id, code)` | Hai hàng trong cùng tổ chức có cùng mã. | Hai tổ chức dùng chung mã `WEB`. |
| `UNIQUE (project_id, task_number)` | Hai công việc cùng dự án có cùng số thứ tự. | Các dự án khác nhau đều có công việc `#1`. |
| `PRIMARY KEY (organization_id, user_id)` | Hai bản ghi thành viên của cùng một cặp tổ chức–người dùng. | Người dùng có thể ở nhiều tổ chức; tổ chức có thể có nhiều người. |

Có thể đọc quy tắc bằng tiếng Việt:

```text
UNIQUE (A, B) nghĩa là:
  "Không được có hai hàng khác nhau có cùng cả A lẫn B."

KHÔNG có nghĩa là:
  "A phải duy nhất và B cũng phải duy nhất."
```

Một cách kiểm thử đơn giản là chuẩn bị bộ dữ liệu tạo thành **hai cặp trùng** và **hai cặp khác phạm vi** trước khi chạy SQL. Điều đó giúp phát hiện sớm ràng buộc được đặt quá rộng hoặc quá hẹp.

### Không nhầm `WHERE` với `UNIQUE`

Điều kiện:

```sql
SELECT *
FROM projects
WHERE organization_id = 10
  AND code = 'WEB';
```

chỉ **lọc kết quả truy vấn**. Nó không tự bảo đảm rằng **chỉ có một hàng** khớp. Nếu muốn bảo đảm tính duy nhất khi nhiều ứng dụng cùng ghi, vẫn cần ràng buộc `UNIQUE (organization_id, code)` ở DBMS.

Ngược lại, có `UNIQUE` không có nghĩa ứng dụng được phép bỏ điều kiện `organization_id` khi đọc, sửa hoặc xóa. Phạm vi truy cập và quyền tenant cần được áp dụng trên mọi đường dữ liệu.

## 9. Chữ hoa–thường, Unicode và chuẩn hóa giá trị

Thế nào là “cùng một mã” còn phụ thuộc **quy tắc so sánh**, không chỉ tập cột.

Ví dụ:

```text
'WEB'
'web'
'Web'
```

Tùy **collation**, kiểu dữ liệu và DBMS, các chuỗi này có thể được coi là bằng nhau hoặc khác nhau trong ràng buộc duy nhất.

Với mã dự án cần **không phân biệt hoa–thường**, có hai hướng thiết kế phổ biến:

1. **Chuẩn hóa trước khi lưu:** ví dụ toàn bộ mã dự án được chuyển sang một dạng chữ xác định và kiểm tra ở tầng ứng dụng; vẫn đặt ràng buộc `UNIQUE` trên cột đã chuẩn hóa.
2. **Đặt quy tắc duy nhất trên biểu thức/collation:** nếu DBMS hỗ trợ, dùng chỉ mục duy nhất trên một phép biến đổi hoặc kiểu/collation phù hợp.

Ví dụ PostgreSQL, với yêu cầu coi `WEB` và `web` là trùng trong **cùng tổ chức**:

```sql
-- Chọn một trong các cách thiết kế unique phù hợp,
-- không tạo thêm chỉ mục biểu thức này một cách máy móc
-- nếu đã có ràng buộc khác được thiết kế cho cùng mục đích.
CREATE UNIQUE INDEX uq_projects_org_code_lower
ON projects (organization_id, lower(code));
```

Đây là ví dụ **một quy tắc khác** so với `UNIQUE (organization_id, code)` trong DDL mục 4. Nếu triển khai quy tắc không phân biệt hoa–thường, cần quyết định rõ có giữ cả hai ràng buộc hay thay thế thiết kế cũ; tránh tạo chỉ mục trùng lặp không cần thiết trong sản xuất.

**Đặc biệt với Unicode:** so sánh chuỗi có thể còn liên quan chuẩn hóa ký tự kết hợp, dấu và ngôn ngữ. `lower()` không phải giải pháp tổng quát cho **mọi** quy tắc tương đương Unicode. Khi định nghĩa khóa nghiệp vụ như email, tên người hoặc mã tổ chức, hãy chọn chính sách chuẩn hóa phù hợp và kiểm thử giá trị biên.

## 10. `NULL` và tính duy nhất: đừng mặc định mọi DBMS giống nhau

Trong SQL, `NULL` nghĩa là giá trị chưa có hoặc chưa xác định. Điều này làm quy tắc duy nhất phức tạp hơn.

Với:

```sql
CREATE TABLE external_links (
    link_id BIGINT PRIMARY KEY,
    external_code VARCHAR(80) UNIQUE
);
```

Nếu `external_code` cho phép `NULL`, **nhiều DBMS**, trong đó PostgreSQL theo cấu hình thông thường, cho phép nhiều hàng có `external_code IS NULL` dù cột được đánh dấu `UNIQUE`. **Một số DBMS khác xử lý `NULL` trong chỉ mục duy nhất khác nhau**, nên không có quy tắc tuyệt đối áp dụng cho mọi sản phẩm.

Nếu mỗi hàng bắt buộc có mã và không được trùng:

```sql
external_code VARCHAR(80) NOT NULL UNIQUE
```

Thêm `NOT NULL` giúp diễn đạt rõ “không được thiếu giá trị” bên cạnh “không được trùng giá trị”. Với ràng buộc ghép, nếu **một phần khóa cho phép `NULL`**, cần xét chính sách xử lý tổ hợp chứa `NULL` theo DBMS đang dùng.

Ví dụ PostgreSQL từ phiên bản 15 có tùy chọn `UNIQUE NULLS NOT DISTINCT` để coi `NULL` là không phân biệt khi kiểm tra ràng buộc. Đây là **tính năng theo phiên bản**, không nên dùng như cú pháp mặc định ở mọi DBMS.

### Khóa ghép nên có cột scope không `NULL`

Một điều kiện `UNIQUE (organization_id, code)` sẽ dễ bảo đảm ý nghĩa “mỗi mã thuộc một tổ chức” hơn nếu **`organization_id NOT NULL` và `code NOT NULL`**.

Nếu cho phép `organization_id = NULL`, câu hỏi phát sinh: “bản ghi này thuộc tổ chức nào, và cần so sánh với nhóm nào?”. Trừ khi ứng dụng có mô hình rõ ràng cho bản ghi toàn cục/chưa gán tổ chức, nên đặt scope không `NULL`.

## 11. Xóa mềm và quy tắc “chỉ duy nhất trong tập còn hoạt động”

Nhiều sản phẩm dùng **xóa mềm (soft delete)**: đặt `deleted_at` thay vì xóa vật lý để giữ lịch sử.

Giả sử tổ chức 10 đã xóa mềm dự án `WEB` và muốn tạo một dự án `WEB` mới. Câu hỏi nghiệp vụ cần trả lời là:

> “Mã dự án phải duy nhất trong **toàn bộ lịch sử**, hay chỉ trong những dự án **chưa xóa mềm**?”

Hai lựa chọn dẫn tới thiết kế khác nhau.

### 11.1. Duy nhất cả lịch sử

```sql
UNIQUE (organization_id, code)
```

Nếu `code = 'WEB'` từng tồn tại ở tổ chức 10, dù bản ghi đã có `deleted_at`, nó vẫn ngăn tạo mã `WEB` mới trong cùng tổ chức. Cách này phù hợp khi mã là định danh lịch sử không được tái sử dụng.

### 11.2. Chỉ duy nhất trong những bản ghi đang hoạt động

PostgreSQL hỗ trợ **partial unique index** (chỉ mục duy nhất có điều kiện). Với một bảng `project_aliases` **được thiết kế có sẵn** các cột `organization_id`, `alias`, `deleted_at`:

```sql
CREATE UNIQUE INDEX uq_active_project_aliases
ON project_aliases (organization_id, alias)
WHERE deleted_at IS NULL;
```

Chỉ các hàng `deleted_at IS NULL` mới bị ràng buộc không trùng bộ `(organization_id, alias)`. Hai hàng đã xóa mềm có thể cùng alias; nhưng hai hàng còn hoạt động trong cùng tổ chức thì không được cùng alias.

**Quan trọng:** Đoạn SQL này minh họa một bảng khác, không thuộc chuỗi `CREATE TABLE` của các mục trước. Khi thực hành cần tạo bảng `project_aliases` phù hợp trước; không chạy riêng lệnh này khi bảng chưa tồn tại.

Các giới hạn cần hiểu:

- `UNIQUE (organization_id, alias, deleted_at)` **không tự thay thế** được partial unique index khi những hàng hoạt động có `deleted_at = NULL`, vì cách xử lý `NULL` trong ràng buộc ghép có thể cho phép trùng.
- Không phải DBMS nào cũng hỗ trợ cùng cú pháp **partial/filtered unique index**.
- Một partial unique index thông thường **không thể tùy ý trở thành khóa đích cho mọi FK** như một ràng buộc duy nhất toàn bộ bảng.
- Nếu một mã được tái sử dụng, cần cân nhắc liên kết lịch sử: một bản ghi từ năm trước tham chiếu “mã `WEB`” phải chỉ đúng **phiên bản thực thể** nào? Thường nên tham chiếu ID ổn định thay vì mã có thể tái sử dụng.

Không nên quyết định xóa mềm và tái sử dụng mã chỉ vì cách tạo chỉ mục dễ hơn; đây là quyết định về tính nhất quán và lịch sử dữ liệu.

## 12. Truy cập đồng thời: kiểm tra trước không thay thế ràng buộc

Một lỗi phổ biến trong ứng dụng là:

```text
Yêu cầu A: SELECT -> không thấy mã WEB
Yêu cầu B: SELECT -> không thấy mã WEB
Yêu cầu A: INSERT mã WEB
Yêu cầu B: INSERT mã WEB
```

Nếu không có ràng buộc ở DBMS hoặc cơ chế kiểm soát đồng thời phù hợp, hai yêu cầu có thể **cùng chèn thành công**, gây trùng dữ liệu.

Với `UNIQUE (organization_id, code)`, cơ sở dữ liệu có cơ chế phát hiện xung đột phù hợp ngay cả khi hai yêu cầu diễn ra đồng thời. Tùy hệ quản trị và thời điểm kiểm tra ràng buộc, một yêu cầu có thể chờ hoặc bị từ chối.

### Ứng dụng nên xử lý như thế nào?

1. Có thể kiểm tra trước để **thông báo sớm**, nhưng không coi kết quả `SELECT` là bảo đảm tuyệt đối khi có đồng thời.
2. Ghi dữ liệu trong giao dịch phù hợp.
3. Đặt ràng buộc `UNIQUE` ở DBMS cho các bất biến cần bảo vệ.
4. Bắt lỗi **vi phạm tính duy nhất** và trả thông báo nghiệp vụ, ví dụ “Mã dự án đã tồn tại trong tổ chức này”.
5. Nếu thao tác có tính chất “tạo nếu chưa có/cập nhật nếu đã có”, dùng cơ chế **upsert** theo đúng khóa xung đột và ngữ nghĩa nghiệp vụ.

Ví dụ PostgreSQL:

```sql
-- Dùng placeholder của driver PostgreSQL.
INSERT INTO projects (organization_id, code, name)
VALUES ($1, $2, $3)
ON CONFLICT (organization_id, code)
DO UPDATE SET name = EXCLUDED.name
RETURNING project_id;
```

Câu lệnh minh họa cách xác định **khóa xung đột là cặp `(organization_id, code)`**, không phải `code` toàn hệ thống. Tuy nhiên, **upsert cập nhật bản ghi cũ** khi trùng mã; nếu nghiệp vụ yêu cầu “trùng thì phải báo lỗi”, không nên tự động dùng `DO UPDATE`.

Trong PostgreSQL, vi phạm ràng buộc duy nhất thường có mã SQLSTATE `23505`. Ứng dụng cần dựa vào mã lỗi/cơ chế driver thay vì so chuỗi thông báo dễ thay đổi, và vẫn phải kiểm tra **quyền được tạo/sửa trong tổ chức**.

### Duy nhất không đồng nghĩa cấp số liên tục

Có thể tạo mã công việc dạng `#1`, `#2`, `#3` trong từng dự án. Một ràng buộc `UNIQUE (project_id, task_number)` chỉ bảo đảm **không trùng số trong cùng dự án**, **không** bảo đảm số được cấp liên tục, không có khoảng trống hoặc không thể bị tranh chấp khi nhiều người cùng tạo.

Nếu cần tăng bộ đếm theo từng dự án, phải thiết kế **cơ chế cấp số an toàn đồng thời** (ví dụ cập nhật có điều kiện một hàng bộ đếm trong giao dịch, hoặc chiến lược tương đương). Không dùng `SELECT MAX(task_number) + 1` một cách độc lập rồi tin rằng không có hai giao dịch chọn cùng số.

## 13. Khi nào dùng ID toàn cục và khi nào dùng khóa ghép theo tổ chức?

Không có lựa chọn duy nhất cho mọi hệ. Hai thiết kế thường gặp:

### Phương án A: khóa chính toàn cục và ràng buộc nghiệp vụ theo tenant

```sql
PRIMARY KEY (project_id)
UNIQUE (organization_id, code)
```

**Ưu điểm:**

- FK đến `project_id` thường ngắn và dễ sử dụng trong các bảng không cần scope tenant riêng.
- Di chuyển bản ghi giữa tổ chức (nếu nghiệp vụ cho phép) không nhất thiết phải đổi `project_id`.
- Có thể tích hợp với công cụ/ORM quen dùng ID đơn cột.

**Đánh đổi:**

- Nếu các bảng con cũng có `organization_id`, chỉ tham chiếu `project_id` có thể không phát hiện **sai cặp tổ chức–dự án**.
- Cần xem xét FK ghép như mục 7 hoặc cơ chế kiểm soát khác, đồng thời kiểm tra quyền và phạm vi trong truy vấn.

### Phương án B: khóa chính ghép bao gồm tenant

```sql
PRIMARY KEY (organization_id, project_local_id)
UNIQUE (organization_id, code)
```

**Ưu điểm:**

- Scope của bản ghi được phản ánh ngay trong PK.
- FK ghép có thể bảo vệ mối liên hệ đúng tổ chức một cách tự nhiên.
- `project_local_id` có thể chỉ cần duy nhất **trong mỗi tổ chức**.

**Đánh đổi:**

- Mỗi bảng tham chiếu phải mang nhiều cột hơn, có thể làm chỉ mục và câu SQL phức tạp hơn.
- Nếu chuyển bản ghi sang tổ chức khác, thành phần khóa có thể phải thay đổi; việc cập nhật toàn bộ tham chiếu trở nên khó khăn.
- Cơ chế cấp `project_local_id` an toàn trong từng tenant cần được thiết kế.

Có thể kết hợp các phương án, ví dụ dùng **ID toàn cục làm PK** và **các khóa ứng viên ghép theo tenant** cho những FK cần xác nhận scope. Điều quan trọng là **ngăn mâu thuẫn giữa các cột định danh**; không phải chọn càng nhiều khóa càng tốt.

## 14. Phạm vi duy nhất trong hệ thống phân tán

Khi một ứng dụng lớn phân dữ liệu qua nhiều database, shard hoặc vùng địa lý, câu “`code` phải duy nhất toàn hệ thống” cần được diễn đạt chính xác hơn.

Giả sử mỗi tổ chức nằm trên một shard và mỗi shard có bảng `projects` với `UNIQUE (organization_id, code)`:

- Nếu tất cả dữ liệu của **một tổ chức** luôn được ghi ở **một shard chịu trách nhiệm**, ràng buộc cục bộ trên shard ấy có thể đủ để bảo vệ tính duy nhất theo tenant, trong điều kiện luồng chuyển shard và phục hồi được kiểm soát.
- Nếu **một tổ chức bị chia qua nhiều shard** không có cơ chế phối hợp tính duy nhất, hai shard có thể cùng chấp nhận `(organization_id = 10, code = 'WEB')`.
- Nếu muốn **slug tổ chức duy nhất toàn hệ thống**, một `UNIQUE(slug)` ở từng shard riêng lẻ không tự chứng minh duy nhất giữa các shard.

Các chiến lược có thể gồm:

1. **Đưa mọi giá trị cùng scope về cùng nơi kiểm tra:** ví dụ phân vùng theo `organization_id`, hoặc dùng dịch vụ cấp mã trung tâm.
2. **Dùng cơ chế ràng buộc toàn cục của DBMS phân tán**, nếu sản phẩm thật sự hỗ trợ với mức nhất quán cần thiết.
3. **Dành quyền đăng ký tên/mã qua một registry đáng tin cậy**, có xử lý xung đột và giao dịch.
4. **Sinh ID bằng thuật toán phân tán** để giảm xung đột, nhưng vẫn cần xác minh mức bảo đảm của thuật toán và cơ chế khi ghi.
5. **Định nghĩa cách giải quyết va chạm** khi hệ cho phép đồng bộ cuối cùng (*eventual consistency*) hoặc ghi đa vùng.

Đối với ứng dụng ở giai đoạn đầu, không nhất thiết phải xây dựng hệ phân tán chỉ để có ID. Một DBMS quan hệ với ràng buộc đúng có thể đáp ứng tốt rất nhiều hệ thống. Chỉ thêm độ phức tạp khi yêu cầu về quy mô, độ trễ, khả dụng hoặc phân vùng dữ liệu thực sự cần.

## 15. Chỉ mục, hiệu năng và tính duy nhất

Nhiều DBMS triển khai `PRIMARY KEY` và `UNIQUE` bằng **chỉ mục duy nhất** hoặc cấu trúc hỗ trợ tương đương. Các ràng buộc không chỉ kiểm tra dữ liệu mà còn có thể giúp bộ tối ưu hiểu **bội số kết quả** của truy vấn.

Ví dụ:

```sql
SELECT project_id, name
FROM projects
WHERE organization_id = $1
  AND code = $2;
```

Chỉ mục phục vụ `UNIQUE (organization_id, code)` thường hữu ích khi truy vấn lọc cả hai cột. Với nhiều loại chỉ mục B-tree, thứ tự cột ảnh hưởng khả năng tận dụng truy vấn chỉ lọc cột đầu hoặc cột sau; không nên tự kết luận mọi điều kiện lọc đều dùng chỉ mục như nhau.

Một bảng có thể vừa có:

- `PRIMARY KEY (project_id)` để truy cập bằng ID.
- `UNIQUE (organization_id, code)` để bảo vệ mã theo tổ chức và tra cứu theo cặp.
- Chỉ mục thường trên `organization_id` hoặc các trường lọc khác **nếu thực sự cần**, sau khi xem kế hoạch thực thi.

**Đánh đổi:** chỉ mục chiếm không gian lưu trữ và tạo chi phí khi `INSERT`, `UPDATE`, `DELETE`. Không nên nhân bản chỉ mục có cùng mục đích mà không đo tải và hiểu kế hoạch truy vấn.

### Không nhầm tính duy nhất với tính an toàn truy cập

Một hàng có `project_id` duy nhất không có nghĩa bất kỳ người dùng nào biết ID đều được truy cập hàng đó. Ứng dụng vẫn cần:

- Kiểm tra user thuộc tổ chức nào và có quyền gì.
- Luôn ràng buộc thao tác với tenant đã xác thực.
- Dùng cơ chế phân quyền DBMS hoặc row-level security khi phù hợp và được cấu hình đúng.
- Kiểm thử trường hợp cố ý truy vấn ID của tổ chức khác.

Khóa bảo vệ **định danh và liên kết**, còn kiểm soát truy cập bảo vệ **ai được đọc/sửa**.

## 16. Tình huống thiết kế: nền tảng lớp học đa trường

Một nền tảng học tập phục vụ nhiều trường có các yêu cầu:

- Mỗi trường có một `school_id` và `school_slug` toàn hệ thống.
- Mã lớp `CS101` có thể xuất hiện ở nhiều trường, nhưng không trùng trong **cùng trường và cùng học kỳ**.
- Một học sinh có thể học nhiều lớp; mỗi cặp **học sinh–lớp** chỉ được ghi một lượt đăng ký cho phiên bản lớp đã xác định.
- Mã thứ tự bài học `lesson_number` chỉ cần duy nhất **trong từng lớp**, không phải toàn nền tảng.

Thiết kế khái niệm:

| Đối tượng | Định danh/chính sách | Phạm vi |
| --- | --- | --- |
| Trường `schools` | `PRIMARY KEY (school_id)`, `UNIQUE (school_slug)` | Toàn bảng trường. |
| Lớp `classes` | `PRIMARY KEY (class_id)`, `UNIQUE (school_id, term_id, class_code)` | Một trường trong một học kỳ. |
| Lượt đăng ký `enrollments` | `PRIMARY KEY (student_id, class_id)` nếu mỗi cặp chỉ được có một bản ghi | Từng mối liên kết học sinh–lớp. |
| Bài học `lessons` | `UNIQUE (class_id, lesson_number)` | Từng lớp. |

Ví dụ, trường A và trường B đều được có lớp `CS101`. Ngay trong trường A, học kỳ 1 và học kỳ 2 cũng có thể có lớp `CS101` nếu quy tắc chỉ cấm trùng **trong cùng học kỳ**.

Nếu yêu cầu lưu nhiều **lần đăng ký/hủy/đăng ký lại** của cùng một học sinh vào cùng một lớp, `PRIMARY KEY(student_id, class_id)` sẽ quá chặt. Khi đó có thể dùng `enrollment_id` để định danh sự kiện và ràng buộc khác cho **trạng thái hiện hành**.

**Câu hỏi cần đặt trước khi thiết kế khóa:** Người dùng nói “không được trùng lớp CS101” là trùng **ở toàn hệ thống**, **trong một trường**, **trong một học kỳ**, hay **chỉ trong danh sách lớp đang mở**? Câu trả lời thay đổi trực tiếp cột nào phải có mặt trong `UNIQUE`.

## 17. Quy trình chọn ràng buộc duy nhất trong một tính năng mới

Có thể dùng quy trình kiểm tra sau:

1. **Xác định đối tượng:** hàng đại diện cho tổ chức, dự án, người dùng, quan hệ thành viên hay một sự kiện?
2. **Xác định tập phạm vi:** toàn bảng, trong tenant, trong dự án, trong học kỳ, hay chỉ những bản ghi đang hoạt động?
3. **Viết bất biến bằng lời:** “Không có hai ___ trong cùng ___ có cùng ___”.
4. **Xác định khóa nghiệp vụ:** mã nào được dùng để nhận biết trùng; có thể đổi không?
5. **Chọn PK ổn định:** một cột toàn cục hoặc khóa ghép nếu phù hợp với mô hình và cách tham chiếu.
6. **Đặt `UNIQUE` ở đúng tổ hợp cột:** thêm cột phạm vi khi tính duy nhất có điều kiện theo tổ chức/quan hệ.
7. **Quyết định `NULL`:** cột bắt buộc hay tùy chọn? Các giá trị thiếu có tham gia ràng buộc không?
8. **Quy định so sánh chuỗi:** chữ hoa–thường, Unicode, dấu, khoảng trắng, dạng mã chuẩn hóa.
9. **Kiểm tra liên kết tenant:** FK có bảo đảm dữ liệu con thuộc cùng tổ chức với dữ liệu cha không?
10. **Kiểm tra xóa mềm và lịch sử:** mã được tái sử dụng không? FK và báo cáo cũ trỏ về đâu?
11. **Kiểm thử tranh chấp đồng thời:** hai yêu cầu cùng tạo một mã phải cho kết quả nhất quán.
12. **Kiểm tra hệ phân tán:** nơi áp dụng ràng buộc có bao phủ **toàn bộ phạm vi** mong muốn không?
13. **Đánh giá hiệu năng:** các chỉ mục thực thi tính duy nhất có hỗ trợ truy vấn thường dùng và có chi phí ghi chấp nhận được không?
14. **Kiểm tra phân quyền:** truy vấn và cập nhật phải được giới hạn bởi tenant đã xác thực, không chỉ bởi ID.

Một thiết kế tốt là thiết kế khiến người đọc **nhìn vào khóa và ràng buộc** có thể suy ra phạm vi duy nhất mà nghiệp vụ đã định nghĩa.

## 18. Bài tập tự kiểm tra

**Bài 1 — Duy nhất theo tổ chức.** Hai tổ chức `10` và `20` đều muốn đặt dự án mã `WEB`. Bạn nên dùng `UNIQUE(code)` hay `UNIQUE(organization_id, code)`?

**Gợi ý:** `UNIQUE(organization_id, code)`. Mã `WEB` được dùng lại giữa tổ chức, nhưng không được trùng trong cùng tổ chức.

**Bài 2 — Khóa ghép.** `PRIMARY KEY (organization_id, user_id)` có cấm một người dùng tham gia hai tổ chức không?

**Gợi ý:** **Không**. Cặp `(10, 7)` và `(20, 7)` khác nhau nên đều hợp lệ; chỉ cấm thêm cặp `(10, 7)` lần thứ hai.

**Bài 3 — Cột riêng lẻ có duy nhất không?** Nếu có `UNIQUE(organization_id, code)`, cùng một `organization_id` có được xuất hiện 100 lần với 100 mã dự án khác nhau không?

**Gợi ý:** **Có.** Ràng buộc duy nhất áp dụng cho **toàn bộ cặp**, không cho từng cột riêng rẽ.

**Bài 4 — Liên kết sai tenant.** Bảng `tasks` có `organization_id = 10` và `project_id = 503`, trong khi dự án 503 thuộc tổ chức 20. FK chỉ trên `project_id` có ngăn được không?

**Gợi ý:** **Không** nếu dự án 503 tồn tại. FK ghép `(organization_id, project_id)` đến khóa tương ứng ở `projects` giúp phát hiện cặp không khớp.

**Bài 5 — Trùng khi tạo đồng thời.** Hai request cùng kiểm tra “chưa có dự án `WEB`” rồi cùng chèn. Chỉ kiểm tra bằng `SELECT` có đủ không?

**Gợi ý:** **Không**. Cần ràng buộc duy nhất ở DBMS cùng cách xử lý xung đột trong giao dịch/ứng dụng.

**Bài 6 — Mã đã xóa mềm.** Một tổ chức xóa mềm dự án `WEB`. Hệ có cho dùng lại mã không?

**Gợi ý:** Chưa thể trả lời khi thiếu **quy tắc nghiệp vụ**. Nếu duy nhất cả lịch sử thì không; nếu chỉ duy nhất bản ghi hoạt động thì cần ràng buộc có điều kiện hoặc thiết kế tương đương.

**Bài 7 — Tính duy nhất của UUID.** Dùng UUID có thể bỏ tất cả ràng buộc `UNIQUE` không?

**Gợi ý:** **Không nên.** UUID được sinh đúng có xác suất trùng rất thấp, nhưng ràng buộc còn giúp bảo vệ dữ liệu trước lỗi triển khai, dữ liệu nhập trùng và các khóa nghiệp vụ như `(organization_id, code)`.

**Bài 8 — Khóa nghiệp vụ có thay đổi.** Công ty đổi mã dự án từ `WEB` sang `WEBSITE`. Các bản ghi công việc có cần đổi khóa tham chiếu không nếu dùng `project_id` làm PK?

**Gợi ý:** Thường **không**, nếu công việc tham chiếu `project_id` ổn định. Cần kiểm tra không trùng mã mới trong cùng tổ chức và cập nhật cách hiển thị/tra cứu.

**Bài 9 — Chữ hoa/thường.** `WEB` và `web` có chắc chắn bị coi là trùng khi đặt `UNIQUE(organization_id, code)` không?

**Gợi ý:** **Không chắc**. Kết quả tùy collation/kiểu dữ liệu/DBMS. Nếu nghiệp vụ yêu cầu không phân biệt hoa–thường, phải triển khai quy tắc chuẩn hóa hoặc chỉ mục/collation tương ứng.

**Bài 10 — Nhiều lần đăng ký.** Nếu học viên được phép đăng ký lại cùng lớp nhiều lần và phải giữ lịch sử, liệu `PRIMARY KEY(student_id, class_id)` còn phù hợp không?

**Gợi ý:** **Không phù hợp** nếu mỗi lần là một hàng riêng. Có thể dùng ID đăng ký riêng và ràng buộc tính duy nhất của trạng thái đang hoạt động theo quy tắc nghiệp vụ.

---

**Ghi nhớ:** **Phạm vi duy nhất là một quy tắc nghiệp vụ**, không phải một cú pháp áp dụng đồng loạt. Dùng **khóa toàn cục** khi cần định danh trong toàn bộ tập dữ liệu được kiểm soát; dùng **khóa ghép có cột tổ chức** khi mã chỉ cần duy nhất trong một tenant; dùng **khóa ghép của các phía liên kết** khi một quan hệ không được ghi hai lần. Kết hợp `PRIMARY KEY`, `UNIQUE`, `FOREIGN KEY`, `NOT NULL` và giao dịch đúng cách để bảo vệ tính toàn vẹn; kiểm tra thêm phạm vi phân tán, xóa mềm, so sánh chuỗi và phân quyền để thiết kế phù hợp khi hệ thống phát triển.
