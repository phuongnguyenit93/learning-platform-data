# Chọn VarHandle cho truy cập biến có quy tắc bộ nhớ

**VarHandle** là API chuẩn trong package **java.lang.invoke** để đọc, ghi và cập nhật biến với quy tắc bộ nhớ được chọn rõ ràng. Một VarHandle có thể trỏ tới field instance, field static hoặc phần tử array. Access mode của nó bao gồm đọc/ghi plain, opaque, acquire/release, volatile và các phép cập nhật nguyên tử như compare-and-set hoặc get-and-add.

VarHandle được chuẩn hóa từ Java 9 theo JEP 193 và tiếp tục là API ổn định trong các JDK hiện hành. Đây không phải preview hay incubator feature. Bài viết tập trung vào cách chọn access mode để bảo đảm visibility, ordering và atomicity đúng với mục tiêu đồng bộ của ứng dụng.

## 1. Khi nào nên dùng VarHandle?

Trong chương trình đa luồng, nhiều thread có thể cùng đọc hoặc cập nhật một biến. Nếu không có quan hệ đồng bộ phù hợp, thread đọc có thể không nhìn thấy giá trị mới hoặc các thao tác có thể được quan sát theo thứ tự khác với thứ tự trong mã nguồn.

VarHandle cho phép chỉ định rõ cách truy cập biến:

- Đọc hoặc ghi thông thường khi biến chỉ được dùng trong một thread hoặc đã có cơ chế đồng bộ khác.
- Đọc acquire và ghi release để công bố dữ liệu giữa các thread với ordering cần thiết.
- Đọc/ghi volatile khi cần ordering mạnh hơn giữa các thao tác volatile.
- Cập nhật nguyên tử khi cần tránh lost update mà không khóa toàn bộ đoạn mã.

VarHandle không tự làm cho mọi thao tác trên object trở nên thread-safe. Chương trình vẫn phải chọn đúng access mode và thiết kế giao thức đồng bộ cho toàn bộ trạng thái liên quan.

## 2. Chọn công cụ đồng bộ phù hợp

VarHandle là công cụ mức thấp và linh hoạt. Không phải trường hợp nào cũng cần dùng nó.

| Nhu cầu | Lựa chọn phù hợp | Lý do |
|---|---|---|
| Biến chỉ được truy cập từ một thread | Field thông thường | Không cần chi phí hoặc độ phức tạp của đồng bộ |
| Chỉ cần công bố một giá trị đơn giản giữa các thread | volatile hoặc VarHandle acquire/release | API ngắn gọn, thể hiện rõ quan hệ visibility |
| Bộ đếm hoặc tham chiếu cần cập nhật nguyên tử đơn giản | AtomicInteger, AtomicLong, AtomicReference | Dễ đọc và diễn đạt trực tiếp ý định |
| Cần atomic access tới field có sẵn hoặc phần tử array | VarHandle | Không cần bọc biến trong một object Atomic riêng |
| Cần chọn riêng memory ordering cho từng lần truy cập | VarHandle | Có plain, opaque, acquire/release và volatile modes |
| Cần bảo vệ invariant liên quan tới nhiều biến hoặc nhiều bước | synchronized hoặc Lock | Khóa bảo vệ toàn bộ critical section, không chỉ một biến |

Ví dụ, nếu chỉ cần một bộ đếm độc lập, **AtomicInteger** thường đơn giản hơn. VarHandle phù hợp khi bộ đếm là field của một object hiện có, là một phần tử array hoặc cần phối hợp với các access mode khác trên cùng biến.

## 3. Cấu trúc của một VarHandle

VarHandle là một tham chiếu có kiểu mạnh tới một biến hoặc một họ biến. Nó có hai thành phần kiểu quan trọng:

- **Variable type**: kiểu dữ liệu của biến mà handle truy cập.
- **Coordinate types**: các kiểu tham số xác định chính xác biến cần truy cập.

