# Đối soát số lượng, giá trị và kết quả truy vấn giữa hai nền tảng

## 1. Mục tiêu và phạm vi

Khi di chuyển từ một kho dữ liệu sang kho khác, từ hệ thống quan hệ sang lakehouse hoặc giữa hai nền tảng xử lý, một tác vụ sao chép báo thành công chỉ chứng minh tác vụ đã kết thúc theo cách công cụ định nghĩa. Đội dữ liệu vẫn cần chứng minh rằng dữ liệu đích đáp ứng hợp đồng đã thống nhất với bên sử dụng.

**Đối soát dữ liệu** là việc so sánh nguồn và đích trên cùng phạm vi dữ liệu, cùng thời điểm logic và cùng quy tắc diễn giải. Bài học này tập trung vào ba lớp:

1. **Số lượng:** số dòng, khóa duy nhất, bản ghi thiếu, dư và trùng.
2. **Giá trị:** tổng tiền, phân bố, giá trị từng trường và các bất biến nghiệp vụ.
3. **Kết quả truy vấn:** báo cáo, phép nối, phép tổng hợp và logic biến đổi có cho kết quả tương đương hay không.

Sau bài học, người học có thể:

- Thiết lập một lần đối soát có thể lặp lại và truy vết.
- Phân biệt sai lệch thực sự với chênh lệch do snapshot, kiểu dữ liệu hoặc ngữ nghĩa SQL.
- Chọn kiểm tra phù hợp cho xử lý theo lô và luồng thay đổi dữ liệu.
- Viết truy vấn phát hiện thiếu, dư và sai giá trị mà không làm mất thông tin về bản ghi trùng.
- Đưa kết quả kiểm tra vào luồng vận hành DataOps, thay vì kiểm tra thủ công một lần trước khi chuyển hệ thống.

Các ví dụ SQL dùng cú pháp gần PostgreSQL. Những bảng mang tiền tố `src_` và `tgt_` là dữ liệu đối soát đã được đưa về **một môi trường kiểm tra**. Nếu hai nền tảng không truy vấn chéo được, hãy xuất hai tập dữ liệu có phạm vi tương ứng vào vùng kiểm tra riêng. Cú pháp ép kiểu, hàm thời gian, toán tử so sánh NULL và phép tập hợp phải được điều chỉnh theo hệ quản trị thực tế.

## 2. Điều kiện đầu tiên: so sánh cùng một sự thật

### 2.1. Vì sao hai lần đếm đúng vẫn có thể khác nhau?

Giả sử nguồn tiếp tục nhận đơn hàng khi đích đang được nạp. Nguồn được đếm sau đích năm phút có thể có thêm dữ liệu hợp lệ. Ngược lại, một lần đếm trên nguồn trước cập nhật và một lần tính tổng sau cập nhật không tạo thành một bộ bằng chứng nhất quán.

Trước khi viết truy vấn đối soát, cần xác định:

| Nội dung | Câu hỏi cần trả lời |
|---|---|
| Phạm vi | Bảng nào, cột nào, tenant nào, khoảng thời gian nào? |
| Mức hạt | Mỗi dòng đại diện cho đơn hàng, dòng hàng hay một phiên bản lịch sử? |
| Thời điểm logic | Hai phía đại diện cho trạng thái đến snapshot hoặc checkpoint nào? |
| Quy tắc biến đổi | Cột nào đổi tên, đổi kiểu, chuẩn hóa hoặc được tính lại? |
| Khóa | Khóa nghiệp vụ hay khóa thay thế? Có yêu cầu duy nhất, không NULL không? |
| Mức chính xác | Phải bằng tuyệt đối hay được phép sai số có định nghĩa? |
| Ngoại lệ | Bản ghi nào được loại trừ, vì lý do gì và đến khi nào? |
| Quyết định | Kiểm tra nào chặn chuyển đổi, ai chấp nhận ngoại lệ? |

Không dùng một bộ lọc ngày giống nhau về mặt chữ viết để kết luận rằng hai phía có cùng phạm vi. Chẳng hạn, ngày theo múi giờ Việt Nam và ngày UTC có thể bao gồm các tập giao dịch khác nhau.

### 2.2. Dữ liệu theo lô và dữ liệu CDC

**Với xử lý theo lô:**

- Chọn snapshot nhất quán của nguồn, phiên bản bảng lakehouse hoặc bộ file đầu vào cố định.
- Ghi nhận chính xác snapshot đó đã được nạp sang đích.
- Chạy tất cả kiểm tra trên phiên bản đã đóng băng hoặc trên dữ liệu trích xuất từ phiên bản đó.
- Với nhiều bảng liên quan, cần cùng ranh giới nhất quán nếu nền tảng hỗ trợ. Snapshot nhất quán riêng từng bảng chưa chắc bảo toàn trạng thái của phép nối giữa chúng.

**Với CDC hoặc streaming:**

- Gắn snapshot ban đầu với điểm bắt đầu của luồng thay đổi.
- Chọn ranh giới thay đổi và đợi đích áp dụng hết phần thay đổi đến ranh giới đó.
- Xử lý đầy đủ cập nhật, xóa và phát lại sự kiện. So sánh trạng thái bảng hiện tại không giống so sánh số sự kiện đã nhận.
- Nếu log được chia nhiều phân vùng, checkpoint thường là một tập vị trí theo phân vùng, không phải một con số duy nhất.
- Để so sánh chính xác, cần dựng được trạng thái hai phía tại cùng ranh giới. Đích đã đi xa hơn ranh giới nhưng không có khả năng đọc phiên bản cũ cũng có thể không còn so sánh được với snapshot nguồn cũ.

