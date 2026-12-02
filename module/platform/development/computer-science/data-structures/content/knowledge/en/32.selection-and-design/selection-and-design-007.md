# Kết hợp bảng băm với danh sách đôi để xây bộ đệm LRU

Trong module **COMPUTER_SCIENCE_DATA_STRUCTURES**, ta lựa chọn cấu trúc dữ liệu dựa trên bất biến, thao tác cần hỗ trợ và chi phí thời gian, bộ nhớ. Ở chương **Lựa chọn và thiết kế**, bộ đệm LRU (*Least Recently Used*) là ví dụ điển hình cho việc kết hợp hai cấu trúc dữ liệu để tạo ra một hành vi mà mỗi cấu trúc riêng lẻ khó đáp ứng hiệu quả.

Một bộ đệm LRU giữ tối đa một số lượng mục đã định. Khi cần thêm mục mà bộ đệm đã đầy, nó loại bỏ mục **ít được truy cập gần đây nhất**. Để vừa tìm mục theo khóa nhanh, vừa xác định nhanh mục cũ nhất, ta kết hợp:

- **Bảng băm (HashMap):** ánh xạ khóa đến nút chứa mục, hỗ trợ tìm kiếm trung bình O(1).
- **Danh sách liên kết đôi:** duy trì thứ tự sử dụng gần đây, cho phép chuyển một nút lên đầu hoặc xóa nút ở bất kỳ vị trí nào trong O(1) khi đã có tham chiếu đến nút đó.

## 1. LRU giải quyết bài toán gì?

Giả sử một ứng dụng chỉ có thể giữ ba mục trong bộ nhớ đệm. Các mục được truy cập theo thứ tự:

`A, B, C, A, D`

Sau khi truy cập A, B, C, danh sách đã đầy. Lần truy cập A làm A trở thành mục vừa được dùng gần nhất. Khi D được thêm, B là mục ít được truy cập gần đây nhất và bị loại bỏ.

Bộ đệm LRU hữu ích khi các mục vừa được sử dụng có khả năng tiếp tục được sử dụng trong tương lai gần. Một số ứng dụng:

- Cache kết quả truy vấn hoặc dữ liệu đọc từ thiết bị.
- Cache nội dung trang, ảnh hoặc đối tượng trong máy chủ.
- Cache các cấu trúc đã phân tích hoặc biên dịch.
- Cache dữ liệu trong ứng dụng có tập truy cập thường xuyên nhỏ hơn toàn bộ dữ liệu.

LRU là chính sách thay thế dựa trên **độ gần đây của lần truy cập**. Nó không dự đoán chính xác tương lai và không đảm bảo luôn giữ đúng tập mục sẽ được dùng tiếp theo. Nếu workload có tính tuần hoàn hoặc quét tuần tự qua một tập lớn, LRU có thể loại bỏ các mục hữu ích rồi lại phải nạp chúng.

## 2. Vì sao cần kết hợp hai cấu trúc?

Nếu chỉ dùng danh sách liên kết đôi, ta có thể giữ thứ tự từ mới nhất đến cũ nhất và xóa nút cuối trong O(1). Tuy nhiên, muốn tìm một khóa bất kỳ, ta phải duyệt danh sách, tốn O(n).

Nếu chỉ dùng bảng băm, ta tìm được mục theo khóa nhanh, nhưng bảng băm không duy trì thứ tự truy cập. Khi bộ đệm đầy, ta không thể biết mục nào là mục ít được dùng gần đây nhất nếu không lưu thêm thông tin thứ tự.

Kết hợp hai cấu trúc giải quyết hai yêu cầu:

| Nhu cầu | Cấu trúc đảm nhiệm | Thao tác |
|---|---|---|
| Tìm nút theo khóa | HashMap | Tra cứu trung bình O(1) |
| Đưa nút vừa truy cập lên đầu | Danh sách đôi | Cắt và nối lại nút trong O(1) |
| Xác định mục cũ nhất | Danh sách đôi | Nút ngay trước sentinel cuối |
| Xóa mục bị loại khỏi bộ đệm | Danh sách đôi và HashMap | Gỡ nút, xóa ánh xạ |
| Cập nhật giá trị của khóa đã tồn tại | HashMap và nút tương ứng | Cập nhật giá trị, chuyển lên đầu |

