# Kiểm tra khóa chính, khóa ngoại và quan hệ tham chiếu

## Mục tiêu bài học

Trong module **DATA_QUALITY**, **toàn vẹn liên kết (referential integrity)** bảo đảm dữ liệu ở các bảng, nguồn và bước xử lý có thể nối với nhau theo **khóa và quan hệ nghiệp vụ được định nghĩa rõ**. Một đơn hàng có `customer_id` đúng kiểu vẫn có thể tham chiếu đến khách hàng không tồn tại; một khóa khách hàng tồn tại ở tenant khác không phải là liên kết hợp lệ; và một phép `JOIN` chạy thành công chưa chứng minh quan hệ đã đúng theo thời gian hiệu lực.

Bài học thuộc chương **Toàn vẹn liên kết**, với chủ đề **“Kiểm tra khóa chính, khóa ngoại và quan hệ tham chiếu”**. Nội dung kết hợp **data profiling**, đặt quy tắc và chỉ số, phát hiện bản ghi lỗi, quarantine/replay và giám sát pipeline bằng **SQL PostgreSQL và Java 17+**. Toàn vẹn liên kết có quan hệ mật thiết với sáu chiều chất lượng **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**, nhưng không thể thay thế riêng từng chiều đó.

Sau bài học, người học có thể:

1. Phân biệt **khóa chính (PK)**, **khóa ứng viên/duy nhất**, **khóa ngoại (FK)**, **khóa ghép** và **khóa tham chiếu nghiệp vụ**.
2. Kiểm tra khóa thiếu, khóa cha trùng, bản ghi con **mồ côi (orphan)**, khóa ngoại rỗng và tham chiếu sai phạm vi.
3. Dùng `LEFT JOIN`, `NOT EXISTS`, profiling và metric để phát hiện quan hệ chưa thể xác minh mà không làm mất dòng.
4. Thiết kế ràng buộc `PRIMARY KEY`, `UNIQUE`, `FOREIGN KEY` và chính sách khi cập nhật/xóa ở PostgreSQL.
5. Đối chiếu quan hệ **theo snapshot và thời gian hiệu lực** trong warehouse, CDC và dimension lịch sử.
6. Đưa ra quyết định **PASS / HOLD / BLOCK**, cô lập lỗi, khắc phục và replay có bằng chứng.

## 1. Toàn vẹn liên kết trả lời những câu hỏi nào?

Xét hệ thống bán hàng gồm bảng khách hàng và đơn hàng. Một quan hệ hợp lệ có thể được diễn đạt:

> Mỗi đơn hàng đã thanh toán phải mang `order_id` duy nhất và tham chiếu **đúng một** khách hàng tồn tại trong **cùng tenant**, theo phiên bản dữ liệu được chấp nhận.

Cụm “**đúng một**” quan trọng: nếu khóa khách hàng tham chiếu đến **không có dòng nào**, đó là **orphan**; nếu tham chiếu đến **hai dòng cha**, bản ghi con bị **mơ hồ** và phép JOIN có thể làm nhân đôi doanh thu.

| Thành phần | Ví dụ | Vai trò |
| --- | --- | --- |
| **PK của con** | `orders.order_id` | Mỗi đơn trong grain “một đơn hiện hành” chỉ được có một dòng. |
| **PK / unique key của cha** | `(customers.tenant_id, customers.customer_code)` | Mỗi tenant có đúng một khách mang mã đó tại snapshot. |
| **FK của con** | `(orders.tenant_id, orders.customer_code)` | Liên kết đơn đến đúng khách của cùng tenant. |
| **Quan hệ tham chiếu** | Đơn hàng → khách hàng | Quy tắc nghiệp vụ về tồn tại, số lượng và phạm vi quan hệ. |
| **Khóa kỹ thuật** | `customer_row_id` | Phân biệt dòng lưu trữ; không tự bảo đảm business key duy nhất. |

Trong một số domain, quan hệ không phải 1:N:

- **Một-một (1:1):** một hồ sơ định danh gắn với một tài khoản đã xác minh.
- **Một-nhiều (1:N):** một khách hàng có nhiều đơn hàng.
- **Nhiều-nhiều (N:M):** sản phẩm thuộc nhiều chiến dịch, cần bảng liên kết riêng với grain rõ ràng.
- **Quan hệ tự tham chiếu:** nhân viên quản lý nhân viên khác; cần luật chống vòng nếu nghiệp vụ yêu cầu cây phân cấp.
- **Quan hệ theo thời gian:** một mã khách được cấp lại hoặc đổi owner; phép JOIN cần đúng **khoảng hiệu lực**.

**Một phép JOIN trả kết quả không tự chứng minh quan hệ đúng.** Ví dụ JOIN nhầm mã `C101` ở tenant A với `C101` ở tenant B vẫn có thể trả một khách hàng hợp lệ về mặt định dạng, nhưng sai thực thể.

### 1.1. Phân biệt khóa ở các tầng

- **Natural/business key:** mã có ý nghĩa trong nguồn, có thể cần `source_system`, `tenant_id` và khoảng hiệu lực để trở thành duy nhất.
- **Surrogate key:** ID kỹ thuật của một dòng dimension, có thể khác giữa các snapshot hoặc phiên bản SCD2.
- **Event ID:** khóa của một sự kiện; retry cùng event ID không được biến thành hai thay đổi nghiệp vụ.
- **Entity ID ổn định:** ID do registry có thẩm quyền cấp để theo dõi cùng thực thể khi business key thay đổi.

Nếu bảng raw lưu **mỗi sự kiện CDC**, có nhiều dòng cùng `order_id` là điều bình thường; khi đó PK thực tế phải là `event_id` hoặc `(order_id, version)`. Không dùng `UNIQUE(order_id)` trên raw CDC rồi gọi mọi bản cập nhật là trùng.

## 2. Hợp đồng tham chiếu phải xác định đầy đủ phạm vi

Trước khi viết truy vấn, cần mô tả một **reference contract**:

| Thuộc tính | Câu hỏi cần trả lời |
| --- | --- |
| `child_dataset / parent_dataset` | Bảng nào tham chiếu bảng nào? Nguồn có thẩm quyền là gì? |
| `child_grain / parent_grain` | Mỗi dòng con/cha biểu diễn một thực thể, phiên bản hay sự kiện? |
| `primary_key` | Khóa nào phải duy nhất và không rỗng? |
| `foreign_key` | Một hay nhiều cột của con tạo ra tham chiếu? |
| `namespace` | Có cần kèm tenant, source hoặc quốc gia để tránh trùng mã? |
| `null_policy` | FK có bắt buộc với mọi trạng thái nghiệp vụ không? |
| `expected_cardinality` | Một con phải có đúng một cha, không cha khi tùy chọn, hay nhiều cha qua bridge? |
| `effective_time / snapshot` | Quan hệ cần tồn tại **ở thời điểm nào**? |
| `late_arrival_grace` | Có được chờ cha đến muộn không, tối đa bao lâu? |
| `delete / update_policy` | Xóa mềm, cấm xóa, cascade hay giữ lịch sử tham chiếu? |
| `rule_version / owner` | Ai chịu trách nhiệm luật, bằng chứng và quyền ngoại lệ? |

Ví dụ: `customer_code` là khóa nghiệp vụ **chỉ duy nhất bên trong một tenant**. Do đó, FK của đơn hàng không phải `customer_code` đơn lẻ mà là **`(tenant_id, customer_code)`**. Một customer ở tenant A không thể làm cha cho đơn thuộc tenant B chỉ vì có cùng chuỗi mã.

### 2.1. Đặt quy tắc NULL theo nghiệp vụ

Ba trường hợp cần phân biệt:

1. **Bắt buộc:** đơn đã thanh toán phải có mã khách; FK rỗng là lỗi completeness/validity của con.
2. **Tùy chọn:** giỏ hàng chưa đăng nhập có thể không có mã khách; `NULL` được phép trong một phạm vi nhất định.
3. **Chưa xác minh:** có mã khách nhưng hệ thống tham chiếu chưa đồng bộ; không tự đổi thành `NULL` hoặc tự tạo khách giả để qua kiểm tra.

