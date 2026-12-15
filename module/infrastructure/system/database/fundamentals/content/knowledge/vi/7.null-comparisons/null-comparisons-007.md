# NULL trong hàm tổng hợp và cách đếm hàng

## 1. Vì sao đếm hàng và tính tổng dễ sai khi có NULL?

Một nền tảng học tập muốn biết:

> “Mỗi khóa học có bao nhiêu lượt nộp bài, bao nhiêu lượt đã có điểm, điểm trung bình là bao nhiêu và khóa nào chưa nhận bài?”

Nếu cột điểm của một bài chưa chấm chứa `NULL`, các câu hỏi trên **không thể** trả lời bằng cách dùng cùng một biểu thức `COUNT` cho mọi chỉ số. Đặc biệt, cần phân biệt **một hàng dữ liệu có tồn tại hay không**, **một giá trị có khác NULL hay không**, và **giá trị số 0 có phải là một điểm hợp lệ hay không**.

Trong chương **NULL và phép so sánh** của học phần **DATABASE_FUNDAMENTALS**, bài này tập trung vào hành vi của `NULL` khi dùng các hàm tổng hợp và khi đếm hàng trong SQL. Những quy tắc này là nền tảng để viết báo cáo, kiểm tra dữ liệu thiếu, kết hợp bảng bằng `JOIN` và xử lý thông tin nghiệp vụ chính xác.

Sau bài học, người học có thể:

- Phân biệt `COUNT(*)`, `COUNT(cột)`, `COUNT(biểu_thức)` và `COUNT(DISTINCT cột)`.
- Giải thích `SUM`, `AVG`, `MIN`, `MAX` xử lý các giá trị `NULL` như thế nào.
- Nhận ra sự khác biệt giữa **tập dữ liệu rỗng**, **nhóm chỉ có NULL**, **nhóm có giá trị 0**.
- Dùng `GROUP BY`, `HAVING`, `FILTER`, `CASE` và `COALESCE` theo đúng ý nghĩa nghiệp vụ.
- Tránh lỗi đếm sai khi `LEFT JOIN` tạo ra hàng không khớp, hoặc khi `JOIN` nhân bản các hàng của phía một.
- Chọn mẫu truy vấn phù hợp cho số lượt nộp, số bài đã chấm, điểm trung bình và tỷ lệ hoàn thành.

Các ví dụ dùng **PostgreSQL**. Hầu hết nguyên lý về `COUNT` và hàm tổng hợp là hành vi SQL phổ biến, nhưng cú pháp như `FILTER (WHERE ...)`, `NULLS LAST`, ép kiểu và toán tử xử lý NULL có thể khác giữa các DBMS.

## 2. NULL là gì — và không phải là gì?

`NULL` là một ký hiệu SQL diễn đạt **giá trị không có sẵn/không xác định** theo mô hình dữ liệu. Tùy ngữ cảnh nghiệp vụ, điều đó có thể nghĩa là chưa biết, chưa được cung cấp hoặc không áp dụng. Các ý nghĩa này cần được **quy định bằng thiết kế dữ liệu**; chỉ nhìn thấy `NULL` chưa thể biết nguyên nhân.

| Giá trị | Có thể có nghĩa trong bảng điểm | Có giống nhau không? |
| --- | --- | --- |
| `score = 0` | Bài đã chấm và đạt 0 điểm | **Không giống NULL:** số 0 là giá trị đã biết |
| `score = 80` | Bài đã chấm và đạt 80 điểm | Giá trị số đã biết |
| `score IS NULL` | Bài chưa có điểm | Chưa thể dùng như điểm 0 nếu nghiệp vụ không quy định vậy |
| Không có hàng `submissions` | Chưa có lượt nộp nào | **Khác với một hàng đã nộp có điểm NULL** |
| `score = ''` | Chuỗi rỗng, chỉ phù hợp cột văn bản | Không phải NULL và không phải điểm số |

Với cột số nguyên `score`, lưu `NULL` cho “chưa chấm” và `0` cho “đã chấm nhưng không đạt điểm nào” giúp báo cáo phân biệt đúng hai tình huống.

### 2.1. NULL và logic ba giá trị

Nhiều phép so sánh trong SQL có ba kết quả: **TRUE**, **FALSE** hoặc **UNKNOWN**.

```sql
SELECT
    (NULL = 0)   AS a,
    (NULL <> 0)  AS b,
    (NULL = NULL) AS c;
-- Cả ba biểu thức đều cho UNKNOWN
-- (thường hiển thị bằng giá trị NULL ở kết quả).
```

Dù hai vế đều là `NULL`, phép `=` thông thường **không cho TRUE**. Để kiểm tra giá trị thiếu, dùng:

```sql
SELECT
    NULL IS NULL     AS is_missing,     -- TRUE
    0 IS NULL        AS zero_missing,   -- FALSE
    0 IS NOT NULL    AS zero_present;   -- TRUE
```

Trong mệnh đề `WHERE`, chỉ hàng có điều kiện **TRUE** được giữ lại; hàng có kết quả `FALSE` hoặc `UNKNOWN` bị loại. Quy tắc này có ảnh hưởng lớn khi lọc trước lúc tổng hợp.

### 2.2. Hai điều cần nhớ trước khi học hàm tổng hợp

1. **NULL không bằng số 0.** Số 0 phải được tính trong phép `COUNT(score)` và `AVG(score)` nếu nó là một điểm hợp lệ.
2. **Hàng có NULL vẫn là một hàng.** `COUNT(*)` đếm nó; `COUNT(score)` không đếm nếu chính biểu thức `score` là `NULL`.

## 3. Bộ dữ liệu dùng xuyên suốt bài

Ta sẽ sử dụng một hệ thống quản lý khóa học, người học và lượt nộp bài. Mỗi lượt nộp có trạng thái `GRADED` (đã chấm) hoặc `PENDING` (đang chờ chấm).

### 3.1. Tạo bảng và ràng buộc dữ liệu

```sql
CREATE TABLE courses (
    course_id   INTEGER PRIMARY KEY,
    course_name TEXT NOT NULL
);

CREATE TABLE learners (
    learner_id INTEGER PRIMARY KEY,
    full_name  TEXT NOT NULL
);

CREATE TABLE submissions (
    submission_id INTEGER PRIMARY KEY,
    course_id     INTEGER NOT NULL
                  REFERENCES courses(course_id),
    learner_id    INTEGER NOT NULL
                  REFERENCES learners(learner_id),
    status        TEXT NOT NULL
                  CHECK (status IN ('GRADED', 'PENDING')),
    score         INTEGER
                  CHECK (score BETWEEN 0 AND 100),
    CONSTRAINT score_matches_status
      CHECK (
        (status = 'GRADED' AND score IS NOT NULL)
        OR
        (status = 'PENDING' AND score IS NULL)
      )
);
```

