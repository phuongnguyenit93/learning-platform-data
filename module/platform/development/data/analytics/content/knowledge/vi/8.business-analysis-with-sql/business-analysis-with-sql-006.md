# Ghép giá có hiệu lực tại thời điểm bán và phát hiện khoảng giá chồng lấn

> **Câu hỏi trọng tâm:** “Tại đúng thời điểm một giao dịch được thực hiện, phiên bản giá nào có hiệu lực?” Muốn trả lời bằng SQL, cần ghép theo **khóa nghiệp vụ và khoảng thời gian có hiệu lực**, đồng thời kiểm tra mỗi giao dịch có **đúng một** mức giá phù hợp hay không. Một phép ghép trả về nhiều mức giá không thể được “chữa” bằng cách lấy đại một dòng.

Trong chương **Bài toán kinh doanh với SQL** của module **DATA_ANALYTICS**, bài học này chuyển một yêu cầu kinh doanh thành kế hoạch phân tích dữ liệu có thể kiểm chứng. SQL giúp dựng đúng tập dữ liệu giao dịch và giá lịch sử; Python hoặc R sau đó có thể được dùng để khám phá chênh lệch giá, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc hoặc dự báo, từ đó đề xuất hành động có căn cứ. Nhưng trước khi tính KPI, phải biết **giá nào thực sự áp dụng tại thời điểm bán** và **dữ liệu giá có khoảng chồng lấn, khoảng trống hay không**.

Sau bài này, bạn có thể: (1) mô hình hóa lịch sử giá bằng khoảng nửa mở; (2) viết phép **temporal/as-of join**; (3) phân loại giao dịch có 0, 1 hoặc nhiều phiên bản giá khớp; (4) phát hiện hai khoảng giá chồng lấn và khoảng hở; (5) tránh nhân bản doanh thu khi ghép; (6) thiết kế kiểm tra chất lượng, quy tắc xử lý ngoại lệ và báo cáo kết quả có thể sử dụng cho quyết định kinh doanh.

## 1. Vì sao không thể ghép giao dịch với “giá hiện tại”?

Giả sử một tin đăng cho thuê có giá 900.000 đồng trước khi tăng lên 1.000.000 đồng. Nếu hôm nay tra bảng giá **hiện tại** rồi gắn 1.000.000 đồng cho mọi giao dịch trong quá khứ, báo cáo chênh lệch giá, biên lợi nhuận hoặc tác động thay đổi giá sẽ bị sai.

Một giao dịch bán/đặt chỗ có ít nhất ba khái niệm cần tách:

- **Giá niêm yết có hiệu lực (*effective/list price*):** mức giá được cấu hình cho một sản phẩm hoặc tin đăng trong một khoảng thời gian.
- **Số tiền khách thực trả (*charged amount*):** có thể khác giá niêm yết do khuyến mãi, phí, thuế, tiền tệ, phụ phí hoặc điều chỉnh.
- **Doanh thu được ghi nhận:** phụ thuộc quy tắc kế toán, thời điểm cung cấp dịch vụ, hủy/hoàn tiền và các khoản điều chỉnh; không được tự đồng nhất với hai số trên.

Câu hỏi của bài này là: **“Giá niêm yết nào có hiệu lực vào thời điểm bán?”**, chưa phải “giá nào lẽ ra được tính cho khách sau mọi ưu đãi” hay “doanh thu kế toán bao nhiêu”.

### Hợp đồng nghiệp vụ trước khi viết SQL

| Thành phần | Quy tắc của ví dụ |
|---|---|
| Đối tượng ghép | Một giao dịch bán, khóa `sale_id` duy nhất. |
| Khóa bảng giá | Cặp (`listing_id`, `currency`). Hệ thống thật có thể cần thêm thị trường, kênh, nhóm khách, gói giá hoặc hợp đồng. |
| Thời điểm có hiệu lực | `sold_at` của giao dịch, được ghi nhận có múi giờ. |
| Khoảng phiên bản giá | `[valid_from, valid_to)`, gồm đầu và **không gồm cuối**. |
| Khoảng chưa kết thúc | `valid_to IS NULL` nghĩa là giá vẫn có hiệu lực về phía tương lai **theo quy ước của ví dụ**. |
| Điều kiện đạt | Mỗi `sale_id` phải khớp **chính xác một** bản ghi giá theo khóa và thời điểm. |
| Ngoại lệ | Khớp 0 giá: thiếu khoảng; khớp từ 2 giá: có nhiều ứng viên, cần điều tra. |
| Đầu ra | `effective_base_price_vnd` nếu khớp duy nhất, trạng thái kiểm tra, danh sách ứng viên và lý do ngoại lệ. |

**Chốt mốc thời gian theo nghiệp vụ:** Nếu giá được “khóa” khi đặt chỗ, dùng thời điểm chốt đặt chỗ; nếu giá được áp khi thanh toán, cần dùng mốc xác nhận thanh toán theo chính sách. Không mặc định `created_at`, `paid_at` và `sold_at` là một.

## 2. Mô hình khoảng giá nửa mở [valid_from, valid_to)

Một phiên bản giá có cấu trúc:

```text
price_id | listing_id | currency | valid_from | valid_to | base_price_vnd
```

Điều kiện mức giá có hiệu lực tại thời điểm `t`:

```text
valid_from <= t
AND (t < valid_to OR valid_to IS NULL)
```

