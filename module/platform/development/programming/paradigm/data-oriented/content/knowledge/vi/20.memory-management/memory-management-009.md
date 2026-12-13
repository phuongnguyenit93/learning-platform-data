# Object pool: chi phí quản lý, trạng thái cũ và nguy cơ giữ bộ nhớ

Trong chương **Quản lý bộ nhớ** của **Data-Oriented Programming (DOP)**, tối ưu không đơn thuần là “tạo càng ít object càng tốt”. Điều quan trọng hơn là hiểu **dữ liệu có vòng đời thế nào, ai sở hữu vùng nhớ và có thật sự cần giữ lại để tái sử dụng hay không**. Một kỹ thuật thường xuất hiện trong game engine, dịch vụ Java, xử lý gói tin và hệ thống batch là **object pool**: giữ những đối tượng đã dùng xong để cấp lại cho công việc tiếp theo.

Giả sử một chương trình xử lý hàng nghìn batch mỗi giây. Mỗi batch cần một mảng tạm 64 KiB để tính toán, rồi bỏ đi. Thay vì cấp mới mọi lần, lập trình viên tạo một pool gồm các mảng có thể mượn và trả. Điều này **có thể** giảm số lần cấp phát hoặc áp lực lên garbage collector (GC). Nhưng nếu pool giữ 10.000 mảng dù chỉ cần vài mảng đồng thời, phần bộ nhớ nhàn rỗi có thể rất lớn. Nếu một mảng hoặc object được trả mà vẫn mang dữ liệu cũ, request tiếp theo có thể nhận trạng thái không hợp lệ, thậm chí dữ liệu thuộc request khác.

Vì vậy, object pool không chỉ là mẹo về tốc độ. Đó là một **cơ chế quản lý vòng đời và quyền sở hữu**, kèm những nghĩa vụ: khởi tạo, reset, kiểm soát tham chiếu, giới hạn dung lượng, xử lý lỗi và đo lợi ích thực tế.

**Mục tiêu bài học:** hiểu khi nào pooling đáng dùng; phân tích chi phí tạo/thu hồi, giữ bộ nhớ và đồng bộ; nhận diện lỗi trạng thái cũ, trả hai lần, dùng sau khi trả, aliasing và rò tham chiếu; thiết kế một pool Java có lease và giới hạn tài nguyên; liên hệ pooling với JVM GC, `ByteBuffer`, ECS/SoA và xử lý theo lô; xây phép đo có thể kiểm chứng thay vì dựa vào khẩu hiệu “reuse luôn nhanh”.

## 1. Object pool là gì? Phạm vi của kỹ thuật

**Object pool** duy trì một tập đối tượng hoặc vùng lưu trữ có thể tái sử dụng. Thay vì luôn tạo đối tượng mới, caller **mượn** (*borrow/acquire*), sử dụng trong một khoảng thời gian xác định, rồi **trả** (*release/return*) về pool.

```text
            Acquire
Idle pool -------------> Object đang được sử dụng
    ^                           |
    |                           | Release + reset
    +---------------------------+

Nếu idle pool đầy:
  Release → bỏ tham chiếu và để GC/allocator thu hồi

Nếu idle pool trống:
  Acquire → tạo thêm đối tượng, chờ hoặc báo hết tài nguyên
             tùy hợp đồng từng pool
```

Hai loại dễ bị nhầm:

| Loại | Mục tiêu | Ví dụ |
|---|---|---|
| **Pool của đối tượng/mảng tái sử dụng** | Giảm chi phí khởi tạo hay cấp phát trong một workload | `double[]`, buffer byte, object scratch dùng tạm |
| **Pool của tài nguyên hữu hạn** | Giới hạn và chia sẻ tài nguyên thiết lập tốn kém | Kết nối database, thread, phiên làm việc tới dịch vụ |

Pool kết nối database thường cần quản lý kết nối hỏng, timeout, transaction và giới hạn số kết nối đồng thời. Pool mảng số lại chủ yếu quan tâm capacity, reset và quyền giữ tham chiếu. **Không áp dụng máy móc cùng một chiến lược** cho hai loại.

Trong DOP, có thể xem pool là một **thành phần hạ tầng nằm sau hợp đồng rõ**: hàm xử lý vẫn nhận dữ liệu cần thiết và trả kết quả tường minh; chi tiết object được tái sử dụng hay cấp mới không nên lan ra toàn bộ logic nghiệp vụ.

## 2. Lợi ích tiềm năng và ba chi phí bị bỏ quên

Pooling thường được đề xuất vì muốn:

- giảm số lần tạo một cấu trúc lớn hoặc tốn tài nguyên;
- hạn chế cấp phát/thu hồi lặp lại trên đường xử lý nóng;
- tái sử dụng một vùng nhớ có bố cục hoặc capacity đã chuẩn bị sẵn;
- chủ động giới hạn lượng tài nguyên đang được sử dụng;
- giảm biến thiên độ trễ khi một số kiểu cấp phát có chi phí đáng kể.

Nhưng cần tính ít nhất **ba nhóm chi phí**:

1. **Chi phí quản lý:** tra pool, cập nhật free list/queue, tạo lease/handle, lock/atomic, kiểm tra owner, thống kê và xử lý lỗi.
2. **Chi phí làm sạch/trạng thái:** xóa hoặc đặt lại mọi trường, loại tham chiếu cũ, khôi phục cursor, kiểm tra invariant và xử lý dữ liệu nhạy cảm.
3. **Chi phí giữ bộ nhớ:** object nằm trong pool vẫn **reachable**, nên GC không thể giải phóng như object không còn tham chiếu; capacity lớn có thể bị giữ lâu hơn nhu cầu thực tế.

| Tình huống | Pool có thể giúp | Pool có thể gây hại |
|---|---|---|
| Cấp nhiều vùng scratch lớn, cùng kích thước | Giảm cấp phát nếu reuse hiệu quả | Reset toàn bộ mảng và giữ idle memory lớn |
| Object nhỏ, sống rất ngắn trên JVM | Không chắc cần pool | GC cấp phát nhanh; overhead pool có thể lớn hơn |
| Tải đột biến rồi giảm về gần 0 | Giảm cấp phát lúc tải tăng trở lại | Pool giữ memory high-water trong thời gian nhàn rỗi |
| Nhiều thread dùng một pool chung | Có cơ hội chia sẻ tài nguyên ít sử dụng | Contention, lock convoy, false sharing metadata |
| Tài nguyên hữu hạn như DB connection | Giới hạn số connection và chi phí thiết lập | Leak lease hoặc transaction chưa reset có thể gây sự cố |

**Đây là giả thuyết hiệu năng, chưa phải kết luận đo được.** Pool phải được so sánh với cách cấp phát thông thường trong đúng môi trường và đúng hợp đồng công việc.

## 3. Đặc biệt trên JVM: tạo object ngắn hạn không mặc nhiên chậm

Trên các JVM hiện đại, việc tạo object nhỏ có thể rất nhanh, đặc biệt khi bộ cấp phát sử dụng cơ chế **thread-local allocation buffer (TLAB)** hoặc các tối ưu tương đương. Một số object có thể được compiler tối ưu bằng **escape analysis/scalar replacement** nếu chúng không cần tồn tại như một đối tượng heap quan sát được. Các garbage collector theo thế hệ cũng thường tối ưu cho nhiều object sống ngắn.

Vì vậy, không thể suy luận:

> “Tôi thấy `new` trong vòng lặp, vậy chắc chắn cần object pool.”

Thay vào đó hãy xác định:

- Tỷ lệ cấp phát thực tế là bao nhiêu byte/giây?
- Có bao nhiêu thời gian CPU dành cho allocation hoặc GC?
- Các object tạm có sống sót qua nhiều chu kỳ GC không?
- Áp lực ở Java heap, direct/off-heap memory, hay tài nguyên ngoài JVM?
- Compiler có loại bỏ việc cấp phát trong phiên bản đơn giản không?
- Giảm allocation có thật sự cải thiện **thời gian tác vụ, throughput hoặc p95/p99**?

Một pool có thể làm đối tượng **sống lâu hơn**, bị giữ trong cấu trúc quản lý và phải được quét như dữ liệu còn reachable. Về mặt CPU, việc mượn/trả pool có thể tốn hơn cấp mới một object nhỏ. Với workload lớn dùng buffer có lifecycle đặc biệt, kết quả có thể ngược lại. **Không có một quy tắc chung cho mọi JDK, GC, kích thước và kiểu đối tượng.**

