# Kiểm tra doanh thu toàn hệ thống và theo khách hàng sau khi ánh xạ định danh thay đổi

## 1. Mục tiêu và phạm vi

Trong chương **Dữ liệu chủ và tham chiếu** của DATA_ENGINEERING, sửa một liên kết định danh chưa phải là hoàn thành công việc. Phải chứng minh rằng các đơn hàng vẫn còn nguyên, doanh thu được phân bổ lại đúng khách hàng và những bảng phụ thuộc không giữ kết quả cũ.

Bài này nối quản trị định danh với công việc thiết kế kho dữ liệu, lakehouse và vận hành luồng biến đổi dữ liệu: lưu bằng chứng nguồn, dựng hai phiên bản ánh xạ, tính lại số liệu, kiểm tra chất lượng rồi mới công bố. Các truy vấn minh họa dùng PostgreSQL và dữ liệu giả; nguyên tắc đối soát có thể áp dụng cho mô hình dbt hoặc tác vụ Spark.

Sau bài học, bạn cần làm được:

- Phân biệt **bảo toàn tổng tiền** với **phân bổ tiền đúng chủ sở hữu**.
- Đối chiếu ở ba mức: từng đơn, từng khách hàng và toàn hệ thống.
- Giữ nhóm chờ xác minh trong tổng kiểm soát, nhưng không gán nhóm này thành một khách hàng thật.
- Kiểm tra ánh xạ vùng theo ngày có hiệu lực và giữ mã vùng nguồn.
- Tính lại bảng phụ thuộc, phát hiện kết quả cũ còn sót và kiểm tra khả năng chạy lại cùng một quyết định.

## 2. Vì sao tổng doanh thu đúng vẫn chưa đủ?

Một đơn được chuyển từ C1 sang C2 không làm đổi số tiền của đơn. Vì vậy, tổng toàn hệ thống có thể hoàn toàn đúng trong khi báo cáo từng khách hàng vẫn sai.

Ngược lại, phép nối với bảng ánh xạ có hai dòng cùng khớp có thể nhân đôi một đơn. Nếu ở nơi khác lại có một đơn bị rơi do phép nối trong, hai sai lệch đôi khi bù nhau và tổng cuối cùng vẫn trông hợp lý.

Cần kiểm tra đồng thời các bất biến sau:

| Lớp kiểm tra | Điều phải giữ hoặc giải thích được |
|---|---|
| Tập đơn | Không thêm hoặc mất mã đơn trong phạm vi sửa định danh |
| Hạt dữ liệu | Mỗi phiên bản có đúng một dòng cho mỗi `order_id` |
| Số tiền gốc | Số tiền của từng đơn không đổi |
| Tổng hệ thống | Doanh thu đã gán cộng doanh thu chờ bằng tổng nguồn |
| Chủ sở hữu | Chỉ những đơn có hồ sơ liên quan đến quyết định mới đổi khách hàng |
| Mã tham chiếu | Mỗi đơn khớp đúng một vùng chuẩn theo ngày hiệu lực |
| Chạy lại | Không tạo thêm khách hàng, thêm dòng hay cộng tiền lần nữa |

Không dùng `SUM(DISTINCT amount)` để chữa doanh thu bị nhân đôi. Hai đơn hợp lệ có thể có cùng số tiền. Phải sửa số dòng của phép nối tại đúng khóa.

### Chốt phạm vi so sánh trước khi chạy

Hai vế trước và sau phải dùng cùng tập đơn, cùng thời điểm chốt dữ liệu và cùng cách tính số tiền. Nếu vừa sửa định danh vừa nhận thêm đơn mới, chênh lệch có thể đến từ hai nguyên nhân khác nhau.

Trong bài này:

- Mỗi đơn có một dòng và chỉ một chủ sở hữu tại mỗi phiên bản ánh xạ.
- `amount` là số tiền giả lập, cùng một đơn vị; không tự gán thêm tiền tệ, thuế hay hoàn trả.
- Tập bốn đơn được đóng băng trong suốt lần đối soát.
- Báo cáo “sau” là **tính lại các đơn lịch sử theo quyết định định danh mới**, không phải giả vờ rằng lịch sử xử lý ban đầu chưa từng xảy ra.

Trong hệ thống thật, nếu bảng nguồn ở cấp dòng hàng, khóa kiểm tra phải là khóa dòng hàng hoặc cần tổng hợp rõ về cấp đơn trước. Không ép tính duy nhất của `order_id` lên dữ liệu có nhiều dòng hàng hợp lệ.

## 3. Đề thực hành: tách hai hồ sơ bị ghép nhầm

### Bối cảnh và dữ liệu đầu vào

