# Quan hệ tự tham chiếu, phân cấp và quan hệ có thuộc tính

Trong một hệ thống quản trị doanh nghiệp, **nhân viên có thể quản lý nhân viên khác**, **danh mục sản phẩm có thể chứa danh mục con**, và **sinh viên có thể đăng ký nhiều lớp học**. Những trường hợp này không thể được mô tả đầy đủ chỉ bằng cách liệt kê các thực thể `NHAN_VIEN`, `DANH_MUC`, `SINH_VIEN` và `LOP_HOC`. Ta còn phải mô tả **các mối quan hệ**, số lượng đối tượng tham gia, vai trò của mỗi bên và đôi khi cả **thuộc tính của chính mối quan hệ**.

Ba mẫu thiết kế đặc biệt quan trọng là:

1. **Quan hệ tự tham chiếu (recursive/self-referencing relationship):** những cá thể thuộc **cùng một loại thực thể** có quan hệ với nhau, ví dụ nhân viên A quản lý nhân viên B.
2. **Quan hệ phân cấp (hierarchical relationship):** các thực thể được sắp thành cấu trúc cha–con, ví dụ danh mục “Máy tính” chứa “Laptop”.
3. **Quan hệ có thuộc tính (relationship with attributes):** mối liên kết mang thông tin riêng, ví dụ *lần sinh viên đăng ký lớp học* có ngày đăng ký, trạng thái và điểm kết quả.

Bài học thuộc chương **Mô hình thực thể** của học phần **DATABASE_FUNDAMENTALS**. Nắm vững ba mẫu này giúp chuyển mô hình ER sang lược đồ quan hệ, đặt khóa và ràng buộc toàn vẹn, chuẩn hóa bảng, viết SQL, xử lý giao dịch và lựa chọn cách tổ chức dữ liệu phù hợp.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Nhận diện quan hệ tự tham chiếu và phân biệt **vai trò** của các đầu mối dù chúng cùng thuộc một thực thể.
2. Xác định **bội số (cardinality)** và **tính bắt buộc/tùy chọn (optionality)** trong quan hệ một–nhiều và nhiều–nhiều.
3. Mô hình hóa cây hoặc rừng phân cấp bằng **khóa ngoại trỏ về cùng bảng**, giải thích gốc, lá, độ sâu và chu trình.
4. Viết **truy vấn đệ quy (recursive CTE)** để lấy hậu duệ trong PostgreSQL và hiểu các giới hạn khi dữ liệu có chu trình.
5. So sánh các cách lưu phân cấp: **adjacency list**, **materialized path**, **closure table** và **nested set**.
6. Xác định khi nào một thuộc tính thuộc về **thực thể** và khi nào thuộc về **mối quan hệ**, từ đó thiết kế bảng liên kết có khóa và ràng buộc phù hợp.
7. Nhận diện rủi ro khi xóa cha, đổi cha, gán cùng một đối tượng vào nhiều cha, lưu lịch sử quan hệ hoặc truy cập đồng thời.

## 2. Đọc quan hệ trong mô hình thực thể–liên kết (ER)

Trong **ER model**, **thực thể (entity)** đại diện cho một loại đối tượng có thể nhận diện, còn **mối quan hệ (relationship)** mô tả sự kết hợp giữa những thực thể. Một mô hình đúng cần trả lời đồng thời:

- **Ai hoặc cái gì tham gia?** Ví dụ `NHAN_VIEN` với `NHAN_VIEN`, hay `SINH_VIEN` với `LOP_MO`.
- **Mỗi bên đóng vai trò gì?** Ví dụ *người quản lý* và *người được quản lý* đều là nhân viên nhưng không có cùng vai trò.
- **Mỗi đối tượng có thể tham gia bao nhiêu lần?** Một quản lý có nhiều nhân viên; một nhân viên có tối đa một quản lý trực tiếp theo chính sách giả định.
- **Tham gia có bắt buộc không?** Giám đốc cao nhất có thể không có quản lý trực tiếp; một lớp vừa được mở có thể chưa có sinh viên.
- **Quan hệ có dữ liệu riêng không?** Ngày bắt đầu quản lý, ngày đăng ký lớp, điểm của một lượt học hoặc số lượng sản phẩm trên một dòng đơn hàng.

### Các dạng bội số thường gặp

| Bội số | Ý nghĩa | Ví dụ |
|---|---|---|
| **1:1** | Một bản ghi ở mỗi bên có tối đa một bản ghi liên quan ở bên kia. | Một tài khoản được gắn tối đa một hồ sơ cấu hình riêng, nếu nghiệp vụ quy định. |
| **1:N** | Một bản ghi bên A liên quan tới nhiều bản ghi bên B; mỗi B thuộc tối đa một A. | Một nhân viên quản lý nhiều nhân viên trực tiếp. |
| **M:N** | Mỗi bên có thể liên quan tới nhiều bản ghi của bên kia. | Sinh viên đăng ký nhiều lớp; mỗi lớp có nhiều sinh viên. |

Các ký hiệu như `0..1`, `1..1`, `0..N` và `1..N` bổ sung **giới hạn tối thiểu và tối đa**. Ví dụ `0..1` thể hiện liên kết có thể vắng mặt, còn `1..1` thể hiện liên kết bắt buộc và duy nhất.

**Bội số là quy tắc nghiệp vụ, không phải điều tự suy ra từ tên bảng.** Một nhân viên có một người quản lý trực tiếp chỉ đúng khi doanh nghiệp quy định như vậy; trong ma trận tổ chức, một nhân viên có thể báo cáo cho nhiều người theo các vai trò khác nhau.

## 3. Quan hệ tự tham chiếu: một thực thể ở hai vai trò

### 3.1. Khái niệm và ví dụ

Một **quan hệ tự tham chiếu** tồn tại khi hai hay nhiều vai trò trong cùng một quan hệ đều do những cá thể thuộc **cùng loại thực thể** đảm nhiệm.

Ví dụ trong quan hệ `QUAN_LY`:

~~~text
NHAN_VIEN (vai trò: người quản lý)
          |
          | QUAN_LY
          v
NHAN_VIEN (vai trò: cấp dưới)
~~~

Ta không cần tạo hai thực thể hoàn toàn khác nhau là `QUAN_LY` và `NHAN_VIEN` nếu người quản lý vẫn là một nhân viên. **Tên vai trò** làm rõ ai là người quản lý và ai là người được quản lý.

Các ví dụ khác:

- **Người dùng theo dõi người dùng:** hai vai trò *người theo dõi* và *người được theo dõi*.
- **Nhân viên hướng dẫn nhân viên:** *người hướng dẫn* và *người được hướng dẫn*.
- **Danh mục chứa danh mục con:** *danh mục cha* và *danh mục con*.
- **Sản phẩm thay thế sản phẩm:** *sản phẩm gốc* và *sản phẩm thay thế*.
- **Công việc phụ thuộc công việc:** *công việc tiền đề* và *công việc phụ thuộc*.

Quan hệ tự tham chiếu **không mặc nhiên là quan hệ phân cấp**. Quan hệ “theo dõi” có thể tạo thành mạng lưới, và “bạn bè” có thể có tính đối xứng; còn quan hệ danh mục cha–con thường phải tuân thủ quy tắc không có chu trình.

### 3.2. Quan hệ 1:N: nhân viên có quản lý trực tiếp

Giả sử mỗi nhân viên có **tối đa một** quản lý trực tiếp, nhưng một quản lý có thể phụ trách nhiều nhân viên. Mô hình logic:

~~~mermaid
erDiagram
    NHAN_VIEN o|--o{ NHAN_VIEN : "quan ly truc tiep"
    NHAN_VIEN {
        bigint employee_id PK
        text full_name
        bigint manager_id FK
    }
~~~

Diễn giải:

- Một `NHAN_VIEN` ở vai trò **cấp dưới** có **0 hoặc 1** quản lý trực tiếp.
- Một `NHAN_VIEN` ở vai trò **người quản lý** có thể quản lý **0 đến nhiều** nhân viên.
- Cấp cao nhất có thể không có người quản lý; `manager_id` khi đó có thể là `NULL`.

Đối với quan hệ 1:N tự tham chiếu, cách triển khai thông dụng trong SQL là **một khóa ngoại của bảng trỏ về khóa chính của chính bảng đó**.

~~~sql
-- PostgreSQL: mỗi nhân viên có tối đa một quản lý trực tiếp.
CREATE TABLE employees (
    employee_id BIGINT PRIMARY KEY,
    full_name   TEXT NOT NULL CHECK (BTRIM(full_name) <> ''),
    manager_id  BIGINT REFERENCES employees(employee_id)
                ON DELETE SET NULL,
    CONSTRAINT employee_cannot_manage_self
        CHECK (manager_id IS NULL OR manager_id <> employee_id)
);

INSERT INTO employees(employee_id, full_name, manager_id)
VALUES (1, 'Giám đốc', NULL);

INSERT INTO employees(employee_id, full_name, manager_id)
VALUES
    (2, 'Trưởng nhóm A', 1),
    (5, 'Trưởng nhóm B', 1);

INSERT INTO employees(employee_id, full_name, manager_id)
VALUES
    (3, 'Kỹ sư C', 2),
    (4, 'Chuyên viên D', 2);
~~~

Các mối quan hệ tạo thành:

~~~mermaid
flowchart TD
    A["1 · Giám đốc"] --> B["2 · Trưởng nhóm A"]
    A --> E["5 · Trưởng nhóm B"]
    B --> C["3 · Kỹ sư C"]
    B --> D["4 · Chuyên viên D"]
~~~

Một số quy tắc đã được DBMS kiểm tra:

- `PRIMARY KEY(employee_id)`: mỗi nhân viên có một định danh duy nhất.
- `REFERENCES employees(employee_id)`: một `manager_id` đã biết phải chỉ tới một nhân viên đang tồn tại.
- `CHECK (manager_id IS NULL OR manager_id <> employee_id)`: nhân viên không được **trỏ thẳng tới chính mình**.
- `ON DELETE SET NULL`: nếu người quản lý bị xóa, tham chiếu ở các nhân viên trực thuộc được chuyển thành NULL theo quy tắc này.

**Cảnh báo:** `ON DELETE SET NULL` là một **lựa chọn chính sách minh họa**, không phải mặc định đúng. Khi xóa quản lý, việc biến toàn bộ cấp dưới trực tiếp thành các gốc mới có thể **sai nghiệp vụ**. Tùy hệ thống có thể chọn `RESTRICT/NO ACTION`, chuyển quản lý trước khi xóa hoặc dùng chính sách vô hiệu hóa tài khoản và giữ lịch sử.

### 3.3. Truy vấn một cấp quan hệ

Tìm nhân viên có quản lý trực tiếp là người mang `employee_id = 2`:

~~~sql
SELECT employee_id, full_name
FROM employees
WHERE manager_id = 2
ORDER BY employee_id;
~~~

Kết quả là nhân viên **3 và 4**. Muốn hiển thị cả tên quản lý, dùng **self JOIN** với hai bí danh khác nhau:

~~~sql
SELECT
    e.employee_id,
    e.full_name AS employee_name,
    m.full_name AS manager_name
FROM employees AS e
LEFT JOIN employees AS m
    ON m.employee_id = e.manager_id
ORDER BY e.employee_id;
~~~

`e` đại diện cho nhân viên ở vai trò **cấp dưới**, `m` là nhân viên ở vai trò **người quản lý**. Dùng `LEFT JOIN` giữ được các nhân viên không có quản lý trực tiếp; `manager_name` của họ sẽ là NULL.

**Self JOIN thông thường chỉ đi qua một cạnh liên kết** trong ví dụ này. Muốn tìm mọi cấp dưới ở nhiều tầng, cần kỹ thuật truy vấn đệ quy hoặc mô hình dữ liệu khác hỗ trợ truy vấn phân cấp.

## 4. Phân cấp: cây, rừng và đồ thị có hướng

### 4.1. Các khái niệm cấu trúc

Trong một **cây phân cấp (tree)** có hướng từ cha xuống con:

- **Gốc (root):** nút không có cha trong cây.
- **Cha/con (parent/child):** hai nút có liên hệ trực tiếp một cấp.
- **Tổ tiên/hậu duệ (ancestor/descendant):** các nút có đường đi theo quan hệ cha–con qua một hoặc nhiều cấp.
- **Lá (leaf):** nút không có con.
- **Độ sâu (depth):** số cạnh từ gốc đến nút, theo quy ước gốc có độ sâu 0.
- **Cây con (subtree):** một nút cùng tất cả các hậu duệ của nó.

Một **rừng (forest)** là tập nhiều cây, tương ứng có thể có nhiều gốc độc lập. Một cấu trúc phân cấp dạng cây/rừng thông thường cần bảo đảm:

1. Mỗi nút có **tối đa một cha**.
2. Không có **chu trình**, chẳng hạn A là cha của B, B là cha của C nhưng C lại là cha của A.
3. Các liên kết cha–con trỏ đến **nút tồn tại**.

Một số nghiệp vụ lại cho phép nút có **nhiều cha**, ví dụ một sản phẩm thuộc nhiều nhóm chủ đề hoặc một nhân viên báo cáo cho cả quản lý chuyên môn lẫn quản lý dự án. Khi đó cấu trúc không còn là cây đơn giản: nó có thể là **đồ thị có hướng không chu trình (DAG)** nếu vẫn cấm chu trình, hoặc đồ thị tổng quát nếu không cấm.

> **Phân biệt quan trọng:** “có thứ bậc” không đủ để kết luận dữ liệu là cây. Phải hỏi rõ **mỗi nút có tối đa bao nhiêu cha** và **có cho phép đường đi quay lại nút cũ hay không**.

### 4.2. Đưa cây danh mục vào một bảng

Ví dụ một cây danh mục sản phẩm:

~~~mermaid
flowchart TD
    A["10 · Điện tử"] --> B["11 · Máy tính"]
    A --> E["14 · Âm thanh"]
    B --> C["12 · Laptop"]
    B --> D["13 · Linh kiện"]
~~~

Có thể biểu diễn bằng **adjacency list**: lưu `parent_category_id` trên mỗi dòng con.

~~~sql
CREATE TABLE categories (
    category_id BIGINT PRIMARY KEY,
    category_name TEXT NOT NULL
                  CHECK (BTRIM(category_name) <> ''),
    parent_category_id BIGINT REFERENCES categories(category_id),
    CONSTRAINT category_not_own_parent
        CHECK (
            parent_category_id IS NULL
            OR parent_category_id <> category_id
        )
);

INSERT INTO categories(category_id, category_name, parent_category_id)
VALUES (10, 'Điện tử', NULL);

INSERT INTO categories(category_id, category_name, parent_category_id)
VALUES
    (11, 'Máy tính', 10),
    (14, 'Âm thanh', 10);

INSERT INTO categories(category_id, category_name, parent_category_id)
VALUES
    (12, 'Laptop', 11),
    (13, 'Linh kiện', 11);
~~~

Trong bảng:

| category_id | category_name | parent_category_id |
|---:|---|---:|
| 10 | Điện tử | NULL |
| 11 | Máy tính | 10 |
| 12 | Laptop | 11 |
| 13 | Linh kiện | 11 |
| 14 | Âm thanh | 10 |

`category_id = 10` là **gốc**; `12`, `13` và `14` là các **lá**. `11` là cha trực tiếp của `12` và `13`; `10` là tổ tiên của cả bốn danh mục còn lại.

### 4.3. Truy vấn nhiều cấp bằng WITH RECURSIVE

Ví dụ lấy **toàn bộ cây con bắt đầu từ danh mục 11**, bao gồm chính nút 11. PostgreSQL hỗ trợ **CTE đệ quy** bằng `WITH RECURSIVE`:

~~~sql
WITH RECURSIVE category_subtree AS (
    -- Bước khởi tạo: bắt đầu tại danh mục 11.
    SELECT
        c.category_id,
        c.category_name,
        c.parent_category_id,
        0 AS depth,
        ARRAY[c.category_id]::BIGINT[] AS path
    FROM categories AS c
    WHERE c.category_id = 11

    UNION ALL

    -- Bước đệ quy: tìm các con của mỗi nút đã phát hiện.
    SELECT
        child.category_id,
        child.category_name,
        child.parent_category_id,
        parent.depth + 1,
        parent.path || child.category_id
    FROM categories AS child
    JOIN category_subtree AS parent
      ON child.parent_category_id = parent.category_id
    WHERE NOT child.category_id = ANY(parent.path)
)
SELECT category_id, category_name, depth, path
FROM category_subtree
ORDER BY path;
~~~

Kết quả minh họa:

| category_id | category_name | depth | path |
|---:|---|---:|---|
| 11 | Máy tính | 0 | `{11}` |
| 12 | Laptop | 1 | `{11,12}` |
| 13 | Linh kiện | 1 | `{11,13}` |

**Cách hoạt động:**

1. Phần đầu lấy nút gốc **của cây con cần tìm**.
2. `UNION ALL` kết hợp các nút đã biết với các con của chúng.
3. `JOIN category_subtree` được lặp lại cho đến khi không có con mới theo điều kiện truy vấn.
4. `depth` cho biết số cấp tính từ nút 11.
5. Mảng `path` lưu các ID đã đi qua; điều kiện `NOT child.category_id = ANY(parent.path)` giúp không lặp lại một nút **trên cùng đường đi**, tránh đệ quy vô hạn nếu dữ liệu tồn tại chu trình.

Việc có điều kiện bảo vệ trong **truy vấn** không có nghĩa **bảng đã được bảo đảm không có chu trình**. Truy vấn này chỉ tránh đi lặp trên cùng đường; ràng buộc dữ liệu phải được xử lý riêng.

### 4.4. Truy vấn tổ tiên và đường đi tới gốc

Tìm các tổ tiên của danh mục Laptop (ID 12), đi theo `parent_category_id` ngược lên:

~~~sql
WITH RECURSIVE ancestor_chain AS (
    SELECT
        category_id, category_name, parent_category_id,
        0 AS distance,
        ARRAY[category_id]::BIGINT[] AS path
    FROM categories
    WHERE category_id = 12

    UNION ALL

    SELECT
        p.category_id, p.category_name, p.parent_category_id,
        a.distance + 1,
        a.path || p.category_id
    FROM categories AS p
    JOIN ancestor_chain AS a
      ON p.category_id = a.parent_category_id
    WHERE NOT p.category_id = ANY(a.path)
)
SELECT category_id, category_name, distance
FROM ancestor_chain
ORDER BY distance;
~~~

Kết quả: `12 – Laptop` (khoảng cách 0), `11 – Máy tính` (1), `10 – Điện tử` (2). Nếu chỉ muốn **tổ tiên thực sự**, thêm `WHERE distance > 0` ở truy vấn ngoài.

### 4.5. Tìm danh mục lá

Một danh mục là **lá** khi không có danh mục nào tham chiếu đến nó như cha:

~~~sql
SELECT c.category_id, c.category_name
FROM categories AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM categories AS child
    WHERE child.parent_category_id = c.category_id
)
ORDER BY c.category_id;
~~~

