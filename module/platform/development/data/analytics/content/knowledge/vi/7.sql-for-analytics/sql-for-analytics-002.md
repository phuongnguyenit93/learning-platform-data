# Truy xuất, lọc và sắp xếp các giao dịch đủ điều kiện ghi nhận

## Mục tiêu học tập

Trong chương **SQL cho phân tích** của module **DATA_ANALYTICS**, dữ liệu đầu vào đúng quyết định trực tiếp chất lượng các phân tích sau đó. Trước khi dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc hay dự báo, ta phải xác định **giao dịch nào được đưa vào tập phân tích**.

Sau bài này, người học có thể:

1. Viết truy vấn **SELECT – FROM – WHERE – ORDER BY** để truy xuất, lọc và sắp xếp giao dịch theo một định nghĩa đủ điều kiện cụ thể.
2. Chuyển quy tắc kinh doanh thành điều kiện SQL rõ ràng về **trạng thái, số tiền, giao dịch thử nghiệm, xóa logic, thời gian và đối tượng**.
3. Dùng khoảng thời gian **đóng ở đầu, mở ở cuối** cùng múi giờ nghiệp vụ để tránh bỏ sót hoặc đếm thừa giao dịch.
4. Phân biệt **NULL**, điều kiện **AND/OR**, thứ tự sắp xếp, giới hạn kết quả và việc đếm trùng sau khi nối bảng.
5. Đối soát tập giao dịch đã lọc bằng số dòng, tổng giá trị và kiểm tra ngoại lệ trước khi tính KPI hoặc bàn giao cho Python/R.

> **Phạm vi bài học:** “Giao dịch đủ điều kiện ghi nhận” dưới đây là **quy tắc giả lập phục vụ luyện SQL**, không phải chính sách kế toán hoặc quy tắc ghi nhận doanh thu áp dụng cho mọi doanh nghiệp. Trong công việc thật, cần lấy quy tắc từ bộ phận nghiệp vụ và định nghĩa dữ liệu đã được phê duyệt.

## 1. Bắt đầu từ câu hỏi kinh doanh

Giả sử một nền tảng cho thuê muốn trả lời:

**“Liệt kê các giao dịch thanh toán hợp lệ đã hoàn tất đối soát trong tháng 10/2026 theo giờ Việt Nam, mới nhất trước; đồng thời tính số giao dịch và tổng giá trị để lập báo cáo.”**

Nếu chỉ viết câu lệnh lấy mọi dòng trong bảng, kết quả có thể lẫn:

- Giao dịch còn chờ hoặc thất bại.
- Giao dịch thử nghiệm của đội phát triển.
- Giao dịch có giá trị bằng 0 hoặc không có số tiền.
- Bản ghi đã bị xóa logic.
- Giao dịch thuộc tháng trước hoặc tháng sau do không thống nhất múi giờ.
- Dòng bị nhân đôi vì một giao dịch có nhiều dòng chi tiết hoặc lịch sử trạng thái.

Người phân tích nên chốt **đại lượng đích** và **đơn vị dữ liệu** trước khi viết SQL.

| Thành phần cần chốt | Định nghĩa **giả lập** dùng trong bài |
| --- | --- |
| Đơn vị quan sát | Một giao dịch thanh toán duy nhất, định danh bởi **transaction_id** |
| Đối tượng | Giao dịch thuộc môi trường vận hành thực tế, không phải thử nghiệm |
| Trạng thái | **status = 'settled'** tại ảnh chụp dữ liệu của lần lập báo cáo |
| Giá trị | **amount_vnd > 0**, đơn vị đồng Việt Nam |
| Xóa logic | **deleted_at IS NULL** |
| Thời điểm ghi nhận vận hành | **settled_at**, kiểu timestamp có thông tin múi giờ |
| Khoảng thời gian | Từ **00:00 ngày 01/10/2026** đến **trước 00:00 ngày 01/11/2026**, theo **Asia/Ho_Chi_Minh** |
| Sắp xếp | **settled_at giảm dần**, dùng **transaction_id giảm dần** để phá hòa |
| Kết quả | Danh sách giao dịch đủ điều kiện, số giao dịch, tổng **amount_vnd** |

Trong một hệ thống thanh toán thật, một giao dịch có thể đã settled rồi sau đó được hoàn tiền, điều chỉnh hoặc đảo bút toán. Cần quy định rõ muốn theo dõi **trạng thái hiện tại**, **trạng thái tại ngày chốt** hay **sự kiện phát sinh trong kỳ**. Bài học giả định bảng đang phản ánh **trạng thái tại cùng một ngày chốt** và đã được đối soát. Nếu cần số liệu kế toán hoặc doanh thu thuần, thường phải xét thêm bút toán ghi nhận, hoàn tiền, phí và quy tắc có hiệu lực theo thời điểm; không thể tự suy ra chúng chỉ từ status.

## 2. Dữ liệu minh họa và cấu trúc bảng