Một lần nạp cũ đã ghép ba hồ sơ CRM/A1, SHOP/B8 và CRM/A2 vào C1 vì cùng liên lạc P7. SHOP/B9 chưa được gán. Hai mã xác minh V1 và V2 là bằng chứng mạnh hơn liên lạc dùng chung của gia đình.

Trong tình huống này, `verified_id` thuộc cùng một không gian mã giữa hai nguồn. Nếu hai nguồn thực tế dùng các bộ mã xác minh độc lập, cần đưa cả cơ quan hoặc không gian cấp mã vào khóa, không được so sánh chuỗi mã đơn thuần.

| source | local_id | verified_id | contact | display_name | updated_on |
|---|---|---|---|---|---|
| CRM | A1 | V1 | P7 | An | 2026-01-03 |
| SHOP | B8 | V1 | P7 | An Nguyen | 2026-01-10 |
| CRM | A2 | V2 | P7 | Binh | 2026-01-04 |
| SHOP | B9 | chưa có | P7 | Binh Tran | 2026-01-11 |

| order_id | source | local_id | day | region_code | amount |
|---|---|---|---|---|---:|
| O1 | CRM | A1 | 2026-01-09 | N | 80 |
| O2 | SHOP | B8 | 2026-01-10 | N | 20 |
| O3 | CRM | A2 | 2026-01-11 | N | 50 |
| O4 | SHOP | B9 | 2026-01-11 | N | 10 |

Quyết định cần áp dụng:

1. Chỉ tự động ghép theo mã xác minh đã có. Giữ V1 ở C1, chuyển V2 sang C2, để B9 chờ thêm bằng chứng.
2. Chọn tên từ CRM trước; chỉ khi cùng độ tin cậy mới chọn bản ghi cập nhật mới nhất. Liên lạc P7 hoặc tên giống nhau không phải bằng chứng để kéo B9 vào C2.
3. Mã vùng nguồn N ánh xạ thành R1 trước ngày 10/01/2026 và thành R2 từ đầu ngày 10/01/2026. Luôn giữ mã N trên từng đơn.

### Sản phẩm cần nộp

- Bảng ánh xạ trước và sau theo khóa `(source, local_id)`, kèm lý do thay đổi.
- Danh sách hồ sơ chờ và lý do chưa gán.
- Kết quả kiểm tra doanh thu hệ thống, từng khách hàng, nhóm chờ và từng vùng.
- Truy vấn tìm những đơn có chủ sở hữu thay đổi.
- Bằng chứng chạy lại cùng quyết định không sinh thêm khách hàng hoặc thay kết quả đã tính.

Các kết quả số để tự đối chiếu nằm ở cuối bài. Trước hết, hãy tự xác định đơn nào phải thay đổi chủ sở hữu và đơn nào chỉ nhận vùng chuẩn khác nhau do ngày phát sinh.

## 4. Mô hình đối soát: giữ dữ liệu nguồn, thay liên kết có phiên bản

### 4.1. Ba loại khóa không được trộn lẫn

- `order_id`: định danh giao dịch trong bộ dữ liệu này.
- `(source, local_id)`: định danh hồ sơ ở nguồn, dùng để truy ngược.
- `customer_id`: định danh khách hàng chuẩn sau khi xử lý bằng chứng.

Không nối đơn với hồ sơ chỉ bằng `local_id`. Hai hệ thống có thể dùng cùng một mã cục bộ cho hai người khác nhau. Không nối theo `contact`: trong ca này chính P7 là nguyên nhân ghép nhầm.

Một bảng ánh xạ phù hợp có hạt:

> Một dòng cho mỗi bộ `(map_version, source, local_id)`.

Cho phép `customer_id` rỗng với hồ sơ đang chờ. Phải phân biệt:

- **Có dòng ánh xạ, khách hàng rỗng:** biết hồ sơ này, nhưng chưa đủ bằng chứng để gán.
- **Không có dòng ánh xạ:** lỗi độ phủ của luồng dữ liệu hoặc thiếu dữ liệu đầu vào.

Hai trạng thái này đều không được biến mất khi tổng hợp, nhưng chỉ trạng thái thứ nhất là hàng chờ hợp lệ trong bài.

### 4.2. Bảo toàn lịch sử xử lý

Giữ phiên bản `before` để tái hiện kết quả cũ; tạo `after` để tính lại. Không sửa đè các liên kết cũ rồi cố suy ra lịch sử từ bảng hiện tại.

Ngoài phiên bản ánh xạ, một lần chạy có thể lưu:

- Mã quyết định, bằng chứng và lý do tách.
- Phiên bản dữ liệu nguồn và bảng tham chiếu.
- Thời điểm chạy, phiên bản mã biến đổi và người hoặc quy trình phê duyệt.
- Kết quả kiểm tra trước khi công bố.

Báo cáo “theo cách đã biết lúc đó” và báo cáo “đã tính lại theo ánh xạ hiện tại” trả lời hai câu hỏi khác nhau. Đặt tên hoặc gắn phiên bản rõ để người dùng không vô tình so sánh lẫn.

## 5. Dựng bộ dữ liệu kiểm tra

Chạy phần thiết lập một lần trong một phiên PostgreSQL mới. Các bảng tạm chỉ phục vụ thực hành; không sửa dữ liệu sản xuất.

```sql
CREATE TEMP TABLE source_profile (
    source       text NOT NULL,
    local_id     text NOT NULL,
    verified_id  text,
    contact      text NOT NULL,
    display_name text NOT NULL,
    updated_on   date NOT NULL,
    PRIMARY KEY (source, local_id)
);

INSERT INTO source_profile VALUES
('CRM',  'A1', 'V1', 'P7', 'An',        DATE '2026-01-03'),
('SHOP', 'B8', 'V1', 'P7', 'An Nguyen', DATE '2026-01-10'),
('CRM',  'A2', 'V2', 'P7', 'Binh',      DATE '2026-01-04'),
('SHOP', 'B9', NULL, 'P7', 'Binh Tran', DATE '2026-01-11');

CREATE TEMP TABLE orders_raw (
    order_id    text PRIMARY KEY,
    source      text NOT NULL,
    local_id    text NOT NULL,
    day         date NOT NULL,
    region_code text NOT NULL,
    amount      numeric(18, 2) NOT NULL
);

INSERT INTO orders_raw VALUES
('O1', 'CRM',  'A1', DATE '2026-01-09', 'N', 80),
('O2', 'SHOP', 'B8', DATE '2026-01-10', 'N', 20),
('O3', 'CRM',  'A2', DATE '2026-01-11', 'N', 50),
('O4', 'SHOP', 'B9', DATE '2026-01-11', 'N', 10);

CREATE TEMP TABLE customer_registry (
    verified_id text PRIMARY KEY,
    customer_id text NOT NULL UNIQUE,
    decision_id text NOT NULL UNIQUE
);

-- C1 đã tồn tại; chưa tạo C2 trong phần thiết lập.
INSERT INTO customer_registry VALUES
('V1', 'C1', 'keep-v1-001');

CREATE TEMP TABLE identity_map (
    map_version text NOT NULL,
    source      text NOT NULL,
    local_id    text NOT NULL,
    customer_id text,
    reason      text NOT NULL,
    PRIMARY KEY (map_version, source, local_id)
);

INSERT INTO identity_map VALUES
('before', 'CRM',  'A1', 'C1', 'legacy_contact_P7'),
('before', 'SHOP', 'B8', 'C1', 'legacy_contact_P7'),
('before', 'CRM',  'A2', 'C1', 'legacy_contact_P7'),
('before', 'SHOP', 'B9', NULL, 'pending_verification');

CREATE TEMP TABLE region_map (
    region_code      text NOT NULL,
    canonical_region text NOT NULL,
    valid_from       date,
    valid_to         date
);

-- Cận đầu được lấy, cận cuối không được lấy: [valid_from, valid_to).
-- NULL biểu diễn phía thời gian không giới hạn trong bộ dữ liệu này.
INSERT INTO region_map VALUES
('N', 'R1', NULL,              DATE '2026-01-10'),
('N', 'R2', DATE '2026-01-10', NULL);
```

### Áp dụng quyết định tách có thể chạy lại

Mã quyết định `split-v2-001` và đích C2 được giữ ổn định. Không sinh một mã khách hàng ngẫu nhiên mỗi khi chạy lại.

```sql
BEGIN;

INSERT INTO customer_registry (verified_id, customer_id, decision_id)
VALUES ('V2', 'C2', 'split-v2-001')
ON CONFLICT (verified_id) DO NOTHING;

-- Không coi mọi xung đột là một lần chạy lại hợp lệ.
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM customer_registry
        WHERE verified_id = 'V2'
          AND customer_id = 'C2'
          AND decision_id = 'split-v2-001'
    ) THEN
        RAISE EXCEPTION 'Decision conflicts with existing customer registry';
    END IF;
END;
$$;

INSERT INTO identity_map
    (map_version, source, local_id, customer_id, reason)
SELECT
    'after',
    p.source,
    p.local_id,
    c.customer_id,
    CASE
        WHEN p.verified_id IS NULL THEN 'pending_verification'
        ELSE 'verified_id=' || p.verified_id
    END
FROM source_profile p
LEFT JOIN customer_registry c
    ON c.verified_id = p.verified_id
ON CONFLICT (map_version, source, local_id) DO NOTHING;

COMMIT;
```