### Nhìn đúng chỉ số

| Dữ liệu profiler | Diễn giải cần thử | Không nên kết luận ngay |
|---|---|---|
| Allocation rate cao | Kiểm tra object nào được cấp và có cần tồn tại | Allocation cao đồng nghĩa GC chậm |
| GC pause cao | Xem live set, collector, cấu hình, kích thước heap | Pool luôn giảm pause |
| Heap usage cao sau peak | Có thể có retention từ pool, cache, thread-local | Đó chắc chắn là memory leak không thu hồi được |
| Direct memory tăng | Xem `ByteBuffer.allocateDirect`, pool và lifetime | Java heap là toàn bộ memory footprint |
| Throughput giảm khi tăng thread | Có thể contention ở pool hoặc băng thông bộ nhớ | Thêm thread sẽ sửa được |

## 4. Khi nào nên cân nhắc pooling?

Một số dấu hiệu có cơ sở:

1. Đường nóng đã được đo và **chi phí khởi tạo/cấp phát** thực sự đáng kể.
2. Đối tượng có quá trình chuẩn bị tốn kém nhưng nhiều phần có thể được dùng lại **mà vẫn giữ đúng hợp đồng**.
3. Kích thước và kiểu tài nguyên khá ổn định, dễ chia thành một số **size class**.
4. Có ranh giới sử dụng rõ: một batch, một request, một tick hoặc một pha có thể trả tài nguyên đúng lúc.
5. Có thể reset an toàn mà **không đắt hơn cấp mới**.
6. Có cách giới hạn memory/idle capacity và giám sát tỷ lệ reuse.

Không nên vội dùng pool khi:

- object nhỏ, constructor đơn giản và chỉ sống trong một hàm;
- biến thể dùng pool làm API phức tạp hơn nhưng số đo không đổi;
- object mang nhiều trạng thái biến đổi, có khó khăn trong việc reset;
- nhiều consumer giữ tham chiếu qua async callback khó theo dõi;
- tải có peak rất lớn nhưng phần lớn thời gian hệ thống nhàn rỗi;
- dữ liệu có yêu cầu cách ly cao mà reuse tạo thêm nguy cơ lộ trạng thái;
- công việc chủ yếu chờ I/O, database hoặc mạng.

Một thiết kế DOP tốt thường **đầu tiên** giảm cấp phát không cần thiết bằng thuật toán/biểu diễn dữ liệu phù hợp; chỉ khi còn nút thắt mới xem pool là tối ưu tiếp theo.

## 5. Mô hình chi phí: nhanh ở đâu, trả giá ở đâu?

Giả sử một batch cần tài nguyên tạm trong một khoảng thời gian ngắn:

\[
T_{\mathrm{new}} =
T_{\mathrm{allocate}} + T_{\mathrm{initialize}}
+ T_{\mathrm{work}} + T_{\mathrm{reclaim/amortized}}
\]

\[
T_{\mathrm{pool}} =
T_{\mathrm{borrow}} + T_{\mathrm{reset}}
+ T_{\mathrm{work}} + T_{\mathrm{return}}
+ T_{\mathrm{contention}}
\]

Đây chỉ là **mô hình định hướng**, không phải một phép cộng các thành phần luôn đo tách biệt. Trong thực tế, GC thường chạy bất đồng bộ hoặc xen kẽ; JIT có thể tối ưu allocation; reset có thể diễn ra ở lúc trả hoặc lúc mượn; pool cũng có thể vẫn phải cấp mới khi thiếu object.

Nếu bỏ qua phần công việc giống nhau:

\[
\Delta T \approx
(T_{\mathrm{allocate}}+T_{\mathrm{initialize}}
 +T_{\mathrm{reclaim}})
 -(T_{\mathrm{borrow}}+T_{\mathrm{reset}}
 +T_{\mathrm{return}}+T_{\mathrm{contention}})
\]

Pooling đáng giá về tốc độ khi **lợi ích thực tế dương và có ý nghĩa** sau khi xét toàn bộ chi phí. Nhưng một lợi ích CPU nhỏ có thể không đáng nếu pool giữ hàng trăm MiB bộ nhớ hoặc tăng độ phức tạp xử lý lỗi.

### Ví dụ số học minh họa, không phải benchmark

Giả sử một thao tác cần 1 ms để làm việc thực tế. Phần tạo object và dọn theo cách thông thường có tổng chi phí quy đổi 0,03 ms. Cách pooling tốn 0,01 ms cho mượn/trả, 0,04 ms cho reset và 0,02 ms do contention:

| Thành phần | Cấp mới | Dùng pool |
|---|---:|---:|
| Xử lý nghiệp vụ | 1,00 ms | 1,00 ms |
| Allocation/initialize/reclaim | 0,03 ms | — |
| Borrow/return | — | 0,01 ms |
| Reset | — | 0,04 ms |
| Contention | — | 0,02 ms |
| **Tổng mô hình** | **1,03 ms** | **1,07 ms** |

Trong ví dụ giả định này, pool **chậm hơn** dù đã giảm số lần cấp mới. Đây là lý do phải đo một **workload có kết quả tương đương** thay vì đo riêng số lượt `new`.

## 6. Vòng đời là một máy trạng thái

Thiết kế pool an toàn cần ít nhất ba trạng thái:

```text
    [NEW]
      |
      v
 [IDLE/CLEAN] --borrow--> [IN_USE/OWNED]
      ^                         |
      |                         | close / release
      |                         v
      +------ reset <------ [RETURNING]
                                  |
                         pool vượt hạn mức
                                  v
                              [DISCARDED]
```

```mermaid
flowchart LR
    N["Tạo mới"] --> I["Idle / đã reset"]
    I -->|"borrow"| U["Đang được một owner sử dụng"]
    U -->|"release"| R["Reset và thu hồi quyền truy cập"]
    R -->|"còn ngân sách idle"| I
    R -->|"pool đã đầy"| D["Loại khỏi pool, cho phép thu hồi"]
```

**Những bất biến nên viết thành hợp đồng:**

- Một tài nguyên **không được cấp cho hai owner đồng thời**.
- Tài nguyên chỉ được sử dụng sau `borrow` và trước `release`.
- Sau release, tham chiếu/handle cũ phải **không còn được dùng để sửa** tài nguyên mà owner mới nhận.
- Reset loại bỏ hoặc chuẩn hóa **mọi trạng thái thuộc về lần sử dụng cũ**.
- Return không được thêm cùng một tài nguyên vào idle pool hai lần.
- Pool phải có quy tắc rõ khi idle đầy, khi concurrent demand vượt mức và khi shutdown.
- Tài nguyên được tái sử dụng phải **đúng loại, đúng capacity và đúng hợp đồng** của request mới.

Phần lớn bug nguy hiểm xuất hiện vì một trong những bất biến ấy chỉ nằm trong suy nghĩ của lập trình viên, không được kiểm tra tại ranh giới API.

## 7. Trạng thái cũ: những gì phải được reset?

Ví dụ một object tái sử dụng có:

```java
final class WorkItem {
    long requestId;
    String tenantId;
    int validCount;
    boolean failed;
    Throwable lastError;
    byte[] payload;
    java.util.List<String> warnings = new java.util.ArrayList<>();
}
```

Nếu lần xử lý thứ nhất `failed=true`, lần thứ hai mượn object mà chỉ đặt lại `requestId`, trạng thái lỗi cũ có thể khiến yêu cầu mới bị xử lý sai. Nếu `payload` còn tham chiếu mảng lớn, pool có thể giữ bộ nhớ. Nếu `tenantId` hay `warnings` còn dữ liệu cũ, đó còn là vấn đề **cách ly dữ liệu giữa yêu cầu**.