Đây là khoảng **nửa mở** `[valid_from, valid_to)`. Nó giải quyết ranh giới mà không phải trừ đi “một mili-giây” hoặc “một giây” — những phép trừ dễ sai khi độ chính xác timestamp thay đổi.

Ví dụ:

| Phiên bản | Khoảng hiệu lực | Giá |
|---|---|---:|
| P001 | [01/12 00:00, 02/12 12:00) | 900.000 VND |
| P002 | [02/12 12:00, 04/12 00:00) | 1.000.000 VND |

Tại **02/12 11:59:59**, P001 có hiệu lực. Tại **02/12 12:00:00**, P001 **hết hiệu lực** và P002 **bắt đầu**. Hai khoảng “chạm đầu–cuối” như vậy **không chồng lấn**. Nếu dùng điều kiện `t <= valid_to`, một giao dịch đúng 12:00 có thể khớp cả hai giá.

Quy tắc chất lượng cần có trước khi ghép:

- `valid_from` phải có giá trị, và khi `valid_to` khác `NULL` thì `valid_to > valid_from`.
- Mỗi hàng phải có khóa xác định `price_id`; ID này **không** thay thế khóa nghiệp vụ (`listing_id`, `currency`).
- Hai phiên bản cùng khóa chỉ được chồng thời gian nếu đó là chính sách giá hợp lệ **đã được biểu diễn bằng thêm chiều phân biệt** (ví dụ kênh hoặc nhóm khách), không được tự coi mọi chồng lấn là ưu tiên “giá mới nhất”.
- Cần ghi rõ ý nghĩa của `NULL` ở `valid_to`. Trong ví dụ này là “chưa có điểm kết thúc”, **không phải** “không biết thời gian kết thúc”.

## 3. Bộ dữ liệu PostgreSQL tự chứa

Dữ liệu dưới đây **hoàn toàn giả định để học**, không phải thông tin nội bộ hay số thực tế của doanh nghiệp. Có **6 phiên bản giá** trên hai tin đăng L01, L02, và **8 giao dịch**. Toàn bộ mốc thời gian viết theo múi giờ **+07:00** (Asia/Ho_Chi_Minh); PostgreSQL lưu `TIMESTAMPTZ` theo thời điểm tuyệt đối để so sánh nhất quán.

### 3.1. Lịch sử giá

| price_id | listing_id | Giá (VND) | Có hiệu lực từ (+07:00) | Hết hiệu lực tại (+07:00) |
|---|---|---:|---|---|
| P001 | L01 | 900.000 | 01/12 00:00 | 02/12 12:00 |
| P002 | L01 | 1.000.000 | 02/12 12:00 | 04/12 00:00 |
| P003 | L01 | 1.050.000 | 03/12 00:00 | 03/12 18:00 |
| P004 | L01 | 1.200.000 | 04/12 09:00 | Chưa kết thúc |
| P005 | L02 | 700.000 | 01/12 00:00 | 02/12 00:00 |
| P006 | L02 | 750.000 | 02/12 00:00 | Chưa kết thúc |

Các ngày trên đều thuộc **tháng 12/2026**. P002 và P003 ở L01 chồng lấn **18 giờ** trong ngày 03/12; L01 cũng có khoảng trống **9 giờ** từ 04/12 00:00 đến 04/12 09:00. Hai phiên bản P005/P006 của L02 liền nhau, không chồng và không hở ở ranh giới.

### 3.2. Dữ liệu bán

| sale_id | listing_id | sold_at (+07:00, tháng 12/2026) | charged_amount_vnd | Tình huống |
|---|---|---|---:|---|
| S001 | L01 | 01/12 14:00 | 900.000 | Khớp P001 |
| S002 | L01 | 02/12 12:00 | 1.000.000 | Đúng ranh giới P001/P002 |
| S003 | L01 | 03/12 12:00 | 1.050.000 | Rơi vào khoảng chồng P002/P003 |
| S004 | L01 | 03/12 18:00 | 1.000.000 | Đúng thời điểm P003 hết hiệu lực |
| S005 | L01 | 04/12 05:00 | 1.100.000 | Rơi vào khoảng thiếu giá |
| S006 | L01 | 04/12 09:00 | 1.200.000 | P004 bắt đầu có hiệu lực |
| S007 | L02 | 01/12 11:00 | 700.000 | Khớp P005 |
| S008 | L02 | 02/12 00:00 | 750.000 | Đúng ranh giới P005/P006 |

**Không dùng** `charged_amount_vnd` để tự suy ra P002 hay P003 “đúng” cho S003. Số tiền khách trả có thể chịu chiết khấu hoặc phụ phí; nó không tự chứng minh phiên bản giá gốc nào đã được áp dụng.

### 3.3. Tạo bảng và nạp dữ liệu