Giả sử bảng **payment_transactions** chứa **đúng một dòng cho mỗi transaction_id**, các thời điểm đã được lưu dưới dạng **TIMESTAMPTZ**, và dữ liệu bên dưới là ảnh chụp giả lập nhất quán.

| Cột | Kiểu dữ liệu tham khảo trong PostgreSQL | Ý nghĩa |
| --- | --- | --- |
| **transaction_id** | TEXT hoặc VARCHAR | Định danh duy nhất của giao dịch |
| **customer_id** | TEXT hoặc VARCHAR | Mã khách hàng, giữ nguyên số 0 ở đầu nếu có |
| **settled_at** | TIMESTAMPTZ | Thời điểm giao dịch hoàn tất đối soát; có thể NULL |
| **status** | TEXT | Ví dụ: settled, pending, refunded |
| **amount_vnd** | NUMERIC(18, 2) | Giá trị giao dịch tính theo VND |
| **is_test** | BOOLEAN | Cờ giao dịch thử nghiệm |
| **deleted_at** | TIMESTAMPTZ | Thời điểm xóa logic; NULL nghĩa là chưa xóa |

Dữ liệu giả lập dưới đây dùng ký hiệu **Z** để chỉ UTC; dấu **—** nghĩa là **NULL**:

| transaction_id | customer_id | settled_at (UTC) | status | amount_vnd | is_test | deleted_at |
| --- | --- | --- | --- | ---: | --- | --- |
| T001 | 000111 | 2026-09-30 16:59:59Z | settled | 100.000 | false | — |
| T002 | 000124 | 2026-09-30 17:00:00Z | settled | 150.000 | false | — |
| T003 | 000007 | 2026-10-10 03:00:00Z | settled | 200.000 | false | — |
| T004 | 000555 | — | pending | 100.000 | false | — |
| T005 | 000628 | 2026-10-17 01:00:00Z | settled | 900.000 | true | — |
| T006 | 000725 | 2026-10-18 04:00:00Z | settled | 0 | false | — |
| T007 | 000826 | 2026-10-22 09:00:00Z | settled | 320.000 | false | 2026-10-23 00:00:00Z |
| T008 | 091250 | 2026-10-31 16:59:59Z | settled | 250.000 | false | — |
| T009 | 120000 | 2026-10-31 17:00:00Z | settled | 170.000 | false | — |
| T010 | 000955 | 2026-10-25 12:00:00Z | refunded | 450.000 | false | — |

Các dòng này độc lập với mọi ví dụ dữ liệu ở bài khác. Không dùng chúng để suy ra số liệu thực tế của doanh nghiệp.

**Điều đáng chú ý:** T002 ở thời điểm UTC **30/09 lúc 17:00**, nhưng tại Việt Nam là **01/10 lúc 00:00**; T009 ở UTC **31/10 lúc 17:00**, tức **01/11 lúc 00:00** tại Việt Nam. Truy vấn lọc theo chuỗi ngày UTC mà không chuyển đổi sẽ sai phạm vi tháng.

## 3. Truy xuất với SELECT và FROM

Một truy vấn SQL đơn giản:

~~~sql
SELECT
    transaction_id,
    customer_id,
    settled_at,
    status,
    amount_vnd
FROM payment_transactions;
~~~

Trong đó:

- **SELECT** xác định các cột cần lấy ra.
- **FROM** chỉ ra bảng nguồn.
- Mỗi dòng hiện vẫn là một giao dịch theo giả định cấu trúc bảng.

Tránh dùng **SELECT \*** trong báo cáo chính thức khi không cần thiết: thao tác này có thể kéo theo cột dữ liệu không liên quan, cột nhạy cảm và làm đầu ra thay đổi khi cấu trúc bảng thay đổi. Chọn chính xác các cột cần cho câu hỏi phân tích.

**SELECT không tự đảm bảo thứ tự**; kết quả có thể xuất hiện khác nhau giữa hai lần chạy nếu không có ORDER BY.

### SELECT và tính toán cột

Có thể tạo tên cột dễ hiểu bằng bí danh **AS**, ví dụ:

~~~sql
SELECT
    transaction_id,
    amount_vnd AS settled_amount_vnd
FROM payment_transactions;
~~~

Bí danh chỉ đổi **tên cột trong kết quả**; nó không sửa dữ liệu gốc. Chỉ dùng tên **settled_amount_vnd** nếu bản ghi thực sự thỏa điều kiện settled, hoặc khi đã giải thích rằng đây là cột cần lọc trước khi diễn giải. Một bí danh đẹp không thay thế cho quy tắc lọc đúng.

## 4. WHERE: biến quy tắc đủ điều kiện thành SQL

**WHERE** quyết định những dòng nào được giữ lại **trước** khi sắp xếp hoặc tổng hợp. Các điều kiện thường dùng:

| Điều kiện SQL | Mục đích |
| --- | --- |
| **status = 'settled'** | Chỉ lấy giao dịch theo trạng thái cho phép |
| **amount_vnd > 0** | Loại giá trị 0 hoặc âm theo hợp đồng ví dụ |
| **is_test IS FALSE** | Loại giao dịch thử nghiệm, không nhận nhầm cờ thiếu |
| **deleted_at IS NULL** | Loại giao dịch bị xóa logic |
| **settled_at >= thời_điểm_đầu** | Bao gồm đúng ranh giới đầu kỳ |
| **settled_at < thời_điểm_cuối** | Loại đúng ranh giới đầu kỳ kế tiếp |

### 4.1. Lọc theo trạng thái và giá trị

~~~sql
SELECT
    transaction_id,
    customer_id,
    settled_at,
    amount_vnd
FROM payment_transactions
WHERE status = 'settled'
  AND amount_vnd > 0
  AND is_test IS FALSE
  AND deleted_at IS NULL;
~~~

Dấu **AND** yêu cầu một dòng thỏa **tất cả** điều kiện. Đây mới là phần lọc theo trạng thái, tiền và cờ kỹ thuật; truy vấn này **chưa giới hạn tháng 10**.

Không nên đổi thành **OR** giữa các tiêu chí đủ điều kiện:

~~~sql
-- SAI với quy tắc của bài: một trong các tiêu chí cũng được giữ.
WHERE status = 'settled'
   OR amount_vnd > 0;
~~~

Với OR, một giao dịch pending có giá trị dương có thể được giữ dù không settled.

### 4.2. Khi thật sự cần AND kết hợp OR

Nếu nghiệp vụ cho phép **một trong nhiều trạng thái**, dùng **IN** hoặc dấu ngoặc rõ ràng. Ví dụ minh họa cú pháp, **không thuộc quy tắc settled-only của bài**:

~~~sql
WHERE status IN ('settled', 'partially_settled')
  AND amount_vnd > 0;
~~~

Tương đương với:

~~~sql
WHERE (status = 'settled' OR status = 'partially_settled')
  AND amount_vnd > 0;
~~~

Không viết thiếu dấu ngoặc như:

~~~sql
-- DỄ SAI: AND có độ ưu tiên cao hơn OR.
WHERE status = 'settled'
   OR status = 'partially_settled'
  AND amount_vnd > 0;
~~~

Dòng có status settled nhưng amount_vnd bằng 0 vẫn có thể lọt qua mẫu truy vấn thiếu ngoặc. Hãy dùng dấu ngoặc khi quy tắc nghiệp vụ có cả **AND** và **OR**, dù đã biết quy tắc ưu tiên toán tử.

### 4.3. NULL khác với số 0 hoặc chuỗi rỗng

Trong SQL, **NULL** là giá trị chưa biết hoặc không có dữ liệu theo nghĩa của cột, không bằng số 0 hay chuỗi rỗng. Các biểu thức so sánh thông thường với NULL trả về **UNKNOWN**; WHERE chỉ giữ các dòng có điều kiện nhận giá trị **TRUE**.

- **deleted_at IS NULL** đúng nghĩa là chưa có thời điểm xóa logic.
- **settled_at >= ...** không giữ dòng có settled_at bằng NULL.
- **amount_vnd > 0** không giữ dòng có amount_vnd bằng NULL.
- **is_test IS FALSE** loại cả **TRUE** lẫn **NULL**; vì thế là lựa chọn thận trọng nếu không muốn tự coi cờ thiếu là dữ liệu sản xuất.

Không dùng **deleted_at = NULL** hoặc **deleted_at <> NULL**; chúng không kiểm tra NULL như ý muốn. Khi quy tắc yêu cầu loại dòng có giá trị thiếu, có thể đặt điều kiện **IS NOT NULL** tường minh để tăng tính dễ đọc, dù một số phép so sánh đã tự loại UNKNOWN.

Khi nghiệp vụ cho phép cờ NULL được coi là false, phải có quy tắc được phê duyệt trước khi dùng **COALESCE(is_test, FALSE)**. Tự coi dữ liệu thiếu là dữ liệu thật có thể làm KPI bị lệch.

## 5. Lọc thời gian theo đúng múi giờ và ranh giới kỳ

### 5.1. Khoảng đầu đóng, cuối mở

Để lấy toàn bộ **tháng 10/2026 theo giờ Việt Nam**, dùng:

\[
[\,\text{2026-10-01 00:00:00 tại Việt Nam},
\text{2026-11-01 00:00:00 tại Việt Nam}\,).
\]

Khoảng này có nghĩa:

- **>=** thời điểm đầu tháng: **bao gồm** đúng giao dịch lúc 00:00:00 ngày 01/10.
- **<** thời điểm đầu tháng sau: **không bao gồm** giao dịch lúc 00:00:00 ngày 01/11.

Cách này an toàn với timestamp có phần mili/vi giây, và có thể ghép nhiều tháng liền nhau mà không tạo khoảng trùng hoặc khoảng hở.

