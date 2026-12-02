# Đưa phép xử lý tới gần dữ liệu khi phù hợp

## 1. Vấn đề: phép tính rẻ nhưng di chuyển dữ liệu đắt

Trong module **DATA_PROCESSING**, người học thiết kế pipeline chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng Java Collections/Stream API, từ batch đến streaming và xử lý phân tán. Khi chạy trên nhiều máy, thời gian thực thi không chỉ là tổng số phép toán CPU. **Đọc dữ liệu từ nơi lưu, truyền qua mạng, giải mã, shuffle giữa worker và ghi kết quả** có thể chiếm phần lớn chi phí.

Giả sử một báo cáo cần tổng doanh thu và số đơn hợp lệ theo `(tenantId, region)` trong một ngày. Dữ liệu nguồn gồm **100 triệu dòng đơn hàng**, phân bố trên nhiều partition. Nếu đưa tất cả dòng về một máy để lọc và `groupBy`, ta truyền qua mạng cả những dòng bị hủy và những trường không dùng đến. Nếu nguồn có thể **lọc, chọn cột và cộng `(sum,count)` ngay tại từng partition**, chỉ cần chuyển các **kết quả cục bộ** lên giai đoạn merge.

Đó là ý tưởng **đưa phép xử lý tới gần dữ liệu** (*compute near data*, *data locality*, *pushdown*, *map-side aggregation*). “Gần” có thể nghĩa là cùng tiến trình, cùng node, cùng phân vùng dữ liệu, trong engine của database, hoặc giảm số byte đi qua một đường mạng chậm. Nó **không nhất thiết** là chạy code trực tiếp trên máy gắn ổ đĩa.

**Mục tiêu:** biết phép nào có thể thực hiện cục bộ mà **không đổi ngữ nghĩa**, cách tính chi phí truyền dữ liệu, khi nào phải shuffle/broadcast, và vì sao tối ưu locality không được đánh đổi tính đúng, khả năng phục hồi hay tính cô lập tenant.

### 1.1. Câu hỏi thiết kế

Trước khi quyết định đặt một operator ở đâu, cần trả lời:

1. **Dữ liệu đang ở đâu?** Database, object storage, log partition, local cache hay state store?
2. **Phép toán cần những trường/khóa nào?** Có thể lọc/projection/group trước khi chuyển dữ liệu không?
3. **Phép toán có thể chia theo partition rồi merge không?** Hay cần thứ tự hoặc giao dịch toàn cục?
4. **Đầu ra cục bộ nhỏ hơn đầu vào bao nhiêu?** Đo **byte sau serialization/compression**, không chỉ số dòng.
5. **Chi phí thực thi gần nguồn có cao không?** Có làm chậm database hoặc ảnh hưởng workload quan trọng?
6. **Kết quả có lặp lại được không?** Các partition cùng snapshot/cut, schema, rule version, khóa và chính sách lỗi?
7. **Nếu retry/rebalance xảy ra thì sao?** Một partial cũ có bị cộng lần thứ hai không?

## 2. Phân biệt data locality, pushdown và partitioning

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Data locality** | Ưu tiên xử lý ở nơi có dữ liệu hoặc đường truy cập rẻ | Task đọc shard trên node đã chứa block |
| **Predicate pushdown** | Đưa điều kiện lọc xuống phía nguồn | `WHERE status='CONFIRMED'` được database/storage reader xử lý |
| **Projection pushdown** | Chỉ đọc/chuyển các cột cần thiết | Lấy `tenant_id,region,amount_cents` thay vì cả payload JSON |
| **Partition pruning** | Bỏ qua partition không nằm trong phạm vi truy vấn | Chỉ đọc partition ngày nghiệp vụ cần tính |
| **Map-side combine / partial aggregation** | Tổng hợp trước khi shuffle | Mỗi worker tính `(sum,count)` theo vùng, rồi merge |
| **Colocated join** | Hai phía join đã được phân vùng phù hợp để ghép cục bộ | Orders và customer snapshot cùng shard theo `(tenantId,customerId)` |
| **Broadcast join** | Gửi bảng tham chiếu nhỏ đến worker giữ fact lớn | Phát danh mục vùng nhỏ đến các worker xử lý đơn |
| **Shuffle / repartition** | Truyền dữ liệu để gom các khóa liên quan về cùng reducer | Repartition theo khóa join hoặc `GroupKey` |
| **Data skipping/statistics** | Dựa vào metadata để tránh đọc block không liên quan | Min/max, bloom filter, column statistics khi engine hỗ trợ |

Các kỹ thuật **có thể bổ trợ nhau** nhưng không đồng nghĩa. Ví dụ một job vẫn phải shuffle kết quả `GroupKey` toàn cục, song việc **lọc + aggregate cục bộ trước shuffle** có thể giảm mạnh số byte phải gửi.

Không nên khẳng định một engine bất kỳ luôn hỗ trợ mọi dạng pushdown. Khả năng thực tế phụ thuộc **connector, file format, index, query optimizer, nguồn và phiên bản engine**. Đọc toàn bộ file rồi lọc ở worker không phải predicate pushdown ở tầng lưu trữ, dù bước lọc diễn ra trước merge.

## 3. Mô hình chi phí: tránh truyền dữ liệu không cần thiết

Một mô hình gần đúng cho một pipeline là:

\[
T_{\mathrm{total}}
\approx T_{\mathrm{scan}}+T_{\mathrm{localCPU}}
+T_{\mathrm{network}}+T_{\mathrm{shuffle}}
+T_{\mathrm{merge}}+T_{\mathrm{sink}}+T_{\mathrm{coordination}}.
\]

Các thành phần **có thể chồng lấp** do pipeline/execution engine, nên không xem đây là phép cộng vật lý chính xác tuyệt đối. Nó giúp nhận diện **điểm nghẽn** thay vì chỉ nhìn số lõi CPU.

Đặt:

- `N`: số dòng đầu vào vật lý;
- `s`: tỷ lệ dòng được giữ sau lọc, `0 ≤ s ≤ 1`;
- `W_full`: byte trung bình mỗi dòng khi chuyển toàn bộ;
- `W_projected`: byte trung bình mỗi dòng chỉ gồm cột cần thiết;
- `P`: số partition;
- `K_p`: số khóa nhóm khác nhau có mặt tại partition p;
- `W_partial`: byte trung bình một entry kết quả tổng hợp.

Nếu tập trung mọi dòng trước khi xử lý, lưu lượng mạng thô có thể gần:

\[
B_{\mathrm{raw}}\approx N W_{\mathrm{full}}.
\]

Nếu lọc + projection trước khi chuyển:

\[
B_{\mathrm{filtered}}\approx sN W_{\mathrm{projected}}.
\]

Nếu có thể aggregate tại nguồn rồi chuyển partial:

\[
B_{\mathrm{partial}}\approx
\left(\sum_{p=1}^{P}K_p\right)W_{\mathrm{partial}}.
\]

Các công thức là **ước lượng theo ranh giới truyền dữ liệu đã chọn**, chưa tính framing, protocol, compression, replication, retry, metadata hoặc chi phí đọc trên node nguồn. Có thể `W_partial > W_projected` vì partial cần key và state; số **entry** giảm không nhất thiết số **byte** giảm.

### 3.1. Ví dụ định lượng có điều kiện

Giả sử một snapshot có **10 triệu dòng**, mỗi dòng chuyển dạng đầy đủ trung bình **500 byte**:

- Chuyển dữ liệu gốc: khoảng **5 GB** theo đơn vị thập phân.
- Sau lọc giữ **20%**, projection còn **80 byte/dòng**: khoảng **160 MB**.
- Nếu có 20 partition và mỗi partition chỉ sinh 100 nhóm, tối đa **2.000 partial entries**. Với **200 byte/entry** giả định, khoảng **0,4 MB** partial.

Đây là **dữ liệu minh họa theo giả thiết**, không phải benchmark hoặc dự đoán thực tế của một connector. Cần đo bytes thực sau serialization/compression. Để tính đúng ROI, phải cộng cả **chi phí CPU, RAM, spill và I/O tại nguồn**. Một database đang tải cao có thể không nên thực hiện mọi phép aggregate đắt dù tiết kiệm mạng.

### 3.2. Khi nào local combine không giúp nhiều?

Nếu mỗi bản ghi có một `GroupKey` khác nhau, `K_p≈N_p`; tổng số partial entries gần bằng số dòng giữ lại. Việc tạo map cục bộ rồi merge có thể **tăng bộ nhớ và CPU** mà không giảm nhiều mạng.

Nếu nhóm nóng chiếm 80% input, local combine thường giảm được nhiều dòng trước shuffle. Nhưng reducer vẫn có thể gặp **hot key**, và các bước join/state trước combine vẫn có thể nghẽn.

