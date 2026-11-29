# Lựa chọn thuật toán theo phân bố dữ liệu thực tế

Hai pipeline cùng nhận một triệu sự kiện và cùng yêu cầu “tổng hợp doanh thu theo khóa” nhưng có thể cần hai chiến lược hoàn toàn khác nhau:

- Pipeline A chỉ có **10 khóa nhóm**, mỗi khóa xuất hiện rất nhiều lần. Một `HashMap<GroupKey, SumCount>` nhỏ có thể giải quyết bài toán bằng một lượt quét.
- Pipeline B có **900.000 khóa nhóm khác nhau**. Cùng phép `groupingBy` có thể tạo gần một triệu mục trong bộ nhớ, khiến JVM hết RAM dù thuật toán vẫn có độ phức tạp trung bình gần `O(N)`.
- Pipeline C có 100 khóa, nhưng **70% sự kiện tập trung vào một khóa**. RAM dành cho map có thể nhỏ, trong khi một worker xử lý khóa nóng lại trở thành nút nghẽn của hệ phân tán.

Vì vậy, “chọn thuật toán tối ưu” không chỉ là thuộc công thức Big-O. Cần hiểu **phân bố khóa, kích thước bản ghi, độ lệch tải, tỷ lệ khớp join, thứ tự nguồn, dữ liệu đến muộn và giới hạn tài nguyên** trong đúng bài toán đang chạy.

Bài thuộc chương **Thuật toán và tài nguyên** của module **DATA_PROCESSING**. Người học sẽ chọn cách chuẩn hóa, lọc, biến đổi, gom nhóm, join, sắp xếp và tổng hợp bằng **Java Collections và Stream API**, đồng thời phân biệt quyết định trong **batch, streaming, xử lý phân tán**, có xét trạng thái, cửa sổ thời gian, backpressure, lỗi và đối soát kết quả.

## 1. Phân bố dữ liệu quan trọng hơn một con số trung bình

Đặt `N` là số sự kiện đầu vào, `U` là số khóa khác nhau và `f(k)` là tần suất xuất hiện của khóa `k`. Một số thước đo cần xem:

| Thước đo | Ví dụ | Vì sao ảnh hưởng thuật toán? |
| --- | --- | --- |
| **Tổng số bản ghi `N`** | 10 triệu sự kiện/ngày | Quyết định chi phí quét, sort, I/O và network |
| **Số khóa khác nhau `U`** (*cardinality*) | 10 nhóm hoặc 9 triệu nhóm | Quyết định kích thước state của hash aggregation |
| **Tỷ lệ khóa nóng** | `max f(k) / N = 70%` | Phát hiện skew, một worker/partition có thể quá tải |
| **Phân bố kích thước bản ghi** | Median 500 B; p99 50 KB | Chọn chunk/buffer theo byte, không chỉ số dòng |
| **Độ chọn lọc bộ lọc** | Chỉ 2% sự kiện là `PAID` đủ điều kiện | Lọc sớm có thể giảm rất mạnh chi phí join/sort |
| **Bội số join** | Một fact khớp 1 hoặc 100 dimension row | Ước lượng lượng output và nguy cơ nhân đôi |
| **Độ có thứ tự sẵn** | Dữ liệu đã sort theo `customerId` | Có thể dùng sort-merge/streaming grouping ít RAM hơn |
| **Tốc độ đến và độ bùng phát** | Trung bình 2.000/s; peak 40.000/s | Quyết định queue, backpressure và năng lực đỉnh |
| **Độ trễ event time** | 95% đến trong 1 phút, 1% đến sau 1 ngày | Quyết định state retention/window/lateness |
| **Phân bố theo tenant/partition** | Một tenant chiếm 60% | Có thể gây hot key hoặc một partition lớn bất thường |

**Trung bình không mô tả đuôi phân bố.** Ví dụ bản ghi trung bình 600 B không đủ để an toàn nếu một số bản ghi có payload 20 MB. Tương tự, “mỗi khóa trung bình 10 bản ghi” có thể che một khóa có một triệu sự kiện trong khi phần lớn khóa chỉ có một sự kiện.

### 1.1. Ba hình dạng phân bố cần nhận diện

```text
Ít khóa, nhiều bản ghi/khóa:
VIP    ####################
NEW    ############
TRIAL  #####

Nhiều khóa, gần như mỗi bản ghi một khóa:
K1  #  K2  #  K3  #  K4  #  K5  #  ... K900000 #

Khóa nóng và đuôi dài:
HOT   ########################################
K2    ##
K3    ##
K4    #
... hàng nghìn khóa rất ít bản ghi
```

Ba phân bố trên có thể có **cùng `N`** nhưng dẫn tới các nút nghẽn khác nhau: ít khóa phù hợp hash aggregate, nhiều khóa cần cân nhắc spill/sort/state store, còn skew buộc phải kiểm tra khả năng phân phối công việc.

### 1.2. Phân bố thay đổi theo thời gian

Một thuật toán chạy tốt ngày thường có thể không đủ khi mở chiến dịch khuyến mại; một bảng dimension hôm qua vừa RAM có thể tăng gấp 20 lần sau tích hợp dữ liệu mới. Do đó, lựa chọn phải dựa trên **số liệu gần với workload thực tế và khả năng thích nghi**, không đóng cứng giả định “mỗi ngày luôn khoảng 100 khóa”.

Các phép đo nên được gắn với **sourceVersion, schemaVersion, khoảng thời gian, tenant và quy tắc lọc**. Không so histogram của toàn bộ sự kiện với số khóa của chỉ các bản ghi đủ điều kiện doanh thu mà quên chúng là hai tập khác nhau.

## 2. Biến quan sát thành dự toán CPU, RAM, I/O và network

Một mô hình thô nhưng hữu ích:

```text
M_hash ≈ U × (bytesPerKey + bytesPerAccumulator + overhead)
         + buffer + allocationHeadroom

M_queue ≈ queuedRecords × bytesPerQueuedRecord

backlogGrowthPerSecond ≈ max(0, inputRate - serviceRate)

joinOutputPairs = sum_k (leftFrequency(k) × rightFrequency(k))
```

Các đại lượng theo byte phải được **đo hoặc ước lượng bảo thủ**; overhead của `HashMap`, `String`, `BigDecimal` và object Java có thể đáng kể. Không lấy kích thước file nén rồi coi đó là mức RAM thực của các object đã parse.

Giả sử 1.000.000 khóa, mỗi khóa và accumulator thực chiếm trung bình 240 B: riêng state ước tính khoảng **240 MB**, chưa tính buffer, headroom của GC, dedup state, dữ liệu join và heap runtime. Nếu chỉ có 512 MB heap, việc nghĩ “dữ liệu trung bình vài trăm byte nên chắc đủ” rất nguy hiểm.

### 2.1. Big-O vẫn cần, nhưng chưa đủ

| Thuật toán/phép toán | Chi phí điển hình | Bộ nhớ cần chú ý | Nhạy cảm với phân bố |
| --- | --- | --- | --- |
| Lọc/map tuần tự | `O(N)` | `O(1)` hoặc buffer bounded | Tỷ lệ được giữ và chi phí hàm xử lý |
| Hash aggregation | Kỳ vọng `O(N)` nếu băm tốt | `O(U)` trạng thái | **Cardinality** và kích thước state |
| Sort trong RAM | `O(N log N)` | Thường `O(N)` cho dữ liệu/buffer | Kích thước bản ghi, phân bố khóa, thứ tự nguồn |
| External merge sort + group | Sort/merge qua nhiều lượt | Bound theo chunk và fan-in, đầu ra có thể stream | I/O, số run, số khóa, kích thước bản ghi |
| Hash join | Kỳ vọng gần `O(L + R + outputPairs)` | Chỉ mục phía build và output | Kích thước phía build, duplicate keys, skew |
| Sort-merge join | Chi phí sort + quét các nhóm khóa | Bound theo run/buffer, có thể phải giữ nhóm trùng | Thứ tự đầu vào và bội số join |
| Top-K bằng heap | `O(N log K)` | `O(K)` | K, tie-break, kích thước phần tử |
| Exact distinct bằng set | Kỳ vọng `O(N)` | `O(U)` | Số giá trị duy nhất rất lớn |
| Window aggregation | Theo tốc độ sự kiện và số cửa sổ đang mở | Key/window state | Lateness, số khóa, overlapping windows |