Tránh biểu thức dạng **settled_at <= '2026-10-31 23:59:59'** vì dữ liệu thực có thể mang phần giây thập phân sau 23:59:59. Tránh dùng **BETWEEN** cho toàn khoảng tháng nếu điểm cuối là đầu tháng sau, vì BETWEEN bao gồm cả hai đầu và sẽ đếm thừa giao dịch ở đúng thời điểm đầu tháng 11.

### 5.2. Ví dụ PostgreSQL với TIMESTAMPTZ

Trong ví dụ, **settled_at** được lưu ở dạng TIMESTAMPTZ. Cú pháp PostgreSQL **AT TIME ZONE** sau đây hiểu mốc đầu và cuối là giờ địa phương Việt Nam rồi chuyển sang thời điểm tuyệt đối để so sánh:

~~~sql
SELECT
    transaction_id,
    customer_id,
    settled_at,
    amount_vnd
FROM payment_transactions
WHERE status = 'settled'
  AND amount_vnd > 0
  AND is_test IS FALSE
  AND deleted_at IS NULL
  AND settled_at >= (
      TIMESTAMP '2026-10-01 00:00:00'
      AT TIME ZONE 'Asia/Ho_Chi_Minh'
  )
  AND settled_at < (
      TIMESTAMP '2026-11-01 00:00:00'
      AT TIME ZONE 'Asia/Ho_Chi_Minh'
  )
ORDER BY
    settled_at DESC,
    transaction_id DESC;
~~~

Ở thời điểm của ví dụ, giờ Việt Nam là **UTC+07:00**, nên hai mốc tương đương:

| Mốc nghiệp vụ (Asia/Ho_Chi_Minh) | Thời điểm UTC tương ứng |
| --- | --- |
| 01/10/2026 00:00:00 | 30/09/2026 17:00:00Z |
| 01/11/2026 00:00:00 | 31/10/2026 17:00:00Z |

Dữ liệu trả về từ ví dụ, theo thứ tự sắp xếp đã khai báo:

| Thứ tự | transaction_id | settled_at (UTC) | amount_vnd | Giải thích |
| ---: | --- | --- | ---: | --- |
| 1 | **T008** | 2026-10-31 16:59:59Z | 250.000 | Sát cuối tháng theo giờ Việt Nam, **vẫn thuộc kỳ** |
| 2 | **T003** | 2026-10-10 03:00:00Z | 200.000 | Trong tháng, hợp lệ |
| 3 | **T002** | 2026-09-30 17:00:00Z | 150.000 | Đúng 00:00 ngày 01/10 tại Việt Nam, **được lấy** |

**T001** bị loại vì trước mốc đầu; **T009** bị loại vì đúng mốc đầu tháng 11; T004 chưa settled, T005 là giao dịch test, T006 có giá trị bằng 0, T007 đã xóa logic, T010 có trạng thái refunded. Mỗi dòng bị loại theo **quy tắc minh họa** chứ không mặc nhiên bị loại ở mọi báo cáo tài chính.

Lưu ý với các hệ quản trị khác PostgreSQL: kiểu timestamp, thao tác timezone và cú pháp literal có thể khác; hãy xác nhận timezone lưu trữ thực tế của cột. Nếu cột là **TIMESTAMP không có múi giờ**, không được tự coi đó là UTC mà không kiểm tra hợp đồng dữ liệu nguồn.

### 5.3. Vì sao không chỉ lọc theo tháng?

Ví dụ dễ sai:

~~~sql
-- Không chốt năm, và có thể làm khó việc sử dụng chỉ mục thời gian.
WHERE EXTRACT(MONTH FROM settled_at) = 10;
~~~

Cách này có thể lẫn **tháng 10 của nhiều năm**, chịu ảnh hưởng múi giờ mà timestamp đang được diễn giải, và có thể khiến cơ sở dữ liệu không dùng được chỉ mục thời gian thông thường theo cách hiệu quả.

Ưu tiên **so sánh trực tiếp cột thời gian với hai ranh giới được chuẩn hóa**, thay vì áp dụng hàm chuyển tháng trên từng dòng trong WHERE.

## 6. ORDER BY: sắp xếp có thể dự đoán

Cú pháp tổng quát:

~~~sql
SELECT
    transaction_id,
    settled_at,
    amount_vnd
FROM payment_transactions
WHERE status = 'settled'
ORDER BY
    settled_at DESC,
    transaction_id DESC;
~~~

- **ASC**: tăng dần; **DESC**: giảm dần.
- **ORDER BY settled_at DESC** đưa thời điểm mới hơn lên trước.
- **ORDER BY transaction_id DESC** là **khóa phá hòa** khi hai giao dịch có cùng settled_at.

Nếu yêu cầu là “giao dịch mới nhất”, phải định nghĩa **mới nhất theo thời điểm nào**: tạo giao dịch, bắt đầu thanh toán, settled, hay được cập nhật lần cuối. Dùng **created_at** thay cho **settled_at** mà không giải thích sẽ đổi thứ tự nghiệp vụ.

### 6.1. Sắp xếp ổn định và LIMIT

Để xem 2 giao dịch hợp lệ mới nhất, thêm **LIMIT** vào sau ORDER BY:

~~~sql
SELECT
    transaction_id,
    settled_at,
    amount_vnd
FROM payment_transactions
WHERE status = 'settled'
  AND amount_vnd > 0
  AND is_test IS FALSE
  AND deleted_at IS NULL
  AND settled_at >= (
      TIMESTAMP '2026-10-01 00:00:00'
      AT TIME ZONE 'Asia/Ho_Chi_Minh'
  )
  AND settled_at < (
      TIMESTAMP '2026-11-01 00:00:00'
      AT TIME ZONE 'Asia/Ho_Chi_Minh'
  )
ORDER BY settled_at DESC, transaction_id DESC
LIMIT 2;
~~~

Theo dữ liệu giả lập, truy vấn trả **T008, T003**. **LIMIT không làm thay đổi định nghĩa đủ điều kiện**, nhưng làm thay đổi **độ đầy đủ của danh sách trả về**. Nếu muốn tính tổng giá trị cho toàn tháng, đừng tính từ **2 dòng đầu tiên** rồi gọi đó là tổng tháng.

Không dùng LIMIT mà **bỏ ORDER BY** để lấy “giao dịch mới nhất”; SQL không bảo đảm thứ tự tự nhiên của bảng. Nếu **settled_at** có thể NULL trong danh sách được sắp xếp, cần quy tắc rõ như **NULLS LAST** (PostgreSQL). Truy vấn đầy đủ của bài vốn đã loại NULL nhờ điều kiện thời gian.

### 6.2. Phân trang và dữ liệu thay đổi

**LIMIT ... OFFSET ...** phù hợp cho khám phá tập nhỏ. Tuy nhiên, khi có giao dịch mới chèn vào hoặc trạng thái thay đổi giữa các lần tải trang, danh sách có thể lặp hoặc bỏ sót giao dịch.

Khi cần phân trang ổn định cho khối dữ liệu lớn, có thể dùng **keyset pagination** theo hai khóa sắp xếp và giữ cùng một ảnh chụp dữ liệu. Ví dụ điều kiện trang tiếp theo theo thứ tự giảm dần, với tham số lấy từ bản ghi cuối trang trước:

~~~sql
-- Phần điều kiện bổ sung cho truy vấn đã lọc đủ điều kiện.
AND (settled_at, transaction_id)
    < (:last_settled_at, :last_transaction_id)
ORDER BY settled_at DESC, transaction_id DESC
LIMIT 100;
~~~

Đây là **đoạn điều kiện minh họa**, không phải câu SQL hoàn chỉnh đứng riêng. Cú pháp tuple so sánh và tham số có thể phụ thuộc hệ quản trị hoặc thư viện. **Keyset** không tự giải quyết thay đổi lịch sử nếu dữ liệu bị chỉnh sửa trong khi phân trang; khi cần kết quả lặp lại được, hãy sử dụng snapshot, giao dịch đọc nhất quán hoặc bảng trích xuất tại cùng thời điểm chốt.

## 7. Đối soát số lượng và tổng tiền sau lọc

Danh sách 3 dòng chưa đủ để bàn giao cho người dùng nghiệp vụ. Cần tổng hợp **trên đúng tập giao dịch đủ điều kiện**.

### 7.1. Dùng CTE để tái sử dụng bộ lọc

~~~sql
WITH eligible_transactions AS (
    SELECT
        transaction_id,
        customer_id,
        settled_at,
        amount_vnd
    FROM payment_transactions
    WHERE status = 'settled'
      AND amount_vnd > 0
      AND is_test IS FALSE
      AND deleted_at IS NULL
      AND settled_at >= (
          TIMESTAMP '2026-10-01 00:00:00'
          AT TIME ZONE 'Asia/Ho_Chi_Minh'
      )
      AND settled_at < (
          TIMESTAMP '2026-11-01 00:00:00'
          AT TIME ZONE 'Asia/Ho_Chi_Minh'
      )
)
SELECT
    COUNT(*) AS transaction_count,
    COUNT(DISTINCT transaction_id) AS distinct_transaction_count,
    SUM(amount_vnd) AS total_amount_vnd,
    ROUND(AVG(amount_vnd), 2) AS avg_amount_vnd
FROM eligible_transactions;
~~~

Đầu ra kỳ vọng theo bộ dữ liệu giả lập:

| transaction_count | distinct_transaction_count | total_amount_vnd | avg_amount_vnd |
| ---: | ---: | ---: | ---: |
| **3** | **3** | **600.000** | **200.000,00** |

Ý nghĩa:

- **COUNT(*)**: tổng số dòng đã giữ lại.
- **COUNT(DISTINCT transaction_id)**: số định danh giao dịch duy nhất; nếu hai con số khác nhau thì cần xem vì sao dữ liệu một giao dịch thành nhiều dòng.
- **SUM(amount_vnd)**: tổng giá trị **của các giao dịch thỏa quy tắc ví dụ**, không tự được diễn giải là doanh thu kế toán.
- **AVG(amount_vnd)**: giá trị trung bình trên một dòng giao dịch hợp lệ.