Bảng băm lưu tham chiếu trực tiếp đến nút trong danh sách. Nhờ đó, ta không cần tìm vị trí của nút bằng cách duyệt danh sách.

## 3. Bất biến của bộ đệm LRU

Ta quy ước danh sách được sắp từ **mới được sử dụng nhất (MRU)** ở đầu đến **ít được sử dụng gần đây nhất (LRU)** ở cuối.

Có thể dùng hai nút lính canh (*sentinel*) `head` và `tail`:

~~~text
head <-> [MRU] <-> [mục] <-> [mục] <-> [LRU] <-> tail
           ^
           |
       mới nhất

HashMap:
khóa A -> nút A
khóa B -> nút B
khóa C -> nút C
~~~

`head` và `tail` không chứa dữ liệu thực. Chúng giúp thao tác ở hai đầu danh sách nhất quán, tránh phải xử lý riêng trường hợp danh sách rỗng hoặc chỉ có một nút.

Một cài đặt đúng cần giữ các bất biến sau:

1. Mỗi khóa đang có trong bộ đệm ánh xạ đến đúng một nút dữ liệu trong danh sách.
2. Mỗi nút dữ liệu trong danh sách có đúng một ánh xạ tương ứng trong bảng băm.
3. Số nút dữ liệu trong danh sách bằng số phần tử trong HashMap.
4. Nút ngay sau `head` là MRU; nút ngay trước `tail` là LRU.
5. Với mọi nút dữ liệu x, hai liên kết phải nhất quán: `x.prev.next == x` và `x.next.prev == x`.
6. Số mục không vượt quá sức chứa tối đa sau khi một thao tác `put` hoàn tất.

Bất biến thứ nhất và thứ hai bảo đảm hai cấu trúc không bị lệch nhau. Bất biến thứ tư bảo đảm ta luôn chọn đúng mục cần loại bỏ.

## 4. Các thao tác cốt lõi

### Lấy một mục (`get`)

Khi gọi `get(key)`:

1. Tra cứu `key` trong HashMap.
2. Nếu không có, trả về kết quả báo không tìm thấy.
3. Nếu có, lấy nút tương ứng.
4. Gỡ nút khỏi vị trí hiện tại trong danh sách.
5. Nối nút ngay sau `head`, đánh dấu nó là MRU.
6. Trả về giá trị của nút.

Vì HashMap giữ tham chiếu trực tiếp đến nút, bước tìm kiếm không cần duyệt danh sách. Hai thao tác nối/gỡ liên kết cũng chỉ cập nhật một số con trỏ.

### Thêm hoặc cập nhật một mục (`put`)

Khi gọi `put(key, value)`:

- Nếu khóa đã tồn tại, cập nhật giá trị của nút và chuyển nút đó lên đầu danh sách.
- Nếu khóa chưa tồn tại, tạo nút mới, thêm ánh xạ vào HashMap và nối nút vào đầu danh sách.
- Nếu số mục vượt sức chứa, lấy nút ngay trước `tail`, gỡ nút khỏi danh sách và xóa khóa tương ứng khỏi HashMap.

Một điểm quan trọng: cập nhật giá trị của khóa đã tồn tại thường cũng được xem là một lần sử dụng, nên mục đó chuyển thành MRU.

### Xóa một mục (`remove`)

Tra cứu nút theo khóa trong HashMap. Nếu tìm thấy, xóa ánh xạ, gỡ nút khỏi danh sách và trả về giá trị. Nếu không tìm thấy, trả về kết quả báo không có mục.

### Xác định mục bị loại bỏ

Không cần quét danh sách. Nút `tail.prev` luôn là LRU, miễn là bất biến thứ tự được duy trì. Gỡ nút này và xóa ánh xạ của nó hoàn tất việc thay thế mục trong O(1) thao tác cấu trúc.

## 5. Ví dụ từng bước

Giả sử sức chứa bằng 3. Danh sách được viết từ MRU sang LRU:

| Thao tác | Thứ tự sau thao tác | Mục bị loại |
|---|---|---|
| `put(A)` | A | — |
| `put(B)` | B, A | — |
| `put(C)` | C, B, A | — |
| `get(A)` | A, C, B | — |
| `put(D)` | D, A, C | B |
| `get(C)` | C, D, A | — |
| `put(E)` | E, C, D | A |

