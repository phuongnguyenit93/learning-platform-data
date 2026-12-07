# Đánh đổi bộ nhớ lưu kết quả với chi phí tính lại

Trong một đồ thị dataflow, nhiều node tạo ra kết quả trung gian để các node downstream sử dụng. Runtime có thể giữ các kết quả đó trong bộ nhớ hoặc storage để tái sử dụng, hoặc loại bỏ chúng rồi tính lại khi cần. Hai lựa chọn đều có chi phí:

- **Lưu kết quả (materialization/caching):** tiêu thụ RAM, disk hoặc storage từ xa, nhưng có thể tránh chạy lại phép tính.
- **Tính lại (recomputation):** giảm lượng kết quả phải giữ, nhưng tiêu tốn CPU, I/O, network và thời gian mỗi khi cần giá trị.

Đây không chỉ là lựa chọn giữa nhanh và chậm. Giữ quá nhiều kết quả có thể làm tăng garbage collection, checkpoint size, cache eviction và áp lực bộ nhớ lên toàn pipeline. Tính lại quá thường xuyên có thể làm tăng tải nguồn, lặp truy vấn đắt tiền và khiến nhiều consumer cùng chờ một phép tính.

**Đánh đổi bộ nhớ và tính toán** là việc chọn kết quả nào nên được giữ, giữ ở tầng lưu trữ nào, trong bao lâu và khi nào nên tính lại. Quyết định tốt dựa trên chi phí tạo kết quả, tần suất tái sử dụng, kích thước state, khả năng thay đổi của input và giới hạn tài nguyên.

Bài học thuộc chương **Tính toán gia tăng** của module DATAFLOW_PROGRAMMING. Trọng tâm là mô hình hóa chi phí lưu/tính lại trong dependency graph, quản lý cache theo version và memory budget, chọn eviction/retention, dùng storage nhiều tầng và bảo đảm kết quả không bị stale khi input thay đổi.

## 1. Vì sao phải chọn giữa lưu và tính lại?

Xét pipeline phân tích giao dịch:

~~~mermaid
flowchart LR
    S["Raw events"] --> N["Normalize"]
    N --> A["Aggregate by account"]
    A --> R["Revenue report"]
    A --> F["Fraud features"]
    A --> D["Dashboard"]
~~~

Node Normalize và Aggregate có thể tốn CPU hoặc đọc nhiều dữ liệu. Kết quả Aggregate lại được ba nhánh downstream sử dụng.

Runtime có hai lựa chọn:

1. Tính Aggregate một lần, giữ kết quả để Revenue report, Fraud features và Dashboard cùng đọc.
2. Không giữ kết quả; mỗi nhánh tự chạy lại phần upstream khi cần.

Lựa chọn thứ nhất dùng thêm memory nhưng giảm công việc lặp. Lựa chọn thứ hai tiết kiệm memory giữ lâu nhưng tăng CPU/I/O và có thể khiến các nhánh cùng đọc lại nguồn.

Nếu kết quả lớn và chỉ được dùng một lần, materialization có thể lãng phí. Nếu kết quả nhỏ, đắt để tính và được nhiều consumer dùng lại, giữ cache thường có lợi.

## 2. Phân biệt cache, materialized result và state nghiệp vụ

Ba loại dữ liệu này không có cùng chính sách eviction.

| Loại | Mục đích | Có thể xóa rồi tính lại? | Ví dụ |
|---|---|---|---|
| **Cache** | Tăng tốc truy cập kết quả có thể tái tạo | Thường có, nếu nguồn còn sẵn và phép tính tái lập được | Kết quả query, lookup đã chuẩn hóa |
| **Materialized result** | Lưu kết quả trung gian hoặc đầu ra để nhiều consumer dùng | Có thể, nhưng phải cân nhắc chi phí và thời gian tái tạo | Aggregate theo ngày, feature table |
| **State nghiệp vụ** | Giữ thông tin cần cho correctness của phép tính | Không được tùy tiện xóa | Dedup key trong retry horizon, số dư đã commit |

Cache có thể bị eviction và tính lại khi miss. Materialized result thường có vòng đời và hợp đồng freshness rõ hơn; có thể được lưu trên disk hoặc database. State nghiệp vụ là một phần ngữ nghĩa xử lý. Xóa state này có thể làm sai kết quả, dù hệ thống có thể chạy lại code.

Ví dụ, cache tổng doanh thu của dashboard có thể được dựng lại từ event log. Nhưng state dedup của payment event cần được giữ đủ lâu để ngăn một lần retry tạo giao dịch lần hai. Không nên áp dụng LRU cho cả hai như nhau.

## 3. Mô hình chi phí cơ bản

