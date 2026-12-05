# Vấn đề ABA khi so sánh giá trị tham chiếu

## 1. ABA là vấn đề gì?

Trong lập trình đồng thời, một luồng có thể đọc một tham chiếu rồi tạm dừng. Trong lúc đó, luồng khác thay đổi trạng thái nhiều lần. Khi luồng đầu tiếp tục, giá trị hiện tại có thể giống hệt giá trị mà nó đã đọc ban đầu, dù trạng thái đã trải qua các thay đổi trung gian.

Mẫu thay đổi thường được gọi là **ABA**:

~~~text
Giá trị ban đầu: A
Luồng khác đổi:  A -> B
Luồng khác đổi:  B -> A
Luồng đầu đọc lại: vẫn thấy A
~~~

Nếu luồng đầu chỉ kiểm tra “giá trị hiện tại còn là A không?” rồi dùng CAS để thay A bằng C, thao tác có thể thành công. CAS chỉ thấy tham chiếu hiện tại giống tham chiếu mong đợi; nó không biết giá trị đã từng đi qua B.

ABA không phải lúc nào cũng là lỗi. Nếu điều duy nhất cần biết là tham chiếu hiện tại có đúng cùng object A hay không, việc quay lại A có thể chấp nhận được. Nó trở thành vấn đề khi các thay đổi trung gian mang ý nghĩa nghiệp vụ hoặc làm mất hiệu lực dữ liệu mà luồng đầu đã đọc.

## 2. CAS trên AtomicReference so sánh điều gì?

`AtomicReference<V>` cung cấp `compareAndSet(expected, update)`. Phương thức chỉ thay tham chiếu nếu giá trị hiện tại đúng bằng tham chiếu mong đợi theo **identity**, tức cùng object reference (`==`), không phải chỉ bằng nhau theo `equals()`.

Ví dụ:

~~~java
Object a = new Object();
Object b = new Object();

AtomicReference<Object> reference =
        new AtomicReference<Object>(a);

boolean changed = reference.compareAndSet(a, b);
System.out.println(changed); // true
~~~

Nếu map hoặc object có `equals()` trả true cho hai object khác nhau, điều đó không có nghĩa CAS của `AtomicReference` sẽ xem chúng là cùng tham chiếu.

Điều này quan trọng khi phân tích ABA: chuỗi A → B → A phải quay lại **chính tham chiếu A ban đầu** thì CAS với expected A mới có thể thành công theo identity.

## 3. Một lần CAS có thể chấp nhận trạng thái đã thay đổi

Xét một tham chiếu ban đầu trỏ đến object A. Luồng T1 đọc A rồi tạm dừng. Luồng T2 thay A bằng B, sau đó thay B trở lại chính A. Khi T1 tiếp tục, CAS từ A sang C thành công dù đã có hai lần cập nhật xảy ra.

~~~text
Thread T1                         Thread T2
---------                         ---------
expected = reference.get() // A
                                  CAS(A -> B)
                                  CAS(B -> A)
CAS(expected A -> C)
  thành công vì reference hiện là A
~~~

CAS đã thực hiện đúng hợp đồng của nó: tại thời điểm CAS, tham chiếu hiện tại bằng expected. Vấn đề nằm ở chỗ thuật toán của T1 cần biết lịch sử thay đổi, nhưng chỉ kiểm tra giá trị hiện tại.

Nếu trạng thái A sau khi quay lại không còn mang cùng ý nghĩa như A ban đầu, việc CAS thành công có thể làm thuật toán sai.

## 4. Ví dụ tái hiện ABA với AtomicReference

Ví dụ sau minh họa chuỗi A → B → A trước khi T1 thực hiện CAS:

~~~java
import java.util.concurrent.atomic.AtomicReference;

public class AbaWithAtomicReference {
    public static void main(String[] args) {
        Object a = new Object();
        Object b = new Object();
        Object c = new Object();

        AtomicReference<Object> reference =
                new AtomicReference<Object>(a);

        // T1 đọc tham chiếu A và giữ snapshot.
        Object expected = reference.get();

        // T2 thay đổi A -> B -> A.
        reference.compareAndSet(a, b);
        reference.compareAndSet(b, a);

        // T1 tiếp tục. CAS thành công dù đã có thay đổi trung gian.
        boolean accepted = reference.compareAndSet(expected, c);

        System.out.println(accepted); // true
        System.out.println(reference.get() == c); // true
    }
}
~~~

