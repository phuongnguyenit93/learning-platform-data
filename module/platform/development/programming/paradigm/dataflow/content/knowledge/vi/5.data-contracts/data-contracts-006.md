# Sao chép, chia sẻ và tái sử dụng vùng nhớ

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt **giá trị logic đi qua cạnh đồ thị** với **vùng nhớ vật lý** đang giữ giá trị đó trong hệ thống dataflow.
- Giải thích ba chiến lược **sao chép (copy)**, **chia sẻ (share)** và **tái sử dụng vùng nhớ (reuse)**, cùng đánh đổi về chi phí và tính đúng đắn.
- Phân tích **quyền sở hữu (ownership)**, **vòng đời (lifetime)**, **bí danh tham chiếu (aliasing)** và các nguy cơ race, ghi đè dữ liệu, sử dụng sau khi hoàn trả bộ đệm.
- Thiết kế fan-out/fan-in, pipeline bất đồng bộ và các nút có trạng thái với hợp đồng rõ ràng về khả năng sửa đổi và thời điểm giải phóng bộ nhớ.
- Áp dụng immutable data, defensive copy, copy-on-write, read-only view và buffer pool đúng ngữ nghĩa.
- Liên hệ quản lý bộ nhớ với `CompletableFuture`, Reactive Streams, backpressure, checkpoint và truyền dữ liệu phân tán.

Trong **Dataflow Programming**, ta nhìn chương trình như đồ thị các phép biến đổi: một nút nhận token hoặc bản ghi, xử lý và đưa kết quả cho nút tiếp theo. Sơ đồ logic thường chỉ vẽ cạnh `A → B`, nhưng để vận hành thực tế còn một câu hỏi: **A đưa cho B giá trị bằng cách sao chép các byte, chuyển quyền sở hữu một vùng nhớ, hay cho B tham chiếu tới vùng nhớ đang được dùng chung?** Lựa chọn này ảnh hưởng đến độ trễ, thông lượng, mức sử dụng bộ nhớ và khả năng chạy song song an toàn.

## 1. Cạnh dữ liệu không đồng nghĩa với bản sao dữ liệu

Giả sử một pipeline xử lý ảnh:

```mermaid
flowchart LR
    SOURCE["Đọc ảnh"] --> DECODE["Giải mã thành pixel"]
    DECODE --> RESIZE["Thay đổi kích thước"]
    RESIZE --> ANALYZE["Phân tích"]
    ANALYZE --> STORE["Lưu kết quả"]
```

Ở mức **logic**, cạnh `Decode → Resize` nghĩa là bước `Resize` cần dữ liệu đầu ra từ `Decode`. Ở mức **vật lý**, dữ liệu có thể là một mảng `byte[]`, `ByteBuffer`, vùng nhớ native, block trong bộ nhớ GPU hoặc đối tượng được tham chiếu bởi nhiều nút.

Một cạnh có thể dùng những cách chuyển giao sau:

| Cách chuyển giao | Điều diễn ra với dữ liệu | Ví dụ |
| --- | --- | --- |
| **Copy** | Tạo vùng nhớ riêng và sao chép nội dung | `byte[] next = payload.clone()` |
| **Share** | Nhiều nút cùng tham chiếu vùng nhớ đang tồn tại | Hai nhánh đọc cùng snapshot bất biến |
| **Move/transfer ownership** | Quyền sử dụng vùng nhớ chuyển sang nút nhận | Nút trước không đụng vào buffer sau khi gửi |
| **Reuse/in-place** | Khi vùng nhớ cũ hết được cần, dùng lại để ghi dữ liệu mới | Nút lọc tái dùng một buffer thuộc riêng nó |
| **Copy-on-write** | Chia sẻ khi chỉ đọc, sao chép khi cần sửa | Nhiều nhánh đọc; nhánh sửa tạo bản riêng |

Sơ đồ DAG **không tự quy định** chọn cách nào. Hợp đồng runtime và operator mới quyết định dữ liệu có bị sao chép hay không. Một thư viện streaming có thể đưa **tham chiếu đối tượng Java** qua nhiều operator trong cùng JVM; khi đi qua mạng hoặc tiến trình khác, dữ liệu thường phải **mã hóa và truyền thành byte** theo một giao thức nào đó.

### Một ví dụ fan-out

Một bản ghi sự kiện được gửi tới hai nhánh độc lập:

```mermaid
flowchart LR
    INPUT["Frame F"] --> SPLIT["Fan-out"]
    SPLIT --> A["Nhánh A: kiểm tra"]
    SPLIT --> B["Nhánh B: thống kê"]
    A --> JOIN["Ghép kết quả"]
    B --> JOIN
```

Nếu cả hai nhánh **chỉ đọc**, chia sẻ vùng nhớ bất biến có thể tránh tạo hai bản sao. Nhưng nếu nhánh A sửa trực tiếp `Frame F` trong lúc nhánh B đọc, kết quả nhánh B có thể phụ thuộc thứ tự thực thi. Đặc tính dataflow cho phép A và B chạy đồng thời, nên nguy cơ trở nên rõ rệt.

## 2. Hợp đồng bộ nhớ: ai sở hữu, ai được sửa, ai giải phóng?

Để dữ liệu chảy qua đồ thị an toàn, mỗi operator cần một **hợp đồng bộ nhớ** bên cạnh hợp đồng schema và dữ liệu.

Một hợp đồng có thể trả lời năm câu hỏi:

1. **Ownership:** tại thời điểm hiện tại, bên nào sở hữu buffer hoặc quyền quyết định vòng đời của nó?
2. **Mutability:** bên nhận được đọc, được sửa hay chỉ được dùng thông qua một giao diện bất biến?
3. **Aliasing:** những nhánh hoặc đối tượng nào còn giữ tham chiếu tới cùng vùng nhớ?
4. **Lifetime:** vùng nhớ còn hợp lệ đến mốc nào, đặc biệt khi có callback hay future chạy sau?
5. **Release:** ai đóng, hoàn trả pool hoặc hủy vùng nhớ, và điều gì phải hoàn tất trước khi release?

| Hợp đồng mẫu | Quyền của producer sau khi gửi | Quyền của consumer | Điều kiện an toàn |
| --- | --- | --- | --- |
| **Bản sao độc lập** | Có thể giữ/sửa bản gốc theo hợp đồng | Sở hữu bản sao | Nội dung cần tách phải thực sự được sao chép |
| **Chia sẻ bất biến** | Có thể tiếp tục đọc | Đọc cùng giá trị | Không có bên nào sửa vùng nhớ nền trong thời gian chia sẻ |
| **Chuyển quyền sở hữu** | Không còn được truy cập buffer | Sở hữu và có thể sửa nếu được cho phép | Chỉ một chủ thể hợp lệ tại một thời điểm |
| **Mượn để đọc** | Giữ quyền sở hữu, không thay đổi dữ liệu trong thời gian mượn | Đọc tạm thời | Consumer hoàn tất trước khi bên cho mượn sửa/giải phóng |
| **Bộ đệm có đếm tham chiếu** | Chuyển hoặc giữ một lượt sở hữu được tính toán | Mỗi nhánh sở hữu một lượt tham chiếu | Cộng/trừ reference count đúng, không dùng sau khi release |

Khái niệm **ownership** ở đây là một **quy ước/hợp đồng thiết kế**. Java không có một hệ thống kiểm tra quyền sở hữu tĩnh tương đương ngôn ngữ có borrow checker; vì vậy có thể phải dùng immutable objects, bao đóng, kiểm thử và thư viện quản lý vòng đời để bảo đảm hợp đồng.

### 2.1. Bí danh tham chiếu (*aliasing*)

Hai biến `left` và `right` có thể trỏ vào **cùng một mảng**:

```java
byte[] left = {1, 2, 3};
byte[] right = left;

right[0] = 9;
System.out.println(left[0]); // 9: cùng vùng nhớ
```

`right = left` chỉ sao chép **giá trị tham chiếu**, không sao chép các phần tử. Trong pipeline, việc truyền `byte[]` sang một operator khác mà không sao chép có ý nghĩa tương tự. Nếu các operator thực thi đồng thời và có ghi, ta cần đồng bộ, chuyển ownership hoặc tách dữ liệu.

### 2.2. Chia sẻ an toàn thường dựa vào tính bất biến

Một `record` Java giúp cố định tham chiếu field nhưng không tự làm dữ liệu **bên trong** bất biến:

```java
record Frame(String id, byte[] bytes) {}

byte[] source = {1, 2, 3};
Frame frame = new Frame("F-01", source);
source[0] = 9;             // Sửa qua tham chiếu bên ngoài
frame.bytes()[1] = 8;     // Sửa qua accessor của record
```

Nếu cần một đối tượng giá trị sở hữu bản sao độc lập, hãy sao chép phòng vệ cả **khi nhận đầu vào** lẫn **khi trả mảng**:

```java
import java.util.Objects;

public record SafeFrame(String id, byte[] bytes) {
    public SafeFrame {
        Objects.requireNonNull(id);
        bytes = Objects.requireNonNull(bytes).clone();
    }

    @Override
    public byte[] bytes() {
        return bytes.clone();
    }
}
```

Đây là một ví dụ đảm bảo **người gọi không thể sửa dữ liệu nội bộ qua mảng được đưa vào hoặc trả ra**, nhưng mỗi lần gọi `bytes()` sẽ tạo bản sao, có chi phí. Với payload lớn và nhiều nhánh chỉ đọc, có thể chọn một kiểu dữ liệu bất biến hơn để hạn chế copy, hoặc cung cấp giao diện đọc có vòng đời được quản lý rõ ràng.

**Chú ý:** `List.copyOf(sourceList)` tạo danh sách không thể thêm/xóa phần tử qua tham chiếu mới, nhưng không sao chép sâu những **phần tử mutable** bên trong. Sự bất biến của container không tự bảo đảm toàn bộ cây đối tượng bất biến.

## 3. Sao chép dữ liệu: khi nào cần và phải trả chi phí gì?

**Copy** tạo vùng nhớ riêng mang cùng nội dung logic, giúp producer và consumer phát triển độc lập. Đây là lựa chọn đơn giản để ngăn một nhánh vô tình sửa dữ liệu mà nhánh khác đang dùng.

Ví dụ:

```java
byte[] original = {10, 20, 30};
byte[] forTransform = original.clone();

forTransform[0] = 99;
System.out.println(original[0]);    // 10
System.out.println(forTransform[0]); // 99
```

Copy đặc biệt hữu ích khi:

- Một nhánh cần biến đổi **in-place**, trong khi nhánh khác vẫn cần dữ liệu ban đầu.
- Một API hoặc thư viện bên ngoài **có quyền sửa** đối tượng đầu vào mà ta không kiểm soát được.
- Muốn giữ **snapshot** ở một thời điểm để so sánh, replay hoặc debug.
- Dữ liệu đi qua biên tiến trình, cần tuần tự hóa, mã hóa hoặc tách vòng đời bộ nhớ.
- Chưa thể chứng minh một vùng nhớ được truy cập độc quyền.

