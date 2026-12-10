# Khảo sát quan hệ liên bảng và bản ghi không có đối tượng tham chiếu

## Mục tiêu học tập

Trong chương **Khảo sát dữ liệu** của dịch vụ **DATA_QUALITY**, data profiling phải đánh giá cả **mối quan hệ giữa các bảng**, không chỉ đếm NULL, kiểu dữ liệu và phân phối giá trị của từng cột. Một khóa ngoại có giá trị không bảo đảm nó tìm được bản ghi cha; một phép JOIN trả được một hàng cũng chưa chứng minh tham chiếu đúng **tenant, thời điểm hiệu lực, trạng thái nghiệp vụ và mức hoàn tất của nguồn đối chiếu**. Ngược lại, việc chưa thấy bản ghi cha tại một thời điểm chưa đủ để kết luận nguồn sai nếu tham chiếu đang nạp trễ hoặc snapshot chưa được xác nhận hoàn tất.

Bài thực hành tự chứa này cho phép người học khảo sát hai tuyến quan hệ:

- **Đơn hàng → lịch sử khách hàng (SCD Type 2):** phân loại thiếu khóa, không có tham chiếu, sai tenant, chưa hiệu lực, hết hiệu lực, lỗ hổng lịch sử, chồng lấn phiên bản, khách hàng ngừng hoạt động và nguồn tham chiếu chưa FINAL.
- **Dòng hàng → đơn hàng → danh mục sản phẩm:** phân biệt thiếu khóa đơn hàng, không thấy đơn hàng, tenant không khớp, thiếu khóa sản phẩm, sai tenant sản phẩm, sản phẩm INACTIVE và reference chưa FINAL.

Đến cuối bài, người học có thể:

1. Phân biệt bản ghi con, bản ghi cha, khóa kỹ thuật, khóa nghiệp vụ, khóa ghép tenant và grain dữ liệu.
2. Thực hiện **anti-join** bằng `NOT EXISTS` hoặc `LEFT JOIN … IS NULL` mà không nhầm NULL khóa với orphan có đủ bằng chứng.
3. Kiểm **số lượng matches** trước khi nối bảng, nhận diện fan-out khi lịch sử SCD2 chồng lấn.
4. Thiết kế khoảng hiệu lực dạng **[valid_from, valid_to)** và JOIN theo as-of business time.
5. Đánh giá tính **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời** bằng nhiều nguồn, không chỉ kiểm có/không có khóa ngoại.
6. Dùng snapshot finality để phân biệt **NO_REFERENCE** đã xác minh và **UNKNOWN_REFERENCE_NOT_FINAL**.
7. Khảo sát mối quan hệ trên **36 đơn hàng, 50 dòng hàng, 16 phiên bản khách hàng, 8 sản phẩm, 4 trạng thái snapshot**.
8. Viết các truy vấn PostgreSQL kiểm profiling, reconciliation, cardinality, orphan, reference timing, tenant isolation và ảnh hưởng tiền theo đúng grain.
9. Cài đặt một validator Java 17 trong bộ nhớ, tính cùng trạng thái và đối chiếu với SQL/golden cases.
10. Phân biệt **MATCH_ACTIVE tại một quan hệ** với bản ghi đủ điều kiện xuất bản ở **tất cả** các quan hệ bắt buộc.
11. Chẩn đoán false orphan do CDC lag, SCD2 incorrect as-of, nguồn thiếu partition, join sai namespace hoặc reference PENDING.
12. Lập runbook ưu tiên điều tra, định nghĩa owner, SLI/SLO, kiểm tra ngoại lệ, replay và quyết định điều trị có phê duyệt.

## 1. Khảo sát liên bảng: từ giá trị đơn lẻ đến tính toàn vẹn quan hệ

### 1.1. Vì sao kiểm tra từng cột không đủ?

Ví dụ một đơn hàng có các giá trị:

~~~json
{
  "order_id": "O011",
  "tenant_id": "T1",
  "customer_id": "C009",
  "business_day": 12,
  "customer_snapshot": "C_FIN"
}
~~~

Các phép kiểm một cột có thể trả PASS: `order_id` khác NULL, `tenant_id` đúng kiểu, `customer_id` có cú pháp hợp lệ, `business_day` là số nguyên. Nhưng khách hàng `C009` chỉ tồn tại trong **tenant T2**, vì thế đơn hàng của **T1 không có tham chiếu hợp lệ**. Nối theo customer_id đơn lẻ sẽ **nối nhầm tenant** và gây rủi ro rò rỉ thông tin hoặc attribution sai.

Một ví dụ khác: O009 dùng `T1/C006` tại ngày25, nhưng có **hai phiên bản khách hàng** cùng hiệu lực ngày25. Một JOIN đơn giản có thể nhân O009 thành2 hàng, khiến số đơn và tổng tiền tăng sai.

### 1.2. Phân biệt các dạng tham chiếu

| Trạng thái | Ý nghĩa |
|---|---|
| `MISSING_CUSTOMER_KEY` | Chính FK của đơn hàng là NULL |
| `UNKNOWN_REFERENCE_NOT_FINAL` | Snapshot khách hàng chưa hoàn tất |
| `NO_REFERENCE` | Snapshot FINAL, khóa không thấy ở bất kỳ tenant nào |
| `WRONG_TENANT` | Thấy khóa ở tenant khác, nhưng không thấy trong tenant của đơn |
| `NOT_YET_EFFECTIVE` | Có bản ghi cùng tenant nhưng ngày hiệu lực nằm sau order day |
| `EXPIRED_REFERENCE` | Chỉ có phiên bản kết thúc trước hoặc đúng order day |
| `TEMPORAL_GAP` | Có phiên bản trước và sau nhưng không phiên bản nào bao phủ as-of day |
| `AMBIGUOUS_EFFECTIVE` | Có nhiều hơn một bản ghi cùng tenant, cùng customer, cùng hiệu lực |
| `MATCH_INACTIVE` | Đúng một phiên bản hiệu lực nhưng trạng thái INACTIVE |
| `MATCH_ACTIVE` | Đúng một phiên bản hiệu lực và trạng thái ACTIVE |

**MISSING_KEY**, **NO_REFERENCE** và **UNKNOWN_NOT_FINAL** là ba nguyên nhân khác nhau. Không dùng một cột `orphan=true/false` để xóa dấu vết nguyên nhân.

### 1.3. Quan hệ được xác minh ở đâu?

Một mối quan hệ cần xác định đủ **subject, predicate, object, thời điểm, phạm vi và nguồn tin**:

- Subject: logical order O009 hoặc order line L049.
- Predicate: belongs_to_customer, contains_product, belongs_to_order.
- Object: customer version hoặc product trong đúng tenant.
- Identity: `(tenant_id,customer_id)`, `(tenant_id,product_id)`, hoặc order logical ID.
- Time: as-of business day và validity interval SCD2; không lấy processing-time làm as-of tùy tiện.
- Evidence: snapshot manifest/reference state, lineage, version, source partitions và cutoff.
- Cardinality: one-to-one, many-to-one hay history one-to-many; **không được tự chọn một trong nhiều matches** nếu contract yêu cầu đúng một.
- Action: bài này là **profiling**; chỉ đo, không tự động DELETE/cascade hoặc publish/quarantine khi chưa có nghiệp vụ xác nhận.

## 2. Các lỗi thường gặp của anti-join

### 2.1. NOT EXISTS, LEFT JOIN và NULL semantics

Khi một bảng con lưu `customer_id` NULL:

~~~sql
-- Phần minh họa: không chạy trước khi tạo fixture ở mục 5.
SELECT o.order_id
FROM dq_prof_orders AS o
WHERE o.customer_id IS NULL;
~~~

Đây là **missing foreign key**, không phải "đã lookup khách hàng nhưng không tìm thấy". Để đếm **không có bất kỳ bản ghi khách hàng** trong cùng tenant khi source đã FINAL:

~~~sql
SELECT o.order_id
FROM dq_prof_orders AS o
JOIN dq_prof_snapshots AS s
  ON s.snapshot_id=o.customer_snapshot_id
 AND s.entity_type='CUSTOMER'
WHERE o.customer_id IS NOT NULL
  AND s.snapshot_state='FINAL'
  AND NOT EXISTS (
    SELECT 1
    FROM dq_prof_customer_history AS c
    WHERE c.tenant_id=o.tenant_id
      AND c.customer_id=o.customer_id
  )
ORDER BY o.order_id;
~~~

Đoạn này kiểm **không có cùng-tenant key ở mọi thời điểm**, không kiểm current-effective relationship. Nó trả cả trường hợp **WRONG_TENANT** lẫn **NO_REFERENCE**, nên cần bước phân loại tiếp theo. Nếu thiếu điều kiện tenant trong NOT EXISTS thì O011 có thể bị đánh nhầm là có tham chiếu hợp lệ.

### 2.2. Bẫy NOT IN khi phía tham chiếu có NULL

~~~sql
-- Không khuyến khích trong profiling với cột reference có NULL:
-- WHERE customer_id NOT IN (SELECT customer_id FROM ...)

-- Ưu tiên NOT EXISTS + điều kiện tenant/identity đã tường minh:
SELECT o.order_id
FROM dq_prof_orders AS o
WHERE o.customer_id IS NOT NULL
  AND NOT EXISTS (
    SELECT 1 FROM dq_prof_customer_history AS c
    WHERE c.tenant_id=o.tenant_id
      AND c.customer_id=o.customer_id
  );
~~~

`NOT IN` có thể trả UNKNOWN khi subquery chứa NULL, làm biến mất orphan khỏi kết quả. Trong fixture customer_history khóa khách hàng NOT NULL vì PRIMARY KEY, nhưng thiết kế truy vấn an toàn vẫn phải biết rủi ro của dữ liệu staging chưa chuẩn.

### 2.3. Sai mẫu số do INNER JOIN

Nếu chỉ khảo sát các rows sau:

~~~sql
SELECT o.order_id,c.customer_version
FROM dq_prof_orders AS o
JOIN dq_prof_customer_history AS c
  ON c.tenant_id=o.tenant_id
 AND c.customer_id=o.customer_id;
~~~

- Mọi order không có matching customer key sẽ **biến mất**.
- O009 và O022 có thể xuất hiện **nhiều lần** do C006 overlap.
- Một order có customer key nhưng không hợp thời gian vẫn có thể được nối nếu không có as-of.
- Kết quả này **không thể** là denominator nguồn, không đủ làm báo cáo quality.

Nguyên tắc: giữ raw/source count từ phía con; tính số reference matches bằng aggregation hoặc LATERAL, rồi **trả đúng một outcome trên mỗi bản ghi con**.

## 3. Hợp đồng bài thực hành và định nghĩa grain

### 3.1. Năm thực thể trong bộ fixture

| Thực thể | Grain | Số bản ghi |
|---|---|---:|
| `dq_prof_customer_history` | (tenant, customer, version) | **16 phiên bản** |
| `dq_prof_products` | (tenant, product) | **8 sản phẩm** |
| `dq_prof_orders` | Một logical order ID | **36 đơn hàng** |
| `dq_prof_order_lines` | Một logical line ID | **50 dòng hàng** |
| `dq_prof_snapshots` | Một entity-type snapshot | **4 trạng thái snapshot** |

Ngoài ra có manifest ba batches: B01/WEB12, B02/POS12, B03/PARTNER12 đơn hàng. Trong fixture, source input rows là bất biến; không sửa/loại O009 hoặc L049 khi xác định lỗi quan hệ. **Tất cả dữ liệu là giả lập**, không phải PII hoặc dữ liệu giao dịch thật.

### 3.2. Hai dạng tham chiếu thời gian

**Customer SCD2:** một version hiệu lực khi:

\[
valid\_from \leq business\_day < valid\_to
\]

Nếu `valid_to=NULL`, coi là không có ngày kết thúc. Cận dưới **bao gồm**, cận trên **không bao gồm**. Ví dụ:
- T1/C001 phiên bản v1 [0,20) và v2 [20,+∞): ngày20 thuộc **v2**, không trùng.
- T1/C006 v1 [0,30), v2 [20,+∞): từ20 đến trước30 **chồng lấn**, không thể lấy một row tùy tiện.
- T1/C012 v1 [0,10), v2 [20,+∞): từ10 đến trước20 là **khoảng trống**.

**Product catalog:** hiện chỉ có một row cho mỗi tenant/product và ACTIVE/INACTIVE, **không có SCD2**. Product lookup chỉ được kết luận khi snapshot sản phẩm FINAL và line thực sự liên kết tới một order đúng tenant.

### 3.3. Thứ tự ưu tiên phân loại

**Order → customer:**

1. `customer_id IS NULL` → MISSING_CUSTOMER_KEY.
2. Snapshot chưa FINAL → UNKNOWN_REFERENCE_NOT_FINAL.
3. Số phiên bản same-tenant có hiệu lực >1 → AMBIGUOUS_EFFECTIVE.
4. Đúng một version hiệu lực → MATCH_ACTIVE hoặc MATCH_INACTIVE.
5. Không có version same-tenant → WRONG_TENANT nếu ID có ở tenant khác, ngược lại NO_REFERENCE.
6. Có version same-tenant nhưng không version nào hiệu lực → TEMPORAL_GAP / NOT_YET_EFFECTIVE / EXPIRED_REFERENCE.

**Line → order → product:**

1. `order_id IS NULL` → MISSING_ORDER_KEY.
2. Không có order ID ở bảng orders → NO_ORDER.
3. `line.tenant_id != order.tenant_id` → TENANT_ORDER_MISMATCH.
4. `product_id IS NULL` → MISSING_PRODUCT_KEY.
5. Product snapshot chưa FINAL → UNKNOWN_PRODUCT_NOT_FINAL.
6. Exact (tenant,product) tìm thấy → PRODUCT_ACTIVE hoặc PRODUCT_INACTIVE.
7. Không exact nhưng product ID ở tenant khác → PRODUCT_WRONG_TENANT.
8. Không thấy ở bất kỳ tenant nào → NO_PRODUCT.

Thứ tự trên đảm bảo **một trạng thái nguyên nhân chính** cho mỗi record. Hệ thống thật vẫn nên lưu thêm evidence/secondary flags để một record có nhiều lỗi không bị mất thông tin.

## 4. Dữ liệu mẫu: lỗi có chủ đích và đầu ra kỳ vọng

### 4.1. Các tình huống quan trọng

| Case | Kiểm chứng |
|---|---|
| O001 và O002 | C001 chuyển phiên bản đúng ở ngày20; không fan-out |
| O004/O021 | Khách hàng C003 effective nhưng INACTIVE |
| O005/O035 | C004 có version nhưng chưa đến valid_from |
| O007 | C005 hết hiệu lực trước as-of order |
| O009/O022 | C006 có hai versions cùng effective |
| O011 | T1/C009 chỉ tồn tại ở T2: wrong tenant |
| O012/O024/O031 | Không có same/cross-tenant customer key |
| O013/O019/O032 | Missing customer ID; O019 còn snapshot pending |
| O014 | C012 có version trước/sau nhưng thiếu đúng ngày15 |
| O017/O018/O033/O034 | Reference pending, không kết luận orphan |
| L045/L050 | Order ID không có trong bảng orders |
| L046 | Line thiếu order_id |
| L049 | Order O025 thuộc T2 nhưng line ghi T1 |
| L003/L026/L036/L038/L048 | Product INACTIVE |
| L006/L031/L040 | Không có sản phẩm trong bất kỳ tenant |
| L009/L029/L039/L043 | Có product ID ở tenant khác |
| L014/L042 | Product ID NULL |
| L033/L034/L047 | Product snapshot PENDING |

### 4.2. Bảng nguồn đơn hàng (36 hàng)

| Order | Batch | Tenant | Customer | Day | Snapshot | Amount VND |
|---|---|---|---|---:|---|---:|
| O001 | B01 | T1 | C001 | 5 | C_FIN | 101,000 |
| O002 | B01 | T1 | C001 | 25 | C_FIN | 102,000 |
| O003 | B01 | T1 | C002 | 8 | C_FIN | 103,000 |
| O004 | B01 | T1 | C003 | 8 | C_FIN | 104,000 |
| O005 | B01 | T1 | C004 | 5 | C_FIN | 105,000 |
| O006 | B01 | T1 | C004 | 12 | C_FIN | 106,000 |
| O007 | B01 | T1 | C005 | 20 | C_FIN | 107,000 |
| O008 | B01 | T1 | C005 | 5 | C_FIN | 108,000 |
| O009 | B01 | T1 | C006 | 25 | C_FIN | 109,000 |
| O010 | B01 | T1 | C006 | 12 | C_FIN | 110,000 |
| O011 | B01 | T1 | C009 | 12 | C_FIN | 111,000 |
| O012 | B01 | T1 | C999 | 12 | C_FIN | 112,000 |
| O013 | B02 | T1 | — | 12 | C_FIN | 113,000 |
| O014 | B02 | T1 | C012 | 15 | C_FIN | 114,000 |
| O015 | B02 | T1 | C012 | 5 | C_FIN | 115,000 |
| O016 | B02 | T1 | C012 | 25 | C_FIN | 116,000 |
| O017 | B02 | T1 | C007 | 12 | C_WAIT | 117,000 |
| O018 | B02 | T1 | C010 | 12 | C_WAIT | 118,000 |
| O019 | B02 | T1 | — | 12 | C_WAIT | 119,000 |
| O020 | B02 | T1 | C002 | 12 | C_FIN | 120,000 |
| O021 | B02 | T1 | C003 | 12 | C_FIN | 121,000 |
| O022 | B02 | T1 | C006 | 20 | C_FIN | 122,000 |
| O023 | B02 | T1 | C008 | 12 | C_FIN | 123,000 |
| O024 | B02 | T1 | C888 | 12 | C_FIN | 124,000 |
| O025 | B03 | T2 | C009 | 12 | C_FIN | 125,000 |
| O026 | B03 | T2 | C010 | 12 | C_FIN | 126,000 |
| O027 | B03 | T2 | C011 | 12 | C_FIN | 127,000 |
| O028 | B03 | T2 | C002 | 12 | C_FIN | 128,000 |
| O029 | B03 | T2 | C001 | 12 | C_FIN | 129,000 |
| O030 | B03 | T2 | C006 | 12 | C_FIN | 130,000 |
| O031 | B03 | T2 | C777 | 12 | C_FIN | 131,000 |
| O032 | B03 | T2 | — | 12 | C_FIN | 132,000 |
| O033 | B03 | T2 | C009 | 12 | C_WAIT | 133,000 |
| O034 | B03 | T2 | C011 | 12 | C_WAIT | 134,000 |
| O035 | B03 | T1 | C004 | 7 | C_FIN | 135,000 |
| O036 | B03 | T1 | C005 | 8 | C_FIN | 136,000 |

**Lưu ý:** `as_of_day` là số ngày tính từ một mốc logic cố định của bài, không phải ngày giờ hiện tại. `order_amount_vnd` giả lập ở grain order, không được cộng trực tiếp với line amounts rồi kết luận chính xác vì dữ liệu cố ý không bảo đảm chúng reconciliation.

### 4.3. Bảng nguồn dòng hàng (50 hàng)

| Line | Order FK | Tenant | Product FK | Product snapshot | Qty | Unit VND |
|---|---|---|---|---|---:|---:|
| L001 | O001 | T1 | P001 | P_FIN | 1 | 5,250 |
| L002 | O002 | T1 | P001 | P_FIN | 1 | 5,500 |
| L003 | O003 | T1 | P003 | P_FIN | 2 | 5,750 |
| L004 | O004 | T1 | P001 | P_FIN | 1 | 6,000 |
| L005 | O005 | T1 | P001 | P_FIN | 1 | 6,250 |
| L006 | O006 | T1 | P999 | P_FIN | 2 | 6,500 |
| L007 | O007 | T1 | P001 | P_FIN | 1 | 6,750 |
| L008 | O008 | T1 | P001 | P_FIN | 1 | 7,000 |
| L009 | O009 | T1 | P006 | P_FIN | 2 | 7,250 |
| L010 | O010 | T1 | P001 | P_FIN | 1 | 7,500 |
| L011 | O011 | T1 | P001 | P_FIN | 1 | 7,750 |
| L012 | O012 | T1 | P001 | P_FIN | 2 | 8,000 |
| L013 | O013 | T1 | P001 | P_FIN | 1 | 8,250 |
| L014 | O014 | T1 | — | P_FIN | 1 | 8,500 |
| L015 | O015 | T1 | P001 | P_FIN | 2 | 8,750 |
| L016 | O016 | T1 | P001 | P_FIN | 1 | 9,000 |
| L017 | O017 | T1 | P001 | P_FIN | 1 | 9,250 |
| L018 | O018 | T1 | P001 | P_FIN | 2 | 9,500 |
| L019 | O019 | T1 | P001 | P_FIN | 1 | 9,750 |
| L020 | O020 | T1 | P001 | P_FIN | 1 | 10,000 |
| L021 | O021 | T1 | P001 | P_FIN | 2 | 10,250 |
| L022 | O022 | T1 | P001 | P_FIN | 1 | 10,500 |
| L023 | O023 | T1 | P001 | P_FIN | 1 | 10,750 |
| L024 | O024 | T1 | P001 | P_FIN | 2 | 11,000 |
| L025 | O025 | T2 | P006 | P_FIN | 1 | 11,250 |
| L026 | O026 | T2 | P007 | P_FIN | 1 | 11,500 |
| L027 | O027 | T2 | P006 | P_FIN | 2 | 11,750 |
| L028 | O028 | T2 | P006 | P_FIN | 1 | 12,000 |
| L029 | O029 | T2 | P005 | P_FIN | 1 | 12,250 |
| L030 | O030 | T2 | P006 | P_FIN | 2 | 12,500 |
| L031 | O031 | T2 | P888 | P_FIN | 1 | 12,750 |
| L032 | O032 | T2 | P006 | P_FIN | 1 | 13,000 |
| L033 | O033 | T2 | P001 | P_WAIT | 2 | 13,250 |
| L034 | O034 | T2 | P007 | P_WAIT | 1 | 13,500 |
| L035 | O035 | T1 | P001 | P_FIN | 1 | 13,750 |
| L036 | O036 | T1 | P003 | P_FIN | 2 | 14,000 |
| L037 | O001 | T1 | P002 | P_FIN | 1 | 14,250 |
| L038 | O004 | T1 | P003 | P_FIN | 1 | 14,500 |
| L039 | O005 | T1 | P006 | P_FIN | 2 | 14,750 |
| L040 | O012 | T1 | P999 | P_FIN | 1 | 15,000 |
| L041 | O025 | T2 | P001 | P_FIN | 1 | 15,250 |
| L042 | O027 | T2 | — | P_FIN | 2 | 15,500 |
| L043 | O030 | T2 | P005 | P_FIN | 1 | 15,750 |
| L044 | O036 | T1 | P001 | P_FIN | 1 | 16,000 |
| L045 | O999 | T1 | P001 | P_FIN | 2 | 16,250 |
| L046 | — | T1 | P001 | P_FIN | 1 | 16,500 |
| L047 | O013 | T1 | P003 | P_WAIT | 1 | 16,750 |
| L048 | O028 | T2 | P007 | P_FIN | 2 | 17,000 |
| L049 | O025 | T1 | P001 | P_FIN | 1 | 17,250 |
| L050 | O888 | T2 | P001 | P_FIN | 1 | 17,500 |