Trong PostgreSQL, với FK một cột **được phép NULL**, một giá trị `NULL` **không bị FK từ chối**. Với FK ghép, chế độ mặc định `MATCH SIMPLE` có thể bỏ qua kiểm tra nếu **bất kỳ cột FK nào là NULL**. `MATCH FULL` yêu cầu hoặc **tất cả cột cùng NULL**, hoặc tất cả đều có giá trị và khớp; tuy nhiên vẫn cho phép trường hợp **tất cả NULL** nếu cột không có `NOT NULL`.

Vì vậy, khi quan hệ bắt buộc, cần đặt **`NOT NULL` trên các cột cần thiết**, bên cạnh `FOREIGN KEY` và quy tắc nghiệp vụ theo trạng thái. Không được coi sự tồn tại của constraint FK là đủ để đo tỷ lệ thiếu khóa.

## 3. Các loại lỗi khóa và liên kết

| Mã lỗi minh họa | Dấu hiệu | Chiều chất lượng liên quan |
| --- | --- | --- |
| `MISSING_PK` | Khóa chính của dòng cần lưu bị NULL/rỗng | Completeness, uniqueness |
| `DUPLICATE_PK` | Hai dòng cùng khóa trong cùng grain/phạm vi | Uniqueness |
| `MISSING_FK` | Trường FK bắt buộc không có giá trị | Completeness, referential integrity |
| `ORPHAN_REFERENCE` | Có FK nhưng không có cha đúng scope/snapshot | Referential integrity, consistency |
| `AMBIGUOUS_PARENT` | Một FK khớp nhiều dòng cha khi contract yêu cầu đúng một | Parent uniqueness, consistency |
| `WRONG_NAMESPACE` | Mã tồn tại ở tenant/source khác nhưng không có trong scope đúng | Referential integrity, tenant isolation |
| `OUT_OF_EFFECTIVE_RANGE` | Cha chỉ tồn tại ở ngày khác, không có hiệu lực tại thời điểm con | Temporal integrity |
| `PENDING_PARENT` | Cha chưa đến nhưng vẫn còn trong grace period có chứng cứ | Timeliness, consistency |
| `INVALID_REFERENCE_EVIDENCE` | Parent snapshot chưa chốt, catalog không đáng tin hoặc quy tắc chưa chạy | Không thể kết luận cuối |
| `UNEXPECTED_FANOUT` | JOIN con → cha tạo nhiều dòng ngoài cardinality cho phép | Uniqueness và toàn vẹn quan hệ |

Đừng gộp toàn bộ những lỗi này thành “FK false”. Khắc phục khóa cha trùng khác với bổ sung một bản ghi cha bị thiếu; nếu không có mã lỗi chi tiết, nhân viên vận hành dễ chọn sai thao tác sửa.

**Không có con tham chiếu một cha** không tự là lỗi: một khách hợp lệ có thể chưa có đơn. Muốn kiểm tra “mỗi khách phải có tối thiểu một giao dịch”, đó là **quy tắc cardinality nghiệp vụ riêng**, không phải ý nghĩa mặc định của FK.

## 4. Cách phát hiện bằng SQL: phải giữ cả dòng bị lỗi

### 4.1. LEFT JOIN và NOT EXISTS

Phép kiểm tra orphan thường xuất phát từ tập con:

~~~sql
-- Mẫu khi parent key đã duy nhất và không rỗng:
SELECT o.order_id, o.customer_code
FROM orders o
LEFT JOIN customers c
  ON c.tenant_id = o.tenant_id
 AND c.customer_code = o.customer_code
WHERE o.customer_code IS NOT NULL
  AND c.customer_code IS NULL;
~~~

Ở đây `LEFT JOIN` giữ các đơn không ghép được. Nếu dùng `INNER JOIN` và chỉ đếm kết quả, **đơn mồ côi biến mất**, khiến dashboard sai rằng tất cả bản ghi được trả về đều có cha.

Với tập cha đã được kiểm tra là duy nhất, có thể dùng anti-semi join:

~~~sql
-- Một cách khác, không tạo fanout nếu parent bị trùng:
SELECT o.order_id, o.tenant_id, o.customer_code
FROM orders o
WHERE o.customer_code IS NOT NULL
  AND NOT EXISTS (
      SELECT 1
      FROM customers c
      WHERE c.tenant_id = o.tenant_id
        AND c.customer_code = o.customer_code
  );
~~~

`NOT EXISTS` phát hiện **không có cha**, nhưng **không phát hiện có hơn một cha**. Do đó vẫn phải đo **parent uniqueness** độc lập. Nếu có PK/FK ghép, danh sách cột trong điều kiện JOIN phải đủ **toàn bộ khóa**.

### 4.2. Vì sao INNER JOIN làm tăng giả số tiền?

Giả sử một đơn 600.000 VND tham chiếu đến mã C105, nhưng bảng cha chứa **hai dòng** `(tenant=A, customer=C105)`. JOIN trực tiếp đơn sang cha tạo **hai dòng**, khiến `SUM(order_amount)` tăng lên **1.200.000 VND** nếu không kiểm soát cardinality.

Đừng chữa bằng `SELECT DISTINCT` tùy tiện: hai dòng cha có thể khác thuộc tính hoặc nằm ở phiên bản hợp lệ khác nhau, và phép DISTINCT có thể che một lỗi mapping cần điều tra. Đúng hơn là **kiểm tra số kết quả khớp cho từng dòng con**, rồi mới cho phép sử dụng những con có **đúng một** cha.

## 5. Thực hành PostgreSQL: kiểm tra khóa và orphan

Các đoạn SQL dưới đây dùng cú pháp **PostgreSQL**, chạy lần lượt trong **cùng một session** vì tạo bảng tạm. Bài tập mô phỏng vùng **staging**: bảng có khóa kỹ thuật theo dòng để **lưu được cả dữ liệu lỗi**, chưa bật FK doanh nghiệp. Đây là bước kiểm tra trước khi nạp vào curated tables có constraints chặt hơn.

### 5.1. Tạo bảng cha staging

~~~sql
CREATE TEMP TABLE customer_stage (
    customer_row_id bigint PRIMARY KEY,
    tenant_id       text NOT NULL,
    customer_code   text,
    customer_status text NOT NULL
);

INSERT INTO customer_stage
    (customer_row_id, tenant_id, customer_code, customer_status)
VALUES
    (1, 'A', 'C101', 'ACTIVE'),
    (2, 'A', 'C102', 'ACTIVE'),
    (3, 'A', 'C103', 'ACTIVE'),
    (4, 'B', 'C101', 'ACTIVE'),
    (5, 'A', 'C105', 'ACTIVE'),
    (6, 'A', 'C105', 'SUSPENDED'),
    (7, 'A', 'C107', 'ACTIVE'),
    (8, 'A', 'C108', 'ACTIVE');
~~~

Có **8 dòng cha**, nhưng chỉ **7 khóa nghiệp vụ phân biệt theo `(tenant_id, customer_code)`**, vì `A/C105` xuất hiện hai lần. `A/C101` và `B/C101` là **hai khóa hợp lệ khác nhau**, không phải duplicate.

### 5.2. Tạo 13 lần nhận đơn hàng

~~~sql
CREATE TEMP TABLE order_stage (
    ingest_row_id bigint PRIMARY KEY,
    order_id      text,
    tenant_id     text NOT NULL,
    customer_code text,
    amount_vnd    numeric(14, 2) NOT NULL,
    business_date date NOT NULL,
    ingested_at   timestamptz NOT NULL
);