| Nhóm trạng thái | Ví dụ | Cách xử lý khi trả |
|---|---|---|
| Scalar và cờ | `count`, `failed`, `offset` | Đặt giá trị chuẩn, không dựa vào giá trị cũ |
| Tham chiếu | `tenantId`, `lastError`, `payload` | Đặt `null` khi dữ liệu không thuộc lifetime của pool |
| Collection | `warnings`, `Map`, `List` | Xóa phần tử, cân nhắc capacity/backing storage |
| Cursor/buffer | `position`, `limit`, `mark` | Trả về trạng thái chuẩn theo hợp đồng |
| State bên ngoài | Transaction, đăng ký listener, timeout | Hủy/đóng/hoàn tất theo lifecycle riêng |
| Tài nguyên native | Direct buffer, file descriptor | Giải phóng hoặc đưa về pool có ngân sách |
| Bí mật và dữ liệu nhạy cảm | Token, thông tin xác thực, payload riêng | Tránh pooling nếu không chứng minh được cách xóa/cách ly an toàn |

### 7.1. Reset thiếu gây lỗi logic và lưu dữ liệu

```java
// Phản ví dụ: reset không đầy đủ, KHÔNG nên sử dụng.
static void unsafeReset(WorkItem w) {
    w.requestId = 0;
    w.validCount = 0;
    // Quên failed, lastError, tenantId, payload, warnings.
}
```

Nếu lần sau cùng object được giao cho request thuộc tenant khác, caller có thể quan sát hoặc gián tiếp gửi đi dữ liệu cũ. Kể cả không ai đọc trực tiếp các trường ấy, **các object được tham chiếu vẫn còn reachable** trong pool, khiến memory footprint cao hơn dự kiến.

### 7.2. Reset không phải lúc nào cũng là `clear()`

Đối với một `ArrayList`, `clear()` thường xóa tham chiếu phần tử hiện tại, nhưng **mảng backing và capacity có thể được giữ lại**. Đối với `StringBuilder`, `setLength(0)` không bảo đảm thu hẹp dung lượng backing. Đối với `ByteBuffer`, `clear()` **chỉ đặt lại cursor, không xóa byte**.

Vì vậy cần phân biệt:

1. **Reset logic:** giá trị mới quan sát được là giá trị mặc định đúng.
2. **Release references:** không giữ các object/graph chỉ thuộc request cũ.
3. **Shrink/retire:** không giữ capacity lớn vô thời hạn.
4. **Sanitization:** xử lý dữ liệu nhạy cảm theo threat model; không mặc định reset cursor là xóa an toàn.

## 8. Ví dụ phản chứng: pool đơn giản nhưng sai

Một implementation dễ viết:

```java
import java.util.ArrayDeque;

final class UnsafeRequestPool {
    private final ArrayDeque<WorkItem> free = new ArrayDeque<>();

    WorkItem borrow() {
        WorkItem item = free.pollFirst();
        return item != null ? item : new WorkItem();
    }

    void release(WorkItem item) {
        item.validCount = 0; // Bỏ quên nhiều trạng thái khác.
        free.addFirst(item); // Không kiểm tra đã trả trước đó.
    }
}
```

Đây là **phản ví dụ**, không phải mã nên đưa vào production. Ba lỗi riêng biệt:

1. **Stale state:** mọi field ngoài `validCount` còn nguyên.
2. **Double release:** cùng object có thể được thêm vào `free` hai lần, dẫn tới hai lần borrow tiếp theo trả **cùng một tham chiếu** cho hai caller.
3. **Unbounded retention:** pool giữ tất cả object được trả; nếu chứa buffer lớn, memory sau peak không giảm.

Ngoài ra, `ArrayDeque` không thread-safe; nếu nhiều worker cùng dùng pool này sẽ có thêm race và hỏng cấu trúc dữ liệu.

**Ví dụ về double release:**

```text
borrow A → caller 1 sử dụng
release A → free = [A]
release A lần nữa → free = [A, A] (hai phần tử cùng tham chiếu)

borrow → caller 2 nhận A
borrow → caller 3 cũng nhận A

Hai caller tưởng sở hữu độc quyền nhưng cùng sửa object A.
```

Đây là lỗi ở **hợp đồng vòng đời**, không phải lỗi mà một `synchronized` bao ngoài vài thao tác sẽ tự sửa.

## 9. Ví dụ Java 17: pool scratch có lease và giới hạn idle

Ta xây một pool **đơn luồng** dành cho mảng `double[]` kích thước cố định. Các quyết định cố ý:

- Pool chỉ giữ tối đa `maxIdle` slot **đang rảnh**; không giới hạn số lượt borrow đang hoạt động.
- Mỗi lần borrow tạo một đối tượng `Lease` nhỏ. Đây là **chi phí thật**, không được giấu khi benchmark.
- Caller không được lấy trực tiếp `double[]`; mọi thao tác đi qua lease có kiểm tra còn mở.
- Khi `close()`, lease vô hiệu, dữ liệu được reset và slot có thể quay lại pool.
- Pool **không thread-safe**; mỗi pool/lease phải nằm trong một owner thread hoặc được bảo vệ bởi lớp điều phối phù hợp.

### 9.1. Implementation hoàn chỉnh

```java
import java.util.ArrayDeque;
import java.util.Arrays;

public final class ScratchPool {
    private final int arrayLength;
    private final int maxIdle;
    private final ArrayDeque<Slot> idle = new ArrayDeque<>();
    private int inUse;
    private long created;

    public ScratchPool(int arrayLength, int maxIdle) {
        if (arrayLength <= 0 || maxIdle < 0) {
            throw new IllegalArgumentException("Invalid pool configuration");
        }
        this.arrayLength = arrayLength;
        this.maxIdle = maxIdle;
    }

    public Lease borrow() {
        Slot slot = idle.pollFirst();
        if (slot == null) {
            slot = new Slot(arrayLength);
            created++;
        }
        inUse++;
        return new Lease(this, slot);
    }

    private void recycle(Slot slot) {
        inUse--;
        if (idle.size() < maxIdle) {
            idle.addFirst(slot);
        }
        // Nếu idle đầy, không giữ tham chiếu tới slot này.
        // GC có thể thu hồi khi không còn tham chiếu khác.
    }

    public int idleCount() { return idle.size(); }
    public int inUseCount() { return inUse; }
    public long createdCount() { return created; }

    private static final class Slot {
        private final double[] data;

        private Slot(int length) {
            data = new double[length];
        }

        private void reset() {
            Arrays.fill(data, 0.0);
        }
    }

    public static final class Lease implements AutoCloseable {
        private ScratchPool owner;
        private Slot slot;

        private Lease(ScratchPool owner, Slot slot) {
            this.owner = owner;
            this.slot = slot;
        }

        private Slot requireOpen() {
            if (slot == null) {
                throw new IllegalStateException("Lease already closed");
            }
            return slot;
        }

        public int length() {
            return requireOpen().data.length;
        }

        public void set(int index, double value) {
            if (!Double.isFinite(value)) {
                throw new IllegalArgumentException("Non-finite value");
            }
            requireOpen().data[index] = value;
        }

        public double get(int index) {
            return requireOpen().data[index];
        }

        @Override
        public void close() {
            Slot returned = requireOpen(); // Double close → lỗi rõ.
            ScratchPool pool = owner;
            slot = null;  // Lease cũ không thể dùng nữa.
            owner = null; // Không giữ pool qua lease đã đóng.

            returned.reset();
            pool.recycle(returned);
        }
    }
}
```

Đoạn mã là **pool mẫu phục vụ học thuật**; đặc biệt, `inUse` và `created` là counter đơn luồng. Đừng dùng chung một `ScratchPool` giữa nhiều thread rồi cho rằng `AutoCloseable` làm nó an toàn. Muốn kiểm soát số borrower đồng thời, cần **một giới hạn live resources khác** với `maxIdle`, cùng chính sách chờ/từ chối và thu hồi.

### 9.2. Cách dùng: try-with-resources

```java
ScratchPool pool = new ScratchPool(4, 2);

try (ScratchPool.Lease scratch = pool.borrow()) {
    scratch.set(0, 12.5);
    scratch.set(1, 3.0);
    double sum = scratch.get(0) + scratch.get(1);
    System.out.println(sum); // 15.5.
} // close() được gọi khi rời scope kể cả có exception.

System.out.println(pool.inUseCount()); // 0.
System.out.println(pool.idleCount());  // 1.

try (ScratchPool.Lease reused = pool.borrow()) {
    System.out.println(reused.get(0)); // 0.0: đã reset.
}
```