Chỉ có `line_id` là khóa kỹ thuật unique của bảng dòng hàng. `order_id` có thể trùng vì một order chứa nhiều lines; **đó là quan hệ một-nhiều hợp lệ**, không phải duplicate order. Ngược lại, nếu join một line với nhiều product versions (không được mô hình trong fixture) thì đó là fan-out cần điều tra.

### 4.4. Golden totals theo một trạng thái chính trên mỗi record

**Order → customer (36):**

| Status | Số order | Ý nghĩa |
|---|---:|---|
| MATCH_ACTIVE | **14** | Đúng một reference effective ACTIVE |
| MATCH_INACTIVE | **3** | Tham chiếu tồn tại nhưng INACTIVE |
| NOT_YET_EFFECTIVE | **2** | Version chưa có hiệu lực tại order day |
| EXPIRED_REFERENCE | **1** | Chỉ có versions hết hiệu lực |
| TEMPORAL_GAP | **1** | Khoảng trống giữa versions |
| AMBIGUOUS_EFFECTIVE | **2** | Chồng lấn versions |
| WRONG_TENANT | **3** | Reference ID chỉ có ở tenant khác |
| NO_REFERENCE | **3** | Không có ở bất kỳ tenant |
| MISSING_CUSTOMER_KEY | **3** | Foreign key NULL |
| UNKNOWN_REFERENCE_NOT_FINAL | **4** | Reference snapshot PENDING |
| **Tổng** | **36** | Không mất order |

**Line → order → product (50):**

| Status | Số line |
|---|---:|
| PRODUCT_ACTIVE | **29** |
| PRODUCT_INACTIVE | **5** |
| NO_PRODUCT | **3** |
| PRODUCT_WRONG_TENANT | **4** |
| MISSING_PRODUCT_KEY | **2** |
| UNKNOWN_PRODUCT_NOT_FINAL | **3** |
| NO_ORDER | **2** |
| MISSING_ORDER_KEY | **1** |
| TENANT_ORDER_MISMATCH | **1** |
| **Tổng** | **50** |

**Mẫu số quan trọng:** 36 order source; **4 UNKNOWN**, nên chỉ32 order có thể phân loại tại cutoff, trong đó14 MATCH_ACTIVE. Với lines, **46/50** pass quan hệ order+tenant (50 trừ1 missing order key,2 no order,1 tenant mismatch). Trong 46 lines đó,2 missing product key và3 PENDING; **41** có product key và reference FINAL để đánh giá, gồm29 ACTIVE,5 INACTIVE,4 WRONG_TENANT,3 NO_PRODUCT. Không gộp UNKNOWN với PASS hoặc cố chia 29/50 rồi gọi “tỷ lệ sản phẩm tham chiếu chính xác” mà không ghi rõ denominator.

## 5. PostgreSQL 14+: tạo toàn bộ bảng thực hành

### 5.1. Bốn loại reference snapshot

~~~sql
CREATE TEMP TABLE dq_prof_snapshots (
    snapshot_id TEXT PRIMARY KEY,
    entity_type TEXT NOT NULL,
    snapshot_state TEXT NOT NULL
        CHECK(snapshot_state IN ('FINAL','PENDING'))
);
INSERT INTO dq_prof_snapshots VALUES
 ('C_FIN','CUSTOMER','FINAL'),
 ('C_WAIT','CUSTOMER','PENDING'),
 ('P_FIN','PRODUCT','FINAL'),
 ('P_WAIT','PRODUCT','PENDING');

CREATE TEMP TABLE dq_prof_manifest (
    batch_id TEXT PRIMARY KEY,
    source_system TEXT NOT NULL,
    expected_orders INTEGER NOT NULL CHECK(expected_orders>0)
);
INSERT INTO dq_prof_manifest VALUES
 ('B01','WEB',12),
 ('B02','POS',12),
 ('B03','PARTNER',12);
~~~

Cờ FINAL/PENDING trong fixture là **evidence được giả định có thẩm quyền**. Trong hệ thống thật, snapshot status phải do owner của catalog/CDC manifest cấp, có version, cutoff, accepted partitions và thời điểm hoàn tất; **không tin cờ FINAL do chính producer order gửi**.

### 5.2. Lịch sử khách hàng (16 versions) và sản phẩm (8 rows)

~~~sql
CREATE TEMP TABLE dq_prof_customer_history (
    tenant_id TEXT NOT NULL,
    customer_id TEXT NOT NULL,
    customer_version TEXT NOT NULL,
    valid_from_day INTEGER NOT NULL,
    valid_to_day INTEGER,
    lifecycle TEXT NOT NULL
       CHECK(lifecycle IN ('ACTIVE','INACTIVE')),
    PRIMARY KEY(tenant_id,customer_id,customer_version),
    CHECK(valid_to_day IS NULL OR valid_to_day>valid_from_day)
);
INSERT INTO dq_prof_customer_history VALUES
  ('T1', 'C001', 'v1', 0, 20, 'ACTIVE'),
  ('T1', 'C001', 'v2', 20, NULL, 'ACTIVE'),
  ('T1', 'C002', 'v1', 0, NULL, 'ACTIVE'),
  ('T1', 'C003', 'v1', 0, NULL, 'INACTIVE'),
  ('T1', 'C004', 'v1', 10, NULL, 'ACTIVE'),
  ('T1', 'C005', 'v1', 0, 10, 'ACTIVE'),
  ('T1', 'C006', 'v1', 0, 30, 'ACTIVE'),
  ('T1', 'C006', 'v2', 20, NULL, 'ACTIVE'),
  ('T1', 'C007', 'v1', 0, NULL, 'ACTIVE'),
  ('T1', 'C008', 'v1', 0, NULL, 'ACTIVE'),
  ('T2', 'C002', 'v1', 0, NULL, 'ACTIVE'),
  ('T2', 'C009', 'v1', 0, NULL, 'ACTIVE'),
  ('T2', 'C010', 'v1', 0, NULL, 'INACTIVE'),
  ('T2', 'C011', 'v1', 0, NULL, 'ACTIVE'),
  ('T1', 'C012', 'v1', 0, 10, 'ACTIVE'),
  ('T1', 'C012', 'v2', 20, NULL, 'ACTIVE');

CREATE TEMP TABLE dq_prof_products (
    tenant_id TEXT NOT NULL,
    product_id TEXT NOT NULL,
    product_status TEXT NOT NULL
      CHECK(product_status IN ('ACTIVE','INACTIVE')),
    PRIMARY KEY(tenant_id,product_id)
);
INSERT INTO dq_prof_products VALUES
  ('T1', 'P001', 'ACTIVE'),
  ('T1', 'P002', 'ACTIVE'),
  ('T1', 'P003', 'INACTIVE'),
  ('T1', 'P004', 'ACTIVE'),
  ('T1', 'P005', 'ACTIVE'),
  ('T2', 'P001', 'ACTIVE'),
  ('T2', 'P006', 'ACTIVE'),
  ('T2', 'P007', 'INACTIVE');
~~~

T1/C006 có overlap; T1/C012 có temporal gap. Chúng được **cố tình giữ trong fixture** để người học phát hiện, không tạo exclusion constraint ngăn dữ liệu lỗi được nạp. Production có thể bổ sung range-exclusion constraint sau khi chuẩn hóa và quyết định business ownership.

### 5.3. Đơn hàng và dòng hàng, chưa bật FOREIGN KEY constraint

~~~sql
CREATE TEMP TABLE dq_prof_orders (
    order_id TEXT PRIMARY KEY,
    batch_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    customer_id TEXT,
    as_of_day INTEGER NOT NULL,
    customer_snapshot_id TEXT NOT NULL,
    order_amount_vnd NUMERIC(14,0) NOT NULL
);
INSERT INTO dq_prof_orders VALUES
  ('O001', 'B01', 'WEB', 'T1', 'C001', 5, 'C_FIN', 101000),
  ('O002', 'B01', 'WEB', 'T1', 'C001', 25, 'C_FIN', 102000),
  ('O003', 'B01', 'WEB', 'T1', 'C002', 8, 'C_FIN', 103000),
  ('O004', 'B01', 'WEB', 'T1', 'C003', 8, 'C_FIN', 104000),
  ('O005', 'B01', 'WEB', 'T1', 'C004', 5, 'C_FIN', 105000),
  ('O006', 'B01', 'WEB', 'T1', 'C004', 12, 'C_FIN', 106000),
  ('O007', 'B01', 'WEB', 'T1', 'C005', 20, 'C_FIN', 107000),
  ('O008', 'B01', 'WEB', 'T1', 'C005', 5, 'C_FIN', 108000),
  ('O009', 'B01', 'WEB', 'T1', 'C006', 25, 'C_FIN', 109000),
  ('O010', 'B01', 'WEB', 'T1', 'C006', 12, 'C_FIN', 110000),
  ('O011', 'B01', 'WEB', 'T1', 'C009', 12, 'C_FIN', 111000),
  ('O012', 'B01', 'WEB', 'T1', 'C999', 12, 'C_FIN', 112000),
  ('O013', 'B02', 'POS', 'T1', NULL, 12, 'C_FIN', 113000),
  ('O014', 'B02', 'POS', 'T1', 'C012', 15, 'C_FIN', 114000),
  ('O015', 'B02', 'POS', 'T1', 'C012', 5, 'C_FIN', 115000),
  ('O016', 'B02', 'POS', 'T1', 'C012', 25, 'C_FIN', 116000),
  ('O017', 'B02', 'POS', 'T1', 'C007', 12, 'C_WAIT', 117000),
  ('O018', 'B02', 'POS', 'T1', 'C010', 12, 'C_WAIT', 118000),
  ('O019', 'B02', 'POS', 'T1', NULL, 12, 'C_WAIT', 119000),
  ('O020', 'B02', 'POS', 'T1', 'C002', 12, 'C_FIN', 120000),
  ('O021', 'B02', 'POS', 'T1', 'C003', 12, 'C_FIN', 121000),
  ('O022', 'B02', 'POS', 'T1', 'C006', 20, 'C_FIN', 122000),
  ('O023', 'B02', 'POS', 'T1', 'C008', 12, 'C_FIN', 123000),
  ('O024', 'B02', 'POS', 'T1', 'C888', 12, 'C_FIN', 124000),
  ('O025', 'B03', 'PARTNER', 'T2', 'C009', 12, 'C_FIN', 125000),
  ('O026', 'B03', 'PARTNER', 'T2', 'C010', 12, 'C_FIN', 126000),
  ('O027', 'B03', 'PARTNER', 'T2', 'C011', 12, 'C_FIN', 127000),
  ('O028', 'B03', 'PARTNER', 'T2', 'C002', 12, 'C_FIN', 128000),
  ('O029', 'B03', 'PARTNER', 'T2', 'C001', 12, 'C_FIN', 129000),
  ('O030', 'B03', 'PARTNER', 'T2', 'C006', 12, 'C_FIN', 130000),
  ('O031', 'B03', 'PARTNER', 'T2', 'C777', 12, 'C_FIN', 131000),
  ('O032', 'B03', 'PARTNER', 'T2', NULL, 12, 'C_FIN', 132000),
  ('O033', 'B03', 'PARTNER', 'T2', 'C009', 12, 'C_WAIT', 133000),
  ('O034', 'B03', 'PARTNER', 'T2', 'C011', 12, 'C_WAIT', 134000),
  ('O035', 'B03', 'PARTNER', 'T1', 'C004', 7, 'C_FIN', 135000),
  ('O036', 'B03', 'PARTNER', 'T1', 'C005', 8, 'C_FIN', 136000);

CREATE TEMP TABLE dq_prof_order_lines (
    line_id TEXT PRIMARY KEY,
    order_id TEXT,
    tenant_id TEXT NOT NULL,
    product_id TEXT,
    product_snapshot_id TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK(quantity>0),
    unit_price_vnd NUMERIC(14,0) NOT NULL
       CHECK(unit_price_vnd>=0)
);
INSERT INTO dq_prof_order_lines VALUES
  ('L001', 'O001', 'T1', 'P001', 'P_FIN', 1, 5250),
  ('L002', 'O002', 'T1', 'P001', 'P_FIN', 1, 5500),
  ('L003', 'O003', 'T1', 'P003', 'P_FIN', 2, 5750),
  ('L004', 'O004', 'T1', 'P001', 'P_FIN', 1, 6000),
  ('L005', 'O005', 'T1', 'P001', 'P_FIN', 1, 6250),
  ('L006', 'O006', 'T1', 'P999', 'P_FIN', 2, 6500),
  ('L007', 'O007', 'T1', 'P001', 'P_FIN', 1, 6750),
  ('L008', 'O008', 'T1', 'P001', 'P_FIN', 1, 7000),
  ('L009', 'O009', 'T1', 'P006', 'P_FIN', 2, 7250),
  ('L010', 'O010', 'T1', 'P001', 'P_FIN', 1, 7500),
  ('L011', 'O011', 'T1', 'P001', 'P_FIN', 1, 7750),
  ('L012', 'O012', 'T1', 'P001', 'P_FIN', 2, 8000),
  ('L013', 'O013', 'T1', 'P001', 'P_FIN', 1, 8250),
  ('L014', 'O014', 'T1', NULL, 'P_FIN', 1, 8500),
  ('L015', 'O015', 'T1', 'P001', 'P_FIN', 2, 8750),
  ('L016', 'O016', 'T1', 'P001', 'P_FIN', 1, 9000),
  ('L017', 'O017', 'T1', 'P001', 'P_FIN', 1, 9250),
  ('L018', 'O018', 'T1', 'P001', 'P_FIN', 2, 9500),
  ('L019', 'O019', 'T1', 'P001', 'P_FIN', 1, 9750),
  ('L020', 'O020', 'T1', 'P001', 'P_FIN', 1, 10000),
  ('L021', 'O021', 'T1', 'P001', 'P_FIN', 2, 10250),
  ('L022', 'O022', 'T1', 'P001', 'P_FIN', 1, 10500),
  ('L023', 'O023', 'T1', 'P001', 'P_FIN', 1, 10750),
  ('L024', 'O024', 'T1', 'P001', 'P_FIN', 2, 11000),
  ('L025', 'O025', 'T2', 'P006', 'P_FIN', 1, 11250),
  ('L026', 'O026', 'T2', 'P007', 'P_FIN', 1, 11500),
  ('L027', 'O027', 'T2', 'P006', 'P_FIN', 2, 11750),
  ('L028', 'O028', 'T2', 'P006', 'P_FIN', 1, 12000),
  ('L029', 'O029', 'T2', 'P005', 'P_FIN', 1, 12250),
  ('L030', 'O030', 'T2', 'P006', 'P_FIN', 2, 12500),
  ('L031', 'O031', 'T2', 'P888', 'P_FIN', 1, 12750),
  ('L032', 'O032', 'T2', 'P006', 'P_FIN', 1, 13000),
  ('L033', 'O033', 'T2', 'P001', 'P_WAIT', 2, 13250),
  ('L034', 'O034', 'T2', 'P007', 'P_WAIT', 1, 13500),
  ('L035', 'O035', 'T1', 'P001', 'P_FIN', 1, 13750),
  ('L036', 'O036', 'T1', 'P003', 'P_FIN', 2, 14000),
  ('L037', 'O001', 'T1', 'P002', 'P_FIN', 1, 14250),
  ('L038', 'O004', 'T1', 'P003', 'P_FIN', 1, 14500),
  ('L039', 'O005', 'T1', 'P006', 'P_FIN', 2, 14750),
  ('L040', 'O012', 'T1', 'P999', 'P_FIN', 1, 15000),
  ('L041', 'O025', 'T2', 'P001', 'P_FIN', 1, 15250),
  ('L042', 'O027', 'T2', NULL, 'P_FIN', 2, 15500),
  ('L043', 'O030', 'T2', 'P005', 'P_FIN', 1, 15750),
  ('L044', 'O036', 'T1', 'P001', 'P_FIN', 1, 16000),
  ('L045', 'O999', 'T1', 'P001', 'P_FIN', 2, 16250),
  ('L046', NULL, 'T1', 'P001', 'P_FIN', 1, 16500),
  ('L047', 'O013', 'T1', 'P003', 'P_WAIT', 1, 16750),
  ('L048', 'O028', 'T2', 'P007', 'P_FIN', 2, 17000),
  ('L049', 'O025', 'T1', 'P001', 'P_FIN', 1, 17250),
  ('L050', 'O888', 'T2', 'P001', 'P_FIN', 1, 17500);
~~~

**Chủ ý không tạo FK** `dq_prof_order_lines.order_id REFERENCES dq_prof_orders` hoặc `orders.customer_id REFERENCES customer_history.customer_id`: các bản ghi orphan và SCD2 ambiguity cần **tồn tại trong raw profiling zone** để phân tích. Khi xây bảng phục vụ tiêu dùng, có thể áp kiểm soát hoặc reject theo policy được phê duyệt; không dùng việc database từ chối nhập để "che" tỷ lệ lỗi thực tế.

### 5.4. Bắt đầu bằng reconciliation thuần

~~~sql
SELECT 'customers_versions' AS object,COUNT(*) AS rows
FROM dq_prof_customer_history
UNION ALL
SELECT 'products',COUNT(*) FROM dq_prof_products
UNION ALL
SELECT 'orders',COUNT(*) FROM dq_prof_orders
UNION ALL
SELECT 'order_lines',COUNT(*) FROM dq_prof_order_lines
UNION ALL
SELECT 'snapshots',COUNT(*) FROM dq_prof_snapshots;
~~~

Kỳ vọng lần lượt **16, 8, 36, 50, 4 rows**. Nếu số lượng đầu vào khác expected thì dừng đối chiếu golden: không được xem tập chỉ còn những rows JOIN thành công là denominator source.

## 6. PostgreSQL: xác định quan hệ order → customer theo thời điểm

### 6.1. Đếm số phiên bản có hiệu lực, không JOIN nhân bản ghi

Bước đầu tạo **một hàng evidence trên mỗi order**. Hai truy vấn LATERAL dưới đây dùng aggregate, vì vậy mỗi order chỉ sinh một hàng kết quả ngay cả khi lịch sử khách hàng chứa nhiều phiên bản.

~~~sql
CREATE TEMP VIEW dq_prof_order_evidence AS
SELECT
    o.*,
    s.snapshot_state,
    c.same_tenant_versions,
    c.effective_versions,
    c.effective_active_versions,
    c.has_past_version,
    c.has_future_version,
    x.other_tenant_versions
FROM dq_prof_orders AS o
LEFT JOIN dq_prof_snapshots AS s
  ON s.snapshot_id=o.customer_snapshot_id
 AND s.entity_type='CUSTOMER'
LEFT JOIN LATERAL (
    SELECT
        COUNT(*) AS same_tenant_versions,
        COUNT(*) FILTER (
            WHERE h.valid_from_day<=o.as_of_day
              AND (
                h.valid_to_day IS NULL
                OR o.as_of_day<h.valid_to_day
              )
        ) AS effective_versions,
        COUNT(*) FILTER (
            WHERE h.valid_from_day<=o.as_of_day
              AND (
                h.valid_to_day IS NULL
                OR o.as_of_day<h.valid_to_day
              )
              AND h.lifecycle='ACTIVE'
        ) AS effective_active_versions,
        COALESCE(BOOL_OR(
          h.valid_to_day IS NOT NULL
          AND h.valid_to_day<=o.as_of_day
        ),FALSE) AS has_past_version,
        COALESCE(BOOL_OR(
          h.valid_from_day>o.as_of_day
        ),FALSE) AS has_future_version
    FROM dq_prof_customer_history AS h
    WHERE h.tenant_id=o.tenant_id
      AND h.customer_id=o.customer_id
) AS c ON TRUE
LEFT JOIN LATERAL (
    SELECT COUNT(*) AS other_tenant_versions
    FROM dq_prof_customer_history AS h
    WHERE h.customer_id=o.customer_id
      AND h.tenant_id<>o.tenant_id
) AS x ON TRUE;
~~~

**Chú ý:** Tính các evidence fields chưa đồng nghĩa quyết định vi phạm. Ví dụ O018 có thể không có same-tenant key, nhưng snapshot `C_WAIT` chưa FINAL nên trạng thái chính phải là **UNKNOWN_REFERENCE_NOT_FINAL**, không NO_REFERENCE. Cột `effective_versions` dùng cận trên **không bao gồm** để tránh double-match tại ngày chuyển phiên bản.

