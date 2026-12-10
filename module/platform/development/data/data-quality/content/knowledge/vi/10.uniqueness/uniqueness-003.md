# Kiểm tra trùng lặp toàn bộ bản ghi và trùng lặp theo khóa

Trong **DATA_QUALITY**, một bảng có thể chứa nhiều dòng hợp lệ về định dạng nhưng vi phạm **tính duy nhất (uniqueness)**. Có hai tình huống đặc biệt dễ bị gộp nhầm: **hai bản ghi mang cùng toàn bộ nội dung nghiệp vụ**, và **hai bản ghi cùng khóa nhưng có giá trị thuộc tính khác nhau**. Tình huống thứ nhất có thể phát sinh khi một batch được nạp lại; tình huống thứ hai có thể là lỗi đồng bộ, một bản cập nhật chưa được hợp nhất, hoặc dữ liệu thực sự mâu thuẫn.

Ví dụ, hai dòng có cùng `order_id = O101`, cùng khách hàng, số tiền và trạng thái là **trùng nội dung nghiệp vụ**. Trong khi đó, hai dòng có `order_id = O102` nhưng một dòng ghi 200.000 VND, dòng kia ghi 250.000 VND là **trùng theo khóa kèm xung đột nội dung**. Chỉ tìm các dòng giống hệt nhau sẽ bỏ sót trường hợp O102.

Bài thuộc chương **Tính duy nhất** hướng dẫn định nghĩa đúng phạm vi trùng lặp, kiểm tra **toàn bộ bản ghi** và **theo khóa đơn/khóa kết hợp**, đo số nhóm và số dòng bị ảnh hưởng bằng **PostgreSQL/Java 17**, rồi liên hệ với các chiều **đầy đủ, hợp lệ, chính xác, nhất quán và kịp thời** trong giám sát pipeline. Mục tiêu không chỉ là phát hiện bản ghi trùng, mà còn biết **khi nào có thể hợp nhất và khi nào phải giữ nguyên để điều tra**.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **trùng bản ghi hoàn toàn theo các cột được chọn**, **trùng khóa**, **trùng khóa nhưng xung đột nội dung** và **các sự kiện giống nhau nhưng hợp lệ**.
2. Xác định **grain**, khóa tự nhiên, khóa thay thế, khóa kết hợp, phạm vi thời gian và chính sách so sánh trước khi kiểm tra uniqueness.
3. Tính đúng **số nhóm trùng**, **số bản ghi thuộc nhóm trùng** và **số bản ghi dư so với một bản ghi/nhóm**, kèm mẫu số rõ ràng.
4. Dùng PostgreSQL với `GROUP BY`, `HAVING`, `COUNT(DISTINCT ...)`, `ROW_NUMBER()` và `IS NOT DISTINCT FROM` khi cần.
5. Dùng Java 17 phát hiện trùng nội dung và trùng khóa mà không làm mất thông tin khi một khóa có nhiều phiên bản.
6. Chọn chiến lược khử trùng phù hợp cho **snapshot, event log, CDC và dữ liệu nhiều nguồn**, đồng thời ghi nhận lỗi để đối soát, cảnh báo và xử lý có kiểm soát.

## 2. “Trùng” luôn phụ thuộc vào đơn vị quan sát

Trước khi viết `SELECT DISTINCT`, phải trả lời: **mỗi dòng biểu diễn cái gì, và tập nào được kỳ vọng là duy nhất?**

| Loại bảng | Grain đúng | Khóa có thể cần duy nhất | Khi nào hai dòng có cùng mã không phải lỗi? |
|---|---|---|---|
| **Ảnh chụp đơn hàng hiện hành** | Một đơn hàng ở một snapshot đã chốt | `(snapshot_id, order_id)` hoặc `order_id` trong phạm vi một snapshot | Không được lặp trong cùng snapshot theo hợp đồng |
| **Lịch sử phiên bản đơn hàng** | Một phiên bản của một đơn | `(order_id, entity_version)` | Một đơn có nhiều phiên bản hợp lệ |
| **Luồng sự kiện** | Một lần phát sinh sự kiện nghiệp vụ | `event_id` hoặc `(source_id, event_id)` | Một đơn có nhiều event khác nhau |
| **Dòng hàng trong đơn** | Một mặt hàng/dòng trong đơn | `(order_id, line_no)` | `order_id` lặp ở các dòng hàng là bình thường |
| **Thanh toán** | Một lần thử thanh toán hoặc quyết toán | `payment_attempt_id`, `settlement_id` tùy nghiệp vụ | Một đơn có thể thử thanh toán nhiều lần |
| **Khách hàng đa nguồn** | Một hồ sơ khách hàng thuộc namespace cụ thể | `(source_system, customer_id)` hoặc ID toàn cục đã đối soát | Cùng ID dạng chuỗi ở hai nguồn có thể là hai người khác |

**Quy tắc trọng tâm:** không được gọi một dòng là “trùng theo khóa” nếu chưa xác định **khóa của đơn vị quan sát**. Ví dụ, `order_id` **không phải** khóa duy nhất của bảng `order_items` vì một đơn có nhiều sản phẩm.

Trong bài, ta sử dụng **bảng ảnh chụp đơn hàng hiện hành**, mỗi `order_id` được kỳ vọng xuất hiện **đúng một lần**. Khi đó, lặp `order_id` là ứng viên vi phạm uniqueness, bất kể hai dòng giống nhau hay khác nhau.

## 3. Hai định nghĩa trùng lặp cần tách riêng

### 3.1. Trùng toàn bộ nội dung nghiệp vụ (exact business-row duplicate)

Hai dòng là **trùng nội dung nghiệp vụ** khi **mọi trường thuộc bộ cột so sánh đã thống nhất đều tương đương**:

\[
\text{same\_payload}(a,b)=
(a.order\_id=b.order\_id)\land
(a.customer\_id=b.customer\_id)\land
(a.amount\_vnd=b.amount\_vnd)\land
(a.status=b.status)
\]

Trong ví dụ, bộ cột so sánh là **`order_id, customer_id, amount_vnd, status`**. Các trường như `row_id`, `file_name`, `load_batch_id`, `ingested_at` là **metadata nạp dữ liệu**; chúng có thể khác nhau dù sự kiện hoặc nội dung nghiệp vụ bị nạp lặp.

Nếu kiểm tra “trùng mọi cột vật lý” và đưa `row_id` duy nhất vào phép so sánh, gần như **không có dòng nào được báo trùng**. Vì vậy thuật ngữ **“trùng toàn bộ bản ghi” phải được quy định rõ là toàn bộ cột nào**. Có hai phép kiểm tra khác nhau:

- **Physical exact duplicate:** giống mọi cột lưu trữ được chọn, kể cả metadata nếu hợp đồng yêu cầu.
- **Business-payload exact duplicate:** giống toàn bộ trường nghiệp vụ sau chuẩn hóa đã phê duyệt, bỏ qua metadata kỹ thuật không làm thay đổi ý nghĩa.