**Vì sao không trả `double[]` trực tiếp?** Nếu caller giữ mảng sau khi trả pool, caller đó có thể sửa dữ liệu của owner tiếp theo. Bằng cách chỉ công bố accessor trên `Lease` và vô hiệu hóa lease sau `close`, ví dụ phát hiện use-after-release qua **API được cung cấp**. Java không ngăn một module có đặc quyền dùng reflection/unsafe để phá ranh giới; pool mẫu đặt mục tiêu đúng đắn trong các module tin cậy.

**Chú ý chi phí:** `Arrays.fill` chạy `O(arrayLength)` khi trả, dù lần dùng trước chỉ chạm vài phần tử. `Lease` vẫn được cấp phát mỗi lượt. Nếu các chi phí ấy lớn hơn tạo `new double[]`, pooling **không có lợi**. Một thiết kế khác có thể theo dõi vùng thực sự sử dụng hoặc dùng buffer chuyên biệt, nhưng càng tối ưu reset càng phải chứng minh không lộ giá trị cũ.

## 10. Kiểm thử vòng đời: reset, double release, use-after-return

Một số test tối thiểu có thể dùng Java thông thường mà không cần framework:

```java
static void require(boolean ok, String message) {
    if (!ok) throw new AssertionError(message);
}

ScratchPool pool = new ScratchPool(8, 1);
ScratchPool.Lease first = pool.borrow();
first.set(0, 77);
first.set(7, 99);
require(pool.inUseCount() == 1, "Phải có một lease đang dùng");
first.close();

require(pool.idleCount() == 1, "Slot phải được trả về");
require(pool.inUseCount() == 0, "Không còn borrower");

try (ScratchPool.Lease second = pool.borrow()) {
    require(second.get(0) == 0, "Không được lộ dữ liệu cũ");
    require(second.get(7) == 0, "Phải reset cả phần cuối");
}

boolean usedAfterRelease = false;
try {
    first.get(0);
} catch (IllegalStateException expected) {
    usedAfterRelease = true;
}
require(usedAfterRelease, "Lease cũ phải vô hiệu");

boolean doubleReleaseRejected = false;
try {
    first.close();
} catch (IllegalStateException expected) {
    doubleReleaseRejected = true;
}
require(doubleReleaseRejected, "Trả hai lần phải bị phát hiện");

ScratchPool bounded = new ScratchPool(8, 1);
ScratchPool.Lease a = bounded.borrow();
ScratchPool.Lease b = bounded.borrow();
a.close();
b.close();
require(bounded.idleCount() == 1, "Idle phải được giới hạn");
require(bounded.inUseCount() == 0, "Không còn borrower");
```

**Giới hạn:** test cho biết hợp đồng đúng ở vài trường hợp tuần tự. Nó chưa chứng minh an toàn đồng thời, không chứng minh không giữ memory trong mọi tình huống, và không đo được hiệu năng. Cần test stress, đo memory live set và trường hợp lỗi khi pool được triển khai trong sản phẩm.

### Quyết định về double close

Một API có thể chọn `close()` **idempotent** (gọi lần hai không làm gì) hoặc **fail-fast** (ném lỗi). Ví dụ này chọn fail-fast để phát hiện double release sớm. Điều bắt buộc không phải hình thức exception, mà là **không bao giờ đưa một slot vào idle pool hai lần**. Nếu hệ thống chấp nhận close lặp, trạng thái phải đảm bảo recycle chỉ diễn ra đúng một lần.

## 11. Stale reference và lỗi use-after-return

Một biến lưu tham chiếu tới đối tượng đã trả pool có thể tiếp tục tồn tại. Trên ngôn ngữ có GC, việc dùng nó **không nhất thiết gây crash như lỗi use-after-free native**, vì object vẫn còn sống trong pool. Nhưng lỗi ngữ nghĩa có thể nghiêm trọng hơn: hai request sửa **cùng một object**.

```text
Request A:
  lease A → slot S
  ghi dữ liệu A
  return S vào pool

Request B:
  lease B → cũng slot S
  ghi dữ liệu B

Nếu A còn giữ raw reference tới S:
  A ghi tiếp vào S → sửa dữ liệu của B
```

Những cách giảm rủi ro:

- **Không đưa raw mutable object ra khỏi ranh giới pool** nếu có thể.
- Cấp một **lease/handle có vòng đời**, kiểm tra trạng thái khi truy cập.
- Không giữ lease qua `await`, callback hay queue trừ khi ownership được chuyển rõ.
- Với tài nguyên chuyển giữa thread, dùng message để chuyển **quyền sở hữu**, không chỉ copy tham chiếu.
- Gắn token/generation cho slot/handle nếu pool cho phép tái sử dụng trong những lời gọi bất đồng bộ; vẫn phải có check ở điểm dùng.
- Thiết kế chức năng để **kết quả được sao chép hoặc tách khỏi scratch** trước khi trả pool.

**Token/generation không cứu được API đã lộ raw reference.** Nếu bên ngoài giữ trực tiếp `double[]` hoặc `ByteBuffer` có thể ghi, việc tăng generation trong bảng quản lý không tự chặn các phép ghi qua tham chiếu ấy. Đây là lý do cần thiết kế API và quyền sở hữu trước khi nghĩ tới tối ưu.

## 12. Nguy cơ giữ bộ nhớ: pool làm object sống lâu hơn

Trên JVM, một object trong hàng đợi idle pool vẫn reachable:

```text
Application root
      |
      v
   Pool instance
      |
      v
  idle deque / list
      |
      +-- Slot A → double[1_000_000]
      +-- Slot B → double[1_000_000]
      +-- Slot C → double[1_000_000]

Ba mảng còn có thể truy cập từ pool → GC không thu hồi.
```

Nếu mỗi mảng có một triệu `double`:

\[
1\,000\,000 \times 8 = 8\,000\,000\;\text{byte}
\]

Khoảng **7,63 MiB mỗi mảng** (chưa tính header, alignment và metadata). Pool giữ 100 mảng sẽ giữ khoảng **763 MiB dữ liệu số thô** dù tất cả borrower đã kết thúc.

Một ví dụ khác: pool giữ 128 buffer có capacity 4 MiB mỗi buffer:

\[
128\times 4\;\mathrm{MiB}=512\;\mathrm{MiB}.
\]

**Đó là dung lượng được giữ lại, không phải “memory leak vĩnh viễn” theo nghĩa tuyệt đối**: nếu pool bỏ tham chiếu, GC/allocator có thể thu hồi theo chính sách runtime. Nhưng một pool không có giới hạn hoặc chính sách shrink có thể khiến memory footprint sau tải đỉnh không trở lại mức thấp mong muốn.

### Tại sao `clear()` không đủ?

| Cấu trúc | Reset logic | Dung lượng có thể vẫn giữ |
|---|---|---|
| `ArrayList` | `clear()` | Backing array lớn, dù các phần tử đã bị xóa |
| `StringBuilder` | `setLength(0)` | Capacity đã tăng trước đó |
| `HashMap` | `clear()` | Internal table có thể vẫn lớn |
| `ByteBuffer` | `clear()` | Toàn bộ backing heap/direct memory |
| Mảng `double[]` | `Arrays.fill` | Bản thân mảng vẫn có chiều dài cũ |
| `ThreadLocal<Buffer>` | `remove()` hoặc đổi value | Nếu không remove, thread pool lâu sống có thể giữ buffer |

Khi pool dùng buffer lớn, nên có **ngân sách byte**, chính sách kích thước và cơ chế bỏ các entry không còn phù hợp, thay vì chỉ đếm “bao nhiêu object đang idle”.

## 13. Tách số lượng đang sử dụng, đang rảnh và tổng dung lượng

Ba con số phải được phân biệt:

- **In-use:** tài nguyên đang có owner mượn; không được thu hồi tùy tiện.
- **Idle:** tài nguyên đã trả, đang nằm trong pool và có thể được mượn lại.
- **Total allocated/live:** có thể bao gồm cả in-use và idle, cùng các buffer hoặc tham chiếu còn tồn tại ở nơi khác.

Một pool đặt `maxIdle = 8` **không giới hạn** số tài nguyên được tạo khi 1.000 request đồng thời cùng gọi borrow. Trong `ScratchPool` ở mục 9, có thể có 1.000 lease đang dùng; khi chúng trả lại, chỉ tối đa 8 slot được giữ idle. Điều này giúp giảm retention khi tải hạ xuống, nhưng **không cung cấp backpressure ở thời điểm peak**.

