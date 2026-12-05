# Phân biệt incrementAndGet với getAndIncrement

## 1. Cùng tăng một đơn vị, nhưng trả về hai giá trị khác nhau

`AtomicInteger` cung cấp hai phương thức tăng giá trị rất dễ nhầm:

- `incrementAndGet()` tăng giá trị hiện tại lên một rồi trả về **giá trị mới**.
- `getAndIncrement()` trả về **giá trị hiện tại trước khi tăng**, sau đó tăng giá trị lên một.

Nếu giá trị ban đầu là 10:

| Phương thức | Giá trị được lưu sau lời gọi | Giá trị trả về |
| --- | ---: | ---: |
| `incrementAndGet()` | 11 | 11 |
| `getAndIncrement()` | 11 | 10 |

Cả hai đều thực hiện phép tăng một cách atomic. Khác biệt nằm ở kết quả mà caller nhận được, không phải ở giá trị cuối cùng của biến.

Có thể ghi nhớ theo cách gần với toán tử trên biến số nguyên thông thường:

- `incrementAndGet()` có ngữ nghĩa giống *pre-increment*: tăng trước, dùng giá trị mới.
- `getAndIncrement()` có ngữ nghĩa giống *post-increment*: dùng giá trị cũ, rồi tăng.

Đây là phép so sánh về ngữ nghĩa kết quả. Java không overload toán tử ++ cho đối tượng AtomicInteger; hãy gọi đúng phương thức atomic thay vì unbox giá trị ra int rồi tăng.

Bài học thuộc chương Biến nguyên tử của module JAVA_VERSION_JAVA5. AtomicInteger và các thao tác tăng/giảm đã có từ Java 5 và vẫn hữu ích trong Java hiện đại khi cần cập nhật một giá trị số nguyên giữa nhiều thread.

Sau bài học, bạn có thể:

- Nêu chính xác giá trị trả về và giá trị được lưu của hai phương thức.
- Chọn phương thức đúng cho bộ đếm, sequence và cấp ID.
- Giải thích vì sao cả hai đều atomic khi nhiều thread cùng gọi.
- Phân biệt giá trị trả về với thứ tự in log hoặc thứ tự thread hoàn tất.
- Dùng AtomicLong khi miền giá trị cần rộng hơn int.
- Hiểu overflow và các giới hạn của atomic variable.
- Nhận diện lỗi khi thay atomic operation bằng get rồi set.
- Biết khi nào một biến atomic không đủ để bảo vệ invariant nhiều field.

## 2. Ví dụ nhỏ với giá trị ban đầu đã biết

~~~java
import java.util.concurrent.atomic.AtomicInteger;

public final class IncrementReturnValueDemo {
    public static void main(String[] args) {
        AtomicInteger first = new AtomicInteger(10);
        int oldValue = first.getAndIncrement();

        System.out.println(oldValue); // 10
        System.out.println(first.get()); // 11

        AtomicInteger second = new AtomicInteger(10);
        int newValue = second.incrementAndGet();

        System.out.println(newValue); // 11
        System.out.println(second.get()); // 11
    }
}
~~~

Hai đối tượng bắt đầu từ cùng giá trị 10 và đều kết thúc ở 11. Nhưng biến `oldValue` nhận 10, còn `newValue` nhận 11.

Nếu chỉ quan tâm trạng thái sau phép tăng, cả hai đều phù hợp. Nếu caller cần dùng chính kết quả của phép tăng, lựa chọn phương thức quyết định ý nghĩa của biến nhận.

## 3. Diễn giải theo pre-increment và post-increment

Với biến int cục bộ không chia sẻ giữa các thread:

~~~java
int value = 10;

int oldValue = value++;
// oldValue = 10, value = 11

int newValue = ++value;
// newValue = 12, value = 12
~~~

Hai toán tử trên biến int thông thường không tự tạo atomicity khi biến được chia sẻ giữa nhiều thread. Chúng chỉ giúp hình dung quy tắc lấy giá trị cũ hay mới.

Với AtomicInteger, cách viết tương ứng là:

~~~java
AtomicInteger counter = new AtomicInteger(10);

int old = counter.getAndIncrement(); // 10, counter thành 11
int updated = counter.incrementAndGet(); // counter thành 12, trả 12
~~~

Không nên viết theo kiểu đọc giá trị ra rồi tăng biến cục bộ:

