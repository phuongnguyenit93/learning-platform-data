# Đánh giá ảnh hưởng của xóa, gộp và đổi khóa đối tượng

## Mục tiêu bài học

Trong module **DATA_QUALITY**, **toàn vẹn liên kết (referential integrity)** không dừng ở việc kiểm tra một khóa ngoại có tìm được khóa chính. Khi hệ thống **xóa**, **gộp** hoặc **đổi khóa** khách hàng, nhà cung cấp, sản phẩm hay tài khoản, quan hệ của nhiều bảng và nhiều nguồn dữ liệu có thể thay đổi đồng thời. Một thao tác SQL thành công vẫn có thể làm mất giao dịch lịch sử, gắn đơn hàng với sai người, nhân số dòng sau JOIN hoặc khiến báo cáo của hai hệ thống mâu thuẫn.

Bài học thuộc chương **Toàn vẹn liên kết**, chủ đề **“Đánh giá ảnh hưởng của xóa, gộp và đổi khóa đối tượng”**, hướng dẫn đánh giá **phạm vi ảnh hưởng (blast radius)** trước khi thay đổi dữ liệu và kiểm chứng lại toàn bộ quan hệ sau khi thay đổi. Nội dung gắn với sáu chiều chất lượng **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**, có bài thực hành **PostgreSQL, Java 17**, data profiling, quality gate, giám sát và xử lý lỗi pipeline.

Sau bài học, người học có thể:

1. Phân biệt **hard delete**, **soft delete/retire**, **merge identity** và **rekey** về mặt nghiệp vụ và kỹ thuật.
2. Xác định những đối tượng phụ thuộc trực tiếp, gián tiếp, các báo cáo downstream và điều kiện khóa chính/khóa ngoại.
3. Thực hiện **dry-run impact assessment**: đếm khóa, dòng fact, thanh toán, hồ sơ hỗ trợ, tiền và trạng thái tham chiếu bị ảnh hưởng.
4. Thiết kế phép gộp giữ **định danh gốc và lineage**, tránh gộp sai người hoặc ghi đè lịch sử.
5. Thay khóa có quản lý **alias, thời gian hiệu lực và namespace**, kể cả khi sự kiện lịch sử đến muộn.
6. Dùng SQL và Java để đưa ra **PASS / HOLD / BLOCK**, đối chiếu trước–sau, rollback hoặc replay có kiểm toán.

## 1. Ba thao tác không tương đương nhau

| Thao tác | Mục tiêu nghiệp vụ | Nguy cơ với toàn vẹn liên kết |
| --- | --- | --- |
| **Hard delete** | Loại bỏ hẳn một thực thể khỏi kho lưu trữ | Khóa ngoại mất cha; `CASCADE` có thể xóa đơn, hóa đơn, thanh toán; báo cáo lịch sử thay đổi. |
| **Soft delete / retire** | Ngừng sử dụng thực thể nhưng giữ lịch sử | Khóa vẫn tồn tại, song ứng dụng có thể lọc bản ghi inactive khiến JOIN mất cha “theo nghiệp vụ”. |
| **Merge** | Xác nhận hai ID thực sự chỉ cùng một thực thể và gom góc nhìn về một ID chuẩn | Double count, trùng business key, merge cycle, gộp nhầm hai người, sai thời điểm hiệu lực. |
| **Rekey** | Đổi mã nghiệp vụ hoặc khóa tham chiếu của một thực thể | Fact cũ không tìm thấy cha, một mã bị tái sử dụng cho thực thể khác, mất dấu vết mã trên chứng từ gốc. |

Ví dụ:

- **Xóa:** khách `P30` không còn giao dịch mới nhưng còn **đơn đã thanh toán và case hỗ trợ đang mở**. Xóa cứng chỉ vì khách bị vô hiệu hóa là hành động nguy hiểm.
- **Gộp:** hệ thống định danh xác minh `P20` và `P10` cùng một khách hàng, cho phép báo cáo hợp nhất từ một mốc được duyệt. Đơn thuộc `P20` vẫn phải có lịch sử gốc.
- **Đổi khóa:** `P40` chuyển từ `C400` sang `C401`. Hai mã thuộc **một thực thể**, nhưng ở hai khoảng hiệu lực.
- **Không phải merge:** hai khách có cùng họ tên, số điện thoại hoặc email chưa đủ là bằng chứng họ là một người. Những thuộc tính đó có thể thay đổi hoặc được chia sẻ/tái sử dụng.

### 1.1. Đặt đúng câu hỏi trước khi sửa

Mỗi yêu cầu thay đổi phải có một **change contract**:

| Nhóm câu hỏi | Nội dung cần làm rõ |
| --- | --- |
| **Phạm vi** | Source, tenant, đối tượng, business key, identity ID, partition, môi trường, snapshot nào? |
| **Thẩm quyền** | Ai xác nhận xóa/gộp/đổi khóa? Bằng chứng gì chứng minh hai ID cùng một thực thể? |
| **Thời gian** | `effective_at`, `approved_at`, `as_of`, watermark, lịch replay, hạn công bố? |
| **Quan hệ** | Những bảng con, bảng cháu, bridge, SCD2, API, index và consumer nào tham chiếu? |
| **Cardinality** | Mỗi con phải có một cha, hay nhiều cha qua bridge? Có thể tạo nhiều dòng JOIN không? |
| **Kỳ vọng sau thay đổi** | Số dòng/tổng tiền phải bảo toàn, hay nghiệp vụ thực sự cho phép thay đổi? |
| **Khôi phục** | Có thể rollback không? Nếu không, cơ chế bù trừ và audit trail là gì? |
| **Gate** | Quy tắc nào bắt buộc đạt trước khi công bố, quy tắc nào có thể chờ hoặc cảnh báo? |

Một yêu cầu “đổi mã P40” không đủ để cho phép `UPDATE` tất cả bảng. Cần phân biệt **ID thực thể ổn định** với **mã nghiệp vụ có thể thay đổi** và **khóa kỹ thuật của dòng lưu trữ**.

## 2. Lập bản đồ phụ thuộc: không chỉ nhìn FK ở một bảng

Một thay đổi thực thể có thể lan qua nhiều cấp:

~~~mermaid
flowchart TD
    C["Customer identity / alias history"] --> O["Orders / subscriptions"]
    O --> P["Payments / invoices"]
    C --> K["Support cases / consents"]
    C --> D["Dimension SCD2"]
    D --> F["Fact snapshots / BI aggregates"]
    O --> R["Revenue reports"]
    P --> R
    K --> Q["Operational workflow"]
    C -.-> A["External API / cache / search index"]
    A -.-> X["Downstream consumers"]
~~~

Nếu `customer_id` là khóa cha của orders, rồi `order_id` là khóa cha của payments, việc xóa một customer có thể ảnh hưởng **cả thanh toán dù payments không có FK trực tiếp đến customers**. Các hệ thống streaming, API cache, materialized view hoặc search index có thể không được khai báo trong `pg_constraint` mà vẫn là phụ thuộc nghiệp vụ.

### 2.1. Phạm vi ảnh hưởng cần đo ít nhất bốn lớp

1. **Trực tiếp:** alias, order, support case và FK đang tham chiếu identity.
2. **Gián tiếp:** payment, invoice, shipment, fact aggregate đi qua order hoặc một bảng trung gian.
3. **Ngữ nghĩa:** ai là owner của doanh thu/hồ sơ trước và sau merge? Một key cũ còn hợp lệ tại thời gian lịch sử không?
4. **Vận hành:** producer/consumer CDC, cache, index, SLO và quy trình audit có phải cập nhật cùng lúc không?

Truy vấn chỉ đếm số dòng trong bảng khách không giúp đo **blast radius**. Ngược lại, truy vấn JOIN tất cả bảng con cùng lúc có thể làm **nhân số dòng**: 2 orders × 3 cases tạo 6 dòng tổ hợp, không phải 6 orders/cases.

### 2.2. Phải có bất biến được xác nhận

Ví dụ hợp đồng merge P20 → P10 chỉ nhằm đổi **góc nhìn báo cáo**:

