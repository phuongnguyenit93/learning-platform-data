# Chọn cấu trúc dữ liệu theo phép tra cứu hoặc cập nhật

## 1. Cấu trúc dữ liệu phải phục vụ câu hỏi của pipeline

Trong module **DATA_PROCESSING**, người học thiết kế pipeline đọc, chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng Java Collections, Stream API cũng như các mô hình batch, streaming và xử lý phân tán. Một vấn đề thực tế là cùng một tập dữ liệu có thể được dùng cho những thao tác rất khác nhau:

- Tìm một đơn hàng theo `(tenantId, orderId)`.
- Nhận bản cập nhật mới của đơn và **thay thế trạng thái cũ**.
- Kiểm tra một `eventId` đã xuất hiện hay chưa để tránh xử lý lại.
- Liệt kê các đơn có hạn giao trước một thời điểm.
- Chọn **10 đơn có mức độ ưu tiên cao nhất**.
- Giữ các sự kiện đang chờ worker khi sink chậm hơn nguồn.
- Gom tổng doanh thu theo khu vực, hoặc ghép đơn với danh mục khách hàng.

Nếu cứ dùng `ArrayList` cho mọi tác vụ, việc tìm và cập nhật theo khóa có thể phải quét hàng triệu phần tử. Nếu đổi tất cả sang `HashMap`, việc tra cứu chính xác theo khóa rất nhanh nhưng lại không tự hỗ trợ **truy vấn khoảng có thứ tự**, **top-K**, **FIFO** hay **thứ tự xuất kết quả xác định**.

**Chọn cấu trúc dữ liệu là chọn cách tổ chức trạng thái để thao tác quan trọng có chi phí và ngữ nghĩa phù hợp.** Quyết định phải dựa trên truy vấn và cập nhật thực tế, số lượng phần tử, kiểu khóa, giới hạn RAM, số worker, yêu cầu thời gian, retry và checkpoint. Không nên chọn chỉ vì một cấu trúc có độ phức tạp `O(1)` trên lý thuyết.

### 1.1. Ví dụ mở đầu

Giả sử một dịch vụ quản lý 1.000.000 đơn hiện hành. Mỗi giây:

- Nhận 5.000 thay đổi trạng thái theo `orderId`.
- Tra 10.000 đơn cụ thể theo ID.
- Cứ 5 giây xuất 100 đơn có hạn giao sớm nhất.
- Mỗi phút tổng hợp giá trị đơn theo vùng.

Nếu dùng một `List<Order>` rồi gọi `stream().filter(...)` để tìm ID, mỗi lượt tra có thể quét tuyến tính theo số đơn. Nếu xây **index bằng HashMap** theo khóa chính, tra và cập nhật theo ID thường rất rẻ. Nhưng xuất các đơn theo hạn giao vẫn cần sort hoặc một **index có thứ tự** khác.

Vì thế, một thiết kế thực tế có thể gồm **một cấu trúc lưu trạng thái chính** và **một hoặc vài chỉ mục phụ**. Đổi lại, mỗi lần cập nhật phải giữ chúng nhất quán. Tối ưu phép tra cứu bằng cách tạo thêm index thường làm **tăng chi phí cập nhật và bộ nhớ**.

## 2. Chốt bốn yếu tố trước khi chọn

### 2.1. Đơn vị bản ghi và khóa

Đầu tiên phải biết mỗi phần tử biểu diễn:

- Một **thực thể hiện hành**, ví dụ một đơn sau khi chọn revision có thẩm quyền.
- Một **sự kiện**, ví dụ một cập nhật có `eventId` riêng.
- Một **dòng chi tiết**, ví dụ `(tenantId, orderId, lineNo)`.
- Một **giá trị tổng hợp**, ví dụ `(region, windowId) -> (sum,count)`.

Bảng trạng thái “một đơn một dòng” có thể dùng `(tenantId, orderId)` làm khóa. Nhưng tập chống trùng theo `eventId` lại giải quyết câu hỏi khác. Hai sự kiện cập nhật hợp lệ của cùng đơn **không phải** bản sao chỉ vì có cùng `orderId`.

### 2.2. Tỷ lệ đọc và cập nhật

Nhiệm vụ **đọc nhiều, sửa ít** thường chấp nhận index hoặc bản sao cấu trúc để tăng tốc truy vấn. Nhiệm vụ **sửa liên tục, ít truy vấn khoảng** có thể ưu tiên một hash map thay vì duy trì nhiều cây có thứ tự. Cần ước lượng:

- `lookup(key)` diễn ra bao nhiêu lần/giây?
- `insert/upsert/delete(key)` diễn ra bao nhiêu lần/giây?
- Có truy vấn `min/max`, `range`, `topK`, `prefix` hay phân trang không?
- Dữ liệu có cần duyệt theo thứ tự nghiệp vụ không?
- Bản ghi có thay đổi **những trường tham gia index** thường xuyên không?

### 2.3. Thời gian sống và tài nguyên

Một batch có thể giữ toàn bộ dữ liệu đến khi kết thúc. Một stream vô hạn không thể giữ tất cả event ID và mọi cửa sổ mãi mãi trong RAM. Cần chọn retention, TTL, eviction, kích thước buffer, cách spill ra đĩa, state store và phục hồi sau crash.

### 2.4. Mô hình đồng thời

Một `HashMap` được một worker sở hữu khác về tính an toàn so với `HashMap` bị nhiều thread cập nhật. `ConcurrentHashMap` cung cấp thao tác đồng thời ở mức khóa, **không** tạo transaction nhiều cấu trúc. Với xử lý phân tán, map của một JVM không tự được chia sẻ giữa các máy. Phải quyết định ownership, partition và checkpoint.

## 3. Bản đồ lựa chọn cấu trúc trong Java

Bảng dưới đây nêu **chi phí điển hình** với `n` phần tử. Với hash table, `O(1)` là chi phí trung bình/kỳ vọng trong điều kiện phân bố hash phù hợp, **không** là cam kết thời gian hằng số trong mọi trường hợp.

