# Iterator ảnh chụp của collection copy-on-write

## 1. Snapshot iterator giải quyết vấn đề gì?

Trong ứng dụng nhiều luồng, một danh sách có thể vừa được đọc vừa được cập nhật. Nếu dùng ArrayList thông thường và một luồng thêm/xóa phần tử trong lúc luồng khác duyệt, chương trình có thể gặp lỗi dữ liệu hoặc ConcurrentModificationException. Một lựa chọn cho tình huống đọc nhiều, cập nhật ít là CopyOnWriteArrayList.

CopyOnWriteArrayList là collection đồng thời được đưa vào từ Java 5 và vẫn áp dụng trong Java hiện đại. Điểm nổi bật của nó là iterator duyệt một **snapshot** của danh sách tại thời điểm iterator được tạo. Các lần thêm, xóa hoặc thay thế phần tử sau thời điểm đó không làm thay đổi tập phần tử mà iterator hiện tại nhìn thấy.

Đổi lại, mỗi thao tác làm thay đổi danh sách phải tạo một bản sao mảng chứa các tham chiếu phần tử. Vì vậy, cấu trúc này phù hợp với danh sách nhỏ hoặc vừa, đọc rất thường xuyên và cập nhật tương đối hiếm, chẳng hạn danh sách listener, subscriber hoặc cấu hình được đọc nhiều lần.

Sau bài học, bạn có thể:

- Giải thích iterator của CopyOnWriteArrayList chụp trạng thái ở thời điểm nào.
- Dự đoán phần tử nào xuất hiện khi danh sách bị thêm/xóa trong lúc duyệt.
- Phân biệt snapshot iterator với iterator fail-fast.
- Hiểu vì sao iterator không hỗ trợ remove, set và add.
- Phân biệt snapshot của cấu trúc danh sách với trạng thái mutable của đối tượng bên trong.
- Đánh giá chi phí ghi và chọn đúng tình huống sử dụng.

## 2. Ngữ nghĩa snapshot của iterator

Khi gọi iterator() trên CopyOnWriteArrayList, iterator giữ một snapshot của mảng backing tại thời điểm tạo. Snapshot đó không thay đổi trong suốt vòng đời iterator.

Giả sử danh sách ban đầu là:

```text
[A, B]
```

Luồng đọc tạo iterator, sau đó luồng ghi thêm C và xóa A. Danh sách hiện tại trở thành [B, C], nhưng iterator đã tạo trước đó vẫn duyệt [A, B].

| Thời điểm | Danh sách hiện tại | Iterator đã tạo trước thay đổi |
| --- | --- | --- |
| Ban đầu | [A, B] | Chưa tạo |
| Tạo iterator it | [A, B] | Snapshot [A, B] |
| Thêm C | [A, B, C] | Vẫn là [A, B] |
| Xóa A | [B, C] | Vẫn là [A, B] |
| Tạo iterator mới it2 | [B, C] | it2 thấy [B, C] |

Điều này mang lại một lượt duyệt ổn định: consumer không phải xử lý việc mảng backing thay đổi giữa hai lần gọi next(). Iterator cũ không nhìn thấy phần tử được thêm sau khi nó được tạo và vẫn có thể trả về phần tử đã bị xóa khỏi danh sách hiện tại.

### 2.1. Thay đổi danh sách không làm iterator cũ cập nhật

Ví dụ:

```java
import java.util.Iterator;
import java.util.concurrent.CopyOnWriteArrayList;

public class SnapshotIteratorDemo {
    public static void main(String[] args) {
        CopyOnWriteArrayList<String> names =
                new CopyOnWriteArrayList<String>();
        names.add("An");
        names.add("Binh");

        Iterator<String> snapshot = names.iterator();

        names.add("Chi");
        names.remove("An");

        System.out.println("Current list: " + names);

        System.out.print("Old snapshot: ");
        while (snapshot.hasNext()) {
            System.out.print(snapshot.next() + " ");
        }

        System.out.println();
        System.out.println("New iterator: " + names.iterator().next());
    }
}
```