Ví dụ chạy tuần tự để làm rõ semantics, không cần race ngẫu nhiên. Trong ứng dụng thực tế, các bước của T1 và T2 xảy ra trên các luồng khác nhau và có thể được điều phối bằng latch/barrier.

Điểm cần quan sát không phải CAS bị lỗi. CAS đã làm đúng. Thuật toán cần thêm thông tin phiên bản nếu không được phép coi A sau chu kỳ thay đổi là A ban đầu.

## 5. Khi nào ABA gây lỗi thật sự?

ABA đáng quan tâm khi thuật toán dựa trên giả định rằng nếu tham chiếu hiện tại bằng tham chiếu đã đọc, thì cấu trúc hoặc quyền sở hữu liên quan vẫn chưa thay đổi.

Các ví dụ:

- Stack lock-free: một node bị pop khỏi stack rồi được đưa trở lại; luồng khác dùng next pointer cũ để cập nhật head.
- Free list hoặc pool object: một object được lấy ra, tái sử dụng và đưa lại vào danh sách.
- Trạng thái tài nguyên: một handle chuyển từ AVAILABLE sang IN_USE rồi lại AVAILABLE, nhưng thế hệ sở hữu đã khác.
- Registry hoặc cache: một mapping bị xóa rồi tạo lại với cùng object reference, trong khi thao tác cũ vẫn đang chờ.
- Thuật toán quản lý node hoặc descriptor: tham chiếu quay lại cùng object nhưng nội dung hoặc vai trò của nó đã thay đổi.

Ngược lại, nếu object là immutable, không tái sử dụng theo cách làm thay đổi ngữ nghĩa và thuật toán chỉ quan tâm identity hiện tại, ABA có thể không ảnh hưởng tính đúng đắn.

Câu hỏi cần đặt ra là: **“Cùng tham chiếu” có đồng nghĩa với “cùng phiên bản trạng thái và cùng quyền sở hữu” trong thuật toán này không?**

## 6. Ví dụ kinh điển: head của lock-free stack

Giả sử stack có các node:

~~~text
head
 |
 v
 A -> B -> C
~~~

Luồng T1 bắt đầu pop:

1. T1 đọc head = A.
2. T1 đọc next của A là B.
3. T1 tạm dừng trước khi CAS head từ A sang B.

Trong lúc đó, T2 thực hiện:

1. Pop A, head trở thành B.
2. Pop B, head trở thành C.
3. Đưa lại chính node A vào stack; A.next được đặt thành C, head trở thành A.

Trạng thái hiện tại:

~~~text
head
 |
 v
 A -> C
~~~

T1 tiếp tục CAS với expected head = A và update = B đã đọc trước đó. Vì head hiện vẫn là đúng object A, CAS thành công:

~~~text
head
 |
 v
 B -> C
~~~

Node B đã bị T2 pop và xử lý trước đó nhưng bị T1 đưa trở lại stack. Thuật toán đã làm sống lại một node không còn thuộc trạng thái mà T1 quan sát ban đầu.

Ví dụ này cho thấy tại sao việc chỉ so sánh head reference là chưa đủ nếu node có thể bị lấy ra rồi tái sử dụng. Một cách xử lý là gắn version vào head và tăng version sau mỗi lần thay đổi.

## 7. Garbage Collection không tự loại bỏ ABA logic

Java có garbage collector, nên nhiều rủi ro liên quan đến giải phóng bộ nhớ thủ công trong thuật toán C/C++ không xuất hiện theo cùng cách. Tuy nhiên, GC **không loại bỏ ABA ở mức logic**.

Trong ví dụ stack:

- T1 vẫn giữ tham chiếu đến A và B đã đọc.
- Vì còn tham chiếu sống, GC không thu hồi các object đó.
- T2 có thể đưa lại chính object A vào cấu trúc.
- T1 thấy head lại là A và CAS vẫn có thể thành công.

Do đó, ABA trong Java không nhất thiết là địa chỉ bộ nhớ cũ bị allocator cấp lại sau khi free. Nó có thể là chính object còn sống được tháo ra rồi gắn lại vào cấu trúc.

GC giúp quản lý vòng đời bộ nhớ, nhưng không ghi lại lịch sử chuyển trạng thái cho CAS.

