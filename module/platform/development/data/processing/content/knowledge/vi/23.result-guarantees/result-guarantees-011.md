# Đối soát số lượng, giá trị tổng hợp và các bất biến cuối luồng

## 1. Job thành công chưa chứng minh được kết quả đúng

Trong **DATA_PROCESSING**, pipeline đọc dữ liệu, chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng Java Collections, Stream API hoặc hệ thống batch, streaming và xử lý phân tán. Ngoài tính toán, pipeline còn phải xử lý state, cửa sổ thời gian, backpressure, checkpoint, retry và công bố kết quả.

Giả sử một job báo cáo doanh thu theo `(tenantId,region)`. Các worker kết thúc không có exception, sink ghi thành công và scheduler đánh dấu `SUCCESS`. Nhưng job có thể vẫn sai:

- Thiếu một source partition nhưng không có worker nào báo lỗi.
- Một event được phát lại sau retry và bị cộng thêm một lần.
- Join với dimension nhiều phiên bản làm một đơn thành hai dòng.
- Một đơn có giá trị 0 bị bỏ, khiến `sum` không đổi nhưng `count` sai.
- Một bước tổng hợp làm tròn `average` quá sớm.
- Hai worker áp dụng khác nhau quy tắc chọn revision hiện hành.
- Một attempt cũ ghi đè báo cáo correction vừa công bố.
- Sự kiện đến muộn bị đếm vào nhầm event-time window.
- Source offset được commit dù output vẫn chỉ nằm trong RAM.

**Đối soát (reconciliation)** là quá trình so kết quả đã tạo với **hợp đồng và bằng chứng độc lập cần thiết**, không chỉ kiểm tra code chạy hết. **Bất biến (invariant)** là một quan hệ phải luôn đúng trong phạm vi đã xác định, ví dụ tổng số bản ghi được phân loại bằng số bản ghi đã quét hoặc tổng số đơn theo nhóm bằng số đơn đủ điều kiện.

**Một bất biến đúng trong nhóm dữ liệu sai vẫn chưa đủ.** Nếu reader bỏ một partition từ trước khi bắt đầu đếm, các phương trình cộng trên phần dữ liệu còn lại có thể hoàn toàn cân bằng. Do đó bài này luôn phân biệt **internal consistency** với **source completeness**.

### 1.1. Mục tiêu

Sau bài học, người học cần:

1. Định nghĩa phạm vi **snapshot, source cut, phiên bản quy tắc và grain dữ liệu** trước khi so số lượng.
2. Lập ledger `scanned/invalid/duplicate/filtered/eligible` không chồng lặp.
3. Kiểm chứng `sum/count` theo partition, khóa nhóm và tổng toàn cục.
4. Nhận diện kiểm tra phụ thuộc **join cardinality, revision, null, window và currency**.
5. Dùng Java 17 xây một ví dụ có lỗi được phát hiện thay vì âm thầm bỏ qua.
6. Thiết kế quality gate, checkpoint/sink commit và bản kết quả có version.
7. Thử các lỗi mất part, trùng partial, replay, data drift và công bố muộn.

## 2. Năm mặt của bảo đảm kết quả

| Khía cạnh | Câu hỏi | Loại bằng chứng |
| --- | --- | --- |
| **Đầy đủ** | Đã đọc hết input bắt buộc chưa? | Manifest, file/range/partition count, offset, checksum |
| **Duy nhất** | Có một đóng góp nghiệp vụ bị tính hai lần? | Event ID/entity key, dedup state, commit registry |
| **Hợp lệ** | Bản ghi lỗi đi đâu và vì sao? | Validation rule, quarantine, reason code |
| **Nhất quán số** | Sum/count theo nhóm và partition có bảo toàn? | Ledger, aggregate state, phép tính tham chiếu |
| **Nhất quán công bố** | Consumer có đọc đúng bản committed, không trùng, không cũ? | Result version, transaction, fencing, readback |

Trong luồng streaming còn có **đúng thời điểm**: kết quả thuộc event-time window, watermark, source cut, allowed lateness và phiên bản báo cáo nào? Một báo cáo đúng về số tiền nhưng gắn vào **ngày nghiệp vụ sai** là kết quả sai.

Đừng so `số dòng raw` với `số dòng aggregate` nếu hai loại có grain khác nhau. Một triệu đơn tạo mười dòng tổng theo khu vực không có nghĩa mất 999.990 đơn. Phải so **tổng `count` của các nhóm** với số đơn đủ điều kiện, nếu mỗi đơn đóng góp đúng một nhóm.

## 3. Hợp đồng đối soát: chốt trước khi chạy

Một hợp đồng ví dụ:

| Trường | Giá trị minh họa | Vì sao cần |
| --- | --- | --- |
| Job | `daily-confirmed-orders` | Xác định phép tính |
| `businessDate` / `ZoneId` | `2026-11-29` / `Asia/Ho_Chi_Minh` | Đúng kỳ nghiệp vụ |
| Khoảng event time | `[dayStart,nextDayStart)` | Không đếm hai lần tại biên |
| `sourceSnapshotId` | `orders-2026-11-29-cut-0215` | Input bất biến |
| `manifest` | `P0,P1,P2` | Xác minh đủ partition |
| `ruleVersion` | `confirmed-revenue-v3` | Quy tắc filter/dedup/normalize |
| Grain đầu vào | Một trạng thái hiện hành trên `(tenantId,orderId)` | Không cộng tất cả revision |
| Grain đầu ra | `(tenantId,region)` | Mỗi nhóm là một row |
| Tiền | `amountCents: long`, cùng currency | Cộng chính xác |
| Không hợp lệ | Quarantine hoặc chặn, có reason | Không làm rơi im lặng |
| Trùng | Chọn đúng một current-state ảnh | Không double count |
| Output | Commit có điều kiện sau quality gate | Tránh bảng chưa hoàn tất |
| Late data | Result correction/version riêng | Không thay input retry kỹ thuật |

**Không áp dụng grain này cho mọi nguồn.** Nếu đọc immutable payment events, bản ghi duy nhất có thể theo `eventId`; hai thanh toán cho một đơn vẫn là hai sự kiện hợp lệ. Nếu đọc order changelog, phải chọn **revision có thẩm quyền** hoặc áp before/after delta để xây state trước khi tổng hợp doanh thu đơn hiện hành.

### 3.1. Snapshot/cut là một phần của phép so

Ví dụ cùng ngày nghiệp vụ:

~~~text
Cut A, 00:30: 9.800 đơn đã quan sát
Cut B, 02:15: 9.930 đơn đã quan sát
~~~

Hai báo cáo có thể đều đúng nếu Cut B chứa dữ liệu đến muộn. Đối soát đúng là:

- **Retry cùng cut/rule/reference version:** kết quả nghiệp vụ phải tương đương.
- **Khác cut:** ghi nhận bổ sung, sửa/xóa và công bố version mới nếu cần.
- **Khác rule version:** phải kiểm toán thay đổi và không giả đó là retry kỹ thuật.
- **Cùng cut nhưng khác kết quả:** xác minh input thật bất biến, nguồn/serializer/clock có drift hay không.