| Cấu trúc | Tra cứu/đọc chủ yếu | Thêm/sửa/xóa | Phù hợp | Không phù hợp khi |
| --- | --- | --- | --- | --- |
| `ArrayList<E>` | `get(index)`: `O(1)`; tìm theo giá trị: `O(n)` | Thêm cuối: `O(1)` khấu hao; chèn/xóa giữa: `O(n)` | Batch hữu hạn, duyệt liên tiếp, truy cập theo chỉ số | Upsert theo ID liên tục |
| `HashMap<K,V>` | `get(key)`: trung bình `O(1)` | `put/remove`: trung bình `O(1)` | Trạng thái hiện hành, lookup/join theo khóa chính | Truy vấn thứ tự/range theo khóa |
| `HashSet<E>` | `contains`: trung bình `O(1)` | `add/remove`: trung bình `O(1)` | Kiểm tra tồn tại, tập eventId | Muốn lưu payload hoặc giải quyết phiên bản |
| `TreeMap<K,V>` | `get`, `floorEntry`, `ceilingEntry`: `O(log n)` | `put/remove`: `O(log n)` | Khoảng khóa, duyệt tăng dần, min/max | Chỉ lookup đúng khóa, update rất nhiều |
| `TreeSet<E>` | `contains`: `O(log n)` | `add/remove`: `O(log n)` | Tập có thứ tự, chọn phần tử kế cận | Muốn giữ hai bản ghi comparator xem là bằng |
| `LinkedHashMap<K,V>` | `get`: trung bình `O(1)`; duyệt có thứ tự | `put/remove`: trung bình `O(1)` | Giữ insertion/access order, cache đơn giản | Truy vấn range theo giá trị khóa |
| `ArrayDeque<E>` | Xem đầu/cuối: thường `O(1)` | Thêm/lấy ở hai đầu: khấu hao `O(1)` | Queue/deque trong một luồng | Nhiều thread chia sẻ không đồng bộ, tìm giữa |
| `PriorityQueue<E>` | `peek`: `O(1)` | `offer/poll`: `O(log n)` | Lấy phần tử tốt nhất/kém nhất, top-K | Tra và sửa tùy ý theo ID; duyệt đã sắp toàn bộ |
| `ArrayBlockingQueue<E>` | Lấy phần tử chờ theo FIFO | `put/take` có thể chặn khi đầy/rỗng | Producer–consumer bounded, backpressure | Lưu bền vững hoặc truy vấn ngẫu nhiên theo khóa |
| `ConcurrentHashMap<K,V>` | Lookup đồng thời theo khóa | `compute/merge` cho cập nhật từng khóa | State shared giữa thread | Transaction nhiều khóa hoặc snapshot toàn cục nguyên tử |

Bảng mô tả chủ yếu các phương thức thao tác chính; chi phí thực còn phụ thuộc kích thước đối tượng, GC, cache CPU, allocator, phân bố hash, lock, I/O và cách engine phân vùng.

`LinkedList` thường **không phải lựa chọn mặc định** thay `ArrayList`. Nó truy cập theo chỉ số `O(n)` và tốn thêm đối tượng/đường dẫn con trỏ. Chèn giữa có thể rẻ nếu đã cầm đúng node/iterator, nhưng **tìm vị trí cần chèn vẫn có chi phí**. Với queue trong một luồng, `ArrayDeque` thường có đặc tính sử dụng bộ nhớ và locality tốt hơn.

## 4. Nhóm truy vấn 1: tra cứu và cập nhật chính xác theo khóa

### 4.1. HashMap cho trạng thái hiện hành

Nếu tác vụ phổ biến là “lấy đơn có khóa K” hoặc “cập nhật đơn có khóa K”, `HashMap<K,V>` thường phù hợp:

~~~java
record OrderKey(String tenantId, String orderId) {}
record OrderState(long revision, long amountDong) {}

Map<OrderKey, OrderState> state = new HashMap<>();
OrderKey key = new OrderKey("A", "DH01");

state.put(key, new OrderState(1, 100_000));
OrderState current = state.get(key); // Theo đúng khóa.
~~~

Trong Java, `record` tự cung cấp `equals` và `hashCode` dựa trên **từng thành phần**. Vì vậy `("A", "DH01")` và `("B", "DH01")` là hai khóa khác nhau. Không nên nối trực tiếp chuỗi các thành phần thành một khóa không có encoding rõ: `("AB","C")` và `("A","BC")` đều tạo `"ABC"` nếu chỉ dùng phép cộng chuỗi.

**Điều kiện quan trọng:** các thuộc tính dùng để tính `equals/hashCode` không được thay đổi sau khi đưa khóa vào map. Một đối tượng khóa mutable bị đổi giá trị có thể không tìm lại được trong bucket cũ. Bản thân record có trường final, nhưng nếu trường của record trỏ tới đối tượng mutable, vẫn phải kiểm soát việc thay đổi **nội dung tham gia định danh**.

### 4.2. Update và revision không chỉ là phép `put`

Nếu đọc thay đổi không đúng thứ tự, viết:

~~~java
state.put(key, incoming);
~~~

có thể khiến bản revision 2 đến muộn ghi đè revision 3 đã lưu. HashMap chỉ hỗ trợ **truy cập theo khóa**, không biết quy tắc nghiệp vụ nào là đúng. Cần một hàm cập nhật có hợp đồng:

~~~java
static OrderState keepNewest(
        OrderState oldValue, OrderState incoming) {
    if (oldValue == null
            || incoming.revision() > oldValue.revision()) {
        return incoming;
    }
    if (incoming.revision() == oldValue.revision()
            && !incoming.equals(oldValue)) {
        throw new IllegalStateException("Revision conflict");
    }
    return oldValue;
}

state.merge(key, new OrderState(3, 130_000),
        (oldValue, incoming) -> keepNewest(oldValue, incoming));
~~~

Trong ví dụ này, `merge` chạy trên map tuần tự và giả định cùng revision phải có payload bằng nhau. Nếu có nhiều worker, cần sử dụng cấu trúc đồng thời hoặc một owner cho khóa; nếu cập nhật đồng thời cả **index phụ**, một `ConcurrentHashMap.merge` chưa đủ bảo vệ toàn bộ các cấu trúc.

### 4.3. HashSet cho “đã nhìn thấy?”; Map cho “đã thấy gì?”

`HashSet<String> seenEventIds` trả lời “event E07 đã xuất hiện chưa?”. Nhưng khi cùng `eventId` đến với payload khác nhau, set không lưu đủ thông tin để phát hiện xung đột. Khi nguồn có thể tái sử dụng ID sai quy tắc hoặc cần audit, nên lưu `Map<EventId, PayloadFingerprint>` hoặc thông tin nguồn có thẩm quyền.

Không nên dùng một `HashSet` vô hạn trong streaming để dedup. Số khóa tăng theo số event đã gặp; cần retention và state store phù hợp, hoặc sink idempotent theo khóa nguồn.

### 4.4. Khi bảng dữ liệu nằm ngoài RAM

Với vài triệu đến hàng tỷ thực thể, một `HashMap` trong mỗi worker có thể vượt heap hoặc làm GC nặng. Nếu kết quả phải bền vững và chia sẻ giữa tiến trình, có thể dùng database với **primary-key index**, key-value store hoặc state backend của engine. Quyết định giữa **bộ nhớ cục bộ** và **kho ngoài** phụ thuộc độ trễ lookup, độ bền, dung lượng, consistency, khả năng scale và chi phí vận hành.