Ở đây, dữ liệu nguồn được đóng băng và phiên bản `after` là ảnh chụp bất biến của đúng quyết định này. Khóa chính ngăn việc thêm lần nữa cùng một dòng. Đây không phải mẫu để bỏ qua mọi xung đột trong môi trường thật: nếu một phiên bản đã tồn tại nhưng khác nội dung dự kiến, phải dừng, kiểm tra và tạo phiên bản quyết định mới khi được chấp thuận, không im lặng sửa đè.

### Tạo lớp đơn đã làm giàu

```sql
CREATE TEMP VIEW reconciled_orders AS
SELECT
    v.map_version,
    o.order_id,
    o.source,
    o.local_id,
    o.day,
    o.region_code,
    r.canonical_region,
    o.amount,
    m.customer_id,
    (m.local_id IS NULL) AS mapping_missing
FROM orders_raw o
CROSS JOIN (VALUES ('before'), ('after')) AS v(map_version)
LEFT JOIN identity_map m
    ON m.map_version = v.map_version
   AND m.source = o.source
   AND m.local_id = o.local_id
LEFT JOIN region_map r
    ON r.region_code = o.region_code
   AND (r.valid_from IS NULL OR o.day >= r.valid_from)
   AND (r.valid_to IS NULL OR o.day < r.valid_to);
```

Phép nối trái giữ các đơn chưa gán. Cột `mapping_missing` phát hiện thiếu dòng ánh xạ, không đánh đồng với hàng chờ.

Cùng bảng vùng có hiệu lực được dùng cho cả hai phiên bản để cô lập tác động của việc tách định danh. Đề không cung cấp kết quả vùng mà lần nạp cũ từng lưu, nên không được tự khẳng định lịch sử đó đã ánh xạ đúng hay sai.

## 6. Kiểm tra cấu trúc trước khi kiểm tra doanh thu

### 6.1. Mỗi phiên bản phải có đúng một dòng cho mỗi đơn

```sql
SELECT map_version, order_id, COUNT(*) AS row_count
FROM reconciled_orders
GROUP BY map_version, order_id
HAVING COUNT(*) <> 1;
```

Kết quả hợp lệ là không có dòng. Tuy nhiên, truy vấn này riêng lẻ chưa chứng minh không mất đơn, vì đơn đã mất hoàn toàn sẽ không có nhóm để kiểm tra.

Đối chiếu thêm với nguồn:

```sql
SELECT
    map_version,
    COUNT(*) AS row_count,
    COUNT(DISTINCT order_id) AS distinct_orders,
    SUM(amount) AS total_amount,
    COUNT(*) FILTER (WHERE mapping_missing) AS missing_map_rows,
    COUNT(*) FILTER (WHERE canonical_region IS NULL) AS missing_region_rows
FROM reconciled_orders
GROUP BY map_version
ORDER BY map_version;
```

Chưa được đưa báo cáo ra sử dụng nếu có dòng thiếu ánh xạ hoặc thiếu vùng. Với số lượng lớn, không chỉ nhìn số dòng; cần đối chiếu cả tập khóa:

```sql
-- Đơn nguồn thiếu ở phiên bản after.
SELECT order_id
FROM orders_raw
EXCEPT
SELECT order_id
FROM reconciled_orders
WHERE map_version = 'after';

-- Đơn xuất hiện thừa ở phiên bản after.
SELECT order_id
FROM reconciled_orders
WHERE map_version = 'after'
EXCEPT
SELECT order_id
FROM orders_raw;
```

Hai truy vấn đều phải rỗng; làm tương tự cho `before`. `EXCEPT` kiểm tra tập khóa, còn truy vấn đếm theo đơn kiểm tra số lần xuất hiện. Hai kiểm tra bổ sung cho nhau.

### 6.2. Một đơn chỉ được khớp một khoảng hiệu lực của vùng

```sql
SELECT o.order_id, COUNT(r.canonical_region) AS region_matches
FROM orders_raw o
LEFT JOIN region_map r
    ON r.region_code = o.region_code
   AND (r.valid_from IS NULL OR o.day >= r.valid_from)
   AND (r.valid_to IS NULL OR o.day < r.valid_to)
GROUP BY o.order_id
HAVING COUNT(r.canonical_region) <> 1;
```

Kết quả phải rỗng. Số khớp bằng 0 nghĩa là khoảng trống tham chiếu; lớn hơn 1 nghĩa là chồng khoảng hiệu lực.