Không chỉ ghi một timestamp lên YAML rồi coi đã chụp snapshot. Nguồn phải **thực sự hỗ trợ lát cắt có thể truy lại** hoặc cursor/manifest có thẩm quyền.

## 4. Ledger phân loại bản ghi

Đặt thứ tự xử lý cho một snapshot:

~~~mermaid
flowchart TD
    A["Đọc đủ partition theo manifest"] --> B["Validate + normalize"]
    B -->|Không hợp lệ| I["INVALID / quarantine"]
    B -->|Hợp lệ| C["Dedup theo grain có thẩm quyền"]
    C -->|Trùng giống nội dung| D["DUPLICATE / no contribution"]
    C -->|Trùng xung đột| X["CONFLICT / BLOCK"]
    C -->|Bản duy nhất| F["Filter theo rule báo cáo"]
    F -->|Không thuộc báo cáo| E["FILTERED"]
    F -->|Thuộc báo cáo| G["ELIGIBLE -> aggregate"]
    G --> H["Per-partition / global reconciliation"]
    H --> J["Quality gate -> publication"]
~~~

Với mỗi record được quét và được xếp vào **đúng một nhóm kết thúc**:

\[
R_{\mathrm{scanned}}
=R_{\mathrm{invalid}}+
 R_{\mathrm{duplicate}}+
 R_{\mathrm{filtered}}+
 R_{\mathrm{eligible}}.
\]

Vì validation diễn ra trước dedup:

\[
R_{\mathrm{valid}}
=R_{\mathrm{duplicate}}+
 R_{\mathrm{filtered}}+
 R_{\mathrm{eligible}}.
\]

Phương trình chỉ đúng khi có **ngữ nghĩa phân loại trên**. Nếu hệ thống phân loại “late beyond grace”, “skipped by policy” thành các loại riêng, phải thêm các hạng tử tương ứng hoặc ghi rõ quan hệ phân cấp. Không được cộng hai metric **có giao nhau** rồi tuyên bố bảo toàn số dòng.

### 4.1. Invalid khác filtered

- `amountCents=-1` trong ví dụ đơn hàng hiện hành được định nghĩa là **INVALID**, vì hợp đồng chỉ cho số tiền không âm.
- `status=CANCELED` nhưng các trường hợp lệ là **FILTERED**, không phải lỗi dữ liệu.
- `amountCents=0` và `status=CONFIRMED` là **ELIGIBLE**: `sum` tăng 0 nhưng `count` tăng 1.
- Một bản copy giống hệt trạng thái hiện hành đã ghi nhận là **DUPLICATE** nếu hợp đồng chọn coalesce.
- Hai bản cùng entity nhưng payload khác nhau không phải “duplicate an toàn”. Nếu không có revision có thẩm quyền, cần **BLOCK hoặc quarantine conflict**.

Trong các luồng hoàn tiền, số âm có thể là đóng góp hợp lệ. Việc coi số âm là invalid chỉ thuộc **hợp đồng của ví dụ**; không sao chép nguyên điều kiện này sang giao dịch tài chính dạng delta.

### 4.2. Bản ghi bị loại phải có nơi lưu

Nếu có quyền tiếp tục qua record lỗi, nên ghi `sourceId/partition/offset/rawId`, loại lỗi, rule version, timestamp và một representation đủ an toàn để điều tra. Với yêu cầu audit, **quarantine phải bền vững** trước khi cho phép source checkpoint vượt record. Không chỉ `catch(Exception ignored)` rồi tăng counter thành công.

Nếu chính sách yêu cầu **zero invalid** (ví dụ sổ cái), một invalid cũng có thể khiến toàn bộ bản công bố bị chặn, dù các phép tổng hợp của phần còn lại đều cân bằng.

## 5. Bộ dữ liệu xuyên suốt

Ta có snapshot current-state với 3 partition, **12 dòng vật lý**. `rawId` là định danh dòng nguồn, `OrderKey` là `(tenantId,orderId)`. R06 là bản sao giống nội dung của R02 và phải được coalesce.

| Part | rawId | Tenant | Order | Region | amountCents | Status | Nhánh |
| --- | --- | --- | --- | --- | ---: | --- | --- |
| P0 | R01 | A | O01 | HCM | 1000 | CONFIRMED | ELIGIBLE |
| P0 | R02 | A | O02 | HN | 2000 | CONFIRMED | ELIGIBLE |
| P0 | R03 | A | O03 | HCM | 500 | CANCELED | FILTERED |
| P0 | R04 | A | O04 | HCM | -1 | CONFIRMED | INVALID |
| P1 | R05 | B | O01 | HN | 3000 | CONFIRMED | ELIGIBLE |
| P1 | R06 | A | O02 | HN | 2000 | CONFIRMED | DUPLICATE R02 |
| P1 | R07 | A | O05 | HCM | 0 | CONFIRMED | ELIGIBLE |
| P1 | R08 | B | O02 | HN | 4000 | CONFIRMED | ELIGIBLE |
| P2 | R09 | B | O03 | HCM | 1500 | CONFIRMED | ELIGIBLE |
| P2 | R10 | A | O06 | HN | 1000 | CONFIRMED | ELIGIBLE |
| P2 | R11 | B | O04 | HN | 2500 | CANCELED | FILTERED |
| P2 | R12 | A | O07 | HCM | 500 | CONFIRMED | ELIGIBLE |

### 5.1. Ledger theo partition

| Partition | Scanned | Invalid | Duplicate | Filtered | Eligible | Eligible sum |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| P0 | 4 | 1 | 0 | 1 | 2 | 3000 |
| P1 | 4 | 0 | 1 | 0 | 3 | 7000 |
| P2 | 4 | 0 | 0 | 1 | 3 | 3000 |
| **Tổng** | **12** | **1** | **1** | **2** | **8** | **13000** |

Kiểm chứng:

\[
12=1+1+2+8,\qquad
8=2+3+3,\qquad
13000=3000+7000+3000.
\]

Để gán R06 vào nhóm duplicate của P1, ví dụ duyệt partition trong thứ tự `P0→P1→P2`. Production có thể dùng owner theo entity key/source order khác, nhưng phải có quy tắc ổn định. **Tổng số thực thể unique không phụ thuộc cách sắp partition** khi ảnh snapshot giống nhau; chi tiết partition nào nhận nhãn duplicate có thể phụ thuộc thứ tự chọn bản đại diện.

### 5.2. Aggregate theo GroupKey

| GroupKey | Row đóng góp | Sum | Count |
| --- | --- | ---: | ---: |
| (A,HCM) | R01, R07, R12 | 1500 | 3 |
| (A,HN) | R02, R10 | 3000 | 2 |
| (B,HCM) | R09 | 1500 | 1 |
| (B,HN) | R05, R08 | 7000 | 2 |
| **Tổng** | 8 đơn | **13000** | **8** |

Average toàn bộ:

\[
\frac{13000}{8}=1625\ \text{cents/đơn}.
\]

Nếu lấy trung bình **không trọng số** của bốn average khu vực, có thể cho số sai. Để merge đúng, giữ trạng thái trung gian `(sum,count)`, rồi chia khi cần và chỉ khi count khác 0.

## 6. Count invariants phải dựa trên grain

### 6.1. Giữa raw và eligible

