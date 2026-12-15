# Các phép kết hợp kết quả và cách xử lý bản ghi trùng

Một doanh nghiệp thu thập danh sách khách quan tâm sản phẩm qua **website** và **sự kiện trực tiếp**. Hai nguồn dữ liệu đều có cột email và chiến dịch tiếp thị. Khi báo cáo, đội ngũ muốn trả lời những câu hỏi khác nhau:

- Có **bao nhiêu lượt ghi nhận** từ cả hai nguồn, kể cả khi một người đăng ký nhiều lần?
- Có **bao nhiêu cặp email–chiến dịch phân biệt**?
- Những cặp nào **xuất hiện ở cả hai nguồn**?
- Những cặp nào **chỉ có ở website**, chưa có trong dữ liệu sự kiện?

Các câu hỏi này dùng tới **phép kết hợp kết quả truy vấn** (*set operations*): `UNION`, `UNION ALL`, `INTERSECT`, `EXCEPT`, cùng các kỹ thuật xử lý bản ghi trùng như `DISTINCT`, `GROUP BY` và ràng buộc `UNIQUE`.

Trọng tâm không chỉ là nhớ cú pháp. Người học cần hiểu khi nào hai dòng được coi là **trùng**, vì sao `UNION` có thể làm mất thông tin về số lần xuất hiện, và tại sao xóa bản ghi trùng trong **kết quả truy vấn** khác với ngăn bản ghi trùng trong **dữ liệu gốc**.

Bài học thuộc chương **Nền tảng SQL** của **DATABASE_FUNDAMENTALS**. Kiến thức này gắn với mô hình quan hệ, khóa và ràng buộc toàn vẹn, chuẩn hóa, tổng hợp dữ liệu, chỉ mục, truy cập đồng thời và việc tích hợp dữ liệu từ nhiều nguồn.

## 1. Mục tiêu học tập

Sau khi hoàn thành, người học có thể:

1. Phân biệt **ngữ nghĩa tập hợp** (*set semantics*) trong đại số quan hệ với **ngữ nghĩa đa tập** (*bag/multiset semantics*) thường gặp trong SQL.
2. Nêu sự khác biệt giữa `UNION` và `UNION ALL`, `INTERSECT` và `INTERSECT ALL`, `EXCEPT` và `EXCEPT ALL`.
3. Dự đoán chính xác kết quả, kể cả **số lần xuất hiện** của mỗi dòng, khi hai truy vấn chứa bản ghi trùng.
4. Áp dụng `DISTINCT`, `GROUP BY`, `HAVING` và khi phù hợp `ROW_NUMBER()` để tìm, đếm hoặc chọn một bản ghi theo quy tắc rõ ràng.
5. Giải thích cách so sánh dòng trong phép kết hợp kết quả, bao gồm xử lý `NULL`, số cột, kiểu dữ liệu và tên cột.
6. Phân biệt **ghép dọc kết quả** bằng phép tập hợp với **JOIN để kết hợp ngang các bảng**.
7. Viết truy vấn có `ORDER BY`, `LIMIT` và dấu ngoặc đúng phạm vi; biết thứ tự ưu tiên của các phép toán.
8. Nhận diện khi nào `DISTINCT` đang che giấu lỗi JOIN, thiếu khóa hay lỗi chất lượng dữ liệu, và khi nào nên xử lý bằng ràng buộc tại nơi ghi.

## 2. Nền tảng: tập hợp và đa tập trong SQL

### 2.1. Khác biệt với đại số quan hệ cổ điển

Trong **đại số quan hệ cổ điển**, một quan hệ là **tập hợp** các bộ (*tuples*): cùng một bộ không xuất hiện hai lần. Trong SQL, kết quả `SELECT` thông thường có thể chứa **nhiều dòng giống nhau**; tức SQL thường làm việc với **đa tập** (*bag*).

Ví dụ:

~~~sql
SELECT campaign
FROM web_leads;
~~~

Nếu năm dòng nguồn có các giá trị chiến dịch `sql, sql, sql, sql, db`, truy vấn trả về đủ **năm dòng**, không tự rút thành `sql` và `db`.

Muốn chỉ nhận mỗi giá trị một lần, phải yêu cầu:

~~~sql
SELECT DISTINCT campaign
FROM web_leads;
~~~

Trong ví dụ trên, chỉ còn hai giá trị phân biệt. `DISTINCT` **thay đổi kết quả của truy vấn**, không xóa bớt dòng khỏi bảng nguồn.

### 2.2. Trùng theo toàn bộ dòng hay theo một thuộc tính?

Hai dòng sau **khác nhau** nếu xét cả hai cột:

| email | campaign |
|---|---|
| binh@example.test | sql |
| binh@example.test | data |

Chúng có email giống nhau nhưng chiến dịch khác nhau. Vì vậy:

~~~sql
SELECT DISTINCT email, campaign
FROM event_leads;
~~~

giữ cả hai dòng, còn:

~~~sql
SELECT DISTINCT email
FROM event_leads;
~~~

chỉ trả về một lần `binh@example.test`.

**Nguyên tắc:** hai dòng được coi là trùng đối với một phép loại trùng khi **mọi cột có trong kết quả được so sánh đều tương đương theo quy tắc của phép đó**. Không tự hiểu “cùng email” nghĩa là cùng khách hàng hay cùng lượt đăng ký.

### 2.3. Năm từ khóa cần phân biệt

| Cú pháp | Ý nghĩa chính | Mặc định giữ trùng? |
|---|---|---|
| `UNION` | Hợp các dòng từ hai kết quả. | **Không**; trả các dòng phân biệt. |
| `UNION ALL` | Ghép các dòng từ hai kết quả, giữ số lần xuất hiện. | **Có**. |
| `INTERSECT` | Lấy các dòng xuất hiện ở **cả hai** kết quả. | **Không**; mỗi dòng phân biệt tối đa một lần. |
| `EXCEPT` | Lấy các dòng của kết quả **bên trái** không xuất hiện ở kết quả **bên phải**. | **Không**; mỗi dòng phân biệt tối đa một lần. |
| `SELECT DISTINCT` | Loại trùng trong kết quả của **một truy vấn**. | **Không**. |

PostgreSQL còn hỗ trợ `INTERSECT ALL` và `EXCEPT ALL` với quy tắc **số lần xuất hiện** cụ thể. Những biến thể này được giải thích ở các mục tiếp theo.

## 3. Chuẩn bị dữ liệu mẫu trên PostgreSQL

Tất cả câu lệnh trong các mục thực hành dưới đây dùng **PostgreSQL**. Người học nên tạo bảng và chèn dữ liệu **một lần** trong schema thử nghiệm sạch, sau đó chạy từng truy vấn độc lập. Cú pháp và mức hỗ trợ `INTERSECT ALL`/`EXCEPT ALL` có thể khác ở các hệ quản trị khác.

### 3.1. Thiết kế hai nguồn dữ liệu

~~~sql
CREATE TABLE web_leads (
    lead_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email TEXT NOT NULL,
    campaign TEXT NOT NULL
);

CREATE TABLE event_leads (
    lead_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email TEXT NOT NULL,
    campaign TEXT NOT NULL
);
~~~

`lead_id` là định danh riêng của **mỗi lần ghi nhận**. Vì muốn minh họa những lượt đăng ký lặp lại, hai bảng **không** đặt `UNIQUE(email, campaign)`. Trong bài này, cùng một cặp email–chiến dịch xuất hiện nhiều lần là dữ liệu được chủ động tạo để học các phép toán.

Nếu nghiệp vụ thực tế yêu cầu mỗi người chỉ đăng ký một lần cho một chiến dịch, phải đặt thêm ràng buộc sau khi xác định phạm vi và chính sách chuẩn hóa email. Không nên áp dụng khóa duy nhất máy móc vào bảng nhật ký sự kiện khi một người thực sự có thể phát sinh nhiều sự kiện.

### 3.2. Chèn dữ liệu có trùng lặp

~~~sql
INSERT INTO web_leads (email, campaign)
VALUES
    ('an@example.test',   'sql'),
    ('an@example.test',   'sql'),
    ('an@example.test',   'sql'),
    ('binh@example.test', 'sql'),
    ('chi@example.test',  'db');