Thời gian sự kiện, thời gian ghi nhận và vị trí commit phục vụ các mục đích khác nhau. Một watermark theo thời gian sự kiện không tự chứng minh rằng mọi giao dịch đã commit ở nguồn đều được áp dụng tại đích.

> Nếu chưa xác lập được phạm vi hoặc ranh giới nhất quán, trạng thái là **chưa đủ bằng chứng để đối soát**, không phải PASS.

## 3. Xây dựng hợp đồng đối soát

Hợp đồng đối soát mô tả điều gì phải tương đương sau di chuyển. Nếu mô hình đích thay đổi mức hạt, không thể yêu cầu mọi bảng có số dòng bằng nhau.

Ví dụ, nguồn lưu một dòng cho mỗi đơn hàng, còn đích tách thành bảng đầu đơn và bảng dòng hàng. Cần so sánh đầu đơn với đầu đơn, tổng giá trị đơn hàng với tổng giá trị dòng hàng theo quy tắc tương ứng, thay vì so trực tiếp số dòng của hai bảng khác mức hạt.

### 3.1. Ma trận cột và quy tắc chuẩn hóa

| Loại dữ liệu | Quy tắc nên chốt trước | Rủi ro nếu không chốt |
|---|---|---|
| Số nguyên, mã định danh | Giữ miền giá trị và biểu diễn mã | Mất số 0 đầu của mã dạng chuỗi |
| Decimal | Precision, scale, thời điểm và cách làm tròn | Tổng tiền thay đổi hoặc tràn miền |
| Float | Sai số tuyệt đối, tương đối, cách xử lý NaN và vô cực | Hai phép tổng hợp khác thứ tự bị coi là lỗi |
| Timestamp | Múi giờ, độ chính xác, ý nghĩa thời gian địa phương | Lệch giờ hoặc bị chia sai phân vùng ngày |
| Chuỗi | Unicode, khoảng trắng, phân biệt hoa thường, collation | Hai hệ thống nối hoặc nhóm khác nhau |
| NULL và chuỗi rỗng | Có phân biệt hay không | Mất trạng thái “chưa biết” |
| JSON | So cấu trúc hay văn bản, thứ tự mảng có ý nghĩa không | Đổi thứ tự thuộc tính gây báo sai |
| Binary | Định dạng byte và quy tắc giải mã | So hai chuỗi mã hóa thay vì dữ liệu gốc |

Chỉ chuẩn hóa những khác biệt mà hợp đồng cho phép. Không tự động `TRIM`, chuyển chữ thường hay thay NULL bằng chuỗi rỗng để làm cho kiểm tra “xanh”. Những thao tác đó có thể che mất lỗi di chuyển.

Đối với tiền, ưu tiên số nguyên theo đơn vị nhỏ nhất hoặc kiểu decimal có quy tắc rõ ràng. Không đổi sang số thực chỉ để dễ so sánh. Nếu số tiền ở nhiều đơn vị tiền tệ, phải nhóm theo đơn vị hoặc áp dụng tỷ giá và ngày tỷ giá đã được thống nhất; không cộng trực tiếp các đơn vị khác nhau.

### 3.2. Khi nào phải bằng tuyệt đối?

Các giá trị sau thường cần chính xác tuyệt đối:

- Khóa nghiệp vụ, khóa tham chiếu và mã phân loại.
- Số lượng bản ghi trong một tập đóng băng không có biến đổi mức hạt.
- Số tiền decimal nếu hợp đồng yêu cầu bảo toàn chính xác.
- Trạng thái đơn hàng, quyền truy cập, chỉ báo xóa.

Sai số có thể phù hợp với một số phép tính số thực hoặc chỉ số xấp xỉ. Phải định nghĩa trước, không lựa chọn ngưỡng sau khi đã thấy sai lệch.

Với hai số hữu hạn `s` và `t`, một chính sách thường dùng là:

```text
abs(s - t) <= max(abs_tol, rel_tol * max(abs(s), abs(t)))
```

Trong đó:

- `abs_tol` có cùng đơn vị với giá trị đang so.
- `rel_tol` là tỷ lệ không có đơn vị.
- Thành phần tuyệt đối giúp xử lý giá trị gần 0.
- NULL, NaN và vô cực cần nhánh xử lý riêng, không đưa thẳng vào công thức.

Một sai số được chấp nhận không làm phép kiểm tra trở thành “bằng tuyệt đối”. Báo cáo cần phân biệt PASS chính xác với PASS theo dung sai.

## 4. Lớp 1: đối soát số lượng và cấu trúc khóa

### 4.1. Đừng chỉ dùng COUNT(*)

Bộ thống kê ban đầu nên bao gồm:

- Tổng số dòng.
- Số giá trị không NULL ở các cột quan trọng.
- Số khóa phân biệt và số khóa NULL.
- Số nhóm khóa bị trùng.
- Phạm vi thời gian, khóa nhỏ nhất và lớn nhất nếu có ý nghĩa.
- Thống kê theo phân vùng nghiệp vụ.

Ví dụ với khóa đơn `order_id`:

```sql
SELECT
    COUNT(*) AS row_count,
    COUNT(order_id) AS non_null_keys,
    COUNT(DISTINCT order_id) AS distinct_keys,
    COUNT(amount) AS non_null_amounts,
    MIN(order_ts_utc) AS first_order_ts,
    MAX(order_ts_utc) AS last_order_ts
FROM src_orders
WHERE order_ts_utc >= TIMESTAMP '2025-03-01 00:00:00'
  AND order_ts_utc <  TIMESTAMP '2025-03-02 00:00:00';
```