Gọi:
- C_compute: chi phí tính một kết quả.
- C_write: chi phí ghi kết quả vào cache/storage.
- C_read: chi phí đọc lại một lần.
- C_memory: chi phí cơ hội của dung lượng bị chiếm trong thời gian giữ.
- C_invalidate: chi phí cập nhật hoặc loại kết quả khi input thay đổi.
- K: số lần kết quả được sử dụng trong một khoảng thời gian.

Nếu luôn tính lại:

~~~text
Cost_recompute = K * C_compute
~~~

Nếu tính một lần rồi lưu để tái sử dụng:

~~~text
Cost_materialize =
    C_compute
  + C_write
  + K * C_read
  + C_memory
  + C_invalidate
~~~

Lưu kết quả có lợi khi tổng chi phí materialization thấp hơn chi phí tính lại trong cùng phạm vi thời gian. Viết lại thành điều kiện trực giác:

~~~text
(K - 1) * C_compute
    > C_write + K * C_read + C_memory + C_invalidate
~~~

Đây là mô hình ước lượng, không phải công thức giá tiền chính xác. C_memory có thể bao gồm tác động gián tiếp như eviction cache khác, GC pause, checkpoint lớn hoặc giảm số worker có thể chạy cùng lúc.

### Ví dụ

Một phép tổng hợp mất 4 giây. Kết quả được ba consumer dùng; đọc cache mỗi lần mất 0,05 giây. Giả sử ghi cache mất 0,1 giây và chi phí giữ kết quả trong khoảng đo được 0,3 giây:

~~~text
Recompute:
  3 * 4.0 = 12.0 seconds

Materialize:
  4.0 + 0.1 + (3 * 0.05) + 0.3
  = 4.55 seconds
~~~

Trong giả định này, materialization giảm đáng kể thời gian xử lý. Nếu kết quả được dùng đúng một lần hoặc input thay đổi liên tục khiến cache phải invalidated sau mỗi lần dùng, lợi ích có thể biến mất.

## 4. Chi phí tính lại không chỉ là CPU

Một phép tính có thể tiêu thụ nhiều loại tài nguyên:

- CPU để parse, join, sort, aggregate hoặc transform.
- I/O để đọc file, database hoặc object storage.
- Network để lấy dữ liệu từ service hoặc partition khác.
- Memory tạm trong lúc tính.
- Thread/worker và slot thực thi.
- Thời gian chờ dependency, lock hoặc connection pool.
- Chi phí khởi tạo model, query plan hoặc runtime context.

Nếu một node đọc 100 GB dữ liệu rồi tạo ra một bảng kết quả 20 MB, giữ 20 MB có thể rẻ hơn đọc và tính lại 100 GB nhiều lần. Ngược lại, nếu kết quả là 5 GB và công thức chỉ là phép cộng đơn giản trên dữ liệu đã nằm trong RAM, giữ toàn bộ kết quả có thể không đáng.

Cần đo thời gian và tài nguyên thực tế. Không suy ra chi phí chỉ từ số dòng code hoặc số phép toán nhìn thấy.

## 5. Kích thước kết quả và memory footprint

Kích thước payload không nhất thiết bằng lượng RAM mà object chiếm. Trong JVM, object header, reference, alignment, collection index và allocator làm tăng footprint.

Một ước lượng ban đầu:

~~~text
retainedMemory ≈
    payloadBytes
  + objectOverhead
  + collectionIndex
  + references
  + cacheMetadata
~~~

Nếu có N entry, mỗi entry có payload trung bình B byte và overhead H byte:

~~~text
memory ≈ N * (B + H) + indexBytes + metadataBytes
~~~

Ví dụ một cache có 1 triệu entry, payload trung bình 100 byte và overhead 80 byte:

~~~text
1.000.000 * (100 + 80) = 180.000.000 bytes
                         ≈ 171.7 MiB
~~~

Đây vẫn chỉ là ước lượng. Hãy đo bằng heap profiler hoặc công cụ của runtime với dữ liệu đại diện, đặc biệt khi kích thước key/value phân bố lệch. Dùng P95/P99 để dự phòng entry lớn thay vì chỉ dựa trên trung bình.

Cũng cần tính peak memory: trong lúc recompute, kết quả cũ có thể vẫn được giữ trong cache trong khi kết quả mới đang được tạo. Snapshot hoặc serialization có thể tạo thêm bản sao tạm thời.

## 6. Tái sử dụng theo fan-out và common subexpression

Một node có nhiều downstream consumer thường là ứng viên tốt để materialize nếu:
- Phép tính đắt.
- Kết quả không quá lớn.
- Nhiều consumer cần cùng một version.
- Input không thay đổi quá thường xuyên.
- Kết quả có thể đọc đồng thời an toàn.

~~~mermaid
flowchart TD
    I["Shared inputs"] --> X["Expensive transform"]
    X --> C["Materialized result"]
    C --> A["Consumer A"]
    C --> B["Consumer B"]
    C --> D["Consumer C"]