- Tổng số **order_id** vẫn bằng trước.
- Tổng tiền theo **toàn tenant** không đổi nếu không có sửa/hủy giao dịch.
- Một đơn không bị nhân đôi sau resolve.
- Đơn cũ tiếp tục truy vết được `original_identity_id`, `original_external_key` và chứng từ nguồn.
- Ở `as_of` trước thời điểm gộp, báo cáo lịch sử vẫn tái lập được cách phân nhóm cũ.
- Ở `as_of` sau thời điểm gộp, P20 có thể được quy về P10 trong **current-consolidated view**.

Nếu nghiệp vụ muốn chuyển doanh thu của đơn bị sửa chủ sở hữu hợp pháp, cần một **điều chỉnh nghiệp vụ có chứng từ riêng**, không coi đó là hệ quả tự nhiên của merge ID.

## 3. Thiết kế khóa ổn định và lịch sử mã nghiệp vụ

### 3.1. Mô hình ba lớp

| Lớp | Dữ liệu | Mục đích |
| --- | --- | --- |
| **Stable identity** | `identity_id=P40`, tenant, lifecycle | Đối tượng được quản trị xuyên thời gian. |
| **Business alias history** | `(tenant, external_key, valid_from, valid_to) → identity_id` | Biết mã nguồn đã được cấp cho đối tượng nào tại một thời điểm. |
| **Fact / operational record** | `order_id, original_external_key, subject_identity_id, occurred_at` | Giữ khóa và bằng chứng tại thời điểm giao dịch; báo cáo có thể resolve theo chính sách. |

Giả sử:

| Identity | Mã nguồn | Hiệu lực UTC | Kết luận |
| --- | --- | --- | --- |
| P40 | `C400` | Từ 01/11 đến **trước 10/12 00:00** | Mã cũ. |
| P40 | `C401` | Từ **10/12 00:00** trở đi | Mã mới. |

Khoảng hiệu lực dùng dạng **nửa mở** `[valid_from, valid_to)`:

\[
valid\_from \leq occurred\_at
\quad\land\quad
(valid\_to \text{ rỗng hoặc } occurred\_at<valid\_to).
\]

Điều đó giúp một sự kiện ngày 09/12 còn dùng C400 nối về P40, trong khi sự kiện ngày 10/12 phải dùng C401. Nếu một sự kiện cũ đến pipeline sau khi mã đã đổi, **không** được thay `occurred_at` bằng `ingested_at` để chọn alias.

### 3.2. Không đồng nhất “đổi khóa” với “đổi thực thể”

Đổi `C400 → C401` là **rekey của P40**. Gộp `P20 → P10` là **thay đổi ánh xạ nhận dạng giữa hai identity**. Xóa `P30` là **thay đổi vòng đời**. Ba hành động có hậu quả khác nhau với PK/FK và yêu cầu phê duyệt khác nhau.

Một số hệ thống đặt FK trực tiếp lên business key; khi đổi key có thể dùng `ON UPDATE CASCADE`. Cách này đôi khi phù hợp với sửa mã kỹ thuật, nhưng với mã trên hóa đơn/chứng từ lịch sử, cascade có thể **xóa dấu vết giá trị ban đầu**. Tách stable identity và alias history thường an toàn hơn.

## 4. Thực hành PostgreSQL: dựng một miền có nhiều phụ thuộc

SQL sử dụng **PostgreSQL**, chạy tuần tự trong **cùng một session** vì dùng bảng tạm. Dữ liệu và thời điểm được giả định hoàn toàn cho bài học. Bài **không thực hiện hard delete** trên fixture; ta chỉ kiểm tra tác động và mô phỏng merge ở một bảng quyết định có phê duyệt.

### 4.1. Tạo registry, alias lịch sử và các bảng phụ thuộc

~~~sql
CREATE TEMP TABLE customer_registry (
    tenant_id text NOT NULL,
    identity_id text NOT NULL,
    lifecycle_status text NOT NULL
        CHECK (lifecycle_status IN ('ACTIVE', 'RETIRED', 'MERGED')),
    PRIMARY KEY (tenant_id, identity_id)
);

INSERT INTO customer_registry VALUES
    ('A', 'P10', 'ACTIVE'),
    ('A', 'P20', 'ACTIVE'),
    ('A', 'P30', 'ACTIVE'),
    ('A', 'P40', 'ACTIVE'),
    ('B', 'P50', 'ACTIVE');

CREATE TEMP TABLE customer_alias_history (
    assignment_id bigint PRIMARY KEY,
    tenant_id text NOT NULL,
    external_key text NOT NULL,
    identity_id text NOT NULL,
    valid_from timestamptz NOT NULL,
    valid_to timestamptz,
    CHECK (valid_to IS NULL OR valid_to > valid_from),
    FOREIGN KEY (tenant_id, identity_id)
        REFERENCES customer_registry(tenant_id, identity_id)
        ON DELETE RESTRICT
);

INSERT INTO customer_alias_history VALUES
    (1, 'A', 'C100', 'P10',
     '2026-11-01 00:00+00', NULL),
    (2, 'A', 'C200', 'P20',
     '2026-11-01 00:00+00', NULL),
    (3, 'A', 'C300', 'P30',
     '2026-11-01 00:00+00', NULL),
    (4, 'A', 'C400', 'P40',
     '2026-11-01 00:00+00', '2026-12-10 00:00+00'),
    (5, 'A', 'C401', 'P40',
     '2026-12-10 00:00+00', NULL),
    (6, 'B', 'C100', 'P50',
     '2026-11-01 00:00+00', NULL);

CREATE TEMP TABLE order_facts (
    order_id text PRIMARY KEY,
    tenant_id text NOT NULL,
    subject_identity_id text NOT NULL,
    original_external_key text NOT NULL,
    occurred_at timestamptz NOT NULL,
    amount_vnd numeric(14, 0) NOT NULL CHECK (amount_vnd > 0),
    FOREIGN KEY (tenant_id, subject_identity_id)
        REFERENCES customer_registry(tenant_id, identity_id)
        ON DELETE RESTRICT
);

INSERT INTO order_facts VALUES
    ('O001','A','P10','C100','2026-12-09 08:00+00',100000),
    ('O002','A','P20','C200','2026-12-09 09:00+00',200000),
    ('O003','A','P20','C200','2026-12-10 10:00+00',300000),
    ('O004','A','P30','C300','2026-12-09 11:00+00',400000),
    ('O005','A','P40','C400','2026-12-09 23:00+00',500000),
    ('O006','A','P40','C401','2026-12-10 01:00+00',600000),
    ('O007','B','P50','C100','2026-12-09 07:00+00',700000),
    ('O008','A','P10','C100','2026-12-10 02:00+00',800000);

CREATE TEMP TABLE payments (
    payment_id text PRIMARY KEY,
    order_id text NOT NULL
        REFERENCES order_facts(order_id) ON DELETE RESTRICT,
    paid_amount_vnd numeric(14, 0) NOT NULL
);

INSERT INTO payments VALUES
    ('T001','O002',200000),
    ('T002','O003',300000),
    ('T003','O004',400000),
    ('T004','O005',500000);

CREATE TEMP TABLE support_cases (
    case_id text PRIMARY KEY,
    tenant_id text NOT NULL,
    identity_id text NOT NULL,
    case_status text NOT NULL
        CHECK (case_status IN ('OPEN', 'CLOSED')),
    FOREIGN KEY (tenant_id, identity_id)
        REFERENCES customer_registry(tenant_id, identity_id)
        ON DELETE RESTRICT
);

INSERT INTO support_cases VALUES
    ('K001','A','P20','OPEN'),
    ('K002','A','P30','OPEN'),
    ('K003','A','P40','CLOSED'),
    ('K004','A','P10','CLOSED');
~~~

Bộ mẫu có **5 identity**, **6 alias assignments**, **8 orders**, **4 payments** và **4 support cases**. Tổng tiền của 8 orders là **3.600.000 VND**. Đây là dữ liệu nền **không trùng khóa** tại đúng grain; ta sẽ đánh giá *điều gì có thể bị ảnh hưởng* nếu có yêu cầu thay đổi.

Trong hệ thống sản xuất, còn nhiều phụ thuộc như invoice, shipment, consent, subscription và ledger. Phải tìm đủ các bảng/luồng đó thay vì chỉ dựa vào bộ mẫu.

### 4.2. Kiểm tra tính toàn vẹn trước thay đổi