Khoảng nửa mở `[bắt đầu, kết thúc)` tránh phải đoán độ chính xác lớn nhất ở cuối ngày và giúp ghép các cửa sổ liên tiếp không chồng lấn.

Kiểm tra khóa trùng:

```sql
SELECT order_id, COUNT(*) AS occurrences
FROM src_orders
GROUP BY order_id
HAVING COUNT(*) > 1;
```

Chạy kiểm tra tương tự cho đích. Nếu khóa được yêu cầu duy nhất, truy vấn này phải trả về rỗng. Kiểm tra NULL riêng vì `COUNT(DISTINCT order_id)` thường không đếm NULL.

Với khóa ghép, hãy kiểm tra từng cột bắt buộc không NULL và nhóm theo toàn bộ khóa. Đừng nối các cột bằng một dấu phân cách rồi coi đó là khóa ghép an toàn.

### 4.2. Đếm theo phân vùng để tránh sai lệch bù trừ

Nguồn có thể thiếu 100 dòng ở ngày A và dư 100 dòng ở ngày B nhưng tổng số dòng toàn bảng vẫn bằng nhau.

Các chiều phân nhóm hữu ích gồm:

- Ngày nghiệp vụ hoặc ngày nạp.
- Tenant, hệ thống nguồn, vùng.
- Trạng thái giao dịch.
- Loại bản ghi và đơn vị tiền tệ.
- Phân vùng lưu trữ nếu liên quan đến cơ chế nạp.

```sql
SELECT
    business_date,
    currency,
    status,
    COUNT(*) AS row_count,
    COUNT(amount) AS non_null_amounts,
    SUM(amount) AS total_amount
FROM src_orders
GROUP BY business_date, currency, status;
```

Nếu các trường nhóm cho phép NULL, phép ghép kết quả nguồn và đích cũng phải dùng so sánh an toàn với NULL. Bản thân hai câu `GROUP BY` đúng không bảo đảm phép `JOIN` giữa chúng đúng.

### 4.3. Phân biệt thiếu, dư và sai giá trị

Khi khóa duy nhất và không NULL, có thể dùng `FULL OUTER JOIN`:

```sql
WITH s AS (
    SELECT *, 1 AS src_present
    FROM src_orders
),
t AS (
    SELECT *, 1 AS tgt_present
    FROM tgt_orders
)
SELECT
    COALESCE(s.order_id, t.order_id) AS order_id,
    CASE
        WHEN s.src_present IS NULL THEN 'EXTRA_IN_TARGET'
        WHEN t.tgt_present IS NULL THEN 'MISSING_IN_TARGET'
        ELSE 'PRESENT_IN_BOTH'
    END AS presence_status
FROM s
FULL OUTER JOIN t ON s.order_id = t.order_id;
```

Dùng cờ hiện diện giúp diễn đạt rõ “không có dòng” khác với “có dòng nhưng một trường dữ liệu là NULL”.

**Điều kiện bắt buộc:** xác minh khóa trước phép nối. Nếu nguồn có hai dòng cùng khóa và đích có ba dòng cùng khóa, phép nối có thể tạo sáu dòng. Khi đó, số dòng kết quả không còn là số bản ghi gốc cần đối soát.

Nếu dữ liệu cho phép nhiều dòng cùng khóa nghiệp vụ, phải bổ sung mức hạt hoặc dùng so sánh đa tập ở phần sau.

## 5. Lớp 2: đối soát giá trị

### 5.1. Tổng bằng nhau chưa đủ

Các sai lệch có thể tự bù trừ:

- Một đơn hàng tăng 10.000 đồng, đơn khác giảm 10.000 đồng.
- Một bản ghi mất đi, một bản ghi khác có cùng giá trị xuất hiện.
- Tổng giữ nguyên nhưng khách hàng, ngày hoặc trạng thái bị gán sai.

Vì vậy, nên kết hợp:

| Kiểm tra | Có thể phát hiện | Không tự chứng minh được |
|---|---|---|
| COUNT(*) | Thiếu/dư dòng ở mức tổng | Đúng khóa và giá trị |
| COUNT(DISTINCT key) | Một số lỗi khóa trùng | Bộ khóa nguồn và đích giống nhau |
| SUM | Chênh lệch giá trị ròng | Không có sai lệch bù trừ |
| MIN/MAX | Một số lỗi miền giá trị | Phân bố hoặc giá trị từng dòng đúng |
| Số NULL | Mất dữ liệu ở mức tổng | NULL xuất hiện ở đúng bản ghi |
| So từng trường theo khóa | Vị trí và loại sai lệch | Tính đúng của logic nghiệp vụ ngoài các trường được so |

Không dùng `SUM` của mã định danh như bằng chứng bảo toàn khóa. Những tập khóa khác nhau vẫn có thể cho cùng tổng.

### 5.2. So sánh NULL đúng cách

Trong SQL, `NULL = NULL` không trả về TRUE. Điều kiện `s.amount <> t.amount` cũng không phát hiện đầy đủ trường hợp một phía NULL, phía kia có giá trị.

Với cú pháp PostgreSQL:

```sql
SELECT
    s.order_id,
    s.amount AS source_amount,
    t.amount AS target_amount,
    s.status AS source_status,
    t.status AS target_status
FROM src_orders s
JOIN tgt_orders t ON s.order_id = t.order_id
WHERE s.amount IS DISTINCT FROM t.amount
   OR s.status IS DISTINCT FROM t.status
   OR s.currency IS DISTINCT FROM t.currency;
```

`IS DISTINCT FROM` xem hai NULL là không khác nhau và một NULL với một giá trị là khác nhau. Ở nền tảng không có toán tử này, có thể dùng:

```sql
WHERE
       s.amount <> t.amount
    OR (s.amount IS NULL AND t.amount IS NOT NULL)
    OR (s.amount IS NOT NULL AND t.amount IS NULL)
```

Không thay cả hai NULL bằng 0 trước khi so, trừ khi hợp đồng thực sự coi NULL và 0 là tương đương.

### 5.3. Kiểm tra dung sai mà không bỏ sót NULL

Ví dụ dưới đây giả định số đã hữu hạn và cả hai phía không NULL. Nhánh NULL phải được tách trước:

```sql
SELECT s.measurement_id
FROM src_measurements s
JOIN tgt_measurements t
  ON s.measurement_id = t.measurement_id
WHERE
    (s.value IS NULL AND t.value IS NOT NULL)
    OR (s.value IS NOT NULL AND t.value IS NULL)
    OR (
        s.value IS NOT NULL
        AND t.value IS NOT NULL
        AND ABS(s.value - t.value) >
            GREATEST(
                0.000001,
                0.00001 * GREATEST(ABS(s.value), ABS(t.value))
            )
    );
```

Hai hằng số là ngưỡng minh họa, không phải mặc định dùng cho mọi dữ liệu. Cần chọn chúng theo đơn vị đo và yêu cầu nghiệp vụ.

Với tổng hợp song song trong Spark hoặc engine phân tán, thứ tự cộng số thực có thể khác giữa các lần chạy. Nếu kết quả yêu cầu chính xác kế toán, thay đổi engine không phải lý do để mặc nhiên chấp nhận sai lệch; cần thiết kế kiểu số và phép tính phù hợp.

### 5.4. Bất biến nghiệp vụ

Đối soát nguồn và đích nên đi kèm kiểm tra nghiệp vụ độc lập:

- Tổng giá trị dòng hàng khớp tổng đầu đơn sau thuế, phí và chiết khấu theo hợp đồng.
- Khóa ngoại không bị mồ côi.
- Đơn đã thanh toán có các trường bắt buộc.
- Một thực thể chỉ có số phiên bản hiện hành được phép.
- Dòng bị xóa không còn xuất hiện trong lớp phục vụ, nếu đó là ngữ nghĩa đã chọn.

Hai nền tảng có thể giống nhau vì cùng giữ một lỗi cũ. Bất biến nghiệp vụ giúp phát hiện trường hợp “tương đương nhưng vẫn sai”.

## 6. Lớp 3: đối soát kết quả truy vấn

### 6.1. Dùng bộ truy vấn đại diện

Sau khi dữ liệu nền vượt qua các kiểm tra, hãy chạy những truy vấn phản ánh cách người dùng thực sự sử dụng hệ thống:

1. Tra cứu một thực thể theo khóa.
2. Tổng hợp theo ngày và chiều nghiệp vụ.
3. Phép nối nhiều bảng.
4. Xử lý dữ liệu lịch sử, ví dụ ghép chiều thay đổi chậm theo khoảng hiệu lực.
5. Hàm cửa sổ, xếp hạng và tính lũy kế.
6. Quy tắc phân quyền hoặc giới hạn tenant nếu thuộc phạm vi di chuyển.

Giữ nguyên bộ tham số và ranh giới snapshot. Thay `CURRENT_DATE`, `NOW()` và các giá trị biến động bằng tham số cố định khi cần so sánh có thể lặp lại.

Nếu viết lại SQL cho engine đích, cần lưu cả phiên bản truy vấn nguồn và đích. Hai câu SQL khác cú pháp vẫn có thể tương đương; hai câu giống chữ vẫn có thể khác ngữ nghĩa.

### 6.2. Những khác biệt SQL dễ bị bỏ qua

- Chia hai số nguyên có thể cho kết quả khác phép chia decimal.
- Hàm làm tròn có thể khác quy tắc xử lý điểm giữa.
- Collation ảnh hưởng đến bằng nhau, sắp xếp, nhóm và nối chuỗi.
- Timestamp không kèm múi giờ có thể được diễn giải theo cấu hình phiên.
- Phép ép kiểu thất bại có thể báo lỗi ở một hệ thống nhưng cho NULL ở cách viết khác.
- Thứ tự NULL trong `ORDER BY` có thể khác.
- Hàm phân tích không có thứ tự đủ chặt có thể chọn các dòng khác nhau khi hòa.
- Hàm đếm phân biệt hoặc phân vị xấp xỉ không nên được dùng làm chuẩn chính xác.

Một ví dụ điển hình là lấy trạng thái mới nhất:

```sql
ROW_NUMBER() OVER (
    PARTITION BY order_id
    ORDER BY updated_at DESC, change_sequence DESC
)
```

Khóa phân xử `change_sequence` phải thực sự xác định duy nhất thứ tự cần chọn. Thêm một cột vào `ORDER BY` không giải quyết được vấn đề nếu các dòng vẫn có thể hòa.

### 6.3. Phân biệt tập hợp, đa tập và thứ tự

**Tập hợp** chỉ quan tâm giá trị nào xuất hiện. **Đa tập** còn quan tâm mỗi giá trị xuất hiện bao nhiêu lần.

