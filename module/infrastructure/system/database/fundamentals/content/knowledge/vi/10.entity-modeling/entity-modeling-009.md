# Quan hệ ba ngôi và nguy cơ làm mất nghĩa khi tách thành quan hệ hai ngôi

Trong một hệ thống quản lý dự án sản xuất, câu “**nhà cung cấp S1 cung cấp linh kiện P1 cho dự án J1**” là một thông tin gắn **đồng thời ba đối tượng**. Nếu chỉ lưu rằng “S1 cung cấp P1”, “S1 có hợp tác với J1” và “J1 sử dụng P1”, ta có thể đánh mất câu trả lời quan trọng: **nhà cung cấp nào thực sự cung cấp linh kiện nào cho dự án nào**.

Đây là vấn đề cốt lõi của **quan hệ ba ngôi** (*ternary relationship*) trong mô hình thực thể – quan hệ (Entity–Relationship, **ER**). Một quan hệ ba ngôi ghi nhận **một sự kiện hoặc liên kết có sự tham gia của ba thực thể trong cùng một ngữ cảnh**. Khi tùy tiện thay nó bằng các **quan hệ hai ngôi** (*binary relationships*) độc lập, hệ thống có thể lưu thiếu nghĩa, không diễn đạt được ràng buộc nghiệp vụ hoặc sinh ra những tổ hợp không hề tồn tại.

Bài học thuộc chương **Mô hình thực thể** của mô-đun **DATABASE_FUNDAMENTALS**. Nội dung gắn với mô hình quan hệ và phi quan hệ, định danh, khóa ngoại, tính toàn vẹn, chuẩn hóa và truy vấn SQL: thiết kế đúng quan hệ ở mức khái niệm là tiền đề để chuyển thành bảng và viết truy vấn chính xác.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt quan hệ một ngôi, hai ngôi, ba ngôi và giải thích vì sao **bậc quan hệ** khác với **bội số/cardinality**.
2. Xác định khi nào một sự kiện nghiệp vụ cần **ba vai trò tham gia cùng lúc**.
3. Chứng minh bằng dữ liệu rằng phép tách một quan hệ ba ngôi thành ba quan hệ hai ngôi có thể tạo **bộ ba giả** (*spurious tuples*) khi nối trở lại.
4. Hiểu ý nghĩa của tính **phân rã không mất thông tin** (*lossless decomposition*) và các điều kiện cần kiểm tra.
5. Mô hình hóa quan hệ ba ngôi bằng **bảng liên kết ba khóa ngoại**, có khóa/constraint phù hợp với quy tắc nghiệp vụ.
6. Diễn giải cardinality của quan hệ ba ngôi bằng cách **giữ cố định hai vai trò rồi xét vai trò còn lại**.
7. Phân biệt việc thay ba ngôi bằng ba quan hệ đôi độc lập với việc biểu diễn ba ngôi bằng **thực thể kết hợp** (*associative entity*).

## 2. Quan hệ ba ngôi là gì?

**Bậc (degree/arity)** của một loại quan hệ trong mô hình ER là **số vai trò thực thể tham gia vào một lần xuất hiện của quan hệ**.

| Bậc quan hệ | Ý nghĩa | Ví dụ |
|---|---|---|
| **Một ngôi** (*unary/recursive*) | Quan hệ giữa các vai trò của cùng một kiểu thực thể | Nhân viên quản lý nhân viên |
| **Hai ngôi** (*binary*) | Một lần liên kết nối hai vai trò | Khách hàng đặt đơn hàng |
| **Ba ngôi** (*ternary*) | Một lần liên kết nối ba vai trò cùng lúc | Nhà cung cấp cung cấp linh kiện **cho một dự án cụ thể** |
| **n-ngôi** (*n-ary*) | Một lần liên kết chứa n vai trò | Phân công gồm nhân viên, dự án, vai trò, ca làm việc nếu cả bốn cùng định nghĩa một sự kiện |

“Ba ngôi” **không** có nghĩa là một thực thể kết nối với ba thực thể con, hoặc quan hệ có cardinality `1:N:M`. Nó nói về **số thành phần tạo nên một lần liên kết**. Một loại quan hệ ba ngôi có thể có nhiều kiểu ràng buộc duy nhất và bội số khác nhau.

### 2.1. Ví dụ: nhà cung cấp – linh kiện – dự án

Ta có ba kiểu thực thể:

- **Supplier (nhà cung cấp)**: `supplier_id`, `supplier_name`.
- **Part (linh kiện)**: `part_id`, `part_name`.
- **Project (dự án)**: `project_id`, `project_name`.

Quan hệ **SuppliesToProject** ghi nhận rằng một nhà cung cấp đang nhận trách nhiệm cung cấp **một linh kiện** cho **một dự án**. Một lần xuất hiện của quan hệ là bộ ba:

```text
(supplier_id, part_id, project_id)
```

Chẳng hạn, `(S1, P1, J1)` có nghĩa là **S1 cấp P1 cho J1**. Giá trị `(S1, P1, J2)` là một lần liên kết **khác**, và không tự động đúng chỉ vì S1 cũng tham gia J2 hoặc P1 cũng được dùng trong J2.

Có thể đặt thuộc tính ngay trên quan hệ như `agreed_quantity` (số lượng đã thỏa thuận), `unit_price` (đơn giá) hoặc `delivery_deadline` (hạn giao), nếu những giá trị này thuộc **lần phân bổ cụ thể của bộ ba**.

### 2.2. Sơ đồ ER khái niệm