~~~java
int value = counter.get();
value++;
counter.set(value);
~~~

Nếu hai thread cùng chạy đoạn này, cả hai có thể đọc cùng giá trị rồi ghi lại cùng một kết quả. Một lần tăng bị mất. Dùng `getAndIncrement()` hoặc `incrementAndGet()` để phép đọc-sửa-ghi là một thao tác atomic.

## 4. Chọn phương thức theo ý nghĩa nghiệp vụ

Cách chọn đơn giản nhất là hỏi: caller cần giá trị trước hay sau khi tăng?

| Nghiệp vụ | Thường chọn | Vì sao |
| --- | --- | --- |
| Cấp sequence bắt đầu từ 0, lấy số hiện tại làm ID rồi chuyển sang số tiếp theo | `getAndIncrement()` | Caller nhận giá trị cũ để gán cho đối tượng hiện tại |
| Tăng số lượng rồi hiển thị số lượng mới | `incrementAndGet()` | Caller nhận count sau cập nhật |
| Đánh số thứ tự từ 1 | `incrementAndGet()` nếu counter bắt đầu từ 0 | Lần gọi đầu trả 1 |
| Lấy vị trí hiện tại rồi dành vị trí kế tiếp cho lần sau | `getAndIncrement()` | Lần gọi đầu trả 0 nếu khởi tạo 0 |
| Chỉ cần tăng, không cần dùng kết quả | Cả hai đều thực hiện tăng; chọn theo cách code thể hiện rõ nhất | Có thể bỏ qua giá trị trả về |

Ví dụ cấp ID:

~~~java
import java.util.concurrent.atomic.AtomicLong;

public final class IdGenerator {
    private final AtomicLong nextId = new AtomicLong(1L);

    public long nextId() {
        return nextId.getAndIncrement();
    }
}
~~~

Lần gọi đầu trả 1, lần tiếp theo trả 2. Sau mỗi lần gọi, `nextId` đã được tăng để dành cho lần cấp tiếp theo. Tên field `nextId` cũng giúp người đọc hiểu nó chứa ID sẽ được cấp tiếp theo.

Nếu dùng `incrementAndGet()` với giá trị khởi tạo 1, lần gọi đầu sẽ trả 2. Đây không phải lỗi của API; đó là khác biệt về quy ước khởi tạo và giá trị trả về.

## 5. Dùng incrementAndGet cho bộ đếm cần giá trị mới

Với bộ đếm số request đã nhận, nếu muốn tăng rồi ghi nhận số lượng mới, dùng `incrementAndGet()`:

~~~java
import java.util.concurrent.atomic.AtomicInteger;

public final class RequestCounter {
    private final AtomicInteger received = new AtomicInteger();

    public int recordRequest() {
        int total = received.incrementAndGet();
        reportTotal(total);
        return total;
    }

    private void reportTotal(int total) {
        System.out.println("received=" + total);
    }
}
~~~

Giá trị trả về là count sau phép tăng. Nếu counter bắt đầu từ 0, request đầu tiên nhận số 1.

Nếu thay bằng `getAndIncrement()`, request đầu tiên sẽ nhận 0. Giá trị được lưu trong counter vẫn là 1. Vì vậy, khi hiển thị “tổng số request đã nhận”, thường cần giá trị mới.

Tuy nhiên, nếu nhiều thread cùng gọi `recordRequest()`, các giá trị trả về có thể là 1, 2, 3... theo thứ tự atomic của các phép tăng, nhưng thứ tự các dòng log có thể khác thứ tự đó. Thread nhận giá trị 1 có thể bị tạm dừng trước khi log, trong khi thread nhận 2 log trước.

Không nên dựa vào thứ tự xuất hiện của log để suy ra thứ tự các phép tăng.

## 6. Cả hai phương thức đều atomic khi có nhiều thread

Giả sử hai thread cùng gọi `getAndIncrement()` trên một AtomicInteger ban đầu bằng 5. Mỗi thao tác có một điểm tuyến tính hóa (linearization point), tại đó phép tăng được xem như xảy ra nguyên tử.

Một kết quả hợp lệ:

| Thread | Giá trị trả về | Giá trị sau thao tác |
| --- | ---: | ---: |
| Thread A | 5 | 6 |
| Thread B | 6 | 7 |

Hoặc thứ tự ngược lại:

| Thread | Giá trị trả về | Giá trị sau thao tác |
| --- | ---: | ---: |
| Thread B | 5 | 6 |
| Thread A | 6 | 7 |