| Loại biến | Variable type | Coordinate types |
|---|---|---|
| Field instance int value của Counter | int | Counter |
| Field static long total của Statistics | long | Không có |
| Phần tử của int[] | int | int[], int (array và index) |

VarHandle là immutable và không có trạng thái quan sát được. Vì vậy, thông thường nên tạo handle một lần ở field static final, sau đó tái sử dụng.

Các phương thức varType(), coordinateTypes() và accessModeType(...) giúp kiểm tra kiểu biến, kiểu tọa độ và chữ ký của một access mode. isAccessModeSupported(...) cho biết handle có hỗ trợ access mode cụ thể hay không.

## 4. Tạo VarHandle cho field

VarHandle được tạo qua MethodHandles.Lookup. Lookup kiểm tra quyền truy cập ngay tại thời điểm tạo handle.

### Field instance

findVarHandle(...) tạo handle cho field không static:

    import java.lang.invoke.MethodHandles;
    import java.lang.invoke.VarHandle;

    final class Counter {
        private int value;

        private static final VarHandle VALUE;

        static {
            try {
                VALUE = MethodHandles.lookup().findVarHandle(
                        Counter.class,
                        "value",
                        int.class);
            } catch (ReflectiveOperationException e) {
                throw new ExceptionInInitializerError(e);
            }
        }
    }

MethodHandles.lookup() được gọi bên trong Counter, vì vậy lookup có quyền truy cập field private của chính lớp đó. Handle VALUE có variable type là int và coordinate type là Counter; khi dùng handle, truyền instance cần truy cập làm tham số đầu tiên.

### Field static

Với field static, dùng findStaticVarHandle(...):

    final class Statistics {
        private static long total;

        private static final VarHandle TOTAL;

        static {
            try {
                TOTAL = MethodHandles.lookup().findStaticVarHandle(
                        Statistics.class,
                        "total",
                        long.class);
            } catch (ReflectiveOperationException e) {
                throw new ExceptionInInitializerError(e);
            }
        }

        static void add(long amount) {
            TOTAL.getAndAdd(amount);
        }

        static long total() {
            return (long) TOTAL.getVolatile();
        }
    }

Handle của field static không có coordinate type, vì không cần truyền instance. Các access mode chỉ nhận giá trị cần ghi hoặc các tham số của phép cập nhật.

### Truy cập field của lớp khác

Nếu field không public nằm trong lớp khác, lookup phải có quyền truy cập field đó. Với module hóa, MethodHandles.privateLookupIn(...) chỉ hoạt động khi các điều kiện readability và package openness phù hợp. Cơ chế này tuân theo quy tắc module; nó không phải cách vượt qua strong encapsulation.

Access check diễn ra khi tạo VarHandle, không lặp lại như reflection ở mỗi lần gọi. Một handle tới field private vì vậy cũng là một capability. Không chuyển handle có quyền truy cập nhạy cảm cho code không đáng tin cậy.

## 5. Bốn nhóm memory ordering chính

Các access mode quy định cách thao tác đọc/ghi được quan sát giữa các thread. Cùng một field có thể được truy cập bằng những mode khác nhau, nhưng phải thiết kế giao thức nhất quán.

| Mode | Đọc | Ghi | Ý nghĩa |
|---|---|---|---|
| Plain | get | set | Không tạo ordering liên thread; phù hợp khi đã có đồng bộ khác hoặc dữ liệu thread-confined |
| Opaque | getOpaque | setOpaque | Atomic và có coherence đối với cùng biến, nhưng không tạo ordering giữa các biến khác |
| Acquire / Release | getAcquire | setRelease | Acquire đọc phối hợp với release ghi để công bố các thao tác trước đó |
| Volatile | getVolatile | setVolatile | Ordering volatile mạnh hơn; các volatile operations có thứ tự tổng thể với nhau |

### Plain

