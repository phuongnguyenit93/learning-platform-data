# Hoàn thiện bài toán tổng hợp với báo cáo tính đúng đắn và các đánh đổi

## Mục tiêu của bài thực hành tổng hợp

Đây là bài **capstone hands-on lab** của chương **Bài thực hành** trong module **DATA_ORIENTED_PROGRAMMING**. Bạn sẽ tự hoàn thiện một đường xử lý dữ liệu từ **hợp đồng đầu vào** đến **hai biểu diễn vật lý**, xây **bộ kiểm thử đối chiếu**, đo **chi phí thực tế** và nộp **báo cáo tính đúng đắn cùng các đánh đổi**.

Kết thúc bài, người học có thể:

1. Biến mô tả nghiệp vụ thành **kiểu dữ liệu, bất biến, quy tắc lỗi, công thức và dữ liệu chuẩn (golden fixtures)**.
2. Xây một **reference implementation dễ kiểm tra** theo hàng (*Array of Structures*, AoS) và một biểu diễn **theo cột** (*Structure of Arrays*, SoA), giữ nguyên kết quả quan sát được.
3. Tách **phép xử lý** khỏi **biểu diễn**, hạn chế mutable state và đặt một **điểm công bố phiên bản** cho mỗi batch.
4. Bảo đảm **batch all-or-nothing** khi input không hợp lệ, ID không tồn tại, ID trùng hoặc optimistic version conflict.
5. Kiểm thử từ ví dụ tính tay tới **differential testing, property/metamorphic tests, boundary cases và snapshot lifetime**.
6. Đo độc lập **compute scan, cập nhật batch, lookup, snapshot materialization, build/conversion, CPU/allocation/GC và end-to-end latency** khi môi trường cho phép.
7. Phân tích vì sao **SoA, data locality, chunking, ECS, xử lý theo lô, SIMD hoặc concurrency** có thể hữu ích nhưng **không tự nhanh hơn** trong mọi workload.
8. Viết báo cáo có **bằng chứng, số liệu, đơn vị, hạn chế, regression và quyết định thiết kế**, không sử dụng kết quả benchmark bịa ra.
9. Đưa ra lộ trình từ demo RAM sang hệ thống thật, có **I/O boundary, idempotency, schema/version, observability, rollback và ownership**.
10. Phân biệt **đã chạy và được kiểm chứng** với **kết quả dự kiến theo lý thuyết**.

Bài này là hướng dẫn **tự thực hiện và tự báo cáo**. Mã Java 17 dưới đây là khung tham khảo đầy đủ có thể ghép thành một file; các lệnh và kết quả in ra là **hướng dẫn/kỳ vọng**, không phải chứng nhận chúng đã được biên dịch/chạy trong quá trình soạn tài liệu.

---

## 1. Bối cảnh: hệ thống giám sát cảm biến kho lạnh

Một trung tâm vận hành theo dõi hàng nghìn cảm biến nhiệt độ ở các kho lạnh. Mỗi cảm biến có:

- Một **ID bền vững**.
- Nhiệt độ mới nhất.
- Ngưỡng cảnh báo riêng.
- Cờ có được đưa vào báo cáo hay không.

Cứ mỗi khoảng thời gian, service nhận một batch gồm những **reading** cập nhật nhiệt độ. Người dùng cần hai dạng truy vấn:

1. **Quét tổng hợp**: số cảm biến được theo dõi, tổng nhiệt độ và số cảm biến vượt ngưỡng.
2. **Tra cứu thưa theo ID**: nhiệt độ/ngưỡng của một cảm biến cụ thể.

Ban đầu, đội dùng `List<Sensor>` và quét các record. Một đề xuất tối ưu muốn chuyển hot path sang `int[]`, `boolean[]` và `Map<ID,slot>`.

Nhưng đề xuất chỉ được chấp nhận khi chứng minh:

- Cùng ID, cùng nhiệt độ, cùng thứ tự output được hứa.
- Không mất reading hoặc gán nhầm nhiệt độ khi dữ liệu được sắp lại.
- Cùng quy tắc so ngưỡng.
- Một batch lỗi **không cập nhật dở**.
- Snapshot cũ không bị sửa sau commit.
- Optimistic version không bị ghi đè bởi writer khác.
- Phép đo hiệu năng đã tính cả chi phí xây/copy/convert theo workload mục tiêu.

Đây là một bài toán phù hợp để áp dụng tư duy **lấy dữ liệu làm trung tâm**: hợp đồng của dữ liệu đứng trước tối ưu lớp đối tượng, cache locality, ECS hoặc SIMD.

## 2. Hợp đồng dữ liệu: viết trước khi viết vòng lặp

Chúng ta dùng **đơn vị 0,1 °C** (*deci-degree Celsius*, viết tắt `deciC`), lưu trong `int`. Ví dụ `253 deciC = 25,3 °C`.

### 2.1. Kiểu Sensor

| Trường | Kiểu | Bất biến |
|---|---|---|
| `id` | `int` | Dương, duy nhất trong một Store |
| `tempDeciC` | `int` | Từ −400 đến 1250 (−40,0 °C đến 125,0 °C) |
| `limitDeciC` | `int` | Cùng miền nhiệt độ, ngưỡng cảnh báo |
| `enabled` | `boolean` | Có tham gia thống kê/cảnh báo không |

Những giới hạn này **là đặc tả của lab**, không phải ngưỡng kỹ thuật chung cho mọi cảm biến.

### 2.2. Kiểu Reading

| Trường | Kiểu | Bất biến |
|---|---|---|
| `id` | `int` | Dương, phải tồn tại trong Store |
| `newTempDeciC` | `int` | Trong miền nhiệt độ hợp lệ |

Batch không được chứa **cùng một ID nhiều lần**. Đây là quy tắc giúp thống nhất semantics, không phải vì algorithm SoA buộc phải vậy. Nếu hệ thống thực chấp nhận nhiều readings cùng ID, cần chính sách timestamp/last-write-wins hoặc sequence tường minh.

### 2.3. Quy tắc enabled

`enabled=false` chỉ có nghĩa **không tính vào metrics và cảnh báo**. Theo hợp đồng lab, reading vẫn có thể cập nhật nhiệt độ đã lưu của một sensor disabled; khi được bật lại ở phiên bản hệ thống khác, thông tin mới nhất vẫn có thể hữu ích.

Lưu ý bản demo **không có command thay đổi enabled, limit hoặc tạo/xóa Sensor**; chúng là metadata cố định sau construction. Bài mở rộng sẽ nêu cách thêm structural commands.

### 2.4. Quy tắc cảnh báo

Một sensor thuộc tập cảnh báo khi:

\[
enabled(s) \land tempDeciC(s) > limitDeciC(s).
\]

Từ `>` là quan trọng. Khi nhiệt độ **bằng** ngưỡng, **không cảnh báo** trong bài này. Nếu đổi thành `>=`, đó là **thay đổi hợp đồng nghiệp vụ**, không phải tối ưu thuần.

### 2.5. Metrics

Chúng ta tính:

\[
totalSensors=|S|.
\]

\[
enabledSensors=\sum_{s\in S}[s.enabled].
\]

\[
alertSensors=\sum_{s\in S}[s.enabled\land s.temp>s.limit].
\]

\[
sumEnabledTempDeciC=
\sum_{\substack{s\in S\\s.enabled}}s.tempDeciC.
\]

Ngoặc vuông `[predicate]` bằng 1 nếu điều kiện đúng, ngược lại bằng 0.

**Dùng `long` cho counters/tổng nhiệt** và `Math.addExact` trong demo. Với `N` bị giới hạn bởi kích thước array Java và mỗi nhiệt độ trong −400..1250, tổng thực tế có dư địa lớn trong `long`, nhưng chính sách exact giúp nêu rõ việc không cho overflow im lặng.

### 2.6. Thứ tự và identity

- `snapshot().sensors()` giữ **thứ tự input ban đầu**.
- `get(id)` tra theo **ID**, không theo slot ngẫu nhiên.
- Cả RowStore và ColumnStore phải giữ thứ tự snapshot trong lab.
- Được tối ưu slot/index nội bộ, **không được đổi API order** khi contract đã hứa.

### 2.7. Hợp đồng về phiên bản và commit

```text
applyBatch(expectedVersion, readings)

PRE:
  expectedVersion >= 0
  readings non-null, no null element
  each Reading valid; each id exists
  no duplicate id in one batch
  expectedVersion == currentVersion

POST on success:
  all readings applied atomically in batch order
  no unrelated Sensor changed
  version += 1 for a nonempty successful batch
  old snapshots still immutable

POST on empty successful batch:
  version unchanged, state unchanged

POST on error:
  no partial commit; version/state unchanged
```

Hai writers dùng cùng expected version: **nhiều nhất một** được commit một batch không rỗng trên cùng Store instance. Writer còn lại nhận conflict và phải đọc lại state hoặc xử lý theo policy, không tự động ghi đè.

### 2.8. Phạm vi hiệu lực

Lab chỉ quản lý **một Store trong bộ nhớ của một JVM**. Không tự hứa:

- ACID transaction ở DB.
- Durability qua crash hoặc restart.
- Exactly-once khi nhận events từ message broker.
- Consistency giữa nhiều service instances.
- Authentication, authorization, tenant isolation.
- Network retries hoặc ordering của luồng đọc bên ngoài.

Đây là ranh giới quan trọng khi lập **báo cáo tính đúng đắn**: tuyên bố chỉ những gì thiết kế và phép thử thật sự bảo vệ.

## 3. Bộ dữ liệu vàng: expected tính tay độc lập

Khởi tạo bốn cảm biến với **thứ tự ID cố ý không tăng**:

| Vị trí input | ID | Nhiệt độ (deciC) | Ngưỡng (deciC) | Enabled | Alert? |
|---:|---:|---:|---:|---|---|
| 0 | 41 | 250 | 300 | true | Không |
| 1 | 7 | 420 | 400 | true | Có |
| 2 | 99 | −50 | 150 | false | Không |
| 3 | 12 | 180 | 200 | true | Không |

Metrics ban đầu:

\[
total=4,\quad enabled=3,\quad alerts=1.
\]

\[
sumEnabledTemp=250+420+180=850\ \mathrm{deciC}.
\]

**Batch A** ở version 0:

```text
Reading(id=41, newTempDeciC=310)
Reading(id=12, newTempDeciC=201)
Reading(id=99, newTempDeciC=900)
```

Sau batch:

| ID | Nhiệt độ mới | Alert? |
|---:|---:|---|
| 41 | 310 | Có (310 > 300) |
| 7 | 420 | Có (420 > 400) |
| 99 | 900 | Không — disabled |
| 12 | 201 | Có (201 > 200) |

Metrics kỳ vọng:

\[
total=4,\quad enabled=3,\quad alerts=3.
\]

\[
sumEnabledTemp=310+420+201=931\ \mathrm{deciC}.
\]

Snapshot sau batch A có **version 1**. Snapshot ở version 0 vẫn phải có 250, 420, −50, 180.

### 3.1. Batch lỗi để kiểm tra rollback

**Batch B** bắt đầu bằng reading hợp lệ nhưng kết thúc bằng ID không tồn tại:

```text
Reading(id=41, newTempDeciC=350)
Reading(id=999, newTempDeciC=100)
```

Khi áp với `expectedVersion=1`:

- Phải ném lỗi không tồn tại ID 999.
- **ID 41 phải vẫn bằng 310**, không phải 350.
- Version vẫn là 1.
- Metrics vẫn là (4,3,3,931).
- Không có sự kiện publish, callback hay I/O nào trong demo.

Một test chỉ kiểm tra loại exception mà **không kiểm tra state sau lỗi** chưa đủ chứng minh atomicity.

### 3.2. Những trường hợp biên khác

| Case | Expected |
|---|---|
| Sensor.temp bằng limit | Không alert |
| Sensor disabled dù temp cao | Không cộng enabled/alert/sum |
| Reading ID trùng trong batch | Từ chối toàn batch |
| Reading ID không tồn tại | Từ chối toàn batch |
| Reading temp ngoài miền | Từ chối khi dựng Reading |
| Empty batch đúng version | No-op, không tăng version |
| Empty batch sai version | Conflict (version check trước no-op) |
| Expected version âm | Từ chối |
| Một reader giữ snapshot qua nhiều updates | Snapshot cũ không đổi |
| Hai writers cùng version | Không lost update |
| N=0 | Metrics (0,0,0,0) |
| N=1 | Scan/lookup/alert đúng |
| N quanh chunk/SIMD width | Không bỏ sót tail |

## 4. Thành phẩm cần nộp của lab

Không chỉ nộp một file chạy được. Người học chuẩn bị **bộ minh chứng** gồm:

| Thành phẩm | Nội dung tối thiểu |
|---|---|
| **1. Đặc tả** | Schema, units, invariants, error/ordering/version contracts |
| **2. Reference** | Row/AoS implementation dễ đọc, độc lập |
| **3. Optimized candidate** | SoA column arrays và mapping ID→slot |
| **4. Tests** | Golden, differential, invalid/duplicate/rollback, snapshot lifetime |
| **5. Benchmark protocol** | JDK/CPU/GC/heap, input sizes, warm-up, repeats, thao tác đo |
| **6. Measurement table** | Kết quả thực, đơn vị, n/variance, resource usage, không bịa số |
| **7. Trade-off analysis** | Read/scan/update/build/snapshot, memory/GC, complexity, correctness |
| **8. Recommendation** | Chọn representation theo workload, rủi ro, SLA và tính bảo trì |
| **9. Evidence** | Lệnh build/test, PASS/FAIL, bug & reproduction nếu có |

Gộp tất cả vào một **báo cáo Markdown** hoặc một tài liệu do người học quản lý. Tên file, repo, cấu trúc thư mục tùy môi trường học tập; bài này không đòi bạn tải hay sửa file ngoài dự án của mình.

### 4.1. Nguyên tắc chống “số đo trang trí”

- Nếu chưa chạy benchmark, ghi **“Chưa đo”**, không viết `SoA nhanh hơn 2,8×` như một sự thật.
- Nếu ghi số trong bảng giả định, dán nhãn **“ví dụ minh họa, không phải đo thực tế”**.
- Nếu chỉ chạy một case `N=4`, không tuyên bố tối ưu cho hàng triệu sensors.
- Nếu test đạt với một thread, không nói “đã chứng minh multi-process exactly-once”.
- Nếu benchmark SoA chỉ gọi `metrics()` còn RowStore phải serialize JSON, **so sánh không công bằng**.

## 5. Kế hoạch thực hiện theo checkpoint


| Checkpoint | Việc làm | Điều kiện qua cổng |
|---|---|---|
| C0 | Chốt schema/behavior, tính golden bằng tay | Expected có thể review độc lập |
| C1 | Xây baseline RowStore | Golden và rollback tests PASS |
| C2 | Xây ColumnStore | Cùng contract, không lộ mutable arrays |
| C3 | Chạy differential và metamorphic | Không mismatch trong miền đã test |
| C4 | Thử concurrency/snapshot/version | Không tearing/lost update |
| C5 | Đo đúng workload thực | Ghi đủ build, compute, snapshot, update |
| C6 | Phân tích các đánh đổi | Chỉ rõ lợi ích, chi phí và giới hạn |
| C7 | Viết báo cáo, phản biện | Không nhầm “kỳ vọng” với “đã đo” |

Không bắt buộc áp dụng SIMD/ECS vào code mẫu để qua bài. Những phần đó là **nhánh mở rộng có đánh đổi và kiểm thử riêng**; mục tiêu cốt lõi vẫn là **dữ liệu đúng và kết luận trung thực**.

## 6. Phân tích truy cập trước khi tối ưu layout

### 6.1. Các operations cần hỗ trợ