Hai thread không cùng nhận giá trị cũ 5 từ hai lần tăng thành công trên cùng AtomicInteger. Các thao tác được sắp xếp theo một thứ tự nhất quán, dù thời điểm thread bắt đầu hoặc kết thúc có thể xen kẽ.

Với `incrementAndGet()`, nếu ban đầu là 5, hai giá trị trả về sẽ là 6 và 7 theo thứ tự atomic. Với `getAndIncrement()`, hai giá trị trả về sẽ là 5 và 6.

Điều được bảo đảm là atomicity của thao tác trên biến đó. Nó không bảo đảm:

- Thread nào bắt đầu trước sẽ nhận số nhỏ hơn.
- Thread nào nhận số nhỏ hơn sẽ hoàn tất method trước.
- Log hoặc side effect sau phép tăng sẽ xảy ra theo thứ tự giá trị.
- Nhiều biến liên quan được cập nhật như một transaction.

## 7. Ví dụ nhiều thread cấp sequence duy nhất

Ví dụ sau cho thấy `getAndIncrement()` có thể cấp các số khác nhau cho nhiều worker. Mỗi worker chỉ lấy một sequence; phần lưu trữ kết quả được đơn giản hóa để tập trung vào phép tăng.

~~~java
import java.util.concurrent.atomic.AtomicInteger;

public final class ConcurrentSequenceDemo {
    private final AtomicInteger sequence = new AtomicInteger(100);

    public int next() {
        return sequence.getAndIncrement();
    }

    public static void main(String[] args) throws Exception {
        final ConcurrentSequenceDemo generator =
                new ConcurrentSequenceDemo();

        Runnable worker = new Runnable() {
            public void run() {
                int id = generator.next();
                System.out.println(
                        Thread.currentThread().getName() + " -> " + id);
            }
        };

        Thread first = new Thread(worker, "worker-1");
        Thread second = new Thread(worker, "worker-2");
        Thread third = new Thread(worker, "worker-3");

        first.start();
        second.start();
        third.start();

        first.join();
        second.join();
        third.join();
    }
}
~~~

Các ID 100, 101 và 102 được cấp mỗi số đúng một lần trong lần chạy này. Dòng log có thể xuất hiện theo thứ tự khác, ví dụ worker nhận 102 in trước worker nhận 100. Điều đó không làm mất tính duy nhất của sequence.

Nếu cần lưu ID bền vững qua lần JVM restart, AtomicInteger trong bộ nhớ không đủ. Cần sequence lưu ở database, dịch vụ cấp ID hoặc cơ chế bền vững phù hợp. Atomic variable chỉ phối hợp các thread trong cùng tiến trình và cùng đối tượng.

## 8. Dùng AtomicLong khi cần miền giá trị lớn hơn

`AtomicInteger` có miền giá trị 32-bit signed. Khi số lần tăng có thể vượt giới hạn int hoặc sequence cần miền rộng hơn, dùng `AtomicLong`.

~~~java
import java.util.concurrent.atomic.AtomicLong;

public final class LongSequence {
    private final AtomicLong sequence = new AtomicLong(1L);

    public long allocate() {
        return sequence.getAndIncrement();
    }

    public long incrementedCount() {
        return sequence.incrementAndGet();
    }
}
~~~

Sự khác biệt giữa hai phương thức không thay đổi:

- `getAndIncrement()` trả giá trị long cũ rồi tăng.
- `incrementAndGet()` tăng rồi trả giá trị long mới.

Việc chọn AtomicLong không làm phép tăng “an toàn hơn” theo nghĩa khác; nó chỉ mở rộng miền biểu diễn. Nếu giá trị vượt Long.MAX_VALUE, phép tăng kiểu long tràn theo quy tắc số nguyên Java và quay vòng sang giá trị âm. AtomicLong không tự ném exception khi overflow.

Nếu overflow không được phép trong nghiệp vụ, phải kiểm tra giới hạn và định nghĩa hành vi trước khi cấp giá trị. Một kiểm tra get rồi tăng riêng rẽ có thể race; cần thiết kế CAS loop hoặc một lock để kiểm tra và cập nhật trong cùng critical section.

## 9. Giá trị trả về không phải snapshot của trạng thái ở thời điểm caller dùng nó