Không dùng `BETWEEN` cho hai khoảng tiếp giáp cùng lấy cả hai đầu. Nếu cả R1 và R2 đều chứa ngày 10/01, O2 có thể nhân thành hai dòng. Dùng khoảng nửa mở để ngày chuyển đổi thuộc đúng R2.

Bộ dữ liệu dùng kiểu ngày. Nếu nguồn thật là dấu thời gian, cần chốt múi giờ nghiệp vụ trước khi xác định “đầu ngày”; không âm thầm cắt ngày theo múi giờ máy chạy.

## 7. Đối soát toàn hệ thống và theo chủ sở hữu

### 7.1. Tổng toàn hệ thống phải gồm hàng chờ

```sql
SELECT
    map_version,
    SUM(amount) AS system_revenue,
    COALESCE(
        SUM(amount) FILTER (
            WHERE customer_id IS NOT NULL AND NOT mapping_missing
        ), 0
    ) AS assigned_revenue,
    COALESCE(
        SUM(amount) FILTER (
            WHERE customer_id IS NULL AND NOT mapping_missing
        ), 0
    ) AS pending_revenue,
    COALESCE(
        SUM(amount) FILTER (WHERE mapping_missing), 0
    ) AS missing_map_revenue
FROM reconciled_orders
GROUP BY map_version
ORDER BY map_version;
```

Chỉ chấp nhận khi:

> Tổng nguồn = doanh thu đã gán + doanh thu chờ; doanh thu thiếu dòng ánh xạ = 0.

Không tính doanh thu thiếu ánh xạ bằng 0 là đủ bằng chứng: một đơn thiếu ánh xạ có thể có số tiền 0 hoặc nhiều dòng có thể bù nhau. Vì vậy vẫn phải kiểm tra số dòng lỗi ở mục 6.

Với tiền được lưu bằng kiểu thập phân, bài này đối chiếu chính xác, không cần ngưỡng sai số. Trong mô hình có quy đổi tiền tệ hoặc làm tròn, ngưỡng phải được quy định theo nghiệp vụ, không chọn tùy ý để kiểm tra chuyển sang màu xanh.

### 7.2. Tính chênh lệch từng khách hàng, kể cả khách hàng mới

Dùng nối ngoài đầy đủ để không bỏ sót C2 vì nó chưa xuất hiện ở vế trước. Nhóm chờ được nhóm theo giá trị rỗng, chỉ gắn nhãn lúc hiển thị.

```sql
WITH revenue AS (
    SELECT map_version, customer_id, SUM(amount) AS revenue
    FROM reconciled_orders
    GROUP BY map_version, customer_id
),
b AS (
    SELECT customer_id, revenue FROM revenue WHERE map_version = 'before'
),
a AS (
    SELECT customer_id, revenue FROM revenue WHERE map_version = 'after'
)
SELECT
    COALESCE(b.customer_id, a.customer_id, '(chờ xác minh)') AS owner_group,
    COALESCE(b.revenue, 0) AS before_revenue,
    COALESCE(a.revenue, 0) AS after_revenue,
    COALESCE(a.revenue, 0) - COALESCE(b.revenue, 0) AS delta
FROM b
FULL OUTER JOIN a
    ON b.customer_id IS NOT DISTINCT FROM a.customer_id
ORDER BY owner_group;
```

`IS NOT DISTINCT FROM` coi hai giá trị rỗng là bằng nhau để hai nhóm chờ khớp với nhau. So sánh bằng `=` thông thường không làm điều đó.

Tổng các chênh lệch phải bằng 0 khi chỉ phân bổ lại cùng tập đơn. Nhưng điều này vẫn chưa xác nhận đúng khách hàng: chuyển nhầm từ C1 sang một khách hàng khác cũng có tổng chênh lệch bằng 0. Phải đối chiếu danh sách đơn thay đổi với bằng chứng tách.

### 7.3. Tìm từng đơn có chủ sở hữu thay đổi

```sql
SELECT
    b.order_id,
    b.source,
    b.local_id,
    b.customer_id AS owner_before,
    a.customer_id AS owner_after,
    a.amount,
    m.reason
FROM reconciled_orders b
JOIN reconciled_orders a
    ON a.order_id = b.order_id
   AND a.map_version = 'after'
LEFT JOIN identity_map m
    ON m.map_version = 'after'
   AND m.source = a.source
   AND m.local_id = a.local_id
WHERE b.map_version = 'before'
  AND b.customer_id IS DISTINCT FROM a.customer_id
ORDER BY b.order_id;
```