Trong dữ liệu ví dụ, kết quả là các danh mục **12, 13 và 14**. `NOT EXISTS` mô tả rõ ý định và tránh một số bẫy NULL thường gặp với `NOT IN`.

## 5. Ràng buộc quan trọng đối với dữ liệu phân cấp

### 5.1. Không tự tham chiếu trực tiếp chưa đủ để cấm chu trình

Ràng buộc:

~~~sql
CHECK (parent_category_id IS NULL
       OR parent_category_id <> category_id)
~~~

chỉ chặn một cạnh tự trỏ `A → A`. Nó **không chặn** chu trình dài hơn như:

~~~text
A là cha của B
B là cha của C
C là cha của A
~~~

Trong sơ đồ nhân viên mục 3, nếu gán `manager_id = 3` cho nhân viên 2 trong khi nhân viên 3 vẫn báo cáo trực tiếp cho nhân viên 2, cả hai ID đều có thật và không ai tự trỏ trực tiếp; nhưng đã tạo thành vòng **2 ↔ 3**.

Một kiểm tra trước khi đổi cha có thể đi từ **cha mới dự kiến** ngược lên tổ tiên, xem có gặp **nút đang được chuyển** hay không:

~~~sql
-- Ví dụ: có tạo chu trình nếu đặt nhân viên 2
-- báo cáo cho nhân viên 3 không?
WITH RECURSIVE prospective_ancestors AS (
    SELECT
        employee_id,
        manager_id,
        ARRAY[employee_id]::BIGINT[] AS path
    FROM employees
    WHERE employee_id = 3

    UNION ALL

    SELECT
        e.employee_id,
        e.manager_id,
        pa.path || e.employee_id
    FROM employees AS e
    JOIN prospective_ancestors AS pa
      ON e.employee_id = pa.manager_id
    WHERE NOT e.employee_id = ANY(pa.path)
)
SELECT EXISTS (
    SELECT 1
    FROM prospective_ancestors
    WHERE employee_id = 2
) AS would_create_cycle;
~~~

Với dữ liệu mục 3, kết quả là **TRUE**, vì từ nhân viên 3 đi ngược lên sẽ gặp nhân viên 2. **Đây chỉ là truy vấn kiểm tra**, không tự ngăn một `UPDATE` khác tạo chu trình.

Trong môi trường nhiều giao dịch đồng thời, **kiểm tra rồi cập nhật bằng hai thao tác không được đồng bộ hóa** có thể gặp tình huống mỗi giao dịch quan sát cấu trúc cũ rồi cùng tạo ra một chu trình. Một giải pháp thực tế cần bảo đảm **kiểm tra và thay đổi là một đơn vị được bảo vệ**, ví dụ thiết kế trigger/logic giao dịch thích hợp, khóa những phần liên quan hoặc dùng cơ chế đồng bộ hóa phù hợp. Việc chỉ thêm `FOREIGN KEY` và `CHECK(parent_id <> id)` không đủ.

### 5.2. Xóa cha và giữ toàn vẹn tham chiếu

