# Tương tác với khóa, identity hash code và garbage collector

> **Chương:** Object header nhỏ gọn — **JAVA_VERSION_JAVA24**. Bài học giải thích **Compact Object Headers** của HotSpot và tác động tới **khóa/monitor**, **mã băm định danh** (*identity hash code*) và **garbage collector (GC)**. Trọng tâm là các cơ chế vẫn có giá trị khi nâng cấp JDK, thay vì coi bố cục bộ nhớ bên trong JVM là một phần của hợp đồng ngôn ngữ Java.

**Cập nhật phiên bản (tháng 11/2026):** Trong **JDK 24**, Compact Object Headers là **tính năng thử nghiệm, JEP 450**, phải bật `-XX:+UnlockExperimentalVMOptions -XX:+UseCompactObjectHeaders`. Trong **JDK 25–26**, **JEP 519** đưa tính năng thành **product feature** nhưng **tắt mặc định**, chỉ cần `-XX:+UseCompactObjectHeaders` để bật. Kể từ **JDK 27**, **JEP 534** bật compact headers **theo mặc định**; có thể tạm tắt bằng `-XX:-UseCompactObjectHeaders`, tuy nhiên Oracle cho biết tùy chọn tắt dự kiến sẽ bị deprecated rồi loại bỏ trong một bản tương lai. Đây là **tùy chọn nội bộ HotSpot, không phải Java preview API**: không dùng `--enable-preview`.

## 1. Mục tiêu và điều kiện học

Sau bài học, bạn có thể:

1. So sánh object header truyền thống với header 64-bit và giải thích vì sao đối tượng nhỏ có thể tiết kiệm bộ nhớ.
2. Nêu vai trò của **class pointer**, **lock bits**, **identity hash code**, **GC age** và thông tin hỗ trợ **GC forwarding**.
3. Phân biệt hoạt động của Java monitor với cấu trúc dữ liệu nội bộ lưu trạng thái khóa; hiểu `synchronized` và `wait/notify` vẫn giữ ngữ nghĩa.
4. Giải thích vì sao `System.identityHashCode()` không phải địa chỉ bộ nhớ và phải ổn định khi GC di chuyển đối tượng.
5. Nhận diện tác động tới mật độ đối tượng trong heap, băng thông/cache CPU, công việc GC và giới hạn khoảng **4 triệu class** của cách mã hóa class pointer.
6. Chạy mã Java không phụ thuộc JVM internals để kiểm tra locking và identity; biết thiết lập thử nghiệm **có/không có compact headers** trên đúng JDK.
7. Đo footprint và hành vi GC bằng công cụ JDK, đồng thời tránh kết luận hiệu năng chỉ từ một bảng kích thước lý thuyết.

**Yêu cầu môi trường:** HotSpot 64-bit trong JDK 24+ nếu muốn thử tùy chọn header, và biết `Object`, `synchronized`, `System.identityHashCode`, GC cơ bản. Công cụ `javac`, `java`, `jcmd` và JFR có sẵn trong JDK đầy đủ; không cần thêm thư viện ngoài cho các ví dụ chính.

## 2. Vì sao object header quan trọng?

Mỗi đối tượng Java trong heap không chỉ chứa các field của ứng dụng. HotSpot còn giữ **header** để biết đối tượng thuộc class nào, hỗ trợ định danh, đồng bộ và quản lý bộ nhớ.

Trên HotSpot 64-bit với **compressed class pointers** kiểu truyền thống, phần đầu một object thông thường có:

- **Mark word:** khoảng **8 byte**, lưu các thông tin về trạng thái khóa, identity hash code, tuổi đối tượng và các bit VM khác.
- **Class word:** khoảng **4 byte**, lưu con trỏ class đã nén (*narrow Klass pointer*).
- **Header tổng cộng: 12 byte** (chưa kể field và phần đệm căn chỉnh).

Nếu class pointer không nén trong bố cục cũ, header có thể lên **16 byte**. Mảng còn phải biểu diễn **độ dài**, thường thêm một từ 4 byte ngoài các thành phần trên. Kích thước thực tế luôn phụ thuộc cách căn chỉnh và các cờ VM.

**Compact Object Headers** kết hợp metadata thành **một header 64-bit (8 byte)** trên HotSpot 64-bit. Mục tiêu không phải xóa bỏ chức năng của header, mà là **mã hóa hiệu quả hơn**.

~~~text
HotSpot 64-bit truyền thống (ví dụ compressed class pointer):
┌──────────────────────────────┬──────────────────┬───────────────┐
│ Mark word (8 byte)           │ Class word (4 B) │ Fields, pad   │
└──────────────────────────────┴──────────────────┴───────────────┘
           12 byte header

Compact Object Headers:
┌─────────────────────────────────┬───────────────┐
│ Compact header (8 byte)         │ Fields, pad   │
│ klass / hash / lock / age / GC   │               │
└─────────────────────────────────┴───────────────┘
          8 byte header
~~~

**Lưu ý:** Đây là sơ đồ khái niệm, không phải hình biểu diễn các bit chính xác cho mọi phiên bản VM. Không dựa vào sơ đồ để đọc/ghi raw memory bằng `Unsafe` hoặc JNI.

### Header nhỏ hơn có nghĩa object nào cũng nhỏ hơn 4 byte?

**Không.** JVM còn căn chỉnh kích thước allocation, thông thường theo bội **8 byte** trên nền tảng phổ biến.

Ví dụ **minh họa**, giả định HotSpot 64-bit, object alignment 8 byte, compressed references và không có field ẩn đặc biệt:

| Đối tượng | Header 12 B + payload | Kích thước căn chỉnh cũ | Header 8 B + payload | Kích thước căn chỉnh mới |
|---|---:|---:|---:|---:|
| `new Object()` | `12 + 0` | **16 B** | `8 + 0` | **8 B** |
| `Pair(int x, int y)` | `12 + 8` | **24 B** | `8 + 8` | **16 B** |
| Đối tượng có một field `int` | `12 + 4` | **16 B** | `8 + 4` | **16 B** |
| `int[3]` | `12 + 4 độ dài + 12 dữ liệu` | **32 B** | `8 + 4 độ dài + 12 dữ liệu` | **24 B** |