Nếu mỗi record vật lý có một quyết định cuối, ledger là một **phân hoạch**. Có thể kiểm tra theo từng partition và toàn cụm. Một partition rỗng có thể hợp lệ nếu manifest nói nó rỗng; không tự coi mọi `scanned=0` là lỗi.

### 6.2. Giữa eligible và group

Nếu một record eligible **chỉ thuộc một nhóm**:

\[
\sum_g count_g=R_{\mathrm{eligible}}.
\]

Nếu pipeline có phép `explode`, một record trở thành nhiều contributions, khi đó phải ghi thêm `contributionCount` rồi so `sum(group.count)=contributionCount`. Không dùng số record trước explode làm đối chứng trực tiếp.

### 6.3. Join 1:N có thể là chủ đích hoặc lỗi

Ví dụ một đơn tham gia ba promotion hợp lệ, join tạo ba cặp order–promotion. Nếu đầu ra muốn đếm **cặp**, ba dòng join có thể đúng. Nhưng nếu đầu ra vẫn là **số đơn duy nhất**, tính `COUNT(*)` sau join có thể nhân ba.

Cần hạch toán `leftInputRows`, `rightInputRows`, `matchedPairs`, `unmatched`, `fanoutDistribution`, key uniqueness và grain sau join. Đối với `LEFT JOIN`, di chuyển điều kiện lọc trên bảng phải từ `ON` sang `WHERE` có thể làm mất các dòng không match.

### 6.4. Dữ liệu versioned không được cộng mọi ảnh

~~~text
DH01 v1: CONFIRMED, amount=100
DH01 v2: CONFIRMED, amount=130
DH01 v3: CANCELED
~~~

Nếu báo cáo là giá trị **hiện hành**, DH01 không đóng góp gì sau v3. Cộng `100+130` là lỗi. Trước khi group, hãy dựng state theo `OrderKey`, chọn revision đúng hoặc áp delta `-old/+new` với transaction/checkpoint phù hợp.

## 7. Value invariants: tổng đúng theo đơn vị và nhóm

Với tập eligible `E` và nhóm không chồng `G`:

\[
ExpectedSum=\sum_{r\in E}amount(r)
=\sum_{g\in G}GroupedSum_g.
\]

Với partitions `P` không chồng và bao phủ đủ:

\[
ExpectedSum=\sum_{p\in P}PartialSum_p
=\sum_g GlobalSum_g.
\]

Cần kiểm tra theo **partition, tenant, currency, region, businessDate/window** và toàn cục khi có ích. Một lỗi chuyển tiền từ HCM sang HN có thể **không đổi tổng toàn cục**, nhưng làm số liệu vùng sai.

### 7.1. Vì sao chỉ kiểm sum chưa đủ?

- Bỏ một record amount=0: sum không đổi, count sai.
- Thiếu một record 100 và double count record 100 khác: sum có thể đúng, nhưng uniqueness sai.
- Phân bổ sai hai vùng: sum toàn cục vẫn đúng, theo vùng sai.
- Hủy một đơn và thêm đơn cùng giá trị: sum không đổi, count và trạng thái có thể khác.
- Cents bị đọc như đồng tiền nguyên: kiểm tra tổng tự tham chiếu có thể không phát hiện lỗi đơn vị.

Cần phối hợp **sum, count, uniqueness, group coverage, source lineage và đối chứng độc lập**.

### 7.2. Exact arithmetic và overflow

Với tiền cùng currency trong đơn vị nhỏ nhất:

~~~java
long nextSum = Math.addExact(currentSum, amountCents);
long nextCount = Math.addExact(currentCount, 1L);
~~~

`Math.addExact` ném exception khi `long` bị tràn thay vì wrap-around. Nếu miền số lớn hơn `long`, chọn `BigInteger`/`BigDecimal` phù hợp. Nếu là ngoại tệ nhiều currency, **không cộng trực tiếp USD và VND**; nhóm theo currency hoặc có bản tỷ giá/as-of version đã chốt.

### 7.3. Dấu phẩy động và độ tái lập

~~~java
double a = (1e16 + (-1e16)) + 1.0; // 1.0
double b = 1e16 + ((-1e16) + 1.0); // 0.0
~~~

Thứ tự merge `double` ảnh hưởng sai số. Với phép đo khoa học, định nghĩa tolerance theo đơn vị và quy tắc tính; với số tiền cần chính xác từng đơn vị, nên dùng số nguyên cents hoặc decimal đúng scale/rounding. Đừng chấp nhận một ngưỡng “±1%” vô căn cứ cho kiểm toán tài chính.

### 7.4. Null và các phép tổng khác

| Chỉ số | State cần giữ | Lưu ý |
| --- | --- | --- |
| `SUM(amount)` | Sum, scale, currency, null policy | Null không mặc định là 0 |
| `COUNT(*)` | Số row đủ điều kiện | Record amount=0 vẫn được đếm |
| `COUNT(amount)` | Số amount khác null | Có thể khác `COUNT(*)` |
| `AVG(amount)` | Sum + count hợp lệ | Không average các average worker |
| Tỷ lệ lỗi | ErrorCount + TotalCount | Không trung bình các tỷ lệ không trọng số |
| Distinct count | Tập ID/mergeable sketch | Không cộng count từ các tập giao nhau |
| Min/max | Cực trị, tie-breaker | Xóa cực trị cần state bổ sung |
| Top-K | K ứng viên và comparator tổng | Cần tie-breaker xác định |

Khi mẫu số bằng 0, average/tỷ lệ có thể **không xác định**. Không biến `0/0` thành một con số 0 hợp lệ trừ khi hợp đồng quy định cách trình bày rõ.

## 8. Internal consistency khác source completeness

Giả sử reader vô tình bỏ P2. Pipeline tính trên P0 và P1 có thể thỏa:

~~~text
scanned = invalid + duplicate + filtered + eligible
sum(group.count) = eligible
sum(group.amount) = eligibleSum
~~~

Tất cả đều cân bằng **trong phạm vi phần đã đọc**, nhưng vẫn thiếu dữ liệu của P2. Vì vậy cần ba tầng:

1. **Internal checks:** phương trình ledger, sum/count, không overflow.
2. **Source coverage:** manifest, expected partition IDs, row count, source offset ranges, checksum, snapshot/cut.
3. **Independent reference:** đối soát từ nguồn có thẩm quyền hoặc con đường tính khác để phát hiện lỗi dùng chung trong pipeline.

Hash/checksum giúp phát hiện file/range khác nhau hoặc hỏng truyền tải khi canonicalization/encoding được chốt, nhưng **không tự chứng minh dữ liệu kinh doanh đúng**. Một manifest đúng checksum vẫn có thể chứa dữ liệu trùng và một join sai vẫn có thể tạo checksum output “ổn định”.

## 9. Ví dụ Java 17: ledger, tổng hợp và quality gate

Ví dụ dưới chạy trong **một JVM**, mô phỏng ba source partitions trong snapshot ở phần 5. Nó:

1. Xác nhận `expectedPartitions` và không cho partition ID xuất hiện hai lần.
2. Duyệt partition theo ID để chọn bản đại diện có thứ tự xác định.
3. Phân loại từng raw record vào một nhánh.
4. Chặn nếu có hai ảnh khác nhau của cùng current `OrderKey`.
5. Tính `eligibleSum/eligibleCount` và `GroupKey→Totals` bằng `Math.addExact`.
6. Kiểm tra ledger theo part/toàn cục và so với expected groups.
7. Không tuyên bố đã giao dịch với sink hoặc checkpoint nguồn.

### 9.1. Mã tự chứa cho Java 17

~~~java
import java.util.*;

public final class ResultReconciliationExample {
    private ResultReconciliationExample() {}

    public enum Status { CONFIRMED, CANCELED }

    public record RawOrder(
            String rawId,
            String tenantId,
            String orderId,
            String region,
            long amountCents,
            Status status) {}

    public record Partition(
            String id, List<RawOrder> rows) {
        public Partition {
            if (id == null || id.isBlank()) {
                throw new IllegalArgumentException("Blank partition ID");
            }
            rows = List.copyOf(Objects.requireNonNull(rows));
        }
    }

    public record Snapshot(
            String id,
            String ruleVersion,
            List<Partition> partitions) {
        public Snapshot {
            if (id == null || id.isBlank()
                    || ruleVersion == null || ruleVersion.isBlank()) {
                throw new IllegalArgumentException("Invalid snapshot");
            }
            partitions = List.copyOf(
                    Objects.requireNonNull(partitions));
        }
    }

    public record OrderKey(String tenantId, String orderId) {}
    public record GroupKey(String tenantId, String region) {}
    public record OrderValue(
            String region, long amountCents, Status status) {}

    public record Totals(long sumCents, long count) {
        public Totals plus(Totals other) {
            Objects.requireNonNull(other);
            return new Totals(
                    Math.addExact(sumCents, other.sumCents()),
                    Math.addExact(count, other.count()));
        }
    }

    public record Counters(
            long scanned, long invalid, long duplicate,
            long filtered, long eligible, long eligibleSum) {

        public Counters plus(Counters other) {
            return new Counters(
                    Math.addExact(scanned, other.scanned()),
                    Math.addExact(invalid, other.invalid()),
                    Math.addExact(duplicate, other.duplicate()),
                    Math.addExact(filtered, other.filtered()),
                    Math.addExact(eligible, other.eligible()),
                    Math.addExact(eligibleSum, other.eligibleSum()));
        }

        public void checkConservation() {
            long classified = Math.addExact(
                    Math.addExact(invalid, duplicate),
                    Math.addExact(filtered, eligible));
            if (scanned != classified) {
                throw new IllegalStateException(
                        "Ledger does not conserve row counts");
            }
        }
    }

    public record PartitionResult(
            String id,
            Counters counters,
            Map<GroupKey, Totals> groups,
            List<String> invalidRawIds) {
        public PartitionResult {
            groups = Map.copyOf(groups);
            invalidRawIds = List.copyOf(invalidRawIds);
        }
    }

    public record Report(
            String snapshotId,
            String ruleVersion,
            List<PartitionResult> partitions,
            Counters counters,
            Map<GroupKey, Totals> groups) {
        public Report {
            partitions = List.copyOf(partitions);
            groups = Map.copyOf(groups);
        }
    }

    private static final Totals ZERO_TOTALS =
            new Totals(0L, 0L);
    private static final Counters ZERO_COUNTS =
            new Counters(0L, 0L, 0L, 0L, 0L, 0L);

    private static boolean nonBlank(String s) {
        return s != null && !s.isBlank();
    }

    private static boolean valid(RawOrder r) {
        return r != null
                && nonBlank(r.rawId())
                && nonBlank(r.tenantId())
                && nonBlank(r.orderId())
                && nonBlank(r.region())
                && r.amountCents() >= 0
                && r.status() != null;
    }

    private static final class PartBuilder {
        long scanned, invalid, duplicate;
        long filtered, eligible, sum;
        final Map<GroupKey, Totals> groups = new HashMap<>();
        final List<String> invalidIds = new ArrayList<>();

        void addEligible(RawOrder row) {
            eligible = Math.addExact(eligible, 1L);
            sum = Math.addExact(sum, row.amountCents());
            GroupKey group = new GroupKey(
                    row.tenantId(), row.region());
            groups.merge(
                    group, new Totals(row.amountCents(), 1L),
                    Totals::plus);
        }

        Counters freezeCounters() {
            return new Counters(
                    scanned, invalid, duplicate, filtered,
                    eligible, sum);
        }
    }

    private static void verifyAggregate(
            Counters counters,
            Map<GroupKey, Totals> groups) {
        counters.checkConservation();
        Totals observed = groups.values().stream()
                .reduce(ZERO_TOTALS, Totals::plus);

        if (observed.count() != counters.eligible()
                || observed.sumCents() != counters.eligibleSum()) {
            throw new IllegalStateException(
                    "Grouped sum/count contradict ledger");
        }
    }

    public static Report reconcile(
            Snapshot snapshot,
            Set<String> expectedPartitions) {

        Objects.requireNonNull(snapshot);
        Objects.requireNonNull(expectedPartitions);
        if (expectedPartitions.isEmpty()) {
            throw new IllegalArgumentException(
                    "Expected manifest is empty");
        }

        List<Partition> source =
                new ArrayList<>(snapshot.partitions());
        source.sort(Comparator.comparing(Partition::id));

        Set<String> actualIds = new HashSet<>();
        for (Partition part : source) {
            if (!actualIds.add(part.id())) {
                throw new IllegalStateException(
                        "Repeated partition " + part.id());
            }
        }
        if (!actualIds.equals(expectedPartitions)) {
            throw new IllegalStateException(
                    "Missing/unexpected source partitions");
        }

        // Bản hiện hành phải duy nhất theo OrderKey.
        // Hai ảnh khác nhau không được tùy ý chọn bản cuối.
        Map<OrderKey, OrderValue> selected = new HashMap<>();
        List<PartitionResult> perPart = new ArrayList<>();
        Map<GroupKey, Totals> allGroups = new HashMap<>();
        Counters all = ZERO_COUNTS;

        for (Partition part : source) {
            PartBuilder b = new PartBuilder();
            for (RawOrder row : part.rows()) {
                b.scanned = Math.addExact(b.scanned, 1L);

                if (!valid(row)) {
                    b.invalid = Math.addExact(b.invalid, 1L);
                    b.invalidIds.add(
                            row == null ? "<null>"
                                    : String.valueOf(row.rawId()));
                    continue;
                }

                OrderKey key = new OrderKey(
                        row.tenantId(), row.orderId());
                OrderValue value = new OrderValue(
                        row.region(), row.amountCents(), row.status());

                OrderValue previous =
                        selected.putIfAbsent(key, value);
                if (previous != null) {
                    if (!previous.equals(value)) {
                        throw new IllegalStateException(
                                "Conflicting entity state: " + key);
                    }
                    b.duplicate = Math.addExact(
                            b.duplicate, 1L);
                    continue;
                }

                if (row.status() != Status.CONFIRMED) {
                    b.filtered = Math.addExact(
                            b.filtered, 1L);
                    continue;
                }

                b.addEligible(row);
            }

            Counters partCounters = b.freezeCounters();
            verifyAggregate(partCounters, b.groups);

            PartitionResult result = new PartitionResult(
                    part.id(), partCounters,
                    b.groups, b.invalidIds);
            perPart.add(result);

            all = all.plus(partCounters);
            for (var entry : result.groups().entrySet()) {
                allGroups.merge(
                        entry.getKey(), entry.getValue(),
                        Totals::plus);
            }
        }

        verifyAggregate(all, allGroups);
        return new Report(
                snapshot.id(), snapshot.ruleVersion(),
                perPart, all, allGroups);
    }