~~~

Nếu ba nhánh cùng thực hiện một phép chuẩn hóa giống nhau, runtime có thể dùng common subexpression elimination: nhận diện phép tính chung và chia sẻ kết quả.

Tuy nhiên, chia sẻ kết quả cần xác định:
- Cache key đại diện cho input và cấu hình nào.
- Consumer có cùng yêu cầu schema/precision không.
- Có thể chia sẻ immutable result hay cần copy.
- Version nào đang được đọc.
- Input thay đổi thì những consumer nào cần kết quả mới.

Nếu mỗi consumer yêu cầu một phiên bản khác nhau hoặc một tập filter khác nhau, việc gộp thành một cache có thể làm tăng kích thước hoặc trả nhầm kết quả.

## 7. Cache theo version để tránh dùng kết quả cũ

Kết quả chỉ có thể tái sử dụng khi các dependency vẫn ở version mà kết quả được tạo ra.

Ví dụ:
1. Aggregate được tính từ source version 10.
2. Consumer A đọc cache version 10.
3. Source thay đổi thành version 11.
4. Consumer B yêu cầu kết quả mới.

Nếu cache chỉ lưu một giá trị mà không lưu source version, hệ thống có thể trả kết quả version 10 như thể nó mới nhất.

Một cache entry nên gắn với metadata như:

~~~text
cacheEntry = {
  value,
  dependencyVersions,
  computedAt,
  schemaVersion,
  sizeBytes
}
~~~

Khi đọc, runtime kiểm tra dependency version. Nếu không khớp, entry phải được invalidated hoặc chỉ được trả trong chế độ stale-while-revalidate có công bố rõ.

Nếu nhiều lần update đến nhanh, có thể coalesce invalidation và chỉ tính version mới nhất. Nhưng không được để một lần tính cũ hoàn tất muộn rồi ghi đè cache mới. Dùng generation/version check trước khi publish.

## 8. Invalidation có thể làm materialization mất lợi ích

Materialized result phải được cập nhật khi input đổi. Chi phí invalidation gồm:
- Tìm các dependent.
- Đánh dấu cache dirty.
- Xóa hoặc ghi phiên bản mới.
- Tính lại các node downstream.
- Thông báo cho consumer.
- Dọn bản cũ và metadata.

Nếu input thay đổi mỗi 10 ms nhưng phép tính mất 500 ms, cache có thể liên tục bị invalidated trước khi consumer dùng lại. Trong tình huống này, giữ kết quả lâu có thể không hiệu quả.

Có thể:
- Gom nhiều thay đổi thành một lần recompute.
- Dùng debounce hoặc microbatch.
- Tính lazy khi consumer yêu cầu.
- Lưu snapshot theo version để consumer chọn consistent snapshot.
- Dùng delta update nếu phép tính hỗ trợ.
- Chỉ cache nhánh ổn định, recompute nhánh biến động.

## 9. Chiến lược giữ kết quả: eager, lazy và hybrid

| Chiến lược | Hành vi | Ưu điểm | Đánh đổi |
|---|---|---|---|
| **Eager materialization** | Tính và giữ ngay khi input thay đổi | Consumer đọc nhanh | Có thể giữ kết quả không ai dùng |
| **Lazy materialization** | Chỉ tính khi có consumer yêu cầu | Tránh tính kết quả không cần | Consumer đầu tiên phải chờ |
| **Hybrid** | Giữ các node nóng/đắt, tính lại node ít dùng | Cân bằng memory và CPU | Cần metrics và chính sách |
| **Periodic snapshot** | Tính/lưu theo chu kỳ | Hữu ích cho báo cáo và recovery | Kết quả có độ trễ so với input mới |

Eager phù hợp khi cần output liên tục và consumer gần như luôn đọc. Lazy phù hợp khi nhiều nhánh ít được dùng hoặc input thay đổi nhanh. Hybrid thường thực tế hơn trong pipeline lớn vì mỗi node có fan-out, chi phí và kích thước khác nhau.

## 10. Chọn kết quả nào được giữ?

Có thể xếp hạng candidate theo các tín hiệu:

- Tần suất truy cập (access frequency).
- Thời gian tính lại (recomputation cost).
- Kích thước giữ (retained size).
- Thời gian sống trước invalidation.
- Fan-out hoặc số consumer.
- Độ trễ đọc từ backend.
- Khả năng tái tạo và tính xác định.
- Mức độ quan trọng của SLA.

Một heuristic đơn giản là ưu tiên kết quả có chi phí tính lại cao trên mỗi byte lưu trữ và được tái sử dụng thường xuyên:

~~~text
reuseValue ≈
    (expectedReuseCount * recomputeCost)
    / retainedBytes