Sau `get(A)`, A chuyển từ cuối lên đầu. Vì vậy, khi D được thêm, B trở thành mục cũ nhất và bị loại bỏ. Sau đó, truy cập C làm C trở thành MRU; thêm E sẽ loại A.

Ví dụ cho thấy thứ tự truy cập thay đổi sau cả `get` và `put`. Nếu không cập nhật thứ tự sau một lần đọc thành công, cấu trúc sẽ không còn thực hiện đúng chính sách LRU.

## 6. Cài đặt bằng Java

Đoạn mã dưới đây sử dụng `HashMap` và danh sách liên kết đôi tự quản lý. Hai sentinel giúp thao tác thêm/gỡ nút không cần nhiều nhánh xử lý đặc biệt.

~~~java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

public final class LruCache<K, V> {
    private static final class Node<K, V> {
        final K key;
        V value;
        Node<K, V> prev;
        Node<K, V> next;

        Node(K key, V value) {
            this.key = key;
            this.value = value;
        }
    }

    private final int capacity;
    private final Map<K, Node<K, V>> index = new HashMap<>();

    private final Node<K, V> head = new Node<>(null, null);
    private final Node<K, V> tail = new Node<>(null, null);

    public LruCache(int capacity) {
        if (capacity <= 0) {
            throw new IllegalArgumentException(
                "capacity must be positive"
            );
        }

        this.capacity = capacity;
        head.next = tail;
        tail.prev = head;
    }

    public synchronized V get(K key) {
        Objects.requireNonNull(key, "key");

        Node<K, V> node = index.get(key);
        if (node == null) {
            return null;
        }

        moveToFront(node);
        return node.value;
    }

    public synchronized void put(K key, V value) {
        Objects.requireNonNull(key, "key");
        Objects.requireNonNull(value, "value");

        Node<K, V> existing = index.get(key);

        if (existing != null) {
            existing.value = value;
            moveToFront(existing);
            return;
        }

        Node<K, V> node = new Node<>(key, value);
        index.put(key, node);
        insertAfterHead(node);

        if (index.size() > capacity) {
            Node<K, V> leastRecent = tail.prev;
            unlink(leastRecent);
            index.remove(leastRecent.key);
        }
    }

    public synchronized V remove(K key) {
        Objects.requireNonNull(key, "key");

        Node<K, V> node = index.remove(key);
        if (node == null) {
            return null;
        }

        unlink(node);
        return node.value;
    }

    public synchronized int size() {
        return index.size();
    }

    private void moveToFront(Node<K, V> node) {
        unlink(node);
        insertAfterHead(node);
    }

    private void insertAfterHead(Node<K, V> node) {
        node.prev = head;
        node.next = head.next;

        head.next.prev = node;
        head.next = node;
    }

    private void unlink(Node<K, V> node) {
        node.prev.next = node.next;
        node.next.prev = node.prev;

        node.prev = null;
        node.next = null;
    }
}
~~~

Cài đặt này không chấp nhận khóa hoặc giá trị `null`. Vì vậy, `get` và `remove` trả về `null` khi không tìm thấy khóa mà không gây nhầm lẫn với một giá trị `null` được lưu hợp lệ.

Có thể thử sử dụng:

~~~java
LruCache<Integer, String> cache = new LruCache<>(3);

cache.put(1, "A");
cache.put(2, "B");
cache.put(3, "C");

System.out.println(cache.get(1)); // A

cache.put(4, "D");                 // loại khóa 2

System.out.println(cache.get(2)); // null
System.out.println(cache.get(3)); // C
System.out.println(cache.size()); // 3
~~~

Sau khi lấy khóa 1, thứ tự là `1, 3, 2`. Thêm khóa 4 làm thứ tự thành `4, 1, 3`; khóa 2 bị loại.

Các phương thức công khai trong ví dụ được đánh dấu `synchronized` để bảo vệ toàn bộ thao tác trên HashMap và danh sách trong cùng một vùng khóa. Đây là phiên bản đơn giản, ưu tiên tính đúng đắn và dễ hiểu. Phần đồng thời được giải thích thêm ở mục 10.

## 7. Phân tích độ phức tạp

Gọi C là sức chứa tối đa của bộ đệm và n là số mục hiện có, với n không vượt quá C.