Dùng so sánh khác biệt có xét giá trị rỗng để không bỏ qua trường hợp từ chờ sang đã gán hoặc ngược lại. Truy vấn này dùng nối trong vì tập đơn phải được chứng minh giống nhau trước đó; các đơn bị thêm hoặc mất cần được báo riêng bằng kiểm tra tập khóa.

Kiểm tra thêm số tiền của từng đơn không bị sửa:

```sql
SELECT b.order_id, b.amount AS before_amount, a.amount AS after_amount
FROM reconciled_orders b
JOIN reconciled_orders a
    ON a.order_id = b.order_id
   AND a.map_version = 'after'
WHERE b.map_version = 'before'
  AND b.amount IS DISTINCT FROM a.amount;
```

Trong mô hình thật, nên so sánh với số tiền nguồn độc lập hoặc ảnh chụp trước khi sửa. Ở ví dụ này, cả hai phiên bản đọc cùng `orders_raw`, nên kiểm tra là một bất biến của cách dựng dữ liệu.

## 8. Kiểm tra hàng chờ, tên chuẩn và vùng

### 8.1. Hàng chờ phải có thể xử lý tiếp

```sql
SELECT
    p.source,
    p.local_id,
    p.verified_id,
    p.contact,
    p.display_name,
    m.reason
FROM identity_map m
JOIN source_profile p
    ON p.source = m.source AND p.local_id = m.local_id
WHERE m.map_version = 'after'
  AND m.customer_id IS NULL
ORDER BY p.source, p.local_id;
```

Giữ khóa nguồn, thông tin đang có và lý do chờ. Không đổi tên nhóm chờ thành C2 chỉ vì tên “Binh Tran” có vẻ gần với “Binh”. Có thể bổ sung trạng thái xử lý và bằng chứng cần xin thêm trong hệ thống thật, nhưng không tự tạo bằng chứng xác minh.

### 8.2. Tên chuẩn không phải khóa để cộng doanh thu

Theo quy tắc đề bài, độ tin cậy nguồn được xét trước độ mới. Bản ghi SHOP mới hơn không đánh bại bản ghi CRM chỉ vì ngày cập nhật lớn hơn.

```sql
WITH candidates AS (
    SELECT
        m.customer_id,
        p.source,
        p.local_id,
        p.display_name,
        ROW_NUMBER() OVER (
            PARTITION BY m.customer_id
            ORDER BY
                CASE WHEN p.source = 'CRM' THEN 0 ELSE 1 END,
                p.updated_on DESC,
                p.source,
                p.local_id
        ) AS name_rank
    FROM identity_map m
    JOIN source_profile p
        ON p.source = m.source AND p.local_id = m.local_id
    WHERE m.map_version = 'after'
      AND m.customer_id IS NOT NULL
)
SELECT customer_id, display_name, source, local_id
FROM candidates
WHERE name_rank = 1
ORDER BY customer_id;
```

Hai khóa cuối làm kết quả ổn định khi độ tin cậy và ngày cập nhật bằng nhau. Trong dữ liệu hiện tại không có tình huống hòa đó. Luôn tổng hợp bằng `customer_id` rồi mới gắn tên hiển thị; hai người có thể cùng tên và một người có thể đổi tên.

### 8.3. Đối soát vùng độc lập với việc đã xác minh khách hàng

```sql
SELECT canonical_region, COUNT(*) AS orders, SUM(amount) AS revenue
FROM reconciled_orders
WHERE map_version = 'after'
GROUP BY canonical_region
ORDER BY canonical_region;

-- Kiểm tra trực tiếp hai phía biên ngày.
SELECT order_id, day, region_code, canonical_region, amount
FROM reconciled_orders
WHERE map_version = 'after'
  AND order_id IN ('O1', 'O2')
ORDER BY order_id;
```

Không thêm điều kiện `customer_id IS NOT NULL` vào báo cáo vùng toàn hệ thống. O4 chưa có khách hàng, nhưng vẫn có ngày, mã vùng nguồn và số tiền hợp lệ.

Nếu tổng theo khách hàng đúng mà tổng vùng sai, kiểm tra phép nối tham chiếu và điều kiện ngày trước. Nếu tổng vùng đúng mà số từng khách hàng sai, kiểm tra ánh xạ định danh trước. Hai chiều này giúp khoanh vùng lỗi, không thay thế đối soát từng đơn.

## 9. Tính lại các bảng phụ thuộc mà không giữ số liệu cũ

Một luồng thường có quan hệ phụ thuộc:

```text
Hồ sơ nguồn ──> bảng ánh xạ định danh ──┐
                                      ├─> đơn đã làm giàu ─> doanh thu ngày/khách hàng
Đơn nguồn + bảng vùng theo hiệu lực ───┘                  └> doanh thu ngày/vùng
```