“HashMap nhanh hơn SQL” không phải kết luận tổng quát: một lần đọc từ RAM ít chi phí I/O hơn, nhưng database có index, transaction, version, durability và chia sẻ trạng thái giữa nhiều dịch vụ mà một map đơn lẻ không cung cấp.

## 5. Nhóm truy vấn 2: tìm theo khoảng, thứ tự và phần tử kế cận

### 5.1. TreeMap cho range query

Nếu yêu cầu là “tìm những đơn có `dueAt` trước 09:00”, ta cần truy cập các phần tử **theo thứ tự hạn giao**. `HashMap<OrderKey, Order>` buộc phải quét mọi đơn để kiểm tra `dueAt`, còn một `TreeMap<Instant,...>` có thể định vị đoạn khóa cần xem:

~~~java
NavigableMap<java.time.Instant, List<String>> dueIndex =
        new TreeMap<>();

var t0800 = java.time.Instant.parse("2026-12-01T08:00:00Z");
var t0830 = java.time.Instant.parse("2026-12-01T08:30:00Z");

dueIndex.put(t0800, new ArrayList<>(List.of("DH01")));
dueIndex.put(t0830, new ArrayList<>(List.of("DH02")));

var beforeNine = dueIndex.headMap(
        java.time.Instant.parse("2026-12-01T09:00:00Z"),
        false);
~~~

`headMap(cutoff,false)` là **view** của các phần tử có khóa nhỏ hơn cutoff, không tự tạo bản sao độc lập. Nếu map gốc bị sửa, view có thể thay đổi; khi cần snapshot để phát hành, phải tạo cấu trúc riêng và bảo vệ tính nhất quán. Với một khóa thời gian có nhiều đơn, index phải lưu **tập/mảng các ID**, không thể dùng một giá trị đơn rồi `put` đè mất bản ghi cùng hạn.

Chi phí truy vấn khoảng thường gồm tìm điểm bắt đầu `O(log n)` và duyệt **k** phần tử được trả về; vì vậy nên hiểu gần `O(log n + k)`, cộng thêm chi phí truy cập các bucket và cấu trúc bên trong.

### 5.2. TreeMap và TreeSet có bẫy “bằng nhau theo comparator”

Đối với cấu trúc có thứ tự, hai phần tử có `compare(a,b)==0` thường được xem là cùng vị trí khóa. Nếu dùng comparator chỉ so `dueAt` cho `TreeSet<Order>`, hai đơn có cùng hạn giao có thể bị coi là **một** và một đơn bị loại khỏi tập.

Cần thêm **khóa phá hòa** có thẩm quyền:

~~~java
Comparator<Order> byDueAndId =
        Comparator.comparing(Order::dueAt)
                  .thenComparing(Order::orderId);
~~~

Ví dụ này giả định `Order` có hai accessor đó và `orderId` đủ duy nhất trong tập. Với nhiều tenant, khóa phá hòa nên gồm `tenantId` và `orderId`. Không dùng UUID ngẫu nhiên tạo mỗi lần đọc chỉ để né hòa, vì nó làm kết quả không tái lập được.

### 5.3. Chọn sort toàn bộ hay index duy trì liên tục?

Nếu **chỉ xuất một báo cáo vào cuối ngày**, việc giữ `ArrayList` rồi `sort` một lần có thể đơn giản và tiết kiệm chi phí update hơn. Nếu **mỗi giây lại hỏi những đơn đến hạn sớm nhất**, một index `TreeMap` cập nhật theo các thay đổi có thể giảm chi phí đọc.

Đổi lại, với mỗi đơn thay hạn, phải:

1. Gỡ khóa đơn khỏi bucket hạn **cũ**.
2. Xóa bucket nếu rỗng.
3. Cập nhật trạng thái đơn chính.
4. Thêm khóa đơn vào bucket hạn **mới**.

Bỏ quên bước 1 sẽ để **index cũ** cùng tồn tại với index mới. Kết quả có thể trả một đơn hai lần hoặc báo đơn vẫn đến hạn cũ, ngay cả khi `HashMap` trạng thái hiện hành đã đúng.

## 6. Nhóm truy vấn 3: top-K, cực trị và xử lý theo thứ tự ưu tiên

### 6.1. PriorityQueue cho phần tử tốt nhất đang chờ

`PriorityQueue` giữ phần tử đứng đầu theo comparator, phù hợp để lấy phần tử tốt nhất hoặc xấu nhất theo một tiêu chí. Các thao tác chính:

- `peek()`: xem phần tử ưu tiên nhất, thường `O(1)`.
- `offer()` / `poll()`: thêm/lấy đỉnh, `O(log n)`.
- Tìm hoặc xóa **một phần tử tùy ý theo ID** thường `O(n)`, vì queue không tạo index tra cứu theo ID.
- Iterator của `PriorityQueue` **không đảm bảo thứ tự đã sắp**, dù `poll` liên tiếp sẽ lấy theo thứ tự ưu tiên.

Ví dụ chỉ cần 3 đơn có giá trị lớn nhất trong một snapshot:

~~~java
record Candidate(String orderId, long amountDong) {}

Comparator<Candidate> bestFirst =
        Comparator.comparingLong(Candidate::amountDong)
                .reversed()
                .thenComparing(Candidate::orderId);

int k = 3;
PriorityQueue<Candidate> worstFirst =
        new PriorityQueue<>(bestFirst.reversed());

for (Candidate item : candidates) {
    if (worstFirst.size() < k) {
        worstFirst.offer(item);
    } else if (bestFirst.compare(item, worstFirst.peek()) < 0) {
        worstFirst.poll();
        worstFirst.offer(item);
    }
}

List<Candidate> topK =
        worstFirst.stream().sorted(bestFirst).toList();
~~~

Giả định `candidates` là một tập ứng viên đã hợp lệ và không có bản sao cần giải quyết. Với `n` ứng viên và K nhỏ, heap có thể dùng `O(K)` bộ nhớ bổ sung và khoảng `O(n log K)` thời gian duy trì ứng viên, thay vì sort toàn bộ `O(n log n)`. Đoạn này chỉ là **lựa chọn top-K trên một tập có điểm kết thúc**.

### 6.2. Khi cần sửa hoặc xóa ứng viên theo ID

Một đơn có thể tăng/giảm `priority` trong streaming. `PriorityQueue` không tự điều chỉnh vị trí khi đối tượng mutable bên trong bị sửa. Phải **remove rồi add**, xây lại heap hoặc dùng cấu trúc có index theo ID kết hợp thứ tự; `remove(Object)` tùy ý vẫn có thể tốn `O(n)`.