~~~

Chỉ số này không phải thuật toán cache phổ quát. Nó bỏ qua invalidation, read latency, burst, concurrency và chi phí eviction. Nhưng nó giúp tránh quyết định chỉ dựa trên kích thước hoặc chỉ dựa trên số lần truy cập.

Ví dụ:
- Kết quả 1 MB mất 2 giây để tính và được dùng 100 lần có thể đáng giữ.
- Kết quả 500 MB mất 5 ms để tính từ RAM và chỉ được dùng một lần thường không đáng giữ lâu.
- Kết quả nhỏ nhưng input thay đổi liên tục có thể có hit rate thấp.
- Kết quả lớn nhưng được dùng đồng thời bởi nhiều consumer có thể đáng materialize trên disk hoặc remote store.

## 11. Eviction: giải phóng cache khi memory budget cạn

Cache cần giới hạn dung lượng. Khi vượt budget, runtime có thể loại entry để nhường chỗ.

| Chính sách | Quy tắc | Phù hợp khi | Rủi ro |
|---|---|---|---|
| **LRU** | Loại entry ít được truy cập gần đây nhất | Locality theo thời gian | Một scan lớn có thể đẩy cache nóng ra ngoài |
| **LFU** | Loại entry ít được dùng nhất | Có nhóm key nóng ổn định | Entry cũ có tần suất cao có thể giữ quá lâu |
| **FIFO** | Loại entry được thêm sớm nhất | Chính sách đơn giản | Không xét tần suất |
| **TTL** | Loại entry quá hạn | Cache có freshness window | TTL không đảm bảo memory luôn dưới budget |
| **Size-aware** | Xét kích thước và giá trị tái sử dụng | Entry có size biến động | Cần ước lượng chi phí và size |
| **Segmented/adaptive** | Kết hợp nhiều nhóm hoặc tín hiệu | Workload phức tạp | Tăng độ phức tạp vận hành |

Eviction chỉ an toàn nếu entry là dữ liệu có thể tái tạo hoặc đã có bản durable khác. Không dùng chính sách cache để xóa state nghiệp vụ còn cần cho correctness.

TTL và capacity cũng khác nhau:
- TTL quy định entry được phép dùng trong bao lâu.
- Capacity quy định tổng dung lượng được giữ.
- Entry hết TTL có thể chưa được xóa vật lý ngay.
- Cache có thể đầy trước khi entry nào hết TTL.

Vì vậy cần cả expiry check và eviction/cleanup. Khi mọi entry còn hiệu lực mà cache đã đầy, hệ thống có thể từ chối cache entry mới và tính lại khi cần; không nhất thiết phải ép giữ mọi kết quả.

## 12. Nhiều tầng lưu trữ: RAM, disk và remote store

Không phải lựa chọn chỉ có “giữ trong RAM” hoặc “tính lại”. Có thể dùng nhiều tầng:

~~~mermaid
flowchart TD
    R["Request result"] --> M{"RAM cache hit?"}
    M -->|Yes| O["Return"]
    M -->|No| D{"Local disk hit?"}
    D -->|Yes| O
    D -->|No| S{"Remote materialization exists?"}
    S -->|Yes| O
    S -->|No| C["Recompute from dependencies"]
    C --> W["Optionally materialize"]
    W --> O
~~~

| Tầng | Độ trễ tương đối | Dung lượng | Chi phí chính |
|---|---|---|---|
| CPU/register/local working set | Rất thấp | Rất nhỏ | CPU và locality |
| RAM | Thấp | Hạn chế | Memory pressure, GC |
| Local SSD/disk | Cao hơn RAM | Lớn hơn | Serialization, I/O, compaction |
| Remote cache/object store | Phụ thuộc mạng | Có thể lớn | Network, consistency, request cost |
| Durable database/log | Theo backend | Theo storage budget | Transaction, retention, operations |
| Recompute | Phụ thuộc DAG | Không giữ output lâu | CPU, I/O, network và latency |

Storage tiering phù hợp khi kết quả lớn nhưng vẫn đắt để tái tạo. Tuy nhiên, serialization/deserialization và network latency có thể lớn hơn chi phí tính lại. Cần benchmark end-to-end, không chỉ đo tốc độ đọc disk.

## 13. Spill-to-disk và materialization có kiểm soát

Khi intermediate result lớn hơn memory budget, engine có thể spill một phần dữ liệu xuống disk:
- Giữ metadata/index nóng trong RAM.
- Ghi partition hoặc block ít dùng xuống disk.
- Đọc lại khi consumer cần.
- Xóa file tạm sau khi mọi dependent hoàn tất hoặc hết retention.

Spill giảm áp lực RAM nhưng thêm I/O và có thể gây latency spike. Cần giới hạn disk usage, theo dõi free space, xử lý crash để dọn file mồ côi và đảm bảo dữ liệu spill gắn với đúng job/version.