### 3.1. Chi phí của copy

Copy tiêu tốn bộ nhớ để chứa bản mới, CPU và băng thông bộ nhớ để đọc/ghi. Với buffer lớn, việc cấp phát và thu gom rác cũng có thể đáng kể.

Giả sử nguồn tạo **1.000 frame/giây**, mỗi frame dài **64 KiB**. Dung lượng payload đi qua nguồn xấp xỉ:

\[
1000 \times 64\ \mathrm{KiB/s} = 62.5\ \mathrm{MiB/s}
\]

Nếu mỗi frame được **sao chép toàn bộ ba lần** sang ba buffer mới, chỉ riêng các bản sao đã tạo khoảng **187,5 MiB/s dữ liệu mới** (chưa tính header đối tượng, cấu trúc metadata, fragmentation và chi phí buffer gốc). Tùy JVM và runtime, điều này có thể làm tăng áp lực GC và giảm thông lượng.

Con số trên là ví dụ về **lưu lượng cấp phát do copy**, không phải dự đoán hiệu năng của máy cụ thể; các bản sao còn cần thao tác đọc và ghi bộ nhớ, và một số runtime có thể tối ưu khác nhau.

### 3.2. Shallow copy và deep copy

```java
List<byte[]> original = new ArrayList<>();
original.add(new byte[] {1, 2});

List<byte[]> shallow = new ArrayList<>(original);
shallow.get(0)[0] = 9;

System.out.println(original.get(0)[0]); // 9
```

Đây là **shallow copy**: danh sách mới khác danh sách cũ, nhưng phần tử `byte[]` vẫn là cùng đối tượng. **Deep copy** cần sao chép cả dữ liệu bên trong theo phạm vi yêu cầu, ví dụ duyệt các phần tử và `clone()` từng mảng.

Không cần sao chép sâu mọi lúc. Nếu phần tử là `String`, `Long` hoặc kiểu dữ liệu thực sự bất biến, sao chép danh sách chứa chúng có thể đủ. Hãy xác định **những lớp đối tượng nào có thể bị sửa** thay vì sao chép toàn bộ hệ thống một cách máy móc.

## 4. Chia sẻ dữ liệu: zero-copy không đồng nghĩa với an toàn tự động

**Sharing** cho phép nhiều consumer cùng sử dụng một vùng nhớ. Với dữ liệu **không bị sửa** trong suốt thời gian chia sẻ, đây là cách tránh cấp phát và chuyển byte lặp lại.

```mermaid
flowchart LR
    PRODUCER["Producer"] --> IMM["Snapshot bất biến"]
    IMM --> READ1["Consumer A: chỉ đọc"]
    IMM --> READ2["Consumer B: chỉ đọc"]
    IMM --> READ3["Consumer C: chỉ đọc"]
```

Lợi ích có thể bao gồm:

- Giảm số bản sao cho fan-out và multicast trong cùng không gian nhớ.
- Giảm áp lực cấp phát/GC nếu payload lớn.
- Giữ nhiều phép tính dùng cùng dữ liệu chuẩn hóa, tránh tái giải mã.
- Thuận lợi cho cache và tái sử dụng những kết quả thuần khi đầu vào và phiên bản xử lý không đổi.

Nhưng **zero-copy** phải được hiểu theo một biên cụ thể: không copy giữa hai operator trong cùng JVM chưa chắc nghĩa là không có copy khi deserialize, ghi socket, chuyển qua kernel hoặc GPU. Không nên gắn nhãn zero-copy cho toàn pipeline chỉ vì có một đoạn dùng chung tham chiếu.

### 4.1. `ByteBuffer`, view và dữ liệu nền

Java NIO cung cấp các cách nhìn (view) lên cùng vùng nhớ:

```java
import java.nio.ByteBuffer;

ByteBuffer source = ByteBuffer.allocate(8);
source.putInt(0, 123);

ByteBuffer readerA = source.asReadOnlyBuffer();
ByteBuffer readerB = source.asReadOnlyBuffer();

System.out.println(readerA.getInt(0)); // 123
System.out.println(readerB.getInt(0)); // 123

source.putInt(0, 456);
System.out.println(readerA.getInt(0)); // 456
```

`asReadOnlyBuffer()` ngăn ghi **qua view** và có vị trí/giới hạn truy cập riêng cho view, nhưng **không đóng băng vùng nhớ nền**. Khi `source` còn có thể ghi, giá trị đọc từ view vẫn có thể đổi. `duplicate()` và `slice()` cũng chia sẻ nội dung nền. Không nên cho nhiều nhánh đọc một `ByteBuffer` mutable và kết luận nó an toàn chỉ vì các nhánh gọi `asReadOnlyBuffer()`.

Để đảm bảo snapshot thực sự bất biến, cần kiểm soát quyền ghi của **mọi tham chiếu** đến buffer nền, hoặc tạo bản sao khi không thể kiểm soát.

### 4.2. Copy-on-write (COW)

**Copy-on-write** cho nhiều consumer đọc chung dữ liệu, chỉ cấp phát bản sao khi một consumer cần sửa. Ví dụ:

```mermaid
flowchart LR
    SRC["Snapshot S"] --> FORK["Fan-out"]
    FORK --> A["Reader A: dùng S"]
    FORK --> B["Reader B: dùng S"]
    FORK --> COW["Writer C: sao chép S thành S'"]
    COW --> WR["Writer C: sửa S'"]
```