Kết quả minh họa:

```text
Current list: [Binh, Chi]
Old snapshot: An Binh
New iterator: Binh
```

Iterator snapshot được tạo trước hai thao tác cập nhật nên vẫn giữ An và Binh. Iterator mới được tạo sau cập nhật nên đọc trạng thái mới.

### 2.2. Snapshot được xác định khi gọi iterator()

Snapshot không được xác định khi gọi hasNext() hoặc next(). Mốc quan trọng là lúc gọi iterator():

```java
Iterator<String> it = names.iterator(); // Chụp trạng thái tại đây

names.add("New");

while (it.hasNext()) {
    System.out.println(it.next()); // Không thấy "New"
}
```

Vòng lặp for-each trên CopyOnWriteArrayList cũng dùng iterator. Snapshot được lấy khi vòng lặp bắt đầu và iterator được tạo:

```java
for (String name : names) {
    // Duyệt snapshot của names tại lúc iterator được tạo.
}
```

Nếu cần thấy cập nhật mới, tạo iterator mới hoặc bắt đầu một lượt duyệt mới.

## 3. Iterator không fail-fast khi danh sách thay đổi

Iterator của nhiều collection thông thường như ArrayList có cơ chế fail-fast: khi phát hiện cấu trúc collection bị sửa ngoài iterator trong lúc duyệt, nó có thể ném ConcurrentModificationException. Cơ chế này chủ yếu giúp phát hiện lỗi lập trình; nó không phải cơ chế đồng bộ và không bảo đảm phát hiện mọi race.

Iterator của CopyOnWriteArrayList dùng snapshot riêng nên việc thêm/xóa danh sách sau khi tạo iterator không làm iterator đó ném ConcurrentModificationException chỉ vì các cập nhật ấy.

| Đặc điểm | Iterator ArrayList | Iterator CopyOnWriteArrayList |
| --- | --- | --- |
| Trạng thái được duyệt | Trạng thái collection có thể bị thay đổi trong lúc duyệt | Snapshot tại lúc tạo iterator |
| Cập nhật cấu trúc từ luồng khác | ArrayList không thread-safe; có thể gây race hoặc fail-fast | Iterator tiếp tục duyệt snapshot cũ |
| Có thấy phần tử thêm sau khi tạo iterator? | Không có semantics snapshot; hành vi khi sửa đồng thời không an toàn | Không |
| Có thấy phần tử bị xóa sau khi tạo iterator? | Không có bảo đảm an toàn khi sửa đồng thời | Iterator cũ vẫn có thể trả về phần tử đó |
| Có thể ném ConcurrentModificationException do cập nhật danh sách sau khi tạo iterator? | Có thể | Không vì các cập nhật đó |
| Iterator có sửa collection được không? | Có hỗ trợ một số thao tác sửa theo hợp đồng iterator | remove() không được hỗ trợ |

Không nên hiểu “không fail-fast” thành “mọi loại truy cập đều tự động an toàn”. Bảo đảm snapshot chỉ áp dụng cho iterator của collection này. Các thao tác nghiệp vụ khác và trạng thái bên trong phần tử vẫn cần được thiết kế đồng bộ.

## 4. Iterator snapshot không hỗ trợ sửa danh sách

Iterator của CopyOnWriteArrayList không hỗ trợ sửa collection thông qua iterator. Các lời gọi sau ném UnsupportedOperationException:

- Iterator.remove().
- ListIterator.remove().
- ListIterator.set(E).
- ListIterator.add(E).

Ví dụ:

```java
import java.util.Iterator;
import java.util.concurrent.CopyOnWriteArrayList;

public class SnapshotIteratorReadOnlyDemo {
    public static void main(String[] args) {
        CopyOnWriteArrayList<String> values =
                new CopyOnWriteArrayList<String>();
        values.add("one");
        values.add("two");

        Iterator<String> iterator = values.iterator();
        iterator.next();

        try {
            iterator.remove();
        } catch (UnsupportedOperationException ex) {
            System.out.println("Snapshot iterator is read-only");
        }

        System.out.println(values); // [one, two]
    }
}
```