Các độ phức tạp là **mô hình thông thường**, không phải bảo đảm hiệu năng cho mọi triển khai. Ví dụ hash join có thể tạo output cực lớn khi một khóa bên trái khớp nhiều hàng bên phải; việc tra cứu hash nhanh **không xóa được chi phí phải sinh các cặp**.

### 2.2. Chi phí đọc/ghi và trao đổi mạng

Trong một máy, external sort hy sinh nhiều lượt đọc/ghi tuần tự để không giữ toàn bộ dữ liệu trên heap. Với cluster, shuffle toàn bộ dữ liệu theo `GroupKey` có thể tốn thời gian truyền, serialization và state ở receiver.

Ví dụ nếu chỉ có 100 khóa và mỗi worker có thể tính `(count,sum)` cục bộ, **partial aggregation trước shuffle** giúp truyền vài trăm dòng thay vì hàng triệu sự kiện. Ngược lại, nếu mỗi bản ghi có khóa duy nhất, partial aggregation hầu như không giảm số dòng phải chuyển; chi phí object/map có thể còn làm chậm hơn.

## 3. Phân tích dữ liệu trước khi chọn thuật toán

Hãy tách **đo đạc** khỏi **quyết định**:

```mermaid
flowchart TD
    A["Chốt phạm vi workload và hợp đồng chỉ số"] --> B["Profile: size, cardinality, skew, selectivity, lateness"]
    B --> C["Đặt ngân sách RAM, CPU, I/O, network, latency"]
    C --> D{"Dữ liệu vừa state/buffer?"}
    D -->|"Có"| E["Hash / in-memory / partial aggregation"]
    D -->|"Không"| F["External sort, spill, state backend, partition"]
    E --> G{"Có hot key hoặc join fanout?"}
    F --> G
    G -->|"Có"| H["Hot-key mitigation / kiểm tra cardinality"]
    G -->|"Không"| I["Kế hoạch thông thường"]
    H --> J["Benchmark trên phân bố đại diện"]
    I --> J
    J --> K["Canh ngưỡng, fallback, kiểm chứng và quan sát"]
```

### 3.1. Lấy mẫu phải đại diện và có giới hạn

Nếu nguồn được sắp theo tenant hoặc thời gian, lấy **1.000 dòng đầu** có thể chỉ thấy một tenant và ước lượng sai cả cardinality, phân khúc và skew. Có thể:

1. Lấy mẫu ngẫu nhiên/reservoir sampling từ tập hữu hạn; với stream, sử dụng cửa sổ đo và xác suất lấy mẫu phù hợp.
2. Lấy mẫu **phân tầng** theo tenant, partition, giờ/ngày, loại sự kiện hoặc kích thước payload nếu dữ liệu có nhiều chế độ vận hành.
3. Đo **phân vị** kích thước/thời gian xử lý, không chỉ trung bình; đặc biệt theo dõi p95/p99 và giá trị lớn nhất đã quan sát.
4. Dùng histogram/top hot keys theo các nhóm cần aggregate; không trộn metric của raw input với metric của tập sau lọc.
5. Lưu ước lượng `U` (có thể dùng thuật toán distinct xấp xỉ nếu hợp đồng cho phép) và sai số/độ tin cậy của nó.

**Mẫu nhỏ không thể chứng minh `U` thực tế nhỏ.** Một triệu bản ghi có thể bắt đầu bằng 10.000 bản ghi thuộc một khóa rồi mới xuất hiện 900.000 khóa khác. Vì vậy, ngoài planner dựa trên profile, cần **giới hạn động khi chạy** và **đường fallback an toàn** khi giả định bị phá vỡ.

### 3.2. Phân biệt thống kê chính xác và thống kê xấp xỉ

- `HashMap<GroupKey,Long>` đếm tần suất chính xác nhưng giữ tối đa `U` khóa; không phù hợp như bước **profile toàn bộ** nếu chính `U` quá lớn.
- Reservoir sample dùng bộ nhớ hữu hạn nhưng có độ không chắc chắn; nếu nguồn có diễn tiến theo thời gian thì profile phải được cập nhật.
- Count-Min Sketch có thể ước lượng tần suất với dung lượng cố định, nhưng có va chạm hash và sai số một phía theo cấu hình; không dùng như số đếm chính thức nếu cần exact.
- HyperLogLog ước lượng số phần tử distinct với độ chính xác có giới hạn; hữu ích để quyết định ngân sách hoặc cảnh báo, **không phải** thay thế count distinct chính xác khi hợp đồng không cho sai số.
- Heavy-hitter algorithm có thể tìm khóa chiếm tỷ trọng lớn, nhưng phải hiểu bảo đảm/mẫu số và khả năng bỏ sót.

Việc lấy mẫu và xấp xỉ giúp **lập kế hoạch**; kết quả tài chính cuối vẫn phải được tính từ dữ liệu hợp lệ với thuật toán đúng theo hợp đồng.

## 4. Chọn thuật toán nhóm và tổng hợp

### 4.1. Ít khóa, accumulator gọn: hash aggregation

Với `U` nhỏ và `Stats` có kích thước gần như cố định, một map là lựa chọn tự nhiên:

```java
record Stats(long count, java.math.BigDecimal sum) {
    Stats plus(Stats rhs) {
        return new Stats(count + rhs.count, sum.add(rhs.sum));
    }
}

Map<GroupKey, Stats> totals = new java.util.HashMap<>();
for (Event e : events) {
    totals.merge(
        e.group(),
        new Stats(1, e.amount()),
        Stats::plus
    );
}
```

Ưu điểm: một lượt quét, tra cứu/cập nhật kỳ vọng nhanh, dễ hợp nhất partial. Điều kiện: `U × bytesPerState` phải nằm trong **ngân sách thực**, và dữ liệu đã được kiểm tra/khử trùng trước phép cộng. Nếu `countDistinct` giữ thêm `HashSet<customerId>` trong từng accumulator, dung lượng không còn chỉ phụ thuộc số nhóm; nó còn phụ thuộc **tổng số khách riêng biệt ở các nhóm**.

### 4.2. Nhiều khóa, không đủ RAM: sort/group hoặc state có spill

Với `U` gần `N`, một `groupingBy` toàn cục có thể giữ gần bằng số dòng đầu vào. Lựa chọn thay thế:

- **External sort theo khóa:** đọc theo chunk vừa RAM, sắp mỗi chunk, ghi run lên storage, k-way merge; khi khóa thay đổi thì phát kết quả nhóm trước đó ra sink. Bộ nhớ lúc merge không cần giữ mọi nhóm cuối.
- **Partitioned hash aggregation:** chia dữ liệu theo khóa và xử lý từng partition, dùng spill hoặc backend lưu state khi một partition quá lớn.
- **State store trên đĩa:** giữ phần nóng trong cache bounded; các khóa nguội nằm ở backend bền vững.
- **Partial aggregation:** xử lý một đoạn rồi ghi partial có `runId`/checksum; các partial cùng khóa phải được merge đúng một lần.