| Chính sách | Ý nghĩa | Tình huống cần cân nhắc |
|---|---|---|
| **RESTRICT / NO ACTION** | Không cho xóa cha khi còn tham chiếu chưa được giải quyết; thời điểm kiểm tra có thể khác giữa các chế độ và DBMS. | Phù hợp khi phải chuyển con sang cha khác trước khi xóa. |
| **SET NULL** | Khi xóa cha, liên kết ở con được chuyển thành NULL. | Hợp lý nếu con có thể trở thành gốc mới; không phù hợp nếu mọi con bắt buộc có cha. |
| **CASCADE** | Thao tác xóa cha có thể kéo theo xóa các dòng phụ thuộc theo ràng buộc. | Có thể nguy hiểm với một cây lớn, đặc biệt khi xóa nhầm nút gốc. |
| **Không xóa vật lý** | Đánh dấu không còn hiệu lực và giữ bản ghi, lịch sử quan hệ. | Phù hợp khi cần truy vết tổ chức, chứng từ hoặc phân tích lịch sử. |

Chọn chính sách dựa trên ngữ nghĩa nghiệp vụ. Không nên đặt `ON DELETE CASCADE` cho phân cấp nhân viên chỉ vì muốn xóa “cho tiện”; xóa một cấp quản lý không có nghĩa xóa hồ sơ của toàn bộ cấp dưới.

### 5.3. Cấu trúc phân cấp có nhiều gốc hoặc nhiều cha

`parent_id IS NULL` thường đại diện cho **nút gốc** trong adjacency list. Một bảng có thể cho phép **nhiều gốc** khi mô hình là rừng; nếu cần **đúng một gốc** cho cả tổ chức, phải có thêm quy tắc kiểm soát ở mức hệ thống. `CHECK` trên một dòng không tự bảo đảm có đúng một dòng có cha NULL.

Nếu một danh mục có **nhiều danh mục cha**, một cột `parent_category_id` không thể lưu đầy đủ các liên kết. Khi đó có thể tách quan hệ:

~~~sql
CREATE TABLE category_parent_links (
    parent_category_id BIGINT NOT NULL
        REFERENCES categories(category_id),
    child_category_id BIGINT NOT NULL
        REFERENCES categories(category_id),
    PRIMARY KEY (parent_category_id, child_category_id),
    CHECK (parent_category_id <> child_category_id)
);
~~~

Bảng này cho phép cùng một con có nhiều cha. Tuy nhiên, nó **không tự cấm chu trình dài hơn**. Với một DAG, ứng dụng/DBMS vẫn phải thực thi quy tắc không có chu trình. Đồng thời cần quyết định liệu có giữ cột `categories.parent_category_id` từ mô hình cây cũ hay chuyển hoàn toàn sang bảng cạnh; duy trì cả hai mà không đồng bộ có thể tạo ra hai nguồn sự thật mâu thuẫn.

### 5.4. Phân cấp trong nhiều tenant

Một nền tảng có nhiều tổ chức cần tránh cho nhân viên của tenant A báo cáo cho nhân viên thuộc tenant B chỉ vì các ID tồn tại.

Mẫu ràng buộc khóa ngoại ghép trong PostgreSQL:

~~~sql
CREATE TABLE tenant_employees (
    tenant_id   BIGINT NOT NULL,
    employee_id BIGINT NOT NULL,
    full_name   TEXT NOT NULL,
    manager_id  BIGINT,
    PRIMARY KEY (tenant_id, employee_id),
    FOREIGN KEY (tenant_id, manager_id)
        REFERENCES tenant_employees(tenant_id, employee_id),
    CHECK (manager_id IS NULL OR manager_id <> employee_id)
);
~~~

Nhờ `FOREIGN KEY (tenant_id, manager_id)`, một quản lý đã biết phải thuộc **đúng tenant**. Theo quy tắc mặc định của khóa ngoại ghép trong PostgreSQL (`MATCH SIMPLE`), khi `manager_id` NULL, hàng có thể đại diện cho nhân viên gốc. Tuy nhiên, quy tắc chống chu trình trong phạm vi tenant **vẫn là vấn đề riêng**.

## 6. Các cách biểu diễn phân cấp trong cơ sở dữ liệu

Adjacency list rất phổ biến, nhưng không phải lúc nào cũng tối ưu với mọi kiểu truy vấn. Bốn kỹ thuật thường gặp:

| Kỹ thuật | Cách biểu diễn | Ưu điểm | Hạn chế |
|---|---|---|---|
| **Adjacency list** | Mỗi nút lưu `parent_id`. | Đơn giản, dễ thay đổi một quan hệ cha–con; dùng khóa ngoại trực tiếp. | Truy vấn toàn bộ hậu duệ/tổ tiên cần đệ quy hoặc xử lý bổ sung. |
| **Materialized path** | Mỗi nút lưu đường đi như `/10/11/12/`. | Dễ tìm theo tiền tố đường đi nếu chỉ mục/biểu diễn thích hợp. | Chuyển một nhánh có thể phải cập nhật đường đi của nhiều hậu duệ; cần kiểm soát dấu phân cách và tính hợp lệ. |
| **Closure table** | Bảng lưu cặp `(ancestor_id, descendant_id, depth)`. | Truy vấn tổ tiên/hậu duệ nhiều cấp thuận tiện. | Tốn thêm dòng lưu trữ và phải cập nhật nhiều quan hệ khi thay đổi cây. |
| **Nested set** | Mỗi nút lưu khoảng `left_value`, `right_value` theo một thứ tự duyệt cây. | Tìm cây con bằng điều kiện khoảng số. | Thêm, xóa hoặc di chuyển nhánh có thể cập nhật nhiều nút. |

### 6.1. Ví dụ closure table

Với cây `10 → 11 → 12` và `11 → 13`, closure table có thể chứa:

| ancestor_id | descendant_id | depth |
|---:|---:|---:|
| 10 | 10 | 0 |
| 10 | 11 | 1 |
| 10 | 12 | 2 |
| 10 | 13 | 2 |
| 11 | 11 | 0 |
| 11 | 12 | 1 |
| 11 | 13 | 1 |
| 12 | 12 | 0 |
| 13 | 13 | 0 |

Các dòng có `depth = 0` biểu diễn nút với chính nó theo **quy ước của closure table**, không có nghĩa cây có quan hệ cha–con tự trỏ. Khi cần liệt kê hậu duệ **thực sự** của danh mục 11, tìm `ancestor_id = 11 AND depth > 0`.

Mô hình bảng có thể là:

~~~sql
CREATE TABLE category_closure (
    ancestor_id BIGINT NOT NULL REFERENCES categories(category_id),
    descendant_id BIGINT NOT NULL REFERENCES categories(category_id),
    depth INTEGER NOT NULL CHECK (depth >= 0),
    PRIMARY KEY (ancestor_id, descendant_id),
    CHECK (
        (ancestor_id = descendant_id AND depth = 0)
        OR
        (ancestor_id <> descendant_id AND depth > 0)
    )
);
~~~

Ràng buộc trên **không tự bảo đảm** closure table liệt kê **đầy đủ và chính xác mọi đường đi**. Cần có quy trình cập nhật đồng bộ khi thêm, đổi cha hoặc xóa nhánh. Với cấu trúc nhiều đường đi khác nhau giữa cùng một cặp nút (DAG), còn phải định nghĩa `depth` biểu diễn đường đi ngắn nhất, dài nhất hay từng đường đi riêng; mô hình khóa `(ancestor_id, descendant_id)` không đủ để lưu nhiều đường đi phân biệt.

### 6.2. Tiêu chí chọn biểu diễn