Một kết quả chỉ nên materialize khi:
- Có consumer dự kiến tái sử dụng.
- Chi phí ghi/đọc thấp hơn tính lại trong workload thực.
- Có nơi lưu đủ capacity.
- Có version và invalidation policy.
- Có cleanup sau khi hết nhu cầu.

## 14. Checkpoint khác cache

Checkpoint lưu trạng thái và tiến độ cần để khôi phục computation sau lỗi. Cache lưu kết quả để tăng tốc.

| Tiêu chí | Cache | Checkpoint |
|---|---|---|
| Mục tiêu | Giảm thời gian tính lại | Khôi phục đúng tiến độ/state |
| Có thể eviction? | Có, nếu tái tạo được | Theo recovery contract, không tùy tiện |
| Nội dung | Derived result, reusable output | State, offset, timer, version, progress |
| Tính nhất quán | Phải kiểm tra freshness/version | Phải nhất quán với input progress và sink |
| Khi mất | Tính lại nếu có thể | Có thể mất khả năng phục hồi hoặc phải replay rộng |

Một cache entry có thể được tái tạo từ checkpoint và input. Ngược lại, checkpoint không nên bị coi là cache để có thể xóa tùy ý. Khi state lớn, checkpoint có thể dùng incremental snapshot hoặc backend tối ưu để giảm write amplification.

## 15. Tính lại có thể đắt hoặc không an toàn nếu có side effect

Recomputation chỉ đơn giản khi phép tính có thể chạy lại an toàn.

Các trường hợp cần cẩn trọng:
- Gọi API tính phí hoặc tạo giao dịch.
- Gửi email, SMS hoặc thông báo.
- Đọc dữ liệu bên ngoài đã thay đổi mà không có snapshot/version.
- Dùng random, clock hiện tại hoặc nguồn nondeterministic.
- Dùng model/service có kết quả thay đổi theo thời gian.
- Ghi database hoặc phát event trong lúc tính.

Nếu tính lại một node gửi email, cache miss có thể gửi email lần nữa. Nếu tính lại một query đọc bảng đang thay đổi, kết quả có thể khác dù đầu vào logic được xem là “cùng request”.

Có thể làm phép tính an toàn hơn bằng cách:
- Tách pure computation khỏi side effect.
- Lưu input snapshot hoặc source version.
- Dùng idempotency key cho thao tác bên ngoài.
- Ghi output vào transactional outbox.
- Chỉ publish side effect sau commit.
- Đưa nondeterministic value vào input được version hóa.

Không đánh đổi correctness để tiết kiệm memory. Một phép tính rẻ hơn nhưng tạo side effect lặp vẫn là thiết kế sai.

## 16. Ví dụ Java 17: cache aggregate theo version và memory budget

Ví dụ dưới đây tính tổng thanh toán theo tài khoản. Node aggregate có thể giữ kết quả trong cache nếu kích thước ước lượng nằm trong memory budget. Nếu budget bằng 0 hoặc kết quả quá lớn, node trả kết quả nhưng không giữ lại; lần gọi tiếp theo sẽ phải tính lại.

Cache gắn với source version. Khi source version đổi, kết quả cũ bị loại trước khi tính phiên bản mới.

~~~java
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

public class MemoryVsRecomputeDemo {
    record Payment(String accountId, long amountMinor) {}

    static final class BudgetedAggregate {
        private final long maxCacheBytes;
        private final long estimatedBytesPerEntry;

        private Map<String, Long> cachedResult;
        private long cachedSourceVersion = Long.MIN_VALUE;
        private long cachedBytes;
        private int computationCount;
        private int cacheHits;

        BudgetedAggregate(long maxCacheBytes,
                          long estimatedBytesPerEntry) {
            if (maxCacheBytes < 0 || estimatedBytesPerEntry <= 0) {
                throw new IllegalArgumentException("Budget không hợp lệ");
            }
            this.maxCacheBytes = maxCacheBytes;
            this.estimatedBytesPerEntry = estimatedBytesPerEntry;
        }

        Map<String, Long> get(
                List<Payment> events, long sourceVersion) {
            if (cachedResult != null
                    && cachedSourceVersion == sourceVersion) {
                cacheHits++;
                return cachedResult;
            }

            releaseCachedResult();
            computationCount++;

            Map<String, Long> totals = new LinkedHashMap<>();
            for (Payment event : events) {
                totals.merge(
                        event.accountId(),
                        event.amountMinor(),
                        Math::addExact
                );
            }

            Map<String, Long> immutable =
                    Collections.unmodifiableMap(
                            new LinkedHashMap<>(totals));

            long estimatedBytes = Math.multiplyExact(
                    (long) immutable.size(),
                    estimatedBytesPerEntry
            );

            // Chỉ giữ kết quả nếu nằm trong ngân sách cache.
            if (estimatedBytes <= maxCacheBytes) {
                cachedResult = immutable;
                cachedSourceVersion = sourceVersion;
                cachedBytes = estimatedBytes;
            }

            return immutable;
        }