### 6.2. Bộ phân loại một trạng thái trên mỗi order

~~~sql
CREATE TEMP VIEW dq_prof_order_assessed AS
SELECT
    e.*,
    CASE
      WHEN e.customer_id IS NULL
        THEN 'MISSING_CUSTOMER_KEY'

      WHEN e.snapshot_state IS NULL
        THEN 'REFERENCE_SNAPSHOT_MISSING'

      WHEN e.snapshot_state<>'FINAL'
        THEN 'UNKNOWN_REFERENCE_NOT_FINAL'

      WHEN e.effective_versions>1
        THEN 'AMBIGUOUS_EFFECTIVE'

      WHEN e.effective_versions=1
        THEN CASE
          WHEN e.effective_active_versions=1
            THEN 'MATCH_ACTIVE'
          ELSE 'MATCH_INACTIVE'
        END

      WHEN e.same_tenant_versions=0
        THEN CASE
          WHEN e.other_tenant_versions>0
            THEN 'WRONG_TENANT'
          ELSE 'NO_REFERENCE'
        END

      WHEN e.has_past_version
       AND e.has_future_version
        THEN 'TEMPORAL_GAP'

      WHEN e.has_future_version
        THEN 'NOT_YET_EFFECTIVE'

      WHEN e.has_past_version
        THEN 'EXPIRED_REFERENCE'

      ELSE 'UNCLASSIFIED_TEMPORAL'
    END AS relationship_status
FROM dq_prof_order_evidence AS e;
~~~

Hai nhánh `REFERENCE_SNAPSHOT_MISSING` và `UNCLASSIFIED_TEMPORAL` là **phòng thủ cho dữ liệu ngoài fixture**; kết quả vàng hiện không phát sinh chúng. Ở production, nếu phát sinh phải coi là **control/data contract issue**, không tự map sang PASS.

### 6.3. So sánh count với đúng population

~~~sql
SELECT
    relationship_status,
    COUNT(*) AS order_rows,
    SUM(order_amount_vnd) AS order_amount_vnd
FROM dq_prof_order_assessed
GROUP BY relationship_status
ORDER BY relationship_status;

SELECT
    COUNT(*) AS assessed_rows,
    COUNT(DISTINCT order_id) AS distinct_order_ids,
    SUM(order_amount_vnd) AS source_order_amount
FROM dq_prof_order_assessed;
~~~

Kỳ vọng có **36 rows, 36 unique order IDs, 4.266.000 VND nguồn**. Bảng trạng thái đúng tổng 36 như mục4.4; `MATCH_ACTIVE=14`, `UNKNOWN_REFERENCE_NOT_FINAL=4`. Đây là số tiền **nguồn tại grain order**, chưa phải tổn thất hoặc amount phải chặn; cần business impact/severity và source authority mới phân loại.

### 6.4. Kiểm quyền áp dụng theo snapshot và khóa

~~~sql
SELECT
    COUNT(*) FILTER (
      WHERE customer_id IS NULL
    ) AS missing_customer_keys,
    COUNT(*) FILTER (
      WHERE customer_id IS NOT NULL
        AND snapshot_state='FINAL'
    ) AS finalized_nonnull_fk_rows,
    COUNT(*) FILTER (
      WHERE relationship_status='MATCH_ACTIVE'
    ) AS effective_active,
    COUNT(*) FILTER (
      WHERE relationship_status='UNKNOWN_REFERENCE_NOT_FINAL'
    ) AS pending_nonnull_fk
FROM dq_prof_order_assessed;
~~~

Kỳ vọng: **3 missing, 29 finalized nonnull FK, 14 active matches, 4 pending nonnull FK**. Trong nhóm **29** có đầy đủ khóa và reference FINAL, match-active share **14/29≈48,28%**. Báo **3 missing/36** và **4 pending/36** riêng; không đặt 14/29 thành "toàn hệ thống chỉ 48,28% đơn hàng hợp lệ", vì còn nguồn tiền, product rules và tình trạng khách hàng inactive theo business policy.

## 7. PostgreSQL: tìm tham chiếu không hợp lệ và thời điểm SCD2

### 7.1. Phân biệt anti-join nghiêm ngặt và anti-join theo thời điểm

**Không có key cùng tenant ở bất kỳ phiên bản nào (FINAL và nonnull FK):**

~~~sql
SELECT o.order_id,o.tenant_id,o.customer_id
FROM dq_prof_orders AS o
JOIN dq_prof_snapshots AS s
  ON s.snapshot_id=o.customer_snapshot_id
 AND s.entity_type='CUSTOMER'
WHERE o.customer_id IS NOT NULL
  AND s.snapshot_state='FINAL'
  AND NOT EXISTS (
      SELECT 1
      FROM dq_prof_customer_history AS h
      WHERE h.tenant_id=o.tenant_id
        AND h.customer_id=o.customer_id
  )
ORDER BY o.order_id;
~~~

Kỳ vọng **6 rows**: O011,O012,O024,O029,O030,O031. Trong đó **3 WRONG_TENANT** (O011,O029,O030) và **3 NO_REFERENCE** (O012,O024,O031). Vậy **anti-join 6 không có nghĩa 6 "không tồn tại bất cứ đâu"**.

**Không có phiên bản hiệu lực tại as-of day (FINAL và nonnull FK):**

~~~sql
SELECT o.order_id,o.tenant_id,o.customer_id,o.as_of_day
FROM dq_prof_orders AS o
JOIN dq_prof_snapshots AS s
  ON s.snapshot_id=o.customer_snapshot_id
 AND s.entity_type='CUSTOMER'
WHERE o.customer_id IS NOT NULL
  AND s.snapshot_state='FINAL'
  AND NOT EXISTS (
      SELECT 1
      FROM dq_prof_customer_history AS h
      WHERE h.tenant_id=o.tenant_id
        AND h.customer_id=o.customer_id
        AND h.valid_from_day<=o.as_of_day
        AND (
          h.valid_to_day IS NULL
          OR o.as_of_day<h.valid_to_day
        )
  )
ORDER BY o.order_id;
~~~

Kỳ vọng **10 rows**: 6 không có same-tenant key, cộng O005/O035 NOT_YET_EFFECTIVE, O007 EXPIRED_REFERENCE, O014 TEMPORAL_GAP. **MATCH_INACTIVE không nằm trong tập này** vì có phiên bản hiệu lực, dù có thể không đủ điều kiện nghiệp vụ.

### 7.2. Bẫy JOIN trả >1 dòng: O009 và O022

~~~sql
SELECT
    o.order_id,
    COUNT(h.customer_version) AS effective_matches
FROM dq_prof_orders AS o
JOIN dq_prof_snapshots AS s
  ON s.snapshot_id=o.customer_snapshot_id
 AND s.entity_type='CUSTOMER'
LEFT JOIN dq_prof_customer_history AS h
  ON h.tenant_id=o.tenant_id
 AND h.customer_id=o.customer_id
 AND h.valid_from_day<=o.as_of_day
 AND (
   h.valid_to_day IS NULL
   OR o.as_of_day<h.valid_to_day
 )
WHERE o.customer_id IS NOT NULL
  AND s.snapshot_state='FINAL'
GROUP BY o.order_id
HAVING COUNT(h.customer_version)>1
ORDER BY o.order_id;
~~~

Kỳ vọng **O009=2, O022=2**. Nếu dùng JOIN trực tiếp để SUM `order_amount_vnd`, hai đơn này có thể bị cộng **hai lần**. Cách đúng là kiểm cardinality trước, sau đó chỉ SUM theo grain order trong `dq_prof_order_assessed` hoặc một nguồn đã chứng minh unique.

### 7.3. Profile chính bảng lịch sử: overlap và gap

Dùng window function để so liên tiếp **các phiên bản của cùng tenant/customer**, ngay cả khi chưa có order tham chiếu:

~~~sql
WITH sequenced AS (
    SELECT
        tenant_id,customer_id,customer_version,
        valid_from_day,valid_to_day,
        LAG(valid_to_day) OVER (
            PARTITION BY tenant_id,customer_id
            ORDER BY valid_from_day,customer_version
        ) AS previous_valid_to_day,
        ROW_NUMBER() OVER (
            PARTITION BY tenant_id,customer_id
            ORDER BY valid_from_day,customer_version
        ) AS version_number
    FROM dq_prof_customer_history
)
SELECT
    tenant_id,customer_id,customer_version,
    previous_valid_to_day,valid_from_day,
    CASE
      WHEN version_number=1 THEN 'FIRST_VERSION'
      WHEN previous_valid_to_day IS NULL
        THEN 'OPEN_ENDED_OVERLAP'
      WHEN valid_from_day<previous_valid_to_day
        THEN 'SCD_OVERLAP'
      WHEN valid_from_day>previous_valid_to_day
        THEN 'SCD_GAP'
      ELSE 'CONTIGUOUS'
    END AS scd_relation
FROM sequenced
ORDER BY tenant_id,customer_id,valid_from_day;
~~~

T1/C001 v2: **CONTIGUOUS** (bắt đầu đúng20 khi v1 kết thúc20); T1/C006 v2: **SCD_OVERLAP** (bắt đầu20 trước khi v1 kết thúc30); T1/C012 v2: **SCD_GAP** (bắt đầu20 sau khi v1 kết thúc10).

**Cẩn trọng:** truy vấn LAG này mô tả trật tự phiên bản trong fixture, không tự chứng minh version rows trùng hoàn toàn hay unique business identity. Nếu SCD2 có same-day versions, null starts hoặc technical replay, phải kiểm duplicate version/source grain và tie-breaking **theo contract**, không tùy ý ORDER BY một timestamp.

### 7.4. Trường hợp quan trọng cần tra từng ID

~~~sql
SELECT
    order_id,tenant_id,customer_id,as_of_day,
    snapshot_state,same_tenant_versions,
    effective_versions,effective_active_versions,
    other_tenant_versions,relationship_status
FROM dq_prof_order_assessed
WHERE order_id IN (
 'O001','O002','O005','O007','O009','O011',
 'O013','O014','O017','O019','O022','O029'
)
ORDER BY order_id;
~~~

Kết quả có thể dùng đối chiếu với golden ID mapping ở mục 12. Khi debugging, **giữ đủ columns** để người học phân biệt bản ghi bị thiếu, không hiệu lực, sai tenant, chồng lấn và PENDING mà không chỉ thấy cùng cột "orphan".

## 8. PostgreSQL: quan hệ dòng hàng → đơn hàng → sản phẩm

### 8.1. Vì sao kiểm order trước product?

Nếu line không có `order_id` hoặc trỏ tới order không tồn tại, phép lookup product không đủ để kết luận line được phép xuất bản. Ví dụ L045 trỏ O999 không tồn tại nhưng có product T1/P001 ACTIVE; nếu chỉ JOIN products, L045 có thể bị đánh nhầm là hợp lệ. L049 trỏ O025 tồn tại nhưng line ghi T1 trong khi order thuộc T2, nên phải báo TENANT_ORDER_MISMATCH **trước** khi xét P001 có hợp lệ trong T1 hay không.

### 8.2. Bảng evidence có kiểm namespace và snapshot

~~~sql
CREATE TEMP VIEW dq_prof_line_evidence AS
SELECT
    l.*,
    l.quantity * l.unit_price_vnd AS line_amount_vnd,
    o.tenant_id AS parent_tenant_id,
    o.order_id AS parent_order_id,
    s.snapshot_state AS product_snapshot_state,
    p.product_status,
    x.other_tenant_products
FROM dq_prof_order_lines AS l
LEFT JOIN dq_prof_orders AS o
  ON o.order_id=l.order_id
LEFT JOIN dq_prof_snapshots AS s
  ON s.snapshot_id=l.product_snapshot_id
 AND s.entity_type='PRODUCT'
LEFT JOIN dq_prof_products AS p
  ON p.tenant_id=l.tenant_id
 AND p.product_id=l.product_id
LEFT JOIN LATERAL (
    SELECT COUNT(*) AS other_tenant_products
    FROM dq_prof_products AS other_p
    WHERE other_p.product_id=l.product_id
      AND other_p.tenant_id<>l.tenant_id
) AS x ON TRUE;
~~~

Sản phẩm được khóa bằng `(tenant_id,product_id)` nên exact join trả nhiều nhất một row. Nếu production catalog là SCD2, phải tính effective-match cardinality giống customer, không suy UNIQUE vào SQL khi nguồn không bảo đảm.

### 8.3. Bộ phân loại chuẩn cho mỗi line

~~~sql
CREATE TEMP VIEW dq_prof_line_assessed AS
SELECT
    e.*,
    CASE
      WHEN e.order_id IS NULL
        THEN 'MISSING_ORDER_KEY'

      WHEN e.parent_order_id IS NULL
        THEN 'NO_ORDER'

      WHEN e.tenant_id IS DISTINCT FROM e.parent_tenant_id
        THEN 'TENANT_ORDER_MISMATCH'

      WHEN e.product_id IS NULL
        THEN 'MISSING_PRODUCT_KEY'

      WHEN e.product_snapshot_state IS NULL
        THEN 'PRODUCT_SNAPSHOT_MISSING'

      WHEN e.product_snapshot_state<>'FINAL'
        THEN 'UNKNOWN_PRODUCT_NOT_FINAL'

      WHEN e.product_status='ACTIVE'
        THEN 'PRODUCT_ACTIVE'

      WHEN e.product_status='INACTIVE'
        THEN 'PRODUCT_INACTIVE'

      WHEN e.other_tenant_products>0
        THEN 'PRODUCT_WRONG_TENANT'

      ELSE 'NO_PRODUCT'
    END AS relationship_status
FROM dq_prof_line_evidence AS e;
~~~

Kỳ vọng **50 rows, 50 unique line IDs**, trong đó **29 PRODUCT_ACTIVE**, **5 PRODUCT_INACTIVE**, **4 PRODUCT_WRONG_TENANT**, **3 NO_PRODUCT**, **3 UNKNOWN_PRODUCT_NOT_FINAL**, **2 MISSING_PRODUCT_KEY**, **2 NO_ORDER**, **1 MISSING_ORDER_KEY**, **1 TENANT_ORDER_MISMATCH**. Branch `PRODUCT_SNAPSHOT_MISSING` là phòng thủ, bằng0 trên fixture.

### 8.4. Thống kê và giá trị tiền ở grain line

~~~sql
SELECT
    relationship_status,
    COUNT(*) AS lines,
    SUM(line_amount_vnd) AS amount_vnd
FROM dq_prof_line_assessed
GROUP BY relationship_status
ORDER BY relationship_status;

SELECT
    COUNT(*) AS source_lines,
    COUNT(DISTINCT line_id) AS distinct_lines,
    SUM(line_amount_vnd) AS source_line_amount_vnd
FROM dq_prof_line_assessed;
~~~

Kỳ vọng **50 source lines, 50 distinct IDs, 750.750 VND tổng line amounts giả lập**. Chưa được gọi toàn bộ phần tiền của lines có lỗi là financial loss: nhiều lines có thể được sửa, có dòng bị reject hoặc một order có nhiều lines; cần business impact/reference truth.

### 8.5. SQL anti-join cần phân loại đúng nguyên nhân

**Không có order parent:**

~~~sql
SELECT
    l.line_id,l.order_id,
    CASE WHEN l.order_id IS NULL
      THEN 'MISSING_ORDER_KEY'
      ELSE 'NO_ORDER'
    END AS reason
FROM dq_prof_order_lines AS l
WHERE l.order_id IS NULL
  OR NOT EXISTS (
    SELECT 1 FROM dq_prof_orders AS o
    WHERE o.order_id=l.order_id
  )
ORDER BY l.line_id;
~~~

Kỳ vọng **L045 NO_ORDER, L046 MISSING_ORDER_KEY, L050 NO_ORDER**. L049 **không** xuất hiện vì order O025 có tồn tại; đó là **tenant mismatch**, kiểm ở bước kế tiếp. Khác với strict no-parent, full relationship classifier còn kiểm product id, tenant và snapshot.

**Sai tenant với một order có tồn tại:**

~~~sql
SELECT
    l.line_id,l.order_id,
    l.tenant_id AS line_tenant,
    o.tenant_id AS order_tenant
FROM dq_prof_order_lines AS l
JOIN dq_prof_orders AS o
  ON o.order_id=l.order_id
WHERE l.tenant_id IS DISTINCT FROM o.tenant_id
ORDER BY l.line_id;
~~~

Kỳ vọng **chỉ L049 (T1 vs T2)**. Không được đổi tenant_id line theo catalog product vì như vậy có thể làm sai relationship audit.

## 9. Tổng hợp hai tuyến quan hệ và điều kiện xuất bản

### 9.1. Đánh giá product ACTIVE chưa đủ để publish một line

L001 có product ACTIVE và order O001 MATCH_ACTIVE → có thể qua hai kiểm soát liên quan. Ngược lại, L011 có product ACTIVE nhưng order O011 WRONG_TENANT ở quan hệ customer → **chưa** đủ điều kiện xuất bản nếu business yêu cầu cả customer và product hợp lệ.

~~~sql
SELECT
    COUNT(*) AS all_source_lines,
    COUNT(*) FILTER (
      WHERE l.relationship_status='PRODUCT_ACTIVE'
    ) AS product_active_lines,
    COUNT(*) FILTER (
      WHERE o.relationship_status='MATCH_ACTIVE'
    ) AS customer_active_parent_lines,
    COUNT(*) FILTER (
      WHERE l.relationship_status='PRODUCT_ACTIVE'
        AND o.relationship_status='MATCH_ACTIVE'
    ) AS both_relations_active,
    SUM(l.line_amount_vnd) FILTER (
      WHERE l.relationship_status='PRODUCT_ACTIVE'
        AND o.relationship_status='MATCH_ACTIVE'
    ) AS both_relations_amount_vnd
FROM dq_prof_line_assessed AS l
LEFT JOIN dq_prof_order_assessed AS o
  ON o.order_id=l.order_id;
~~~

Kỳ vọng **50 source lines**, **29 product-active lines**, **14 lines đồng thời product ACTIVE và customer MATCH_ACTIVE**, **164.750 VND tổng line amounts thuộc 14 lines này**. Đây chỉ là **hai quan hệ đủ điều kiện**, không chứng minh tính chính xác tổng tiền, schema, uniqueness hoặc SLA theo tất cả quality dimensions.

### 9.2. Phân tầng mẫu số trong quan hệ line

Các lớp đánh giá:

1. Source raw: 50 lines.
2. Line có order parent và tenant khớp: **46** (loại L045/L046/L049/L050).
3. Trong46 lines đó, thiếu product ID: **2** → còn44.
4. Snapshot product PENDING: **3** → còn **41** product FINAL/comparable.
5. Trong 41, **29 PRODUCT_ACTIVE**,5 INACTIVE,4 WRONG_TENANT,3 NO_PRODUCT.

Nếu định nghĩa “product match-active among comparable” thì 29/41≈**70,73%**. Nếu định nghĩa “hai quan hệ active trên raw lines” là14/50=**28%**. Hai tỷ lệ có ý nghĩa khác nhau; phải ghi rõ numerator, denominator và reason-exclusions.

### 9.3. Sơ đồ luồng phân loại

~~~mermaid
flowchart TD
  A["Raw orders 36 / lines 50"] --> B["Source identity + manifest + grain"]
  B --> C["Order → customer snapshot FINAL?"]
  C -->|No| D["UNKNOWN / hold evidence"]
  C -->|Yes| E["Match count by tenant + as-of SCD2"]
  E --> F{"Effective versions?"}
  F -->|0| G["No key / wrong tenant / time gap"]
  F -->|1| H["Active or inactive"]
  F -->|more than 1| I["AMBIGUOUS overlap"]
  B --> J["Line → parent order exists + tenant"]
  J -->|Missing/mismatch| K["Missing order / tenant error"]
  J -->|Valid| L["Product snapshot FINAL?"]
  L -->|No| M["UNKNOWN_PRODUCT"]
  L -->|Yes| N["Product status / cross-tenant / no ref"]
  H --> O["Cross-check business eligibility"]
  N --> O
  O --> P["Metrics, issue ledger, owner review"]
  P --> Q["Approved remediation / re-evaluation"]
~~~

### 9.4. Điểm nối dễ gây sai số tiền

Không viết:

~~~sql
-- Ví dụ cố ý không an toàn: có thể nhân order khi customer overlap.
-- SELECT SUM(o.order_amount_vnd)
-- FROM dq_prof_orders AS o
-- JOIN dq_prof_customer_history AS c
--   ON c.tenant_id=o.tenant_id
--  AND c.customer_id=o.customer_id
--  AND c.valid_from_day<=o.as_of_day
--  AND (c.valid_to_day IS NULL OR o.as_of_day<c.valid_to_day);
~~~

Với O009 và O022, hai effective rows sẽ khiến order amount bị cộng hai lần. Nếu muốn đo impacted amount theo order, aggregate **trên bảng order đã giữ grain**. Nếu muốn đo line amount, aggregate **trên bảng line đã giữ grain**, không cộng order amount với lines cùng một giao dịch.

## 10. Khảo sát phân vùng, tỷ lệ và reconciliation

### 10.1. Phân nhóm theo batch/source

~~~sql
SELECT
    batch_id,source_system,relationship_status,
    COUNT(*) AS order_count
FROM dq_prof_order_assessed
GROUP BY batch_id,source_system,relationship_status
ORDER BY batch_id,relationship_status;

SELECT
    m.batch_id,m.expected_orders,
    COUNT(o.order_id) AS received_orders,
    COUNT(DISTINCT o.order_id) AS distinct_orders,
    m.expected_orders=COUNT(DISTINCT o.order_id)
        AS count_matches
FROM dq_prof_manifest AS m
LEFT JOIN dq_prof_orders AS o
  ON o.batch_id=m.batch_id
 AND o.source_system=m.source_system
GROUP BY m.batch_id,m.expected_orders
ORDER BY m.batch_id;
~~~