get và set có semantics như đọc/ghi một biến không volatile. Chúng không tạo happens-before giữa các thread. Không dùng plain access như cơ chế đồng bộ nếu thread khác cần quan sát thay đổi.

Plain read/write vẫn có bảo đảm atomicity bitwise cho reference và phần lớn primitive; tuy nhiên long và double có ngoại lệ trên nền tảng 32-bit. Không nên dựa vào atomicity này để thay thế một giao thức đồng bộ.

### Opaque

getOpaque và setOpaque cung cấp atomic access cùng coherence đối với các truy cập tới chính biến đó. Chúng không tạo ordering với những biến khác. Opaque có thể hữu ích trong cấu trúc dữ liệu mức thấp khi chỉ cần các thread quan sát các cập nhật của cùng một biến theo một trật tự nhất quán.

Không chọn opaque chỉ vì tên gọi nghe có vẻ nhẹ hơn volatile. Chỉ dùng khi thuật toán không cần công bố hoặc sắp thứ tự dữ liệu khác thông qua biến đó.

### Acquire và Release

setRelease đảm bảo các thao tác đọc/ghi xảy ra trước nó trong thread ghi được sắp trước release write. getAcquire đảm bảo các thao tác đọc/ghi theo sau nó trong thread đọc không bị quan sát như thể đã xảy ra trước acquire read.

Khi acquire read quan sát giá trị do release write công bố trên cùng biến, các thao tác trước release write trở nên visible và ordered đối với các thao tác sau acquire read. Đây là cách công bố payload bằng một cờ trạng thái mà không cần dùng volatile ordering mạnh hơn cho mọi thao tác.

### Volatile

getVolatile và setVolatile có semantics volatile. Các volatile operations có thứ tự tổng thể với nhau; một volatile write được đồng bộ hóa với các volatile read tương ứng theo Java Memory Model.

Volatile hữu ích cho flag hoặc trạng thái đơn giản. Tuy nhiên, volatile không biến phép đọc-sửa-ghi như count++ thành atomic. Nếu cần cập nhật nguyên tử, hãy dùng CAS hoặc numeric atomic update mode.

## 6. Ví dụ công bố dữ liệu bằng release/acquire

Giả sử một thread ghi payload rồi công bố rằng dữ liệu đã sẵn sàng. Thread khác chờ cờ này rồi đọc payload. Có thể dùng setRelease và getAcquire:

    import java.lang.invoke.MethodHandles;
    import java.lang.invoke.VarHandle;

    final class MessageBox {
        private int payload;
        private boolean ready;

        private static final VarHandle PAYLOAD;
        private static final VarHandle READY;

        static {
            try {
                MethodHandles.Lookup lookup = MethodHandles.lookup();
                PAYLOAD = lookup.findVarHandle(
                        MessageBox.class,
                        "payload",
                        int.class);
                READY = lookup.findVarHandle(
                        MessageBox.class,
                        "ready",
                        boolean.class);
            } catch (ReflectiveOperationException e) {
                throw new ExceptionInInitializerError(e);
            }
        }

        void publish(int value) {
            PAYLOAD.set(this, value);
            READY.setRelease(this, true);
        }

        int awaitPayload() {
            while (!(boolean) READY.getAcquire(this)) {
                Thread.onSpinWait();
            }
            return (int) PAYLOAD.get(this);
        }
    }

Trong ví dụ này:

1. Producer ghi payload bằng plain write.
2. Producer ghi ready = true bằng release write.
3. Consumer lặp lại acquire read cho tới khi quan sát ready == true.
4. Khi acquire read quan sát giá trị được release write công bố, consumer có thể đọc payload đã được ghi trước đó.

Ví dụ minh họa giao thức công bố một lần, với một producer và một consumer. Nó dùng spin-wait để làm rõ quan hệ bộ nhớ; ứng dụng cần chờ lâu hoặc chờ theo sự kiện nên cân nhắc CountDownLatch, BlockingQueue, Condition hoặc một cơ chế chờ phù hợp để tránh tiêu thụ CPU liên tục.