Một hệ thống COW phải biết **khi nào dữ liệu còn chia sẻ**, thường qua ownership hoặc reference counting, để tách bản sao trước khi ghi. Nếu hai nhánh cùng sửa vào snapshot chung mà không tách, đó không còn là COW đúng nghĩa. COW phù hợp khi **đọc nhiều, ghi ít**; nếu gần như mọi nhánh đều sửa, chi phí sao chép vẫn lớn.

## 5. Tái sử dụng vùng nhớ: tối ưu nhờ biết vòng đời

**Reuse** khác với sharing: sau khi dữ liệu cũ không còn cần thiết, vùng nhớ có thể được dùng để chứa **dữ liệu mới**. Ví dụ một chuỗi khung ảnh có kích thước cố định có thể dùng lại một tập `byte[]` để tránh cấp phát liên tục.

Để tái sử dụng an toàn, ta phải chứng minh:

1. Không còn consumer nào đang đọc hoặc ghi dữ liệu cũ.
2. Không có future/callback đang giữ tham chiếu sẽ chạy sau.
3. Không có nút fan-out, checkpoint hay bộ đệm nào cần dữ liệu cũ để phát lại.
4. Bên tái sử dụng có quyền sở hữu **độc quyền**, hoặc có cơ chế đồng bộ tương ứng.
5. Dữ liệu mới được khởi tạo đúng phạm vi, không đọc nhầm byte còn sót của lượt trước.

Một vòng đời thường có dạng:

```mermaid
stateDiagram-v2
    [*] --> Available
    Available --> Leased: borrow()
    Leased --> InUse: đọc / ghi
    InUse --> Waiting: giao cho tác vụ bất đồng bộ
    Waiting --> Leased: toàn bộ consumer hoàn tất
    InUse --> Leased: xử lý đồng bộ xong
    Leased --> Available: return()/close()
```

Sơ đồ là **hợp đồng vòng đời**. Một implementation có thể gộp trạng thái `Leased` và `InUse`; điều quan trọng là buffer **không được đưa vào pool trở lại trước khi tất cả consumer dùng xong**.

### 5.1. Vì sao fan-out làm reuse phức tạp?

```mermaid
flowchart LR
    PROD["Producer tạo buffer B"] --> A["Nhánh A: xử lý nhanh"]
    PROD --> C["Nhánh B: xử lý chậm"]
    A --> END1["A hoàn tất"]
    C --> END2["B hoàn tất"]
    END1 -.-> GATE["Chỉ hoàn trả B sau cả A và B"]
    END2 -.-> GATE
```

Nếu producer thấy nhánh A xong rồi tái sử dụng `B` trong khi nhánh B vẫn đọc, dữ liệu nhánh B có thể bị ghi đè. **Thời điểm dùng cuối (last use)** phải xét **mọi nhánh có quyền truy cập**, kể cả công việc đang chờ trong queue.

Với DAG hữu hạn, một runtime có thể dùng phân tích lifetime/liveness để xem buffer có còn consumer hay không. Nhưng chỉ dựa vào hình DAG là chưa đủ khi các nút tạo callback, giữ tham chiếu trong state, hay mở tác vụ ngoài đồ thị mà runtime không theo dõi được.

### 5.2. Buffer pool

Một **buffer pool** cấp phát trước một số buffer và cho phép mượn/trả. Khi có nhu cầu lớn, pool có thể giảm số lần cấp phát và thu gom rác, đổi lại phải quản lý dung lượng và lifetime.

Ví dụ Java 17, chỉ minh họa **một chủ sở hữu mượn buffer tại một thời điểm**:

```java
import java.util.concurrent.ArrayBlockingQueue;

public class BufferPoolDemo {
    static final class BufferPool {
        private final ArrayBlockingQueue<byte[]> available;

        BufferPool(int capacity, int bufferSize) {
            if (capacity <= 0 || bufferSize <= 0) {
                throw new IllegalArgumentException("Positive sizes required");
            }
            available = new ArrayBlockingQueue<>(capacity);
            for (int i = 0; i < capacity; i++) {
                available.add(new byte[bufferSize]);
            }
        }

        Lease borrow() throws InterruptedException {
            return new Lease(available.take());
        }

        final class Lease implements AutoCloseable {
            private byte[] buffer;

            private Lease(byte[] buffer) {
                this.buffer = buffer;
            }

            byte[] bytes() {
                if (buffer == null) {
                    throw new IllegalStateException("Lease already closed");
                }
                return buffer;
            }

            @Override
            public void close() {
                if (buffer != null) {
                    byte[] released = buffer;
                    buffer = null;
                    if (!available.offer(released)) {
                        throw new IllegalStateException("Pool capacity exceeded");
                    }
                }
            }
        }
    }

    public static void main(String[] args) throws InterruptedException {
        BufferPool pool = new BufferPool(2, 1024);

        try (BufferPool.Lease lease = pool.borrow()) {
            byte[] buffer = lease.bytes();
            buffer[0] = 42;
            System.out.println(buffer[0]); // 42
        } // Buffer được trả lại pool sau khi dùng xong
    }
}
```

Chạy:

```bash
javac BufferPoolDemo.java
java BufferPoolDemo
```