Kỳ vọng **mỗi batch12 order IDs, tổng36**. Nhưng **count matches=TRUE không chứng minh key-set completeness**: có thể mất một ID và thêm một ID ngoài manifest mà count không đổi. Production cần manifest có list/hash/source offsets hoặc expected partitions và so các keys tại cutoff.

### 10.2. Metric SLI phân biệt finality và applicability

~~~sql
WITH counts AS (
 SELECT
   COUNT(*) AS source_orders,
   COUNT(*) FILTER (
     WHERE relationship_status='MATCH_ACTIVE'
   ) AS active_matches,
   COUNT(*) FILTER (
     WHERE relationship_status='MISSING_CUSTOMER_KEY'
   ) AS missing_fk,
   COUNT(*) FILTER (
     WHERE relationship_status='UNKNOWN_REFERENCE_NOT_FINAL'
   ) AS pending_ref,
   COUNT(*) FILTER (
     WHERE customer_id IS NOT NULL
       AND snapshot_state='FINAL'
   ) AS comparable_order_fk
 FROM dq_prof_order_assessed
)
SELECT
   *,
   active_matches::NUMERIC
      /NULLIF(comparable_order_fk,0)
      AS active_match_share_among_comparable,
   pending_ref::NUMERIC
      /NULLIF(source_orders,0)
      AS pending_share_of_raw
FROM counts;
~~~

Kỳ vọng `source_orders=36, active_matches=14, missing_fk=3, pending_ref=4, comparable_order_fk=29`. Tỷ lệ `active_match_share=14/29` và `pending_share=4/36` không thay thế nhau. **Thiếu reference evidence** là một phần chất lượng vận hành, không phải nhóm có thể lặng lẽ bỏ khỏi dashboard.

### 10.3. Null không tự đồng nghĩa orphan

Với đơn hàng O019, customer_id=NULL và snapshot C_WAIT. Theo thứ tự quy tắc, O019 được ghi `MISSING_CUSTOMER_KEY` chứ không UNKNOWN; bởi không cần tra catalog để biết source khóa bắt buộc bị thiếu. Với O018 có customer_id=C010 và snapshot C_WAIT, chưa được gọi WRONG_TENANT dù trong fixture C010 chỉ có ở T2. Khi reference FINAL, phiên bản đánh giá mới có thể xác định điều này theo catalog authoritative tại thời điểm đó.

Trong pipeline thật, nếu customer_id **tùy chọn hợp pháp** (guest checkout), missing key có thể là NOT_APPLICABLE chứ không business violation. Bài giả định đơn hàng phải có customer_id để luyện profiling; policy thật cần applicability theo order type, channel và customer type.

## 11. Bộ golden tests G01–G90 và truy vấn đối chiếu từng ID

### 11.1. G01–G36: expected relationship status theo đơn hàng

Bảng này cố định **mỗi logical order ID ↔ một trạng thái** tại source/customer snapshot của bài; không được cập nhật expected tự động bằng actual SQL result rồi coi như test xanh.

| Golden ID | Order / batch | Expected order→customer |
|---|---|---|
| G01 | O001 / B01 | `MATCH_ACTIVE` |
| G02 | O002 / B01 | `MATCH_ACTIVE` |
| G03 | O003 / B01 | `MATCH_ACTIVE` |
| G04 | O004 / B01 | `MATCH_INACTIVE` |
| G05 | O005 / B01 | `NOT_YET_EFFECTIVE` |
| G06 | O006 / B01 | `MATCH_ACTIVE` |
| G07 | O007 / B01 | `EXPIRED_REFERENCE` |
| G08 | O008 / B01 | `MATCH_ACTIVE` |
| G09 | O009 / B01 | `AMBIGUOUS_EFFECTIVE` |
| G10 | O010 / B01 | `MATCH_ACTIVE` |
| G11 | O011 / B01 | `WRONG_TENANT` |
| G12 | O012 / B01 | `NO_REFERENCE` |
| G13 | O013 / B02 | `MISSING_CUSTOMER_KEY` |
| G14 | O014 / B02 | `TEMPORAL_GAP` |
| G15 | O015 / B02 | `MATCH_ACTIVE` |
| G16 | O016 / B02 | `MATCH_ACTIVE` |
| G17 | O017 / B02 | `UNKNOWN_REFERENCE_NOT_FINAL` |
| G18 | O018 / B02 | `UNKNOWN_REFERENCE_NOT_FINAL` |
| G19 | O019 / B02 | `MISSING_CUSTOMER_KEY` |
| G20 | O020 / B02 | `MATCH_ACTIVE` |
| G21 | O021 / B02 | `MATCH_INACTIVE` |
| G22 | O022 / B02 | `AMBIGUOUS_EFFECTIVE` |
| G23 | O023 / B02 | `MATCH_ACTIVE` |
| G24 | O024 / B02 | `NO_REFERENCE` |
| G25 | O025 / B03 | `MATCH_ACTIVE` |
| G26 | O026 / B03 | `MATCH_INACTIVE` |
| G27 | O027 / B03 | `MATCH_ACTIVE` |
| G28 | O028 / B03 | `MATCH_ACTIVE` |
| G29 | O029 / B03 | `WRONG_TENANT` |
| G30 | O030 / B03 | `WRONG_TENANT` |
| G31 | O031 / B03 | `NO_REFERENCE` |
| G32 | O032 / B03 | `MISSING_CUSTOMER_KEY` |
| G33 | O033 / B03 | `UNKNOWN_REFERENCE_NOT_FINAL` |
| G34 | O034 / B03 | `UNKNOWN_REFERENCE_NOT_FINAL` |
| G35 | O035 / B03 | `NOT_YET_EFFECTIVE` |
| G36 | O036 / B03 | `MATCH_ACTIVE` |

Các case trọng yếu:
- G01/G02: C001 chuyển phiên bản mà không chồng lấn.
- G09/G22: C006 bị overlap, không được tự chọn một version ACTIVE.
- G11/G29/G30: wrong tenant, không lẫn NO_REFERENCE.
- G13/G19/G32: thiếu customer key, trong đó G19 cũng PENDING.
- G14: C012 temporal gap; không lẫn future-only/exceeded-only.
- G17/G18/G33/G34: UNKNOWN vì snapshot chưa FINAL.

### 11.2. G37–G86: expected relationship status theo dòng hàng

| Golden ID | Line / parent order | Expected line→order→product |
|---|---|---|
| G37 | L001 / O001 | `PRODUCT_ACTIVE` |
| G38 | L002 / O002 | `PRODUCT_ACTIVE` |
| G39 | L003 / O003 | `PRODUCT_INACTIVE` |
| G40 | L004 / O004 | `PRODUCT_ACTIVE` |
| G41 | L005 / O005 | `PRODUCT_ACTIVE` |
| G42 | L006 / O006 | `NO_PRODUCT` |
| G43 | L007 / O007 | `PRODUCT_ACTIVE` |
| G44 | L008 / O008 | `PRODUCT_ACTIVE` |
| G45 | L009 / O009 | `PRODUCT_WRONG_TENANT` |
| G46 | L010 / O010 | `PRODUCT_ACTIVE` |
| G47 | L011 / O011 | `PRODUCT_ACTIVE` |
| G48 | L012 / O012 | `PRODUCT_ACTIVE` |
| G49 | L013 / O013 | `PRODUCT_ACTIVE` |
| G50 | L014 / O014 | `MISSING_PRODUCT_KEY` |
| G51 | L015 / O015 | `PRODUCT_ACTIVE` |
| G52 | L016 / O016 | `PRODUCT_ACTIVE` |
| G53 | L017 / O017 | `PRODUCT_ACTIVE` |
| G54 | L018 / O018 | `PRODUCT_ACTIVE` |
| G55 | L019 / O019 | `PRODUCT_ACTIVE` |
| G56 | L020 / O020 | `PRODUCT_ACTIVE` |
| G57 | L021 / O021 | `PRODUCT_ACTIVE` |
| G58 | L022 / O022 | `PRODUCT_ACTIVE` |
| G59 | L023 / O023 | `PRODUCT_ACTIVE` |
| G60 | L024 / O024 | `PRODUCT_ACTIVE` |
| G61 | L025 / O025 | `PRODUCT_ACTIVE` |
| G62 | L026 / O026 | `PRODUCT_INACTIVE` |
| G63 | L027 / O027 | `PRODUCT_ACTIVE` |
| G64 | L028 / O028 | `PRODUCT_ACTIVE` |
| G65 | L029 / O029 | `PRODUCT_WRONG_TENANT` |
| G66 | L030 / O030 | `PRODUCT_ACTIVE` |
| G67 | L031 / O031 | `NO_PRODUCT` |
| G68 | L032 / O032 | `PRODUCT_ACTIVE` |
| G69 | L033 / O033 | `UNKNOWN_PRODUCT_NOT_FINAL` |
| G70 | L034 / O034 | `UNKNOWN_PRODUCT_NOT_FINAL` |
| G71 | L035 / O035 | `PRODUCT_ACTIVE` |
| G72 | L036 / O036 | `PRODUCT_INACTIVE` |
| G73 | L037 / O001 | `PRODUCT_ACTIVE` |
| G74 | L038 / O004 | `PRODUCT_INACTIVE` |
| G75 | L039 / O005 | `PRODUCT_WRONG_TENANT` |
| G76 | L040 / O012 | `NO_PRODUCT` |
| G77 | L041 / O025 | `PRODUCT_ACTIVE` |
| G78 | L042 / O027 | `MISSING_PRODUCT_KEY` |
| G79 | L043 / O030 | `PRODUCT_WRONG_TENANT` |
| G80 | L044 / O036 | `PRODUCT_ACTIVE` |
| G81 | L045 / O999 | `NO_ORDER` |
| G82 | L046 / NULL | `MISSING_ORDER_KEY` |
| G83 | L047 / O013 | `UNKNOWN_PRODUCT_NOT_FINAL` |
| G84 | L048 / O028 | `PRODUCT_INACTIVE` |
| G85 | L049 / O025 | `TENANT_ORDER_MISMATCH` |
| G86 | L050 / O888 | `NO_ORDER` |

Các case trọng yếu:
- G81 (L045) và G86 (L050): NO_ORDER.
- G82 (L046): MISSING_ORDER_KEY.
- G85 (L049): TENANT_ORDER_MISMATCH.
- G69/G70/G83: nguồn product PENDING.
- G51 (L015) PRODUCT_ACTIVE dù parent O015 có customer MATCH_ACTIVE; điều đó chỉ nói **hai quan hệ hợp lệ khi kết hợp**, không mọi quality dimension đều PASS.

### 11.3. G87–G90: invariants ở cấp population và governance

| Test | Yêu cầu |
|---|---|
| **G87** | Source entities có customer16, product8, order36, line50, snapshots4; 3 batches×12 orders |
| **G88** | Order outcomes 36 với distribution 14/3/2/1/2/3/3/3/1/4; line outcomes50 với distribution29/5/3/4/2/3/2/1/1 đúng tên trạng thái |
| **G89** | Tổng order amount4.266.000 VND; tổng line amount750.750 VND; **14 both-active lines** với164.750 VND |
| **G90** | T1/C006 overlap; T1/C012 gap; 4 pending nonnull customer refs +3 pending product lines được giữ UNKNOWN; **không tự publish/chặn dựa trên fixture** |

G87–G90 là **các phép kiểm bổ sung**, không thể thay cho G01–G86: hai bản ghi có thể hoán đổi trạng thái khiến histogram đúng nhưng source relationship sai.

### 11.4. SQL expected order status: 36 literal vectors

~~~sql
CREATE TEMP TABLE dq_prof_golden_order_status (
    order_id TEXT PRIMARY KEY,
    expected_status TEXT NOT NULL
);
INSERT INTO dq_prof_golden_order_status VALUES
    ('O001','MATCH_ACTIVE'),
    ('O002','MATCH_ACTIVE'),
    ('O003','MATCH_ACTIVE'),
    ('O004','MATCH_INACTIVE'),
    ('O005','NOT_YET_EFFECTIVE'),
    ('O006','MATCH_ACTIVE'),
    ('O007','EXPIRED_REFERENCE'),
    ('O008','MATCH_ACTIVE'),
    ('O009','AMBIGUOUS_EFFECTIVE'),
    ('O010','MATCH_ACTIVE'),
    ('O011','WRONG_TENANT'),
    ('O012','NO_REFERENCE'),
    ('O013','MISSING_CUSTOMER_KEY'),
    ('O014','TEMPORAL_GAP'),
    ('O015','MATCH_ACTIVE'),
    ('O016','MATCH_ACTIVE'),
    ('O017','UNKNOWN_REFERENCE_NOT_FINAL'),
    ('O018','UNKNOWN_REFERENCE_NOT_FINAL'),
    ('O019','MISSING_CUSTOMER_KEY'),
    ('O020','MATCH_ACTIVE'),
    ('O021','MATCH_INACTIVE'),
    ('O022','AMBIGUOUS_EFFECTIVE'),
    ('O023','MATCH_ACTIVE'),
    ('O024','NO_REFERENCE'),
    ('O025','MATCH_ACTIVE'),
    ('O026','MATCH_INACTIVE'),
    ('O027','MATCH_ACTIVE'),
    ('O028','MATCH_ACTIVE'),
    ('O029','WRONG_TENANT'),
    ('O030','WRONG_TENANT'),
    ('O031','NO_REFERENCE'),
    ('O032','MISSING_CUSTOMER_KEY'),
    ('O033','UNKNOWN_REFERENCE_NOT_FINAL'),
    ('O034','UNKNOWN_REFERENCE_NOT_FINAL'),
    ('O035','NOT_YET_EFFECTIVE'),
    ('O036','MATCH_ACTIVE');

SELECT
    COALESCE(g.order_id,a.order_id) AS order_id,
    g.expected_status,
    a.relationship_status AS actual_status
FROM dq_prof_golden_order_status AS g
FULL OUTER JOIN dq_prof_order_assessed AS a
  ON a.order_id=g.order_id
WHERE g.order_id IS NULL
   OR a.order_id IS NULL
   OR g.expected_status
      IS DISTINCT FROM a.relationship_status
ORDER BY order_id;
~~~

**Kỳ vọng 0 hàng**. FULL OUTER JOIN bắt cả source event ngoài golden và expected order bị mất; `IS DISTINCT FROM` xử lý NULL an toàn. Không sửa golden theo output sai khi query mismatch.

### 11.5. SQL expected line status: 50 literal vectors

~~~sql
CREATE TEMP TABLE dq_prof_golden_line_status (
    line_id TEXT PRIMARY KEY,
    expected_status TEXT NOT NULL
);
INSERT INTO dq_prof_golden_line_status VALUES
    ('L001','PRODUCT_ACTIVE'),
    ('L002','PRODUCT_ACTIVE'),
    ('L003','PRODUCT_INACTIVE'),
    ('L004','PRODUCT_ACTIVE'),
    ('L005','PRODUCT_ACTIVE'),
    ('L006','NO_PRODUCT'),
    ('L007','PRODUCT_ACTIVE'),
    ('L008','PRODUCT_ACTIVE'),
    ('L009','PRODUCT_WRONG_TENANT'),
    ('L010','PRODUCT_ACTIVE'),
    ('L011','PRODUCT_ACTIVE'),
    ('L012','PRODUCT_ACTIVE'),
    ('L013','PRODUCT_ACTIVE'),
    ('L014','MISSING_PRODUCT_KEY'),
    ('L015','PRODUCT_ACTIVE'),
    ('L016','PRODUCT_ACTIVE'),
    ('L017','PRODUCT_ACTIVE'),
    ('L018','PRODUCT_ACTIVE'),
    ('L019','PRODUCT_ACTIVE'),
    ('L020','PRODUCT_ACTIVE'),
    ('L021','PRODUCT_ACTIVE'),
    ('L022','PRODUCT_ACTIVE'),
    ('L023','PRODUCT_ACTIVE'),
    ('L024','PRODUCT_ACTIVE'),
    ('L025','PRODUCT_ACTIVE'),
    ('L026','PRODUCT_INACTIVE'),
    ('L027','PRODUCT_ACTIVE'),
    ('L028','PRODUCT_ACTIVE'),
    ('L029','PRODUCT_WRONG_TENANT'),
    ('L030','PRODUCT_ACTIVE'),
    ('L031','NO_PRODUCT'),
    ('L032','PRODUCT_ACTIVE'),
    ('L033','UNKNOWN_PRODUCT_NOT_FINAL'),
    ('L034','UNKNOWN_PRODUCT_NOT_FINAL'),
    ('L035','PRODUCT_ACTIVE'),
    ('L036','PRODUCT_INACTIVE'),
    ('L037','PRODUCT_ACTIVE'),
    ('L038','PRODUCT_INACTIVE'),
    ('L039','PRODUCT_WRONG_TENANT'),
    ('L040','NO_PRODUCT'),
    ('L041','PRODUCT_ACTIVE'),
    ('L042','MISSING_PRODUCT_KEY'),
    ('L043','PRODUCT_WRONG_TENANT'),
    ('L044','PRODUCT_ACTIVE'),
    ('L045','NO_ORDER'),
    ('L046','MISSING_ORDER_KEY'),
    ('L047','UNKNOWN_PRODUCT_NOT_FINAL'),
    ('L048','PRODUCT_INACTIVE'),
    ('L049','TENANT_ORDER_MISMATCH'),
    ('L050','NO_ORDER');

SELECT
    COALESCE(g.line_id,a.line_id) AS line_id,
    g.expected_status,
    a.relationship_status AS actual_status
FROM dq_prof_golden_line_status AS g
FULL OUTER JOIN dq_prof_line_assessed AS a
  ON a.line_id=g.line_id
WHERE g.line_id IS NULL
   OR a.line_id IS NULL
   OR g.expected_status
      IS DISTINCT FROM a.relationship_status
ORDER BY line_id;
~~~

**Kỳ vọng 0 hàng**. Hai golden tables là expected đầu vào cho regression. Production cần version hóa policy/source/reference snapshots, giữ signed-off expected deltas khi business semantics đổi, không overwrite lịch sử.

### 11.6. Số lượng đầu vào, output và thay đổi theo batch

~~~sql
SELECT
    'ORDER' AS object,COUNT(*) AS evaluated,
    COUNT(DISTINCT order_id) AS distinct_ids
FROM dq_prof_order_assessed
UNION ALL
SELECT
    'LINE',COUNT(*),COUNT(DISTINCT line_id)
FROM dq_prof_line_assessed;

SELECT
    a.batch_id,a.relationship_status,
    COUNT(*) AS source_orders
FROM dq_prof_order_assessed AS a
GROUP BY a.batch_id,a.relationship_status
ORDER BY a.batch_id,a.relationship_status;
~~~

Kỳ vọng `ORDER=36/36`, `LINE=50/50`. Một tình huống xuất hiện 37 rows order do SCD2 fan-out, dù có thể `COUNT(DISTINCT order_id)=36`, phải coi là **cardinality failure**; không đơn giản SELECT DISTINCT để che nguyên nhân.

## 12. Data profiling sâu: chỗ nào là orphan thật, chỗ nào chưa đủ evidence?

### 12.1. Một bảng phân loại để tránh nhãn orphan quá rộng

| Trạng thái | Có FK? | Có cùng-tenant key? | Có effective row? | Kết luận |
|---|---|---|---|---|
| MISSING_CUSTOMER_KEY | Không | Không thể kiểm | Không thể kiểm | Missing source field |
| UNKNOWN_REFERENCE_NOT_FINAL | Có | Chưa tin | Chưa tin | Chờ reference finality |
| NO_REFERENCE | Có | Không | Không | Orphan nghiêm ngặt tại snapshot FINAL |
| WRONG_TENANT | Có | Không | Không | Reference namespace mismatch |
| NOT_YET_EFFECTIVE | Có | Có | Không | Có bản ghi tương lai |
| EXPIRED_REFERENCE | Có | Có | Không | Có bản ghi quá khứ |
| TEMPORAL_GAP | Có | Có | Không | Gap giữa các versions |
| AMBIGUOUS_EFFECTIVE | Có | Có | Nhiều hơn một | SCD2 cardinality violation |
| MATCH_INACTIVE | Có | Có | Đúng một | Existing but business-inactive |
| MATCH_ACTIVE | Có | Có | Đúng một | Valid at this relationship layer |

Một bản ghi `WRONG_TENANT` **không** an toàn hơn NO_REFERENCE: nếu query join thiếu tenant có thể liên kết tới PII/định danh của người dùng khác. Phải khóa phạm vi tenant trong quan hệ và quyền truy cập.

### 12.2. Hai loại lỗi tham chiếu có thể có hành động khác nhau

- **Producer missing FK:** bổ sung contract/validation upstream; không đo bằng số lookup misses.
- **Reference absent at finalized snapshot:** kiểm source CDC/manifest, ingestion order, deleted/merged identity, rồi xác minh với steward.
- **Temporal gap/overlap:** sửa SCD2 effective intervals có version, không chọn hàng mới nhất bằng ORDER BY mà không có business policy.
- **Inactive reference:** có thể chấp nhận đơn lịch sử nếu customer đã inactive sau ngày bán; phải xác định trạng thái ACTIVE theo as-of, không theo current status tùy tiện.
- **Reference PENDING:** ghi UNKNOWN, deadline/grace window và re-evaluate theo authoritative snapshot sau finalization; không tự coi NO_REFERENCE.
- **Wrong tenant:** kiểm namespace mapping, cách nhập dữ liệu, leakage/security và owner của identity.

### 12.3. Cross-system latency và false orphan