Trong pipeline chất lượng, cách thứ hai thường hữu ích khi muốn tìm **nội dung nghiệp vụ bị nạp lại**; cách thứ nhất hữu ích trong những trường hợp kiểm toán bản sao vật lý. Đừng dùng hai tỷ lệ dưới cùng một tên chỉ số.

### 3.2. Trùng theo khóa (key duplicate)

Hai dòng **trùng theo khóa** nếu khóa dự kiến duy nhất bằng nhau trong **phạm vi đã định**, dù các thuộc tính còn lại khác.

Ví dụ:

| Dòng A | Dòng B | Trùng payload? | Trùng `order_id`? |
|---|---|---|---|
| O101, C01, 100000, PAID | O101, C01, 100000, PAID | **Có** | **Có** |
| O102, C02, 200000, PAID | O102, C02, 250000, PAID | **Không** | **Có** |
| O103, C03, 100000, PAID | O108, C08, 100000, PAID | **Không** | **Không** |
| O104, C04, 0, PENDING | O104, C04, 0, PAID | **Không** | **Có** |

**Trùng nội dung nghiệp vụ là một trường hợp con của trùng khóa** khi các cột so sánh gồm chính khóa đó, khóa không NULL và chúng được xét trên cùng phạm vi. Chiều ngược lại **không đúng**: trùng khóa có thể có giá trị mâu thuẫn.

### 3.3. “Trùng gần giống” là bài toán khác

Hai tên khách hàng `"Nguyen Van An"` và `"Nguyễn Văn An"` có thể nói về cùng người, nhưng cũng có thể là hai người khác nhau. Fuzzy matching, entity resolution hoặc record linkage chỉ tạo **ứng viên trùng thực thể**; cần bằng chứng và chính sách về ngưỡng tin cậy trước khi gộp. Không được dùng việc hai tên giống nhau để khẳng định **trùng khóa** khi chưa có ID thực thể đáng tin.

## 4. Hợp đồng kiểm tra tính duy nhất

Một **rule contract** giúp SQL, Java và dashboard đưa ra kết quả có thể giải thích:

| Thuộc tính | Ví dụ |
|---|---|
| **Rule ID / version** | `dq.orders.current_uniqueness.v1` |
| **Entity / grain** | Một đơn hàng trong snapshot hiện hành |
| **Tập áp dụng** | `orders_current` đã chốt ngày 09/12/2026 |
| **Business key** | `order_id`, bắt buộc không NULL |
| **Khóa kỹ thuật** | `row_id`, chỉ dùng để truy vết dòng |
| **Exact-payload columns** | `order_id, customer_id, amount_vnd, status` |
| **Equivalence policy** | So sánh sau chuẩn hóa đã công bố; không tự loại dấu, không tự đổi chữ hoa |
| **NULL policy** | Thiếu `order_id` → completeness FAIL và key uniqueness UNKNOWN |
| **Time / scope** | Snapshot ID, thời điểm chốt, hệ thống nguồn và tenant |
| **Kết quả** | Nhóm trùng, dòng thuộc nhóm trùng, dòng dư, trùng khóa xung đột |
| **Owner / severity / action** | Chủ dữ liệu xác nhận, cách ly khi khóa xung đột ảnh hưởng quyết định |

Với **khóa kết hợp**, ví dụ `(tenant_id, order_id)`, phải so sánh **tất cả thành phần** sau khi kiểm tra tính đầy đủ và kiểu dữ liệu. Khóa `O100` của tenant A không tự động là cùng đơn với `O100` của tenant B.

Không nên đo uniqueness trên kết quả `SELECT DISTINCT` đã loại bản ghi trùng rồi mới tính tỷ lệ: như vậy lỗi đã bị che trước lúc đánh giá.

## 5. Bộ dữ liệu minh họa: mười ba dòng, bảy khóa hợp lệ phân biệt

Xét bảng snapshot đơn hàng với các trường nghiệp vụ `order_id`, `customer_id`, `amount_vnd` và `status`. `row_id` là định danh **dòng được nạp**, luôn khác nhau. Hợp đồng yêu cầu mỗi `order_id` **không NULL** và chỉ xuất hiện **một lần** trong snapshot.

| row_id | order_id | customer_id | amount_vnd | status | Nhận xét |
|---|---|---|---:|---|---|
| R01 | O101 | C01 | 100000 | PAID | Dòng thứ nhất của O101 |
| R02 | O101 | C01 | 100000 | PAID | **Trùng toàn bộ payload** với R01 |
| R03 | O102 | C02 | 200000 | PAID | Bản thứ nhất của O102 |
| R04 | O102 | C02 | 250000 | PAID | **Trùng khóa, số tiền khác R03** |
| R05 | O103 | C03 | 100000 | PAID | Khóa duy nhất; trùng số tiền với R01 nhưng không trùng bản ghi |
| R06 | O104 | C04 | 0 | PENDING | Khóa duy nhất |
| R07 | O105 | C05 | 90000 | PAID | Bản thứ nhất của O105 |
| R08 | O105 | C05 | 90000 | PAID | Trùng payload với R07 |
| R09 | O105 | C05 | 90000 | PAID | Trùng payload với R07/R08 |
| R10 | O106 | C06 | 70000 | PAID | Khóa duy nhất |
| R11 | O107 | C07 | 150000 | PAID | Bản thứ nhất của O107 |
| R12 | O107 | C07 | 150000 | PENDING | **Trùng khóa, trạng thái khác R11** |
| R13 | *NULL* | C08 | 70000 | PAID | **Thiếu khóa**, chưa chấm key uniqueness |

Có ba kết luận cần phân biệt:

1. **Trùng payload:** hai nhóm O101 (2 dòng) và O105 (3 dòng), tổng **5 dòng thuộc nhóm trùng**, **3 dòng dư** nếu giả định cần giữ đúng một dòng cho mỗi nhóm.
2. **Trùng theo khóa:** bốn nhóm O101, O102, O105, O107; tổng **9 dòng thuộc nhóm khóa lặp** trên 12 dòng có khóa; **5 dòng dư** so với một dòng/khóa.
3. **Khóa bị thiếu:** R13 không có `order_id`. Đây là **FAIL của completeness/required-key**, còn phép đánh giá uniqueness của chính khóa ấy là **UNKNOWN**, không tự cho là PASS.

Trong hai nhóm O102 và O107, nội dung khác nhau; **không có căn cứ để chọn ngay dòng nào đúng**. Cần đối chiếu trạng thái hiệu lực, phiên bản nguồn, event log hoặc chứng từ.

## 6. Đo trùng lặp: nhóm, dòng bị ảnh hưởng và dòng dư

Giả sử một nhóm trùng có `n` dòng, với `n > 1`:

- **Số nhóm trùng:** nhóm này đóng góp **1**.
- **Số dòng thuộc nhóm trùng (affected rows):** đóng góp **n**; mọi dòng trong nhóm cần được kiểm tra.
- **Số dòng dư (excess rows):** đóng góp **n − 1**, trong giả định **một dòng là đủ** cho một đơn vị quan sát.
- **Số khóa phân biệt:** mỗi nhóm khóa không NULL đóng góp **1**, bất kể số lần xuất hiện.