Một lựa chọn khác là `TreeSet<OrderRank>` với comparator tổng ổn định và `Map<OrderKey, OrderRank>` để biết bản cũ cần xóa. Khi update, gỡ rank cũ trước rồi thêm rank mới. Cấu trúc này hỗ trợ cập nhật theo ID qua map và thứ tự qua set, đổi lại **một bản ghi phải được phản ánh trong hai cấu trúc**.

## 7. Nhóm truy vấn 4: FIFO, LIFO và hàng chờ có giới hạn

Nếu câu hỏi là “bản ghi nào đến trước để worker nhận trước?”, cấu trúc chính không phải map hay cây mà là **queue/deque**.

- **FIFO:** `ArrayDeque.addLast` rồi `removeFirst` trong một luồng, hoặc `ArrayBlockingQueue.put/take` giữa nhiều luồng.
- **LIFO:** `ArrayDeque.push/pop` khi thuật toán cần stack.
- **Ưu tiên theo deadline:** một priority queue thay vì FIFO, nhưng thứ tự công việc phải được hợp đồng cho phép.
- **Queue bền vững:** một message broker/log riêng nếu cần phục hồi qua mất điện, giao hàng nhiều tiến trình và cơ chế ack.

Nếu nguồn phát 1.000 event/giây và downstream xử lý 800 event/giây, backlog tăng **xấp xỉ 200 event/giây** khi tốc độ giữ ổn định. Queue dung lượng 2.000 bắt đầu rỗng sẽ đầy trong khoảng `2000/200 = 10` giây. Queue bounded tạo **backpressure**, không làm downstream nhanh hơn.

Với nhiều worker, thứ tự **lấy khỏi queue** khác thứ tự **hoàn tất công việc**. Một công việc vào trước có thể được commit sau công việc vào sau. Nếu cập nhật đơn đòi trình tự theo revision, cần partition theo khóa, kiểm tra version, hoặc cơ chế tuần tự hóa phù hợp.

## 8. Kết hợp index chính và index phụ: ví dụ Java 17 hoàn chỉnh

Ví dụ dưới đây thiết kế một kho **trạng thái đơn hiện hành trong một JVM**. Hợp đồng:

- Mỗi đơn có khóa `(tenantId, orderId)`, revision tăng theo từng đơn.
- `HashMap<OrderKey, Current>` là **nguồn sự thật trong RAM** cho trạng thái hiện hành, kể cả tombstone.
- `TreeMap<Instant, TreeSet<OrderKey>>` là **chỉ mục phụ** để tìm đơn còn hiệu lực theo hạn giao tăng dần; các đơn cùng hạn được sắp theo tenant và orderId.
- Khi thay đổi `dueAt` hoặc xóa đơn, phải **gỡ index cũ trước khi thêm index mới**.
- Revision thấp không được ghi đè revision cao; cùng revision nhưng payload khác là xung đột.
- `Map` và `TreeMap` trong ví dụ **không thread-safe**, chỉ được một worker gọi tuần tự; không có database transaction, checkpoint hay độ bền sau crash.

~~~java
import java.math.BigInteger;
import java.time.Instant;
import java.util.*;
import java.util.stream.Collectors;

public final class DataStructureChoiceExample {
    private DataStructureChoiceExample() {}

    public record OrderKey(String tenantId, String orderId) {
        public OrderKey {
            if (tenantId == null || tenantId.isBlank()
                    || orderId == null || orderId.isBlank()) {
                throw new IllegalArgumentException("Blank order key");
            }
        }
    }

    public record Change(
            OrderKey key,
            long revision,
            Instant dueAt,
            String region,
            long amountDong,
            boolean deleted) {}

    public record Current(
            long revision,
            Instant dueAt,
            String region,
            long amountDong,
            boolean deleted) {}

    public record OrderView(
            OrderKey key,
            Instant dueAt,
            String region,
            long amountDong) {}

    public static final class Store {
        private static final Comparator<OrderKey> KEY_ORDER =
                Comparator.comparing(OrderKey::tenantId)
                          .thenComparing(OrderKey::orderId);

        // Index chính: tìm hoặc cập nhật theo khóa thực thể.
        private final Map<OrderKey, Current> current = new HashMap<>();

        // Index phụ: truy vấn khoảng hạn giao và thứ tự ổn định.
        private final NavigableMap<Instant, NavigableSet<OrderKey>> byDue =
                new TreeMap<>();

        private static Current checked(Change c) {
            Objects.requireNonNull(c, "change");
            Objects.requireNonNull(c.key(), "key");
            Objects.requireNonNull(c.dueAt(), "dueAt");

            if (c.revision() <= 0
                    || c.region() == null || c.region().isBlank()
                    || c.amountDong() < 0) {
                throw new IllegalArgumentException("Invalid change: " + c);
            }
            return new Current(
                    c.revision(), c.dueAt(), c.region(),
                    c.amountDong(), c.deleted());
        }

        private void removeIndex(OrderKey key, Current old) {
            if (old == null || old.deleted()) return;

            NavigableSet<OrderKey> keys = byDue.get(old.dueAt());
            if (keys == null || !keys.remove(key)) {
                throw new IllegalStateException(
                        "Missing old index for " + key);
            }
            if (keys.isEmpty()) {
                byDue.remove(old.dueAt());
            }
        }

        private void addIndex(OrderKey key, Current state) {
            if (state.deleted()) return;
            byDue.computeIfAbsent(
                    state.dueAt(),
                    unused -> new TreeSet<>(KEY_ORDER))
                    .add(key);
        }

        public void apply(Change change) {
            Current incoming = checked(change);
            OrderKey key = change.key();
            Current old = current.get(key);

            if (old != null) {
                if (incoming.revision() < old.revision()) {
                    return; // Thay đổi cũ đến muộn.
                }
                if (incoming.revision() == old.revision()) {
                    if (!incoming.equals(old)) {
                        throw new IllegalStateException(
                                "Conflicting revision for " + key);
                    }
                    return; // Retry cùng nội dung.
                }
            }

            // Trong một JVM và một owner: cập nhật hai index tuần tự.
            removeIndex(key, old);
            current.put(key, incoming);
            addIndex(key, incoming);
        }

        public Optional<Current> find(OrderKey key) {
            return Optional.ofNullable(current.get(key));
        }

        // Cận trên loại trừ, duyệt theo hạn rồi tenantId/orderId.
        public List<OrderView> dueBefore(
                Instant exclusiveCutoff, int limit) {
            Objects.requireNonNull(exclusiveCutoff, "cutoff");
            if (limit < 0) {
                throw new IllegalArgumentException("Negative limit");
            }
            if (limit == 0) return List.of();

            List<OrderView> output = new ArrayList<>();
            for (var entry :
                    byDue.headMap(exclusiveCutoff, false).entrySet()) {
                for (OrderKey key : entry.getValue()) {
                    Current state = current.get(key);
                    if (state == null || state.deleted()
                            || !state.dueAt().equals(entry.getKey())) {
                        throw new IllegalStateException(
                                "Stale index for " + key);
                    }
                    output.add(new OrderView(
                            key, state.dueAt(), state.region(),
                            state.amountDong()));
                    if (output.size() == limit) {
                        return List.copyOf(output);
                    }
                }
            }
            return List.copyOf(output);
        }