Ví dụ đơn hàng tạo lúc09:00, customer master CDC bản ghi đến09:04. Nếu đánh giá order tại09:01 nhưng dùng snapshot reference chưa FINAL, kết luận “không có khách hàng” là thiếu bằng chứng. Sau khi có finality, cần:
1. Cố định source event identity và as-of.
2. Đọc đúng reference snapshot, không lấy current table bất biến giả.
3. Xác minh reference completeness/cutoff/manifest.
4. Re-evaluate phiên bản mới, giữ decision cũ theo trạng thái đã biết.
5. Ghi recovery hoặc downstream restatement nếu cần.
6. Nếu quá grace window mà reference vẫn chưa FINAL, escalation tới owner thay vì auto PASS.

### 12.4. Không nên gọi mọi unmatched row là lỗi chất lượng

Có thể một bản ghi line trỏ sản phẩm đã xóa theo chính sách retention, hoặc một đơn hàng guest checkout hợp pháp không có customer_id. Khi đó **business contract** phải định nghĩa applicability, temporal relationship và aging/deletion policy. Bài học giả định FK khách hàng/sản phẩm bắt buộc để dạy profiling, không áp đặt lên mọi miền nghiệp vụ.

## 13. Metrics, chất lượng nhiều chiều và giám sát

### 13.1. Gắn đúng chiều chất lượng

| Quality dimension | Biểu hiện trong quan hệ | Ví dụ test |
|---|---|---|
| Completeness | Khóa ngoại NULL, batch/partition missing | O013/O019/O032; L046, L014/L042 |
| Validity | Khóa format, mã tenant, domain trạng thái | Check types/enum/snapshot IDs |
| Accuracy | Tham chiếu đúng thực thể có thẩm quyền, amount reconciliation | O011 wrong tenant; line order/amount |
| Consistency | Liên kết parent-child, status, SCD2 as-of, tenant | O009 overlap; L049 mismatch |
| Uniqueness | Một logical entity, một effective version khi contract yêu cầu | O009/O022 effective-count2 |
| Timeliness | CDC/reference finality, late arrivals, as-of version | O017/O018/O033/O034 pending |

Các chiều này liên quan nhưng không thay thế nhau. Một relation MATCH_ACTIVE không chứng minh amount chính xác, order đầy đủ qua mọi batch, hay sản phẩm chưa duplicate.

### 13.2. Chỉ số có mẫu số và cách diễn đạt

| SLI | Numerator/denominator | Ghi chú |
|---|---|---|
| Raw order coverage | 36 observed / expected36 manifest | Need key sets, not counts alone |
| Raw line evaluation coverage | 50 status rows / 50 raw lines | Missing outcome phải báo ERROR |
| Customer known-finality coverage | 32 classified / 36 raw | Missing key3 vẫn có status; PENDING4 tách riêng |
| Customer comparable FK | 29 nonnull+FINAL /36 raw | Không nhầm missing với pending |
| Customer effective ACTIVE share | 14 MATCH_ACTIVE /29 nonnull+FINAL | 48,28% trong eligible group |
| Product parent+tenant eligibility | 46 lines /50 raw | Loại 4 parent/mismatch |
| Product FINAL+nonnull comparable | 41 lines /50 raw | 2 missing product key +3 PENDING |
| Product ACTIVE among comparable | 29/41 | ≈70,73% |
| Strict orphan customers | 3 NO_REFERENCE /29 nonnull+FINAL | Còn wrong tenant, temporal khác |
| Strict orphan order lines | 2 NO_ORDER /49 nonnull-order-key lines | NULL order key riêng |
| Join fan-out incident | 2 orders AMBIGUOUS /29 nonnull+FINAL | Causing downstream sum inflation |
| Finality unknown rate | 4 customer orders /36;3 product lines /50 | Không là PASS |
| Two-relationship eligibility | 14 lines /50 raw | Không phải end-to-end data quality |

Đặt tên metric theo **business grain** (order, line, reference version) và denominator. Một dashboard ghi “customer orphan rate 20%” mà không tách wrong tenant/temporal/PENDING/NULL sẽ khiến đội vận hành sửa sai nguồn.

### 13.3. Production SLI/SLO cần có source evidence

Tùy criticality, tổ chức có thể đặt:
- Nguồn đơn hàng được profiling đầy đủ tại cutoff: mục tiêu đã phê duyệt, không giả định luôn 100%.
- Missing customer FK: ≤ ngưỡng theo channel nếu customer bắt buộc.
- NO_REFERENCE sau grace window: ≤ ngưỡng và escalation rõ.
- AMBIGUOUS effective join: nghiêm trọng vì làm sai số tiền và duplicate data.
- Snapshot/reference pending lag: theo source latency SLO, có owner.
- Data remediation/replay completion: backlog và time-to-close.
- False-positive rate của rule hold: cần review độc lập, không suy từ hit rate.

SLO phải gắn nguồn đo, trách nhiệm và risk acceptance. **Không đưa con số ngưỡng không có bằng chứng vào fixture như SLA thật của doanh nghiệp.**

## 14. Java 17: khảo sát quan hệ với SCD2 và tenant isolation

### 14.1. Mục đích của lớp Java

PostgreSQL giúp profile trực tiếp trên bộ dữ liệu nhiều bảng. Nhưng trong pipeline ingest hoặc CI, một evaluator Java cũng cần bảo đảm đúng cùng logic. Chương trình Java sau:

- Dùng **chính 16 customer versions, 8 products, 36 orders và 50 lines** của SQL.
- Đặt golden status của **từng ID** trong hai Map độc lập với hàm đánh giá.
- Tính effective SCD2 bằng khoảng `[valid_from,valid_to)`, không chọn "last write wins".
- Phân biệt cross-tenant reference với strict no-reference; phân biệt PENDING với FINAL.
- Trả đúng một disposition cho mỗi order/line; không làm mất bản ghi con do join.
- Đối chiếu sums ở đúng **order grain** và **line grain**.
- Kiểm các tình huống biên như C001 chuyển version ngày20, C006 overlap, C012 gap, O019 thiếu khóa kèm pending, L049 tenant mismatch, L045/L050 không có order.
- Kiểm tính idempotent khi source order có physical retry trùng payload; reject nếu cùng ID có payload khác.
- **Không chặn/publish/quarantine**; chỉ đánh giá để phục vụ profiling và regression.

Mã là ví dụ tự chứa **Java 17, không dùng thư viện bên ngoài**. Trong giai đoạn soạn tài liệu chưa chạy compiler hay engine, vì vậy đoạn output cuối là **kỳ vọng từ golden fixture**, không được trình bày như kết quả thực thi.

### 14.2. Java 17 đầy đủ

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class RelationProfileLab {
    record CustomerVersion(
        String tenant,String id,String version,
        int validFrom,Integer validTo,String lifecycle
    ) {}
    record Product(
        String tenant,String id,String status
    ) {}
    record Order(
        String id,String batch,String source,String tenant,
        String customer,int asOfDay,String snapshot,long amountVnd
    ) {}
    record Line(
        String id,String orderId,String tenant,String productId,
        String snapshot,int quantity,long unitPriceVnd
    ) {}

    static void require(boolean ok,String message) {
        if (!ok) throw new IllegalStateException(message);
    }

    static List<CustomerVersion> customers() {
        return List.of(
            new CustomerVersion("T1", "C001", "v1", 0, 20, "ACTIVE"),
            new CustomerVersion("T1", "C001", "v2", 20, null, "ACTIVE"),
            new CustomerVersion("T1", "C002", "v1", 0, null, "ACTIVE"),
            new CustomerVersion("T1", "C003", "v1", 0, null, "INACTIVE"),
            new CustomerVersion("T1", "C004", "v1", 10, null, "ACTIVE"),
            new CustomerVersion("T1", "C005", "v1", 0, 10, "ACTIVE"),
            new CustomerVersion("T1", "C006", "v1", 0, 30, "ACTIVE"),
            new CustomerVersion("T1", "C006", "v2", 20, null, "ACTIVE"),
            new CustomerVersion("T1", "C007", "v1", 0, null, "ACTIVE"),
            new CustomerVersion("T1", "C008", "v1", 0, null, "ACTIVE"),
            new CustomerVersion("T2", "C002", "v1", 0, null, "ACTIVE"),
            new CustomerVersion("T2", "C009", "v1", 0, null, "ACTIVE"),
            new CustomerVersion("T2", "C010", "v1", 0, null, "INACTIVE"),
            new CustomerVersion("T2", "C011", "v1", 0, null, "ACTIVE"),
            new CustomerVersion("T1", "C012", "v1", 0, 10, "ACTIVE"),
            new CustomerVersion("T1", "C012", "v2", 20, null, "ACTIVE")
        );
    }

    static List<Product> products() {
        return List.of(
            new Product("T1", "P001", "ACTIVE"),
            new Product("T1", "P002", "ACTIVE"),
            new Product("T1", "P003", "INACTIVE"),
            new Product("T1", "P004", "ACTIVE"),
            new Product("T1", "P005", "ACTIVE"),
            new Product("T2", "P001", "ACTIVE"),
            new Product("T2", "P006", "ACTIVE"),
            new Product("T2", "P007", "INACTIVE")
        );
    }

    static List<Order> orders() {
        return List.of(
            new Order("O001", "B01", "WEB", "T1", "C001", 5, "C_FIN", 101000),
            new Order("O002", "B01", "WEB", "T1", "C001", 25, "C_FIN", 102000),
            new Order("O003", "B01", "WEB", "T1", "C002", 8, "C_FIN", 103000),
            new Order("O004", "B01", "WEB", "T1", "C003", 8, "C_FIN", 104000),
            new Order("O005", "B01", "WEB", "T1", "C004", 5, "C_FIN", 105000),
            new Order("O006", "B01", "WEB", "T1", "C004", 12, "C_FIN", 106000),
            new Order("O007", "B01", "WEB", "T1", "C005", 20, "C_FIN", 107000),
            new Order("O008", "B01", "WEB", "T1", "C005", 5, "C_FIN", 108000),
            new Order("O009", "B01", "WEB", "T1", "C006", 25, "C_FIN", 109000),
            new Order("O010", "B01", "WEB", "T1", "C006", 12, "C_FIN", 110000),
            new Order("O011", "B01", "WEB", "T1", "C009", 12, "C_FIN", 111000),
            new Order("O012", "B01", "WEB", "T1", "C999", 12, "C_FIN", 112000),
            new Order("O013", "B02", "POS", "T1", null, 12, "C_FIN", 113000),
            new Order("O014", "B02", "POS", "T1", "C012", 15, "C_FIN", 114000),
            new Order("O015", "B02", "POS", "T1", "C012", 5, "C_FIN", 115000),
            new Order("O016", "B02", "POS", "T1", "C012", 25, "C_FIN", 116000),
            new Order("O017", "B02", "POS", "T1", "C007", 12, "C_WAIT", 117000),
            new Order("O018", "B02", "POS", "T1", "C010", 12, "C_WAIT", 118000),
            new Order("O019", "B02", "POS", "T1", null, 12, "C_WAIT", 119000),
            new Order("O020", "B02", "POS", "T1", "C002", 12, "C_FIN", 120000),
            new Order("O021", "B02", "POS", "T1", "C003", 12, "C_FIN", 121000),
            new Order("O022", "B02", "POS", "T1", "C006", 20, "C_FIN", 122000),
            new Order("O023", "B02", "POS", "T1", "C008", 12, "C_FIN", 123000),
            new Order("O024", "B02", "POS", "T1", "C888", 12, "C_FIN", 124000),
            new Order("O025", "B03", "PARTNER", "T2", "C009", 12, "C_FIN", 125000),
            new Order("O026", "B03", "PARTNER", "T2", "C010", 12, "C_FIN", 126000),
            new Order("O027", "B03", "PARTNER", "T2", "C011", 12, "C_FIN", 127000),
            new Order("O028", "B03", "PARTNER", "T2", "C002", 12, "C_FIN", 128000),
            new Order("O029", "B03", "PARTNER", "T2", "C001", 12, "C_FIN", 129000),
            new Order("O030", "B03", "PARTNER", "T2", "C006", 12, "C_FIN", 130000),
            new Order("O031", "B03", "PARTNER", "T2", "C777", 12, "C_FIN", 131000),
            new Order("O032", "B03", "PARTNER", "T2", null, 12, "C_FIN", 132000),
            new Order("O033", "B03", "PARTNER", "T2", "C009", 12, "C_WAIT", 133000),
            new Order("O034", "B03", "PARTNER", "T2", "C011", 12, "C_WAIT", 134000),
            new Order("O035", "B03", "PARTNER", "T1", "C004", 7, "C_FIN", 135000),
            new Order("O036", "B03", "PARTNER", "T1", "C005", 8, "C_FIN", 136000)
        );
    }

    static List<Line> lines() {
        return List.of(
            new Line("L001", "O001", "T1", "P001", "P_FIN", 1, 5250),
            new Line("L002", "O002", "T1", "P001", "P_FIN", 1, 5500),
            new Line("L003", "O003", "T1", "P003", "P_FIN", 2, 5750),
            new Line("L004", "O004", "T1", "P001", "P_FIN", 1, 6000),
            new Line("L005", "O005", "T1", "P001", "P_FIN", 1, 6250),
            new Line("L006", "O006", "T1", "P999", "P_FIN", 2, 6500),
            new Line("L007", "O007", "T1", "P001", "P_FIN", 1, 6750),
            new Line("L008", "O008", "T1", "P001", "P_FIN", 1, 7000),
            new Line("L009", "O009", "T1", "P006", "P_FIN", 2, 7250),
            new Line("L010", "O010", "T1", "P001", "P_FIN", 1, 7500),
            new Line("L011", "O011", "T1", "P001", "P_FIN", 1, 7750),
            new Line("L012", "O012", "T1", "P001", "P_FIN", 2, 8000),
            new Line("L013", "O013", "T1", "P001", "P_FIN", 1, 8250),
            new Line("L014", "O014", "T1", null, "P_FIN", 1, 8500),
            new Line("L015", "O015", "T1", "P001", "P_FIN", 2, 8750),
            new Line("L016", "O016", "T1", "P001", "P_FIN", 1, 9000),
            new Line("L017", "O017", "T1", "P001", "P_FIN", 1, 9250),
            new Line("L018", "O018", "T1", "P001", "P_FIN", 2, 9500),
            new Line("L019", "O019", "T1", "P001", "P_FIN", 1, 9750),
            new Line("L020", "O020", "T1", "P001", "P_FIN", 1, 10000),
            new Line("L021", "O021", "T1", "P001", "P_FIN", 2, 10250),
            new Line("L022", "O022", "T1", "P001", "P_FIN", 1, 10500),
            new Line("L023", "O023", "T1", "P001", "P_FIN", 1, 10750),
            new Line("L024", "O024", "T1", "P001", "P_FIN", 2, 11000),
            new Line("L025", "O025", "T2", "P006", "P_FIN", 1, 11250),
            new Line("L026", "O026", "T2", "P007", "P_FIN", 1, 11500),
            new Line("L027", "O027", "T2", "P006", "P_FIN", 2, 11750),
            new Line("L028", "O028", "T2", "P006", "P_FIN", 1, 12000),
            new Line("L029", "O029", "T2", "P005", "P_FIN", 1, 12250),
            new Line("L030", "O030", "T2", "P006", "P_FIN", 2, 12500),
            new Line("L031", "O031", "T2", "P888", "P_FIN", 1, 12750),
            new Line("L032", "O032", "T2", "P006", "P_FIN", 1, 13000),
            new Line("L033", "O033", "T2", "P001", "P_WAIT", 2, 13250),
            new Line("L034", "O034", "T2", "P007", "P_WAIT", 1, 13500),
            new Line("L035", "O035", "T1", "P001", "P_FIN", 1, 13750),
            new Line("L036", "O036", "T1", "P003", "P_FIN", 2, 14000),
            new Line("L037", "O001", "T1", "P002", "P_FIN", 1, 14250),
            new Line("L038", "O004", "T1", "P003", "P_FIN", 1, 14500),
            new Line("L039", "O005", "T1", "P006", "P_FIN", 2, 14750),
            new Line("L040", "O012", "T1", "P999", "P_FIN", 1, 15000),
            new Line("L041", "O025", "T2", "P001", "P_FIN", 1, 15250),
            new Line("L042", "O027", "T2", null, "P_FIN", 2, 15500),
            new Line("L043", "O030", "T2", "P005", "P_FIN", 1, 15750),
            new Line("L044", "O036", "T1", "P001", "P_FIN", 1, 16000),
            new Line("L045", "O999", "T1", "P001", "P_FIN", 2, 16250),
            new Line("L046", null, "T1", "P001", "P_FIN", 1, 16500),
            new Line("L047", "O013", "T1", "P003", "P_WAIT", 1, 16750),
            new Line("L048", "O028", "T2", "P007", "P_FIN", 2, 17000),
            new Line("L049", "O025", "T1", "P001", "P_FIN", 1, 17250),
            new Line("L050", "O888", "T2", "P001", "P_FIN", 1, 17500)
        );
    }

    static Map<String,String> snapshotStates() {
        return Map.of(
            "C_FIN","FINAL",
            "C_WAIT","PENDING",
            "P_FIN","FINAL",
            "P_WAIT","PENDING"
        );
    }

    static Map<String,String> goldenOrders() {
        Map<String,String> m=new LinkedHashMap<>();
        m.put("O001","MATCH_ACTIVE");
        m.put("O002","MATCH_ACTIVE");
        m.put("O003","MATCH_ACTIVE");
        m.put("O004","MATCH_INACTIVE");
        m.put("O005","NOT_YET_EFFECTIVE");
        m.put("O006","MATCH_ACTIVE");
        m.put("O007","EXPIRED_REFERENCE");
        m.put("O008","MATCH_ACTIVE");
        m.put("O009","AMBIGUOUS_EFFECTIVE");
        m.put("O010","MATCH_ACTIVE");
        m.put("O011","WRONG_TENANT");
        m.put("O012","NO_REFERENCE");
        m.put("O013","MISSING_CUSTOMER_KEY");
        m.put("O014","TEMPORAL_GAP");
        m.put("O015","MATCH_ACTIVE");
        m.put("O016","MATCH_ACTIVE");
        m.put("O017","UNKNOWN_REFERENCE_NOT_FINAL");
        m.put("O018","UNKNOWN_REFERENCE_NOT_FINAL");
        m.put("O019","MISSING_CUSTOMER_KEY");
        m.put("O020","MATCH_ACTIVE");
        m.put("O021","MATCH_INACTIVE");
        m.put("O022","AMBIGUOUS_EFFECTIVE");
        m.put("O023","MATCH_ACTIVE");
        m.put("O024","NO_REFERENCE");
        m.put("O025","MATCH_ACTIVE");
        m.put("O026","MATCH_INACTIVE");
        m.put("O027","MATCH_ACTIVE");
        m.put("O028","MATCH_ACTIVE");
        m.put("O029","WRONG_TENANT");
        m.put("O030","WRONG_TENANT");
        m.put("O031","NO_REFERENCE");
        m.put("O032","MISSING_CUSTOMER_KEY");
        m.put("O033","UNKNOWN_REFERENCE_NOT_FINAL");
        m.put("O034","UNKNOWN_REFERENCE_NOT_FINAL");
        m.put("O035","NOT_YET_EFFECTIVE");
        m.put("O036","MATCH_ACTIVE");
        return Map.copyOf(m);
    }

    static Map<String,String> goldenLines() {
        Map<String,String> m=new LinkedHashMap<>();
        m.put("L001","PRODUCT_ACTIVE");
        m.put("L002","PRODUCT_ACTIVE");
        m.put("L003","PRODUCT_INACTIVE");
        m.put("L004","PRODUCT_ACTIVE");
        m.put("L005","PRODUCT_ACTIVE");
        m.put("L006","NO_PRODUCT");
        m.put("L007","PRODUCT_ACTIVE");
        m.put("L008","PRODUCT_ACTIVE");
        m.put("L009","PRODUCT_WRONG_TENANT");
        m.put("L010","PRODUCT_ACTIVE");
        m.put("L011","PRODUCT_ACTIVE");
        m.put("L012","PRODUCT_ACTIVE");
        m.put("L013","PRODUCT_ACTIVE");
        m.put("L014","MISSING_PRODUCT_KEY");
        m.put("L015","PRODUCT_ACTIVE");
        m.put("L016","PRODUCT_ACTIVE");
        m.put("L017","PRODUCT_ACTIVE");
        m.put("L018","PRODUCT_ACTIVE");
        m.put("L019","PRODUCT_ACTIVE");
        m.put("L020","PRODUCT_ACTIVE");
        m.put("L021","PRODUCT_ACTIVE");
        m.put("L022","PRODUCT_ACTIVE");
        m.put("L023","PRODUCT_ACTIVE");
        m.put("L024","PRODUCT_ACTIVE");
        m.put("L025","PRODUCT_ACTIVE");
        m.put("L026","PRODUCT_INACTIVE");
        m.put("L027","PRODUCT_ACTIVE");
        m.put("L028","PRODUCT_ACTIVE");
        m.put("L029","PRODUCT_WRONG_TENANT");
        m.put("L030","PRODUCT_ACTIVE");
        m.put("L031","NO_PRODUCT");
        m.put("L032","PRODUCT_ACTIVE");
        m.put("L033","UNKNOWN_PRODUCT_NOT_FINAL");
        m.put("L034","UNKNOWN_PRODUCT_NOT_FINAL");
        m.put("L035","PRODUCT_ACTIVE");
        m.put("L036","PRODUCT_INACTIVE");
        m.put("L037","PRODUCT_ACTIVE");
        m.put("L038","PRODUCT_INACTIVE");
        m.put("L039","PRODUCT_WRONG_TENANT");
        m.put("L040","NO_PRODUCT");
        m.put("L041","PRODUCT_ACTIVE");
        m.put("L042","MISSING_PRODUCT_KEY");
        m.put("L043","PRODUCT_WRONG_TENANT");
        m.put("L044","PRODUCT_ACTIVE");
        m.put("L045","NO_ORDER");
        m.put("L046","MISSING_ORDER_KEY");
        m.put("L047","UNKNOWN_PRODUCT_NOT_FINAL");
        m.put("L048","PRODUCT_INACTIVE");
        m.put("L049","TENANT_ORDER_MISMATCH");
        m.put("L050","NO_ORDER");
        return Map.copyOf(m);
    }

    static boolean effective(CustomerVersion c,int day) {
        return c.validFrom()<=day
            && (c.validTo()==null || day<c.validTo());
    }

    static String orderStatus(
        Order o,List<CustomerVersion> history,
        Map<String,String> states
    ) {
        if (o.customer()==null) {
            return "MISSING_CUSTOMER_KEY";
        }
        String state=states.get(o.snapshot());
        if (state==null) {
            return "REFERENCE_SNAPSHOT_MISSING";
        }
        if (!"FINAL".equals(state)) {
            return "UNKNOWN_REFERENCE_NOT_FINAL";
        }

        List<CustomerVersion> same=new ArrayList<>();
        List<CustomerVersion> matched=new ArrayList<>();
        for (CustomerVersion c:history) {
            if (o.tenant().equals(c.tenant())
                    && o.customer().equals(c.id())) {
                same.add(c);
                if (effective(c,o.asOfDay())) {
                    matched.add(c);
                }
            }
        }

        if (matched.size()>1) {
            return "AMBIGUOUS_EFFECTIVE";
        }
        if (matched.size()==1) {
            return "ACTIVE".equals(matched.get(0).lifecycle())
                ?"MATCH_ACTIVE":"MATCH_INACTIVE";
        }

        if (same.isEmpty()) {
            boolean otherTenant=false;
            for (CustomerVersion c:history) {
                if (o.customer().equals(c.id())
                    && !o.tenant().equals(c.tenant())) {
                    otherTenant=true;
                    break;
                }
            }
            return otherTenant?"WRONG_TENANT":"NO_REFERENCE";
        }

        boolean hasPast=false,hasFuture=false;
        for (CustomerVersion c:same) {
            if (c.validTo()!=null
                && c.validTo()<=o.asOfDay()) hasPast=true;
            if (c.validFrom()>o.asOfDay()) hasFuture=true;
        }
        if (hasPast && hasFuture) return "TEMPORAL_GAP";
        if (hasFuture) return "NOT_YET_EFFECTIVE";
        if (hasPast) return "EXPIRED_REFERENCE";
        return "UNCLASSIFIED_TEMPORAL";
    }

    static String lineStatus(
        Line l,Map<String,Order> byOrder,
        List<Product> catalog,
        Map<String,String> states
    ) {
        if (l.orderId()==null) return "MISSING_ORDER_KEY";
        Order parent=byOrder.get(l.orderId());
        if (parent==null) return "NO_ORDER";

        if (!l.tenant().equals(parent.tenant())) {
            return "TENANT_ORDER_MISMATCH";
        }
        if (l.productId()==null) return "MISSING_PRODUCT_KEY";

        String state=states.get(l.snapshot());
        if (state==null) return "PRODUCT_SNAPSHOT_MISSING";
        if (!"FINAL".equals(state)) {
            return "UNKNOWN_PRODUCT_NOT_FINAL";
        }

        Product exact=null;
        boolean otherTenant=false;
        for (Product p:catalog) {
            if (!l.productId().equals(p.id())) continue;
            if (l.tenant().equals(p.tenant())) {
                exact=p;
            } else {
                otherTenant=true;
            }
        }

        if (exact!=null) {
            return "ACTIVE".equals(exact.status())
                ?"PRODUCT_ACTIVE":"PRODUCT_INACTIVE";
        }
        return otherTenant?"PRODUCT_WRONG_TENANT":"NO_PRODUCT";
    }

    static Map<String,Order> byOrderId(List<Order> source) {
        Map<String,Order> result=new LinkedHashMap<>();
        for (Order o:source) {
            Order previous=result.putIfAbsent(o.id(),o);
            if (previous!=null && !previous.equals(o)) {
                throw new IllegalStateException(
                    "Conflicting order ID "+o.id());
            }
        }
        return Map.copyOf(result);
    }

    static List<Order> deduplicateDeliveries(
        List<Order> physicalDeliveries
    ) {
        Map<String,Order> byId=new LinkedHashMap<>();
        for (Order o:physicalDeliveries) {
            Order old=byId.putIfAbsent(o.id(),o);
            if (old!=null && !old.equals(o)) {
                throw new IllegalStateException(
                    "Replay payload conflict "+o.id());
            }
        }
        return List.copyOf(byId.values());
    }

    static void assertCount(
        Map<String,Integer> actual,String status,int expected
    ) {
        require(actual.getOrDefault(status,0)==expected,
            "Unexpected count "+status+" expected "+expected
            +" got "+actual.getOrDefault(status,0));
    }

    static void negativeTests(
        List<CustomerVersion> customers,
        List<Product> products,
        List<Order> orders,
        List<Line> lines
    ) {
        Map<String,String> states=snapshotStates();
        Map<String,Order> byId=byOrderId(orders);

        Order boundary=new Order(
            "X001","TEST","WEB","T1","C001",
            20,"C_FIN",1000);
        require("MATCH_ACTIVE".equals(
            orderStatus(boundary,customers,states)),
            "End-exclusive SCD2 boundary day20");

        Order overlapping=new Order(
            "X002","TEST","WEB","T1","C006",
            20,"C_FIN",1000);
        require("AMBIGUOUS_EFFECTIVE".equals(
            orderStatus(overlapping,customers,states)),
            "Overlapping versions must not be arbitrarily picked");

        Order gap=new Order(
            "X003","TEST","WEB","T1","C012",
            10,"C_FIN",1000);
        require("TEMPORAL_GAP".equals(
            orderStatus(gap,customers,states)),
            "Temporal gap at closed upper bound");

        Order pending=new Order(
            "X004","TEST","WEB","T1","C999",
            12,"C_WAIT",1000);
        require("UNKNOWN_REFERENCE_NOT_FINAL".equals(
            orderStatus(pending,customers,states)),
            "Do not claim orphan on PENDING snapshot");

        Order missingPending=new Order(
            "X005","TEST","WEB","T1",null,
            12,"C_WAIT",1000);
        require("MISSING_CUSTOMER_KEY".equals(
            orderStatus(missingPending,customers,states)),
            "Missing source FK takes precedence over finality");

        Order wrongTenant=new Order(
            "X006","TEST","WEB","T1","C009",
            12,"C_FIN",1000);
        require("WRONG_TENANT".equals(
            orderStatus(wrongTenant,customers,states)),
            "Tenant boundary must not be crossed");

        Line missingOrder=new Line(
            "X101","O999","T1","P001","P_FIN",1,5000);
        require("NO_ORDER".equals(
            lineStatus(missingOrder,byId,products,states)),
            "Active product cannot fix missing parent order");

        Line badTenant=new Line(
            "X102","O025","T1","P001","P_FIN",1,5000);
        require("TENANT_ORDER_MISMATCH".equals(
            lineStatus(badTenant,byId,products,states)),
            "Do not accept product on wrong order tenant");

        Line pendingProduct=new Line(
            "X103","O001","T1","P003","P_WAIT",1,5000);
        require("UNKNOWN_PRODUCT_NOT_FINAL".equals(
            lineStatus(pendingProduct,byId,products,states)),
            "Pending product catalog not authoritative");

        Line missingProduct=new Line(
            "X104","O001","T1",null,"P_WAIT",1,5000);
        require("MISSING_PRODUCT_KEY".equals(
            lineStatus(missingProduct,byId,products,states)),
            "NULL product FK takes precedence over pending");

        List<Order> retries=new ArrayList<>(orders);
        retries.add(orders.get(0));
        require(deduplicateDeliveries(retries).size()==36,
            "Identical physical retry must not count twice");

        Order first=orders.get(0);
        retries.add(new Order(
            first.id(),first.batch(),first.source(),
            first.tenant(),first.customer(),first.asOfDay(),
            first.snapshot(),first.amountVnd()+1));
        boolean rejected=false;
        try {
            deduplicateDeliveries(retries);
        } catch (IllegalStateException expected) {
            rejected=true;
        }
        require(rejected,
            "Conflicting payload of same logical order rejects");
    }

    static void goldenTest() {
        List<CustomerVersion> history=customers();
        List<Product> catalog=products();
        List<Order> orders=orders();
        List<Line> lines=lines();
        Map<String,String> snapshots=snapshotStates();
        Map<String,String> orderGold=goldenOrders();
        Map<String,String> lineGold=goldenLines();
        Map<String,Order> parent=byOrderId(orders);

        require(history.size()==16 && catalog.size()==8
                && orders.size()==36 && lines.size()==50
                && snapshots.size()==4,
            "Source population mismatch");
        require(orderGold.size()==36 && lineGold.size()==50,
            "Golden population mismatch");

        Map<String,Integer> orderCounts=new HashMap<>();
        Map<String,Integer> lineCounts=new HashMap<>();
        Map<String,Integer> batchCounts=new HashMap<>();
        Set<String> orderKeys=new HashSet<>();
        Set<String> lineKeys=new HashSet<>();
        long orderAmount=0,lineAmount=0,bothActiveAmount=0;
        int bothActive=0,productActive=0;

        for (Order o:orders) {
            require(orderKeys.add(o.id()),"Duplicate order ID");
            batchCounts.merge(o.batch(),1,Integer::sum);
            String actual=orderStatus(o,history,snapshots);
            require(Objects.equals(orderGold.get(o.id()),actual),
                "Golden mismatch for order "+o.id());
            orderCounts.merge(actual,1,Integer::sum);
            orderAmount+=o.amountVnd();
        }

        for (Line l:lines) {
            require(lineKeys.add(l.id()),"Duplicate line ID");
            String actual=lineStatus(l,parent,catalog,snapshots);
            require(Objects.equals(lineGold.get(l.id()),actual),
                "Golden mismatch for line "+l.id());
            lineCounts.merge(actual,1,Integer::sum);
            long amount=(long)l.quantity()*l.unitPriceVnd();
            lineAmount+=amount;

            if ("PRODUCT_ACTIVE".equals(actual)) {
                productActive++;
                Order o=parent.get(l.orderId());
                require(o!=null,"Active product line missing order");
                if ("MATCH_ACTIVE".equals(
                    orderStatus(o,history,snapshots))) {
                    bothActive++;
                    bothActiveAmount+=amount;
                }
            }
        }

        assertCount(orderCounts,"MATCH_ACTIVE",14);
        assertCount(orderCounts,"MATCH_INACTIVE",3);
        assertCount(orderCounts,"NOT_YET_EFFECTIVE",2);
        assertCount(orderCounts,"EXPIRED_REFERENCE",1);
        assertCount(orderCounts,"TEMPORAL_GAP",1);
        assertCount(orderCounts,"AMBIGUOUS_EFFECTIVE",2);
        assertCount(orderCounts,"WRONG_TENANT",3);
        assertCount(orderCounts,"NO_REFERENCE",3);
        assertCount(orderCounts,"MISSING_CUSTOMER_KEY",3);
        assertCount(orderCounts,"UNKNOWN_REFERENCE_NOT_FINAL",4);

        assertCount(lineCounts,"PRODUCT_ACTIVE",29);
        assertCount(lineCounts,"PRODUCT_INACTIVE",5);
        assertCount(lineCounts,"PRODUCT_WRONG_TENANT",4);
        assertCount(lineCounts,"NO_PRODUCT",3);
        assertCount(lineCounts,"MISSING_PRODUCT_KEY",2);
        assertCount(lineCounts,"UNKNOWN_PRODUCT_NOT_FINAL",3);
        assertCount(lineCounts,"NO_ORDER",2);
        assertCount(lineCounts,"MISSING_ORDER_KEY",1);
        assertCount(lineCounts,"TENANT_ORDER_MISMATCH",1);

        require(orderCounts.values().stream()
                .mapToInt(Integer::intValue).sum()==36,
            "Order conservation");
        require(lineCounts.values().stream()
                .mapToInt(Integer::intValue).sum()==50,
            "Line conservation");
        require(batchCounts.get("B01")==12
                && batchCounts.get("B02")==12
                && batchCounts.get("B03")==12,
            "Three source batches must have 12 orders each");
        require(orderAmount==4_266_000L
                && lineAmount==750_750L,
            "Amount should be summed at correct grain");
        require(productActive==29 && bothActive==14
                && bothActiveAmount==164_750L,
            "Customer + product joint eligibility");

        List<Order> shuffled=new ArrayList<>(orders);
        Collections.reverse(shuffled);
        for (Order o:shuffled) {
            require(Objects.equals(orderGold.get(o.id()),
                orderStatus(o,history,snapshots)),
                "Order input order must not change classification");
        }

        List<Line> lineReverse=new ArrayList<>(lines);
        Collections.reverse(lineReverse);
        for (Line l:lineReverse) {
            require(Objects.equals(lineGold.get(l.id()),
                lineStatus(l,parent,catalog,snapshots)),
                "Line input order must not change classification");
        }

        negativeTests(history,catalog,orders,lines);
        System.out.println(
            "sources customer_versions=16 products=8 "
            +"orders=36 lines=50 snapshots=4");
        System.out.println(
            "orders MATCH_ACTIVE=14 MATCH_INACTIVE=3 "
            +"PENDING=4 MISSING_KEY=3");
        System.out.println(
            "lines PRODUCT_ACTIVE=29 NO_ORDER=2 "
            +"PENDING_PRODUCT=3");
        System.out.println(
            "order_amount_vnd=4266000 line_amount_vnd=750750");
        System.out.println(
            "both_active_lines=14 both_active_line_vnd=164750");
        System.out.println("Goldens G01-G90 PASS");
    }

    public static void main(String[] args) {
        goldenTest();
    }
}
~~~