Sơ đồ dưới đây dùng một nút trung tâm để minh họa ba vai trò cùng tham gia một liên kết; nút này **chưa hàm ý** rằng ba cạnh là ba loại quan hệ đôi độc lập:

```mermaid
flowchart TB
    S["SUPPLIER<br/>Nhà cung cấp"] --- R{"SUPPLIES_TO_PROJECT<br/>Cấp linh kiện cho dự án"}
    P["PART<br/>Linh kiện"] --- R
    J["PROJECT<br/>Dự án"] --- R
    R --- A["Thuộc tính liên kết:<br/>số lượng, đơn giá, hạn giao"]
```

Đọc sơ đồ là: **một bản ghi quan hệ** liên kết một nhà cung cấp, một linh kiện và một dự án. Ba vai trò là **ba tham số của cùng một sự kiện**.

## 3. Quan hệ ba ngôi khác ba quan hệ hai ngôi như thế nào?

Giả sử thay mô hình trên bằng ba loại quan hệ:

1. `SupplierPart(supplier_id, part_id)`: nhà cung cấp có khả năng hoặc đã cung cấp linh kiện.
2. `SupplierProject(supplier_id, project_id)`: nhà cung cấp tham gia dự án.
3. `PartProject(part_id, project_id)`: dự án cần hoặc sử dụng linh kiện.

Mỗi quan hệ hai ngôi diễn đạt một **sự thật từng cặp**. Tuy nhiên, ba sự thật:

> S1 có cung cấp P1. S1 tham gia J2. J2 sử dụng P1.

**không suy ra** sự thật:

> S1 là nhà cung cấp P1 cho J2.

Có thể nhà cung cấp **S2** mới là bên cấp P1 cho J2, còn S1 cấp một linh kiện khác trong dự án đó. Tách dữ liệu như trên làm mất **tương quan giữa ba vai trò trong cùng lần cấp phát**.

| Câu hỏi nghiệp vụ | Ba quan hệ đôi độc lập có trả lời chắc chắn không? | Quan hệ ba ngôi có trả lời không? |
|---|---|---|
| S1 có từng cung cấp P1 trong bất kỳ dự án nào? | Có thể, nếu `SupplierPart` mang đúng nghĩa này | Có, từ tập các bộ ba |
| S1 có tham gia J2 không? | Có thể, nếu `SupplierProject` mang đúng nghĩa này | Có, từ tập các bộ ba |
| J2 có dùng P1 không? | Có thể, nếu `PartProject` mang đúng nghĩa này | Có, từ tập các bộ ba |
| **Ai cấp P1 cho J2?** | **Không bảo đảm**; thiếu tương quan ba chiều | Có, theo đúng bộ ba được lưu |
| **S1 cấp P1 cho dự án nào?** | **Không bảo đảm** | Có, khi lọc đồng thời nhà cung cấp và linh kiện |
| **Số lượng S1 cấp P1 cho J2 là bao nhiêu?** | Không có một nơi tự nhiên để gắn giá trị đúng ngữ cảnh | Có thể gắn thuộc tính số lượng vào bộ ba |

Kết luận của phần này phụ thuộc vào **ý nghĩa của quan hệ**. Nếu yêu cầu nghiệp vụ vốn chỉ gồm ba điều kiện độc lập từng cặp thì ba quan hệ đôi là hợp lý. Sai lầm xuất hiện khi sự kiện nghiệp vụ thực sự là ba ngôi nhưng thiết kế lại giả định các quan hệ đôi đủ để tái tạo nó.

## 4. Phản ví dụ: ba cặp đều có thật nhưng bộ ba ghép lại là giả

Đây là cách quan sát trực tiếp nguy cơ **mất nghĩa khi phân rã**.

### 4.1. Quan hệ ba ngôi gốc

Hệ thống đã xác nhận **đúng ba lần cấp linh kiện**:

| Supplier | Part | Project | Ý nghĩa |
|---|---|---|---|
| **S1** | **P1** | **J1** | S1 cấp P1 cho J1 |
| **S1** | **P2** | **J2** | S1 cấp P2 cho J2 |
| **S2** | **P1** | **J2** | S2 cấp P1 cho J2 |

Đặc biệt, **không có** lần cấp `(S1, P1, J2)`. Dự án J2 nhận P1 từ **S2**, còn S1 cung cấp **P2** cho J2.

### 4.2. Chiếu thành ba quan hệ hai ngôi

Nếu bỏ từng cột một và loại bản ghi trùng, ta thu được:

**Chiếu theo Supplier–Part:**

| Supplier | Part |
|---|---|
| S1 | P1 |
| S1 | P2 |
| S2 | P1 |

**Chiếu theo Supplier–Project:**

| Supplier | Project |
|---|---|
| S1 | J1 |
| S1 | J2 |
| S2 | J2 |

**Chiếu theo Part–Project:**

| Part | Project |
|---|---|
| P1 | J1 |
| P2 | J2 |
| P1 | J2 |

Mỗi cặp đều đúng khi đứng riêng. Nhưng ba cặp **không còn biết chúng xuất phát từ cùng một bộ ba nào**.

### 4.3. Ghép ba bảng cặp có thể sinh một bộ ba chưa từng tồn tại

Xét giá trị `(S1, P1, J2)`:

| Cặp cần kiểm tra | Có trong bảng cặp? | Được ghi nhận từ bộ ba nào? |
|---|---|---|
| (S1, P1) | Có | (S1, P1, **J1**) |
| (S1, J2) | Có | (S1, **P2**, J2) |
| (P1, J2) | Có | (**S2**, P1, J2) |