**Đừng đổi từ `HashMap` sang `TreeMap` rồi coi đã giải quyết vấn đề bộ nhớ.** Cả hai đều giữ một entry cho mỗi khóa. `TreeMap` có thứ tự và cập nhật `O(log U)`, còn `HashMap` thường cập nhật kỳ vọng gần `O(1)`, nhưng cả hai vẫn có state tăng theo cardinality.

### 4.3. Chọn Top-K hay sort toàn tập?

Nếu yêu cầu chỉ lấy **100 giao dịch lớn nhất**, có thể duy trì min-heap kích thước 100, chi phí khoảng `O(N log 100)` và bộ nhớ `O(100)`, thay vì sort toàn bộ. Nếu yêu cầu xuất **mọi giao dịch theo thứ tự**, heap Top-K không giải được bài toán.

Khi điểm bằng nhau, hãy quy định tie-break (ví dụ amount rồi eventId). Nếu Top-K **theo từng tenant** và tenant có hàng triệu giá trị khác nhau, “heap K nhỏ” vẫn có thể biến thành hàng triệu heap: cần xem cardinality của **khóa nhóm Top-K**, không chỉ `K`.

## 5. Chọn thuật toán join theo phân bố hai phía

Join thường là bước làm thay đổi cả bộ nhớ và **số hàng output** mạnh nhất.

| Phân bố/điều kiện | Lựa chọn đáng cân nhắc | Kiểm tra bắt buộc |
| --- | --- | --- |
| Dimension đủ nhỏ để đặt trong RAM mỗi worker | Broadcast hash join | Tổng bộ nhớ nhân số worker; snapshot tham chiếu nhất quán |
| Một phía build vừa RAM, hai phía chưa sorted | Hash join | Ước lượng kích thước build, khóa trùng, output fanout |
| Hai phía lớn, cùng join key | Partitioned hash join | Repartition đúng khóa, spill và skew |
| Hai phía lớn và có thể sort hoặc đã sorted | Sort-merge join | Cùng comparator, nhóm khóa trùng, I/O và file temp |
| Bảng phải rất nhỏ hoặc lookup bằng index phù hợp | Indexed lookup/nested loop có giới hạn | Số request, latency, retry, rate limit |
| Có hot key lớn ở hai phía | Kế hoạch xử lý skew riêng | Đếm cặp `L(k)×R(k)`, giới hạn output, tránh nổ bội số |

Một fact `PAID` khớp hai hàng dimension cùng `customerId` sẽ tạo **hai cặp** và có thể nhân đôi doanh thu. Không thuật toán join nào tự sửa một hợp đồng **đáng lẽ nhiều–một nhưng dimension không duy nhất**. Phải kiểm tra cardinality hoặc xác định phiên bản dimension hợp lệ theo event time.

### 5.1. Skew của join khác skew của group

Với grouping, một khóa nóng làm một accumulator được cập nhật rất thường xuyên. Có thể chia đóng góp của khóa đó thành **partial subkey** và sau đó merge, nếu phép đo hỗ trợ kết hợp đúng (như count/sum).

Với join, một khóa nóng có thể có `L(k)=100.000` hàng và `R(k)=100` hàng, sinh **10 triệu cặp**. Chia khóa tùy tiện có thể làm mất một phần cặp. Các kỹ thuật xử lý hot-key join phải **phân phối/nhân bản phía cần thiết một cách có kiểm soát** để mỗi cặp hợp lệ vẫn được sinh đúng số lần. Khi output thật sự quá lớn, cần xem lại yêu cầu nghiệp vụ hoặc materialization, không thể “tối ưu” bằng cách lặng lẽ bỏ cặp.

### 5.2. Thứ tự thao tác ảnh hưởng chi phí

Với phép lọc `PAID` chỉ giữ 5% sự kiện, lọc **sau khi đã kiểm tra hợp đồng đầu vào** nhưng **trước join** thường giảm mạnh lượng dữ liệu cần ghép. Tuy nhiên, nếu báo cáo chất lượng dữ liệu yêu cầu kiểm tra tham chiếu của **mọi trạng thái đơn**, lọc quá sớm sẽ che những lỗi tham chiếu của `CANCELLED`. Phải tách mục tiêu **chất lượng dữ liệu** và mục tiêu **tối ưu truy vấn**.

## 6. Ví dụ Java 17: chọn cách tổng hợp từ profile và giới hạn state

Ví dụ tự chứa minh họa ba phân bố:

1. **`SKEW_WITHIN_BUDGET`:** 16 giao dịch `PAID`, chỉ 6 nhóm; một nhóm chiếm 50% số giao dịch. Hash aggregation vừa giới hạn 6 khóa nhưng profile vẫn cảnh báo skew nếu đưa lên cluster.
2. **`HIGH_CARDINALITY`:** 12 giao dịch có 12 nhóm khác nhau. Mẫu nhỏ đã chạm ngưỡng state, planner chọn phương án quét theo thứ tự.
3. **`LATE_NEW_KEYS`:** 8 giao dịch đầu cùng một nhóm, sau đó xuất hiện nhiều nhóm mới. Mẫu đầu **đánh lừa** planner; cơ chế giới hạn hash phát hiện vượt budget và chuyển hướng thay vì tiếp tục mở Map vô hạn.

Code sử dụng `List` nhỏ và `stream().sorted()` để minh họa **đúng ngữ nghĩa** của hai phép tổng hợp. **Đây chưa phải external sort production**: `sorted()` và bản thân `List` cần RAM theo số bản ghi; `TreeMap` đầu ra còn giữ các nhóm cuối. Khi dữ liệu thật vượt RAM, nhánh `SORT_SCAN` phải được thay bằng **tạo run trên đĩa + k-way merge + ghi kết quả nhóm tuần tự**, không đọc lại toàn nguồn vào `List`.

### 6.1. Hợp đồng dữ liệu

Nguồn có 19 lần nhận: **16 sự kiện `PAID` hợp lệ duy nhất**, một `CANCELLED` hợp lệ nhưng không thuộc doanh thu, một lần gửi trùng `PAID`, một dòng số tiền âm sai hợp đồng. Khóa dedup là `(tenantId,eventId)`. Mã khách được tra từ **snapshot dimension đầy đủ, duy nhất theo `(tenantId,customerId)`**. Thời điểm có offset được chuyển sang `Instant` và ngày nghiệp vụ `Asia/Ho_Chi_Minh`.

| Khóa nhóm ngày 2026-11-29 | Số sự kiện `PAID` | Tổng tiền VND | Tỷ trọng lượt `PAID` |
| --- | ---: | ---: | ---: |
| T1 / VIP | 8 | 850 | 50% |
| T1 / NEW | 3 | 150 | 18,75% |
| T1 / TRIAL | 1 | 10 | 6,25% |
| T2 / VIP | 2 | 500 | 12,5% |
| T2 / NEW | 1 | 40 | 6,25% |
| T3 / TRIAL | 1 | 5 | 6,25% |
| **Tổng** | **16** | **1.555** | **100%** |

Đầu ra đúng phải bảo toàn **16 lượt đóng góp**, **6 khóa nhóm** và **1.555 VND**, bất kể planner chọn nhánh nào.

### 6.2. Mã nguồn hoàn chỉnh

Lưu thành `DistributionAwareProcessingDemo.java` trong môi trường thực hành Java 17:

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.TreeSet;
import java.util.stream.Collectors;

public class DistributionAwareProcessingDemo {
    record CustomerKey(String tenant, String customer) {}
    record EventKey(String tenant, String eventId) {}
    record Raw(String sourceRef, String eventId, String tenant,
               String customer, String status,
               String amountText, String eventTimeText) {}

