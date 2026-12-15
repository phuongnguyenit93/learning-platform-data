# Phép đổi tên và ý nghĩa khi dùng nhiều lần cùng một quan hệ

Giả sử bảng `Employees` lưu danh sách nhân viên với mã của người quản lý trực tiếp. Một truy vấn cần hiển thị **tên nhân viên cùng tên quản lý**. Cả hai người đều nằm trong **cùng một bảng**, nên nếu viết điều kiện “mã quản lý bằng mã nhân viên” mà không phân biệt *bản sao nào đóng vai trò nhân viên, bản sao nào đóng vai trò quản lý*, biểu thức trở nên khó hiểu hoặc sai.

Trong **đại số quan hệ**, phép **đổi tên** (*rename*, ký hiệu **`ρ`**, đọc là “rho”) giải quyết vấn đề này. Ta đặt tên riêng cho **các lần xuất hiện của cùng một quan hệ**, có thể đổi cả tên thuộc tính, để tham chiếu rõ từng vai trò khi kết hợp các phép chọn, chiếu, tích Descartes và nối. Trong SQL, cách viết tương ứng thường là **bí danh bảng** với `AS` và **bí danh cột** trong `SELECT`.

Bài này thuộc chương **Đại số quan hệ** của mô-đun **DATABASE_FUNDAMENTALS**. Kiến thức đổi tên giúp người học chuyển yêu cầu nghiệp vụ thành truy vấn SQL chính xác, nhất là các quan hệ tự tham chiếu, quan hệ nhiều vai trò, tìm cặp bản ghi, truy vấn theo chuỗi liên kết; từ đó liên hệ với khóa, ràng buộc toàn vẹn, chỉ mục và kế hoạch thực thi.

## 1. Vấn đề: tên quan hệ chưa đủ để phân biệt vai trò

Xét quan hệ:

```text
Employees(employee_id, employee_name, manager_id, department_code)
```

`employee_id` định danh từng nhân viên. `manager_id` chứa mã nhân viên quản lý trực tiếp của người đó; nó có thể trỏ tới **một hàng khác trong chính `Employees`**. Nhiều nhân viên có thể cùng một quản lý.

Để trả lời “Nhân viên An do ai quản lý?”, cần đặt **hai vai trò**:

- **E** (*employee*): người đang được xem xét, có `E.manager_id`.
- **M** (*manager*): một nhân viên khác, được kiểm tra `M.employee_id`.

Điều kiện nối là:

```text
E.manager_id = M.employee_id
```

**Không phải** `E.employee_id = M.employee_id`. Điều kiện sau ghép một người với chính bản ghi có cùng ID, chứ không diễn tả quan hệ quản lý.

Một quan hệ có thể xuất hiện hai lần trong biểu thức mà **không cần nhân đôi bảng dữ liệu vật lý**. Phép đổi tên chỉ cung cấp **hai tên vai trò trong biểu thức logic**, giúp mỗi thuộc tính được tham chiếu đúng nguồn.

## 2. Định nghĩa phép đổi tên ρ

Phép đổi tên nhận một quan hệ hoặc kết quả biểu thức quan hệ và tạo **một kết quả có cùng tập bộ giá trị về mặt nội dung**, nhưng mang **tên quan hệ và/hoặc tên thuộc tính mới**.

Các ký pháp thường gặp:

```text
ρ_E(Employees)
```

Nghĩa là dùng tên quan hệ `E` cho kết quả của `Employees`.

Một dạng có đổi tên thuộc tính:

```text
ρ_E(eid, ename, supervisor_id, dept)(Employees)
```

Nghĩa là kết quả có tên `E`, các thuộc tính theo thứ tự tương ứng:

| Thuộc tính nguồn | Thuộc tính sau đổi tên |
| --- | --- |
| `employee_id` | `eid` |
| `employee_name` | `ename` |
| `manager_id` | `supervisor_id` |
| `department_code` | `dept` |

**Lưu ý về ký pháp:** giáo trình có thể dùng `ρ_{E}(R)`, `ρ_{E(a,b,...)}(R)`, hoặc quy ước khác để biểu diễn đổi tên một thuộc tính. Bài này dùng `ρ_E(...)` và `ρ_E(a,b,...)(...)`, nêu rõ ý nghĩa ở từng trường hợp. Không nên đồng nhất mọi ký pháp với cú pháp SQL có thể chạy trực tiếp.

### 2.1. Đổi tên không thay đổi dữ liệu

Nếu `Employees` có bảy bộ thì `ρ_E(Employees)` cũng có bảy bộ, với cùng giá trị thuộc tính, không tự lọc, sắp xếp hay thêm hàng.

| Phép toán | Tác động |
| --- | --- |
| `ρ` — đổi tên | Đổi cách **tham chiếu tên**, giữ các bộ dữ liệu. |
| `σ` — chọn | Lọc những bộ thỏa điều kiện. |
| `π` — chiếu | Chỉ lấy một số thuộc tính; theo đại số quan hệ tập hợp có thể loại bộ trùng. |
| `×` — tích Descartes | Kết hợp mọi cặp bộ từ hai đầu vào. |
| `⋈` — nối | Kết hợp các bộ thỏa quan hệ ghép. |

Phép đổi tên là **toán tử logic**, không phải lệnh `ALTER TABLE ... RENAME` làm thay đổi tên thật trong lược đồ CSDL.

### 2.2. Khi nào cần đổi cả tên thuộc tính?

Đặt hai tên quan hệ `E` và `M` giúp dùng dạng có định danh đầy đủ `E.employee_id` và `M.employee_id` trong những ký pháp có hỗ trợ tên quan hệ kèm thuộc tính. Nhưng sau tích Descartes, nếu muốn **lược đồ kết quả không có hai thuộc tính trùng tên**, ta có thể đổi tên thuộc tính rõ ràng:

```text
E = ρ_E(e_id, e_name, e_manager_id, e_dept)(Employees)
M = ρ_M(m_id, m_name, m_manager_id, m_dept)(Employees)
```

Lúc này biểu thức `E × M` có tám thuộc tính **đều phân biệt theo tên**. Phân biệt hai vai trò ngay từ tên cũng làm phép chiếu, phép nối và phép hợp sau đó dễ đọc hơn.

## 3. Bộ dữ liệu xuyên suốt

Ta dùng dữ liệu nhân viên dưới đây. Dấu gạch ngang trong bảng trình bày `manager_id` có nghĩa là **`NULL` trong SQL**, tức không ghi một người quản lý trực tiếp.

| employee_id | employee_name | manager_id | department_code |
| ---: | --- | ---: | --- |
| 10 | Lan | NULL | ENG |
| 11 | Minh | 10 | ENG |
| 12 | Huy | 10 | SALES |
| 13 | An | 11 | ENG |
| 14 | Vy | 12 | SALES |
| 15 | Mai | NULL | ENG |
| 16 | Quân | 10 | ENG |

Những quan hệ quản lý trực tiếp được ghi nhận là:

```text
Minh  → Lan
Huy   → Lan
An    → Minh
Vy    → Huy
Quân  → Lan
```

Lan và Mai chưa có người quản lý trực tiếp được ghi nhận. Điều này **không tự suy ra** họ đang giữ chức vụ cụ thể nào; ý nghĩa của `NULL` phải do nghiệp vụ xác định.

### 3.1. Lược đồ SQL minh họa

```sql
CREATE TABLE employees (
    employee_id BIGINT PRIMARY KEY,
    employee_name VARCHAR(100) NOT NULL,
    manager_id BIGINT,
    department_code VARCHAR(20) NOT NULL,
    FOREIGN KEY (manager_id)
        REFERENCES employees(employee_id),
    CHECK (manager_id IS NULL OR manager_id <> employee_id)
);

INSERT INTO employees
    (employee_id, employee_name, manager_id, department_code)
VALUES
    (10, 'Lan', NULL, 'ENG'),
    (15, 'Mai', NULL, 'ENG'),
    (11, 'Minh', 10, 'ENG'),
    (12, 'Huy', 10, 'SALES'),
    (13, 'An', 11, 'ENG'),
    (14, 'Vy', 12, 'SALES'),
    (16, 'Quân', 10, 'ENG');
```

Đây là SQL minh họa cho hệ quản trị có hỗ trợ `PRIMARY KEY`, khóa ngoại tự tham chiếu và `CHECK`; mã do ví dụ cấp thủ công. Thứ tự chèn đưa hai người chưa có quản lý vào trước, rồi mới chèn người có FK tham chiếu.

Các ràng buộc này bảo đảm:

- `employee_id` duy nhất và không `NULL`.
- `manager_id` khác `NULL` phải trỏ tới một nhân viên đã tồn tại theo cơ chế kiểm tra FK.
- Một nhân viên không được khai báo chính mình là quản lý trực tiếp qua `CHECK` nêu trên.

**Chưa được bảo đảm:** không có chu trình dài như A quản lý B, B quản lý C, C lại quản lý A. Việc kiểm tra **cây phân cấp không có chu trình** cần quy tắc/giải pháp bổ sung nếu nghiệp vụ yêu cầu.

## 4. Từ tích Descartes đến quan hệ nhân viên–quản lý

Hãy xây dựng truy vấn **từng bước**, đúng tinh thần đại số quan hệ.

### Bước 1: Tạo hai vai trò từ cùng một quan hệ

```text
E = ρ_E(e_id, e_name, e_manager_id, e_dept)(Employees)
M = ρ_M(m_id, m_name, m_manager_id, m_dept)(Employees)
```

E là góc nhìn nhân viên được quản lý; M là góc nhìn ứng viên quản lý. Mặc dù cùng bắt nguồn từ `Employees`, tên thuộc tính của hai kết quả không gây nhầm lẫn.

### Bước 2: Xét mọi cặp bằng tích Descartes

```text
T = E × M
```

E có **7** bộ; M cũng có **7** bộ. Vì vậy `T` có **49 bộ ứng viên** trong mô hình dữ liệu này. Ví dụ, E có thể là An, M có thể là Lan, Minh, Huy, ...; chưa có điều kiện nào buộc hai người thực sự có quan hệ quản lý.

Không nên nhầm “49 bộ ứng viên” với “49 quan hệ quản lý”. **Tích Descartes chỉ tạo khả năng ghép**.

### Bước 3: Chọn cặp có quan hệ quản lý thực sự

```text
Q = σ_{e_manager_id = m_id}(E × M)
```

Trong mẫu này chỉ **5** bộ có mã quản lý trực tiếp khớp với mã người ở vai trò M.

### Bước 4: Chiếu các thuộc tính cần hiển thị

```text
Result = π_{e_id, e_name, m_id, m_name}(Q)
```

Kết quả:

| e_id | e_name | m_id | m_name |
| ---: | --- | ---: | --- |
| 11 | Minh | 10 | Lan |
| 12 | Huy | 10 | Lan |
| 13 | An | 11 | Minh |
| 14 | Vy | 12 | Huy |
| 16 | Quân | 10 | Lan |

**Chú ý:** đại số quan hệ tập hợp không có thứ tự bộ cố định. Bảng trên được trình bày theo `e_id` tăng dần để dễ đọc; điều đó **không phải** kết quả mặc định của phép chiếu.

### 4.1. Biểu thức tổng hợp

Ta có thể gộp các bước:

```text
E = ρ_E(e_id, e_name, e_manager_id, e_dept)(Employees)
M = ρ_M(m_id, m_name, m_manager_id, m_dept)(Employees)

π_{e_id, e_name, m_id, m_name}
(
  σ_{e_manager_id = m_id}(E × M)
)
```

Đây là biểu thức cơ bản **đổi tên → tích → chọn → chiếu**. Có thể viết bằng **nối theta**:

```text
π_{e_id, e_name, m_id, m_name}
(
  E ⋈_{e_manager_id = m_id} M
)
```

Trong đại số quan hệ, nối theta ở đây có thể hiểu là cách viết gọn của **tích Descartes rồi lọc theo điều kiện**. Chính điều kiện nối, chứ không phải việc hai vai trò cùng đến từ một bảng, tạo nên quan hệ nhân viên–quản lý.

```mermaid
flowchart TD
    R["Employees"] --> E["ρ_E: nhân viên E"]
    R --> M["ρ_M: quản lý M"]
    E --> X["E × M: 49 cặp ứng viên"]
    M --> X
    X --> S["σ e_manager_id = m_id: 5 cặp khớp"]
    S --> P["π e_id, e_name, m_id, m_name"]
    P --> O["5 cặp nhân viên — quản lý"]
```

## 5. Viết tương đương bằng SQL: self join và bí danh

Trong SQL, một truy vấn dùng cùng bảng nhiều lần thường gọi là **self join** — “tự nối” một bảng với chính nó. Hai lần xuất hiện dùng **bí danh khác nhau**:

```sql
SELECT
    e.employee_id AS employee_id,
    e.employee_name AS employee_name,
    m.employee_id AS manager_id,
    m.employee_name AS manager_name
FROM employees AS e
JOIN employees AS m
    ON e.manager_id = m.employee_id
ORDER BY e.employee_id;
```

Kết quả:

| employee_id | employee_name | manager_id | manager_name |
| ---: | --- | ---: | --- |
| 11 | Minh | 10 | Lan |
| 12 | Huy | 10 | Lan |
| 13 | An | 11 | Minh |
| 14 | Vy | 12 | Huy |
| 16 | Quân | 10 | Lan |

### 5.1. Hai loại bí danh

Trong câu lệnh trên:

- `employees AS e` và `employees AS m` là **bí danh cho hai lần tham chiếu bảng**, tương ứng với **hai vai trò** trong biểu thức đại số quan hệ.
- `m.employee_name AS manager_name` là **bí danh cho cột đầu ra**, để người xem không nhầm tên nhân viên với tên quản lý.
- `e.manager_id = m.employee_id` dùng **tên cột gốc kết hợp bí danh bảng**. Không bắt buộc phải đổi vật lý tên cột thành `e_manager_id`/`m_id` trong CSDL.

| Đại số quan hệ | SQL tương ứng gần đúng | Ý nghĩa |
| --- | --- | --- |
| `ρ_E(Employees)` | `FROM employees AS e` | Gọi một lần xuất hiện của bảng bằng tên E/e. |
| `ρ_M(Employees)` | `JOIN employees AS m` | Thêm vai trò M/m cũng từ bảng ấy. |
| `σ_{e_manager_id = m_id}` | `ON e.manager_id = m.employee_id` | Chỉ giữ cặp quản lý đúng. |
| `π_{e_name, m_name}` | `SELECT e.employee_name, m.employee_name` | Chọn các cột cần trả về. |
| Tên thuộc tính đầu ra mới | `AS manager_name` | Đặt tên dễ hiểu cho kết quả. |

**Đây là so sánh về ý tưởng**, không phải khẳng định SQL và đại số quan hệ luôn có ngữ nghĩa giống hệt: SQL có `NULL`, tập đa trị và các phép outer join ngoài đại số quan hệ cơ bản.

### 5.2. Vì sao phải ghi rõ e. hoặc m.?

Câu dưới đây không đủ rõ:

```sql
SELECT employee_name
FROM employees AS e
JOIN employees AS m
    ON e.manager_id = m.employee_id;
```

Vì cả e và m đều có cột `employee_name`, tham chiếu **không định danh nguồn** có thể bị DBMS từ chối do **mơ hồ**. Phải viết:

```sql
SELECT e.employee_name, m.employee_name
FROM employees AS e
JOIN employees AS m
    ON e.manager_id = m.employee_id;
```

Nếu muốn cột kết quả có tên phân biệt, thêm `AS employee_name` và `AS manager_name` như truy vấn hoàn chỉnh.

### 5.3. Bí danh không làm nhân đôi dữ liệu vật lý

`employees AS e JOIN employees AS m` là **hai nguồn logic** của truy vấn. DBMS được phép dùng các chiến lược thực thi khác nhau: quét, dò chỉ mục, hash join, nested-loop join hoặc cách khác tùy hệ quản trị, thống kê và chi phí.

Không thể suy ra từ hai bí danh rằng DBMS chắc chắn tạo hai bảng tạm vật lý, cũng không thể suy ra có đúng hai lần quét đĩa. Phép đổi tên chủ yếu giải quyết **ngữ nghĩa và phạm vi tham chiếu**, còn hiệu năng phải xem kế hoạch thực thi.

## 6. Nếu không đổi tên: những phép toán dễ sai

### 6.1. Tự nối theo mọi cột trùng tên không cho ra quan hệ quản lý

Trong đại số quan hệ, nếu viết một cách mơ hồ:

```text
Employees ⋈ Employees
```

thì **nối tự nhiên** dựa trên **tất cả thuộc tính trùng tên**. Vì hai quan hệ có cùng lược đồ, nó về bản chất chỉ ghép các bộ bằng nhau trên toàn bộ cột; theo ngữ nghĩa tập hợp kết quả tương đương `Employees`, **không** phải các cặp nhân viên–quản lý.

Vì vậy cần **đổi tên và nêu điều kiện** `e_manager_id = m_id` khi mục tiêu là ghép hai người theo vai trò khác nhau.

### 6.2. CROSS JOIN mà quên lọc

```sql
SELECT e.employee_id, m.employee_id
FROM employees AS e
CROSS JOIN employees AS m;
```

Trên mẫu bảy nhân viên, truy vấn này trả **49 cặp**, bao gồm nhiều cặp không có quan hệ quản lý. Nếu yêu cầu là quan hệ trực tiếp, phải thêm điều kiện:

```sql
SELECT e.employee_id, m.employee_id
FROM employees AS e
CROSS JOIN employees AS m
WHERE e.manager_id = m.employee_id
ORDER BY e.employee_id;
```

Trong ví dụ này kết quả có **5 cặp** và tương đương về các hàng khớp với `INNER JOIN ... ON` ở phần trước.

### 6.3. Chọn nhầm cột trong điều kiện

```sql
-- SAI cho câu hỏi "Ai quản lý ai?"
SELECT e.employee_name, m.employee_name
FROM employees AS e
JOIN employees AS m
    ON e.employee_id = m.employee_id;
```

Điều kiện này ghép người với **chính mình** theo khóa chính. Nó không truy tìm người quản lý.

### 6.4. Tránh đặt bí danh giống nhau cho hai nguồn

```sql
-- Không thể phân biệt hai lần tham chiếu bằng cùng bí danh e.
SELECT e.employee_name
FROM employees AS e
JOIN employees AS e
    ON e.manager_id = e.employee_id;
```

Bí danh nguồn phải **phân biệt trong cùng phạm vi truy vấn**. Chọn tên theo vai trò như `employee`/`manager` hoặc `e`/`m` và dùng nhất quán.

## 7. Trường hợp NULL: INNER JOIN không hiển thị nhân viên chưa có quản lý

Ở dữ liệu mẫu, Lan và Mai có `manager_id IS NULL`. Điều kiện:

```sql
e.manager_id = m.employee_id
```

không có kết quả **TRUE** nếu `e.manager_id` là `NULL`. Trong SQL, phép so sánh bằng với `NULL` cho kết quả **UNKNOWN**, và `INNER JOIN` chỉ giữ cặp thỏa điều kiện.

Vì vậy truy vấn `INNER JOIN` ở phần 5 có **5 hàng**, không phải 7.

Nếu yêu cầu **“hiển thị mọi nhân viên, kể cả người chưa có quản lý”**, dùng nối trái:

```sql
SELECT
    e.employee_id,
    e.employee_name,
    m.employee_name AS manager_name
FROM employees AS e
LEFT JOIN employees AS m
    ON e.manager_id = m.employee_id
ORDER BY e.employee_id;
```

Kết quả:

| employee_id | employee_name | manager_name |
| ---: | --- | --- |
| 10 | Lan | NULL |
| 11 | Minh | Lan |
| 12 | Huy | Lan |
| 13 | An | Minh |
| 14 | Vy | Huy |
| 15 | Mai | NULL |
| 16 | Quân | Lan |

**Phân biệt lý thuyết và SQL:** phép nối ngoài và các giá trị `NULL` thuộc SQL/đại số quan hệ mở rộng; đại số quan hệ cổ điển trình bày ở phần 4 chủ yếu dùng tập giá trị xác định và phép nối trong. Bí danh vẫn phục vụ **phân biệt hai vai trò** như nhau.

### 7.1. Một điều kiện ở WHERE có thể làm mất hàng chưa khớp

```sql
SELECT e.employee_name, m.employee_name AS manager_name
FROM employees AS e
LEFT JOIN employees AS m
    ON e.manager_id = m.employee_id
WHERE m.department_code = 'ENG';
```

Điều kiện `WHERE m.department_code = 'ENG'` loại các hàng không có quản lý vì cột phía m là `NULL`. Nó cũng loại nhân viên có quản lý thuộc bộ phận khác ENG. **Đổi sang LEFT JOIN không tự bảo đảm giữ mọi hàng nếu WHERE loại hàng sau nối**.

Nếu muốn **giữ mọi nhân viên** và chỉ ghép một quản lý khi người đó thuộc ENG, hãy đặt điều kiện bổ sung trong `ON`:

```sql
SELECT e.employee_name, m.employee_name AS manager_name
FROM employees AS e
LEFT JOIN employees AS m
    ON e.manager_id = m.employee_id
   AND m.department_code = 'ENG'
ORDER BY e.employee_id;
```

Khi đó nhân viên vẫn xuất hiện, còn `manager_name` là `NULL` nếu không có người quản lý phù hợp điều kiện nối. Điều này **khác** với việc khẳng định nhân viên thực sự không có quản lý; có thể chỉ là quản lý không thỏa điều kiện ENG.

## 8. Dùng ba lần cùng quan hệ: nhân viên – quản lý – cấp trên nữa

Đổi tên không giới hạn ở hai bản sao. Nếu cần “nhân viên, quản lý trực tiếp, quản lý của quản lý”, cùng `Employees` phải xuất hiện **ba lần**:

- **E**: nhân viên.
- **M**: quản lý trực tiếp của E.
- **G**: quản lý của M (*grand-manager*).

### 8.1. Đại số quan hệ

```text
E = ρ_E(e_id, e_name, e_manager, e_dept)(Employees)
M = ρ_M(m_id, m_name, m_manager, m_dept)(Employees)
G = ρ_G(g_id, g_name, g_manager, g_dept)(Employees)

Q = σ_{e_manager = m_id ∧ m_manager = g_id}(E × M × G)

Result = π_{e_name, m_name, g_name}(Q)
```

Mỗi điều kiện nối có **vai trò khác nhau**: một điều kiện đi từ E lên M, điều kiện kia đi từ M lên G. Không được lấy `e_manager = g_id` thay thế cho cả chuỗi nếu muốn đúng **hai bậc**.

### 8.2. SQL

```sql
SELECT
    e.employee_name AS employee_name,
    m.employee_name AS manager_name,
    g.employee_name AS manager_of_manager
FROM employees AS e
JOIN employees AS m
    ON e.manager_id = m.employee_id
JOIN employees AS g
    ON m.manager_id = g.employee_id
ORDER BY e.employee_id;
```

Kết quả:

| employee_name | manager_name | manager_of_manager |
| --- | --- | --- |
| An | Minh | Lan |
| Vy | Huy | Lan |