## 8. Giải pháp 1: AtomicStampedReference

`AtomicStampedReference<V>` gắn một số nguyên stamp với tham chiếu. CAS kiểm tra đồng thời:

- Tham chiếu hiện tại có đúng bằng expected reference không.
- Stamp hiện tại có bằng expected stamp không.

Chữ ký chính:

~~~java
boolean compareAndSet(
        V expectedReference,
        V newReference,
        int expectedStamp,
        int newStamp
);
~~~

Khi mỗi lần thay đổi tham chiếu đều tăng stamp, chuỗi A → B → A sẽ có stamp khác ban đầu. Luồng giữ snapshot cũ sẽ không thể CAS thành công chỉ dựa vào việc tham chiếu quay lại A.

Ví dụ:

~~~java
import java.util.concurrent.atomic.AtomicStampedReference;

Object a = new Object();
Object b = new Object();
Object c = new Object();

AtomicStampedReference<Object> reference =
        new AtomicStampedReference<Object>(a, 0);

int[] stampHolder = new int[1];

// T1 đọc cả tham chiếu và stamp trong cùng snapshot.
Object expectedReference = reference.get(stampHolder);
int expectedStamp = stampHolder[0];

// T2 thay A -> B -> A và tăng stamp mỗi lần.
reference.compareAndSet(a, b, 0, 1);
reference.compareAndSet(b, a, 1, 2);

// T1 dùng snapshot cũ: reference A nhưng stamp 0.
boolean accepted = reference.compareAndSet(
        expectedReference,
        c,
        expectedStamp,
        expectedStamp + 1
);

System.out.println(accepted); // false
~~~

Lần CAS cuối thất bại vì tham chiếu đã quay về A nhưng stamp hiện tại là 2, không còn bằng stamp 0 mà T1 đã đọc.

## 9. Đọc tham chiếu và stamp nhất quán

Không nên đọc tham chiếu và stamp bằng hai lần gọi độc lập rồi giả định chúng thuộc cùng một trạng thái:

~~~java
Object ref = atomic.getReference();
int stamp = atomic.getStamp();
~~~

Một luồng khác có thể thay đổi cặp giá trị giữa hai lần đọc. Snapshot có thể ghép tham chiếu của phiên bản này với stamp của phiên bản khác.

Dùng overload `get(int[] stampHolder)` để nhận tham chiếu và ghi stamp tương ứng trong cùng một lần đọc:

~~~java
int[] stampHolder = new int[1];
Object currentReference = atomic.get(stampHolder);
int currentStamp = stampHolder[0];
~~~

Sau đó dùng đúng cặp snapshot này làm expected values cho `compareAndSet`.

Stamp không tự tăng. Ứng dụng phải chọn stamp mới và truyền vào mọi thao tác thay đổi cặp tham chiếu/stamp. Nếu có một đường cập nhật chỉ thay reference nhưng giữ nguyên stamp, giao thức chống ABA có thể bị phá vỡ.

## 10. Stamp cần được cập nhật theo một giao thức nhất quán

Một quy tắc phổ biến là tăng stamp mỗi khi trạng thái được thay đổi:

~~~java
int[] holder = new int[1];
Object current = reference.get(holder);
int currentStamp = holder[0];

Object next = createNextValue(current);

boolean changed = reference.compareAndSet(
        current,
        next,
        currentStamp,
        currentStamp + 1
);
~~~

Nếu CAS thất bại, phải đọc lại cả reference và stamp, tính trạng thái mới và thử lại theo thuật toán.

Không làm như sau:

- Đọc reference cũ rồi lấy stamp sau một khoảng thời gian.
- Tăng stamp ở một số đường cập nhật nhưng quên các đường khác.
- Dùng lại stamp cũ cho một trạng thái mới.
- Giả định stamp là số lần cập nhật chính xác nếu nhiều code path không tuân thủ giao thức.

Stamp có kiểu int nên có thể quay vòng sau đủ nhiều lần tăng. Trong thực tế, cửa sổ ABA cần đúng lúc stamp quay lại cùng giá trị thường rất nhỏ, nhưng về mặt thiết kế không nên coi int stamp là version vô hạn. Nếu cần version dài hạn, cân nhắc một holder immutable có version long hoặc cơ chế version phù hợp với miền nghiệp vụ.

## 11. Giải pháp 2: AtomicMarkableReference