| Thao tác | HashMap | Danh sách đôi | Tổng chi phí điển hình |
|---|---:|---:|---:|
| `get(key)` | O(1) trung bình | O(1) | O(1) trung bình |
| `put(key, value)` cho khóa mới | O(1) trung bình, khấu hao khi resize | O(1) | O(1) trung bình/khấu hao |
| `put` cho khóa đã có | O(1) trung bình | O(1) | O(1) trung bình |
| `remove(key)` | O(1) trung bình | O(1) | O(1) trung bình |
| Loại bỏ mục LRU | O(1) trung bình | O(1) | O(1) trung bình |
| Bộ nhớ | O(C) ánh xạ | O(C) nút và liên kết | O(C) |

Cần hiểu chính xác ý nghĩa của O(1) ở đây:

- Thao tác danh sách đôi là O(1) vì ta đã có tham chiếu đến nút; không phải tìm nút bằng cách quét.
- HashMap có thời gian tra cứu O(1) kỳ vọng/trung bình với phân bố hash phù hợp. Một thao tác chèn có thể kích hoạt resize; chi phí thường được phân bổ khấu hao qua nhiều lần chèn.
- Không nên diễn giải O(1) trung bình thành bảo đảm O(1) trong mọi trường hợp xấu nhất. Va chạm hash hoặc cách cài đặt có thể làm chi phí tăng.

Mỗi mục cần một entry trong HashMap và một nút danh sách với hai tham chiếu liên kết. Vì vậy, LRU dùng nhiều bộ nhớ hơn một mảng đơn giản hoặc một bảng băm chỉ lưu khóa–giá trị. Chi phí bổ sung đổi lại khả năng tìm và loại bỏ mục theo chính sách LRU mà không cần quét toàn bộ bộ đệm.

## 8. Các lỗi cài đặt thường gặp

**Chỉ cập nhật HashMap mà quên danh sách.** Khi xóa hoặc thay thế một mục, nếu chỉ sửa một cấu trúc thì hai cấu trúc mất đồng bộ. Một nút mồ côi có thể vẫn nằm trong danh sách dù không còn trong map, hoặc map có thể trỏ đến nút đã bị gỡ.

**Cập nhật `get` nhưng không đổi thứ tự.** Một lần đọc thành công phải đưa nút lên đầu. Nếu không, mục được truy cập nhiều vẫn có thể bị xem là LRU.

**Không chuyển mục đã tồn tại lên đầu khi `put`.** Nếu `put` cập nhật một khóa cũ mà giữ nguyên vị trí, chính sách sử dụng gần đây không nhất quán giữa đọc và ghi.

**Loại nhầm đầu danh sách.** Nếu đầu là MRU và cuối là LRU, nút cần loại là `tail.prev`, không phải `head.next`.

**Quên cập nhật cả hai chiều liên kết.** Với danh sách đôi, gỡ một nút phải nối `prev` với `next` theo cả hai hướng. Chỉ sửa `next` hoặc chỉ sửa `prev` sẽ làm hỏng đường đi ngược hoặc xuôi.

**Không xử lý khóa đã tồn tại.** Nếu thêm một nút mới cho khóa đã có, HashMap có thể trỏ đến nút mới trong khi nút cũ vẫn nằm trong danh sách. Điều này tạo mục trùng và phá bất biến một khóa – một nút.

**Không xác định chính sách cho capacity bằng 0.** Một bộ đệm sức chứa 0 không thể giữ mục nào. Cài đặt phải quy định rõ: từ chối capacity không dương, hoặc chấp nhận capacity 0 và bỏ qua mọi lần thêm. Ví dụ trên chọn cách từ chối capacity không dương để đơn giản hóa bất biến.

**Dùng khóa có hash hoặc equality thay đổi.** Khóa được lưu trong HashMap cần giữ ổn định kết quả `hashCode()` và `equals()` trong thời gian nằm trong map. Nếu các trường tham gia hash bị sửa, tra cứu hoặc xóa có thể không tìm thấy entry đã lưu.

**Giữ tham chiếu ngoài đến nút nội bộ.** Không nên công khai node hoặc liên kết của danh sách. Nếu mã bên ngoài tự ý thay đổi liên kết, bộ đệm không thể bảo đảm bất biến.