Ý nghĩa của thiết kế:

- Khóa chính `submission_id` định danh từng lượt nộp.
- Khóa ngoại `course_id` và `learner_id` đảm bảo lượt nộp liên kết đến khóa học và người học tồn tại.
- `score` **được phép NULL** vì bài đang chờ chấm chưa có điểm.
- Điểm `0` là hợp lệ, vì miền giá trị đã cho phép từ 0 đến 100.
- Ràng buộc `score_matches_status` quy định trong **ví dụ này**: bài `GRADED` bắt buộc có điểm; bài `PENDING` chưa có điểm.

**Chú ý:** trong SQL, `CHECK` thông thường chỉ từ chối biểu thức là `FALSE`; kết quả `UNKNOWN` không tự bị từ chối. Vì thế khi cần một trường bắt buộc, hãy khai báo `NOT NULL` hoặc điều kiện kiểm tra `IS NOT NULL` rõ ràng. Ở ví dụ trên, `status NOT NULL` và `IS NULL/IS NOT NULL` khiến quy tắc trạng thái có thể được đánh giá một cách xác định.

### 3.2. Thêm dữ liệu minh họa

```sql
INSERT INTO courses (course_id, course_name) VALUES
    (101, 'SQL cơ bản'),
    (102, 'Mô hình quan hệ'),
    (103, 'Cơ sở dữ liệu NoSQL');

INSERT INTO learners (learner_id, full_name) VALUES
    (1, 'An'),
    (2, 'Bình'),
    (3, 'Chi'),
    (4, 'Dũng');

INSERT INTO submissions
    (submission_id, course_id, learner_id, status, score)
VALUES
    (1, 101, 1, 'GRADED',  90),
    (2, 101, 2, 'PENDING', NULL),
    (3, 101, 3, 'GRADED',   0),
    (4, 102, 1, 'GRADED',  80),
    (5, 102, 4, 'PENDING', NULL);
```

Bảng `submissions` sau khi chèn:

| submission_id | course_id | learner_id | status | score |
| ---: | ---: | ---: | --- | ---: |
| 1 | 101 | 1 | GRADED | 90 |
| 2 | 101 | 2 | PENDING | NULL |
| 3 | 101 | 3 | GRADED | 0 |
| 4 | 102 | 1 | GRADED | 80 |
| 5 | 102 | 4 | PENDING | NULL |

Ta có **ba trường hợp quan trọng**:

- Khóa 101 có ba lượt nộp: hai bài có điểm (90 và **0**), một bài chưa chấm (`NULL`).
- Khóa 102 có hai lượt nộp: một điểm 80, một `NULL`.
- Khóa 103 **chưa có lượt nộp nào**; không tồn tại hàng `submissions` với `course_id = 103`.

Sự khác nhau giữa “có hàng nhưng điểm NULL” và “không có hàng” sẽ đặc biệt quan trọng với `COUNT` và `LEFT JOIN`.

## 4. COUNT(*) — đếm hàng, kể cả hàng có NULL

`COUNT(*)` đếm **số hàng đầu vào của phép tổng hợp**. Dấu `*` không có nghĩa là lấy một cột cụ thể; nó nói rằng việc đếm **không phụ thuộc giá trị NULL trong bất cứ cột nào**.

```sql
SELECT COUNT(*) AS total_submissions
FROM submissions;
-- 5
```

Hai hàng có `score IS NULL` vẫn được tính, vì chúng là hai lượt nộp tồn tại trong bảng.

Đếm hàng theo từng khóa học:

```sql
SELECT
    course_id,
    COUNT(*) AS submission_count
FROM submissions
GROUP BY course_id
ORDER BY course_id;
```

| course_id | submission_count |
| ---: | ---: |
| 101 | 3 |
| 102 | 2 |

**Tại sao không thấy khóa 103?** Vì bảng `submissions` không có hàng nào mang `course_id = 103`. `GROUP BY` trên bảng này chỉ tạo nhóm cho các mã khóa **xuất hiện trong dữ liệu đầu vào**; muốn liệt kê cả khóa chưa có bài, phải bắt đầu từ `courses` rồi `LEFT JOIN`.

### 4.1. COUNT(*) vẫn phụ thuộc WHERE

```sql
SELECT COUNT(*) AS graded_submissions
FROM submissions
WHERE status = 'GRADED';
-- 3
```

`COUNT(*)` đếm mọi hàng **sau khi bộ lọc `WHERE` đã được áp dụng**. Nó không tự đếm tất cả các hàng trong bảng nếu truy vấn đã loại bớt dữ liệu.

```sql
SELECT COUNT(*) AS has_no_score
FROM submissions
WHERE score IS NULL;
-- 2
```

Hai ví dụ trên thể hiện hai chỉ số khác nhau: số lượt đã chấm và số lượt chưa có điểm.

## 5. COUNT(cột) — đếm những giá trị không NULL

`COUNT(biểu_thức)` đếm số hàng mà **kết quả của biểu thức khác NULL**. Nếu dùng tên cột, nó đếm số giá trị không NULL của cột đó.

```sql
SELECT
    COUNT(*)          AS all_rows,
    COUNT(score)      AS scored_rows,
    COUNT(course_id)  AS rows_with_course_id
FROM submissions;
```

| all_rows | scored_rows | rows_with_course_id |
| ---: | ---: | ---: |
| 5 | 3 | 5 |

Giải thích:

- `COUNT(*) = 5` vì có năm hàng.
- `COUNT(score) = 3` vì ba hàng có điểm 90, 0 và 80; hai `NULL` không được đếm.
- `COUNT(course_id) = 5` vì cột `course_id` được khai báo `NOT NULL`.

**Điểm 0 vẫn được COUNT(score) đếm.** Nếu nhầm số 0 với “chưa có dữ liệu”, kết quả có thể sai: khóa 101 có **2** bài đã chấm, không phải 1.

Đếm cả hàng và điểm theo khóa:

```sql
SELECT
    course_id,
    COUNT(*) AS all_submissions,
    COUNT(score) AS graded_with_score,
    COUNT(*) - COUNT(score) AS missing_score_count
FROM submissions
GROUP BY course_id
ORDER BY course_id;
```

| course_id | all_submissions | graded_with_score | missing_score_count |
| ---: | ---: | ---: | ---: |
| 101 | 3 | 2 | 1 |
| 102 | 2 | 1 | 1 |