Ba lần “có” đến từ **ba bộ ba khác nhau**. Nếu `JOIN` các quan hệ đôi để phục hồi quan hệ ba ngôi, truy vấn vẫn sẽ ghép chúng thành `(S1, P1, J2)`, dù không có bằng chứng S1 cấp P1 cho J2.

| Supplier | Part | Project | Phân loại |
|---|---|---|---|
| S1 | P1 | J1 | Sự kiện gốc |
| S1 | P2 | J2 | Sự kiện gốc |
| S2 | P1 | J2 | Sự kiện gốc |
| **S1** | **P1** | **J2** | **Bộ ba giả do JOIN** |

Đây là **spurious tuple** (bộ giả phát sinh do nối). Hệ quả thực tế có thể rất nghiêm trọng: gán nhầm trách nhiệm giao hàng, lập báo cáo sai nhà cung cấp hoặc phân bổ sai chi phí dự án.

### 4.4. SQL PostgreSQL tái hiện lỗi suy diễn

Truy vấn sau hoạt động trên dữ liệu thử trong CTE; không cần tạo bảng thật:

```sql
WITH facts (supplier_id, part_id, project_id) AS (
    VALUES
        ('S1', 'P1', 'J1'),
        ('S1', 'P2', 'J2'),
        ('S2', 'P1', 'J2')
),
supplier_part AS (
    SELECT DISTINCT supplier_id, part_id FROM facts
),
supplier_project AS (
    SELECT DISTINCT supplier_id, project_id FROM facts
),
part_project AS (
    SELECT DISTINCT part_id, project_id FROM facts
),
reconstructed AS (
    SELECT
        sp.supplier_id,
        sp.part_id,
        sj.project_id
    FROM supplier_part AS sp
    JOIN supplier_project AS sj
      ON sj.supplier_id = sp.supplier_id
    JOIN part_project AS pj
      ON pj.part_id = sp.part_id
     AND pj.project_id = sj.project_id
)
SELECT supplier_id, part_id, project_id
FROM reconstructed
EXCEPT
SELECT supplier_id, part_id, project_id
FROM facts;
```

**Kết quả dự kiến:**

```text
 supplier_id | part_id | project_id
-------------+---------+-----------
 S1          | P1      | J2
```

`EXCEPT` trả về các bộ có trong kết quả ghép nhưng **không có trong sự kiện gốc**. Truy vấn này cho thấy phép phân rã ba ngôi thành các cặp và ghép lại đã **bổ sung thông tin không có thật**.

### 4.5. Giải thích bằng đại số quan hệ

Gọi quan hệ ba ngôi là `R(S, P, J)`, trong đó `S` là supplier, `P` là part, `J` là project. Chiếu `R` xuống ba cặp:

```text
R_SP = π_(S,P)(R)
R_SJ = π_(S,J)(R)
R_PJ = π_(P,J)(R)
```

Thử phục hồi:

```text
R' = R_SP ⋈ R_SJ ⋈ R_PJ
```

Với ngữ nghĩa **tập hợp** của quan hệ, luôn có `R ⊆ R'`: mỗi bộ ba gốc tạo ra các cặp cần thiết để được ghép lại. Nhưng `R'` có thể chứa thêm bộ ba giả, tức `R ⊂ R'`. Muốn phân rã **không mất thông tin theo nghĩa phục hồi chính xác**, phải có:

```text
R = π_(S,P)(R) ⋈ π_(S,J)(R) ⋈ π_(P,J)(R)
```

Đẳng thức trên là một điều kiện **phụ thuộc nối** (*join dependency*) đặc biệt. Nó **không tự đúng** chỉ vì tồn tại ba mối quan hệ đôi, hoặc vì mọi FK đều hợp lệ. Phản ví dụ ở phần 4.1 cho thấy sự khác biệt.

> **Ghi nhớ:** Từ “mất thông tin” ở đây bao gồm **mất mối liên hệ đúng giữa các đối tượng**; phép `JOIN` có thể **sinh dư bộ giả**, chứ không nhất thiết làm giảm số hàng.

## 5. Cardinality trong quan hệ ba ngôi

Trong quan hệ hai ngôi, câu hỏi “một khách hàng có bao nhiêu đơn hàng?” chỉ có hai vai trò. Với quan hệ ba ngôi, **bội số của một vai trò phải được hiểu khi hai vai trò còn lại được cố định**.

Với `SuppliesToProject(S, P, J)`:

- **Giữ (P, J) cố định:** một linh kiện P cho một dự án J có thể được **bao nhiêu nhà cung cấp S** cấp?
- **Giữ (S, J) cố định:** một nhà cung cấp S ở dự án J có thể cấp **bao nhiêu linh kiện P**?
- **Giữ (S, P) cố định:** một nhà cung cấp S với linh kiện P có thể cấp cho **bao nhiêu dự án J**?

Các câu hỏi này **không tương đương** với “một supplier làm việc với bao nhiêu project?” hay “một project dùng bao nhiêu part?” vì những câu hỏi hai ngôi đã bỏ một thành phần ngữ cảnh.

### 5.1. Ví dụ quy tắc: mỗi linh kiện trong mỗi dự án chỉ có một nhà cung cấp

Giả sử nghiệp vụ quy định: **với mỗi cặp (part_id, project_id), có nhiều nhất một supplier được phân công**. Về phụ thuộc hàm, có thể viết:

```text
(part_id, project_id) → supplier_id
```

Điều này **không có nghĩa** một dự án chỉ có một nhà cung cấp, và cũng **không có nghĩa** một linh kiện chỉ có một nhà cung cấp ở mọi dự án. Cùng một dự án có thể có nhiều linh kiện do các supplier khác nhau cấp.

Trong bảng lưu bộ ba, có thể thực thi quy tắc “nhiều nhất một” bằng:

```sql
UNIQUE (part_id, project_id)
```

Nếu các thuộc tính tham gia quy tắc đều `NOT NULL`, `UNIQUE` ngăn hai hàng cùng `(P, J)` nhưng khác supplier. Tuy nhiên, ràng buộc này **không bắt buộc** mỗi cặp (P, J) có ít nhất một supplier; yêu cầu tồn tại tối thiểu cần cơ chế bổ sung hoặc mô hình hóa từ phía đối tượng có nghĩa vụ tham gia.

**Lưu ý quan trọng:** Ngay cả khi có phụ thuộc hàm `(P,J) → S`, ba phép chiếu đôi **vẫn có thể tạo bộ ba giả** như phản ví dụ ở trên. Phụ thuộc hàm một mình không bảo đảm điều kiện phụ thuộc nối ba cặp.

### 5.2. Nhiều nhà cung cấp cho cùng linh kiện và dự án

Nếu dự án J2 có thể mua linh kiện P1 từ cả S1 và S2, phải cho phép cả:

```text
(S1, P1, J2)
(S2, P1, J2)
```

Khi đó **không được** gắn `UNIQUE(part_id, project_id)` vào bảng sự kiện. Chỉ nên chọn khóa hoặc ràng buộc duy nhất căn cứ vào **quy tắc nghiệp vụ thực**, không suy từ hình vẽ mà chưa hỏi người phụ trách.

### 5.3. Tham gia bắt buộc và tham gia tùy chọn

Một quan hệ ba ngôi có thể cho phép một supplier **chưa tham gia bất kỳ lần cấp phát nào**, hoặc một project **chưa được cấp linh kiện**. Ba FK `NOT NULL` trong một hàng cấp phát chỉ bảo đảm **mỗi hàng cấp phát đã tạo phải có ba tham chiếu**; chúng **không** bảo đảm mỗi supplier/part/project phải xuất hiện ít nhất một lần trong bảng cấp phát.

Để thực thi ràng buộc tối thiểu (“mỗi dự án đã kích hoạt phải có ít nhất một phân bổ”), thường cần kiểm tra quy trình nghiệp vụ ở thời điểm phù hợp, giao dịch và có thể các ràng buộc phức tạp ngoài FK thông thường.

## 6. Chuyển quan hệ ba ngôi thành bảng quan hệ

Cách thường dùng trong DBMS quan hệ là **một bảng lưu từng lần liên kết bộ ba**, có ba cột khóa ngoại trỏ về ba bảng thực thể.

### 6.1. Sơ đồ từ ER sang quan hệ

```mermaid
erDiagram
    SUPPLIERS ||--o{ SUPPLY_ALLOCATIONS : "được phân bổ"
    PARTS ||--o{ SUPPLY_ALLOCATIONS : "là linh kiện"
    PROJECTS ||--o{ SUPPLY_ALLOCATIONS : "dành cho"
    SUPPLIERS {
        varchar supplier_id PK
        text supplier_name
    }
    PARTS {
        varchar part_id PK
        text part_name
    }
    PROJECTS {
        varchar project_id PK
        text project_name
    }
    SUPPLY_ALLOCATIONS {
        varchar supplier_id PK,FK
        varchar part_id PK,FK
        varchar project_id PK,FK
        numeric agreed_quantity
        numeric unit_price
    }
```

Sơ đồ bảng trông như **ba liên kết hai ngôi** từ `SUPPLY_ALLOCATIONS` đến ba bảng gốc, nhưng có khác biệt quyết định: **một hàng `SUPPLY_ALLOCATIONS` giữ nguyên danh tính của một bộ ba**. Ba FK cùng xuất hiện trên **một hàng**, nên không đánh mất mối liên hệ giữa supplier, part và project.

### 6.2. Ví dụ DDL PostgreSQL

Ví dụ sau tạo các bảng trong schema riêng cho bài tập. Giả định schema `training_ternary` chưa tồn tại; nên chạy trên database học tập, tránh sử dụng tên tương tự trên môi trường sản xuất.

```sql
CREATE SCHEMA training_ternary;

CREATE TABLE training_ternary.suppliers (
    supplier_id VARCHAR(10) PRIMARY KEY,
    supplier_name TEXT NOT NULL
);

CREATE TABLE training_ternary.parts (
    part_id VARCHAR(10) PRIMARY KEY,
    part_name TEXT NOT NULL
);

CREATE TABLE training_ternary.projects (
    project_id VARCHAR(10) PRIMARY KEY,
    project_name TEXT NOT NULL
);

CREATE TABLE training_ternary.supply_allocations (
    supplier_id VARCHAR(10) NOT NULL,
    part_id VARCHAR(10) NOT NULL,
    project_id VARCHAR(10) NOT NULL,
    agreed_quantity NUMERIC(12,2) NOT NULL
        CHECK (agreed_quantity > 0),
    unit_price NUMERIC(12,2) NOT NULL
        CHECK (unit_price >= 0),

    CONSTRAINT pk_supply_allocations
        PRIMARY KEY (supplier_id, part_id, project_id),
    CONSTRAINT fk_alloc_supplier
        FOREIGN KEY (supplier_id)
        REFERENCES training_ternary.suppliers(supplier_id),
    CONSTRAINT fk_alloc_part
        FOREIGN KEY (part_id)
        REFERENCES training_ternary.parts(part_id),
    CONSTRAINT fk_alloc_project
        FOREIGN KEY (project_id)
        REFERENCES training_ternary.projects(project_id)
);
```