INSERT INTO event_leads (email, campaign)
VALUES
    ('an@example.test',   'sql'),
    ('an@example.test',   'sql'),
    ('binh@example.test', 'sql'),
    ('binh@example.test', 'sql'),
    ('dung@example.test', 'sql'),
    ('binh@example.test', 'data');
~~~

Có **5 dòng website** và **6 dòng sự kiện**, tổng cộng **11 lượt ghi nhận**.

| Nguồn | email | campaign | Số lần xuất hiện |
|---|---|---|---:|
| Website | an@example.test | sql | 3 |
| Website | binh@example.test | sql | 1 |
| Website | chi@example.test | db | 1 |
| Sự kiện | an@example.test | sql | 2 |
| Sự kiện | binh@example.test | sql | 2 |
| Sự kiện | dung@example.test | sql | 1 |
| Sự kiện | binh@example.test | data | 1 |

Trong cả hai nguồn, chỉ có **5 cặp (email, campaign) phân biệt**:

~~~text
(an@example.test,   sql)
(binh@example.test, sql)
(binh@example.test, data)
(chi@example.test,  db)
(dung@example.test, sql)
~~~

Đây là dữ liệu xuyên suốt để đối chiếu mọi phép toán.

### 3.3. Không tự gộp khóa kỹ thuật từ hai nguồn

Vì `lead_id` được sinh riêng ở từng bảng, cả website và sự kiện đều có thể có `lead_id = 1` mà biểu diễn **hai lượt khác nhau**. Nếu cần gộp nhật ký sự kiện ở cấp độ bản ghi gốc, phải mang theo **nguồn**:

~~~sql
SELECT 'web'::TEXT AS source_name, lead_id, email, campaign
FROM web_leads

UNION ALL

SELECT 'event'::TEXT AS source_name, lead_id, email, campaign
FROM event_leads;
~~~

Cặp `(source_name, lead_id)` mới phân biệt được định danh nguồn trong ví dụ này. Nếu chỉ lấy `email, campaign`, ta đang xét trùng theo **thuộc tính nghiệp vụ được chọn**, không còn phân biệt từng lượt ghi nhận.

## 4. UNION và UNION ALL: ghép dọc hai kết quả

### 4.1. UNION loại các dòng trùng

~~~sql
SELECT email, campaign
FROM web_leads

UNION

SELECT email, campaign
FROM event_leads

ORDER BY email, campaign;
~~~

Kết quả:

| email | campaign |
|---|---|
| an@example.test | sql |
| binh@example.test | data |
| binh@example.test | sql |
| chi@example.test | db |
| dung@example.test | sql |

Chỉ có **5 dòng** vì `UNION` mặc định trả tập **phân biệt theo toàn bộ hai cột kết quả**. Nó không biết “đăng ký từ website” có khác “đăng ký tại sự kiện” về ý nghĩa; vì truy vấn chỉ chọn `email, campaign` nên các dòng bằng nhau ở hai cột được gộp.

Có thể hiểu `UNION` như việc ghép hai kết quả rồi áp dụng loại trùng:

~~~text
UNION ≈ ghép hai kết quả + loại các dòng trùng
~~~

Đây là cách giải thích về ngữ nghĩa; DBMS được phép thực thi bằng thuật toán phù hợp, không nhất thiết tạo danh sách trung gian đúng như mô tả.

### 4.2. UNION ALL giữ lại tất cả lần xuất hiện

~~~sql
SELECT email, campaign
FROM web_leads

UNION ALL

SELECT email, campaign
FROM event_leads

ORDER BY email, campaign;
~~~

Kết quả có **11 dòng**: năm dòng website và sáu dòng sự kiện. Ví dụ riêng `(an@example.test, sql)` xuất hiện **5 lần** (3 lần từ website, 2 lần từ sự kiện).

`UNION ALL` không tự đánh giá hai bản ghi có phải cùng người hay cùng sự kiện; nó chỉ giữ các dòng do hai truy vấn sinh ra.

### 4.3. Kiểm tra bằng COUNT

~~~sql
SELECT COUNT(*) AS union_all_rows
FROM (
    SELECT email, campaign FROM web_leads
    UNION ALL
    SELECT email, campaign FROM event_leads
) AS combined;

SELECT COUNT(*) AS union_distinct_rows
FROM (
    SELECT email, campaign FROM web_leads
    UNION
    SELECT email, campaign FROM event_leads
) AS combined;
~~~

| Phép toán | Số dòng |
|---|---:|
| `UNION ALL` | **11** |
| `UNION` | **5** |

**Khi nào dùng?**

- **`UNION ALL`:** báo cáo các lượt đăng ký, ghép sự kiện nhiều nguồn, nạp staging dữ liệu, thống kê khi mỗi lần xuất hiện có ý nghĩa.
- **`UNION`:** cần danh sách các **dòng phân biệt** từ nhiều truy vấn và xác định rõ toàn bộ cột dùng để so trùng.

Trong một hệ thống ghi nhận sự kiện, dùng `UNION` khi cần giữ mọi lần phát sinh là **lỗi ngữ nghĩa**, vì làm mất thông tin về số lần xuất hiện.

### 4.4. Thay đổi tập cột làm đổi định nghĩa trùng

So sánh hai câu truy vấn:

~~~sql
-- Trùng theo cặp email + campaign.
SELECT email, campaign FROM web_leads
UNION
SELECT email, campaign FROM event_leads;

-- Trùng chỉ theo email.
SELECT email FROM web_leads
UNION
SELECT email FROM event_leads;
~~~

Câu đầu trả **5 cặp**; câu sau trả **4 email**: An, Bình, Chi và Dũng. Hai dòng của Bình với chiến dịch `sql` và `data` là khác nhau khi giữ `campaign`, nhưng thành một khi chỉ chọn `email`.

**Lưu ý:** việc `DISTINCT email` còn bốn giá trị **không chứng minh** có đúng bốn con người. Email có thể thiếu, thay đổi, dùng chung hoặc được chuẩn hóa khác nhau theo nguồn. Quy tắc nhận diện thực thể phải do nghiệp vụ xác định.

## 5. INTERSECT: lấy phần giao của hai kết quả

### 5.1. INTERSECT mặc định loại trùng

`INTERSECT` trả các dòng xuất hiện **ở cả truy vấn bên trái và truy vấn bên phải**:

~~~sql
SELECT email, campaign
FROM web_leads

INTERSECT

SELECT email, campaign
FROM event_leads

ORDER BY email, campaign;
~~~

Kết quả:

| email | campaign |
|---|---|
| an@example.test | sql |
| binh@example.test | sql |

Chỉ có **2 dòng phân biệt**. `chi@example.test` không có ở sự kiện; `dung@example.test` không có ở website. `(binh@example.test, data)` cũng không nằm ở phần giao, vì bảng website chỉ có Bình với chiến dịch `sql`.

### 5.2. INTERSECT ALL: giữ số lần giao nhau của hai đa tập

PostgreSQL hỗ trợ:

~~~sql
SELECT email, campaign FROM web_leads
INTERSECT ALL
SELECT email, campaign FROM event_leads
ORDER BY email, campaign;
~~~

Với mỗi dòng phân biệt `t`, ký hiệu `m_web(t)` và `m_event(t)` là số lần dòng ấy xuất hiện tại hai nguồn. Số lần trong `INTERSECT ALL` là:

\[
m_{\text{INTERSECT ALL}}(t)
=\min(m_{\text{web}}(t),m_{\text{event}}(t)).
\]

Áp dụng:

| Dòng | Website | Sự kiện | Kết quả `INTERSECT ALL` |
|---|---:|---:|---:|
| (An, sql) | 3 | 2 | **2** |
| (Bình, sql) | 1 | 2 | **1** |
| (Chi, db) | 1 | 0 | 0 |
| (Dũng, sql) | 0 | 1 | 0 |
| (Bình, data) | 0 | 1 | 0 |

Kết quả **3 dòng**: An/sql xuất hiện hai lần; Bình/sql xuất hiện một lần. Trong khi đó `INTERSECT` không có `ALL` chỉ trả **2 dòng**.

**Khi nào dùng?** `INTERSECT ALL` phù hợp khi **số lần xuất hiện có ý nghĩa** và cần xác định mức chồng lấn theo đa tập. Nếu chỉ hỏi “cặp nào có ở cả hai nguồn?”, `INTERSECT` thông thường đủ và dễ diễn giải hơn.

### 5.3. Phần giao không đồng nghĩa đã khớp đúng cùng một sự kiện