### 14.3. Đầu ra kỳ vọng, không phải log runtime

~~~text
sources customer_versions=16 products=8 orders=36 lines=50 snapshots=4
orders MATCH_ACTIVE=14 MATCH_INACTIVE=3 PENDING=4 MISSING_KEY=3
lines PRODUCT_ACTIVE=29 NO_ORDER=2 PENDING_PRODUCT=3
order_amount_vnd=4266000 line_amount_vnd=750750
both_active_lines=14 both_active_line_vnd=164750
Goldens G01-G90 PASS
~~~

Người học có thể lưu class thành `RelationProfileLab.java` và chạy với Java 17 ở bước thực hành. Một số print lines chỉ hiển thị các totals nổi bật; **assertions đã kiểm đầy đủ tất cả 86 per-ID statuses và các tổng**. Khi có mismatch, giữ nguyên golden, tra rule version/snapshot/source row và phân tích vì sao khác trước khi cập nhật expected.

### 14.4. Giới hạn và mở rộng production

- Chương trình dùng List nhỏ trong bộ nhớ, **không phải** giải pháp tối ưu để profile hàng tỷ rows; production có thể dùng SQL phân vùng, partition-pruned JOIN, checkpoint/replay và incremental profiling.
- `CustomerVersion` chỉ chứa ngày logic nguyên, không xử lý timezone/DST hay ngày hiệu lực chồng lấn nhiều tenant/country khác nhau.
- Snapshot FINAL/PENDING được tin theo manifest giả lập; production cần authoritative catalog, source event lineage, checksum/cutoff và reference SLA.
- Product catalog được giả định unique per tenant/product; nếu multi-version product phải kiểm as-of/fan-out.
- Một outcome chính có thể che các lỗi thứ cấp. Issue ledger nên lưu reason codes có thứ tự cùng all observed evidence.
- Một verified relation không chứng minh toàn bộ consistency/accuracy về amount hoặc owner-approved release.
- **Không chạy JOIN trên những nguồn thiếu quyền và không dùng customer/order IDs thật trong logs công khai**; cần bảo vệ PII và RBAC.
- Bộ dữ liệu không chứa physical retry của lines, nhưng negative test của orders minh họa idempotency; production cần idempotency cho **cả order và line IDs/revisions**.

## 15. Truy vấn điều tra bổ sung và đối soát theo grain

### 15.1. Kiểm số reference matches không làm nhân orders

~~~sql
SELECT
    COUNT(*) AS evidence_rows,
    COUNT(DISTINCT order_id) AS unique_order_ids,
    SUM(order_amount_vnd) AS source_order_amount
FROM dq_prof_order_evidence;
~~~

Kỳ vọng 36/36/4.266.000. Nếu `evidence_rows>36`, một join/reference đã gây fan-out; phải sửa mô hình thay vì dùng DISTINCT cuối pipeline làm "giải pháp".

### 15.2. Thống kê rủi ro với từng nguyên nhân

~~~sql
SELECT
    relationship_status,
    COUNT(*) AS affected_orders,
    SUM(order_amount_vnd) AS affected_order_vnd
FROM dq_prof_order_assessed
WHERE relationship_status NOT IN ('MATCH_ACTIVE')
GROUP BY relationship_status
ORDER BY affected_orders DESC,relationship_status;
~~~

**Không** gọi tổng của query này là lost revenue: orders có reference PENDING có thể được phục hồi, đơn khách hàng INACTIVE có thể hợp lệ theo ngữ cảnh, và source order amount chưa được đối chiếu với authoritative ledger.

### 15.3. Đếm line theo status parent customer, không fan-out

~~~sql
SELECT
    COALESCE(o.relationship_status,'PARENT_ABSENT')
        AS parent_customer_status,
    l.relationship_status AS product_relation_status,
    COUNT(*) AS line_count
FROM dq_prof_line_assessed AS l
LEFT JOIN dq_prof_order_assessed AS o
  ON o.order_id=l.order_id
GROUP BY
    COALESCE(o.relationship_status,'PARENT_ABSENT'),
    l.relationship_status
ORDER BY parent_customer_status,product_relation_status;
~~~

Giữ **50 dòng hàng**, không nhân bởi customer history. Mẫu số theo raw line; một order có nhiều lines được đếm nhiều lần trong câu hỏi **line-level**, nhưng khi muốn tính unique impacted orders phải dùng `COUNT(DISTINCT order_id)` với điều kiện khóa order hợp lệ.

### 15.4. Những biến thể JOIN dễ tạo false success

- Dùng `COALESCE(customer_id,'UNKNOWN')` và trong reference có khách hàng giả tên UNKNOWN → NULL key vô tình thành MATCH.
- `LEFT JOIN c ON o.customer_id=c.customer_id` không kèm tenant → wrong-tenant trở thành match.
- `JOIN c ON valid_from<=current_date AND current_date<valid_to` thay vì business as-of → lịch sử bị đánh giá theo ngày chạy.
- `ROW_NUMBER ORDER BY updated_at DESC=1` để loại overlap mà chưa có quyền business chọn winner → che lỗi SCD2.
- Loại `WHERE reference_state='FINAL'` trước khi tính source denominator → tất cả pending biến mất.
- Dùng `COUNT(*)` sau LEFT JOIN để đếm matches thay vì `COUNT(c.customer_version)` → unmatched vẫn đếm là1 null-extended row.
- Join product trước parent order rồi chỉ nhìn sản phẩm ACTIVE → L045/L049 được coi hợp lệ sai.
- Lấy newest current catalog thay cho as-of reference khi customer đã đổi trạng thái → historical false orphan.



### 15.5. Không tạo metric labels quá nhiều giá trị

Metric labels tốt: dataset, tenant type/cohort, source, reference type, status, rule version, window, owner team. Không gắn customer_id, order_id, line_id, raw payload, email/PII làm label; drill-down qua **secure issue ledger** có RBAC, redaction, TTL và audit.

## 16. Khi nào có thể gọi một bản ghi là orphan?

### 16.1. Phải xác định đủ ba điều kiện

Trong bài này, **orphan nghiêm ngặt** là một bản ghi có FK bắt buộc **khác NULL**, nguồn tham chiếu **FINAL**, nhưng **không tìm được bản ghi cha hợp lệ trong namespace đã ký hợp đồng**. Với quan hệ orders→customer, câu hỏi có ít nhất hai cách diễn đạt:

1. **Key absence trong đúng tenant:** không thấy customer ID ở bất kỳ SCD2 version cùng tenant nào. Có **6 orders** thuộc nhóm này, nhưng trong đó3 sai tenant và3 không có reference ở mọi tenant.
2. **Strict NO_REFERENCE across all tenants:** không thấy cùng customer ID ở bất cứ namespace nào trong fixture đã FINAL. Chỉ **3 orders: O012,O024,O031**.

Chọn định nghĩa nào phụ thuộc câu hỏi:
- **Để kiểm toàn vẹn nguồn production:** wrong-tenant cũng là reference failure và cần sửa.
- **Để điều tra nguồn master thực sự thiếu ID:** nhóm NO_REFERENCE cần được tách riêng.
- **Để đánh giá as-of relationship:** còn phải xét phiên bản future/expired/gap/overlap.
- **Để tính sự cố dữ liệu đã được chứng minh:** phải có finality và quyền tham chiếu, không lấy PENDING làm NO_REFERENCE.

### 16.2. Phân tầng kiểm theo điều kiện

~~~sql
SELECT
   CASE
     WHEN relationship_status='MISSING_CUSTOMER_KEY'
       THEN 'SOURCE_KEY_MISSING'
     WHEN relationship_status='UNKNOWN_REFERENCE_NOT_FINAL'
       THEN 'REFERENCE_UNDECIDABLE'
     WHEN relationship_status IN (
       'NO_REFERENCE','WRONG_TENANT'
     ) THEN 'KEY_NOT_LINKABLE_IN_TENANT'
     WHEN relationship_status IN (
       'NOT_YET_EFFECTIVE','EXPIRED_REFERENCE',
       'TEMPORAL_GAP'
     ) THEN 'KEY_EXISTS_BUT_NOT_EFFECTIVE'
     WHEN relationship_status='AMBIGUOUS_EFFECTIVE'
       THEN 'MULTIPLE_EFFECTIVE_REFERENCES'
     WHEN relationship_status='MATCH_INACTIVE'
       THEN 'BUSINESS_INACTIVE'
     WHEN relationship_status='MATCH_ACTIVE'
       THEN 'ONE_ACTIVE_REFERENCE'
     ELSE 'UNCLASSIFIED_OR_EVALUATOR_ERROR'
   END AS investigation_bucket,
   COUNT(*) AS orders