INSERT INTO order_stage (
    ingest_row_id, order_id, tenant_id, customer_code,
    amount_vnd, business_date, ingested_at
) VALUES
    (1,  'O001', 'A', 'C101', 100000, '2026-12-09',
     '2026-12-10 00:01+00'),
    (2,  'O002', 'A', 'C102', 200000, '2026-12-09',
     '2026-12-10 00:02+00'),
    (3,  'O003', 'B', 'C101', 300000, '2026-12-09',
     '2026-12-10 00:03+00'),
    (4,  'O004', 'A', 'C999', 400000, '2026-12-09',
     '2026-12-10 00:04+00'),
    (5,  'O005', 'A', NULL,   500000, '2026-12-09',
     '2026-12-10 00:05+00'),
    (6,  'O006', 'A', 'C105', 600000, '2026-12-09',
     '2026-12-10 00:06+00'),
    (7,  'O007', 'A', 'C101', 700000, '2026-12-09',
     '2026-12-10 00:07+00'),
    (8,  'O008', 'A', 'C107', 800000, '2026-12-09',
     '2026-12-10 00:08+00'),
    (9,  'O009', 'A', 'C108', 900000, '2026-12-09',
     '2026-12-10 00:09+00'),
    (10, 'O010', 'A', 'C109',1000000, '2026-12-09',
     '2026-12-10 00:10+00'),
    (11, 'O011', 'A', 'C103',1100000, '2026-12-09',
     '2026-12-10 00:11+00'),
    (12, 'O012', 'B', 'C102',1200000, '2026-12-09',
     '2026-12-10 00:12+00'),
    (13, 'O007', 'A', 'C101', 700000, '2026-12-09',
     '2026-12-10 00:13+00');
~~~

Dữ liệu có **một lần nhận lặp** O007 với cùng nội dung nghiệp vụ, nhưng `order_id` vẫn là một định danh đơn. Trong dữ liệu thật, nếu một order có nhiều sự kiện thay đổi hợp lệ thì không dùng riêng `order_id` để dedupe: phải lấy event ID hoặc version theo grain.

### 5.3. Profiling khóa trước khi JOIN

~~~sql
-- Khóa nghiệp vụ của cha phải duy nhất trong mỗi tenant.
SELECT
    tenant_id,
    NULLIF(UPPER(BTRIM(customer_code)), '') AS customer_key,
    COUNT(*) AS parent_rows
FROM customer_stage
GROUP BY tenant_id,
         NULLIF(UPPER(BTRIM(customer_code)), '')
HAVING COUNT(*) > 1
ORDER BY tenant_id, customer_key;

-- Khóa đơn phải duy nhất theo grain "một đơn hiện hành".
SELECT
    order_id,
    COUNT(*) AS received_copies
FROM order_stage
GROUP BY order_id
HAVING COUNT(*) > 1;

SELECT
    COUNT(*) AS raw_order_rows,
    COUNT(DISTINCT NULLIF(BTRIM(order_id), ''))
        AS distinct_nonempty_order_ids,
    COUNT(*) FILTER (
        WHERE NULLIF(BTRIM(order_id), '') IS NULL
    ) AS missing_order_id_rows,
    COUNT(*) FILTER (
        WHERE NULLIF(BTRIM(customer_code), '') IS NULL
    ) AS missing_customer_fk_rows
FROM order_stage;
~~~

Kết quả:

- Bảng cha: **1 nhóm khóa bị trùng** `A/C105`, có **2 dòng**, tức **1 dòng dư** theo grain cha.
- Bảng đơn: `O007` có **2 lần nhận**; tổng **13 dòng raw**, **12 order ID khác nhau**, **0 order ID thiếu**.
- `O005` có FK `customer_code=NULL`. Nếu chỉ dựa vào FK database cho phép NULL, trường hợp này có thể **lọt qua constraint** nhưng vẫn vi phạm hợp đồng đơn thanh toán.

Một truy vấn `COUNT(DISTINCT customer_code)` đơn lẻ không phản ánh namespace tenant; hai tenant có thể dùng cùng mã hợp lệ. Đồng thời, `COUNT(DISTINCT ...)` không đếm NULL, nên phải có metric thiếu khóa riêng.

### 5.4. Kiểm tra xem retry có cùng payload không

~~~sql
SELECT
    order_id,
    COUNT(*) AS copies,
    COUNT(DISTINCT ROW(
        tenant_id, customer_code, amount_vnd, business_date
    )) AS distinct_business_payloads
FROM order_stage
WHERE NULLIF(BTRIM(order_id), '') IS NOT NULL
GROUP BY order_id
HAVING COUNT(*) > 1;
~~~

O007 có **2 copies** và **1 payload nghiệp vụ** theo các trường đã so sánh. Đây là trường hợp retry có thể khử sau khi xác nhận quy tắc: đơn hàng chỉ có **một snapshot hiện hành trong batch**.

Nếu cùng `order_id` có **hai payload khác nhau**, phải điều tra **khóa bị tái sử dụng, CDC version hoặc lỗi ghi đè**, không tự chọn bản cuối theo `ingested_at` rồi xóa bằng chứng.

Trong bài thực hành, ta lấy dòng O007 đến trước làm đại diện sau khi đã xác nhận payload trùng:

~~~sql
CREATE TEMP VIEW canonical_orders AS
WITH ranked AS (
    SELECT
        o.*,
        ROW_NUMBER() OVER (
            PARTITION BY NULLIF(BTRIM(order_id), '')
            ORDER BY ingested_at, ingest_row_id
        ) AS rn
    FROM order_stage o
)
SELECT *
FROM ranked
WHERE NULLIF(BTRIM(order_id), '') IS NULL OR rn = 1;
~~~

Với **fixture này**, view có **12 đơn canonical**. Trong sản xuất, các dòng thiếu `order_id` phải **quarantine riêng**, không được coi mọi NULL là cùng một đơn; và nhóm có `distinct_business_payloads > 1` phải bị giữ lại để xử lý xung đột, không được dedupe mù.

### 5.5. Kiểm tra tồn tại và số cha khớp bằng profile

Để tránh JOIN nhân bản dòng con khi cha trùng, ta **tổng hợp cha theo khóa** trước:

~~~sql
CREATE TEMP VIEW parent_key_profile AS
SELECT
    tenant_id,
    NULLIF(UPPER(BTRIM(customer_code)), '') AS customer_key,
    COUNT(*) AS parent_matches,
    MIN(customer_row_id) AS representative_row_id
FROM customer_stage
GROUP BY tenant_id,
         NULLIF(UPPER(BTRIM(customer_code)), '');

CREATE TEMP VIEW order_reference_checks AS
SELECT
    o.ingest_row_id,
    o.order_id,
    o.tenant_id,
    o.customer_code,
    o.amount_vnd,
    o.business_date,
    NULLIF(UPPER(BTRIM(o.customer_code)), '') AS customer_key,
    COALESCE(p.parent_matches, 0) AS parent_matches,
    CASE
        WHEN NULLIF(BTRIM(o.order_id), '') IS NULL
            THEN 'MISSING_PK'
        WHEN NULLIF(BTRIM(o.customer_code), '') IS NULL
            THEN 'MISSING_FK'
        WHEN p.parent_matches IS NULL
            THEN 'ORPHAN_REFERENCE'
        WHEN p.parent_matches > 1
            THEN 'AMBIGUOUS_PARENT'
        ELSE 'VALID_REFERENCE'
    END AS reference_status
FROM canonical_orders o
LEFT JOIN parent_key_profile p
  ON p.tenant_id = o.tenant_id
 AND p.customer_key = NULLIF(UPPER(BTRIM(o.customer_code)), '');
~~~

Cột `representative_row_id` chỉ dùng để xem thông tin đại diện trong **profile**, **không được dùng để gắn cha** khi `parent_matches > 1`. Nếu lấy `MIN(customer_row_id)` làm “bản chính” rồi kết luận hợp lệ cho O006, ta đã che giấu duplicate parent C105.

### 5.6. Kết quả phân loại có thể tái lập

~~~sql
SELECT
    order_id,
    tenant_id,
    customer_code,
    parent_matches,
    reference_status
FROM order_reference_checks
ORDER BY order_id;

SELECT
    reference_status,
    COUNT(*) AS canonical_orders
FROM order_reference_checks
GROUP BY reference_status
ORDER BY reference_status;
~~~