Một dòng email–chiến dịch ở cả hai bảng có thể đại diện cho **hai lượt đăng ký khác nhau**. `INTERSECT` chỉ so **giá trị trong các cột kết quả**, không tự phát hiện một sự kiện thực tế được đồng bộ hai lần.

Muốn kiểm tra cùng một sự kiện, cần định danh sự kiện nguồn, mã bên đối tác hoặc quy tắc đối soát khác. **Tương đồng về giá trị không chứng minh đồng nhất về thực thể hoặc sự kiện.**

## 6. EXCEPT: lấy phần chỉ có ở bên trái

### 6.1. EXCEPT là phép hiệu có hướng

~~~sql
SELECT email, campaign
FROM web_leads

EXCEPT

SELECT email, campaign
FROM event_leads

ORDER BY email, campaign;
~~~

Kết quả chỉ có:

| email | campaign |
|---|---|
| chi@example.test | db |

Vì `(An,sql)` và `(Bình,sql)` đã có ở cả hai nguồn, chúng **bị loại hoàn toàn** khỏi kết quả `EXCEPT`, bất kể số lần xuất hiện.

Phép hiệu **không giao hoán**:

~~~sql
SELECT email, campaign FROM event_leads
EXCEPT
SELECT email, campaign FROM web_leads
ORDER BY email, campaign;
~~~

Kết quả theo chiều ngược lại:

| email | campaign |
|---|---|
| binh@example.test | data |
| dung@example.test | sql |

`web EXCEPT event` và `event EXCEPT web` trả lời **hai câu hỏi khác nhau**. Hãy gọi rõ bên nào là tập gốc, bên nào là tập dùng để loại.

### 6.2. EXCEPT ALL: trừ số lần xuất hiện

~~~sql
SELECT email, campaign FROM web_leads
EXCEPT ALL
SELECT email, campaign FROM event_leads
ORDER BY email, campaign;
~~~

Với dòng `t`, số lần còn lại là:

\[
m_{\text{EXCEPT ALL}}(t)
=\max(m_{\text{web}}(t)-m_{\text{event}}(t),0).
\]

Áp dụng:

| Dòng | Website | Sự kiện | Kết quả `web EXCEPT ALL event` |
|---|---:|---:|---:|
| (An, sql) | 3 | 2 | **1** |
| (Bình, sql) | 1 | 2 | 0 |
| (Chi, db) | 1 | 0 | **1** |
| (Dũng, sql) | 0 | 1 | 0 |
| (Bình, data) | 0 | 1 | 0 |

Kết quả có **2 dòng**, gồm An/sql và Chi/db mỗi dòng một lần. Đối chiếu với `EXCEPT` không có `ALL`: phiên bản mặc định chỉ có Chi/db.

Với chiều ngược `event EXCEPT ALL web`, ta còn **3 dòng**: Bình/sql một lần, Bình/data một lần và Dũng/sql một lần.

### 6.3. EXCEPT và bài toán đối soát nguồn

`EXCEPT` đặc biệt hữu ích để tìm:

- Các mã sản phẩm có trong catalog A nhưng chưa có trong catalog B.
- Các khóa được cấp ở một danh sách nhưng thiếu trong một danh sách đối soát.
- Các tổ hợp mã–phiên bản xuất hiện trong dữ liệu chờ nhập nhưng chưa có trong bảng đích.

Tuy nhiên, nếu cần kiểm tra **số bản ghi** chênh lệch, nên xét `EXCEPT ALL` hoặc tổng hợp số lượng thay vì chỉ dùng `EXCEPT`. Và nếu khóa nghiệp vụ được viết hoa/thường, có khoảng trắng hoặc chuẩn hóa khác nhau, phải xác định quy tắc so sánh **trước** khi kết luận dữ liệu “thiếu”.

## 7. Bảng quy tắc số lần xuất hiện của từng dòng

Giả sử một dòng `t` xuất hiện `a` lần ở truy vấn trái và `b` lần ở truy vấn phải. Ký hiệu `m(t)` là số dòng `t` trong kết quả.

| Phép toán | Số lần dòng `t` xuất hiện |
|---|---|
| `UNION ALL` | `a + b` |
| `UNION` | `1` nếu `a + b > 0`, ngược lại `0` |
| `INTERSECT ALL` | `min(a, b)` |
| `INTERSECT` | `1` nếu `a > 0` và `b > 0`, ngược lại `0` |
| `EXCEPT ALL` | `max(a − b, 0)` |
| `EXCEPT` | `1` nếu `a > 0` và `b = 0`, ngược lại `0` |

Ví dụ riêng dòng `(An,sql)` với `a = 3` và `b = 2`:

| Phép toán | Số lần có An/sql |
|---|---:|
| `UNION ALL` | 5 |
| `UNION` | 1 |
| `INTERSECT ALL` | 2 |
| `INTERSECT` | 1 |
| `web EXCEPT ALL event` | 1 |
| `web EXCEPT event` | 0 |

**Ghi nhớ:** không có `ALL`, phép tập hợp thông thường trả các bộ **phân biệt**. Có `ALL`, số lần xuất hiện của bộ trở thành một phần của ngữ nghĩa.

## 8. DISTINCT, GROUP BY và cách phát hiện bản ghi trùng

### 8.1. DISTINCT loại trùng trong kết quả, không sửa dữ liệu gốc

Để lấy các email phân biệt từ một nguồn:

~~~sql
SELECT DISTINCT email
FROM web_leads
ORDER BY email;
~~~

Kết quả của nguồn website: An, Bình và Chi. Để lấy các cặp email–chiến dịch phân biệt:

~~~sql
SELECT DISTINCT email, campaign
FROM web_leads
ORDER BY email, campaign;
~~~

Kết quả cũng có ba dòng ở nguồn website, nhưng **quy tắc trùng khác**: email được xem cùng chiến dịch, không chỉ email.

`DISTINCT` tác động tới **toàn bộ danh sách biểu thức SELECT**, không phải chỉ biểu thức đứng ngay sau từ khóa. Cách viết `SELECT DISTINCT email, campaign` không có nghĩa “DISTINCT chỉ đối với email”.

### 8.2. GROUP BY giúp thấy số lần trùng

Nếu yêu cầu là **phát hiện** bản ghi trùng chứ không phải giấu chúng, dùng `GROUP BY` và `HAVING`:

~~~sql
SELECT
    email,
    campaign,
    COUNT(*) AS occurrence_count
FROM (
    SELECT email, campaign FROM web_leads
    UNION ALL
    SELECT email, campaign FROM event_leads
) AS all_leads
GROUP BY email, campaign
HAVING COUNT(*) > 1
ORDER BY occurrence_count DESC, email, campaign;
~~~

Kết quả:

| email | campaign | occurrence_count |
|---|---|---:|
| an@example.test | sql | 5 |
| binh@example.test | sql | 3 |

Những dòng còn lại chỉ xuất hiện một lần. Câu truy vấn dùng **`UNION ALL` trước `GROUP BY`** vì cần đếm số lần từ cả hai nguồn; nếu dùng `UNION` ngay trước đó, các bản sao đã bị loại và không còn đủ thông tin để phát hiện tần suất.

### 8.3. DISTINCT và GROUP BY có giống nhau không?

Khi chỉ lấy các cột dùng để nhóm và không tính tổng hợp, hai truy vấn sau thường trả cùng các dòng phân biệt:

~~~sql
SELECT DISTINCT email, campaign
FROM web_leads;

SELECT email, campaign
FROM web_leads
GROUP BY email, campaign;
~~~

Nhưng **mục đích biểu đạt khác nhau**:

- `DISTINCT`: “Tôi muốn các dòng kết quả khác nhau”.
- `GROUP BY`: “Tôi muốn tạo nhóm để tính `COUNT`, `SUM`, `MIN`, `MAX` hoặc áp dụng `HAVING`”.

Không nên dùng `GROUP BY` chỉ để né việc hiểu `DISTINCT`; cũng không thể thay mọi phép tổng hợp bằng `DISTINCT`.

### 8.4. COUNT(*), COUNT(column) và COUNT(DISTINCT column)

| Biểu thức | Đếm gì? |
|---|---|
| `COUNT(*)` | Số dòng của nhóm, **kể cả** dòng có NULL. |
| `COUNT(email)` | Số dòng có `email` **không NULL**. |
| `COUNT(DISTINCT email)` | Số **giá trị email khác NULL và phân biệt** trong nhóm. |