| Operation | Access pattern | Câu hỏi hiệu năng |
|---|---|---|
| `metrics()` | Quét toàn bộ data theo thứ tự | Cache locality, branch, vectorization |
| `get(id)` | Tra thưa một ID | Hash/index cost, indirection |
| `snapshot()` | Trả toàn bộ records cho API | Materialization, copying, allocation |
| `applyBatch` | Các updates thưa, cần commit cùng version | COW/copy cost, validation, CAS |
| `Store(...)` | Xây dữ liệu lần đầu | Build/index/conversion time |
| Serialize snapshot | Truy cập toàn bộ fields | Conversion/output cost |
| Nhiều readers | Đọc dữ liệu không mutate | Safe publication, memory footprint |
| Writers cạnh tranh | Nhiều candidates từ cùng version | CAS conflicts, wasted rebuild |

### 6.2. AoS: dữ liệu gần cấu trúc nghiệp vụ

```text
Sensor(id=41, temp=250, limit=300, enabled=T)
Sensor(id=7,  temp=420, limit=400, enabled=T)
Sensor(id=99, temp=-50, limit=150, enabled=F)
Sensor(id=12, temp=180, limit=200, enabled=T)
```

Ưu điểm: rõ kiểu, dễ debug, phù hợp snapshot trả record, bất biến dễ đọc. Nhược điểm tiềm năng: object headers/references, pointer chasing, locality khi quét một số field, GC pressure.

### 6.3. SoA: dữ liệu gần access pattern

```text
ids[]:     [41, 7, 99, 12]
temps[]:   [250, 420, -50, 180]
limits[]:  [300, 400, 150, 200]
enabled[]: [T, T, F, T]
idToSlot:  {41→0, 7→1, 99→2, 12→3}
```

Ưu điểm tiềm năng: quét primitive columns tuần tự, ít object per entity, dễ batch/array operations. Nhược điểm: giữ các cột và index đồng bộ, xây snapshot record cần materialization, copy-on-write batch trên arrays có thể đắt.

### 6.4. Không suy một layout thắng ở mọi thao tác

Với `get(id)` thưa, cả hai có thể dùng HashMap index. Với `snapshot()` trả `List<Sensor>`, AoS có thể ít chi phí conversion hơn. Với `metrics()` lặp nhiều lần, cột primitive có cơ hội sử dụng bộ nhớ tốt hơn. Với update cực thường xuyên, cách snapshot/copy ảnh hưởng đáng kể.

**Giả thuyết hiệu năng phải đi kèm workload.** Bài thực hành sẽ giúp ghi lại những lợi/hại ấy bằng các phép thử tương đương.

## 7. Quy tắc kiến trúc trước khi cài đặt

1. **Input contract** ở boundary: chỉ chấp nhận `Sensor`/`Reading` hợp lệ.
2. **Immutable published state**: reader có thể giữ một snapshot qua commit sau.
3. **Single publication point**: không publish mỗi cột riêng rẽ.
4. **Identity ổn định**: mapping ID→slot không bị rò ra public API.
5. **Reference và optimized implementation** phải chia sẻ cùng đặc tả, không phụ thuộc nhau để tạo expected.
6. **Phép biến đổi thuần** trên data snapshot không gọi DB/clock/network.
7. **Staging all changes** trước khi công bố.
8. **Version check tại commit**, không chỉ ở đầu một chuỗi I/O.
9. **Các lỗi invalid/batch conflict** phải không tạo partial state.
10. **Correctness gate** phải PASS trước khi lấy kết quả benchmark làm cơ sở quyết định.

### 7.1. Hình dung đường dữ liệu

```mermaid
flowchart TD
    A["Input Sensors + Readings"] --> B["Validate typed contract"]
    B --> C["Take State version v"]
    C --> D{"Expected version matches?"}
    D -->|No| E["Reject conflict"]
    D -->|Yes| F["Build candidate in isolation"]
    F --> G{"All readings valid?"}
    G -->|No| H["Reject; old State unchanged"]
    G -->|Yes| I["Compute derived metrics"]
    I --> J["Atomic CAS State v→v+1"]
    J -->|Success| K["Readers see complete new snapshot"]
    J -->|Conflict| E
```

## 8. Thiết lập bài thực hành

### 8.1. Công cụ

- **JDK 17 trở lên**, với `javac` và `java`.
- Trình soạn thảo code.
- Công cụ ghi kết quả benchmark; **JMH** là lựa chọn phù hợp cho microbenchmark JVM khi có thể thêm dependency, nhưng không bắt buộc cho code demo cơ bản.
- Công cụ profiling/GC (tùy chọn): JFR/JMC, GC logs, OS metrics.
- Git/test runner/CI tùy môi trường người học.

Không bắt buộc Gradle/Maven cho bài mẫu một file; người học có thể biên dịch thủ công trên máy của mình.

### 8.2. Nguyên tắc ghép code

Mã tham khảo từ **mục 9–13** được viết để ghép theo thứ tự vào **một file** `CapstoneSensorLab.java`. Chỉ một lớp `public class` mở ở mục 9, đóng tại `main` ở mục 13.

Các đoạn `java` ở phần **phản ví dụ, mở rộng hoặc benchmark nâng cao** ngoài chuỗi chỉ định là **độc lập**, không tự động ghép vào file chính.

### 8.3. Phạm vi số liệu

Không có benchmark nào được thực thi khi soạn bài. Mọi bảng kết quả chưa điền là **mẫu để bạn chạy và điền số đo**, không phải kết luận thực nghiệm.

## 9. Java 17 — hợp đồng chung, metrics tham chiếu và validation

### 9.1. Import, lớp chính và giới hạn

```java
import java.util.ArrayList;
import java.util.ConcurrentModificationException;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;
import java.util.Set;
import java.util.concurrent.atomic.AtomicReference;

public final class CapstoneSensorLab {
    private CapstoneSensorLab() {}

    private static final int MIN_TEMP = -400;
    private static final int MAX_TEMP = 1_250;

    private static void requireTemperature(int deciC) {
        if (deciC < MIN_TEMP || deciC > MAX_TEMP) {
            throw new IllegalArgumentException(
                "Nhiệt độ vượt miền lab: " + deciC
            );
        }
    }
```

### 9.2. Domain records

```java
    public record Sensor(
        int id,
        int tempDeciC,
        int limitDeciC,
        boolean enabled
    ) {
        public Sensor {
            if (id <= 0) {
                throw new IllegalArgumentException(
                    "Sensor ID phải dương"
                );
            }
            requireTemperature(tempDeciC);
            requireTemperature(limitDeciC);
        }
    }

    public record Reading(
        int id,
        int newTempDeciC
    ) {
        public Reading {
            if (id <= 0) {
                throw new IllegalArgumentException(
                    "Reading ID phải dương"
                );
            }
            requireTemperature(newTempDeciC);
        }
    }

    public record Metrics(
        long totalSensors,
        long enabledSensors,
        long alertSensors,
        long sumEnabledTempDeciC
    ) {}

    public record Snapshot(
        long version,
        List<Sensor> sensors,
        Metrics metrics
    ) {
        public Snapshot {
            if (version < 0) {
                throw new IllegalArgumentException(
                    "Version không được âm"
                );
            }
            sensors = List.copyOf(
                Objects.requireNonNull(sensors)
            );
            Objects.requireNonNull(metrics);
        }
    }
```

**Lưu ý về tính bất biến:**

- `Sensor` và `Reading` chỉ chứa primitives: record values không giữ mutable alias.
- `Metrics` là value record, không có setter.
- `Snapshot` copy membership của list bằng `List.copyOf`, các element `Sensor` cũng immutable.
- Nếu record chứa `byte[]`, `List<MutableEntity>` hoặc `Map` mutable, record **không tự deep immutable**. Khi thay dữ liệu khác vào lab phải xét defensive copy/ownership.

### 9.3. Interface quan sát chung

```java
    public interface Store {
        Snapshot snapshot();

        Metrics metrics();

        Optional<Sensor> get(int id);

        void applyBatch(
            long expectedVersion,
            List<Reading> readings
        );
    }
```

Đường quan sát là **giống nhau** cho cả hai implementation. Không cho caller nhận một `int[]` nội bộ từ `ColumnStore` rồi sửa ngầm.

Để so hai layout công bằng, mọi phương thức đều có cùng semantics. Nhưng chi phí implementation có thể khác: `snapshot()` trả full record list có thể phải materialize object mới ở SoA.

### 9.4. Xây index ID→slot đúng một lần

```java
    private static Map<Integer, Integer> makeIndex(
        List<Sensor> sensors
    ) {
        Map<Integer, Integer> index = new HashMap<>();

        for (int i = 0; i < sensors.size(); i++) {
            Sensor sensor = sensors.get(i);

            Integer previous =
                index.putIfAbsent(sensor.id(), i);

            if (previous != null) {
                throw new IllegalArgumentException(
                    "Sensor ID trùng: " + sensor.id()
                );
            }
        }

        return Map.copyOf(index);
    }
```

Dù hai backend chia sẻ helper kiểm tra **identity uniqueness**, oracle của các metrics vẫn được so với **expected tính tay**. Một test chỉ so hai implementation dùng chung helper có thể bỏ sót một lỗi chung. Các bước kiểm thử riêng ở mục 12 và 15 sẽ không tự sinh golden từ một trong hai Store.

### 9.5. Phép tính metrics tham chiếu trên records

```java
    private static Metrics metricsRows(
        List<Sensor> sensors
    ) {
        long enabled = 0L;
        long alerts = 0L;
        long sum = 0L;

        for (Sensor sensor : sensors) {
            if (!sensor.enabled()) {
                continue;
            }

            enabled = Math.addExact(enabled, 1L);
            sum = Math.addExact(
                sum, sensor.tempDeciC()
            );

            if (sensor.tempDeciC()
                    > sensor.limitDeciC()) {
                alerts = Math.addExact(alerts, 1L);
            }
        }

        return new Metrics(
            sensors.size(),
            enabled,
            alerts,
            sum
        );
    }
```

Với lab này, `metricsRows` là implementation dễ đọc. Nó cũng được RowStore dùng thực tế, nên **golden fixtures phải được xác định độc lập**; chỉ so output của RowStore với ColumnStore là cần thiết nhưng chưa đủ.

### 9.6. Chuẩn hóa một batch đầu vào

```java
    private static List<Reading> checkedBatch(
        List<Reading> input
    ) {
        return List.copyOf(
            Objects.requireNonNull(input, "readings")
        );
    }

    private static void checkExpectedVersion(
        long actual,
        long expected
    ) {
        if (expected < 0) {
            throw new IllegalArgumentException(
                "Expected version âm"
            );
        }
        if (actual != expected) {
            throw new ConcurrentModificationException(
                "Expected version=" + expected
                    + ", current=" + actual
            );
        }
    }
```

`List.copyOf` từ chối null element. Việc tạo list copy ở ranh giới giúp không dùng một collection bị caller mutate **sau khi copy xong**. Nếu caller đã mutate đồng thời với chính quá trình copy, vẫn cần hợp đồng thread ownership; `List.copyOf` không phải cơ chế khóa concurrent mutation.

## 10. RowStore — bản tham chiếu theo hàng (AoS)

### 10.1. State bất biến và điểm publication

Thay vì cập nhật từng record in-place, RowStore giữ một `AtomicReference` tới một state chứa list immutable và version.

```java
    private record RowState(
        long version,
        List<Sensor> sensors
    ) {
        private RowState {
            sensors = List.copyOf(sensors);
        }
    }

    public static final class RowStore
        implements Store {

        private final Map<Integer, Integer> indexById;
        private final AtomicReference<RowState> current;

        public RowStore(List<Sensor> input) {
            List<Sensor> initial = List.copyOf(
                Objects.requireNonNull(input, "input")
            );

            indexById = makeIndex(initial);
            current = new AtomicReference<>(
                new RowState(0L, initial)
            );
        }

        @Override
        public Snapshot snapshot() {
            RowState state = current.get();
            return new Snapshot(
                state.version(),
                state.sensors(),
                metricsRows(state.sensors())
            );
        }

        @Override
        public Metrics metrics() {
            RowState state = current.get();
            return metricsRows(state.sensors());
        }

        @Override
        public Optional<Sensor> get(int id) {
            Integer slot = indexById.get(id);

            if (slot == null) {
                return Optional.empty();
            }

            RowState state = current.get();
            return Optional.of(
                state.sensors().get(slot)
            );
        }
```

### 10.2. Áp batch trong vùng candidate riêng

```java
        @Override
        public void applyBatch(
            long expectedVersion,
            List<Reading> readings
        ) {
            List<Reading> batch =
                checkedBatch(readings);

            RowState before = current.get();

            checkExpectedVersion(
                before.version(), expectedVersion
            );

            if (batch.isEmpty()) {
                return;
            }

            if (before.version() == Long.MAX_VALUE) {
                throw new ArithmeticException(
                    "Version overflow"
                );
            }

            ArrayList<Sensor> candidate =
                new ArrayList<>(before.sensors());

            Set<Integer> seen = new HashSet<>();

            for (Reading reading : batch) {
                if (!seen.add(reading.id())) {
                    throw new IllegalArgumentException(
                        "Reading ID trùng trong batch: "
                            + reading.id()
                    );
                }

                Integer slot =
                    indexById.get(reading.id());

                if (slot == null) {
                    throw new IllegalArgumentException(
                        "Sensor ID không tồn tại: "
                            + reading.id()
                    );
                }

                Sensor old = candidate.get(slot);

                candidate.set(
                    slot,
                    new Sensor(
                        old.id(),
                        reading.newTempDeciC(),
                        old.limitDeciC(),
                        old.enabled()
                    )
                );
            }

            RowState after = new RowState(
                before.version() + 1L,
                candidate
            );

            if (!current.compareAndSet(
                before, after
            )) {
                throw new ConcurrentModificationException(
                    "Writer khác đã commit trước"
                );
            }
        }
    }
```

### 10.3. Vì sao RowStore không cập nhật dở?

- `candidate` là list mới. `before.sensors()` không bị đổi.
- Nếu command thứ hai thiếu ID, method ném exception trước khi tạo/publish `after`.
- Nếu list chứa ID trùng trong batch, toàn bộ batch bị từ chối.
- `AtomicReference.compareAndSet` chỉ thay đổi **một reference** sau khi candidate dựng xong.
- Reader đã giữ `RowState` cũ tiếp tục nhìn list cũ.
- Writer khác có thể thắng CAS; loser nhận conflict chứ không ghi đè.

Đây là atomicity **cục bộ một Store RAM**, không phải distributed transaction.

### 10.4. Không cần rebuild index trên mọi batch vì sao?

Vì hợp đồng lab **cấm tạo/xóa Sensor và không cho đổi ID**, index `id→slot` là metadata bất biến qua mọi version. Nếu mở rộng `create/delete/swap-remove`, không được giữ index cũ mà không cập nhật tương ứng.

### 10.5. Complexity sơ bộ

| Operation | RowStore (mô hình) |
|---|---|
| Construction | `O(N)` copy + index |
| `metrics()` | `O(N)` quét record |
| `get(id)` | Trung bình `O(1)` hash lookup |
| `snapshot()` | `O(N)` metrics scan, list data có sẵn |
| Batch k readings | `O(N+k)` list copy và updates |
| Bộ nhớ | N objects + references + index + retained snapshots |

Đây là ước lượng algorithmic, chưa tính GC/JIT/hash collisions. `List.copyOf` trên một số immutable list có thể tránh copy membership; không suy ra luôn copy hay luôn zero-copy mà không kiểm tra implementation thực tế.

## 11. ColumnStore — bản theo cột SoA, không lộ mutable arrays

### 11.1. Chọn dữ liệu bất biến và dữ liệu thay đổi

Trong lab, `id`, `limit` và `enabled` **không đổi** sau construction. Vì vậy ColumnStore chia:

- Metadata vĩnh viễn: `ids[]`, `limits[]`, `enabled[]` và `indexById`.
- Dữ liệu theo version: một `int[] temperatures` được **copy-on-write** mỗi batch.
- Một `AtomicReference<ColumnVersion>` công bố version + array nhiệt độ cùng lúc.

Không cần clone metadata cho mỗi update, vì không có operation nào sửa chúng và arrays không thoát ra public API.

### 11.2. State, constructor và index