Nếu cần cập nhật danh sách, gọi các phương thức trên collection như add, remove, set hoặc addIfAbsent. Những thao tác đó tạo phiên bản cấu trúc mới; iterator đã tồn tại vẫn giữ snapshot cũ.

## 5. ListIterator và Spliterator cũng có snapshot

listIterator() của CopyOnWriteArrayList cũng duyệt snapshot tại thời điểm tạo. Nó hỗ trợ đọc theo hai chiều và truy cập chỉ số trong snapshot, nhưng các thao tác sửa như add, set và remove không được hỗ trợ.

Ví dụ:

```java
import java.util.ListIterator;
import java.util.concurrent.CopyOnWriteArrayList;

public class SnapshotListIteratorDemo {
    public static void main(String[] args) {
        CopyOnWriteArrayList<String> values =
                new CopyOnWriteArrayList<String>();
        values.add("A");
        values.add("B");

        ListIterator<String> iterator = values.listIterator();
        values.add("C");

        while (iterator.hasNext()) {
            System.out.println(iterator.next());
        }
        // Chỉ in A và B.
    }
}
```

Spliterator của CopyOnWriteArrayList cũng phản ánh snapshot và báo các đặc tính IMMUTABLE, ORDERED, SIZED, SUBSIZED. Điều này hữu ích cho các thao tác duyệt và chia nhỏ công việc đọc; nó không có nghĩa các đối tượng phần tử được deep-copy hoặc bất biến.

## 6. Vì sao copy-on-write phù hợp với đọc nhiều, ghi ít?

Ý tưởng copy-on-write là không sửa mảng backing đang được reader sử dụng. Khi một thao tác làm thay đổi cấu trúc danh sách:

1. Collection tạo mảng mới chứa trạng thái sau cập nhật.
2. Thao tác ghi áp dụng thay đổi lên mảng mới.
3. Collection công bố mảng mới làm trạng thái hiện tại.
4. Iterator cũ tiếp tục tham chiếu snapshot trước đó; iterator mới nhận trạng thái mới.

Nhờ vậy, reader có thể duyệt mảng snapshot mà không phải khóa danh sách trong toàn bộ thời gian duyệt. Các thao tác đọc thường rẻ và không cần khóa duyệt; đổi lại, thao tác ghi có chi phí sao chép.

### 6.1. Chi phí cập nhật

Khi danh sách có n phần tử, một thao tác thêm, xóa hoặc thay thế làm thay đổi cấu trúc thường cần tạo mảng mới chứa các tham chiếu phần tử. Chi phí thời gian và bộ nhớ cho một lần cập nhật vì vậy thường tỷ lệ với kích thước danh sách.

Nếu có nhiều writer cùng cập nhật:

- Các thao tác ghi phải phối hợp để công bố một trạng thái nhất quán.
- Việc sao chép mảng có thể tạo áp lực cấp phát và garbage collection.
- Các writer có thể tranh chấp trên đường cập nhật.
- Snapshot iterator đang sống có thể giữ mảng cũ và các tham chiếu phần tử của nó lâu hơn.

CopyOnWriteArrayList không phải lựa chọn tối ưu cho danh sách lớn được thêm/xóa liên tục hoặc workload có tỷ lệ ghi cao.

### 6.2. Một thao tác thêm nhiều phần tử

Nếu cần thêm một nhóm phần tử, addAll(collection) thường hợp lý hơn việc gọi add() lặp lại nhiều lần vì thao tác theo lô có thể tạo một phiên bản mới trong một lần cập nhật. Tuy nhiên, việc sao chép vẫn có chi phí theo số phần tử hiện có và số phần tử được thêm.