    private static RawOrder r(
            String id, String tenant, String orderId,
            String region, long cents, Status status) {
        return new RawOrder(
                id, tenant, orderId, region, cents, status);
    }

    private static Snapshot sample() {
        return new Snapshot(
            "orders-2026-11-29-cut-0215",
            "confirmed-revenue-v3",
            List.of(
                new Partition("P0", List.of(
                    r("R01","A","O01","HCM",1000,
                        Status.CONFIRMED),
                    r("R02","A","O02","HN",2000,
                        Status.CONFIRMED),
                    r("R03","A","O03","HCM",500,
                        Status.CANCELED),
                    r("R04","A","O04","HCM",-1,
                        Status.CONFIRMED))),
                new Partition("P1", List.of(
                    r("R05","B","O01","HN",3000,
                        Status.CONFIRMED),
                    r("R06","A","O02","HN",2000,
                        Status.CONFIRMED),
                    r("R07","A","O05","HCM",0,
                        Status.CONFIRMED),
                    r("R08","B","O02","HN",4000,
                        Status.CONFIRMED))),
                new Partition("P2", List.of(
                    r("R09","B","O03","HCM",1500,
                        Status.CONFIRMED),
                    r("R10","A","O06","HN",1000,
                        Status.CONFIRMED),
                    r("R11","B","O04","HN",2500,
                        Status.CANCELED),
                    r("R12","A","O07","HCM",500,
                        Status.CONFIRMED)))));
    }

    public static void main(String[] args) {
        Report report = reconcile(
                sample(), Set.of("P0","P1","P2"));

        System.out.println(
                "COUNTS=" + report.counters());

        report.partitions().forEach(part ->
                System.out.println(
                    part.id() + ": " + part.counters()
                    + ", invalidIds=" + part.invalidRawIds()));

        Comparator<GroupKey> keyOrder =
                Comparator.comparing(GroupKey::tenantId)
                          .thenComparing(GroupKey::region);

        report.groups().entrySet().stream()
                .sorted(Map.Entry.comparingByKey(keyOrder))
                .forEach(e -> System.out.println(
                        e.getKey() + " => " + e.getValue()));

        Map<GroupKey, Totals> expected = Map.of(
                new GroupKey("A", "HCM"),
                    new Totals(1500, 3),
                new GroupKey("A", "HN"),
                    new Totals(3000, 2),
                new GroupKey("B", "HCM"),
                    new Totals(1500, 1),
                new GroupKey("B", "HN"),
                    new Totals(7000, 2));

        Counters c = report.counters();
        if (c.scanned() != 12
                || c.invalid() != 1
                || c.duplicate() != 1
                || c.filtered() != 2
                || c.eligible() != 8
                || c.eligibleSum() != 13000
                || !report.groups().equals(expected)) {
            throw new AssertionError(
                    "Reference reconciliation failed");
        }

        System.out.println("RECONCILIATION=PASS");
    }
}
~~~

### 9.2. Kết quả kỳ vọng

~~~text
COUNTS=Counters[scanned=12, invalid=1, duplicate=1, filtered=2, eligible=8, eligibleSum=13000]
P0: Counters[scanned=4, invalid=1, duplicate=0, filtered=1, eligible=2, eligibleSum=3000], invalidIds=[R04]
P1: Counters[scanned=4, invalid=0, duplicate=1, filtered=0, eligible=3, eligibleSum=7000], invalidIds=[]
P2: Counters[scanned=4, invalid=0, duplicate=0, filtered=1, eligible=3, eligibleSum=3000], invalidIds=[]
GroupKey[tenantId=A, region=HCM] => Totals[sumCents=1500, count=3]
GroupKey[tenantId=A, region=HN] => Totals[sumCents=3000, count=2]
GroupKey[tenantId=B, region=HCM] => Totals[sumCents=1500, count=1]
GroupKey[tenantId=B, region=HN] => Totals[sumCents=7000, count=2]
RECONCILIATION=PASS
~~~

### 9.3. Ý nghĩa các quality checks trong code

- **Row conservation:** mỗi `scanned` được kết luận thành một trong bốn trạng thái. Nếu một nhánh quên tăng counter, phát hiện lệch.
- **Group conservation:** `sum(group.count) = eligible` và `sum(group.sum)=eligibleSum` trên từng partition và trên toàn bộ snapshot.
- **Source manifest:** thiếu P2 hoặc có P1 hai lần đều bị từ chối, kể cả khi các số đếm nội bộ còn cân.
- **Current-state uniqueness:** cùng entity khác nội dung bị chặn; bản giống nhau được coalesce.
- **Source evidence:** `invalidIds` minh họa liên kết raw record với lý do loại.
- **Reference:** expected group results được ghi độc lập từ bảng ví dụ, giúp bắt việc một nhóm sai nhưng tổng toàn cục không đổi.

**Giới hạn:** `HashMap` toàn cục dùng để dedup có thể lớn và không phải giải pháp phân tán; production nên partition theo entity key hoặc sử dụng current-state source có ràng buộc uniqueness. `invalidIds` đang ở RAM, không phải quarantine bền vững. Mã chưa có source offset, sink, checkpoint, transaction, currency metadata, join hay time window.

## 10. Batch: manifest và per-partition partial

Với batch hữu hạn, có thể chốt một manifest:

~~~yaml
run:
  job: daily-confirmed-orders
  business_date: "2026-11-29"
  snapshot_id: orders-2026-11-29-cut-0215
  rule_version: confirmed-revenue-v3
  expected_partitions: [P0, P1, P2]
partial:
  partition_id: P1
  attempt_id: attempt-2
  scanned: 4
  invalid: 0
  duplicate: 1
  filtered: 0
  eligible: 3
  eligible_sum_cents: 7000
  status: VALIDATED_NOT_PUBLISHED
~~~

Đây là cấu trúc minh họa, không phải schema chuẩn của một engine. Mỗi partial cần có `snapshotId`, `partitionId` và `ruleVersion`, cùng checksum/manifest hoặc range coverage thích hợp.

### 10.1. Retry cùng partition không là đóng góp mới

Nếu worker A ghi partial P1 rồi chết trước ACK, scheduler có thể chạy lại P1. Worker B tạo partial cùng số. Reducer không được làm:

~~~text
P1 attempt-1: (sum=7000, count=3)
P1 attempt-2: (sum=7000, count=3)
Sai: cộng thành (sum=14000, count=6)
~~~

Phải chọn **một partial committed** cho khóa logic `(job,sourceSnapshot,partitionId,ruleVersion)`. Attempt ID phục vụ staging và đối soát retry, không tạo một nghĩa vụ nghiệp vụ mới. Chọn bằng transaction/conditional commit hoặc giao thức engine được xác minh.

