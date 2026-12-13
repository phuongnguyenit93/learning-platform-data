# Vùng nhớ giữ lại ngoài ý muốn và vòng đời tham chiếu

Trong **DATA_ORIENTED_PROGRAMMING**, biểu diễn dữ liệu rõ ràng là chưa đủ: phải biết **ai đang giữ tham chiếu tới dữ liệu, giữ từ lúc nào, đến khi nào và vì lý do gì**. Một chương trình Java có garbage collector (GC) vẫn có thể sử dụng bộ nhớ ngày càng tăng nếu cache, listener, hàng đợi hoặc một object tồn tại lâu tiếp tục trỏ tới dữ liệu đã hết giá trị sử dụng. Các object đó **chưa phải rác theo quan điểm của GC**: chúng vẫn còn đi tới được từ những điểm gốc mà JVM xem là sống.

Hiện tượng **vùng nhớ bị giữ lại ngoài ý muốn** (*unintended memory retention*) có thể xuất hiện ngay cả khi từng đoạn code đều đúng kiểu và không quên gọi `new`. Điều quan trọng là **vòng đời của tham chiếu**, không chỉ vòng đời của biến được khai báo. Bài thuộc chương **Quản lý bộ nhớ**; ta sẽ dùng Java 17 để minh họa, đồng thời liên hệ với luồng xử lý theo lô, cấu trúc dữ liệu bất biến, ECS, bố trí mảng nguyên thủy, tính cục bộ và yêu cầu đo hiệu năng.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích sự khác biệt giữa **object còn reachable**, **object đã unreachable**, **memory leak kiểu managed runtime** và **mức heap/RSS chưa giảm**.
- Vẽ đường tham chiếu từ **GC root** đến một buffer lớn và chỉ ra mắt xích nào kéo dài vòng đời ngoài ý muốn.
- Phân tích các nguồn giữ dữ liệu thường gặp: cache không giới hạn, static collection, closure/lambda, event listener, `ThreadLocal`, hàng đợi, task/future, các view chung bộ nhớ.
- Phân biệt **đóng tài nguyên I/O** với **giải phóng tham chiếu tới object trên heap**; hiểu thêm về direct buffer, memory mapping và tài nguyên native.
- Thiết kế ví dụ Java 17 giữ cả batch một cách vô tình và một phiên bản chỉ giữ **summary có giới hạn**.
- Đưa ra hợp đồng về **quyền sở hữu, snapshot, cách làm mới và thời điểm release** cho dữ liệu được truyền qua nhiều pha xử lý.
- Thiết kế kiểm thử vòng đời và quy trình chẩn đoán qua heap histogram, heap dump, allocation/JFR và đồ thị retained references.
- Tránh giải pháp giả như gọi `System.gc()` liên tục, đặt mọi thứ vào `WeakReference` hoặc tăng heap mà không tìm nguyên nhân giữ dữ liệu.

## 2. GC thu hồi dựa trên khả năng đi tới dữ liệu

Trong mô hình quản lý bộ nhớ Java thông dụng, GC xác định những object còn có thể được truy cập theo **đồ thị tham chiếu**. Một object được xem là **reachable** khi còn tồn tại đường tham chiếu hợp lệ từ một **GC root** đến nó. GC không biết “đã hết hạn nghiệp vụ” là gì; chương trình phải bỏ những đường tham chiếu không còn cần thiết.

Các nguồn root thường gặp (chi tiết phụ thuộc JVM, pha GC và trạng thái chương trình):

| Nhóm root | Ví dụ khái niệm | Có thể giữ dữ liệu bằng cách nào? |
| --- | --- | --- |
| Tham chiếu trong stack/thread còn hoạt động | Biến, tham số, giá trị JVM cần giữ để thực thi | Giữ object cho tới khi đường thực thi không còn cần tham chiếu |
| Trường static và đối tượng gắn với class còn sống | Registry, singleton, static cache | Có thể giữ cả cây object trong suốt vòng đời ứng dụng |
| Thread và state gắn với thread | `ThreadLocalMap`, tác vụ đang chạy | Thread pool lâu sống giữ state qua nhiều request |
| Tham chiếu từ native/JNI hoặc runtime | Native handle, callback, metadata đặc biệt | Có thể kéo dài vòng đời theo cơ chế cầu nối |
| Root nội bộ JVM | Các đối tượng/metadata được JVM cần giữ | Tùy bộ thu gom rác và cơ chế runtime |

Một sơ đồ giữ dữ liệu:

```mermaid
flowchart LR
    A["GC root: static Registry"] --> B["Map batchId → Batch"]
    B --> C["Batch đã xử lý xong"]
    C --> D["List<Event>"]
    D --> E["Event"]
    E --> F["byte[] payload lớn"]
    G["Biến cục bộ của hàm xử lý<br/>đã hết phạm vi"] -. "không quyết định<br/>vòng đời cuối" .-> C
```

Khi hàm xử lý kết thúc, **biến cục bộ** có thể không còn cần thiết. Nhưng nếu một `Map` sống lâu vẫn giữ `Batch`, dữ liệu bên trong vẫn reachable. Ngay cả khi chương trình đã ghi summary ra database, GC không thể đoán rằng phần payload gốc có thể bỏ.

**Điểm quan trọng:** một object không nhất thiết sống tới hết dấu ngoặc nhọn của phạm vi biến; JIT/GC có thể phân tích thời điểm tham chiếu còn thực sự cần. Ngược lại, việc gán `local = null` không giải quyết được nếu còn đường khác từ root tới cùng object.

## 3. Ba trạng thái dễ bị nhầm

| Hiện tượng | Điều đang xảy ra | Có phải leak? |
| --- | --- | --- |
| **Dữ liệu còn dùng thật sự** | Một cache hữu ích đang giữ kết quả mà request tương lai cần | Không mặc nhiên là leak; cần ngân sách và chính sách loại bỏ |
| **Unintended retention** | Dữ liệu đã hết nhiệm vụ nhưng listener/cache/queue vẫn giữ tham chiếu | Có thể là leak về mặt nghiệp vụ dù GC hoạt động đúng |
| **Object không còn reachable** | Không còn đường strong reference cần thiết từ GC root | Đủ điều kiện để GC thu hồi theo chính sách, **không có hạn chót cố định** |
| **Heap committed/RSS chưa giảm** | JVM tiếp tục giữ vùng heap đã xin từ hệ điều hành để cấp phát sau | Chưa đủ chứng minh leak |
| **Tăng bộ nhớ native/off-heap** | Direct buffer, thread stack hoặc native allocation tăng | Không nhất thiết nhìn thấy trong biểu đồ Java heap |