| Hạn mức | Bảo vệ điều gì? | Không bảo đảm điều gì? |
|---|---|---|
| `maxIdleCount` | Số tài nguyên rảnh được giữ | Peak concurrent allocation |
| `maxIdleBytes` | Ngân sách bộ nhớ của pool idle | Bộ nhớ của borrower đang dùng |
| `maxActive` | Số tài nguyên đồng thời được cấp | Giới hạn tuyệt đối RAM nếu size thay đổi |
| `maxObjectSize` | Tránh giữ một object quá lớn | Tổng dung lượng của nhiều object |
| Timeout mượn | Không chờ tài nguyên vô hạn | Không loại bỏ lỗi caller quên trả |
| Idle eviction/shrink | Cho phép hạ footprint sau tải đỉnh | Không đảm bảo GC trả RAM ngay cho OS |

### Ngân sách theo byte

Với nhiều kích thước buffer, quản lý `maxIdleBytes` có thể thiết thực hơn số lượng:

```text
Giả sử ngân sách idle = 32 MiB.

10 buffer × 1 MiB = 10 MiB → có thể giữ.
1 buffer × 64 MiB = 64 MiB → loại ngay khi trả.

Nếu chỉ giới hạn 10 object, pool thứ hai có thể
giữ 640 MiB dù không có người sử dụng.
```

Khi tính byte cho Java object graph, kích thước không chỉ là payload array: còn header, object reference, cấu trúc queue/map và alignment. Đối với direct memory, phải theo dõi cả vùng ngoài Java heap và cách JVM quản lý lifecycle liên quan.

## 14. Size class, high-water mark và chiến lược shrink

Một pool nhận mọi kích thước mà không có quy tắc có thể vô tình giữ những mảng lớn hiếm dùng. Một số chiến lược:

**Size class:** chia buffer theo các nhóm dung lượng, ví dụ 4 KiB, 16 KiB, 64 KiB, 256 KiB. Request lấy class nhỏ nhất đủ đáp ứng, có thể gây **internal fragmentation** vì capacity lớn hơn kích thước thực dùng. Đổi lại, reuse dễ dự đoán hơn.

**Không giữ oversized:** với request bất thường 64 MiB, cấp riêng rồi bỏ sau khi dùng; không trả vào pool vốn phục vụ request 64 KiB.

**Idle budget:** theo dõi tổng byte đang idle. Chỉ giữ entry khi không vượt ngân sách.

**Shrink theo tải:** định kỳ bỏ bớt entry idle sau khi tải giảm. Không được hủy tài nguyên đang mượn; khi loại một entry khỏi pool cần đảm bảo không còn view/consumer hợp lệ phụ thuộc.

**Giữ giới hạn thấp:** nếu pool luôn idle rất ít thì các size class và eviction phức tạp có thể tốn nhiều công sức hơn lợi ích.

### High-water mark không phải nhu cầu thường trực

Giả sử một dịch vụ thường có 8 request đồng thời, thỉnh thoảng đạt 500. Một pool tự tăng đến 500 và **không bao giờ thu nhỏ** sẽ giữ chi phí của peak như trạng thái bình thường.

Khi quyết định dung lượng pool, cần xem:

- phân bố concurrency theo thời gian, không chỉ max;
- kích thước tài nguyên và chi phí tạo mới;
- độ trễ chấp nhận được khi vượt số slot hiện có;
- ngân sách heap/direct memory;
- nguy cơ hàng đợi tích tụ khi không có tài nguyên.

**Đừng đặt kích thước pool bằng số thread một cách máy móc.** Tần suất mượn, thời gian giữ, hoạt động bất đồng bộ và phân bố kích thước quyết định số slot cần thiết.

## 15. Pool dùng chung, per-thread pool và contention

Với nhiều worker, một pool chung có thể cần synchronization cho `borrow`/`return`. Dù pool dùng một `ConcurrentLinkedQueue` hoặc lock, vấn đề không chỉ là tính đúng:

- Nhiều thread cùng thay đổi queue/counter có thể gây contention.
- Một metadata counter chung có thể bị cache-line bouncing/false sharing.
- Tài nguyên trả từ thread A rồi được mượn ngay ở thread B có thể làm locality kém.
- Nếu mọi thread giữ một buffer quá lâu, số slot đang dùng tăng dù idle pool nhỏ.

Một số thiết kế:

| Chiến lược | Điểm mạnh | Đánh đổi |
|---|---|---|
| **Thread-confined pool** | Không cần đồng bộ bên trong pool | Thread pool lâu sống có thể giữ nhiều bộ nhớ; cần cleanup |
| **Shared bounded pool** | Tận dụng tài nguyên nhàn rỗi giữa worker | Lock/atomic, contention, ordering và failure cases |
| **Per-thread cache + global fallback** | Đường nóng có thể tránh contention | Dung lượng tổng tăng; logic hoàn trả/phân bổ phức tạp |
| **Owner/actor quản lý pool** | Quyền truy cập tường minh qua message | Queue, latency và scheduling overhead |
| **Không pool** | Đơn giản, tận dụng allocator/GC | Có thể cấp phát nhiều nếu workload thực sự nhạy allocation |

### Vì sao thêm `synchronized` chưa giải quyết tất cả?

Nếu chỉ khóa `borrow` và `recycle`, cấu trúc queue có thể an toàn; nhưng caller vẫn có thể:

1. trả tài nguyên rồi tiếp tục dùng raw reference;
2. trả hai lần nếu không có state check;
3. đưa object sang thread khác rồi cả hai cùng ghi;
4. giữ lease mãi khiến pool thiếu tài nguyên;
5. làm dữ liệu cũ rò sang caller tiếp theo vì reset thiếu.

An toàn đồng thời đòi **hợp đồng ownership ở cấp tài nguyên**, không chỉ một queue thread-safe.

**ThreadLocal cũng không miễn phí:** với executor có worker sống dài, một buffer lớn trong `ThreadLocal` có thể còn reachable rất lâu. Khi vòng đời tác vụ kết thúc cần chính sách `remove()`/shrink, hoặc giữ một pool thật sự có ngân sách.

## 16. Borrow/return qua async: vòng đời không còn trùng scope hàm

Một lỗi phổ biến là mượn tài nguyên ở request handler, khởi chạy công việc bất đồng bộ, rồi trả pool trước khi callback hoàn thành:

```text
Request A:
  buffer = pool.borrow()
  startAsyncWork(buffer)
  pool.return(buffer)    ← quá sớm

Request B:
  buffer = pool.borrow() ← nhận chính buffer đó

Async A tiếp tục ghi buffer → làm hỏng dữ liệu của B.
```

**Không được coi “hàm đã return” là “tài nguyên đã hết người dùng”** khi công việc được đẩy sang task/queue khác.

Các phương án:

1. **Chuyển quyền sở hữu:** async task giữ lease và chịu trách nhiệm đóng sau khi hoàn thành; caller ban đầu không được dùng/đóng nữa.
2. **Copy snapshot:** task nhận dữ liệu độc lập, caller có thể trả scratch ngay.
3. **Chờ hoàn tất:** caller giữ lease trong scope bao toàn bộ `future.join()`/`await` và xử lý cancellation.
4. **Reference count/borrowed view có kiểm soát:** chỉ khi complexity được chứng minh đáng giá; release khi mọi consumer đã xong.
5. **Đặt deadline và cleanup:** nếu task bị hủy hoặc thất bại, vẫn phải thu hồi đúng một lần.

`try-with-resources` giúp release ở cuối scope Java, nhưng **không tự mở rộng scope** tới một `CompletableFuture` chưa hoàn tất. Nếu tạo future bên trong try rồi trả nó ra ngoài, lease có thể đã bị đóng trước khi future chạy.

### Quy tắc với callback

Nếu API giao một `Lease` cho callback, hợp đồng phải nói rõ **callback không được giữ lại lease** sau khi kết thúc. Việc kiểm tra trạng thái đóng (như `requireOpen` trong ví dụ) sẽ phát hiện một số lỗi, nhưng **nếu callback lấy được raw buffer trước đó**, việc chặn use-after-return không còn chắc chắn.

## 17. Pool ByteBuffer: reset cursor khác với xóa payload