Không tùy tiện đặt lại ready rồi tái sử dụng cùng payload cho nhiều chu kỳ. Giao thức nhiều lần công bố cần sequence/version hoặc cơ chế đồng bộ khác để tránh consumer đọc nhầm payload thuộc chu kỳ khác.

## 7. Cập nhật nguyên tử bằng compare-and-set và get-and-add

VarHandle cung cấp các atomic update access mode. Các thao tác này đọc và cập nhật biến như một thao tác nguyên tử, tránh tình trạng hai thread cùng đọc một giá trị cũ rồi ghi đè kết quả của nhau.

Ví dụ bộ đếm:

    final class AtomicCounter {
        private int value;

        private static final VarHandle VALUE;

        static {
            try {
                VALUE = MethodHandles.lookup().findVarHandle(
                        AtomicCounter.class,
                        "value",
                        int.class);
            } catch (ReflectiveOperationException e) {
                throw new ExceptionInInitializerError(e);
            }
        }

        int incrementAndGet() {
            return (int) VALUE.getAndAdd(this, 1) + 1;
        }

        int get() {
            return (int) VALUE.getVolatile(this);
        }

        boolean compareAndSet(int expected, int update) {
            return VALUE.compareAndSet(this, expected, update);
        }
    }

getAndAdd(this, 1) trả về giá trị trước khi tăng. Vì vậy, incrementAndGet() cộng thêm 1 vào kết quả trả về. compareAndSet(...) chỉ ghi giá trị mới nếu giá trị hiện tại khớp với expected value; thao tác này trả về true nếu cập nhật thành công.

### compareAndSet và compareAndExchange

| Phương thức | Kết quả | Khi nào dùng |
|---|---|---|
| compareAndSet(expected, update) | boolean | Chỉ cần biết cập nhật có thành công hay không |
| compareAndExchange(expected, update) | Giá trị witness đang quan sát | Cần biết giá trị thực tế tại thời điểm thử cập nhật |
| getAndSet(newValue) | Giá trị cũ | Cần thay thế và lấy lại giá trị trước đó |
| getAndAdd(delta) | Giá trị cũ | Cần tăng/giảm số nguyên hoặc kiểu số được hỗ trợ |
| getAndBitwiseOr(mask), getAndBitwiseAnd(mask), getAndBitwiseXor(mask) | Giá trị cũ | Cập nhật atomically các bit của biến được hỗ trợ |

Với biến tham chiếu, compare-and-set so sánh theo identity (==), không gọi equals(). Nếu trạng thái nghiệp vụ được so sánh theo nội dung, hãy dùng một representation bất biến và quản lý đúng tham chiếu expected.

### CAS loop

Khi phép cập nhật cần tính giá trị mới dựa trên giá trị hiện tại, có thể dùng vòng lặp CAS:

    int addIfBelowLimit(int delta, int limit) {
        for (;;) {
            int current = (int) VALUE.getVolatile(this);
            if (current + delta > limit) {
                return current;
            }

            int next = current + delta;
            if (VALUE.compareAndSet(this, current, next)) {
                return next;
            }
        }
    }

Nếu một thread khác thay đổi value trước khi compare-and-set, phép cập nhật thất bại và vòng lặp đọc lại giá trị mới. CAS chỉ bảo vệ biến đang được cập nhật; nếu điều kiện nghiệp vụ liên quan tới nhiều field, cần một thiết kế đồng bộ bao quát các field đó.

Ví dụ giả định phép cộng không tràn miền int. Nếu giá trị có thể đạt giới hạn kiểu, hãy kiểm tra overflow bằng Math.addExact hoặc dùng miền số phù hợp trước khi quyết định cập nhật.