Những con số trên là **ví dụ theo giả định**, không phải bảo đảm kích thước từ Java Language Specification. Với nhiều object chứa field khác nhau, kết quả còn phụ thuộc **field layout**, reference compression, object alignment, mảng và JVM build.

Một chương trình tạo nhiều object nhỏ có thể tiết kiệm đáng kể; chương trình giữ ít object nhưng có **mảng nguyên thủy rất lớn** sẽ hưởng lợi ít hơn tính theo phần trăm heap. Không lấy mức “giảm 4 byte header” để trừ thẳng `4 × số object` rồi coi đó là số tiết kiệm thực tế.

## 3. Compact header vẫn phải lưu những thông tin gì?

Một header nhỏ gọn vẫn cần đáp ứng các tác vụ của VM:

| Thành phần logic | Tác dụng |
|---|---|
| **Compressed class pointer** | Để JVM nhận biết metadata của class, phục vụ kiểm tra kiểu, dispatch, reflection và GC. |
| **Identity hash code** | Cất mã định danh khi JVM đã tạo nó cho đối tượng theo chính sách implementation. |
| **Lock/tag bits** | Biểu diễn trạng thái liên quan lightweight lock hoặc inflated monitor. |
| **GC age** | Hỗ trợ thông tin tuổi đối tượng trong một số generational GC. |
| **GC forwarding/marker** | Giúp GC nhận biết trạng thái đối tượng trong một số bước di chuyển/copy. |
| **Bit dự trữ** | Để VM phát triển bố cục mới trong tương lai. |

Thiết kế compact header mã hóa **class pointer hẹp hơn** so với compressed class pointer 32-bit truyền thống, sử dụng một phần bit của mark word. Hệ quả vận hành là một **giới hạn khoảng 4 triệu class phân biệt đang được nạp** trong chế độ này, được Oracle GC Tuning Guide nêu rõ. Phần lớn ứng dụng sẽ không gần mức đó, nhưng các hệ thống tạo rất nhiều class động/proxy cần theo dõi.

**Không đồng nhất ba loại số:** `System.identityHashCode()` là số nguyên do JVM cấp cho **một đối tượng**, con trỏ class mô tả **loại của đối tượng**, còn tag/lock bits liên quan **trạng thái đồng bộ**. Chúng có vai trò khác nhau; không dùng identity hash để suy ra địa chỉ hoặc trạng thái lock.

## 4. Sự tương tác với `synchronized` và Java monitor

Mỗi **đối tượng có danh tính** (*identity object*) có thể tham gia monitor locking. Về mặt ngôn ngữ, hai thread muốn vào cùng một monitor vẫn phải đồng bộ đúng quy tắc: chỉ một thread giữ monitor tại một thời điểm (cho phép thread giữ lock đi vào lại — *reentrant*).

~~~java
Object lock = new Object();

synchronized (lock) {
    // Critical section: ngữ nghĩa không đổi vì compact headers.
}
~~~

Cơ chế lưu thông tin nội bộ có thể thay đổi đáng kể:

1. **Lightweight locking:** VM dùng trạng thái khóa gọn, thường chỉ cập nhật một số bit/tag thích hợp thay vì sao chép cả header vào stack như các cơ chế lịch sử.
2. **Khi có tranh chấp hoặc thao tác monitor đặc biệt:** VM có thể cần **inflated monitor**, một cấu trúc đồng bộ bên ngoài header để quản lý ownership/queue/waiters.
3. **Header biểu thị trạng thái liên quan monitor**, còn thông tin chi tiết về owner/waiters có thể được lưu trong các cấu trúc VM riêng. JDK 27 còn bật **Object Monitor Table** mặc định (JDK-8379782); không nên giả định header luôn chứa trực tiếp một con trỏ monitor cố định.
4. Sau khi khóa được giải phóng và khi VM deflate monitor, lớp Java vẫn dùng cùng đối tượng — bản thân source không phải đổi.

~~~mermaid
flowchart TD
    A["Object với header 64-bit"] --> B{"Truy cập synchronized?"}
    B -->|"Không"| C["Thực thi bình thường"]
    B -->|"Có, lock nhẹ"| D["Thao tác trên lock/tag bits"]
    D --> E{"Có tranh chấp / wait / đường đi cần monitor?"}
    E -->|"Không"| F["Thoát critical section, unlock"]
    E -->|"Có"| G["Có thể dùng inflated monitor<br/>thông tin quản lý ở VM"]
    G --> H["Đánh thức/chờ/tranh chấp theo ngữ nghĩa Java"]
    H --> F
~~~

### Những điều KHÔNG thay đổi

- `synchronized` vẫn cung cấp **mutual exclusion** và các quan hệ **happens-before** theo Java Memory Model.
- `Object.wait()` vẫn yêu cầu thread đang giữ đúng monitor; nó nhả monitor trong lúc chờ rồi tranh chấp lấy lại trước khi tiếp tục.
- `notify()/notifyAll()` vẫn yêu cầu giữ monitor, không đảm bảo thread vừa được thông báo lập tức chạy trước thread khác.
- `IllegalMonitorStateException` vẫn xảy ra khi gọi `wait/notify` mà không sở hữu monitor.
- Khóa Java vẫn có thể bị tranh chấp nặng. **Header nhỏ hơn không tự làm critical section nhanh hơn** hoặc biến lệnh đồng bộ thành lock-free.

### Kết hợp với virtual threads: hai thay đổi độc lập

Trong JDK 24, **JEP 491** cải thiện để virtual thread **không bị pin carrier chỉ vì giữ Java monitor thông thường**. Nhưng đó là thay đổi **khác** với JEP 450 về compact header.