`ByteBuffer` là trường hợp rất dễ tạo pool vì được dùng nhiều trong I/O/binary processing. Tuy nhiên cần phân biệt **điều kiện tái sử dụng** và **bảo đảm bảo mật**.

```java
import java.nio.ByteBuffer;

ByteBuffer b = ByteBuffer.allocateDirect(1024);
b.put((byte) 0x7F);
b.putInt(1234);
b.clear(); // position=0, limit=capacity; KHÔNG zero bytes.
```

Sau `clear()`, byte cũ **vẫn có thể nằm trong backing storage**. Nếu caller mới dùng absolute `get(0)`, nó có thể đọc byte lần trước; nếu view cũ còn tồn tại, caller cũ vẫn có thể truy cập cùng nội dung. Vì vậy **không được coi `clear()` là vệ sinh dữ liệu**.

### Những gì pool ByteBuffer phải quyết định

| Quyết định | Câu hỏi |
|---|---|
| Position/limit/order | Khi borrow buffer phải ở write mode hay read mode? Endian mặc định nào? |
| Capacity | Có bảo đảm đúng size class không, có chấp nhận buffer lớn hơn yêu cầu không? |
| View aliasing | Có `slice()/duplicate()/asReadOnlyBuffer()` nào còn ở consumer không? |
| Lifecycle direct memory | Có ngân sách off-heap, cách discard và quan sát native memory không? |
| Dữ liệu nhạy cảm | Có thể reuse giữa tenant/request không, yêu cầu xóa/không reuse thế nào? |
| Tính đồng thời | Ai là owner cho mỗi buffer, khi nào I/O channel đã dùng xong? |

Nếu thật sự cần đưa buffer về trạng thái trống về mặt **nội dung**, `clear` không đủ; có thể phải ghi đè vùng dữ liệu theo chính sách bảo mật. Tuy vậy, **xóa dữ liệu nhạy cảm trên JVM không tự bảo đảm chống mọi bản sao, heap dump, page file hoặc tối ưu compiler**. Đối với secrets, tránh pooling thường là lựa chọn an toàn hơn trừ khi có thiết kế chuyên biệt được kiểm chứng.

**Direct buffer không chắc luôn nhanh hơn heap buffer.** Việc cấp phát vùng trực tiếp có chi phí, có giới hạn bộ nhớ riêng và cần vòng đời cẩn thận. Pool direct buffer có thể giảm overhead ở một số đường I/O nhưng làm memory footprint tăng nếu giữ nhiều buffer idle; phải đo trên runtime thực.

## 18. Pool collection: clear dữ liệu nhưng không thu hồi capacity

Xét một pool `ArrayList<String>`:

```java
import java.util.ArrayList;

ArrayList<String> list = new ArrayList<>();
for (int i = 0; i < 100_000; i++) {
    list.add("value-" + i);
}
list.clear();
System.out.println(list.size()); // 0.
```

`size() = 0` **không đồng nghĩa mảng backing đã giảm về 0**. `ArrayList.clear()` xóa các tham chiếu tới phần tử theo hợp đồng collection, nhưng capacity nội bộ có thể vẫn lớn. Một request có số phần tử rất cao có thể khiến slot pool giữ capacity bất thường trong thời gian dài.

Cách lựa chọn:

- **Bỏ object quá lớn** thay vì trả lại pool.
- **Thay bằng object nhỏ hơn** khi trả (nếu lợi ích đo được đáng chi phí).
- Dùng `trimToSize()` có cân nhắc, không gọi mọi lần một cách máy móc vì có thể mất lợi ích pooling và tạo thêm copy.
- Phân chia size class hoặc đặt ngưỡng capacity giữ lại.
- Nếu xử lý tuần tự dễ dàng, cân nhắc tạo collection mới và để GC thu hồi.

Ví dụ tương tự với `StringBuilder`, `HashMap` và buffer I/O. **Reset kích thước logic, giải phóng tham chiếu và thu nhỏ dung lượng là ba hành động khác nhau**.

## 19. So sánh pool với arena, buffer reuse và thiết kế theo lô

Không phải tái sử dụng vùng nhớ nào cũng cần một object pool nhiều chức năng.

| Phương án | Đặc điểm | Khi nên cân nhắc |
|---|---|---|
| **Cấp mới rồi để GC thu hồi** | Ít trạng thái, đơn giản | Object nhỏ, ngắn hạn, allocation không phải nút thắt |
| **Một scratch buffer theo scope** | Tái sử dụng nội bộ trong một batch/tick | Vòng đời rõ, không cần pool toàn hệ thống |
| **Pool giới hạn số slot idle** | Mượn/trả theo nhu cầu | Tài nguyên tạm có chi phí tạo đáng kể |
| **Arena/region theo pha** | Một vùng lớn cấp phát cho nhiều dữ liệu, thu hồi cùng lúc | Nhiều đối tượng cùng vòng đời, có khả năng batch/reset |
| **Double buffering** | Hai vùng current/next thay nhau làm đầu vào/đầu ra | Mô phỏng theo tick, snapshot rõ |
| **Pool tài nguyên hữu hạn** | Giới hạn số connection/session | Tạo kết nối đắt, tài nguyên có cap riêng |

Một vùng scratch có owner là **một pipeline cố định** thường dễ bảo trì hơn pool toàn cục. Đặc biệt trong ECS, mỗi system có thể sở hữu output buffer cần thiết rồi tái sử dụng qua các tick có barrier và double buffering, không cần cho mọi system mượn một object bất kỳ rồi phải reset hàng loạt field.

### DOP và cách biểu diễn dữ liệu

Thay vì tạo và tái sử dụng hàng triệu object `Particle` riêng lẻ, một kernel có thể lưu `x, y, vx, vy` trong các mảng nguyên thủy liên tục hoặc chunk SoA. Cách này:

- giảm số object cần quản lý;
- khiến hợp đồng field nào được đọc/ghi rõ ràng hơn;
- cải thiện cơ hội locality khi quét tuần tự;
- thuận lợi cho batching và đôi khi SIMD tùy runtime/compiler.

**Đổi layout không tự động nhanh**, và pooling cũng không tự động không cần thiết. Hãy chọn cách giải quyết nút thắt đã đo: nếu overhead object layout quá lớn, có thể cần thay cấu trúc dữ liệu; nếu chi phí cấp một scratch buffer lớn chi phối, có thể đủ dùng lại một buffer.

## 20. ECS, index và dữ liệu cũ trong các component slot

Trong **Entity Component System (ECS)**, việc tái sử dụng storage có thể xuất hiện ở nhiều tầng:

1. **Entity slot:** ID/chỉ số được giải phóng khi entity bị hủy.
2. **Component slot:** một vị trí trong sparse set, dense array hoặc chunk có thể được tái sử dụng.
3. **Scratch buffer của system:** mảng dùng cho query, sorting, compaction hoặc kết quả tạm.

Ba tầng này **không có cùng hợp đồng vòng đời**.

Ví dụ entity A có `Health=10` ở dense index 8 rồi bị hủy. Entity B được đưa vào vị trí 8 nhưng component mới chưa được khởi tạo đúng. Nếu code đọc `Health[8]` trước khi ghi giá trị mới, B có thể nhận máu cũ của A.

Các quy tắc:

- **Entity handle có generation:** phát hiện handle cũ sau khi entity slot được dùng lại.
- **Component initialization:** field của entity mới phải được gán đầy đủ trước khi công bố; không coi byte cũ trong chunk là mặc định.
- **Mapping ID → offset:** cập nhật nhất quán sau swap-and-remove/compaction.
- **Structural-change barrier:** không tái sử dụng chunk khi system khác còn giữ view thuộc phiên bản cũ.
- **Scratch owner:** buffer trung gian chỉ được trả/reuse sau khi toàn bộ consumer hoàn thành.

**Generation của entity không thay thế reset component.** Một handle mới hợp lệ vẫn có thể đọc sai field nếu component storage chưa được khởi tạo. Ngược lại, reset tất cả byte không thay thế kiểm tra danh tính và quyền sở hữu.

## 21. Benchmark object pool công bằng trên JVM

Muốn quyết định pooling có lợi, nên thử ít nhất ba phương án:

1. **Baseline:** tạo object/mảng mới theo code dễ hiểu, để JVM quản lý.
2. **Reuse cục bộ:** giữ một buffer theo scope của batch/system, không qua pool.
3. **Pool có lease và giới hạn:** có reset/ownership đầy đủ như thiết kế thực tế.