Trong dữ liệu mẫu chỉ An và Vy có đường đi **đúng hai cạnh** lên một cấp trên được ghi nhận. Những nhân viên chỉ có một cấp quản lý không xuất hiện do `INNER JOIN` thứ hai không khớp.

### 8.3. Tại sao không chỉ nối bảng một lần rồi suy đoán cấp trên?

Bản ghi M chứa `manager_id` của chính M; để lấy **tên** người quản lý M, cần ghép tiếp sang một hàng có `employee_id` tương ứng. Tên của G không có sẵn trong bản ghi E hay M nếu dữ liệu được lưu chuẩn hóa, nên **lần tham chiếu thứ ba** là cần thiết.

Với chuỗi phân cấp có **số cấp không xác định trước**, có thể cân nhắc truy vấn đệ quy như `WITH RECURSIVE` trong DBMS hỗ trợ. Tuy nhiên, cú pháp đệ quy và xử lý chu trình là chủ đề bổ sung; phép đổi tên trong bài này cho phép diễn đạt rõ **số vai trò cố định**.

## 9. Dùng hai lần để so sánh các hàng: cặp đồng nghiệp cùng quản lý

Không phải mọi phép tự nối đều mô tả quan hệ cha–con. Một truy vấn khác: **“Tìm hai nhân viên khác nhau có cùng quản lý trực tiếp.”**

Hai vai trò lần này là:

- A: nhân viên thứ nhất.
- B: nhân viên thứ hai.

Ta muốn:

```text
A.manager_id = B.manager_id
A.employee_id < B.employee_id
A.manager_id không NULL
```

Điều kiện `A.employee_id < B.employee_id` quan trọng: nó loại cặp một người với chính mình và loại lặp hai chiều **(Minh, Huy)** / **(Huy, Minh)**, chỉ giữ **một hướng** cho mỗi cặp không thứ tự.

### 9.1. Đại số quan hệ

```text
A = ρ_A(a_id, a_name, a_manager, a_dept)(Employees)
B = ρ_B(b_id, b_name, b_manager, b_dept)(Employees)

π_{a_name, b_name, a_manager}
(
  σ_{a_manager = b_manager
     ∧ a_id < b_id
     ∧ a_manager IS NOT NULL}(A × B)
)
```

`IS NOT NULL` trong biểu thức trên là cách diễn đạt điều kiện dữ liệu thiếu theo phong cách SQL. Trong **đại số quan hệ cổ điển**, cần giả định các giá trị dùng để nối được xác định, hoặc mô hình hóa thông tin thiếu riêng; không xem `NULL` là một giá trị thông thường của đại số quan hệ.

### 9.2. SQL

```sql
SELECT
    a.employee_name AS employee_a,
    b.employee_name AS employee_b,
    a.manager_id
FROM employees AS a
JOIN employees AS b
    ON a.manager_id = b.manager_id
   AND a.employee_id < b.employee_id
WHERE a.manager_id IS NOT NULL
ORDER BY a.employee_id, b.employee_id;
```

Kết quả:

| employee_a | employee_b | manager_id |
| --- | --- | ---: |
| Minh | Huy | 10 |
| Minh | Quân | 10 |
| Huy | Quân | 10 |

Lan và Mai đều có `manager_id IS NULL`, nhưng **không** được coi là có cùng một quản lý đã biết. Vì so sánh `NULL = NULL` trong SQL cho UNKNOWN, điều kiện nối trên không ghép họ.

**Nếu bài toán là “cùng phòng ban”**, điều kiện phải đổi sang `a.department_code = b.department_code`; đừng đánh đồng “cùng quản lý” với “cùng phòng ban”.

### 9.3. Khi cặp có thứ tự thì sao?

Trong một hệ thống gợi ý bạn bè hoặc quan hệ một chiều, `(A,B)` và `(B,A)` có thể là hai đối tượng **khác nhau**. Khi đó điều kiện `a.employee_id < b.employee_id` không phù hợp. Việc khử đối xứng chỉ đúng khi nghiệp vụ yêu cầu **cặp không thứ tự**.

## 10. Phép đổi tên và các phép toán khác của đại số quan hệ

Phép đổi tên đặc biệt hữu ích với self join, nhưng còn có tác dụng trong những biểu thức cần **lược đồ tương thích**.

### 10.1. Tránh trùng tên thuộc tính khi kết hợp biểu thức

Cho:

```text
R(A, B)
S(A, C)
```

Nếu muốn tích Descartes và bảo toàn **hai giá trị A độc lập**, hãy đổi tên:

```text
R1 = ρ_R1(A_left, B)(R)
S1 = ρ_S1(A_right, C)(S)
T  = R1 × S1
```

`T` có lược đồ:

```text
(A_left, B, A_right, C)
```

Nhờ đó, biểu thức `σ_{A_left = A_right}(T)` có nghĩa rõ ràng. Nếu không đổi, tên `A` từ hai bên có thể gây mơ hồ trong ký pháp hoặc bị diễn giải thành một phép nối tự nhiên không đúng ý định.

### 10.2. Đưa các kết quả về cùng lược đồ trước phép hợp

Trong **đại số quan hệ tập hợp**, để hợp `R ∪ S`, hai quan hệ cần **tương thích phép hợp** (*union-compatible*): cùng số thuộc tính và có miền giá trị tương ứng phù hợp; trong các ký pháp dựa trên tên, cần thống nhất tên thuộc tính.

Ví dụ hai kết quả:

```text
Reports(employee_id, employee_name)
Managers(manager_id, manager_name)
```

Muốn lấy tập **nhân viên có quản lý hoặc là quản lý của ít nhất một người**, ta có thể đổi tên về cùng lược đồ:

```text
R = ρ_R(person_id, person_name)(Reports)
M = ρ_M(person_id, person_name)(Managers)

People = R ∪ M
```