Phạm vi chịu ảnh hưởng của quyết định tách không phải mọi đơn có liên lạc P7. Trước hết tìm các khóa hồ sơ đổi khách hàng, sau đó truy ngược đến đơn qua đúng `(source, local_id)`.

Với tập thực hành nhỏ, tính lại toàn bộ các bảng phụ thuộc là cách đơn giản nhất. Khi dữ liệu lớn:

1. Chốt phiên bản nguồn và tạo ánh xạ mới trong vùng làm việc riêng.
2. Lấy tập đơn bị ảnh hưởng và cả khóa tổng hợp cũ lẫn mới.
3. Tính lại từ lớp đơn gốc, không cộng chênh lệch thủ công vào tổng hiện tại.
4. Thay thế phạm vi dữ liệu chịu ảnh hưởng hoặc xuất bản một phiên bản tổng hợp mới.
5. Chạy các kiểm tra cấu trúc và đối soát rồi mới chuyển báo cáo sang phiên bản mới.

Nếu bảng tổng hợp có hạt `(day, customer_id)`, khi một đơn rời C1 sang C2 thì phải xử lý cả nhóm C1 cũ lẫn C2 mới. Chỉ chèn hoặc cập nhật nhóm mới mà không xóa nhóm cũ có thể để lại doanh thu ma.

Trong dbt, đặt kiểm tra tính duy nhất cho khóa hạt thực, kiểm tra độ phủ ánh xạ và truy vấn đối soát không trả dòng lỗi. Trong Spark, tránh cách xử lý thay đổi định danh bằng việc nối thêm cùng đơn vào bảng đích; cần khóa cập nhật hoặc thay thế phân vùng rõ ràng. Chọn cách triển khai phù hợp kho lưu trữ, nhưng giữ nguyên các điều kiện nghiệm thu.

Cũng cần lưu ý với xử lý tăng dần: thay đổi bảng định danh có thể tác động một đơn lịch sử dù `updated_on` của chính đơn không đổi. Bộ lọc “chỉ lấy đơn mới cập nhật” sẽ bỏ sót trường hợp đó.

Với luồng thời gian thực, một thay đổi định danh phải kích hoạt cơ chế tính lại hoặc điều chỉnh theo khóa đơn. Không chỉ bổ sung số tiền vào C2 mà quên rút khỏi C1. Nếu không hỗ trợ sửa lịch sử trực tiếp, cần một quy trình điều chỉnh được theo dõi và đối soát riêng.

## 10. Chạy lại và điều kiện công bố

### 10.1. Thực hiện kiểm tra chạy lại

Chạy lại **chỉ khối áp dụng quyết định tách** ở mục 5, trong cùng phiên đã có dữ liệu. Không chạy lại phần tạo bảng thiết lập.

Sau đó chạy:

```sql
SELECT COUNT(*) AS customer_count
FROM customer_registry;

SELECT verified_id, customer_id, decision_id
FROM customer_registry
ORDER BY verified_id;

SELECT map_version, COUNT(*) AS mapping_rows
FROM identity_map
GROUP BY map_version
ORDER BY map_version;
```

Chạy lại các truy vấn tổng doanh thu, chênh lệch khách hàng và chủ sở hữu thay đổi. Kết quả phải giống lần đầu.

Có thể kiểm tra nội dung phiên bản `after` có còn đúng với hồ sơ và sổ đăng ký đã đóng băng hay không bằng hai chiều so sánh:

```sql
WITH expected AS (
    SELECT p.source, p.local_id, c.customer_id
    FROM source_profile p
    LEFT JOIN customer_registry c
        ON c.verified_id = p.verified_id
),
actual AS (
    SELECT source, local_id, customer_id
    FROM identity_map
    WHERE map_version = 'after'
)
SELECT 'missing_or_wrong' AS issue, d.*
FROM (
    SELECT * FROM expected
    EXCEPT
    SELECT * FROM actual
) d
UNION ALL
SELECT 'extra_or_wrong' AS issue, d.*
FROM (
    SELECT * FROM actual
    EXCEPT
    SELECT * FROM expected
) d;
```

Kết quả phải rỗng. Không nhầm **chạy lại cùng quyết định** với **nhận thêm bằng chứng mới**. Khi B9 có bằng chứng đủ mạnh trong tương lai, đó là một quyết định và phiên bản khác, không phải lý do sửa lén ảnh chụp của lần chạy này.

### 10.2. Cổng kiểm tra trước khi xuất bản