- Cấu trúc **thay đổi thường xuyên**, ít truy vấn nhiều cấp: adjacency list thường là điểm khởi đầu phù hợp.
- Cần tra cứu toàn bộ cây con **rất thường xuyên**, ít đổi cha: materialized path hoặc closure table có thể đáng cân nhắc.
- Cần hỗ trợ **nhiều cha**: kiểm tra mô hình bảng liên kết và truy vấn đồ thị; không ép về một cột `parent_id`.
- Hệ thống nhỏ: ưu tiên **đơn giản và có ràng buộc rõ**, chỉ thêm bảng phụ/đường dẫn được tiền tính khi dữ liệu và kế hoạch truy vấn cho thấy lợi ích.

Chỉ mục trên `parent_id` có thể cải thiện truy vấn tìm con và các bước JOIN đệ quy. Trong PostgreSQL, một khóa ngoại **không tự tạo chỉ mục cho cột tham chiếu ở bảng con**; cân nhắc:

~~~sql
CREATE INDEX idx_categories_parent
    ON categories(parent_category_id);

CREATE INDEX idx_employees_manager
    ON employees(manager_id);
~~~

Chỉ mục có chi phí lưu trữ và ghi, vì vậy cần quan sát truy vấn thực tế bằng `EXPLAIN` và các công cụ phù hợp trước khi tối ưu quá mức.

## 7. Quan hệ có thuộc tính: dữ liệu thuộc về liên kết

### 7.1. Phân biệt thuộc tính thực thể và thuộc tính quan hệ

Giả sử một sinh viên học nhiều lớp, mỗi lớp có nhiều sinh viên. Với mỗi **lượt đăng ký**, hệ thống cần biết:

- **Ngày giờ đăng ký**;
- **Trạng thái**: đang học, đã rút hoặc đã hoàn thành;
- **Điểm cuối kỳ**, nếu lượt đăng ký đã hoàn thành.

Những thông tin này **không thuộc riêng một sinh viên**: một sinh viên có thể có ngày đăng ký và điểm khác nhau ở nhiều lớp. Chúng cũng **không thuộc riêng một lớp**: các sinh viên đăng ký cùng lớp vào những thời điểm khác nhau và có điểm khác nhau.

Chúng thuộc về **mối quan hệ cụ thể giữa một sinh viên và một lớp được mở**.