Trong một ngôn ngữ quản lý bộ nhớ tự động, “memory leak” thường có nghĩa **chương trình tiếp tục giữ object còn reachable mà không còn cần về nghiệp vụ**, hoặc tài nguyên native không được giải phóng theo hợp đồng. Nó khác kiểu “mất con trỏ tới vùng cấp phát thủ công” của ngôn ngữ không dùng GC, nhưng kết quả có thể giống nhau: bộ nhớ sử dụng tăng cho đến khi hệ thống chịu áp lực hoặc lỗi.

### Ví dụ kiểm tra triệu chứng

Ứng dụng xử lý 10.000 batch, mỗi batch chứa khoảng 256 KiB payload:

```text
10.000 × 256 KiB = 2.560.000 KiB ≈ 2,44 GiB
```

Đây chỉ là **payload giả định**, chưa kể object, mảng tham chiếu, metadata, cache và GC. Nếu một danh sách lưu toàn bộ batch để “debug”, bộ nhớ có thể tăng khoảng theo **số batch đã xử lý**, dù mỗi batch đã hoàn tất việc tính toán. Nếu chỉ giữ summary 64 byte mỗi batch, mức tăng sẽ nhỏ hơn nhiều; nếu giữ **một số lượng summary hữu hạn**, mức tăng được giới hạn theo ngân sách đã định.

Tuy nhiên, bộ nhớ của một ứng dụng còn có thể tăng tạm thời vì tải thực tăng, warm-up, cache có ích hoặc GC chưa thu gom. **Không kết luận leak chỉ từ một đồ thị heap đi lên trong một phút.**

## 4. Vòng đời tham chiếu: thời điểm tạo, sử dụng, công bố, thu hồi

Một dữ liệu thường đi qua các pha:

```text
đọc/giải mã → kiểm tra → xử lý → tạo kết quả → công bố → kết thúc batch
                  |            |
             dữ liệu nguồn  snapshot/buffer trung gian
```

Thiết kế tốt cần mô tả đối với **mỗi vùng dữ liệu lớn**:

1. **Ai tạo ra?** Parser, repository, scheduler, một system ECS hay code gọi API?
2. **Ai sở hữu quyền ghi?** Một worker, một pha xử lý hay nhiều worker có đồng bộ?
3. **Ai được giữ tham chiếu?** Có thể lưu vào cache, listener, future hoặc closure không?
4. **Khi nào dữ liệu hết hiệu lực?** Sau một request, sau commit batch, sau frame mô phỏng, sau TTL hay khi một entity bị hủy?
5. **Ai thực hiện release?** `close()`, `remove()`, bỏ entry cache, hủy subscription, hoàn tất consumer hay chuyển quyền sở hữu?
6. **Cần gì để chứng minh?** Một số đo số batch đang giữ, số listener, tuổi bản ghi hoặc snapshot phiên bản.

“Giải phóng” trong Java thường có nghĩa **không còn giữ strong reference không cần thiết** và đóng tài nguyên phải đóng. Không đồng nghĩa trực tiếp gọi free cho từng object heap. Khi một batch kết thúc, mọi nơi giữ reference phải có lý do hợp lệ để tồn tại lâu hơn batch.

## 5. Ví dụ điển hình: cache giữ cả payload sau khi chỉ cần tổng

Giả sử hệ thống nhận hàng loạt sự kiện, mỗi sự kiện gồm `score` và một buffer `byte[]` chứa nội dung thô. Sau khi tính tổng, API chỉ cần:

```text
BatchSummary:
  batchId
  eventCount
  scoreSum
  payloadBytes
```

Một thiết kế dễ mắc lỗi:

```java
final class BadProcessor {
    // Lưu mọi batch sau xử lý, không có điều kiện loại bỏ.
    private final java.util.List<java.util.List<Event>> history =
        new java.util.ArrayList<>();

    Summary process(String batchId, java.util.List<Event> batch) {
        history.add(batch); // Giữ cả Event và byte[] thô.
        return summarize(batchId, batch);
    }
}
```

Sau khi `process` trả về, caller có thể đã bỏ tham chiếu `batch`, nhưng `history` vẫn trỏ tới nó. Nếu `BadProcessor` là singleton, đối tượng service sống lâu sẽ làm cả lịch sử batch sống lâu. Lúc này, GC không thể thu các `Event`/buffer còn reachable.

Mục tiêu tối thiểu hơn:

- **Đọc** từng batch; tính một `Summary` chỉ gồm dữ liệu cần giữ.
- Nếu phải cache, cache **summary** với giới hạn dung lượng hoặc vòng đời.
- Không để cache giữ ngược tham chiếu tới `Event`, `Batch`, `Request` hoặc một view chung bộ nhớ nguồn.
- Sau khi ghi summary, không đưa input batch vào một registry lâu sống.

## 6. Java 17: chương trình minh họa giữ dữ liệu và bản sửa

Đặt toàn bộ đoạn mã vào tệp `RetentionDemo.java` rồi chạy trên **JDK 17 trở lên**. Hai processor cùng tính kết quả:

- `RetainingProcessor` chủ ý giữ toàn bộ batch để minh họa đường tham chiếu gây tăng bộ nhớ.
- `BoundedProcessor` chỉ giữ tối đa **3 summary** gần đây theo khóa batch, không lưu lại payload nguồn.

Chương trình tạo một số batch nhỏ để kiểm tra logic, **không phải benchmark hoặc trình tái hiện `OutOfMemoryError`**.

```java
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public final class RetentionDemo {
    record Event(String eventId, int score, byte[] payload) {
        Event {
            Objects.requireNonNull(eventId, "eventId");
            Objects.requireNonNull(payload, "payload");
            payload = payload.clone(); // Copy-in: không giữ buffer caller.
        }

        @Override
        public byte[] payload() {
            return payload.clone(); // Copy-out: không lộ buffer nội bộ.
        }

        int payloadSize() {
            return payload.length; // Không tạo bản sao để đếm byte.
        }
    }

    record Summary(
        String batchId,
        int eventCount,
        long scoreSum,
        long payloadBytes
    ) {}

    static Summary summarize(String batchId, List<Event> events) {
        Objects.requireNonNull(batchId, "batchId");
        Objects.requireNonNull(events, "events");
        long sum = 0L;
        long bytes = 0L;
        for (Event event : events) {
            Objects.requireNonNull(event, "event");
            sum = Math.addExact(sum, event.score());
            bytes = Math.addExact(bytes, event.payloadSize());
        }
        return new Summary(batchId, events.size(), sum, bytes);
    }

    static final class RetainingProcessor {
        private final List<List<Event>> history = new ArrayList<>();

        Summary process(String id, List<Event> batch) {
            history.add(batch); // Không có giới hạn hoặc release.
            return summarize(id, batch);
        }

        int retainedBatches() {
            return history.size();
        }
    }

    static final class BoundedProcessor {
        private final int maxSummaries;
        private final LinkedHashMap<String, Summary> recent;

        BoundedProcessor(int maxSummaries) {
            if (maxSummaries <= 0) {
                throw new IllegalArgumentException("maxSummaries");
            }
            this.maxSummaries = maxSummaries;
            this.recent = new LinkedHashMap<>(16, 0.75f, true) {
                @Override
                protected boolean removeEldestEntry(
                    Map.Entry<String, Summary> eldest
                ) {
                    return size() > BoundedProcessor.this.maxSummaries;
                }
            };
        }

        // Đồng bộ access-order LinkedHashMap nếu nhiều caller dùng chung.
        synchronized Summary process(String id, List<Event> batch) {
            Summary result = summarize(id, batch);
            recent.put(id, result); // Chỉ giữ summary, không giữ batch.
            return result;
        }

        synchronized int retainedSummaries() {
            return recent.size();
        }
    }

    public static void main(String[] args) {
        RetainingProcessor bad = new RetainingProcessor();
        BoundedProcessor good = new BoundedProcessor(3);

        for (int i = 0; i < 6; i++) {
            byte[] raw = new byte[32 * 1024];
            raw[0] = (byte) i;
            Event event = new Event("E-" + i, i + 1, raw);
            List<Event> batch = List.of(event);

            bad.process("B-" + i, batch);
            good.process("B-" + i, batch);
        }

        System.out.println(bad.retainedBatches());   // 6
        System.out.println(good.retainedSummaries()); // 3
        if (bad.retainedBatches() != 6 ||
            good.retainedSummaries() != 3) {
            throw new AssertionError("Sai hợp đồng lưu giữ");
        }
    }
}
```