Các phương thức weakCompareAndSet... có thể thất bại giả (spurious failure) ngay cả khi expected value khớp. Chỉ dùng chúng trong vòng lặp có khả năng thử lại và khi thuật toán cho phép; với code thông thường, compareAndSet dễ hiểu hơn.

## 8. Truy cập phần tử array

VarHandle không chỉ dành cho field. Có thể tạo handle cho phần tử array bằng MethodHandles.arrayElementVarHandle(...).

    import java.lang.invoke.MethodHandles;
    import java.lang.invoke.VarHandle;

    final class ArrayCounters {
        private static final VarHandle ELEMENT =
                MethodHandles.arrayElementVarHandle(int[].class);

        static int increment(int[] counters, int index) {
            return (int) ELEMENT.getAndAdd(counters, index, 1) + 1;
        }
    }

Coordinate types của handle này là int[] và int: tham số đầu là array, tham số thứ hai là index. getAndAdd(...) cập nhật nguyên tử phần tử tại index đã chọn.

Array reference null sẽ gây NullPointerException; index ngoài phạm vi sẽ gây ArrayIndexOutOfBoundsException. Các access mode numeric và bitwise còn phụ thuộc kiểu component của array; kiểm tra tài liệu factory nếu dùng kiểu khác int.

## 9. Access mode có thể ghi đè khai báo volatile

Đây là một điểm rất quan trọng: **access mode của VarHandle quyết định memory semantics của lần truy cập**. Nếu field được khai báo volatile nhưng code gọi handle.get(...), lần đọc đó vẫn dùng plain semantics của get, không tự động trở thành volatile read.

Ví dụ:

    private volatile int state;
    private static final VarHandle STATE = ...;

    int readPlain() {
        return (int) STATE.get(this);
    }

    int readVolatile() {
        return (int) STATE.getVolatile(this);
    }

Không trộn plain, opaque, acquire/release và volatile access trên cùng biến nếu chưa chứng minh được quan hệ memory ordering. Khi nhiều nơi truy cập cùng field, hãy thống nhất một giao thức và ghi rõ mode nào được phép dùng.

Nếu đã chọn VarHandle cho một biến, không nên vừa truy cập field bằng cú pháp Java thông thường vừa truy cập bằng mode yếu hơn mà không có lý do rõ ràng. Điều này dễ làm người đọc tưởng mọi lần đọc/ghi đều có semantics của volatile.

## 10. Kiểm tra access mode và kiểu của handle

VarHandle hỗ trợ các phương thức introspection:

    VALUE.varType();
    VALUE.coordinateTypes();
    VALUE.accessModeType(VarHandle.AccessMode.GET_AND_ADD);
    VALUE.isAccessModeSupported(VarHandle.AccessMode.GET_AND_ADD);

isAccessModeSupported(...) hữu ích khi handle được tạo từ kiểu field hoặc cấu trúc dữ liệu tổng quát. Ví dụ:

- Field final hỗ trợ đọc nhưng không hỗ trợ write hoặc atomic update.
- Numeric atomic update chỉ hỗ trợ các kiểu số được API quy định.
- Bitwise atomic update chỉ hỗ trợ một tập kiểu primitive nhất định.
- Factory method có thể giới hạn access mode theo đặc tính của biến.

Nếu gọi access mode không được hỗ trợ, runtime ném UnsupportedOperationException. Hãy kiểm tra tài liệu của factory method tạo handle, thay vì giả định mọi VarHandle đều hỗ trợ mọi operation.

### Signature-polymorphic và lỗi kiểu

Các access mode như get, set, compareAndSet và getAndAdd là signature-polymorphic. Kiểu tham số và kiểu trả về tại call site phải khớp với access mode type của handle.

Ví dụ với field int, kết quả cần cast rõ:

    int current = (int) VALUE.getVolatile(this);
    int previous = (int) VALUE.getAndAdd(this, 1);