        // Tính tổng trên trạng thái hiện hành, không cộng tombstone.
        public SortedMap<String, BigInteger> totalByRegion() {
            SortedMap<String, BigInteger> sums =
                    current.values().stream()
                    .filter(value -> !value.deleted())
                    .collect(Collectors.groupingBy(
                            Current::region,
                            TreeMap::new,
                            Collectors.reducing(
                                    BigInteger.ZERO,
                                    value -> BigInteger.valueOf(
                                            value.amountDong()),
                                    BigInteger::add)));
            return Collections.unmodifiableSortedMap(sums);
        }
    }

    public static void main(String[] args) {
        Store store = new Store();
        var a1 = new OrderKey("A", "DH01");
        var a2 = new OrderKey("A", "DH02");
        var a3 = new OrderKey("A", "DH03");
        var b1 = new OrderKey("B", "DH01");

        Instant t0030 = Instant.parse("2026-12-01T00:30:00Z");
        Instant t0100 = Instant.parse("2026-12-01T01:00:00Z");
        Instant t0200 = Instant.parse("2026-12-01T02:00:00Z");

        store.apply(new Change(a1, 1, t0200, "HCM", 100_000, false));
        store.apply(new Change(a2, 1, t0100, "HCM", 200_000, false));
        store.apply(new Change(b1, 1, t0100, "HN", 300_000, false));
        store.apply(new Change(a3, 1, t0100, "HCM", 50_000, false));

        // Đổi hạn và số tiền: phải cập nhật cả index chính và phụ.
        store.apply(new Change(a1, 2, t0030, "HCM", 120_000, false));
        store.apply(new Change(a2, 2, t0100, "HCM", 200_000, true));

        // Bản revision cũ đến sau không được ghi đè version 2.
        store.apply(new Change(a1, 1, t0200, "HCM", 100_000, false));

        System.out.println(store.find(a1).orElseThrow().revision());
        // 2

        System.out.println(store.dueBefore(t0200, 10).stream()
                .map(view -> view.key().tenantId() + "/"
                        + view.key().orderId()).toList());
        // [A/DH01, A/DH03, B/DH01]

        System.out.println(store.totalByRegion());
        // {HCM=170000, HN=300000}
    }
}
~~~

### 8.1. Vì sao dùng cả HashMap lẫn TreeMap?

**Tìm chính xác theo ID:** `current.get(key)` thường có chi phí trung bình gần `O(1)`.

**Liệt kê hạn trước cutoff:** `byDue.headMap(cutoff,false)` chỉ đi qua các bucket có hạn nằm trong phạm vi; mỗi bucket có `TreeSet<OrderKey>` để trả thứ tự xác định cho những đơn cùng hạn. Chi phí phụ thuộc số hạn khác nhau, số bản ghi trả về và thao tác sắp xếp duy trì các khóa trong bucket.

**Cập nhật hạn:** phải xóa vị trí trong `byDue` rồi thêm vị trí mới. Với `d` hạn khác nhau và bucket kích thước `b`, chi phí cây thường liên quan `O(log d)` cho việc tìm bucket và `O(log b)` cho thao tác set. Một `HashMap` đơn lẻ tránh chi phí index phụ này nhưng mỗi truy vấn hạn sẽ phải duyệt toàn bộ `n` đơn.

**Xóa đơn:** tombstone được giữ trong `current` để revision xóa không bị bản cũ đến muộn “phục sinh”; nhưng được loại khỏi `byDue` và phép tính tổng active.

**Bản sao:** nếu cùng khóa, revision và payload, `apply` không đổi trạng thái; đây là lũy đẳng theo bản cập nhật đó. Bản revision thấp hơn không làm lùi trạng thái, nhưng không thể thay thế cơ chế checkpoint/dedup sự kiện cho toàn pipeline.

### 8.2. Giới hạn và cải tiến trong hệ thống thật

Hàm `apply` ở ví dụ cập nhật hai cấu trúc **tuần tự trong RAM**. Nếu có lỗi nghiêm trọng giữa lệnh gỡ index và thêm index, index phụ có thể tạm sai. Nếu nhiều thread gọi đồng thời, có thể xảy ra race. Trong sản phẩm:

- Dùng **một owner** tuần tự cho partition/khóa, hoặc lock/transaction bao quanh toàn bộ thay đổi liên quan; không chỉ đổi `HashMap` thành `ConcurrentHashMap` rồi coi là xong.
- Với state lớn hoặc cần durability, dùng database có **secondary index** và transaction, hoặc state backend của engine có snapshot/checkpoint phù hợp.
- Nếu cần đọc snapshot nhất quán khi vẫn có update, phải đồng bộ cách đọc hoặc dùng phiên bản bất biến/MVCC, không để reader quan sát map chính và index phụ ở hai thời điểm khác nhau.
- Nếu số đơn quá lớn, index phụ có thể tiêu tốn lượng RAM đáng kể; cần đo chi phí thực, tối ưu dữ liệu lưu trong bucket hoặc dùng query/index của kho ngoài.
- Mã không có cleanup/TTL cho các tombstone; retention của tombstone phải tương thích với nguồn có thể replay lại bản cũ.

## 9. Những đánh đổi về thuật toán và tài nguyên

### 9.1. Càng nhiều index, cập nhật càng đắt

Giả sử mỗi đơn vừa có `Map<OrderKey,Current>`, index theo `dueAt`, index theo `region` và index theo `priority`. Một thay đổi cập nhật cả ba trường có thể phải **gỡ ba liên kết cũ và thêm ba liên kết mới**, kiểm tra ràng buộc duy nhất, rồi commit nhất quán.

Số index lớn giúp nhiều loại truy vấn nhanh hơn nhưng:

- Dùng thêm **tham chiếu và bộ nhớ**.
- Tăng **độ trễ ghi**.
- Tăng nguy cơ **index stale** khi có lỗi giữa các bước.
- Tăng chi phí phục hồi và checkpoint state.
- Tăng complexity của xử lý đổi schema/rule version.

Chỉ xây index cho các truy vấn **đủ thường xuyên hoặc đủ quan trọng** để lợi ích đọc vượt chi phí ghi/duy trì.

### 9.2. Ví dụ ước lượng RAM

Nếu có 1.000.000 khóa và **giả sử đo được** mỗi entry của một cấu trúc (bao gồm key/value cùng overhead được phân bổ) tốn khoảng **200 byte**, ước lượng một cấu trúc đó là:

\[
1{,}000{,}000\times200
=200{,}000{,}000\ \mathrm{byte}
\approx190.7\ \mathrm{MiB}
\]

Đây là **một giả thiết minh họa, không phải kích thước chuẩn của HashMap Java**. RAM thực phụ thuộc layout JVM, compressed references, chuỗi, số field, capacity, load factor, đối tượng được chia sẻ, số index và GC. Nếu dữ liệu được copy nhiều lần hoặc còn nằm trong queue/buffer, tổng heap có thể lớn hơn nhiều.

Nên đo với dữ liệu đại diện, đặt **giới hạn số khóa, giới hạn byte, retention và chỉ số cảnh báo**, thay vì lấy con số entry trung bình trong tài liệu làm cam kết tài nguyên.

### 9.3. Chi phí trên giấy và chi phí thực

Big-O mô tả tăng trưởng theo n, không tự cho biết độ trễ tuyệt đối. Một `ArrayList` nhỏ được duyệt tuần tự có thể nhanh hơn một `HashMap` cho vài chục phần tử do locality, chi phí hash và cấp phát. Ngược lại, khi mỗi giây cần hàng nghìn lần tra theo ID trên triệu đơn, quét List trở nên tốn kém.

Các điều kiện thực tế cần đo:

- Kích thước tập, tỷ lệ thao tác `get/put/delete/range/topK`.
- Phân bố khóa, tỷ lệ khóa nóng (**hot key/skew**).
- Độ lớn value, số allocation và áp lực GC.
- Chi phí khóa/đồng bộ khi nhiều thread dùng chung state.
- Tốc độ I/O của sink, network shuffle và lưu checkpoint.
- Độ mới của dữ liệu và yêu cầu hiển thị kết quả xác định.

Không benchmark bằng một nguồn nhỏ nếu môi trường sản xuất có 10 triệu bản ghi và nhiều worker. Không dùng benchmark chỉ đo `get` để kết luận cấu trúc tối ưu cho workload mà `update` chiếm phần lớn.

## 10. Batch, streaming và phân tán: chọn cấu trúc ở đâu?

### 10.1. Batch hữu hạn

Trong batch, có thể đọc thành `ArrayList` để xử lý theo lô, dùng `HashMap` cho hash join, `Collectors.groupingBy` cho nhóm, rồi `sort` khi xuất kết quả. Nếu chỉ cần một truy vấn sắp xếp cuối đợt, duy trì `TreeMap` mọi lúc có thể là chi phí không cần thiết.

Với dữ liệu lớn vượt RAM, lựa chọn phải xét **external sort**, partition theo khóa, spill to disk và database index. `Stream.sorted()` có thể cần gom nhiều phần tử và không tạo phép sort streaming không giới hạn bộ nhớ cho nguồn vô hạn.

Khi batch song song, map cục bộ theo partition rồi merge kết quả có thể giảm tranh chấp. Với aggregate cộng được như `(sum,count)`, các nhánh có thể kết hợp, nhưng nếu dùng `double` thì thứ tự cộng khác nhau có thể tạo chênh lệch nhỏ. Với tiền, nên dùng số nguyên hoặc `BigDecimal` thích hợp.

### 10.2. Streaming liên tục

Một stream vô hạn không thể giữ toàn bộ các event trong `List` hay `HashSet` mãi mãi. Thông thường:

- Dùng **state store theo khóa** cho bản hiện hành hoặc dedup có retention.
- Dùng **queue bounded** cho công việc đang chờ và tạo backpressure.
- Dùng **state theo (key, window)** cho tổng hợp event time; đóng/dọn theo watermark và chính sách late data.
- Dùng **index thứ cấp có giới hạn** nếu thường xuyên cần truy vấn khoảng/top-K trên tập trạng thái đang hoạt động.
- Dùng **checkpoint với offset/position nguồn** để phục hồi, không chỉ snapshot ngẫu nhiên của một map RAM.

TTL quá ngắn có thể khiến sự kiện gửi lại sau TTL được tính như mới. TTL quá dài làm state phình lên. Nếu một event cập nhật lại số tiền hoặc khu vực, cần gỡ đóng góp cũ trước khi áp mới thay vì chỉ cộng thêm.

### 10.3. Xử lý phân tán

Trong hệ phân tán, `HashMap` của worker A **không chia sẻ bộ nhớ** với worker B. Dữ liệu thường được phân vùng theo khóa để các thay đổi liên quan đi tới đúng owner. Nếu cần join theo `(tenantId, customerId)`, cả hai phía phải phân vùng/tra theo **cùng khóa đầy đủ**; không được chỉ hash `customerId` ở một phía.

Một số chiến lược:

| Nhu cầu | Chiến lược có thể dùng | Điều kiện đúng |
| --- | --- | --- |
| Hash join lớn | Shuffle theo khóa, xây hash index ở phía thích hợp | Khóa thống nhất, kiểm soát số dòng nhân khi join |
| Dimension nhỏ, đọc nhiều | Broadcast bảng tra cứu | Snapshot dimension đồng nhất giữa các worker |
| Top-K toàn cục | Top-K cục bộ rồi merge ứng viên | Cùng comparator và tie-breaker xác định |
| GroupBy phân tán | Pre-aggregate theo khóa rồi merge | Phép gộp đúng hợp đồng và không tính trùng |
| State update theo ID | Keyed state có owner/partition | Rebalance chuyển state và offset nhất quán |
| Truy vấn range toàn cục | Range partition / global sort / index ngoài | Không nhầm thứ tự cục bộ với thứ tự toàn cục |

**Hot key:** nếu 70% sự kiện thuộc cùng một khách/region, partition giữ khóa đó có thể quá tải dù các worker khác rảnh. Thay đổi cách phân vùng hoặc pre-aggregate có thể giảm skew nếu phép toán cho phép. Không tự thêm salt vào khóa định danh mà quên hợp nhất hoặc giải quyết thứ tự cập nhật của cùng thực thể.

## 11. Đồng thời, độ bền và ranh giới commit

### 11.1. ConcurrentHashMap chỉ bảo vệ cập nhật theo khóa

Ví dụ `ConcurrentHashMap.merge(key, delta, Long::sum)` có thể tránh mất cập nhật trên **một khóa**. Nhưng chuyển một đơn từ vùng HCM sang HN đòi trừ ở HCM và cộng sang HN. Hai thao tác riêng có thể bị quan sát ở trạng thái **nửa chừng**.

Một chỉ mục thứ cấp khác còn tạo nhiều điểm cập nhật. Nếu cần snapshot nhất quán hoặc giao dịch nhiều khóa, phải dùng khóa/owner phù hợp, transaction, MVCC hoặc cơ chế checkpoint nhất quán của engine. Không suy luận “thread-safe map” thành “pipeline exactly-once”.