### Đọc ví dụ đúng cách

1. `Event` sao chép `payload` khi nhận và khi trả ra: caller không thể thay đổi dữ liệu lưu trong Event bằng cách sửa mảng nguồn. `record` tự nó **không tạo deep immutability** cho mảng; quy tắc copy-in/copy-out ở đây mới bảo vệ dữ liệu.
2. `RetainingProcessor.history` giữ tham chiếu tới sáu `List<Event>`, rồi tới sáu `Event` và các `byte[]`. Chừng nào processor còn reachable, các buffer này cũng còn reachable.
3. `BoundedProcessor.recent` chỉ giữ `Summary`, không giữ `Event` hoặc `byte[]`. Mỗi entry bị loại theo chính sách LRU khi cache vượt giới hạn số entry. `LinkedHashMap` dùng **access order**, nên đây là cache thích hợp cho ví dụ, chưa phải cache sản xuất đầy đủ.
4. `synchronized` bảo vệ cấu trúc `LinkedHashMap` khi có nhiều caller; nếu dùng cache khác, cần tuân theo hợp đồng đồng thời tương ứng. Việc cache chỉ giữ số lượng entry hữu hạn **không** tự bảo đảm tổng byte hữu hạn nếu khóa/giá trị có kích thước tùy ý; ở đây summary chỉ chứa một chuỗi ID và ba số.
5. Trong `main`, cả hai processor đều còn tồn tại, nên **demo không chứng minh GC đã thu hồi buffer**: `bad` vẫn giữ chúng. Ví dụ chỉ chứng minh **khác biệt về tham chiếu và số entry đang giữ**, không lấy bộ nhớ RSS làm bằng chứng.
6. Nếu chỉ cần summary và không có yêu cầu giữ lịch sử, phiên bản tiết kiệm hơn nữa là **trả `Summary` rồi không cache gì**. Không tạo cache chỉ vì có thể tạo.

## 7. Những chỉ số giúp phát hiện giữ dữ liệu ngoài ý muốn

Để phân tích một vấn đề trong môi trường thực, không nên chỉ nhìn ảnh chụp một lần. Cần đo qua nhiều chu kỳ tải:

| Chỉ số | Câu hỏi cần trả lời | Giới hạn |
| --- | --- | --- |
| **Live heap sau GC** | Tập object đang giữ lâu có tăng theo số job đã chạy không? | Không phải GC nào cũng dọn mọi thế hệ/lúc; cần so điều kiện tương đương |
| **Heap used vs committed** | JVM có thực sự giữ thêm object hay chỉ giữ vùng heap đã cấp phát? | Committed heap không phải lượng object còn sống |
| **Allocation rate** | Có nhiều object trung gian được tạo mỗi giây không? | Allocation cao có thể hợp lệ nếu object chết nhanh |
| **Retained size/dominator tree** | Object nào giữ gián tiếp phần lớn cây dữ liệu? | Phụ thuộc ảnh chụp heap và đường reachability tại thời điểm đo |
| **Số cache entry/batch pending** | Có tăng theo số request dù request đã xong không? | Cần định nghĩa số entry hợp lệ theo nghiệp vụ |
| **Tuổi entry/callback/task** | Có đối tượng sống lâu hơn TTL, deadline hoặc vòng đời subscription? | Timestamp là logic ứng dụng, không tự là quyền release |
| **RSS/native/direct memory** | Có tài nguyên nằm ngoài Java heap đang tăng không? | RSS bao gồm nhiều nguồn; không quy hết cho direct buffer |

Một cách thực tế là so **sau cùng một mẫu tải**, để hệ thống có cơ hội GC tự nhiên, rồi xem **số object vẫn reachable và đường tham chiếu**. Nếu `Batch` còn sống vì một static map giữ chúng, tăng `-Xmx` có thể trì hoãn lỗi nhưng không sửa được thiết kế.

**Không phải mọi tăng bộ nhớ đều là leak:** cache có thể ấm dần tới kích thước mục tiêu; heap có thể mở rộng rồi tái sử dụng; việc xử lý batch lớn có thể làm live set tăng tạm thời. Muốn kết luận, phải kết hợp **số liệu theo thời gian** với **bằng chứng tham chiếu**.

## 8. Cache không giới hạn, registry và dữ liệu dẫn xuất

Một cache có mục đích: tránh tính lại một kết quả tốn chi phí. Nhưng nếu không có chính sách loại bỏ:

```java
static final Map<String, Object> CACHE = new java.util.HashMap<>();

static void remember(String requestId, Object value) {
    CACHE.put(requestId, value);
}
```

thì số entry có thể tăng theo số request. Ngay cả khi key đã hết giá trị sử dụng, `CACHE` vẫn giữ **strong reference tới value** cho tới khi `remove`, `clear` hoặc bản thân map không còn reachable.

Các quyết định cần ghi trong hợp đồng:

- **Cache cái gì?** Kết quả đã được rút gọn hay cả request/response/graph object?
- **Khóa là gì?** ID ổn định, phiên bản dữ liệu, checksum hay một object có thể giữ thêm dữ liệu lớn?
- **Ngân sách?** Giới hạn entry, tổng byte ước tính, TTL hoặc kết hợp. Số entry nhỏ chưa chắc footprint nhỏ.
- **Khi nào vô hiệu hóa?** Phiên bản thay đổi, lệnh hủy, hết hạn, thay đổi quyền truy cập.
- **Ai được ghi?** Cần chính sách đồng thời, tránh tạo entry trùng hoặc race trong bước load.
- **Có giữ tham chiếu không cần thiết không?** Value có chứa closure hoặc đường dẫn ngược tới toàn bộ nguồn?