Với dữ liệu mẫu, do ràng buộc đã gắn `GRADED` với điểm không NULL, `COUNT(score)` cũng là số bài đã chấm. Trong cơ sở dữ liệu thực tế, nếu có trạng thái khác hoặc cho phép điểm NULL ở bài đã chấm, **`COUNT(score)` chỉ đo việc có giá trị điểm**, không tự chứng minh trạng thái nghiệp vụ.

### 5.1. COUNT(biểu thức), COUNT(1) và COUNT(*)

```sql
SELECT
    COUNT(*)           AS count_all,
    COUNT(1)           AS count_constant,
    COUNT(score + 10)  AS count_expression
FROM submissions;
```

- `COUNT(*)` và `COUNT(1)` cùng trả về 5 ở truy vấn này, vì hằng số `1` không bao giờ NULL.
- `COUNT(score + 10)` trả về 3, vì phép cộng với `NULL` cho `NULL`, và chỉ ba hàng có điểm.
- `COUNT(NULL)` trả về 0 trên tập dữ liệu này vì biểu thức luôn NULL.

`COUNT(*)` là cách viết dễ hiểu nhất khi mục tiêu là **đếm hàng**. Dùng `COUNT(1)` không tự bảo đảm truy vấn nhanh hơn; DBMS tối ưu hóa tùy hệ thống và kế hoạch thực thi.

## 6. COUNT(DISTINCT ...) — đếm các giá trị khác nhau, không kể NULL

`DISTINCT` trong `COUNT(DISTINCT biểu_thức)` loại các giá trị trùng nhau **và** không đếm `NULL`.

Ví dụ:

```sql
SELECT
    COUNT(*) AS submission_rows,
    COUNT(learner_id) AS learner_id_occurrences,
    COUNT(DISTINCT learner_id) AS distinct_learners,
    COUNT(DISTINCT score) AS distinct_non_null_scores
FROM submissions;
```

| submission_rows | learner_id_occurrences | distinct_learners | distinct_non_null_scores |
| ---: | ---: | ---: | ---: |
| 5 | 5 | 4 | 3 |

Vì người học **An** nộp ở hai khóa, `learner_id = 1` xuất hiện hai lần nhưng chỉ tính một người trong `COUNT(DISTINCT learner_id)`. Các điểm không NULL khác nhau là 90, 0 và 80, nên có ba giá trị điểm khác nhau.

Một phép đếm khác: có bao nhiêu **người đã có ít nhất một điểm**?

```sql
SELECT COUNT(DISTINCT learner_id) AS learners_with_scores
FROM submissions
WHERE score IS NOT NULL;
-- 2: An và Chi
```

Trong mẫu, An có hai bài được chấm, Chi có một bài, còn Bình và Dũng chưa có điểm. Chỉ số này khác với **số lượt đã có điểm = 3**.

**Lưu ý về cú pháp nhiều cột:** cách viết `COUNT(DISTINCT a, b)` hoặc `COUNT(DISTINCT (a, b))` và cách xử lý cặp giá trị chứa NULL có khác biệt giữa các DBMS. Khi cần đếm **cặp khóa** duy nhất, hãy xét ràng buộc và hành vi của DBMS cụ thể hoặc dùng một truy vấn con `SELECT DISTINCT a, b` rồi `COUNT(*)`, thay vì đoán cú pháp nào cũng tương đương.

## 7. SUM, AVG, MIN, MAX bỏ qua NULL như thế nào?

Với các hàm tổng hợp thông dụng `SUM`, `AVG`, `MIN`, `MAX`, các giá trị **NULL của biểu thức đầu vào được bỏ qua**.

```sql
SELECT
    course_id,
    COUNT(*)    AS attempts,
    COUNT(score) AS graded_count,
    SUM(score)  AS total_points,
    AVG(score)  AS mean_score,
    MIN(score)  AS min_score,
    MAX(score)  AS max_score
FROM submissions
GROUP BY course_id
ORDER BY course_id;
```

| course_id | attempts | graded_count | total_points | mean_score | min_score | max_score |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 101 | 3 | 2 | 90 | 45 | 0 | 90 |
| 102 | 2 | 1 | 80 | 80 | 80 | 80 |

Với khóa **101**:

- `SUM(score) = 90 + 0 = 90`, vì hàng có `NULL` không được cộng.
- `AVG(score) = (90 + 0) / 2 = 45`, vì có **hai** giá trị điểm khác NULL.
- `MIN(score) = 0` và `MAX(score) = 90`; giá trị NULL không thay thế cực trị.
- `COUNT(*) = 3`, trong khi `COUNT(score) = 2`.

Hành vi này có thể được minh họa bằng công thức khái niệm:

\[
\operatorname{AVG}(x)
=
\frac{\operatorname{SUM}(x)}{\operatorname{COUNT}(x)}
\]

Áp dụng khi có **ít nhất một giá trị không NULL**. Nếu không có giá trị như vậy, `COUNT(x) = 0`, `AVG(x)` trả về `NULL`; không tự thực hiện phép chia cho 0.

### 7.1. AVG(score) khác với AVG(COALESCE(score, 0))

`COALESCE` lấy đối số đầu tiên khác NULL. Do đó:

```sql
SELECT
    course_id,
    AVG(score) AS avg_existing_scores,
    AVG(COALESCE(score, 0)) AS avg_missing_as_zero
FROM submissions
GROUP BY course_id
ORDER BY course_id;
```

| course_id | avg_existing_scores | avg_missing_as_zero |
| ---: | ---: | ---: |
| 101 | 45 | 30 |
| 102 | 80 | 40 |

Ở khóa 101, biểu thức thứ hai đưa bài **chưa chấm** vào mẫu số như một điểm 0: `(90 + 0 + 0) / 3 = 30`. Nếu chính sách trường học **không** coi bài đang chờ chấm là 0, thì sử dụng `AVG(COALESCE(score, 0))` sẽ cho báo cáo sai ý nghĩa.

Đặc biệt, một điểm **0 đã chấm** vẫn được tính trong cả hai biểu thức. `COALESCE` chỉ thay `NULL`, không thay số 0.

**Nguyên tắc:** Hãy quyết định **NULL có biểu thị “chưa có điểm” hay “bị tính là 0”** trước khi chọn công thức SQL. Việc thay NULL bằng 0 là một **quy tắc nghiệp vụ**, không phải thao tác kỹ thuật luôn nên làm.

### 7.2. SUM không tự thay toàn bộ kết quả rỗng thành 0

Với nhóm có ít nhất một điểm, `SUM(score)` cộng các giá trị được biết. Nhưng khi **không có giá trị không NULL nào**, `SUM` trả về **NULL** — khác với `COUNT` trả về 0.

Ví dụ:

```sql
SELECT
    COUNT(*)     AS rows_found,
    COUNT(score) AS scored_rows,
    SUM(score)   AS total_score,
    AVG(score)   AS mean_score,
    MIN(score)   AS lowest,
    MAX(score)   AS highest
FROM submissions
WHERE status = 'PENDING';
```