Không nên biến copy-on-write thành hàng đợi công việc. Nếu producer liên tục enqueue và consumer liên tục dequeue, mỗi lần thay đổi cấu trúc có thể phải sao chép mảng; BlockingQueue thường phù hợp hơn.

## 7. Snapshot của danh sách là snapshot nông

Một điểm rất quan trọng: CopyOnWriteArrayList sao chép **mảng chứa tham chiếu**, không sao chép sâu từng đối tượng.

Ví dụ:

```java
import java.util.Iterator;
import java.util.concurrent.CopyOnWriteArrayList;

public class ShallowSnapshotDemo {
    static final class User {
        String status;

        User(String status) {
            this.status = status;
        }
    }

    public static void main(String[] args) {
        User user = new User("ACTIVE");
        CopyOnWriteArrayList<User> users =
                new CopyOnWriteArrayList<User>();
        users.add(user);

        Iterator<User> snapshot = users.iterator();

        user.status = "DISABLED";

        User fromSnapshot = snapshot.next();
        System.out.println(fromSnapshot.status); // DISABLED
    }
}
```

Iterator giữ tham chiếu tới cùng đối tượng User. Việc thay đổi user.status không làm thay đổi cấu trúc mảng nhưng có thể được nhìn thấy qua tham chiếu trong snapshot nếu có cơ chế hiển thị phù hợp; nếu hai luồng đọc/ghi đồng thời mà không đồng bộ, đây có thể là data race.

Vì thế:

- Snapshot bảo vệ tính ổn định của **các vị trí và tham chiếu phần tử trong danh sách**.
- Snapshot không biến đối tượng phần tử thành immutable.
- Collection không tự khóa các field bên trong phần tử.
- Nếu nhiều luồng sửa object, hãy dùng object bất biến, volatile, atomic hoặc lock phù hợp.

Với dữ liệu cấu hình, một cách thiết kế dễ suy luận là tạo object bất biến mới rồi thay phần tử trong list, thay vì sửa nhiều field của object đang được các reader giữ tham chiếu.

## 8. Memory consistency khi công bố phần tử

CopyOnWriteArrayList có memory consistency effect theo hợp đồng của concurrent collections: các hành động trong một luồng trước khi đặt một object vào list xảy ra trước các hành động sau khi luồng khác truy cập hoặc lấy chính phần tử đó từ list.

Điều này hỗ trợ công bố object đã được khởi tạo:

1. Producer tạo object và thiết lập các field.
2. Producer thêm object vào CopyOnWriteArrayList.
3. Reader lấy phần tử đó từ list.
4. Reader được bảo đảm nhìn thấy các thao tác xảy ra trước khi object được đặt vào list theo quan hệ happens-before của API.

Hợp đồng này không bao phủ các lần sửa field xảy ra **sau** khi object đã được đưa vào list. Nếu writer sửa object sau khi công bố trong khi reader đọc cùng field, cần cơ chế đồng bộ riêng.

Không nhầm memory consistency effect với deep immutability: collection công bố trạng thái ban đầu an toàn, nhưng không tự làm object được lưu trở thành thread-safe.

## 9. Tình huống thực tế: danh sách listener

Một ứng dụng thường có nhiều listener đăng ký nhận sự kiện. Việc phát sự kiện xảy ra thường xuyên, trong khi đăng ký/hủy đăng ký ít hơn. Đây là trường hợp phù hợp với CopyOnWriteArrayList.

```java
import java.util.concurrent.CopyOnWriteArrayList;

public class EventBus {
    public interface Listener {
        void onEvent(String event);
    }

    private final CopyOnWriteArrayList<Listener> listeners =
            new CopyOnWriteArrayList<Listener>();

    public boolean register(Listener listener) {
        if (listener == null) {
            throw new NullPointerException("listener");
        }
        return listeners.addIfAbsent(listener);
    }

    public boolean unregister(Listener listener) {
        return listeners.remove(listener);
    }

    public void publish(String event) {
        for (Listener listener : listeners) {
            listener.onEvent(event);
        }
    }
}
```