~~~sql
SELECT COUNT(*) AS orders_before,
       SUM(amount_vnd) AS total_amount_before
FROM order_facts;

SELECT o.order_id
FROM order_facts o
LEFT JOIN customer_registry c
  ON c.tenant_id = o.tenant_id
 AND c.identity_id = o.subject_identity_id
WHERE c.identity_id IS NULL;

SELECT p.payment_id
FROM payments p
LEFT JOIN order_facts o ON o.order_id = p.order_id
WHERE o.order_id IS NULL;

SELECT s.case_id
FROM support_cases s
LEFT JOIN customer_registry c
  ON c.tenant_id = s.tenant_id
 AND c.identity_id = s.identity_id
WHERE c.identity_id IS NULL;
~~~

Ba truy vấn anti-join trả **0 dòng** vì FK được định nghĩa đúng và fixture hợp lệ. Tuy nhiên, đó mới là **tồn tại khóa hiện tại**; chưa chứng minh alias nguồn đúng theo `occurred_at` hoặc chứng từ thanh toán đúng số tiền.

**Không dùng `INNER JOIN` để đếm xem có orphan hay không.** Các dòng thiếu cha bị loại khỏi kết quả, có thể khiến hệ thống báo tỷ lệ liên kết 100% trên tập đã vô tình thu hẹp.

## 5. Dry-run impact: đo ảnh hưởng trước khi thao tác

Một đánh giá nên dùng dữ liệu **cùng snapshot** và **không sửa bảng thật**. Ba đề nghị thay đổi trong ví dụ:

- **HARD_DELETE P30**: yêu cầu xóa một khách đã có đơn, payment và case.
- **MERGE_SOURCE P20 → P10**: đã có bằng chứng gộp; cần biết bao nhiêu dòng chịu ảnh hưởng.
- **REKEY P40 C400 → C401**: đổi alias của cùng thực thể, giữ liên kết fact cũ.

### 5.1. Đếm phụ thuộc bằng các phép đếm độc lập

~~~sql
WITH targets(action, tenant_id, identity_id) AS (
    VALUES
        ('HARD_DELETE',  'A', 'P30'),
        ('MERGE_SOURCE', 'A', 'P20'),
        ('REKEY',        'A', 'P40')
)
SELECT
    t.action,
    t.identity_id,
    (
        SELECT COUNT(*)
        FROM customer_alias_history a
        WHERE a.tenant_id = t.tenant_id
          AND a.identity_id = t.identity_id
    ) AS alias_assignments,
    (
        SELECT COUNT(*)
        FROM order_facts o
        WHERE o.tenant_id = t.tenant_id
          AND o.subject_identity_id = t.identity_id
    ) AS affected_orders,
    (
        SELECT COUNT(*)
        FROM payments p
        JOIN order_facts o
          ON o.order_id = p.order_id
        WHERE o.tenant_id = t.tenant_id
          AND o.subject_identity_id = t.identity_id
    ) AS affected_payments,
    (
        SELECT COUNT(*)
        FROM support_cases s
        WHERE s.tenant_id = t.tenant_id
          AND s.identity_id = t.identity_id
    ) AS affected_cases,
    (
        SELECT COUNT(*)
        FROM support_cases s
        WHERE s.tenant_id = t.tenant_id
          AND s.identity_id = t.identity_id
          AND s.case_status = 'OPEN'
    ) AS open_cases,
    (
        SELECT COALESCE(SUM(o.amount_vnd), 0)
        FROM order_facts o
        WHERE o.tenant_id = t.tenant_id
          AND o.subject_identity_id = t.identity_id
    ) AS affected_order_amount_vnd
FROM targets t
ORDER BY t.action;
~~~

Kết quả:

| Đề nghị | Alias | Orders | Payments | Cases | Cases OPEN | Tổng tiền orders |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| HARD_DELETE P30 | 1 | **1** | **1** | **1** | **1** | **400.000 VND** |
| MERGE_SOURCE P20 | 1 | **2** | **2** | **1** | **1** | **500.000 VND** |
| REKEY P40 | 2 | **2** | **1** | **1** | **0** | **1.100.000 VND** |

Đây là **phạm vi ảnh hưởng cần kiểm tra**, không phải số dòng nên xóa hoặc sửa. Ví dụ P30 có một order và một payment gắn với order; nếu cascade xóa theo dây chuyền, **payment là phụ thuộc gián tiếp**. Không lấy một JOIN giữa orders × cases × aliases để tính số dòng, vì JOIN có thể nhân các tổ hợp.

### 5.2. Cần đo theo nhiều chiều

Trước khi phê duyệt, lưu báo cáo ít nhất các chỉ số:

| Metric | Ý nghĩa |
| --- | --- |
| `direct_child_rows` | Số dòng có FK trực tiếp tới identity. |
| `indirect_descendant_rows` | Số dòng đi qua order/subscription/bridge tới identity. |
| `open_obligations` | Case đang mở, thanh toán chưa đối soát, hợp đồng còn hiệu lực. |
| `affected_amount_vnd` | Số tiền fact nằm trong phạm vi; **không phải số tiền được phép xóa**. |
| `alias_history_rows` | Các mã cũ/mới cần tiếp tục tra cứu lịch sử. |
| `unresolved_references` | Khóa chưa xác minh hoặc không có cha ở snapshot. |
| `expected_cardinality_violations` | Khóa ghép trùng, JOIN 1:N ngoài contract. |
| `downstream_consumers` | Số sản phẩm/luồng cần thông báo hoặc backfill. |
| `change_evidence_status` | Bằng chứng thay đổi đã được phê duyệt chưa. |
| `as_of / snapshot / rule_version` | Có thể tái lập kết quả dry-run. |

Một số tác động không đo bằng số dòng: thay quyền truy cập/đồng ý xử lý dữ liệu, trạng thái hợp đồng, nghĩa vụ lưu trữ, kiểm toán và việc một báo cáo quá khứ có phải giữ nguyên hay không. Các yêu cầu pháp lý và xóa dữ liệu cá nhân phải theo chính sách tổ chức và thẩm quyền liên quan; không suy từ các luật kỹ thuật ở đây.

## 6. Trường hợp xóa: bảo vệ lịch sử và nghĩa vụ còn mở

### 6.1. Vì sao `DELETE FROM customer` có thể bị chặn?

Trong fixture, `P30` có alias, order và case tham chiếu trực tiếp. PostgreSQL FK `ON DELETE RESTRICT` sẽ **từ chối** xóa cha khi còn những dòng phụ thuộc.

~~~sql
-- KHÔNG thực thi lệnh dưới đây trong bài; nếu thực thi
-- nó sẽ bị FK RESTRICT từ chối khi vẫn còn dữ liệu phụ thuộc.
--
-- DELETE FROM customer_registry
-- WHERE tenant_id = 'A' AND identity_id = 'P30';
~~~

Đây là **cơ chế bảo vệ**, không phải lỗi cần tắt. Thay `RESTRICT` bằng `CASCADE` để “xóa cho thành công” có thể khiến:

- Order O004 bị xóa nếu FK customer→order được cấu hình cascade.
- Payment T003 bị ảnh hưởng tiếp nếu FK order→payment cũng cấu hình cascade.
- Case K002 và alias C300 có thể mất cùng lịch sử, tùy constraint.
- Tổng doanh thu hoặc số hóa đơn trong báo cáo lịch sử giảm sai.

**Trong bộ mã đang dùng, các FK đều `RESTRICT`, không có cascade thật nào được thực hiện.** Chuỗi mất dữ liệu trên là kịch bản giả định nếu người thiết kế đổi chính sách cascade một cách bất cẩn.

### 6.2. Soft delete không có nghĩa cho phép mọi giao dịch mới

Khi khách không còn hoạt động, nhiều hệ thống chọn **`lifecycle_status='RETIRED'`** thay vì xóa cứng:

- Giữ `identity_id` và các khóa tham chiếu của giao dịch cũ.
- Ngăn tạo đơn mới theo quy tắc nghiệp vụ nếu khách không còn đủ điều kiện.
- Không làm `INNER JOIN` loại cha khỏi dữ liệu lịch sử chỉ vì bộ lọc mặc định là `status='ACTIVE'`.
- Quản lý riêng yêu cầu ẩn danh/xóa dữ liệu cá nhân nếu có; soft delete đơn thuần không tự đáp ứng mọi yêu cầu bảo vệ dữ liệu.