| rows_found | scored_rows | total_score | mean_score | lowest | highest |
| ---: | ---: | --- | --- | --- | --- |
| 2 | 0 | NULL | NULL | NULL | NULL |

Truy vấn có **hai hàng**, nhưng cả hai đều có `score = NULL`. Các phép tổng hợp không phải `COUNT` không có giá trị điểm nào để kết hợp.

## 8. Tập rỗng, chỉ toàn NULL và có giá trị 0

Ba tình huống này trông gần giống trên giao diện nhưng **khác nhau về dữ liệu**.

### 8.1. Tình huống A — không có hàng nào

Khóa 103 chưa có lượt nộp:

```sql
SELECT
    COUNT(*) AS row_count,
    COUNT(score) AS scored_count,
    SUM(score) AS total_score,
    AVG(score) AS average_score
FROM submissions
WHERE course_id = 103;
```

| row_count | scored_count | total_score | average_score |
| ---: | ---: | --- | --- |
| 0 | 0 | NULL | NULL |

Với truy vấn chỉ chứa các hàm tổng hợp và **không có `GROUP BY`**, SQL trả về **một hàng tổng hợp** ngay cả khi tập đầu vào rỗng.

### 8.2. Tình huống B — có hàng, nhưng toàn bộ điểm NULL

```sql
SELECT
    COUNT(*) AS row_count,
    COUNT(score) AS scored_count,
    SUM(score) AS total_score,
    AVG(score) AS average_score
FROM submissions
WHERE status = 'PENDING';
```

| row_count | scored_count | total_score | average_score |
| ---: | ---: | --- | --- |
| 2 | 0 | NULL | NULL |

Đây là **hai lượt nộp chưa có điểm**, không phải “chưa có lượt nộp”.

### 8.3. Tình huống C — có điểm 0 thực sự

```sql
SELECT
    COUNT(*) AS row_count,
    COUNT(score) AS scored_count,
    SUM(score) AS total_score,
    AVG(score) AS average_score
FROM submissions
WHERE submission_id = 3;
```

| row_count | scored_count | total_score | average_score |
| ---: | ---: | ---: | ---: |
| 1 | 1 | 0 | 0 |

Từ ba ví dụ, ta có thể xây quy tắc hiển thị:

| Điều kiện dữ liệu | Diễn giải gợi ý |
| --- | --- |
| `COUNT(*) = 0` | Chưa có lượt nộp |
| `COUNT(*) > 0 AND COUNT(score) = 0` | Đã có lượt nộp nhưng chưa có điểm |
| `COUNT(score) > 0 AND SUM(score) = 0` | Có điểm, tổng điểm bằng 0 |
| `COUNT(score) > 0 AND SUM(score) > 0` | Có điểm với tổng dương |

**Không nên chỉ dựa vào `COALESCE(SUM(score), 0)` để phân biệt các trạng thái này**, vì cả “không có điểm” và “có điểm 0” đều có thể hiển thị 0.

### 8.4. Không có nhóm khi GROUP BY trên đầu vào rỗng

So sánh:

```sql
-- Có một hàng tổng hợp: 0.
SELECT COUNT(*) FROM submissions WHERE course_id = 103;

-- Không có hàng kết quả: không có nhóm course_id = 103.
SELECT course_id, COUNT(*)
FROM submissions
WHERE course_id = 103
GROUP BY course_id;
```

Truy vấn thứ nhất không có `GROUP BY` nên toàn bộ đầu vào, kể cả đầu vào rỗng, được xem là một nhóm tổng hợp. Truy vấn thứ hai cần có giá trị `course_id` để hình thành nhóm; khi không có hàng, **không có nhóm nào** được trả về.

Sự khác nhau này quan trọng khi API mong đợi luôn có một hàng kết quả.

## 9. GROUP BY với NULL: một nhóm cho các giá trị thiếu

Trong các hàm so sánh thông thường, `NULL = NULL` cho `UNKNOWN`. Nhưng khi **gom nhóm**, các hàng có cùng biểu thức nhóm `NULL` được đưa vào **một nhóm NULL**.

```sql
SELECT
    score,
    COUNT(*) AS submission_count
FROM submissions
GROUP BY score
ORDER BY score NULLS LAST;
```

| score | submission_count |
| ---: | ---: |
| 0 | 1 |
| 80 | 1 |
| 90 | 1 |
| NULL | 2 |

Hai hàng có điểm `NULL` xuất hiện **chung một nhóm** dù phép `NULL = NULL` trong `WHERE` không phải TRUE. Đây là **quy tắc nhóm**, không có nghĩa hai giá trị NULL tự trở thành hai giá trị số hoặc đã biết.

### 9.1. Nhóm NULL có ý nghĩa gì?

Giả sử một bảng có cột `department_id` cho phép NULL và cần thống kê số nhân viên theo phòng:

```sql
SELECT department_id, COUNT(*) AS employee_count
FROM employees
GROUP BY department_id;
```

Nếu tồn tại các hàng có `department_id IS NULL`, chúng được gom vào một nhóm NULL. Nhóm này có thể nghĩa là “chưa được gán phòng”; nếu dữ liệu NULL có nhiều nguyên nhân khác nhau thì không thể khẳng định tất cả là một phòng ban thực sự.

*Đây là ví dụ cú pháp độc lập; bảng `employees` không nằm trong bộ dữ liệu `courses`/`submissions` đã tạo ở trên.*

### 9.2. HAVING lọc nhóm sau khi tổng hợp

`WHERE` lọc **hàng** trước tổng hợp; `HAVING` lọc **nhóm** dựa trên chỉ số tổng hợp.

Ví dụ tìm các khóa có ít nhất hai lượt nộp **đã có điểm**:

```sql
SELECT
    course_id,
    COUNT(score) AS graded_count
FROM submissions
GROUP BY course_id
HAVING COUNT(score) >= 2
ORDER BY course_id;
-- Chỉ có course_id = 101, graded_count = 2.
```

Nếu dùng `HAVING COUNT(*) >= 2`, khóa 102 cũng xuất hiện vì có hai lượt nộp, dù chỉ một bài đã chấm.

## 10. LEFT JOIN: bẫy đếm hàng không khớp

Một yêu cầu thường gặp là **hiển thị cả khóa học chưa có lượt nộp**. Với `LEFT JOIN` từ `courses` sang `submissions`:

```sql
SELECT
    c.course_id,
    c.course_name,
    s.submission_id,
    s.score
FROM courses AS c
LEFT JOIN submissions AS s
    ON s.course_id = c.course_id
ORDER BY c.course_id, s.submission_id;
```