Nếu kiểu tọa độ, kiểu giá trị hoặc kiểu trả về không khớp, runtime có thể ném WrongMethodTypeException hoặc ClassCastException. Giữ các kiểu primitive/reference đúng với variable type và coordinate types của handle.

## 11. Field final và giới hạn quyền ghi

VarHandle có thể đọc field final, nhưng các access mode ghi, atomic update, numeric atomic update và bitwise atomic update không được hỗ trợ cho field final thông thường. Không dùng VarHandle để cố thay đổi final field sau khi object đã được khởi tạo.

Nếu một giá trị cần được cập nhật trong suốt vòng đời object, hãy thiết kế field mutable ngay từ đầu hoặc thay thế toàn bộ immutable state bằng một tham chiếu mới thông qua CAS. Đừng phá vỡ invariant của object bằng cách cố sửa field final.

## 12. Memory fence methods

Ngoài access mode, VarHandle cung cấp các static fence methods:

| Fence | Tác dụng chính |
|---|---|
| acquireFence() | Ngăn load trước fence bị sắp sau các load/store sau fence |
| releaseFence() | Ngăn load/store trước fence bị sắp sau store sau fence |
| fullFence() | Ngăn load/store trước fence bị sắp sau load/store sau fence |
| loadLoadFence() | Ngăn load trước fence bị sắp sau load sau fence |
| storeStoreFence() | Ngăn store trước fence bị sắp sau store sau fence |

Fence là công cụ mức thấp để xây dựng thuật toán memory ordering chuyên biệt. Với phần lớn ứng dụng, nên dùng trực tiếp getAcquire, setRelease, getVolatile, setVolatile hoặc atomic update mode vì chúng gắn semantics với chính biến được truy cập.

Không thêm fence theo cảm tính để “cho chắc”. Fence phải nằm đúng vị trí và được ghép với thao tác đọc/ghi tương ứng; đặt sai vị trí không sửa được data race hoặc invariant sai.

## 13. Khi nào cần khóa thay vì VarHandle?

VarHandle phù hợp cho đồng bộ ở mức một biến. Nếu logic cần cập nhật nhiều field như balance và version, hoặc cần bảo đảm nhiều điều kiện cùng đúng trong một critical section, CAS trên từng field riêng lẻ không tự bảo vệ toàn bộ invariant.

Ví dụ chuyển tiền giữa hai tài khoản cần giảm số dư tài khoản A và tăng số dư tài khoản B như một nghiệp vụ nguyên tử. Dùng hai VarHandle độc lập có thể để thread khác quan sát trạng thái trung gian. Dùng một lock chung hoặc transaction phù hợp thường dễ chứng minh đúng hơn.

| Dấu hiệu | Nên cân nhắc |
|---|---|
| Chỉ cập nhật một counter hoặc state reference | VarHandle hoặc Atomic* |
| Công bố payload qua một flag | volatile hoặc release/acquire |
| Cập nhật nhiều biến như một đơn vị | synchronized hoặc Lock |
| Cần chờ/đánh thức thread | Condition, CountDownLatch, Semaphore, queue hoặc API concurrency cấp cao |
| Cần quản lý nhiều tác vụ và kết quả đồng thời | ExecutorService hoặc Structured Concurrency phù hợp JDK mục tiêu |

Mức abstraction cao hơn thường giúp code dễ đọc và dễ kiểm thử hơn. Chỉ dùng VarHandle khi cần quyền kiểm soát memory semantics hoặc truy cập trực tiếp field/array mà API cấp cao không diễn đạt phù hợp.