Trước khi retire P30 trong ví dụ còn phải giải quyết **case K002 đang OPEN** hoặc có ngoại lệ/luồng chuyển xử lý được duyệt. Một chính sách đơn giản:

~~~sql
SELECT
    c.tenant_id,
    c.identity_id,
    COUNT(s.case_id) FILTER (
        WHERE s.case_status = 'OPEN'
    ) AS open_cases,
    CASE
        WHEN COUNT(s.case_id) FILTER (
            WHERE s.case_status = 'OPEN'
        ) > 0
            THEN 'BLOCK_RETIRE_PENDING_OBLIGATIONS'
        ELSE 'REVIEW_OTHER_OBLIGATIONS'
    END AS retirement_precheck
FROM customer_registry c
LEFT JOIN support_cases s
  ON s.tenant_id = c.tenant_id
 AND s.identity_id = c.identity_id
WHERE c.tenant_id = 'A' AND c.identity_id = 'P30'
GROUP BY c.tenant_id, c.identity_id;
~~~

Kết quả: P30 có **1 case OPEN**, precheck là `BLOCK_RETIRE_PENDING_OBLIGATIONS`. Nếu case đã đóng, quyết định cuối vẫn cần kiểm tra hợp đồng, thanh toán, lưu trữ và owner trước khi cho retire; truy vấn này **chưa đủ để phê duyệt xóa**.

### 6.3. Khi bắt buộc phải xóa thực tế

Với yêu cầu xóa có thẩm quyền, quy trình kỹ thuật phải có:

1. Phân loại dữ liệu **bắt buộc xóa**, dữ liệu phải **giữ có căn cứ** và dữ liệu cần **ẩn danh** theo chính sách áp dụng.
2. Lập danh sách phụ thuộc trực tiếp/gián tiếp, ảnh hưởng cache, bản sao, backup và downstream.
3. Chọn phương án **tombstone, pseudonymization, cascade có chọn lọc** hoặc xóa thật theo từng loại dữ liệu.
4. Bảo đảm không còn dangling FK, không để event cũ replay tạo lại dữ liệu đã được xóa trái chính sách.
5. Ghi bằng chứng thực hiện, quyền phê duyệt, thời điểm, phiên bản và kiểm tra hậu thay đổi.

Bài học về data quality không đưa ra một quy tắc pháp lý chung cho mọi loại xóa. **Không xóa giao dịch tài chính để làm biến mất tham chiếu mồ côi** nếu chưa có quyền và chính sách rõ ràng.

## 7. Trường hợp gộp: giữ lịch sử, hợp nhất góc nhìn có phê duyệt

### 7.1. Gộp identity không phải sửa toàn bộ fact

Giả sử hệ thống định danh đã xác minh P20 và P10 là cùng thực thể, cho phép gộp **P20 → P10** từ **12:00 UTC ngày 10/12/2026**. Có hai cách nhìn hợp lệ:

- **Góc nhìn lịch sử (as-was):** order O002/O003 vẫn ghi chủ thể gốc P20 như nguồn đã phát; báo cáo tại mốc trước phê duyệt không bị viết lại.
- **Góc nhìn hợp nhất hiện hành (as-is consolidated):** từ sau mốc phê duyệt, các order gốc P20 có thể được nhóm vào P10 bằng **bảng quyết định merge có version**, không đổi raw order.

Khi làm như vậy, **P20 vẫn tồn tại trong registry** để FK lịch sử không bị đứt. Có thể đổi lifecycle P20 sang MERGED sau khi hoàn tất kiểm soát, nhưng không tự xóa P20 và mọi alias liên quan.

### 7.2. Ghi quyết định gộp có bằng chứng

~~~sql
CREATE TEMP TABLE identity_merge_decisions (
    decision_id text PRIMARY KEY,
    tenant_id text NOT NULL,
    source_identity_id text NOT NULL,
    target_identity_id text NOT NULL,
    approved_at timestamptz NOT NULL,
    approved boolean NOT NULL,
    evidence_ref text NOT NULL,
    CHECK (source_identity_id <> target_identity_id),
    UNIQUE (tenant_id, source_identity_id),
    FOREIGN KEY (tenant_id, source_identity_id)
        REFERENCES customer_registry(tenant_id, identity_id),
    FOREIGN KEY (tenant_id, target_identity_id)
        REFERENCES customer_registry(tenant_id, identity_id)
);

INSERT INTO identity_merge_decisions VALUES
    ('MERGE-2026-001', 'A', 'P20', 'P10',
     '2026-12-10 12:00:00+00', TRUE, 'identity-review-001');
~~~

Một dòng merge có `approved=true` trong bài là **giả định đã có bằng chứng được duyệt**. Hệ thống thật phải liên kết hồ sơ xác minh đáng tin, ngày hiệu lực, owner và quy tắc hủy/đảo quyết định. Không gộp chỉ vì trùng tên, email hoặc địa chỉ.

Bảng này xử lý **merge một bước** trong fixture. Với nhiều lần gộp như P20→P10 rồi P10→P05, cần resolve **chuỗi canonical ID**, phát hiện **chu trình (cycle)**, tránh merge xuyên tenant và đảm bảo mỗi nguồn chỉ có một đích hợp lệ theo version. `UNIQUE(tenant_id, source_identity_id)` và `CHECK(source<>target)` **chưa đủ để ngăn chu trình hoặc mâu thuẫn thời gian**.

### 7.3. Tái lập báo cáo trước và sau merge

~~~sql
WITH checkpoints(as_of) AS (
    VALUES
        (TIMESTAMPTZ '2026-12-10 11:00:00+00'),
        (TIMESTAMPTZ '2026-12-10 13:00:00+00')
),
resolved AS (
    SELECT
        p.as_of,
        o.order_id,
        o.tenant_id,
        o.subject_identity_id AS original_identity_id,
        COALESCE(m.target_identity_id, o.subject_identity_id)
            AS reporting_identity_id,
        o.amount_vnd
    FROM checkpoints p
    CROSS JOIN order_facts o
    LEFT JOIN identity_merge_decisions m
      ON m.tenant_id = o.tenant_id
     AND m.source_identity_id = o.subject_identity_id
     AND m.approved
     AND m.approved_at <= p.as_of
    WHERE o.occurred_at <= p.as_of
)
SELECT
    as_of,
    tenant_id,
    reporting_identity_id,
    COUNT(*) AS orders,
    SUM(amount_vnd) AS amount_vnd
FROM resolved
GROUP BY as_of, tenant_id, reporting_identity_id
ORDER BY as_of, tenant_id, reporting_identity_id;
~~~

Đối với tenant A:

| Snapshot as-of UTC | Identity nhóm báo cáo | Số đơn | Tổng tiền |
| --- | --- | ---: | ---: |
| 11:00 | P10 | 2 | 900.000 VND |
| 11:00 | P20 | 2 | 500.000 VND |
| 13:00 | **P10** | **4** | **1.400.000 VND** |
| 13:00 | P20 | 0 | 0 (không còn nhóm riêng) |

Ở 13:00, kết quả SELECT sẽ **không tạo dòng P20 có 0 đơn**; dòng 0 trong bảng trên chỉ diễn giải P20 đã được nhóm vào P10. **P30, P40 và tenant B/P50** vẫn giữ nguyên cách nhóm. Tổng toàn bộ batch ở cả hai mốc vẫn là **8 đơn, 3.600.000 VND**.

**Chỉ số bảo toàn:**

\[
\text{order\_count}_{\text{before}} = \text{order\_count}_{\text{after}} = 8
\]

\[
\sum\text{amount}_{\text{before}} =
\sum\text{amount}_{\text{after}} = 3{,}600{,}000\ \text{VND}.
\]

Nếu sau merge số đơn tăng lên 9 hoặc tổng tiền tăng, phải tìm **JOIN fanout** hoặc đếm trùng. Nếu tổng tiền giảm, phải kiểm tra mất order, lọc nhầm identity hoặc bỏ sót alias.

### 7.4. Những rủi ro gộp cần kiểm tra

