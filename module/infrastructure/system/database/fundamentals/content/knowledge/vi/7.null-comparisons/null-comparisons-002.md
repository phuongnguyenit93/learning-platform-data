# Phân biệt NULL, chuỗi rỗng, số không và giá trị chưa được gán

> **Chương:** NULL và phép so sánh  
> **Mô-đun:** DATABASE_FUNDAMENTALS

Một nền tảng học tập ghi nhận tên hiển thị, điểm tích lũy và kết quả bài kiểm tra của học viên. Khi xem dữ liệu, ta gặp bốn tình huống tưởng như giống nhau: tên hiển thị là `NULL`, tên hiển thị là `''`, số điểm bằng `0` và bài kiểm tra **chưa được giao** cho học viên. Nếu ứng dụng coi tất cả là “trống”, báo cáo có thể sai: **không có điểm do chưa chấm** khác với **đã chấm và được 0 điểm**.

Trong SQL, những trường hợp này có **ý nghĩa và cách xử lý khác nhau**. Hiểu rõ chúng giúp thiết kế bảng và ràng buộc toàn vẹn, viết điều kiện `WHERE`, tính toán tổng hợp, xử lý giao dịch và trao đổi dữ liệu chính xác giữa ứng dụng với cơ sở dữ liệu.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **`NULL`**, **chuỗi rỗng `''`**, **số không `0`** và trạng thái nghiệp vụ **“chưa được gán”**.
2. Giải thích vì sao phép so sánh với `NULL` thường cho kết quả **UNKNOWN** trong logic ba giá trị của SQL.
3. Sử dụng `IS NULL`, `IS NOT NULL`, `COALESCE`, `NULLIF` và `CASE` phù hợp với ý nghĩa dữ liệu.
4. Phân tích cách `NULL` ảnh hưởng tới `WHERE`, `COUNT`, `SUM`, `AVG`, `JOIN` và các ràng buộc.
5. Hiểu sự khác nhau giữa **bỏ qua một cột khi `INSERT`**, **ghi `NULL` tường minh** và **sử dụng `DEFAULT`**.
6. Lựa chọn cách mô hình hóa trạng thái chưa biết, chưa áp dụng, chưa xử lý hoặc đã có giá trị trong hệ thống thực tế.

## 1. Bốn khái niệm khác nhau

| Trường hợp | Biểu diễn thường gặp | Ý nghĩa chính | Ví dụ |
|---|---|---|---|
| **`NULL`** | `score IS NULL` | Không có một giá trị SQL được ghi nhận cho trường đó; lý do phải được xác định theo nghiệp vụ | Kết quả chưa chấm nên chưa biết điểm |
| **Chuỗi rỗng** | `nickname = ''` | Có giá trị kiểu chuỗi nhưng độ dài bằng **0 ký tự** | Trường tên hiển thị được lưu bằng chuỗi rỗng |
| **Số không** | `score = 0` | Một giá trị số **đã biết**, đúng bằng 0 | Bài đã chấm và học viên được 0 điểm |
| **“Chưa được gán”** | Ví dụ `grading_status = 'NOT_ASSIGNED'` | **Trạng thái quy trình/nghiệp vụ**, không phải một kiểu dữ liệu SQL đặc biệt | Bài kiểm tra chưa được giao cho học viên |

**`NULL` không đồng nghĩa với `0` hoặc `''`.** `NULL` thường biểu thị việc giá trị **vắng mặt**, có thể do **chưa biết**, **chưa có**, **không áp dụng** hoặc **chưa được ghi nhận**. Bản thân dấu `NULL` **không nói rõ lý do nào**. Muốn phân biệt các nguyên nhân, hệ thống cần quy tắc hoặc trường trạng thái bổ sung.

Ngược lại, số `0` là một giá trị xác định. Ví dụ số lượng sản phẩm đang có trong kho bằng **0 chiếc** là thông tin cụ thể; lượng hàng chưa được kiểm kê là thông tin **chưa biết**, không nên tự ý coi là 0.

### Chuỗi rỗng khác chuỗi chỉ chứa khoảng trắng

| Giá trị văn bản | Độ dài | Ý nghĩa kỹ thuật |
|---|---:|---|
| `''` | 0 | Chuỗi rỗng |
| `' '` | 1 | Một ký tự khoảng trắng |
| `'   '` | 3 | Ba ký tự khoảng trắng |
| `'0'` | 1 | Một **ký tự số 0** ở dạng văn bản |
| `NULL` | Không phải chuỗi | Vắng mặt giá trị SQL |

Ví dụ, PostgreSQL cho phép kiểm tra:

```sql
SELECT
    LENGTH(''::TEXT) AS do_dai_rong,       -- 0
    LENGTH(' '::TEXT) AS do_dai_khoang_trang, -- 1
    LENGTH(NULL::TEXT) AS do_dai_null;    -- NULL
```

Chuỗi `'0'` có thể trông giống số 0 trên màn hình, nhưng **kiểu dữ liệu và ý nghĩa khác nhau**. Không dựa vào việc DBMS có thể tự ép kiểu trong một số biểu thức để coi dữ liệu văn bản và số là tương đương.

## 2. “Chưa được gán” không phải là giá trị SQL thứ tư