~~~mermaid
erDiagram
    SINH_VIEN ||--o{ DANG_KY : "thuc hien"
    LOP_MO ||--o{ DANG_KY : "nhan"
    SINH_VIEN {
        bigint student_id PK
        text full_name
    }
    LOP_MO {
        bigint offering_id PK
        text course_code
        text semester_code
        text section_code
    }
    DANG_KY {
        bigint student_id PK, FK
        bigint offering_id PK, FK
        timestamptz enrolled_at
        text status
        numeric final_grade
    }
~~~

Trong ER khái niệm, đây có thể được vẽ như một **quan hệ M:N có thuộc tính**. Khi chuyển sang **mô hình quan hệ SQL**, ta thường tạo **bảng liên kết (associative/junction table)**; khi liên kết có trạng thái và vòng đời riêng, bảng đó cũng được gọi là **thực thể kết hợp (associative entity)**.

### 7.2. Từ quan hệ M:N sang ba bảng SQL

Ví dụ PostgreSQL minh họa một sinh viên chỉ có **một lượt đăng ký cho mỗi lớp mở**:

~~~sql
CREATE TABLE students (
    student_id BIGINT PRIMARY KEY,
    full_name  TEXT NOT NULL
);

CREATE TABLE course_offerings (
    offering_id   BIGINT PRIMARY KEY,
    course_code   TEXT NOT NULL,
    semester_code TEXT NOT NULL,
    section_code  TEXT NOT NULL,
    UNIQUE (course_code, semester_code, section_code)
);

CREATE TABLE enrollments (
    student_id  BIGINT NOT NULL REFERENCES students(student_id),
    offering_id BIGINT NOT NULL
                REFERENCES course_offerings(offering_id),
    enrolled_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    status      VARCHAR(12) NOT NULL DEFAULT 'ACTIVE'
                CHECK (status IN ('ACTIVE', 'DROPPED', 'COMPLETED')),
    final_grade NUMERIC(4, 2)
                CHECK (final_grade BETWEEN 0 AND 10),
    PRIMARY KEY (student_id, offering_id),
    CONSTRAINT grade_matches_status
        CHECK (
            (status = 'COMPLETED' AND final_grade IS NOT NULL)
            OR
            (status IN ('ACTIVE', 'DROPPED') AND final_grade IS NULL)
        )
);
~~~

Đặc điểm của lược đồ:

1. `students` lưu thuộc tính của **sinh viên**.
2. `course_offerings` lưu thuộc tính của **lớp mở theo kỳ và nhóm lớp**; không đồng nhất một học phần với một lần mở lớp.
3. `enrollments` lưu mối liên kết **giữa đúng một sinh viên và đúng một lớp mở**.
4. `PRIMARY KEY (student_id, offering_id)` cấm hai dòng đăng ký trùng cặp theo quy tắc giả định.
5. Hai `FOREIGN KEY` bảo đảm cả sinh viên và lớp đều tồn tại.
6. `enrolled_at`, `status` và `final_grade` là **thuộc tính của lượt đăng ký**.
7. `CHECK` thể hiện quy tắc **điểm chỉ xuất hiện khi đã hoàn thành**, và khi hoàn thành phải có điểm trong mô hình minh họa này.

Đối với cơ sở đào tạo thực tế, quy tắc chấm điểm có thể phức tạp hơn: hoàn thành nhưng chưa chốt điểm, hoãn thi, điểm chữ, nhiều thành phần đánh giá... Cần điều chỉnh lược đồ theo nghiệp vụ chứ không mặc định quy tắc minh họa áp dụng cho mọi nơi.

### 7.3. Chèn và truy vấn dữ liệu quan hệ có thuộc tính

~~~sql
INSERT INTO students(student_id, full_name)
VALUES (101, 'Nguyễn An'),
       (102, 'Trần Bình');

INSERT INTO course_offerings
    (offering_id, course_code, semester_code, section_code)
VALUES (3001, 'DB101', '2026-FALL', '01'),
       (3002, 'DB101', '2026-FALL', '02');

INSERT INTO enrollments
    (student_id, offering_id, status, final_grade)
VALUES
    (101, 3001, 'ACTIVE', NULL),
    (102, 3001, 'COMPLETED', 8.50),
    (101, 3002, 'DROPPED', NULL);

SELECT
    s.student_id,
    s.full_name,
    co.course_code,
    co.semester_code,
    co.section_code,
    e.enrolled_at,
    e.status,
    e.final_grade
FROM enrollments AS e
JOIN students AS s
  ON s.student_id = e.student_id
JOIN course_offerings AS co
  ON co.offering_id = e.offering_id
ORDER BY s.student_id, co.offering_id;
~~~

Ví dụ cho thấy **cùng sinh viên 101** có hai trạng thái ở hai lớp mở; **cùng lớp 3001** có hai sinh viên với hai trạng thái khác nhau. Vì vậy, đặt `status` hay `final_grade` trực tiếp vào `students` hoặc `course_offerings` sẽ biểu diễn sai ý nghĩa.

### 7.4. Khi một cặp thực thể có thể có nhiều lần liên kết

Khóa ghép `(student_id, offering_id)` chỉ phù hợp khi một cặp có tối đa một bản ghi theo định nghĩa. Nếu một sinh viên có thể **rút rồi đăng ký lại cùng lớp nhiều lần**, mỗi lần có ngày và trạng thái riêng, một cặp khóa như trên quá chặt.

Có thể xem **mỗi lượt đăng ký** là một thực thể có định danh:

~~~sql
-- Phương án thiết kế thay thế, không chạy cùng
-- CREATE TABLE enrollments ở mục trước khi trùng tên bảng.
CREATE TABLE enrollment_attempts (
    enrollment_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    student_id    BIGINT NOT NULL REFERENCES students(student_id),
    offering_id   BIGINT NOT NULL
                  REFERENCES course_offerings(offering_id),
    attempt_no    INTEGER NOT NULL CHECK (attempt_no > 0),
    enrolled_at   TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    status        TEXT NOT NULL
                  CHECK (status IN ('ACTIVE', 'DROPPED', 'COMPLETED')),
    UNIQUE (student_id, offering_id, attempt_no)
);
~~~

`enrollment_id` nhận diện một lượt đăng ký, còn `UNIQUE (student_id, offering_id, attempt_no)` bảo vệ quy tắc **mỗi số lần thử là duy nhất trong một cặp sinh viên–lớp**. Nếu nghiệp vụ còn yêu cầu **tối đa một lượt đang hoạt động**, cần thêm ràng buộc phù hợp, ví dụ chỉ mục duy nhất có điều kiện của PostgreSQL hoặc giải pháp tương đương.

Lựa chọn giữa **khóa ghép** và **khóa thay thế** phải bắt đầu từ câu hỏi: *“Một bản ghi biểu diễn một liên kết duy nhất, hay một lần phát sinh của liên kết theo thời gian?”*

## 8. Quan hệ có thuộc tính trong bán hàng và quan hệ tự tham chiếu M:N

### 8.1. Dòng đơn hàng: số lượng và đơn giá thuộc về quan hệ đặt mua

Một đơn hàng chứa nhiều sản phẩm; một sản phẩm xuất hiện trong nhiều đơn hàng. Quan hệ M:N này được biểu diễn thành bảng dòng đơn:

~~~text
DON_HANG (order_id, ordered_at, customer_id, ...)
SAN_PHAM  (product_id, current_price, ...)

CHI_TIET_DON_HANG (
    order_id,
    line_no,
    product_id,
    quantity,
    unit_price_at_order
)
~~~

Ở đây:

- `quantity` là **số lượng sản phẩm trong dòng đặt mua cụ thể**, không phải thuộc tính cố định của sản phẩm.
- `unit_price_at_order` là **đơn giá áp dụng khi đặt mua**, không nhất thiết bằng `current_price` của sản phẩm hôm nay.
- `(order_id, line_no)` có thể là khóa chính để cho phép một sản phẩm xuất hiện ở nhiều dòng với các tùy chọn hoặc điều kiện giá khác nhau.

Ví dụ ràng buộc trên bảng liên kết:

~~~sql
-- Mô tả độc lập về cấu trúc, giả sử orders và products
-- đã có khóa chính tương ứng.
CREATE TABLE order_lines (
    order_id BIGINT NOT NULL REFERENCES orders(order_id),
    line_no INTEGER NOT NULL CHECK (line_no > 0),
    product_id BIGINT NOT NULL REFERENCES products(product_id),
    quantity NUMERIC(12, 3) NOT NULL CHECK (quantity > 0),
    unit_price_at_order NUMERIC(14, 2) NOT NULL
                        CHECK (unit_price_at_order >= 0),
    PRIMARY KEY (order_id, line_no)
);
~~~

Đây là **ví dụ lược đồ minh họa**, không phải khối lệnh tự chạy ngay sau ví dụ `students`; hai bảng `orders` và `products` cần được tạo trước với khóa tương thích. Cũng không nên thêm `UNIQUE(order_id, product_id)` nếu nghiệp vụ cho phép cùng sản phẩm ở nhiều dòng có tùy chọn, thời điểm hoặc giá khác nhau.

Lưu giá tại thời điểm giao dịch có thể cần thiết để **giữ nguyên chứng từ và đối soát lịch sử**. Đây không nhất thiết là “dư thừa sai”: giá hiện tại và giá đã chốt là **hai sự kiện nghiệp vụ khác nhau**.

### 8.2. Quan hệ tự tham chiếu M:N có thuộc tính

Không phải mọi quan hệ giữa các nhân viên đều là một người có đúng một quản lý. Một nhân viên có thể hướng dẫn **nhiều** đồng nghiệp và đồng thời nhận hướng dẫn từ **nhiều** người khác. Quan hệ `HUONG_DAN` là **M:N tự tham chiếu**, có thể mang thuộc tính ngày bắt đầu và lĩnh vực.

~~~sql
CREATE TABLE employee_mentorships (
    mentor_id BIGINT NOT NULL REFERENCES employees(employee_id),
    mentee_id BIGINT NOT NULL REFERENCES employees(employee_id),
    started_on DATE NOT NULL DEFAULT CURRENT_DATE,
    topic TEXT NOT NULL CHECK (BTRIM(topic) <> ''),
    PRIMARY KEY (mentor_id, mentee_id, started_on),
    CHECK (mentor_id <> mentee_id)
);
~~~

Giải thích:

- Cả `mentor_id` và `mentee_id` đều trỏ tới `employees(employee_id)`, nhưng có **vai trò khác nhau**.
- `started_on` và `topic` thuộc **lần quan hệ hướng dẫn**, không thuộc riêng một người.
- Khóa ghép ngăn ghi hai quan hệ có cùng mentor, mentee và ngày bắt đầu theo giả định nghiệp vụ.
- `CHECK (mentor_id <> mentee_id)` chặn tự hướng dẫn trực tiếp, **không** chặn một vòng hướng dẫn nhiều người; việc vòng đó có được phép hay không là quy tắc riêng.

Đây là ví dụ kết hợp **quan hệ tự tham chiếu** với **quan hệ có thuộc tính**. Nó không tự trở thành cây vì mỗi nhân viên có thể xuất hiện trong nhiều cạnh ở cả hai vai trò.

## 9. Phân biệt nơi đặt thuộc tính của quan hệ

Một cách quyết định là hỏi: **“Nếu chỉ biết một thực thể mà chưa biết đối tượng liên kết, thuộc tính này đã có giá trị xác định chưa?”**

| Thuộc tính | Thuộc về thực thể hay quan hệ? | Vì sao? |
|---|---|---|
| Tên nhân viên | `NHAN_VIEN` | Xác định theo nhân viên, không phụ thuộc ai quản lý. |
| Mã danh mục | `DANH_MUC` | Nhận diện nút danh mục. |
| Mã quản lý trực tiếp hiện tại | Quan hệ tự tham chiếu; có thể lưu làm FK tại nhân viên | Biểu diễn cạnh quản lý hiện hành của nhân viên. |
| Ngày bắt đầu quan hệ hướng dẫn | `HUONG_DAN` | Cùng một người có thể có ngày bắt đầu khác nhau với từng đồng nghiệp. |
| Tên lớp học | `LOP_MO` | Là thuộc tính của lớp được mở. |
| Ngày đăng ký và điểm lớp | `DANG_KY` | Xác định theo đúng cặp sinh viên–lớp hoặc một lượt đăng ký. |
| Số lượng dòng đơn | `CHI_TIET_DON_HANG` | Phụ thuộc dòng đặt mua cụ thể. |
| Giá sản phẩm hiện hành | `SAN_PHAM` hoặc bảng lịch sử giá | Là chính sách giá hiện tại, không đồng nhất với giá đã chốt của từng đơn. |

### 9.1. Quan hệ 1:N có thuộc tính có bắt buộc có bảng riêng?

**Không.** Nếu mỗi nhân viên chỉ có **một quản lý trực tiếp hiện hành**, có thể lưu `manager_id` và `manager_assigned_at` trên cùng dòng nhân viên. Ví dụ **lược đồ độc lập** dưới đây minh họa phương án ấy mà không thay đổi bảng `employees` ở mục 3:

~~~sql
CREATE TABLE employees_current_manager_example (
    employee_id BIGINT PRIMARY KEY,
    full_name TEXT NOT NULL,
    manager_id BIGINT
        REFERENCES employees_current_manager_example(employee_id),
    manager_assigned_at TIMESTAMPTZ,
    CONSTRAINT manager_assignment_consistent
        CHECK (
            (manager_id IS NULL AND manager_assigned_at IS NULL)
            OR
            (manager_id IS NOT NULL AND manager_assigned_at IS NOT NULL)
        ),
    CONSTRAINT employee_not_own_manager
        CHECK (manager_id IS NULL OR manager_id <> employee_id)
);
~~~

Về mặt khái niệm, `manager_assigned_at` gắn với **liên kết quản lý hiện tại**; về mặt quan hệ, nó được lưu cùng dòng phía N vì mỗi nhân viên chỉ có tối đa một quản lý. Nếu muốn **di trú bảng `employees` đã có dữ liệu** từ mục 3 theo mô hình này, phải thêm cột, bổ sung **ngày gán quản lý thực tế** cho các dòng đã có quản lý rồi mới áp dụng CHECK mới. Không nên tùy tiện điền `CURRENT_TIMESTAMP` để làm giả ngày bổ nhiệm trong lịch sử.

Nếu cần **toàn bộ lịch sử các lần đổi quản lý**, một cặp cột hiện hành sẽ không đủ. Khi đó nên tạo bảng như `management_assignments(employee_id, manager_id, valid_from, valid_to)` với khóa và quy tắc không chồng lấn khoảng thời gian theo nghiệp vụ.

### 9.2. Quan hệ bậc ba và nhiều vai trò

Không phải quan hệ nào cũng tách được thành các cặp độc lập mà không mất ý nghĩa. Ví dụ:

> *Một nhà cung cấp cung cấp một sản phẩm cho một chi nhánh với một mức giá hợp đồng.*

Giá có thể phụ thuộc **đồng thời vào nhà cung cấp, sản phẩm và chi nhánh**. Nếu chỉ lưu các liên kết hai ngôi “nhà cung cấp–sản phẩm” và “sản phẩm–chi nhánh”, ta chưa chắc suy ra được **đúng bộ ba có hợp đồng với giá nào**.

Khi đó cần quan hệ bậc ba hoặc thực thể kết hợp chứa đủ khóa:

~~~text
GIA_CUNG_UNG(
    supplier_id,
    product_id,
    branch_id,
    agreed_price,
    valid_from,
    valid_to
)
~~~

Khóa và tính duy nhất còn phụ thuộc **mỗi bộ ba có thể có bao nhiêu hợp đồng theo thời gian**. Nếu nhiều thời kỳ hiệu lực, không thể mặc định một `UNIQUE(supplier_id, product_id, branch_id)` cho mọi dòng. Đây là lý do phải làm rõ **ngữ nghĩa của quan hệ trước khi đặt khóa**.

## 10. Các lỗi mô hình hóa thường gặp

| Lỗi | Vì sao sai hoặc gây rủi ro | Hướng xử lý |
|---|---|---|
| Tạo bảng `MANAGER` và `EMPLOYEE` độc lập dù quản lý cũng là nhân viên | Trùng thực thể, khó quản lý vai trò và thay đổi chức vụ. | Dùng quan hệ tự tham chiếu hoặc vai trò/quan hệ rõ ràng. |
| Cho rằng `CHECK(parent_id <> id)` cấm mọi chu trình | Chỉ cấm chu trình độ dài 1. | Kiểm tra đường tổ tiên và bảo vệ thay đổi bằng giao dịch/khóa thích hợp. |
| Dùng một `parent_id` khi một nút có thể có nhiều cha | Không thể biểu diễn đủ các liên kết. | Dùng bảng cạnh M:N và xác định có cho phép DAG/cycle không. |
| Xóa cha bằng `ON DELETE CASCADE` mà chưa xét nghiệp vụ | Có thể xóa toàn bộ nhánh một cách ngoài ý muốn. | Chọn chính sách xóa theo vòng đời, cân nhắc vô hiệu hóa hoặc chuyển cha. |
| Đặt `final_grade` trên `students` | Một sinh viên học nhiều lớp nên không có một điểm chung cho mọi lần học. | Đặt ở bảng `enrollments` hoặc thực thể lượt học. |
| Đặt `quantity` trên `products` để biểu diễn số lượng đặt mua | Một sản phẩm xuất hiện trong nhiều đơn với số lượng khác nhau. | Đặt ở `order_lines`, phân biệt tồn kho với số lượng đặt mua. |
| Chỉ dùng hai khóa ngoại trong bảng đăng ký mà không có UNIQUE/PK phù hợp | Cho phép bản ghi trùng một liên kết khi nghiệp vụ cấm. | Đặt khóa ghép/khóa thay thế và ràng buộc duy nhất đúng phạm vi. |
| Gắn `UNIQUE(student_id, offering_id)` khi nghiệp vụ cho phép nhiều lần đăng ký | Khóa quá chặt, mất lịch sử các lượt học. | Mô hình hóa `attempt_no` hoặc ID riêng cho từng lần. |
| Chỉ lưu `current_price` rồi dùng để tính lại đơn hàng cũ | Giá hiện tại có thể đã khác giá lúc giao dịch. | Lưu giá đã áp dụng trên dòng đơn và lịch sử cần thiết. |
| Cho rằng `WITH RECURSIVE` tự xác thực cấu trúc cây | Truy vấn chỉ đọc cấu trúc hiện có; dữ liệu vẫn có thể sai. | Xây dựng cơ chế chống chu trình và kiểm tra tính nhất quán khi ghi. |

## 11. Quy trình thiết kế từ yêu cầu nghiệp vụ đến bảng quan hệ

Khi gặp một yêu cầu có vẻ liên quan tới phân cấp hoặc quan hệ có thuộc tính, hãy xử lý theo trình tự:

1. **Xác định các loại thực thể** và cách nhận diện mỗi bản ghi. Ví dụ nhân viên, danh mục, lớp mở, sinh viên.
2. **Đặt tên quan hệ và vai trò**: quản lý ai, cha của ai, đăng ký lớp nào, hướng dẫn ai.
3. **Xác định bội số và tính tùy chọn**: 0..1 quản lý trực tiếp, 0..N cấp dưới; hoặc M:N sinh viên–lớp.
4. **Hỏi về cấu trúc**: chỉ một cha hay nhiều cha? Có gốc không? Có thể tạo vòng không? Có cần nhiều nhánh độc lập?
5. **Hỏi thuộc tính thuộc về đâu**: giá trị của riêng một đối tượng, của một liên kết, hay của **một lần phát sinh quan hệ**?
6. **Chọn lược đồ SQL**: tự FK ở bảng phía N, bảng liên kết M:N, hoặc bảng riêng cho phiên bản quan hệ/lịch sử.
7. **Đặt ràng buộc toàn vẹn**: `PRIMARY KEY`, `UNIQUE`, `FOREIGN KEY`, `NOT NULL`, `CHECK`, và kiểm tra đa dòng/chu trình nếu cần.
8. **Thử thao tác thay đổi**: chuyển một nút sang cha khác, xóa cha, gộp hai tổ chức, rút/đăng ký lại lớp, sửa điểm, đổi giá.
9. **Viết truy vấn đặc trưng**: tìm cha, con, toàn bộ hậu duệ, tổ tiên, lá, danh sách liên kết và thuộc tính của từng liên kết.
10. **Đánh giá khả năng vận hành**: chỉ mục khóa ngoại, kích thước cây, tần suất đọc/ghi, đồng thời, bảo vệ lịch sử và tính di động giữa các DBMS.

Trong **hệ quản trị cơ sở dữ liệu quan hệ**, nhiều quy tắc có thể được thực thi trực tiếp bằng các constraint. Khi dữ liệu lưu trong **document store hoặc mô hình phi quan hệ**, vẫn cần xác định rõ quan hệ và tính toàn vẹn; sự khác biệt chủ yếu nằm ở cách biểu diễn, truy vấn và trách nhiệm bảo vệ liên kết.

## 12. Tự kiểm tra và bài tập thực hành

### Câu 1. Phân biệt quan hệ tự tham chiếu với phân cấp

Trong mạng xã hội, người dùng có thể theo dõi nhiều người và được nhiều người khác theo dõi. Đây có phải quan hệ tự tham chiếu không? Có nhất thiết tạo thành cây không?

**Đáp án:** có, vì cả hai vai trò đều là `NGUOI_DUNG`. Không nhất thiết là cây: quan hệ thường là M:N, có thể có đường đi vòng và không tuân thủ mỗi nút chỉ có một cha.

### Câu 2. Một nhân viên có thể có bao nhiêu quản lý?

Công ty quy định mỗi nhân viên có tối đa một quản lý trực tiếp, giám đốc không có quản lý, một quản lý có thể có nhiều cấp dưới. Hãy mô tả bội số và cột liên kết thích hợp.

**Đáp án:** cấp dưới có `0..1` quản lý; quản lý có `0..N` cấp dưới. Thêm `manager_id` nullable làm FK tự tham chiếu trên `employees`, kèm quy tắc chống tự trỏ và chu trình.

### Câu 3. Ràng buộc nào không đủ để cấm chu trình?

Một bảng có `parent_id REFERENCES categories(category_id)` và `CHECK(parent_id <> category_id)`. Có thể xuất hiện `A → B → C → A` không?

**Đáp án:** có. FK chỉ kiểm tra nút cha tồn tại, CHECK chỉ cấm trỏ trực tiếp về chính nó. Cần kiểm tra toàn bộ đường đi và bảo vệ cập nhật đồng thời.

### Câu 4. Tổ tiên và hậu duệ

Với cây `10 → 11 → 12` và `10 → 14`, hãy liệt kê hậu duệ **không tính chính nút 10**, và tổ tiên của nút 12.

**Đáp án:** hậu duệ của 10 là `11, 12, 14`; tổ tiên của 12 là `11, 10`. Các kết quả này được xác định bằng đường cha–con, không phụ thuộc thứ tự dòng SQL.

### Câu 5. Nơi đặt điểm của sinh viên

Một sinh viên có thể đăng ký nhiều lớp, mỗi lần có một điểm riêng. Vì sao `final_grade` không nên nằm ở bảng `students` hoặc `course_offerings`?

**Đáp án:** điểm phụ thuộc **lượt đăng ký cụ thể giữa một sinh viên và một lớp**, không chỉ một trong hai thực thể. Đặt trong `enrollments` hoặc bảng cho một lượt học.

### Câu 6. Khóa cho quan hệ đăng ký

Một sinh viên được phép đăng ký lại **cùng một lớp** sau khi rút, và cần lưu lịch sử từng lượt. Vì sao `PRIMARY KEY(student_id, offering_id)` không còn phù hợp?

**Đáp án:** khóa đó cấm lặp cặp sinh viên–lớp. Cần thêm định danh lượt đăng ký hoặc số lần thử, với ràng buộc duy nhất thích hợp; nếu chỉ được một lượt ACTIVE thì phải bảo vệ quy tắc ấy riêng.

### Câu 7. Quan hệ tự tham chiếu M:N có thuộc tính

Nhân viên A và B có thể hướng dẫn lẫn nhau ở các chuyên môn khác nhau. Những cột nào nên có trong bảng quan hệ? Có nên dùng chỉ `mentor_id` để định danh một dòng?

**Gợi ý:** cần `mentor_id`, `mentee_id` và các thuộc tính quan hệ như ngày bắt đầu, chủ đề; chỉ `mentor_id` là không đủ vì một người có thể hướng dẫn nhiều người. Khóa phải phản ánh một quan hệ hay một lượt quan hệ.

### Câu 8. Đổi danh mục cha

Danh mục Laptop đang nằm dưới Máy tính. Người vận hành muốn chuyển Máy tính xuống dưới chính Laptop. Rủi ro là gì và cần kiểm tra như thế nào?

**Đáp án:** tạo chu trình giữa Máy tính và Laptop. Trước khi đổi cha của Máy tính thành Laptop, cần kiểm tra Laptop có nằm trong **cây con của Máy tính** không; nếu có thì từ chối. Kiểm tra và cập nhật cần được bảo vệ trong môi trường đồng thời.

### Câu 9. Giá sản phẩm và giá ở dòng đơn

Sản phẩm X có giá hiện tại 120.000, nhưng đơn hàng tháng trước bán với giá 100.000. Vì sao cần giữ `unit_price_at_order`?

**Đáp án:** đó là thuộc tính của **giao dịch tại thời điểm chốt**, không phải giá hiện hành của sản phẩm. Thay đổi giá sau này không được âm thầm làm đổi lịch sử chứng từ.

### Câu 10. Chọn mô hình phân cấp

Hệ thống có khoảng vài nghìn danh mục, thỉnh thoảng đổi cha, truy vấn toàn bộ cây con ở mức vừa phải. Nên bắt đầu bằng mô hình nào? Khi nào cân nhắc closure table?

**Gợi ý:** adjacency list với FK và truy vấn đệ quy thường là điểm khởi đầu đơn giản. Cân nhắc closure table khi truy vấn nhiều cấp quá thường xuyên hoặc tốn chi phí, sau khi đánh giá việc đồng bộ các đường đi khi di chuyển nhánh.

## 13. Ghi nhớ

1. **Quan hệ tự tham chiếu** là quan hệ giữa các cá thể **cùng loại thực thể nhưng khác vai trò**; nó có thể là 1:N hoặc M:N và không mặc nhiên là cây.
2. **Phân cấp dạng cây** cần quy tắc mỗi nút tối đa một cha và **không chu trình**. FK tự tham chiếu cùng `CHECK(id <> parent_id)` **chưa đủ** cấm chu trình nhiều nút.
3. **Adjacency list + WITH RECURSIVE** là một cách phổ biến để lưu và truy vấn cây trong SQL; closure table, materialized path và nested set là những lựa chọn có đánh đổi riêng.
4. **Thuộc tính của quan hệ** phải được gắn với **đúng liên kết hoặc lần phát sinh liên kết**, ví dụ ngày đăng ký, điểm, số lượng mua hoặc ngày bắt đầu hướng dẫn.
5. **Quan hệ M:N thường cần bảng liên kết**; khóa ghép hay khóa thay thế phải phản ánh quy tắc duy nhất và việc quan hệ có thể phát sinh nhiều lần theo thời gian.
6. **Ràng buộc, thay đổi cha, xóa dữ liệu, giao dịch và lịch sử** là các phần của thiết kế mô hình, không phải công việc phụ có thể bỏ qua sau khi vẽ ERD.