Với O105 có ba dòng, **không phải ba nhóm trùng**: đó là **một nhóm trùng**, **ba dòng bị ảnh hưởng** và **hai dòng dư**.

### 6.1. Các chỉ số trên bộ dữ liệu 13 dòng

| Chỉ số | Công thức / mẫu số | Kết quả |
|---|---|---:|
| Tổng dòng snapshot | `COUNT(*)` | **13** |
| Dòng có khóa không NULL | 13 − 1 | **12** |
| Độ phủ khóa | 12/13 | **92,31%** |
| Số `order_id` khác nhau, không NULL | `COUNT(DISTINCT order_id)` | **7** |
| Nhóm trùng payload | O101, O105 | **2 nhóm** |
| Dòng thuộc nhóm trùng payload | 2 + 3 | **5 dòng** |
| Dòng dư theo payload | (2 − 1) + (3 − 1) | **3 dòng** |
| Tỷ lệ dòng thuộc nhóm trùng payload | 5/13 | **38,46%** |
| Tỷ lệ dòng dư theo payload | 3/13 | **23,08%** |
| Nhóm trùng khóa | O101, O102, O105, O107 | **4 nhóm** |
| Dòng thuộc nhóm khóa lặp | 2 + 2 + 3 + 2 | **9 dòng** |
| Dòng dư theo khóa | 1 + 1 + 2 + 1 | **5 dòng** |
| Tỷ lệ dòng thuộc nhóm khóa lặp | 9/12 | **75,00%** |
| Tỷ lệ dòng dư theo khóa | 5/12 | **41,67%** |
| Tỷ lệ dòng có khóa duy nhất | 3/12 (O103, O104, O106) | **25,00%** |
| Nhóm khóa có payload xung đột | O102, O107 | **2 nhóm** |

**38,46% khác 23,08%; 75% khác 41,67%.** Tỷ lệ đầu tiên ở mỗi cặp đo **dòng bị ảnh hưởng**, còn tỷ lệ thứ hai đo **lượng dư**. Không đặt cùng tên “duplicate rate” mà không ghi phương pháp.

Nếu hệ thống chấp nhận đúng một dòng/khóa, số dòng dư theo khóa còn có thể được tính **12 − 7 = 5**. Công thức này chỉ hợp lệ khi **mỗi khóa không NULL xác định một đối tượng duy nhất**. Không áp công thức cho bảng history/event log, nơi một khóa nghiệp vụ có thể xuất hiện hợp lệ nhiều lần.

## 7. Thực hành PostgreSQL: tạo tập dữ liệu mẫu

Đoạn mã dưới đây chạy trong **một session PostgreSQL**. Bảng tạm chỉ phục vụ bài tập, không thay đổi dữ liệu sản xuất.

~~~sql
CREATE TEMP TABLE dq_demo_orders (
    row_id TEXT PRIMARY KEY,
    order_id TEXT,
    customer_id TEXT,
    amount_vnd BIGINT,
    status TEXT
);

INSERT INTO dq_demo_orders
    (row_id, order_id, customer_id, amount_vnd, status)
VALUES
    ('R01','O101','C01',100000,'PAID'),
    ('R02','O101','C01',100000,'PAID'),
    ('R03','O102','C02',200000,'PAID'),
    ('R04','O102','C02',250000,'PAID'),
    ('R05','O103','C03',100000,'PAID'),
    ('R06','O104','C04',     0,'PENDING'),
    ('R07','O105','C05', 90000,'PAID'),
    ('R08','O105','C05', 90000,'PAID'),
    ('R09','O105','C05', 90000,'PAID'),
    ('R10','O106','C06', 70000,'PAID'),
    ('R11','O107','C07',150000,'PAID'),
    ('R12','O107','C07',150000,'PENDING'),
    ('R13', NULL,'C08', 70000,'PAID');
~~~

**Không tạo `UNIQUE(order_id)` ngay trong bảng tạm:** chủ ý ở đây là lưu các bản ghi lỗi để thực hành phát hiện. Với bảng phục vụ ứng dụng thật, ràng buộc duy nhất phải được triển khai sau khi làm rõ **grain**, xử lý dữ liệu đã trùng và chiến lược nạp đồng thời.

### 7.1. Truy vấn trùng toàn bộ nội dung nghiệp vụ

~~~sql
SELECT
    order_id, customer_id, amount_vnd, status,
    COUNT(*) AS rows_in_group,
    COUNT(*) - 1 AS excess_rows,
    STRING_AGG(row_id, ', ' ORDER BY row_id) AS row_ids
FROM dq_demo_orders
GROUP BY order_id, customer_id, amount_vnd, status
HAVING COUNT(*) > 1
ORDER BY order_id;
~~~

Kết quả:

| order_id | customer_id | amount_vnd | status | rows_in_group | excess_rows | row_ids |
|---|---|---:|---|---:|---:|---|
| O101 | C01 | 100000 | PAID | 2 | 1 | R01, R02 |
| O105 | C05 | 90000 | PAID | 3 | 2 | R07, R08, R09 |

SQL **`GROUP BY` đặt các giá trị NULL vào cùng nhóm cho mục đích nhóm hóa**. Nếu có hai dòng cùng tất cả các cột payload được chọn, bao gồm cùng vị trí NULL, chúng có thể xuất hiện trong một nhóm trùng payload. Tuy nhiên, **độ đầy đủ của các trường bắt buộc** vẫn cần được kiểm tra riêng.

Để so sánh hai dòng có chứa NULL trong một truy vấn JOIN, có thể dùng `IS NOT DISTINCT FROM` thay cho `=`; cách so sánh này xem hai giá trị NULL là **không khác nhau**. Ví dụ:

~~~sql
SELECT a.row_id AS left_row, b.row_id AS right_row
FROM dq_demo_orders AS a
JOIN dq_demo_orders AS b
  ON a.row_id < b.row_id
 AND a.order_id IS NOT DISTINCT FROM b.order_id
 AND a.customer_id IS NOT DISTINCT FROM b.customer_id
 AND a.amount_vnd IS NOT DISTINCT FROM b.amount_vnd
 AND a.status IS NOT DISTINCT FROM b.status
ORDER BY a.row_id, b.row_id;
~~~

Truy vấn theo **cặp dòng** sẽ trả (R01, R02) và **ba cặp** giữa R07/R08/R09. **Ba cặp không đồng nghĩa ba nhóm**; phép self-join có thể tạo số dòng tăng theo `n(n−1)/2`, nên không dùng số cặp thay cho số nhóm trùng ở bảng lớn.

### 7.2. Truy vấn trùng theo khóa và tách nhóm xung đột

~~~sql
SELECT
    order_id,
    COUNT(*) AS rows_for_key,
    COUNT(DISTINCT ROW(customer_id, amount_vnd, status))
        AS distinct_payload_variants,
    STRING_AGG(row_id, ', ' ORDER BY row_id) AS row_ids,
    CASE
        WHEN COUNT(DISTINCT ROW(customer_id, amount_vnd, status)) = 1
            THEN 'SAME_BUSINESS_PAYLOAD'
        ELSE 'CONFLICTING_BUSINESS_PAYLOAD'
    END AS key_group_type