Phép hợp theo ngữ nghĩa tập hợp **không lặp** một người nếu họ vừa là nhân viên được quản lý vừa là quản lý của người khác.

Ví dụ SQL (độc lập với tên quan hệ trung gian trên):

```sql
SELECT e.employee_id AS person_id,
       e.employee_name AS person_name
FROM employees AS e
WHERE e.manager_id IS NOT NULL

UNION

SELECT m.employee_id AS person_id,
       m.employee_name AS person_name
FROM employees AS m
WHERE EXISTS (
    SELECT 1
    FROM employees AS child
    WHERE child.manager_id = m.employee_id
)
ORDER BY person_id;
```

Trên dữ liệu mẫu, kết quả có **6 người**: Lan, Minh, Huy, An, Vy, Quân; Mai không có quản lý được ghi nhận và cũng không quản lý người nào.

**Khác biệt cần nhớ:** `UNION` trong SQL loại các hàng trùng trong kết quả, còn `UNION ALL` giữ trùng; cách SQL ghép cột thường theo vị trí, tên cột đầu ra phụ thuộc danh sách chọn của nhánh đầu. Đổi tên cột trong đại số quan hệ giúp trình bày chính xác lược đồ logic mà ta muốn hợp.

### 10.3. Cùng quan hệ nhưng khác vai trò nghiệp vụ

Ví dụ bảng `Users` có hai FK `created_by_user_id` và `approved_by_user_id` từ bảng `Requests`. Muốn hiển thị cả tên người tạo và người duyệt, phải tham chiếu `Users` **hai lần**:

```sql
SELECT
    r.request_id,
    creator.display_name AS creator_name,
    approver.display_name AS approver_name
FROM requests AS r
JOIN users AS creator
    ON r.created_by_user_id = creator.user_id
LEFT JOIN users AS approver
    ON r.approved_by_user_id = approver.user_id;
```

Đây là **ví dụ giả định** có các bảng `requests` và `users` tương ứng, không phải DDL đã tạo trong phần 3. `creator` và `approver` **là hai vai trò của cùng loại thực thể người dùng**. Nối trái ở người duyệt cho phép yêu cầu chưa được duyệt vẫn xuất hiện nếu `approved_by_user_id` là `NULL`.

## 11. Mối liên hệ với khóa, quan hệ tự tham chiếu và tính toàn vẹn

Phép đổi tên giải quyết **cách gọi**, không tự đặt ra **ràng buộc đúng dữ liệu**.

### 11.1. Khóa chính và khóa ngoại tự tham chiếu

Trong `employees`:

```sql
employee_id BIGINT PRIMARY KEY
manager_id BIGINT REFERENCES employees(employee_id)
```

Khóa chính `employee_id` phân biệt một người. Khóa ngoại `manager_id` xác định người quản lý nếu có và không `NULL`. Trong một self join:

```text
e.manager_id = m.employee_id
```

khóa giúp mỗi nhân viên e có **tối đa một** hàng quản lý m theo cấu trúc mẫu. Điều đó không có nghĩa “mỗi quản lý chỉ có một nhân viên”; nhiều e được phép tham chiếu cùng m.

### 11.2. Kiểm tra chu trình cần biện pháp riêng

FK chỉ đảm bảo giá trị quản lý có tham chiếu tồn tại; `CHECK(manager_id <> employee_id)` chỉ ngăn **tự quản lý trực tiếp**. Một vòng quản lý dài hơn như 11 → 12 → 13 → 11 có thể vẫn qua những ràng buộc trên nếu các cập nhật hợp lệ ở thời điểm DBMS kiểm tra.

Nếu nghiệp vụ yêu cầu cấu trúc **cây không chu trình**, phải thiết kế cách phát hiện và ngăn chu trình bằng logic phù hợp, có tính đến truy cập đồng thời. Phép đổi tên cho phép **diễn đạt đường đi cố định**, nhưng không tự chứng minh mọi cấp quản lý đều hợp lệ.

### 11.3. Chỉ mục và hiệu năng của self join

DBMS thường có cấu trúc hỗ trợ truy cập theo `employee_id` khóa chính. Đối với câu hỏi “những nhân viên nào do m quản lý?”, bộ lọc trên `manager_id` có thể hưởng lợi từ một chỉ mục:

```sql
CREATE INDEX idx_employees_manager_id
ON employees(manager_id);
```

Việc **có cần** chỉ mục này không phụ thuộc số lần dùng bí danh e/m, mà phụ thuộc quy mô bảng, mẫu truy vấn, chi phí ghi, kế hoạch thực thi và DBMS. Khai báo FK **không bảo đảm mọi DBMS tự tạo chỉ mục cho cột FK phía con**.

### 11.4. Bảo mật và quyền truy cập

Hai vai trò e và m có thể có chính sách truy cập khác nhau. Một truy vấn trả tên quản lý phải được đặt trong cơ chế phân quyền thích hợp; đổi tên không tạo cơ chế cấp quyền. Không dùng tên bảng/alias làm bằng chứng người dùng được phép xem hàng cụ thể.

## 12. Kỹ thuật đọc và tự kiểm tra biểu thức dùng nhiều lần một quan hệ

Khi gặp một truy vấn self join khó hiểu, hãy thực hiện các bước:

1. **Đọc câu hỏi nghiệp vụ thành các vai trò**: ai là nhân viên, ai là quản lý, ai là cấp trên nữa?
2. **Gán một tên cho mỗi vai trò**: E, M, G hoặc e, m, g. Không dùng một tên cho hai vai trò.
3. **Xác định định danh và khóa liên kết giữa các vai trò**: `e.manager_id = m.employee_id`.
4. **Viết quan hệ trung gian**: tích Descartes (về mặt khái niệm) rồi điều kiện chọn; hoặc nối theta.
5. **Kiểm tra vị trí của thuộc tính**: `employee_id` phía nào, `manager_id` phía nào?
6. **Phân biệt loại nối**: chỉ lấy cặp khớp (INNER) hay giữ cả hàng thiếu đối tác (LEFT)?
7. **Xem xét NULL và dữ liệu biên**: người không có quản lý, người cùng quản lý, chu trình, quan hệ thiếu hợp lệ.
8. **Chiếu đúng cột và đặt tên kết quả rõ ràng**: `employee_name` khác `manager_name`.
9. **Kiểm tra bộ trùng và cặp đối xứng**: nếu tìm cặp không thứ tự, cần điều kiện tránh (A,B)/(B,A); nếu dùng `π` theo tập, so với `DISTINCT` trong SQL.
10. **Kiểm tra số hàng kỳ vọng và kế hoạch thực thi**: tránh CROSS JOIN thiếu điều kiện hoặc nối vào khóa không duy nhất ngoài chủ đích.

Ví dụ với yêu cầu “hai người cùng quản lý”:

| Câu hỏi tự kiểm tra | Đáp án trong dữ liệu mẫu |
| --- | --- |
| Cần bao nhiêu vai trò? | Hai: A và B, cùng từ `Employees`. |
| Điều kiện gắn vai trò là gì? | `a.manager_id = b.manager_id`. |
| Có lấy cặp một người với chính mình không? | Không; dùng `a.employee_id < b.employee_id`. |
| Có lấy người chưa biết quản lý không? | Không; yêu cầu “cùng quản lý đã xác định”. |
| Có cần tên quản lý không? | Nếu có, thêm vai trò thứ ba M để lấy `m.employee_name`. |

## 13. Các nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| “`ρ` thay đổi tên bảng vĩnh viễn.” | Phép đổi tên chỉ tác động lên **biểu thức/kết quả logic**; không phải lệnh DDL đổi schema. |
| “Dùng bảng hai lần phải sao chép dữ liệu.” | Hai vai trò là hai **lần tham chiếu logic**, DBMS quyết định cách thực thi. |
| “Tên E và M là hai bảng khác nhau trong hệ thống.” | Chúng có thể đều là kết quả đổi tên của cùng `Employees`. |
| “Chỉ cần viết `Employees ⋈ Employees` là ra người–quản lý.” | Nối tự nhiên trên toàn bộ cột trùng tên không thể hiện `manager_id = employee_id`. |
| “`e.employee_id = m.employee_id` tìm quản lý.” | Nó ghép người với chính hàng cùng ID; phải dùng `e.manager_id = m.employee_id`. |
| “Bí danh bảng và bí danh cột là một.” | Bí danh bảng phân biệt **nguồn/vai trò**; bí danh cột đặt tên **thuộc tính đầu ra**. |
| “`CROSS JOIN` trả đúng những người liên quan.” | Nó tạo mọi cặp; cần điều kiện chọn/nối. |
| “`INNER JOIN` luôn giữ nhân viên không có quản lý.” | Hàng `manager_id IS NULL` không khớp; dùng `LEFT JOIN` nếu cần giữ. |
| “Hai `NULL` nghĩa là hai người cùng quản lý.” | `NULL = NULL` là UNKNOWN trong SQL; không đại diện cùng một người quản lý. |
| “Nếu truy vấn cặp ra cả (A,B) và (B,A) thì dữ liệu bị trùng trong bảng.” | Có thể chỉ là **hai chiều của cùng một cặp** do self join; lọc nếu nghiệp vụ là cặp không thứ tự. |
| “`ρ` bảo đảm ID tham chiếu đúng.” | Đổi tên không kiểm soát tham chiếu; cần PK/FK và quy tắc nghiệp vụ. |
| “Nhiều bí danh luôn khiến truy vấn chậm.” | Chi phí phụ thuộc kế hoạch thực thi, chỉ mục, độ chọn lọc và kích thước; alias tự nó không phải thao tác sao chép bảng. |

## 14. Bài tập vận dụng có lời giải

### Bài 1 — Vai trò trong một self join

Để lấy tên nhân viên và tên quản lý từ `Employees(employee_id, employee_name, manager_id, department_code)`, cần bao nhiêu lần tham chiếu `Employees`?

**Đáp án:** **Hai**: một vai trò E cho nhân viên và một vai trò M cho người quản lý; điều kiện `E.manager_id = M.employee_id`.

### Bài 2 — Nhận diện ρ

Diễn giải biểu thức:

```text
ρ_M(mid, mname, mmgr, mdept)(Employees)
```

**Đáp án:** Lấy quan hệ `Employees` và dùng tên `M`; bốn thuộc tính được đổi thành `mid`, `mname`, `mmgr`, `mdept` theo thứ tự. Số bộ và giá trị của chúng không đổi.

### Bài 3 — Tích Descartes có bao nhiêu ứng viên?

Nếu quan hệ nhân viên có 7 bộ và ta tạo `E × M` từ hai bản đổi tên, có bao nhiêu bộ ứng viên trước khi lọc?

**Đáp án:** **49** bộ vì `7 × 7 = 49`. Chúng chưa phải 49 cặp có quan hệ quản lý.

### Bài 4 — Chọn điều kiện đúng

Hai điều kiện sau diễn tả điều gì?

```text
1) e.employee_id = m.employee_id
2) e.manager_id  = m.employee_id
```

**Đáp án:** (1) Ghép một người với bản ghi cùng ID của chính họ; (2) Ghép nhân viên e với người quản lý trực tiếp m theo khóa tham chiếu.

### Bài 5 — Viết biểu thức đại số quan hệ

Viết biểu thức lấy `e_name` và `m_name` cho các cặp nhân viên–quản lý, dùng hai quan hệ E và M đã được đổi tên như phần 4.

**Đáp án:**

```text
π_{e_name, m_name}
(
  σ_{e_manager_id = m_id}(E × M)
)
```

Hoặc dùng nối theta `π_{e_name,m_name}(E ⋈_{e_manager_id=m_id} M)`.

### Bài 6 — SQL với hai bí danh