Trong mô hình này:

- Mỗi FK bảo đảm thực thể tương ứng **tồn tại** trong bảng supplier, part, project.
- `NOT NULL` buộc cả ba vai trò phải có giá trị trên mỗi hàng phân bổ.
- **Khóa chính ghép** `(supplier_id, part_id, project_id)` ngăn lưu trùng cùng một bộ ba khi nghiệp vụ quy định **mỗi bộ ba chỉ có một bản phân bổ tổng hợp**.
- `agreed_quantity` và `unit_price` là thuộc tính **của lần phân bổ bộ ba**, không nhất thiết là thuộc tính chỉ của supplier, part hoặc project.
- Các FK **không tự xác minh** một supplier đã được phê duyệt cho loại part hay project theo quy trình kinh doanh; các quy tắc đó cần được mô hình hóa và thực thi riêng.

### 6.3. Thêm dữ liệu đúng bộ ba

```sql
INSERT INTO training_ternary.suppliers
    (supplier_id, supplier_name)
VALUES
    ('S1', 'Nhà cung cấp số 1'),
    ('S2', 'Nhà cung cấp số 2');

INSERT INTO training_ternary.parts
    (part_id, part_name)
VALUES
    ('P1', 'Linh kiện A'),
    ('P2', 'Linh kiện B');

INSERT INTO training_ternary.projects
    (project_id, project_name)
VALUES
    ('J1', 'Dự án Alpha'),
    ('J2', 'Dự án Beta');

INSERT INTO training_ternary.supply_allocations
    (supplier_id, part_id, project_id, agreed_quantity, unit_price)
VALUES
    ('S1', 'P1', 'J1', 100, 25000),
    ('S1', 'P2', 'J2',  60, 40000),
    ('S2', 'P1', 'J2', 120, 25500);
```

Với bảng giữ bộ ba đầy đủ, tra cứu “Ai cấp P1 cho J2?” không cần ghép ba tập cặp được suy diễn:

```sql
SELECT
    a.supplier_id,
    s.supplier_name,
    a.part_id,
    a.project_id,
    a.agreed_quantity
FROM training_ternary.supply_allocations AS a
JOIN training_ternary.suppliers AS s
  ON s.supplier_id = a.supplier_id
WHERE a.part_id = 'P1'
  AND a.project_id = 'J2';
```

Kết quả chỉ có **S2**, không có S1. Khi cần tra cứu tên part và project, có thể `JOIN` tiếp hai bảng tương ứng theo **các FK của chính hàng cấp phát**.

### 6.4. Thêm quy tắc một supplier cho mỗi cặp (part, project)

Nếu nghiệp vụ thật sự khẳng định **mỗi part trong mỗi project chỉ do tối đa một supplier cung cấp**, bảng có thể có ràng buộc:

```sql
ALTER TABLE training_ternary.supply_allocations
ADD CONSTRAINT uq_alloc_part_project
UNIQUE (part_id, project_id);
```

Với ba hàng dữ liệu minh họa hiện tại, ràng buộc này không xung đột: các cặp `(P1,J1)`, `(P2,J2)`, `(P1,J2)` đều khác nhau. Tuy nhiên, nếu nghiệp vụ cho phép **nhiều supplier cấp cùng part trong cùng project**, không thêm constraint này.

## 7. Định danh một lần quan hệ: khóa ghép hay khóa thay thế?

Chọn khóa phụ thuộc vào **một hàng đại diện cho điều gì**.

| Mô hình nghiệp vụ | Ví dụ khóa | Lưu ý |
|---|---|---|
| **Một bản phân bổ tổng hợp cho mỗi bộ ba** | PK `(supplier_id, part_id, project_id)` | Hợp lý nếu không được tồn tại hai bản phân bổ khác nhau cùng bộ ba |
| **Nhiều lần giao hàng cho cùng bộ ba** | PK `delivery_id`, ba FK; có thêm `delivered_at` | Mỗi lần giao là một sự kiện riêng, cần giữ lịch sử |
| **Một hợp đồng có nhiều dòng cấp phát** | PK `allocation_id` hoặc PK ghép gồm `contract_id` và số dòng | Cần xác định liệu bộ ba lặp có hợp lệ trong các hợp đồng/kỳ khác nhau |
| **Một supplier cho mỗi part trong một project** | `UNIQUE(part_id, project_id)` kèm PK thích hợp | Đây là **ràng buộc bổ sung** riêng với việc mỗi bộ ba là duy nhất |

Ví dụ, nếu dự án J2 nhận P1 từ S2 **ba đợt giao hàng**, khóa ghép của bảng `supply_allocations` sẽ không cho lưu ba hàng cùng `(S2, P1, J2)`. Trong trường hợp đó, có thể tách:

- `supply_allocations` giữ **thỏa thuận/phân công** cho một bộ ba;
- `deliveries` giữ **từng lần giao hàng** và có FK trỏ tới **một hàng phân bổ** (bằng khóa ghép hoặc một mã phân bổ được quản lý phù hợp).