FROM dq_demo_orders
WHERE order_id IS NOT NULL
GROUP BY order_id
HAVING COUNT(*) > 1
ORDER BY order_id;
~~~

Kết quả mong đợi:

| order_id | rows_for_key | distinct_payload_variants | row_ids | key_group_type |
|---|---:|---:|---|---|
| O101 | 2 | 1 | R01, R02 | SAME_BUSINESS_PAYLOAD |
| O102 | 2 | 2 | R03, R04 | CONFLICTING_BUSINESS_PAYLOAD |
| O105 | 3 | 1 | R07, R08, R09 | SAME_BUSINESS_PAYLOAD |
| O107 | 2 | 2 | R11, R12 | CONFLICTING_BUSINESS_PAYLOAD |

**Chú ý:** `COUNT(DISTINCT ROW(...))` tính các **tổ hợp thuộc tính còn lại**, không chỉ từng cột riêng lẻ. Đây là phép so sánh **các biến thể nội dung dưới cùng một khóa**, hữu ích để xác định nhóm cần đối soát. Nếu nghiệp vụ cho phép một số thuộc tính thay đổi theo thời gian, cần kiểm tra **phiên bản và snapshot** trước khi gọi chúng là mâu thuẫn.

Không viết `HAVING COUNT(DISTINCT order_id)>1` trong mỗi nhóm `GROUP BY order_id`: biểu thức đó không phát hiện lặp khóa, vì mỗi nhóm chỉ có một giá trị khóa.

## 8. PostgreSQL: gắn cờ từng dòng và tính đúng tỷ lệ

Có thể dùng hàm cửa sổ `COUNT(*) OVER` và `ROW_NUMBER() OVER` trên **cùng một tập dữ liệu gốc**:

~~~sql
WITH tagged AS (
    SELECT
        d.*,
        COUNT(*) OVER (
            PARTITION BY order_id, customer_id, amount_vnd, status
        ) AS payload_group_size,
        ROW_NUMBER() OVER (
            PARTITION BY order_id, customer_id, amount_vnd, status
            ORDER BY row_id
        ) AS payload_position,
        CASE WHEN order_id IS NOT NULL THEN
            COUNT(*) OVER (PARTITION BY order_id)
        END AS key_group_size,
        CASE WHEN order_id IS NOT NULL THEN
            ROW_NUMBER() OVER (
                PARTITION BY order_id ORDER BY row_id
            )
        END AS key_position
    FROM dq_demo_orders AS d
)
SELECT
    row_id, order_id, payload_group_size, key_group_size,
    CASE
        WHEN payload_group_size > 1 THEN 'FAIL'
        ELSE 'PASS'
    END AS payload_uniqueness,
    CASE
        WHEN order_id IS NULL THEN 'UNKNOWN'
        WHEN key_group_size > 1 THEN 'FAIL'
        ELSE 'PASS'
    END AS key_uniqueness
FROM tagged
ORDER BY row_id;
~~~

Một số dòng tiêu biểu:

| row_id | order_id | payload_group_size | key_group_size | payload_uniqueness | key_uniqueness |
|---|---|---:|---:|---|---|
| R01 | O101 | 2 | 2 | FAIL | FAIL |
| R03 | O102 | 1 | 2 | PASS | FAIL |
| R07 | O105 | 3 | 3 | FAIL | FAIL |
| R10 | O106 | 1 | 1 | PASS | PASS |
| R11 | O107 | 1 | 2 | PASS | FAIL |
| R13 | NULL | 1 | NULL | PASS | UNKNOWN |

**Điểm quan trọng:** R03 và R04 **PASS phép so sánh trùng payload**, vì nội dung khác nhau, nhưng **FAIL phép kiểm tra trùng khóa**. R13 có thể PASS việc không trùng payload trong tập hiện tại nhưng **không được coi là bản ghi có khóa hợp lệ**.

### 8.1. Tổng hợp chỉ số trực tiếp từ các cờ cửa sổ

~~~sql
WITH tagged AS (
    SELECT
        d.*,
        COUNT(*) OVER (
            PARTITION BY order_id, customer_id, amount_vnd, status
        ) AS payload_group_size,
        ROW_NUMBER() OVER (
            PARTITION BY order_id, customer_id, amount_vnd, status
            ORDER BY row_id
        ) AS payload_position,
        CASE WHEN order_id IS NOT NULL THEN
            COUNT(*) OVER (PARTITION BY order_id)
        END AS key_group_size,
        CASE WHEN order_id IS NOT NULL THEN
            ROW_NUMBER() OVER (
                PARTITION BY order_id ORDER BY row_id
            )
        END AS key_position
    FROM dq_demo_orders AS d
)
SELECT
    COUNT(*) AS total_rows,
    COUNT(*) FILTER (WHERE order_id IS NOT NULL) AS key_eligible_rows,
    COUNT(*) FILTER (WHERE order_id IS NULL) AS missing_key_rows,
    COUNT(DISTINCT order_id) AS distinct_nonnull_keys,
    COUNT(*) FILTER (
        WHERE payload_group_size > 1
    ) AS payload_affected_rows,
    COUNT(*) FILTER (
        WHERE payload_position > 1
    ) AS payload_excess_rows,
    COUNT(*) FILTER (
        WHERE key_group_size > 1
    ) AS key_affected_rows,
    COUNT(*) FILTER (
        WHERE key_position > 1
    ) AS key_excess_rows,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE payload_position > 1
        ) / NULLIF(COUNT(*), 0), 2
    ) AS payload_excess_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE key_position > 1
        ) / NULLIF(COUNT(*) FILTER (
            WHERE order_id IS NOT NULL
        ), 0), 2
    ) AS key_excess_pct
FROM tagged;
~~~

Kết quả:

| total_rows | key_eligible_rows | missing_key_rows | distinct_nonnull_keys | payload_affected_rows | payload_excess_rows | key_affected_rows | key_excess_rows | payload_excess_pct | key_excess_pct |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 13 | 12 | 1 | 7 | 5 | 3 | 9 | 5 | 23,08 | 41,67 |

`ROW_NUMBER() > 1` chỉ là một cách **đếm số phần tử dư nếu mỗi nhóm cần một phần tử**, với `row_id` làm thứ tự xác định trong ví dụ. **Nó không chứng minh dòng đầu tiên là dòng đúng để giữ.** Đặc biệt với nhóm O102 và O107, chọn R03 hoặc R11 chỉ vì đứng trước theo `row_id` có thể làm hỏng dữ liệu.

## 9. Java 17: phát hiện nhóm trùng nhưng vẫn giữ mọi dòng

Java nên giữ **danh sách dòng theo payload** và **danh sách dòng theo khóa**, thay vì đưa thẳng vào `Map<String, Row>`: map một-giá-trị có thể **ghi đè bản ghi trước** và che xung đột.

Ví dụ Java 17 sau dùng cùng 13 dòng; `long` biểu diễn số nguyên VND để so sánh nhất quán, không dùng số dấu phẩy động cho tiền. Nếu nghiệp vụ dùng tiền thập phân, có thể dùng `BigDecimal` nhưng phải thống nhất phép so sánh giá trị (ví dụ `compareTo`) và cách chuẩn hóa scale.

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;