        void invalidate() {
            releaseCachedResult();
        }

        private void releaseCachedResult() {
            cachedResult = null;
            cachedSourceVersion = Long.MIN_VALUE;
            cachedBytes = 0;
        }

        int computationCount() {
            return computationCount;
        }

        int cacheHits() {
            return cacheHits;
        }

        long cachedBytes() {
            return cachedBytes;
        }
    }

    public static void main(String[] args) {
        List<Payment> version1 = List.of(
                new Payment("AC-7", 100_000),
                new Payment("AC-8", 50_000),
                new Payment("AC-7", 25_000)
        );

        // Mỗi entry được ước lượng 128 byte; cache budget là 1 KiB.
        BudgetedAggregate cached = new BudgetedAggregate(1_024, 128);

        System.out.println("cached v1 = " + cached.get(version1, 1));
        System.out.println("cached again = " + cached.get(version1, 1));
        System.out.println("cache computations = "
                + cached.computationCount()
                + ", hits = " + cached.cacheHits()
                + ", retained bytes ≈ " + cached.cachedBytes());

        // Budget bằng 0: luôn tính lại, không giữ derived result.
        BudgetedAggregate uncached = new BudgetedAggregate(0, 128);
        System.out.println("uncached first = " + uncached.get(version1, 1));
        System.out.println("uncached second = " + uncached.get(version1, 1));
        System.out.println("uncached computations = "
                + uncached.computationCount());

        // Source thay đổi: tăng version để cache cũ không được tái sử dụng.
        List<Payment> version2 = List.of(
                new Payment("AC-7", 100_000),
                new Payment("AC-8", 50_000),
                new Payment("AC-7", 25_000),
                new Payment("AC-7", 10_000)
        );

        System.out.println("cached v2 = " + cached.get(version2, 2));
        System.out.println("cache computations after update = "
                + cached.computationCount());
    }
}
~~~

Lưu thành **MemoryVsRecomputeDemo.java**, biên dịch bằng **javac MemoryVsRecomputeDemo.java** rồi chạy **java MemoryVsRecomputeDemo** (Java 17 trở lên). Output dự kiến:

~~~text
cached v1 = {AC-7=125000, AC-8=50000}
cached again = {AC-7=125000, AC-8=50000}
cache computations = 1, hits = 1, retained bytes ≈ 256
uncached first = {AC-7=125000, AC-8=50000}
uncached second = {AC-7=125000, AC-8=50000}
uncached computations = 2
cached v2 = {AC-7=135000, AC-8=50000}
cache computations after update = 2
~~~

**Cách đọc ví dụ:**

- Với budget 1.024 byte và ước lượng 128 byte/entry, aggregate có hai key nên chiếm khoảng 256 byte cache theo mô hình đơn giản.
- Lần đọc thứ hai cùng source version dùng cache, không chạy lại phép tổng hợp.
- Cache có budget bằng 0 vẫn trả đúng kết quả nhưng phải tính lại ở mỗi lần gọi.
- Khi source version tăng từ 1 lên 2, cache version cũ không còn hợp lệ; node tính lại và lưu kết quả mới nếu còn đủ budget.
- Kết quả được trả dưới dạng map không sửa được để consumer không vô tình thay đổi cache dùng chung.

**Giới hạn:** đây là cache minh họa trong một JVM, không có LRU, TTL, persistence, concurrent single-flight, distributed invalidation hay đo chính xác object footprint. Ước lượng 128 byte/entry chỉ là tham số ví dụ. Caller phải tăng source version mỗi khi nội dung hoặc logic ảnh hưởng kết quả thay đổi; nếu version không đổi dù input đã đổi, cache có thể trả dữ liệu cũ.

## 17. Chia sẻ computation giữa nhiều consumer

Nếu nhiều consumer đồng thời yêu cầu cùng một node đang dirty hoặc chưa có cache, runtime có thể vô tình tính cùng phép toán nhiều lần. Hiện tượng này gọi là duplicate computation hoặc cache stampede.

Một cơ chế **single-flight** cho mỗi node/version cho phép một lần tính đang chạy được chia sẻ:
1. Consumer đầu tiên đăng ký computation cho key/version.
2. Consumer tiếp theo nhận cùng future/promise đang chạy.
3. Khi computation hoàn tất, kết quả được chia sẻ hoặc materialize.
4. Nếu computation thất bại, các consumer cùng nhận lỗi và chính sách retry được áp dụng.