```sql
-- Cú pháp PostgreSQL. Chạy trong một phiên; TEMP TABLE không ghi vào dữ liệu thật.
CREATE TEMP TABLE price_versions (
    price_id       TEXT PRIMARY KEY,
    listing_id     TEXT NOT NULL,
    currency       TEXT NOT NULL,
    valid_from     TIMESTAMPTZ NOT NULL,
    valid_to       TIMESTAMPTZ,
    base_price_vnd BIGINT NOT NULL CHECK (base_price_vnd > 0),
    CHECK (valid_to IS NULL OR valid_to > valid_from)
);

CREATE TEMP TABLE sales (
    sale_id            TEXT PRIMARY KEY,
    listing_id         TEXT NOT NULL,
    currency           TEXT NOT NULL,
    sold_at            TIMESTAMPTZ NOT NULL,
    charged_amount_vnd BIGINT NOT NULL
);

INSERT INTO price_versions
    (price_id, listing_id, currency, valid_from, valid_to, base_price_vnd)
VALUES
    ('P001','L01','VND',
     TIMESTAMPTZ '2026-12-01 00:00:00+07',
     TIMESTAMPTZ '2026-12-02 12:00:00+07',  900000),
    ('P002','L01','VND',
     TIMESTAMPTZ '2026-12-02 12:00:00+07',
     TIMESTAMPTZ '2026-12-04 00:00:00+07', 1000000),
    ('P003','L01','VND',
     TIMESTAMPTZ '2026-12-03 00:00:00+07',
     TIMESTAMPTZ '2026-12-03 18:00:00+07', 1050000),
    ('P004','L01','VND',
     TIMESTAMPTZ '2026-12-04 09:00:00+07',
     NULL, 1200000),
    ('P005','L02','VND',
     TIMESTAMPTZ '2026-12-01 00:00:00+07',
     TIMESTAMPTZ '2026-12-02 00:00:00+07',  700000),
    ('P006','L02','VND',
     TIMESTAMPTZ '2026-12-02 00:00:00+07',
     NULL, 750000);

INSERT INTO sales
    (sale_id, listing_id, currency, sold_at, charged_amount_vnd)
VALUES
    ('S001','L01','VND',TIMESTAMPTZ '2026-12-01 14:00:00+07',  900000),
    ('S002','L01','VND',TIMESTAMPTZ '2026-12-02 12:00:00+07', 1000000),
    ('S003','L01','VND',TIMESTAMPTZ '2026-12-03 12:00:00+07', 1050000),
    ('S004','L01','VND',TIMESTAMPTZ '2026-12-03 18:00:00+07', 1000000),
    ('S005','L01','VND',TIMESTAMPTZ '2026-12-04 05:00:00+07', 1100000),
    ('S006','L01','VND',TIMESTAMPTZ '2026-12-04 09:00:00+07', 1200000),
    ('S007','L02','VND',TIMESTAMPTZ '2026-12-01 11:00:00+07',  700000),
    ('S008','L02','VND',TIMESTAMPTZ '2026-12-02 00:00:00+07',  750000);
```

Cấu trúc có `PRIMARY KEY` và kiểm tra khoảng có độ dài dương, nhưng **chưa cấm chồng lấn giữa hai hàng khác `price_id`**. Cố ý giữ P002/P003 chồng nhau để bài học chỉ ra và xử lý ngoại lệ.

## 4. Ghép giá có hiệu lực tại thời điểm bán (as-of join)

Phép ghép đúng phải thỏa đồng thời **khóa nghiệp vụ** và **thời gian hiệu lực**:

```sql
SELECT
    s.sale_id,
    s.listing_id,
    s.sold_at,
    s.charged_amount_vnd,
    p.price_id,
    p.base_price_vnd
FROM sales AS s
LEFT JOIN price_versions AS p
    ON p.listing_id = s.listing_id
   AND p.currency = s.currency
   AND p.valid_from <= s.sold_at
   AND (s.sold_at < p.valid_to OR p.valid_to IS NULL)
ORDER BY s.sale_id, p.price_id;
```

Dùng `LEFT JOIN` để **không làm mất giao dịch không có giá phù hợp**. Nếu dùng `INNER JOIN`, S005 sẽ biến mất khỏi kết quả và báo cáo dễ che giấu lỗ hổng dữ liệu.

### Kết quả ứng viên

| sale_id | Các price_id khớp | Số ứng viên |
|---|---|---:|
| S001 | P001 | 1 |
| S002 | P002 | 1 |
| S003 | **P002, P003** | **2** |
| S004 | P002 | 1 |
| S005 | **Không có** | **0** |
| S006 | P004 | 1 |
| S007 | P005 | 1 |
| S008 | P006 | 1 |

Có **8 giao dịch**, **6 giao dịch khớp duy nhất**, **1 giao dịch khớp 2 phiên bản giá** và **1 giao dịch khớp 0 phiên bản giá**.

- S002 ở đúng đầu P002 nên khớp P002, không khớp P001.
- S004 ở đúng cuối P003 nên **không** khớp P003 nhưng vẫn khớp P002.
- S006 ở đúng đầu P004 nên khớp P004.
- S008 ở đúng đầu P006 nên khớp P006, không khớp P005.

**Cẩn thận số dòng:** Phép `LEFT JOIN` trả **9 dòng**: 8 giao dịch đầu vào, cộng thêm một dòng ứng viên thứ hai cho S003; S005 vẫn xuất hiện dưới dạng một dòng với cột giá `NULL`. Có **8 bản ghi ghép có price_id khác NULL** và **1 dòng không khớp**. Số dòng của phép ghép không tương đương số giao dịch.

## 5. Không nhân bản doanh thu: kiểm tra số ứng viên trước khi xuất KPI

Một lỗi nghiêm trọng là ghép giá rồi cộng số tiền bán trên tất cả dòng kết quả:

```sql
-- SAI nếu dùng để báo "tổng số tiền của 8 giao dịch":
SELECT SUM(s.charged_amount_vnd) AS inflated_total_vnd
FROM sales s
LEFT JOIN price_versions p
    ON p.listing_id = s.listing_id
   AND p.currency = s.currency
   AND p.valid_from <= s.sold_at
   AND (s.sold_at < p.valid_to OR p.valid_to IS NULL);
```