Kết quả về mặt khái niệm:

| course_id | course_name | submission_id | score |
| ---: | --- | ---: | ---: |
| 101 | SQL cơ bản | 1 | 90 |
| 101 | SQL cơ bản | 2 | NULL |
| 101 | SQL cơ bản | 3 | 0 |
| 102 | Mô hình quan hệ | 4 | 80 |
| 102 | Mô hình quan hệ | 5 | NULL |
| 103 | Cơ sở dữ liệu NoSQL | NULL | NULL |

**Dòng cuối rất quan trọng:** khóa 103 không có lượt nộp, nhưng `LEFT JOIN` vẫn giữ một hàng từ phía `courses` và thêm các cột `submissions` dưới dạng NULL. Đây là **hàng được tạo ra do JOIN**, không phải một lượt nộp thực tế.

### 10.1. Vì sao COUNT(*) cho khóa chưa có bài là 1?

```sql
SELECT
    c.course_id,
    COUNT(*) AS rows_after_left_join,
    COUNT(s.submission_id) AS actual_submissions,
    COUNT(s.score) AS submissions_with_score
FROM courses AS c
LEFT JOIN submissions AS s
    ON s.course_id = c.course_id
GROUP BY c.course_id
ORDER BY c.course_id;
```

| course_id | rows_after_left_join | actual_submissions | submissions_with_score |
| ---: | ---: | ---: | ---: |
| 101 | 3 | 3 | 2 |
| 102 | 2 | 2 | 1 |
| 103 | 1 | 0 | 0 |

- `COUNT(*)` đếm một hàng do `LEFT JOIN` giữ lại cho khóa 103.
- `COUNT(s.submission_id)` trả 0 vì cột PK của bảng bên phải **NULL** trên hàng không khớp.
- `COUNT(s.score)` trả 0 vì không có giá trị điểm.

**Quy tắc thực hành:** Khi đếm số bản ghi **thực sự tồn tại ở bảng bên phải** của `LEFT JOIN`, dùng `COUNT(right_table.primary_key)` hoặc một cột phía phải **bắt buộc NOT NULL**. Tránh dùng `COUNT(*)` cho mục tiêu đó.

Cũng không dùng `COUNT(s.score)` để đếm tất cả lượt nộp, bởi hai bài đang chờ chấm có `score NULL`. Nên đặt tên chỉ số rõ ràng, ví dụ `submission_count` và `scored_submission_count`.

### 10.2. Một báo cáo đầy đủ cho mọi khóa học

```sql
SELECT
    c.course_id,
    c.course_name,
    COUNT(s.submission_id) AS submission_count,
    COUNT(s.score) AS scored_submission_count,
    SUM(s.score) AS score_sum,
    AVG(s.score) AS score_avg
FROM courses AS c
LEFT JOIN submissions AS s
    ON s.course_id = c.course_id
GROUP BY c.course_id, c.course_name
ORDER BY c.course_id;
```

| course_id | submission_count | scored_submission_count | score_sum | score_avg |
| ---: | ---: | ---: | ---: | ---: |
| 101 | 3 | 2 | 90 | 45 |
| 102 | 2 | 1 | 80 | 80 |
| 103 | 0 | 0 | NULL | NULL |

Truy vấn giữ được khóa 103. Đây là một mẫu cơ bản khi thiết kế báo cáo có cả đối tượng **chưa phát sinh sự kiện con**.

### 10.3. Đặt điều kiện vào ON hay WHERE?

Giả sử muốn đếm **các lượt đã chấm** theo mọi khóa học. Truy vấn sau dễ bỏ mất khóa 103:

```sql
-- Khóa 103 bị loại khỏi kết quả.
SELECT
    c.course_id,
    COUNT(s.submission_id) AS graded_count
FROM courses AS c
LEFT JOIN submissions AS s
    ON s.course_id = c.course_id
WHERE s.status = 'GRADED'
GROUP BY c.course_id
ORDER BY c.course_id;
```

Hàng không khớp của khóa 103 có `s.status NULL`; điều kiện `s.status = 'GRADED'` cho `UNKNOWN` và bị `WHERE` loại.

Nếu muốn giữ cả khóa chưa có lượt đã chấm, đặt điều kiện ở `ON`:

```sql
SELECT
    c.course_id,
    COUNT(s.submission_id) AS graded_count
FROM courses AS c
LEFT JOIN submissions AS s
    ON s.course_id = c.course_id
   AND s.status = 'GRADED'
GROUP BY c.course_id
ORDER BY c.course_id;
```

| course_id | graded_count |
| ---: | ---: |
| 101 | 2 |
| 102 | 1 |
| 103 | 0 |

Không phải mọi điều kiện đều phải đặt trong `ON`. Vấn đề là **hiểu sự khác nhau giữa lọc bản ghi dùng để ghép** và **lọc hàng kết quả sau khi ghép**.

## 11. Đếm có điều kiện: FILTER và CASE

Nhiều báo cáo cần đếm **trên cùng một tập hàng** theo các điều kiện khác nhau: bao nhiêu bài đã chấm, bao nhiêu bài chờ và bao nhiêu bài có điểm 0.

### 11.1. FILTER (WHERE ...) trong PostgreSQL

```sql
SELECT
    course_id,
    COUNT(*) AS total_submissions,
    COUNT(*) FILTER (WHERE status = 'GRADED') AS graded_count,
    COUNT(*) FILTER (WHERE status = 'PENDING') AS pending_count,
    COUNT(*) FILTER (WHERE score = 0) AS zero_score_count
FROM submissions
GROUP BY course_id
ORDER BY course_id;
```

| course_id | total_submissions | graded_count | pending_count | zero_score_count |
| ---: | ---: | ---: | ---: | ---: |
| 101 | 3 | 2 | 1 | 1 |
| 102 | 2 | 1 | 1 | 0 |

`FILTER` áp dụng bộ lọc cho **một hàm tổng hợp cụ thể**, nhờ vậy các chỉ số có thể có điều kiện riêng trên cùng tập dữ liệu.

**Cẩn thận khi áp dụng với `LEFT JOIN`:** nếu viết

```sql
COUNT(*) FILTER (WHERE s.score IS NULL)
```

thì hàng không khớp do `LEFT JOIN` tạo cho khóa 103 cũng thỏa điều kiện `IS NULL` và sẽ bị tính là **một lượt chưa có điểm**, dù thật ra không có lượt nộp.

Để đếm **lượt nộp thật** có điểm NULL, dùng một dấu hiệu tồn tại của bảng phải:

```sql
COUNT(s.submission_id) FILTER (WHERE s.score IS NULL)
```

Vì `s.submission_id` là khóa chính không NULL trong bảng gốc, hàng không khớp sẽ không được đếm.