**Quyết định dựa trên số đo:** bytes scanned, bytes read from remote storage, bytes shuffled, row selectivity, cardinality, CPU near source, spill, p95/p99 task duration, skew và sink latency.

## 4. Bước 1: giảm lượng dữ liệu phải đọc — partition pruning

**Partition pruning** là loại bỏ các partition không liên quan dựa trên partition key/metadata.

Ví dụ bảng đơn được phân vùng theo `business_date` và `tenant_id`:

~~~text
orders/
  business_date=2026-11-28/tenant_id=A/...
  business_date=2026-11-29/tenant_id=A/...
  business_date=2026-11-29/tenant_id=B/...
  business_date=2026-11-30/tenant_id=A/...
~~~

Nếu báo cáo chỉ tính tenant A ngày `2026-11-29`, một reader có metadata đúng có thể chỉ đọc phần phù hợp thay vì scan mọi ngày/tenant.

**Điều kiện đúng:** giá trị partition key phải được sinh theo cùng định nghĩa nghiệp vụ và dùng đúng phiên bản nguồn. Nếu ngày nghiệp vụ là `Asia/Ho_Chi_Minh` nhưng partition được xây theo UTC day, chỉ lấy một UTC partition có thể bỏ dữ liệu ở các giờ giao biên.

Ví dụ ngày 29/11/2026 giờ Việt Nam có khoảng UTC:

~~~text
[2026-11-28T17:00:00Z,
 2026-11-29T17:00:00Z)
~~~

Nếu dữ liệu partition theo **ngày UTC**, cần xét **cả ngày 28 và 29/11 theo UTC** rồi lọc đúng khoảng; không thể chỉ chọn partition `utc_date=2026-11-29` và tin rằng đã đủ.

### 4.1. Đọc metadata thay cho quét giá trị

Một số hệ thống hỗ trợ skipping nhờ index, statistics hoặc bloom filter. Ví dụ một block chỉ chứa `region=HN` có thể bị bỏ qua với điều kiện `region=HCM` nếu metadata **chính xác và hợp lệ**. Nhưng bloom filter chỉ là kỹ thuật kiểm tra **có thể tồn tại** (có thể false positive), không được dùng như bằng chứng cho phép loại dữ liệu chưa được xác minh ngoài đặc tính của nó.

Không phải mọi format hoặc connector đều có pruning; khi không có, query vẫn có thể scan toàn bộ rồi lọc tại engine.

## 5. Bước 2: predicate và projection pushdown

### 5.1. Predicate pushdown

Nếu nguồn hỗ trợ lọc, có thể yêu cầu trả về **chỉ dòng hợp lệ theo điều kiện nguồn biết được**:

~~~sql
SELECT tenant_id, region, amount_cents
FROM orders_snapshot
WHERE business_date = DATE '2026-11-29'
  AND status = 'CONFIRMED';
~~~

Nguồn có thể áp `status='CONFIRMED'` trước khi truyền dữ liệu. Nếu chỉ 30% đơn được xác nhận, giảm đáng kể số dòng phải đưa lên application.

Nhưng pushdown chỉ an toàn khi **ngữ nghĩa phép lọc tương đương** ở hai bên:

- `NULL` và **thiếu trường** có được xử lý đúng như business contract?
- So sánh chuỗi có cùng **collation, case sensitivity và Unicode normalization**?
- Chuyển múi giờ/định dạng timestamp có nhất quán?
- Trường tiền đã có cùng **đơn vị, scale, currency**?
- Điều kiện lọc có phụ thuộc một bước **normalize, dedup, join hoặc chọn revision mới nhất** không?

### 5.2. Không đẩy lọc xuống trước phép xác định bản hiện hành nếu sai nghĩa

Giả sử cùng một đơn có hai revision:

~~~text
DH01 v1: status=CONFIRMED, amount=10000
DH01 v2: status=CANCELED,  amount=10000
~~~

Nếu báo cáo hỏi **đơn hiện hành đang CONFIRMED**, pipeline đúng là **chọn revision có thẩm quyền trước**, sau đó lọc theo trạng thái. Nếu đẩy `WHERE status='CONFIRMED'` xuống **change log thô**, ta có thể loại v2, giữ v1 và làm đơn đã hủy xuất hiện trở lại.

**Pushdown chỉ hợp lệ nếu phép biến đổi giữ nguyên kết quả theo hợp đồng dữ liệu.** Nếu nguồn cung cấp bảng snapshot đã có một trạng thái mới nhất cho mỗi đơn, lọc ở nguồn có thể an toàn; nếu nguồn là CDC event log nhiều revision, cần dựng current state hoặc dùng một cơ chế tương đương trước khi lọc.

### 5.3. Projection pushdown

Một row nguồn có thể chứa địa chỉ giao hàng, nội dung JSON, mô tả, audit fields và metadata lớn. Nếu báo cáo chỉ cần `tenantId`, `region`, `amountCents` và các trường để xác thực tính đủ điều kiện, hãy **chọn đúng cột cần thiết**.

Nhưng không được cắt bỏ trường **quá sớm**:

| Mục tiêu tiếp theo | Trường vẫn cần giữ trước khi hoàn tất bước đó |
| --- | --- |
| Dedup event | `sourceId,eventId` hoặc khóa có thẩm quyền |
| Chọn revision mới nhất | `entityKey,revision,sourceOrder,tombstone` |
| Join dimension | Toàn bộ khóa join và quy tắc as-of/version |
| Chuyển đổi currency | `amount,currency,rateDate/referenceVersion` |
| Window event time | `eventTime` và policy timezone/window |
| Audit/đối soát | `sourcePosition,ruleVersion` hoặc lineage tương ứng |

**Projection quá sớm** có thể biến lỗi nghiệp vụ thành dữ liệu không thể phục hồi. Một pipeline hiệu quả giữ đúng cột **cho đến sau bước cuối cần sử dụng chúng** rồi giảm payload.

## 6. Bước 3: tổng hợp cục bộ trước khi shuffle

Khi mỗi dòng trong một snapshot đã là **đơn vị quan sát duy nhất**, nhiều phép tổng hợp có thể tính theo partition:

\[
Local_p(g)=(\sum_{r\in p,group(r)=g}amount(r),
             \#\{r\in p\mid group(r)=g\})
\]

Sau đó merge:

\[
Global(g)=\bigoplus_{p}Local_p(g)
\]

với:

\[
(s_1,n_1)\oplus(s_2,n_2)=(s_1+s_2,n_1+n_2).
\]

**Phép cộng sum/count có identity `(0,0)` và tính kết hợp** khi số học không tràn hoặc dùng kiểu số chính xác. Nhờ vậy, số worker hoặc hình dạng cây merge có thể thay đổi mà vẫn cho cùng **giá trị nghiệp vụ**.

Không lấy **trung bình các trung bình cục bộ**. Giữ `(sum,count)`, rồi tính average `sum/count` sau khi merge. Nếu các partial có số bản ghi khác nhau, average của các average không phải average toàn cục.

### 6.1. Điều kiện rất quan trọng: partition không tính trùng

Nếu cùng một đơn `(tenantId,orderId)` có mặt trên hai partition (do retry, copy hoặc join fan-out), mỗi partition cộng độc lập thì **merge cũng nhân đôi**. Việc hợp nhất đúng về đại số không thay thế **chọn một thực thể/phiên bản có thẩm quyền**.

Cần một trong các cơ chế:

1. Snapshot đầu vào đã bảo đảm **một dòng mỗi thực thể**.
2. Hash repartition theo khóa thực thể rồi **dedup/chọn max revision** trước local aggregation.
3. Changelog có cặp `before/after` và delta idempotent, đủ thông tin retract.
4. State store/giao thức nguồn–sink cho phép xử lý cập nhật có bảo đảm tương ứng.

Một việc khó như **dedup toàn cục** có thể đòi shuffle dù ta đang cố giảm data movement. **Không được hy sinh tính đúng để đạt “zero shuffle”.**

### 6.2. Mẫu SQL minh họa

Nếu source engine hỗ trợ aggregate pushdown đúng ngữ nghĩa:

~~~sql
SELECT tenant_id, region,
       SUM(amount_cents) AS sum_cents,
       COUNT(*) AS order_count
FROM current_orders
WHERE business_date = DATE '2026-11-29'
  AND status = 'CONFIRMED'
GROUP BY tenant_id, region;
~~~

Trong SQL này, `current_orders` được giả định là **bảng trạng thái hiện hành có đúng một dòng mỗi đơn**. Dùng `COUNT(*)` để đếm mọi đơn được xác nhận, kể cả số tiền 0; khác `COUNT(amount_cents)` khi amount có thể `NULL`. Nếu amount có thể null, phải định nghĩa **lọc hay coi null là 0** trước khi tính average.

Đừng mặc định câu SQL thực thi gần storage: query optimizer có thể chọn plan khác, dữ liệu có thể nằm trên object storage tách rời compute, hoặc source không hỗ trợ pushdown aggregate.

## 7. Ví dụ thực hành: ba partition tạo báo cáo vùng

Giả sử **một snapshot hiện hành** có ba partition vật lý. Mỗi `(tenantId,orderId)` xuất hiện đúng một lần trong **toàn bộ snapshot**, và số tiền được biểu diễn dưới dạng **cents**.

| Partition | tenant | orderId | region | amountCents | status |
| --- | --- | --- | --- | ---: | --- |
| P0 | A | DH01 | HCM | 10000 | CONFIRMED |
| P0 | A | DH02 | HCM | 20000 | CANCELED |
| P0 | B | DH01 | HN | 5000 | CONFIRMED |
| P0 | A | DH03 | HCM | 0 | CONFIRMED |
| P1 | A | DH04 | HCM | 7000 | CONFIRMED |
| P1 | B | DH02 | HN | 3000 | CONFIRMED |
| P1 | A | DH05 | DN | 12000 | CONFIRMED |
| P1 | B | DH03 | HN | 4000 | CANCELED |
| P2 | A | DH06 | DN | 8000 | CONFIRMED |
| P2 | B | DH04 | HCM | 6000 | CONFIRMED |
| P2 | A | DH07 | HCM | 1000 | CONFIRMED |
| P2 | B | DH05 | HN | 2000 | CONFIRMED |

Có **12 dòng vật lý**; **10 đơn CONFIRMED**; 2 đơn CANCELED không đóng góp vào báo cáo.

### 7.1. Kết quả local của từng partition

| Partition | GroupKey | Sum | Count |
| --- | --- | ---: | ---: |
| P0 | (A,HCM) | 10000 | 2 |
| P0 | (B,HN) | 5000 | 1 |
| P1 | (A,HCM) | 7000 | 1 |
| P1 | (B,HN) | 3000 | 1 |
| P1 | (A,DN) | 12000 | 1 |
| P2 | (A,DN) | 8000 | 1 |
| P2 | (B,HCM) | 6000 | 1 |
| P2 | (A,HCM) | 1000 | 1 |
| P2 | (B,HN) | 2000 | 1 |

Mỗi worker chỉ gửi các partial của nó. Với bộ ví dụ nhỏ này:

~~~text
Dòng vật lý đọc:                       12
Dòng hợp lệ sau điều kiện CONFIRMED:   10
Entry partial cục bộ cần merge:         9
Số GroupKey toàn cục:                   4
~~~

**Chín partial entries không có nghĩa chắc chắn chín entry dùng ít byte hơn mười dòng projected.** Đây chỉ là **số lượng đơn vị logic**, phải đo serialization/compression khi đánh giá chi phí truyền mạng. Với nhiều triệu dòng trùng khóa nhóm, hiệu quả của local combine mới có thể lớn hơn rõ rệt.

### 7.2. Kết quả cuối

| GroupKey | Sum | Count |
| --- | ---: | ---: |
| (A,DN) | 20000 | 2 |
| (A,HCM) | 18000 | 4 |
| (B,HCM) | 6000 | 1 |
| (B,HN) | 10000 | 3 |
| **Tổng** | **54000** | **10** |

Đơn A/DH03 có amount 0 vẫn làm `count` ở A/HCM tăng một. Hai tenant có cùng `orderId=DH01` được giữ riêng nhờ khóa thực thể đầy đủ.

## 8. Java 17: mô phỏng source-side filtering, local combine và merge an toàn

Ví dụ sau sử dụng Java Collections và Stream API trong **một JVM** để mô phỏng ba partition lưu trên ba node khác nhau.

- **Baseline:** chuyển tất cả record về bộ xử lý trung tâm rồi lọc/tổng hợp.
- **Near-data:** mỗi partition lọc, chỉ dùng các trường cần thiết và tạo `Map<GroupKey,Totals>` cục bộ; coordinator hợp nhất các partial.
- **Idempotent partition merge:** nếu cùng partition gửi lại **cùng partial**, chỉ tính một lần. Nếu partition cùng ID gửi **nội dung khác**, báo xung đột.
- **Coverage:** từ chối kết quả thiếu partition hoặc chứa partition không thuộc snapshot.
- **Correctness:** so kết quả near-data với baseline và đối soát tổng tiền, số đơn.

**Phạm vi minh họa:** dữ liệu đã có trong một `List` trong RAM. Việc “gửi qua mạng” chỉ được đo bằng **số dòng/entry logic**. Không có RPC, storage node, planner, checkpoint hoặc sink transaction thực. Bộ kiểm tra uniqueness dùng một `HashSet` trên toàn snapshot để dễ dạy; ở hệ phân tán lớn, thay bằng **hợp đồng nguồn** hoặc một giai đoạn repartition/dedup có thẩm quyền.

~~~java
import java.util.*;
import java.util.stream.Collectors;

public final class NearDataAggregationExample {
    private NearDataAggregationExample() {}

    enum Status { CONFIRMED, CANCELED }

    public record Order(
            String tenantId,
            String orderId,
            String region,
            long amountCents,
            Status status) {}

    public record OrderKey(String tenantId, String orderId) {}
    public record GroupKey(String tenantId, String region) {}

    public record Totals(long sumCents, long count) {
        public Totals plus(Totals other) {
            Objects.requireNonNull(other, "other");
            return new Totals(
                    Math.addExact(sumCents, other.sumCents()),
                    Math.addExact(count, other.count()));
        }
    }

    public record Partition(
            String id, List<Order> rows) {
        public Partition {
            if (id == null || id.isBlank()) {
                throw new IllegalArgumentException("Invalid part ID");
            }
            rows = List.copyOf(
                    Objects.requireNonNull(rows, "rows"));
        }
    }

    public record Snapshot(
            String id, List<Partition> partitions) {
        public Snapshot {
            if (id == null || id.isBlank()) {
                throw new IllegalArgumentException("Invalid snapshot ID");
            }
            partitions = List.copyOf(
                    Objects.requireNonNull(partitions, "partitions"));
        }
    }

    // Partial được gắn vào source cut + rule version + part ID.
    public record Partial(
            String snapshotId,
            String ruleVersion,
            String partitionId,
            Map<GroupKey, Totals> grouped,
            long acceptedRows) {
        public Partial {
            grouped = Map.copyOf(
                    Objects.requireNonNull(grouped, "grouped"));
            if (acceptedRows < 0) {
                throw new IllegalArgumentException(
                        "Negative accepted row count");
            }
        }
    }

    private static final Totals ZERO = new Totals(0L, 0L);
    private static final Comparator<GroupKey> GROUP_ORDER =
            Comparator.comparing(GroupKey::tenantId)
                      .thenComparing(GroupKey::region);

    private static void requireText(String s, String field) {
        if (s == null || s.isBlank()) {
            throw new IllegalArgumentException(
                    "Missing " + field);
        }
    }

    private static void validate(Snapshot snapshot) {
        Objects.requireNonNull(snapshot, "snapshot");
        Set<String> partIds = new HashSet<>();
        Set<OrderKey> orderIds = new HashSet<>();

        for (Partition part : snapshot.partitions()) {
            if (!partIds.add(part.id())) {
                throw new IllegalArgumentException(
                        "Duplicate partition: " + part.id());
            }

            for (Order order : part.rows()) {
                requireText(order.tenantId(), "tenant");
                requireText(order.orderId(), "orderId");
                requireText(order.region(), "region");
                Objects.requireNonNull(order.status(), "status");
                if (order.amountCents() < 0) {
                    throw new IllegalArgumentException(
                            "Negative order amount");
                }

                OrderKey key = new OrderKey(
                        order.tenantId(), order.orderId());
                if (!orderIds.add(key)) {
                    throw new IllegalArgumentException(
                            "Duplicate entity across snapshot: " + key);
                }
            }
        }
    }

    private static boolean eligible(Order order) {
        return order.status() == Status.CONFIRMED;
    }

    private static GroupKey group(Order order) {
        return new GroupKey(
                order.tenantId(), order.region());
    }

    private static SortedMap<GroupKey, Totals> ordered(
            Map<GroupKey, Totals> values) {
        SortedMap<GroupKey, Totals> copy =
                new TreeMap<>(GROUP_ORDER);
        copy.putAll(values);
        return Collections.unmodifiableSortedMap(copy);
    }

    // Tương đương "đưa mọi dòng về trung tâm".
    public static SortedMap<GroupKey, Totals> centralized(
            Snapshot snapshot) {
        validate(snapshot);

        Map<GroupKey, Totals> values = new HashMap<>();
        for (Partition partition : snapshot.partitions()) {
            for (Order order : partition.rows()) {
                if (!eligible(order)) continue;

                values.merge(
                        group(order),
                        new Totals(order.amountCents(), 1),
                        Totals::plus);
            }
        }
        return ordered(values);
    }

    // Một worker nguồn xử lý một partition cục bộ.
    private static Partial localAggregate(
            String snapshotId,
            String ruleVersion,
            Partition partition) {
        Map<GroupKey, Totals> values = partition.rows().stream()
                .filter(NearDataAggregationExample::eligible)
                .collect(Collectors.groupingBy(
                        NearDataAggregationExample::group,
                        HashMap::new,
                        Collectors.reducing(
                                ZERO,
                                order -> new Totals(
                                        order.amountCents(), 1L),
                                Totals::plus)));

        long accepted = values.values().stream()
                .mapToLong(Totals::count)
                .reduce(0L, Math::addExact);

        return new Partial(
                snapshotId, ruleVersion, partition.id(),
                values, accepted);
    }

    public static List<Partial> computeLocal(
            Snapshot snapshot, String ruleVersion) {
        validate(snapshot);
        requireText(ruleVersion, "ruleVersion");

        List<Partial> partials = new ArrayList<>();
        for (Partition partition : snapshot.partitions()) {
            partials.add(localAggregate(
                    snapshot.id(), ruleVersion, partition));
        }
        return List.copyOf(partials);
    }

    // Coordinator nhận các kết quả có thể bị gửi lại.
    // Chỉ một partial được chọn cho mỗi partition logic.
    public static SortedMap<GroupKey, Totals> mergeCommitted(
            String snapshotId,
            String ruleVersion,
            Set<String> expectedPartitions,
            List<Partial> received) {

        requireText(snapshotId, "snapshotId");
        requireText(ruleVersion, "ruleVersion");
        Objects.requireNonNull(expectedPartitions,
                "expectedPartitions");
        Objects.requireNonNull(received, "received");

        Map<String, Partial> committedByPart = new HashMap<>();

        for (Partial part : received) {
            if (!snapshotId.equals(part.snapshotId())
                    || !ruleVersion.equals(part.ruleVersion())
                    || !expectedPartitions.contains(
                            part.partitionId())) {
                throw new IllegalArgumentException(
                        "Unexpected partial: " + part.partitionId());
            }

            Partial previous =
                    committedByPart.putIfAbsent(
                            part.partitionId(), part);
            if (previous != null && !previous.equals(part)) {
                throw new IllegalStateException(
                        "Conflicting partition partial: "
                                + part.partitionId());
            }
        }

        if (!committedByPart.keySet()
                .equals(expectedPartitions)) {
            throw new IllegalStateException(
                    "Missing committed partitions");
        }

        Map<GroupKey, Totals> combined = new HashMap<>();
        for (Partial partial : committedByPart.values()) {
            for (var entry : partial.grouped().entrySet()) {
                combined.merge(
                        entry.getKey(),
                        entry.getValue(),
                        Totals::plus);
            }
        }
        return ordered(combined);
    }

    private static List<Order> sampleP0() {
        return List.of(
                new Order("A","DH01","HCM",10000,
                        Status.CONFIRMED),
                new Order("A","DH02","HCM",20000,
                        Status.CANCELED),
                new Order("B","DH01","HN",5000,
                        Status.CONFIRMED),
                new Order("A","DH03","HCM",0,
                        Status.CONFIRMED));
    }

    private static List<Order> sampleP1() {
        return List.of(
                new Order("A","DH04","HCM",7000,
                        Status.CONFIRMED),
                new Order("B","DH02","HN",3000,
                        Status.CONFIRMED),
                new Order("A","DH05","DN",12000,
                        Status.CONFIRMED),
                new Order("B","DH03","HN",4000,
                        Status.CANCELED));
    }

    private static List<Order> sampleP2() {
        return List.of(
                new Order("A","DH06","DN",8000,
                        Status.CONFIRMED),
                new Order("B","DH04","HCM",6000,
                        Status.CONFIRMED),
                new Order("A","DH07","HCM",1000,
                        Status.CONFIRMED),
                new Order("B","DH05","HN",2000,
                        Status.CONFIRMED));
    }

    public static void main(String[] args) {
        Snapshot snapshot = new Snapshot(
                "orders-cut-2026-11-29-v1",
                List.of(
                        new Partition("P0", sampleP0()),
                        new Partition("P1", sampleP1()),
                        new Partition("P2", sampleP2())));

        var baseline = centralized(snapshot);
        var partials = computeLocal(
                snapshot, "summary-rule-v1");

        Set<String> expected =
                Set.of("P0", "P1", "P2");

        // Một retry P0 gửi lại bản partial y hệt.
        List<Partial> delivered = new ArrayList<>(partials);
        delivered.add(partials.get(0));

        var merged = mergeCommitted(
                snapshot.id(), "summary-rule-v1",
                expected, delivered);

        if (!baseline.equals(merged)) {
            throw new AssertionError(
                    "Local aggregation changed result");
        }

        long physical = snapshot.partitions().stream()
                .mapToLong(p -> p.rows().size()).sum();
        long eligible = partials.stream()
                .mapToLong(Partial::acceptedRows).sum();
        long entries = partials.stream()
                .mapToLong(p -> p.grouped().size()).sum();

        Totals all = merged.values().stream()
                .reduce(ZERO, Totals::plus);

        System.out.println("Equivalent="
                + baseline.equals(merged));
        System.out.printf(
                "Rows: raw=%d, eligible=%d, "
                        + "partialEntries=%d, resultGroups=%d%n",
                physical, eligible, entries, merged.size());

        merged.forEach((key, value) ->
                System.out.printf("%s/%s: %s%n",
                        key.tenantId(), key.region(), value));

        System.out.println("ALL=" + all);
        if (physical != 12L || eligible != 10L
                || entries != 9L
                || all.sumCents() != 54000L
                || all.count() != 10L) {
            throw new AssertionError("Reconciliation failed");
        }
    }
}
~~~

### 8.1. Kết quả kỳ vọng

~~~text
Equivalent=true
Rows: raw=12, eligible=10, partialEntries=9, resultGroups=4
A/DN: Totals[sumCents=20000, count=2]
A/HCM: Totals[sumCents=18000, count=4]
B/HCM: Totals[sumCents=6000, count=1]
B/HN: Totals[sumCents=10000, count=3]
ALL=Totals[sumCents=54000, count=10]
~~~

**Lưu ý về thứ tự:** `TreeMap` dùng comparator trên `tenantId` rồi `region` để hiển thị ổn định. Tính đúng của `sum/count` **không phụ thuộc thứ tự partial** khi không có overflow và input không trùng; nhưng kết quả xuất ra cần một thứ tự rõ nếu dùng để diff hoặc báo cáo tái lập theo từng dòng.

### 8.2. Vì sao không coi code này là distributed engine?

Mỗi `Partition` ở đây chỉ là một object `List` trong cùng JVM. Không có network, remote storage, data placement, concurrency, source transaction, checkpoint hay sink bền vững. Chương trình minh họa **ngữ nghĩa** của việc lọc/tổng hợp tại partition rồi merge.

Hàm `validate` sử dụng `HashSet<OrderKey>` ở một nơi để phát hiện duplicate toàn snapshot. Đây là **một cách kiểm thử tham chiếu**, không phải giải pháp scale cho hàng tỷ đơn. Nếu snapshot thực không có cam kết uniqueness, sẽ cần **repartition theo OrderKey**, state dedup hoặc nguồn cung cấp bảng current-state chính xác.

`mergeCommitted` dùng một map RAM để **mô phỏng** chọn một partial cho mỗi partition ID. Nó không bảo vệ khỏi crash/retry giữa nhiều tiến trình. Trong sản phẩm cần registry/commit log bền vững, staging theo attempt và chỉ cho phép một partial được chọn theo khóa ổn định. Dù kết quả giá trị giống nhau, một attempt cũ vẫn có thể ghi đè result version mới nếu không có fencing/versioned publication.

### 8.3. Java Stream API là phép tính, không phải placement policy

`Collectors.groupingBy(..., reducing(...))` thể hiện **cách tổng hợp** nhưng không tự chỉ định nó chạy trên node giữ dữ liệu. `parallelStream()` cũng chỉ là cách xử lý song song **trong một JVM**, không tạo shuffle/distributed state across machines.

Để thực sự đẩy phép tính tới nguồn, cần query plan/connector phù hợp, remote execution hoặc worker được đặt gần partition. Nên quan sát **physical plan** và metric network thay vì chỉ nhìn mã Java.

## 9. Đưa phép lọc xuống trước join: cẩn thận ngữ nghĩa

Join là một trong những thao tác dễ làm chi phí shuffle tăng đột biến. Nhưng không phải phép lọc nào cũng có thể di chuyển tùy ý qua join.

### 9.1. Ví dụ inner join

Giả sử cần đơn của **tenant A** và bảng khách hàng:

~~~sql
SELECT o.order_id, c.tier, o.amount_cents
FROM orders o
JOIN customers c
  ON o.tenant_id = c.tenant_id
 AND o.customer_id = c.customer_id
WHERE o.tenant_id = 'A';
~~~

Điều kiện `o.tenant_id='A'` chỉ dựa vào trường của orders và có thể lọc sớm ở nhánh orders nếu nguồn và schema bảo đảm cùng ngữ nghĩa. Khóa join **phải gồm cả `tenant_id` và `customer_id`**; nếu bỏ tenant, hai khách hàng khác tenant có cùng customerId có thể bị ghép sai.

### 9.2. Outer join có bẫy lọc null

~~~sql
SELECT o.order_id, c.tier
FROM orders o
LEFT JOIN customers c
  ON o.tenant_id = c.tenant_id
 AND o.customer_id = c.customer_id
WHERE c.tier = 'GOLD';
~~~

Điều kiện `WHERE c.tier='GOLD'` lọc **các dòng không match** do `c.tier` thành `NULL`, khiến kết quả giống inner join với predicate đó ở nhiều tình huống. Nếu chuyển điều kiện vào `ON` hoặc đẩy nhầm qua nhánh khách hàng, số dòng và ý nghĩa **đơn không match** có thể đổi. Optimizer có thể rewrite khi phép biến đổi tương đương theo SQL semantics; người thiết kế không nên tự đổi vị trí predicate mà không kiểm chứng.

### 9.3. Join trước hay aggregate trước?

Nếu một đơn được join với hai dòng dimension không được version hóa đúng:

~~~text
orders:     DH01, amount=100
dimensions: (customer C, tier=GOLD, v1)
            (customer C, tier=SILVER, v2)
~~~

Join 1:N tạo **hai dòng**, nên aggregate sau join có thể đếm/nhân đôi doanh thu. Cần chốt grain và cách chọn bản dimension tại thời điểm `as-of` trước khi push aggregation hoặc join.

**Pre-aggregate trước join** có thể giảm rất nhiều hàng, nhưng không an toàn nếu những trường để join hoặc nhóm theo dimension bị loại bỏ. Ví dụ báo cáo **doanh thu theo customer tier** không thể chỉ gộp toàn bộ thành `(tenantId,region)` rồi mới join để suy ra tier: thông tin customerId đã mất.

Một hướng đúng khi dimension unique theo customer là pre-aggregate theo `(tenantId,customerId,region)`, join sang dimension rồi merge theo `(tenantId,tier,region)`; điều này vẫn phải xác minh as-of/version và số dòng join.

## 10. Chọn broadcast, colocated hay shuffle join

### 10.1. Colocated join

Hai tập dữ liệu được xem là **colocated theo khóa join** khi các hàng có cùng khóa cần join đã nằm trong phạm vi worker có thể xử lý mà không phải truyền toàn bộ fact đi xa.

Để tuyên bố colocated đúng, thường cần:

- **Cùng khóa join đã chuẩn hóa**, ví dụ `(tenantId,customerId)`.
- **Cùng cách hash/range partition, version và số shard**, hoặc một mapping placement tương đương.
- Dữ liệu của cùng khóa được phân phối đúng; không chỉ tình cờ trùng tên partition.
- Cùng quy tắc **snapshot/reference version**.
- Khả năng truy cập cục bộ hoặc chi phí truy cập hợp lý.

Nếu orders partition theo `orderId` nhưng customers partition theo `customerId`, chỉ vì mỗi bảng có 16 partition **không** có nghĩa join được colocated. Có thể vẫn phải shuffle orders theo customerId.

### 10.2. Broadcast join

Giả sử fact orders có 100 GB dữ liệu và bảng mã vùng chỉ 5 MB. Nếu có 8 worker và mỗi worker cần bảng mã vùng, gửi bản nhỏ tới tất cả worker có thể tốn khoảng:

\[
8\times 5\ \mathrm{MB}=40\ \mathrm{MB}
\]

theo **ước lượng chưa tính compression/protocol**. Như vậy có thể rẻ hơn shuffle phần lớn bảng fact 100 GB. Đây là lý do broadcast/hybrid join hữu ích khi **dimension thật sự nhỏ**.

Nhưng cần kiểm tra:

- Bảng có nhỏ **sau serialize và trong heap** không?
- Mỗi worker/replica có đủ RAM không?
- Dimension snapshot có **cùng version** với fact và giữa các worker không?
- Có tenant nào bị lẫn với tenant khác khi broadcast không?
- Dimension thay đổi liên tục có làm chi phí cập nhật broadcast quá cao không?

Nếu dimension lớn lên đến vài GB, broadcast đến hàng trăm worker có thể gây nổ RAM và lưu lượng; lúc đó shuffle join hoặc lookup qua indexed store có thể phù hợp hơn.

### 10.3. Shuffle join

Khi không có colocated placement và cả hai phía đều lớn, thường phải shuffle theo **khóa join đầy đủ**. Đây có thể là lựa chọn **đúng và cần thiết**, không phải dấu hiệu thiết kế thất bại.

Local filtering/projection vẫn hữu ích **trước shuffle** để giảm payload, miễn không loại các cột/record cần cho ngữ nghĩa join.

### 10.4. Bảng quyết định join

| Bối cảnh | Ưu tiên cân nhắc | Rủi ro |
| --- | --- | --- |
| Fact lớn, dimension nhỏ và ổn định | Broadcast dimension | RAM và snapshot consistency |
| Hai nguồn lớn cùng partition key tương thích | Colocated/local join | Khác hash/version/placement sẽ join thiếu |
| Hai nguồn lớn khác partition | Shuffle theo khóa join | Network, skew, spill |
| Fact đã lọc còn ít dòng | Filter rồi join/shuffle | Predicate có thể phụ thuộc dữ liệu dimension |
| Dimension cần lookup từng record | Indexed/batched lookup | RPC amplification, rate limit và latency |
| As-of temporal join | State/versioned dimension theo thời gian | Late event, retention, watermark |
| Join fan-out lớn | Kiểm soát cardinality/semantics | Nhân bản record và tổng hợp |

## 11. Top-K, DISTINCT và ORDER BY: phép nào đưa xuống được?

### 11.1. Top-K cục bộ có thể cung cấp ứng viên cho Top-K toàn cục

Nếu cần **K giá trị lớn nhất** trên toàn tập hữu hạn, dùng **một comparator tổng ổn định** với tie-breaker duy nhất, mỗi partition có thể giữ **K ứng viên tốt nhất** rồi đưa các ứng viên đó vào bước chọn K cuối. Một phần tử nằm ngoài top-K **của chính partition** không thể nằm trong top-K toàn cục nếu comparator và các giả định về uniqueness được giữ.

Tuy nhiên, nếu phép tính là “top-K sau một join sinh fan-out” hoặc xếp hạng theo **giá trị tổng hợp liên partition**, top-K trước join/aggregate có thể sai. Phải thực hiện các bước tạo điểm xếp hạng chính xác trước khi cắt ứng viên.

### 11.2. DISTINCT không phải cộng số distinct của từng partition

Ví dụ:

~~~text
Partition P0: {DH01, DH02}
Partition P1: {DH02, DH03}
Local distinct counts: 2 và 2
Global distinct count: 3, không phải 4
~~~

Có thể hợp nhất **tập ID** bằng union hoặc dùng một thuật toán/sketch có phép merge đúng, với đánh đổi độ chính xác và bộ nhớ. Nếu biết các partition **không giao nhau theo ID**, khi đó mới có cơ sở cộng local distinct counts.

### 11.3. Global ORDER BY vẫn có chi phí

Sắp cục bộ từng partition không tạo ra **thứ tự toàn cục**. Để xuất dữ liệu sorted chính xác có thể cần merge có thứ tự các stream đã sort, range partition hoặc global shuffle/sort. Không được dùng thứ tự worker hoàn thành làm tie-breaker vì nó thay đổi theo lịch chạy.

## 12. Streaming: “gần dữ liệu” còn là gần keyed state

Trong streaming, dữ liệu có thể không nằm cố định trong file. Nó đi qua broker, partition, state store và các operator sống lâu. **Locality** bao gồm việc đặt operator gần **keyed state** để tránh liên tục gửi cùng entity qua mạng.

### 12.1. Tầng thực thể và tầng tổng hợp

Một stream có revision của đơn hàng có thể thiết kế:

~~~mermaid
flowchart LR
    A["Change log partitioned"] --> B["Validate, normalize"]
    B --> C["Key by (tenantId,orderId)"]
    C --> D["Entity state: latest revision"]
    D --> E["Emit -old/+new delta"]
    E --> F["Local partial combine nếu an toàn"]
    F --> G["Shuffle by (tenantId,region)"]
    G --> H["Aggregate state: sum,count"]
    H --> I["Upsert result + checkpoint"]
~~~

Đầu tiên, tất cả revision của cùng `OrderKey` phải đến owner có state tương ứng, hoặc có cơ chế transaction/ordering tương đương. Chỉ sau khi xác định **đóng góp cũ và mới** mới có thể phát delta để gộp.

Nếu cần sửa vùng HCM → HN, hai delta phải được xử lý nhất quán:

\[
\Delta HCM=(-oldAmount,-1),\qquad
\Delta HN=(+newAmount,+1).
\]

Nếu chỉ một delta được commit rồi worker chết, aggregate theo vùng sai. Đặt operator gần state có thể giảm lượt tra remote, nhưng **không thay thế checkpoint và ranh giới commit**.

### 12.2. Watermark và event time không phải placement policy

Một event đến muộn có thể thuộc cửa sổ đã chốt trước đó. Có thể local-aggregate theo `(key,windowStart)` nhưng các worker phải dùng **cùng định nghĩa event time, timezone, watermark/lateness policy và rule version**.

Không được group theo **processing time ở node cục bộ** rồi merge với nhóm dùng **event time ở node khác**. Kết quả có thể tạo các cửa sổ khác nhau dù cùng event đầu vào.

### 12.3. Giảm network không làm giảm nguồn vô hạn

Một map-side combine giữ state lâu dài có thể làm tăng RAM nếu group cardinality cao hoặc TTL không được thiết kế. Cần giới hạn:

- Số khóa/window state còn hoạt động.
- Kích thước buffer/queue và số request in-flight.
- Retention của dedup/tombstone/state.
- Checkpoint duration và thời gian phục hồi.
- Backpressure từ stage chậm về nguồn hoặc broker.

Nếu producer phát nhanh hơn sink, giảm shuffle bytes có thể giúp nhưng vẫn phải xử lý **source lag, output commit, rate limit và backpressure**. Đừng giữ một queue vô hạn chỉ để tránh shuffle.

## 13. Data locality trong batch, object storage và hệ thống tách compute khỏi storage

### 13.1. Batch trên node chứa file

Khi hệ thống thật sự lưu block ở node worker, đặt task gần block có thể giảm network read. Nhưng node đó vẫn phải có CPU, RAM, I/O và quyền truy cập phù hợp; nếu nó quá tải, chuyển task sang node khác **có thể nhanh hơn** dù phải đọc từ xa.

Một scheduler tốt cân nhắc **data locality delay** và **thời gian đợi tài nguyên**. Chờ quá lâu để lấy slot gần dữ liệu có thể làm job chậm hơn chạy ngay ở node xa.

### 13.2. Object storage: compute có thể không ở cùng node lưu trữ

Trong kiến trúc object storage dùng chung, worker thường đọc dữ liệu qua mạng từ storage service. Ta có thể **giảm dữ liệu đọc** nhờ columnar projection, partition pruning, compression, predicate pushdown hoặc caching, nhưng không thể tùy ý chạy Java UDF trên máy vật lý chứa object.

“Pushdown” chỉ có thật khi **storage/connector thực thi** phép tương ứng. Nếu engine tải toàn bộ object về worker rồi lọc, việc filter vẫn diễn ra ở compute layer, dù kế hoạch SQL trông tương tự.

Cần phân biệt:

- **Bytes scanned at storage**.
- **Bytes transferred to workers**.
- **Bytes sent during shuffle**.
- **Bytes spilled/written as intermediate state**.
- **Bytes written to sink**.

Đôi khi giảm shuffle rất mạnh nhưng vẫn phải scan toàn bộ object; tiết kiệm network shuffle không đồng nghĩa tiết kiệm chi phí storage request hay toàn bộ thời gian.

### 13.3. Data locality không luôn tốt hơn cache/broadcast

Nếu bảng lookup nhỏ được dùng hàng triệu lần, broadcast/caching tại các worker có thể rẻ hơn gửi hàng triệu RPC đến nguồn. Đây là **đưa dữ liệu nhỏ tới phép xử lý**, thay vì đưa phép xử lý tới dữ liệu lớn.

Nếu dữ liệu gốc thay đổi theo thời gian, cache phải có **version/TTL/invalidation** phù hợp. Cache đọc phiên bản khác nhau trên các worker có thể làm kết quả join không tái lập, dù giảm latency.

## 14. Chi phí ẩn: CPU tại nguồn, skew và quyền truy cập

### 14.1. Đừng đẩy phép xử lý nặng vào nguồn giao dịch đang quá tải

Một database đang phục vụ đơn hàng trực tuyến có thể có hạn mức CPU/IO nghiêm ngặt. Đẩy một phép `GROUP BY` phức tạp vào database giúp giảm bytes qua mạng, nhưng có thể:

- Tăng CPU, memory grant, temp spill.
- Cản trở request nghiệp vụ có SLA thấp.
- Giữ transaction/snapshot lâu hơn, làm tăng áp lực version store.
- Gây scan lớn, cache eviction hoặc lock tùy engine.
- Tạo quá nhiều query nhỏ từ các worker.

Khi đó có thể phù hợp hơn nếu **đọc một snapshot/replica** sang hệ phân tích rồi thực hiện aggregate gần bản sao dữ liệu, hoặc tăng tốc bằng materialized view được quản lý.

### 14.2. Skew: node nóng là một chi phí khác

Một partition có 90% record hoặc một GroupKey có 80% sự kiện có thể làm task đó chạy lâu dù các node khác rảnh.

Các lựa chọn có điều kiện:

- **Local pre-aggregation** để giảm record của nhóm nóng trước shuffle.
- **Repartition/salting tạm** với phép merge associative rồi gộp lần cuối.
- **Split oversized partition** để chia công việc scan.
- **Adaptive planning** dựa trên thống kê thực tế.
- **Giới hạn concurrency/queue** để node không bị ép quá khả năng.

Không tự salt `OrderKey` khi cần xử lý revision của cùng thực thể theo thứ tự. Với entity state, chia revision ra nhiều owner mà không hợp nhất có thẩm quyền có thể dẫn đến double-count.

### 14.3. Security và data governance

Projection pushdown giúp **data minimization**, nhưng không tự bảo đảm privacy/security. Những điều phải xác minh:

- Worker/engine có quyền đọc từng tenant, từng bảng và từng cột theo ACL không?
- Cột nhạy cảm có thực sự **không được truyền/ghi log/cache**, hay chỉ bị bỏ sau khi đã tải?
- Dữ liệu có ràng buộc **vùng địa lý** hoặc residency?
- Pushdown có thực thi trong **vùng tin cậy** hay đưa code/user-defined function tới nơi không được phép?
- Snapshot/reference version có được kiểm soát tính toàn vẹn?

Không đặt phép tính gần dữ liệu bằng cách cấp quyền đọc rộng hơn cần thiết cho mọi worker. **Đúng vị trí thực thi phải đi cùng đúng ranh giới bảo mật.**

## 15. Lập kế hoạch: không tối ưu một node mà làm chậm cả job

Một quyết định placement nên xét **toàn đường đi**:

~~~text
Input layout / file format
    -> pruning / scan
    -> validation / dedup / normalization
    -> projection / local combine
    -> join strategy / shuffle
    -> global merge / sort
    -> sink commit / checkpoint
~~~

Tối ưu một bước có thể tạo thêm chi phí ở bước sau. Ví dụ:

- Projection sớm tiết kiệm network nhưng mất khóa cần cho dedup.
- Aggregate sớm giảm bytes nhưng mất customerId cần join.
- Broadcast dimension lớn làm mọi worker hết RAM.
- Colocated join giả định cùng partition nhưng thực tế hash version khác.
- Cố giữ locality bằng cách đợi node bận làm toàn job chậm.
- Map-side combine quá nhiều nhóm làm bộ nhớ local phình và spill.
- Caching tăng tốc đọc nhưng snapshot bị lệch giữa các lần retry.

### 15.1. Một quy trình ra quyết định có thể kiểm chứng

1. **Chốt ngữ nghĩa:** grain, business key, schema, currency/time, rule version và điều kiện hợp lệ.
2. **Vẽ lineage:** nguồn nào, snapshot/cut nào, join/reference version nào và output grain nào.
3. **Xác định ranh giới mạng:** bytes đi từ storage tới compute, giữa workers và tới sink.
4. **Chọn ứng viên pushdown:** pruning, filter, projection, partial aggregate, top-K.
5. **Chọn join strategy:** colocated, broadcast, shuffle, batched indexed lookup.
6. **Tính chi phí và nút thắt:** selectivity, cardinality, skew, CPU/IO nguồn, network, heap, GC.
7. **Kiểm chứng tính đúng:** output của plan tối ưu phải tương đương baseline trên cùng input/rule.
8. **Chèn lỗi:** retry partition, mất worker, partial trùng, checkpoint trước/sau sink, rebalance.
9. **Đo hiệu năng thực:** physical plan, bytes, time, memory, p95/p99, throughput.
10. **Duy trì đường fallback:** khi source không hỗ trợ pushdown, dimension tăng, skew thay đổi hoặc connector mất tính năng.

Đừng chỉ đo wall-clock time của một dataset rất nhỏ: overhead scheduler có thể che giấu lợi ích network của một job 100 GB; ngược lại, những giả định tiết kiệm hàng GB trên giấy không tự chứng minh latency giảm khi source CPU/IO mới là bottleneck.

## 16. Retry, checkpoint và tính đúng của partial aggregation

### 16.1. Cần chốt nguồn, partition và rule

Một partial dùng để merge nên có provenance:

~~~yaml
partial_result:
  job_name: daily-revenue
  logical_run_id: daily-revenue/2026-11-29/cut-01
  input_snapshot_id: orders-cut-2026-11-29-v1
  source_generation: orders-gen-5
  partition_id: P2
  rule_version: summary-rule-v1
  attempt_id: attempt-2
  state:
    - group_key: "A/DN"
      sum_cents: 8000
      count: 1
  committed: true
~~~

Đây là **ví dụ metadata**, không phải schema bắt buộc. Với streaming có thể dùng source offset range và state checkpoint thay cho partition snapshot hữu hạn.

Khi retry cùng partition, attempt mới không biến kết quả thành **đóng góp mới**. Chỉ một partial được chọn cho mỗi `(snapshotId,partitionId,ruleVersion)`. Nếu two attempts ghi partial khác nhau, phải điều tra **input drift, rule drift hoặc lỗi tính toán** — không tự cộng cả hai.

### 16.2. Đọc xong không bằng commit xong

~~~text
Read partition bytes
    != local result computed
    != partial persisted
    != partial selected/committed
    != all partitions covered
    != output published
    != source progress checkpointed consistently
~~~

Nếu worker chết sau khi ghi partial nhưng trước khi scheduler xác nhận, scheduler có thể chạy lại. Merge reducer chỉ được tính các partial đã chọn theo **khóa logic** và giao thức commit. Một sink dùng append không có idempotency có thể ghi hai lần dù phép tính local đúng.

### 16.3. Invariants khi merge

Giả sử `D` là tập bản ghi eligible sau khi đã chốt grain và dedup, và `D_p` là tập thuộc partition p. Cần:

\[
D=\bigcup_p D_p,\qquad
D_p\cap D_q=\varnothing\quad(p\neq q).
\]

Đối với mỗi khóa g:

\[
GlobalCount_g=\sum_p LocalCount_{p,g},
\qquad
GlobalSum_g=\sum_p LocalSum_{p,g}.
\]

Và nếu mọi bản ghi eligible thuộc đúng một nhóm:

\[
\sum_g GlobalCount_g=|D|,
\qquad
\sum_g GlobalSum_g=\sum_{r\in D}amount(r).
\]

Các đẳng thức dựa vào **tập đủ điều kiện và phép toán đúng**, không thể chứng minh từ mỗi output sau cùng nếu nguồn đã bị bỏ sót ngay từ đầu. Cần đối soát coverage manifest/offset, row counts, checksum/lineage và quality rule.

**Không phải phép tổng hợp nào cũng giao hoán:** first/last theo nguồn, session windows, ordered list aggregate hoặc side effect cần giữ **thứ tự và metadata** để merge đúng.

## 17. Metrics để chứng minh lợi ích data locality

| Metric | Vì sao cần |
| --- | --- |
| `input_rows_scanned` / `bytes_scanned` | Nguồn phải đọc bao nhiêu |
| `partitions_pruned` | Có tránh đọc dữ liệu không liên quan? |
| `rows_after_filter` | Predicate selectivity |
| `columns_read` / `projected_bytes` | Projection có thực sự giảm payload? |
| `local_group_cardinality` | Partial map có nhỏ không? |
| `partial_entries_emitted` | Số entry trước shuffle |
| `shuffle_bytes` / `shuffle_records` | Lượng truyền giữa workers |
| `spill_bytes` / `spill_count` | Worker thiếu RAM khi local combine/join? |
| `network_read_bytes` | Đọc storage từ xa tốn bao nhiêu |
| `broadcast_bytes` / `dimension_version` | Chi phí và tính đồng nhất của broadcast |
| `skew_ratio` / `slowest_task_time` | Có partition/key nóng? |
| `source_cpu/io` | Pushdown có làm nguồn quá tải? |
| `worker_cpu/gc/heap` | Tài nguyên phía compute |
| `end_to_end_latency` / `job_duration` | Kết quả toàn job có thực sự cải thiện? |
| `checkpoint_duration` / `source_lag` | Streaming có bị ảnh hưởng vận hành? |
| `partial_retry_count` / `duplicate_partials` | Retry có làm nhân đóng góp? |
| `output_reconciliation_error` | Kết quả tối ưu có khớp baseline không? |
| `sink_commit_latency` | Nút thắt cuối có làm mất lợi ích pushdown? |

**So sánh công bằng:** phải dùng **cùng input snapshot, rule/schema/reference versions, số worker và điều kiện tài nguyên đủ gần nhau** khi đo baseline với plan mới. Nếu một plan bỏ một partition hoặc làm sai điều kiện lọc, latency thấp hơn **không phải** thành công.

## 18. Kiểm thử tính đúng và giới hạn placement

### 18.1. Ma trận kiểm thử

| Tình huống | Kỳ vọng |
| --- | --- |
| Cùng snapshot, baseline và local-merge | Cùng khóa nhóm, sum, count |
| Ba partition của ví dụ, 12 dòng | Eligible 10, tổng 54000, count 10 |
| Một đơn amount = 0 | Count tăng, sum không đổi |
| Hai tenant cùng orderId | Không trộn tenant |
| Bản CANCELED trong current snapshot | Không góp vào kết quả CONFIRMED |
| Changelog gồm v1 CONFIRMED, v2 CANCELED | Không push filter trước chọn latest |
| Duplicate entity qua hai partition | Phát hiện/giải quyết trước local sum |
| Một partition trống | Trả partial rỗng, vẫn ghi nhận coverage |
| Thiếu partition trong merge | Từ chối publish |
| Partial của partition ngoài manifest | Từ chối |
| Retry phát partial y hệt | Không cộng hai lần |
| Cùng partition ID, partial khác | Báo conflict, không tự chọn |
| Source snapshot khác giữa partial | Từ chối merge |
| Rule version khác giữa partial | Từ chối |
| Đổi số worker, chia lại partition | Kết quả nghiệp vụ tương đương khi coverage đúng |
| Đổi thứ tự merge sum/count chính xác | Giá trị tương đương |
| `long` overflow | Phát hiện bằng `Math.addExact` |
| Push projection làm mất khóa dedup | Không chấp nhận plan |
| Partition theo UTC day, business zone khác | Quét đủ partition giao cắt khoảng |
| Join key thiếu tenant | Phát hiện fan-out/mix sai |
| Dimension có nhiều version | As-of join và uniqueness được xác minh |
| Broadcast dimension quá lớn | Fallback shuffle/lookup theo tài nguyên |
| Colocated join khác hash/schema/partitioner | Không tuyên bố colocated, thực hiện repartition |
| Global top-K | Comparator/tie-breaker xác định và merge ứng viên đúng |
| Partition nóng | Đo straggler, spill và thời gian toàn job |
| Worker crash sau ghi partial | Không double count khi retry |
| Streaming rebalance | State và offset chuyển owner nhất quán |
| Storage không hỗ trợ pushdown | Kế hoạch fallback vẫn đúng, chỉ hiệu năng có thể khác |
| Giới hạn quyền theo tenant | Không truyền/đọc cột hoặc tenant không được phép |

### 18.2. Đối chiếu trực tiếp với Java

Đoạn code chạy trong một phương thức kiểm thử có thể sử dụng snapshot của mục 8:

~~~java
var baseline =
        NearDataAggregationExample.centralized(snapshot);
var parts =
        NearDataAggregationExample.computeLocal(
                snapshot, "summary-rule-v1");

var merged =
        NearDataAggregationExample.mergeCommitted(
                snapshot.id(), "summary-rule-v1",
                java.util.Set.of("P0", "P1", "P2"), parts);

if (!baseline.equals(merged)) {
    throw new AssertionError(
            "Pushdown/local aggregate changed results");
}

// Gửi lại cùng partial là retry, không phải đóng góp mới.
var received = new java.util.ArrayList<>(parts);
received.add(parts.get(0));

var retrySafe =
        NearDataAggregationExample.mergeCommitted(
                snapshot.id(), "summary-rule-v1",
                java.util.Set.of("P0", "P1", "P2"), received);

if (!baseline.equals(retrySafe)) {
    throw new AssertionError(
            "Duplicate partition partial changed result");
}
~~~

Đây là **test giá trị và quy tắc merge trên RAM**. Nó không chứng minh source thật cung cấp snapshot bất biến, storage có pushdown, hay sink có transaction. Cần test tích hợp với physical plan, thay đổi partition count, crash/replay, versioned reference, lỗi join và bảo mật nguồn.

### 18.3. Property-based tests

Với phép tổng hợp có identity và associative merge:

1. **Partition invariance:** chia cùng `D` thành nhiều tập con không giao nhau theo các cách khác nhau, kết quả không đổi.
2. **Merge identity:** hợp nhất partial rỗng không đổi kết quả.
3. **Merge associativity:** `(A⊕B)⊕C = A⊕(B⊕C)` trong miền số học hợp lệ.
4. **Conservation:** tổng count bằng số bản ghi eligible, tổng sum bằng tổng amount eligible.
5. **Retry idempotency ở cấp partition:** hai bản ghi partial cùng khóa logic không được tính hai lần.
6. **No publication on missing source:** thiếu partition/snapshot nào phải từ chối.
7. **Join cardinality:** kiểm tra fan-out có được phép và không nhân số liệu sai.
8. **Input lineage:** mọi output gắn được source cut/rule/dimension version đã dùng.

Cần tránh một ngộ nhận: phép cộng partial **không idempotent** (`S⊕S ≠ S` nếu S khác 0). Vì thế **chọn một partial** trước merge mới tạo hành vi retry an toàn; không phải toán tử cộng tự loại được bản sao.

## 19. Bài tập thực hành có đáp án

Một doanh nghiệp có dữ liệu đơn hàng **100 GB**, bảng danh mục sản phẩm **8 MB**, 16 worker, mỗi worker có 4 GiB heap còn trống theo chính sách. Đơn được partition theo `orderId`; danh mục được partition theo `productId`. Mục tiêu là tính **doanh thu của đơn hiện hành theo ngành hàng**.

**Câu hỏi 1.** Có thể nói đơn và danh mục đã colocated join vì cả hai có 16 partition không?

**Đáp án:** **Không**. Partition key khác nhau (`orderId` và `productId`), nên các dòng cùng productId có thể nằm ở nhiều worker. Cần broadcast dimension nếu phù hợp, repartition fact theo productId, hoặc cơ chế lookup khác.

**Câu hỏi 2.** Broadcast bảng 8 MB tới 16 worker có thể tốn bao nhiêu byte truyền gần đúng?

**Đáp án:** Khoảng `16×8 MB=128 MB` theo ước lượng thô, **chưa tính protocol/replication/compression**. Cần đo RAM sau giải mã và tác động khi dimension version thay đổi.

**Câu hỏi 3.** Có thể lọc `status='CONFIRMED'` ngay trên changelog nhiều revision rồi cộng tiền không?

**Đáp án:** **Không** nếu báo cáo hỏi **đơn hiện hành**. Bản CONFIRMED cũ có thể đã bị CANCELED mới hơn. Phải chọn state/revision có thẩm quyền trước khi lọc.

**Câu hỏi 4.** Sau khi đã có snapshot một dòng mỗi đơn, vì sao nên project ít cột?

**Đáp án:** Giảm byte scan/transfer và bộ nhớ cho các phép xử lý sau. Nhưng vẫn phải giữ **khóa join productId, tenant, amount, status và metadata cần kiểm chứng** đến đúng bước sử dụng.

**Câu hỏi 5.** Có thể aggregate toàn bộ doanh thu theo `tenantId` trước khi join danh mục ngành hàng không?

**Đáp án:** Không nếu đầu ra cần **ngành hàng**: sau khi gộp chỉ còn tenant, thông tin sản phẩm đã mất. Có thể pre-aggregate theo **`(tenantId,productId)`** nếu mỗi productId join duy nhất với ngành hàng theo snapshot/as-of đúng, rồi merge theo ngành sau join.

**Câu hỏi 6.** Cùng partition bị retry gửi partial giống nhau hai lần. Phép cộng sum/count có tự loại trùng không?

**Đáp án:** **Không**. Cần chọn **một** bản partial committed cho partition ID/source cut/rule version trước khi merge.

**Câu hỏi 7.** Nếu filter giảm số dòng 95% nhưng local combine tăng CPU storage 50%, có nên bật không?

**Đáp án:** **Chưa thể kết luận**. Đo wall-clock toàn job, cost, CPU/IO tại nguồn, network, SLA công việc khác, GC, spill và độ trễ sink. Tối ưu không được làm quá tải nguồn giao dịch.

**Câu hỏi 8.** Khi nào shuffle thực sự cần?

**Đáp án:** Khi dữ liệu có quan hệ theo khóa chưa được colocate, cần dedup/join/aggregate hoặc sort toàn cục mà không có placement/index khác bảo đảm đúng. Shuffle là chi phí cần thiết nếu tính đúng đòi hỏi.

**Câu hỏi 9.** Một query đọc business day theo múi giờ VN nhưng storage partition theo ngày UTC. Có được chỉ quét một UTC date trùng tên ngày không?

**Đáp án:** **Không**. Cần tính khoảng UTC của ngày nghiệp vụ, chọn mọi partition UTC **giao cắt** khoảng đó, rồi áp filter chính xác.

**Câu hỏi 10.** Nếu source không hỗ trợ SQL pushdown nhưng worker vẫn lọc tại partition trước shuffle, có lợi ích không?

**Đáp án:** Có thể **giảm shuffle bytes**, nhưng không nhất thiết giảm **storage bytes scanned/read**. Phải đo đúng ranh giới và gọi cơ chế theo khả năng thực tế.

## 20. Checklist thiết kế data locality

Trước khi chọn vị trí xử lý, hãy xác nhận:

- **Đầu vào:** snapshot/source cut, partition keys, tính bất biến và dữ liệu có trùng revision không?
- **Kết quả:** grain/GroupKey, sum/count, currency, rule version, cách xử lý null và tombstone?
- **Pruning:** có thể bỏ partition theo khóa/ngày mà không thiếu dữ liệu do timezone hoặc schema drift?
- **Predicate:** đẩy lọc có đổi nghĩa sau dedup/join/as-of hay không?
- **Projection:** có giữ đủ khóa/entity/version/time/lineage cho các bước sau?
- **Aggregation:** phép merge có identity, associative và không tính trùng partition?
- **Join:** có thật sự colocated, broadcast đủ nhỏ, hay phải shuffle đúng khóa?
- **Độ lớn:** selectivity, distinct keys, bytes trước/sau compression và skew ra sao?
- **Nguồn:** storage/database có hỗ trợ pushdown và có đủ CPU/I/O không?
- **Phân tán:** partition owner, retry, checkpoint và commit partial có nhất quán?
- **Streaming:** keyed state, watermark, TTL, backpressure và kết quả điều chỉnh?
- **Bảo mật:** có tránh di chuyển dữ liệu nhạy cảm và đúng giới hạn tenant/residency?
- **Quan sát:** đã đo scan/shuffle/spill bytes, CPU, memory, p95/p99 và thời gian end-to-end?
- **Kiểm thử:** baseline và plan tối ưu có cùng kết quả trên cùng snapshot/rule không?

**Kết luận:** Đưa phép xử lý tới gần dữ liệu **khi phù hợp** nghĩa là **giảm chuyển dữ liệu không cần thiết nhưng giữ nguyên hợp đồng nghiệp vụ**. Partition pruning, predicate/projection pushdown, local aggregation và colocated/broadcast join có thể giúp giảm scan, shuffle và áp lực network. Tuy nhiên, không phải mọi lọc/join/aggregate đều đẩy xuống an toàn: lựa chọn còn phụ thuộc **grain, revision, thứ tự, khóa join, source cut, cardinality, CPU/I/O tại nguồn, bảo mật và cơ chế retry/commit**. Trong DATA_PROCESSING, một pipeline Java Collections/Stream API, batch, streaming hoặc xử lý phân tán tốt là pipeline đặt **phép tính đúng vào ranh giới đúng**, đo chi phí thực tế và kiểm chứng rằng tối ưu hiệu năng không thay đổi kết quả.