Cần giới hạn số computation đang chạy và queue chờ. Nếu một node có fan-out lớn, single-flight giảm CPU nhưng cũng có thể tạo điểm nghẽn nếu mọi consumer chờ một phép tính chậm. Có thể dùng timeout, cancellation có tham chiếu và priority theo consumer.

Không nên chia sẻ một mutable object giữa các consumer nếu họ có thể sửa nó. Dùng immutable result, copy-on-write hoặc ownership rõ ràng.

## 18. Khi nào nên recompute, cache hoặc materialize?

| Đặc điểm workload | Hướng thường phù hợp | Lý do |
|---|---|---|
| Kết quả nhỏ, rẻ, ít dùng lại | Recompute | Chi phí tính thấp hơn quản lý cache |
| Kết quả đắt, nhỏ, được dùng nhiều | Cache trong RAM | Hit tiết kiệm đáng kể |
| Kết quả lớn, đắt, nhiều consumer | Materialize trên disk/remote store | Tránh tính lặp nhưng không chiếm toàn bộ RAM |
| Input thay đổi liên tục | Lazy recompute hoặc coalesce | Tránh tính nhiều phiên bản sắp bị invalidated |
| Kết quả cần phục hồi sau crash | Durable materialization/checkpoint phù hợp | Cache RAM không đủ |
| Phép tính nondeterministic/side effect | Lưu input/output hoặc tách side effect | Recompute có thể tạo kết quả/hiệu ứng khác |
| Kết quả chỉ dùng một lần | Streaming pipeline, tránh materialize dư | Không có lợi ích tái sử dụng |
| Downstream cần cùng snapshot | Materialize theo version/snapshot ID | Giữ tính nhất quán giữa consumer |

Đây là hướng lựa chọn ban đầu; cần benchmark theo workload thực tế. Một node có thể dùng RAM cache cho kết quả nhỏ, disk cho intermediate lớn và recompute cho kết quả rẻ.

## 19. Quan sát và điều chỉnh chính sách

Các metrics hữu ích:

| Metric | Ý nghĩa | Dùng để quyết định |
|---|---|---|
| Cache hit/miss | Mức tái sử dụng | Cache có thực sự hữu ích không? |
| Recompute count/time | Chi phí tính lại | Node nào đắt nhất? |
| Retained bytes | Dung lượng cache/materialization | Có vượt memory budget không? |
| Eviction count | Tần suất cache bị loại | Budget quá nhỏ hay workload scan? |
| Invalidation rate | Tần suất input làm cache stale | Cache có sống đủ lâu để tái sử dụng không? |
| Materialization write/read latency | Chi phí lưu và lấy lại | RAM, disk hay recompute tốt hơn? |
| Spill bytes/IOPS | Áp lực storage phụ | Spill có trở thành bottleneck không? |
| Checkpoint size/duration | Chi phí giữ state bền vững | Cache/state có làm recovery chậm? |
| Duplicate computation | Cùng node/version bị tính nhiều lần | Có cần single-flight không? |
| Stale result/version conflict | Cache không còn khớp dependency | Invalidation/versioning có đúng không? |

Điều chỉnh budget không chỉ dựa trên hit rate. Hit rate cao nhưng mỗi entry rất lớn vẫn có thể làm hệ thống thiếu memory. Hit rate thấp nhưng recomputation cực đắt cũng có thể đáng giữ một số entry.

Nên đo cả p95/p99 latency, GC pause, memory pressure, disk utilization và downstream throughput. Cache có thể tăng tốc một node nhưng làm toàn pipeline chậm hơn do tranh chấp RAM hoặc I/O.

## 20. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Cache mọi intermediate result | Memory và checkpoint phình | Chọn node theo cost, size và reuse |
| Recompute mọi thứ | CPU/I/O và latency tăng | Materialize kết quả đắt, được dùng lại |
| Cache không gắn version | Trả kết quả stale | Dependency version và invalidation |
| Dùng TTL thay capacity limit | Cache vẫn có thể đầy trước khi hết hạn | Memory budget + eviction |
| Evict state nghiệp vụ như cache | Mất correctness khi retry/replay | Phân biệt cache và durable state |
| Ước lượng chỉ theo payload | Vượt heap do object overhead | Đo retained heap và peak memory |
| Nhiều consumer cùng tính một node | Duplicate computation/cache stampede | Single-flight theo node/version |
| Giữ mutable result dùng chung | Consumer làm thay đổi cache | Immutable result hoặc copy |
| Materialize kết quả chỉ dùng một lần | Tốn write/read không cần thiết | Stream trực tiếp tới consumer |
| Recompute có side effect | Gửi lặp email/giao dịch | Tách side effect, idempotency, transaction |
| Không dọn bản materialization cũ | Disk/object storage tăng mãi | Retention, version cleanup và compaction |
| Chỉ tối ưu hit rate | Có thể giữ nhiều byte cho kết quả rẻ | Xét lợi ích trên mỗi byte và invalidation |