publish() duyệt một snapshot. Nếu listener được đăng ký sau khi iterator của lần publish hiện tại được tạo, listener đó sẽ tham gia từ lượt duyệt tiếp theo. Nếu listener bị gỡ sau khi snapshot được tạo, nó vẫn có thể được gọi trong lượt publish đang chạy.

Đây là ngữ nghĩa quan trọng của việc hủy đăng ký: unregister() ngăn listener xuất hiện trong các snapshot mới, nhưng không bảo đảm không còn callback đang diễn ra hoặc callback từ snapshot đã tạo trước đó.

Nếu nghiệp vụ yêu cầu sau khi unregister() trả về thì tuyệt đối không còn callback nào chạy, cần một giao thức lifecycle mạnh hơn, ví dụ trạng thái active có đồng bộ, bộ đếm callback đang chạy và thao tác chờ quiescence. Chỉ xóa phần tử khỏi CopyOnWriteArrayList chưa đủ để bảo đảm điều đó.

### 9.1. Vì sao dùng addIfAbsent?

Nếu viết:

```java
if (!listeners.contains(listener)) {
    listeners.add(listener);
}
```

hai luồng có thể cùng kiểm tra thấy listener chưa tồn tại rồi cùng thêm. Chuỗi kiểm tra và thêm không phải một thao tác nguyên tử.

Dùng:

```java
listeners.addIfAbsent(listener);
```

để thực hiện kiểm tra và thêm theo hợp đồng của một phương thức collection. Nếu cần tập hợp listener không trùng lặp như một cấu trúc dữ liệu, có thể cân nhắc CopyOnWriteArraySet.

## 10. Khi nào nên và không nên dùng CopyOnWriteArrayList?

| Đặc điểm workload | Mức độ phù hợp | Lý do |
| --- | --- | --- |
| Danh sách listener đọc ở mỗi event, đăng ký ít | Phù hợp | Duyệt snapshot ổn định, ghi hiếm |
| Danh sách cấu hình nhỏ được đọc rất thường xuyên | Phù hợp nếu thay đổi ít | Reader không phải khóa toàn bộ lượt duyệt |
| Danh sách subscriber của một dispatcher | Phù hợp nếu số subscriber vừa phải và cập nhật hiếm | Snapshot cho mỗi lượt phát |
| Hàng đợi producer–consumer có thêm/xóa liên tục | Không phù hợp | Mỗi lần thay đổi có chi phí sao chép |
| Danh sách lớn với nhiều writer | Thường không phù hợp | Sao chép mảng và tranh chấp ghi tốn kém |
| Cần iterator nhìn thấy cập nhật mới ngay giữa lượt duyệt | Không phù hợp | Iterator cố ý giữ snapshot cũ |
| Cần cập nhật field bên trong element an toàn | Chưa đủ | Collection không làm element thread-safe |

Nếu cần một map chia sẻ theo key, cân nhắc ConcurrentHashMap. Nếu cần trao đổi công việc có chờ, cân nhắc BlockingQueue. Nếu cần danh sách đọc nhiều và sửa ít, CopyOnWriteArrayList là lựa chọn tự nhiên hơn.

## 11. Các lỗi thường gặp

| Lỗi hoặc giả định | Hành vi đúng |
| --- | --- |
| Iterator sẽ thấy phần tử thêm sau khi iterator được tạo | Snapshot không thay đổi; tạo iterator mới để thấy trạng thái mới |
| Iterator cũ sẽ bỏ qua phần tử đã bị xóa khỏi list | Iterator cũ vẫn có thể trả về phần tử trong snapshot |
| Không có ConcurrentModificationException nghĩa là không có race ở mọi nơi | Chỉ lượt duyệt cấu trúc list có snapshot; field của element vẫn có thể race |
| iterator.remove() sẽ cập nhật list | Iterator snapshot không hỗ trợ remove; gọi phương thức trên list |
| Snapshot là deep copy | Chỉ mảng tham chiếu được copy; object bên trong vẫn dùng chung |
| Mỗi lần đọc list là một snapshot chung | Mỗi iterator có snapshot riêng; nhiều lần gọi get() có thể quan sát các phiên bản khác nhau |
| Gỡ listener nghĩa là callback đang chạy lập tức dừng | Snapshot đã tạo trước đó vẫn có thể gọi listener |
| Copy-on-write tốt cho mọi collection đồng thời | Chi phí ghi cao; phù hợp read-heavy/write-rare |
| contains() rồi add() bảo đảm không trùng | Hai lời gọi riêng có race; dùng addIfAbsent() |