### 10.2. Staging, quality gate và publish

1. Chốt snapshot/source cut, rule/reference version và manifest bắt buộc.
2. Từng partition xử lý vào **staging của attempt**, ghi input counts, output count/sum, checksum và lỗi.
3. Xác nhận mỗi partition có **một partial đã được chọn** và cùng source cut/rule.
4. Kiểm tra ledger, row coverage, contribution grain, group count/sum.
5. So với control totals/đối chứng độc lập nếu cần.
6. Chỉ khi PASS, publish bản output hoàn chỉnh bằng commit/version có thẩm quyền.
7. Lưu reconciliation report cùng result version/commit ID và bằng chứng sink readback.
8. Nếu FAIL, **không** công bố FINAL; giữ staging và lineage cho điều tra.

Một job `SUCCESS` ở scheduler không thay thế bước 3–7. Sink có thể trả ACK cho vài file đã ghi nhưng bản báo cáo vẫn thiếu file/partition còn lại.

## 11. Streaming: đối soát ở một ranh giới nhất quán

Stream liên tục không có “tổng cuối cùng của mọi sự kiện” theo nghĩa hữu hạn. Đối soát phải chọn:

- Một `source offset range` hoặc micro-batch đã commit.
- Một `event-time window` và chính sách watermark/grace cụ thể.
- Một `snapshot/version` của keyed current state.
- Một `checkpoint epoch` có source positions và operator state nhất quán.
- Một `PRELIMINARY/FINAL/CORRECTION` result version.

### 11.1. Incremental updates và retractions

Nếu DH01 ở HCM có amount 10000 rồi sửa thành 13000:

\[
\Delta sum= -10000 + 13000 = +3000,\quad
\Delta count=0
\]

khi đơn vẫn active. Nếu chuyển HCM → HN:

\[
HCM: (-oldAmount,-1),\qquad
HN: (+newAmount,+1).
\]

Nếu hủy, phải retract đóng góp cũ và giữ tombstone/version guard theo retention. Reconciliation cuối cùng so trạng thái current entities với aggregate state, **không** so tổng các sự kiện cập nhật như thể mỗi update là một đơn mới.

### 11.2. Watermark khác offset

- `source offset` chỉ ra dữ liệu nào đã đọc/commit.
- `checkpoint` lưu trạng thái và vị trí nguồn nhất quán để phục hồi.
- `watermark` là tín hiệu tiến độ event time cho phép cửa sổ được phát/dọn theo chính sách.

Một event có offset mới vẫn có thể thuộc event-time window cũ. Nếu watermark đã tiến qua cut theo allowed-lateness policy, event cần side output/quarantine hoặc correction theo contract. Không được đẩy watermark chỉ vì queue lag dài.

### 11.3. So hai aggregate ở hai thời điểm không đồng nhất

Một worker đã xử lý đến offset 1200, worker khác mới đến 900. Nếu lấy counters ngay lúc đó rồi so với snapshot nguồn đã chốt ở offset 1200 **của cả hai partition**, có thể thấy sai lệch dù pipeline còn đang chạy đúng. Phải dùng **consistent cut/checkpoint** hoặc cơ chế snapshot read có cùng epoch/source positions.

## 12. Xử lý phân tán: bao phủ, không chồng lặp và fencing

Với `D` là tập eligible của snapshot và `D_p` thuộc partition p:

\[
D=\bigcup_{p\in P}D_p,\quad
D_p\cap D_q=\varnothing\ (p\ne q).
\]

Khi đó:

\[
GlobalCount_g=\sum_p PartialCount_{p,g},
\quad
GlobalSum_g=\sum_p PartialSum_{p,g}.
\]

**Phép cộng associative không idempotent.** `S+S \ne S` với S khác 0. Do đó merge đúng toán học nhưng cộng hai bản retry vẫn sai kết quả.

### 12.1. Khi đổi số worker

Nếu P1 được tách thành P1a/P1b khi scale, phải bảo đảm **hai phần mới bao phủ đúng P1 và không giao nhau**. Không được merge đồng thời partial P1 cũ với cả P1a/P1b nếu chúng chứa cùng tập dòng. Manifest/partition generation phải tham gia reconciliation.

### 12.2. Owner cũ sống lại

Worker A có lease/epoch 41, bị pause. Worker B nhận epoch 42 rồi commit. A tỉnh lại và ghi bản cũ. Dù ledger của A tự cân bằng, nó **không còn quyền publish**. Sink/state store hoặc commit layer cần fencing/conditional version để từ chối writer đã mất quyền.

### 12.3. Hot key và partial sum

Nếu một region có 90% event, local pre-aggregation có thể giảm shuffle. Nhưng không được tự chia các revision của cùng entity thành nhiều owner không phối hợp. Dedup/state theo `OrderKey` phải được bảo vệ trước khi phát delta/aggregate theo `GroupKey`.

## 13. Tính đúng, freshness và SLA là các chỉ số khác nhau

Một kết quả có số tiền đúng nhưng công bố lúc 04:00 thay vì trước 03:00 có thể **vi phạm SLA**. Một kết quả công bố đúng giờ nhưng sử dụng snapshot thiếu upstream lại **sai completeness**.

| Thuộc tính | Kiểm tra |
| --- | --- |
| Correctness | Sum/count/grain/rule chính xác? |
| Completeness | Đủ source partitions và source cut? |
| Freshness | Checkpoint/source watermark đạt mốc nào? |
| Timeliness | Có công bố trong deadline không? |
| Availability | Consumer có đọc được bản committed không? |
| Reproducibility | Retry cùng snapshot/rule cho cùng kết quả? |

Nếu broker đã hết retention của phần log cần replay sau downtime, ledger trên những dòng còn đọc được không chứng minh đủ input. Cần báo **không thể khôi phục đầy đủ** và kích hoạt backfill từ nguồn đáng tin hoặc quy trình xử lý blocker.

## 14. Quality gate và ngưỡng chấp nhận

| Kiểm tra | Hành vi đề xuất |
| --- | --- |
| Thiếu partition bắt buộc | BLOCK publish |
| Ledger không cân | BLOCK, kiểm tra đường lỗi |
| `sum(group.count) != eligible` | BLOCK |
| `sum(group.sum) != eligibleSum` | BLOCK |
| Duplicate giống payload đã dedup | Ghi metric, có thể PASS |
| Xung đột cùng current entity | BLOCK/quarantine có chủ đích |
| Invalid trong input | Theo rule: BLOCK hoặc WARN+quarantine bền vững |
| Event đến trong grace | Cập nhật window và công bố theo rule |
| Event ngoài grace | Side output hoặc correction |
| `double` lệch trong tolerance hợp đồng | Có thể PASS cho miền đo phù hợp |
| Writer dùng result version cũ | Từ chối commit |
| Job quá deadline | Đánh dấu SLA fail/warning riêng |

**Không gắn một tỷ lệ sai lệch tùy tiện lên invariant tuyệt đối.** Ví dụ “chấp nhận thiếu 1% partitions” có thể loại 90% số tiền nếu một partition lớn nhất bị thiếu. Với tài chính, một đơn vị tiền lệch cũng có thể cần BLOCK; với telemetry thống kê, ngưỡng có thể khác nhưng phải dựa trên chính sách được phê duyệt.