| Nhóm kiểm tra | Điều kiện đạt |
|---|---|
| Khóa và độ phủ | Đủ bốn đơn; mỗi đơn đúng một dòng mỗi phiên bản; không thiếu dòng ánh xạ |
| Tham chiếu | Mỗi đơn khớp đúng một vùng; mã nguồn không bị ghi đè |
| Tiền | Số tiền từng đơn và tổng nguồn không đổi |
| Phân bổ | Chênh lệch khách hàng được giải thích bằng danh sách đơn đổi chủ |
| Hàng chờ | Có danh sách truy ngược được; không bị loại khỏi tổng |
| Bảng phụ thuộc | Không còn nhóm tổng hợp cũ chứa phần tiền đã chuyển |
| Chạy lại | Không tăng số khách hàng hoặc dòng ánh xạ; kết quả không đổi |
| Dấu vết | Biết phiên bản nguồn, ánh xạ, tham chiếu và quyết định đã dùng |

Nếu lỗi, giữ phiên bản mới ở trạng thái chưa công bố và để báo cáo tiếp tục đọc phiên bản đã được xác nhận. Không chỉ sửa con số trên bảng tổng để vượt kiểm tra: phải sửa nguyên nhân ở liên kết, hạt dữ liệu hoặc phép biến đổi rồi tính lại.

## 11. Tự đối chiếu kết quả

### 11.1. Ánh xạ và lý do tách

| source | local_id | verified_id | Trước | Sau | Lý do |
|---|---|---|---|---|---|
| CRM | A1 | V1 | C1 | C1 | Giữ khách hàng đã xác minh V1 |
| SHOP | B8 | V1 | C1 | C1 | Cùng V1 với A1, không cần đổi chủ |
| CRM | A2 | V2 | C1 | C2 | V2 khác V1; ghép theo liên lạc chung trước đây là sai |
| SHOP | B9 | chưa có | chờ | chờ | Không đủ bằng chứng để tự gán |

Tên chuẩn sau quyết định: **C1 = An**, **C2 = Binh**. Hàng chờ gồm SHOP/B9, tên nguồn Binh Tran, liên lạc P7 và lý do thiếu xác minh. Không có C3.

### 11.2. Doanh thu theo khách hàng và toàn hệ thống

| Nhóm | Trước | Sau | Chênh lệch |
|---|---:|---:|---:|
| C1 | 150 | 100 | -50 |
| C2 | 0 | 50 | +50 |
| Chờ xác minh | 10 | 10 | 0 |
| **Toàn hệ thống** | **160** | **160** | **0** |

Doanh thu đã gán là 150 ở cả hai phiên bản; doanh thu chờ là 10. Sau sửa, tổng C1 và C2 bằng 150, không phải tổng toàn hệ thống 160. Phần 10 còn lại không được che đi.

Truy vấn đổi chủ trả đúng một đơn:

| order_id | source | local_id | Chủ trước | Chủ sau | amount |
|---|---|---|---|---|---:|
| O3 | CRM | A2 | C1 | C2 | 50 |

O1 và O2 giữ C1. O4 vẫn chờ; không được kéo theo sang C2 vì dùng chung P7.

### 11.3. Doanh thu vùng và biên hiệu lực

| Vùng chuẩn | Đơn | Doanh thu |
|---|---|---:|
| R1 | O1 | 80 |
| R2 | O2, O3, O4 | 80 |
| **Tổng** | **4 đơn** | **160** |

O1 ngày 09/01/2026 thuộc R1. O2 ngày 10/01/2026 thuộc R2. Cả hai vẫn lưu `region_code = N`. Nếu R2 chỉ bằng 70, kiểm tra xem O4 có bị loại do chưa gán khách hàng hay không.

### 11.4. Dấu hiệu chạy lại thành công

- Sổ đăng ký vẫn có đúng hai khách hàng: V1 → C1 và V2 → C2.
- Mỗi phiên bản ánh xạ có bốn dòng, tổng hai phiên bản là tám dòng.
- Lớp đơn đã làm giàu có bốn mã đơn duy nhất cho mỗi phiên bản.
- So sánh nội dung ánh xạ dự kiến với thực tế không trả dòng lỗi.
- Tổng tiền và danh sách đơn đổi chủ không thay đổi sau lần chạy lại.
- Không tạo C3, không tạo thêm O3 và không cộng thêm 50 vào C2.

**Kết luận:** bảo toàn tổng là điều kiện cần, không phải bằng chứng hoàn tất. Một lần sửa định danh chỉ được coi là kiểm soát tốt khi giải thích được tiền đã chuyển từ đâu sang đâu, vẫn giữ dữ liệu chờ và có thể tái hiện cùng kết quả từ dữ liệu nguồn có phiên bản.