## 12. Bài tập tự kiểm tra

1. Tạo CopyOnWriteArrayList gồm A và B. Tạo iterator, thêm C rồi xóa A. Iterator cũ trả về gì? Iterator mới trả về gì?
2. Vì sao iterator của CopyOnWriteArrayList không cần ném ConcurrentModificationException khi list bị sửa sau lúc tạo iterator?
3. Thử gọi remove() trên iterator và set() trên list iterator. Giải thích ngoại lệ nhận được.
4. Tạo một lớp User mutable, thêm object vào list rồi tạo iterator. Sửa field của object sau đó. Vì sao iterator vẫn có thể thấy field mới?
5. Phân tích chi phí khi danh sách có 100.000 phần tử và ứng dụng thêm/xóa hàng nghìn lần mỗi giây.
6. Viết một registry listener có register, unregister, publish. Mô tả listener bị gỡ sau khi snapshot được tạo có còn được gọi trong lượt publish đó không.
7. Vì sao addIfAbsent() phù hợp hơn chuỗi contains() rồi add() khi nhiều luồng đăng ký listener?
8. Một yêu cầu cần bảo đảm không còn callback sau khi unregister() trả về. Vì sao snapshot iterator không đủ và cần thêm giao thức nào?

## 13. Nguyên tắc áp dụng trong Java hiện đại

- Dùng CopyOnWriteArrayList cho danh sách nhỏ/vừa, đọc thường xuyên và cập nhật ít.
- Xem iterator và list iterator là snapshot được tạo tại thời điểm gọi iterator.
- Không trông chờ iterator cũ phản ánh thao tác thêm, xóa hoặc thay thế xảy ra sau đó.
- Không gọi các phương thức sửa collection qua iterator snapshot.
- Nhớ rằng snapshot là nông: phần tử vẫn là object được chia sẻ.
- Dùng object bất biến hoặc đồng bộ riêng nếu element có trạng thái mutable.
- Dùng addIfAbsent() khi cần đăng ký không trùng lặp bằng một thao tác.
- Định nghĩa rõ semantics hủy đăng ký listener nếu callback đang chạy có ý nghĩa nghiệp vụ.
- Chọn BlockingQueue, ConcurrentHashMap hoặc collection khác khi workload cần cấu trúc dữ liệu khác.

## Tài liệu tham khảo

- [Java SE 25 API – CopyOnWriteArrayList](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CopyOnWriteArrayList.html) — snapshot iterator, thao tác ghi copy-on-write và memory consistency effect.
- [Java SE 25 API – CopyOnWriteArrayList.iterator()](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CopyOnWriteArrayList.html#iterator()) — iterator duyệt snapshot tại thời điểm tạo và không hỗ trợ sửa.
- [Java SE 25 API – CopyOnWriteArrayList.listIterator()](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CopyOnWriteArrayList.html#listIterator()) — list iterator hai chiều trên snapshot.
- [Java SE 25 API – CopyOnWriteArrayList.spliterator()](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CopyOnWriteArrayList.html#spliterator()) — đặc tính spliterator của snapshot.
- [Java SE 25 API – CopyOnWriteArraySet](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CopyOnWriteArraySet.html) — set đồng thời dựa trên copy-on-write.
- [Java SE 25 API – Package java.util.concurrent](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/package-summary.html) — memory consistency effects của concurrent collections.