Khi tính `invalidRate=invalid/scanned` và `scanned=0`, mẫu số 0 **không xác định**. Partition rỗng có thể hợp lệ nếu manifest nói nó rỗng; nếu nguồn phải có record, zero cần được điều tra.

## 15. Metadata đối soát và metric vận hành

Một báo cáo đối soát:

~~~yaml
reconciliation:
  job_id: daily-confirmed-orders
  business_date: "2026-11-29"
  input_snapshot_id: orders-2026-11-29-cut-0215
  manifest_version: manifest-42
  rule_version: confirmed-revenue-v3
  result_version: 7
  expected_partitions: 3
  committed_partitions: 3
  scanned_rows: 12
  invalid_rows: 1
  duplicate_rows: 1
  filtered_rows: 2
  eligible_rows: 8
  eligible_sum_cents: 13000
  aggregate_sum_cents: 13000
  aggregate_group_count_sum: 8
  failed_invariants: []
  publication_status: VALIDATED_NOT_PUBLISHED
~~~

`VALIDATED_NOT_PUBLISHED` nghĩa là các phép kiểm đạt, **không** có nghĩa sink đã commit. Khi publish, phải ghi thêm `commitId, publishedAt, ownerEpoch` hoặc bằng chứng phù hợp, cùng khả năng readback/đối soát phía consumer.

| Metric | Ý nghĩa |
| --- | --- |
| `source_partitions_expected/seen/committed` | Coverage |
| `source_rows_expected/scanned` | Bỏ sót tại reader? |
| `invalid/duplicate/filtered/eligible_count` | Vì sao count thay đổi? |
| `quarantine_persisted_count` | Đã bảo vệ bản ghi lỗi? |
| `eligible_sum_by_currency` | Tổng tiền đã chấp nhận |
| `group_count_diff` / `group_sum_diff` | Sai lệch theo nhóm |
| `join_fanout_distribution` | Join có nhân bản ngoài dự kiến? |
| `distinct_entity_count` | Có bao nhiêu entity thực? |
| `late_within_grace/late_beyond_grace` | Late policy được áp? |
| `checkpoint_age` / `source_lag` | Phạm vi đã commit |
| `retry_partials_rejected` | Có cộng trùng partition không? |
| `fencing_rejections` / `latest_result_version` | Writer cũ bị chặn? |
| `reconciliation_duration` | Quality gate có nghẽn? |

Không dùng `orderId` hoặc `eventId` làm label trực tiếp của metric cardinality lớn. Để truy từng record, dùng logs/traces/quarantine có kiểm soát truy cập và retention.

## 16. Ma trận kiểm thử cuối luồng

| Tình huống | Điều kiện PASS |
| --- | --- |
| 12 dòng mẫu | Ledger 12=1+1+2+8 |
| P0/P1/P2 | Eligible 2/3/3, sum 3000/7000/3000 |
| Bốn nhóm | Sum 13000, count 8 |
| Amount=0 | Count tăng, sum giữ nguyên |
| OrderId giống nhưng tenant khác | Không trộn |
| Copy cùng entity cùng nội dung | Coalesce, không cộng thêm |
| Cùng entity nhưng nội dung xung đột | Reject thay vì chọn ngẫu nhiên |
| Status CANCELED hợp lệ | FILTERED, không INVALID |
| Amount âm của ví dụ | INVALID; không âm thầm chuyển 0 |
| Source P2 thiếu | Reject manifest |
| Duplicate partition P1 | Reject hoặc chọn một committed attempt |
| Source/rule version khác | Không merge |
| Invalid/quarantine lưu thất bại | Không advance checkpoint nếu policy cần lưu |
| Reader bỏ trước khi đếm | Đối chứng source manifest phát hiện |
| Join 1:N không mong muốn | Phát hiện fanout |
| GroupKey thiếu tenant | Phát hiện data isolation sai |
| Tổng toàn cục đúng nhưng vùng sai | Per-group reference phát hiện |
| Sum đúng nhưng count thiếu | Count invariant phát hiện |
| `long` overflow | Ném lỗi, không publish |
| `double` merge tree thay đổi | Dùng tolerance nếu contract cho phép |
| Late within grace | Window/correction cập nhật đúng |
| Late beyond grace | Side output/correction có dấu vết |
| Boundary tại endExclusive | Thuộc cửa sổ sau |
| Retry cùng snapshot/rule | Kết quả tương đương |
| Sink commit trước checkpoint | Replay không double side effect |
| Checkpoint nguồn trước sink | Phát hiện và tránh mất record |
| Worker cũ tiếp tục sau lease expiry | Fencing chặn publish |
| Repartition khi scale | Coverage không thiếu/trùng |
| Source retention hết | Không giả báo cáo đủ |
| Output staging chưa commit | Consumer không thấy FINAL |
| Partition nguồn thật sự rỗng | Hợp lệ nếu manifest hỗ trợ |

### 16.1. Test phát hiện xung đột trong Java

Ví dụ kiểm thử có thể đặt cạnh mã mục 9:

~~~java
var conflicting = new ResultReconciliationExample.Snapshot(
    "cut-test", "rule-test", java.util.List.of(
        new ResultReconciliationExample.Partition(
            "P0", java.util.List.of(
                new ResultReconciliationExample.RawOrder(
                    "R1","A","O1","HCM",100,
                    ResultReconciliationExample.Status.CONFIRMED))),
        new ResultReconciliationExample.Partition(
            "P1", java.util.List.of(
                new ResultReconciliationExample.RawOrder(
                    "R2","A","O1","HN",200,
                    ResultReconciliationExample.Status.CONFIRMED)))));

boolean conflictDetected = false;
try {
    ResultReconciliationExample.reconcile(
            conflicting, java.util.Set.of("P0","P1"));
} catch (IllegalStateException expected) {
    conflictDetected = true;
}
if (!conflictDetected) {
    throw new AssertionError(
            "Conflicting current-state rows were accepted");
}
~~~

Đây là code mẫu, chưa chạy tại bước soạn nội dung. Muốn kiểm thử hệ phân tán thực sự, cần giả lập crash ở các điểm: worker tính xong partial nhưng chưa commit, sink ghi xong nhưng checkpoint thất bại, owner cũ vẫn chạy, backpressure pause lâu và source retention hết.

### 16.2. Property-based và metamorphic tests

1. **Partition invariance:** cùng tập entity unique, đổi cách chia partition, sum/count không đổi.
2. **Permutation invariance:** đổi thứ tự record sau khi đã chốt revision/dedup không đổi sum/count chính xác.
3. **Merge identity:** thêm partial rỗng không thay kết quả.
4. **Associativity:** `(A⊕B)⊕C = A⊕(B⊕C)` trong miền số học hợp lệ.
5. **Conservation:** `sum(group.count)=eligible` với single-group contribution.
6. **Idempotent retry:** cùng event/partition xử lý lại không tăng output đã commit.
7. **Version safety:** bản kết quả cũ không thể ghi đè bản mới.
8. **Tenant isolation:** thêm record của B không làm đổi groups của A nếu không có rule cross-tenant.
9. **Numerical safety:** tràn số bị phát hiện.
10. **Window boundary:** event đúng biên endExclusive thuộc window sau.
11. **Quarantine lineage:** record bị loại có bằng chứng, không mất silently.
12. **Reference stability:** retry với cùng cut/rule/dimension cho cùng result.