Giả sử thread A gọi `int value = counter.incrementAndGet()` và nhận 11. Ngay sau đó thread B có thể tăng counter thành 12 trước khi A gọi `counter.get()`.

Do đó:

- `value` vẫn là 11, kết quả của chính phép tăng của A.
- `counter.get()` có thể trả 12 hoặc một giá trị mới hơn nếu có thread khác tiếp tục tăng.
- Không được giả định giá trị trả về vẫn là giá trị hiện tại của counter khi caller sử dụng nó sau đó.

Tương tự, `getAndIncrement()` trả về giá trị cũ tại điểm thao tác của nó, không bảo đảm giá trị đó còn là giá trị hiện tại sau khi method trả về.

Nếu nghiệp vụ cần một ảnh chụp nhất quán của nhiều biến tại cùng thời điểm, một AtomicInteger riêng lẻ không cung cấp snapshot đó. Hãy dùng lock bảo vệ toàn bộ state hoặc thiết kế một immutable state được publish atomically.

## 10. Không thay atomic increment bằng get rồi set

Một lỗi phổ biến là viết:

~~~java
int current = counter.get();
counter.set(current + 1);
~~~

Đây là hai thao tác riêng biệt. Hai thread có thể cùng đọc 10, rồi cùng ghi 11. Kết quả cuối cùng là 11 dù có hai lần gọi, thay vì 12.

`incrementAndGet()` và `getAndIncrement()` thực hiện cập nhật nguyên tử, thường dựa trên cơ chế compare-and-set (CAS) hoặc primitive atomic tương ứng của JVM/nền tảng. Caller không phải tự ghép get, cộng và set.

Nếu cần tăng theo một giá trị khác 1, có thể dùng `addAndGet(delta)` hoặc `getAndAdd(delta)`:

~~~java
AtomicInteger total = new AtomicInteger(10);

int newTotal = total.addAndGet(5); // 15
int oldTotal = total.getAndAdd(3); // 15, total thành 18
~~~

Hai phương thức cộng cũng theo quy tắc trả về cũ/mới tương ứng. Chúng hữu ích khi cập nhật counter theo batch size hoặc số lượng item.

## 11. CAS loop khi cập nhật có điều kiện

Đôi khi không chỉ tăng một đơn vị. Caller cần tính giá trị mới dựa trên giá trị cũ rồi cập nhật nếu trạng thái chưa bị thread khác thay đổi. Có thể dùng `compareAndSet(expected, update)` trong vòng lặp:

~~~java
import java.util.concurrent.atomic.AtomicInteger;

public final class BoundedCounter {
    private final AtomicInteger value = new AtomicInteger();

    public boolean tryIncrement(int limit) {
        for (;;) {
            int current = value.get();

            if (current >= limit) {
                return false;
            }

            int next = current + 1;
            if (value.compareAndSet(current, next)) {
                return true;
            }
        }
    }
}
~~~

CAS chỉ cập nhật nếu giá trị hiện tại vẫn bằng `current`. Nếu thread khác thay đổi trước, compareAndSet trả false và vòng lặp đọc lại trạng thái mới.

Trong ví dụ, kiểm tra giới hạn và cập nhật được gắn với nhau bằng CAS loop. Nếu chỉ viết:

~~~java
if (value.get() < limit) {
    value.incrementAndGet();
}
~~~

nhiều thread có thể cùng thấy còn chỗ rồi cùng tăng vượt limit.

CAS loop cần ngắn và không thực hiện side effect trước khi CAS thành công. Nếu gọi gửi email, ghi database hoặc tăng một counter khác trước CAS, vòng lặp retry có thể thực hiện side effect nhiều lần.

## 12. Atomic variable bảo vệ một giá trị, không tự bảo vệ invariant nhiều field

Ví dụ một hệ thống có `successCount` và `failureCount`. Mỗi biến dùng AtomicInteger nên từng lần tăng riêng lẻ là atomic. Nhưng nếu báo cáo cần đọc hai giá trị tại cùng một snapshot, hai lời gọi get() có thể nằm ở hai thời điểm khác nhau trong lúc thread khác cập nhật.

Tương tự, thao tác chuyển tiền cần kiểm tra balance rồi giảm balance và tăng ledger count. Chỉ thay balance bằng AtomicLong không khiến toàn bộ quy trình trở thành một transaction.