### 11.2. CASE WHEN — cách biểu diễn điều kiện linh hoạt

Trường hợp không dùng `FILTER`, có thể sử dụng `CASE`:

```sql
SELECT
    course_id,
    COUNT(CASE WHEN status = 'GRADED' THEN 1 END)
        AS graded_count,
    SUM(CASE WHEN status = 'PENDING' THEN 1 ELSE 0 END)
        AS pending_count
FROM submissions
GROUP BY course_id
ORDER BY course_id;
```

Với `COUNT(CASE WHEN ... THEN 1 END)`, khi điều kiện không đúng, `CASE` trả `NULL` (vì không có `ELSE`), nên `COUNT` bỏ qua. Với `SUM(CASE WHEN ... THEN 1 ELSE 0 END)`, mỗi hàng đóng góp 1 hoặc 0.

**Đừng viết `COUNT(CASE WHEN điều_kiện THEN 1 ELSE 0 END)` để đếm hàng thỏa điều kiện:** cả `1` và `0` đều **khác NULL**, nên biểu thức này đếm **tất cả các hàng**.

Ngoài ra, `SUM(...)` trên tập hoàn toàn rỗng vẫn có thể là `NULL`; nếu yêu cầu số 0 để hiển thị, dùng `COALESCE` ở ngoài tổng hợp, sau khi hiểu rõ ý nghĩa.

### 11.3. Đếm trạng thái trong LEFT JOIN không bị hàng giả làm sai

```sql
SELECT
    c.course_id,
    COUNT(s.submission_id) AS all_submissions,
    COUNT(s.submission_id) FILTER (
        WHERE s.status = 'GRADED'
    ) AS graded_count,
    COUNT(s.submission_id) FILTER (
        WHERE s.status = 'PENDING'
    ) AS pending_count,
    COUNT(s.submission_id) FILTER (
        WHERE s.score IS NULL
    ) AS missing_score_submissions
FROM courses AS c
LEFT JOIN submissions AS s
    ON s.course_id = c.course_id
GROUP BY c.course_id
ORDER BY c.course_id;
```

| course_id | all_submissions | graded_count | pending_count | missing_score_submissions |
| ---: | ---: | ---: | ---: | ---: |
| 101 | 3 | 2 | 1 | 1 |
| 102 | 2 | 1 | 1 | 1 |
| 103 | 0 | 0 | 0 | 0 |

Đây là một mẫu an toàn để phân biệt **không có bản ghi con** với **bản ghi con có một trường NULL**.

## 12. COALESCE, NULLIF và mẫu số khi tính tỷ lệ

### 12.1. COALESCE ở ngoài hay ở trong hàm tổng hợp?

Hai biểu thức sau có ý nghĩa khác nhau:

```sql
-- Thay kết quả SUM=NULL thành 0 khi trình bày:
COALESCE(SUM(score), 0)

-- Thay từng giá trị score=NULL thành 0 rồi mới cộng:
SUM(COALESCE(score, 0))
```

Trong một **nhóm có ít nhất một hàng**, chúng thường cho cùng kết quả tổng khi chỉ có các giá trị số hoặc NULL. Nhưng khi **đầu vào hoàn toàn không có hàng**, `SUM(COALESCE(score,0))` vẫn trả về `NULL`, còn `COALESCE(SUM(score),0)` trả về 0.

Còn với trung bình, hai cách xử lý khác nhau **ngay khi có hàng NULL**:

```sql
AVG(score)                   -- Chỉ tính điểm đã biết.
AVG(COALESCE(score, 0))      -- Tính mọi lượt nộp, coi thiếu điểm là 0.
COALESCE(AVG(score), 0)      -- Chỉ thay kết quả NULL cuối cùng để hiển thị.
```

`COALESCE(AVG(score),0)` giữ mẫu số của những điểm không NULL, nhưng trên nhóm chưa có điểm thì biến một kết quả “chưa biết” thành số 0 ở tầng hiển thị. Nếu người xem phải phân biệt “không có điểm” và “trung bình thật bằng 0”, hãy giữ `NULL` hoặc kèm thêm `COUNT(score)`.

### 12.2. Tránh chia cho 0 khi đếm

Muốn tính tỷ lệ bài có điểm trong tổng số lượt nộp:

\[
\text{Tỷ lệ bài có điểm (\%)} =
100 \times
\frac{\text{số lượt có điểm}}{\text{số lượt nộp}}
\]

Với khóa 103, mẫu số là 0. Dùng `NULLIF` để chuyển mẫu số bằng 0 thành NULL:

```sql
SELECT
    c.course_id,
    COUNT(s.submission_id) AS total_submissions,
    COUNT(s.score) AS scored_submissions,
    ROUND(
        100.0 * COUNT(s.score)
        / NULLIF(COUNT(s.submission_id), 0),
        1
    ) AS scored_percent
FROM courses AS c
LEFT JOIN submissions AS s
    ON s.course_id = c.course_id
GROUP BY c.course_id
ORDER BY c.course_id;
```

| course_id | total_submissions | scored_submissions | scored_percent |
| ---: | ---: | ---: | ---: |
| 101 | 3 | 2 | 66.7 |
| 102 | 2 | 1 | 50.0 |
| 103 | 0 | 0 | NULL |

`NULLIF(a, b)` trả NULL khi `a = b` theo phép so sánh áp dụng được; ở đây nó ngăn phép chia cho 0. Tỷ lệ của khóa chưa có bài là **chưa xác định**, không phải hiển nhiên 0%.

Trong một số giao diện, đội ngũ nghiệp vụ có thể yêu cầu hiển thị “0%” khi chưa có bài. Nếu vậy, nên tách rõ **quy tắc hiển thị** khỏi chỉ số tính toán và thống nhất ý nghĩa với người xem.

## 13. NULL trong biểu thức trước khi tổng hợp

Các hàm tổng hợp thường bỏ qua **giá trị NULL của cả biểu thức đầu vào**, không chỉ riêng cột đơn lẻ. Ví dụ:

```sql
-- Nếu quantity hoặc unit_price_vnd là NULL,
-- kết quả nhân ở hàng đó cũng là NULL và bị SUM bỏ qua.
SELECT SUM(quantity * unit_price_vnd) AS goods_value_vnd
FROM order_items;
```

*Đây là ví dụ độc lập; bảng `order_items` không được tạo trong bộ dữ liệu khóa học của bài.*

Nếu đơn hàng có ba dòng, một dòng thiếu `unit_price_vnd`, `SUM(quantity * unit_price_vnd)` có thể cho kết quả **nhỏ hơn thực tế** mà không cảnh báo rằng thiếu dữ liệu. Do đó, với dữ liệu tài chính:

- Nên khai báo `quantity NOT NULL`, `unit_price_vnd NOT NULL` và `CHECK` phù hợp khi nghiệp vụ yêu cầu hai trường luôn có.
- Nếu dữ liệu thiếu là tình trạng hợp lệ tạm thời, phải theo dõi số dòng thiếu và không công bố tổng như thể đã hoàn chỉnh.
- Có thể kiểm tra bằng `COUNT(*) - COUNT(quantity * unit_price_vnd)` trên tập hàng cần tính, hoặc điều kiện `IS NULL` tường minh.

`SUM` không phải một công cụ tự phát hiện lỗi dữ liệu: nó **cộng các giá trị biểu thức không NULL hiện có**.

### 13.1. COUNT biểu thức khác COUNT bản ghi hợp lệ

```sql
SELECT
    COUNT(*) AS all_items,
    COUNT(quantity * unit_price_vnd) AS calculable_items
FROM order_items;
```

Hai phép đếm khác nhau nếu có dòng mà `quantity` hoặc `unit_price_vnd` là NULL. Nhưng kể cả đủ hai giá trị, “có thể tính được” chưa có nghĩa “hợp lệ về nghiệp vụ”: số lượng âm, giá âm hoặc sai đơn vị tiền tệ vẫn có thể tạo ra số. Ràng buộc toàn vẹn và quy trình kiểm tra phải giải quyết các điều kiện này.

## 14. Các lỗi thường gặp khi thống kê có NULL

| Cách viết hoặc giả định | Vấn đề | Cách tiếp cận đúng |
| --- | --- | --- |
| `COUNT(score)` để đếm mọi lượt nộp | Không đếm lượt có điểm NULL | Dùng `COUNT(*)` trên bảng `submissions` hoặc `COUNT(s.submission_id)` sau `LEFT JOIN` |
| `COUNT(*)` sau `LEFT JOIN` để đếm bản ghi con | Đếm 1 cho khóa học không có lượt nộp | Dùng `COUNT(s.submission_id)` |
| Coi `score = 0` là chưa có điểm | Đánh mất ý nghĩa của điểm 0 hợp lệ | Dùng `score IS NULL` để phát hiện thiếu |
| `WHERE score = NULL` | Cho UNKNOWN, không tìm được hàng NULL | Dùng `score IS NULL` |
| `AVG(COALESCE(score,0))` mặc định | Bài chưa chấm bị tính như điểm 0 | Dùng `AVG(score)` nếu chỉ tính bài đã có điểm |
| `COALESCE(SUM(score),0)` rồi coi 0 là “đã tính đủ” | Không phân biệt không có điểm với tổng thực bằng 0 | Trả thêm `COUNT(score)` và số hàng |
| `COUNT(CASE WHEN ... THEN 1 ELSE 0 END)` | Đếm cả điều kiện đúng lẫn sai | Dùng `COUNT(CASE WHEN ... THEN 1 END)` hoặc `SUM(CASE...)` |
| `COUNT(*) FILTER (WHERE s.score IS NULL)` sau `LEFT JOIN` | Đếm cả hàng không khớp | Đếm `s.submission_id` cùng điều kiện |
| Đặt `WHERE s.status = 'GRADED'` sau `LEFT JOIN` | Làm mất khóa không có hàng khớp | Đặt điều kiện ở `ON` hoặc dùng tổng hợp có điều kiện |
| `COUNT(order_id)` sau khi JOIN đơn với nhiều dòng | Một đơn bị đếm nhiều lần | `COUNT(DISTINCT order_id)` hoặc tổng hợp đúng mức hạt |
| `SUM(quantity * price)` khi các cột được phép NULL | Bỏ qua dòng không tính được, gây thiếu tổng | Thiết kế `NOT NULL`/kiểm tra dữ liệu thiếu |
| `COUNT(DISTINCT score)` để đếm lượt đã chấm | Hai lượt có cùng điểm chỉ được đếm một | Dùng `COUNT(score)` cho số lượt có điểm |
| Chia `COUNT(score) / COUNT(*)` bằng số nguyên ở một DBMS | Có thể bị chia nguyên, mất phần thập phân | Ép kiểu phù hợp và bảo vệ mẫu số 0 |

## 15. Quy trình chọn hàm tổng hợp đúng

Khi nhận một yêu cầu báo cáo, trước khi viết `SELECT`, nên làm rõ năm bước:

1. **Mỗi hàng đầu vào đại diện điều gì?** Một người học, một lượt nộp, một dòng đơn hay một sự kiện? Nếu `JOIN` tạo nhiều hàng cho một thực thể, phép đếm sẽ thay đổi.
2. **Chỉ số cần đếm hàng hay đếm giá trị?** Số lượt nộp cần đếm **bản ghi tồn tại**; số lượt có điểm cần đếm **giá trị điểm khác NULL**.
3. **NULL có ý nghĩa nghiệp vụ gì?** Chưa chấm, chưa biết, không áp dụng hay lỗi dữ liệu? Có nên thay thành 0 không?
4. **Có cần giữ đối tượng chưa có bản ghi con không?** Nếu có, bắt đầu từ bảng đối tượng cha và dùng `LEFT JOIN`; đếm bản ghi con qua khóa không NULL.
5. **Kết quả không có dữ liệu phải hiển thị thế nào?** `COUNT` là 0; `SUM/AVG` có thể NULL; tỷ lệ có mẫu số 0 thường nên giữ là NULL hoặc “chưa có dữ liệu”.

Một truy vấn tổng hợp đáp ứng tương đối đầy đủ tình huống ví dụ:

```sql
SELECT
    c.course_id,
    c.course_name,
    COUNT(s.submission_id) AS submission_count,
    COUNT(s.score) AS scored_count,
    COUNT(s.submission_id) FILTER (
        WHERE s.status = 'PENDING'
    ) AS pending_count,
    COUNT(s.submission_id) FILTER (
        WHERE s.score = 0
    ) AS zero_score_count,
    SUM(s.score) AS score_sum,
    ROUND(AVG(s.score), 2) AS score_avg,
    ROUND(
        100.0 * COUNT(s.score)
        / NULLIF(COUNT(s.submission_id), 0),
        1
    ) AS scored_percent
FROM courses AS c
LEFT JOIN submissions AS s
    ON s.course_id = c.course_id
GROUP BY c.course_id, c.course_name
ORDER BY c.course_id;
```

| course_id | submission_count | scored_count | pending_count | zero_score_count | score_sum | score_avg | scored_percent |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 101 | 3 | 2 | 1 | 1 | 90 | 45.00 | 66.7 |
| 102 | 2 | 1 | 1 | 0 | 80 | 80.00 | 50.0 |
| 103 | 0 | 0 | 0 | 0 | NULL | NULL | NULL |