Đo **cùng kết quả nghiệp vụ và điều kiện đúng đắn**. Không so một bản tạo mới nhưng xóa sạch dữ liệu với một bản pool không reset; sự khác biệt ấy không tương đương.

### 21.1. Mẫu JMH để tự đo, không có kết quả giả định

Ví dụ dưới đây dùng **JMH** (cần thêm dependency/build cấu hình phù hợp); đặt cùng package với `ScratchPool` ở mục 9. Mỗi benchmark thực hiện một vòng điền mảng và tính tổng. Pool vẫn chịu chi phí `Lease`, accessor và reset khi đóng.

```java
import org.openjdk.jmh.annotations.*;
import java.util.concurrent.TimeUnit;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
public class ScratchBenchmark {
    @Param({"64", "4096"})
    public int length;

    private ScratchPool pool;

    @Setup(Level.Trial)
    public void setup() {
        pool = new ScratchPool(length, 4);
    }

    @Benchmark
    public double allocateAndCalculate() {
        double[] data = new double[length];
        double sum = 0.0;
        for (int i = 0; i < length; i++) {
            data[i] = i * 0.5;
            sum += data[i];
        }
        return sum; // JMH quan sát giá trị trả về.
    }

    @Benchmark
    public double borrowAndCalculate() {
        double sum = 0.0;
        try (ScratchPool.Lease data = pool.borrow()) {
            for (int i = 0; i < length; i++) {
                data.set(i, i * 0.5);
                sum += data.get(i);
            }
        }
        return sum;
    }
}
```

**Cách đọc kết quả:** cả hai trả cùng tổng. Nhưng benchmark không tách riêng chi phí allocator khỏi chi phí API/lease/reset, và compiler có thể tối ưu hoặc loại bỏ mảng tạm trong bản baseline nhờ escape analysis. **Đó không phải lỗi của JMH**: nó có thể phản ánh một ưu điểm thực của bản code đơn giản. Nếu muốn biết lý do, cần dùng thêm profiler allocation/GC và kiểm tra ảnh hưởng JIT, không mặc định “JMH đo sai vì object pool không thắng”.

### 21.2. Cấu hình đo có trách nhiệm

| Trục | Các giá trị cần thử | Mục đích |
|---|---|---|
| Kích thước tài nguyên | Nhỏ, trung bình, rất lớn | Xác định ngưỡng mà reuse đáng giá |
| Tỷ lệ truy cập mỗi lần mượn | 1%, 50%, 100% capacity | Đo reset toàn bộ có lãng phí không |
| Concurrency | 1, 2, 4, 8... thread | Quan sát contention và max in-use |
| Số slot idle | 0, thấp, cao | Đổi CPU lấy retention |
| Kích thước thay đổi | Đều, lệch, nhiều oversized | Đo memory high-water |
| GC và JDK | GC/JDK đích, heap size đã ghi lại | Kết quả phụ thuộc runtime |
| Vòng đời | Borrow ngắn, dài, async | Phân bố in-use và leak lease |
| Chỉ số | Throughput, p95/p99, allocation rate, GC, retained bytes | Không nhìn một con số latency đơn |

Không chỉ chạy một process và một lượt. Với JMH, dùng warm-up, nhiều iteration/fork, kết quả quan sát được, tham số đại diện; đồng thời đo **đầu-cuối** trên dịch vụ thật. Ở production, có thể dùng JFR hoặc công cụ profile tương ứng để quan sát allocation, GC và heap live set theo workload.

## 22. Theo dõi pool sau triển khai

Một pool khó vận hành nếu chỉ có phương thức `borrow` và `release` mà không có telemetry.

| Chỉ số | Ý nghĩa |
|---|---|
| `borrow_total`, `return_total` | Số lượt sử dụng và trả |
| `new_allocation_total` | Tần suất pool thiếu slot phải tạo mới |
| `in_use` / high-water | Số tài nguyên còn do caller giữ |
| `idle_count`, `idle_bytes` | Bộ nhớ đang bị giữ chỉ để chờ reuse |
| `discard_total` | Số entry bị loại vì quá cỡ hoặc vượt ngân sách |
| `borrow_wait_ms` / timeout | Pool có gây chặn request không |
| `lease_duration` | Phát hiện caller giữ quá lâu/async leak |
| `reset_time` | Phần chi phí tái sử dụng có thật sự nhỏ không |
| `gc_pause`, allocation rate | Pool có giúp giảm áp lực GC không |
| `heap/direct/native memory` | Quan sát footprint toàn diện |

### Dấu hiệu cần điều chỉnh

- `idle_bytes` cao nhiều giờ dù throughput rất thấp: shrink hoặc giảm ngưỡng giữ.
- `new_allocation_total` cao liên tục: pool có thể nhỏ, nhưng **cũng có thể workload không có tính tái sử dụng**; kiểm tra trước khi tăng cap.
- `lease_duration` bất thường: có thể caller quên close hoặc giữ qua async job.
- `reset_time` chiếm phần lớn CPU: cân nhắc khởi tạo theo nhu cầu, buffer mới hoặc kiểu dữ liệu khác.
- p99 tăng khi có tải đồng thời: kiểm tra lock contention, pool exhausted và thời gian chờ.
- Heap ổn nhưng RSS/direct memory tăng: xem những vùng memory ngoài heap, direct buffer và tài nguyên native.

**Một pool hoạt động “ổn” ở throughput trung bình vẫn có thể gây lỗi sau peak** do retention. Giám sát cần có cả **thời gian và độ lớn tải**, không chỉ số object hiện tại.

## 23. Những nhầm lẫn thường gặp

**“Pool luôn nhanh hơn `new`.”** Không. JVM có allocator và GC tối ưu; borrow/reset/return/lock có thể đắt hơn cấp mới.

**“Ít allocation hơn nghĩa là p99 chắc chắn thấp hơn.”** Không. Lock contention, reset mảng lớn và memory pressure có thể làm p99 tăng.

**“`clear()` nghĩa là mọi dữ liệu cũ đã biến mất.”** Không. Nhiều loại clear chỉ reset trạng thái logic hoặc collection size; capacity/backing memory vẫn còn.

**“Đặt `maxIdle=10` là giới hạn tối đa 10 tài nguyên.”** Không. Đó chỉ là giới hạn slot rảnh; cần `maxActive`/budget nếu muốn chặn peak concurrent allocations.

**“Có GC thì không thể có memory leak.”** Sai. Pool hoặc `ThreadLocal` giữ tham chiếu khiến dữ liệu còn reachable, dù ứng dụng không còn cần.

**“Dùng `ConcurrentLinkedQueue` là pool đã thread-safe.”** Không. Queue an toàn không tự giải quyết reset, double return, ownership hay use-after-release.

**“Lease đóng xong thì tham chiếu raw cũ cũng bị vô hiệu.”** Không. Nếu raw array/object đã bị lộ, caller có thể tiếp tục sửa; bảo vệ phải nằm ở ranh giới API.

**“Try-with-resources bảo đảm mọi async task đã xong.”** Không. Scope Java có thể kết thúc trước future/callback; cần quy tắc chuyển ownership hoặc đợi.

**“Đã tăng generation thì không cần reset field.”** Không. Generation phát hiện handle stale; giá trị component/scratch cũ vẫn có thể bị đọc nếu chưa khởi tạo.

**“Pool giữ nhiều capacity luôn là caching tốt.”** Không. Retention có thể chiếm RAM, làm tăng live set/GC và giảm khả năng phục vụ tác vụ khác.

**“Direct ByteBuffer pool là zero-copy tuyệt đối.”** Không. Copy vẫn có thể xảy ra ở các giai đoạn khác; direct allocation và lifetime vẫn tốn chi phí.

**“Pool object và pool database connection giống nhau.”** Không. Resource pool có transaction, timeout, liveness và giới hạn ngoại vi, không chỉ reset trường.

**“Benchmark thấy pool nhanh hơn trên một máy là đủ.”** Không. Cần workload đại diện, JDK/GC/phần cứng đích và đo end-to-end.

## 24. Bài tập và tình huống áp dụng

### Tình huống A — Object nhỏ trong vòng lặp Java