S003 khớp hai phiên bản nên số tiền **1.050.000 VND bị cộng hai lần**:

- Tổng số tiền trên bảng `sales` gốc: **7.700.000 VND**.
- Tổng sau ghép nếu `SUM(s.charged_amount_vnd)`: **8.750.000 VND**.
- Sai lệch: **+1.050.000 VND**, do **nhân đôi một giao dịch**, không phải phát sinh bán hàng mới.

Không được xem `SELECT DISTINCT` hay `DISTINCT ON (sale_id)` là cách chữa mặc định. Chúng có thể giấu một chồng lấn giá hợp lệ về mặt dữ liệu nhưng chưa giải quyết về mặt nghiệp vụ.

### Phân loại 0, 1, nhiều ứng viên ngay trong SQL

```sql
WITH candidate_check AS (
    SELECT
        s.sale_id,
        s.listing_id,
        s.sold_at,
        s.charged_amount_vnd,
        COUNT(p.price_id) AS candidate_count,
        STRING_AGG(p.price_id, ', ' ORDER BY p.price_id)
            AS candidate_price_ids,
        CASE
            WHEN COUNT(p.price_id) = 1
            THEN MAX(p.base_price_vnd)
            ELSE NULL
        END AS effective_base_price_vnd
    FROM sales AS s
    LEFT JOIN price_versions AS p
        ON p.listing_id = s.listing_id
       AND p.currency = s.currency
       AND p.valid_from <= s.sold_at
       AND (s.sold_at < p.valid_to OR p.valid_to IS NULL)
    GROUP BY
        s.sale_id, s.listing_id, s.sold_at, s.charged_amount_vnd
)
SELECT
    sale_id, candidate_count, candidate_price_ids,
    effective_base_price_vnd,
    CASE
        WHEN candidate_count = 0 THEN 'NO_PRICE'
        WHEN candidate_count = 1 THEN 'MATCHED'
        ELSE 'OVERLAP'
    END AS match_status
FROM candidate_check
ORDER BY sale_id;
```

| sale_id | candidate_count | match_status | effective_base_price_vnd |
|---|---:|---|---:|
| S001 | 1 | MATCHED | 900.000 |
| S002 | 1 | MATCHED | 1.000.000 |
| S003 | 2 | **OVERLAP** | **NULL** |
| S004 | 1 | MATCHED | 1.000.000 |
| S005 | 0 | **NO_PRICE** | **NULL** |
| S006 | 1 | MATCHED | 1.200.000 |
| S007 | 1 | MATCHED | 700.000 |
| S008 | 1 | MATCHED | 750.000 |

Ở đây `COUNT(p.price_id)` (không phải `COUNT(*)`) bảo đảm S005 được tính là **0 ứng viên**: `LEFT JOIN` vẫn tạo một dòng với `p.price_id = NULL` cho giao dịch không khớp.

Giá chỉ được công bố khi khớp **chính xác một** hàng. Với S003 và S005, nên chuyển sang tập ngoại lệ để phân tích nguyên nhân thay vì tự điền số.

## 6. Phát hiện hai khoảng giá chồng lấn

Với hai khoảng nửa mở `A = [A_from, A_to)` và `B = [B_from, B_to)`, có chồng lấn thời gian thực sự khi:

```text
A_from < B_to
AND B_from < A_to
```

Nếu điểm kết thúc mở (`NULL`), thay bằng vô cùng dương cho mục đích so sánh. Hai khoảng chỉ **chạm nhau** ở ranh giới không thỏa cả hai bất đẳng thức nghiêm ngặt, vì vậy không được xem là chồng lấn.

### Truy vấn self-join phát hiện chồng lấn

```sql
SELECT
    a.listing_id,
    a.currency,
    a.price_id AS price_id_a,
    b.price_id AS price_id_b,
    GREATEST(a.valid_from, b.valid_from) AS overlap_from,
    LEAST(
        COALESCE(a.valid_to, 'infinity'::timestamptz),
        COALESCE(b.valid_to, 'infinity'::timestamptz)
    ) AS overlap_to
FROM price_versions a
JOIN price_versions b
    ON a.listing_id = b.listing_id
   AND a.currency = b.currency
   AND a.price_id < b.price_id
   AND a.valid_from < COALESCE(b.valid_to, 'infinity'::timestamptz)
   AND b.valid_from < COALESCE(a.valid_to, 'infinity'::timestamptz)
ORDER BY a.listing_id, a.price_id, b.price_id;
```

`a.price_id < b.price_id` giúp mỗi cặp chỉ xuất hiện một lần và không tự ghép một hàng với chính nó. Nó **không** quyết định mức giá nào được ưu tiên.

Kết quả duy nhất của bộ dữ liệu:

| listing_id | price_id_a | price_id_b | overlap_from (+07) | overlap_to (+07) |
|---|---|---|---|---|
| L01 | P002 | P003 | 03/12/2026 00:00 | 03/12/2026 18:00 |

Hai khoảng chồng trong **18 giờ**. Truy vấn không trả P001/P002 hoặc P005/P006 vì chúng chỉ tiếp giáp tại điểm cuối–đầu theo quy tắc `[from, to)`.

### Chồng lấn có luôn là lỗi không?