Viết SQL lấy mã và tên nhân viên, tên quản lý, chỉ gồm các nhân viên có quản lý hợp lệ.

**Đáp án:**

```sql
SELECT e.employee_id,
       e.employee_name,
       m.employee_name AS manager_name
FROM employees AS e
JOIN employees AS m
  ON e.manager_id = m.employee_id
ORDER BY e.employee_id;
```

Trên dữ liệu mẫu, có **5 hàng**.

### Bài 7 — Giữ người chưa có quản lý

Làm sao hiển thị cả Lan và Mai trong danh sách cùng tên quản lý nếu có?

**Đáp án:** Đổi `JOIN` thành `LEFT JOIN`, giữ `employees AS e` ở phía trái và nối với `employees AS m` theo `e.manager_id = m.employee_id`. Lan và Mai có `manager_name IS NULL`.

### Bài 8 — Cấp quản lý thứ hai

Yêu cầu tìm tên nhân viên, quản lý trực tiếp và quản lý cấp trên nữa. Cần bao nhiêu bí danh và dữ liệu mẫu trả về nhân viên nào?

**Đáp án:** Cần **ba** bí danh e, m, g; nối `e.manager_id = m.employee_id` rồi `m.manager_id = g.employee_id`. Truy vấn `INNER JOIN` cho **An → Minh → Lan** và **Vy → Huy → Lan**.

### Bài 9 — Cặp cùng quản lý

Vì sao truy vấn liệt kê cặp đồng nghiệp cùng quản lý thêm `a.employee_id < b.employee_id`?

**Đáp án:** Vì muốn mỗi **cặp không thứ tự** xuất hiện một lần, không ghép người với chính họ và không trả cả (A,B) lẫn (B,A). Kết quả mẫu là **(Minh,Huy)**, **(Minh,Quân)**, **(Huy,Quân)**.

### Bài 10 — Thiếu bí danh nguồn

Đoạn SQL sau có vấn đề gì?

```sql
SELECT employee_name
FROM employees AS e
JOIN employees AS m
  ON e.manager_id = m.employee_id;
```

**Đáp án:** `employee_name` tồn tại ở cả e và m, nên nguồn không rõ ràng và DBMS thường báo cột mơ hồ. Viết `e.employee_name` hoặc `m.employee_name`; đặt bí danh đầu ra nếu trả cả hai.

### Bài 11 — Tương thích phép hợp

Hai kết quả có lược đồ `A(employee_id, employee_name)` và `B(manager_id, manager_name)`. Muốn dùng `A ∪ B` theo ký pháp đại số quan hệ dựa trên tên, nên làm gì?

**Đáp án:** Đổi tên thuộc tính về **cùng lược đồ**, ví dụ `person_id, person_name`, kiểm tra miền giá trị tương ứng và sau đó hợp. Phép hợp tập hợp loại bộ trùng; SQL `UNION` và `UNION ALL` có khác biệt về bộ trùng.

### Bài 12 — Bí danh không thay thế khóa ngoại

Hai bảng vai trò e và m đã được đặt tên đúng. Có thể kết luận mọi `e.manager_id` đều trỏ tới nhân viên hợp lệ không?

**Đáp án:** Không. Bí danh chỉ giúp tham chiếu rõ; cần `FOREIGN KEY (manager_id) REFERENCES employees(employee_id)` hoặc cơ chế toàn vẹn tương ứng. Chỉ khi dữ liệu và ràng buộc hợp lệ, phép nối mới phản ánh đúng mối quan hệ đã lưu.

### Bài 13 — Tìm sự khác nhau giữa ON và WHERE

Tại sao `LEFT JOIN` vẫn có thể làm mất Lan và Mai nếu đặt `WHERE m.department_code = 'ENG'`?

**Đáp án:** Với người không có quản lý khớp, các cột m được điền `NULL`, phép so sánh trong `WHERE` cho UNKNOWN nên hàng bị loại. Muốn giữ **mọi** nhân viên nhưng chỉ ghép quản lý ENG, đặt điều kiện này vào `ON` cùng điều kiện khóa.

### Bài 14 — Quan hệ nhiều vai trò trong một bảng khác

Một bảng `requests(request_id, created_by_user_id, approved_by_user_id)` tham chiếu `users(user_id, display_name)`. Hãy mô tả cách lấy tên người tạo và tên người duyệt.

**Gợi ý đáp án:** Tham chiếu `users` hai lần với bí danh `creator` và `approver`. Nối `created_by_user_id = creator.user_id`; nếu yêu cầu có thể chưa duyệt thì dùng `LEFT JOIN` cho `approved_by_user_id = approver.user_id`. Chọn `creator.display_name AS creator_name` và `approver.display_name AS approver_name`.

## Ghi nhớ

**Phép đổi tên `ρ` không đổi dữ liệu; nó đổi tên quan hệ hoặc thuộc tính để mỗi vai trò trong biểu thức có thể được tham chiếu rõ ràng.** Khi một quan hệ được dùng hai hoặc nhiều lần, chẳng hạn nhân viên–quản lý–cấp trên hoặc hai người cùng quản lý, phải phân biệt các vai trò và viết **đúng điều kiện liên kết**.

Trong SQL, dùng **bí danh bảng** (`employees AS e`, `employees AS m`) để phân biệt nguồn và **bí danh cột** (`AS manager_name`) để làm rõ đầu ra. Đồng thời chú ý kiểu `JOIN`, `NULL`, tính lặp của kết quả, khóa tham chiếu và sự khác biệt giữa **đại số quan hệ tập hợp** với **SQL thực tế**. Điều cần ghi nhớ không chỉ là ký hiệu `ρ`, mà là nguyên tắc: **cùng một loại thực thể có thể tham gia nhiều vai trò khác nhau trong cùng một truy vấn, và mỗi vai trò phải được đặt tên, nối và chiếu đúng ngữ nghĩa nghiệp vụ**.