- **False positive merge:** hai thực thể khác nhau bị gộp; có thể gây sai hóa đơn, quyền truy cập hoặc nhầm dữ liệu cá nhân.
- **Merge fanout:** nhiều quyết định merge cùng hiệu lực cho một source làm một fact ghép nhiều đích.
- **Merge cycle:** P10→P20 và P20→P10, không xác định được canonical root.
- **Cross-tenant merge:** nguồn/đích thuộc tenant khác nhưng query bỏ qua tenant.
- **Conflicting attributes:** hai profile khác giá trị pháp lý, trạng thái, consent hoặc currency; không tự chọn theo `MAX()`.
- **Open obligations:** case K001 của P20 đang OPEN; giao diện sau merge cần hiển thị và định tuyến case đúng owner, không làm mất.
- **Late events:** event gốc P20 đến sau merge vẫn phải resolve theo quy tắc và giữ original ID.
- **Rollback:** nếu quyết định gộp bị thu hồi, phải tái tạo được góc nhìn cũ từ dữ liệu gốc.

Không sửa `subject_identity_id` trong raw facts thành P10 chỉ để một truy vấn GROUP BY dễ hơn. Nếu hệ thống cần rewiring FK vật lý, phải có **migration có transaction, mapping hai chiều, audit và đối soát số lượng** theo policy.

## 8. Trường hợp đổi khóa: kiểm tra alias theo thời gian hiệu lực

Một rekey có thể chỉ đổi **business code**, còn `identity_id` và các FK ổn định không thay. Trong fixture:

- `C400` có hiệu lực đến **trước 10/12 00:00 UTC**.
- `C401` bắt đầu **10/12 00:00 UTC**.
- Cả hai cùng trỏ đến `P40` nhưng không có nghĩa chúng có thể được thay thế tự do ở mọi thời điểm.

### 8.1. Kiểm chứng toàn bộ fact trước khi chuyển đổi

~~~sql
WITH referenced AS (
    SELECT
        o.order_id,
        o.tenant_id,
        o.original_external_key,
        o.subject_identity_id,
        o.occurred_at,
        COUNT(a.assignment_id) AS active_aliases,
        COUNT(a.assignment_id) FILTER (
            WHERE a.identity_id = o.subject_identity_id
        ) AS identity_matching_aliases
    FROM order_facts o
    LEFT JOIN customer_alias_history a
      ON a.tenant_id = o.tenant_id
     AND a.external_key = o.original_external_key
     AND o.occurred_at >= a.valid_from
     AND (a.valid_to IS NULL OR o.occurred_at < a.valid_to)
    GROUP BY
        o.order_id, o.tenant_id, o.original_external_key,
        o.subject_identity_id, o.occurred_at
)
SELECT
    order_id,
    original_external_key,
    subject_identity_id,
    active_aliases,
    identity_matching_aliases,
    CASE
        WHEN active_aliases = 0 THEN 'NO_ACTIVE_ALIAS'
        WHEN active_aliases > 1 THEN 'AMBIGUOUS_ALIAS'
        WHEN identity_matching_aliases <> 1
            THEN 'IDENTITY_MISMATCH'
        ELSE 'VALID_TEMPORAL_REFERENCE'
    END AS temporal_reference_status
FROM referenced
ORDER BY order_id;
~~~

Tám đơn đều `VALID_TEMPORAL_REFERENCE`. Cụ thể:

| Order | Khóa gốc | Ngày sự kiện UTC | Identity | Kết quả |
| --- | --- | --- | --- | --- |
| O005 | C400 | 09/12 23:00 | P40 | Hợp lệ vì trước 10/12 00:00. |
| O006 | C401 | 10/12 01:00 | P40 | Hợp lệ vì sau 10/12 00:00. |

Một bản ghi mang `C400` với `occurred_at=2026-12-10 03:00+00` phải được phân loại **NO_ACTIVE_ALIAS** theo contract ví dụ, trừ khi producer có cơ chế tương thích/hiệu lực hồi tố được phê duyệt. Không tự đổi thành C401 rồi gọi đó là dữ liệu gốc chính xác.

### 8.2. Kiểm tra không chồng lấn assignment

~~~sql
SELECT
    a.tenant_id,
    a.external_key,
    a.assignment_id AS first_assignment,
    b.assignment_id AS second_assignment
FROM customer_alias_history a
JOIN customer_alias_history b
  ON a.assignment_id < b.assignment_id
 AND a.tenant_id = b.tenant_id
 AND a.external_key = b.external_key
 AND a.valid_from <
        COALESCE(b.valid_to, 'infinity'::timestamptz)
 AND b.valid_from <
        COALESCE(a.valid_to, 'infinity'::timestamptz);
~~~

Kết quả mẫu: **0 cặp chồng lấn**. Tuy nhiên, kiểm tra này chỉ ngăn **một business key cùng thời điểm được cấp nhiều lần trong cùng tenant**. Nếu nghiệp vụ còn yêu cầu một identity chỉ có một alias chính tại một thời điểm, cần luật bổ sung theo `(tenant, identity, alias_type, effective_interval)`; không tự suy điều đó từ việc cặp alias không trùng.

### 8.3. Các lựa chọn rekey và hậu quả

| Cách xử lý | Khi có thể phù hợp | Rủi ro chính |
| --- | --- | --- |
| **Alias bridge có hiệu lực** | Business key có thể đổi, fact phải giữ lịch sử nguồn | Cần quản trị interval, version, late event và registry đáng tin. |
| **`ON UPDATE CASCADE`** | Sửa khóa kỹ thuật được kiểm soát trong một database và muốn cập nhật con đồng bộ | Có thể viết lại khóa gốc của chứng từ, mất ý nghĩa lịch sử. |
| **Dual-key/dual-read transition** | Nhiều service cần thời gian chuyển mã | Trùng bản ghi hoặc gộp sai nếu coi mã cũ/mới là hai thực thể. |
| **Idempotent backfill** | Bảng downstream đã lưu mã cũ và cần cột ID ổn định | Phải kiểm tra số dòng, đúng snapshot/owner, chống ghi đè. |

**Đổi khóa không đồng nghĩa đổi `PRIMARY KEY` của identity**. Nếu một sản phẩm dùng surrogate ID ổn định cho mọi FK, thường chỉ cần cập nhật registry alias và consumer mapping; nếu FK gắn business key, migration sẽ phức tạp hơn và cần bảo đảm transactional consistency.

## 9. Đánh giá chất lượng theo các chiều DATA_QUALITY

### 9.1. Luật cần chạy trước và sau mỗi thay đổi

| Chiều chất lượng | Kiểm tra trước thay đổi | Kiểm tra sau thay đổi |
| --- | --- | --- |
| **Completeness** | Có đầy đủ orders, payments, cases, aliases theo manifest không? | Có mất fact, nguồn hoặc partition ngoài phạm vi thay đổi không? |
| **Validity** | ID, tenant, thời gian hiệu lực, trạng thái lifecycle hợp lệ? | Không sinh ID rỗng, interval âm, nguồn/đích sai định dạng. |
| **Accuracy** | Bằng chứng gộp/xóa/đổi mã có thẩm quyền không? | Identity resolution đúng với chứng từ, registry và quyết định được duyệt. |
| **Consistency** | Các hệ thống đang ở snapshot/CDC offset tương thích không? | Báo cáo, API, cache và bảng con có cùng quy tắc canonical không? |
| **Uniqueness** | Parent/alias có trùng theo scope và thời gian không? | Merge/rekey có tạo duplicate, cycle hoặc JOIN fanout không? |
| **Timeliness** | Change phải hoàn thành trước consumer deadline nào? | Backfill, replay và publish có đúng hạn, có lưu lịch sử đến muộn? |

Nếu một snapshot cha chưa chốt mà con đã nạp, lỗi tham chiếu có thể là **PENDING_REFERENCE**. Không kết luận orphan vĩnh viễn trước khi đủ bằng chứng; đồng thời **không cho trạng thái PENDING kéo dài vô hạn** sau SLA.

### 9.2. Bất biến đối soát trước–sau

Đối với phép merge chỉ đổi góc nhìn:

\[
\Delta_{\mathrm{orders}}=0,\quad
\Delta_{\mathrm{amount}}=0,\quad
\Delta_{\mathrm{orphan}}=0,\quad
\Delta_{\mathrm{fanout}}=0.
\]