public final class DuplicateOrderCheck {
    record Row(
        String rowId, String orderId, String customerId,
        long amountVnd, String status
    ) {}

    record Payload(
        String orderId, String customerId,
        long amountVnd, String status
    ) {}

    record NonKey(
        String customerId, long amountVnd, String status
    ) {}

    static Payload payload(Row row) {
        return new Payload(
            row.orderId(), row.customerId(),
            row.amountVnd(), row.status());
    }

    static NonKey nonKey(Row row) {
        return new NonKey(
            row.customerId(), row.amountVnd(), row.status());
    }

    public static void main(String[] args) {
        List<Row> rows = List.of(
            new Row("R01", "O101", "C01", 100000, "PAID"),
            new Row("R02", "O101", "C01", 100000, "PAID"),
            new Row("R03", "O102", "C02", 200000, "PAID"),
            new Row("R04", "O102", "C02", 250000, "PAID"),
            new Row("R05", "O103", "C03", 100000, "PAID"),
            new Row("R06", "O104", "C04",      0, "PENDING"),
            new Row("R07", "O105", "C05",  90000, "PAID"),
            new Row("R08", "O105", "C05",  90000, "PAID"),
            new Row("R09", "O105", "C05",  90000, "PAID"),
            new Row("R10", "O106", "C06",  70000, "PAID"),
            new Row("R11", "O107", "C07", 150000, "PAID"),
            new Row("R12", "O107", "C07", 150000, "PENDING"),
            new Row("R13", null,   "C08",  70000, "PAID")
        );

        Map<Payload, List<Row>> byPayload = new HashMap<>();
        Map<String, List<Row>> byKey = new TreeMap<>();
        List<Row> missingKeys = new ArrayList<>();

        for (Row row : rows) {
            byPayload.computeIfAbsent(
                payload(row), ignored -> new ArrayList<>()
            ).add(row);

            // Không đưa null vào map khóa để chấm uniqueness.
            if (row.orderId() == null) {
                missingKeys.add(row);
            } else {
                byKey.computeIfAbsent(
                    row.orderId(), ignored -> new ArrayList<>()
                ).add(row);
            }
        }

        long payloadDuplicateGroups = byPayload.values().stream()
            .filter(group -> group.size() > 1).count();
        int payloadAffectedRows = byPayload.values().stream()
            .filter(group -> group.size() > 1)
            .mapToInt(List::size).sum();
        int payloadExcessRows = byPayload.values().stream()
            .mapToInt(group -> Math.max(0, group.size() - 1))
            .sum();

        long keyDuplicateGroups = byKey.values().stream()
            .filter(group -> group.size() > 1).count();
        int keyAffectedRows = byKey.values().stream()
            .filter(group -> group.size() > 1)
            .mapToInt(List::size).sum();
        int keyExcessRows = byKey.values().stream()
            .mapToInt(group -> Math.max(0, group.size() - 1))
            .sum();

        long conflictingKeyGroups = byKey.values().stream()
            .filter(group -> group.size() > 1)
            .filter(group -> group.stream()
                .map(DuplicateOrderCheck::nonKey)
                .distinct().count() > 1)
            .count();

        for (var entry : byKey.entrySet()) {
            List<Row> group = entry.getValue();
            if (group.size() > 1) {
                long variants = group.stream()
                    .map(DuplicateOrderCheck::nonKey)
                    .distinct().count();
                System.out.printf(
                    "key=%s rows=%d payload_variants=%d%n",
                    entry.getKey(), group.size(), variants);
            }
        }

        System.out.printf(
            "total=%d key_eligible=%d missing_key=%d "
            + "distinct_keys=%d%n",
            rows.size(), rows.size() - missingKeys.size(),
            missingKeys.size(), byKey.size());
        System.out.printf(
            "payload_groups=%d payload_affected=%d payload_excess=%d%n",
            payloadDuplicateGroups, payloadAffectedRows,
            payloadExcessRows);
        System.out.printf(
            "key_groups=%d key_affected=%d key_excess=%d "
            + "conflicting_key_groups=%d%n",
            keyDuplicateGroups, keyAffectedRows,
            keyExcessRows, conflictingKeyGroups);
    }
}
~~~

Đầu ra mong đợi:

~~~text
key=O101 rows=2 payload_variants=1
key=O102 rows=2 payload_variants=2
key=O105 rows=3 payload_variants=1
key=O107 rows=2 payload_variants=2
total=13 key_eligible=12 missing_key=1 distinct_keys=7
payload_groups=2 payload_affected=5 payload_excess=3
key_groups=4 key_affected=9 key_excess=5 conflicting_key_groups=2
~~~

**Lý do dùng `Map<Key, List<Row>>`:** danh sách giữ đủ chứng cứ để điều tra một khóa có nhiều dòng, kể cả các dòng mâu thuẫn. Nếu mã chỉ dùng `Map<String, Row>` và `put(orderId, row)`, bản ghi đến sau sẽ thay thế bản ghi đến trước mà không còn dấu vết.

Java `Collectors.groupingBy` theo khóa có thể không chấp nhận giá trị `null` tùy API/triển khai; việc tách missing key trước khi nhóm là cách rõ nghĩa hơn. Cũng không dùng `String.equalsIgnoreCase` để tự động xem hai mã khách hàng bằng nhau nếu contract chưa xác nhận quy tắc case-insensitive.

## 10. NULL và chuẩn hóa: hai nguyên nhân gây kết luận sai

### 10.1. Trường khóa thiếu không có nghĩa là “khóa duy nhất”

Trong PostgreSQL:

- `COUNT(DISTINCT order_id)` bỏ qua `NULL`.
- `GROUP BY order_id` gom các giá trị `NULL` vào cùng một nhóm.
- Một ràng buộc `UNIQUE` mặc định thường **cho phép nhiều dòng có NULL** ở cột khóa; từ PostgreSQL 15 có thể dùng `UNIQUE NULLS NOT DISTINCT` khi nghiệp vụ muốn xem NULL không phân biệt để kiểm soát trùng.
- `PRIMARY KEY` không cho phép NULL và đồng thời yêu cầu duy nhất.

Với khóa **bắt buộc**, giải pháp đúng thường là kiểm tra **NOT NULL + UNIQUE / PRIMARY KEY** theo grain, chứ không chỉ đổi cách so sánh NULL. Nếu `order_id` rỗng hoặc chỉ chứa khoảng trắng cũng phải có quy tắc completeness riêng.

Một bản ghi thiếu khóa có thể được chấm:

| Phép kiểm tra | R13 với `order_id=NULL` |
|---|---|
| `order_id` bắt buộc hiện diện | **FAIL** |
| Uniqueness theo `order_id` | **UNKNOWN / SKIPPED_DEPENDENCY** |
| Trùng toàn bộ payload với các dòng khác | Có thể chấm riêng theo chính sách NULL, trong ví dụ là **PASS** |