Kết quả kỳ vọng:

| Trạng thái | Số đơn | Order ID |
| --- | ---: | --- |
| **VALID_REFERENCE** | **7** | O001, O002, O003, O007, O008, O009, O011 |
| **ORPHAN_REFERENCE** | **3** | O004, O010, O012 |
| **MISSING_FK** | **1** | O005 |
| **AMBIGUOUS_PARENT** | **1** | O006 |
| **MISSING_PK** | **0** | Không có trong fixture |
| **Tổng** | **12** | Đã loại một lần retry O007 |

Đặc biệt:

- **O004:** `A/C999` chưa tồn tại.
- **O010:** `A/C109` chưa tồn tại.
- **O012:** `B/C102` không tồn tại trong tenant B, dù có `A/C102`. Không được JOIN sang A.
- **O005:** không có mã khách; đây là thiếu FK, không gộp vào orphan có khóa.
- **O006:** có **hai** bản ghi cha `A/C105`; không thể xác minh một quan hệ 1:N đúng cho đến khi xử lý trùng.
- **O003:** `B/C101` tham chiếu đúng khách tenant B; không nhầm với `A/C101`.

Đây là ví dụ rõ ràng cho lý do cần kiểm tra **cha, con và điều kiện JOIN** đồng thời. Nếu chỉ tìm orphan bằng `NOT EXISTS`, O006 không bị phát hiện; nếu chỉ `INNER JOIN`, O004/O005/O010/O012 biến mất và O006 bị nhân dòng.

## 6. Đo mức ảnh hưởng và đặt mẫu số

Một báo cáo chất lượng phải phân biệt số dòng vật lý, số đơn nghiệp vụ và các loại lỗi.

~~~sql
WITH summary AS (
    SELECT
        COUNT(*) AS checked_orders,
        COUNT(*) FILTER (
            WHERE reference_status = 'VALID_REFERENCE'
        ) AS valid_references,
        COUNT(*) FILTER (
            WHERE reference_status = 'ORPHAN_REFERENCE'
        ) AS orphans,
        COUNT(*) FILTER (
            WHERE reference_status = 'MISSING_FK'
        ) AS missing_foreign_keys,
        COUNT(*) FILTER (
            WHERE reference_status = 'AMBIGUOUS_PARENT'
        ) AS ambiguous_parent_references
    FROM order_reference_checks
)
SELECT
    *,
    checked_orders - valid_references AS unresolved_references,
    ROUND(
        100.0 * valid_references
              / NULLIF(checked_orders, 0), 2
    ) AS verified_reference_pct,
    ROUND(
        100.0 * orphans
              / NULLIF(checked_orders, 0), 2
    ) AS orphan_pct,
    ROUND(
        100.0 * (checked_orders - valid_references)
              / NULLIF(checked_orders, 0), 2
    ) AS unresolved_pct
FROM summary;
~~~

Kết quả:

| Chỉ số | Giá trị |
| --- | ---: |
| Raw order rows | 13 |
| Retry rows bị trùng | 1 |
| **Canonical orders cần kiểm tra** | **12** |
| Tham chiếu được xác minh đúng | **7** |
| Orphan có FK nhưng không có cha | **3** |
| FK bắt buộc bị thiếu | **1** |
| Có nhiều cha cho một FK | **1** |
| Tham chiếu chưa đạt | **5** |
| **verified_reference_pct** | **7/12 ≈ 58,33%** |
| **orphan_pct** | **3/12 = 25%** |
| **unresolved_pct** | **5/12 ≈ 41,67%** |

Tỷ lệ tham chiếu đã xác minh ở đây là `7/12`, **không phải** tỷ lệ “dữ liệu toàn hệ thống chính xác 58,33%”. Một quan hệ có cha hợp lệ không chứng minh số tiền đơn đúng chứng từ hoặc thực thể tồn tại trong thế giới thực.

**Mẫu số bằng 0:** dùng `NULLIF(checked_orders,0)` để trả **NULL/không xác định** thay vì tự coi 0 dòng là đạt 100%. Một batch rỗng phải được đối chiếu với manifest/expected count nếu nguồn đáng lẽ có dữ liệu.

Khi tổng hợp qua nhiều batch/tenant, chỉ gộp **các nhóm không chồng lấn và cùng grain**. Hãy cộng tử số/mẫu số rồi mới chia; không tính trung bình thô tỷ lệ của một tenant 10 đơn và tenant khác 10.000 đơn.

### 6.1. Không để orphan bị loại khỏi số tiền báo cáo mà không ghi dấu

~~~sql
-- Đây KHÔNG phải cách khẳng định doanh thu toàn batch:
SELECT SUM(o.amount_vnd) AS joined_amount_vnd
FROM canonical_orders o
JOIN customer_stage c
  ON c.tenant_id = o.tenant_id
 AND c.customer_code = o.customer_code;
~~~

Truy vấn này có hai vấn đề: **bỏ** đơn không có cha và **nhân đôi** O006 vì C105 trùng. Không nên dùng nó làm tổng doanh thu tin cậy; phải đo **hàng bị loại và fanout** trước. Để tạo bảng accepted, chỉ chọn những đơn `VALID_REFERENCE` theo luật đã xác minh và giữ toàn bộ đơn khác trong báo cáo lỗi/quarantine.

~~~sql
SELECT
    COUNT(*) AS accepted_orders,
    SUM(amount_vnd) AS accepted_amount_vnd
FROM order_reference_checks
WHERE reference_status = 'VALID_REFERENCE';

SELECT
    reference_status,
    COUNT(*) AS affected_orders,
    SUM(amount_vnd) AS affected_amount_vnd
FROM order_reference_checks
WHERE reference_status <> 'VALID_REFERENCE'
GROUP BY reference_status
ORDER BY reference_status;
~~~

Trong fixture, **7 đơn** đạt reference gate có tổng **4.100.000 VND** (100.000 + 200.000 + 300.000 + 700.000 + 800.000 + 900.000 + 1.100.000). **5 đơn chưa đạt** có tổng **3.700.000 VND**. Không được công bố **4,1 triệu** như doanh thu đầy đủ của batch nếu consumer yêu cầu tất cả 12 đơn hợp lệ; phải ghi rõ đây chỉ là phần **accepted**.

## 7. Ràng buộc PK/FK ở PostgreSQL: bảo vệ dữ liệu khi ghi

Data quality ở staging giúp thấy bản ghi lỗi và xử lý chúng có kiểm soát. Ở tầng đã làm sạch, nên dùng constraints để **ngăn phát sinh lỗi mới** thay vì chỉ phát hiện sau khi công bố.

### 7.1. Khai báo PK và FK ghép đúng namespace

~~~sql
CREATE TEMP TABLE customers_clean (
    tenant_id     text NOT NULL,
    customer_code text NOT NULL,
    full_name     text NOT NULL,
    PRIMARY KEY (tenant_id, customer_code)
);

CREATE TEMP TABLE orders_clean (
    order_id      text PRIMARY KEY,
    tenant_id     text NOT NULL,
    customer_code text NOT NULL,
    amount_vnd    numeric(14, 2) NOT NULL
                  CHECK (amount_vnd > 0),
    CONSTRAINT fk_order_customer
        FOREIGN KEY (tenant_id, customer_code)
        REFERENCES customers_clean (tenant_id, customer_code)
        ON UPDATE RESTRICT
        ON DELETE RESTRICT
        DEFERRABLE INITIALLY IMMEDIATE
);

INSERT INTO customers_clean VALUES
    ('A','C101','Khách A-101'),
    ('B','C101','Khách B-101'),
    ('A','C102','Khách A-102');

INSERT INTO orders_clean VALUES
    ('O001','A','C101',100000),
    ('O002','A','C102',200000),
    ('O003','B','C101',300000);

-- Nếu chạy, dòng sau phải bị từ chối vì không có B/C102:
-- INSERT INTO orders_clean VALUES ('BAD1','B','C102',10000);
~~~

Trong thiết kế này:

- PK của bảng khách là **khóa ghép**, nên `A/C101` và `B/C101` cùng tồn tại.
- PK của bảng đơn chỉ cho một dòng theo `order_id`.
- FK bảo đảm đơn tham chiếu đến **đúng một khóa cha đã được bảo vệ bởi PK**.
- `NOT NULL` chặn các FK bắt buộc bị bỏ trống.
- `RESTRICT` không cho xóa hoặc đổi khóa cha khi vẫn có đơn phụ thuộc.
- `DEFERRABLE INITIALLY IMMEDIATE` cho phép điều khiển thời điểm kiểm tra một số tình huống transaction phù hợp; mặc định kiểm tra ngay.

**Không chuyển dữ liệu staging vào `customers_clean` bằng cách tự chọn một trong hai dòng C105.** Duplicate parent cần được xử lý tại nguồn có thẩm quyền trước, vì hai dòng thậm chí có trạng thái khác nhau.

### 7.2. UNIQUE không tự động là business key

`UNIQUE(email)` có thể phù hợp cho một sản phẩm ở một thời điểm, nhưng email thay đổi, có thể được chia sẻ hoặc tái sử dụng và có vấn đề về dữ liệu cá nhân. Không suy luận hai dòng là cùng khách chỉ vì email giống nhau. Nếu email chỉ duy nhất trong tenant hoặc khoảng thời gian, constraint cần mô hình hóa đúng scope và hiệu lực.

Trong PostgreSQL, mặc định một ràng buộc `UNIQUE` có thể cho nhiều giá trị `NULL` tùy định nghĩa; nếu business key bắt buộc, nên kết hợp **`NOT NULL`**. Với business key lịch sử, một `UNIQUE` toàn bảng có thể quá chặt; phải dùng chính sách **không chồng lấn khoảng hiệu lực**.

### 7.3. Chọn hành vi khi xóa hoặc thay khóa cha

| Hành động FK | Ý nghĩa | Khi cần thận trọng |
| --- | --- | --- |
| `ON DELETE RESTRICT` | Chặn xóa cha đang có con phụ thuộc. | Phù hợp khi không được mất lịch sử đơn. |
| `ON DELETE NO ACTION` | Phát hiện vi phạm tham chiếu; trong trường hợp constraint được phép trì hoãn, kiểm tra có thể được dời tới mốc transaction phù hợp. | Đừng nhầm với RESTRICT trong mọi kịch bản. |
| `ON DELETE CASCADE` | Xóa các con phụ thuộc khi xóa cha. | Có thể làm mất giao dịch, chứng từ, lịch sử; chỉ dùng khi nghiệp vụ thực sự yêu cầu. |
| `ON DELETE SET NULL` | Đặt FK con thành NULL khi cha bị xóa. | Không tương thích với FK bắt buộc `NOT NULL` và có thể mất khả năng truy vết. |
| `ON UPDATE CASCADE` | Đổi giá trị FK con khi khóa cha đổi. | Phải phân biệt sửa mã kỹ thuật với thay business key có lịch sử. |

Với dữ liệu giao dịch, thường ưu tiên **không xóa cứng** cha đã được tham chiếu, hoặc dùng **soft delete/trạng thái hiệu lực** và lưu lineage. Quyết định cuối phải theo contract nghiệp vụ, bảo mật, lưu trữ và tuân thủ của hệ thống.

### 7.4. Constraint không thay thế reconciliation giữa hệ thống

FK PostgreSQL chỉ kiểm tra quan hệ nằm **trong phạm vi bảng và transaction mà nó quản lý**. Khi đơn ở warehouse nhưng customer ở CRM API, không thể mặc định có một FK database xuyên toàn bộ hai hệ thống. Cần **reference snapshot**, kiểm tra anti-join, mốc đồng bộ và policy chờ dữ liệu đến muộn.

Khi đưa constraint lên bảng dữ liệu lớn đã tồn tại, PostgreSQL có cơ chế thêm FK `NOT VALID` rồi `VALIDATE CONSTRAINT` trong quy trình migration thích hợp. `NOT VALID` không đồng nghĩa toàn bộ lịch sử đã sạch: phải chủ động validate và xử lý dữ liệu cũ. Không đưa bảng có historical orphan vào trạng thái “đã bảo đảm toàn vẹn” chỉ vì constraint cho dòng mới đã được tạo.

## 8. Quan hệ theo thời gian hiệu lực: khóa tồn tại chưa chắc đã đúng thời điểm

Một mã khách có thể được **thu hồi và tái sử dụng**, hoặc khách đổi mã trong khi định danh thực thể không đổi. Nếu chỉ JOIN fact với bảng customer **hiện hành**, giao dịch lịch sử có thể bị gắn sai người.

Giả sử mã `A/C201` được phân cho P1 đến trước 05/12 và phân lại cho P2 từ 08/12. Trong khoảng giữa, mã không thuộc ai. Khách P3 đổi từ `C301` sang `C302` vào 04/12.

### 8.1. Tạo lịch sử khóa và fact

~~~sql
CREATE TEMP TABLE customer_key_history (
    assignment_id bigint PRIMARY KEY,
    tenant_id text NOT NULL,
    customer_code text NOT NULL,
    stable_customer_id text NOT NULL,
    valid_from timestamptz NOT NULL,
    valid_to timestamptz,
    CHECK (valid_to IS NULL OR valid_to > valid_from)
);

INSERT INTO customer_key_history VALUES
    (1,'A','C201','P1',
     '2026-11-01 00:00+00','2026-12-05 00:00+00'),
    (2,'A','C201','P2',
     '2026-12-08 00:00+00',NULL),
    (3,'A','C301','P3',
     '2026-11-01 00:00+00','2026-12-04 00:00+00'),
    (4,'A','C302','P3',
     '2026-12-04 00:00+00',NULL);

WITH facts(fact_id, tenant_id, customer_code, occurred_at) AS (
    VALUES
      ('T001','A','C201',TIMESTAMPTZ '2026-12-03 10:00+00'),
      ('T002','A','C201',TIMESTAMPTZ '2026-12-09 10:00+00'),
      ('T003','A','C301',TIMESTAMPTZ '2026-12-03 12:00+00'),
      ('T004','A','C302',TIMESTAMPTZ '2026-12-06 12:00+00'),
      ('T005','A','C301',TIMESTAMPTZ '2026-12-06 12:00+00')
)
SELECT
    f.fact_id,
    f.customer_code,
    f.occurred_at,
    refs.active_assignments,
    CASE
        WHEN refs.active_assignments = 1
            THEN refs.candidate_identity
        ELSE NULL
    END AS resolved_identity,
    CASE
        WHEN refs.active_assignments = 0 THEN 'NO_ACTIVE_PARENT'
        WHEN refs.active_assignments > 1 THEN 'AMBIGUOUS_PARENT'
        ELSE 'VALID_TEMPORAL_REFERENCE'
    END AS temporal_status
FROM facts f
CROSS JOIN LATERAL (
    SELECT
        COUNT(*) AS active_assignments,
        MIN(h.stable_customer_id) AS candidate_identity
    FROM customer_key_history h
    WHERE h.tenant_id = f.tenant_id
      AND h.customer_code = f.customer_code
      AND f.occurred_at >= h.valid_from
      AND (h.valid_to IS NULL OR f.occurred_at < h.valid_to)
) refs
ORDER BY f.fact_id;
~~~

Kết quả:

| Fact | Khóa nguồn | Thời điểm UTC | Kết quả |
| --- | --- | --- | --- |
| T001 | C201 | 03/12 | **P1** – khớp phiên bản cũ. |
| T002 | C201 | 09/12 | **P2** – mã đã được cấp lại. |
| T003 | C301 | 03/12 | **P3** – alias cũ còn hiệu lực. |
| T004 | C302 | 06/12 | **P3** – alias mới cùng thực thể. |
| T005 | C301 | 06/12 | **NO_ACTIVE_PARENT** – alias cũ đã hết hiệu lực. |