| Nhu cầu | AtomicInteger/AtomicLong có đủ không? |
| --- | --- |
| Tăng một counter độc lập | Có |
| Cấp sequence duy nhất trong một JVM | Có, nếu không reset và không overflow theo nghiệp vụ |
| Kiểm tra giới hạn rồi tăng cùng một giá trị | Có thể dùng CAS loop |
| Cập nhật hai counter phải luôn khớp nhau | Không, cần lock hoặc state nguyên tử tổng hợp |
| Đọc snapshot nhất quán của nhiều field | Không, cần giao thức đồng bộ |
| Cập nhật object phức tạp và rollback nhiều bước | Không, cần transaction/lock phù hợp |

Khi một invariant trải qua nhiều field, dùng một lock bảo vệ toàn bộ các field và mọi thao tác liên quan. Không nên đặt mỗi field trong một AtomicInteger rồi giả định tất cả cùng được cập nhật như một đơn vị.

## 13. Memory visibility của atomic operation

Các atomic variable trong `java.util.concurrent.atomic` cung cấp memory effects tương ứng với thao tác volatile. Một thread cập nhật atomic variable và thread khác đọc cùng biến có thể quan sát giá trị được công bố theo hợp đồng bộ nhớ của API.

Tuy nhiên, visibility của một atomic variable không đồng nghĩa mọi object khác được tham chiếu hoặc mọi field liên quan tự động thread-safe. Nếu thread A cập nhật nhiều field thường rồi chỉ tăng một AtomicInteger, thread B đọc các field đó cần có quan hệ publication/synchronization phù hợp theo đúng thứ tự.

Hãy dùng atomic operation cho state mà nó đại diện. Nếu atomic variable là cờ publish cho một object bất biến đã được khởi tạo đầy đủ trước khi công bố, thiết kế phải bảo đảm các thao tác ghi object xảy ra trước thao tác atomic publish và reader dùng cơ chế acquire tương ứng để đọc. Với state phức tạp, lock thường dễ diễn giải và review hơn.

## 14. Overflow, reset và vòng đời counter

Phép tăng trên AtomicInteger và AtomicLong tuân theo số học số nguyên có dấu của Java. Khi vượt miền biểu diễn, giá trị quay vòng; API không tự phát hiện nghiệp vụ đã dùng hết sequence.

Các câu hỏi cần trả lời:

- Counter có thể tăng bao nhiêu lần trong vòng đời JVM?
- Có cho phép reset counter khi worker vẫn đang cấp số không?
- ID có cần duy nhất qua restart hoặc giữa nhiều instance không?
- Nếu sequence chạm giới hạn, trả lỗi, chuyển epoch hay dùng ID khác?
- Có thread nào được phép gọi set() làm thay đổi sequence trong khi đang cấp không?

Reset một counter đang được nhiều thread dùng có thể làm tái sử dụng giá trị đã cấp. Nếu ID phải duy nhất, đừng reset tùy tiện. Nếu cần cấp ID phân tán hoặc bền vững, chọn một cơ chế có phạm vi đảm bảo tương ứng.

## 15. Những lỗi thường gặp

| Sai lầm | Hệ quả | Cách làm đúng |
| --- | --- | --- |
| Nhầm `getAndIncrement()` trả giá trị mới | Gán sai sequence hoặc hiển thị lệch một đơn vị | Nhớ nó trả giá trị trước khi tăng |
| Nhầm `incrementAndGet()` trả giá trị cũ | ID đầu tiên bị lệch theo quy ước mong muốn | Nhớ nó trả giá trị sau khi tăng |
| Dùng `get()` rồi `set(current + 1)` | Lost update khi nhiều thread cùng tăng | Dùng atomic increment hoặc CAS |
| Dùng AtomicInteger nhưng cần miền lớn hơn int | Overflow sớm hơn dự kiến | Dùng AtomicLong và vẫn xác định chính sách overflow |
| Nghĩ các dòng log phản ánh thứ tự increment | Log có thể xen kẽ theo lịch thread | Phân biệt thứ tự atomic với thứ tự side effect |
| Nghĩ atomic counter làm mọi field liên quan thread-safe | Invariant nhiều field có thể bị phá vỡ | Dùng lock/state tổng hợp |
| Nghĩ get() ngay sau increment luôn đọc đúng giá trị vừa trả | Thread khác có thể cập nhật ở giữa | Dùng giá trị trả về của chính thao tác |
| Reset counter khi đang cấp ID | Có thể tái sử dụng ID | Định nghĩa lifecycle và uniqueness rõ |
| CAS loop có side effect trước khi CAS thành công | Retry gây lặp side effect | Chỉ commit side effect sau CAS thành công |
| Không kiểm tra overflow | Sequence có thể quay vòng | Kiểm tra giới hạn bằng một giao thức atomic phù hợp |