Không loại dòng thiếu khóa khỏi **tổng số dòng** để báo chất lượng chung mà không công bố độ phủ. Tỷ lệ key uniqueness phải đi kèm **key evaluation coverage**.

### 10.2. Cùng dữ liệu có thể được viết theo nhiều cách

Ví dụ các khóa sau có thể giống hay khác tùy hợp đồng:

- `"O-001"` và `"o-001"`: phân biệt chữ hoa/thường hay không?
- `"O-001"` và `" O-001 "`: khoảng trắng có ý nghĩa hay chỉ là lỗi nhập?
- `"00123"` và `"123"`: số 0 đầu có phải một phần mã định danh?
- Chữ Unicode dạng **NFC** và **NFD**: có chuẩn hóa về một dạng trước khi so?
- Mã cùng chuỗi nhưng thuộc **hai tenant hoặc hai source namespace**: phải là hai đối tượng khác nhau.

Nếu chính sách cho phép chuẩn hóa, hãy lưu **raw_key**, **normalized_key**, `normalization_rule_version` và số nhóm bị gộp do normalization. Không tự bỏ dấu tiếng Việt, xóa số 0 đầu hoặc thay ký tự tương tự hình dạng: việc đó có thể **gộp nhầm hai thực thể**.

**Hash không thay thế phép so sánh:** băm bộ cột đã canonicalize có thể làm bước lọc nhanh, nhưng phải quy định cách serialize, NULL, encoding và phiên bản schema; các giá trị hash trùng cần kiểm tra lại nội dung nếu kết luận có tác động quan trọng. Hash collision tuy hiếm vẫn là một khả năng; một hash không tự chứng minh hai thực thể là một.

## 11. Trùng dữ liệu thật hay bản phát lại hợp lệ?

Các tình huống cần phân loại theo hợp đồng:

| Tình huống | Có thể là duplicate? | Cách hiểu đúng |
|---|---|---|
| Batch ngày 09/12 được nạp hai lần vào bảng **snapshot** | Có | Dùng `batch_id`, `source_snapshot_id`, `row_id` và khóa nghiệp vụ để điều tra |
| Cùng `event_id` được producer phát lại sau retry | Bản phát lại của **cùng một sự kiện** | Idempotency/dedup theo event identity và quy tắc |
| Cùng `order_id` có trạng thái CREATED, PAID, SHIPPED ở bảng **event log** | Không, nếu các event khác nhau | Phải dùng `event_id` hoặc `(order_id,event_seq)` |
| CDC có bản `UPDATE` kế tiếp cho cùng `order_id` | Không, khi khác version hợp lệ | Snapshot cuối phải chọn đúng phiên bản theo chính sách |
| Dòng hàng có cùng `order_id`, khác `line_no` | Không | Khóa là `(order_id,line_no)` |
| Bản ghi đến muộn sau khi đã chốt báo cáo | Có thể là dữ liệu mới hoặc phát lại | Kiểm tra event ID, version, source offset; có thể phát hành RESTATED |
| Hai nguồn cùng có mã `O101` | Chưa thể kết luận | Cần namespace/tenant và entity resolution |

Với streaming và CDC, **thứ tự xử lý không tự xác định bản ghi nào đúng**. Một sự kiện đến sau có thể có `event_at` cũ; một bản cập nhật tới muộn có thể là phiên bản dữ liệu thấp hơn. Nếu đã có cơ chế version do nguồn có thẩm quyền cấp, dùng nó sau khi xác nhận tính đơn điệu/ý nghĩa. Không dùng “last write wins” đơn thuần theo `ingested_at` cho dữ liệu tài chính.

## 12. Không tự động xóa trùng: quyết định theo nguyên nhân

Một luồng xử lý có thể phân biệt:

~~~mermaid
flowchart TD
    A["Raw rows + snapshot/lineage"] --> B["Kiểm tra schema, grain, khóa bắt buộc"]
    B --> C{"Khóa đủ điều kiện?"}
    C -- "Không" --> U["UNKNOWN key uniqueness + lỗi completeness"]
    C -- "Có" --> D["Nhóm theo khóa và so payload"]
    D --> E{"Số dòng trong nhóm?"}
    E -- "1" --> P["PASS uniqueness theo khóa"]
    E -- ">1, payload giống" --> R["Ứng viên replay/exact duplicate: xác minh idempotency"]
    E -- ">1, payload khác" --> F["KEY_CONFLICT: đối soát version và chứng cứ"]
    R --> G["Chọn cách giữ/hợp nhất theo policy đã duyệt"]
    F --> H["Quarantine/review, chưa chọn winner"]
    U --> I["Ghi kết quả rule và reason_code"]
    P --> I
    G --> I
    H --> I
    I --> J["Giám sát, backfill, replay có kiểm soát"]
~~~

Cách xử lý theo nhóm:

1. **Payload giống hệt, cùng một event_id đã xác nhận:** có thể loại bản phát lại ở lớp materialized view và vẫn lưu **raw evidence**, theo chính sách idempotency.
2. **Payload giống hệt nhưng khác event_id:** phải xác minh đó là phát lại hay **hai sự kiện hợp lệ có cùng nội dung**; không gộp chỉ vì payload bằng nhau.
3. **Khóa trùng, payload khác:** đối chiếu `entity_version`, `effective_at`, loại bản ghi (INSERT/UPDATE/DELETE), nguồn có thẩm quyền và trạng thái nghiệp vụ. Nếu không xác định được, ghi **KEY_CONFLICT/UNKNOWN_CANONICAL** và không tự chọn.
4. **Khóa thiếu:** xử lý completeness/validity của khóa trước; không phát minh khóa từ thứ tự dòng.
5. **Sau khi giải quyết:** ghi chính sách chọn bản chuẩn, chứng cứ, người phê duyệt và phiên bản kết quả. Khi phát lại, dùng idempotency để tránh tái tạo duplicate.

Một nguyên tắc quan trọng: **detection và remediation là hai bước khác nhau**. SQL chỉ ra “R03/R04 cùng order_id” không đủ để quyết định xóa R04. Nếu một bản ghi là cập nhật hợp lệ mà bị xóa, dữ liệu chính xác có thể bị thay bằng bản cũ.

### 12.1. Ràng buộc phòng ngừa ở tầng lưu trữ

Sau khi đã sửa dữ liệu và xác nhận grain, có thể áp dụng ràng buộc như sau (**mã minh họa, không chạy trên bảng sản xuất nếu chưa có kế hoạch migration**):

~~~sql
-- Dành cho bảng chỉ chứa một dòng hiện hành trên mỗi order_id.
-- Cột order_id phải NOT NULL theo contract.
ALTER TABLE orders_current
    ADD CONSTRAINT orders_current_order_id_uk
    UNIQUE (order_id);

-- Nếu lưu cả history và dòng hiện hành trong cùng bảng,
-- có thể kiểm soát tính duy nhất chỉ trên tập is_current = TRUE.
CREATE UNIQUE INDEX orders_one_current_per_order
ON order_versions (order_id)
WHERE is_current = TRUE;
~~~