Nếu một kết quả có hai dòng giống nhau còn kết quả kia chỉ có một dòng, phép `EXCEPT` theo ngữ nghĩa loại trùng có thể bỏ qua khác biệt số lần xuất hiện. Đừng dùng nó một mình để chứng minh hai kết quả SQL bất kỳ tương đương.

Với engine hỗ trợ, hiệu hai chiều bằng `EXCEPT ALL` có thể phát hiện khác biệt đa tập. Nếu không, nhóm theo toàn bộ cột kết quả và so sánh số lần xuất hiện:

```sql
WITH s AS (
    SELECT report_date, region, revenue, COUNT(*) AS n,
           1 AS src_present
    FROM src_query_result
    GROUP BY report_date, region, revenue
),
t AS (
    SELECT report_date, region, revenue, COUNT(*) AS n,
           1 AS tgt_present
    FROM tgt_query_result
    GROUP BY report_date, region, revenue
)
SELECT
    s.report_date AS source_date,
    t.report_date AS target_date,
    s.region AS source_region,
    t.region AS target_region,
    s.revenue AS source_revenue,
    t.revenue AS target_revenue,
    s.n AS source_occurrences,
    t.n AS target_occurrences
FROM s
FULL OUTER JOIN t
  ON s.report_date IS NOT DISTINCT FROM t.report_date
 AND s.region IS NOT DISTINCT FROM t.region
 AND s.revenue IS NOT DISTINCT FROM t.revenue
WHERE s.src_present IS NULL
   OR t.tgt_present IS NULL
   OR s.n <> t.n;
```

Ví dụ này áp dụng cho các cột có thể nhóm và so sánh bằng chính xác sau chuẩn hóa. Với số thực cần dung sai, nên ghép theo khóa kết quả đã xác định rồi so các chỉ số theo chính sách riêng; không dùng ghép “gần bằng” tùy ý vì có thể tạo nhiều ứng viên khớp.

Về thứ tự:

- Không có `ORDER BY`, SQL không cam kết thứ tự các dòng.
- So hai file kết quả theo vị trí dòng chỉ hợp lệ khi đã có thứ tự tổng xác định.
- Với truy vấn `LIMIT`, `TOP` hoặc phân trang, thiếu khóa phân xử có thể làm thay đổi cả tập dòng được chọn.
- Nếu thứ tự là một phần của đầu ra nghiệp vụ, phải kiểm tra riêng thứ tự đó; nếu không, so như đa tập.

### 6.4. So đúng kết quả trước, đo hiệu năng sau

Hai truy vấn có cùng thời gian chạy không chứng minh kết quả đúng. Ngược lại, kết quả đúng không bảo đảm đạt yêu cầu hiệu năng.

Tách hai bộ tiêu chí:

- **Đúng dữ liệu:** phạm vi, số dòng, giá trị và ngữ nghĩa.
- **Đủ khả năng vận hành:** thời gian phản hồi, tài nguyên, chi phí và độ ổn định.

Không dùng việc hết thời gian kiểm tra như một PASS ngầm.

## 7. Đối soát ở quy mô lớn

### 7.1. Chiến lược thu hẹp dần

Với bảng hàng tỷ dòng, đưa toàn bộ dữ liệu về một máy để so từng cột thường không phù hợp. Có thể tổ chức theo tầng:

1. Kiểm tra schema và quy tắc ánh xạ.
2. Đếm và tính chỉ số theo phân vùng tại mỗi nền tảng.
3. Đưa các kết quả nhỏ về môi trường đối soát.
4. Tách tiếp phân vùng lệch theo dải khóa hoặc bucket xác định.
5. Chỉ xuất hoặc nối chi tiết các phần nghi vấn.
6. Chạy kiểm tra kết quả nghiệp vụ theo hợp đồng.

Mỗi tầng phải bao phủ đầy đủ phạm vi đã cam kết. Một phân vùng không chạy được là chưa được kiểm tra, không phải phân vùng không có sai lệch.

### 7.2. Hash là bộ lọc, không phải bằng chứng tuyệt đối

Hash có ích để thu gọn biểu diễn dòng hoặc phân vùng, nhưng cần giải quyết hai vấn đề:

**Biểu diễn chuẩn hóa:**

- Cố định thứ tự cột và kiểu dữ liệu.
- Phân biệt NULL với chuỗi rỗng.
- Chuẩn hóa decimal và timestamp theo hợp đồng.
- Dùng mã hóa chuỗi thống nhất.
- Bảo đảm không nhập nhằng ranh giới trường, chẳng hạn bằng độ dài trường và dấu hiệu kiểu/NULL.
- Với JSON, xác định rõ quy tắc chuẩn hóa cấu trúc.

Ví dụ, nối chuỗi không có cấu trúc có thể làm `("ab", "c")` và `("a", "bc")` cùng thành `"abc"`. Nối bằng dấu phân cách cũng không an toàn nếu dữ liệu chứa chính dấu đó mà không được mã hóa phù hợp.

**Cách tổng hợp hash:**

- So hash từng dòng theo khóa sẽ giữ được vị trí sai lệch.
- Hash cả phân vùng cần cách tổng hợp không phụ thuộc thứ tự nhưng vẫn xử lý đúng số lần xuất hiện.
- XOR đơn giản có thể làm các cặp dòng trùng tự triệt tiêu.
- Hàm hash mặc định của hai engine có thể khác thuật toán hoặc khác biểu diễn đầu vào.