Nếu một cache lưu `TaskResult` nhưng `TaskResult` lại chứa `SourceSnapshot` chỉ để debug, toàn bộ snapshot có thể bị giữ lại. Cách thiết kế data-oriented là lưu **chỉ những trường đủ cho truy vấn dự định**, gắn revision và hạn mức; khi cần debug, đưa log/snapshot vào nơi lưu trữ có vòng đời tách biệt.

## 9. View và lát cắt: ít copy nhưng có thể giữ cả vùng lớn

Không phải chỉ cache mới gây retention. Một **view** tham chiếu tới cấu trúc dữ liệu khác có thể giữ **toàn bộ vùng backing** lâu hơn mức cần thiết.

### 9.1. `List.subList` trong Java

```java
List<byte[]> original = new ArrayList<>();
// Giả sử original chứa nhiều mảng byte đã được cấp phát.
List<byte[]> smallView = original.subList(0, 1);

// original ra khỏi phạm vi biến không đồng nghĩa backing list được thu hồi.
// smallView vẫn là view gắn với danh sách gốc.
```

`subList` của `ArrayList` có liên hệ tới danh sách gốc và backing storage. Giữ một view nhỏ lâu dài **có thể giữ cả backing array của danh sách gốc**. Một lựa chọn khi thực sự cần snapshot tách biệt:

```java
List<byte[]> independent = new ArrayList<>(smallView);
```

Nhưng đây chỉ là **copy nông của các tham chiếu**. Những `byte[]` trong phần được chọn vẫn được chia sẻ. Nếu muốn cắt đứt cả alias tới payload mutable thì phải sao chép đúng những `byte[]` cần giữ (và chấp nhận chi phí).

### 9.2. `ByteBuffer.slice()` và vùng bộ nhớ dùng chung

```java
java.nio.ByteBuffer large =
    java.nio.ByteBuffer.allocateDirect(8 * 1024 * 1024);

large.position(0);
large.limit(256);
java.nio.ByteBuffer view = large.slice();
// view chỉ nhìn thấy 256 byte nhưng chia sẻ backing memory với large.
```

`slice()` tạo view độc lập về position/limit nhưng **chia sẻ nội dung** với buffer nguồn. Nếu view sống lâu, nó có thể duy trì tham chiếu khiến vùng native backing lớn chưa được giải phóng theo cơ chế vòng đời của runtime. Muốn giữ độc lập 256 byte, phải cấp vùng mới rồi sao chép dữ liệu cần thiết, đồng thời quản lý việc đóng/release theo đúng API sử dụng.

**Đánh đổi:** view tránh copy, thuận lợi cho throughput và xử lý theo lô; copy cắt đứt quan hệ retention nhưng tăng cấp phát và bandwidth. Chọn theo **thời gian sống của view và backing**, không theo khẩu hiệu “tránh copy bằng mọi giá”.

## 10. Listener, callback và closure giữ những gì?

Một event bus hoặc registry có vòng đời dài thường giữ danh sách các callback. Callback có thể là một lambda **capture** biến từ phạm vi tạo nó:

```text
GC root → EventBus
          → listeners[]
          → lambda callback
          → captured snapshot / service / request context
          → dữ liệu rất lớn
```

Ví dụ, một request đăng ký callback rồi quên hủy:

```java
// Minh họa ý tưởng; không phải API hoàn chỉnh.
bus.subscribe(event -> useSnapshot(snapshot, event));
// Nếu subscription sống mãi, snapshot có thể sống mãi theo.
```

Không cần callback được gọi lại để nó giữ tham chiếu: **chỉ riêng sự tồn tại của nó trong listener list đã đủ**. Mặt khác, lambda chỉ giữ những thứ cần capture theo hành vi thực thi; không suy ra mọi biến cục bộ trong scope đều chắc chắn bị giữ.

### Hợp đồng subscription có thể đóng

```java
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.function.Consumer;

final class EventBus<E> {
    private final List<Consumer<E>> listeners =
        new CopyOnWriteArrayList<>();

    AutoCloseable subscribe(Consumer<E> listener) {
        listeners.add(listener);
        return () -> listeners.remove(listener);
    }

    void publish(E event) {
        for (Consumer<E> listener : listeners) {
            listener.accept(event);
        }
    }
}
```

Người dùng API phải **giữ handle** và gọi `close()` khi hết phạm vi dùng subscription, ví dụ bằng `try-with-resources` hoặc trong lifecycle hook của màn hình/service. Sau khi xóa khỏi danh sách, callback có thể vẫn đang được thực thi hoặc còn tham chiếu nơi khác; việc `close` không đồng nghĩa tất cả memory được thu hồi ngay.

`CopyOnWriteArrayList` phù hợp khi **đọc/phát sự kiện nhiều, thay đổi listener ít**. Nó có chi phí copy khi đăng ký/hủy, vì vậy không phải mặc định tốt cho một event bus có hàng chục nghìn thay đổi mỗi giây. Thiết kế vẫn cần xử lý concurrent publish/unsubscribe, exception của callback và thời điểm một subscription được xem là hủy hoàn tất.

## 11. `ThreadLocal`: vòng đời theo thread không phải theo request

`ThreadLocal<T>` giúp mỗi thread có giá trị riêng. Nhưng trong server sử dụng **thread pool**, một thread có thể tồn tại lâu hơn hàng nghìn request; giá trị gắn với thread cũng có thể tiếp tục sống sau khi request đã kết thúc.

```java
private static final ThreadLocal<byte[]> SCRATCH = new ThreadLocal<>();

static void handleRequest() {
    try {
        SCRATCH.set(new byte[1024 * 1024]);
        // Xử lý request với vùng scratch riêng thread.
    } finally {
        SCRATCH.remove(); // Kết thúc quyền giữ dữ liệu của request.
    }
}
```

Đoạn này là một phương thức được đặt trong class có trường static tương ứng. `remove()` nên nằm trong `finally` để hoạt động cả khi phép xử lý ném lỗi. Nếu cần tối ưu tránh cấp phát scratch mỗi request, có thể chủ động **tái sử dụng buffer theo thread** với ngân sách rõ ràng; đó là một thiết kế cache, không còn là vùng nhớ “tự giải phóng cuối request”.

Ở một số triển khai `ThreadLocalMap`, khóa của entry có cơ chế tham chiếu yếu, nhưng **giá trị có thể tiếp tục được giữ** một thời gian ngay cả khi khóa không còn được giữ như mong muốn. Đừng dựa vào GC của `ThreadLocal` key để thay `remove()`. Đặc biệt cẩn trọng với `ThreadLocal` chứa user context, credential hoặc dữ liệu lớn khi thread được tái sử dụng.