**Giới hạn của ví dụ:** `bytes()` trả tham chiếu mảng thực, nên Java không ngăn người gọi giữ tham chiếu đó và **dùng sau `close()`**. `Lease` cũng chỉ minh họa cách dùng với một chủ sở hữu tuân thủ hợp đồng, không được thiết kế cho nhiều thread đồng thời gọi `close()`/`bytes()`. Trong sản phẩm thực tế có thể dùng API hạn chế quyền truy cập, reference counting, kiểm tra double-release và theo dõi leak. Khi mượn lại buffer, dữ liệu cũ **vẫn còn** nếu không ghi đè/xóa; với dữ liệu nhạy cảm cần quy tắc làm sạch phù hợp.

### 5.3. Cảnh báo với `CompletableFuture`

Đây là lỗi vòng đời phổ biến:

```java
// Pseudocode: SAI, vì lease đóng trước khi future chắc chắn hoàn tất.
try (var lease = pool.borrow()) {
    CompletableFuture.runAsync(() -> process(lease.bytes()), executor);
}
```

Tác vụ có thể chưa đọc xong thì `close()` đã hoàn buffer về pool để lượt tiếp theo ghi đè. Cần **ràng buộc việc release với hoàn thành của toàn bộ các nhánh sử dụng buffer**:

```java
// Pseudocode: vòng đời được giữ tới khi các nhánh hoàn tất.
var lease = pool.borrow();
try {
    var left = CompletableFuture.runAsync(
        () -> inspect(lease.bytes()), executor);
    var right = CompletableFuture.runAsync(
        () -> checksum(lease.bytes()), executor);

    CompletableFuture.allOf(left, right).join();
} finally {
    lease.close();
}
```

Điều kiện bổ sung: hai nhánh **chỉ đọc** buffer trong thời gian chung, các hàm không cất giữ tham chiếu để dùng sau khi future hoàn tất, và không có consumer khác bên ngoài hai future. Nếu cần sửa, hãy dùng bản sao riêng, chuyển ownership hoặc thiết kế bộ đệm có quyền sửa độc quyền. `CompletableFuture.allOf(...).join()` xử lý phụ thuộc hoàn tất của hai future, không tự chứng minh mọi hoạt động phụ bên trong đã ngừng nếu một tác vụ tạo công việc tách rời chưa được chờ.

## 6. Tái sử dụng in-place và phân tích lần dùng cuối

Một phép biến đổi có thể ghi **ngay trên buffer đầu vào** để tiết kiệm thêm một buffer:

```text
decode(input) -> normalize(buffer) -> encode(buffer)
```

Giả sử `normalize` có thể cập nhật từng byte tại chỗ. Nếu buffer chỉ có **một owner**, không consumer nào cần dữ liệu trước chuẩn hóa và không có việc đọc chồng lấn, in-place có thể phù hợp. Nhưng ở đồ thị sau:

```mermaid
flowchart LR
    INPUT["Buffer nguyên bản"] --> HIST["Tính histogram"]
    INPUT --> NORMAL["Normalize in-place"]
    HIST --> JOIN["Ghép kết quả"]
    NORMAL --> JOIN
```

`Normalize` **không được** sửa vùng nhớ chung trong lúc `Histogram` cần giá trị nguyên bản. Hướng xử lý có thể là:

- Tạo **bản sao** cho `Normalize` và giữ dữ liệu gốc cho `Histogram`.
- Chuyển `Histogram` chạy xong rồi mới trao ownership độc quyền cho `Normalize`, nếu thứ tự này phù hợp yêu cầu và không tạo phụ thuộc giả gây tắc.
- Thiết kế kết quả `Histogram` từ snapshot hoặc representation bất biến để có thể xử lý song song với bản biến đổi.

Việc quyết định in-place cần dựa trên **đồ thị phụ thuộc và hợp đồng sửa dữ liệu**, không chỉ nhìn vào việc hai operator đứng liên tiếp trên một đường đi.

### 6.1. Reference counting cho fan-out

Một kỹ thuật quản lý lifetime là **đếm tham chiếu**:

1. Khi một buffer được giao cho hai consumer độc lập, tăng số lượt sở hữu hợp lệ theo hợp đồng.
2. Mỗi consumer giảm một lượt sau khi sử dụng xong, kể cả trên đường lỗi/hủy bỏ.
3. Chỉ khi lượt sở hữu cuối được giải phóng, buffer mới có thể được tái sử dụng.

Điểm dễ sai: nếu một nhánh gọi `release()` hai lần, hoặc một nhánh quên gọi, lần lượt có thể gây **use-after-release** hoặc **leak**. Với truy cập đồng thời, thao tác cập nhật số đếm phải an toàn về thread. Reference counting cũng không tự giải quyết việc **vùng nhớ còn bị sửa** trong lúc có nhiều reader; ownership/lifetime và mutability là hai vấn đề khác nhau.

Trong hệ thống có object graph vòng, reference counting thuần có thể gặp vấn đề chu trình giữ nhau; cần chính sách vòng đời/thu gom phù hợp. Đây là chi tiết triển khai của runtime, không phải yêu cầu mọi ứng dụng dataflow tự viết reference counter.

## 7. Liên hệ với mô hình xử lý bất đồng bộ

### 7.1. `CompletableFuture`: các future không quản lý ownership thay bạn

`CompletableFuture` mô tả phụ thuộc giữa các kết quả bất đồng bộ. Nó cho phép `thenApply`, `thenCombine`, `allOf` và nhiều cách ghép DAG, nhưng **không tự sao chép dữ liệu đầu vào** hoặc ngăn hai callback sửa cùng mảng.