Đối với hard delete được phê duyệt có chủ đích loại dữ liệu, không thể bắt buộc `delta=0` trên mọi bảng. Khi đó hợp đồng phải mô tả **expected delta** theo từng bảng và sự kiện; chỉ so kết quả với **delta đã phê duyệt**, không so mù với 0. Ví dụ xóa một profile không có nghĩa được xóa một payment đã hạch toán.

### 9.3. SQL kiểm tra bất biến giải quyết identity

~~~sql
WITH checkpoints(as_of) AS (
    VALUES
        (TIMESTAMPTZ '2026-12-10 11:00:00+00'),
        (TIMESTAMPTZ '2026-12-10 13:00:00+00')
),
resolution AS (
    SELECT
        p.as_of,
        o.order_id,
        o.amount_vnd,
        COALESCE(m.target_identity_id, o.subject_identity_id)
            AS reporting_identity_id
    FROM checkpoints p
    CROSS JOIN order_facts o
    LEFT JOIN identity_merge_decisions m
      ON m.tenant_id = o.tenant_id
     AND m.source_identity_id = o.subject_identity_id
     AND m.approved
     AND m.approved_at <= p.as_of
    WHERE o.occurred_at <= p.as_of
)
SELECT
    as_of,
    COUNT(*) AS report_rows,
    COUNT(DISTINCT order_id) AS distinct_orders,
    COUNT(*) - COUNT(DISTINCT order_id) AS fanout_excess_rows,
    SUM(amount_vnd) AS total_amount_vnd
FROM resolution
GROUP BY as_of
ORDER BY as_of;
~~~

Kết quả tại cả **11:00** và **13:00** là **8 report rows**, **8 distinct orders**, **0 fanout** và **3.600.000 VND**. Nếu có hai quyết định merge cùng hiệu lực cho một nguồn, `LEFT JOIN` có thể tăng số dòng, phép kiểm tra này phải **BLOCK** trước công bố.

Quan trọng: kiểm tra bằng `COUNT(DISTINCT order_id)` **chỉ để phát hiện fanout**, không dùng `SELECT DISTINCT` để “sửa” dữ liệu bị nhân. Nguyên nhân nằm ở mapping/quan hệ và phải được xử lý có chứng cứ.

## 10. Quality gate cho thay đổi dữ liệu

Một **change gate** khác với việc chỉ kiểm tra bảng sau ETL. Nó đánh giá **đề nghị thay đổi + bằng chứng + tác động + điều kiện có thể rollback**.

| Đề nghị | Điều kiện tiên quyết | Quyết định minh họa |
| --- | --- | --- |
| Hard delete P30 khi vẫn có order/payment/case | Phải có chính sách xóa hợp lệ và xử lý toàn bộ phụ thuộc | **BLOCK** trong fixture. |
| Retire P30 khi case vẫn OPEN | Phải xử lý nghĩa vụ đang mở hoặc được phê duyệt ngoại lệ | **BLOCK** đến khi có phương án. |
| Merge P20 → P10 với bằng chứng được duyệt, mapping một-một và giữ raw | Phải bảo toàn số đơn/tiền, xử lý case OPEN và consumer migration | **PASS cho kế hoạch** nếu đầy đủ gate; không đồng nghĩa đã chạy thay đổi. |
| Rekey P40 C400 → C401 với alias không chồng lấn | Phải xác minh interval, downstream compatibility, replay và owner | **HOLD** nếu consumer chưa sẵn sàng; sau đó có thể PASS. |
| Thay đổi thiếu snapshot, authority hoặc impact report | Chưa thể xác minh hậu quả | **HOLD**, quá hạn phải mở incident/chặn theo policy. |

Lưu **mọi findings** thay vì chỉ một trạng thái. Một yêu cầu có thể vừa thiếu snapshot (**UNKNOWN**), vừa có FK vi phạm (**BLOCK**) và vừa sắp quá hạn (**WARN**). Nếu đã có hard failure, gate phải **BLOCK**, không chờ phần UNKNOWN để che lỗi.

### 10.1. Phân biệt ba loại PASS

- **PASS_PREFLIGHT:** các điều kiện đánh giá và phương án được duyệt, **chưa sửa dữ liệu**.
- **PASS_EXECUTION:** transaction/migration hoàn thành và có bằng chứng thao tác.
- **PASS_POSTCHECK:** mọi bất biến, lineage, reference coverage và consumer checks sau thay đổi đều đạt.

Chỉ **PASS_POSTCHECK** mới được dùng làm tín hiệu cho công bố snapshot mới khi consumer yêu cầu kiểm soát toàn diện. Không coi “lệnh SQL trả 0” hoặc “job success” là đủ để phát hành dữ liệu.

## 11. Java 17+: bộ đánh giá tác động trước thay đổi

Dưới đây là ví dụ **Java 17+** sử dụng thư viện chuẩn để đánh giá dữ liệu do SQL profiling cung cấp. Nó minh họa cách chặn hard delete có phụ thuộc và cách xử lý evidence chưa đủ; nó **không** thực thi SQL thay đổi.

~~~java
import java.util.ArrayList;
import java.util.List;

public class EntityChangeImpactGate {
    enum Action { HARD_DELETE, RETIRE, MERGE, REKEY }
    enum Gate { PASS, HOLD, BLOCK }

    record Impact(
        Action action,
        String tenant,
        String identity,
        long affectedOrders,
        long affectedPayments,
        long openCases,
        long aliasAssignments,
        boolean snapshotVerified,
        boolean approvalVerified,
        boolean mappingValidated,
        boolean consumersReady
    ) {}

    record Decision(Gate gate, List<String> findings) {}

    static Decision evaluate(Impact x) {
        if (x == null || x.action() == null
                || x.tenant() == null || x.identity() == null
                || x.tenant().isBlank() || x.identity().isBlank()) {
            return new Decision(
                Gate.HOLD, List.of("CHANGE_CONTEXT_INCOMPLETE"));
        }

        if (x.affectedOrders() < 0 || x.affectedPayments() < 0
                || x.openCases() < 0 || x.aliasAssignments() < 0) {
            return new Decision(
                Gate.HOLD, List.of("INVALID_IMPACT_EVIDENCE"));
        }

        List<String> findings = new ArrayList<>();
        boolean block = false;
        boolean hold = false;

        if (!x.snapshotVerified()) {
            findings.add("SNAPSHOT_UNVERIFIED");
            hold = true;
        }
        if (!x.approvalVerified()) {
            findings.add("APPROVAL_MISSING");
            hold = true;
        }

        switch (x.action()) {
            case HARD_DELETE -> {
                if (x.affectedOrders() > 0
                        || x.affectedPayments() > 0
                        || x.openCases() > 0
                        || x.aliasAssignments() > 0) {
                    findings.add("DEPENDENT_HISTORY_MUST_BE_HANDLED");
                    block = true;
                }
            }
            case RETIRE -> {
                if (x.openCases() > 0) {
                    findings.add("OPEN_OBLIGATIONS");
                    block = true;
                }
            }
            case MERGE, REKEY -> {
                if (!x.mappingValidated()) {
                    findings.add("MAPPING_NOT_VERIFIED");
                    hold = true;
                }
                if (!x.consumersReady()) {
                    findings.add("CONSUMER_MIGRATION_PENDING");
                    hold = true;
                }
            }
        }

        if (findings.isEmpty()) findings.add("PREFLIGHT_CONDITIONS_MET");
        Gate gate = block ? Gate.BLOCK : hold ? Gate.HOLD : Gate.PASS;
        return new Decision(gate, List.copyOf(findings));
    }

    public static void main(String[] args) {
        Impact deleteP30 = new Impact(
            Action.HARD_DELETE, "A", "P30",
            1, 1, 1, 1,
            true, true, false, true
        );
        Impact mergeP20 = new Impact(
            Action.MERGE, "A", "P20",
            2, 2, 1, 1,
            true, true, true, true
        );
        Impact rekeyP40 = new Impact(
            Action.REKEY, "A", "P40",
            2, 1, 0, 2,
            true, true, true, false
        );

        System.out.println(evaluate(deleteP30).gate()); // BLOCK
        System.out.println(evaluate(mergeP20).gate());  // PASS
        System.out.println(evaluate(rekeyP40).gate());  // HOLD
    }
}
~~~