## 9. Dùng LinkedHashMap thay cho tự cài đặt

Trong Java, `LinkedHashMap` đã kết hợp bảng băm với danh sách liên kết đôi theo thứ tự. Khi bật `accessOrder`, thứ tự có thể phản ánh lần truy cập gần nhất. Ta có thể xây bộ đệm LRU ngắn gọn bằng cách ghi đè `removeEldestEntry`:

~~~java
import java.util.LinkedHashMap;
import java.util.Map;

public final class SimpleLruCache<K, V>
        extends LinkedHashMap<K, V> {

    private final int capacity;

    public SimpleLruCache(int capacity) {
        super(Math.max(1, capacity), 0.75f, true);

        if (capacity <= 0) {
            throw new IllegalArgumentException(
                "capacity must be positive"
            );
        }

        this.capacity = capacity;
    }

    @Override
    protected boolean removeEldestEntry(
            Map.Entry<K, V> eldest) {
        return size() > capacity;
    }
}
~~~

Tham số `true` trong constructor yêu cầu duy trì thứ tự truy cập. Khi `get` hoặc thao tác truy cập thích hợp được gọi, entry được đưa về cuối theo quy ước nội bộ của `LinkedHashMap`. `removeEldestEntry` trả về `true` khi kích thước vượt sức chứa, khiến entry cũ nhất bị loại.

Cách này phù hợp với ứng dụng Java thông thường vì thư viện đã xử lý các chi tiết liên kết và bảng băm. Tự cài đặt vẫn hữu ích khi cần:

- Học cách phối hợp hai cấu trúc dữ liệu.
- Tùy biến cách lưu metadata hoặc thống kê hit/miss.
- Điều chỉnh quy tắc cập nhật thứ tự.
- Tích hợp với bộ nhớ ngoài, trọng số mục hoặc cơ chế loại bỏ riêng.

`LinkedHashMap` cũng không tự trở thành thread-safe. Nếu nhiều luồng truy cập, cần đồng bộ hóa phù hợp quanh các thao tác; với access-order, ngay cả `get` cũng có thể thay đổi thứ tự nội bộ.

## 10. Truy cập đồng thời và tính nguyên tử

Một thao tác LRU gồm nhiều bước liên quan đến nhau. Ví dụ `get` vừa tra cứu HashMap vừa tháo và nối nút trong danh sách. `put` có thể thêm vào map, nối vào danh sách và loại bỏ một mục cũ.

Nếu hai luồng cùng thực hiện các bước này mà không đồng bộ, chúng có thể xen kẽ khiến cấu trúc bị hỏng:

- Hai luồng cùng đưa một nút lên đầu, ghi đè các liên kết của nhau.
- Một luồng đang loại bỏ nút LRU trong khi luồng khác cập nhật chính nút đó.
- Map đã xóa khóa nhưng nút vẫn còn trong danh sách.
- Kích thước vượt sức chứa do hai lần thêm cùng lúc cùng quan sát trạng thái cũ.

Vì vậy, cách đơn giản là dùng **một khóa chung** bao quanh mọi thao tác có thể thay đổi map hoặc danh sách. Trong ví dụ Java, `synchronized` trên các phương thức công khai dùng cùng monitor của đối tượng. Điều này làm cho từng `get`, `put`, `remove` trở thành một thao tác nguyên tử tương đối với các phương thức khác trên cùng cache.

Không đủ nếu chỉ dùng `ConcurrentHashMap` cho phần ánh xạ. Danh sách đôi vẫn cần cập nhật nhất quán, và thứ tự LRU là trạng thái dùng chung toàn cục. Nếu không phối hợp hai phần trong cùng một giao thức khóa, hai cấu trúc vẫn có thể lệch nhau.

Một khóa toàn cục có thể trở thành điểm tranh chấp khi có rất nhiều luồng. Các cache hiệu năng cao có thể dùng phân đoạn, chính sách gần đúng, bộ đệm theo luồng hoặc cấu trúc đồng thời chuyên biệt. Tuy nhiên, phân đoạn thường làm thay đổi ngữ nghĩa: mỗi phân đoạn có thể duy trì thứ tự LRU riêng, nên mục bị loại không nhất thiết là mục ít được dùng gần đây nhất trên toàn bộ cache.