Hoặc mô hình `deliveries` có định danh riêng và ba FK khi mỗi lần giao là bản ghi ngôi ba độc lập. Không thêm surrogate ID để che giấu việc hệ thống chưa xác định ranh giới một sự kiện nghiệp vụ.

## 8. Có thể chuyển thành các quan hệ hai ngôi mà vẫn giữ đủ nghĩa không?

**Có, nếu giữ lại danh tính của chính lần quan hệ**, hoặc nếu các quy tắc nghiệp vụ thực sự cho phép tách thành những sự thật từng cặp độc lập. Hai trường hợp này cần được phân biệt.

### 8.1. Giải pháp giữ nghĩa: thực thể kết hợp

Tạo thực thể `SupplyAllocation`, mỗi bản ghi có một định danh `allocation_id` hoặc một khóa ghép của ba vai trò. Khi đó có thể biểu diễn thành:

```text
Supplier 1 ---- N SupplyAllocation
Part     1 ---- N SupplyAllocation
Project  1 ---- N SupplyAllocation
```

Mỗi `SupplyAllocation` vẫn lưu **cùng lúc một supplier, một part và một project**. Về biểu diễn ER, ta có thể vẽ các liên kết giữa thực thể kết hợp và ba thực thể gốc; nhưng về ngữ nghĩa, **thông tin ba ngôi không hề bị loại bỏ**.

Điều này khác với việc tạo ba bảng đôi `SupplierPart`, `SupplierProject`, `PartProject` **không có khóa chung cho lần phân bổ**.

### 8.2. Khi ba quan hệ hai ngôi độc lập mới là mô hình đúng

Giả sử nghiệp vụ chỉ muốn biết:

- Nhà cung cấp nào **đủ năng lực sản xuất** những linh kiện nào;
- Nhà cung cấp nào **được phê duyệt tham gia** các dự án nào;
- Dự án nào **có nhu cầu** các linh kiện nào.

Đó là **ba loại quan hệ hai ngôi thực sự**, mỗi loại diễn đạt một sự thật khác nhau. Không cần tạo một quan hệ ba ngôi chỉ để ghi ba tập thông tin này.

Nhưng nếu yêu cầu mới là “Ai **được phân công thực tế** cấp P1 cho J2?”, phải bổ sung một loại sự kiện/phân bổ ba ngôi riêng (hoặc thực thể kết hợp tương đương). Ba điều kiện đủ năng lực, tham gia, có nhu cầu có thể là **điều kiện tiên quyết** nhưng không đồng nghĩa với **đã được phân công**.

### 8.3. Trường hợp có thể phân rã không mất thông tin

Về lý thuyết quan hệ, nếu dữ liệu và các ràng buộc của miền nghiệp vụ **bảo đảm phụ thuộc nối**:

```text
R = π_SP(R) ⋈ π_SJ(R) ⋈ π_PJ(R)
```

thì có thể phục hồi chính xác R từ ba phép chiếu đôi. Tuy nhiên, điều kiện này phải được **chứng minh từ quy tắc nghiệp vụ và ràng buộc**; không được coi là đúng chỉ vì hiện tại dữ liệu mẫu chưa lộ lỗi.

Đặc biệt, quy tắc **“mỗi cặp (part, project) có tối đa một supplier”** không đủ để suy ra phụ thuộc nối trên. Bộ dữ liệu phản ví dụ ở phần 4 vẫn có tính duy nhất theo `(part, project)`, nhưng phép ghép từ ba cặp vẫn sinh ra `(S1,P1,J2)`.

## 9. Ràng buộc và sự nhất quán trong triển khai thực tế

### 9.1. Ba khóa ngoại là điều kiện cần, chưa phải toàn bộ ngữ nghĩa

Với bảng phân bổ, ba FK giúp kiểm tra sự tồn tại của supplier, part và project. Nhưng muốn đảm bảo “chỉ supplier được phê duyệt mới được cấp cho project” hoặc “supplier phải được chứng nhận cung cấp part này”, cần thêm mô hình và quy tắc:

- Có thể lưu quan hệ đôi **supplier được phép cấp part**, rồi dùng một **FK ghép** từ bảng phân bổ tới bảng giấy phép đủ điều kiện.
- Có thể lưu quan hệ đôi **supplier được phê duyệt tham gia project** hoặc **project có nhu cầu part**, và bổ sung ràng buộc tương ứng.
- Cần xử lý điều kiện theo thời gian, trạng thái phê duyệt hoặc quy tắc thay đổi, nếu ý nghĩa phụ thuộc vào thời điểm cấp phát.

Những ràng buộc đôi này **hạn chế tập bộ ba hợp lệ**, nhưng **không tự chứng minh** rằng bất kỳ tổ hợp nào thỏa cả ba điều kiện đều là **một lần cấp phát thực tế**. Bản ghi cấp phát vẫn phải được tạo từ một hành động nghiệp vụ có chủ đích.

### 9.2. Cardinality, khóa và chỉ mục là những quyết định khác nhau

- **Cardinality** mô tả số lần một vai trò có thể tham gia khi hai vai trò còn lại được cố định.
- **PRIMARY KEY/UNIQUE** giới hạn các tổ hợp có thể bị trùng.
- **FOREIGN KEY** kiểm tra các thực thể mà một hàng liên kết trỏ tới có tồn tại không.
- **INDEX** chủ yếu hỗ trợ hiệu năng truy vấn và kiểm tra, không thay thế ngữ nghĩa quan hệ.