Với **virtual thread** hoặc mô hình async, phạm vi dữ liệu và cách truyền context có thể khác; không suy luận rằng một khái niệm “mỗi request có một thread” luôn đúng trong mọi server. Hợp đồng vẫn cần nêu khi nào giá trị được gắn, truyền và release.

## 12. Hàng đợi, future và tác vụ đang chờ

Một `ExecutorService` hoặc hệ thống xử lý bất đồng bộ có thể giữ task trong hàng đợi. Task lại giữ các tham chiếu được capture:

```text
Thread pool → queue → Runnable/Callable
                      → InputBatch / Request / byte[] payload
```

Nếu producer tạo task nhanh hơn consumer xử lý, số task đang chờ có thể tăng theo thời gian. Kết quả là bộ nhớ tăng **không phải vì GC không biết dọn**, mà vì task vẫn được lên lịch và dữ liệu của chúng vẫn cần được giữ cho tới khi chạy hoặc hủy.

Những biện pháp cần xem xét:

1. **Bounded queue:** đặt tối đa số tác vụ/batch đang chờ, có chính sách chặn, trả lỗi hoặc điều tiết producer khi đầy.
2. **Backpressure:** đợi consumer tiếp nhận hoặc ghi xong trước khi tiếp tục đọc dữ liệu nhanh hơn khả năng xử lý.
3. **Capture tối thiểu:** task chỉ giữ ID và các trường cần thiết, không vô tình capture toàn bộ request hoặc một snapshot lớn.
4. **Cancellation/deadline:** quy định task bị hủy có được rút khỏi hàng đợi, cleanup tài nguyên và bỏ tham chiếu ở thời điểm nào.
5. **Shutdown:** đóng pool theo vòng đời service và xử lý những task chưa được chạy, thay vì để queue sống mãi.
6. **Giới hạn kích thước bản ghi:** `10` task đang chờ vẫn có thể ngốn nhiều bộ nhớ nếu mỗi task giữ một payload 1 GiB.

`CompletableFuture` cũng có thể giữ kết quả, exception, stage/callback hoặc nguồn upstream cho tới khi các quan hệ cần thiết kết thúc. Một future đã hoàn tất không mặc nhiên giữ mọi nguồn đầu vào mãi mãi, nhưng **giữ một collection hàng triệu future** hoặc callback capture dữ liệu lớn vẫn là nguy cơ rõ ràng. Không chỉ cần “task hoàn tất”, mà cần kiểm tra những **registry/list** nào còn giữ handle của task.

## 13. Weak, soft, phantom reference: công cụ có giới hạn

Java có các dạng tham chiếu ngoài strong reference:

| Loại | Đặc điểm khái quát | Khi nào cân nhắc |
| --- | --- | --- |
| **Strong** | Giữ object reachable theo đường tham chiếu thông thường | Dữ liệu còn thuộc quyền sở hữu và còn cần sử dụng |
| **`WeakReference<T>`** | Không tự ngăn GC thu object khi chỉ còn quan hệ weak phù hợp | Mapping metadata không sở hữu object, công cụ quan sát tham chiếu |
| **`SoftReference<T>`** | Chính sách thu hồi phụ thuộc áp lực bộ nhớ/runtime | Không nên dùng thay ngân sách cache rõ ràng |
| **`PhantomReference<T>`** | Thường phối hợp `ReferenceQueue` để theo dõi giai đoạn sau khi không còn reachable theo loại thích hợp; `get()` không lấy lại referent | Cơ chế cleanup nâng cao, không dành cho truy cập object thông thường |

**Weak reference không phải phương thuốc cho mọi leak:**

- Nếu còn **strong reference** từ nơi khác, đối tượng không tự biến mất chỉ vì cũng có một `WeakReference`.
- Nếu chỉ giữ weak reference tới dữ liệu cần thiết cho thuật toán, GC có thể thu nó vào thời điểm không kiểm soát; chương trình phải xử lý việc `get() == null`.
- `WeakHashMap` dùng key weak, nhưng value vẫn strong; nếu **value tham chiếu ngược tới key**, một đường strong có thể giữ key sống, làm mục đích weak-key thất bại.
- Không nên dùng `SoftReference` để tự điều tiết cache theo RAM thay cho chính sách `maxEntries/maxBytes/TTL` và phép đo thực tế.
- Cleanup phụ thuộc finalization là một chiến lược nguy hiểm; **không dựa vào `finalize()`** để đảm bảo release tài nguyên hay thời gian hoàn tất. Với tài nguyên cần đóng, chọn API đóng xác định và có thể kiểm thử.

GC có quyền quyết định khi nào thu object eligible, và một phép kiểm tra `weak.get() == null` **không được bảo đảm** xảy ra trong thời gian cố định. Do đó, kiểm thử vòng đời không nên gọi `System.gc()` rồi khẳng định trong X mili giây referent phải biến mất.

## 14. Java heap khác native/off-heap và tài nguyên phải đóng

Không phải mọi byte của một ứng dụng Java đều nằm trong Java heap. Các vùng có thể bao gồm:

- **Heap:** object, mảng, cấu trúc collection do JVM quản lý.
- **Direct byte buffers:** vùng native backing phục vụ I/O hoặc thao tác gần native.
- **Mapped files:** vùng ánh xạ bộ nhớ tệp, thường qua API `MappedByteBuffer` hoặc công nghệ tương ứng.
- **Thread stacks và các vùng JVM khác:** bộ nhớ cho thread, metadata, code cache, GC và runtime.
- **Thư viện native:** cấp phát riêng không nhất thiết được tính trong chỉ số heap.

Đối với `FileInputStream`, `Files.lines`, JDBC connection, cursor, file channel hoặc các tài nguyên tương tự, dùng **`try-with-resources`** khi API hỗ trợ `AutoCloseable`:

```java
try (java.util.stream.Stream<String> lines =
         java.nio.file.Files.lines(
             java.nio.file.Path.of("events.ndjson")
         )) {
    long count = lines.filter(line -> !line.isBlank()).count();
    System.out.println(count);
}
```

`Stream` lấy từ `Files.lines` cần đóng để giải phóng tài nguyên gắn với việc đọc. Còn một `Stream` dựng trên `List` không nhất thiết nắm tài nguyên I/O. Việc đóng tài nguyên **khác** với GC thu object heap, dù cả hai cùng là phần của quản lý vòng đời.

Với `ByteBuffer.allocateDirect`, Java 17 không cung cấp một `close()` phổ thông ngay trên `ByteBuffer`; việc thu hồi backing native có cơ chế riêng và không nên giả định nó xảy ra lập tức khi biến local ra khỏi phạm vi. Nếu cần kiểm soát vòng đời native chặt, hãy chọn API/thư viện có hợp đồng cấp phát và đóng rõ, phù hợp phiên bản JDK mục tiêu. Không đề xuất ép gọi API nội bộ của JVM để unmap/free trực tiếp như một giải pháp portable.