## 11. Khi nào LRU là lựa chọn phù hợp?

LRU phù hợp khi:

- Bộ đệm có giới hạn dung lượng rõ ràng.
- Truy cập gần đây là tín hiệu hữu ích cho khả năng được truy cập lại.
- Cần tra cứu theo khóa và loại bỏ mục trong thời gian ngắn.
- Tần suất truy cập đủ lớn để lợi ích cache bù được bộ nhớ metadata.
- Có thể chấp nhận chi phí cập nhật thứ tự ở mỗi lần truy cập thành công.

LRU có thể kém hiệu quả với workload quét tuần tự qua một tập dữ liệu lớn hơn cache. Mỗi mục mới có thể đẩy một mục hữu ích ra ngoài dù mục đó sắp được dùng lại. Trong trường hợp đó, có thể cân nhắc các chính sách khác:

| Chính sách | Dựa trên | Khi có thể phù hợp |
|---|---|---|
| FIFO | Thứ tự được đưa vào | Muốn quy tắc đơn giản, không cập nhật theo lần đọc |
| LRU | Thời điểm truy cập gần nhất | Có tính cục bộ theo thời gian |
| LFU | Tần suất truy cập | Một nhóm mục được dùng thường xuyên trong thời gian dài |
| Random replacement | Chọn ngẫu nhiên | Muốn giảm metadata và chấp nhận kết quả xác suất |
| LRU có phân đoạn/protected region | Kết hợp gần đây và tần suất hoặc vùng bảo vệ | Muốn giảm ảnh hưởng của truy cập quét hoặc một lần truy cập thoáng qua |

Không có chính sách thay thế tốt nhất cho mọi dữ liệu. Cần đo tỷ lệ hit, tỷ lệ miss, độ trễ đọc lại, số lần ghi và bộ nhớ metadata trên workload thực tế.

## 12. Kiểm tra các bất biến sau mỗi thao tác

Khi tự triển khai LRU, có thể tạo một hàm kiểm tra nội bộ trong môi trường phát triển hoặc bài kiểm thử:

1. `head.next.prev` phải là `head`, và `tail.prev.next` phải là `tail`.
2. Duyệt từ `head.next` đến `tail` không gặp chu trình ngoài hai sentinel.
3. Mỗi nút thực có `prev.next` và `next.prev` trỏ ngược về chính nó.
4. Số nút thực đếm được bằng `index.size()`.
5. Với mỗi nút thực, `index.get(node.key)` trả về đúng node đó.
6. Không có hai nút thực cùng khóa.
7. Số nút không vượt `capacity` sau mỗi thao tác công khai.

Các trường hợp kiểm thử quan trọng:

- Thêm đúng bằng capacity rồi thêm một mục nữa.
- Lấy mục đầu, giữa và cuối để xác minh thứ tự MRU/LRU.
- Cập nhật một khóa đã tồn tại và xác minh nó chuyển lên đầu.
- Xóa khóa tồn tại và khóa không tồn tại.
- Thêm lại khóa vừa bị loại.
- Kiểm tra capacity bằng 1.
- Thử khóa hoặc giá trị null theo chính sách đã chọn.
- Chạy nhiều thao tác xen kẽ `get`, `put`, `remove` và kiểm tra bất biến sau từng bước.

Có thể so sánh kết quả với một mô hình tham chiếu đơn giản dùng danh sách tuyến tính. Mô hình tham chiếu có thể chậm O(n), nhưng dễ hiểu và hữu ích để kiểm tra thứ tự loại bỏ trên các chuỗi thao tác ngẫu nhiên.

## Kết luận

Bộ đệm LRU kết hợp HashMap và danh sách liên kết đôi để giải quyết hai việc: tìm mục theo khóa nhanh và duy trì thứ tự truy cập để loại bỏ mục cũ nhất. HashMap trỏ trực tiếp đến nút, còn danh sách đôi cho phép chuyển nút lên đầu hoặc gỡ nút cuối trong O(1). Vì vậy, `get`, `put` và `remove` có chi phí O(1) kỳ vọng/trung bình, với bộ nhớ O(C) cho sức chứa C. Khi triển khai, điều quan trọng nhất là giữ đồng bộ hai cấu trúc và xác định rõ chính sách cho cập nhật, dung lượng, khóa và truy cập đồng thời.