Trên bộ dữ liệu mẫu, hai cột email đều `NOT NULL`. Vì vậy:

~~~sql
SELECT
    COUNT(*) AS total_events,
    COUNT(DISTINCT email) AS distinct_emails
FROM (
    SELECT email FROM web_leads
    UNION ALL
    SELECT email FROM event_leads
) AS combined;
~~~

trả **11** lượt ghi nhận và **4** giá trị email phân biệt.

Muốn đếm số **cặp (email,campaign) phân biệt**, cách rõ ràng, khả chuyển giữa nhiều DBMS là:

~~~sql
SELECT COUNT(*) AS distinct_pairs
FROM (
    SELECT email, campaign FROM web_leads
    UNION
    SELECT email, campaign FROM event_leads
) AS unique_pairs;
~~~

Kết quả là **5 cặp**. Các DBMS khác nhau có cú pháp hỗ trợ `COUNT(DISTINCT ...)` nhiều cột không giống nhau; dùng truy vấn con loại trùng trước sẽ dễ hiểu và dễ chuyển đổi.

### 8.5. Khi chỉ muốn chọn một dòng đại diện mỗi nhóm

Đôi khi yêu cầu không phải xóa các dòng trùng hoàn toàn, mà là **chọn một dòng đại diện có tiêu chí**: chẳng hạn với mỗi email, ưu tiên bản ghi website rồi chọn lượt mới nhất trong nguồn đó.

Không nên dùng `SELECT DISTINCT email, campaign` vì một email có nhiều chiến dịch sẽ vẫn còn nhiều dòng. Cũng không nên `GROUP BY email` rồi chọn tùy ý `campaign` không được nhóm/tổng hợp.

Ví dụ PostgreSQL với hàm cửa sổ `ROW_NUMBER()`:

~~~sql
WITH all_leads AS (
    SELECT
        'web'::TEXT AS source_name,
        1 AS source_priority,
        lead_id,
        email,
        campaign
    FROM web_leads

    UNION ALL

    SELECT
        'event'::TEXT AS source_name,
        2 AS source_priority,
        lead_id,
        email,
        campaign
    FROM event_leads
),
ranked AS (
    SELECT
        source_name,
        lead_id,
        email,
        campaign,
        ROW_NUMBER() OVER (
            PARTITION BY email
            ORDER BY source_priority ASC, lead_id DESC
        ) AS rn
    FROM all_leads
)
SELECT source_name, lead_id, email, campaign
FROM ranked
WHERE rn = 1
ORDER BY email;
~~~

Phương án này chọn **đúng một bản ghi cho mỗi email** theo tiêu chí đã nêu. `lead_id` trong ví dụ chỉ là thứ tự phát hành **trong từng nguồn**, không tự bảo đảm phản ánh thời điểm phát sinh sự kiện thực tế. Nếu muốn “bản ghi cập nhật gần nhất”, cần có trường thời gian và quy tắc xử lý các lần cập nhật đồng thời.

PostgreSQL còn có cú pháp đặc thù `DISTINCT ON (email)`, nhưng không phải cú pháp SQL phổ quát. Khi cần tính khả chuyển, `ROW_NUMBER()` với điều kiện sắp xếp rõ ràng là một lựa chọn dễ diễn đạt.

## 9. NULL và quy tắc so sánh khi loại dòng trùng

### 9.1. Hai NULL được xử lý thế nào trong UNION?

Trong SQL, biểu thức `NULL = NULL` cho kết quả **UNKNOWN**, không phải TRUE. Tuy nhiên, trong phép tập hợp có loại trùng như `UNION`, `INTERSECT` và `EXCEPT`, các giá trị NULL ở **cùng vị trí cột** được xem là **không phân biệt** khi xác định dòng trùng.

Ví dụ PostgreSQL:

~~~sql
SELECT NULL::TEXT AS note
UNION
SELECT NULL::TEXT AS note;
~~~

Kết quả có **một dòng `NULL`**.

~~~sql
SELECT NULL::TEXT AS note
UNION ALL
SELECT NULL::TEXT AS note;
~~~

Kết quả có **hai dòng `NULL`** vì `UNION ALL` giữ cả hai lượt xuất hiện.

Các phép khác:

~~~sql
-- Kết quả: một dòng NULL.
SELECT NULL::TEXT AS note
INTERSECT
SELECT NULL::TEXT AS note;

-- Kết quả: không có dòng nào.
SELECT NULL::TEXT AS note
EXCEPT
SELECT NULL::TEXT AS note;
~~~

Kết quả trên không có nghĩa SQL thông thường cho rằng `NULL = NULL` là TRUE. Đây là **quy tắc xác định dòng trùng của phép tập hợp**, khác ngữ nghĩa của phép so sánh bằng trong `WHERE`.

### 9.2. DISTINCT và GROUP BY với NULL

Ví dụ:

~~~sql
WITH samples(tag) AS (
    VALUES
        (NULL::TEXT),
        (NULL::TEXT),
        ('A'::TEXT)
)
SELECT DISTINCT tag
FROM samples;
~~~

Kết quả chỉ có **hai giá trị phân biệt**: một `NULL` và một `'A'`.

Khi `GROUP BY tag`, các dòng có `tag = NULL` cũng được đưa vào **cùng một nhóm**, nên có thể đếm được hai dòng NULL:

~~~sql
WITH samples(tag) AS (
    VALUES
        (NULL::TEXT),
        (NULL::TEXT),
        ('A'::TEXT)
)
SELECT tag, COUNT(*) AS row_count
FROM samples
GROUP BY tag;
~~~

Lúc này `COUNT(*)` của nhóm NULL là **2**; nhưng `COUNT(tag)` đối với nhóm đó bằng **0**, vì `COUNT(column)` bỏ qua giá trị NULL.

### 9.3. Vì sao viết lại INTERSECT bằng JOIN có thể không tương đương?

Trong PostgreSQL:

~~~sql
SELECT NULL::TEXT AS value
INTERSECT
SELECT NULL::TEXT AS value;
~~~

trả một dòng NULL. Nhưng:

~~~sql
SELECT a.value
FROM (SELECT NULL::TEXT AS value) AS a
JOIN (SELECT NULL::TEXT AS value) AS b
  ON a.value = b.value;
~~~

không trả dòng nào, vì `NULL = NULL` là UNKNOWN nên điều kiện JOIN không khớp.

Ngoài NULL, phép JOIN còn có thể **nhân số dòng** theo số cặp khớp. Vì vậy, `INTERSECT` không phải lúc nào cũng tương đương với một `INNER JOIN` thông thường về cả so sánh lẫn số lượng dòng.

Nếu cần so sánh có coi hai NULL tương đương trong PostgreSQL, có thể nghiên cứu `IS NOT DISTINCT FROM`; nhưng vẫn phải xử lý **bản sao trùng** để mô phỏng chính xác một phép tập hợp.

### 9.4. So trùng là chuyện của kiểu dữ liệu và quy tắc so sánh

Hai chuỗi `'SQL'` và `'sql'` có bị coi là cùng giá trị hay không phụ thuộc kiểu dữ liệu, collation và cấu hình so sánh của DBMS. Với kiểu `TEXT` thông thường trong một thiết lập PostgreSQL phân biệt hoa/thường, chúng là hai chuỗi khác nhau; nhưng không nên suy rộng cho mọi loại collation hoặc kiểu chuỗi đặc thù.

Tương tự, `'an@example.test'` và `' an@example.test '` có thể khác nhau vì khoảng trắng. Nếu muốn gộp hai giá trị theo **quy tắc chuẩn hóa** của nghiệp vụ, cần chuẩn hóa **trước khi** loại trùng:

~~~sql
-- Ví dụ chuẩn hóa chữ thường và khoảng trắng
-- theo một quy tắc nhập liệu giả định.
SELECT DISTINCT LOWER(BTRIM(email)) AS normalized_email
FROM web_leads;
~~~

**Cẩn trọng:** chuẩn hóa định danh, đặc biệt email và dữ liệu đa ngôn ngữ, phải theo hợp đồng nghiệp vụ. Không mặc định rằng mọi địa chỉ email luôn có thể chuyển chữ thường hoặc xóa ký tự tùy ý mà vẫn giữ nguyên danh tính.