FROM dq_prof_order_assessed
GROUP BY investigation_bucket
ORDER BY investigation_bucket;
~~~

Kỳ vọng các nhóm lần lượt (theo tên bucket) là **3 missing key, 4 reference undecidable, 6 key-not-linkable, 4 key-exists-not-effective, 2 multiple, 3 inactive, 14 one-active**; tổng36. Đây là **phân nhóm nguyên nhân**, không phải một tỷ lệ pass/fail tổng hợp được phép dùng để chặn ngay.

### 16.3. Sai lầm “có customer_id thì phải có customer record”

Một số source là eventual-consistency: đơn hàng đã committed nhưng customer master cập nhật theo CDC và còn lag. Nếu lookup tại một snapshot chưa FINAL, bản ghi không thấy **chưa** chứng minh orphan. Lộ trình đúng:

1. Đo source watermark và reference snapshot coverage.
2. Kiểm tenant/namespace mapping và as-of business time.
3. Nếu reference chưa FINAL, trả UNKNOWN/WAIT, không trả PASS.
4. Đặt grace window và owner cho quá hạn; tránh giữ vô thời hạn.
5. Khi reference FINAL, đánh giá lại theo snapshot mới, ghi phiên bản quyết định.
6. Nếu NO_REFERENCE xác nhận, yêu cầu source/master owner xác minh key, merge, deletion hoặc lỗi ingest.
7. Chỉ áp dụng quarantine/replay/correction khi có policy và quyền nghiệp vụ.

## 17. Kiểm chứng SCD2, temporal joins và xử lý dữ liệu đến muộn

### 17.1. Cận thời gian không được nhập nhằng

SCD2 dùng **[valid_from,valid_to)**:
- `[0,20)` bao gồm0, không bao gồm20;
- `[20,+∞)` bao gồm20;
- Vì vậy hai phiên bản C001 liền kề **không** chồng lấn.
- C006 v1 đến30, v2 bắt đầu20 → ngày20–29 có hai matches.
- C012 v1 kết thúc10, v2 bắt đầu20 → ngày10–19 không có match.

Không lấy current date hoặc ingestion date làm thay thế cho `as_of_day`. Với timestamp thật phải thống nhất **timezone, DST, timestamp precision, event-time vs system-time, inclusive/exclusive boundary**.

### 17.2. Trường hợp SCD2 sai nhưng SQL JOIN vẫn chạy được

| Case | SQL JOIN có thể xảy ra | Phân loại đúng |
|---|---|---|
| C001 ngày20 | Một match v2 nếu cận đúng | MATCH_ACTIVE |
| C006 ngày25 | Hai effective matches | AMBIGUOUS_EFFECTIVE |
| C012 ngày15 | Zero effective dù có key | TEMPORAL_GAP |
| C004 ngày5 | Có key nhưng future-only | NOT_YET_EFFECTIVE |
| C005 ngày20 | Có key nhưng expired-only | EXPIRED_REFERENCE |
| C003 ngày8 | Một effective row INACTIVE | MATCH_INACTIVE |
| C009 trong order T1 | T2 có key; T1 không | WRONG_TENANT |
| Customer snapshot PENDING | Có thể JOIN thử ra kết quả | UNKNOWN_NOT_FINAL |

Lấy `MAX(valid_from)` làm winner khi có overlap sẽ làm mất dấu chứng cứ. Nếu nghiệp vụ cho phép record ưu tiên, quy tắc winner phải được **ký hợp đồng và version hóa**, không tự áp trong profiling.

### 17.3. Bắt lỗi quan hệ có nhiều phiên bản ngay từ reference

Một truy vấn phụ trợ phát hiện các customer có hơn một version cùng tenant/key, chưa xét overlap:

~~~sql
SELECT
    tenant_id,customer_id,
    COUNT(*) AS version_rows,
    COUNT(DISTINCT customer_version)
      AS distinct_technical_versions
FROM dq_prof_customer_history
GROUP BY tenant_id,customer_id
HAVING COUNT(*)>1
ORDER BY tenant_id,customer_id;
~~~

Kỳ vọng **T1/C001=2, T1/C006=2, T1/C012=2**. Đây **không phải** ba lỗi SCD2: C001 có hai phiên bản liền kề là hợp lệ; C006 overlap và C012 gap phải xác minh riêng bằng các cận thời gian. **Version count>1 không đồng nghĩa ambiguity**.

### 17.4. Một số biến thể production cần thêm contract

- **Soft delete:** một customer hợp lệ lúc bán nhưng nay bị xóa; JOIN hiện tại có thể false orphan.
- **Customer merge:** alias/survivor ID cần mapping authoritative cùng as-of time.
- **Event correction:** source sửa customer_id sau đó; giữ cả original/corrected revision để đối soát.
- **GDPR/retention:** master không còn PII; có thể cần tombstone/hashed surrogate thay vì giữ hồ sơ cá nhân.
- **Multitenant:** customer_id có thể trùng qua tenant; join không được bỏ tenant predicate.
- **Reference split-brain:** hai source replicas đều ghi FINAL nhưng checksum/partitions khác nhau.
- **Late event:** một order có event time quá khứ đến muộn; không so theo current SCD2 row.
- **One-to-many:** một order có nhiều lines là bình thường; chỉ số cardinality phải đặt đúng grain.

## 18. Tạo issue ledger để giám sát nhưng không tự sửa nguồn

### 18.1. Một ledger hợp nhất vẫn giữ entity grain

~~~sql
CREATE TEMP VIEW dq_prof_issue_ledger AS
SELECT
    'ORDER'::TEXT AS entity_type,
    order_id AS entity_id,
    batch_id,
    source_system,
    tenant_id,
    relationship_status AS reason_code,
    customer_snapshot_id AS reference_snapshot,
    order_amount_vnd AS amount_at_entity_grain_vnd
FROM dq_prof_order_assessed

UNION ALL

SELECT
    'LINE'::TEXT AS entity_type,
    l.line_id AS entity_id,
    o.batch_id,
    o.source_system,
    l.tenant_id,
    l.relationship_status AS reason_code,
    l.product_snapshot_id AS reference_snapshot,
    l.line_amount_vnd AS amount_at_entity_grain_vnd
FROM dq_prof_line_assessed AS l
LEFT JOIN dq_prof_orders AS o
  ON o.order_id=l.order_id;
~~~

Kỳ vọng **86 issue/evaluation rows** (36 ORDER +50 LINE). Dù tên là issue ledger, trong bài nó giữ cả MATCH_ACTIVE/PRODUCT_ACTIVE để bảo toàn denominator; deployment thực tế có thể tách immutable outcome ledger và diagnostic sampled issue details, nhưng **counters không được lấy từ sampled-only rows**.

**Không SUM 86 dòng amount** thành một con số doanh thu: cột amount chứa **order amounts** ở một grain và **line amounts** ở grain khác, có thể đếm trùng cùng giao dịch. Chỉ aggregate theo entity_type nếu hợp đồng metric cho phép.

### 18.2. Tách các metrics theo entity type

~~~sql
SELECT
    entity_type,reason_code,
    COUNT(*) AS entity_rows,
    SUM(amount_at_entity_grain_vnd)
        AS value_at_this_entity_grain_vnd
FROM dq_prof_issue_ledger
GROUP BY entity_type,reason_code
ORDER BY entity_type,reason_code;

SELECT
    entity_type,
    COUNT(*) AS evaluated_rows,
    COUNT(DISTINCT entity_id) AS unique_ids
FROM dq_prof_issue_ledger
GROUP BY entity_type
ORDER BY entity_type;
~~~

Kỳ vọng: `LINE 50/50, ORDER 36/36`. Với lines không có parent (L045/L046/L050), source_system/batch_id trong ledger có thể NULL, do đã không có order để tra. Trong production, line raw source nên **tự có source/batch metadata**, tránh phụ thuộc toàn bộ vào parent lookup. Tuy nhiên NULL metadata phải được ghi nhận rõ thay vì gán sang một batch tùy ý.

### 18.3. Những alert có ích

- Source batch count giảm so manifest dù % orphan không tăng.
- Customer snapshot PENDING quá grace SLA hoặc backlog ngày càng lớn.
- NO_REFERENCE mới tăng mạnh sau upstream deployment hoặc CDC outage.
- WRONG_TENANT tăng theo tenant/source, có rủi ro identity misrouting.
- AMBIGUOUS_EFFECTIVE tăng sau SCD2 merge/bulk update.
- Product snapshot PENDING khiến nhiều lines UNKNOWN, không báo 100% PASS.
- Line NO_ORDER tăng sau thay đổi ingest ordering.
- Evaluator error, query timeout hoặc issue ledger write lag khiến **status outputs thiếu**, không phải "không có lỗi".

Các alerts nên có **owner, severity, runbook link và threshold theo source**. Không gửi raw customer identifiers làm dashboard label; dùng tokenized evidence pointer trong hệ thống có quyền.

## 19. Mở rộng hiệu năng và tránh fan-out ở quy mô lớn

### 19.1. Index chỉ có ích khi đúng predicate

Ví dụ index cho bản thực hành PostgreSQL:

~~~sql
CREATE INDEX dq_prof_hist_lookup_idx
    ON dq_prof_customer_history (
       tenant_id,customer_id,valid_from_day,valid_to_day
    );

CREATE INDEX dq_prof_lines_parent_idx
    ON dq_prof_order_lines(order_id);

CREATE INDEX dq_prof_lines_product_lookup_idx
    ON dq_prof_order_lines(tenant_id,product_id);

CREATE INDEX dq_prof_products_id_lookup_idx
    ON dq_prof_products(product_id);

ANALYZE dq_prof_customer_history;
ANALYZE dq_prof_products;
ANALYZE dq_prof_orders;
ANALYZE dq_prof_order_lines;
~~~

Các index này dùng trong **TEMP session** để học; source nhỏ chỉ36/50 rows nên query planner có thể chọn sequential scan là hợp lý. Không tuyên bố index tạo speedup nếu chưa đo. Production cần benchmark trên data volume/source skew thật, partition pruning, index coverage, reference version cardinality và plan stability.

### 19.2. EXPLAIN một truy vấn SELECT ở boundary rõ ràng

~~~sql
EXPLAIN (ANALYZE,BUFFERS)
SELECT
   relationship_status,
   COUNT(*) AS source_orders
FROM dq_prof_order_assessed
GROUP BY relationship_status;
~~~

Mẫu này **chạy query thật để đo**, nên khi thực hành chỉ dùng trên TEMP fixture. Đối với UPDATE/DELETE hoặc function có side effect, `EXPLAIN ANALYZE` vẫn thực thi hành động và không được dùng tùy tiện trên production. Trong bài **không có log chạy thật**, vì vậy không điền số latency/CPU/DB buffers giả.

### 19.3. Kỹ thuật cho dữ liệu lớn

- **Snapshot/profile theo partition:** tính ratio và reason counts theo tenant/source/day, có manifest và cutoff.
- **Incremental updates:** chỉ đánh giá order/line bị tác động bởi source change hoặc reference version change; lưu affected-key set và snapshot provenance.
- **Hash join/preaggregate:** tính reference effective cardinality trước khi join nếu dùng warehouse; không join toàn bộ SCD2 history vào billions of facts rồi DISTINCT.
- **Temporal index/range:** với timestamp thật, cân nhắc PostgreSQL range types, GiST và exclusion constraints; vẫn cần xử lý nguồn lịch sử lỗi hiện hữu.
- **Bloom filters/candidate key lookup:** giảm I/O nhưng không dùng xác suất false positive để kết luận reference tồn tại nếu quality yêu cầu exact key.
- **Batch lookups/cache:** cache phải keyed theo tenant/customer/as-of/ref-version; cache theo customer ID đơn lẻ gây sai tenant và time.
- **Backpressure và timeout:** khi reference không sẵn sàng, status phải UNKNOWN/ERROR, không tự FAIL/NO_REFERENCE.
- **Sampling:** dùng để ước lượng phân phối/điều tra; không dùng sample để khẳng định **toàn bộ** orphan count hoặc độ đầy đủ manifest.
- **Source skew:** một tenant có nhiều versions hay một product hot key có thể tạo fan-out hoặc partition hotspot.
- **Resource guardrails:** giới hạn queue, concurrent lookups, memory của key-state và retention issue details.

### 19.4. Tránh tối ưu sai mục tiêu

Một phiên bản “nhanh hơn” có thể:
- Chỉ JOIN trên matched customers nên bỏ qua missing source.
- Dùng latest SCD2 version nên bỏ qua overlap.
- Bỏ tenant condition và tăng match rate giả.
- Đổi UNKNOWN_REFERENCE thành PASS để tránh chờ.
- Bỏ dòng hàng thiếu order nên giảm source denominator.
- Dùng DISTINCT hoặc GROUP BY order_id trước khi đếm lines.
- Chỉ lưu sampled issue rows và báo đó là toàn bộ violations.

Vì vậy, mọi optimization cần **same source snapshots, same grain, same per-ID reason vectors và full output coverage** trước khi công bố tốc độ.

## 20. Vận hành remediation và quyền quyết định

### 20.1. Bảng phân công theo root cause

| Reason / triệu chứng | Owner đề xuất | Hành động an toàn |
|---|---|---|
| Missing customer/product/order key | Source producer + data steward | Xác minh field contract/applicability, correction |
| NO_REFERENCE at FINAL | Reference master owner | Kiểm source master, CDC/manifest, deletion/merge |
| WRONG_TENANT | Identity/source owner + security | Kiểm namespace mapping, phòng data leakage |
| NOT_YET_EFFECTIVE | Temporal contract owner | Kiểm event-as-of và reference start boundary |
| EXPIRED_REFERENCE | Master lifecycle owner | Kiểm end boundary, retroactive corrections |
| TEMPORAL_GAP | SCD2 history owner | Khắc phục version interval có audit |
| AMBIGUOUS_EFFECTIVE | Master history owner | Không tự chọn winner, sửa overlap |
| MATCH_INACTIVE/PRODUCT_INACTIVE | Business product owner | Định nghĩa business applicability theo as-of |
| UNKNOWN_NOT_FINAL | Reference pipeline/SRE | Đo watermark, finality, grace, escalation |
| NO_ORDER / tenant-order mismatch | Ingestion/source owner | Kiểm ordering, FK identity, replay |
| Missing outcomes / fan-out | DQ implementation owner | Kiểm join cardinality, evaluator coverage |
| False orphan confirmed | Incident commander + steward | Source snapshot RCA, versioned re-evaluation |

### 20.2. Một quy trình xử lý có kiểm soát

1. Ghi source/order/line logical IDs, snapshot versions và reason-code hiện tại.
2. Kiểm manifest completeness, event grain, retries và cardinality outputs.
3. Tra evidence: FK source, tenant, reference-key candidates, as-of và FINAL/PENDING.
4. Phân biệt **known defect** với **not yet decidable**.
5. Phân nhóm theo source/tenant/day/campaign và severity.
6. Lấy mẫu đã redact và xác minh độc lập với source/master owner.
7. Nếu snapshot PENDING, chờ đến grace deadline; không tự edit reference flag.
8. Nếu sai tenant, xem xét exposure/security scope và hệ quả downstream.
9. Nếu SCD2 overlap/gap, mở ticket history contract và sửa versioned truth, không update không audit.
10. Nếu source thiếu key, producer sửa record hoặc business owner cấp exemption theo chính sách.
11. Re-evaluate trên authoritative snapshot **mới**, lưu old/new decisions và cutoff.
12. Reconcile counts/amounts/consumer output sau correction và replay.
13. Nếu có dữ liệu held/quarantined, release theo **quyền** và idempotent key, không auto publish toàn bộ.
14. Đo post-fix stability và SLA backlog/age, không chỉ số lỗi hiện tại.
15. Đóng incident khi owner sign-off, source references consistent và có lịch review tiếp theo.

### 20.3. Phương án để hạn chế false blocks

Ở bước **khảo sát dữ liệu**, findings chưa nên trực tiếp chặn:
- NO_REFERENCE tại FINAL có thể là lỗi thật, nhưng cần xét retention/merges/source corrections.
- WRONG_TENANT có severity cao nhưng không đồng nghĩa có quyền tiết lộ cross-tenant identity cho người điều tra không có thẩm quyền.
- AMBIGUOUS_EFFECTIVE có rủi ro nhân bản hàng; ưu tiên ngăn derived aggregates bị publish sai trong **action router có quyền**, không để evaluator tự sửa history.
- UNKNOWN_REF quá hạn cần alert và hold/retry policy, không tự “cho qua” để đẹp dashboard.
- MATCH_INACTIVE có thể hợp lệ trong đơn hàng lịch sử; dùng business effective status, không áp current customer status tùy tiện.

Quyết định **SHADOW/CANARY/ENFORCE**, dữ liệu bị hold/quarantine và rollback là phần governance riêng, yêu cầu business owner/steward/SRE phê duyệt. Bộ profiling này tạo bằng chứng; nó không tự tạo phê duyệt hoặc cập nhật trạng thái downstream.

## 21. Bài tập thực hành A–AD có lời giải

### Bài tập A — Xác định grain đúng

Fixture có 36 đơn hàng, 50 dòng hàng, 16 phiên bản khách hàng, 8 sản phẩm và 4 snapshot states.

**Lời giải:** Grain lần lượt là **order ID**, **line ID**, **(tenant,customer,version)**, **(tenant,product)** và **(entity-type,snapshot ID)**. Không cộng 36+50=86 rồi gọi tất cả là "đơn hàng"; đó là hai loại entity có grain khác nhau. Dùng `COUNT(DISTINCT order_id)` khi hỏi impacted orders từ line issues.

### Bài tập B — Vì sao C001 không bị overlap tại ngày20?

T1/C001 có v1 [0,20) và v2 [20,+∞).

**Lời giải:** Điều kiện đúng là `valid_from<=day AND (valid_to IS NULL OR day<valid_to)`. Tại ngày20, v1 không effective, v2 effective → đúng **một match**; order O002 MATCH_ACTIVE. Nếu dùng `day<=valid_to` sẽ tạo false overlap.

### Bài tập C — Kết luận cho O009

O009 dùng T1/C006 tại ngày25; v1=[0,30) và v2=[20,+∞).

**Lời giải:** Cả hai versions effective → **AMBIGUOUS_EFFECTIVE**. Không dùng `ORDER BY valid_from DESC LIMIT 1` để tự giấu lỗi lịch sử.

### Bài tập D — Khoảng trống C012

O014 tham chiếu T1/C012 vào ngày15; lịch sử có [0,10) và [20,+∞).

**Lời giải:** Có **hai versions tồn tại** nhưng không version nào bao phủ ngày15, trong khi có version trước và sau → **TEMPORAL_GAP**, không phải NO_REFERENCE.

### Bài tập E — C004 chưa hiệu lực

O005 dùng T1/C004 ngày5; version C004 bắt đầu ngày10.

**Lời giải:** **NOT_YET_EFFECTIVE**. O006 ngày12 dùng cùng C004 lại MATCH_ACTIVE. Việc chỉ thấy customer ID trong bảng không bảo đảm mối quan hệ hợp lệ tại thời gian đơn hàng.

### Bài tập F — C005 đã hết hiệu lực

O007 dùng T1/C005 ngày20; version kết thúc tại ngày10.

**Lời giải:** **EXPIRED_REFERENCE**. O008 ngày5 dùng cùng customer có một effective ACTIVE version → MATCH_ACTIVE.

### Bài tập G — Khách hàng tồn tại nhưng INACTIVE

O004/O021 dùng T1/C003, O026 dùng T2/C010; cả hai records có lifecycle INACTIVE tại as-of.

**Lời giải:** **3 MATCH_INACTIVE**, không phải NO_REFERENCE. Business owner phải quyết định INACTIVE có loại trừ các order lịch sử hay không.

### Bài tập H — Tại sao O011 không được coi MATCH?

O011 có tenant T1 và customer_id=C009. Customer C009 chỉ có phiên bản ở T2.

**Lời giải:** **WRONG_TENANT**. JOIN theo `customer_id` đơn độc có thể nối nhầm người; phải dùng ít nhất `tenant_id+customer_id` và thời gian hiệu lực.

### Bài tập I — NO_REFERENCE thực sự gồm các ID nào?

Fixture có các customer IDs không tồn tại ở bất cứ tenant nào là C999, C888 và C777.

**Lời giải:** **O012,O024,O031 = 3 NO_REFERENCE** tại FINAL. Khác với ba WRONG_TENANT (O011,O029,O030) vẫn có key ở tenant khác.

### Bài tập J — Thiếu khóa ngoại ở order

O013, O019 và O032 đều có customer_id=NULL; O019 dùng snapshot C_WAIT.

**Lời giải:** **3 MISSING_CUSTOMER_KEY**. O019 được phân loại thiếu khóa trước, không UNKNOWN, vì không cần tham chiếu để xác định nguồn thiếu FK.

### Bài tập K — Reference chưa FINAL

O017,O018,O033,O034 có customer_id khác NULL nhưng snapshot C_WAIT.

**Lời giải:** **4 UNKNOWN_REFERENCE_NOT_FINAL**. Không kết luận NO_REFERENCE/MATCH_ACTIVE dựa trên dữ liệu master chưa hoàn tất; cần reference finality và re-evaluation.

### Bài tập L — Đếm anti-join key cùng tenant

Nếu lấy các order có FK khác NULL, snapshot FINAL và không có bất cứ customer version cùng tenant, có bao nhiêu?

**Lời giải:** **6 orders**: O011,O012,O024,O029,O030,O031. Ba sai tenant và ba không tồn tại ở bất kỳ tenant; cần phân loại tiếp, không gộp thành sáu NO_REFERENCE.