### 11.2. Queue trong RAM không là checkpoint

Nếu worker lấy event khỏi `ArrayBlockingQueue` rồi chết, event đó không tự quay lại queue. Nếu reader đã commit offset trước khi sink ghi thành công, có nguy cơ mất dữ liệu.

Phải phân biệt:

~~~text
read/enqueue event
    != apply state successfully
    != sink commit successfully
    != checkpoint position + state durably committed
~~~

Khi restart, nguồn có thể phát lại các event chưa commit. Kết quả an toàn cần **idempotent upsert**, version guard, dedup hoặc transaction/checkpoint phù hợp. Độ bền là thuộc tính của **quy trình lưu trạng thái và commit**, không phải thuộc tính mặc định của `HashMap`, `TreeMap` hay `PriorityQueue`.

### 11.3. Chiến lược tránh mất nhất quán khi giữ nhiều index

Với ví dụ có index chính và phụ:

1. **Một writer/owner trong một JVM:** đơn giản, dễ kiểm soát thứ tự; cần chặn hoặc tạo snapshot cho reader nếu muốn nhất quán.
2. **Lock bảo vệ cập nhật và đọc:** hỗ trợ nhất quán trong tiến trình nhưng tăng contention; cần xử lý crash độc lập.
3. **Database giao dịch với secondary index:** thích hợp khi cần durability, đọc nhiều phiên bản và nhiều tiến trình cùng truy cập.
4. **State backend của stream engine:** có thể cung cấp keyed state và checkpoint nhất quán theo giới hạn công cụ.
5. **Rebuild index từ state chính:** hữu ích nếu index phụ là dữ liệu dẫn xuất, cho phép tạo lại an toàn sau lỗi. Cần xác định thời điểm rebuild và khóa phiên bản nguồn.

Một số engine cung cấp checkpoint exactly-once trong phạm vi state/connector cụ thể; không tự kết luận mọi sink ngoài hệ thống được bảo vệ theo cùng mức bảo đảm.

## 12. Kiểm thử tính đúng và đo hiệu năng

### 12.1. Ma trận kiểm thử chức năng

| Trường hợp | Điều cần xác minh |
| --- | --- |
| Tra cứu theo `OrderKey(A,DH01)` và `OrderKey(B,DH01)` | Không trộn tenant |
| Update revision cao hơn | Trạng thái chính thay đổi đúng, index phụ được cập nhật |
| Revision thấp đến muộn | Không ghi đè giá trị mới |
| Cùng revision và cùng payload | Không thay đổi trạng thái hoặc tạo dòng index trùng |
| Cùng revision khác payload | Phát hiện xung đột, không chọn ngẫu nhiên |
| Thay dueAt | Khóa cũ biến mất khỏi bucket cũ, xuất ở bucket mới |
| Tombstone/xóa | Bản cũ không còn trong chỉ mục active; revision xóa vẫn được ghi nhận |
| Hai đơn cùng hạn | Không bị gộp; tie-breaker xác định |
| Query cutoff loại trừ | Đơn có `dueAt == cutoff` không xuất |
| `limit = 0` | Trả danh sách rỗng |
| `limit < 0` | Từ chối theo hợp đồng |
| Cập nhật vùng | Tổng theo vùng phản ánh **trạng thái mới**, không cộng lại bản cũ |
| Đảo thứ tự duyệt state | Kết quả truy vấn theo index vẫn có thứ tự đã chốt |
| Xử lý nhiều worker | Không có race/dirty index nếu giao thức ownership đúng |
| Restart từ checkpoint | Không mất hoặc nhân đôi kết quả đã cam kết |
| Tập không có dữ liệu | Lookup rỗng, top-K rỗng, range query rỗng |
| Tăng dữ liệu đến hàng triệu phần tử | Bộ nhớ, GC, latency và tốc độ update trong giới hạn đo được |

### 12.2. Bất biến của hai chỉ mục

Gọi `M` là map trạng thái chính, `I` là index hạn giao. Với ví dụ ở phần 8, cần kiểm chứng:

1. **Mọi khóa có bản ghi hiện hành chưa xóa trong M xuất hiện đúng một lần trong I**, tại đúng bucket `dueAt`.
2. **Không có khóa bị xóa hoặc không có trong M** xuất hiện trong I.
3. Không có bucket rỗng tồn tại sau khi xóa phần tử cuối nếu đó là quy ước quản lý bộ nhớ.
4. Trong một bucket, các khóa được sắp theo `(tenantId, orderId)`; cùng `OrderKey` không xuất hai lần.
5. Kết quả `dueBefore(cutoff, limit)` đúng thứ tự hạn rồi ID, và mọi phần tử có hạn **nhỏ hơn cutoff**.
6. Tổng theo khu vực chỉ tính **trạng thái hiện hành chưa xóa**, một thực thể một lần.
7. Cùng chuỗi thay đổi có thẩm quyền và cùng phiên bản luật tạo trạng thái cuối tương đương sau retry.
8. Đầu vào chứa xung đột revision phải báo lỗi thay vì làm index sai âm thầm.

### 12.3. Kiểm thử Java minh họa

~~~java
// Đặt trong phương thức test với DataStructureChoiceExample.
var store = new DataStructureChoiceExample.Store();
var key = new DataStructureChoiceExample.OrderKey("A", "DH01");
var oldDue = java.time.Instant.parse("2026-12-01T02:00:00Z");
var newDue = java.time.Instant.parse("2026-12-01T00:30:00Z");

store.apply(new DataStructureChoiceExample.Change(
        key, 1, oldDue, "HCM", 100_000, false));
store.apply(new DataStructureChoiceExample.Change(
        key, 2, newDue, "HCM", 120_000, false));
store.apply(new DataStructureChoiceExample.Change(
        key, 1, oldDue, "HCM", 100_000, false));

var allBeforeThree = store.dueBefore(
        java.time.Instant.parse("2026-12-01T03:00:00Z"), 10);
if (allBeforeThree.size() != 1
        || !allBeforeThree.get(0).dueAt().equals(newDue)
        || store.find(key).orElseThrow().revision() != 2) {
    throw new AssertionError("Stale or duplicated due index");
}

store.apply(new DataStructureChoiceExample.Change(
        key, 3, newDue, "HCM", 120_000, true));
if (!store.dueBefore(
        java.time.Instant.parse("2026-12-01T03:00:00Z"), 10).isEmpty()
        || !store.find(key).orElseThrow().deleted()) {
    throw new AssertionError("Tombstone did not clear active index");
}
~~~