Ràng buộc `UNIQUE` bảo vệ khỏi **hai bản ghi cùng khóa trong phạm vi chỉ mục**, nhưng không giải quyết tranh chấp về giá trị đúng của hai bản ghi đã có. Cần xử lý dữ liệu lỗi trước khi áp chỉ mục; các giao dịch ghi đồng thời nên được thiết kế với transaction/upsert và idempotency key phù hợp để tránh race condition. Nếu snapshot có nhiều tenant, thêm `tenant_id` vào khóa chỉ mục theo hợp đồng.

## 13. Chỉ số và giám sát chất lượng dữ liệu

Để tránh dashboard báo “đã xử lý hết lỗi” chỉ vì một bước ETL đã loại dòng trùng, cần giám sát **trước** và **sau** khử trùng:

| Chỉ số | Tử số / mẫu số | Ý nghĩa |
|---|---|---|
| **Exact duplicate affected rate** | Dòng thuộc nhóm payload trùng / toàn bộ dòng thuộc phạm vi | Phạm vi ảnh hưởng của trùng nội dung |
| **Exact duplicate excess rate** | Tổng `max(n−1,0)` theo nhóm payload / tổng dòng | Lượng bản ghi dư giả định một dòng/nhóm |
| **Key duplicate affected rate** | Dòng có khóa không NULL thuộc nhóm khóa lặp / dòng có khóa đủ điều kiện | Phạm vi vi phạm uniqueness theo khóa |
| **Key duplicate excess rate** | Tổng `max(n−1,0)` theo nhóm khóa / dòng có khóa đủ điều kiện | Lượng dòng dư theo grain hiện hành |
| **Conflicting key group count** | Số khóa có hơn một payload phân biệt | Nhóm cần xác minh phiên bản/nội dung |
| **Key evaluation coverage** | Dòng có khóa đủ điều kiện / toàn bộ dòng áp dụng | Độ phủ kiểm tra khóa |
| **Duplicate retry count** | Số event_id phát lại đã được xác thực | Đo vấn đề idempotency/at-least-once |
| **Time to resolution** | Thời gian finding từ OPEN đến RESOLVED | Theo dõi tồn đọng xử lý |

Các chỉ số cần phân nhóm theo **nguồn, dataset, tenant, snapshot, ngày nghiệp vụ, batch, rule version và loại trùng**. Một batch nạp lại có thể làm tỷ lệ trùng payload tăng vọt nhưng không có xung đột nội dung; còn lỗi CDC có thể tạo nhiều nhóm **khóa trùng với payload khác**, rủi ro cao hơn cho báo cáo tài chính.

Ví dụ chính sách vận hành:

- **CRITICAL:** có hai giá trị quyết toán khác nhau dưới một khóa giao dịch hiện hành, chưa xác định phiên bản có thẩm quyền.
- **HIGH:** số dòng trùng theo khóa vượt mức đã thỏa thuận trong một snapshot sau chốt.
- **WARNING:** số bản phát lại cùng event_id tăng bất thường, nhưng đã được xử lý idempotent.
- **UNKNOWN:** thiếu khóa hoặc không đủ snapshot/metadata để quyết định trùng.

Đây là các mức **minh họa**, không phải ngưỡng mặc định. Chủ dữ liệu phải quy định hành động khi có duplicate: cảnh báo, quarantine bản ghi, giữ batch, hoặc tiếp tục xử lý với danh sách lỗi rõ ràng.

### 13.1. Thời gian đánh giá và backfill

Một đánh giá uniqueness cần ghi **`window_start`, `window_end`, `timezone`, `evaluated_at`, `source_snapshot_id` và `rule_version`**. Cùng đơn hàng có thể xuất hiện trong nhiều batch hợp lệ; nếu chỉ cần duy nhất **trong một snapshot**, phải tách đúng tập. Nếu khóa phải duy nhất **toàn lịch sử**, không được chỉ quét một ngày rồi tuyên bố không trùng.

Khi dữ liệu đến muộn hoặc backfill, một bản ghi có thể làm phát sinh nhóm trùng mới. Không tự thay báo cáo FINAL cũ: phát hành `result_version` mới (ví dụ RESTATED) với lý do và dữ liệu nguồn đã dùng, giữ khả năng tái lập kết quả trước đó.

## 14. Liên hệ uniqueness với các chiều khác của DATA_QUALITY

| Chiều | Quan hệ với trùng lặp | Sai lầm cần tránh |
|---|---|---|
| **Đầy đủ** | Khóa NULL không thể dùng để kết luận đối tượng duy nhất | Bỏ NULL rồi báo tất cả dòng đều đạt |
| **Hợp lệ** | Khóa có thể đúng định dạng nhưng bị lặp; số tiền có thể hợp lệ nhưng xung đột | Đúng regex không đồng nghĩa duy nhất |
| **Chính xác** | Hai giá trị khác nhau dưới một khóa cần đối chiếu nguồn thật | Chọn bản ghi mới nhất hoặc MIN/MAX làm chân lý |
| **Nhất quán** | Một khóa có nhiều trạng thái hiện hành mâu thuẫn | Lịch sử nhiều phiên bản hợp lệ không phải xung đột nếu căn đúng thời gian |
| **Duy nhất** | Chỉ số trực tiếp theo đúng khóa và grain | Đếm cặp dòng trùng thay cho số nhóm/dòng dư |
| **Kịp thời** | Retry hoặc sự kiện đến muộn có thể làm xuất hiện bản ghi lặp ở snapshot mới | Đến muộn không tự là duplicate; cần event identity và as-of |

Dữ liệu trùng có thể kéo theo **đếm doanh thu hai lần, gửi thông báo lặp, trả hàng hoặc thanh toán hai lần**, nhưng không phải mọi bản ghi lặp đều làm phát sinh tác động đó. Mức độ rủi ro cần dựa trên luồng sử dụng dữ liệu và chế độ giao dịch, không chỉ nhìn tỷ lệ dòng dư.

## 15. Những lỗi kiểm tra thường gặp

| Kết luận hoặc cách làm sai | Vì sao sai? | Cách làm đúng |
|---|---|---|
| `SELECT DISTINCT *` rồi chấm uniqueness | Đã loại dấu vết lỗi trước khi tính | Chấm trên snapshot gốc; dedup ở bước sau |
| Đưa `row_id` vào bộ cột business payload | Mỗi dòng có ID khác nên bỏ lọt trùng | Phân biệt payload và metadata nạp |
| Cùng `order_id` trong event log là trùng | Nhiều sự kiện trong vòng đời một đơn là hợp lệ | Dùng `event_id` hoặc `(order_id, seq)` |
| Cùng `order_id` nhưng tiền khác thì không trùng | Chỉ là **không trùng toàn bộ nội dung**, vẫn trùng khóa | Có hai chỉ số riêng |
| Chỉ kiểm tra uniqueness trong từng ngày | Khóa toàn cục có thể lặp qua ngày | Xác định phạm vi toàn cục/snapshot |
| Dùng `COUNT(DISTINCT key)` làm số dòng hợp lệ | Không phản ánh số dòng bị ảnh hưởng và khóa NULL | Báo số nhóm, dòng affected/excess, coverage |
| Gán khóa NULL là PASS | Chưa có khóa để kiểm tra | Completeness FAIL, key uniqueness UNKNOWN |
| Gộp khóa sau bỏ dấu/trim/casefold tùy ý | Có thể gộp nhầm hai thực thể | Chuẩn hóa theo contract có phiên bản |
| Dùng `ROW_NUMBER()=1` để chọn bản đúng | Thứ tự dòng không chứng minh thẩm quyền | Xác minh version, effective time và chứng cứ |
| Dùng `Map<Key, Row>` và ghi đè | Làm mất xung đột nội dung | Giữ `Map<Key, List<Row>>` |
| Xóa duplicate vật lý mà không giữ lineage | Mất khả năng truy vết nguồn và replay | Lưu raw và resolution/audit |
| Chỉ báo một “duplicate rate” | Người dùng không biết affected hay excess | Nêu công thức, mẫu số, grain, phiên bản |