```java
    private static final class ColumnVersion {
        private final long version;
        private final int[] temperatures;

        private ColumnVersion(
            long version,
            int[] temperatures
        ) {
            this.version = version;
            this.temperatures = temperatures;
        }
    }

    public static final class ColumnStore
        implements Store {

        private final int[] ids;
        private final int[] limits;
        private final boolean[] enabled;
        private final Map<Integer, Integer> indexById;

        private final AtomicReference<ColumnVersion>
            current;

        public ColumnStore(List<Sensor> input) {
            List<Sensor> initial = List.copyOf(
                Objects.requireNonNull(input, "input")
            );

            indexById = makeIndex(initial);

            int n = initial.size();

            ids = new int[n];
            limits = new int[n];
            enabled = new boolean[n];

            int[] temperatures = new int[n];

            for (int i = 0; i < n; i++) {
                Sensor sensor = initial.get(i);

                ids[i] = sensor.id();
                limits[i] = sensor.limitDeciC();
                enabled[i] = sensor.enabled();
                temperatures[i] = sensor.tempDeciC();
            }

            // Các mảng không thoát ra ngoài Store.
            current = new AtomicReference<>(
                new ColumnVersion(
                    0L, temperatures
                )
            );
        }
```

**Ownership contract:** sau construction, các mảng `ids`, `limits`, `enabled` không bao giờ được sửa. Mỗi `temperatures` chỉ do một candidate batch sở hữu trước publish; sau publish không được mutate. Toàn bộ arrays là private, không có getter trả array.

Đây là kỷ luật ownership, **không phải tính năng Java tự đóng băng array**.

### 11.3. Quét metrics trực tiếp trên primitive columns

```java
        private Metrics metricsOf(
            int[] temperatures
        ) {
            long enabledCount = 0L;
            long alertCount = 0L;
            long sum = 0L;

            for (int i = 0; i < ids.length; i++) {
                if (!enabled[i]) {
                    continue;
                }

                enabledCount = Math.addExact(
                    enabledCount, 1L
                );

                sum = Math.addExact(
                    sum, temperatures[i]
                );

                if (temperatures[i] > limits[i]) {
                    alertCount = Math.addExact(
                        alertCount, 1L
                    );
                }
            }

            return new Metrics(
                ids.length,
                enabledCount,
                alertCount,
                sum
            );
        }

        @Override
        public Metrics metrics() {
            ColumnVersion state = current.get();
            return metricsOf(state.temperatures);
        }
```

Hàm duyệt `temperatures`, `limits` và `enabled` tuần tự. Đây là ứng viên có locality tốt cho scan, **không bảo đảm JVM tự SIMD-vectorize** vì các nhánh, exact arithmetic và yêu cầu an toàn.

Quan trọng: không duyệt `capacity` nếu một ngày bạn dùng padded arrays. Chỉ duyệt **logical sensor count**; phần padding không phải Sensor.

### 11.4. Snapshot và lookup theo ID

```java
        @Override
        public Snapshot snapshot() {
            ColumnVersion state = current.get();
            ArrayList<Sensor> sensors =
                new ArrayList<>(ids.length);

            for (int i = 0; i < ids.length; i++) {
                sensors.add(new Sensor(
                    ids[i],
                    state.temperatures[i],
                    limits[i],
                    enabled[i]
                ));
            }

            return new Snapshot(
                state.version,
                sensors,
                metricsOf(state.temperatures)
            );
        }

        @Override
        public Optional<Sensor> get(int id) {
            Integer slot = indexById.get(id);

            if (slot == null) {
                return Optional.empty();
            }

            ColumnVersion state = current.get();

            return Optional.of(new Sensor(
                ids[slot],
                state.temperatures[slot],
                limits[slot],
                enabled[slot]
            ));
        }
```

Nhìn rõ đánh đổi:

- `metrics()` không cần tạo object `Sensor` mới.
- `snapshot()` phải materialize một `ArrayList<Sensor>` đầy đủ.
- `get(id)` tạo một record Sensor từ các cột.
- Cả metrics và sensor list trong **một lời gọi `snapshot()`** đều đọc từ **cùng ColumnVersion state**.
- Nếu caller gọi riêng `metrics()` rồi `snapshot()` trong khi writer commit, hai lần gọi có thể thuộc **hai version khác nhau**. Cần lấy `snapshot()` một lần nếu muốn kết quả nguyên khối.

### 11.5. Cập nhật batch bằng copy-on-write temperatures

```java
        @Override
        public void applyBatch(
            long expectedVersion,
            List<Reading> readings
        ) {
            List<Reading> batch =
                checkedBatch(readings);

            ColumnVersion before = current.get();

            checkExpectedVersion(
                before.version, expectedVersion
            );

            if (batch.isEmpty()) {
                return;
            }

            if (before.version == Long.MAX_VALUE) {
                throw new ArithmeticException(
                    "Version overflow"
                );
            }

            int[] candidate =
                before.temperatures.clone();

            Set<Integer> seen = new HashSet<>();

            for (Reading reading : batch) {
                if (!seen.add(reading.id())) {
                    throw new IllegalArgumentException(
                        "Reading ID trùng trong batch: "
                            + reading.id()
                    );
                }

                Integer slot =
                    indexById.get(reading.id());

                if (slot == null) {
                    throw new IllegalArgumentException(
                        "Sensor ID không tồn tại: "
                            + reading.id()
                    );
                }

                candidate[slot] =
                    reading.newTempDeciC();
            }

            ColumnVersion after =
                new ColumnVersion(
                    before.version + 1L,
                    candidate
                );

            // Publish version + temperatures
            // trong MỘT thao tác nguyên tử.
            if (!current.compareAndSet(
                before, after
            )) {
                throw new ConcurrentModificationException(
                    "Writer khác đã commit trước"
                );
            }
        }
    }
```

### 11.6. Vì sao SoA không gây tearing trong giới hạn lab?

Đã có nguy cơ tưởng tượng:

```text
temperature[slot41] = 310       // version vẫn 0?
temperature[slot12] = 201
temperature[slot99] = 900
version++
```

Nếu cập nhật trực tiếp array đang được reader dùng, reader có thể thấy một phần batch. Bản trong bài:

1. Clone `before.temperatures`.
2. Cập nhật toàn bộ trên **candidate riêng**.
3. Kiểm tra tất cả commands.
4. Publish `ColumnVersion(version+1, candidate)` bằng CAS.
5. Không sửa candidate đã publish.

Một reader giữ reference tới `before` sẽ tiếp tục thấy **toàn bộ nhiệt độ ở version cũ**. Đây là tính nhất quán cục bộ được thiết kế, không phải kết quả tự động của SoA.

### 11.7. Complexity và locality

| Operation | ColumnStore (mô hình) |
|---|---|
| Construction | `O(N)` cấp/copy 4 arrays + index |
| `metrics()` | `O(N)` primitive scan |
| `get(id)` | Trung bình `O(1)` + tạo một Sensor |
| `snapshot()` | `O(N)` materialize records và metrics scan |
| Batch k readings | `O(N+k)` clone temperatures và updates |
| Bộ nhớ | 4 arrays + index, thêm candidate/snapshots |

SoA có thể giảm footprint của dữ liệu đang sống khi có nhiều Sensor so với N Java objects, nhưng `snapshot()` có thể tạo N objects mới trong một lần. Muốn tối ưu end-to-end phải biết khách hàng đọc `metrics` nhiều hay đọc full snapshot nhiều, chứ không chỉ biết tốc độ scan.

## 12. Kiểm thử hợp đồng: một bộ golden chạy trên hai layout

Khi có hai implementation, chúng ta không được chỉ nói “hai bên giống nhau nên cả hai đúng”. Nếu cả hai đều dùng điều kiện `>=` thay vì `>`, chúng **cùng sai**. Bộ kiểm thử cần:

1. **Golden expected tính bằng tay** (mục 3).
2. **Contract tests** chạy trên từng Store.
3. **Differential tests** chạy cùng trace trên cả hai.
4. **Boundary and failure tests** kiểm tra không mutate dở.
5. **Snapshot/version tests** trước và sau commit.

### 12.1. Assertion helpers

```java
    private static void equal(
        Object expected,
        Object actual,
        String label
    ) {
        if (!Objects.equals(expected, actual)) {
            throw new AssertionError(
                label
                + "\nExpected: " + expected
                + "\nActual:   " + actual
            );
        }
    }

    private static void require(
        boolean condition,
        String label
    ) {
        if (!condition) {
            throw new AssertionError(label);
        }
    }

    private static void expectThrows(
        Class<? extends RuntimeException> type,
        Runnable action
    ) {
        try {
            action.run();
        } catch (RuntimeException caught) {
            if (type.isInstance(caught)) {
                return;
            }
            throw new AssertionError(
                "Sai exception: " + caught,
                caught
            );
        }

        throw new AssertionError(
            "Thiếu exception: " + type.getSimpleName()
        );
    }
```

### 12.2. Fixture và expected độc lập

```java
    private static List<Sensor> initialSensors() {
        return List.of(
            new Sensor(41, 250, 300, true),
            new Sensor(7, 420, 400, true),
            new Sensor(99, -50, 150, false),
            new Sensor(12, 180, 200, true)
        );
    }

    private static List<Sensor> afterBatchA() {
        return List.of(
            new Sensor(41, 310, 300, true),
            new Sensor(7, 420, 400, true),
            new Sensor(99, 900, 150, false),
            new Sensor(12, 201, 200, true)
        );
    }

    private static Snapshot initialGolden() {
        return new Snapshot(
            0L,
            initialSensors(),
            new Metrics(4L, 3L, 1L, 850L)
        );
    }

    private static Snapshot batchAGolden() {
        return new Snapshot(
            1L,
            afterBatchA(),
            new Metrics(4L, 3L, 3L, 931L)
        );
    }

    private static List<Reading> batchA() {
        return List.of(
            new Reading(41, 310),
            new Reading(12, 201),
            new Reading(99, 900)
        );
    }
```

Các expected `850` và `931` được tính **trực tiếp từ bảng nhiệt độ và điều kiện enabled**, không gọi `metricsRows` hay `ColumnStore.metricsOf` để sinh expected.

### 12.3. Golden, tra cứu và snapshot cũ

```java
    private static void testGolden(
        String name,
        Store store
    ) {
        Snapshot before = store.snapshot();

        equal(initialGolden(), before,
            name + ": initial golden");
        equal(before.metrics(), store.metrics(),
            name + ": initial metrics");
        equal(
            Optional.of(
                new Sensor(41, 250, 300, true)
            ),
            store.get(41),
            name + ": initial get(41)"
        );

        equal(
            Optional.empty(),
            store.get(999),
            name + ": missing get"
        );

        store.applyBatch(0L, batchA());

        Snapshot after = store.snapshot();

        equal(batchAGolden(), after,
            name + ": batch A golden");
        equal(after.metrics(), store.metrics(),
            name + ": after metrics");

        equal(
            Optional.of(
                new Sensor(99, 900, 150, false)
            ),
            store.get(99),
            name + ": disabled updated"
        );

        // Cùng nội dung và cùng thứ tự input.
        equal(afterBatchA(), after.sensors(),
            name + ": order/data");

        // View/snapshot cũ không được mutate.
        equal(initialGolden(), before,
            name + ": previous snapshot changed");

        // Không được sửa list qua accessor.
        expectThrows(
            UnsupportedOperationException.class,
            () -> before.sensors().clear()
        );

        // Empty batch thành công là no-op.
        store.applyBatch(1L, List.of());
        equal(batchAGolden(), store.snapshot(),
            name + ": empty batch no-op");

        // Empty batch sai version vẫn conflict.
        expectThrows(
            ConcurrentModificationException.class,
            () -> store.applyBatch(0L, List.of())
        );
        equal(batchAGolden(), store.snapshot(),
            name + ": wrong-version empty changed state");

        // Batch: reading đầu có thể áp,
        // reading sau có ID không tồn tại.
        expectThrows(
            IllegalArgumentException.class,
            () -> store.applyBatch(1L, List.of(
                new Reading(41, 350),
                new Reading(999, 100)
            ))
        );
        equal(batchAGolden(), store.snapshot(),
            name + ": missing ID partially committed");

        // Duplicate ID: không có last-write-wins.
        expectThrows(
            IllegalArgumentException.class,
            () -> store.applyBatch(1L, List.of(
                new Reading(41, 350),
                new Reading(41, 360)
            ))
        );
        equal(batchAGolden(), store.snapshot(),
            name + ": duplicate partially committed");

        // Stale writer phải bị từ chối.
        expectThrows(
            ConcurrentModificationException.class,
            () -> store.applyBatch(
                0L, List.of(new Reading(7, 401))
            )
        );
        equal(batchAGolden(), store.snapshot(),
            name + ": stale writer changed state");

        // Input constructor validation.
        expectThrows(
            IllegalArgumentException.class,
            () -> new Reading(7, 1_251)
        );
        expectThrows(
            IllegalArgumentException.class,
            () -> new Sensor(0, 100, 200, true)
        );
        expectThrows(
            IllegalArgumentException.class,
            () -> new Reading(7, -401)
        );

        System.out.println(name + " golden: PASS");
    }
```

Những kiểm tra này nói rõ **state sau lỗi**, không chỉ loại exception. Một backend có thể ném lỗi đúng mà vẫn sửa một vài phần tử nếu cập nhật trực tiếp arrays/records trước khi validation kết thúc.

### 12.4. Biên N=0, N=1 và điều kiện bằng ngưỡng

```java
    private static void testBoundaries(
        String name,
        java.util.function.Function<
            List<Sensor>, Store
        > factory
    ) {
        Store empty = factory.apply(List.of());

        equal(
            new Snapshot(
                0L, List.of(),
                new Metrics(0, 0, 0, 0)
            ),
            empty.snapshot(),
            name + ": empty state"
        );

        empty.applyBatch(0L, List.of());

        equal(0L, empty.snapshot().version(),
            name + ": empty no-op version");

        Store one = factory.apply(
            List.of(new Sensor(
                11, 300, 300, true
            ))
        );

        equal(
            new Metrics(1, 1, 0, 300),
            one.metrics(),
            name + ": equality is not alert"
        );

        one.applyBatch(
            0L,
            List.of(new Reading(11, 301))
        );

        equal(
            new Metrics(1, 1, 1, 301),
            one.metrics(),
            name + ": crossing threshold"
        );

        Store disabled = factory.apply(
            List.of(new Sensor(
                12, 1_200, 100, false
            ))
        );

        equal(
            new Metrics(1, 0, 0, 0),
            disabled.metrics(),
            name + ": disabled excluded"
        );

        disabled.applyBatch(
            0L, List.of(new Reading(12, 1_100))
        );

        equal(
            new Metrics(1, 0, 0, 0),
            disabled.metrics(),
            name + ": disabled update excluded"
        );

        expectThrows(
            IllegalArgumentException.class,
            () -> factory.apply(List.of(
                new Sensor(1, 100, 200, true),
                new Sensor(1, 110, 200, false)
            ))
        );

        Store negativeVersion = factory.apply(
            initialSensors()
        );

        expectThrows(
            IllegalArgumentException.class,
            () -> negativeVersion.applyBatch(
                -1L, List.of()
            )
        );

        equal(0L, negativeVersion.snapshot().version(),
            name + ": negative version state changed");

        System.out.println(name + " boundaries: PASS");
    }
```

### 12.5. Hai Store được test riêng như thế nào?

Cách gọi (được tích hợp vào `main` ở mục 13):

```java
testGolden(
    "RowStore", new RowStore(initialSensors())
);
testGolden(
    "ColumnStore", new ColumnStore(initialSensors())
);

testBoundaries("RowStore", RowStore::new);
testBoundaries("ColumnStore", ColumnStore::new);
```

Hai Store nhận **fixtures độc lập**, không share mutable state, và cả hai so với expected tính tay.

### 12.6. Differential testing với random seed cố định

Dưới đây là phiên bản runnable, dùng `SplittableRandom` với seed cho trước và ID thưa. Giới hạn thử vừa đủ nhẹ để chạy trong lab, không chứng minh mọi trường hợp:

```java
    private static void testDifferential(
        long seed
    ) {
        java.util.SplittableRandom random =
            new java.util.SplittableRandom(seed);

        for (int trial = 0; trial < 80; trial++) {
            int n = random.nextInt(0, 130);

            List<Sensor> source = new ArrayList<>();

            for (int i = 0; i < n; i++) {
                source.add(new Sensor(
                    1_001 + 17 * i,
                    random.nextInt(-400, 1_251),
                    random.nextInt(-400, 1_251),
                    random.nextBoolean()
                ));
            }

            Store rows = new RowStore(source);
            Store columns = new ColumnStore(source);

            for (int step = 0; step < 25; step++) {
                long expectedVersion =
                    rows.snapshot().version();

                int maxBatch = Math.min(n, 8);
                int count = random.nextInt(
                    0, maxBatch + 1
                );

                Set<Integer> selected =
                    new HashSet<>();

                List<Reading> batch = new ArrayList<>();

                while (batch.size() < count) {
                    int index = random.nextInt(n);
                    int id = source.get(index).id();

                    if (selected.add(id)) {
                        batch.add(new Reading(
                            id,
                            random.nextInt(-400, 1_251)
                        ));
                    }
                }

                rows.applyBatch(
                    expectedVersion, batch
                );
                columns.applyBatch(
                    expectedVersion, batch
                );

                Snapshot left = rows.snapshot();
                Snapshot right = columns.snapshot();

                equal(left, right,
                    "Differential seed=" + seed
                    + " trial=" + trial
                    + " step=" + step);

                equal(rows.metrics(), columns.metrics(),
                    "Differential metrics mismatch");

                for (Sensor sensor : left.sensors()) {
                    equal(
                        rows.get(sensor.id()),
                        columns.get(sensor.id()),
                        "Differential ID=" + sensor.id()
                    );
                }
            }
        }

        System.out.println(
            "Differential seed=" + seed + ": PASS"
        );
    }
```

**Điều kiểm thử này tăng độ phủ:**

- N=0..129, gồm nhiều kích thước không chia hết cho vector/chunk width thường gặp.
- ID thưa, không dùng `id==slot`.
- Enabled true/false với nhiều nhiệt độ âm/dương.
- Reading cập nhật nhiều ID, thứ tự chọn khác thứ tự input.
- Cùng sequence và expected version giữa hai implementations.

**Điều nó chưa chứng minh:**

- Không test event reorder, duplicate invalid batch ngẫu nhiên (đã có tests riêng).
- Không sinh create/delete/limit change (demo chưa hỗ trợ).
- Không chứng minh thread-safety qua nhiều interleavings.
- Hai Store có thể vẫn cùng bug, nên giữ golden/manual invariants.
- Không test memory pressure hay tốc độ trên N hàng triệu.
- Không thay thế testing với production schema/authorization.

Khi test thất bại, ghi **seed, trial, step, N, batch và minimal reproducer**. Không dùng một RNG seed mới rồi bỏ qua bug cũ.

## 13. Concurrency smoke test, harness đo thử và hàm main

### 13.1. Hai writers cùng expected version: ai được commit?

Chúng ta cố gắng cho hai thread đồng thời cập nhật `Sensor 41` từ version 0. Kỳ vọng:

- Có **đúng một** commit thành công.
- Một writer nhận optimistic conflict.
- Version cuối là 1.
- Giá trị sensor 41 tương ứng **một trong hai batch**, không bị trộn.
- Snapshot trước đó bất biến.
- Metrics tương ứng chính xác với giá trị thắng.

```java
    private static void concurrentAttempt(
        Store store,
        int temperature,
        java.util.concurrent.CountDownLatch ready,
        java.util.concurrent.CountDownLatch go,
        java.util.concurrent.atomic.AtomicInteger success,
        java.util.concurrent.atomic.AtomicInteger conflict,
        AtomicReference<Throwable> unexpected
    ) {
        ready.countDown();

        try {
            boolean started = go.await(
                5, java.util.concurrent.TimeUnit.SECONDS
            );

            if (!started) {
                throw new AssertionError(
                    "Start latch timeout"
                );
            }

            store.applyBatch(
                0L,
                List.of(new Reading(41, temperature))
            );

            success.incrementAndGet();
        } catch (ConcurrentModificationException e) {
            conflict.incrementAndGet();
        } catch (Throwable failure) {
            unexpected.compareAndSet(null, failure);

            if (failure instanceof InterruptedException) {
                Thread.currentThread().interrupt();
            }
        }
    }

    private static void testConcurrentCAS(
        String name,
        Store store
    ) throws InterruptedException {
        Snapshot original = store.snapshot();

        var ready =
            new java.util.concurrent.CountDownLatch(2);
        var go =
            new java.util.concurrent.CountDownLatch(1);

        var success =
            new java.util.concurrent.atomic.AtomicInteger();
        var conflict =
            new java.util.concurrent.atomic.AtomicInteger();

        AtomicReference<Throwable> unexpected =
            new AtomicReference<>();

        Thread a = new Thread(
            () -> concurrentAttempt(
                store, 315, ready, go,
                success, conflict, unexpected
            ),
            name + "-writer-A"
        );

        Thread b = new Thread(
            () -> concurrentAttempt(
                store, 340, ready, go,
                success, conflict, unexpected
            ),
            name + "-writer-B"
        );

        a.start();
        b.start();

        boolean bothReady;

        try {
            bothReady = ready.await(
                5, java.util.concurrent.TimeUnit.SECONDS
            );
        } finally {
            // Không để workers mắc kẹt khi timeout.
            go.countDown();
        }

        a.join(5_000L);
        b.join(5_000L);

        if (a.isAlive() || b.isAlive()) {
            a.interrupt();
            b.interrupt();

            throw new AssertionError(
                name + ": workers chưa hoàn tất"
            );
        }

        require(bothReady,
            name + ": workers không ready");

        if (unexpected.get() != null) {
            throw new AssertionError(
                name + ": worker failure",
                unexpected.get()
            );
        }

        equal(1, success.get(),
            name + ": số commit thành công");
        equal(1, conflict.get(),
            name + ": số conflict");

        Snapshot after = store.snapshot();

        equal(1L, after.version(),
            name + ": CAS version");

        int temp = after.sensors().get(0).tempDeciC();

        require(temp == 315 || temp == 340,
            name + ": mixed/wrong result");

        equal(
            new Metrics(
                4L,
                3L,
                2L,
                850L - 250L + temp
            ),
            after.metrics(),
            name + ": metrics của winner"
        );

        equal(initialGolden(), original,
            name + ": old snapshot changed");

        System.out.println(
            name + " concurrent CAS: PASS"
        );
    }
```

**Giới hạn:** phép thử chỉ tổ chức một race cụ thể; nó không phải formal verification của mọi interleaving. Trên CI nên có thêm stress tests, model-based tests và test các trường hợp writer fail giữa computation/commit. Nếu test tình cờ không tạo tranh chấp vì scheduler, kết quả vẫn phải đúng với một writer thắng và một writer conflict trong trường hợp cả hai dùng `expectedVersion=0` và đều có batch không rỗng.

### 13.2. Một phép đo thăm dò không thay thế JMH

Để kiểm tra ban đầu rằng chương trình có thể đo hai nhánh trên cùng N, thêm code bên dưới:

```java
    private static volatile long checksumSink;

    private static long timeMetricsNanos(
        Store store,
        int repetitions
    ) {
        long checksum = 0L;
        long started = System.nanoTime();

        for (int i = 0; i < repetitions; i++) {
            Metrics result = store.metrics();

            checksum = Math.addExact(
                checksum,
                result.alertSensors()
                    + result.sumEnabledTempDeciC()
            );
        }

        long elapsed = System.nanoTime() - started;

        checksumSink = checksum;
        return elapsed;
    }

    private static void exploratoryBenchmark() {
        int n = 100_000;

        List<Sensor> source =
            new ArrayList<>(n);

        for (int i = 0; i < n; i++) {
            source.add(new Sensor(
                i + 1,
                i % 801 - 400,
                100,
                i % 3 != 0
            ));
        }

        Store row = new RowStore(source);
        Store column = new ColumnStore(source);

        equal(row.metrics(), column.metrics(),
            "Benchmark input mismatch");

        // Warm-up thăm dò, không phải JMH.
        timeMetricsNanos(row, 150);
        timeMetricsNanos(column, 150);

        int repeats = 1_000;

        long rowNs = timeMetricsNanos(
            row, repeats
        );

        long columnNs = timeMetricsNanos(
            column, repeats
        );

        System.out.printf(
            java.util.Locale.ROOT,
            "Exploratory only, N=%d, repeats=%d%n",
            n, repeats
        );

        System.out.printf(
            java.util.Locale.ROOT,
            "Row metrics %.6f ms/op%n",
            rowNs / 1_000_000.0 / repeats
        );

        System.out.printf(
            java.util.Locale.ROOT,
            "Column metrics %.6f ms/op%n",
            columnNs / 1_000_000.0 / repeats
        );

        System.out.println(
            "Checksum sink = " + checksumSink
        );
    }
```

Đây là **phép đo thăm dò**, không phải benchmark có chuẩn kiểm soát:

- Thứ tự chạy Row trước Column có thể bị JIT/GC/cache/thermal noise tác động.
- `checksumSink` giúp output được quan sát, nhưng không bảo đảm mọi biến dạng JIT được loại trừ.
- Đo `metrics()` không đo `snapshot()`, `applyBatch()` hay build time.
- Một vòng không cho phân phối p95/p99 hoặc confidence interval.
- `Math.addExact` trong vòng checksum cũng có chi phí; vẫn là cùng phép đo driver cho cả hai layout.
- Kích thước N=100.000 và phân bố dữ liệu ở đây chỉ là **synthetic**, chưa chắc giống production.
- Kết quả phải được kiểm tra cùng metrics/correctness; nếu data không giống, phép đo vô nghĩa.

Muốn kết luận hiệu năng JVM, ưu tiên **JMH với nhiều forks/warm-up/measurement iterations**, tránh dead-code elimination và công bố môi trường đo.

### 13.3. Hàm main, ghép file và lệnh chạy

```java
    public static void main(String[] args)
        throws InterruptedException {

        testGolden(
            "RowStore",
            new RowStore(initialSensors())
        );

        testGolden(
            "ColumnStore",
            new ColumnStore(initialSensors())
        );

        testBoundaries(
            "RowStore", RowStore::new
        );

        testBoundaries(
            "ColumnStore", ColumnStore::new
        );

        testDifferential(20261213L);

        testConcurrentCAS(
            "RowStore",
            new RowStore(initialSensors())
        );

        testConcurrentCAS(
            "ColumnStore",
            new ColumnStore(initialSensors())
        );

        if (args.length > 0
                && "--bench".equals(args[0])) {
            exploratoryBenchmark();
        }

        System.out.println(
            "Capstone correctness tests: PASS"
        );
    }
}
```

Ghép **các khối Java triển khai** ở thứ tự:

1. **9.1–9.6**: imports, domain records, interface, index, metrics, helpers.
2. **10.1–10.2**: `RowState` và `RowStore`.
3. **11.2–11.5**: `ColumnVersion` và `ColumnStore`.
4. **12.1–12.4, 12.6**: assertions, fixtures, golden/boundary/differential tests.
5. **13.1–13.3**: CAS test, exploratory benchmark và `main` đóng class.

**Không** ghép đoạn gọi minh họa riêng ở **12.5** vào bên trong class ngoài một method; nó đã được gọi lại trong `main`. Các khối pseudocode, Mermaid hay mã thảo luận không nằm trong file thực thi.

Lệnh kiểm thử với JDK 17+:

```bash
javac --release 17 CapstoneSensorLab.java
java CapstoneSensorLab
```

Nếu qua mọi assertion, chương trình **dự kiến** in các dòng PASS cho RowStore, ColumnStore, differential và concurrent CAS, kết thúc bằng:

```text
Capstone correctness tests: PASS
```

Để chạy thăm dò metrics scan (tùy chọn):

```bash
java CapstoneSensorLab --bench
```

**Không có số đo cụ thể nào được bảo đảm trước khi chạy**. Kết quả phụ thuộc hardware, JVM, heap, JIT, OS, GC, thermal state và workload.

### 13.4. Nếu test không biên dịch hoặc không PASS

Hãy ghi:

- JDK vendor/version và output lỗi.
- Đoạn code/line liên quan.
- Điều kiện chạy, dữ liệu test.
- Expected vs actual.
- Lỗi là compile error, invariant mismatch, unexpected exception, timeout hay resource limit.
- Sửa lỗi, chạy lại **toàn bộ correctness suite** trước khi benchmark.
- Không tự thay golden cho khớp optimized code nếu đặc tả không đổi.

Một báo cáo ghi nhận **FAIL và cách khắc phục** có giá trị học tập hơn tuyên bố PASS không có bằng chứng.

## 14. Kiểm tra lại correctness trước khi thu thập số liệu

Cấu trúc dữ liệu nhanh chỉ có ý nghĩa nếu nó giữ nguyên **hợp đồng nghiệp vụ**. Trước benchmark, tạo một bảng chứng cứ:

| Điều kiện | Golden expectation | Chứng cứ cần ghi |
|---|---|---|
| Initial N=4 | Metrics (4,3,1,850) | PASS/FAIL từ cả hai Store |
| Batch A | Metrics (4,3,3,931) | Full Snapshot equality |
| Disabled update | ID 99 lưu 900 nhưng không được tính | Lookup + metrics |
| Same threshold | Temp=limit không alert | Boundary test |
| Duplicate readings | Batch fail, version giữ nguyên | State-after-error equality |
| Unknown ID giữa batch | Không có partial commit | Snapshot trước/sau |
| Empty batch | Không tăng version | Version check |
| Stale writer | Conflict, không ghi đè | Snapshot sau conflict |
| N=0 và N=1 | Không lỗi ngoài bounds | Golden metrics |
| Reader giữ snapshot cũ | Data không đổi | Old Snapshot equality |
| Hai writers cùng expectedVersion | Chỉ một batch thành công | CAS smoke test |
| Random traces | Row/Column cùng output | Seed/trial/step |

Điền cột chứng cứ bằng kết quả **thực tế của lần chạy**. Không ghi PASS chỉ vì mã mẫu dự kiến sẽ qua.

### 14.1. Bằng chứng kiểm thử gồm nhiều tầng

**Tầng 1 — Golden.** Expected viết tay độc lập với RowStore và ColumnStore.

**Tầng 2 — Differential.** Cùng input và operation trace, so toàn bộ snapshot, metrics và lookup ID.

**Tầng 3 — Property/metamorphic.** Kiểm tra các quan hệ đúng theo hợp đồng, ví dụ disabled update không đổi metrics, empty batch không đổi version.

**Tầng 4 — Failure injection.** Unknown ID ở cuối batch, duplicate readings, input invalid, stale revision.

**Tầng 5 — Concurrency.** Tranh commit cùng version và đọc snapshot cũ trong lúc writer cập nhật.

**Tầng 6 — Production-like extensions.** Nếu có DB, message queue, CDC hoặc network, bổ sung kiểm thử transaction, retry, durability, idempotency và backpressure; không suy chúng từ tầng 1–5.

### 14.2. Không dùng row implementation để định nghĩa “đúng”

Một bài nộp có thể phạm lỗi:

```java
Snapshot expected = new RowStore(input).snapshot();
assertEquals(expected, columnStore.snapshot());
```

Nếu RowStore cũng tính cảnh báo bằng `>=` sai đặc tả, bài vẫn PASS.

Cách đáng tin hơn:

```text
SPEC (temp > limit, enabled only)
  ↓
GOLDEN independent expected
  ↙                       ↘
RowStore test          ColumnStore test
  ↘                       ↙
       Differential tests
```

Giữ golden độc lập, và nếu có property-based tests, hãy thiết kế property từ **hợp đồng** chứ không từ chính implementation đang tối ưu.

### 14.3. Mutation testing bằng lỗi cố ý

Thử thay một dòng trong **bản sao làm việc của người học**:

| Mutation | Bug | Test nào phải fail? |
|---|---|---|
| `temp > limit` → `temp >= limit` | Alert ở ngưỡng bằng nhau | Boundary equality |
| Bỏ `if (!enabled[i]) continue` | Sensor disabled được tính | Initial/disabled |
| `indexById` trả sai slot | Gán nhiệt độ sai ID | Golden ID/order |
| Ghi vào `before.temperatures` | Snapshot cũ thay đổi | Lifetime test |
| Chấp nhận duplicate ID | Last-write-wins sai contract | Duplicate failure test |
| Publish trước validation hết | Partial commit | Unknown ID cuối batch |
| Không tăng version | Conflict/version contract sai | Batch A golden |
| Dùng `set` thay vì CAS | Lost updates | Concurrent writer test |
| Bỏ phần tử cuối khi scan | Tail bug | N=1, N=W+1 |
| Trả mảng mutable nội bộ | Caller bypass invariant | Ownership tests |

Khôi phục mã đúng sau mutation; mục đích là chứng minh **test thực sự có thể phát hiện lỗi**, không phải đưa lỗi vào production.

## 15. Thiết kế workload để so RowStore và ColumnStore công bằng

### 15.1. Không có một benchmark đại diện cho mọi use case

Hãy xây **ma trận workload** thay vì một số ms duy nhất:

| Workload | N | Mức cập nhật | Đọc | Mục tiêu |
|---|---:|---|---|---|
| A — Small control | 4–128 | Thấp | Lookup + snapshot | Kiểm tra overhead |
| B — Scan-heavy | 10.000–1.000.000 | Rất thấp | `metrics()` lặp lại | Locality/CPU |
| C — Sparse lookup | 100.000 | Thấp | Random `get(id)` | Index/object creation |
| D — Update-heavy | 100.000 | Cao | Batch 1–100 readings | COW/copy và conflicts |
| E — Snapshot-heavy | 100.000 | Thấp | Full `snapshot()` | Materialization/GC |
| F — Mixed | 100.000 | Trung bình | 70% metrics, 20% get, 10% update | End-to-end workload |
| G — Large footprint | 1.000.000+ nếu máy đủ RAM | Theo workload | Scans/batches | Peak RSS/GC/cache |

**Các con số N và tỷ lệ là cấu hình gợi ý**, không phải kết quả thử nghiệm hoặc SLA. Nếu máy người học có ít RAM, giảm N và ghi rõ giới hạn.

### 15.2. Tính đa dạng của đầu vào

Nên thay đổi:

- Enabled ratio: 0%, 10%, 50%, 90%, 100%.
- Alert ratio: gần 0%, gần 50%, gần 100%.
- Input ID order: tăng dần, đảo ngược, shuffled, ID thưa.
- Batch sizes: 0, 1, 3, 8, 64, 1024 hoặc tỷ lệ trên N.
- Lookup hit/miss ratio: 100%, 50%, 0%.
- N quanh `W-1`, `W`, `W+1`, với `W` là giả thiết vector/chunk width nếu có.
- Cache hot/cold: data size trong/ngoài LLC nếu có thể quan sát.
- Số readers/writers đồng thời và phân bố contention.
- Snapshot retention: reader giữ bao lâu.

Một bộ dữ liệu chỉ có `enabled=true` dễ khiến branch/loop tối ưu có vẻ nhanh; production có thể không giống.

### 15.3. Dữ liệu ngẫu nhiên phải có seed có thể tái hiện

Ghi:

```text
dataset_seed: 20261213
n: 100000
temperature_range_deciC: [-400,1250]
enabled_ratio: 0.70
threshold_distribution: ...
id_distribution: sparse/shuffled
batch_size: 64
lookup_hit_rate: 0.80
```

Một bảng số đo không có seed/data distribution có thể không so lại được khi code thay đổi.

### 15.4. Cùng work và cùng semantics

Nếu đo `metrics()`:

- RowStore và ColumnStore xử lý **cùng tập sensors**.
- Cùng enabled/filter/threshold, exact arithmetic.
- Không đo `RowStore.snapshot()` rồi gọi kết quả “Row metrics”.
- Không để một backend cache metrics còn backend kia scan mỗi lần, trừ khi đang **đánh giá rõ chiến lược caching khác nhau** và tính cả maintenance cost.
- Cả hai output phải được kiểm tra bằng equality trước phép đo.
- Không bỏ validation ở một đường update để tăng tốc.
- Không dùng dữ liệu đã đổi version cho một bên mà không đổi bên kia.

### 15.5. Warm-up, forks và JIT

Với JVM:

- Class loading, JIT, inlining và escape analysis làm kết quả ban đầu biến động.
- GC và heap occupancy ảnh hưởng các lượt sau.
- Tần số CPU/thermal/OS scheduling tạo noise.
- Một thứ tự chạy cố định có thể ưu ái một nhánh.
- So nhiều forks độc lập nếu dùng JMH.
- Đừng lấy một lần `System.nanoTime()` rồi tự gọi “bằng chứng SoA nhanh hơn 3×”.

**JMH** là công cụ phù hợp cho microbenchmarks Java; load test end-to-end vẫn cần khi quyết định sản phẩm.

## 16. Lập benchmark theo thao tác — đo gì và tránh gì?

### 16.1. Microbenchmark `metrics()`

Đo:

- Thời gian/op trung bình hoặc phân bố qua nhiều iterations.
- CPU time/op khi công cụ cung cấp.
- Throughput scans/s.
- Allocation bytes/op.
- Đặc tính branch/cache nếu profiler hỗ trợ.

Cần chắc chắn kết quả được sử dụng (chẳng hạn JMH `Blackhole`), tránh JIT loại bỏ công việc không quan sát được.

**Không** in ra console trong mỗi iteration: I/O log có thể thống trị phép đo.

### 16.2. Benchmark `get(id)`

Tách:

- ID có tồn tại.
- ID không tồn tại.
- IDs tuần tự để tận dụng locality.
- IDs chọn ngẫu nhiên, phân bố thưa.
- Hot IDs được truy vấn lặp.
- Lookup sau khi data có version khác.

RowStore có thể trả lại reference `Sensor` đã lưu; ColumnStore có thể dựng một `Sensor` mới. Vì vậy phải đo thêm **allocation/op và GC pressure**.

Nếu chỉ đo nhanh một lần lookup trong `Map` rồi tuyên bố SoA chậm, bạn có thể bỏ qua việc ColumnStore giúp scan-heavy workload ở phần khác.

### 16.3. Benchmark `snapshot()`

Cùng API, nhưng:

- RowStore có list `Sensor` được giữ từ state.
- ColumnStore cần tạo lại list `Sensor` từ cột.
- Cả hai cần metrics theo contract `Snapshot`.
- Caller có thể serialize, filter hoặc giữ snapshot lâu.

Đo các khoản:

\[
T_{\text{snapshot}} =
T_{\text{materialize}}
+T_{\text{metrics}}
+T_{\text{copy/validation}}
+T_{\text{publication overhead}}.
\]

Đây là mô hình phân rã, không khẳng định các phần độc lập hay cùng xuất hiện chính xác trong mọi implementation.

### 16.4. Benchmark `applyBatch(k)`

Mỗi lần đo phải dùng **expectedVersion hiện tại**. Nếu cứ gọi `applyBatch(0, batch)` nhiều lần, lần đầu thành công, những lần sau chủ yếu ném conflict — đó **không còn benchmark cập nhật hợp lệ**.

Một test harness đúng cần:

1. Tạo Store với data hợp lệ.
2. Tạo batch có IDs khác nhau trong từng batch.
3. Gọi `applyBatch(v,batch)`.
4. Lấy version mới `v+1`.
5. Tiếp tục hoặc reset store cho iteration độc lập.
6. Theo dõi kết quả/exception rate.
7. Tính cả clone/candidate và CAS cost trong đường được đo.

Nếu mỗi lần reset store từ đầu, phải phân biệt **đo update-only** với **đo build+update**.

### 16.5. Benchmark construction/build

Đo thời gian và tài nguyên để:

- Validate input Sensor.
- Copy input list.
- Tạo `idToSlot`.
- Cấp các mảng primitives.
- Fill columns.
- Tạo `AtomicReference` và state đầu tiên.

Nếu đầu vào hiện tại của sản phẩm đã ở dạng AoS, ColumnStore tốn chi phí chuyển đổi. Nếu nó đến từ columnar file/decoder trực tiếp, chi phí có thể khác. Báo cáo phải nêu **định dạng dữ liệu tại boundary**.

### 16.6. Benchmark end-to-end

Nếu ứng dụng thực:

```text
HTTP → decode → validate → applyBatch
     → metrics/get/snapshot → serialize → send response
```

thì quét array chỉ là một phần. Đo p50/p95/p99 và throughput của cả luồng, đồng thời profile CPU/GC/lock/I/O. Một cách lưu nhanh `metrics` nhưng tạo JSON response chậm hơn có thể không cải thiện SLA.

## 17. Memory, CPU, GC và giới hạn của phép đo

### 17.1. Những chỉ số cần tách

| Chỉ số | Trả lời câu hỏi gì? |
|---|---|
| Heap used sau warm-up/GC | Các đối tượng nào còn sống? |
| Allocation bytes/op | Mỗi operation tạo bao nhiêu object/bytes? |
| Peak heap/RSS | Có vượt ngân sách bộ nhớ không? |
| GC count/pauses | Collection có ảnh hưởng latency không? |
| Process CPU time | Tổng CPU được dùng qua nhiều threads |
| Thread CPU time | CPU của thread benchmark cụ thể |
| Wall elapsed | Người dùng chờ bao lâu? |
| Cache misses/memory bandwidth | Có bị giới hạn bởi memory locality? |
| Lock contention | Tranh owner/commit quá nhiều? |
| CAS conflicts | Bao nhiêu writer candidate bị bỏ? |
| Snapshot age/retention | Có nhiều phiên bản cũ đang giữ RAM? |

### 17.2. Đừng suy “ít object” là “ít RAM” mà không đo

AoS dùng object headers và references, SoA dùng primitive arrays. Nhưng bộ nhớ còn gồm:

- HashMap `idToSlot`.
- Retained versions/copies.
- Array capacity/padding.
- Object header/alignment/JVM compressed references.
- Thread stacks, class metadata, JIT code.
- JVM heap vs process RSS.
- Tạm thời khi snapshot materialization.
- GC/live set.

Vì vậy footprint không bằng một công thức cố định `N × số bytes của primitive` trên mọi JVM.

### 17.3. GC time không phải phần trăm request latency

Một GC cycle có thể chạy pha concurrent. GC MXBean counters là thông tin JVM-wide và không tự cho biết từng request bị dừng bao lâu. Nếu muốn phân tích tail latency, xem pause events cùng request trace/timestamp trên cùng timebase phù hợp.

### 17.4. CPU time và wall time khác nhau

Một batch cập nhật có thể dùng 20 ms CPU nhưng mất 50 ms elapsed vì scheduler/lock. Ngược lại, bốn workers chạy trên bốn cores có thể tiêu thụ tổng 80 CPU-ms trong 25 ms elapsed.

Không cộng `CPU-ms` của nhiều thread rồi so ngang với `wall-ms` của một request mà quên concurrency.

### 17.5. Giới hạn container/VM

Khi đo trong container, ghi CPU quota/cpuset, heap flags, memory limit và khả năng throttling. Process CPU% trên host có thể khác tỷ lệ trên quota; cùng một benchmark có thể biến động giữa hai môi trường.

## 18. Dự báo trade-off bằng mô hình chi phí

Không thể biết kết quả trước khi đo, nhưng có thể viết một mô hình giúp giải thích.

### 18.1. Mô hình tổng thời gian cho workload

Giả sử:

- `B`: số lượt tạo Store.
- `Q`: số metrics scans.
- `G`: số sparse lookups.
- `U`: số update batches.
- `S`: số full snapshots.

Một mô hình đơn giản:

\[
T_{\mathrm{total}}
\approx
B T_{\mathrm{build}}
+Q T_{\mathrm{metrics}}
+G T_{\mathrm{get}}
+U T_{\mathrm{update}}
+S T_{\mathrm{snapshot}}
+T_{\mathrm{GC/queue/other}}.
\]

Các khoản có thể chồng lấn khi chạy song song, nên đây là **mô hình chi phí cộng dồn**, không luôn là elapsed end-to-end chính xác.

### 18.2. Tình huống scan-heavy

Nếu Q rất lớn, U/S thấp, việc ColumnStore đọc các cột primitive nhiều lần có thể tốt. Nhưng cần kiểm tra:

- Có đủ memory locality thực không?
- JVM JIT có optimize tốt vòng AoS không?
- Data size có vừa LLC không?
- Enabled branches có dự đoán được không?
- Tỷ lệ disabled có làm column skip hiệu quả không?
- Cache pollution do những fields không cần trên đường scan?
- Kết quả đúng cùng exact count/sum không?

### 18.3. Tình huống snapshot-heavy

Nếu mỗi request trả **toàn bộ `Sensor` DTO**, SoA phải materialize record list. Chi phí này có thể lớn hơn tiết kiệm scan. Có thể cân nhắc:

- API chỉ trả projection cần thiết.
- Streaming/chunked serialization.
- Columnar output format khi consumer thật sự hỗ trợ.
- Caching immutable snapshot theo version.
- Không copy nếu data ownership và lifecycle bảo đảm.
- Nhưng không loại bỏ trường quan trọng cho authorization/validation.

### 18.4. Tình huống update-heavy

Cả RowStore lẫn ColumnStore trong lab đều copy `O(N)` mỗi nonempty batch, dù batch chỉ cập nhật một ID. Với N rất lớn và U cao, điều đó đắt.

Ứng viên sau lab:

- Single-writer owner với pha read/compute/commit.
- Copy-on-write theo chunk, chỉ sao chép chunks affected.
- Persistent data structures/structural sharing.
- Incremental metrics/index maintenance nếu giữ invariants.
- Batching nhiều readings để amortize copy.
- Double buffering theo frame khi mức latency cho phép.

Mỗi cách thêm chi phí implementation, ownership và concurrency testing.

### 18.5. Amdahl: scan nhanh chưa chắc service nhanh

Giả sử **minh họa** một request 200 ms:

- Metrics scan: 20 ms.
- Decode/DB/network/serialization: 180 ms.

Nếu thay layout làm metrics nhanh hơn 4×, mô hình tuần tự cho:

\[
T_{\mathrm{new}}=180+\frac{20}{4}=185\ \mathrm{ms}.
\]

Latency giảm 15 ms hay **7,5%**, không phải 75%. Nhưng giảm CPU/op cũng có thể giảm queueing mạnh hơn nếu trước đó CPU bão hòa; vì thế phải đo end-to-end thay vì chỉ dùng công thức.

## 19. Báo cáo benchmark bắt buộc có phương pháp và độ tin cậy

Báo cáo không cần nhiều số nếu không có công cụ đo đáng tin, nhưng **số được ghi phải có nguồn và điều kiện tái hiện**.

### 19.1. Ghi môi trường

Mẫu:

```text
Date/time:                     <điền thực tế>
Code revision/hash:             <commit>
JDK vendor/version:             <java -version>
OS/architecture:                <OS, x86_64/aarch64...>
CPU model/cores:                <từ môi trường>
Container CPU quota:            <nếu có>
JVM heap/GC flags:              <từ command line>
Dataset N:                     <n>
Dataset seed:                  <seed>
Enabled/alert distribution:    <phân bố>
Batch size / hit rate:         <giá trị>
Tool:                          JMH / exploratory / load test
Warm-up / forks / iterations:  <cấu hình>
Concurrent readers/writers:    <số>
Measurement unit:              ns/op, ms/op, bytes/op...
```

Các placeholder dùng để điền, không phải kết quả mẫu.

### 19.2. Bảng measurements — để trống cho lần chạy thật