**RSS tăng mà heap dump không tăng** là lý do để điều tra native allocation, thread stacks, direct buffer hoặc memory mapping — không phải bằng chứng rằng GC heap bị lỗi.

## 15. Snapshot, tính bất biến và nguy cơ chia sẻ cấu trúc quá lâu

Một **snapshot bất biến** giúp nhiều consumer đọc cùng dữ liệu mà không lo bị sửa lén. Nhưng bất biến không có nghĩa miễn phí về thời gian sống: nếu một cache hoặc một job giữ snapshot cũ, **toàn bộ phần dữ liệu còn reachable từ snapshot** có thể phải sống theo.

Ví dụ một tập cảm biến `Float64Array`/Java `double[]` có 2 triệu giá trị sẽ chứa:

```text
2.000.000 × 8 byte = 16.000.000 byte (16 MB payload)
```

Nếu giữ 100 bản sao độc lập thì riêng payload khoảng **1,6 GB** trước các metadata khác. Nếu dùng **structural sharing**, nhiều phiên bản có thể chia sẻ vùng dữ liệu không đổi, tiết kiệm cấp phát; nhưng chỉ cần một phiên bản cũ vẫn còn được giữ, những node/chunk mà nó tham chiếu **cũng không thể được loại bỏ**, dù phiên bản mới đã thay đổi.

Các nguyên tắc:

1. Định nghĩa **số phiên bản cần giữ**, TTL, giới hạn byte và nhu cầu audit/undo rõ ràng.
2. Nếu một consumer cần snapshot 5 phút, đừng giữ nó qua 5 ngày bằng một callback hoặc cache không hạn mức.
3. Nếu chia sẻ dữ liệu mutable, phải xác định quyền ghi; việc lưu lại một `subList` hay một view tới buffer lớn vừa gây aliasing vừa kéo dài retention.
4. Khi trả kết quả cho API, chọn **bản ghi nhỏ chỉ chứa trường cần thiết** thay vì trả reference tới toàn bộ source snapshot.
5. Nếu consumer cần truy vấn lại dữ liệu lịch sử, xem xét **lưu trữ bền vững theo phiên bản** thay vì giữ mọi snapshot trong RAM.

Phải cân bằng **chi phí copy** với **chi phí retention**. Tránh copy một buffer 1 GB cho mọi bước không đồng nghĩa nên giữ một view 1 KB tới buffer đó vô hạn.

## 16. ECS và vòng đời của entity, component, chunk

Trong **Entity Component System**, entity thường có ID/handle, component là dữ liệu và system xử lý các tập component. Một cấu trúc ECS có thể dùng:

- **Sparse set:** `sparse[entityIndex] → denseIndex`, cùng các dãy dense entity/component.
- **Archetype/chunk:** nhóm entity có cùng tập loại component, đặt các cột liên quan trong các vùng theo batch.
- **Bảng định vị:** ánh xạ handle tới `(archetype, chunk, row)`.

Hai loại lỗi cần phân biệt:

**Sai ánh xạ:** entity bị xóa/swap-remove nhưng một system còn giữ `denseIndex` cũ; nó có thể đọc/ghi nhầm entity khác. Đây là lỗi **tính đúng**, không chỉ retention.

**Giữ chunk ngoài ý muốn:** renderer, listener, command buffer hoặc một snapshot lịch sử vẫn giữ tham chiếu tới chunk cũ, khiến GC không thu hồi dữ liệu sau khi hàng/chunk đã được thay thế. Đây là lỗi **vòng đời tham chiếu**.

Một pipeline ECS an toàn nên ghi rõ:

```text
Pha 1: chọn chunk và xác nhận quyền đọc/ghi
Pha 2: system xử lý vùng đang sở hữu
Pha 3: đồng bộ và áp dụng structural changes
Pha 4: công bố snapshot mới hoặc kết quả rút gọn
Pha 5: bỏ handle/view/chunk cũ không còn được dùng
```

Nếu nhiều worker xử lý các chunk song song, mỗi task đang chờ có thể capture một chunk; phải giới hạn số task đang chờ và có cơ chế hủy khi world/frame đổi phiên bản. Không nên đưa **toàn world snapshot** vào mỗi task nếu nó chỉ cần một dãy component.

Sử dụng SoA có thể giảm object overhead và cải thiện locality; tuy nhiên **một mảng primitive lớn vẫn có thể bị giữ lại nguyên vẹn** bởi một view, closure hoặc cache. Ít object hơn không đồng nghĩa tự động không còn memory leak.

## 17. Xử lý theo lô: một hợp đồng bộ nhớ có giới hạn

Với dữ liệu lớn, xử lý theo lô giúp mỗi batch có vòng đời dễ quản lý:

```mermaid
flowchart TD
    A["Nguồn đọc có backpressure"] --> B["Batch tối đa B bản ghi"]
    B --> C["Validate và tính"]
    C --> D["Summary / kết quả rút gọn"]
    D --> E["Sink / commit"]
    E --> F["Release reference tới batch"]
    F --> A
```

Để pipeline **thật sự có giới hạn bộ nhớ**, cần giới hạn:

| Thành phần | Ngân sách điển hình | Nếu không giới hạn |
| --- | --- | --- |
| Buffer đọc và một bản ghi | `maxChunkBytes`, `maxRecordBytes` | Một dòng/record cực lớn có thể chiếm nhiều RAM |
| Batch đã giải mã | `maxBatchRows` và kích thước mỗi record | Giữ nhiều object và payload quá mức |
| Batch đang xử lý đồng thời | `maxInFlightBatches` | Producer tạo task nhanh hơn consumer |
| State tổng hợp | `maxKeys`, `maxBytes` hoặc external aggregation | Map nhóm theo khóa tăng không giới hạn |
| Cache summary | `maxEntries`, TTL hoặc ngân sách byte | Kết quả cũ giữ lại mãi |
| Snapshot lịch sử | Số phiên bản và thời gian giữ | Mỗi phiên bản cũ tiếp tục giữ chunk/node |

**Công thức ước lượng** cho phần bộ nhớ ứng dụng:

```text
memoryPeak ≈ readerBuffers + maxRecordBytes
           + maxInFlightBatches × batchMemory
           + aggregateState + cacheMemory + runtimeOverhead
```

Đây là công thức lập ngân sách, không phải số byte RSS đo chính xác. Chi phí object sau giải mã có thể lớn hơn payload JSON trên đĩa. Muốn tổng hợp theo khóa cho một tập rất lớn, có thể cần partition/external sort thay vì giữ tất cả key trong `HashMap`.