Chỉ khi hai bản ghi thật sự cạnh tranh cho **cùng một giá theo cùng khóa áp dụng**. Ví dụ, giá dành cho khách doanh nghiệp và giá dành cho khách cá nhân có thể cùng thời gian mà **không** là xung đột nếu lịch sử giá phân biệt bằng `customer_tier` và giao dịch có trường này.

Do đó, trước khi gắn nhãn `OVERLAP` là lỗi nghiệp vụ, cần kiểm tra khóa áp dụng có đủ các chiều **tin đăng/sản phẩm, thị trường, đơn vị tiền tệ, kênh, phân khúc khách, hợp đồng** hay không. Tự ý bỏ những chiều đó khỏi phép ghép tạo ra xung đột giả. Ngược lại, thêm điều kiện chỉ để loại bớt dòng sau khi thấy kết quả không phải phương pháp hợp lệ nếu chưa có quy tắc kinh doanh.

## 7. Phát hiện khoảng trống giá bằng cửa sổ

Chồng lấn là **nhiều phiên bản hiệu lực cùng lúc**; khoảng trống là **không có phiên bản giá hiệu lực** trong một giai đoạn đáng lẽ phải có giá.

Với L01, P002 kết thúc lúc **04/12 00:00**, P004 bắt đầu **04/12 09:00**. Khoảng `[04/12 00:00, 04/12 09:00)` dài **9 giờ**; S005 bán lúc 05:00 nên không khớp giá nào.

Không nên chỉ dùng `LAG(valid_to)` trong mọi trường hợp: nếu một khoảng dài chứa nhiều khoảng ngắn, kết thúc của dòng ngay trước có thể nhỏ hơn **độ phủ thực tế** đã đạt được. Một cách chắc chắn hơn là tính **điểm kết thúc lớn nhất của tất cả khoảng trước đó**.

```sql
WITH ordered_prices AS (
    SELECT
        price_id, listing_id, currency, valid_from, valid_to,
        MAX(COALESCE(valid_to, 'infinity'::timestamptz)) OVER (
            PARTITION BY listing_id, currency
            ORDER BY valid_from, price_id
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS covered_until_before
    FROM price_versions
)
SELECT
    listing_id,
    currency,
    covered_until_before AS gap_from,
    valid_from AS gap_to
FROM ordered_prices
WHERE covered_until_before IS NOT NULL
  AND valid_from > covered_until_before
ORDER BY listing_id, gap_from;
```

Kết quả của bộ dữ liệu là một khoảng trống:

| listing_id | gap_from (+07) | gap_to (+07) | Thời lượng |
|---|---|---|---|
| L01 | 04/12/2026 00:00 | 04/12/2026 09:00 | **9 giờ** |

L02 không có khoảng trống trong giai đoạn các phiên bản đã được cung cấp.

**Giới hạn:** Truy vấn phát hiện khoảng trống **giữa các phiên bản có trong bảng**, không tự phát hiện khoảng thiếu **trước phiên bản đầu tiên** hoặc sau điểm kết thúc cuối cùng nếu không có lịch hoạt động/khung kỳ vọng. Muốn phát hiện đầy đủ, phải xác định tin đăng hoạt động từ khi nào đến khi nào, và liệu mọi thời điểm hoạt động có bắt buộc có giá hay không.

## 8. Xử lý ngoại lệ mà không bóp méo dữ liệu

| Ngoại lệ | Điều cần xác minh | Hành động phù hợp |
|---|---|---|
| **Không khớp giá (S005)** | L01 có thực sự được phép bán lúc 05:00 khi không có giá? Giá có bị nhập thiếu, nạp chậm hoặc áp dụng một chính sách ngoài bảng không? | Cách ly giao dịch trong báo cáo giá gốc; tra lịch sử cấu hình, event và quy tắc nghiệp vụ; khôi phục bản ghi chuẩn nếu xác minh được. |
| **Nhiều giá cùng hiệu lực (S003)** | P002/P003 có thật sự cho cùng thị trường/kênh/nhóm khách? Phiên bản nào được publish và áp dụng ở thời điểm đó? | Kiểm tra chiều khóa, thứ tự phê duyệt, thời điểm publish và log tính giá; nếu chưa phân định được, không chọn tùy tiện. |
| **Giá trả khác giá niêm yết** | Có voucher, thuế, phụ phí, giảm giá hoặc đổi tiền tệ không? | Dùng bảng tính giá thành phần và quy tắc chiết khấu; không dùng chênh lệch để tự suy ra lỗi as-of join. |
| **Khoảng có thời gian ngược** | `valid_to <= valid_from`; lỗi nhập dữ liệu hay bản sửa nháp? | Không cho vào tập giá có hiệu lực; yêu cầu sửa nguồn. |
| **Giá được sửa hồi tố** | Có phiên bản dữ liệu mới ghi nhận hôm nay nhưng hiệu lực từ tuần trước không? | Phân biệt **thời gian hiệu lực nghiệp vụ** và **thời gian bản ghi được hệ thống biết đến**; cân nhắc mô hình hai trục thời gian. |
| **Thời điểm khác múi giờ** | Giao dịch từ nguồn UTC có bị so với chuỗi thời gian địa phương không có timezone? | Chuẩn hóa kiểu thời gian, ghi nhận offset/timezone, sau đó mới thực hiện so sánh. |

Không nên mặc định giải quyết P002/P003 bằng:

```sql
-- KHÔNG dùng như quy tắc nghiệp vụ mặc định:
ROW_NUMBER() OVER (
    PARTITION BY sale_id
    ORDER BY valid_from DESC, price_id DESC
)
```