“Chưa được gán” là một mô tả của **vòng đời dữ liệu**, cần hỏi rõ “chưa được gán **cái gì**, bởi **ai** và trong **bước nào**?”.

Ví dụ, bài kiểm tra của học viên có thể đi qua các trạng thái:

```mermaid
flowchart LR
    A["NOT_ASSIGNED: chưa giao bài"] --> B["WAITING: đã giao, chưa chấm"]
    B --> C["GRADED: đã chấm, có điểm"]
    C --> D["Kết quả có thể là 0 hoặc lớn hơn 0"]
```

Ta có thể quy định:

- `NOT_ASSIGNED`: bài chưa được giao; `score` là `NULL`.
- `WAITING`: bài đã được giao nhưng chưa chấm; `score` vẫn là `NULL`.
- `GRADED`: đã chấm xong; `score` là một **số cụ thể từ 0 đến 100**, trong đó **0 là kết quả hợp lệ**.

Nếu chỉ lưu `score = NULL`, ta **không thể phân biệt** “chưa giao bài” với “đã giao nhưng chưa chấm”. Thêm `grading_status` giải quyết sự mơ hồ về trạng thái nghiệp vụ.

Có thêm một trường hợp nữa: **chưa có bản ghi**. Nếu học viên `HV99` không có hàng nào trong bảng kết quả, điều đó **khác** với việc đã có hàng kết quả nhưng cột `score` đang là `NULL`. Một phép `LEFT JOIN` có thể hiển thị `NULL` ở cả hai tình huống, nên cần kiểm tra **khóa định danh của hàng được nối** để biết có hàng thật hay không.

## 3. Ví dụ xuyên suốt: bảng kết quả học viên

Ta dùng PostgreSQL làm ví dụ SQL. Ý nghĩa của các trường được định nghĩa rõ để tránh suy đoán:

| Trường | Cách hiểu |
|---|---|
| `learner_id` | Mã học viên, luôn có và duy nhất |
| `nickname` | Tên hiển thị tùy chọn; có thể `NULL` hoặc `''` trong ví dụ |
| `points` | Điểm tích lũy, luôn có giá trị; mặc định 0 |
| `grading_status` | Trạng thái giao/chấm bài, luôn có giá trị |
| `score` | Điểm bài kiểm tra, từ 0–100 khi đã chấm; `NULL` nếu chưa chấm |

### 3.1. Khai báo lược đồ và ràng buộc

```sql
CREATE TABLE learner_assessments (
    learner_id VARCHAR(12) PRIMARY KEY,
    nickname   VARCHAR(80),

    points INTEGER NOT NULL DEFAULT 0
           CHECK (points >= 0),

    grading_status VARCHAR(16) NOT NULL DEFAULT 'NOT_ASSIGNED'
                   CHECK (grading_status IN
                          ('NOT_ASSIGNED', 'WAITING', 'GRADED')),

    score NUMERIC(5,2)
          CHECK (score BETWEEN 0 AND 100),

    CONSTRAINT ck_grading_score_consistent CHECK (
        (grading_status = 'GRADED' AND score IS NOT NULL)
        OR
        (grading_status IN ('NOT_ASSIGNED', 'WAITING')
         AND score IS NULL)
    )
);
```

Một số điểm cần chú ý:

- `nickname` và `score` **không có `NOT NULL`** nên được phép chứa `NULL`.
- `points` có `NOT NULL DEFAULT 0`: mọi hàng hợp lệ đều có số điểm tích lũy, trong đó 0 là giá trị hợp lệ.
- `grading_status` mô tả tiến trình học tập; nó **không bị thay thế** bằng quy ước điểm 0.
- Ràng buộc `ck_grading_score_consistent` yêu cầu **`GRADED` phải có điểm** và hai trạng thái còn lại phải **chưa có điểm**.
- `CHECK (score BETWEEN 0 AND 100)` giúp kiểm tra phạm vi khi điểm có giá trị. `NULL` riêng lẻ **không bị ràng buộc này loại bỏ**, vì `CHECK` trong PostgreSQL từ chối điều kiện **FALSE**; điều kiện **UNKNOWN** vẫn được chấp nhận. Ràng buộc kết hợp ở trên kiểm soát ý nghĩa của `NULL` theo trạng thái.

### 3.2. Thêm bốn hàng dữ liệu mẫu

```sql
INSERT INTO learner_assessments
    (learner_id, nickname, points, grading_status, score)
VALUES
    ('HV01', NULL,   0, 'NOT_ASSIGNED', NULL),
    ('HV02', '',     0, 'WAITING',      NULL),
    ('HV03', 'Bình', 10, 'GRADED',      0),
    ('HV04', 'Chi',  25, 'GRADED',      85);
```

Trong các bảng và câu truy vấn tiếp theo, ta xét **đúng bốn hàng mẫu** này:

| learner_id | nickname | points | grading_status | score |
|---|---|---:|---|---:|
| HV01 | `NULL` | 0 | NOT_ASSIGNED | `NULL` |
| HV02 | `''` | 0 | WAITING | `NULL` |
| HV03 | Bình | 10 | GRADED | 0.00 |
| HV04 | Chi | 25 | GRADED | 85.00 |

Bốn giá trị thể hiện những tình huống khác nhau:

1. `HV01` không có giá trị tên hiển thị được lưu; chưa được giao bài.
2. `HV02` có tên hiển thị là **chuỗi rỗng**; đã giao bài nhưng chưa chấm.
3. `HV03` **đã được chấm** và nhận **0 điểm**, là kết quả hợp lệ.
4. `HV04` **đã được chấm** và nhận **85 điểm**.

Dữ liệu không nói được *vì sao* `nickname` của `HV02` rỗng. Có thể người dùng để trống, hệ thống nhập lỗi hoặc dữ liệu cũ dùng quy ước khác. Cần biết quy tắc nhập liệu trước khi gán nghĩa nghiệp vụ.

## 4. So sánh với NULL: logic ba giá trị của SQL

Trong logic thông thường, điều kiện thường là **TRUE** hoặc **FALSE**. SQL sử dụng thêm **UNKNOWN** cho nhiều biểu thức liên quan tới `NULL`.

Ví dụ:

```sql
SELECT
    NULL::INTEGER = 0              AS null_bang_0,
    NULL::INTEGER = NULL::INTEGER  AS null_bang_null,
    NULL::INTEGER <> 0             AS null_khac_0,
    0 = 0                          AS so_0_bang_0;
```

Kết quả khái niệm:

| Biểu thức | Giá trị logic |
|---|---|
| `NULL = 0` | UNKNOWN |
| `NULL = NULL` | UNKNOWN |
| `NULL <> 0` | UNKNOWN |
| `0 = 0` | TRUE |
| `0 <> 0` | FALSE |

Trong PostgreSQL, kết quả **UNKNOWN** của những phép so sánh trên được biểu diễn bằng giá trị boolean `NULL`. Điều đó không có nghĩa `NULL = NULL` là `TRUE`.

### 4.1. AND, OR và NOT với UNKNOWN

| Biểu thức | Kết quả |
|---|---|
| `TRUE AND UNKNOWN` | UNKNOWN |
| `FALSE AND UNKNOWN` | FALSE |
| `TRUE OR UNKNOWN` | TRUE |
| `FALSE OR UNKNOWN` | UNKNOWN |
| `NOT UNKNOWN` | UNKNOWN |

Hai quy tắc dễ nhớ: điều kiện `FALSE AND ...` luôn sai; điều kiện `TRUE OR ...` luôn đúng. Những tổ hợp khác có thể giữ lại **UNKNOWN** khi không đủ thông tin.

**Mệnh đề `WHERE` chỉ giữ những dòng có điều kiện là `TRUE`**. Dòng có `FALSE` **hoặc** `UNKNOWN` đều không xuất hiện trong kết quả.

Ví dụ truy vấn sau **không chọn được hàng `HV01`**, dù tên của học viên là `NULL`:

```sql
-- SAI nếu mục tiêu là tìm nickname đang NULL:
SELECT learner_id
FROM learner_assessments
WHERE nickname = NULL;
-- Không trả về hàng nào trong dữ liệu mẫu.
```

Tương tự, `WHERE nickname <> ''` **không chọn `HV01`**, vì `NULL <> ''` là UNKNOWN. Nó chỉ chọn các hàng có `nickname` khác chuỗi rỗng **và có giá trị không NULL**, ở đây là `HV03` và `HV04`.

### 4.2. Dùng IS NULL và IS NOT NULL

```sql
-- Học viên chưa có tên hiển thị được ghi nhận:
SELECT learner_id
FROM learner_assessments
WHERE nickname IS NULL;
-- HV01

-- Học viên có điểm kiểm tra đã được ghi:
SELECT learner_id
FROM learner_assessments
WHERE score IS NOT NULL
ORDER BY learner_id;
-- HV03, HV04
```

`IS NULL` và `IS NOT NULL` là **phép kiểm tra trạng thái vắng mặt giá trị**: chúng trả về `TRUE` hoặc `FALSE`, không tạo ra UNKNOWN theo cách so sánh bằng `=` thông thường.

### 4.3. Kiểm tra chuỗi rỗng và số không

```sql
-- Tên hiển thị đúng bằng chuỗi rỗng:
SELECT learner_id
FROM learner_assessments
WHERE nickname = '';
-- HV02

-- Điểm tích lũy xác định bằng 0:
SELECT learner_id
FROM learner_assessments
WHERE points = 0
ORDER BY learner_id;
-- HV01, HV02

-- Điểm kiểm tra đã chấm bằng 0:
SELECT learner_id
FROM learner_assessments
WHERE score = 0;
-- HV03
```

Truy vấn `score = 0` **không** tự chọn các hàng chưa chấm có `score IS NULL`. Đây là khác biệt quan trọng nhất khi đo tỷ lệ đạt, điểm trung bình và số bài chưa hoàn thành.

### 4.4. Muốn tìm cả NULL và chuỗi rỗng thì phải viết rõ

```sql
SELECT learner_id
FROM learner_assessments
WHERE nickname IS NULL OR nickname = ''
ORDER BY learner_id;
-- HV01, HV02
```

Nếu muốn coi chuỗi chỉ gồm khoảng trắng cũng là “chưa có nội dung”, cần thêm quy tắc xử lý khoảng trắng:

```sql
SELECT learner_id
FROM learner_assessments
WHERE nickname IS NULL OR TRIM(nickname) = '';
```

Đây là **quy tắc chuẩn hóa đầu vào do ứng dụng quyết định**, không phải ý nghĩa mặc định của `NULL` hoặc chuỗi rỗng. `TRIM` trong ví dụ loại bỏ khoảng trắng ở hai đầu theo quy tắc của hàm; dữ liệu Unicode có nhiều loại ký tự trắng khác nhau, cần kiểm tra nếu yêu cầu làm sạch nghiêm ngặt.

## 5. Cột bị bỏ qua, DEFAULT và NULL tường minh khi ghi dữ liệu

**“Chưa được gán” khi ứng dụng tạo một đối tượng** không phải trạng thái của một ô SQL chưa được định hình. Khi một hàng được ghi vào bảng, mỗi cột sẽ được DBMS xử lý theo câu lệnh và lược đồ: nhận **giá trị tường minh**, nhận **`DEFAULT`**, nhận `NULL` nếu cho phép, hoặc thao tác bị từ chối.

### 5.1. Bỏ qua cột trong INSERT

Với lược đồ ở phần 3:

```sql
BEGIN;

INSERT INTO learner_assessments (learner_id)
VALUES ('HV05');

SELECT learner_id, nickname, points, grading_status, score
FROM learner_assessments
WHERE learner_id = 'HV05';

ROLLBACK; -- Hủy ví dụ để giữ nguyên bộ dữ liệu mẫu 4 hàng.
```

Trong hàng `HV05` vừa tạo **bên trong giao dịch**, kết quả là:

| learner_id | nickname | points | grading_status | score |
|---|---|---:|---|---|
| HV05 | `NULL` | 0 | NOT_ASSIGNED | `NULL` |

Giải thích:

- `nickname` không khai báo giá trị mặc định, cho phép `NULL` nên nhận `NULL`.
- `points` có `DEFAULT 0` nên nhận **0**.
- `grading_status` có `DEFAULT 'NOT_ASSIGNED'` nên nhận trạng thái chưa giao.
- `score` không có mặc định, cho phép `NULL` nên nhận `NULL`.
- `ROLLBACK` hủy việc tạo `HV05`; các truy vấn tổng hợp sau tiếp tục dùng **bốn hàng `HV01`–`HV04`**.

### 5.2. Ghi NULL khác với yêu cầu dùng DEFAULT

```sql
-- Lệnh sau thất bại vì points có NOT NULL:
INSERT INTO learner_assessments (learner_id, points)
VALUES ('HV06', NULL);
```

Khai báo `DEFAULT 0` **không tự thay `NULL` tường minh bằng 0**. Nếu muốn nhận giá trị mặc định, có thể **bỏ qua cột** hoặc dùng từ khóa `DEFAULT`:

```sql
-- Ví dụ cú pháp; nếu chạy thực tế hãy dùng mã học viên chưa tồn tại.
INSERT INTO learner_assessments (learner_id, points)
VALUES ('HV06', DEFAULT);
```

**Lưu ý về trình tự chạy:** hai lệnh `INSERT` vừa nêu là các ví dụ **thay thế cho nhau**. Lệnh đầu cố ý gây lỗi; trong một giao dịch PostgreSQL đang bị lỗi phải `ROLLBACK` trước khi chạy lệnh tiếp theo. Tránh chạy cả hai như một kịch bản thành công liên tiếp.

### 5.3. Không có hàng khác với hàng có NULL

Giả sử `HV99` chưa có bản ghi trong `learner_assessments`:

```sql
SELECT *
FROM learner_assessments
WHERE learner_id = 'HV99';
-- 0 hàng
```

Đó là **không tồn tại hàng** trong bảng, không phải “một hàng có `score = NULL`”. Khi thiết kế ứng dụng, hai tình huống cần cách xử lý khác nhau: một trạng thái có thể là “không có hồ sơ đánh giá”, trạng thái còn lại là “đã có hồ sơ nhưng chưa có điểm”.

Trong `LEFT JOIN`, các cột phía bảng không khớp thường được trả về `NULL` dù không có hàng nguồn thực. Nếu cần phân biệt, hãy kiểm tra **khóa không thể NULL** ở phía bảng được nối, thay vì chỉ xem một cột tùy chọn.

## 6. COUNT, SUM và AVG xử lý NULL như thế nào?

Hàm tổng hợp không coi `NULL` là số 0. Với bốn hàng mẫu ban đầu:

```sql
SELECT
    COUNT(*)            AS tong_so_hang,
    COUNT(nickname)     AS nickname_khong_null,
    COUNT(score)        AS so_bai_da_cham,
    COUNT(points)       AS so_hang_co_points,
    SUM(score)          AS tong_diem_da_cham,
    AVG(score)          AS diem_trung_binh_da_cham
FROM learner_assessments;
```

Kết quả theo dữ liệu mẫu:

| Chỉ số | Giá trị | Vì sao? |
|---|---:|---|
| `COUNT(*)` | 4 | Đếm mọi hàng |
| `COUNT(nickname)` | 3 | Bỏ `NULL` của `HV01`; **vẫn đếm `''` của `HV02`** |
| `COUNT(score)` | 2 | Chỉ `HV03`, `HV04` có điểm |
| `COUNT(points)` | 4 | `points` luôn có giá trị, kể cả 0 |
| `SUM(score)` | 85 | Bỏ hai `NULL`; tính `0 + 85` |
| `AVG(score)` | 42,5 | Tính `(0 + 85) / 2`, **không chia cho 4** |

Như vậy, `COUNT(*)` và `COUNT(column)` đo **hai thứ khác nhau**. Nếu muốn “số bài đã được chấm”, `COUNT(score)` đúng trong mô hình này vì ràng buộc yêu cầu `GRADED` có điểm; cũng có thể đếm bằng điều kiện trạng thái. Nếu muốn “số học viên”, cần `COUNT(*)` (với giả định một hàng mỗi học viên), không dùng `COUNT(nickname)`.

### 6.1. Tập toàn NULL hoặc không có hàng

Khi không có bất kỳ giá trị `score` không NULL nào trong tập được tổng hợp:

- `COUNT(score)` trả **0**.
- `SUM(score)` trả **NULL** trong SQL/PostgreSQL.
- `AVG(score)` trả **NULL**.

Ví dụ:

```sql
SELECT
    COUNT(score) AS so_diem,
    SUM(score)   AS tong_diem,
    AVG(score)   AS diem_tb
FROM learner_assessments
WHERE grading_status = 'WAITING';
-- so_diem = 0, tong_diem = NULL, diem_tb = NULL
```

Không tự giả định “không có bài được chấm” đồng nghĩa “trung bình bằng 0”: trung bình **chưa xác định** khi không có điểm quan sát.

### 6.2. Cẩn trọng với COALESCE trong báo cáo

`COALESCE(expr, value)` trả về đối số đầu tiên **không NULL**:

```sql
SELECT
    learner_id,
    score,
    COALESCE(score, 0) AS diem_thay_the
FROM learner_assessments
ORDER BY learner_id;
```

Nếu hiển thị `COALESCE(score, 0)` mà không có nhãn, `HV01` (chưa giao bài) sẽ trông giống `HV03` (đã chấm 0). **COALESCE không khôi phục giá trị chưa biết**, nó chỉ thay thế giá trị khi xử lý biểu thức.

Một cách hiển thị giữ ý nghĩa rõ hơn:

```sql
SELECT
    learner_id,
    grading_status,
    CASE
        WHEN grading_status = 'NOT_ASSIGNED' THEN 'Chưa giao bài'
        WHEN grading_status = 'WAITING' THEN 'Đã giao, chưa chấm'
        ELSE score::TEXT
    END AS ket_qua_hien_thi
FROM learner_assessments
ORDER BY learner_id;
```

Ở đây `HV03` được hiển thị `0.00` (hoặc biểu diễn số tương đương), không bị gán nhầm là “chưa chấm”.

## 7. NULLIF và chuẩn hóa dữ liệu văn bản

`NULLIF(a, b)` trả `NULL` khi `a = b` là TRUE; nếu không, nó trả về `a`. Hàm này hữu ích khi **quyết định rõ một giá trị nên được xem như vắng mặt**.

Ví dụ, nếu quy tắc sản phẩm coi tên chỉ có khoảng trắng như “không khai báo tên”:

```sql
SELECT
    learner_id,
    NULLIF(TRIM(nickname), '') AS nickname_da_chuan_hoa
FROM learner_assessments
ORDER BY learner_id;
```

Khi đó:

- `HV01`: `nickname` vốn là `NULL`, kết quả vẫn `NULL`.
- `HV02`: `nickname = ''`, kết quả thành `NULL`.
- `HV03`, `HV04`: giữ tên sau khi cắt khoảng trắng đầu/cuối.

Nếu muốn đếm **tên có nội dung sau khi chuẩn hóa**:

```sql
SELECT COUNT(NULLIF(TRIM(nickname), '')) AS so_ten_co_noi_dung
FROM learner_assessments;
-- 2: HV03 và HV04
```

**Đánh đổi:** sau chuẩn hóa, không còn phân biệt được `NULL` ban đầu với `''` ban đầu nếu chỉ giữ giá trị đã chuẩn hóa. Chỉ áp dụng khi nghiệp vụ thực sự coi hai trường hợp tương đương; nếu cần kiểm toán nguồn hoặc phân biệt “người dùng chọn để trống”, nên giữ trạng thái đầu vào riêng.

## 8. Những bẫy phổ biến trong điều kiện SQL

### 8.1. NOT IN và tập chứa NULL

Xét câu truy vấn:

```sql
SELECT learner_id
FROM learner_assessments
WHERE learner_id NOT IN ('HV01', NULL);
-- Không trả hàng nào với bộ dữ liệu mẫu.
```

Vì danh sách có `NULL`, với các mã khác `HV01`, điều kiện cần kiểm tra “có bằng `NULL` không?” và kết quả là **UNKNOWN**. `WHERE` loại chúng. Với `HV01`, điều kiện là FALSE vì đã khớp mã. Không có hàng nào vượt qua bộ lọc.