Property test cần generator sinh cả duplicate, null, value 0, overflow, skew, thiếu partition, event trễ và lỗi join; chỉ sinh dữ liệu đẹp sẽ không kiểm chứng được nhiều bất biến.

## 17. Quy trình điều tra sai lệch

### 17.1. Phân loại nguyên nhân

| Nhóm | Dấu hiệu | Nguồn kiểm tra |
| --- | --- | --- |
| Input coverage | Missing part hoặc row count thấp | Manifest/source cursor, retention |
| Data quality | Invalid bất thường | Schema, normalize, quarantine |
| Duplicate/revision | Count tăng sau retry | Event ID, entity key, state TTL |
| Join | Count tăng sau enrich | Cardinality, dimension version |
| Numeric | Sum lệch, overflow | Currency, scale, rounding, null |
| Time/window | Tổng đúng nhưng sai ngày | Event time, timezone, watermark |
| Partition merge | Một part bị cộng hai lần | Attempt/commit registry |
| Publication | Bản cũ thay bản mới | Version, fencing, sink transaction |
| Reference drift | Các nguồn đối chứng khác nhau | Cut và reference versions |

### 17.2. Các bước xử lý

1. **Chặn công bố FINAL** nếu bất biến bắt buộc FAIL.
2. Giữ staging, input manifest, partial ledgers và failed invariant details.
3. Xác nhận so cùng snapshot/cut, rule, schema, currency và dimension version.
4. Khoanh vùng sai lệch theo partition → tenant → group → time window.
5. Kiểm tra thiếu nguồn, trùng entity/attempt, join fanout, drift/tombstone.
6. Kiểm tra owner/fencing, source checkpoint và sink commit.
7. Sửa nguyên nhân, chạy lại cùng input để kiểm chứng tái lập.
8. Nếu thay input/rule, tạo **result version/correction mới**, không giả là retry cũ.
9. Publish có điều kiện rồi đối soát readback và ghi bằng chứng commit.

### 17.3. Đối soát cũng phải có hiệu năng chấp nhận được

Với tập dữ liệu lớn, không nhất thiết đưa **mọi record** về một coordinator chỉ để kiểm số lượng. Có thể tạo local ledgers/sums/checksums rồi merge, đối chiếu source manifest, và drill-down nhóm/partition lệch. Nhưng **giảm chi phí** không được làm mất kiểm tra bắt buộc như đủ partition, uniqueness và version.

## 18. Bài thực hành có đáp án

Một pipeline báo cáo có:

~~~text
Scanned:                    10.000
Invalid:                       120
Duplicate:                      80
Filtered:                    1.800
Eligible:                    8.000
Group count sum:             7.999
Group amount sum:      125.000.000 cents
Eligible amount sum:   125.000.000 cents
~~~

**Câu 1.** Ledger raw có cân bằng? — **Có**: `120+80+1800+8000=10000`.

**Câu 2.** Có được công bố FINAL? — **Không**: `sum(group.count)=7999` khác `eligible=8000` dù sum tiền bằng nhau.

**Câu 3.** Vì sao sum tiền đúng vẫn có thể sai count? — Một đơn amount=0 bị bỏ khỏi group sẽ không đổi sum, nhưng giảm count.

**Câu 4.** Sửa group count thành 8000 có chứng minh đã đọc đủ nguồn không? — **Chưa**. Cần manifest/row count hoặc source offset range làm đối chứng độc lập.

**Câu 5.** Join một đơn với ba promotions có thể tăng output row không? — Có, nếu output grain là cặp order–promotion. Nếu muốn số đơn, không được dùng count sau join như thể mỗi dòng là một đơn.

**Câu 6.** Hai partial từ retry cùng source partition có được cộng không? — **Không**, trừ khi chúng đại diện hai input ranges thực sự độc lập. Phải chọn một partial committed cho partition logic.

**Câu 7.** Late data đến vào ngày hôm sau có phải retry cùng input không? — Không nếu source cut khác; cần correction/backfill hoặc result version mới.

**Câu 8.** Một worker gửi kết quả muộn sau khi mất lease, ledger của nó PASS. Có thể cho publish? — Không, owner cũ phải bị fencing hoặc từ chối theo result version.

**Câu 9.** Khi nào tolerance cho `double` chấp nhận được? — Khi miền dữ liệu và yêu cầu độ chính xác cho phép, tolerance được xác định có căn cứ; không dùng để che lệch tiền tài chính.

**Câu 10.** Scanned=0 là lỗi? — Không nhất thiết nếu partition rỗng theo manifest; nếu nguồn báo có dữ liệu thì là lỗi coverage. Tỷ lệ `invalid/scanned` khi đó không xác định.

## 19. Checklist trước khi phát hành kết quả

- **Nguồn:** Có snapshot/cut, manifest, source positions, row count/checksum độc lập?
- **Grain:** Phân biệt physical event, unique entity, contribution và output group?
- **Phân loại:** Ledger có nhánh không chồng nhau và phương trình conservation?
- **Dữ liệu lỗi:** Invalid/quarantine có reason và lưu bền vững theo policy?
- **Dedup/revision:** Bản trùng hoặc bản cũ có bị tính lại; cùng key khác payload có được phát hiện?
- **Join:** Có kiểm tra fanout và grain trước/sau join?
- **Số lượng:** `sum(group.count)` có bằng eligible contributions?
- **Giá trị:** Sum theo group/partition/tenant/currency có khớp expected?
- **Số học:** Có kiểm soát overflow, null, average denominator, rounding/tolerance?
- **Phân tán:** Có đủ partition và chỉ một committed attempt cho mỗi partition?
- **Cửa sổ:** Event time, watermark, grace, late correction và cut đúng?
- **Khôi phục:** Source checkpoint, state và sink commit nhất quán?
- **Công bố:** Result version/commit có chặn attempt cũ; consumer chỉ đọc bản hoàn chỉnh?
- **Đối chứng:** Có source manifest/independent reference chứ không chỉ internal sums?
- **Quan sát:** Có metrics per-partition/per-tenant/per-window và failed invariant details?
- **Kiểm thử:** Đã thử missing/duplicate partition, amount=0, null, overflow, join fanout, late event, retry, crash và scale?

**Kết luận:** **Đối soát số lượng, giá trị tổng hợp và các bất biến cuối luồng** là một phần độc lập với việc job đã chạy xong. Trong DATA_PROCESSING, kết quả đáng tin cần **đúng snapshot, đúng grain, ledger phân loại có thể kiểm toán, sum/count bảo toàn, đầy đủ partition, checkpoint/sink commit và phiên bản công bố có thẩm quyền**. Chỉ khi các điều kiện đó được kiểm chứng trong batch, streaming và xử lý phân tán, pipeline Java Collections/Stream API mới có thể chạy lại và mở rộng mà không âm thầm bỏ sót, cộng trùng hoặc công bố kết quả sai.