| Phép đo | RowStore | ColumnStore | Đơn vị | Ghi chú |
|---|---|---|---|---|
| Build N=... | Chưa đo | Chưa đo | ms | Cùng List input |
| Metrics scan N=... | Chưa đo | Chưa đo | ns/op | Cùng expected |
| Get hit | Chưa đo | Chưa đo | ns/op | ID distribution |
| Get miss | Chưa đo | Chưa đo | ns/op | Miss ratio |
| Snapshot N=... | Chưa đo | Chưa đo | ms/op | Full DTO list |
| Apply batch k=1 | Chưa đo | Chưa đo | ms/op | Version hợp lệ |
| Apply batch k=64 | Chưa đo | Chưa đo | ms/op | Cùng IDs |
| Allocation metrics | Chưa đo | Chưa đo | bytes/op | JFR/JMH tool |
| Allocation snapshot | Chưa đo | Chưa đo | bytes/op | N objects? |
| Peak retained memory | Chưa đo | Chưa đo | MiB | Versions |
| p99 end-to-end | Chưa đo | Chưa đo | ms | Load model |
| Error/mismatch rate | Chưa đo | Chưa đo | % | Count/samples |

**Không thay “Chưa đo” bằng con số ước lượng mà không gắn nhãn.** Nếu chỉ đo metrics scan, các dòng khác nên để chưa đo và phần kết luận phải giới hạn phạm vi.

### 19.3. Cách tính tỷ số đúng

Nếu `Row metrics = 100 µs/op` và `Column metrics = 70 µs/op` trong **một ví dụ giả định**, tỷ lệ speedup:

\[
\mathrm{speedup}=\frac{100}{70}\approx1{,}43\times.
\]

Tỷ lệ giảm thời gian:

\[
\mathrm{timeReduction}
=\frac{100-70}{100}=30\%.
\]

**1,43× nhanh hơn không đồng nghĩa giảm 43% thời gian**. Cả hai phép tính phải ghi cùng thao tác, dữ liệu và đơn vị; nếu mẫu rất nhiễu, cần độ tin cậy và nhiều lần đo.

### 19.4. p95/p99 không cộng tuyến tính

Nếu p99 metrics stage là 10 ms và p99 database stage là 100 ms, không tự cộng thành request p99=110 ms. Phải đo phân phối end-to-end và các nhánh đồng thời/critical path thực.

### 19.5. Một ngưỡng chấp nhận có thể kiểm tra

Ví dụ **tiêu chí để người học tự chọn**, không phải SLA đã được xác minh:

- Correctness: **0 mismatches** trên toàn bộ golden/differential tests đã chạy.
- Error atomicity: **100% các failure cases** giữ state/version theo contract.
- Peak memory: không vượt giới hạn máy/test.
- p99: không tăng quá ngân sách do đề bài tự đặt.
- CPU/op: chỉ kết luận cải thiện nếu hiệu ứng lớn hơn noise và có bằng chứng lặp lại.
- Maintainability: complexity/bugs/độ khó debug được thảo luận cụ thể, không chỉ định tính “code đẹp”.

## 20. Bài mở rộng A: thêm ECS và cấu trúc dữ liệu động

Bản cơ sở chỉ cập nhật nhiệt độ, không create/delete. Nếu mục tiêu học bao gồm **Entity–Component–System (ECS)**, hãy mở rộng có kiểm soát sau khi tests hiện tại PASS.

### 20.1. Chuyển mô hình sang components

```text
Entity: SensorId + generation

Components:
  Temperature { deciC }
  AlertLimit  { deciC }
  Monitoring  { enabled }
  Location    { warehouseId }    // cold metadata

Systems:
  ReadingApplySystem
  AlertDetectionSystem
  MetricsReductionSystem
  SnapshotExportSystem
```

**Đừng** giữ thêm object graph `Sensor` mutable làm một nguồn sự thật thứ hai nếu không có update protocol. Một ECS có thể dùng archetype/chunks làm authoritative component state; `idToLocation` là derived index.

### 20.2. Structural commands cần thêm contract

Nếu hỗ trợ:

```text
Create(id, limit, enabled, initialTemp)
Delete(id, expectedGeneration)
SetLimit(id, newLimit)
SetEnabled(id, bool)
ApplyReading(id, temperature)
```

thì phải xác định:

- Create ID trùng: lỗi hay upsert?
- Delete ID không có: no-op hay lỗi?
- Xóa rồi tạo lại cùng ID: handle/generation xử lý thế nào?
- Một batch có Create→Reading cùng ID: áp theo thứ tự hay reject?
- SetEnabled(false) có thay metrics ở cùng commit không?
- Khi SetLimit giảm xuống dưới nhiệt độ hiện tại, alert có tăng ngay không?
- Lỗi command cuối có rollback cả structural changes trước đó không?
- Readers đang giữ snapshot cũ có tiếp tục thấy entity bị xóa không?

Không thêm những thao tác này mà vẫn dùng `indexById` bất biến cũ như mã lab cơ sở.

### 20.3. Swap-remove phải chuyển tất cả columns

```text
Before:
  ids:      [41, 7, 99, 12]
  temps:    [310, 420, 900, 201]
  limits:   [300, 400, 150, 200]
  enabled:  [T, T, F, T]
  idToSlot: 41→0, 7→1, 99→2, 12→3
```

Nếu xóa ID 7 bằng swap-remove, đưa phần tử cuối ID 12 vào slot 1:

```text
After:
  ids:      [41, 12, 99]
  temps:    [310, 201, 900]
  limits:   [300, 200, 150]
  enabled:  [T, T, F]
  idToSlot: 41→0, 12→1, 99→2
```

Nếu chỉ chuyển `ids` và `temps` mà quên `limits`, entity ID 12 có thể bị gán threshold 400 của ID 7. Test không được chỉ so tổng sensors; phải so **ID→tất cả components**.

### 20.4. Structural change là một boundary

Một cách an toàn là:

1. Systems đọc trạng thái theo frame/version.
2. Emit structural commands vào buffer riêng.
3. Validate command order, IDs, generations.
4. Compute/update components trong candidate.
5. Rebuild/cập nhật indexes.
6. Commit tại barrier.
7. Publish version mới.
8. Invalidate handles/views theo policy.

Con đường **nhanh nhưng thay arrays đang được reader quét** có thể tạo lỗi race rất khó tái hiện. Thêm concurrency test và snapshot lifetime test trước khi tuyên bố ECS version tương đương baseline.

### 20.5. Trade-off cần ghi

- Quét component hot columns có nhanh hơn?
- Chi phí create/delete/archetype migration?
- Cache miss khi hệ phân mảnh nhiều chunks?
- Memory overhead của sparse indices/generation?
- Chi phí snapshot export?
- Complexity của scheduler/system read-write constraints?
- Có thật workload cần structural changes thường xuyên không?

ECS không bắt buộc là lời giải cho một tập Sensor cố định với hai operations đơn giản.

## 21. Bài mở rộng B: SIMD và chunk processing

### 21.1. Khi nào đáng thử?

`metrics()` quét arrays độc lập có thể là ứng viên SIMD. Nhưng code dùng:

- Branch `if (!enabled[i])`.
- Comparison `temperatures[i] > limits[i]`.
- Sum `long` với exact policy.
- Các counters và mask.

JIT có thể vectorize một phần tùy JDK/hardware, nhưng **không có bảo đảm chỉ vì dữ liệu nằm trong mảng**. Có thể dùng profiler/assembly nếu môi trường phù hợp; hoặc triển khai Java Vector API **khi toolchain/hợp đồng chấp nhận incubator module**, với các kiểm thử riêng.

Bài cơ sở **không yêu cầu dùng Vector API**, vì API có mức hỗ trợ và tính ổn định phụ thuộc JDK.

### 21.2. Scalar reference trước khi vectorize

Giữ công thức:

```text
for i in [0, logicalCount):
  if enabled[i]:
    enabledCount += 1
    sum += temperature[i]
    if temperature[i] > limit[i]:
      alertCount += 1
```

SIMD/chunk version phải giữ cùng:

- Logical sensor count.
- Enabled mask.
- Strict greater-than threshold.
- Số nguyên âm/dương đúng dấu.
- Exact aggregate value.
- Không đọc/ghi out of logical range.
- Không tính padding như sensor thật.

### 21.3. Test tail ở nhiều kích thước

Giả sử vector width giả định `W=8`.

| N | Case |
|---:|---|
| 0 | Empty path |
| 1 | Chưa đủ một vector |
| 7 | Tail dài W−1 |
| 8 | Chính xác một vector |
| 9 | Một vector + tail 1 |
| 15 | Gần hai vector |
| 16 | Hai vector đầy |
| 17 | Hai vector + tail 1 |
| 37 | Nhiều vector, tail không đều |

Nếu có unrolling bốn vectors mỗi iteration, thêm `4W−1`, `4W`, `4W+1`.

### 21.4. Guard values và padding

Một implementation tối ưu có thể cấp arrays length làm tròn lên bội vector width:

```text
logicalCount = 17
allocatedCapacity = 24

[0..16] = dữ liệu thật
[17..23] = padding, không được vào metrics
```

Đừng chỉ test dữ liệu padding bằng zero: có trường hợp zero không ảnh hưởng sum nhưng sai count/alerts vẫn có thể bị che. Dùng canary hoặc sentinel (theo miền an toàn) trong thử nghiệm để phát hiện loop duyệt quá count.

### 21.5. SIMD không sửa tính nhất quán

Một vector scan đọc `temperature[]` ở state version 5 và `limits[]` đang bị writer sửa của version 6 có thể trả kết quả không đại diện phiên bản nào, dù mọi phép SIMD đều tính số học chính xác.

Cần ownership hoặc snapshot/version protocol **trước** vectorization. Đừng dùng SIMD để biện hộ cho bỏ barrier.

### 21.6. Kết luận về SIMD phải đo

Để ghi `SIMD thắng scalar`, cần:

- Cùng input arrays, masks, logicalCount.
- Golden/differential PASS, gồm N=0 và tails.
- JDK/CPU/VM options rõ.
- Kiểm tra scalar có được auto-vectorized không.
- Đo end-to-end nếu có conversion/output.
- Công bố allocation, memory bandwidth, p95/p99 theo workload.

Với N rất nhỏ, chi phí setup/masks có thể lớn hơn lợi ích.

## 22. Bài mở rộng C: batch và chunk để giảm copy toàn mảng

Trong code cơ sở, một batch thay đổi **1 sensor** vẫn clone `N` temperatures (ColumnStore) hoặc copy `N` references (RowStore).

### 22.1. Chia thành chunks

```text
SensorIndex:
  global idToLocation:
    41 -> (chunk=0, offset=0)
    7  -> (chunk=0, offset=1)
    ...

Chunk state:
  temperatures[0..C)
  limits[0..C)
  enabled[0..C)

Top-level State(version, ChunkReferences[])
```

Khi batch sửa vài sensors, chỉ clone **những chunks bị ảnh hưởng**, giữ lại tham chiếu tới các chunks bất biến khác.

### 22.2. Bất biến chunk-level

- Mỗi ID ánh xạ đúng một chunk/offset.
- Metadata và temperatures cùng logical length trong chunk.
- Mọi chunk trong một `State(version)` thuộc cùng một snapshot hợp lệ.
- Batch cập nhật hai chunks phải publish **cùng lúc qua một top-level State**.
- Chunk được share giữa versions **không bao giờ mutate in-place** sau publish.
- Chunk cuối có logical length riêng, không tính padding.

### 22.3. Phân tích copy cost

Với `N=1.000.000` và chunk size `C=1.024`:

- Full clone một mảng `int[N]` sao chép khoảng 4 MB raw payload trước overhead.
- Nếu batch thay 3 sensors nằm trong 3 chunks khác nhau, clone ba mảng `int[C]` chỉ sao chép khoảng \(3\times1024\times4=12.288\) bytes raw payload nhiệt độ.

**Đây là phép tính payload lý thuyết**, chưa phải benchmark, và không gồm metadata, top-level references, allocation, GC, sparse index, load factor hay khác biệt workflow. Nếu update rải đều trên gần mọi chunk, lợi thế copy có thể giảm.

### 22.4. Batching cùng version giảm overhead

Nếu 1.000 readings đến gần nhau:

- Commit 1.000 batch size=1 có thể phải tạo 1.000 candidates/versions.
- Commit một batch size=1.000 (nếu SLA/semantics cho phép) có thể amortize chi phí copy và CAS.
- Nhưng batch lớn có thể tăng latency chờ gom, failure scope và peak memory.
- Nếu có duplicate ID, phải định nghĩa last-write-wins, timestamp hoặc reject như lab.

**Tối ưu batch size là bài toán cân bằng throughput với latency và correctness**, không phải cứ càng lớn càng tốt.

## 23. Bài mở rộng D: processing song song và ownership

### 23.1. Khi nào nên chia scan ra nhiều workers?

Nếu metrics scan chiếm nhiều CPU và N lớn, có thể partition sensors theo chunk:

```text
worker 1: metrics for range [0, a)
worker 2: metrics for range [a, b)
worker 3: metrics for range [b, N)

merge:
  total = sum total_i
  enabled = sum enabled_i
  alerts = sum alerts_i
  sumTemp = sum tempSum_i
```

Vì counters/sum sử dụng số nguyên exact và không overflow trong miền cho phép, merge có thể cho cùng kết quả không phụ thuộc thứ tự. Nếu mở rộng sang floating-point averages, reduction order/FMA có thể làm khác bitwise; phải có precision policy.

### 23.2. Tính toán song song không cần nhiều writers tới cùng output

Mỗi worker trả một immutable `Metrics` hoặc accumulator riêng. Coordinator mới cộng results và publish một kết quả. Nếu workers cùng ghi một `long total` mà không có đồng bộ đúng, có thể lost updates.

### 23.3. Scheduler và worker pool cũng có chi phí

- Task dispatch/queue.
- Thread wake-up/context switch.
- Memory bandwidth contention.
- False sharing trong accumulators nếu đặt gần nhau.
- Merge và barrier.
- Cancellation/timeout.
- Error propagation.
- Thread CPU time vs wall elapsed.

Với N nhỏ, parallel scan có thể chậm hơn single-thread; với N lớn, bão hòa memory bandwidth khiến thêm workers không giúp.

### 23.4. Test failure giữa các workers

Nếu một worker phát hiện input invalid/overflow, tất cả results phải bị từ chối nếu contract là all-or-nothing. Coordinator không được publish các chunks đã xong trước khi có kết luận chung.

Đừng dùng `Thread.sleep(10)` để “đảm bảo workers hoàn thành”; cần `Future.get`, join/barrier hoặc protocol đồng bộ đúng.

### 23.5. Cần snapshot chung trước khi fan-out

Mỗi worker phải nhận **cùng immutable `State_v`** hoặc một token/version tương ứng. Nếu mỗi worker tự gọi `store.snapshot()` ở những thời điểm khác nhau, metrics merge có thể dùng các phiên bản không tương thích.

## 24. Ranh giới với I/O, database và event stream

Đường compute thuần trên RAM là phần trung tâm của bài. Muốn dùng trong dịch vụ thật, cần thêm boundary:

```mermaid
flowchart TD
    A["HTTP / MQTT / queue messages"] --> B["Decode + validate schema"]
    B --> C["Normalize ID, unit, timestamp"]
    C --> D["Deduplicate / order by source sequence"]
    D --> E["Load authoritative version"]
    E --> F["Pure batch transform / candidate"]
    F --> G["Validate + atomic commit"]
    G --> H["Durable state + outbox"]
    H --> I["Publish / response / read model"]
    I --> J["Metrics, tracing, reconciliation"]
```

### 24.1. Idempotency khi nhận lại reading

Broker có thể gửi một message hai lần. Demo `applyBatch` không lưu event ID và không có durable checkpoint; nó không hứa exactly-once. Nếu cùng batch được gửi lại với **expectedVersion cũ**, nó bị conflict; điều đó không tương đương một API idempotent luôn trả kết quả đã commit.

Production cần:

- Event/batch ID và source partition/offset.
- Dedupe theo storage contract.
- Ghi applied marker/checkpoint cùng transaction hoặc cơ chế tương đương.
- Recovery sau restart.
- Kiểm tra message out of order và policy khi timestamp cũ.
- Late arrivals, clock skew và missing readings.

### 24.2. Concurrency giữa nhiều process

`AtomicReference` trong một JVM không tạo optimistic lock xuyên hai service instances. Với DB:

- Dùng transaction/conditional version update, check affected rows.
- Thiết kế isolation tránh write skew/lost update.
- Có retry/backoff/idempotency hợp lý.
- Theo dõi conflict rate và timeouts.
- Không lấy snapshot ở replica trễ khi command đòi phiên bản mới nhất.

### 24.3. Outbox và thông báo cảnh báo

Nếu công bố alert event cho downstream, đừng phát event trước khi data transaction commit rồi coi mọi thứ đồng nhất. Một chiến lược là transactional outbox:

- Ghi state mới và alert intent cùng DB transaction.
- Relay gửi event sau commit.
- Downstream consumer xử lý duplicate an toàn.
- Mỗi event có identity, version và schema.
- Mọi “exactly once” claim phải nói rõ **phạm vi**, không suy từ outbox thành exactly-once toàn chuỗi.

### 24.4. Authorization và tenant isolation

Nếu sensor thuộc nhiều khách hàng/nhà kho:

- ID có thể chỉ unique trong namespace tenant.
- Lookup `get(id)` phải xét authorization context.
- Cache key/read model cần tenant scope.
- Khi lọc fields, không làm mất metadata phục vụ quyền truy cập.
- Golden tests phải kiểm tra không trả sensor của tenant khác.
- Tránh ghi raw readings nhạy cảm vào logs dùng chung.

Một optimized SoA scan trả kết quả nhanh hơn nhưng bỏ qua tenant filter là **không tương đương**.

## 25. Cách xử lý một benchmark không đẹp

### 25.1. RowStore thắng `snapshot()`

Giả sử phép đo thật ở một máy cho thấy RowStore tạo full snapshot nhanh hơn ColumnStore. Đây là điều **có thể hợp lý**, vì RowStore đã giữ `List<Sensor>` còn ColumnStore phải tạo record list mới.

Không cần cố “sửa benchmark cho SoA thắng”. Hãy:

1. Xác minh cùng output/semantics.
2. Profile allocation và object materialization.
3. Đo số lượt full snapshot trong workload.
4. Xem có thể trả projection tối thiểu hoặc columnar output không.
5. Ghi rõ workload khiến RowStore phù hợp hơn.

### 25.2. ColumnStore thắng scan nhưng thua update

Nếu quét nhiệt độ nhanh hơn nhưng copy-on-write arrays tốn CPU/memory khi update k nhỏ:

- Thử tăng batch size nếu chấp nhận latency.
- Thử chunked copy-on-write.
- Xem single-writer in-place update kết hợp immutable/read snapshots nếu ownership rõ.
- Đo total throughput và p99 với đúng read/write mix.
- Giữ cùng version/atomicity contract.

Đây không phải kết luận “SoA dở”, mà là **tối ưu access pattern nào có chi phí nào**.

### 25.3. Cả hai đều không đáp ứng SLO

Nếu p99 API chủ yếu chờ database, tối ưu CPU scan có thể ít tác động. Hãy phân rã wall time thành parse/queue/compute/DB/serialize/GC, dùng CPU profiling và tracing trước khi thêm độ phức tạp cho memory layout.

### 25.4. Kết quả đảo chiều giữa các máy

Có thể do:

- CPU architecture, cache hierarchy, bandwidth.
- JVM version/JIT flags.
- Heap/GC configuration.
- Container quota/thermal.
- Data size/distribution.
- Benchmark order, warm-up và noise.

Ghi môi trường, chạy lại đủ lần, so uncertainty; không chọn một run thuận lợi nhất làm bằng chứng duy nhất.

### 25.5. Chậm hơn nhưng vẫn có thể đáng chọn

RowStore có thể được chọn dù scan chậm hơn chút ít vì:

- Dễ maintain/review.
- Full snapshot được dùng thường xuyên.
- Lower operational complexity.
- Ít code/index invariants cần giữ.
- Workload hiện tại không bị giới hạn CPU scan.

Một lựa chọn thiết kế có trách nhiệm cần cân bằng **correctness, runtime cost, maintenance cost, khả năng test và kỳ vọng thay đổi workload**.

## 26. Mẫu báo cáo cuối bài: tính đúng đắn và đánh đổi

Phần này là **khung báo cáo có thể sao chép** vào báo cáo của người học. Những giá trị expected của fixture là **kết quả tính tay**, còn kết quả PASS và số đo performance phải điền **sau khi thật sự chạy test/benchmark**.

### 26.1. Executive summary

```text
Project:                  Cold Sensor Batch Processing
Scope:                    Single-JVM in-memory lab
Compared approaches:      RowStore (AoS), ColumnStore (SoA)
Business metric:          threshold exceedance, enabled only
Correctness status:       <PASS/FAIL/NOT RUN>
Target workload:          <N, scans/s, lookups/s, batches/s>
Preferred design:         <Row/Column/hybrid/undecided>
Reason:                   <measured facts + complexity>
Unverified assumptions:   <list>
Rollback plan:            <how to return to baseline>
```

Đừng điền “PASS” chỉ vì mã tham khảo có vẻ chính xác; hãy lưu log chạy và dấu kiểm phù hợp.

### 26.2. Phạm vi và giả định

Ghi các giả định quan trọng:

1. Cảm biến có ID dương duy nhất, thứ tự đầu vào được giữ ở snapshot.
2. Nhiệt độ và ngưỡng là integer `deciC`, miền [−400,1250].
3. Enabled=false không góp vào aggregate nhưng reading vẫn được lưu.
4. Alert chỉ khi `temp > limit`.
5. Batch là tập các readings khác ID, áp toàn bộ hoặc không có gì.
6. Empty batch không tăng version; nonempty success tăng version một lần.
7. Store chỉ nằm trong một JVM, không bền vững.
8. Không thay sensor membership/limit/enabled sau construction.
9. Nguồn dữ liệu và điều kiện concurrency dùng trong benchmark.
10. Những tính năng chưa kiểm thử: DB, serialization, permissions, network, ECS structural changes, SIMD.

**Giả định là một phần của kết quả**, không phải chi tiết phụ để bỏ qua.

### 26.3. Định nghĩa “đúng”

Viết ít nhất:

\[
\mathrm{Rows}(v)=\mathrm{Columns}(v)
\]

theo các observation của contract:

- Snapshot version.
- List sensors theo thứ tự input.
- Mọi trường của Sensor theo ID.
- Metrics từ cùng version.
- Kết quả get(hit/miss).
- Lỗi và state-after-error.

Không cần byte-for-byte memory layout giống nhau — đó chính là điều đang muốn thay đổi.

### 26.4. Bảng golden results

| Trạng thái | total | enabled | alerts | sumEnabledTempDeciC | Version |
|---|---:|---:|---:|---:|---:|
| Ban đầu — tính tay | 4 | 3 | 1 | 850 | 0 |
| Sau batch A — tính tay | 4 | 3 | 3 | 931 | 1 |
| Sau batch B lỗi — phải không đổi | 4 | 3 | 3 | 931 | 1 |

Phần **thực chạy** nên thêm cột:

```text
RowStore actual:          <điền sau test>
ColumnStore actual:       <điền sau test>
Status:                   <PASS/FAIL/NOT RUN>
Evidence:                 <command output / CI artifact>
```

### 26.5. Ma trận kiểm thử đã thực thi

| Kiểm thử | RowStore | ColumnStore | Evidence |
|---|---|---|---|
| Initial golden | Chưa chạy | Chưa chạy | ... |
| Batch A golden | Chưa chạy | Chưa chạy | ... |
| Duplicate ID in init | Chưa chạy | Chưa chạy | ... |
| Duplicate reading IDs | Chưa chạy | Chưa chạy | ... |
| Unknown ID late batch | Chưa chạy | Chưa chạy | ... |
| Invalid temperature | Chưa chạy | Chưa chạy | ... |
| Empty batch & version | Chưa chạy | Chưa chạy | ... |
| Old snapshot unchanged | Chưa chạy | Chưa chạy | ... |
| Negative/stale version | Chưa chạy | Chưa chạy | ... |
| Equality threshold | Chưa chạy | Chưa chạy | ... |
| Disabled update | Chưa chạy | Chưa chạy | ... |
| N=0/N=1 | Chưa chạy | Chưa chạy | ... |
| Seeded differential | Chưa chạy | Chưa chạy | ... |
| Two-writer CAS | Chưa chạy | Chưa chạy | ... |

Sau khi chạy, thay các ô bằng PASS/FAIL và ghi seed/command/environment. Nếu còn FAIL thì **không kết luận layout mới “đã giữ đúng hành vi”**.

### 26.6. Kết quả performance (chỉ điền số đã đo)

```text
Workload ID:  <scan-heavy / lookup-heavy / mixed>
N:            <value>
Seed:         <value>
JDK & flags:  <value>
Hardware:     <value>

Operation       Row         Column      Unit    Samples
build           <...>       <...>       ms      <...>
metrics         <...>       <...>       ns/op   <...>
get-hit         <...>       <...>       ns/op   <...>
snapshot        <...>       <...>       ms/op   <...>
batch-update    <...>       <...>       ms/op   <...>
alloc           <...>       <...>       B/op    <...>
p99 API         <...>       <...>       ms      <...>

Variance/uncertainty:  <method and results>
Profiler findings:     <CPU, GC, cache, lock>
Observed regressions:  <if any>
```

### 26.7. Bảng đánh đổi thiết kế

Mẫu nhận định cần **bằng chứng**:

| Tiêu chí | RowStore | ColumnStore | Kết luận sau đo |
|---|---|---|---|
| Code dễ review | Ít mapping/arrays | Nhiều invariants về slot | Nêu nhận định có ví dụ |
| Memory locality scan | Nhiều object references | Cột primitives liên tiếp | Đo, không suy tốc độ |
| Sparse get | Trả Sensor lưu sẵn | Map lookup + materialize Sensor | Đo hit/miss |
| Full snapshot | Có records sẵn | Tạo list records | Đo allocation |
| Batch update | Copy list + records đổi | Clone temps array | Đo theo batch size |
| Snapshot lifetime | Immutable list | Private arrays + state ref | Test |
| Concurrent commits | CAS một reference | CAS một reference | Test conflict |
| Structural create/delete | Chưa hỗ trợ | Chưa hỗ trợ | Scope limitation |
| SIMD pathway | Có thể cần transform | Primitive columns gần pattern | Chỉ thử nếu có nhu cầu |
| GC/RSS | Có object records | Có candidate/DTO objects | Profile |
| Maintenance | Cần giữ index cố định | Cần bảo vệ ownership cột | Review complexity |

### 26.8. Lập luận chọn phương án

Một kết luận mẫu **chưa gắn với số liệu đo**:

> Với workload scan-heavy và ít full snapshots, ColumnStore là ứng viên cần đánh giá tiếp vì đường metrics duyệt các primitive arrays liên tục. Tuy nhiên, vì batch cập nhật dùng clone toàn mảng và snapshot() tạo records mới, chúng tôi chỉ chọn ColumnStore nếu benchmark đầy đủ và tests chứng minh cải thiện đủ lớn so với chi phí copy, GC và độ phức tạp. Nếu workload chủ yếu trả danh sách Sensor theo ID hoặc snapshot, RowStore có thể phù hợp hơn.

Khi có số đo thực, thay các cụm “ứng viên”, “có thể” bằng **kết luận đúng trong phạm vi đã thử**, ví dụ:

```text
For N=..., workload mix=..., JDK=...:
- metrics CPU: ...
- batch update p95: ...
- snapshot allocation: ...
- end-to-end p99: ...
- correctness test cases: ... PASS / ... FAIL
- practical choice: ...
- limitations: ...
```

Không khái quát từ một máy, một seed và một query thành “SoA luôn tốt hơn AoS”.

### 26.9. Các giới hạn phải thành thật

Tối thiểu nêu:

- Demo không dùng database hay external messaging.
- CAS trong một JVM không bảo đảm multi-process consistency.
- Phương pháp đo thăm dò không có tính chính xác thống kê như JMH.
- Các input chỉ là synthetic nếu chưa lấy mẫu dữ liệu thật.
- Chưa đo các tính năng chưa triển khai (ECS/SIMD/serialization).
- Khả năng GC, JIT, CPU affinity/quota thay đổi kết quả.
- Ownership arrays dựa trên private encapsulation và kỷ luật không mutate sau publish.
- Không có durability hoặc historical snapshot persistence.

### 26.10. Next steps

Chia thành:

- **Cần làm để bảo đảm đúng:** tests còn thiếu, lỗi cần sửa.
- **Cần đo trước quyết định:** p99/API workload, build/snapshot allocation, contention.
- **Có thể tối ưu khi chứng cứ đủ:** chunked COW, batch size, columnar output, cache.
- **Chỉ làm khi yêu cầu sản phẩm cần:** ECS membership, SIMD, distributed read model, event dedupe.

## 27. Rubric tự chấm bài capstone

Rubric dưới đây giúp người học/giảng viên review có bằng chứng. Tổng **100 điểm**:

| Tiêu chí | Trọng số | Đạt yêu cầu khi |
|---|---:|---|
| **Hợp đồng và golden fixtures** | 20 | Schema, units, filter, overflow, version/ordering rõ; expected độc lập |
| **Hai implementations tương đương** | 20 | Row/Column có same public semantics, không lộ mutable state |
| **Correctness và failure tests** | 20 | Golden/differential/edge/atomicity/snapshot/concurrency có bằng chứng |
| **Đo hiệu năng có phương pháp** | 15 | Cùng workload, warm-up/forks, data/units/conditions rõ; không bịa số |
| **Phân tích trade-offs** | 15 | Nêu chi phí scan/get/update/snapshot/build/memory/GC và complexity |
| **Báo cáo tái hiện được** | 10 | JDK, seed, commands, results, limits, failures và lựa chọn rõ |
| **Tổng** | **100** | |

### 27.1. Điều kiện bắt buộc trước khi gọi là hoàn thành

Dù điểm số cao, một bài chưa đạt phần **tính đúng** nếu:

- Golden expected bị lấy từ chính optimized code.
- Hai implementations trả kết quả khác nhau mà không được phân tích.
- Batch có thể partial commit sau failure nhưng báo cáo vẫn gọi atomic.
- Một số code chỉ có dự kiến PASS mà không có kết quả chạy thực.
- So sánh performance giữa hai thao tác khác nhau.
- Mất ID, sai ngưỡng, bỏ disabled filter hoặc tràn số.

### 27.2. Phân biệt ba cấp tuyên bố

**Đã xây được:** code tồn tại và hợp đồng được mô tả.

**Đã kiểm thử trong môi trường X:** có log/seed/JDK và các assertions PASS trong tập input đã nêu.

**Đã chứng minh phù hợp production:** cần evidence workload thật, SLO, failure behavior, security, durability, rollout/rollback và vận hành — **không tự suy từ capstone in-memory**.

### 27.3. Phân tích một FAIL có thể được đánh giá tốt

Nếu bạn tìm ra ColumnStore bỏ qua tail ở N=17, báo cáo:

- Input N=17 và seed.
- Expected vs actual và ID sai.
- Dòng code/lỗi loop bound.
- Sửa bug và regression test.
- Test lại N=0,1,7,8,9,15,16,17...
- Tác động tới kết luận benchmark trước/sau.

Điều đó thể hiện năng lực chẩn đoán tốt hơn che FAIL hoặc điều chỉnh expected cho khớp sai số.

## 28. Những lỗi dễ mắc trong chính bài capstone này