Ví dụ tốt hơn với hai nhánh chỉ đọc cùng một danh sách bất biến:

```java
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class ImmutableFanOut {
    record Order(String id, List<Long> pricesInCents) {
        Order {
            pricesInCents = List.copyOf(pricesInCents);
        }
    }

    record Quote(String id, long subtotal, long shipping, long total) {}

    static long subtotal(Order order) {
        long sum = 0;
        for (long price : order.pricesInCents()) {
            sum = Math.addExact(sum, price);
        }
        return sum;
    }

    static long shipping(Order order) {
        return order.pricesInCents().size() >= 3 ? 0 : 1_500;
    }

    public static void main(String[] args) {
        Order order = new Order("O-101", List.of(2_500L, 3_000L));
        ExecutorService executor = Executors.newFixedThreadPool(2);

        try {
            CompletableFuture<Long> price = CompletableFuture.supplyAsync(
                () -> subtotal(order), executor);
            CompletableFuture<Long> delivery = CompletableFuture.supplyAsync(
                () -> shipping(order), executor);

            CompletableFuture<Quote> result = price.thenCombine(delivery,
                (sub, ship) -> new Quote(
                    order.id(), sub, ship, Math.addExact(sub, ship)));

            System.out.println(result.join());
            // Quote[id=O-101, subtotal=5500, shipping=1500, total=7000]
        } finally {
            executor.shutdown();
        }
    }
}
```

Hai nhánh cùng tham chiếu `Order`, nhưng danh sách có các phần tử `Long` bất biến và được cố định bằng `List.copyOf`. Không cần sao chép toàn bộ danh sách khi chuyển vào mỗi future. Lưu ý đây là ví dụ dữ liệu nhỏ để làm rõ hợp đồng, **không chứng minh** rằng chạy song song luôn nhanh hơn xử lý tuần tự.

### 7.2. Reactive Streams: backpressure quản lý số phần tử đang bay

Trong Reactive Streams, chuỗi `Publisher → Processor → Subscriber` cho phép consumer thông báo nhu cầu qua `Subscription.request(n)`. Cơ chế này giúp giới hạn phần tử upstream được phép phát theo hợp đồng, hỗ trợ kiểm soát **số token còn đang được xử lý hoặc chờ**.

Tuy nhiên:

- `request(n)` **không tự giải phóng** `ByteBuffer` hoặc đảm bảo một payload không bị sửa sau khi phát.
- Một processor có thể giữ buffer trong cửa sổ/join, nên số phần tử được yêu cầu không luôn bằng số buffer đang giữ trong toàn pipeline.
- Với fan-out, nhánh chậm có thể kéo dài lifetime của buffer, dù nhánh nhanh đã giải phóng phần tham chiếu của nó.
- Một runtime có thể copy, share hoặc buffer theo cách riêng; cần đọc hợp đồng của framework và operator đang dùng.

```mermaid
flowchart LR
    PUB["Publisher: tạo frame"] --> PROC["Processor: transform"]
    PROC --> SUB["Subscriber: sink"]
    SUB -.->|"demand request(n)"| PROC
    PROC -.->|"demand upstream"| PUB
```

Một số thư viện sử dụng **pooled/reference-counted buffers** và yêu cầu người dùng gọi `release`; thư viện khác dựa vào GC hoặc tạo đối tượng immutable. Không nên suy luận chiến lược quản lý vùng nhớ chỉ từ việc hệ thống dùng API Reactive Streams.

### 7.3. Backpressure và bộ nhớ đang chờ

Giả sử một frame chiếm **128 KiB**, và tại thời điểm cao tải có **2.000 frame** đang nằm trong queue hoặc state của operator. Chỉ riêng payload đã chiếm khoảng:

\[
2000 \times 128\ \mathrm{KiB} = 250\ \mathrm{MiB}
\]

Chưa tính wrapper object, khóa join, metadata, cache hay các bản sao. Nếu downstream xử lý chậm hơn upstream trong thời gian dài, pool có thể hết buffer hoặc heap tăng liên tục. Cần phối hợp **queue có giới hạn, demand/backpressure, timeout, giới hạn tác vụ đồng thời và chính sách khi quá tải**. Pool chỉ tái sử dụng số buffer đã cấp phát; nó không tạo thêm năng lực xử lý và không tự loại bỏ tình trạng tắc nghẽn.

## 8. Dữ liệu phân tán: chia sẻ trong một máy khác truyền qua mạng

Khi hai operator cùng một JVM, chúng có thể trao đổi tham chiếu đối tượng nếu hợp đồng cho phép. Nhưng khi chúng ở hai **tiến trình hoặc máy khác nhau**, địa chỉ vùng nhớ của tiến trình A không tự có ý nghĩa trong tiến trình B. Thường cần:

1. Chuyển dữ liệu sang dạng truyền được (**serialization/encoding**).
2. Truyền qua mạng, IPC hoặc cơ chế shared memory đặc thù.
3. Tái tạo view hoặc vùng nhớ đọc được ở phía nhận (**deserialization/decoding**).

```mermaid
flowchart LR
    A["Worker A: object/buffer"] --> SER["Encode / serialize"]
    SER --> NET["Network / transport"]
    NET --> DES["Decode / deserialize"]
    DES --> B["Worker B: object/buffer"]
```

Một số stack mạng hỗ trợ *zero-copy* ở một phần đường truyền, nhưng phát biểu “không sao chép” phải chỉ rõ **lớp nào không copy** (ứng dụng, native buffer, kernel, thiết bị). Không có bảo đảm mặc định rằng toàn bộ dữ liệu đầu đến cuối không được copy.