**Backpressure** giúp không sinh thêm batch khi consumer đang bận. Nhưng nếu một consumer đã hoàn tất rồi vẫn giữ reference trong `completedJobs` không giới hạn, pipeline vẫn có thể leak dù số batch **đang chạy** luôn nhỏ. Vì vậy, phải quan sát cả **active**, **queued** và **completed-but-retained**.

## 18. Quy trình chẩn đoán trên Java/JVM

Khi một service xuất hiện heap usage hoặc RSS tăng sau nhiều lượt tải, hãy điều tra có hệ thống:

1. **Mô tả điều kiện tái hiện:** số request/batch, kích thước dữ liệu, phiên bản JDK, giới hạn heap, số worker, đường đọc/ghi.
2. **Đo theo thời gian:** heap used/committed, RSS, allocation rate, GC pause, kích thước queue, cache, listener và số job hoàn tất.
3. **So giai đoạn tải tương đương:** xem số object còn sống có tăng theo số lượt xử lý đã xong hay chỉ tăng theo concurrency thực.
4. **Lấy heap histogram/dump khi phù hợp:** xác định những loại `byte[]`, `ArrayList`, `HashMap`, callback hoặc task đang chiếm phần lớn bộ nhớ.
5. **Xem đường tới GC roots:** một object có retained size lớn thường bị giữ bởi một tập entry, listener, class static hoặc thread context. Tìm **dominator** hoặc đường strong-reference thực tế; đừng chỉ thấy object lớn rồi đổ lỗi cho lớp tạo nó.
6. **Kiểm tra heap và native riêng:** nếu native/RSS tăng mà heap ổn định, điều tra direct buffers, thread stacks, mmap và thư viện native.
7. **Tạo đối chứng:** tắt cache debug, đóng subscription, giới hạn queue hoặc trả summary thay batch; so các chỉ số sau cùng workload.
8. **Viết test hợp đồng vòng đời** và đo lại; không coi việc tăng `-Xmx` là sửa lỗi.

Một số công cụ thường dùng trên JVM:

| Công cụ/nguồn số liệu | Công dụng | Thận trọng |
| --- | --- | --- |
| **JFR (Java Flight Recorder)** | Theo dõi allocation, GC, thread, sự kiện hoạt động | Cần cấu hình ghi đúng giai đoạn, chi phí theo cấu hình |
| **JDK Mission Control / heap analyzer** | Quan sát sự kiện JFR, phân tích đối tượng hoặc snapshot tùy công cụ | Không mọi sự kiện đều chỉ ra root giữ object |
| **`jcmd`** và heap histogram | Nhận diện loại object đang được giữ | Một số thao tác có thể gây safepoint hoặc ảnh hưởng latency |
| **Heap dump + dominator tree** | Truy đường tham chiếu và retained size | Tệp có thể rất lớn, chứa dữ liệu nhạy cảm; cần bảo vệ và kiểm soát quyền |
| **Native Memory Tracking** nếu bật/phù hợp | Ước lượng một số nhóm cấp phát native của JVM | Không theo dõi tất cả cấp phát của thư viện native bên thứ ba |
| **Metrics ứng dụng** | Cache size, queue length, số listener, snapshot age | Nên ghi chỉ số có ích, không log toàn bộ payload |

**Không bật mọi profiler ở production một cách vô điều kiện.** Heap dump có thể tạm dừng hoặc làm tăng tải, và có thể chứa chuỗi người dùng, token hoặc nội dung nghiệp vụ. Phải thực hiện theo quy trình vận hành được phê duyệt.

### Khi đọc retained-size report

**Shallow size** gần đúng kích thước chính object đó; **retained size** là lượng bộ nhớ có thể trở nên thu hồi được nếu object bị loại cùng những object chỉ còn reachable thông qua nó, theo đồ thị đang phân tích. Một `Map` có shallow size nhỏ nhưng retained size lớn khi nó là đường giữ duy nhất của hàng nghìn `byte[]`.

Đừng kết luận một object “sở hữu” theo nghiệp vụ toàn bộ retained graph chỉ vì nó là dominator kỹ thuật. Mục tiêu là tìm **nơi kéo dài vòng đời không cần thiết** và thay đổi hợp đồng tham chiếu.

## 19. Kiểm thử vòng đời mà không trông chờ GC chạy theo ý muốn

Một kiểm thử tốt thường kiểm tra **hành vi giữ/nhả theo hợp đồng**, không ép dự đoán khi nào GC thu:

| Tình huống | Điều kiện mong đợi |
| --- | --- |
| Xử lý 1.000 batch | Cache summary không vượt `maxEntries`; không có danh sách full batch tăng vô hạn |
| Gặp lỗi giữa batch | `finally` đóng tài nguyên và bỏ tham chiếu theo vòng đời được quy định |
| Đăng ký rồi đóng listener | Số subscription giảm; callback không nhận sự kiện sau thời điểm hủy theo hợp đồng |
| Thực hiện nhiều request trên thread pool | `ThreadLocal` được `remove` hoặc reset theo chính sách |
| Hủy task trước khi chạy | Task được loại khỏi queue nếu API hỗ trợ và nguồn dữ liệu không còn bị giữ bởi registry |
| Một view 100 byte từ buffer 1 GiB | Quyết định có cho phép giữ backing 1 GiB không; copy khi cần tách vòng đời |
| Caller sửa `byte[]` sau khi tạo Event | Event vẫn chứa dữ liệu snapshot cũ nếu hợp đồng dùng defensive copy |
| Kết quả bị cache theo version | Phiên bản cũ được loại theo TTL/chính sách, không dùng để thay dữ liệu hiện hành |
| Một entity ECS bị xóa | Handle cũ không tác động entity mới, chunk cũ không bị job đã hủy giữ vô hạn |
| Quá nhiều batch chờ | Producer gặp backpressure/rejection theo giới hạn đã thiết kế |

Ví dụ một kiểm thử hành vi nhỏ cho lớp ở mục 6:

```java
RetentionDemo.BoundedProcessor processor =
    new RetentionDemo.BoundedProcessor(2);

for (int i = 0; i < 100; i++) {
    RetentionDemo.Event event =
        new RetentionDemo.Event("E-" + i, i, new byte[1024]);
    processor.process("B-" + i, java.util.List.of(event));
    if (processor.retainedSummaries() > 2) {
        throw new AssertionError("Cache vượt số entry cho phép");
    }
}
```

Đoạn kiểm thử này phải được biên dịch cùng lớp `RetentionDemo` trong cùng package (các nested class/method ở ví dụ có quyền truy cập mặc định). Nó xác nhận **giới hạn số entry**, không chứng minh live bytes giảm đúng một số nào. Một bài test memory regression nghiêm túc có thể bổ sung heap histogram sau một workload chuẩn hóa, nhưng không nên assert “gọi `System.gc()` xong trong 100 ms mọi weak reference đều null”.

### Bài học quan trọng về `System.gc()`