**Thứ tự đúng về mặt mục tiêu là:** xác định tập hợp hợp lệ → đếm/tính tổng trên **toàn tập** → sắp xếp/giới hạn danh sách khi cần xem mẫu. Đừng lấy 100 dòng đầu rồi dùng kết quả đó làm số tổng của cả kỳ.

### 7.2. Gắn lý do loại trừ để kiểm tra tiêu chí

Trong bước khám phá và đối soát, có thể phân nhóm nguyên nhân loại trừ. Ví dụ **một nguyên nhân ưu tiên cho mỗi dòng**:

~~~sql
SELECT
    transaction_id,
    CASE
        WHEN status IS DISTINCT FROM 'settled'
            THEN 'invalid_status'
        WHEN amount_vnd IS NULL OR amount_vnd <= 0
            THEN 'invalid_amount'
        WHEN is_test IS DISTINCT FROM FALSE
            THEN 'test_or_unknown_flag'
        WHEN deleted_at IS NOT NULL
            THEN 'soft_deleted'
        WHEN settled_at IS NULL
            THEN 'missing_settlement_time'
        WHEN settled_at < (
            TIMESTAMP '2026-10-01 00:00:00'
            AT TIME ZONE 'Asia/Ho_Chi_Minh'
        )
            THEN 'before_period'
        WHEN settled_at >= (
            TIMESTAMP '2026-11-01 00:00:00'
            AT TIME ZONE 'Asia/Ho_Chi_Minh'
        )
            THEN 'after_period'
        ELSE 'eligible'
    END AS eligibility_reason
FROM payment_transactions
ORDER BY transaction_id;
~~~

**CASE** dừng ở nhánh đúng đầu tiên, nên bảng trên ghi **nguyên nhân ưu tiên** theo thứ tự kiểm tra, không ghi tất cả nguyên nhân. Nếu một giao dịch vừa test vừa ngoài kỳ, chỉ một lý do được gán. Muốn kiểm toán toàn bộ tiêu chí, hãy trả về **từng cờ Boolean riêng** rồi tổng hợp số lỗi theo cờ.

Đoạn truy vấn dùng **IS DISTINCT FROM** của PostgreSQL để xử lý so sánh với NULL một cách rõ ràng. Việc liệt kê mã lý do giúp phát hiện lỗi hợp đồng dữ liệu trước khi kết luận KPI thay đổi.

## 8. Ranh giới giữa “đủ điều kiện ghi nhận” và khái niệm kế toán

Cụm từ **“ghi nhận”** dễ có nhiều nghĩa. Cần chọn đúng một nghĩa cho báo cáo:

| Câu hỏi cần trả lời | Ngày dùng để lọc có thể là | Điều kiện cần xem |
| --- | --- | --- |
| Bao nhiêu giao dịch được **tạo** trong kỳ? | created_at | Trạng thái khi tạo, giao dịch tạo thử, trùng mã |
| Bao nhiêu giao dịch **settled** trong kỳ? | settled_at | Trạng thái/sự kiện settled, điều kiện môi trường, tiền tệ |
| Bao nhiêu tiền **nhận** trong kỳ? | captured_at hoặc sổ đối soát tiền | Giao dịch tiền, đối soát, phí, hoàn tiền |
| Doanh thu nào được **ghi nhận kế toán** trong kỳ? | Ngày bút toán/sự kiện thỏa chính sách kế toán | Nghĩa vụ cung cấp dịch vụ, hoàn tiền, bút toán điều chỉnh và quy tắc doanh thu |

**Bài học này dùng quy tắc settled theo dữ liệu giả lập.** Không tự đổi tên **SUM(amount_vnd)** thành “doanh thu thuần” khi chưa có logic kế toán và hoàn tiền tương ứng.

Ngoài ra, bảng có **status hiện tại** không nhất thiết tái hiện đúng **status tại ngày chốt trước đây**. Một giao dịch từng settled nhưng được refunded ở thời điểm sau có thể không còn là settled ở snapshot hiện tại. Để báo cáo kỳ trước có khả năng tái lập, có thể cần:

- bảng lịch sử sự kiện có **thời điểm hiệu lực**;
- snapshot dữ liệu ở ngày chốt;
- bản ghi bút toán không bị ghi đè;
- hoặc logic trạng thái **as-of** được thống nhất với chủ sở hữu dữ liệu.

Người phân tích cần nêu rõ **nguồn là snapshot hay trạng thái sống**, và liệu báo cáo quá khứ có được tính lại khi có hoàn tiền, điều chỉnh hoặc sự kiện đến muộn.

## 9. Những bẫy SQL thường gặp