    record GroupKey(LocalDate day, String tenant, String segment)
            implements Comparable<GroupKey> {
        @Override
        public int compareTo(GroupKey other) {
            int byDay = day.compareTo(other.day);
            if (byDay != 0) return byDay;
            int byTenant = tenant.compareTo(other.tenant);
            return byTenant != 0
                    ? byTenant : segment.compareTo(other.segment);
        }
    }

    record Event(EventKey id, String customer, String status,
                 BigDecimal amount, Instant time, GroupKey group) {}

    record Stats(long count, BigDecimal sum) {
        static Stats zero() { return new Stats(0, BigDecimal.ZERO); }
        Stats plus(Stats other) {
            return new Stats(count + other.count, sum.add(other.sum));
        }
    }

    record Profile(int sampledRows, int distinctKeys,
                   double largestKeyShare) {}
    enum Algorithm { HASH, SORT_SCAN }
    record Execution(Algorithm algorithm,
                     boolean switchedAfterLimit,
                     Map<GroupKey, Stats> groups) {}

    record Prepared(List<Event> included, int received, int accepted,
                    int duplicate, int rejected, int excluded) {}

    static final class DataProblem extends RuntimeException {
        DataProblem(String reason) { super(reason); }
    }
    static final ZoneId ZONE = ZoneId.of("Asia/Ho_Chi_Minh");

    static String required(String text, String code) {
        if (text == null || text.isBlank()) throw new DataProblem(code);
        return text.trim();
    }

    static Event normalize(
            Raw raw, Map<CustomerKey, String> segmentByCustomer) {
        String tenant = required(raw.tenant(), "MISSING_TENANT");
        String id = required(raw.eventId(), "MISSING_EVENT_ID");
        String customer = required(raw.customer(), "MISSING_CUSTOMER");
        String status = required(raw.status(), "MISSING_STATUS")
            .toUpperCase(Locale.ROOT);
        if (!status.equals("PAID") && !status.equals("CANCELLED")) {
            throw new DataProblem("INVALID_STATUS");
        }

        String money = required(raw.amountText(), "MISSING_AMOUNT");
        if (!money.matches("[0-9]+")) {
            throw new DataProblem("INVALID_AMOUNT");
        }
        BigDecimal amount = new BigDecimal(money);

        Instant when;
        try {
            when = OffsetDateTime.parse(
                required(raw.eventTimeText(), "MISSING_TIME")
            ).toInstant();
        } catch (DateTimeParseException ex) {
            throw new DataProblem("INVALID_TIME");
        }
        String segment = segmentByCustomer.get(
            new CustomerKey(tenant, customer));
        if (segment == null) throw new DataProblem("UNKNOWN_CUSTOMER");

        GroupKey group = new GroupKey(
            when.atZone(ZONE).toLocalDate(), tenant, segment);
        return new Event(new EventKey(tenant, id),
                         customer, status, amount, when, group);
    }

    static Prepared prepare(
            List<Raw> raw, Map<CustomerKey, String> segments) {
        Map<EventKey, Event> unique = new LinkedHashMap<>();
        int duplicates = 0, rejected = 0;
        for (Raw input : raw) {
            Event event;
            try {
                event = normalize(input, segments);
            } catch (DataProblem ex) {
                rejected++;
                // Production ghi sourceRef + reason vào quarantine.
                continue;
            }
            Event previous = unique.putIfAbsent(event.id(), event);
            if (previous != null) {
                if (previous.equals(event)) {
                    duplicates++;
                } else {
                    rejected++; // CONFLICTING_EVENT_ID
                }
            }
        }
        List<Event> included = unique.values().stream()
            .filter(e -> e.status().equals("PAID"))
            .toList();
        int excluded = unique.size() - included.size();
        return new Prepared(included, raw.size(), unique.size(),
                            duplicates, rejected, excluded);
    }

    // Profile giới hạn đầu vào ở sampleRows.
    // First-N chỉ hợp để demo; production nên lấy mẫu đại diện.
    static Profile profile(List<Event> events, int sampleRows) {
        int n = Math.min(events.size(), sampleRows);
        Map<GroupKey, Long> frequencies = events.stream()
            .limit(n)
            .collect(Collectors.groupingBy(
                Event::group, Collectors.counting()));
        long largest = frequencies.values().stream()
            .mapToLong(Long::longValue).max().orElse(0);
        return new Profile(
            n, frequencies.size(),
            n == 0 ? 0 : (double) largest / n
        );
    }

    // Hash được giới hạn số khóa. Null báo planner cần fallback.
    static Map<GroupKey, Stats> tryBoundedHash(
            List<Event> events, int maxKeys) {
        Map<GroupKey, Stats> result = new HashMap<>();
        for (Event event : events) {
            GroupKey key = event.group();
            if (!result.containsKey(key) && result.size() >= maxKeys) {
                return null; // Không tiếp tục cấp thêm state quá budget.
            }
            result.merge(key, new Stats(1, event.amount()), Stats::plus);
        }
        return new TreeMap<>(result);
    }

    // Chỉ là sort/scan trong RAM để minh họa logic.
    // Khi dữ liệu lớn: thay sorted().toList() bằng external merge.
    static Map<GroupKey, Stats> sortScan(List<Event> events) {
        List<Event> sorted = events.stream()
            .sorted(Comparator.comparing(Event::group)
                    .thenComparing(e -> e.id().eventId()))
            .toList();

        Map<GroupKey, Stats> output = new TreeMap<>();
        GroupKey currentKey = null;
        Stats current = Stats.zero();
        for (Event event : sorted) {
            if (currentKey != null
                    && !currentKey.equals(event.group())) {
                output.put(currentKey, current);
                current = Stats.zero();
            }
            currentKey = event.group();
            current = current.plus(
                new Stats(1, event.amount()));
        }
        if (currentKey != null) output.put(currentKey, current);
        return output;
    }

    static Execution aggregateAdaptive(
            List<Event> events, int sampleRows, int maxKeys) {
        if (maxKeys < 1 || sampleRows < 1) {
            throw new IllegalArgumentException("INVALID_LIMITS");
        }
        Profile sample = profile(events, sampleRows);
        if (sample.distinctKeys() >= maxKeys) {
            return new Execution(
                Algorithm.SORT_SCAN, false, sortScan(events));
        }
        Map<GroupKey, Stats> hashed =
            tryBoundedHash(events, maxKeys);
        if (hashed != null) {
            return new Execution(Algorithm.HASH, false, hashed);
        }
        // Bước fallback phải đọc lại được nguồn gốc bất biến.
        return new Execution(
            Algorithm.SORT_SCAN, true, sortScan(events));
    }

    // Reference dùng chiến lược khác để kiểm chứng trên dữ liệu DEMO.
    // Đây không phải reference bounded-memory cho dữ liệu khổng lồ.
    static Map<GroupKey, Stats> reference(List<Event> events) {
        return events.stream().collect(Collectors.groupingBy(
            Event::group,
            TreeMap::new,
            Collectors.reducing(
                Stats.zero(),
                e -> new Stats(1, e.amount()),
                Stats::plus
            )
        ));
    }

    static void assertSame(
            Map<GroupKey, Stats> actual,
            Map<GroupKey, Stats> expected) {
        Set<GroupKey> allKeys = new TreeSet<>();
        allKeys.addAll(actual.keySet());
        allKeys.addAll(expected.keySet());
        for (GroupKey key : allKeys) {
            Stats a = actual.get(key);
            Stats b = expected.get(key);
            if (a == null || b == null
                    || a.count() != b.count()
                    || a.sum().compareTo(b.sum()) != 0) {
                throw new IllegalStateException(
                    "AGGREGATE_MISMATCH: " + key);
            }
        }
    }