| Lỗi | Vì sao nghiêm trọng | Cách phát hiện hoặc khắc phục |
|---|---|---|
| Dùng độ C float thay deciC integer ngầm | Sai unit/rounding | Typed units và golden |
| Đổi `>` thành `>=` | Cảnh báo sai ở ngưỡng | Temp=limit test |
| Quên lọc enabled | Sai alerts/sum | Disabled fixture |
| Coi ID là index trực tiếp | ID thưa/reordered sai | ID=41,7,99,12 |
| Không check ID trùng ban đầu | Mapping ghi đè | Duplicate fixture |
| Reading ID trùng last-wins | Khác contract batch | Duplicate batch test |
| Ghi candidates trực tiếp vào state | Snapshot cũ thay đổi | Lifetime test |
| Cập nhật từng cột với nhiều volatiles | Reader thấy data/version trộn | Atomic State ref |
| Version tăng trước khi validate | Lỗi nhưng version đổi | State-after-error |
| Retry batch stale tự ghi đè | Lost update | CAS conflict test |
| So hai Store bằng checksum đơn | Hoán vị ID có thể không bị thấy | Full snapshot/lookup |
| Sinh expected bằng RowStore | Hai Store cùng sai vẫn PASS | Manual golden |
| Chạy benchmark khi tests fail | Nhanh vì làm sai việc | Correctness gate |
| Đo chỉ scan rồi tuyên bố toàn hệ nhanh | Bỏ snapshot/update/build | Ma trận operations |
| Tính conversion cost cho một bên nhưng không bên kia | Không công bằng | Cùng boundary input |
| Đọc 2 versions khi so metrics/snapshot | Mismatch do race | Giữ một Snapshot |
| Làm `List.copyOf` rồi bảo mảng deep immutable | Alias mutable vẫn tồn tại | Ownership tests |
| Dùng `Thread.sleep` như barrier | Không bảo đảm ordering | Latch/join/atomic |
| Chạy một iteration và ghi “p99” | Không đủ phân phối | Nhiều request/iterations |
| Bỏ GC/materialization chi phí | Ẩn nguyên nhân p99 | Allocation/GC profiler |
| Dùng các con số ví dụ làm “kết quả” | Báo cáo sai sự thật | Chưa đo/giả định rõ |
| Tự thêm structural changes nhưng không sửa index | Stale slot/generation | ECS ID mapping tests |
| Thử SIMD chỉ N chia hết vector width | Bỏ tail | N=W±1 |
| Thử nhiều workers nhưng không chụp chung state | Metrics trộn versions | Same snapshot/barrier |
| Gọi một JVM CAS là distributed transaction | Overclaim correctness | Phạm vi guarantee rõ |
| Tối ưu khi DB wait là nút thắt | Không tác động critical path | Trace/CPU/GC analysis |
| Nâng tỷ lệ change traffic không có rollback | Regression khó phục hồi | Feature flag/canary |

### 28.1. Quy trình sửa khi một assertion sai

1. Dừng benchmark/kết luận hiệu năng.
2. Ghi lại minimal input và expected.
3. Xác minh expected theo hợp đồng hoặc tính tay.
4. Tái hiện lỗi trên RowStore và ColumnStore riêng.
5. Kiểm tra identity mapping, version, immutable alias và loop bounds.
6. Kiểm tra sai khác do dữ liệu input không cùng snapshot.
7. Sửa implementation, **không đổi spec chỉ để test xanh**.
8. Thêm regression test và chạy lại cả bộ.
9. Chỉ sau PASS mới đo lại performance nếu sửa lỗi ảnh hưởng hot path.

### 28.2. Phân biệt lỗi của thuật toán với lỗi của phép đo

Một chương trình có thể đúng nhưng benchmark không công bằng; hoặc benchmark đúng nhưng chương trình tính sai. Hai trục đánh giá độc lập:

```text
Correctness FAIL + Benchmark fast:
  Không chấp nhận.

Correctness PASS + Benchmark unreliable:
  Có thể dùng tính đúng, chưa có kết luận tốc độ.

Correctness PASS + Benchmark reliable:
  Có cơ sở lựa chọn trong phạm vi workload.

Correctness FAIL + Benchmark unreliable:
  Cần sửa cả hai trước khi kết luận.
```

## 29. Checklist cuối trước khi gửi báo cáo

### 29.1. Dữ liệu và API

- [ ] Có bảng schema/units/valid ranges.
- [ ] Đã định nghĩa ID uniqueness và ordering.
- [ ] Có công thức metrics và quy tắc `temp > limit`.
- [ ] Có quy tắc enabled=false và reading vào disabled Sensor.
- [ ] Đã chốt error policy, duplicate batch và empty batch.
- [ ] Đã định nghĩa version increments và stale conflict.
- [ ] Snapshot cũ được đảm bảo không mutate.
- [ ] Không lộ arrays/index mutable ra API.

### 29.2. Tính đúng

- [ ] Golden metrics (4,3,1,850) đã tính độc lập.
- [ ] Golden batch A (4,3,3,931) đã tính độc lập.
- [ ] Đã kiểm tra đầy đủ Sensor values theo ID/order.
- [ ] Test unknown ID ở cuối batch giữ nguyên state.
- [ ] Test duplicate IDs, invalid values và threshold equality.
- [ ] Test N=0, N=1 và versions.
- [ ] Test disabled update không góp vào metrics.
- [ ] Test old snapshot sau một/multiple commits.
- [ ] Differential tests cùng seed/trace trên hai implementations.
- [ ] Concurrency CAS conflict test có bằng chứng.
- [ ] Không khẳng định đã test phần chưa chạy/triển khai.

### 29.3. Đánh giá hiệu năng

- [ ] Workload mix được mô tả rõ.
- [ ] Input size, seed, enabled ratio và ID distribution được ghi.
- [ ] JDK/CPU/heap/GC/container quota được ghi.
- [ ] Warm-up, forks/repeats và measurement unit rõ.
- [ ] Output Row/Column bằng nhau trước benchmark.
- [ ] Đã xem build/index cost và snapshot materialization.
- [ ] Đã đo update batch với expected version hợp lệ.
- [ ] Có số đo allocation/GC/memory nếu kết luận về chúng.
- [ ] Không cộng p99 các stages để suy p99 API.
- [ ] Không thay “Chưa đo” bằng số tự suy đoán.
- [ ] Tuyên bố speedup đúng công thức và độ tin cậy.

### 29.4. Báo cáo và mở rộng

- [ ] Có bảng trade-off cho scan/get/update/snapshot/memory.
- [ ] Có lý do chọn Row, Column, hybrid hoặc chưa quyết định.
- [ ] Có limitations và case phản ví dụ.
- [ ] Có cách tái hiện failures/seed/version.
- [ ] Có kế hoạch rollback/revert khi đưa vào service.
- [ ] Nếu thêm ECS, ID/slot/generation và structural commit đúng.
- [ ] Nếu thêm SIMD, tails/masks/logicalCount được test.
- [ ] Nếu thêm parallelism, workers dùng một snapshot.
- [ ] Nếu thêm DB/queue, có idempotency/transaction design.
- [ ] Báo cáo không chứa dữ liệu nhạy cảm ngoài phạm vi được phép.

## 30. Bài tập nâng cao sau khi đã nộp capstone cơ sở

### Bài 1 — đo theo nhiều tỷ lệ enabled

Tạo ba dataset với enabled 0%, 50%, 100% (cùng N, seed khác nhau được ghi).

**Yêu cầu:** so Row/Column metrics, xác minh số count/sum và xem branch behavior có ảnh hưởng thời gian scan không.

**Gợi ý:** chỉ rút kết luận sau benchmark lặp lại; 0% enabled vẫn phải trả totalSensors đúng.

### Bài 2 — thay đổi lookup hit/miss ratio

Xây workloads lookup 0%, 50%, 100% hit, giữ số operations và key distribution.

**Yêu cầu:** phân tích index lookup, materialization và allocation/op. Có nên giữ `get` của ColumnStore trả record?

### Bài 3 — giữ 10 snapshots cũ

Gọi `applyBatch` 10 lần, sau mỗi lần giữ một `Snapshot` hoặc `RowState/ColumnVersion` theo API test cho phép.

**Yêu cầu:** xác minh snapshot lifetime và đo retained heap/GC với N lớn. Đừng can thiệp private fields production để đổi behavior, trừ instrumentation chỉ dùng cho test.

### Bài 4 — batch size vs version cost

Với 1.024 updates hợp lệ, so:

- 1.024 commits mỗi batch một reading.
- 16 commits, mỗi batch 64 readings.
- Một batch 1.024 readings.

**Yêu cầu:** ghi CPU, allocation, elapsed, p95 update, total commits; kiểm tra các kết quả có cùng final Sensor data (version có thể khác theo contract).

### Bài 5 — chunked copy-on-write

Thay `temperatures.clone()` bằng chunks kích thước C=128 hoặc 1024.

**Yêu cầu:** giữ top-level version publication, ID mapping, snapshot export và test các trường hợp chunk đầu/giữa/cuối; đo clone bytes và CPU.

### Bài 6 — full snapshot vs projected output

Thay API trả tất cả Sensor bằng API chỉ trả `id,temp,alert`.

**Yêu cầu:** đánh giá materialization cost, nhưng không loại bỏ authorization hoặc contract fields quan trọng ở boundary.

### Bài 7 — thêm SetEnabled command

Bổ sung command bật/tắt sensor. Input có thể chứa Reading và SetEnabled cùng ID.

**Yêu cầu:** định nghĩa rõ order/validation; metric phải đúng version; tests cho duplicate operation và partial commit.

### Bài 8 — swap-remove và handle generation

Thêm DeleteSensor/InsertSensor và tái sử dụng slot. Triển khai `(slot,generation)` handle nếu cần.

**Yêu cầu:** stale handle không được trỏ nhầm Sensor mới; snapshot theo domain ID và test index consistency.

### Bài 9 — lỗi một worker trong parallel metrics

Chia scan làm 4 chunks, tiêm lỗi trước khi worker 4 trả kết quả.

**Yêu cầu:** coordinator phải từ chối kết quả toàn batch nếu contract đòi một operation hoàn chỉnh; nêu cancellation/barrier policy.

### Bài 10 — vector tail W=8

Tạo N=7,8,9,15,16,17,37 với một sensor ở phần tử cuối enabled và vượt ngưỡng.

**Yêu cầu:** chứng minh không mất lane cuối, không tính padding và không thay exact metrics.

### Bài 11 — sai biệt giữa CPU và wall

Một workload metrics CPU-bound và một workload nhận readings qua HTTP có chờ network.

**Yêu cầu:** đo CPU time/elapsed hoặc trace, giải thích tại sao tối ưu loop có thể ít thay đổi HTTP p99 khi network chiếm phần lớn.

### Bài 12 — báo cáo phản biện

Viết hai đoạn lập luận trái chiều:

- “Nên chọn ColumnStore cho scan-heavy workload.”
- “Nên giữ RowStore cho snapshot-heavy workload.”

**Yêu cầu:** mỗi đoạn phải có điều kiện, chứng cứ cần đo, rủi ro tính đúng và một case khiến lựa chọn đảo chiều.

## 31. Sơ đồ quyết định: dùng kết quả bài thực hành thế nào?

```mermaid
flowchart TD
    A["Golden & differential tests"] --> B{"Correctness PASS?"}
    B -->|Không| C["Sửa bugs; giữ reference/golden"]
    B -->|Có| D["Đo profile và workload mix"]
    D --> E{"Hot path chính?"}
    E -->|Sequential scans| F["Đánh giá SoA / chunk / SIMD"]
    E -->|Sparse lookups| G["Đánh giá indexes / access patterns"]
    E -->|Snapshot/export| H["Đánh giá AoS / projected output"]
    E -->|Update/commit| I["Đánh giá batching / COW / ownership"]
    E -->|I/O/queue/GC| J["Chẩn đoán dependency / pipeline"]
    F --> K["Đo full workload và trade-offs"]
    G --> K
    H --> K
    I --> K
    J --> K
    K --> L{"Đáp ứng SLO, memory và maintainability?"}
    L -->|Không| M["Giữ baseline hoặc thiết kế lại rồi đo"]
    L -->|Có| N["Chọn phương án và ghi limits/rollback"]
```

### 31.1. Không tối ưu vì một tên công nghệ

- **SoA** có lợi tiềm năng cho scans; có chi phí lookup/DTO materialization và giữ các cột nhất quán.
- **AoS** giữ biểu diễn gần domain; có thể thuận tiện cho đọc nguyên record/snapshot.
- **ECS** giúp tổ chức systems/components; thêm chi phí structural changes, mapping và scheduler.
- **SIMD** có thể tăng throughput trên kernels thích hợp; tăng yêu cầu tail/mask/numeric correctness.
- **Batching** amortize overhead; có thể tăng latency chờ gom, error scope và peak memory.
- **Concurrency** có thể tăng throughput; làm phức tạp ownership, races và commit conflicts.
- **Immutability/snapshots** đơn giản hóa suy luận và rollback; có thể tiêu tốn bộ nhớ nếu clone quá nhiều.

Chọn theo **access pattern, độ phức tạp, tính đúng, chi phí bảo trì và dữ liệu đo được**.

### 31.2. Không có kết quả đo cũng phải có quyết định đúng mức

Nếu không có quyền dùng profiler/bench server, vẫn có thể nộp:

- Reference code giữ hợp đồng.
- Một SoA candidate đúng trong những test cases đã chạy.
- Golden/boundary/differential evidence.
- Bảng trade-off có reasoning theo cấu trúc dữ liệu.
- Bảng measurements ghi **“Chưa đo”**.
- Kế hoạch đo trong môi trường thích hợp.
- Quyết định **“chưa đủ bằng chứng để triển khai tối ưu”**.

Đó là kết luận có trách nhiệm miễn là không báo cáo sai sự thật.

## 32. Tổng kết bài thực hành

Bài capstone dẫn bạn qua một chu trình:

1. **Hiểu bài toán và đặc tả dữ liệu:** Sensor ID, nhiệt độ `deciC`, enabled, giới hạn nhiệt độ và quy tắc cảnh báo.
2. **Viết golden expected độc lập:** metrics trước/sau batch, snapshot theo ID và điều kiện ngưỡng.
3. **Triển khai bản tham chiếu AoS:** rõ nghĩa, có version và cập nhật theo candidate.
4. **Triển khai bản SoA:** cột primitive, ID index, copy-on-write temperatures và một điểm CAS commit.
5. **Chứng minh tương đương trong phạm vi test:** golden, differential, invalid batches, snapshot lifetime, no-op và conflict.
6. **Thiết kế workload đo công bằng:** scan/get/update/snapshot/build, dữ liệu/seed/versions và warm-up.
7. **Đối chiếu đánh đổi:** CPU, allocation/GC, memory, locality, concurrency, khả năng bảo trì và chi phí chuyển đổi.
8. **Phản biện kết quả:** nếu lợi ích đo không vượt noise, hoặc tính đúng chưa được chứng minh, không vội thay thiết kế.
9. **Viết báo cáo có bằng chứng:** thông số, command, PASS/FAIL, measurement thực, điều kiện kết luận và hạn chế.
10. **Mở rộng khi cần:** ECS structural updates, chunked COW, SIMD, parallelism, storage/CDC với cơ chế consistency tương xứng.

**Điều cần ghi nhớ:** lập trình định hướng dữ liệu không phải “thay mọi class bằng array” và cũng không phải “dùng kỹ thuật thấp cấp để lấy benchmark nhanh nhất”. Mục tiêu là đặt **hợp đồng dữ liệu và phép biến đổi rõ nghĩa** ở trung tâm, giảm mutation khó kiểm soát, rồi lựa chọn cách bố trí/truy cập **theo workload đã đo**.

Một bài toán tổng hợp thực sự hoàn thiện không chỉ có code chạy. Nó có thể trả lời:

- **Đúng theo định nghĩa nào?**
- **Đã kiểm tra những trường hợp nào, bằng chứng ở đâu?**
- **Vẫn có thể sai ở những ranh giới nào?**
- **Phương án tối ưu đã giúp thao tác gì, với chi phí gì?**
- **Khi nào nên giữ bản đơn giản hơn?**
- **Nếu triển khai vào hệ thống thật, cách phát hiện regression và rollback ra sao?**

Khi báo cáo trả lời được các câu hỏi này bằng **expected độc lập, kết quả thực thi và dữ liệu đo có thể tái hiện**, bạn đã hoàn thiện bài thực hành theo tinh thần **DATA_ORIENTED_PROGRAMMING**: **tính đúng đắn là điều kiện bắt buộc, hiệu năng là giả thuyết phải kiểm chứng, và mỗi sự đánh đổi đều được nói rõ**.