| Lỗi | Hệ quả | Cách tránh |
| --- | --- | --- |
| Không thống nhất điều kiện hợp lệ | KPI giữa các nhóm dùng tập giao dịch khác nhau | Viết bảng điều kiện nghiệp vụ trước truy vấn |
| Lọc theo ngày UTC khi nghiệp vụ dùng giờ Việt Nam | Sai giao dịch sát ranh giới ngày/tháng | Chuẩn hóa mốc thời gian theo Asia/Ho_Chi_Minh |
| Dùng cuối kỳ bao gồm toàn bộ giây 23:59:59 | Bỏ sót bản ghi có phần giây thập phân | Dùng **>= đầu kỳ, < đầu kỳ kế tiếp** |
| Dùng OR khi cần tất cả tiêu chí | Giao dịch thất bại hoặc thử nghiệm lọt vào | Dùng AND và dấu ngoặc cho các nhóm điều kiện |
| Dùng **= NULL** | Không lọc giá trị thiếu như mong muốn | Dùng **IS NULL / IS NOT NULL** |
| Dùng **SELECT \*** không kiểm soát | Lấy thừa cột, khó kiểm tra schema | Chọn rõ các cột cần thiết |
| Sắp xếp thiếu khóa phá hòa | Thứ tự không ổn định khi timestamp trùng | ORDER BY thời gian và ID duy nhất |
| Dùng **LIMIT** trước khi tính KPI | Chỉ tổng hợp mẫu giao dịch đầu tiên | Tổng hợp trên tập đầy đủ, LIMIT cho danh sách xem |
| Join giao dịch với nhiều sự kiện con rồi **SUM(amount_vnd)** | Số dòng và tổng tiền bị nhân lên | Xác định grain; tổng hợp hoặc khử trùng trước khi join |
| Dùng **DISTINCT** để che lỗi nhân bản | Có thể che vấn đề chất lượng và làm mất bản ghi hợp lệ | Kiểm tra khóa giao dịch và quan hệ nối bảng |
| Tin vào trạng thái hiện tại để tái lập kỳ cũ | Báo cáo quá khứ thay đổi khi có điều chỉnh | Ghi rõ snapshot/as-of và lịch sử trạng thái |
| Nối mã khách hàng bị mất số 0 | Không tìm được khách hoặc phân khúc sai | Giữ customer_id dạng TEXT từ đầu tới cuối |

### Thực hành có tính tái lập

Trước khi bàn giao kết quả cho bước EDA hoặc thống kê bằng Python/R, nên lưu **truy vấn**, **tham số kỳ**, **múi giờ**, **phiên bản hoặc thời điểm snapshot**, **đơn vị phân tích** và **kiểm tra số dòng/tổng tiền**. Nếu cần cùng báo cáo chạy hàng tháng, hãy tham số hóa **start_at**, **end_at**, tránh sửa tay nhiều chỗ.

Dùng **tham số ràng buộc kiểu** trong thư viện truy vấn thay vì ghép chuỗi SQL trực tiếp từ dữ liệu nhập của người dùng. Việc này giảm rủi ro SQL injection và giúp công cụ quản lý dấu nháy, kiểu thời gian đúng cách.

Về hiệu năng, lọc theo khoảng thời gian và những cột chọn lọc có thể hưởng lợi từ chỉ mục phù hợp. Tuy nhiên, thiết kế index phụ thuộc dữ liệu thật và kế hoạch chạy; không tự tạo index trên môi trường vận hành chỉ dựa vào ví dụ này. Kiểm tra kế hoạch truy vấn và số dòng thực tế khi cần tối ưu.

## 10. Kết nối SQL với Python/R và quyết định kinh doanh

Sau khi truy vấn trả về đúng danh sách giao dịch đủ điều kiện, ta có thể:

- Dùng **Python/pandas** hoặc **R/dplyr** để xem phân phối số tiền, ngoại lệ, xu hướng theo ngày và phân khúc khách.
- Kiểm định khác biệt giá trị giao dịch giữa các nhóm với đơn vị, mẫu số và độ bất định được xác định trước.
- Phân tích A/B test bằng **người dùng được phân nhóm** nếu estimand ở cấp người, thay vì mặc định từng giao dịch là quan sát độc lập.
- Dự báo số giao dịch theo ngày hoặc GMV theo tuần, trên dữ liệu đã chốt và được chia tập kiểm tra theo thứ tự thời gian.

Lưu ý **một người có thể có nhiều giao dịch**. Trong thử nghiệm mà phân nhóm theo người, các giao dịch của cùng người thường không độc lập. Phải lập bảng phân tích theo đơn vị phù hợp với estimand trước khi chạy kiểm định. SQL lấy đúng giao dịch là điều kiện cần, chưa đủ để kết luận nhân quả hoặc dự báo đáng tin cậy.

### Sơ đồ luồng công việc

~~~mermaid
flowchart TD
    A["Câu hỏi kinh doanh"] --> B["Định nghĩa giao dịch đủ điều kiện"]
    B --> C["Chốt thời gian, múi giờ, trạng thái, cờ test"]
    C --> D["SQL: SELECT + FROM + WHERE"]
    D --> E["Đối soát số dòng, ID, SUM và ngoại lệ"]
    E --> F["ORDER BY và LIMIT khi xem danh sách"]
    E --> G["Bảng phân tích cho Python/R"]
    G --> H["EDA, kiểm định, phân khúc hoặc dự báo"]
    H --> I["Kết luận và khuyến nghị có giới hạn rõ"]