    static long totalCount(Map<GroupKey, Stats> data) {
        return data.values().stream().mapToLong(Stats::count).sum();
    }
    static BigDecimal totalSum(Map<GroupKey, Stats> data) {
        return data.values().stream().map(Stats::sum)
            .reduce(BigDecimal.ZERO, BigDecimal::add);
    }

    static void report(String label, List<Event> events,
                       int sampleRows, int maxKeys) {
        Profile p = profile(events, sampleRows);
        Execution execution =
            aggregateAdaptive(events, sampleRows, maxKeys);
        assertSame(execution.groups(), reference(events));
        if (totalCount(execution.groups()) != events.size()) {
            throw new IllegalStateException("COUNT_NOT_PRESERVED");
        }

        System.out.printf(Locale.ROOT,
            "%s sample=%d distinct=%d hotShare=%.0f%% "
            + "algorithm=%s switched=%s groups=%d count=%d sum=%s%n",
            label, p.sampledRows(), p.distinctKeys(),
            100 * p.largestKeyShare(),
            execution.algorithm(), execution.switchedAfterLimit(),
            execution.groups().size(), totalCount(execution.groups()),
            totalSum(execution.groups()).toPlainString());
        if (label.equals("SKEW_WITHIN_BUDGET")) {
            execution.groups().forEach((key, stats) ->
                System.out.printf(
                    "%s | %s | %s | count=%d sum=%s VND%n",
                    key.day(), key.tenant(), key.segment(),
                    stats.count(), stats.sum().toPlainString()
                )
            );
        }
    }

    static Raw raw(String eventId, String tenant,
                   String customer, String status, String amount) {
        return new Raw("sample#" + eventId, eventId, tenant,
            customer, status, amount, "2026-11-28T17:05:00Z");
    }