Đây là test chức năng minh họa, không thay thế kiểm thử với nhiều lịch thực thi, crash giữa các lệnh cập nhật, checkpoint và database thật. Trong dự án nên bổ sung JUnit, property-based test, tập bản ghi có hàng nghìn khóa trùng thời điểm và kiểm tra hệ quả của các thay đổi schema hoặc quy tắc chuẩn hóa.

### 12.4. Benchmark đúng workload

Để đo cấu trúc nào phù hợp, hãy chuẩn bị ít nhất:

- **Dataset:** số phần tử, chiều dài chuỗi khóa, kích thước payload, số tenant và độ lệch phân bố.
- **Workload mix:** tỉ lệ `get/upsert/delete/range/topK` và tần suất sửa trường index.
- **Điều kiện:** heap, GC, số thread, partition, warmup và phiên bản JDK.
- **Đo:** p50/p95/p99 latency từng loại thao tác, throughput, RAM sau ổn định, GC pause, số allocation, queue depth và chi phí checkpoint.
- **Kiểm chứng:** so sánh kết quả đầu ra với một cách tính tham chiếu đúng trước khi tối ưu.

Microbenchmark Java nên dùng công cụ phù hợp (ví dụ JMH) khi cần kết luận định lượng; không suy ra hiệu năng từ một phép đo `System.nanoTime()` duy nhất trên vài phần tử. Khi tối ưu một phép tra, cần kiểm tra phần **cập nhật index** có trở thành nút nghẽn mới hay không.

## 13. Bài thực hành: chọn đúng cấu trúc theo yêu cầu

Một nền tảng quản lý vận chuyển có 500.000 đơn hiện hành, 200.000 event/giờ và những nhu cầu:

- A: Lấy thông tin một đơn theo `(tenantId, orderId)`.
- B: Nhận version mới và thay thông tin cũ; không cho version thấp ghi đè.
- C: Hiển thị 100 đơn có hạn giao gần nhất.
- D: Lấy 10 đơn có priority cao nhất trong một báo cáo cuối ngày.
- E: Chuyển event từ reader tới hai worker trong một JVM, không được tăng RAM vô hạn.
- F: Tính tổng số tiền theo khu vực và phục hồi sau crash.

**Câu hỏi 1.** Với A và B, chọn cấu trúc nào? — **HashMap hoặc keyed state store** theo khóa ghép. Phần ứng dụng quyết định version nào thắng; map không tự làm việc này.

**Câu hỏi 2.** Với C, `HashMap` có đủ không? — Có thể quét toàn map rồi sort khi truy vấn ít. Nếu truy vấn liên tục và update hạn không quá nhiều, thêm **TreeMap theo dueAt** với tập khóa có thứ tự có thể phù hợp. Khi cập nhật, xóa chỉ mục cũ và thêm chỉ mục mới.

**Câu hỏi 3.** Với D, có nhất thiết sort toàn bộ 500.000 đơn? — **Không** khi chỉ cần top 10 từ một tập hữu hạn: có thể dùng heap K phần tử. Cần comparator có khóa phá hòa ổn định để chọn đúng kết quả tại ranh giới.

**Câu hỏi 4.** Với E, chọn `ArrayDeque` hay `ArrayBlockingQueue`? — Nếu reader/worker là nhiều thread chia sẻ queue, **ArrayBlockingQueue có capacity** hỗ trợ producer–consumer an toàn và backpressure. `ArrayDeque` không thread-safe khi truy cập đồng thời không được bảo vệ.

**Câu hỏi 5.** Với F, một `ConcurrentHashMap<Region, Long>` có đủ để bảo đảm an toàn sau mất điện? — **Không**. Nó có thể hỗ trợ cập nhật đồng thời trong RAM nhưng cần **durable state/checkpoint**, thứ tự cam kết nguồn–sink và cơ chế replay/idempotency phù hợp.

**Câu hỏi 6.** Nếu dữ liệu càng nhiều thì cứ thêm mọi loại index có phải tốt nhất? — **Không**. Index làm phép đọc nhanh hơn theo một số truy vấn nhưng tăng RAM, chi phí ghi và số điểm phải duy trì nhất quán. Chỉ giữ index đáp ứng nhu cầu đo được.

**Câu hỏi 7.** Khi worker cập nhật trạng thái chính xong nhưng chết trước khi cập nhật chỉ mục hạn, dữ liệu có thể thế nào? — **State và index không khớp**. Cần transaction/lock phù hợp trong cùng tiến trình, store có cơ chế cập nhật nhất quán hoặc khả năng rebuild index từ state chính và checkpoint.

**Câu hỏi 8.** Trong hệ phân tán, các worker dùng cùng `HashMap` class có đồng nghĩa chúng chia sẻ trạng thái không? — **Không**. Mỗi JVM có bộ nhớ riêng; cần partition theo khóa, state backend/broker và giao thức chuyển quyền sở hữu/checkpoint.

## 14. Checklist quyết định cấu trúc dữ liệu

Trước khi chốt một cấu trúc, hãy xác nhận:

1. **Truy vấn chính là gì?** Tra đúng khóa, duyệt có thứ tự, range, top-K, queue, hay tổng hợp?
2. **Độ lớn và tỷ lệ đọc/ghi ra sao?** Dữ liệu nhỏ, batch hữu hạn hay stream liên tục?
3. **Khóa có đúng và bất biến không?** Có thiếu tenant, chuẩn hóa sai, hoặc comparator thiếu tie-breaker không?
4. **Có cần index phụ không?** Nếu có, cập nhật và xóa index cũ được thực hiện nhất quán thế nào?
5. **Bộ nhớ có giới hạn không?** Retention, TTL, eviction, spill và cảnh báo tăng state ra sao?
6. **Ai sở hữu dữ liệu?** Một thread, nhiều thread hay nhiều worker phân tán?
7. **Có cần khôi phục không?** RAM, durable state, checkpoint và sink commit liên kết thế nào?
8. **Có thể kiểm chứng không?** Kết quả đúng theo khóa/grain và đối soát được sau retry, thay số worker hoặc chia lại batch?

**Kết luận:** `ArrayList` phù hợp lưu và duyệt một lô có thứ tự, `HashMap`/`HashSet` cho tra cứu và nhận diện tồn tại theo khóa, `TreeMap`/`TreeSet` cho truy vấn thứ tự và khoảng, `PriorityQueue` cho cực trị/top-K, còn queue bounded cho điều tiết luồng công việc. Nhưng trong pipeline thực tế, **đúng cấu trúc chưa đủ**: điều quyết định là hợp đồng khóa, chi phí cập nhật, giới hạn tài nguyên và tính nhất quán của trạng thái với checkpoint và kết quả đầu ra. Khi chọn dựa trên workload rồi đo/kiểm chứng các bất biến, pipeline Java Collections và Stream API trong batch, streaming hoặc xử lý phân tán sẽ vừa hiệu quả vừa đáng tin cậy.