Dù dùng hash mạnh, vẫn tồn tại khả năng va chạm. Báo cáo phải gọi đúng đây là bằng chứng xác suất và ghi lại thuật toán, phiên bản, quy tắc biểu diễn. Khi phát hiện khác biệt, quay về giá trị gốc để chẩn đoán.

### 7.3. Lấy mẫu dùng để làm gì?

Lấy mẫu hữu ích để tìm lỗi định dạng hoặc điều tra nhanh, nhưng mẫu không có lỗi không chứng minh toàn bộ dữ liệu đúng.

Ưu tiên:

- Mẫu xác định theo khóa để lặp lại giữa hai nền tảng.
- Mẫu tăng cường ở biên ngày, giá trị NULL, Unicode, số lớn và các bản ghi cập nhật/xóa.
- Kiểm tra đầy đủ các phân vùng rủi ro hoặc chỉ số nghiệp vụ trọng yếu.

Nếu chỉ kiểm tra mẫu, nêu rõ tỷ lệ, cách chọn mẫu và giới hạn kết luận. Không ghi “đối soát toàn bộ” cho một cuộc kiểm tra mẫu.

## 8. Tích hợp vào luồng DataOps

### 8.1. Một lần chạy là một đơn vị bằng chứng

Mỗi lần chạy nên có một `reconciliation_run_id` và các thông tin:

- Định danh nguồn, đích, môi trường và bảng hoặc mô hình.
- Snapshot, phiên bản file hoặc checkpoint ở hai phía.
- Phạm vi lọc và số phân vùng dự kiến.
- Phiên bản mã biến đổi, truy vấn và hợp đồng chuẩn hóa.
- Các chỉ số nguồn, đích, chênh lệch và ngưỡng.
- Số dòng thiếu, dư, trùng, sai giá trị.
- Thời điểm kiểm tra và thời điểm dữ liệu mà kiểm tra đại diện.
- Kết luận và người hoặc quy trình phê duyệt ngoại lệ.

Một bản ghi chỉ số có thể có dạng:

| Trường | Ví dụ |
|---|---|
| run_id | migration_orders_20250302_01 |
| dataset | orders |
| partition | business_date=2025-03-01 |
| check_name | amount_sum_by_currency_status |
| source_value | 850000 |
| target_value | 860000 |
| unit | VND |
| absolute_diff | 10000 |
| threshold | 0 |
| result | FAIL |

Chênh lệch có dấu nên được quy ước rõ, ví dụ `target - source`. Chênh lệch tuyệt đối phục vụ đánh giá ngưỡng nhưng không cho biết chiều lệch.

### 8.2. Phối hợp dbt, Spark và bộ điều phối

Một luồng triển khai điển hình:

```text
Cố định phạm vi và phiên bản
          |
          v
Nạp dữ liệu + ghi manifest/checkpoint
          |
          v
Kiểm tra schema, khóa và phân vùng
          |
          v
Đối soát chỉ số + giá trị + truy vấn
          |
          v
Lưu bằng chứng và phân loại kết quả
          |
     +----+----+
     |         |
    PASS     FAIL / ERROR / INCOMPLETE
     |         |
Cho qua     Chặn bước chuyển,
cổng dữ liệu điều tra hoặc chạy lại có kiểm soát
```

- **dbt:** đặt kiểm tra khóa duy nhất, không NULL, quan hệ và kiểm tra SQL tùy biến ở các mô hình thích hợp. Kiểm tra nội tại của mô hình đích chưa thay thế được đối soát chéo nguồn và đích.
- **Spark:** dùng cho tổng hợp theo phân vùng, so dữ liệu lớn và tách các dòng sai lệch. Kiểm soát skew, shuffle và tính xác định của biểu diễn trước khi hash.
- **Bộ điều phối:** quản lý phụ thuộc, đợi checkpoint, giới hạn tài nguyên, retry và chặn bước chuyển khi kiểm tra trọng yếu không đạt.
- **Lineage:** nối kết kết quả kiểm tra với file đầu vào, mô hình biến đổi, snapshot bảng và báo cáo đầu ra.

Không để đối soát tự âm thầm sửa dữ liệu. Tác vụ sửa cần cơ chế riêng, có phạm vi và dấu vết; sau sửa, tạo lần đối soát mới.

### 8.3. Phân loại trạng thái

Nên phân biệt ít nhất:

- **PASS:** đã kiểm tra đầy đủ phạm vi và đạt hợp đồng.
- **FAIL:** phép kiểm tra chạy xong và phát hiện sai lệch vượt điều kiện.
- **ERROR:** kiểm tra không chạy được hoặc lỗi kỹ thuật.
- **INCOMPLETE:** thiếu phân vùng, snapshot hoặc bằng chứng cần thiết.
- **ACCEPTED_EXCEPTION:** có ngoại lệ cụ thể được phê duyệt, không xóa dấu vết sai lệch.

Nếu hệ thống dùng ngưỡng phần trăm, phải chỉ rõ mẫu số: số khóa nguồn, số khóa hợp nhất hay số bản ghi được so. Không dùng một tỷ lệ thấp để che một lỗi trọng yếu như gán sai tenant hoặc mất giao dịch có giá trị lớn.

### 8.4. Bảo vệ dữ liệu đối soát

Bản ghi sai lệch có thể chứa thông tin khách hàng hoặc tài chính. Chỉ lưu những cột cần thiết, hạn chế quyền truy cập và đặt thời hạn giữ dữ liệu.