    public static void main(String[] args) {
        Map<CustomerKey, String> segments = Map.of(
            new CustomerKey("T1", "C1"), "VIP",
            new CustomerKey("T1", "C2"), "NEW",
            new CustomerKey("T1", "C3"), "TRIAL",
            new CustomerKey("T2", "C1"), "VIP",
            new CustomerKey("T2", "C2"), "NEW",
            new CustomerKey("T3", "C1"), "TRIAL"
        );
        List<Raw> received = List.of(
            raw("E1",  "T1", "C1", "PAID", "100"),
            raw("E2",  "T1", "C2", "PAID", "50"),
            raw("E3",  "T1", "C1", "PAID", "120"),
            raw("E4",  "T2", "C1", "PAID", "200"),
            raw("E5",  "T1", "C1", "PAID", "80"),
            raw("E6",  "T1", "C3", "PAID", "10"),
            raw("E7",  "T1", "C1", "PAID", "150"),
            raw("E8",  "T1", "C2", "PAID", "75"),
            raw("E9",  "T1", "C1", "PAID", "90"),
            raw("E10", "T2", "C1", "PAID", "300"),
            raw("E11", "T1", "C1", "PAID", "110"),
            raw("E12", "T2", "C2", "PAID", "40"),
            raw("E13", "T1", "C1", "PAID", "130"),
            raw("E14", "T3", "C1", "PAID", "5"),
            raw("E15", "T1", "C2", "PAID", "25"),
            raw("E16", "T1", "C1", "PAID", "70"),
            raw("E17", "T1", "C1", "CANCELLED", "999"),
            new Raw("sample#duplicate", "E3", "T1", "C1",
                " paid ", "120", "2026-11-29T00:05:00+07:00"),
            raw("E18", "T1", "C1", "PAID", "-10")
        );

        Prepared data = prepare(received, segments);
        if (data.received() != 19 || data.accepted() != 17
                || data.duplicate() != 1 || data.rejected() != 1
                || data.included().size() != 16
                || data.excluded() != 1) {
            throw new IllegalStateException("INPUT_RECONCILIATION_FAILED");
        }
        System.out.printf(
            "received=%d accepted=%d duplicate=%d rejected=%d "
            + "included=%d excluded=%d%n",
            data.received(), data.accepted(), data.duplicate(),
            data.rejected(), data.included().size(), data.excluded());
        report("SKEW_WITHIN_BUDGET", data.included(), 8, 6);

        LocalDate day = LocalDate.of(2026, 11, 29);
        List<Event> highCard = new ArrayList<>();
        for (int i = 0; i < 12; i++) {
            String tenant = "T" + i;
            highCard.add(new Event(
                new EventKey(tenant, "H" + i),
                "C", "PAID", BigDecimal.ONE, Instant.EPOCH,
                new GroupKey(day, tenant, "ONE")
            ));
        }
        report("HIGH_CARDINALITY", highCard, 8, 6);

        List<Event> lateKeys = new ArrayList<>();
        for (int i = 0; i < 12; i++) {
            String segment = i < 8 ? "HOT" : "K" + (i - 8);
            lateKeys.add(new Event(
                new EventKey("T1", "L" + i),
                "C", "PAID", BigDecimal.ONE, Instant.EPOCH,
                new GroupKey(day, "T1", segment)
            ));
        }
        report("LATE_NEW_KEYS", lateKeys, 8, 3);
    }
}
```

Khi thực hành bằng Java 17:

```text
javac DistributionAwareProcessingDemo.java
java DistributionAwareProcessingDemo
```

**Kết quả dự kiến:**

```text
received=19 accepted=17 duplicate=1 rejected=1 included=16 excluded=1
SKEW_WITHIN_BUDGET sample=8 distinct=4 hotShare=50% algorithm=HASH switched=false groups=6 count=16 sum=1555
2026-11-29 | T1 | NEW | count=3 sum=150 VND
2026-11-29 | T1 | TRIAL | count=1 sum=10 VND
2026-11-29 | T1 | VIP | count=8 sum=850 VND
2026-11-29 | T2 | NEW | count=1 sum=40 VND
2026-11-29 | T2 | VIP | count=2 sum=500 VND
2026-11-29 | T3 | TRIAL | count=1 sum=5 VND
HIGH_CARDINALITY sample=8 distinct=8 hotShare=13% algorithm=SORT_SCAN switched=false groups=12 count=12 sum=12
LATE_NEW_KEYS sample=8 distinct=1 hotShare=100% algorithm=SORT_SCAN switched=true groups=5 count=12 sum=12
```

Ở `HIGH_CARDINALITY`, mỗi trong tám sự kiện được lấy mẫu nằm ở một nhóm khác nhau, nên `largestKeyShare = 1/8 = 12,5%`. Lệnh định dạng `%.0f%%` trong ví dụ làm tròn khi in; kết quả hiển thị là **13%** theo quy tắc định dạng của Java. Đây là **tỷ lệ trong mẫu**, không phải tỷ lệ chính xác cho toàn dữ liệu.

**Diễn giải kết quả:**

- Dữ liệu thực thứ nhất có **19 lần nhận**, 17 sự kiện hợp lệ duy nhất, một duplicate và một rejected. Một `CANCELLED` hợp lệ nằm ngoài chỉ số. Hash aggregation chỉ cần **6 trạng thái nhóm**; dù một nhóm nhận 50% số sự kiện, điều đó không làm Map có nhiều entry hơn.
- Dữ liệu `HIGH_CARDINALITY` có 12 khóa độc lập. Mẫu đầu đã vượt giới hạn 6 khóa, nên planner chọn `SORT_SCAN`; phép kiểm chứng cho thấy vẫn đủ 12 bản ghi và tổng 12.
- Dữ liệu `LATE_NEW_KEYS` có 8 bản ghi đầu cùng khóa, khiến mẫu gợi ý hash rất nhỏ. Sau đó xuất hiện 4 khóa mới; cơ chế `tryBoundedHash` từ chối mở quá 3 trạng thái và **chuyển hướng**, chứng minh cần giới hạn động ngay cả khi profile có vẻ thuận lợi.
- `reference` dựng kết quả bằng `Collectors.groupingBy` trên **tập demo nhỏ**, còn hai thuật toán thực thi dùng thao tác khác; kết quả vẫn được so trên toàn bộ khóa, count và số tiền.

### 6.3. Điều mà ví dụ cố ý chưa giải quyết

1. **Không xử lý dữ liệu vượt RAM thật:** cả `List` đầu vào, `sorted().toList()` và `TreeMap` output đều ở RAM. Phải chuyển sang nguồn có khả năng đọc lại hoặc lưu trữ snapshot, external sort/merge và ghi nhóm tuần tự cho workload lớn.
2. **Fallback cần phát lại nguồn an toàn:** khi `tryBoundedHash` trả `null`, kết quả hash tạm **không được công bố**. Production phải đọc lại từ snapshot bất biến, hoặc ghi partial có giao thức commit rõ ràng. Không trộn kết quả nửa vời với nhánh fallback.
3. **Giới hạn số khóa không phải giới hạn byte:** `maxKeys=6` chỉ minh họa; production phải giới hạn kích thước bản ghi, độ dài khóa, bytes state, buffer và chừa headroom cho JVM/GC.
4. **Sample First-N bị thiên lệch:** ví dụ `LATE_NEW_KEYS` được tạo có chủ ý để chứng minh rằng mẫu đầu không đại diện. Lấy mẫu và benchmark thật phải xét thời gian, partition và tenant.
5. **Chưa có state/checkpoint bền:** dedup ở đây nằm trong `LinkedHashMap` và không có transaction sink; restart và replay cần idempotency từ nguồn, state và đầu ra.
6. **Không phải Content QA hay benchmark:** phép kiểm tra trong code là bất biến logic; tốc độ/heap/GC/I/O thật phải được đo riêng với dataset đại diện.

## 7. Batch: bảng quyết định theo kích thước và tính chất dữ liệu

| Dạng workload hữu hạn | Thuật toán thường hợp lý | Dấu hiệu cần đổi kế hoạch |
| --- | --- | --- |
| Ít nhóm, phần lớn bản ghi thuộc nhóm lặp lại | Hash aggregation / partial hash | Map memory vượt ngân sách, hot key CPU quá tải |
| Nhóm gần như duy nhất | Sort-based aggregation, spill/state backend | Số run/I/O quá cao; output cũng lớn |
| Chỉ cần K kết quả lớn nhất | Bounded min-heap Top-K | K hoặc số nhóm Top-K tăng quá lớn |
| Cần sắp toàn bộ dữ liệu | External merge sort nếu vượt RAM | Không đủ đĩa tạm, file handles, latency |
| Fact lớn, dimension nhỏ và duy nhất | Hash/broadcast join | Dimension lớn hơn dự kiến, snapshot không đồng nhất |
| Hai bảng đều lớn | Partitioned hash join hoặc sort-merge join | Skew, nhiều–nhiều làm nổ số cặp |
| Dữ liệu đã sorted theo khóa | Streaming group/merge join | Comparator/normalization khác nhau giữa nguồn |
| Dữ liệu chứa payload kích thước rất không đều | Chunk theo byte, bounded parser/buffers | Một bản ghi cực lớn vượt giới hạn |

Không có “thuật toán nhanh nhất” tuyệt đối. Ví dụ sort-merge có thể tốt nếu dữ liệu đã sắp theo khóa, nhưng nếu phải sort hai nguồn khổng lồ từ đầu thì hash join có spill phù hợp hơn. Ngược lại, hash join trên dimension có cardinality và kích thước quá lớn có thể khiến heap quá tải trước cả khi đến bước tổng hợp.

### 7.1. Khi nào nên đẩy lọc và chuẩn hóa lên sớm?

Nếu một điều kiện hợp lệ chỉ giữ 2% bản ghi, lọc sớm giảm I/O, network và state ở các bước sau. Tuy nhiên:

- **Validate trước khi phân loại sai dữ liệu** để bản ghi không hợp lệ không biến mất không dấu vết.
- **Dedup trước phép cộng** nếu nguồn có at-least-once delivery.
- **Normalize join/group key nhất quán** (tenant, timezone, enum, currency); nếu hai phía dùng khóa khác biểu diễn, thống kê phân bố cũng sẽ sai.
- **Kiểm tra join cardinality** để không tạo nhiều đóng góp từ một event.
- Đừng đẩy một bộ lọc qua join hoặc aggregation nếu việc chuyển thứ tự **thay đổi ngữ nghĩa** của truy vấn.

## 8. Streaming: phân bố thay đổi từng cửa sổ

Không thể duy trì `Collectors.groupingBy(...)` trên stream vô hạn rồi mong một kết quả cuối hữu hạn. Chọn thuật toán streaming phải cân bằng **số khóa đang hoạt động, số cửa sổ, độ trễ và vòng đời state**.

Giả sử trong mỗi cửa sổ tumbling 5 phút có 100.000 khách, và do allowed lateness phải giữ 12 cửa sổ cùng lúc. Khóa `(customerId,windowStart)` có thể tạo tới **1,2 triệu state entry** nếu mỗi khách xuất hiện ở mọi cửa sổ. Một thuật toán hash aggregation hoạt động hiệu quả với 100 nhóm trên batch chưa chắc phù hợp ở đây.

### 8.1. Event time, watermark và state cleanup

- **Event time** xác định sự kiện thuộc cửa sổ nào, không phải thời điểm worker xử lý.
- **Watermark** là tín hiệu tiến độ theo giả định của engine, không bảo đảm tuyệt đối không còn sự kiện cũ.
- **Allowed lateness** xác định liệu sự kiện đến muộn được cập nhật cửa sổ cũ, cách ly hay xử lý bằng backfill.
- **TTL/state retention** phải đủ cho replay và chính sách lateness; xóa sớm có thể làm mất đóng góp hoặc tính lại sự kiện trùng.
- Với sliding windows, một sự kiện có thể thuộc nhiều cửa sổ; memory và số đóng góp cần được dự toán theo **membership**, không chỉ input rate.

Nếu một hot key chiếm 70% sự kiện vào buổi tối nhưng chỉ 2% ban ngày, cấu hình chia partition hoặc số worker cố định theo **giá trị trung bình ngày** sẽ không đủ. Đo profile **theo cửa sổ và partition** để phát hiện thay đổi phân bố.

### 8.2. Backpressure: không lấy việc bỏ dữ liệu làm tối ưu

```text
inputRate  = 20.000 event/s
outputRate = 15.000 event/s

backlog tăng khoảng 5.000 event/s
sau 60 giây: +300.000 event chờ
```

Nếu giữ mọi event chờ trong `ArrayDeque` không giới hạn, RAM sẽ tăng. Cần queue có sức chứa rõ ràng, tín hiệu backpressure về nguồn/broker, spill/durable buffer hoặc điều chỉnh số worker. Tạm ngừng nhận vào RAM **không tự xóa backlog ở broker**; cần quan sát end-to-end lag và độ bền dữ liệu.

Không “giảm độ chính xác” bằng cách bỏ bớt giao dịch tài chính để đáp ứng độ trễ khi nghiệp vụ không cho phép. Nếu workload chỉ là telemetry được quyền lấy mẫu, chính sách sampling phải rõ nguồn, tỷ lệ và sai số; không được áp nó ngầm vào doanh thu chính thức.

## 9. Xử lý phân tán: tối ưu kế hoạch theo partition và hot key

Đổi từ một JVM sang một cluster không tự động xử lý skew. Một hash partitioner gửi **mọi sự kiện của cùng khóa** về cùng partition logic, nên một hot key có thể gây backlog và checkpoint chậm dù 99 worker khác nhàn rỗi.

### 9.1. Partial aggregation và salting

Với `count/sum`, có thể thêm một subkey kỹ thuật cho hot key:

```text
Hot key T1/VIP
    -> (T1/VIP, shard=0) -> partial count/sum
    -> (T1/VIP, shard=1) -> partial count/sum
    -> (T1/VIP, shard=2) -> partial count/sum