Trong hệ thống có checkpoint, replay và stateful operators, buffer cũng có thể phải được **giữ lại** hoặc ghi bền cho đến khi checkpoint hoàn tất. Nếu trả buffer cho pool quá sớm, state hoặc thông điệp chưa được xác nhận có thể bị ghi đè. Ngược lại, giữ mọi buffer để phục vụ replay mà không giới hạn sẽ làm tăng bộ nhớ.

### 8.1. Sự khác nhau giữa copy vật lý và tái tạo giá trị logic

Nếu một record được tuần tự hóa rồi gửi sang máy khác, receiver nhận một **biểu diễn dữ liệu độc lập**. Nó có thể có cùng **giá trị logic** nhưng là một đối tượng và vùng nhớ khác. Khi thiết kế hợp đồng dữ liệu, nên tách:

- **Bảo toàn nội dung:** các trường và giá trị có đúng schema, version và kiểu không?
- **Bảo toàn ownership:** bên nào chịu trách nhiệm giải phóng buffer ở từng máy?
- **Bảo toàn thứ tự/lượt:** có tag, key hoặc sequence để join đúng không?
- **Bảo toàn tính nhất quán:** có thể replay/retry khi lỗi mà không tạo tác dụng phụ trùng không?

Việc dùng `byte[]`, `ByteBuffer` hay một serializer nhanh chỉ giải quyết một phần của những yêu cầu trên.

## 9. Thiết kế hợp đồng bộ nhớ theo từng nút

Hãy xét pipeline nhận ảnh và xử lý song song:

```mermaid
flowchart LR
    SRC["Source: nhận frame"] --> DECODE["Decode"]
    DECODE --> FEATURE["Trích xuất đặc trưng"]
    DECODE --> THUMB["Tạo thumbnail"]
    FEATURE --> JOIN["Join theo frameId"]
    THUMB --> JOIN
    JOIN --> STORE["Lưu kết quả"]
```

Một thiết kế hợp đồng khả thi:

| Nút | Đầu vào | Quyền trên vùng nhớ | Quy tắc vòng đời |
| --- | --- | --- | --- |
| Source | Byte từ mạng | Sở hữu buffer nhận | Chỉ trả pool sau khi downstream nhận ownership hoặc hoàn tất đọc |
| Decode | Buffer đã nhận | Đọc input, tạo frame/snapshot | Đóng input theo hợp đồng sau giải mã |
| Extract features | Snapshot pixel | Chỉ đọc | Giải phóng quyền đọc khi future hoàn thành |
| Make thumbnail | Snapshot pixel | Chỉ đọc snapshot; tạo output riêng | Không sửa snapshot chung |
| Join | Hai kết quả cùng `frameId` | Giữ object nhỏ hoặc handle cần thiết | Timeout/close khi đủ hai nhánh hoặc xử lý lỗi |
| Store | Kết quả hoàn chỉnh | Có tác dụng phụ I/O | Xác nhận/rollback theo chính sách ghi và idempotency |

Nếu `Make thumbnail` cần chỉnh sửa pixel **in-place**, nó phải nhận **bản sao** hoặc ownership độc quyền sau khi mọi reader khác kết thúc. Nếu `Extract features` vẫn giữ tham chiếu bất đồng bộ, phải chờ nó hoàn thành trước khi tái sử dụng buffer cũ.

### 9.1. Checklist cho mỗi cạnh dữ liệu

1. **Dữ liệu đang được truyền bằng giá trị hay tham chiếu?** Với Java, truyền một object reference không tự sao chép nội dung object.
2. **Có nhánh fan-out nào sẽ sửa đầu vào không?** Nếu có, phải tách bản sao hoặc lập lịch chuyển ownership rõ.
3. **Có consumer bất đồng bộ hoặc stateful không?** Nếu có, lifetime phải kéo dài đến lúc consumer thực sự hoàn tất.
4. **Ai chịu trách nhiệm release?** Tránh tình trạng cả hai bên cùng release hoặc không bên nào release.
5. **Có cần snapshot để replay/checkpoint không?** Nếu cần, không được ghi đè vùng nhớ nền trước khi snapshot được bảo toàn.
6. **Có giới hạn buffer in-flight không?** Nếu không, backpressure có thể không đủ để ngăn tích lũy trên một nhánh.
7. **Dữ liệu có nhạy cảm không?** Nếu có, chính sách xóa dữ liệu cũ và phân quyền truy cập phải phù hợp.

### 9.2. Chọn chiến lược theo yêu cầu

| Tình huống | Chiến lược khởi đầu | Điều cần xác minh |
| --- | --- | --- |
| Dữ liệu nhỏ, dễ thay đổi | Copy/defensive copy | Chi phí cấp phát có thực sự đáng kể không? |
| Nhiều nhánh cùng đọc payload lớn | Share immutable/read-only contract | Mọi tham chiếu có ngăn ghi buffer nền không? |
| Một nhánh phải sửa, các nhánh còn lại chỉ đọc | Copy-on-write hoặc copy riêng | Khi nào phát sinh bản sao; ai giữ ownership? |
| Tác vụ tuần tự, chỉ một chủ sở hữu | In-place reuse | Thực sự đã hết mọi lần đọc dữ liệu cũ chưa? |
| Dòng dữ liệu tốc độ cao, kích thước buffer ổn định | Bounded buffer pool | Giới hạn số buffer, xử lý khi pool cạn và release trên lỗi |
| Xử lý bất đồng bộ và fan-out lớn | Reference counting/lease theo runtime | Hủy, retry, double release và lifetime cuối |
| Giao tiếp giữa các tiến trình/máy | Serialization hoặc transport chuyên dụng | Boundary, định dạng, vòng đời, checkpoint và chi phí thực |