## 10. Điều kiện về số cột, kiểu dữ liệu và tên kết quả

### 10.1. Hai vế phải có cùng số cột

Các phép `UNION`, `INTERSECT` và `EXCEPT` kết hợp **các kết quả tương thích về cấu trúc cột**. Ví dụ hợp lệ:

~~~sql
SELECT email, campaign
FROM web_leads
UNION ALL
SELECT email, campaign
FROM event_leads;
~~~

Câu sau **không hợp lệ** vì số cột khác nhau:

~~~sql
-- LỖI MINH HỌA: vế trái có 2 cột, vế phải 1 cột.
SELECT email, campaign FROM web_leads
UNION ALL
SELECT email FROM event_leads;
~~~

Mỗi vị trí cột phải có kiểu dữ liệu mà DBMS có thể xác định **kiểu chung tương thích**. Nếu không, cần chuyển kiểu tường minh một cách có chủ đích:

~~~sql
-- Hai kiểu INTEGER và NUMERIC có thể được
-- giải quyết thành một kiểu số chung trong PostgreSQL.
SELECT 1::INTEGER AS amount
UNION ALL
SELECT 2.50::NUMERIC AS amount;
~~~

Không nên ép chuỗi văn bản bất kỳ thành số chỉ để làm cho phép `UNION` chạy. Phép ép kiểu phải phù hợp với **ngữ nghĩa dữ liệu** và chính sách xử lý giá trị không hợp lệ.

### 10.2. Các cột ghép theo vị trí, không ghép theo tên

Ví dụ SQL hợp lệ nhưng **sai nghĩa**:

~~~sql
-- SAI NGỮ NGHĨA: hai cột bên phải bị đảo thứ tự.
SELECT email, campaign FROM web_leads
UNION ALL
SELECT campaign, email FROM event_leads;
~~~

Vì cả hai cột đều là `TEXT`, DBMS vẫn có thể thực thi, nhưng dữ liệu chiến dịch của nguồn sự kiện sẽ rơi vào cột `email` của kết quả, và ngược lại.

Phép tập hợp ghép **cột thứ nhất với cột thứ nhất**, **cột thứ hai với cột thứ hai**, không suy luận vị trí từ tên hoặc bí danh. Đây là lỗi rất nguy hiểm khi tích hợp hai nguồn có thứ tự cột khác nhau.

### 10.3. Tên cột đầu ra thường lấy theo vế trái

~~~sql
SELECT
    email AS contact_email,
    campaign AS marketing_campaign
FROM web_leads

UNION ALL

SELECT
    email AS address,
    campaign AS campaign_code
FROM event_leads

ORDER BY contact_email, marketing_campaign;
~~~

Tên các cột của toàn bộ kết quả ở ví dụ này là `contact_email` và `marketing_campaign` — được đặt bởi **truy vấn đầu tiên**. Bí danh của vế sau không làm đổi tên đầu ra.

Nên khai báo bí danh nhất quán và dùng đúng thứ tự cột trong mọi vế để người đọc dễ kiểm tra.

### 10.4. Không dùng SELECT * khi lược đồ nguồn có thể thay đổi

~~~sql
-- Dễ hỏng hoặc sai nghĩa nếu hai bảng có thay đổi cột.
SELECT * FROM web_leads
UNION ALL
SELECT * FROM event_leads;
~~~

Trong bộ bảng mẫu, cả hai bảng đều có `lead_id, email, campaign` nên câu này có thể chạy. Nhưng về nghiệp vụ nó có thể gây nhầm **ID cục bộ** giữa các nguồn. Khi một bảng thêm cột, thứ tự hoặc số cột thay đổi, truy vấn có thể thất bại hoặc ghép sai dữ liệu.

Ưu tiên **chọn cột rõ ràng**, thêm nhãn nguồn và chuyển kiểu khi cần thiết:

~~~sql
SELECT
    'web'::TEXT AS source_name,
    lead_id,
    email,
    campaign
FROM web_leads
UNION ALL
SELECT
    'event'::TEXT AS source_name,
    lead_id,
    email,
    campaign
FROM event_leads;
~~~

## 11. Thứ tự phép toán, dấu ngoặc, ORDER BY và LIMIT

### 11.1. Quy tắc ưu tiên trong PostgreSQL

Trong PostgreSQL, khi không có dấu ngoặc:

- `INTERSECT` được xử lý với **độ ưu tiên cao hơn** `UNION` và `EXCEPT`.
- `UNION` và `EXCEPT` có cùng mức ưu tiên và được kết hợp **từ trái sang phải**.

Ví dụ minh họa độc lập với các bảng:

~~~sql
-- Theo thứ tự ưu tiên: {1} UNION ({2} INTERSECT {2})
-- Kết quả: 1, 2.
SELECT 1 AS n
UNION
SELECT 2 AS n
INTERSECT
SELECT 2 AS n;
~~~

Khác với việc chủ ý đặt ngoặc:

~~~sql
-- ({1} UNION {2}) INTERSECT {2}
-- Kết quả: chỉ 2.
(SELECT 1 AS n
 UNION
 SELECT 2 AS n)
INTERSECT
SELECT 2 AS n;
~~~

Không nên để người đọc phải ghi nhớ thứ tự ưu tiên trong một truy vấn có nhiều phép tập hợp. **Dùng dấu ngoặc** để diễn đạt đúng ý đồ, nhất là khi kết hợp `INTERSECT` với `UNION` hoặc `EXCEPT`.

### 11.2. ORDER BY áp dụng ở cấp kết quả cuối

~~~sql
SELECT email, campaign FROM web_leads
UNION ALL
SELECT email, campaign FROM event_leads
ORDER BY email, campaign;
~~~

`ORDER BY email, campaign` ở cuối sắp xếp **toàn bộ kết quả** sau khi ghép. Không được suy luận rằng DBMS sẽ giữ thứ tự chèn của từng bảng hoặc thứ tự xuất hiện của các vế trong `UNION ALL` nếu không có điều kiện sắp xếp cuối cùng.

Nếu muốn hạn chế **kết quả tổng thể**:

~~~sql
SELECT email, campaign FROM web_leads
UNION ALL
SELECT email, campaign FROM event_leads
ORDER BY email, campaign
LIMIT 3;
~~~

`LIMIT 3` áp dụng **sau khi ghép và sắp xếp**; nó không lấy ba dòng từ mỗi nguồn. Khi không có `ORDER BY` xác định, `LIMIT` không bảo đảm ba dòng nào sẽ được chọn.

### 11.3. Nếu cần LIMIT riêng từng nguồn

Trong PostgreSQL, dùng các truy vấn con có dấu ngoặc để giới hạn **mỗi nhánh**:

~~~sql
-- Lấy hai lượt có lead_id lớn nhất trong mỗi nguồn,
-- rồi ghép thành tối đa bốn dòng.
(SELECT 'web'::TEXT AS source_name, lead_id, email
 FROM web_leads
 ORDER BY lead_id DESC
 LIMIT 2)
UNION ALL
(SELECT 'event'::TEXT AS source_name, lead_id, email
 FROM event_leads
 ORDER BY lead_id DESC
 LIMIT 2)
ORDER BY source_name, lead_id DESC;
~~~

Đây là hai quy tắc khác nhau:

- `LIMIT 2` **bên trong mỗi nhánh** quyết định nguồn cung cấp những dòng nào.
- `ORDER BY` **ngoài cùng** quyết định cách hiển thị các dòng sau khi kết hợp.

`lead_id` tăng trong ví dụ không nhất thiết là **thời gian thực của sự kiện**. Nếu yêu cầu “hai lượt mới nhất”, nên lưu thời điểm phù hợp và xác định cách xử lý các dòng trùng thời gian.

### 11.4. DISTINCT không tạo ra thứ tự

Kết quả từ `UNION` hoặc `SELECT DISTINCT` dù trông có vẻ được sắp xếp trong một số lần chạy vẫn **không có bảo đảm thứ tự** nếu thiếu `ORDER BY` ở cấp kết quả cần trả về.

Hãy xem **loại trùng** và **sắp xếp** là hai vấn đề riêng:

~~~sql
SELECT email
FROM web_leads
UNION
SELECT email
FROM event_leads
ORDER BY email;
~~~

Câu lệnh này vừa lấy email phân biệt, vừa yêu cầu sắp theo `email`. Một trong hai hành vi không tự bao hàm hành vi còn lại.