`AtomicMarkableReference<V>` gắn một bit đánh dấu boolean với tham chiếu. Nó phù hợp khi thuật toán chỉ cần phân biệt trạng thái đã đánh dấu/chưa đánh dấu, ví dụ node đã bị xóa logic hay chưa.

~~~java
import java.util.concurrent.atomic.AtomicMarkableReference;

Object node = new Object();

AtomicMarkableReference<Object> reference =
        new AtomicMarkableReference<Object>(node, false);

boolean[] markHolder = new boolean[1];
Object current = reference.get(markHolder);
boolean marked = markHolder[0];

boolean changed = reference.compareAndSet(
        current,
        null,
        marked,
        true
);
~~~

Thao tác CAS kiểm tra cả reference và mark. Nếu mark đã đổi, CAS với mark cũ thất bại dù reference vẫn là cùng object.

So sánh:

| Cơ chế | Thông tin đi kèm tham chiếu | Phù hợp khi |
| --- | --- | --- |
| AtomicReference | Không có metadata bổ sung | Chỉ cần so sánh identity hiện tại |
| AtomicStampedReference | Stamp kiểu int | Cần phân biệt nhiều phiên bản thay đổi |
| AtomicMarkableReference | Một bit boolean | Chỉ cần trạng thái marked/unmarked |

MarkableReference không phải bộ đếm phiên bản. Nếu trạng thái đổi false → true → false, mark cũng quay lại giá trị ban đầu. Vì vậy, nó không đủ để nhận diện mọi chuỗi ABA; dùng stamped reference khi cần phân biệt nhiều thế hệ.

## 12. Giải pháp 3: tham chiếu tới immutable holder có version

Một cách thiết kế khác là đóng gói dữ liệu và version vào cùng một object immutable, rồi dùng `AtomicReference` để thay toàn bộ holder.

~~~java
import java.util.concurrent.atomic.AtomicReference;

final class VersionedValue<T> {
    final T value;
    final long version;

    VersionedValue(T value, long version) {
        this.value = value;
        this.version = version;
    }
}

AtomicReference<VersionedValue<String>> state =
        new AtomicReference<VersionedValue<String>>(
                new VersionedValue<String>("A", 0L)
        );

while (true) {
    VersionedValue<String> current = state.get();

    VersionedValue<String> next =
            new VersionedValue<String>(
                    computeNext(current.value),
                    current.version + 1L
            );

    if (state.compareAndSet(current, next)) {
        break;
    }
}
~~~

Mỗi lần cập nhật tạo một holder mới. CAS của AtomicReference so sánh identity của holder; nếu một luồng khác đã thay holder rồi đưa giá trị nghiệp vụ trở về A bằng một holder mới, tham chiếu holder không còn là object cũ.

Cách này giúp gắn dữ liệu và version vào một snapshot duy nhất. Nó cũng cho phép reader lấy một cặp value/version nhất quán chỉ bằng một lần `get()`.

Lưu ý:

- Holder phải immutable; không sửa trường sau khi công bố.
- Không tái sử dụng holder cũ.
- Version long vẫn có giới hạn và có thể tràn về mặt lý thuyết.
- CAS loop có thể retry; phần tính toán trong loop nên thuần hoặc an toàn khi chạy lặp.
- Nếu state cần nhiều invariant phức tạp, Lock có thể dễ hiểu và dễ kiểm soát hơn.

## 13. Chọn cách xử lý theo ý nghĩa trạng thái

Không phải mọi AtomicReference đều cần stamp. Trước khi thêm cơ chế chống ABA, xác định xem việc quay lại cùng tham chiếu có làm thay đổi ý nghĩa của thao tác hay không.

| Tình huống | Hướng xử lý |
| --- | --- |
| Chỉ cần biết tham chiếu hiện tại có đúng object mong đợi | AtomicReference có thể đủ |
| Node có thể bị tháo khỏi cấu trúc rồi tái sử dụng | Cân nhắc AtomicStampedReference hoặc thuật toán có version |
| Chỉ cần đánh dấu node đã xóa logic | AtomicMarkableReference có thể phù hợp |
| Cần đọc nhất quán payload và version | Immutable holder + AtomicReference |
| Cập nhật liên quan nhiều object và nhiều invariant | Lock hoặc transaction có thể đơn giản hơn |
| Tài nguyên có vòng đời/ownership rõ ràng | Thêm generation/token vào handle và kiểm tra khi cập nhật |