Vì vậy, nếu truy vấn con dùng cho `NOT IN` có thể trả `NULL`, kết quả có thể **khác xa kỳ vọng**. Thường cần bảo đảm danh sách so sánh **không có NULL** hoặc sử dụng `NOT EXISTS` cùng điều kiện đối sánh thích hợp. Không đơn giản thay một truy vấn bằng một truy vấn khác mà không kiểm tra ý nghĩa dữ liệu.

### 8.2. JOIN với hai giá trị NULL

Với điều kiện nối bằng `=`, `NULL = NULL` là UNKNOWN. Vì vậy, hai hàng có khóa nối cùng `NULL` **không tự khớp nhau** trong `INNER JOIN` theo điều kiện `a.key = b.key`.

Nếu thật sự cần so sánh với ngữ nghĩa “hai NULL được coi là giống nhau”, PostgreSQL hỗ trợ:

```sql
SELECT
    NULL::INTEGER IS NOT DISTINCT FROM NULL::INTEGER AS hai_null_tuong_duong,
    NULL::INTEGER IS DISTINCT FROM 0 AS null_khac_0;
-- true, true
```

`IS [NOT] DISTINCT FROM` là cách so sánh **có kết quả TRUE/FALSE** ngay cả khi có `NULL`. Điều này không có nghĩa `NULL` trở thành số 0 hay chuỗi rỗng; chỉ là **quy tắc đối sánh được chọn**.

### 8.3. CHECK với biểu thức UNKNOWN

Trong PostgreSQL:

```sql
CREATE TABLE demo_check (
    quantity INTEGER CHECK (quantity >= 0)
);
```

Bảng này **vẫn cho phép `quantity = NULL`**: điều kiện `NULL >= 0` là UNKNOWN và `CHECK` không từ chối UNKNOWN. Nếu yêu cầu cột bắt buộc có giá trị và không âm, hãy khai báo:

```sql
CREATE TABLE demo_check_required (
    quantity INTEGER NOT NULL CHECK (quantity >= 0)
);
```

Hai lệnh chỉ minh họa các cấu trúc độc lập, không liên quan dữ liệu mẫu `learner_assessments`. `CHECK` bảo vệ **phạm vi giá trị**; `NOT NULL` bảo vệ **sự hiện diện**.

### 8.4. UNIQUE không thay thế NOT NULL

Trong PostgreSQL, ràng buộc `UNIQUE` thông thường **cho phép nhiều giá trị `NULL`** vì các `NULL` không được xem là bằng nhau theo mặc định. Chuỗi rỗng `''` lại là **một giá trị cụ thể**, nên nhiều hàng cùng `''` có thể vi phạm ràng buộc duy nhất.

Các DBMS có thể có khác biệt về cách xử lý `UNIQUE` và `NULL`. Nếu nghiệp vụ yêu cầu mã không được vắng mặt hoặc rỗng, nên khai báo rõ `NOT NULL`, quy tắc không cho chuỗi rỗng và ràng buộc duy nhất phù hợp, thay vì giả định `UNIQUE` đã giải quyết mọi thứ.

## 9. Chọn cách biểu diễn phù hợp với nghiệp vụ

Nên hỏi **“chưa có giá trị vì sao?”** trước khi quyết định dùng `NULL`, số 0, chuỗi rỗng hay trạng thái riêng:

| Tình huống | Cách biểu diễn có thể phù hợp | Điều cần xác nhận |
|---|---|---|
| Kho có đúng **0 sản phẩm** | `stock_quantity = 0` | Đã kiểm kê hay chỉ đang dùng giá trị mặc định? |
| Chưa biết số lượng tồn kho | `stock_quantity IS NULL` hoặc trạng thái `NOT_COUNTED` | Có cần phân biệt “chưa kiểm kê” với “không áp dụng”? |
| Bài đã chấm và được 0 điểm | `grading_status = 'GRADED'`, `score = 0` | Điểm 0 có phải giá trị hợp lệ? |
| Bài chưa giao | `grading_status = 'NOT_ASSIGNED'`, `score IS NULL` | Có thể phát sinh bản ghi trước khi giao bài không? |
| Bài đã giao, chưa chấm | `grading_status = 'WAITING'`, `score IS NULL` | Quy tắc chuyển sang `GRADED` là gì? |
| Người dùng chưa khai báo tên hiển thị | `nickname IS NULL` | Ứng dụng có dùng chuỗi rỗng cho cùng ý nghĩa không? |
| Người dùng đã khai báo tên rỗng | `nickname = ''` nếu hợp đồng cho phép | Có cần giữ khác biệt so với chưa cung cấp? |
| Không có hàng đánh giá cho học viên | Không có hàng trong bảng `learner_assessments` | Ứng dụng sẽ tạo bản ghi ngay khi tạo học viên hay khi giao bài? |

Đặc biệt, **giá trị mặc định `0` có thể che giấu trạng thái “chưa đo/chưa nhập”**. Nếu ứng dụng cần biết người dùng đã nhập số lượng hay số liệu chỉ được hệ thống mặc định, có thể cần trường chỉ trạng thái hoặc nguồn dữ liệu. Không thể suy lại điều này chỉ từ `quantity = 0`.

### Gợi ý thiết kế ràng buộc