Dù T005 mang một mã **từng tồn tại**, nó vẫn không có parent hợp lệ **tại thời điểm giao dịch**. Không được tự đổi C301 thành C302 nếu chưa có bằng chứng/quy tắc alias được phê duyệt.

### 8.2. Kiểm tra lịch sử parent không chồng lấn

~~~sql
SELECT
    a.tenant_id,
    a.customer_code,
    a.assignment_id AS left_assignment,
    b.assignment_id AS right_assignment
FROM customer_key_history a
JOIN customer_key_history b
  ON a.assignment_id < b.assignment_id
 AND a.tenant_id = b.tenant_id
 AND a.customer_code = b.customer_code
 AND a.valid_from <
     COALESCE(b.valid_to, 'infinity'::timestamptz)
 AND b.valid_from <
     COALESCE(a.valid_to, 'infinity'::timestamptz);
~~~

Truy vấn mẫu **không trả dòng nào**: các khoảng hiệu lực của mã C201 không giao nhau. Trong hệ thống thật, nếu có hai assignment cùng mã **chồng khoảng**, phép temporal join có thể trả nhiều cha – phải chặn hoặc ghi `AMBIGUOUS_PARENT`.

**FK thông thường bảo đảm khóa tồn tại, nhưng không tự kiểm tra điều kiện `occurred_at BETWEEN valid_from AND valid_to`.** Với SCD2/CDC, cần temporal join hoặc ràng buộc thời gian riêng kèm quản trị phiên bản. Tại ranh giới, dùng **khoảng nửa mở `[valid_from, valid_to)`** để tránh một instant thuộc cả bản cũ và mới.

### 8.3. Late-arriving dimension và quan hệ tạm chưa xác minh

Trong dữ liệu streaming/batch, fact có thể đến trước dimension:

1. Sự kiện đơn đến lúc 10:01, nhưng CDC khách hàng dự kiến đến lúc 10:05.
2. Tại 10:02, `customer_code` chưa có trong snapshot cha: **PENDING_PARENT** nếu còn trong grace.
3. Tại 10:06, cha đến và có bằng chứng đúng source version: chạy lại phép đối chiếu.
4. Nếu đã quá deadline mà cha vẫn vắng hoặc mang khóa khác: chuyển **ORPHAN_OVERDUE/BLOCK** theo policy.

**Không tự gọi mọi orphan là dữ liệu sai vĩnh viễn trước khi nguồn cha chốt.** Ngược lại, không để mọi orphan mang trạng thái PENDING mãi. Phải có `as_of`, `parent_watermark`, `reference_snapshot_id`, `grace_deadline` và người chịu trách nhiệm khi quá hạn.

Nếu một warehouse dùng **unknown dimension member** (chẳng hạn surrogate key `-1`) để duy trì pipeline, phải xem đó là **placeholder được kiểm soát**, không phải bằng chứng FK doanh nghiệp đã được giải quyết. Cần giữ external key gốc và theo dõi tỷ lệ unresolved để backfill; không báo PASS trên cùng metric reference coverage như bản ghi đã xác minh.

## 9. Quan hệ nhiều-nhiều và kiểm soát cardinality

Một sản phẩm có thể thuộc nhiều chiến dịch, và một chiến dịch có nhiều sản phẩm. Bảng trung gian `campaign_products` có thể khai báo:

~~~sql
CREATE TEMP TABLE campaigns_clean (
    campaign_id text PRIMARY KEY,
    campaign_name text NOT NULL
);

CREATE TEMP TABLE products_clean (
    product_id text PRIMARY KEY,
    product_name text NOT NULL
);

CREATE TEMP TABLE campaign_products_clean (
    campaign_id text NOT NULL,
    product_id text NOT NULL,
    PRIMARY KEY (campaign_id, product_id),
    FOREIGN KEY (campaign_id)
        REFERENCES campaigns_clean(campaign_id),
    FOREIGN KEY (product_id)
        REFERENCES products_clean(product_id)
);
~~~

Trong thiết kế này, mỗi cặp `(campaign_id, product_id)` chỉ được có một dòng liên kết; cùng product xuất hiện ở nhiều campaign là bình thường. Nhưng nếu bảng raw ghi nhận **lượt hiển thị chiến dịch**, nhiều dòng cùng cặp có thể hợp lệ vì grain là **một impression/event**. Mỗi quan hệ cần được kiểm tra theo **grain**.

### 9.1. Cardinality và bộ phép kiểm tra tương ứng

| Quan hệ | Điều cần kiểm tra |
| --- | --- |
| 1:1 | Mỗi khóa con khớp tối đa/một cha, và theo yêu cầu mỗi cha khớp tối đa/một con. |
| 1:N | Con khớp đúng một cha nếu FK bắt buộc; một cha có thể có nhiều con. |
| N:M | Mỗi dòng bridge khớp cha ở **cả hai phía**; cặp ghép duy nhất nếu hợp đồng yêu cầu. |
| Tự tham chiếu | Parent ID tồn tại, không tự trỏ sai chính sách; kiểm tra vòng nếu nghiệp vụ là cây. |
| Temporal | Đúng một assignment có hiệu lực tại thời điểm cần kiểm tra; không có overlap. |

Không sử dụng `COUNT(DISTINCT)` một cách tùy tiện để che phép JOIN làm nhân dòng. Thay vào đó, đo riêng `fanout_rows = joined_rows - eligible_child_rows` trong ngữ cảnh một-con-một-cha, và đếm bao nhiêu **child keys** có 0, 1, lớn hơn 1 parent match.

## 10. Java 17+: đánh giá quan hệ trước khi lưu

SQL giúp kiểm tra toàn batch. Với ứng dụng/streaming service, có thể đánh giá từng bản ghi từ một **reference snapshot** đáng tin trước khi đưa vào curated data. Java sau dùng thư viện chuẩn và phân biệt các trạng thái; bản demo giả định `orderId` duy nhất ở grain một đơn hiện hành.

~~~java
import java.math.BigDecimal;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;

public class ReferentialIntegrityGate {
    enum Status {
        VALID_REFERENCE,
        MISSING_PK,
        MISSING_FK,
        INVALID_SCOPE,
        ORPHAN_REFERENCE,
        AMBIGUOUS_PARENT,
        INVALID_EVIDENCE
    }

    enum Gate { PASS, HOLD, BLOCK }

    record ParentKey(String tenant, String customerCode) {}

    record Order(
        String orderId,
        String tenant,
        String customerCode,
        BigDecimal amountVnd
    ) {}

    record Evaluation(
        Status status,
        int parentMatches,
        String finding
    ) {}

    private static String normalize(String value) {
        if (value == null || value.isBlank()) return null;
        return value.strip().toUpperCase(Locale.ROOT);
    }

    static Evaluation evaluate(
        Order order,
        Map<ParentKey, Integer> parentCounts,
        boolean referenceSnapshotVerified
    ) {
        if (order == null || parentCounts == null
                || !referenceSnapshotVerified) {
            return new Evaluation(
                Status.INVALID_EVIDENCE, 0, "REFERENCE_SNAPSHOT_NOT_READY"
            );
        }

        String id = normalize(order.orderId());
        String tenant = normalize(order.tenant());
        String key = normalize(order.customerCode());

        if (id == null) {
            return new Evaluation(Status.MISSING_PK, 0, "ORDER_ID_REQUIRED");
        }
        if (tenant == null) {
            return new Evaluation(Status.INVALID_SCOPE, 0, "TENANT_REQUIRED");
        }
        if (key == null) {
            return new Evaluation(
                Status.MISSING_FK, 0, "CUSTOMER_KEY_REQUIRED"
            );
        }
        // Amount validity is checked by a separate rule before publish.
        int matches = parentCounts.getOrDefault(
            new ParentKey(tenant, key), 0
        );

        if (matches == 0) {
            return new Evaluation(
                Status.ORPHAN_REFERENCE, 0, "PARENT_NOT_FOUND"
            );
        }
        if (matches > 1) {
            return new Evaluation(
                Status.AMBIGUOUS_PARENT, matches, "DUPLICATE_PARENT_KEY"
            );
        }
        if (matches < 0) {
            return new Evaluation(
                Status.INVALID_EVIDENCE, matches, "NEGATIVE_PARENT_COUNT"
            );
        }
        return new Evaluation(Status.VALID_REFERENCE, 1, "OK");
    }