## 12. Phép tập hợp khác JOIN như thế nào?

### 12.1. Ghép dọc và ghép ngang

~~~text
UNION ALL / UNION / INTERSECT / EXCEPT
    So sánh hoặc ghép các DÒNG cùng cấu trúc cột.

JOIN
    Kết hợp dữ liệu từ các bảng theo ĐIỀU KIỆN LIÊN KẾT,
    thường tạo các dòng chứa cột từ nhiều nguồn.
~~~

Ví dụ:

~~~sql
-- Ghép dọc các lượt ghi nhận: 11 dòng.
SELECT email, campaign FROM web_leads
UNION ALL
SELECT email, campaign FROM event_leads;
~~~

Trong khi:

~~~sql
-- Ghép cặp những lượt có cùng email và campaign.
SELECT
    w.lead_id AS web_lead_id,
    e.lead_id AS event_lead_id,
    w.email,
    w.campaign
FROM web_leads AS w
JOIN event_leads AS e
  ON e.email = w.email
 AND e.campaign = w.campaign;
~~~

Với dữ liệu mẫu, `JOIN` trả **8 cặp dòng**, không phải hai dòng của `INTERSECT`:

- `(An,sql)`: 3 dòng website × 2 dòng sự kiện = **6 cặp**.
- `(Bình,sql)`: 1 × 2 = **2 cặp**.

Sự nhân dòng này **không tự là lỗi**: `JOIN` mô tả mọi cặp bản ghi phù hợp. Nhưng nếu người phát triển muốn biết “những email–chiến dịch xuất hiện ở cả hai nguồn” thì `INTERSECT` có thể biểu đạt mục đích trực tiếp hơn.

### 12.2. DISTINCT không phải thuốc chữa cho JOIN sai

Giả sử một truy vấn khách–đơn–dòng đơn vô tình nhân số dòng vì nối sai hoặc thiếu khóa. Thêm `DISTINCT` có thể làm kết quả **trông** đúng nhưng không giải quyết nguyên nhân:

- Một JOIN sai có thể ghép dữ liệu của **khách khác** hoặc **tenant khác**.
- `DISTINCT` có thể che sự nhân dòng nhưng không bảo đảm phép tính `SUM` hoặc `COUNT` trước đó đúng.
- Hai dòng trông giống nhau có thể đại diện cho **hai sự kiện hợp lệ** cần giữ lại.

Quy trình đúng là kiểm tra **khóa chính, khóa ngoại, bội số quan hệ và điều kiện JOIN**, rồi chỉ dùng `DISTINCT` nếu **kết quả phân biệt** thực sự là yêu cầu nghiệp vụ.

### 12.3. Khi nào UNION thay cho OR hoặc JOIN?

Một số truy vấn có thể viết bằng `WHERE cond1 OR cond2` hoặc ghép hai tập lọc bằng `UNION`. Chúng chỉ tương đương khi:

- Cả hai vế xét **đúng cùng nguồn bản ghi hoặc các tập được định nghĩa tương ứng**;
- Danh sách cột kết quả và cách xác định trùng phù hợp;
- Không có khác biệt về `NULL`, phép JOIN, `LIMIT` hoặc bộ lọc ở từng nhánh.

Ví dụ `UNION ALL` của hai bộ lọc trên cùng bảng sẽ trả **hai lần** một dòng thỏa cả hai điều kiện, trong khi một `WHERE cond1 OR cond2` đọc mỗi dòng của bảng nguồn một lần (trước các phép nhân dòng khác). Không nên thay hai cách viết cho nhau nếu chưa kiểm tra ngữ nghĩa đa tập.

## 13. Loại trùng ở truy vấn và ngăn trùng trong dữ liệu là hai bài toán

### 13.1. DISTINCT không tạo ràng buộc toàn vẹn

Ví dụ:

~~~sql
SELECT DISTINCT email
FROM web_leads;
~~~

chỉ trả một email An, dù bảng vẫn lưu **ba lượt** của An. `DISTINCT` **không xóa** các dòng gốc và không ngăn một lượt trùng khác được chèn vào sau.

Nếu nghiệp vụ yêu cầu một **liên hệ đã xác minh** chỉ xuất hiện một lần trong bảng danh bạ, có thể tạo một bảng riêng với khóa phù hợp:

~~~sql
CREATE TABLE verified_contacts (
    email TEXT PRIMARY KEY,
    verified_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

INSERT INTO verified_contacts (email)
VALUES ('an@example.test');

-- Với PostgreSQL: nếu email đã có, không tạo dòng thứ hai.
INSERT INTO verified_contacts (email)
VALUES ('an@example.test')
ON CONFLICT (email) DO NOTHING;
~~~

`PRIMARY KEY(email)` yêu cầu email **duy nhất và không NULL** trong bảng này. `ON CONFLICT` ở ví dụ xử lý tình huống đã tồn tại theo ràng buộc đó, không làm `web_leads` bớt dòng. Trong mô hình thật, email chỉ nên là khóa khi doanh nghiệp xác nhận nó là định danh hợp lệ, ổn định và phù hợp với chính sách dữ liệu cá nhân.

### 13.2. Chọn bản ghi nào để giữ cần quy tắc nghiệp vụ

Giả sử hai dòng có cùng email nhưng:

- Một dòng đã xác minh, dòng kia chưa.
- Một dòng vừa cập nhật địa chỉ, dòng kia là bản cũ.
- Một dòng thuộc tenant A, dòng kia thuộc tenant B.
- Hai dòng có cùng email nhưng là hai tài khoản được phép sử dụng địa chỉ liên hệ chung.

Chỉ dùng `DISTINCT email` không thể quyết định **nên giữ bản ghi nào**. Cần làm rõ:

1. Thực thể được nhận diện bởi **khóa nào**, trong **phạm vi nào**?
2. Bản ghi trùng có thực sự là **bản sao của cùng một sự kiện** hay là các sự kiện khác nhau?
3. Nếu chọn một bản đại diện, chọn theo **thời gian, mức xác minh, trạng thái hay nguồn ưu tiên**?
4. Có cần lưu **lịch sử, nguồn và lý do hợp nhất** để truy vết?
5. Nếu nhiều người cùng ghi, ràng buộc `UNIQUE` và transaction có bảo vệ đúng quy tắc không?

Khi không có câu trả lời, không nên xóa vật lý dữ liệu chỉ vì một truy vấn cho thấy các giá trị giống nhau.

### 13.3. Phân biệt ba hành động

| Hành động | Cơ chế thường dùng | Có thay đổi dữ liệu gốc không? |
|---|---|---|
| Chỉ hiển thị giá trị phân biệt | `SELECT DISTINCT` hoặc `UNION` | **Không** |
| Phát hiện và thống kê dòng lặp | `GROUP BY ... HAVING COUNT(*) > 1` | **Không** |
| Ngăn phát sinh dữ liệu trùng theo khóa | `PRIMARY KEY`, `UNIQUE`, kiểm tra giao dịch | **Có tác động đến thao tác ghi** |
| Hợp nhất hoặc xóa bản sao đã lưu | Quy trình sửa dữ liệu có kiểm soát, đối soát khóa, audit | **Có**, cần thiết kế và kiểm thử |

Trong nhiều DBMS, ràng buộc `UNIQUE` và `NULL` có những quy tắc riêng; ví dụ PostgreSQL mặc định có thể cho phép nhiều NULL ở cột UNIQUE, còn khóa chính không cho phép NULL. Đừng coi một cột `UNIQUE` nullable là khóa ứng viên bắt buộc theo nghĩa chặt.

## 14. Hiệu năng và cách lựa chọn phép toán

### 14.1. UNION ALL thường tránh công việc loại trùng

Về mặt logic, `UNION ALL` chỉ cần **giữ các dòng của hai truy vấn**, còn `UNION` phải nhận diện các dòng tương đương để giảm kết quả thành các giá trị phân biệt.

Trong PostgreSQL, tùy kế hoạch, thao tác loại trùng có thể dùng **sắp xếp/Unique** hoặc **băm/tổng hợp (hash)**. Đây có thể là công việc tốn bộ nhớ, CPU và I/O khi dữ liệu lớn.

Vì vậy, **nếu nghiệp vụ cần giữ tất cả lượt phát sinh**, `UNION ALL` thường là lựa chọn tự nhiên cả về ý nghĩa và chi phí. Nhưng không khẳng định mọi truy vấn `UNION ALL` đều nhanh hơn trong mọi hệ thống; còn phụ thuộc điều kiện lọc, kiểu dữ liệu, chỉ mục, mức song song và kế hoạch thực tế.

### 14.2. Chỉ chọn các cột cần thiết

So sánh:

~~~sql
-- Chỉ cần email và campaign để so trùng.
SELECT email, campaign FROM web_leads
UNION
SELECT email, campaign FROM event_leads;
~~~

với việc lấy thêm hàng chục cột dài từ hai bảng. Càng nhiều cột, mỗi dòng trung gian có thể càng rộng, số giá trị phân biệt cũng thay đổi. Một cột `lead_id` riêng theo nguồn có thể khiến các dòng vốn trùng theo email–chiến dịch **không còn trùng**.

Hãy xác định **định nghĩa dòng phân biệt** trước khi chọn cột, tránh dùng `SELECT *` chỉ vì tiện.

### 14.3. Lọc càng sớm càng phù hợp

Nếu chỉ phân tích chiến dịch `sql`:

~~~sql
SELECT email, campaign
FROM web_leads
WHERE campaign = 'sql'

UNION ALL

SELECT email, campaign
FROM event_leads
WHERE campaign = 'sql';
~~~

Từng nhánh chỉ trả dữ liệu cần dùng, cho phép bộ tối ưu có cơ hội giảm số dòng trung gian. Cần kiểm tra bộ lọc này **đúng ở cả hai nguồn** và không làm mất những dữ kiện phải giữ để trả lời câu hỏi.

### 14.4. Xem kế hoạch thực thi bằng EXPLAIN

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT email, campaign FROM web_leads
UNION
SELECT email, campaign FROM event_leads;

EXPLAIN (ANALYZE, BUFFERS)
SELECT email, campaign FROM web_leads
UNION ALL
SELECT email, campaign FROM event_leads;
~~~

Trong PostgreSQL, `ANALYZE` **thực thi truy vấn** để thu thập số đo; `BUFFERS` cung cấp thông tin truy cập vùng đệm. Với các câu `SELECT` minh họa, truy vấn không ghi dữ liệu, nhưng trên tập lớn vẫn có thể dùng tài nguyên đáng kể.

Nên quan sát số dòng thực, thuật toán loại trùng, thao tác sort/hash, bộ nhớ, thời gian và I/O thay vì đoán dựa trên tên toán tử. Với `INTERSECT`/`EXCEPT`, kiểm tra thêm tỷ lệ chồng lấn và kiểu dữ liệu để hiểu hiệu quả thực tế.

### 14.5. Chỉ mục không thay thế phép loại trùng

Chỉ mục trên `(campaign, email)` có thể giúp các truy vấn lọc hoặc sắp xếp theo hai cột ở một số workload, nhưng:

- Không tự biến `UNION ALL` thành `UNION`.
- Không tự bảo đảm hai nguồn không chứa cùng một email.
- Không luôn giúp `UNION` đạt hiệu năng tối ưu; DBMS còn phải xét kết quả của **cả hai nguồn**.
- Có thêm chi phí ghi và dung lượng, vì vậy cần dựa trên truy vấn thực tế.

Trước khi tạo chỉ mục mới, kiểm tra các khóa/chỉ mục đang có và yêu cầu đọc/ghi của ứng dụng.

## 15. Những lỗi thường gặp khi kết hợp kết quả

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Dùng `UNION` để ghép nhật ký sự kiện cần đủ mọi lượt. | Làm mất các lần xuất hiện trùng. | Dùng `UNION ALL` và mang theo ID/nguồn nếu cần nhận diện sự kiện. |
| Dùng `UNION ALL` cho danh sách cần phân biệt. | Kết quả có các dòng lặp ngoài mong muốn. | Chọn `UNION` hoặc `DISTINCT` trên đúng cột. |
| Nghĩ `UNION` loại trùng theo một cột đã chọn ngẫu nhiên. | Giữ các dòng khác nhau ở cột còn lại dù email giống nhau. | Xác định toàn bộ **cột đầu ra** tham gia so trùng. |
| Dùng `INTERSECT` để đếm số lần xuất hiện chồng lấn. | Chỉ còn mỗi dòng phân biệt một lần. | Dùng `INTERSECT ALL` hoặc đếm theo nhóm khi cần đa tập. |
| Đảo vế của `EXCEPT`. | Trả các dòng thiếu ở chiều ngược lại. | Ghi rõ nguồn “A trừ B”; kiểm tra cả hai chiều khi đối soát. |
| Dùng `EXCEPT` khi cần biết chênh lệch số lần. | Không thấy một dòng xuất hiện dư hai lần ở một nguồn. | Dùng `EXCEPT ALL` hoặc bảng thống kê số lần. |
| Đặt hai vế khác số cột. | Lỗi cú pháp/ngữ nghĩa tập hợp. | Chuẩn hóa danh sách cột trước khi kết hợp. |
| Chọn cột cùng kiểu nhưng khác thứ tự. | SQL chạy nhưng dữ liệu bị gán sai nghĩa. | Kiểm tra thứ tự cột từng vế bằng tên và kiểu. |
| Dựa vào ORDER BY của nhánh để mong toàn bộ kết quả có thứ tự. | Kết quả cuối không theo ý muốn. | Dùng `ORDER BY` ngoài cùng. |
| Đặt `LIMIT` cuối nhưng nghĩ áp cho từng vế. | Lấy sai số dòng từ mỗi nguồn. | Dùng truy vấn con có ngoặc nếu muốn giới hạn riêng. |
| Bỏ ngoặc khi phối hợp `INTERSECT` với `UNION`/`EXCEPT`. | Kết quả đổi do thứ tự ưu tiên. | Thêm ngoặc để thể hiện đúng logic. |
| Viết lại `INTERSECT` bằng JOIN `=` mà quên NULL. | Không khớp dòng NULL trong khi phép tập hợp có thể coi chúng trùng. | Hiểu ngữ nghĩa NULL và số lần nhân dòng. |
| Dùng `DISTINCT` để che JOIN sai. | Có thể tạo báo cáo “trông đúng” nhưng tổng hợp sai. | Kiểm tra quan hệ, khóa và điều kiện JOIN. |
| Dùng `COUNT(*)` rồi gọi là “số khách phân biệt”. | Đếm lượt ghi nhận thay vì danh tính. | Làm rõ khóa nghiệp vụ và dùng quy tắc phân biệt phù hợp. |
| Dùng `UNIQUE` khi bảng thực sự là nhật ký nhiều sự kiện. | Từ chối các sự kiện hợp lệ lặp theo email/chiến dịch. | Tách bảng sự kiện và bảng danh bạ duy nhất nếu cần. |

## 16. Bài tập thực hành và câu hỏi tự kiểm tra

### Bài 1. UNION và UNION ALL

Từ dữ liệu `web_leads` có 5 dòng và `event_leads` có 6 dòng, chọn cùng hai cột `email, campaign`. `UNION ALL` có bao nhiêu dòng? `UNION` có bao nhiêu dòng?

**Đáp án:** `UNION ALL` có **11** dòng. `UNION` có **5** cặp phân biệt.

### Bài 2. Chỉ phân biệt email

Cùng bộ dữ liệu, nếu chỉ chọn cột `email` rồi dùng `UNION`, còn bao nhiêu dòng? Vì sao khác với bài 1?

**Đáp án:** **4 email**: An, Bình, Chi và Dũng. Hai cặp của Bình khác chiến dịch nhưng cùng email nên bị gộp khi bỏ cột `campaign`.

### Bài 3. Tính INTERSECT và INTERSECT ALL

`(An,sql)` xuất hiện 3 lần ở website và 2 lần ở sự kiện. Nó xuất hiện bao nhiêu lần trong `INTERSECT` và `INTERSECT ALL`?

**Đáp án:** `INTERSECT` một lần; `INTERSECT ALL` **2 lần** do `min(3,2) = 2`.

### Bài 4. Tính EXCEPT và EXCEPT ALL

Vẫn với `(An,sql)` xuất hiện 3 lần ở website và 2 lần ở sự kiện. Trong `web EXCEPT event` và `web EXCEPT ALL event` có bao nhiêu dòng An/sql?

**Đáp án:** `EXCEPT` có **0** dòng An/sql vì dòng này có ở cả hai nguồn; `EXCEPT ALL` có **1** dòng do `max(3−2,0)=1`.

### Bài 5. Chiều của phép EXCEPT

Hãy viết truy vấn tìm những cặp email–chiến dịch có ở sự kiện nhưng không có ở website.

**Gợi ý đáp án:**

~~~sql
SELECT email, campaign FROM event_leads
EXCEPT
SELECT email, campaign FROM web_leads
ORDER BY email, campaign;
~~~

Kết quả có `(Bình,data)` và `(Dũng,sql)`.

### Bài 6. Phát hiện bản ghi trùng

Viết truy vấn trả `email, campaign` và **số lần xuất hiện** trong hai nguồn, chỉ giữ các cặp xuất hiện từ hai lần trở lên.

**Gợi ý đáp án:**

~~~sql
SELECT email, campaign, COUNT(*) AS occurrences
FROM (
    SELECT email, campaign FROM web_leads
    UNION ALL
    SELECT email, campaign FROM event_leads
) AS all_leads
GROUP BY email, campaign
HAVING COUNT(*) >= 2
ORDER BY occurrences DESC, email;
~~~

Kết quả: An/sql xuất hiện **5 lần**, Bình/sql **3 lần**.

### Bài 7. NULL có bị gộp trong UNION không?

Hai truy vấn đều trả đúng một dòng `NULL::TEXT`. `UNION` và `UNION ALL` có lần lượt bao nhiêu dòng? Điều này có mâu thuẫn với `NULL = NULL` trả UNKNOWN không?

**Đáp án:** `UNION` một dòng NULL, `UNION ALL` hai dòng NULL. Không mâu thuẫn: phép tập hợp có **quy tắc xác định dòng trùng** riêng với phép so sánh `=` trong `WHERE`.

### Bài 8. Ghép sai thứ tự cột

Câu lệnh sau có thể chạy trong PostgreSQL nhưng sai ý nghĩa ở điểm nào?

~~~sql
SELECT email, campaign FROM web_leads
UNION ALL
SELECT campaign, email FROM event_leads;
~~~

**Đáp án:** hai vế cùng có hai cột `TEXT`, nhưng cột đầu của kết quả sự kiện là chiến dịch, không phải email. Phép tập hợp ghép theo **vị trí**, không theo tên cột.

### Bài 9. Thứ tự ưu tiên

Hai biểu thức `A UNION (B INTERSECT C)` và `(A UNION B) INTERSECT C` có luôn tương đương không? Hãy dùng `A={1}, B={2}, C={2}` để chứng minh.

**Đáp án:** không. Biểu thức đầu trả `{1,2}`; biểu thức sau chỉ trả `{2}`. Trong PostgreSQL, `INTERSECT` ưu tiên cao hơn `UNION` nếu không đặt ngoặc.

### Bài 10. UNION và JOIN có giống nhau không?

Vì sao JOIN giữa hai nguồn trên `email, campaign` trả **8 cặp bản ghi**, trong khi `INTERSECT` chỉ có **2 cặp phân biệt**?

**Đáp án:** JOIN tạo **mọi cặp dòng khớp**: An/sql có `3 × 2 = 6` cặp; Bình/sql có `1 × 2 = 2` cặp. `INTERSECT` trả **mỗi cặp giá trị phân biệt tối đa một lần**.

### Bài 11. Giữ bản ghi mới nhất

Muốn chọn bản ghi mới nhất của mỗi email, có thể chỉ dùng `DISTINCT email, campaign` không? Cần thông tin gì?

**Gợi ý đáp án:** không. `DISTINCT` không lựa chọn theo thời gian. Cần **thời điểm phát sinh/cập nhật đáng tin**, quy tắc hòa khi trùng thời gian, và có thể dùng `ROW_NUMBER() OVER (PARTITION BY email ORDER BY occurred_at DESC, event_id DESC)` để chọn dòng hạng 1.

### Bài 12. DISTINCT có giải quyết trùng trong bảng không?

Bảng `web_leads` có ba dòng của An/sql. Chạy `SELECT DISTINCT email, campaign` trả một dòng An/sql. Điều gì xảy ra nếu ngay sau đó có thêm một lượt An/sql?

**Đáp án:** bảng gốc có thêm lượt ghi nhận; truy vấn DISTINCT vẫn trả một cặp An/sql nếu các giá trị tương đương. Nó **không ngăn INSERT** hay sửa dữ liệu gốc.

### Bài 13. Lựa chọn cú pháp cho nhật ký hệ thống

Một ứng dụng ghép log từ ba máy chủ để đếm tổng số sự kiện. Có nên dùng `UNION` mặc định không?

**Đáp án:** thường **không**. Nếu mỗi sự kiện phải được tính, dùng `UNION ALL` và giữ ID/nguồn/thời điểm thích hợp. Nếu có **sự kiện thực sự bị gửi lặp** do retry, việc khử trùng phải dựa trên **định danh sự kiện và hợp đồng idempotency**, không chỉ trùng một vài cột log.

### Bài 14. Đếm số khách phân biệt

Một nhân viên thống kê nói “Có 11 người quan tâm” vì `UNION ALL` trả 11 dòng. Kết luận có đúng không? Nếu đếm theo email, kết quả là bao nhiêu và có thể khẳng định đó là số người không?

**Đáp án:** 11 là **số lượt ghi nhận** trên bộ mẫu, không chứng minh có 11 người. Có **4 email phân biệt**, nhưng số email cũng không tự chứng minh số con người vì một người có thể dùng nhiều email hoặc một email được dùng chung.

### Bài 15. Chọn phép toán phù hợp

Ghép các nguồn dữ liệu để xây dựng ba báo cáo:

1. Tất cả lượt nhập khách, kể cả trùng.
2. Danh sách cặp `(email,campaign)` có ở ít nhất một nguồn, không trùng.
3. Danh sách cặp `(email,campaign)` có ở cả hai nguồn, không trùng.

**Đáp án:** lần lượt dùng **`UNION ALL`**, **`UNION`**, **`INTERSECT`** trên cùng danh sách cột.

## 17. Ghi nhớ

1. **SQL SELECT thường tạo đa tập**, nên các dòng có thể lặp. **`DISTINCT`** trả dòng phân biệt trong **kết quả** chứ không xóa dữ liệu nguồn.
2. **`UNION ALL`** giữ số lần xuất hiện, còn **`UNION`** loại trùng trên **toàn bộ các cột kết quả**.
3. **`INTERSECT`** lấy dòng chung của hai kết quả; **`EXCEPT`** lấy dòng phía trái không có ở phía phải. Hai phép này mặc định trả các dòng phân biệt.
4. Với các biến thể **`ALL`**: số lần hợp là `a+b`, giao là `min(a,b)`, và hiệu trái–phải là `max(a−b,0)`.
5. Các phép tập hợp cần **cùng số cột, kiểu tương thích và thứ tự cột đúng**. Tên cột đầu ra thường lấy từ vế đầu; dữ liệu được so theo **vị trí**, không theo tên.
6. Trong phép loại trùng, **NULL ở cùng vị trí có thể được coi tương đương**, khác với phép `NULL = NULL` trả UNKNOWN; `COUNT(*)`, `COUNT(column)` và `COUNT(DISTINCT column)` cũng có mục đích khác nhau.
7. **`ORDER BY` cuối cùng** mới bảo đảm thứ tự kết quả; **ngoặc** quyết định phạm vi `LIMIT` và thứ tự phép toán. Trong PostgreSQL, `INTERSECT` ưu tiên cao hơn `UNION`/`EXCEPT`.
8. **Phép tập hợp ghép/so sánh dòng theo chiều dọc; JOIN tạo các tổ hợp dòng theo điều kiện liên kết**. Đừng dùng DISTINCT để che giấu JOIN sai.
9. Chọn `UNIQUE`, khóa và quy trình đối soát khi cần **bảo vệ dữ liệu lúc ghi**. Nếu chỉ cần danh sách phân biệt cho báo cáo, `DISTINCT` hoặc phép tập hợp thường đủ.
10. Trước khi tối ưu, hãy xác định **bản ghi trùng nghĩa là gì về nghiệp vụ**, đo dữ liệu và kế hoạch thực thi; chỉ dùng `UNION` thay `UNION ALL` khi mục tiêu thực sự yêu cầu loại trùng.