**Giới hạn cố ý:** Java chỉ dùng số đếm và cờ đã được tính ở bước dry-run. `snapshotVerified=true`, `mappingValidated=true` hoặc `consumersReady=true` **không được đặt tùy tiện**; phải được suy ra từ các kiểm tra thật, có `run_id`, `evidence_ref`, version và owner. Trạng thái `PASS` ở đây **chỉ là PASS_PREFLIGHT** cho kế hoạch, không cho phép bỏ qua migration test và postcheck.

Với merger có case OPEN, sản phẩm phải xác định **case đó vẫn liên kết đúng identity và workflow owner**. Java mẫu không tự kiểm tra điều này; `consumersReady` chỉ được coi là true sau khi có bằng chứng giao diện/support process đã được cập nhật hoặc chấp thuận.

## 12. Triển khai thay đổi an toàn với transaction và rollback

Một kịch bản production thường đi qua các giai đoạn:

~~~mermaid
flowchart TD
    A["Change request + chứng cứ phê duyệt"] --> B["Chốt scope / snapshot / consumer contract"]
    B --> C["Dry-run: graph + count + amount + FK"]
    C --> D{"Preflight gate"}
    D -->|BLOCK / HOLD| E["Điều tra / bổ sung bằng chứng"]
    D -->|PASS| F["Migration có version + transaction"]
    F --> G["Postcheck: orphan / fanout / lineage / sums"]
    G --> H{"Postcheck gate"}
    H -->|PASS| P["Publish snapshot / notify consumer"]
    H -->|FAIL| Q["Rollback hoặc compensating action"]
    Q --> R["Reconcile + replay idempotent"]
    E --> C
    R --> G
~~~

### 12.1. Khi có thể dùng transaction

Trong cùng một cơ sở dữ liệu, nhiều thay đổi liên quan có thể được bao trong transaction để tránh trạng thái trung gian. Ví dụ pseudo-flow:

~~~sql
-- Minh họa QUY TRÌNH, không thực thi thay đổi fixture:
--
-- BEGIN;
-- SET CONSTRAINTS ALL DEFERRED; -- chỉ tác dụng với constraint DEFERRABLE
-- 1. Kiểm tra lock/snapshot và quyết định đã duyệt.
-- 2. Ghi event merge/rekey có version và audit.
-- 3. Cập nhật projection cần thiết, KHÔNG sửa raw lịch sử.
-- 4. Kiểm tra FK, cardinality, số dòng và số tiền.
-- COMMIT; -- chỉ khi mọi gate nội transaction đạt
--
-- ROLLBACK; -- nếu không đạt
~~~

`SET CONSTRAINTS ALL DEFERRED` **không biến mọi FK thành deferred**: chỉ những constraint được khai báo `DEFERRABLE` mới có thể được trì hoãn. Ngay cả khi toàn bộ transaction commit thành công, các hệ thống bên ngoài (cache, Kafka, CRM) **không tự atomic theo transaction đó**.

Với thay đổi xuyên dịch vụ, cần thiết kế **outbox/event idempotency**, version, retry, acknowledgment, reconciliation và phương án bù trừ (saga/compensating action) nếu phù hợp; không giả định một transaction PostgreSQL điều phối được mọi consumer.

### 12.2. Rollback khác undo một quyết định nghiệp vụ

Nếu merge P20→P10 đã công bố ra nhiều consumer, việc xóa một dòng mapping không đủ bảo đảm tất cả hệ thống quay về trạng thái cũ. Cần:

- **Reversal event** hoặc phiên bản quyết định bị thu hồi có audit.
- Tái tính materialized view và những báo cáo chịu ảnh hưởng.
- Bảo đảm fact gốc/alias gốc vẫn còn để khôi phục.
- Kiểm tra quyền truy cập, trạng thái case, cache và downstream exports.
- Lưu kết quả trước/sau, không sửa đè chứng cứ đã từng công bố.

Với yêu cầu xóa dữ liệu theo chính sách pháp lý, **không** được mặc định rollback sẽ khôi phục dữ liệu đã bị yêu cầu xóa. Chính sách lưu trữ/xóa/khôi phục cần được xem xét độc lập.

### 12.3. Replay idempotent

Sau khi sửa registry hoặc giải quyết parent đến muộn, reprocess theo **event_id + source version** hoặc khóa idempotency được duyệt. Khi replay:

- Một sự kiện không được tạo hai orders.
- Không để event cũ ghi đè alias/merge decision mới.
- Dùng `occurred_at` và version nguồn để chọn mapping đúng.
- Nếu source key đã tái sử dụng, không dùng mapping hiện tại cho giao dịch quá khứ.
- Nếu chứng cứ identity chưa đủ, ghi `UNKNOWN/PENDING` thay vì tự chọn một cha.
- Đối chiếu count, sum, số orphan, số fanout trước/sau.

## 13. Giám sát chất lượng sau thay đổi

Một change rollout cần giám sát **trước, trong và sau** thời điểm hiệu lực:

| Metric | Grain / cách tính | Vì sao cần |
| --- | --- | --- |
| `affected_entity_count` | Entity được thay đổi theo change_id | Khoanh vùng blast radius. |
| `direct_fk_rows` | Từng bảng con và source/tenant | Đếm liên kết trực tiếp. |
| `indirect_reference_rows` | Các bảng cháu như payment/invoice | Phát hiện hệ quả dây chuyền. |
| `open_obligations` | Case/hợp đồng đang mở theo entity | Ngăn xóa/retire thiếu kiểm soát. |
| `orphan_after_change` | Số con không có cha hợp lệ theo scope | Đo toàn vẹn tham chiếu. |
| `ambiguous_parent_rows` | Con có nhiều cha/mapping hiệu lực | Phát hiện merge/rekey fanout. |
| `merge_cycle_count` | Số chu trình graph merge | Bảo đảm canonical ID xác định được. |
| `alias_overlap_pairs` | Số cặp interval giao nhau cùng namespace/key | Chặn mã được phân đồng thời cho nhiều identity. |
| `fact_count_delta` | Count after − count before theo grain | Phát hiện mất/nhân fact ngoài contract. |
| `amount_delta_vnd` | Tổng tiền after − before theo snapshot | Đối soát, không gộp khác tiền tệ. |
| `unresolved_identity_count` | Fact chưa resolve theo evidence | Theo dõi HOLDS và backfill. |
| `consumer_migration_lag` | Thời gian đến khi consumer áp dụng version mới | Quản lý SLA thay đổi. |
| `late_or_replayed_events` | Event đến muộn/replay sau change | Phát hiện mapping lịch sử sai. |
| `change_gate_status` | PASS/HOLD/BLOCK theo change/run | Điều kiện publish. |

**Không gộp mọi nhóm vào một phần trăm chung nếu mẫu số/grain khác nhau.** `orphan_after_change` đếm con, `alias_overlap_pairs` đếm cặp assignment, `merge_cycle_count` đếm chu trình; không thể cộng ba số và gọi là “dòng lỗi”. Khi cần tỷ lệ theo customer, hãy dùng `COUNT(DISTINCT canonical_identity)` trong scope đã xác minh và đề phòng merge làm thay đổi mẫu số.

### 13.1. Cảnh báo theo tình trạng đã vượt gate

Ví dụ một sự cố nên chứa:

~~~text
DATA_QUALITY / ENTITY_CHANGE
change_id=MERGE-2026-001
action=MERGE
tenant=A
source_identity=P20
target_identity=P10
effective_at=2026-12-10T12:00:00Z
reference_snapshot=snap-customer-20261210-v1
preflight_order_count=8
postcheck_order_count=8
preflight_amount_vnd=3600000
postcheck_amount_vnd=3600000
fanout_excess_rows=0
unresolved_cases=0
result=PASS_POSTCHECK
~~~

Đây là **mẫu bản tin mong đợi khi giả định postcheck đạt**, không phải kết quả một migration thực sự đã được chạy trong bài. Mã ID cá nhân, tên người, địa chỉ hay dữ liệu nhạy cảm không nên thành nhãn time-series công khai; bằng chứng chi tiết nằm trong kho sự cố có phân quyền.