    static Gate decision(List<Evaluation> results) {
        if (results == null || results.isEmpty()) return Gate.HOLD;
        boolean unresolvedEvidence = false;
        for (Evaluation result : results) {
            if (result == null
                    || result.status() == Status.INVALID_EVIDENCE) {
                unresolvedEvidence = true;
            } else if (result.status() != Status.VALID_REFERENCE) {
                return Gate.BLOCK;
            }
        }
        return unresolvedEvidence ? Gate.HOLD : Gate.PASS;
    }

    public static void main(String[] args) {
        Map<ParentKey, Integer> parents = new HashMap<>();
        parents.put(new ParentKey("A","C101"), 1);
        parents.put(new ParentKey("B","C101"), 1);
        parents.put(new ParentKey("A","C105"), 2);

        Order good = new Order(
            "O001", "A", "C101", new BigDecimal("100000")
        );
        Order orphan = new Order(
            "O004", "A", "C999", new BigDecimal("400000")
        );
        Order ambiguous = new Order(
            "O006", "A", "C105", new BigDecimal("600000")
        );

        Evaluation a = evaluate(good, parents, true);
        Evaluation b = evaluate(orphan, parents, true);
        Evaluation c = evaluate(ambiguous, parents, true);

        System.out.println(a.status()); // VALID_REFERENCE
        System.out.println(b.status()); // ORPHAN_REFERENCE
        System.out.println(c.status()); // AMBIGUOUS_PARENT
        System.out.println(decision(List.of(a, b, c))); // BLOCK
    }
}
~~~

**Giới hạn quan trọng:** `referenceSnapshotVerified=true` chỉ hợp lệ nếu service đã kiểm tra **đúng snapshot, đủ dữ liệu cha, namespace, version và watermark**. Nếu map chỉ tải một phần danh mục khách hàng nhưng vẫn gắn verified, các FK hợp lệ có thể bị báo orphan sai.

Bộ xử lý Java cần kiểm tra **trùng order ID ở cấp batch** trước khi gọi `evaluate`; bản demo tập trung vào quan hệ với bảng cha, chưa dedupe event. Nếu dữ liệu cần JOIN theo hiệu lực, map `ParentKey → count` hiện hành là không đủ; phải tra registry lịch sử theo `event_at` và xác nhận đúng một assignment.

Với kết quả `INVALID_EVIDENCE`, gate **HOLD**. Có lỗi xác thực `MISSING_FK`, `ORPHAN_REFERENCE` hoặc `AMBIGUOUS_PARENT` được chứng minh thì **BLOCK**. Khi cùng có lỗi chắc chắn và trạng thái HOLD, nên **lưu mọi findings**; gate ưu tiên BLOCK vì đã có vi phạm rõ ràng.

## 11. Quality gate, quarantine và đồng bộ liên hệ cha–con

### 11.1. Chính sách theo mức độ nghiêm trọng

| Tình huống | Gate minh họa | Hành động |
| --- | --- | --- |
| PK bắt buộc thiếu hoặc trùng có payload khác nhau | **BLOCK** | Cách ly và xác minh tại producer; không gộp mù. |
| FK bắt buộc rỗng | **BLOCK** | Yêu cầu nguồn bổ sung khóa hoặc hợp đồng cho phép trạng thái không có khách. |
| Parent key trùng trong một snapshot hiện hành | **BLOCK** | Sửa phân bổ khóa cha; không chọn `MIN(id)`. |
| Orphan khi cha đã chốt và hết thời gian chờ | **BLOCK** | Điều tra nguồn thiếu, tenant sai hoặc logic xóa. |
| Orphan trước parent watermark/grace | **HOLD** | Tái kiểm tra theo lịch và cảnh báo trước khi quá hạn. |
| Quan hệ theo thời gian không có assignment hiệu lực | HOLD/BLOCK tùy SLA | Xác minh khoảng hiệu lực, mapping và bản sửa hồi tố. |
| Retry giống payload, có event ID ổn định | Có thể WARN sau dedupe an toàn | Giám sát retry và tính idempotent. |
| Parent chưa có snapshot đáng tin | **HOLD**, quá hạn xử lý BLOCK | Không tự gọi mọi khóa là orphan đã xác minh. |

Một quality gate mạnh gồm **hai loại kiểm soát**:

1. **Chất lượng của bảng cha:** PK/business key không thiếu, không trùng theo grain, snapshot đã chốt.
2. **Tính hợp lệ quan hệ của bảng con:** FK bắt buộc có giá trị, khớp đúng một cha trong scope và thời điểm phù hợp, không mất child rows trong JOIN.

Nếu parent chưa đạt chất lượng, không nên dùng nó làm bằng chứng duy nhất để kết luận mọi child đang sai.

### 11.2. Luồng xử lý có thể kiểm toán

~~~mermaid
flowchart TD
    A["Raw child + raw parent + manifest"] --> B["Profiling PK/FK / namespace"]
    B --> C["Chốt parent snapshot / thời gian hiệu lực"]
    C --> D["Kiểm tra missing / orphan / fanout"]
    D --> E{"Quality gate"}
    E -->|PASS| P["Publish curated với PK/FK"]
    E -->|HOLD| H["Chờ parent watermark / chứng cứ"]
    E -->|BLOCK| Q["Quarantine + incident"]
    H --> R["Tái kiểm tra"]
    Q --> S["Sửa nguồn/registry + replay idempotent"]
    R --> D
    S --> D
    D --> M["Metric / lineage / audit"]
~~~

**Không công bố tập hợp con accepted như thể toàn bộ batch đã đủ.** Trong ví dụ, có 7 đơn valid nhưng 5 đơn chưa đạt. Nếu consumer cho phép partial publish, phải cung cấp:

- Tổng canonical orders, accepted, quarantined và từng `rule_code`.
- Tỷ lệ reference coverage theo nguồn/tenant/partition.
- Tổng tiền accepted và số tiền bị giữ lại (nếu được phép lộ).
- Snapshot parent/child, thời điểm kiểm tra, watermark, rule version.
- Ngoại lệ được phê duyệt, thời hạn xử lý và lịch replay.

### 11.3. Replay và cập nhật quan hệ an toàn

Khi một parent đến muộn hoặc registry được sửa:

1. Giữ raw child **bất biến**, ghi `event_id`, `order_id`, `tenant_id`, FK gốc và `ingested_at`.
2. Lấy parent snapshot đúng scope/thời gian hiệu lực, không lấy ngẫu nhiên bản mới nhất.
3. Kiểm tra khóa cha duy nhất; nếu có multiple matches thì dừng, không chọn arbitrarily.
4. Reprocess child theo khóa idempotency hợp đồng; tránh sinh hai đơn vì retry.
5. Kiểm tra lại toàn bộ danh sách rule bắt buộc và đối soát counts trước/sau.
6. Publish snapshot mới có version; ghi trạng thái ban đầu, kết quả sửa và lịch sử vi phạm SLA.

Nếu parent bị xóa mềm (ví dụ `status=INACTIVE`), vẫn có thể **tồn tại hợp lệ về khóa** nhưng quan hệ nghiệp vụ không còn được phép cho đơn mới. Đây là **quy tắc tham chiếu theo trạng thái và thời gian** bổ sung: không suy ra ngay rằng inactive parent tương đương orphan về kỹ thuật.

## 12. Monitoring và phát hiện bất thường

Đo metric theo **source, tenant, partition, dataset version, rule version và as-of** để phát hiện lỗi tập trung:

| Metric | Grain / định nghĩa | Ý nghĩa |
| --- | --- | --- |
| `missing_pk_rows` | Parent/child theo dataset và batch | Phát hiện khóa định danh bắt buộc bị bỏ sót. |
| `duplicate_pk_excess_rows` | Số dòng dư theo khóa sau chuẩn hóa | Phát hiện retry hoặc PK trùng sai grain. |
| `duplicate_parent_key_groups` | Số nhóm khóa cha có hơn một dòng | Cảnh báo fanout khi JOIN. |
| `missing_fk_rows` | Số con thiếu FK trong phạm vi bắt buộc | Theo dõi completeness liên kết. |
| `orphan_child_rows` | Số con có FK nhưng không có cha hợp lệ | Đo mất/tách rời quan hệ. |
| `ambiguous_parent_rows` | Số con khớp nhiều cha | Đo nguy cơ nhân bản fact. |
| `verified_reference_pct` | Con khớp đúng một cha / canonical eligible children | Độ phủ tham chiếu đã chứng minh. |
| `pending_reference_rows` | Con chờ parent đến trong grace | Theo dõi lag mà chưa vội gán lỗi. |
| `overdue_reference_rows` | Con quá hạn vẫn không có cha | Incident cần xử lý. |
| `unexpected_join_fanout_rows` | Chênh lệch số dòng sau JOIN trong quan hệ 1:N | Phát hiện fanout logic/mapping. |
| `reference_resolution_latency` | Thời gian từ khi con đến tới khi quan hệ được giải quyết | Đo SLA đồng bộ tham chiếu. |
| `quarantine_replay_success_pct` | Số case được giải quyết / số case cần replay trong cửa sổ đo | Đánh giá hiệu quả khắc phục. |

Một alert hữu ích phải nêu rõ: **nguồn, tenant, partition, parent snapshot, số dòng canonical, số orphan, số ambiguous, thời hạn chờ và chủ sở hữu**. Không sử dụng mã khách hàng, địa chỉ hay dữ liệu cá nhân làm nhãn time-series; chi tiết record nên ở kho bằng chứng có phân quyền.

### 12.1. Phân biệt nguyên nhân và tác động

Một chỉ số orphan tăng có thể đến từ:

- Consumer ingest child trước khi ingest parent.
- Producer bỏ mất phân vùng customer.
- Reference snapshot cũ hoặc khác `tenant_id`.
- Khóa được đổi hoặc tái sử dụng theo thời gian.
- Parent bị xóa, bị lọc theo trạng thái hoặc schema thay đổi.
- JOIN thiếu cột namespace.
- Retry làm parent xuất hiện nhiều lần, gây ambiguous/fanout.
- Business rule thay đổi nhưng pipeline vẫn dùng contract cũ.

Đừng chỉ khôi phục bằng cách thêm parent giả. Cần xác định **nguồn có thẩm quyền và mốc chốt** để biết liệu quan hệ tồn tại thực tế và tại thời điểm nào.

### 12.2. Báo cáo cùng các chiều chất lượng khác

Một batch có 100% FK hợp lệ vẫn có thể:

- **Thiếu giao dịch** mà nguồn lẽ ra phải gửi (**completeness**).
- Chứa số tiền âm hoặc currency sai (**validity**).
- Có tổng tiền khác sổ thanh toán (**accuracy**).
- Có trạng thái đơn mâu thuẫn giữa bảng (**consistency**).
- Có event ID trùng do retry (**uniqueness**).
- Được publish sau thời hạn quyết định (**timeliness**).

Bởi vậy, data quality gate tổng không nên gộp “đã có parent” thành kết luận toàn bộ dữ liệu tốt; phải chạy tất cả rule bắt buộc cho **đúng snapshot, scope và grain**.

## 13. Bài tập thực hành

Sử dụng `customer_stage`, `order_stage`, `canonical_orders`, `parent_key_profile` và `order_reference_checks` trong phần 5:

1. **Khái niệm:** phân biệt PK, FK và khóa ghép. Vì sao `(tenant_id, customer_code)` là khóa cha phù hợp hơn `customer_code` đơn lẻ?
2. **Profiling cha:** chạy truy vấn nhóm khóa trùng. Giải thích vì sao A/C105 là lỗi nhưng A/C101 và B/C101 không phải.
3. **Profiling con:** xác nhận 13 raw rows, 12 order ID và O007 xuất hiện hai lần. Nếu payload O007 thứ hai đổi tiền, có được dedupe không?
4. **Anti-join:** liệt kê ba order orphan có FK nhưng không có cha cùng tenant. Tại sao `INNER JOIN` lại bỏ sót chúng?
5. **NULL semantics:** tại sao FK SQL có thể chấp nhận NULL nếu không có `NOT NULL`? `MATCH FULL` khác `MATCH SIMPLE` ở đâu?
6. **Ambiguous parent:** O006 tham chiếu đến C105 có hai dòng. Vì sao không được chọn cha bằng `MIN(customer_row_id)` rồi coi là hợp lệ?
7. **Đo metric:** tính `verified_reference_pct`, `orphan_pct` và `unresolved_pct` trên 12 canonical orders.
8. **Ảnh hưởng số tiền:** tính tổng tiền 7 đơn accepted; giải thích vì sao không được gọi đó là doanh thu toàn batch.
9. **Ràng buộc database:** thử thêm một order `B/C102` vào `orders_clean`. Dự đoán lỗi FK; giải thích vì sao mã C102 của tenant A không thỏa FK tenant B.
10. **Quan hệ lịch sử:** chạy ví dụ `customer_key_history`; giải thích T001 và T002 cùng C201 nhưng được gắn hai identity khác nhau, T005 không có cha hiệu lực.
11. **Grace period:** đề xuất policy khi fact đến trước parent 10 phút. Khi nào trả HOLD/PENDING, khi nào BLOCK?
12. **Quan hệ N:M:** thiết kế khóa của bảng campaign-products; nêu vì sao nhiều campaign dùng cùng product không tự là duplicate.
13. **Java:** chạy `ReferentialIntegrityGate` với good/orphan/ambiguous. Thêm tenant rỗng, customer code rỗng và reference snapshot chưa xác minh.
14. **Quản trị:** đề xuất báo cáo incident gồm rule ID, snapshot, tenant, orphan count, số tiền bị ảnh hưởng, nguyên nhân và người xử lý; mô tả replay idempotent.

### Đáp án kiểm tra nhanh

- Parent staging có **8 dòng**, **7 khóa cha distinct theo tenant**, **1 nhóm bị trùng** A/C105.
- Orders có **13 dòng vật lý**, **12 đơn canonical**, **1 retry** O007 có cùng payload.
- Trên 12 canonical orders: **7 VALID_REFERENCE**, **3 ORPHAN_REFERENCE**, **1 MISSING_FK**, **1 AMBIGUOUS_PARENT**.
- `verified_reference_pct = 7/12 ≈ 58,33%`; `orphan_pct = 3/12 = 25%`; `unresolved_pct = 5/12 ≈ 41,67%`.
- Bảy đơn valid có tổng tiền **4.100.000 VND**, năm đơn chưa đạt có tổng **3.700.000 VND**; đây là **phân tách phục vụ kiểm soát**, không tự động là báo cáo doanh thu đủ.
- Với lịch sử: `T001→P1`, `T002→P2`, `T003→P3`, `T004→P3`, `T005→NO_ACTIVE_PARENT`.
- Trong bảng curated `orders_clean`, FK `B/C102` không hợp lệ dù `A/C102` tồn tại, vì FK ghép bao gồm tenant.

## Ghi nhớ

**Toàn vẹn liên kết không chỉ là “khóa ngoại có tồn tại”.** Phải xác định đúng **grain, namespace, NULL policy, cardinality, snapshot và thời gian hiệu lực**. Kiểm tra **khóa chính duy nhất**, **khóa ngoại bắt buộc**, **cha tồn tại đúng scope**, **không có parent mơ hồ** và **không làm nhân/mất dòng qua JOIN**. Kết hợp constraints ở cơ sở dữ liệu với profiling, đối chiếu SQL/Java, chất lượng nguồn tham chiếu, watermark, quality gate và replay có dấu vết để bảo đảm dữ liệu liên kết đáng tin trước khi công bố.