Quy tắc “`valid_from` mới nhất thắng” có vẻ tạo được đúng một dòng nhưng **không chứng minh** P003 được phép ghi đè P002. Nó có thể che giấu giá quảng cáo, giá nháp, lỗi cấu hình hoặc hai phạm vi khách khác nhau. Chỉ áp dụng thứ tự ưu tiên nếu chính sách đã phê duyệt nêu rõ **hiệu lực, phạm vi, ưu tiên và cách xử lý hòa**; lưu lại quy tắc và vết giải thích cho từng giao dịch.

### Khi nào cần dữ liệu hai trục thời gian (*bitemporal*)?

Trong bảng hiện tại, `valid_from`/`valid_to` mô tả **khi giá có hiệu lực theo nghiệp vụ**. Nếu bản ghi P002 được sửa hồi tố ngày 10/12, bảng hiện tại có thể không trả lời câu hỏi khác: **“Tại thời điểm khách đặt ngày 03/12, hệ thống khi đó đã biết giá nào?”**

Muốn tái hiện quyết định đã thực sự xảy ra, cần thêm thông tin về **thời điểm phiên bản được hệ thống ghi nhận/phát hành** (system/transaction time), lịch sử chỉnh sửa hoặc log tính giá của giao dịch. Hai câu hỏi sau phải được phân biệt:

1. Giá nào **theo lịch sử đã điều chỉnh hiện nay** có hiệu lực vào lúc bán?
2. Giá nào **mà hệ thống thực sự biết và áp dụng lúc đó**?

Chỉ một bảng phiên bản giá theo hiệu lực nghiệp vụ thường **không đủ** để trả lời chắc chắn câu thứ hai.

## 9. Chọn mô hình dữ liệu và ràng buộc phòng lỗi

Để không phải chữa chồng lấn liên tục ở khâu phân tích, nên có kiểm soát ngay khi ghi lịch sử giá:

1. **Định nghĩa khóa đầy đủ:** `listing_id` + `currency` chỉ là ví dụ; thêm các chiều giá chỉ khi thực sự ảnh hưởng khả năng áp dụng và có trong giao dịch.
2. **Khoảng hợp lệ:** kiểm tra `valid_to IS NULL OR valid_to > valid_from`.
3. **Không chồng lấn trong cùng phạm vi áp dụng:** khi chính sách yêu cầu đúng một giá tại mọi thời điểm, chặn insert/update tạo khoảng chồng.
4. **Không có lỗ hổng trong thời gian được phép bán:** việc có yêu cầu phủ kín hay không phải được chốt theo vòng đời của sản phẩm.
5. **Version và audit:** lưu tác giả, trạng thái phê duyệt, lúc publish, thời điểm hiệu lực, lịch sử sửa và nguồn tính giá giao dịch.
6. **Kiểm tra sau sửa:** so lại tập khóa giao dịch đã thiếu hoặc nhiều ứng viên, và đối chiếu KPI trước/sau điều chỉnh.

Trong PostgreSQL, có thể triển khai kiểm soát không chồng lấn bằng **range type** và **exclusion constraint**. Ví dụ về hướng tiếp cận (không chạy trực tiếp trên bộ dữ liệu hiện tại vì cố ý có P002/P003 chồng lấn):

```sql
-- Ví dụ thiết kế dành cho bảng đã làm sạch và môi trường có quyền tạo extension.
-- Cần đánh giá lại khóa nghiệp vụ, quy trình cập nhật và quyền triển khai.
CREATE EXTENSION IF NOT EXISTS btree_gist;

ALTER TABLE price_versions
ADD CONSTRAINT no_overlapping_price_interval
EXCLUDE USING gist (
    listing_id WITH =,
    currency WITH =,
    tstzrange(valid_from, valid_to, '[)') WITH &&
);
```

`tstzrange(valid_from, valid_to, '[)')` biểu diễn khoảng nửa mở; `valid_to = NULL` nghĩa là cận trên không bị giới hạn. `&&` kiểm tra chồng lấn, và `btree_gist` hỗ trợ so sánh bằng trên các khóa thường. Ràng buộc này sẽ **từ chối** trạng thái dữ liệu chồng lấn có trong ví dụ. Không dùng nó nếu business cho phép nhiều giá đồng thời trong cùng khóa hiện tại; trước hết phải mô hình hóa thêm chiều phân biệt hoặc chính sách ưu tiên.

Về hiệu năng, temporal join trên dữ liệu lớn nên lọc phạm vi, phân vùng theo khóa/kỳ phù hợp và xem xét chỉ mục hỗ trợ truy tìm khoảng. Ví dụ một chỉ mục B-tree trên (`listing_id`, `currency`, `valid_from`) có thể giúp thu hẹp ứng viên; chỉ mục GiST theo range có thể phù hợp với kiểm tra chồng lấn. Hiệu quả thực tế phụ thuộc phân bố dữ liệu, PostgreSQL planner và cách triển khai — cần kiểm tra kế hoạch bằng `EXPLAIN (ANALYZE, BUFFERS)` trên môi trường phù hợp, không mặc định chỉ cần thêm index là truy vấn tối ưu.

## 10. Kiểm tra chất lượng và tác động tới quyết định kinh doanh

Một scorecard cho phép người ra quyết định biết phần dữ liệu nào có thể sử dụng:

| Chỉ số chất lượng trong ví dụ | Kết quả | Diễn giải |
|---|---:|---|
| Giao dịch đầu vào | **8** | Mỗi `sale_id` là một giao dịch duy nhất. |
| Khớp đúng một giá | **6/8 = 75%** | Có thể dùng giá hiệu lực khi các điều kiện nguồn khác cũng hợp lệ. |
| Không khớp giá | **1/8 = 12,5%** | S005 nằm trong khoảng trống. |
| Khớp nhiều giá | **1/8 = 12,5%** | S003 thuộc hai phiên bản giá. |
| Cặp khoảng chồng lấn đã phát hiện | **1** | P002/P003 trên L01, 18 giờ. |
| Khoảng trống giữa các phiên bản | **1** | L01, 9 giờ. |
| Sai lệch khi cộng số tiền giao dịch trên kết quả join thô | **+1.050.000 VND** | Do S003 bị nhân đôi. |

**75%** ở đây chỉ là **tỷ lệ giao dịch có đúng một giá ứng viên theo định nghĩa**, không chứng minh 75% giao dịch được tính đúng mọi loại thuế, phí, giảm giá hoặc đã được ghi nhận kế toán. Khi báo cáo doanh thu, nên tính trực tiếp từ bảng giao dịch có grain chuẩn, hoặc sau khi đã bảo đảm phép ghép không nhân dòng; **không loại S003/S005 khỏi tổng doanh thu chỉ vì thiếu dữ liệu giá niêm yết**.

### Mẫu SQL kiểm tra định kỳ

```sql
WITH per_sale AS (
    SELECT
        s.sale_id,
        COUNT(p.price_id) AS n_price_candidates
    FROM sales s
    LEFT JOIN price_versions p
        ON p.listing_id = s.listing_id
       AND p.currency = s.currency
       AND p.valid_from <= s.sold_at
       AND (s.sold_at < p.valid_to OR p.valid_to IS NULL)
    GROUP BY s.sale_id
)
SELECT
    COUNT(*) AS sales_total,
    COUNT(*) FILTER (WHERE n_price_candidates = 1) AS unique_price,
    COUNT(*) FILTER (WHERE n_price_candidates = 0) AS missing_price,
    COUNT(*) FILTER (WHERE n_price_candidates > 1) AS multiple_prices
FROM per_sale;
```

Kết quả: `sales_total=8`, `unique_price=6`, `missing_price=1` và `multiple_prices=1`.

Nên kiểm tra thêm: `sale_id` duy nhất; `price_id` duy nhất; không có `valid_to <= valid_from`; không có null khóa/thời điểm; số giao dịch ở biên ranh giới; tình trạng dữ liệu đến muộn; các dimension bắt buộc như kênh và thị trường; tính đúng của thời điểm giá được publish; và thay đổi độ phủ trước/sau khi sửa.

Một báo cáo chuẩn cần trình bày **định nghĩa, số liệu đạt chuẩn, ngoại lệ, nguồn có thẩm quyền, giả định chưa xác minh và người chịu trách nhiệm sửa lỗi**. Không được coi sự chồng lấn giá thành “nhu cầu mua tăng” hay “doanh thu tăng”: đó có thể chỉ là lỗi nhân dòng trong dữ liệu dẫn xuất.

## 11. Quy trình điều tra và khắc phục thực tế

```mermaid
flowchart TD
    A["Xác định khóa giá và thời điểm bán"] --> B["Temporal LEFT JOIN theo khoảng [from, to)"]
    B --> C{"Số bản ghi giá phù hợp?"}
    C -->|0| D["Thiếu giá: kiểm tra lỗ hổng, key, dữ liệu đến muộn"]
    C -->|1| E["Khớp duy nhất: công bố kèm định nghĩa và guardrail"]
    C -->|Nhiều| F["Chồng lấn: kiểm tra phạm vi, publish và ưu tiên"]
    D --> G["Xác minh tại nguồn, sửa hoặc cách ly"]
    F --> G
    G --> H["Ghép lại, đối soát sale_id và giá trị KPI"]
    E --> I["Theo dõi chất lượng định kỳ"]
    H --> I
```

**Thực hành đề xuất:** Giữ nguồn thô, không xóa hoặc “điền” lịch sử giá trước khi xác minh. Sau khi owner nghiệp vụ phê duyệt sửa lịch sử hoặc bổ sung dimension, tính lại phép ghép, bảo đảm S003/S005 chuyển sang trạng thái hợp lệ **nếu đã có bằng chứng**, và kiểm tra KPI liên quan. Nếu không có đủ bằng chứng, ghi rõ ngoại lệ tồn tại và hạn chế sử dụng thay vì tự chế một mức giá “đúng”.

### Mẫu báo cáo ngắn cho quản lý

> “Trong tám giao dịch mẫu ngày 01–04/12/2026, sáu giao dịch ghép được duy nhất một giá hiệu lực. Một giao dịch (S003) có hai giá ứng viên do P002/P003 chồng 18 giờ; một giao dịch (S005) không có giá do khoảng trống 9 giờ của L01. Nếu cộng số tiền sau khi ghép mà không kiểm tra số dòng, kết quả bị đội thêm 1.050.000 đồng. Đề xuất tạm cách ly hai bản ghép giá chưa xác minh, đối chiếu log áp giá và lịch sử publish, sửa dữ liệu nguồn theo quy tắc đã duyệt rồi đối soát lại trước khi dùng cho phân tích tác động giá.”