## 16. Bài tập thực hành

Một hệ thống cần cấp số thứ tự cho đơn hàng trong một tiến trình. Bộ đếm bắt đầu từ 1. Mỗi request cần nhận một số duy nhất, sau đó hệ thống hiển thị số đơn hàng đã cấp.

~~~java
AtomicLong orderSequence = new AtomicLong(1L);
~~~

**Câu hỏi:**

1. Nên gọi `getAndIncrement()` hay `incrementAndGet()` để request đầu tiên nhận số 1?
2. Nếu dùng `incrementAndGet()` với giá trị ban đầu 1, request đầu tiên nhận số nào?
3. Nếu hai thread gọi cùng lúc, vì sao chúng không nhận cùng sequence từ một AtomicLong?
4. Nếu thread nhận số 1 bị chậm trước khi log, thread nhận số 2 có thể log trước không?
5. Nếu cần hiển thị tổng số sequence đã cấp sau mỗi request, nên lấy giá trị cũ hay mới?
6. Nếu tiến trình restart, AtomicLong trong heap có bảo đảm ID tiếp tục từ số trước không?
7. Nếu muốn giới hạn sequence ở một giá trị tối đa, vì sao `if (get() < max) incrementAndGet()` không an toàn?
8. Nếu hai field phải luôn được cập nhật đồng bộ, một AtomicLong có đủ không?

### Đáp án định hướng

1. Dùng `getAndIncrement()`; lần gọi đầu trả 1 rồi counter chuyển thành 2.
2. Trả 2 vì incrementAndGet tăng trước khi trả.
3. Mỗi lần tăng là atomic và được sắp xếp tại một điểm tuyến tính hóa trên cùng đối tượng.
4. Có. Thứ tự log không phải thứ tự atomic operation.
5. Dùng `incrementAndGet()` nếu muốn hiển thị count mới sau khi cấp.
6. Không. AtomicLong chỉ tồn tại trong bộ nhớ tiến trình; cần lưu sequence bền vững hoặc dùng dịch vụ cấp ID.
7. Hai thread có thể cùng thấy giá trị nhỏ hơn max rồi cùng tăng; cần CAS loop hoặc lock.
8. Không. Cần lock hoặc một trạng thái tổng hợp được cập nhật nguyên tử theo hợp đồng phù hợp.

## 17. Checklist chọn phương thức

Trước khi gọi một phép tăng atomic, hãy tự hỏi:

1. **Giá trị caller cần:** giá trị trước hay sau khi tăng?
2. **Quy ước khởi tạo:** counter bắt đầu từ 0 hay 1?
3. **Ý nghĩa biến nhận:** sequence được cấp, count mới hay chỉ side effect tăng?
4. **Concurrency:** mọi thread có dùng cùng một AtomicInteger/AtomicLong không?
5. **Uniqueness:** ID cần duy nhất trong một object, một JVM hay trên nhiều instance?
6. **Overflow:** miền int/long có đủ cho vòng đời dữ liệu không?
7. **Reset:** có thao tác nào set lại counter khi còn thread đang dùng không?
8. **Compound invariant:** có field khác phải thay đổi cùng counter không?
9. **Side effect:** log, database hoặc callback có thể hoàn tất khác thứ tự atomic không?
10. **API phù hợp:** increment, add, compareAndSet hay lock phản ánh đúng hợp đồng?

`getAndIncrement()` trả giá trị cũ rồi tăng; `incrementAndGet()` tăng rồi trả giá trị mới. Cả hai đều thực hiện phép tăng atomic trên cùng biến, nên khác biệt quyết định giá trị caller sử dụng chứ không quyết định giá trị cuối cùng của counter. Hãy dùng getAndIncrement cho sequence cần lấy giá trị hiện tại, incrementAndGet cho count cần giá trị sau cập nhật, và dùng lock hoặc CAS khi nghiệp vụ cần kiểm tra giới hạn hay giữ invariant vượt ra ngoài một biến. Những nguyên tắc này vẫn áp dụng trực tiếp khi dùng AtomicInteger và AtomicLong trong Java hiện đại.