Nguyên tắc thực tế: **ưu tiên hợp đồng rõ và dữ liệu bất biến ở ranh giới chưa kiểm soát được**, rồi đo đạc để xem việc giảm copy có đáng với độ phức tạp của ownership/pooling hay không. Tối ưu bộ nhớ nếu không giữ tính đúng đắn có thể dẫn đến lỗi khó tái hiện hơn nhiều so với lợi ích tiết kiệm cấp phát.

## 10. Bài tập áp dụng

### Bài 1: phát hiện aliasing

Cho đoạn mã:

```java
byte[] input = {1, 2, 3};
byte[] a = input;
byte[] b = input;
a[1] = 99;
System.out.println(b[1]);
```

1. Giá trị được in ra là bao nhiêu?
2. Nếu hai nhánh gọi `a[1] = 99` và `sum(b)` đồng thời, kết quả `sum` có thể phụ thuộc điều gì?
3. Hãy nêu hai cách sửa để nhánh tính tổng luôn đọc đúng dữ liệu gốc.

### Bài 2: lifetime với future

Một producer mượn buffer `B` từ pool, tạo hai `CompletableFuture` cho nhánh xử lý ảnh và nhánh checksum, rồi trả `B` trước khi chờ kết quả. Hãy giải thích lỗi có thể phát sinh và viết quy tắc hoàn trả đúng. Nếu nhánh xử lý ảnh cần sửa pixel, có thể cho cả hai nhánh dùng chung `B` không?

### Bài 3: tính dung lượng bộ nhớ

Mỗi buffer chiếm **256 KiB**. Pipeline cho phép tối đa **64 buffer đang được mượn** và đã cấp phát toàn bộ buffer của pool.

1. Riêng payload của pool chiếm bao nhiêu MiB?
2. Nếu cùng lúc có thêm 128 frame 256 KiB chưa được hoàn trả và chúng **nằm ngoài pool**, dung lượng payload tăng thêm bao nhiêu MiB?
3. Vì sao tăng kích thước pool không giúp giải quyết một sink luôn chậm hơn source?

### Bài 4: chọn chiến lược

Một frame có hai consumer: `Histogram` chỉ đọc và `Blur` muốn ghi trực tiếp vào pixel. Nêu một chiến lược cho phép chúng chạy đồng thời mà vẫn bảo toàn dữ liệu gốc cho histogram. Trong trường hợp yêu cầu **không cho phép cấp phát bản sao**, cần thay đổi lịch thực thi và quyền sở hữu như thế nào?

### Đáp án tham khảo

- **Bài 1:** In `99` vì `a`, `b`, `input` cùng trỏ đến một mảng. Khi chạy đồng thời, tổng có thể thấy dữ liệu trước/sau thay đổi tùy thứ tự truy cập và đồng bộ. Có thể sao chép `input` cho nhánh sửa, hoặc bắt buộc nhánh đọc hoàn tất trước khi giao quyền sửa cho nhánh A.
- **Bài 2:** Buffer có thể bị mượn lại và ghi đè trong lúc future vẫn đọc, gây kết quả sai hoặc race. Chỉ hoàn trả sau khi **mọi nhánh sử dụng đã hoàn tất** và không còn tham chiếu được dùng tiếp; có thể dùng `allOf(...).join()` cùng `finally`, hoặc reference counting/lease theo framework. Nếu một nhánh sửa pixel, cần bản sao riêng hoặc không chạy hai thao tác trên cùng buffer trong thời gian chồng lấn.
- **Bài 3:** `64 × 256 KiB = 16 MiB`. Thêm `128 × 256 KiB = 32 MiB` payload ngoài pool; tổng các payload nêu trong đề là `48 MiB`, chưa tính metadata. Pool lớn hơn chỉ giữ được backlog lâu hơn nếu source liên tục nhanh hơn sink; cần backpressure, giới hạn in-flight hoặc nâng năng lực sink.
- **Bài 4:** Đưa một bản sao vào `Blur` và giữ snapshot gốc bất biến cho `Histogram`; hai nhánh có thể chạy song song. Nếu không được copy, để `Histogram` hoàn tất trước, sau đó chuyển ownership độc quyền của frame cho `Blur`, với điều kiện không consumer nào khác còn cần bản gốc.

## Tổng kết

Trong dataflow, **copy** giúp các nhánh có vùng nhớ độc lập, **share** giảm chi phí khi nhiều nhánh dùng chung dữ liệu có hợp đồng bất biến, còn **reuse** giảm cấp phát bằng cách sử dụng lại vùng nhớ sau lần dùng cuối. Không lựa chọn nào an toàn chỉ nhờ cấu trúc DAG hoặc API bất đồng bộ: cần xác định **ownership, mutability, aliasing, lifetime và release** trên từng cạnh. Khi có fan-out, future, Reactive Streams, trạng thái, checkpoint hoặc xử lý phân tán, quy tắc vòng đời càng quan trọng. Hợp đồng rõ ràng cùng backpressure và giới hạn buffer là nền tảng để tối ưu hiệu năng mà vẫn bảo toàn tính đúng đắn của pipeline.