### Bài tập M — Đếm anti-join theo as-of

Nếu thêm điều kiện một version phải effective tại order day, có bao nhiêu FINAL/non-null FK không tìm được effective customer?

**Lời giải:** **10 orders**: 6 không có cùng-tenant key cộng O005/O035 chưa hiệu lực, O007 hết hiệu lực và O014 nằm trong gap. Customer INACTIVE có effective row nên không bị tính vào anti-join này.

### Bài tập N — Đếm bản ghi chồng lấn

C006 có2 versions trong cùng tenant. Bao nhiêu order bị AMBIGUOUS_EFFECTIVE?

**Lời giải:** **O009 và O022 = 2 orders**. Nếu thực hiện aggregation sau JOIN trực tiếp, hai đơn có thể bị nhân đôi; kiểm cardinality trước SUM.

### Bài tập O — Có bao nhiêu customer keys có hơn một version?

T1/C001, T1/C006, T1/C012 có2 versions mỗi key.

**Lời giải:** **3 customer keys** có version count>1, nhưng chỉ **C006 là overlap**, **C012 là gap** và **C001 liền kề hợp lệ**. Version count cao không tự là vi phạm.

### Bài tập P — Đếm order population đúng

Có ba batches B01/B02/B03 mỗi batch12 orders.

**Lời giải:** Tổng **36 distinct order IDs**. Nếu sau JOIN có38 rows do O009/O022 nhân đôi, không được báo38 source orders; phải giữ manifest/source grain36.

### Bài tập Q — Số tiền ở grain order

Tổng 36 order_amount_vnd bằng bao nhiêu?

**Lời giải:** **4.266.000 VND**. Đây là tổng trường amount trong fixture order source; không chứng minh tiền được thu và không tự là financial impact do orphan.

### Bài tập R — Product ACTIVE nhưng order không tồn tại

L045 có order_id=O999 và product T1/P001 ACTIVE.

**Lời giải:** **NO_ORDER**, không PRODUCT_ACTIVE. Phải kiểm parent order trước product, vì line không có chủ thể order hợp lệ dù product tồn tại.

### Bài tập S — Line hoàn toàn thiếu khóa order

L046 có order_id=NULL, product T1/P001 ACTIVE.

**Lời giải:** **MISSING_ORDER_KEY**, không NO_ORDER hay PRODUCT_ACTIVE. Trong SQL, `NOT EXISTS` với NULL có thể chọn cả L046 nếu không tách bước NULL; reason cần giữ riêng.

### Bài tập T — Tenant của dòng hàng sai order

L049 khai tenant T1, order_id=O025; O025 thuộc T2.

**Lời giải:** **TENANT_ORDER_MISMATCH**. Dù T1/P001 cũng là sản phẩm ACTIVE, line vẫn không được chấp nhận vì quan hệ order-tenant sai.

### Bài tập U — Product không tồn tại

L006, L031 và L040 trỏ P999/P888/P999, không có product trong bất kỳ tenant nào.

**Lời giải:** **3 NO_PRODUCT** trong fixture. Các line có product ID nhưng không có exact same-tenant product song thấy ở tenant khác thuộc nhóm riêng PRODUCT_WRONG_TENANT.

### Bài tập V — Product sai tenant

L009 dùng T1/P006 nhưng P006 chỉ có ở T2; các case tương tự là L029,L039,L043.

**Lời giải:** **4 PRODUCT_WRONG_TENANT**. Không JOIN theo product ID đơn lẻ, vì sẽ biến lỗi namespace thành false success.

### Bài tập W — Product bị ngừng hoạt động

L003,L026,L036,L038,L048 có product row hiệu lực trong đúng tenant nhưng trạng thái INACTIVE.

**Lời giải:** **5 PRODUCT_INACTIVE**. Đây không phải NO_PRODUCT; business policy về hàng lịch sử/retired SKU phải được phê duyệt độc lập.

### Bài tập X — Product FK NULL

L014 trỏ O014 và thiếu product ID; L042 trỏ O027 và thiếu product ID.

**Lời giải:** **2 MISSING_PRODUCT_KEY**. Cả hai line vẫn có order parent, nên không thể trộn vào missing-order count.

### Bài tập Y — Product snapshot chưa FINAL

L033,L034,L047 dùng `P_WAIT`.

**Lời giải:** **3 UNKNOWN_PRODUCT_NOT_FINAL**. L034 dù product P007 được ghi INACTIVE ở bản catalog có sẵn, nguồn P_WAIT chưa được coi authoritative; classifier giữ UNKNOWN theo precedence.

### Bài tập Z — Line có quan hệ order và tenant hợp lệ

Trong50 lines có L045/L050 không có parent, L046 không có order key và L049 tenant mismatch.

**Lời giải:** **50−2−1−1=46 lines** có parent order tồn tại và tenant khớp. Không suy cả46 sản phẩm ACTIVE: còn missing key, PENDING, inactive/wrong-tenant/no-product.

### Bài tập AA — Product reference comparable

Từ46 parent+tenant-valid lines, có2 product_id NULL và3 product snapshot PENDING.

**Lời giải:** **41 comparable product lines**:29 PRODUCT_ACTIVE,5 INACTIVE,4 WRONG_TENANT,3 NO_PRODUCT. Share ACTIVE trong nhóm có đủ bằng chứng là **29/41≈70,73%**.

### Bài tập AB — Hai quan hệ cùng ACTIVE

Có29 lines PRODUCT_ACTIVE, nhưng order parent của nhiều lines không có customer MATCH_ACTIVE.

**Lời giải:** Chỉ **14 lines** đồng thời product ACTIVE và parent customer MATCH_ACTIVE, tổng amount dòng hàng **164.750 VND**. Không coi29 PRODUCT_ACTIVE lines là29 dòng hợp lệ end-to-end.

### Bài tập AC — Vì sao không cộng tiền order với tiền line?

Tổng source order amounts=4.266.000 VND, tổng source line amounts=750.750 VND.

**Lời giải:** Hai totals thuộc **hai grain khác nhau**, còn fixture không xây hợp đồng reconciliation order total=SUM(lines). Cộng chúng thành5.016.750 VND “doanh thu” là double counting/sai ngữ nghĩa, không được sử dụng để đánh giá accuracy.

### Bài tập AD — Điều tra hai cảnh báo tương phản

O018 có customer_id=C010 và reference C_WAIT; O012 có C999 và C_FIN.

**Lời giải:** O018 hiện **UNKNOWN_REFERENCE_NOT_FINAL**, cần chờ authoritative snapshot/grace cutoff. O012 là **NO_REFERENCE đã xác minh tại FINAL**, cần source/master owner điều tra. Không dùng cùng lệnh auto-fix hoặc auto-block cho cả hai.

## 22. Bộ kiểm thử âm tính và kiểm hồi quy cho quan hệ

### 22.1. Thay đổi đầu vào có chủ đích phải đổi đúng lý do

Khi kiểm một implementation mới, không chỉ so histogram. Hãy xây **source mutation tạm thời** có golden expectation, không sửa fixture G01–G90 đã đóng băng.

| Mutation / tình huống | Expected | Ý nghĩa |
|---|---|---|
| O001 đổi customer_id thành NULL | MISSING_CUSTOMER_KEY | Source completeness |
| O001 đổi customer thành C999, C_FIN | NO_REFERENCE | Key absence |
| O001 đổi customer thành C009, tenant T1 | WRONG_TENANT | Tenant namespace |
| O001 đổi snapshot thành C_WAIT | UNKNOWN_REFERENCE_NOT_FINAL | Snapshot precedence |
| O019 giữ NULL customer với C_WAIT | MISSING_CUSTOMER_KEY | Missing key ưu tiên hơn finality |
| O002 đổi day25→20 | MATCH_ACTIVE | C001 end-exclusive boundary |
| O002 đổi day25→19 | MATCH_ACTIVE | C001 v1 effective |
| O009 đổi day25→19 | MATCH_ACTIVE | C006 trước overlap |
| O009 đổi day25→20 | AMBIGUOUS_EFFECTIVE | C006 bắt đầu overlap |
| O014 đổi day15→10 | TEMPORAL_GAP | C012 v1 hết hiệu lực ngày10 |
| O014 đổi day15→20 | MATCH_ACTIVE | C012 v2 bắt đầu |
| O005 đổi day5→10 | MATCH_ACTIVE | C004 bắt đầu effective |
| O007 đổi day20→9 | MATCH_ACTIVE | C005 chưa expired |
| O007 đổi day20→10 | EXPIRED_REFERENCE | C005 end-exclusive |
| O011 đổi tenant T1→T2 | MATCH_ACTIVE với C009 | Tenant identity |
| O004 đổi lifecycle C003 ACTIVE theo version mới | MATCH_ACTIVE trong snapshot mới | Business status |
| L045 đổi order O999→O001 | PRODUCT_ACTIVE | Order parent fixed |
| L046 đổi order NULL→O001 | PRODUCT_ACTIVE | Missing FK fixed |
| L049 đổi line tenant T1→T2, product P001 | PRODUCT_ACTIVE | Parent tenant corrected |
| L014 đổi product NULL→P001, P_FIN | PRODUCT_ACTIVE | Product key corrected |
| L033 đổi P_WAIT→P_FIN với P001 | PRODUCT_ACTIVE | New finalized product snapshot |
| L034 đổi P_WAIT→P_FIN với P007 | PRODUCT_INACTIVE | Finality reveals inactive |
| L009 đổi product P006→P002 | PRODUCT_ACTIVE | Same-tenant product |
| L003 đổi product status P003→ACTIVE ở catalog revision | PRODUCT_ACTIVE trên snapshot mới | Business lifecycle |
| L050 thay order O888→O025 | PRODUCT_ACTIVE nếu tenant/order T2 khớp | Missing parent corrected |
| Two physical deliveries của O001 giống hệt | 1 logical order | Idempotency |
| Hai deliveries cùng order_id O001 nhưng customer khác | CONFLICT, không last-write-wins | Correction version |
| SCD2 customer C001 v2 bắt đầu ngày19 (v1 chưa sửa) | Overlap tại ngày19 | Detect temporal regression |
| Thay SCD2 customer C006 v1 kết thúc tại ngày20 | O009/O022 MATCH_ACTIVE nếu v2 đúng | Approved history correction |
| Reference snapshot missing trong registry | REFERENCE_SNAPSHOT_MISSING | Metadata coverage |
| Product snapshot missing | PRODUCT_SNAPSHOT_MISSING sau parent+product key validation | Metadata coverage |
| Source manifest mất O024 nhưng issue outcomes vẫn đủ số nhờ một row khác | FAIL key-set reconciliation | Count-only blind spot |
| JOIN line→order tạo2 matched orders vì duplicate logical order ID | FAIL cardinality trước aggregate | One-to-many/fan-out |

**Lưu ý:** Các mutation liên quan sửa lịch sử khách hàng hoặc catalog product phải tạo **snapshot/version giả lập mới**, không cập nhật trái phép source golden. Khi change business contract hợp lệ, review/approval expected-delta phải được lưu kèm cutoff và source version.

### 22.2. Kiểm source identity và kết quả sau khi đổi implementation

Một checklist tự động hóa theo mức SQL:

~~~sql
WITH sources AS (
 SELECT 'ORDER'::TEXT AS entity_type,
        COUNT(*) AS rows,
        COUNT(DISTINCT order_id) AS unique_ids
 FROM dq_prof_orders

 UNION ALL

 SELECT 'LINE',
        COUNT(*),
        COUNT(DISTINCT line_id)
 FROM dq_prof_order_lines
),
results AS (
 SELECT 'ORDER'::TEXT AS entity_type,
        COUNT(*) AS rows,
        COUNT(DISTINCT order_id) AS unique_ids
 FROM dq_prof_order_assessed

 UNION ALL

 SELECT 'LINE',
        COUNT(*),
        COUNT(DISTINCT line_id)
 FROM dq_prof_line_assessed
)
SELECT
    s.entity_type,
    s.rows AS source_rows,
    r.rows AS result_rows,
    s.unique_ids AS source_distinct,
    r.unique_ids AS result_distinct,
    s.rows=r.rows AND s.unique_ids=r.unique_ids
      AS population_count_pass
FROM sources AS s
JOIN results AS r
  ON r.entity_type=s.entity_type
ORDER BY s.entity_type;
~~~

Kỳ vọng **ORDER 36/36/36/36** và **LINE 50/50/50/50**, `population_count_pass=TRUE`. Đây là **count gate**, không thay cho **G01–G86 per-ID golden tests**: nếu một ID bị mất và ID khác bị nhân lên, count-only có thể vẫn xanh. Trong production, thêm anti-join symmetric key-set check và checksums theo manifest.

### 22.3. Viết test có khả năng phân biệt lỗi

Để test thực sự có ích:
1. Có ít nhất một case cho từng nhánh trạng thái của evaluator.
2. Cùng source/reference snapshot và rule version ở expected lẫn actual.
3. Khóa **primary relation status** theo ID, không chỉ tên lỗi trong aggregate.
4. Test riêng nullable keys, tenant mismatch, SCD2 bounds, overlap/gap và source pending.
5. Test cả kết quả **MATCH_ACTIVE/PRODUCT_ACTIVE** để phát hiện false positives.
6. Test source completeness và quyền finality độc lập với predicate.
7. Test mutation để chứng minh từng rule có thể fail khi sai.
8. Không dùng actual SQL function để tạo golden expected ngay trong chính assertion.
9. Tách outcome from action: profiling test không cho phép tự block/quarantine.
10. Với dữ liệu thật, có golden reference truth do owner xác minh thay vì một bảng lookup do source producer tự cấp.

## 23. Checklist bàn giao và xử lý sự cố

### 23.1. Checklist kỹ thuật

- [ ] Đúng một bài `menuLevel2`; nội dung tự chứa và đúng phạm vi DATA_QUALITY.
- [ ] Source grain/order ID/line ID và SCD2 version grain được mô tả rõ.
- [ ] Có tenant isolation trong cả customer/product/order relationship.
- [ ] Có as-of day và khoảng validity [from,to) với cận trên không bao gồm.
- [ ] Có logic cho customer ID NULL trước khi lookup.
- [ ] Có logic snapshot PENDING trước khi kết luận orphan.
- [ ] Có trạng thái NO_REFERENCE và WRONG_TENANT tách nhau.
- [ ] Có trạng thái customer future/expired/gap/overlap/inactive tách nhau.
- [ ] Có logic product/order parent+tenant trước product lookup.
- [ ] Có NO_ORDER/MISSING_ORDER_KEY/TENANT_ORDER_MISMATCH tách nhau.
- [ ] Có MISSING_PRODUCT_KEY/UNKNOWN_PRODUCT/NO_PRODUCT/WRONG_TENANT/INACTIVE.
- [ ] SQL sử dụng NOT EXISTS có tenant predicate, không dựa vào NOT IN với NULL.
- [ ] Tránh INNER JOIN làm mất unmatched source rows.
- [ ] Không SUM order amount sau fan-out SCD2 join.
- [ ] Customer SCD2 overlap được phát hiện ở O009/O022; gap ở O014.
- [ ] C001 boundary ngày20 có đúng một version effective.
- [ ] Mọi query profiling có input population và snapshot/cutoff rõ.
- [ ] Source tables giữ 16 customer versions,8 products,36 orders,50 lines,4 snapshots.
- [ ] Order relationship outputs có36 rows với36 distinct IDs.
- [ ] Line relationship outputs có50 rows với50 distinct IDs.
- [ ] G01–G36 order golden statuses đối chiếu từng ID.
- [ ] G37–G86 line golden statuses đối chiếu từng ID.
- [ ] G87/G88 tổng population và distributions chính xác.
- [ ] G89 sums ở đúng grain, không cộng order+line thành tổng doanh thu.
- [ ] G90 giữ UNKNOWN/reference finality, overlap/gap và governance.
- [ ] Order counts MATCH_ACTIVE14, MATCH_INACTIVE3, UNKNOWN4.
- [ ] Order NO_REFERENCE3, WRONG_TENANT3, MISSING_CUSTOMER_KEY3.
- [ ] Order AMBIGUOUS2, future2, expired1, temporal_gap1.
- [ ] Line PRODUCT_ACTIVE29, INACTIVE5, WRONG_TENANT4, NO_PRODUCT3.
- [ ] Line missing product2, unknown product3, missing order key1, no order2, tenant-order mismatch1.
- [ ] Parent+tenant-valid lines46; product comparable lines41.
- [ ] Both customer/product ACTIVE:14 lines, 164.750 VND line value.
- [ ] Sum order amount 4.266.000 VND, sum line amount750.750 VND.
- [ ] Dữ liệu không có PII thật; logs/metrics không gắn customer/order ID tùy tiện.
- [ ] Có mô tả independently verified reference snapshots và source manifest.
- [ ] Có tình huống CDC/late reference, grace deadline và versioned re-evaluation.
- [ ] Java 17 dùng cùng fixture/golden với SQL và có negative tests.
- [ ] Không claim Java/PostgreSQL đã chạy khi chỉ mới soạn nội dung.
- [ ] Có owner cho source, master, SCD2, reference finality và downstream.
- [ ] Có phân biệt source-accuracy issue với evaluator implementation issue.
- [ ] Tất cả remediation có approval, idempotency, audit, rollback/recovery.
- [ ] STEP 6 Content QA được thực hiện ở bước riêng; không tự coi readback kỹ thuật là review học thuật.

### 23.2. Các cảnh báo cần escalations nhanh

- **Tenant boundary violation:** wrong-tenant tăng, đặc biệt có nguy cơ identity/PII cross-link.
- **Ambiguous references:** SCD2 effective count>1 làm số lượng/tổng tiền có nguy cơ bị nhân.
- **Reference PENDING quá SLA:** toàn bộ nhóm records không thể kết luận trong thời hạn hợp lý.
- **Unexpected NO_REFERENCE spike:** có thể do CDC lag, source schema change hoặc mất master partitions.
- **Unmatched child records:** lines không có order parent tăng sau ingest pipeline release.
- **Evidence count mismatch:** evaluator không trả outcome cho mọi source order/line.
- **Soft-deleted customer:** reference current không đủ để xác minh order lịch sử.
- **Invalid data remediation:** nhân viên tự sửa customer_id/tenant hoặc xóa orphan không được phê duyệt.

### 23.3. Quyết định trước khi cho một quy tắc quyền chặn

Bài này mới làm **profiling**. Để chuyển một phát hiện thành hard gate cần:
- Kiểm source/reference finality, population coverage và false-positive sample độc lập.
- Chứng minh nghiệp vụ thực sự coi missing/INACTIVE/future/gap là vi phạm trong context cụ thể.
- Có owner/incident procedure cho source lag, hold/replay, source correction.
- Chạy SHADOW trước, không thêm block do rule mới; giữ legacy gates.
- Canary với exposure và SLI thực đo, stop trigger và rollback đã thử.
- Release held data chỉ sau approval, không tự chuyển tất cả bản ghi về publish.

Nếu không đạt, disposition đúng là **NOT_ASSESSED, UNKNOWN, HOLD_FOR_REVIEW** tùy lý do, chứ không phải “bật chặn để dữ liệu sạch”.

## 24. Tổng kết

1. **Khảo sát quan hệ liên bảng phải bắt đầu từ grain và mẫu số nguồn.** 36 orders và50 lines là hai populations khác nhau; mỗi record cần một evaluation outcome dù không tìm được bản ghi cha.
2. **NULL FK khác bản ghi orphan.** O013/O019/O032 thiếu customer key; O012/O024/O031 có key nhưng không thấy ở reference FINAL.
3. **Tenant là một phần của khóa quan hệ.** O011/O029/O030 không được JOIN sang khách hàng tenant khác; L049 có order ID tồn tại nhưng tenant của line sai.
4. **Có key không có nghĩa đúng thời điểm.** O005 chưa hiệu lực, O007 hết hiệu lực, O014 nằm trong temporal gap. C001 chuyển phiên bản đúng boundary là hợp lệ.
5. **SCD2 có thể gây nhân số lượng và tổng tiền.** O009/O022 có hai effective customer versions; JOIN thẳng dễ fan-out, cần kiểm cardinality trước khi aggregate.
6. **Một reference hiện diện nhưng INACTIVE vẫn là một trạng thái riêng.** O004/O021/O026 không là NO_REFERENCE; L003/L026/L036/L038/L048 có sản phẩm tồn tại nhưng INACTIVE.
7. **Nguồn chưa FINAL phải giữ UNKNOWN.** Bốn orders và ba lines đang PENDING không được tính là PASS hoặc orphan đã xác nhận.
8. **Một quan hệ ACTIVE chưa đủ cho toàn bộ chuỗi.** Có29 lines có product ACTIVE nhưng chỉ14 lines vừa có product ACTIVE vừa có parent order liên kết customer ACTIVE; line value164.750 VND.
9. **Tổng tiền phải giữ grain.** Order source amount4.266.000 VND và line source amount750.750 VND không được cộng với nhau để tạo “doanh thu” hay “tổn thất”.
10. **SQL và Java kiểm đúng khi kết quả trùng tới từng ID.** Bộ G01–G86 khóa trạng thái của36 orders+50 lines; G87–G90 khóa population, distributions, sums và các ranh giới an toàn.
11. **Data profiling cung cấp bằng chứng, không tự thay quyết định nghiệp vụ.** Orphan thật, source lag, temporal correction và tenant misrouting đòi owner, snapshot, review, audit và đôi khi incident response khác nhau.
12. **DATA_QUALITY bảo vệ đủ sáu chiều:** đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời. Một tập dữ liệu có mọi khóa khác NULL vẫn có thể sai quan hệ, thiếu nguồn tham chiếu hoặc chưa đủ bằng chứng; điều quan trọng là **phát hiện đúng nguyên nhân, giữ đúng mẫu số và chỉ đưa ra hành động khi có chứng cứ đáng tin cậy**.