merge mọi partial trở lại khóa nghiệp vụ T1/VIP
```

Chỉ đúng khi phép đo có **phép kết hợp phù hợp** và mỗi sự kiện được phân vào đúng một subkey trước khi tổng hợp. Với average phải merge `(sum,count)` rồi chia cuối. Với distinct chính xác phải hợp **tập định danh** hoặc dùng state được thiết kế đúng; cộng số distinct của các shard có thể đếm cùng khách nhiều lần.

Nếu dữ liệu có revision/hủy giao dịch, các thay đổi của cùng business key phải được phối hợp để rút đóng góp cũ đúng một lần; salting ngẫu nhiên từng delivery mà không quản lý event identity có thể dẫn tới double count.

### 9.2. Repartition và rescaling

| Hiện tượng | Cần làm |
| --- | --- |
| Một partition có `inputRate` rất cao | Xác định hot key/tenant, xem khả năng partial split |
| Một partition có `stateBytes` cao | Kiểm tra cardinality, retention, spilled state |
| Shuffle network lớn | Filter/project và partial aggregate sớm khi vẫn đúng ngữ nghĩa |
| Nhiều worker nhưng throughput không tăng | Kiểm tra hot key, downstream sink và giới hạn network |
| Scale thêm worker | Di chuyển/định tuyến state nhất quán, tránh hai bản state “chính thức” |
| Retry task hoặc speculative execution | Chỉ tính output/partial của attempt được commit |

Đối với join phân tán, cần đưa hai phía về **cùng khóa join** hoặc broadcast phía nhỏ. Kết luận “không có tham chiếu” chỉ vì worker cục bộ không thấy khóa là sai khi dữ liệu đối tác nằm ở partition khác.

## 10. Benchmark và quan sát để lựa chọn có căn cứ

Không nên chọn thuật toán chỉ theo ví dụ microbenchmark trên 10.000 đối tượng. Hãy đo trên các phân bố **thật hoặc tổng hợp đại diện**.

### 10.1. Bộ workload thử nghiệm

| Workload | Mục tiêu kiểm thử | Điều cần nhìn |
| --- | --- | --- |
| **Uniform low-cardinality** | 100 khóa, hàng triệu bản ghi | Hash aggregation có thực sự tiết kiệm? |
| **High-cardinality** | Gần mỗi bản ghi một khóa | Heap, GC, spill, file descriptor |
| **Hot-key skew** | 70–90% dồn vào một khóa | p99 latency theo partition, throughput, checkpoint |
| **Long-tail payload** | Một số bản ghi lớn gấp 100 lần median | Buffer bytes, max record, OOM/GC |
| **Burst traffic** | 10× input rate trong vài phút | Queue, backpressure, lag recovery |
| **Unmatched/high-fanout join** | Dimension thiếu hoặc có nhiều bản ghi/khóa | Output size, completeness, duplicate amplification |
| **Late/out-of-order stream** | Event đến sau cửa sổ hoặc revision cũ | State TTL, retraction, tính đúng sau replay |
| **Failure/restart** | Crash giữa spill/commit/checkpoint | Không mất hoặc nhân đôi dữ liệu |

### 10.2. Đo hiệu năng đúng cách

Với Java, cần tính đến **JIT warm-up, GC, allocation rate, heap/off-heap, thời gian serialization và I/O**. So các thuật toán ở cùng máy/cấu hình, cùng dataset và cùng đầu ra; không so một nhánh đang dùng cache nóng với nhánh khác vừa khởi động.

```text
Throughput: events/s, bytes/s
Latency: p50/p95/p99 end-to-end và per-stage
Memory: live heap, peak RSS, state bytes, allocation/GC
Storage: read/write bytes, spill bytes, file handles, disk free
Network: shuffle bytes, per-partition load
Correctness: accepted/rejected/duplicate, groups, count, sum
Streaming: backlog, watermark lag, checkpoint duration/failure
```

**JMH** có thể hữu ích cho các phép toán Java nhỏ, nhưng kết quả microbenchmark không thay thế thử nghiệm pipeline có parse, join, disk, network, skew và sink. Độ phức tạp tốt trên giấy không đảm bảo latency tốt dưới áp lực GC hoặc giới hạn I/O thật.

### 10.3. Kế hoạch thích nghi cần có ngưỡng và đường trở về

Một rule planner trong sản xuất có thể là:

```text
Nếu ước lượng stateBytes < 60% memoryBudget
    và headroom đủ cho peak:
        thử hash aggregation có giới hạn cứng
Ngược lại:
        chọn external/grouping backend

Khi hash đạt 100% hardLimit:
    dừng nhận/ghi checkpoint phù hợp
    chuyển sang spill hoặc đọc lại snapshot để external sort
    KHÔNG công bố partial chưa commit như kết quả cuối
```

Mức 60% chỉ là **mốc minh họa**, không phải giá trị mặc định đúng cho mọi JVM; cần hiệu chỉnh theo object size, GC, số luồng và runtime. Thực tế phải theo dõi **sai số profile và khoảng biến thiên workload**. Một planner không có fallback có thể vẫn OOM khi dữ liệu hôm nay khác dữ liệu hôm qua.

## 11. Kiểm chứng tính đúng khi thay đổi thuật toán

Một phép tối ưu là hợp lệ chỉ khi bảo toàn **ngữ nghĩa nghiệp vụ**.

Giả sử pipeline đã chuẩn hóa, chống trùng và lọc `PAID`:

```text
received = acceptedUnique + duplicateDeliveries + rejected
acceptedUnique = includedByRule + excludedByRule

sum(group.count) = includedByRule
sum(group.amount) = sum(amount của included logical events)

for each groupKey in union(hashKeys, sortKeys):
    hash.count = sort.count
    hash.sum   = sort.sum