**Lưu ý:** công thức này tính các **lượt nộp**. Nếu một người học được phép nộp nhiều lần cho cùng khóa, `submission_count` không bằng số người học; để đếm người học, dùng `COUNT(DISTINCT s.learner_id)` theo mục tiêu báo cáo. Nếu chỉ muốn tính **lần nộp cuối của mỗi người**, cần xác định thêm quy tắc chọn bản ghi trước khi tổng hợp.

## 16. Bài tập vận dụng

### Bài 1 — Phân biệt số hàng và số điểm

Một bảng có cột `score` với các giá trị: `NULL`, `0`, `10`, `10`, `NULL`.

**Câu hỏi:** Hãy dự đoán kết quả của `COUNT(*)`, `COUNT(score)`, `COUNT(DISTINCT score)`, `SUM(score)` và `AVG(score)`.

**Gợi ý:** Lần lượt là **5**, **3**, **2**, **20**, và **20/3 ≈ 6,67**. Điểm 0 là giá trị hợp lệ, hai điểm 10 trùng nhau chỉ ảnh hưởng đến `DISTINCT`.

### Bài 2 — Khóa học không có lượt nộp

Với ba khóa học ở bộ dữ liệu ví dụ, truy vấn:

```sql
SELECT c.course_id, COUNT(*) AS n
FROM courses c
LEFT JOIN submissions s ON s.course_id = c.course_id
GROUP BY c.course_id
ORDER BY c.course_id;
```

**Câu hỏi:** Tại sao khóa 103 có `n = 1` mặc dù không ai nộp? Cần thay hàm đếm bằng gì?

**Gợi ý:** `LEFT JOIN` tạo một hàng cho phía trái không khớp; dùng `COUNT(s.submission_id)` để được 0.

### Bài 3 — Trung bình sau khi thay NULL bằng 0

Khóa 101 có điểm `90, NULL, 0`. Hãy so sánh `AVG(score)` và `AVG(COALESCE(score,0))`.

**Gợi ý:** Giá trị lần lượt là **45** và **30**. Việc dùng công thức nào phải dựa vào quyết định “chưa chấm” có được tính điểm 0 không.

### Bài 4 — Một nhóm toàn NULL

Một khóa học có hai lượt nộp, cả hai `score = NULL`. Dự đoán kết quả:

```sql
SELECT COUNT(*), COUNT(score), SUM(score), AVG(score)
FROM submissions
WHERE course_id = :course_id;
```

**Gợi ý:** Nếu cả hai hàng tồn tại, kết quả là **2, 0, NULL, NULL**. `:course_id` là ký hiệu tham số do ứng dụng cung cấp, không phải một giá trị cụ thể trong bộ dữ liệu mẫu.

### Bài 5 — Đếm có điều kiện

Một truy vấn dùng:

```sql
COUNT(CASE WHEN status = 'GRADED' THEN 1 ELSE 0 END)
```

**Câu hỏi:** Vì sao truy vấn này không đếm riêng các bài đã chấm? Viết hai cách sửa.

**Gợi ý:** `COUNT` đếm cả 0 vì 0 khác NULL. Dùng `COUNT(CASE WHEN status = 'GRADED' THEN 1 END)` hoặc `COUNT(*) FILTER (WHERE status = 'GRADED')` trong PostgreSQL.

### Bài 6 — JOIN làm tăng số hàng

Một đơn hàng có ba dòng sản phẩm. Sau `JOIN orders` với `order_items`, truy vấn `COUNT(orders.order_id)` trả về 3 cho đơn đó.

**Câu hỏi:** Nếu muốn số đơn hàng, nên đếm như thế nào?

**Gợi ý:** Phân biệt mức hạt; dùng `COUNT(DISTINCT orders.order_id)`, tổng hợp một dòng mỗi đơn hoặc đếm từ `orders` nếu không cần điều kiện bảng dòng.

### Bài 7 — Báo cáo lớp học không có bài

Người quản lý muốn bảng cho mọi khóa, kể cả khóa chưa có lượt nộp, với các trường: số lượt, số đã chấm, số đang chờ, điểm trung bình và tỷ lệ đã chấm.

**Yêu cầu:** Từ mẫu `courses` và `submissions`, viết truy vấn có `LEFT JOIN`, `COUNT(s.submission_id)`, `COUNT(s.score)`, `FILTER/CASE`, `AVG(s.score)` và `NULLIF`. So sánh kết quả của bạn với bảng ở mục 15.

### Bài 8 — Tìm điểm bất thường trong dữ liệu tài chính

Bảng dòng đơn có ba bản ghi:

| quantity | unit_price_vnd |
| ---: | ---: |
| 2 | 100000 |
| 1 | NULL |
| 3 | 50000 |

**Câu hỏi:** `SUM(quantity * unit_price_vnd)` trả về bao nhiêu? Có thể công bố đó là “giá trị đầy đủ của đơn” không?

**Gợi ý:** `SUM` trả **350000 VND** vì dòng thứ hai tạo biểu thức NULL và bị bỏ qua. Không thể coi đây là giá trị hoàn chỉnh khi còn dòng thiếu đơn giá. Cần kiểm tra dữ liệu nguồn và quy tắc nghiệp vụ.

## 17. Ghi nhớ

**`COUNT(*)` đếm hàng; `COUNT(biểu_thức)` đếm những hàng mà biểu thức không NULL; `COUNT(DISTINCT biểu_thức)` đếm các giá trị khác nhau và không NULL.** Trong khi đó, `SUM`, `AVG`, `MIN` và `MAX` bỏ qua NULL ở đầu vào và thường trả `NULL` nếu không có giá trị khác NULL nào để tổng hợp.

Ba tình huống **không có hàng**, **có hàng nhưng giá trị NULL** và **có giá trị 0** cần được phân biệt. `LEFT JOIN` còn tạo một hàng không khớp với các cột bảng phải NULL, nên khi đếm bản ghi con phải dùng cột định danh không NULL của phía con. `COALESCE` giúp điều chỉnh cách hiển thị nhưng cũng có thể làm thay đổi ý nghĩa thống kê; `NULLIF` hỗ trợ xử lý mẫu số 0 trong phép tính tỷ lệ.

Để tạo báo cáo đáng tin, hãy xác định trước **mức hạt của dữ liệu, ý nghĩa của NULL, loại bản ghi cần đếm, cách kết hợp các bảng và cách trình bày trường hợp không có dữ liệu**. Đó là bước nối giữa kiểu dữ liệu, truy vấn SQL, ràng buộc toàn vẹn và các chỉ số phân tích của **DATABASE_FUNDAMENTALS**.