Thông điệp này nêu rõ **điều đã xác nhận**, **giới hạn**, **nguy cơ đối với chỉ số** và **hành động tiếp theo**, thay vì chỉ nói “SQL trả về dữ liệu trùng”.

## 12. Bài tập tự kiểm tra

Hãy dùng chính các bảng `price_versions` và `sales` của mục 3; thử giải trước khi mở phần gợi ý.

**Bài 1 — Ranh giới nửa mở.** Với L01, giá P001 hết lúc 02/12 12:00 và P002 bắt đầu đúng lúc đó. S002 bán lúc 02/12 12:00. Nếu dùng điều kiện `valid_from <= sold_at AND sold_at < valid_to`, S002 khớp giá nào? Điều gì sẽ sai nếu dùng `sold_at <= valid_to`?

**Bài 2 — Chồng lấn.** S003 tại 03/12 12:00 khớp mấy phiên bản? Hãy tính khoảng giao nhau của P002/P003 và cho biết tại 03/12 18:00 S004 có còn khớp P003 không.

**Bài 3 — Khoảng trống.** S005 lúc 04/12 05:00 không khớp mức giá nào. Hãy chỉ ra khoảng trống của L01 và tính số giờ thiếu giá. Nếu bản ghi giá P004 đổi `valid_from` thành 04/12 00:00, lỗ hổng này có còn không? (Giả sử thay đổi đã được nghiệp vụ phê duyệt.)

**Bài 4 — Nhân bản KPI.** Tổng số tiền khách trả trong bảng `sales` là bao nhiêu? Vì sao `SUM(s.charged_amount_vnd)` sau `LEFT JOIN` giá có thể cho số lớn hơn? Phải đối soát theo khóa nào?

**Bài 5 — Khóa nghiệp vụ.** Giả sử P002 áp dụng cho kênh `mobile`, P003 áp dụng cho kênh `web` nhưng bảng hiện tại không lưu `channel`. Có nên tuyên bố dữ liệu chắc chắn sai vì khoảng P002/P003 chồng nhau không? Cần bổ sung gì vào mô hình và phép ghép?

**Bài 6 — Sửa hồi tố.** Một thay đổi giá được nhập ngày 10/12 nhưng khai báo có hiệu lực từ 03/12. Phép ghép theo `valid_from` có trả lời được chắc chắn “giá mà hệ thống thực sự áp dụng trong giao dịch ngày 03/12” không? Cần nguồn nào nữa?

<details>
<summary>Gợi ý tự đối chiếu</summary>

- **Bài 1:** S002 chỉ khớp **P002** vì P001 có `valid_to` là cận **loại trừ**. Nếu dùng `sold_at <= valid_to`, S002 sẽ khớp cả P001 và P002 tại đúng mốc đổi giá.
- **Bài 2:** S003 khớp **P002 và P003**. Giao khoảng là `[03/12 00:00, 03/12 18:00)`, dài **18 giờ**. Tại 18:00, P003 không còn hiệu lực; S004 khớp **P002**.
- **Bài 3:** Khoảng trống là `[04/12 00:00, 04/12 09:00)`, dài **9 giờ**. Nếu P004 bắt đầu 00:00 và không phát sinh chồng lấn khác, khoảng trống đó được lấp; phải có bằng chứng nghiệp vụ trước khi sửa.
- **Bài 4:** Tổng bảng `sales` là **7.700.000 VND**. Ghép thô nhân S003 thành hai dòng, nên tổng tiền ở kết quả `LEFT JOIN` thành **8.750.000 VND**. Đối soát bằng `sale_id`, kiểm tra số ứng viên trên mỗi giao dịch, không dùng `DISTINCT` tùy tiện để che dữ liệu chồng.
- **Bài 5:** Chưa thể khẳng định đó là lỗi nghiệp vụ nếu hai giá thuộc **hai kênh khác nhau**. Cần bổ sung `channel` vào bảng giá và giao dịch, và ghép theo (`listing_id`, `currency`, `channel`) cùng thời gian; cũng phải kiểm tra thời điểm phát hành và quy tắc ưu tiên được duyệt.
- **Bài 6:** **Không.** `valid_from` thể hiện hiệu lực theo lịch sử hiện hành, không chứng minh hệ thống đã biết giá hồi tố lúc bán. Cần lịch sử publish/system time hoặc log báo giá/tính giá thực sự sử dụng cho từng giao dịch.

</details>

## Ghi nhớ

- **As-of join = khóa nghiệp vụ đầy đủ + thời điểm bán nằm trong khoảng hiệu lực.**
- Dùng **`[valid_from, valid_to)`** để các khoảng tiếp giáp không khớp đồng thời tại ranh giới; hiểu rõ ý nghĩa `valid_to IS NULL`.
- Kiểm tra **0/1/nhiều ứng viên trên từng `sale_id` trước khi tính KPI**: 0 là thiếu giá, 1 là khớp duy nhất, nhiều là tín hiệu chồng lấn hoặc thiếu chiều khóa.
- Chồng lấn cần kiểm tra bằng **hai bất đẳng thức nghiêm ngặt**, còn khoảng hở có thể phát hiện bằng **độ phủ lớn nhất của các khoảng trước**.
- Không tự chọn giá mới nhất, không dùng số tiền khách trả để suy giá niêm yết đúng, và không cộng tiền trên tập đã nhân dòng; hãy ưu tiên **bằng chứng tại nguồn, định nghĩa rõ, kiểm tra và khả năng truy vết**.