```

Các phương trình giả định các nhánh loại trừ nhau và không có `PENDING`/`RETRYING`; nếu có, phải bổ sung để cân đối cùng checkpoint/snapshot. Với sliding windows, một sự kiện có thể đóng góp nhiều lần theo hợp đồng, không thể so `sum(group.count)` trực tiếp với số event duy nhất mà bỏ qua membership.

**So sánh cả khóa và count**, không chỉ tổng tiền. Hai nhóm có thể sai ngược chiều `+100` và `-100` khiến tổng toàn cục vẫn khớp. Một join nhiều–nhiều có thể tạo số hàng gấp nhiều lần, nên bất biến count và cardinality phải được kiểm chứng trước aggregate.

### 11.1. Đúng qua retry và fallback

| Thay đổi kế hoạch | Điều phải bảo toàn |
| --- | --- |
| Hash → sort-based aggregation | Mọi event được tính đúng một lần; partial cũ chưa commit không cộng trùng |
| Đổi số worker | State cùng khóa được chuyển có version, không có hai bản ghi đóng góp chính thức |
| Salting một hot key | Merge mọi shard đúng khóa; chống trùng trước hoặc sau theo giao thức nhất quán |
| Spill hash state ra disk | Partial có run ID, checksum, commit status; phục hồi không nhân đôi |
| Chuyển batch sang streaming | Event-time, watermark, allowed lateness và trạng thái công bố được định nghĩa |
| Đổi hash join sang sort-merge join | Cùng bộ cặp kết quả kể cả khóa trùng/không khớp theo loại join |
| Đổi exact distinct sang approximate | Chỉ khi hợp đồng chấp nhận sai số, đổi tên/metadata chỉ số |

Không nên âm thầm giảm TTL dedup để giảm RAM nếu nguồn còn có thể gửi lại event sau TTL. Không được đổi timezone, tiêu chí lọc hay quy tắc làm tròn chỉ vì chúng khiến cardinality/chi phí thấp hơn.

## 12. Những sai lầm thường gặp

| Sai lầm | Vì sao sai | Hướng khắc phục |
| --- | --- | --- |
| Chọn hash aggregation vì “`O(N)` là tốt nhất” | Không xét `U` và bytes/state | Đo cardinality, budget, hard limit |
| Lấy mẫu 1.000 dòng đầu của file sorted theo tenant | Mẫu sai lệch về skew và distinct | Sample phân tầng/ngẫu nhiên, đo theo thời gian |
| Dùng `TreeMap` thay `HashMap` để tránh OOM | `TreeMap` vẫn giữ `O(U)` state | External sort/spill/state backend |
| Coi 100 khóa là không có skew | Một khóa có thể chiếm 90% tải | Theo dõi top-key share và hot partition |
| Thêm worker không đổi partitioner | Hot key vẫn về một nơi | Partial split/salting hợp lệ, cải thiện phân vùng |
| Broadcast dimension dựa trên kích thước file nén | Object/deserialize memory lớn hơn nhiều | Đo kích thước build-side thực và tổng trên worker |
| Chỉ tính chi phí join `L+R` | Output có thể đạt `L(k)×R(k)` | Ước lượng fanout và cardinality |
| Dùng `distinct()` sau join để “sửa” dữ liệu | Có thể xóa cả cặp hợp lệ, che lỗi nguồn | Xác định khóa, version và quy tắc join |
| Dùng `stream().sorted()` cho input vượt RAM | Stateful sort có thể giữ toàn bộ tập | External merge sort/engine có spill |
| Đổi Top-K thành sort toàn bộ | Lãng phí RAM/CPU khi K nhỏ | Bounded heap nếu chỉ cần K phần tử |
| Bỏ event khi queue đầy để giữ latency | Mất dữ liệu không đối soát được | Backpressure/durable buffer/retry |
| Đổi thuật toán nhưng không đối soát output | Tối ưu hiệu năng có thể làm sai số liệu | Golden dataset, so khóa/count/sum |

## 13. Bài tập vận dụng

**Bài 1 — Cardinality và RAM.** Hai tập đều có 2 triệu giao dịch. Tập A có 20 `GroupKey`, tập B có 1,5 triệu `GroupKey`. Nếu mỗi state gồm khóa và accumulator chiếm trung bình 200 B, hãy ước tính riêng phần bộ nhớ trạng thái và chọn phương án cho từng tập khi ngân sách state là 256 MB. Vì sao chỉ biết `N=2 triệu` là chưa đủ?

**Bài 2 — Hot key.** Một nhóm `T1/VIP` nhận 70% của 100.000 sự kiện/giây trong hệ 10 worker, các nhóm khác phân bố đều. Vì sao tăng từ 10 lên 20 worker không tự động giải quyết bottleneck? Hãy thiết kế partial aggregation có thể merge đúng `sum/count`.

**Bài 3 — Hash join fanout.** Bảng fact có 100.000 giao dịch thuộc khóa `C1`; bảng dimension có ba hàng cùng khóa `C1`. Bao nhiêu cặp inner join được tạo ra? Nếu chỉ số dự kiến một dimension row cho mỗi fact, nên sửa ở bước nào?

**Bài 4 — Top-K.** Từ 50 triệu bản ghi, dashboard chỉ cần 100 giao dịch cao nhất theo tiền. So sánh bộ nhớ và độ phức tạp của heap kích thước 100 với sort toàn bộ; điều gì thay đổi nếu phải xuất đủ 50 triệu bản ghi theo thứ tự?

**Bài 5 — Mẫu sai lệch.** Một log bắt đầu bằng 10.000 event cùng khóa HOT, sau đó có 500.000 event mỗi event một khóa khác nhau. Vì sao chọn hash dựa trên đầu file là nguy hiểm? Hãy nêu cách sampling, hard limit và fallback an toàn.

**Bài 6 — Backpressure.** Nguồn có tốc độ 18.000 event/s, pipeline chỉ xử lý được 12.000 event/s. Sau hai phút backlog tăng khoảng bao nhiêu nếu không giảm nguồn? Nếu queue trong RAM chỉ chứa 100.000 event, cần xử lý phần vượt thế nào?

**Bài 7 — Streaming.** Có 100.000 khóa khách và 12 cửa sổ cùng hoạt động. Nếu mọi khách xuất hiện trong mọi cửa sổ, số state tối đa là bao nhiêu? Vì sao rút ngắn TTL một cách tùy tiện có thể làm số liệu sai?

**Bài 8 — Kiểm chứng đổi thuật toán.** Từ hash aggregation chuyển sang external sort. Tổng tiền hai phía đều là 10 triệu VND, nhưng nhóm A lệch `+200.000` và nhóm B lệch `-200.000`. Đối soát nào cần dùng để phát hiện? Sau khi thay đổi kế hoạch giữa chừng, làm sao ngăn partial đã xử lý bị cộng hai lần?

**Gợi ý tự đối chiếu:** Bài 1 phần state A khoảng `20×200=4.000 B`, B khoảng `1.500.000×200=300 MB` (chưa tính buffer/overhead), nên B vượt ngân sách 256 MB; Bài 2 khóa HOT vẫn có thể về cùng một partition trừ khi có cơ chế partial split và merge; Bài 3 `100.000×3=300.000` cặp, cần sửa uniqueness/as-of của dimension hoặc phép phân bổ; Bài 4 heap `O(100)` so với sort cần dữ liệu và buffer lớn; Bài 5 dùng mẫu phân tầng và bounded fallback; Bài 6 backlog tăng `(18.000−12.000)×120=720.000` event, không thể giữ hết trong queue 100.000 nếu không có backpressure/broker; Bài 7 tối đa **1,2 triệu state key**; Bài 8 phải so **hợp khóa, count, sum theo từng nhóm** và chỉ commit một phiên bản partial.

### Ghi nhớ

- **Phân bố dữ liệu** quyết định hiệu quả thuật toán: cardinality, hot keys, kích thước payload, bội số join, thứ tự sẵn có, selectivity, burst và lateness quan trọng hơn một số `N` trung bình.
- **Hash aggregation** hợp với ít khóa/state vừa RAM; **external sort/spill/partitioned state** phù hợp khi số khóa lớn. **Top-K** khác yêu cầu sort toàn tập; **join** phải xét kích thước phía build và fanout của khóa trùng.
- **Profile chỉ gợi ý kế hoạch.** Mẫu có thể sai hoặc lỗi thời; cần giới hạn tài nguyên lúc chạy, đường fallback, replay/snapshot đáng tin và benchmark trên nhiều hình dạng phân bố.
- Trong phân tán, **skew/hot key** có thể làm một worker nghẽn dù RAM và số worker toàn cụm còn nhiều; partial aggregation/salting phải kèm merge và đối soát đúng.
- Trong batch, streaming và phân tán, **backpressure, state lifetime, watermark, checkpoint, idempotency và kiểm tra count/sum theo khóa** là điều kiện để tối ưu tài nguyên mà không đánh đổi tính đúng của pipeline.