Ví dụ, truy vấn nhiều theo `(project_id, part_id)` có thể cần chỉ mục trên hai cột này. PostgreSQL tự tạo chỉ mục cho PK ghép `(supplier_id, part_id, project_id)`, nhưng thứ tự cột đó **không nhất thiết tối ưu** cho mọi truy vấn lọc theo project và part:

```sql
CREATE INDEX idx_alloc_project_part
ON training_ternary.supply_allocations (project_id, part_id);
```

Chỉ mục làm tăng chi phí ghi và dung lượng, nên cần cân nhắc khối lượng dữ liệu, kiểu truy vấn và `EXPLAIN`, không tự thêm mọi hoán vị của ba cột.

### 9.3. Tác động đến giao dịch và xóa dữ liệu

Nếu một project bị xóa nhưng các phân bổ vẫn tham chiếu nó, FK cần có chính sách `ON DELETE` phù hợp. Với thông tin hợp đồng hoặc tài chính, thường phải **xem xét yêu cầu lưu lịch sử** trước khi áp dụng `CASCADE`. Nếu vẫn giữ hàng phân bổ sau khi đối tượng gốc bị xóa, mô hình có thể cần trạng thái ngừng hoạt động, lưu trữ hoặc cấu trúc lịch sử thay vì tùy tiện đặt FK `NULL` vì một hàng quan hệ ba ngôi sẽ mất một vai trò bắt buộc.

Trong hệ thống nhiều người dùng, cần cập nhật các bản ghi liên quan trong **giao dịch** phù hợp; ứng dụng không nên tự ghép ba điều kiện trước khi ghi rồi giả định kết quả vẫn đúng giữa các transaction nếu chưa có cơ chế kiểm soát tương ứng.

## 10. Quy trình quyết định khi gặp một quan hệ có ba vai trò

Trước khi chọn mô hình ER và chuyển sang bảng:

1. **Viết một câu nghiệp vụ hoàn chỉnh** có ba đối tượng: “Ai làm gì với cái gì, trong ngữ cảnh nào?”. Nếu bỏ một vai trò mà câu mất nghĩa, đó là dấu hiệu của quan hệ ba ngôi.
2. **Xác định đơn vị sự kiện.** Một hàng nói về một phân công, một hợp đồng, một lần giao, một lượt đăng ký hay một giao dịch? Điều này quyết định khóa và thuộc tính quan hệ.
3. **Kiểm tra độc lập từng cặp.** Hỏi “nếu cả ba cặp đều đúng thì bộ ba có chắc chắn đúng không?”. Nếu câu trả lời “không”, không được dựa vào JOIN ba bảng đôi để suy ra sự kiện.
4. **Xác định cardinality có điều kiện.** Với mỗi vai trò, giữ cố định **hai vai trò còn lại** rồi hỏi có tối đa bao nhiêu đối tượng tham gia.
5. **Chọn PK, UNIQUE, FK, NOT NULL và CHECK** theo đúng quy tắc; không tự tạo ràng buộc duy nhất làm mất trường hợp nghiệp vụ hợp lệ.
6. **Kiểm tra phép chiếu/nối với dữ liệu phản ví dụ.** Thử dữ liệu có cùng supplier cấp nhiều part, cùng part được nhiều supplier cấp, và project nhận nhiều part.
7. **Đánh giá vận hành và thay đổi:** phân quyền, lịch sử sự kiện, liên kết giữa dịch vụ, index cho truy vấn thường gặp và hậu quả khi xóa hoặc đổi khóa.

Nguyên tắc đơn giản: **cần lưu cái gì xảy ra cùng nhau**, không chỉ lưu những cặp đối tượng từng xuất hiện cạnh nhau.

## 11. Những nhầm lẫn thường gặp

| Hiểu nhầm | Cách hiểu chính xác |
|---|---|
| “Ba ngôi nghĩa là quan hệ có bội số 1:N:M.” | “Ba ngôi” nói về **ba vai trò**; cardinality là một khía cạnh khác. |
| “Ba bảng nối đôi luôn tương đương một quan hệ ba ngôi.” | Chỉ tương đương nếu có cơ chế giữ danh tính lần liên kết hoặc có phụ thuộc nối được bảo đảm. |
| “Ba cặp đều tồn tại thì bộ ba chắc chắn tồn tại.” | Có thể các cặp xuất phát từ **những lần liên kết khác nhau**. |
| “Tách ba ngôi chỉ làm mất vài bản ghi.” | Khi JOIN lại, có thể **sinh thêm bộ giả**, làm sai sự thật. |
| “Khóa ngoại tới ba bảng nghĩa là mọi quy tắc nghiệp vụ đều được thực thi.” | FK kiểm tra đích tồn tại; các điều kiện cấp phép, số lượng, thời gian và trách nhiệm cần mô hình riêng. |
| “Có UNIQUE(part, project) thì ba bảng đôi chắc chắn nối không mất thông tin.” | Một phụ thuộc hàm như vậy **không đủ** để bảo đảm phụ thuộc nối. |
| “Bảng liên kết ba FK là ba quan hệ đôi độc lập.” | **Mỗi hàng bảng liên kết giữ nguyên một bộ ba**, nên ngữ nghĩa ngôi ba được bảo toàn. |
| “Dùng surrogate ID là không cần xét khóa nghiệp vụ.” | Vẫn cần quy tắc ngăn trùng hoặc cho phép lặp theo bản chất sự kiện. |
| “Phép JOIN luôn tái tạo một phân bổ chính xác.” | JOIN chỉ chính xác khi nối theo **các khóa và quan hệ thực có** hoặc khi phụ thuộc nối đã được chứng minh. |