- Dùng `NOT NULL` cho dữ liệu **bắt buộc tồn tại**, nhưng chỉ khi có giá trị hợp lệ thực sự.
- Dùng `DEFAULT` cho dữ liệu có **giá trị khởi tạo hợp lệ theo nghiệp vụ**, ví dụ điểm tích lũy bắt đầu từ 0.
- Dùng `CHECK`, khóa chính, khóa ngoại và quy tắc kết hợp để ngăn những trạng thái mâu thuẫn.
- Dùng **trạng thái có tên rõ** khi cần phân biệt “chưa giao”, “đang xử lý”, “chờ duyệt” và “đã hoàn thành”.
- Đừng biến `0`, `''` hoặc mã giả như `-1` thành “không biết” nếu chúng có thể là giá trị hợp lệ.
- Khi có nhiều bảng hoặc nhiều thao tác cùng thay đổi trạng thái, dùng **giao dịch và cơ chế xử lý đồng thời** phù hợp để tránh trạng thái cập nhật dở dang.

## 10. NULL trong hệ phi quan hệ, JSON và kết nối dữ liệu

Các dòng JSON độc lập sau minh họa bốn tài liệu khác nhau (mỗi dòng là một tài liệu JSON):

```jsonl
{"learner_id": "HV01", "nickname": null}
{"learner_id": "HV02", "nickname": ""}
{"learner_id": "HV03"}
{"learner_id": "HV04", "points": 0}
```

Điểm khác biệt:

- `"nickname": null` là **trường có mặt** trong tài liệu JSON với giá trị JSON `null`.
- `"nickname": ""` là **trường có mặt** với một chuỗi rỗng.
- Tài liệu `HV03` **không có khóa `nickname`**. “Thiếu trường” và “trường có `null`” có thể được xử lý khác nhau ở ứng dụng hoặc cơ sở dữ liệu tài liệu.
- `"points": 0` là **giá trị số 0** được khai báo rõ.

**JSON `null`, SQL `NULL` và thiếu một trường JSON không phải lúc nào cũng ánh xạ một–một.** Ví dụ, khi đưa JSON vào một cột JSON của RDBMS, một giá trị JSON `null` có thể tồn tại **bên trong** một giá trị JSON không phải SQL `NULL`. Cách truy vấn đường dẫn thiếu trường, so sánh JSON và chuyển sang SQL phụ thuộc DBMS/hàm được sử dụng.

### Khác biệt giữa các hệ quản trị

Hầu hết hệ quan hệ phổ biến như **PostgreSQL, MySQL và SQL Server** phân biệt chuỗi rỗng với `NULL` trong các cột văn bản thông thường. Tuy nhiên, **Oracle Database thường xem chuỗi ký tự độ dài 0 như `NULL`** trong các kiểu chuỗi ký tự liên quan. Vì thế, `WHERE nickname = ''` hoặc cách chuẩn hóa đầu vào cần được kiểm tra theo DBMS thực tế.

Khi kết nối dịch vụ hoặc nhập dữ liệu từ CSV, API, bảng tính hay kho dữ liệu, cần xác định rõ:

1. Trường **vắng mặt** có nghĩa gì?
2. Trường được truyền **`null` tường minh** có nghĩa gì?
3. Chuỗi rỗng và chuỗi chỉ chứa khoảng trắng có được chấp nhận không?
4. Số 0 có mang nghĩa “đã đo được 0” hay là giá trị khởi tạo?
5. Khi tổng hợp, có được thay `NULL` bằng 0 hay phải báo “chưa có dữ liệu”?

Nếu các nguồn dùng quy ước khác nhau, phải **chuẩn hóa có chủ đích** trước khi tính toán. Một báo cáo doanh thu hoặc tỷ lệ hoàn thành có thể sai nghiêm trọng nếu coi mọi “trống” đều bằng 0.

## 11. Các nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “`NULL` nghĩa là số 0.” | `NULL` là vắng mặt giá trị; 0 là giá trị số đã biết. |
| “`NULL` là chuỗi rỗng.” | Trong nhiều DBMS, `NULL` và `''` khác nhau; cần kiểm tra đặc tính của DBMS sử dụng. |
| “Muốn tìm `NULL` thì dùng `= NULL`.” | Dùng `IS NULL`. So sánh thông thường với `NULL` thường cho UNKNOWN. |
| “`NULL = NULL` là TRUE vì đều không có dữ liệu.” | Kết quả của `NULL = NULL` là UNKNOWN; dùng phép so sánh null-safe khi thực sự cần. |
| “`WHERE NOT (nickname = '')` sẽ lấy cả nickname `NULL`.” | `NOT UNKNOWN` vẫn UNKNOWN; các hàng đó không qua `WHERE`. |
| “`COUNT(column)` đếm mọi hàng.” | Nó bỏ qua các giá trị `NULL`; `COUNT(*)` mới đếm mọi hàng. |
| “`AVG(score)` tính các điểm chưa chấm như 0.” | `AVG` bỏ `NULL`, nhưng **giữ điểm 0 đã có thật**. |
| “`DEFAULT 0` biến `NULL` tường minh thành 0.” | Khi `INSERT` ghi `NULL` tường minh, `DEFAULT` không tự áp dụng; `NOT NULL` có thể từ chối. |
| “`CHECK (x >= 0)` cũng cấm `NULL`.” | Trong PostgreSQL, điều kiện UNKNOWN của `CHECK` được chấp nhận; cần thêm `NOT NULL`. |
| “Chưa được gán là một kiểu dữ liệu SQL.” | Đây là trạng thái nghiệp vụ; có thể cần một trường trạng thái riêng. |
| “Thiếu trường JSON luôn giống SQL `NULL`.” | Ánh xạ phụ thuộc mô hình dữ liệu, DBMS và thao tác đọc/ghi. |