## 16. Bài tập thực hành

Một bảng **`inventory_current`** có yêu cầu mỗi `sku` không NULL xuất hiện đúng một lần trong snapshot `S1`. Bộ payload cần so sánh là **`(sku, warehouse_id, available_qty, status)`**; `row_id` chỉ là metadata.

| row_id | sku | warehouse_id | available_qty | status |
|---|---|---|---:|---|
| A1 | K1 | W1 | 50 | ACTIVE |
| A2 | K1 | W1 | 50 | ACTIVE |
| A3 | K2 | W1 | 60 | ACTIVE |
| A4 | K2 | W1 | 65 | ACTIVE |
| A5 | K3 | W1 | 70 | ACTIVE |
| A6 | K4 | W2 | 80 | ACTIVE |
| A7 | K4 | W2 | 80 | ACTIVE |
| A8 | K4 | W2 | 80 | ACTIVE |
| A9 | NULL | W2 | 20 | ACTIVE |

**Yêu cầu**

1. Phân loại nhóm **trùng payload** và nhóm **trùng theo khóa sku**. Nhóm nào có nội dung xung đột?
2. Tính **số nhóm**, **số dòng bị ảnh hưởng** và **số dòng dư** theo cả hai cách kiểm tra.
3. Tính tỷ lệ **dòng dư theo payload** trên toàn bộ 9 dòng.
4. Tính tỷ lệ **dòng dư theo khóa** trên những dòng có sku khác NULL.
5. A9 có nên được tính là PASS uniqueness theo sku không? Nó vi phạm chiều chất lượng nào?
6. Nếu bảng này thực ra là `inventory_by_warehouse`, grain là **một SKU tại một kho**, khóa cần đổi thế nào?
7. Nếu một hệ thống thêm dòng A10 giống A1 nhưng `row_id` khác, hai chỉ số affected và excess thay đổi thế nào?
8. Viết truy vấn PostgreSQL tìm các khóa lặp có hơn một biến thể payload. Tại sao không được tự chọn `MAX(available_qty)` để sửa?
9. Nêu ít nhất tám metadata nên lưu để tái lập kết quả sau khi một batch được chạy lại.

### Đáp án gợi ý

1. Trùng payload có nhóm **K1** (A1/A2) và **K4** (A6/A7/A8). Trùng khóa có **K1, K2, K4**; **K2** có nội dung xung đột (60 và 65).
2. Payload: **2 nhóm**, **5 dòng affected**, **3 dòng excess**. Khóa: **3 nhóm**, **7 dòng affected**, **4 dòng excess**.
3. **3/9 = 33,33%**.
4. Có 8 dòng có khóa, nên **4/8 = 50%**.
5. **Không.** A9 thiếu sku, nên completeness của khóa FAIL; uniqueness theo sku **UNKNOWN**.
6. Dùng khóa kết hợp **`(sku, warehouse_id)`** trong snapshot. Nếu một SKU có nhiều lô tại một kho, còn phải thêm `lot_id` hoặc grain khác phù hợp.
7. K1 tăng từ 2 lên 3 dòng, tổng thành 10. Payload affected tăng từ 5 lên **6**, excess từ 3 lên **4**. Key affected tăng từ 7 lên **8**, excess từ 4 lên **5**. Số nhóm trùng ở cả hai cách **không đổi**. Mẫu số tổng/eligible cũng tăng 1 nếu A10 có khóa hợp lệ.
8. Ví dụ:

~~~sql
SELECT sku,
       COUNT(DISTINCT ROW(warehouse_id, available_qty, status))
           AS payload_variants
FROM inventory_current
WHERE sku IS NOT NULL
GROUP BY sku
HAVING COUNT(*) > 1
   AND COUNT(DISTINCT ROW(warehouse_id, available_qty, status)) > 1;
~~~

Không chọn `MAX(available_qty)` làm bản chuẩn vì 65 có thể là số lượng cũ/chưa được đối soát hoặc giá trị sai; cần kiểm tra **thời điểm, phiên bản, nguồn kiểm kê có thẩm quyền** và quy trình xác nhận.

9. Ví dụ: `snapshot_id`, `run_id`, `source_system`, `batch_id`, `row_id`, `business_key`, `payload_hash_or_ref`, `normalization_rule_version`, `rule_id/version`, `window_start/end`, `evaluated_at`, `result_version`, `duplicate_group_id`, `reason_code`, `owner`, `resolution_status`.

## 17. Ghi nhớ

- **Trùng toàn bộ bản ghi** cần xác định rõ **bộ cột so sánh**; metadata như row_id có thể che dấu trùng nội dung nghiệp vụ.
- **Trùng theo khóa** quan trọng với bảng snapshot: hai dòng cùng khóa có thể giống hệt hoặc chứa **giá trị mâu thuẫn**.
- Luôn phân biệt **số nhóm trùng, số dòng thuộc nhóm trùng và số dòng dư**; công bố **mẫu số, grain, phạm vi và phiên bản quy tắc**.
- **Khóa NULL** là vấn đề completeness và làm phép kiểm tra uniqueness theo khóa **chưa đủ điều kiện**, không tự động PASS.
- SQL với `GROUP BY`/`HAVING` và `ROW_NUMBER`, Java với `Map<Key, List<Row>>` giúp **phát hiện và giữ chứng cứ**; chúng không tự biết dòng nào đúng để chọn.
- Đối với event log và CDC, phải tách **retry hợp lệ, phiên bản mới và duplicate thật** bằng event identity, source version, effective time và snapshot.
- **Đo trước, sửa sau, giữ lịch sử**: xử lý duplicate cần được phê duyệt, có provenance, idempotency và khả năng replay an toàn.

Trong **DATA_QUALITY**, kiểm soát tính duy nhất là một phần thiết yếu để tránh đếm lặp và xung đột khóa. Khi xác định đúng grain, tách trùng nội dung khỏi trùng khóa, dùng SQL/Java để đo số nhóm và số dòng, rồi đối soát với nguồn có thẩm quyền trước khi hợp nhất, hệ thống sẽ phát hiện lỗi sớm mà vẫn bảo vệ **độ chính xác, tính nhất quán và khả năng truy vết** của dữ liệu.