`System.gc()` chỉ là một lời **gợi ý** theo chính sách JVM, không phải cam kết GC chạy lập tức hay giải phóng RSS. Gọi nó trong mỗi request để “khắc phục leak” có thể làm tăng pause và CPU mà không xử lý bất kỳ strong reference nào còn tồn tại.

## 20. Những sai lầm thường gặp

1. **Cho rằng có GC thì không thể leak:** object còn reachable từ root sẽ không được xem là rác chỉ vì nghiệp vụ không dùng nữa.
2. **Cho rằng ra khỏi scope là được giải phóng ngay:** dữ liệu có thể còn được cache, callback hoặc task giữ.
3. **Chỉ nhìn RSS mà kết luận object leak:** heap committed, native memory và thread stack có vòng đời khác nhau.
4. **Giữ mọi input batch để debug:** một registry nhỏ ở code có thể giữ hàng GB payload gián tiếp.
5. **Cache không có giới hạn/TTL/revision:** số entry và tuổi dữ liệu tăng không kiểm soát.
6. **Cho rằng `WeakReference` tự sửa mọi retention:** strong reference khác vẫn giữ object; weak object có thể biến mất không đúng lúc cần.
7. **Giữ `subList` nhỏ từ danh sách rất lớn:** view có thể giữ backing storage lâu hơn dự kiến.
8. **Giữ `ByteBuffer.slice` nhỏ của direct buffer rất lớn:** view có thể kéo dài vòng đời vùng native backing.
9. **Đăng ký listener nhưng quên unsubscribe:** closure capture snapshot/service lớn và làm dữ liệu sống theo event bus.
10. **Đặt request context trong `ThreadLocal` mà không `remove`:** thread pool giữ state qua nhiều request.
11. **Dùng hàng đợi vô hạn để “không mất job”:** tốc độ producer cao hơn consumer làm hàng đợi và payload tăng mãi.
12. **Gọi `cancel` rồi giả định mọi tham chiếu đã biến mất:** task có thể còn đang chạy hoặc bị registry/future khác giữ.
13. **Đánh đồng đóng file với thu hồi mọi object:** close giải phóng tài nguyên theo API, nhưng object vẫn có thể reachable.
14. **Giữ snapshot bất biến vô hạn:** immutability bảo vệ thay đổi ngoài ý muốn, không giải quyết thời gian sống.
15. **Giảm số object bằng SoA rồi bỏ qua vòng đời mảng:** một view/callback vẫn có thể giữ cả mảng primitive lớn.
16. **Gọi `System.gc()` như cách chữa leak:** không làm mất strong reference, lại có thể tăng độ trễ.
17. **Chỉ đo allocation rate:** object được tạo nhanh và chết nhanh có thể ít gây retention hơn vài object khổng lồ sống mãi.
18. **Giải quyết bằng tăng heap mà không tìm GC-root path:** chỉ kéo dài thời gian trước khi chạm giới hạn.

## 21. Bài tập vận dụng

Một dịch vụ phân tích học trực tuyến xử lý **50.000 batch hoạt động mỗi ngày**. Mỗi batch có trung bình 2.000 sự kiện. Sự kiện chứa `studentId`, `courseId`, `durationMs` và một `byte[] rawPayload` phục vụ debug; trung bình payload là **512 byte/sự kiện**. Dịch vụ tính tổng thời gian học theo khóa, ghi summary ra nơi lưu trữ, nhưng đôi khi heap tăng sau vài ngày.

Hãy thực hiện:

1. **Tính dung lượng:** chỉ tính payload thô trong một batch và trong một ngày, theo giả định mọi sự kiện có đúng 512 byte. Ghi rõ đây chưa phải heap footprint đầy đủ.
2. **Vẽ đồ thị giữ dữ liệu:** một singleton `DebugHistory` chứa `Map<batchId, List<Event>>`; một dashboard giữ callback capture batch cuối; một executor queue chứa 200 task chưa chạy. Chỉ ra các GC root và đường tham chiếu tới `rawPayload`.
3. **Phân loại:** mục nào là retained object có chủ đích, mục nào là unintended retention, mục nào là tài nguyên off-heap cần đóng? Không coi mọi lần tăng RSS là bằng chứng heap leak.
4. **Thiết kế luồng mới:** `stream → parser → validate → batch → aggregate → sink`. Chọn giới hạn bản ghi, batch, in-flight task, aggregate keys và cache summary.
5. **Chọn hợp đồng snapshot:** dữ liệu thô cần giữ bao lâu để debug? Nếu giữ một mẫu nhỏ, phải chọn và sao chép payload nào để không vô tình giữ cả buffer lớn của nguồn.
6. **Viết API quản lý listener:** đăng ký, trả `AutoCloseable` và đóng khi dashboard ngừng dùng; kiểm tra callback không còn được giữ bởi event bus.
7. **Thiết kế kiểm thử:** chạy nhiều batch, kiểm tra `maxEntries`, queue size, subscriber count, lỗi/timeout và quyền sở hữu buffer mà **không** assert thời điểm GC thu.
8. **Đề xuất profiling:** chỉ số heap/live set, allocation, retained graph, native memory và hành vi sau khi tắt chức năng DebugHistory. Nêu các điều kiện benchmark cần giống nhau.
9. **Liên hệ ECS/SoA:** nếu dữ liệu học tập được lưu theo cột để xử lý SIMD/batch, những view và phiên bản snapshot nào có thể giữ cả cột cũ?

**Gợi ý kiểm tra phép tính:** một batch có `2.000 × 512 = 1.024.000 byte` payload (khoảng **1,024 MB thập phân**). Trong một ngày, `50.000 × 1.024.000 = 51.200.000.000 byte`, tức **51,2 GB thập phân** payload. Đây là khối lượng dữ liệu đi qua hệ thống, **không phải bộ nhớ RAM cần giữ cùng lúc** nếu xử lý theo lô và release đúng. Nếu `DebugHistory` giữ mọi batch không giới hạn, khối lượng này có thể trở thành dữ liệu còn reachable, cộng thêm overhead object/collection.

**Ghi nhớ:** GC chỉ thu những object không còn reachable theo cơ chế của runtime; nó **không biết** khi nào một dữ liệu đã hết giá trị nghiệp vụ. Hãy thiết kế vòng đời tham chiếu như một phần của hợp đồng: ai sở hữu, ai được giữ, giới hạn bao lâu, lúc nào phải bỏ tham chiếu hoặc đóng tài nguyên. Cache giới hạn, subscription có hủy, `ThreadLocal.remove()`, queue có backpressure và batch release rõ ràng thường giải quyết vấn đề tốt hơn việc tăng heap hay gọi GC thủ công. Khi dữ liệu được tổ chức cho locality, ECS hoặc SIMD, vẫn phải kiểm soát snapshot/view/chunk để việc tối ưu tốc độ không kéo theo giữ bộ nhớ ngoài ý muốn.