## 12. Tự kiểm tra

**Câu 1.** Điểm `0` khác điểm `NULL` thế nào nếu bài kiểm tra có thể chưa chấm?

**Câu 2.** Với dữ liệu mẫu ban đầu, `WHERE nickname IS NULL` trả về ai? `WHERE nickname = ''` trả về ai?

**Câu 3.** Vì sao `WHERE score = NULL` không chọn được các hàng `HV01` và `HV02`?

**Câu 4.** Với bốn hàng mẫu, `COUNT(*)`, `COUNT(nickname)` và `COUNT(score)` lần lượt bằng bao nhiêu?

**Câu 5.** Điểm trung bình của `HV03` (0) và `HV04` (85) là bao nhiêu? Có được chia cho cả bốn học viên không?

**Câu 6.** Tại sao `COALESCE(score, 0)` có thể gây hiểu lầm khi hiển thị điểm?

**Câu 7.** Nếu chỉ `INSERT INTO learner_assessments (learner_id) VALUES ('HV05')`, các cột `points`, `grading_status` và `score` nhận giá trị gì theo DDL?

**Câu 8.** Vì sao lệnh `INSERT` ghi `points = NULL` bị từ chối dù `points` có `DEFAULT 0`?

**Câu 9.** Câu `CHECK (quantity >= 0)` đã bảo đảm `quantity` không bị `NULL` chưa? Cần thêm điều gì nếu `quantity` bắt buộc có giá trị?

**Câu 10.** Ứng dụng có ba trạng thái “chưa giao bài”, “đã giao chưa chấm” và “đã chấm 0 điểm”. Có nên chỉ lưu một cột `score` rồi quy ước mọi trường hợp không có điểm đều là 0 không?

**Câu 11.** Một tài liệu JSON không có thuộc tính `nickname` và một tài liệu có `"nickname": null` có nhất thiết tương đương ở mọi DBMS không?

### Đáp án gợi ý

1. `0` là **điểm đã biết**; `NULL` nghĩa là chưa có giá trị điểm được lưu. Cần trạng thái để biết là chưa chấm, chưa giao hay lý do khác.
2. `IS NULL` trả **HV01**; `= ''` trả **HV02**.
3. So sánh `= NULL` cho UNKNOWN, còn `WHERE` chỉ giữ TRUE. Phải dùng `IS NULL`.
4. Lần lượt **4, 3, 2**. Chuỗi rỗng `''` vẫn được `COUNT(nickname)` đếm.
5. `(0 + 85)/2 = 42,5`. **Không** chia cho 4 vì hai học viên còn lại chưa có điểm.
6. Vì nó biến điểm chưa biết thành 0 khi hiển thị, dễ bị hiểu là “đã chấm và 0 điểm”.
7. `points = 0`; `grading_status = 'NOT_ASSIGNED'`; `score = NULL` theo `DEFAULT` và tính nullable.
8. `DEFAULT` chỉ áp dụng khi dùng mặc định hoặc bỏ qua cột; `NULL` tường minh vi phạm `NOT NULL`.
9. **Chưa.** Trong PostgreSQL, `CHECK` cho phép UNKNOWN; cần `NOT NULL` nếu bắt buộc có giá trị.
10. **Không nên.** Cần phân biệt các trạng thái nghiệp vụ bằng cột/trạng thái phù hợp; dùng 0 sẽ làm sai kết quả học tập.
11. **Không.** Thiếu trường và có trường mang JSON `null` là hai biểu diễn khác nhau; cách ánh xạ sang SQL phụ thuộc DBMS và truy vấn.

## Ghi nhớ

- **`NULL` là vắng mặt giá trị**, `''` là chuỗi rỗng, **`0` là số không**, còn **“chưa được gán” là trạng thái nghiệp vụ**.
- So sánh với `NULL` bằng `=` hoặc `<>` thường tạo **UNKNOWN**; dùng `IS NULL` và `IS NOT NULL` để kiểm tra.
- `WHERE` chỉ giữ hàng có điều kiện **TRUE**; `COUNT(column)`, `SUM` và `AVG` xử lý `NULL` khác với số 0 hoặc chuỗi rỗng.
- **`DEFAULT`**, **`NOT NULL`** và **`CHECK`** đảm nhận các vai trò khác nhau. Bỏ qua cột, truyền `NULL` tường minh và ghi số 0 là các hành động khác nhau.
- Khi nhiều trạng thái nghiệp vụ cùng dẫn đến điểm `NULL`, hãy dùng **trường trạng thái và ràng buộc nhất quán** thay vì suy nghĩa từ `NULL`.
- Định nghĩa rõ **dữ liệu chưa biết, vắng mặt, chưa xử lý và đã có giá trị** giúp tránh lỗi truy vấn, tính toán, báo cáo và tích hợp hệ thống.