Nếu có `fanout_excess_rows>0` hoặc `amount_delta_vnd<>0` trái hợp đồng merge, kích hoạt incident/rollback theo chính sách, dù `customer_registry` và FK vẫn tồn tại về mặt kỹ thuật.

## 14. Chẩn đoán những sai lầm phổ biến

| Sai lầm | Tác hại | Cách xử lý đúng |
| --- | --- | --- |
| Đổi FK sang `ON DELETE CASCADE` để xóa nhanh | Mất order, payment, case và lịch sử không mong muốn | Dry-run phụ thuộc, chính sách xóa phân tầng, bảo vệ dữ liệu bắt buộc giữ. |
| Xóa hard khách đã retired | Gãy FK lịch sử hoặc biến mất chứng từ | Phân biệt vòng đời nghiệp vụ với yêu cầu xóa thật. |
| Merge theo tên/email trùng | Gộp nhầm người, vi phạm quyền riêng tư và accuracy | Dùng bằng chứng identity có thẩm quyền, có thể thu hồi/kiểm toán. |
| `UPDATE` mọi fact P20 thành P10 | Mất nguồn gốc, không tái lập báo cáo trước merge | Giữ original identity và resolve bằng bridge có version. |
| JOIN merge mapping không unique | Nhân đôi orders/tổng tiền | Kiểm tra cardinality, cycle và fanout trước publish. |
| Gộp P20 và P10 nhưng không xét case OPEN | Workflow hỗ trợ bị sai owner hoặc case thất lạc | Đo open obligations, xác nhận consumer migration. |
| Đổi C400 thành C401 trong toàn bộ lịch sử | Mất mã gốc trên giao dịch trước ngày rekey | Lưu alias history và JOIN theo event time. |
| Chọn alias theo `ingested_at` | Sự kiện cũ đến muộn bị gắn sai identity | Dùng effective/occurred time có chứng cứ, version/CDC. |
| Chỉ tin FK trong database | Không phát hiện inconsistency giữa API, cache, warehouse, SCD2 | Đối chiếu snapshot, version, CDC và downstream. |
| Coi migration success là publish success | Consumer vẫn dùng cache/mapping cũ | Bắt buộc postcheck và consumer acknowledgement. |
| Sau replay chỉ đếm các dòng accepted | Đếm thiếu số bị quarantine hoặc nhân bản | Reconcile toàn scope: source manifest, accepted, quarantine, retries. |

## 15. Bài tập thực hành

Chạy lần lượt các đoạn SQL tạo `customer_registry`, `customer_alias_history`, `order_facts`, `payments`, `support_cases` và `identity_merge_decisions`:

1. **Phân biệt hành động:** định nghĩa hard delete, soft delete, merge và rekey; nêu một hậu quả toàn vẹn liên kết riêng của mỗi loại.
2. **Blast radius:** chạy truy vấn ở mục 5 cho P30, P20 và P40. Vì sao `affected_payments` phải được tính qua orders, không chỉ tìm FK trực tiếp ở customer?
3. **Chống cascade ngoài ý muốn:** thử lập kế hoạch hard delete P30 mà không xóa dữ liệu gốc. Tại sao FK `RESTRICT` sẽ ngăn thao tác? Chỉ rõ order/payment/case liên quan.
4. **Soft delete:** khi case K002 vẫn OPEN, có nên retire P30 ngay không? Nêu điều kiện và owner cần phê duyệt.
5. **Merge hợp lệ:** trước mốc 12:00, P10 và P20 có bao nhiêu order, tổng tiền? Sau mốc gộp, P10 có bao nhiêu order và tổng bao nhiêu?
6. **Bảo toàn:** kiểm chứng 8 orders và 3.600.000 VND không đổi khi chuyển từ as-was sang as-is consolidated. Nếu chỉ số tăng, nên tìm lỗi gì?
7. **Chu trình:** đề xuất một quyết định P10→P20 ngược chiều P20→P10. Vì sao `CHECK(source<>target)` không đủ để ngăn lỗi này?
8. **Namespace:** nếu có đề nghị gộp P50 của tenant B vào P10 tenant A, cần bằng chứng và chính sách nào? Query phải ngăn sai tenant ra sao?
9. **Rekey:** so `O005 C400` và `O006 C401`. Tại sao cả hai trỏ đến P40 nhưng không thể thay hai mã cho nhau ở mọi thời điểm?
10. **Sự kiện muộn:** giả sử một order phát sinh ngày 09/12 dưới C400 nhưng được ingest ngày 11/12. Chọn alias theo thời gian nào? Vì sao?
11. **Bản ghi ngoài hiệu lực:** thêm một order có `occurred_at=2026-12-10 03:00+00` nhưng `original_external_key=C400`; kiểm tra temporal reference trả gì?
12. **Java gate:** chạy ba trường hợp hard delete P30, merge P20 và rekey P40; giải thích sự khác nhau giữa PASS_PREFLIGHT và PASS_POSTCHECK.
13. **Quản trị:** liệt kê metadata bắt buộc để hoàn nguyên một quyết định merge đã phát tới các consumer.
14. **Chất lượng sáu chiều:** cho mỗi chiều, nêu một kiểm tra phù hợp khi thực hiện merge identity hoặc rekey.
15. **Incident response:** giả định sau merge, tổng tiền tăng 500.000 VND trong khi số đơn vẫn 8. Nêu cách tìm JOIN fanout, double count hoặc thay amount sai.
16. **Partial publish:** một dashboard chỉ muốn báo cáo P10/P20 sau merge nhưng customer service chưa áp dụng mapping mới. Có nên công bố không? Đề xuất gate và cảnh báo cho consumer.
17. **Production readiness:** lập checklist trước khi chạy thay đổi trên hệ nhiều service: snapshot, owner, approvals, test, rollback, outbox, CDC offsets và postcheck.

### Đáp án kiểm tra nhanh

- Fixture có **5 identity**, **6 alias assignments**, **8 orders**, **4 payments**, **4 support cases** và tổng tiền orders **3.600.000 VND**.
- Hard delete P30 ảnh hưởng **1 alias, 1 order O004 (400.000 VND), 1 payment T003 và 1 case K002 đang OPEN**; gate **BLOCK**.
- P20 có **2 orders** trị giá **500.000 VND**, P10 có **2 orders** trị giá **900.000 VND**. Sau merge được duyệt, nhóm P10 có **4 orders / 1.400.000 VND**; raw orders không bị sửa.
- Rekey P40 liên quan **2 alias lịch sử**, **2 orders O005/O006**, tổng **1.100.000 VND**, **1 payment** và **1 case CLOSED**; cả hai order vẫn nối về P40 đúng mốc.
- Báo cáo hợp nhất tại hai checkpoint có **8 orders, 0 fanout, 3.600.000 VND**. Một kiểm tra sau thay đổi phải giữ các bất biến này trừ khi có **expected delta đã được phê duyệt**.
- `ON DELETE RESTRICT` giúp ngăn xóa cha khi có FK phụ thuộc. `ON DELETE CASCADE` không được bật chỉ để qua lỗi FK.
- `C400` hết hiệu lực từ **10/12 00:00 UTC**; sự kiện 10/12 03:00 dùng C400 không có alias còn hiệu lực theo contract mẫu. Với event lịch sử đến muộn, chọn alias theo **thời gian nghiệp vụ** đáng tin, không theo ingest.
- Java minh họa `HARD_DELETE P30 → BLOCK`, `MERGE P20 → PASS_PREFLIGHT` khi tất cả bằng chứng đủ, `REKEY P40 → HOLD` khi consumer chưa sẵn sàng. Đây **không** phải bằng chứng migration đã thực hiện.

## Ghi nhớ

**Xóa, gộp và đổi khóa đối tượng là thay đổi quan hệ dữ liệu, không chỉ thay đổi giá trị một cột.** Trước khi làm, xác định đúng **grain, namespace, nguồn thẩm quyền, lịch sử hiệu lực, phụ thuộc trực tiếp/gián tiếp và bất biến cần bảo toàn**. Đo phạm vi ảnh hưởng bằng SQL, giữ **identity và alias lịch sử**, tránh cascade/merge/rekey thiếu chứng cứ, phân biệt **PASS_PREFLIGHT với PASS_POSTCHECK**, và chỉ công bố khi toàn vẹn liên kết cùng các quality gate của DATA_QUALITY đã được xác nhận.