## 14. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Dùng get/set plain để trao đổi dữ liệu giữa thread | Không có ordering liên thread | Dùng acquire/release, volatile hoặc lock |
| Nghĩ field volatile làm mọi VarHandle access đều volatile | Có thể vô tình dùng plain mode | Chọn getVolatile/setVolatile rõ ràng |
| Dùng getAndAdd như thể trả về giá trị sau cập nhật | Tính kết quả sai một đơn vị | Nhớ rằng phương thức trả giá trị cũ |
| Dùng CAS trên nhiều field để bảo vệ một invariant | Thread khác có thể thấy trạng thái trung gian | Dùng lock hoặc gom state bất biến vào một reference rồi CAS |
| Dùng weak CAS mà không retry | Cập nhật có thể thất bại giả | Dùng compareAndSet hoặc vòng lặp retry |
| Truyền handle tới private field cho code không tin cậy | Bên nhận có thể sử dụng quyền truy cập đã cấp | Giữ handle private hoặc chỉ chia sẻ capability có chủ đích |
| Gọi access mode với kiểu không khớp | WrongMethodTypeException hoặc ClassCastException | Kiểm tra variable type và coordinate types |
| Gọi write/CAS trên final field | UnsupportedOperationException | Dùng thiết kế mutable hoặc immutable replacement |
| Tự thêm fence mà không hiểu quan hệ happens-before | Không sửa được race và làm code khó chứng minh | Ưu tiên access mode có semantics trực tiếp |

## 15. Quy trình chọn VarHandle

1. Xác định biến được chia sẻ là field instance, field static hay array element.
2. Xác định coordinate types và variable type của biến.
3. Xác định yêu cầu chính: visibility, ordering, atomicity hay cả ba.
4. Chọn plain, opaque, acquire/release hoặc volatile mode theo yêu cầu đó.
5. Nếu cần read-modify-write, chọn CAS, compare-and-exchange, get-and-add hoặc bitwise update.
6. Kiểm tra access mode được hỗ trợ, đặc biệt với final field và kiểu dữ liệu không phải số nguyên.
7. Tạo handle bằng Lookup có quyền truy cập phù hợp và cache ở static final.
8. Thống nhất access mode giữa mọi thread truy cập biến.
9. Kiểm thử thuật toán với nhiều thread; không chỉ kiểm tra kết quả trong một thread.
10. Nếu invariant trải qua nhiều biến, xem xét lock hoặc abstraction đồng bộ cấp cao hơn.

## 16. Trạng thái API và khả năng tương thích

VarHandle là API ổn định trong java.lang.invoke từ Java 9 (JEP 193). Nó có sẵn trong java.base, không cần module bổ sung, preview flag hoặc incubator module. Các ví dụ trong bài sử dụng API công khai hiện hành và có thể biên dịch trên JDK 9 trở lên; khi chạy trên JDK hiện đại, nên tham chiếu Javadoc của đúng phiên bản mục tiêu.

VarHandle thay thế được nhiều nhu cầu truy cập field/array nguyên tử và memory ordering từng cần thao tác mức thấp. Nó không phải API cấp phát native memory hay thay thế toàn bộ mọi thao tác pointer; với vùng nhớ native, dùng Foreign Function & Memory API và quản lý lifetime bằng Arena/MemorySegment.

## 17. Tài liệu tham khảo

1. [JEP 193: Variable Handles](https://openjdk.org/jeps/193) — mục tiêu thiết kế và chuẩn hóa VarHandle trong Java 9.
2. [Oracle Java SE 27 — VarHandle API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/VarHandle.html) — access modes, memory semantics, atomic update, fences và kiểu tọa độ.
3. [Oracle Java SE 27 — MethodHandles.Lookup API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html) — findVarHandle, findStaticVarHandle, access checking và module access.
4. [Oracle Java SE 27 — MethodHandles API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/MethodHandles.html) — arrayElementVarHandle và các factory cho VarHandle.
5. [Oracle Java SE 27 — java.util.concurrent package](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/package-summary.html) — memory consistency properties và happens-before.
6. [Java Language Specification, Java SE 27 — Chapter 17](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-17.html) — Java Memory Model, synchronization order và happens-before.
7. [Oracle Java SE 27 — AtomicInteger API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/atomic/AtomicInteger.html) — lựa chọn cấp cao cho bộ đếm nguyên tử.