Không coi hash của mã khách hàng là đã ẩn danh hoàn toàn. Dữ liệu có miền giá trị nhỏ hoặc có thể đoán vẫn có rủi ro bị suy ra. Báo cáo vận hành thường chỉ cần mã kiểm tra, phân vùng, số lượng và mẫu đã được giảm thiểu dữ liệu.

## 9. Quy trình điều tra sai lệch

Khi một kiểm tra không đạt, xử lý theo thứ tự giúp tránh sửa nhầm:

1. **Xác minh phạm vi và phiên bản.** Có cùng snapshot, bộ lọc, tenant và ranh giới thời gian không?
2. **Kiểm tra hoàn tất nạp.** Có phân vùng lỗi, sự kiện CDC chưa áp dụng hoặc file bị bỏ sót không?
3. **Kiểm tra schema và chuẩn hóa.** Có mất độ chính xác, đổi múi giờ hoặc thay NULL không?
4. **Kiểm tra khóa và mức hạt.** Có trùng do retry, phép nối nhân dòng hoặc gộp nhầm không?
5. **Thu hẹp vị trí sai lệch.** Chương trình nào, phân vùng nào, khóa nào, cột nào?
6. **Đối chiếu logic nghiệp vụ.** Bộ lọc trạng thái, soft delete, chiều lịch sử hoặc điều kiện làm tròn có thay đổi không?
7. **Sửa nguyên nhân và chạy lại.** Giữ lần kiểm tra cũ, liên kết lần mới với thay đổi đã triển khai.

Ví dụ: tổng tiền theo ngày lệch nhưng tổng toàn tháng bằng nhau thường gợi ý vấn đề phân loại ngày, múi giờ hoặc ngày hiệu lực. Đây là hướng điều tra, không phải kết luận trước khi xem các dòng liên quan.

Với cập nhật dữ liệu quá khứ, chỉ đối soát phân vùng “hôm nay” có thể bỏ sót lỗi. Phạm vi kiểm tra tăng dần cần dựa trên khóa hoặc phân vùng bị ảnh hưởng bởi thay đổi, kể cả xóa và dữ liệu đến muộn.

## 10. Bài thực hành: tổng bằng nhau nhưng dữ liệu vẫn sai

### 10.1. Đề bài

Hai nền tảng lưu bảng đơn hàng ở mức hạt một dòng cho một đơn. Toàn bộ dữ liệu dưới đây thuộc ngày nghiệp vụ **2025-03-01**, tiền tệ **VND**, tại cùng một snapshot đã được đóng băng.

Hợp đồng:

- `order_id` phải duy nhất và không NULL.
- `amount` là decimal, không được thay đổi giá trị sau di chuyển.
- NULL của `amount` phải được giữ nguyên.
- `status` và `currency` phải giống nguồn.
- Không cho phép thiếu hoặc thêm đơn hàng.
- Không có quy tắc biến đổi mức hạt, không có ngoại lệ.

**Nguồn**

| order_id | amount | status | currency |
|---|---:|---|---|
| 1001 | 100000 | PAID | VND |
| 1002 | 200000 | PAID | VND |
| 1003 | 150000 | CANCELLED | VND |
| 1004 | 300000 | PAID | VND |
| 1005 | NULL | PENDING | VND |
| 1006 | 250000 | PAID | VND |

**Đích**

| order_id | amount | status | currency |
|---|---:|---|---|
| 1001 | 100000 | PAID | VND |
| 1002 | 210000 | PAID | VND |
| 1003 | 140000 | CANCELLED | VND |
| 1004 | 300000 | PAID | VND |
| 1005 | NULL | PENDING | VND |
| 1007 | 250000 | PAID | VND |

Yêu cầu:

1. Tính số dòng, số khóa phân biệt, số tiền không NULL và tổng tiền ở mỗi phía.
2. Liệt kê khóa thiếu, khóa dư và khóa có giá trị sai.
3. Tính tổng tiền theo trạng thái để tìm các sai lệch đang bù trừ.
4. Viết kết luận PASS hoặc FAIL theo hợp đồng.
5. Chọn thêm hai kiểm tra nên có trước khi chuyển hệ thống phục vụ.

Có thể nạp bảng vào môi trường SQL thử nghiệm bằng ví dụ sau:

```sql
CREATE TEMP TABLE src_orders (
    order_id BIGINT NOT NULL,
    amount DECIMAL(18, 0),
    status VARCHAR(20) NOT NULL,
    currency VARCHAR(3) NOT NULL
);

CREATE TEMP TABLE tgt_orders (
    order_id BIGINT NOT NULL,
    amount DECIMAL(18, 0),
    status VARCHAR(20) NOT NULL,
    currency VARCHAR(3) NOT NULL
);

INSERT INTO src_orders VALUES
    (1001, 100000, 'PAID', 'VND'),
    (1002, 200000, 'PAID', 'VND'),
    (1003, 150000, 'CANCELLED', 'VND'),
    (1004, 300000, 'PAID', 'VND'),
    (1005, NULL,   'PENDING', 'VND'),
    (1006, 250000, 'PAID', 'VND');

INSERT INTO tgt_orders VALUES
    (1001, 100000, 'PAID', 'VND'),
    (1002, 210000, 'PAID', 'VND'),
    (1003, 140000, 'CANCELLED', 'VND'),
    (1004, 300000, 'PAID', 'VND'),
    (1005, NULL,   'PENDING', 'VND'),
    (1007, 250000, 'PAID', 'VND');
```