| Tính năng | Mục tiêu |
|---|---|
| JEP 450 — Compact Object Headers | Giảm kích thước metadata mỗi object, điều chỉnh cách VM tương tác với class pointer, hash, lock và GC. |
| JEP 491 — Synchronize Virtual Threads without Pinning | Cho phép virtual threads chờ/giữ monitor trong Java mà không mặc định pin carrier do monitor. |

**Không kết luận** mọi ứng dụng nhiều virtual threads sẽ tăng tốc nhờ compact headers, hoặc thay `synchronized` bằng `ReentrantLock` chỉ vì header đã thay đổi. Hãy đo **lock contention**, thời gian monitor enter/wait và hiệu suất request thực tế.

## 5. Identity hash code: danh tính không đổi khi header thay đổi

### 5.1. `Object.hashCode()` khác `System.identityHashCode()`

- `Object.hashCode()` có thể được class **override** dựa vào nội dung field. Record thông thường sinh `hashCode()` theo các component.
- `System.identityHashCode(obj)` lấy **identity hash code** mà JVM dùng theo triển khai `Object.hashCode` mặc định, **bỏ qua override** của class.
- Hai đối tượng khác nhau **có thể trùng identity hash code**. Đây không phải định danh duy nhất tuyệt đối, không phải memory address và không phải khóa bảo mật.
- Giá trị identity hash của cùng một object phải được giữ **ổn định trong một lần thực thi JVM**, kể cả khi GC di chuyển nó.

~~~java
record Pair(int left, int right) {}

Pair a = new Pair(1, 2);
Pair b = new Pair(1, 2);

System.out.println(a.equals(b)); // true: record so sánh theo thành phần
System.out.println(a == b);       // false: hai đối tượng riêng
System.out.println(a.hashCode() == b.hashCode()); // true
// Không được giả định identityHashCode(a) != identityHashCode(b):
// collision được phép.
~~~

Đoạn code trên là **ví dụ đặt trong một phương thức Java**, không phải tệp độc lập. Sự khác nhau giữa **equality** và **identity** quan trọng hơn việc header dài 8 hay 12 byte.

### 5.2. Khi gọi identity hash, VM làm gì?

Trong bố cục thông thường, mark word có thể giữ identity hash code sau khi JVM tạo nó. Bố cục compact phải **dành đủ thông tin mã băm** song song với class pointer, GC age và lock state.

Một trình tự khái niệm:

~~~text
Đối tượng được cấp phát (chưa cần identity hash cụ thể)
   ↓
System.identityHashCode(obj)
   ↓
JVM tạo hoặc lấy identity hash, duy trì theo hợp đồng
   ↓
synchronized(obj), wait/notify, hoặc GC di chuyển object
   ↓
System.identityHashCode(obj) vẫn trả về cùng giá trị
~~~

Một số diễn giải cũ nói “hash luôn nằm ở địa chỉ đối tượng” hoặc “khi khóa thì mark word bị thay hết, hash mất đi”. **Không dùng những diễn giải đó để suy đoán hành vi JDK 24+**. VM bảo toàn metadata cần thiết dù trạng thái lock hoặc vị trí object thay đổi.

### 5.3. Tính ổn định không phải unique ID

Ví dụ các ứng dụng thường dùng `IdentityHashMap` khi muốn phân biệt hai **tham chiếu đối tượng**, không cần dựa vào giá trị `equals()`. Nhưng **bản đồ định danh** vẫn cần xử lý collision và so sánh identity nội bộ; không được tự dùng chỉ số `identityHashCode` làm khóa duy nhất tuyệt đối trong database, distributed tracing hay audit logs.

**Không đưa identity hash vào dữ liệu serialized để gắn vĩnh viễn với một business entity.** Khi deserialize hoặc tạo đối tượng ở một JVM khác, đó là object khác và có thể mang identity hash khác.

## 6. Ví dụ chạy được: khóa và identity hash không đổi ý nghĩa

Tạo tệp **`HeaderSemantics.java`**:

~~~java
import java.util.IdentityHashMap;
import java.util.Map;
import java.util.concurrent.CountDownLatch;

public class HeaderSemantics {

    record Pair(int x, int y) {}

    public static void main(String[] args) throws InterruptedException {
        Object monitor = new Object();
        int before = System.identityHashCode(monitor);

        CountDownLatch ready = new CountDownLatch(1);
        boolean[] released = {false}; // Chỉ truy cập dưới monitor.

        Thread waiter = Thread.ofPlatform()
                .name("monitor-waiter")
                .start(() -> {
                    synchronized (monitor) {
                        ready.countDown();
                        while (!released[0]) {
                            try {
                                monitor.wait(); // Nhả monitor khi đợi.
                            } catch (InterruptedException ex) {
                                Thread.currentThread().interrupt();
                                return;
                            }
                        }
                    }
                });

        ready.await();
        synchronized (monitor) {
            released[0] = true;
            monitor.notifyAll();
        }
        waiter.join();

        int after = System.identityHashCode(monitor);
        if (before != after) {
            throw new AssertionError("Identity hash đã thay đổi");
        }

        Pair a = new Pair(1, 2);
        Pair b = new Pair(1, 2);
        Map<Pair, String> identities = new IdentityHashMap<>();
        identities.put(a, "A");
        identities.put(b, "B");

        System.out.println("Identity hash ổn định: " + (before == after));
        System.out.println("a.equals(b): " + a.equals(b));
        System.out.println("a == b: " + (a == b));
        System.out.println("IdentityHashMap size: " + identities.size());
        System.out.println("Monitor wait/notify: hoàn thành");
    }
}
~~~

Biên dịch và chạy:

~~~shell
javac HeaderSemantics.java
java HeaderSemantics
~~~

Đầu ra mong đợi (không in số identity hash ngẫu nhiên):

~~~text
Identity hash ổn định: true
a.equals(b): true
a == b: false
IdentityHashMap size: 2
Monitor wait/notify: hoàn thành
~~~