Đừng thêm stamp chỉ để làm code phức tạp hơn. Hãy dùng khi lịch sử thay đổi ảnh hưởng đến tính đúng đắn, quyền sở hữu hoặc vòng đời của dữ liệu.

## 14. Kiểm thử ABA có kiểm soát bằng latch

Race condition khó tái hiện nếu chỉ chạy nhiều luồng và hy vọng scheduler tạo đúng thứ tự. Có thể dùng `CountDownLatch` để điều phối:

1. T1 đọc A và báo đã sẵn sàng.
2. T2 đợi T1 đọc xong, thực hiện A → B → A.
3. T2 báo hoàn tất chuỗi thay đổi.
4. T1 tiếp tục CAS bằng snapshot ban đầu.

Mã minh họa với AtomicReference:

~~~java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.atomic.AtomicReference;

public class ControlledAbaDemo {
    public static void main(String[] args) throws InterruptedException {
        final Object a = new Object();
        final Object b = new Object();
        final Object c = new Object();

        final AtomicReference<Object> reference =
                new AtomicReference<Object>(a);

        final CountDownLatch observed = new CountDownLatch(1);
        final CountDownLatch cycleComplete = new CountDownLatch(1);

        Thread first = new Thread(new Runnable() {
            @Override
            public void run() {
                Object expected = reference.get();
                observed.countDown();

                try {
                    cycleComplete.await();
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                    return;
                }

                boolean changed = reference.compareAndSet(expected, c);
                System.out.println("CAS sau ABA: " + changed);
            }
        });

        Thread second = new Thread(new Runnable() {
            @Override
            public void run() {
                try {
                    observed.await();
                    reference.compareAndSet(a, b);
                    reference.compareAndSet(b, a);
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                } finally {
                    cycleComplete.countDown();
                }
            }
        });

        first.start();
        second.start();
        first.join();
        second.join();
    }
}
~~~

Với AtomicReference, kết quả CAS cuối có thể là true vì tham chiếu quay lại chính A. Có thể thay bằng AtomicStampedReference và tăng stamp ở hai lần cập nhật; khi đó CAS dùng stamp cũ phải thất bại.

Latch chỉ điều phối thứ tự trong bài test. Nó không tự giải quyết ABA trong thuật toán production.

## 15. Giới hạn và các lưu ý thiết kế

Một số điểm cần nhớ khi áp dụng giải pháp:

- **Stamp phải tăng trên mọi thay đổi liên quan.** Một đường cập nhật bỏ qua stamp làm mất ý nghĩa bảo vệ.
- **Stamp hữu hạn.** AtomicStampedReference dùng int; nếu cần version dài hạn, thiết kế version riêng và đánh giá khả năng overflow.
- **Mark chỉ có một bit.** Nó phân biệt marked/unmarked, không biểu diễn số thế hệ.
- **Immutable holder cần thực sự bất biến.** Nếu holder chứa object mutable bị sửa bên ngoài, snapshot vẫn có thể thay đổi.
- **CAS loop có thể lặp.** Không đặt side effect không idempotent trong phần tính toán có thể chạy nhiều lần.
- **CAS không thay thế mọi lock.** Khi cần cập nhật nhiều trạng thái hoặc chờ điều kiện, Lock/Condition có thể phù hợp hơn.
- **GC không giải quyết ABA logic.** Object vẫn có thể sống và được tái sử dụng trong cấu trúc.
- **Không phải ABA nào cũng gây lỗi.** Chỉ thêm cơ chế chống ABA khi thuật toán cần phát hiện thay đổi trung gian.