Bộ bảng thực hành chỉ gồm bốn cột trong đề. Những ví dụ trước có cột thời gian hoặc ngày nghiệp vụ minh họa các kiểm tra ở hệ thống đầy đủ, không chạy nguyên trạng trên bộ bảng rút gọn này.

### 10.2. Tự đối chiếu

**Các chỉ số toàn bảng đều trùng:**

| Chỉ số | Nguồn | Đích |
|---|---:|---:|
| Số dòng | 6 | 6 |
| Khóa phân biệt | 6 | 6 |
| Số amount không NULL | 5 | 5 |
| Số amount NULL | 1 | 1 |
| Tổng amount | 1000000 | 1000000 |

Tuy vậy, dữ liệu **FAIL**:

- `1006` thiếu ở đích.
- `1007` dư ở đích.
- `1002` tăng 10000 VND.
- `1003` giảm 10000 VND.
- `1001`, `1004`, `1005` khớp theo các trường đã cho.

Truy vấn tổng hợp tất cả loại sai lệch:

```sql
WITH compared AS (
    SELECT
        COALESCE(s.order_id, t.order_id) AS order_id,
        s.amount AS source_amount,
        t.amount AS target_amount,
        CASE
            WHEN s.order_id IS NULL THEN 'EXTRA_IN_TARGET'
            WHEN t.order_id IS NULL THEN 'MISSING_IN_TARGET'
            WHEN s.amount IS DISTINCT FROM t.amount
              OR s.status IS DISTINCT FROM t.status
              OR s.currency IS DISTINCT FROM t.currency
                THEN 'VALUE_MISMATCH'
            ELSE 'MATCH'
        END AS result
    FROM src_orders s
    FULL OUTER JOIN tgt_orders t ON s.order_id = t.order_id
)
SELECT *
FROM compared
WHERE result <> 'MATCH'
ORDER BY order_id;
```

Ở đây kiểm tra hiện diện bằng `order_id IS NULL` hợp lệ vì đề đã xác định khóa không NULL; vẫn cần xác minh tính duy nhất trước khi nối.

**Kết quả truy vấn theo trạng thái:**

| status | Tổng nguồn | Tổng đích | Đích trừ nguồn |
|---|---:|---:|---:|
| PAID | 850000 | 860000 | 10000 |
| CANCELLED | 150000 | 140000 | -10000 |
| PENDING | NULL | NULL | NULL |

Với nhóm chỉ có NULL, `SUM(amount)` trả NULL trong cú pháp SQL đang dùng. Không diễn giải NULL là 0 nếu hợp đồng chưa nói như vậy. Hai phía đều NULL là khớp về trạng thái giá trị.

Có 7 khóa trong hợp của hai phía, trong đó 4 khóa có vấn đề. Nếu báo tỷ lệ, phải ghi rõ mẫu số này; không gọi 4/6 là tỷ lệ trên tập khóa hợp nhất.

Hai kiểm tra bổ sung có thể chọn:

- Đối chiếu dữ liệu ở ranh giới ngày và các cập nhật/xóa đến muộn trên snapshot khác.
- Đối chiếu kết quả một báo cáo thực tế có phép nối khách hàng, thay vì chỉ kiểm tra bảng đơn hàng.

Các kiểm tra bổ sung không thay đổi kết luận FAIL hiện tại. Cần sửa nguyên nhân rồi chạy lại trên phạm vi đã thống nhất.

## 11. Checklist trước khi chấp nhận chuyển đổi

- [ ] Đã chốt phạm vi, mức hạt, khóa và các cột cần đối soát.
- [ ] Nguồn và đích đại diện cho cùng snapshot hoặc ranh giới thay đổi có thể chứng minh.
- [ ] Đã kiểm tra khóa NULL, khóa trùng và bộ khóa thiếu/dư.
- [ ] Đã so số lượng theo phân vùng, không chỉ tổng toàn bảng.
- [ ] Đã đối chiếu tổng, số NULL, phân bố và giá trị trọng yếu.
- [ ] Đã phân biệt tiền tệ, đơn vị đo, múi giờ và kiểu số.
- [ ] Đã xử lý NULL và dung sai theo hợp đồng có trước.
- [ ] Đã kiểm tra ngữ nghĩa đa tập và thứ tự khi cần.
- [ ] Đã chạy bộ truy vấn đại diện với tham số cố định.
- [ ] Không có phân vùng bị bỏ qua, kiểm tra lỗi hoặc timeout được tính là PASS.
- [ ] Đã lưu bằng chứng gắn với phiên bản mã và lineage.
- [ ] Ngoại lệ được ghi rõ phạm vi, lý do và thẩm quyền chấp nhận.
- [ ] Tiêu chí đúng dữ liệu và tiêu chí hiệu năng đều được đánh giá riêng.

## 12. Kết luận

Một kế hoạch đối soát đáng tin cậy bắt đầu từ cùng phạm vi và cùng thời điểm logic, rồi kiểm tra từ số lượng đến giá trị và kết quả nghiệp vụ. Mỗi lớp trả lời một câu hỏi khác nhau; không có một chỉ số tổng hợp duy nhất thay thế được tất cả.

Trong vận hành kho dữ liệu và lakehouse, hãy coi đối soát là một sản phẩm dữ liệu có hợp đồng, phiên bản, bằng chứng và cổng kiểm soát. Cách làm đó giúp đội kỹ thuật chứng minh việc di chuyển bảo toàn điều người dùng cần, đồng thời xác định nhanh dữ liệu nào cần sửa khi có sai lệch.