**Vì sao `CountDownLatch` giúp ví dụ không mất tín hiệu?** Thread đợi gọi `ready.countDown()` **khi vẫn đang giữ `monitor`**, rồi đi tới `wait()`. Thread main chỉ có thể vào `synchronized(monitor)` để thông báo **sau khi** thread đợi nhả monitor. Do đó, trong đường đi bình thường không xảy ra tình huống main notify trước khi waiter bắt đầu đợi. Vòng `while` cũng bảo vệ trước *spurious wakeup*.

**Điều kiểm tra được:** `synchronized`, `wait/notify`, identity hashing và equality hoạt động đúng. Điều **chưa** kiểm tra được chỉ bằng stdout là số byte của header; mã nguồn Java thường **không có API chuẩn** để lấy raw layout của mọi object.

## 7. Tại sao GC phải quan tâm tới header?

Garbage collector quyết định object nào còn sống, gom/copy/di chuyển chúng và cập nhật tham chiếu cho đúng. Trong quá trình này, metadata đi kèm object cần được duy trì:

1. **Class metadata:** GC phải biết layout đối tượng để tìm các trường là reference, nhất là khi quét/copy heap.
2. **Age:** Với generational collectors, thông tin tuổi giúp quyết định thăng cấp hoặc các bước quản lý thế hệ.
3. **Identity hash:** Sau khi di chuyển object sang địa chỉ mới, `System.identityHashCode(obj)` phải còn giống trước.
4. **Lock/monitor state:** Object đang được đồng bộ không được mất quyền sở hữu lock, tính đúng của `wait/notify` hoặc thông tin contention chỉ vì GC di chuyển nó.
5. **Forwarding:** Khi copy/evacuate object, GC cần cơ chế biết bản mới ở đâu và cập nhật các tham chiếu; bố cục header có thể tham gia một số cơ chế forwarding.

~~~mermaid
flowchart LR
    A["Object O ở vùng heap cũ<br/>klass/hash/lock/age"] -->|"GC evacuate/copy"| B["Object O ở vùng heap mới"]
    B --> C["Các reference tới O<br/>được cập nhật"]
    B --> D["Vẫn cùng danh tính logic<br/>hash/monitor hợp lệ"]
    A -. "forwarding state / metadata<br/>do GC quản lý" .-> B
~~~

**Điểm then chốt:** 8-byte header làm **ít byte metadata hơn** phải tồn tại trên mỗi object; nhiều object có thể cùng trú trong cache line hoặc một vùng heap. Trong các workload nhiều object nhỏ, điều này có thể giảm **live-set footprint**, lượng dữ liệu GC phải đọc/copy và áp lực bộ nhớ. Nhưng không được coi số lần GC, pause time hoặc CPU giảm theo một tỷ lệ cố định vì:

- GC algorithm và workload khác nhau.
- Kích thước đối tượng/array, object alignment, reference density khác nhau.
- Memory occupancy, allocation rate, GC ergonomics và heap sizing ảnh hưởng ngưỡng collection.
- Các collector có đường xử lý riêng cho forwarding, barrier, metadata và monitor.

### GC nào hỗ trợ?

Compact headers là một cơ chế của **HotSpot**, không phải thuật toán GC mới. Phải đối chiếu **JDK build và collector** được sử dụng (G1, Parallel, Serial, ZGC, Shenandoah... nếu distribution hỗ trợ). Cùng một ứng dụng có thể thấy mức cải thiện khác nhau, hoặc có các ràng buộc cấu hình cụ thể.

Đừng mặc định một flag chạy thành công trên một JDK 64-bit sẽ được hỗ trợ y hệt trong mọi JVM implementation, architecture hoặc bản port/backport. Đối với các dịch vụ latency-sensitive, đo riêng **pause distribution**, **allocation rate** và **throughput** của collector đang chạy, không chỉ đo kích thước heap.

### Giới hạn số class được nạp

Do phần class pointer được nén chặt vào header, Oracle nêu giới hạn **khoảng 4 triệu class khác nhau được nạp** khi compact headers đang bật. Các hệ thống tạo nhiều class động theo request/tenant, code generation hoặc hàng loạt classloader cần đo lượng class nạp.

Có thể dùng:

~~~shell
jcmd <PID> VM.classloader_stats
~~~

và `-Xlog:class+load=info` khi cần phân tích sâu, đồng thời theo dõi metadata/metaspace. **Không** nhầm giới hạn số class với **giới hạn số object**: một class có thể có hàng triệu instance.

## 8. Bật/tắt compact headers đúng theo từng JDK

Kiểm tra runtime thực tế:

~~~shell
java --version
javac --version
~~~

| Phiên bản | Trạng thái | Lệnh bật | Lệnh chạy bố cục cũ |
|---|---|---|---|
| **JDK 24** | **JEP 450 — experimental, mặc định tắt** | `java -XX:+UnlockExperimentalVMOptions -XX:+UseCompactObjectHeaders ...` | `java ...` |
| **JDK 25** | **JEP 519 — product feature, mặc định tắt** | `java -XX:+UseCompactObjectHeaders ...` | `java ...` |
| **JDK 26** | Product feature, **mặc định tắt** | `java -XX:+UseCompactObjectHeaders ...` | `java ...` |
| **JDK 27** | **JEP 534 — bật mặc định** | `java ...` | `java -XX:-UseCompactObjectHeaders ...` |

**Lưu ý về phiên bản tương lai:** `-XX:-UseCompactObjectHeaders` vẫn dùng được trên JDK 27 để A/B và làm fallback, nhưng Oracle thông báo dự kiến **loại bỏ cách tắt này trong tương lai**. Không viết script production giả định cờ này sẽ tồn tại vĩnh viễn.

### Chạy ví dụ `HeaderSemantics` với hai bố cục

**JDK 24:**

~~~shell
javac HeaderSemantics.java
java HeaderSemantics
java -XX:+UnlockExperimentalVMOptions \
     -XX:+UseCompactObjectHeaders HeaderSemantics
~~~

**JDK 25 hoặc 26:**

~~~shell
javac HeaderSemantics.java
java HeaderSemantics
java -XX:+UseCompactObjectHeaders HeaderSemantics
~~~

**JDK 27:**