~~~

## 11. Bài tập thực hành

Tất cả bài tập dùng **duy nhất bảng giả lập gồm T001–T010** và quy tắc đủ điều kiện của mục 1. Không cộng dữ liệu với ví dụ ở những bài học khác.

### Bài 1 — Đọc và lọc điều kiện

Theo quy tắc settled, amount_vnd > 0, không phải test, chưa bị xóa và settled trong tháng 10/2026 theo giờ Việt Nam:

1. Liệt kê ID đủ điều kiện.
2. Tính tổng số giao dịch và tổng amount_vnd.
3. Nêu nguyên nhân chính khiến T001, T004, T005, T006, T007, T009, T010 bị loại.

### Bài 2 — Ranh giới thời gian

Giải thích vì sao T002 **được tính trong tháng 10** dù settled_at UTC nằm ở ngày 30/09, và vì sao T009 **không thuộc tháng 10** dù settled_at UTC nằm trong ngày 31/10.

### Bài 3 — ORDER BY và LIMIT

Viết truy vấn lấy **hai giao dịch đủ điều kiện có settled_at mới nhất**. Nếu hai giao dịch có cùng settled_at, dùng transaction_id để sắp xếp quyết định. Kết quả theo dữ liệu mẫu là gì?

### Bài 4 — Tìm lỗi SQL

Xem truy vấn:

~~~sql
SELECT *
FROM payment_transactions
WHERE status = 'settled'
   OR amount_vnd > 0
  AND is_test = FALSE
ORDER BY settled_at DESC
LIMIT 10;
~~~

Hãy chỉ ra **ít nhất bốn** vấn đề nếu mục tiêu là danh sách giao dịch đủ điều kiện ghi nhận toàn tháng 10/2026 tại Việt Nam.

### Bài 5 — Tập dữ liệu cho thử nghiệm

Giả sử nhóm sản phẩm muốn đánh giá tác động giao diện B lên **xác suất một người hoàn tất ít nhất một giao dịch hợp lệ trong 7 ngày sau phân nhóm**. Vì sao không thể lấy các giao dịch đủ điều kiện ở trên làm **toàn bộ mẫu số** của tỷ lệ chuyển đổi? Cần thêm bảng hoặc đơn vị dữ liệu nào?

### Gợi ý tự đối chiếu

1. **Bài 1:** Tập đúng là **T002, T003, T008**, số lượng **3**, tổng **600.000 VND**. T001 trước kỳ; T004 pending/settled_at NULL; T005 test; T006 amount = 0; T007 xóa logic; T009 đầu kỳ sau; T010 status refunded.
2. **Bài 2:** Việt Nam là UTC+7 trong ví dụ. **2026-09-30 17:00:00Z = 2026-10-01 00:00:00** tại Việt Nam, thuộc đầu kỳ đóng. **2026-10-31 17:00:00Z = 2026-11-01 00:00:00** tại Việt Nam, là đầu kỳ sau nên bị loại.
3. **Bài 3:** Dùng **đầy đủ WHERE**, sau đó **ORDER BY settled_at DESC, transaction_id DESC LIMIT 2**. Kết quả **T008, T003**.
4. **Bài 4:** Dùng **OR** sai nghĩa; thiếu điều kiện **deleted_at IS NULL**; thiếu giới hạn **settled_at theo tháng và múi giờ Việt Nam**; **SELECT \*** có thể lấy thừa cột; **ORDER BY** thiếu khóa phá hòa; **LIMIT 10** làm danh sách không đầy đủ nếu kỳ có nhiều hơn 10 giao dịch; **is_test = FALSE** cũng loại NULL nhưng cần quy định rõ chính sách cờ thiếu.
5. **Bài 5:** Mẫu số là **toàn bộ người dùng đủ điều kiện được phân A/B**, kể cả người **không phát sinh giao dịch**. Cần bảng phân nhóm người dùng, timestamp phân nhóm, cửa sổ theo dõi và quy tắc định nghĩa chuyển đổi một lần mỗi người. Tập giao dịch hợp lệ chỉ cung cấp **một phần thông tin để xác định tử số**.

## Kết luận

Để truy xuất các giao dịch đủ điều kiện ghi nhận, hãy viết rõ **quy tắc nghiệp vụ**, chọn **đúng cấp dữ liệu**, dùng **SELECT** lấy cột cần thiết, **WHERE** lọc các điều kiện và khoảng thời gian theo múi giờ, rồi **ORDER BY** để sắp xếp ổn định. Kiểm tra **COUNT, DISTINCT, SUM** trên **toàn tập** trước khi dùng LIMIT để xem danh sách. Một tập giao dịch được lọc và đối soát tốt là nền tảng để tiếp tục phân tích bằng Python hoặc R và đưa ra khuyến nghị kinh doanh có căn cứ.