Một service tạo nhiều DTO nhỏ mỗi request. Profile cho thấy GC chỉ chiếm một phần rất nhỏ tổng thời gian, phần lớn latency là database. Có nên chuyển tất cả DTO sang pool?

> **Gợi ý:** Chưa có cơ sở. Amdahl và profile cho thấy lợi ích có thể rất nhỏ trong khi stale state/ownership phức tạp hơn. Ưu tiên điểm nghẽn database; giữ phiên bản rõ ràng để làm baseline.

### Tình huống B — Pool trả nhầm trạng thái request trước

Một `WorkItem` được tái sử dụng; caller mới nhận `failed=true` và `tenantId` của request trước. Gốc lỗi là gì?

> **Gợi ý:** Reset thiếu. Liệt kê toàn bộ field cần khởi tạo/giải tham chiếu, kiểm tra cả dữ liệu lồng nhau, quyết định có nên pool object phức tạp đó không. Bổ sung test giữa hai request với giá trị trái ngược.

### Tình huống C — Tải đỉnh khiến RAM không giảm

Trong giờ cao điểm, dịch vụ tạo 300 buffer, mỗi buffer 4 MiB. Sau giờ cao điểm chỉ còn 2 buffer in-use nhưng 298 buffer idle. Tổng dung lượng idle xấp xỉ bao nhiêu?

> **Gợi ý:** `298 × 4 = 1192 MiB` chỉ cho payload của các buffer idle. Cần idle byte budget, shrink/eviction và chính sách không giữ oversized, thay vì pool không giới hạn.

### Tình huống D — Trả cùng object hai lần

Hai lời gọi `release(x)` khiến cùng object xuất hiện hai lần trong free list. Hai request tiếp theo nhận cùng object và cùng sửa nó. Cần bất biến nào?

> **Gợi ý:** Mỗi slot chỉ có một owner và chỉ được trả đúng một lần. Dùng lease với trạng thái chuyển `IN_USE → IDLE`/`DISCARDED` có kiểm tra; không dựa chỉ vào tính thread-safe của queue.

### Tình huống E — Async callback giữ buffer

Handler mượn buffer, gửi nó cho một `CompletableFuture` và kết thúc `try-with-resources` trước khi future hoàn thành. Tại sao nguy hiểm?

> **Gợi ý:** Future có thể còn ghi buffer khi owner mới đã mượn. Giữ lease đến khi future hoàn tất, chuyển quyền sở hữu cho task hoặc copy snapshot. Cần xử lý lỗi/cancellation để release đúng lúc.

### Tình huống F — Pool ByteBuffer trực tiếp

Một chương trình dùng `ByteBuffer.allocateDirect(8 * 1024 * 1024)` cho mỗi job. Pool sau tải đỉnh giữ 100 buffer, tất cả đã `clear()`. Có thể kết luận direct memory đã được giải phóng không?

> **Gợi ý:** Không. `clear()` chỉ reset cursor. Pool còn giữ khoảng 800 MiB payload direct memory, chưa tính overhead; cần kiểm soát lifetime, idle budget và điều kiện loại bỏ buffer.

### Tình huống G — ThreadLocal trên worker sống lâu

Mỗi thread trong executor từng xử lý một batch lớn và giữ `ArrayList` capacity cao trong `ThreadLocal`. Sau khi tải giảm, heap vẫn lớn. Bạn sẽ kiểm tra gì?

> **Gợi ý:** Thread sống lâu giữ `ThreadLocal` và backing storage. Xem `remove()`, shrink/recreate oversized, giới hạn theo byte và đo live set sau tải đỉnh.

### Tình huống H — ECS tái sử dụng component slot

Entity A bị xóa, vị trí chứa `Health` được dùng cho entity B. Hệ thống đã cấp generational ID mới nhưng `Health` của B vẫn bằng giá trị cũ của A. Sửa ở đâu?

> **Gợi ý:** Generation chỉ bảo vệ identity, không bảo đảm khởi tạo component. Phải đặt tất cả giá trị cho B trước khi công bố và cập nhật mapping/index một cách nhất quán.

### Tình huống I — Pool an toàn nhưng chậm

Pool có `Lease`, `Arrays.fill` toàn bộ 1 MiB và synchronized queue. Benchmark cho thấy phiên bản cấp mảng mới nhanh hơn ở workload chỉ dùng 32 byte đầu. Có nên bỏ cơ chế reset cho nhanh?

> **Gợi ý:** Không bỏ reset nếu làm lộ dữ liệu cũ. Cân nhắc dùng buffer nhỏ hơn, tách size class, theo dõi vùng thực sự dùng với invariant chặt hoặc bỏ pooling. Đo end-to-end với cùng kết quả và mức an toàn.

## 25. Checklist quyết định và triển khai object pool

1. **Xác định nút thắt bằng số đo:** allocation, GC, latency, memory hay tài nguyên ngoại vi?
2. **So sánh baseline không pool:** JVM có thể cấp và thu hồi object ngắn hạn rất hiệu quả.
3. **Tách loại tài nguyên:** object/mảng scratch khác connection/session pool.
4. **Viết hợp đồng ownership:** một tài nguyên có một owner ghi tại mỗi thời điểm.
5. **Chọn API mượn/trả:** lease, try-with-resources, chuyển ownership hoặc scope batch.
6. **Xác định trạng thái sau reset:** field scalar, reference, collection, cursor, native resource.
7. **Ngăn stale use:** không lộ raw mutable reference nếu muốn kiểm tra use-after-return.
8. **Phát hiện double release:** không đưa một slot vào free list hai lần.
9. **Xác định maxIdle riêng maxActive:** idle cap không bảo vệ peak concurrent demand.
10. **Đặt ngân sách byte và size class:** từ chối giữ oversized, không chỉ giới hạn số object.
11. **Định nghĩa shrink/eviction:** bộ nhớ nhàn rỗi được bỏ như thế nào sau high-water?
12. **Xử lý async/lỗi/hủy:** không trả trước khi công việc cuối cùng dùng buffer hoàn tất.
13. **Xác định thread ownership:** pool đơn luồng, shared pool hoặc per-thread cache.
14. **Quản lý aliasing:** slice/view/read-only wrapper không tự tạo snapshot độc lập.
15. **Không nhầm clear với xóa bí mật:** yêu cầu cách ly dữ liệu có chính sách riêng.
16. **Viết test vòng đời:** borrow, reset, reuse, double close, after-close, cap, lỗi.
17. **Kiểm tra peak và retention:** heap/direct memory, ThreadLocal và pool idle bytes.
18. **Benchmark trên workload thật:** thêm chi phí lease, reset, lock, GC, p95/p99.
19. **Giữ tối ưu trong vùng nhỏ:** không ép toàn bộ model nghiệp vụ dùng pooled mutable objects.
20. **Có đường rollback:** khi pool làm tăng lỗi hoặc retention, có thể quay lại cấp mới.

## Kết luận

**Object pool** là một cách trao đổi **chi phí cấp phát** lấy **chi phí quản lý vòng đời, reset, đồng bộ và giữ bộ nhớ**. Nó có thể hữu ích cho một số tài nguyên tốn kém hoặc buffer tái sử dụng thường xuyên, nhưng không phải tối ưu mặc định trên JVM. Khi object nhỏ, sống ngắn, JVM có thể quản lý hiệu quả hơn một pool phức tạp; khi object lớn hoặc chứa state, pool có thể giữ quá nhiều RAM và làm rò dữ liệu hoặc logic của lần dùng trước.

Để dùng pool an toàn, phải coi **quyền sở hữu, trạng thái cũ và ngân sách bộ nhớ** là một phần của hợp đồng: ai được mượn, ai được sửa, khi nào trả, reset điều gì, tham chiếu cũ còn dùng được không, bao nhiêu byte được giữ khi nhàn rỗi và chuyện gì xảy ra khi hết tài nguyên. Cùng với việc tách dữ liệu khỏi xử lý của DOP, các quyết định này giúp code dễ kiểm thử và không để mutable state lan rộng. Cùng với DOD, ta có thể chọn **buffer reuse, SoA, ECS, batch hay arena theo mẫu truy cập thực** thay vì pool mọi object. **Tối ưu thành công là giảm chi phí toàn hệ thống với kết quả đúng, tài nguyên được kiểm soát và số đo chứng minh lợi ích.**