## 16. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Nghĩ CAS kiểm tra lịch sử thay đổi | CAS chỉ kiểm tra trạng thái hiện tại tại thời điểm thao tác | Gắn stamp/version nếu lịch sử quan trọng |
| Nghĩ equals quyết định CAS của AtomicReference | CAS so sánh identity tham chiếu | Dùng đúng object reference và hiểu semantics |
| Nghĩ GC loại bỏ ABA | Object có thể còn sống và được tái sử dụng | Phân tích chu kỳ trạng thái logic |
| Dùng AtomicMarkableReference như version counter | false → true → false vẫn quay lại mark cũ | Dùng AtomicStampedReference hoặc version riêng |
| Chỉ tăng stamp ở một số đường cập nhật | ABA có thể vẫn lọt qua đường không tăng stamp | Chuẩn hóa mọi thao tác cập nhật cặp reference/stamp |
| Đọc reference và stamp tách rời | Snapshot có thể thuộc hai phiên bản khác nhau | Dùng get(stampHolder) |
| Bỏ qua overflow của stamp | Giá trị stamp có thể quay lại sau đủ nhiều cập nhật | Đánh giá vòng đời; dùng version holder phù hợp |
| Tái sử dụng mutable holder | Trạng thái bên trong có thể thay đổi mà identity không đổi | Dùng holder immutable và tạo object mới |
| Retry CAS loop nhưng lặp side effect | Side effect có thể xảy ra nhiều lần | Giữ loop thuần, thực hiện side effect sau khi CAS thành công |
| Thêm stamped reference cho mọi biến | Tăng độ phức tạp không cần thiết | Chỉ chống ABA khi invariant yêu cầu |

## 17. Bài tập thực hành

**Bài tập 1 — Quan sát A → B → A.** Tạo ba object A, B, C và một AtomicReference ban đầu trỏ A. Giữ snapshot A, thực hiện A → B → A rồi CAS snapshot sang C. Giải thích vì sao CAS thành công.

**Bài tập 2 — So sánh với AtomicStampedReference.** Lặp lại bài tập 1 bằng AtomicStampedReference. Tăng stamp ở mỗi lần thay đổi và xác minh CAS dùng stamp cũ thất bại.

**Bài tập 3 — AtomicMarkableReference.** Tạo một reference với mark false, chuyển mark sang true và thử CAS bằng mark false. Sau đó chuyển true → false và phân tích vì sao mark không thay thế được version counter.

**Bài tập 4 — Stack ABA.** Vẽ lịch thực thi của hai luồng với stack A → B → C. Cho T1 đọc A và next B, T2 pop A/B rồi đưa A lại stack. Giải thích vì sao CAS head A → B có thể đưa node B đã xử lý trở lại.

**Bài tập 5 — Versioned holder.** Viết một lớp immutable chứa value và version, lưu bằng AtomicReference. Cho nhiều luồng cùng cập nhật; xử lý CAS thất bại bằng cách đọc snapshot mới và tính lại.

**Bài tập 6 — Kiểm thử latch.** Dùng CountDownLatch điều phối chính xác thời điểm T1 đọc reference và T2 hoàn thành A → B → A. Chạy phiên bản AtomicReference và AtomicStampedReference để so sánh.

**Bài tập 7 — Chọn cơ chế.** Với các trường hợp counter, node lock-free có thể tái sử dụng, trạng thái marked/unmarked và cập nhật nhiều trường nghiệp vụ, chọn AtomicReference, AtomicStampedReference, AtomicMarkableReference, immutable holder hoặc Lock. Giải thích invariant mà mỗi lựa chọn bảo vệ.

## 18. Ghi nhớ

- ABA là chuỗi thay đổi A → B → A: giá trị hiện tại giống snapshot cũ nhưng đã có thay đổi trung gian.
- CAS của AtomicReference so sánh identity của tham chiếu tại thời điểm cập nhật; nó không ghi nhớ lịch sử.
- ABA chỉ gây lỗi khi thuật toán cần phân biệt phiên bản hoặc quyền sở hữu, không phải mọi lần tham chiếu quay lại A đều nguy hiểm.
- AtomicStampedReference gắn stamp với tham chiếu; phải đọc cặp bằng get(stampHolder) và tăng stamp nhất quán ở mọi đường cập nhật.
- AtomicMarkableReference phù hợp với một bit trạng thái, không thay thế version counter.
- Immutable holder chứa value và version có thể được thay bằng AtomicReference để tạo snapshot nhất quán.
- Garbage collection không loại bỏ ABA logic vì object còn sống vẫn có thể bị tháo ra rồi đưa lại vào cấu trúc.
- Stamp có giới hạn và có thể overflow; thiết kế version theo vòng đời thực tế của trạng thái.
- CAS loop có thể retry, vì vậy không đặt side effect không thể lặp lại trong phần tính toán.
- Dùng stamped/versioned state khi invariant yêu cầu phát hiện thay đổi trung gian; nếu phối hợp nhiều trạng thái phức tạp, Lock có thể dễ hiểu hơn.