## 21. Quy trình quyết định lưu kết quả hay tính lại

Với mỗi node trung gian, hãy trả lời:

1. **Chi phí tính:** CPU, I/O, network và latency để tạo kết quả là bao nhiêu?
2. **Kích thước:** retained bytes và peak working set là bao nhiêu?
3. **Tái sử dụng:** có bao nhiêu consumer và tần suất đọc?
4. **Độ ổn định:** dependency thay đổi bao lâu một lần?
5. **Freshness:** consumer cần version mới nhất hay chấp nhận snapshot/stale result?
6. **Tính tái lập:** recompute có deterministic và không tạo side effect không?
7. **Memory budget:** kết quả cạnh tranh với state, queue, worker và checkpoint nào?
8. **Storage tier:** RAM, local disk, remote store hay recompute có chi phí tổng thấp hơn?
9. **Eviction:** entry có thể bị xóa an toàn không; nếu miss thì tái tạo từ đâu?
10. **Invalidation:** source version và topology version được theo dõi thế nào?
11. **Concurrency:** nhiều consumer có thể chia sẻ một computation đang chạy không?
12. **Recovery:** materialization và checkpoint có cần tồn tại qua restart không?

Có thể bắt đầu bằng recompute đơn giản, đo chi phí, rồi chỉ materialize các node có lợi ích rõ. Cũng có thể bắt đầu bằng cache cho node đắt và thêm budget/eviction trước khi mở rộng. Chính sách cần được xem lại khi fan-out, kích thước dữ liệu hoặc tốc độ thay đổi input thay đổi.

## 22. Bài tập vận dụng

Một pipeline có node Join tạo ra kết quả 2 GiB sau khi đọc và kết hợp hai nguồn. Join mất 12 giây CPU/I/O. Kết quả được ba consumer đọc trong cùng một phút. Ghi materialization mất 1 giây; mỗi lần đọc lại mất 0,2 giây. Chi phí cơ hội bộ nhớ/storage trong khoảng đo được 2 giây tương đương. Sau đó, một input source có thể thay đổi làm kết quả bị invalidated.

**Câu hỏi:**

1. Nếu tính lại Join cho từng consumer, tổng thời gian tính là bao nhiêu?
2. Nếu tính một lần rồi materialize, tổng chi phí ước lượng là bao nhiêu?
3. Vì sao kết quả 2 GiB có thể không phù hợp để giữ toàn bộ trong RAM dù tiết kiệm CPU?
4. Nếu source thay đổi ngay sau consumer đầu tiên đọc, hai consumer còn lại có được dùng kết quả cũ không?
5. Có thể dùng disk hoặc remote materialization thay cho RAM không? Cần đo thêm gì?
6. Nếu ba consumer đồng thời yêu cầu cùng version khi cache miss, làm sao tránh ba lần Join chạy song song?
7. Nếu Join có side effect gửi message, recompute cần được bảo vệ thế nào?

**Đáp án gợi ý:**

1. 3 × 12 = 36 giây.
2. 12 + 1 + (3 × 0,2) + 2 = 15,6 giây theo mô hình đã cho; materialization có lợi về chi phí ước lượng.
3. Còn phải tính object/index overhead, peak working set, các cache/state khác, checkpoint và GC. Giữ 2 GiB có thể gây memory pressure hoặc eviction dây chuyền.
4. Không nếu consumer yêu cầu dữ liệu mới nhất. Kết quả cũ phải invalidated; nếu consumer được phép đọc snapshot cũ thì cần version/snapshot ID rõ ràng.
5. Có. Đo serialization/deserialization, disk/network latency, IOPS, throughput, storage capacity và chi phí cleanup; so sánh end-to-end với recompute.
6. Dùng single-flight theo node và source version để các consumer chia sẻ cùng một computation đang chạy.
7. Tách pure Join khỏi side effect; dùng idempotency key, transactional outbox hoặc commit protocol để retry không phát message lặp.

### Ghi nhớ

**Giữ kết quả tiết kiệm chi phí tính lại nhưng tiêu thụ dung lượng và làm phát sinh chi phí freshness, invalidation, cleanup; tính lại tiết kiệm storage nhưng tiêu tốn CPU, I/O và latency.** Chọn theo chi phí tạo, kích thước retained, tần suất tái sử dụng, độ ổn định của dependency và memory budget. Cache phải gắn version, có giới hạn và eviction an toàn; state nghiệp vụ cần cho correctness không được xóa như cache. Trong pipeline lớn, phối hợp RAM, disk, remote materialization và recomputation thường cho cân bằng tốt hơn một chính sách duy nhất.