## 12. Bài tập vận dụng

### Bài 1. Xác định bậc quan hệ

Một trường đại học ghi nhận: “**Giảng viên L dạy học phần C cho lớp K**”. Nhà trường cho phép một giảng viên dạy cùng học phần cho nhiều lớp và một lớp học phần có thể được giảng viên khác giảng dạy trong học kỳ khác.

**Yêu cầu:** Xác định ít nhất ba vai trò, giải thích vì sao thông tin “L dạy C”, “L dạy K”, “K học C” chưa chắc là một lần phân công dạy học hợp lệ. Đề xuất khóa cho bảng phân công, có xét tới học kỳ.

### Bài 2. Tìm bộ ba giả

Dữ liệu quan hệ `Assignment(employee, skill, project)`:

| Employee | Skill | Project |
|---|---|---|
| E1 | Java | A |
| E1 | SQL | B |
| E2 | Java | B |

Hãy chiếu dữ liệu ra ba cặp `(employee, skill)`, `(employee, project)`, `(skill, project)`, sau đó ghép ba bảng cặp. Bộ ba nào xuất hiện thêm? Diễn giải vì sao nó là kết luận không có căn cứ.

### Bài 3. Thiết kế SQL

Một hệ thống quản lý phòng khám ghi nhận “bác sĩ kê loại thuốc M cho bệnh nhân P trong một lần khám V”. Bệnh nhân có thể khám nhiều lần; cùng một bác sĩ và loại thuốc có thể được kê nhiều lần cho cùng bệnh nhân.

**Yêu cầu:** Xác định bậc quan hệ, chọn đơn vị bản ghi, đề xuất PK/FK và giải thích tại sao chỉ dùng khóa ghép `(doctor_id, patient_id, medication_id)` có thể gây mất dữ liệu lịch sử.

<details>
<summary>Gợi ý lời giải</summary>

**Bài 1.** Các vai trò chính là giảng viên, học phần, lớp. Nếu cần phân biệt từng kỳ/lần mở lớp, phải ghi rõ học kỳ hoặc một định danh lần phân công; các cặp độc lập không xác định chính xác ai dạy học phần nào cho lớp nào trong kỳ nào. Có thể dùng `assignment_id` làm PK và các FK đến giảng viên, học phần, lớp/lớp học phần, học kỳ; thêm `UNIQUE` theo quy tắc một giảng viên hay một lớp có thể được phân công bao nhiêu lần. Nếu “học kỳ” là một vai trò độc lập cần tham gia vào sự kiện, số vai trò thực tế có thể vượt ba; không nên ép mọi yêu cầu thành ba ngôi.

**Bài 2.** Bộ ba giả là `(E1, Java, B)`. E1 biết Java vì từng dùng cho A; E1 tham gia B vì dùng SQL; Java được dùng trong B bởi E2. Ba cặp đúng không chứng minh E1 sử dụng Java trong B.

**Bài 3.** Một sự kiện **kê thuốc trong lần khám** cần giữ liên kết đúng bác sĩ, bệnh nhân, thuốc và lần khám. Nếu lần khám là một thực thể riêng, có thể có `prescription_id` làm PK, `visit_id` làm FK và `medication_id` làm FK, trong đó `visit_id` đã xác định bệnh nhân/bác sĩ theo mô hình nghiệp vụ, hoặc lưu các vai trò cùng những ràng buộc nhất quán cần thiết. Chỉ dùng `(doctor_id, patient_id, medication_id)` làm PK sẽ ngăn hai đơn thuốc cùng bộ ba ở các thời điểm/lần khám khác nhau, dù đó là các sự kiện hợp lệ. Cần xác định cách mô hình hóa mỗi lần kê, liều lượng, ngày và lịch sử trước khi quyết định PK.

</details>

## 13. Tổng kết

- **Quan hệ ba ngôi** biểu diễn một lần liên kết đồng thời của **ba vai trò thực thể**; ý nghĩa nằm ở **bộ ba hoàn chỉnh**.
- Ba quan hệ hai ngôi độc lập thường chỉ lưu được **các sự thật từng cặp**, chưa thể xác định chính xác sự thật ba chiều.
- Khi chiếu quan hệ ba ngôi thành ba cặp rồi `JOIN` lại, hệ thống có thể sinh **bộ ba giả**. Phân rã không mất thông tin đòi hỏi điều kiện phụ thuộc nối tương ứng, không được giả định mặc định.
- **Cardinality của vai trò thứ ba** được xét khi giữ cố định **hai vai trò còn lại**; ràng buộc khóa/duy nhất phải theo đúng nghiệp vụ.
- Trong DBMS quan hệ, một **bảng kết hợp lưu ba FK trên cùng một hàng** thường là cách rõ ràng để bảo toàn bộ ba. PK ghép, UNIQUE và khóa thay thế được chọn theo định danh của sự kiện.
- Một quan hệ ba ngôi **có thể được biểu diễn qua thực thể kết hợp và các liên kết đôi** mà vẫn giữ đủ nghĩa; điều cấm kỵ là **làm mất danh tính và tương quan của lần liên kết**.

Khi thiết kế cơ sở dữ liệu, hãy luôn kiểm chứng: **“Ba cặp đều đúng có đủ để kết luận bộ ba này đúng hay không?”** Nếu không, mô hình và cách lưu trữ phải giữ lại sự kiện ba ngôi gốc để tránh kết luận sai trong SQL, báo cáo và hoạt động nghiệp vụ.