~~~shell
javac HeaderSemantics.java
java HeaderSemantics
java -XX:-UseCompactObjectHeaders HeaderSemantics
~~~

Các lệnh có dấu `\` xuống dòng dùng **Bash**; trên Windows PowerShell, đặt cả lệnh `java` trên một dòng. Chương trình vẫn phải in **cùng ngữ nghĩa** cho `synchronized`, `IdentityHashMap` và identity hash.

### Xác nhận giá trị flag thực sự

Trên Linux/macOS:

~~~shell
java -XX:+PrintFlagsFinal -version 2>&1 | grep UseCompactObjectHeaders
~~~

Với **JDK 24**, khi xem các tùy chọn thử nghiệm, có thể thêm unlock trước `-XX:+PrintFlagsFinal`:

~~~shell
java -XX:+UnlockExperimentalVMOptions \
     -XX:+PrintFlagsFinal -version 2>&1 | grep UseCompactObjectHeaders
~~~

Trong PowerShell:

~~~powershell
java -XX:+PrintFlagsFinal -version 2>&1 | Select-String UseCompactObjectHeaders
~~~

Cột giá trị cho biết `true`/`false`, nhưng **flag có thể không hiện ra** trong một số JVM build hoặc khi chưa mở nhóm thử nghiệm. Đừng tự suy ra một VM không có tính năng chỉ từ câu lệnh lọc không in gì; kiểm tra `java --version` và thông báo launcher.

**Không dùng `-XX:-UseCompressedClassPointers` làm cách so sánh hai bố cục**. Cờ này đã deprecated ở JDK 25 và **obsolete trong JDK 27**; HotSpot hiện dùng compressed class pointers. Để A/B trên Java 27, thay đổi **chính `UseCompactObjectHeaders`**.

## 9. Đo footprint thực tế của nhiều object nhỏ

Một thí nghiệm có kiểm soát nên giữ **cùng dữ liệu sống**, **cùng heap size**, **cùng JDK và GC** rồi so với compact headers bật/tắt. Không thể chỉ chạy `Runtime.totalMemory() - freeMemory()` một lần rồi kết luận vì kết quả phụ thuộc thời điểm GC.

Tạo tệp **`HeaderFootprint.java`**:

~~~java
import java.io.IOException;
import java.lang.ref.Reference;
import java.util.ArrayList;
import java.util.List;

public class HeaderFootprint {

    record Pair(int x, int y) {}

    public static void main(String[] args) throws IOException {
        int count = args.length == 0
                ? 1_000_000
                : Integer.parseInt(args[0]);

        if (count <= 0) {
            throw new IllegalArgumentException("count phải dương");
        }

        List<Pair> live = new ArrayList<>(count);
        long checksum = 0;

        for (int i = 0; i < count; i++) {
            Pair pair = new Pair(i, i ^ 0x5A5A5A5A);
            live.add(pair);
            checksum += pair.x();
        }

        System.out.println("PID=" + ProcessHandle.current().pid());
        System.out.println("Objects=" + live.size()
                + ", checksum=" + checksum);
        System.out.println("Giữ process để chạy jcmd. Nhấn Enter để thoát.");
        System.in.read();

        // Đảm bảo danh sách còn strong-reachable tới cuối chương trình.
        Reference.reachabilityFence(live);
    }
}
~~~

Biên dịch:

~~~shell
javac HeaderFootprint.java
~~~

### Bước A — chạy bố cục cũ

Trên JDK 25 hoặc 26:

~~~shell
java -Xms512m -Xmx512m -XX:-UseCompactObjectHeaders \
     -Xlog:gc*:file=gc-legacy.log:time,uptime,level,tags \
     HeaderFootprint
~~~

Trên JDK 27 cũng có thể chạy lệnh này để **tắt** compact headers tạm thời.

### Bước B — chạy bố cục compact

Trên JDK 25 hoặc 26:

~~~shell
java -Xms512m -Xmx512m -XX:+UseCompactObjectHeaders \
     -Xlog:gc*:file=gc-compact.log:time,uptime,level,tags \
     HeaderFootprint
~~~

Trên JDK 27, compact headers đã bật mặc định; có thể chạy cùng `-Xms`, `-Xmx` và logging nhưng không cần `-XX:+UseCompactObjectHeaders`.

Trên JDK 24, thay bằng cặp lệnh **không flag** và **`-XX:+UnlockExperimentalVMOptions -XX:+UseCompactObjectHeaders`**. Tốt nhất là đo trên **một JDK 25/26 hoặc 27 duy nhất**, để biến thay đổi chỉ là bố cục header, không phải các thay đổi JVM khác giữa các phiên bản.

### Bước C — dùng `jcmd` xem heap và class histogram

Khi chương trình in `PID=...` và đang chờ Enter, mở **terminal thứ hai**:

~~~shell
jcmd <PID> GC.heap_info
jcmd <PID> GC.class_histogram -all
~~~

`<PID>` là **số process ID thực tế** do chương trình in, không gõ nguyên dấu ngoặc nhọn vào terminal. Trong `GC.class_histogram -all`, tìm dòng của `HeaderFootprint$Pair` để xem **số instance** và **tổng số byte được thống kê**. Thông thường, bố cục compact giúp kích thước trung bình của cặp hai `int` nhỏ đi trong điều kiện đối tượng căn chỉnh như ví dụ lý thuyết.

**Cảnh báo quan sát:** Class histogram là tác vụ chẩn đoán có thể gây **safepoint/độ trễ đáng kể** khi heap lớn. Tùy chọn `-all` gồm cả đối tượng chưa được thu hồi; nó tránh một số tác động của thao tác chỉ thống kê live objects nhưng vẫn không phải công cụ vô hại để gọi liên tục trên production. Dùng trong môi trường thử nghiệm, ghi nhận heap/GC state và giữ công cụ đo giống nhau giữa hai lần chạy.

Sau khi xem xong, trở lại terminal chạy Java và **nhấn Enter** để thoát, rồi chạy biến thể còn lại.

### Thu thập kết quả không bịa số liệu

| Chỉ số | Header cũ | Compact header | Cách lấy |
|---|---:|---:|---|
| Số instance `HeaderFootprint$Pair` | Điền sau khi đo | Điền sau khi đo | `GC.class_histogram -all` |
| Tổng bytes của instance `Pair` | Điền | Điền | `GC.class_histogram -all` |
| Heap used tại thời điểm đo | Điền | Điền | `GC.heap_info`/GC logs |
| GC count trong một lượt chạy có tải | Điền | Điền | GC logs/JFR |
| GC pause P95 | Điền | Điền | GC logs/JFR, đủ số mẫu |
| Throughput/latency nghiệp vụ | Điền | Điền | Benchmark ứng dụng |

**Thử nghiệm này chứng minh footprint**, không tự chứng minh throughput hoặc GC pause. Vì ứng dụng giữ toàn bộ object trong `List` và tạm dừng chờ console, số liệu GC có thể gần như không thay đổi sau khởi tạo. Muốn đánh giá GC, phải có **workload cấp phát và thu hồi lặp lại** cùng các tiêu chí đo phù hợp.

## 10. Identity hash và GC: kiểm thử tính đúng khi di chuyển object

Một object được GC di chuyển vẫn là **cùng object** đối với chương trình Java. Nếu hash được tạo trước khi GC, VM phải duy trì mã hash đó sau di chuyển:

~~~java
Object obj = new Object();
int hashBefore = System.identityHashCode(obj);

// Ứng dụng có thể tiếp tục cấp phát và GC có thể di chuyển obj.
// Không có lệnh Java chuẩn nào đảm bảo obj bắt buộc được di chuyển.

int hashAfter = System.identityHashCode(obj);
if (hashBefore != hashAfter) {
    throw new AssertionError("Identity hash không ổn định");
}
~~~

Không dùng `System.gc()` như một cách **bắt buộc** di chuyển object: JVM có quyền bỏ qua hoặc chọn GC không di chuyển đối tượng đó. Nếu cần kiểm thử đường GC relocation, dùng **test harness có tải và quan sát collector** trên bản JVM mục tiêu; so sánh chức năng, hash và output sau các lượt GC thực sự được ghi nhận.

### Câu hỏi thường gặp: hash code làm object nặng hơn hay bật monitor?

Việc tạo identity hash code đòi hỏi VM lưu/phục hồi thông tin này, nhưng **không đồng nghĩa tự động inflate monitor cho mọi object**. Cách kết hợp hash với lock state là phần implementation của HotSpot và thay đổi theo đời JVM. Với ứng dụng, điều cần bảo đảm là **identity hash ổn định** và **monitor vẫn đồng bộ đúng**, không phải đoán chính xác từng bước nội bộ.

### Câu hỏi thường gặp: một object đã bị khóa có thể di chuyển không?

GC vẫn cần thực hiện công việc trong khi ứng dụng có monitor, và phải duy trì đúng các mối liên hệ của monitor/owner và địa chỉ object. Cơ chế chi tiết phụ thuộc GC và VM. Không dùng giả định “đã `synchronized` thì GC sẽ không bao giờ di chuyển object” làm cơ sở thiết kế.

## 11. Quan sát contention và GC trong ứng dụng thật

Để tách tác dụng của **header size** khỏi **lock contention**, hãy đo hai nhóm chỉ số.

### Nhóm đồng bộ

- Thời gian chờ vào `synchronized`.
- Số lần monitor contention và thời lượng chờ.
- Thời gian trong `Object.wait`, số lần notify.
- Throughput và p95/p99 latency của endpoint sử dụng nhiều monitor.

Có thể dùng JFR và công cụ như **JDK Mission Control**. Các event quan trọng thường là `jdk.JavaMonitorEnter` và `jdk.JavaMonitorWait` (tên/cấu hình ghi cụ thể cần xem bản JDK). Ví dụ:

~~~shell
java -XX:StartFlightRecording=filename=locks.jfr,dumponexit=true,settings=profile \
     -jar your-app.jar
~~~

Sau khi JVM kết thúc:

~~~shell
jfr summary locks.jfr
jfr print --events jdk.JavaMonitorEnter,jdk.JavaMonitorWait locks.jfr
~~~

**Đừng khẳng định không có contention chỉ vì bản ghi ít event**: JFR thường dùng threshold, nên một số lần chờ ngắn có thể không được ghi. Kiểm tra settings và workload trước khi rút kết luận.

### Nhóm bộ nhớ và GC

- **Live set** và heap occupancy sau GC.
- Allocation rate, số lần GC, byte promoted và mức sử dụng memory.
- Pause distribution, CPU time dùng cho GC.
- Số object thực tế và phân bố kích thước của các class chính.
- RSS/native memory: không phải mọi bộ nhớ process đều nằm trong Java heap.

Có thể ghi GC log:

~~~shell
java -Xlog:gc*:file=gc.log:time,uptime,level,tags -jar your-app.jar
~~~

Với một ứng dụng chạy lâu, mở JFR ở profile setting và xem heap/GC events; không chỉ lấy `Runtime.freeMemory()` tại một thời điểm.

**Điều cần tránh:** Compact headers có thể làm giảm số byte sống trong heap **mà không trực tiếp giảm Metaspace** (metadata class được quản lý ngoài Java heap). Số lượng class và Metaspace vẫn cần quan sát riêng. Với workload nhiều object lớn hoặc phần lớn chi phí do I/O, tốc độ xử lý có thể gần như không đổi.

## 12. Đánh đổi và tương thích khi nâng cấp JDK

| Hạng mục | Điều cần kiểm tra |
|---|---|
| **Tương thích Java source/bytecode** | Không có cú pháp Java mới và không yêu cầu biên dịch lại chỉ vì bật compact headers. |
| **Native/JVMTI agent, profiler, instrumentation** | Công cụ giả định offset của mark/class word hoặc đọc raw memory có thể hỏng; cập nhật theo giao diện/SDK hỗ trợ thay vì raw offset. |
| **Reflection, serialization** | Dùng API chuẩn không nên lệ thuộc object header; kiểm tra thư viện thấp tầng dùng `Unsafe` hoặc agent bytecode. |
| **Compressed class pointers** | Từ JDK 27, cờ `UseCompressedClassPointers` trở nên obsolete; đừng ép layout cũ qua cờ này. |
| **CDS/AOT cache** | Header layout ảnh hưởng cấu hình archive và khả năng tương thích. Không chia sẻ AOT/CDS archive giữa hai bố cục nếu JVM báo không tương thích. |
| **GC collector** | Kiểm tra GC được hỗ trợ trên JDK/build mục tiêu; đo pause, heap footprint và throughput. |
| **Class loading động** | Compact headers giới hạn khoảng 4 triệu class; quan sát hệ thống có code generation/proxy số lượng lớn. |
| **Object alignment/field layout** | Tiết kiệm thực tế không cố định 4 byte mỗi object; không dự đoán từ header một mình. |
| **JDK 27 mặc định bật** | Upgrade từ 25/26 sang 27 có thể thay layout **dù không đổi JVM flags**; benchmark và regression test lại. |
| **Rollback** | Trên JDK 27, `-XX:-UseCompactObjectHeaders` là fallback chẩn đoán tạm thời; đã được thông báo có kế hoạch bỏ trong tương lai. |

### Lưu ý đặc biệt về CDS trên JDK 24

JDK 24 phát hành Compact Object Headers ở trạng thái experimental. Theo Oracle release notes, bản JDK có thể **không đi kèm CDS archives dành riêng cho compact layout**. Do đó khi bật compact headers trên JDK 24, kết quả startup có thể thay đổi vì CDS archive, không chỉ vì giảm header.

Một số hướng dẫn đề cập:

~~~shell
java -Xshare:dump -XX:+UnlockExperimentalVMOptions \
     -XX:+UseCompactObjectHeaders
~~~

Đó là lệnh tạo archive theo cấu hình riêng và có thể ghi vào khu vực cài đặt JDK, **không phải bước bắt buộc của bài thực hành**. Không chạy trực tiếp trên JDK cài đặt chung nếu không kiểm soát quyền ghi và môi trường. Dùng JDK thử nghiệm riêng, kiểm tra tài liệu của distribution và giữ điều kiện CDS đồng nhất khi so sánh startup.

**JDK 25+** có những CDS archives bổ sung dành cho compact headers; **JDK 27** đưa compact layout thành mặc định nên archive mặc định cũng thay đổi theo. Vì vậy, so sánh startup giữa các JDK luôn phải tách ảnh hưởng header, CDS/AOT và các tối ưu runtime khác.

## 13. Checklist A/B trước khi bật cho production

1. **Ghi lại môi trường:** vendor, bản `java --version` chính xác, OS/CPU, kiến trúc 64-bit, container image, JVM flags và GC collector.
2. **Giữ một biến chính:** so sánh **cùng JDK, cùng heap, cùng app artifact**, chỉ khác `UseCompactObjectHeaders`.
3. **Xác minh cờ thực tế:** xem `PrintFlagsFinal` hoặc log VM thay vì tin rằng thêm cờ luôn được áp dụng.
4. **Chạy regression tests:** `synchronized`, `wait/notify`, identity hashing, collection/serialization, agents/profilers, các đường JNI/FFM nếu có.
5. **Đo footprint:** class histogram hoặc công cụ đo layout đáng tin trên những class chiếm phần lớn heap.
6. **Đo GC:** allocation/live-set, CPU, pause p95/p99 và chu kỳ GC dưới tải tương đương.
7. **Đo hiệu năng nghiệp vụ:** throughput và latency của request/job, không chỉ một microbenchmark.
8. **Quan sát startup:** tách hiệu ứng CDS/AOT archive, đặc biệt trong JDK 24 experimental.
9. **Đảm bảo rollback:** đóng gói cấu hình rõ ràng và ghi thời hạn sử dụng của `-XX:-UseCompactObjectHeaders` trên JDK 27.
10. **Đánh giá lại khi nâng cấp:** JDK 24 → 25 đổi trạng thái feature; 25/26 → 27 đổi **default** và các VM subsystems cũng có thể thay đổi.

### Mẫu báo cáo kết quả

| Chỉ số | Legacy layout | Compact layout | Kết luận |
|---|---:|---:|---|
| JVM/GC/flags | Điền | Điền | Cùng môi trường? |
| Live heap sau GC (MiB) | Đo | Đo | Thay đổi bao nhiêu? |
| Byte trung bình của class phổ biến | Đo | Đo | Có giảm theo alignment? |
| GC pause p95 (ms) | Đo | Đo | Đủ mẫu chưa? |
| Lock contention p95 (ms) | Đo | Đo | Có regression? |
| Throughput (request/s) | Đo | Đo | Có lợi về nghiệp vụ? |
| RSS (MiB) | Đo | Đo | Không nhầm heap với total process memory |
| Startup / ready-to-serve | Đo | Đo | CDS/AOT có được giữ tương đương? |

**Không điền trước những tỷ lệ tiết kiệm hoặc số lần tăng tốc chưa đo.** Một số benchmark trong JEP 519 và tài liệu JDK ghi nhận mức cải thiện đáng kể ở các workload nhất định; chúng không phải cam kết cho ứng dụng của bạn.

## 14. Những lỗi diễn giải thường gặp

| Nhận định sai | Cách hiểu đúng |
|---|---|
| “JDK 24 có compact headers mặc định.” | **Sai:** JDK 24 còn experimental và phải unlock + bật. |
| “Từ JDK 25 feature bật mặc định.” | **Sai:** JDK 25–26 là product feature nhưng tắt mặc định; JDK 27 mới bật mặc định. |
| “Cứ header giảm 4 byte thì mọi object giảm 4 byte.” | **Sai:** object alignment và field layout có thể làm kích thước không đổi hoặc giảm theo bội căn chỉnh. |
| “Hash code là địa chỉ heap nên GC làm đổi hash.” | **Sai:** identity hash không phải memory address; phải ổn định khi object bị di chuyển. |
| “Tính năng mới làm `synchronized` không còn lock.” | **Sai:** Java monitor giữ nguyên ý nghĩa; chỉ biểu diễn trạng thái nội bộ thay đổi. |
| “Gọi `identityHashCode` luôn inflate monitor.” | **Không phải quy tắc Java:** cơ chế hash/lock tùy VM. |
| “GC nhỏ hơn nghĩa là pause thấp hơn trong mọi trường hợp.” | **Không đảm bảo:** phải đo đúng collector/workload. |
| “Không có Java API đo header size nghĩa là không thể kiểm tra.” | Dùng `jcmd` histogram, JVM tools, hoặc công cụ như JOL nếu cần phân tích layout chi tiết. |
| “Bật `UseCompressedClassPointers` sẽ thay thế compact headers.” | Hai vấn đề khác nhau; cờ này đã obsolete trong JDK 27. |
| “Chọn JDK 27 là rollback được layout cũ mãi mãi.” | Tùy chọn tắt vẫn có ở JDK 27 nhưng đã có kế hoạch loại bỏ trong tương lai. |

## 15. Bài tập thực hành

1. **Mô tả header:** Vẽ bố cục mark word + class word truyền thống và header 64-bit. Nêu ít nhất bốn thông tin VM vẫn phải duy trì.
2. **Tính footprint:** Với `Pair(int, int)` và alignment 8 byte, tính kích thước lý thuyết khi header là 12 byte và 8 byte; giải thích vì sao chênh lệch object là 8 byte dù header chỉ giảm 4 byte.
3. **Identity:** Chạy `HeaderSemantics` ở hai chế độ. Vì sao có thể khẳng định hash của **một object** ổn định nhưng không thể khẳng định hai object có hash khác nhau?
4. **Lock:** Giải thích vì sao `Object.wait()` vẫn cần sở hữu monitor và vì sao compact header không cho phép bỏ vòng `while` khi đợi điều kiện.
5. **GC relocation:** Nêu những metadata GC phải bảo toàn khi di chuyển một object đã có identity hash và đang tham gia monitor.
6. **Thực hành memory:** Chạy `HeaderFootprint` trên cùng JDK với hai cấu hình header; dùng histogram để so byte/instance, không đoán output trước.
7. **Phân biệt memory:** Vì sao giảm live heap không đồng nghĩa giảm Metaspace và RSS theo cùng phần trăm?
8. **Chọn GC:** Thử cùng GC ở cả hai lượt, sau đó nếu có nhu cầu mới đánh giá collector khác. Giải thích vì sao không được đổi cả GC lẫn header cùng lúc rồi quy toàn bộ thay đổi cho header.
9. **Phiên bản:** Viết lệnh bật compact headers cho JDK 24, 25, 26 và nêu trạng thái mặc định của JDK 27.
10. **Nâng cấp:** Một service dùng native agent dựa trên mark-word offsets. Hãy nêu rủi ro khi từ JDK 26 lên 27 và kế hoạch xác minh/rollback hợp lý.
11. **Class limit:** Vì sao một hệ thống có ít object vẫn có thể gặp giới hạn compact-header class encoding nếu nó sinh rất nhiều class động?
12. **Triển khai:** Xây dựng bảng A/B để so footprint, latency, GC pause và monitor contention trên cùng workload; ghi điều kiện chấp nhận trước khi mở feature flag.

**Tiêu chí hoàn thành:** Bạn giải thích được ba tương tác **locking — identity hash — GC** mà compact header phải giữ đúng, thực hiện thử nghiệm có/không có header 8-byte bằng cờ hợp lệ cho JDK cụ thể và đánh giá được hiệu quả bằng dữ liệu đo thay vì giả định.

## 16. Tài liệu tham khảo chính thức

1. OpenJDK, [JEP 450: Compact Object Headers (Experimental)](https://openjdk.org/jeps/450) — thiết kế header 64-bit, tương tác khóa/hash/GC và trạng thái JDK 24.
2. OpenJDK, [JEP 519: Compact Object Headers](https://openjdk.org/jeps/519) — trở thành product feature trong JDK 25; giới hạn và đánh đổi.
3. OpenJDK, [JEP 534: Compact Object Headers by Default](https://openjdk.org/jeps/534) — thay đổi mặc định trong JDK 27.
4. Oracle, [Significant Changes in JDK 24](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html) — cách bật experimental feature.
5. Oracle, [JDK 24 Release Notes](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html) — `UseCompactObjectHeaders` và lưu ý CDS archives.
6. Oracle, [JDK 25 Release Notes](https://www.oracle.com/java/technologies/javase/25all-relnotes.html) — `UseCompactObjectHeaders` trở thành product option, vẫn tắt mặc định.
7. Oracle, [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html) — bật mặc định, cờ tắt tạm thời, `UseCompressedClassPointers` obsolete và CDS archives.
8. Oracle, [HotSpot VM GC Tuning Guide — Compact Object Headers, JDK 27](https://docs.oracle.com/en/java/javase/27/gctuning/other-considerations.html) — kích thước header, giới hạn khoảng 4 triệu class.
9. Oracle, [`Object` — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Object.html) và [`System.identityHashCode` — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/System.html#identityHashCode(java.lang.Object)) — hợp đồng monitor và mã hash định danh.
10. Inside Java, [Performance Improvements in JDK 27](https://inside.java/2026/09/28/performance-update-jdk27/) — bối cảnh hiệu năng, Object Monitor Table và đánh giá dựa trên workload.

> **Ghi nhớ:** Compact headers thay đổi **bố cục metadata của HotSpot**, không thay đổi ngữ nghĩa `synchronized`, `Object.hashCode`, `System.identityHashCode` hay tính đúng của GC. **JDK 24: experimental; JDK 25–26: product opt-in; JDK 27: on by default.** Kiểm thử trên JDK/GC/hardware thực tế và luôn tách số liệu đo khỏi giả định lý thuyết.
