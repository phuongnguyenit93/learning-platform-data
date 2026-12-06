# Heap và dữ liệu dùng chung giữa các luồng

Heap là vùng nhớ chứa phần lớn đối tượng và mảng được tạo trong một JVM. Mọi luồng trong cùng JVM đều có thể truy cập các đối tượng mà chúng nhận được tham chiếu tới. Vì vậy, khi nhiều luồng cùng đọc hoặc thay đổi một đối tượng, ta cần hiểu cách tham chiếu được truyền đi, cách các luồng nhìn thấy thay đổi của nhau và cách vòng đời đối tượng liên hệ với Garbage Collector (GC).

Bài học này tập trung vào mối quan hệ giữa heap, tham chiếu và tính an toàn khi chia sẻ dữ liệu giữa các luồng. Đây là một phần của việc khám phá runtime JVM: từ vùng nhớ, mô hình bộ nhớ Java, GC đến cách dùng thread dump, heap dump và Java Flight Recorder (JFR) để tìm nguyên nhân lỗi.

Sau bài học, bạn có thể:

- Phân biệt heap dùng chung với stack riêng của từng luồng.
- Giải thích vì sao nhiều luồng có thể cùng truy cập một đối tượng.
- Nhận diện data race, lỗi visibility và thao tác không nguyên tử.
- Chọn cách chia sẻ dữ liệu an toàn bằng tính bất biến, đồng bộ hóa, volatile, atomic hoặc cấu trúc dữ liệu đồng thời.
- Giải thích vì sao một đối tượng còn sống hoặc bị giữ lại lâu trong heap.
- Chọn công cụ runtime phù hợp để điều tra dữ liệu dùng chung và mức sử dụng bộ nhớ.

## 1. Heap nằm ở đâu trong bộ nhớ runtime?

Một JVM đang chạy có nhiều vùng dữ liệu với mục đích khác nhau. Đặc tả JVM mô tả các vùng runtime như heap, method area, runtime constant pool, program counter register, Java Virtual Machine stack của từng luồng và native method stack. Cách một JVM cụ thể tổ chức các vùng này trong bộ nhớ vật lý phụ thuộc vào implementation.

### Heap: vùng nhớ dùng chung

Heap được tạo khi JVM khởi động và là vùng nhớ chính để cấp phát đối tượng cùng mảng. Các luồng trong cùng JVM có thể truy cập heap. GC quản lý việc thu hồi bộ nhớ của những đối tượng không còn reachable từ GC root.

Một điểm quan trọng: **heap dùng chung không có nghĩa mọi luồng tự động nhìn thấy mọi đối tượng**. Một luồng chỉ truy cập được đối tượng khi nó có đường tham chiếu tới đối tượng đó, trực tiếp hoặc gián tiếp. Tham chiếu có thể được truyền qua:

- Trường static hoặc một đối tượng dùng chung.
- Trường của một đối tượng mà nhiều luồng cùng giữ tham chiếu.
- Tham số hoặc kết quả của tác vụ trong executor, queue hay future.
- Một đối tượng được truyền khi khởi chạy luồng.

### Stack: vùng thực thi riêng của từng luồng

Mỗi luồng Java có JVM stack riêng. Khi gọi phương thức, luồng tạo một stack frame chứa thông tin thực thi như biến cục bộ, operand stack và dữ liệu phục vụ lời gọi phương thức.

Ví dụ:

~~~java
void process() {
    User user = new User("An");
    // ...
}
~~~

Biến cục bộ **user** là một biến tham chiếu thuộc frame của luồng đang chạy phương thức. Đối tượng **User** được tạo thường nằm trên heap theo mô hình JVM. Nếu luồng khác nhận được cùng tham chiếu, hai luồng có thể cùng truy cập một đối tượng đó.

Do đó, cần phân biệt:

- **Nơi lưu tham chiếu:** có thể là biến cục bộ trong stack frame, trường của đối tượng trên heap, trường static hoặc một cấu trúc runtime khác.
- **Nơi lưu đối tượng:** theo mô hình Java, đối tượng và mảng được cấp phát trong heap; JIT có thể tối ưu một số cấp phát bằng escape analysis và scalar replacement, nên không phải mọi lệnh tạo object đều nhất thiết tạo một object vật lý tồn tại trên heap trong mã máy cuối cùng.

Một biến tham chiếu nằm trong stack không làm cho đối tượng mà nó trỏ tới trở thành đối tượng của stack.

### Sơ đồ khái niệm

~~~text
JVM process
|
+-- Heap (dùng chung giữa các luồng)
|   |
|   +-- User object <-------------------+
|   +-- Account object                  |
|                                       |
+-- Thread A                            |
|   +-- Stack frame                     |
|       +-- biến user ------------------+
|       +-- biến account --------------+
|                                       |
+-- Thread B                            |
    +-- Stack frame                     |
        +-- biến currentUser -----------+
~~~

Trong sơ đồ, **user** và **currentUser** là hai tham chiếu ở hai stack frame khác nhau nhưng cùng trỏ tới một đối tượng trên heap. Thay đổi trạng thái đối tượng từ một luồng có thể ảnh hưởng đến luồng còn lại. Việc luồng còn lại có quan sát được thay đổi đó đúng thời điểm hay không là câu hỏi của Java Memory Model.

## 2. Đối tượng được cấp phát và tồn tại trên heap như thế nào?

Xét đoạn mã:

~~~java
User first = new User("An");
User second = first;
~~~

Có một đối tượng **User** được tạo. Hai biến tham chiếu cùng trỏ đến đối tượng đó. Nếu thực hiện:

~~~java
second.setName("Binh");
System.out.println(first.getName());
~~~

Kết quả là **Binh**, vì hai biến cùng tham chiếu một object. Đây là **aliasing**: nhiều đường tham chiếu cùng dẫn đến một đối tượng.

Nếu hai luồng nhận lần lượt **first** và **second**, chúng vẫn đang chia sẻ cùng object. Việc đổi tên từ luồng thứ nhất sẽ thay đổi trạng thái mà luồng thứ hai truy cập. Nếu không có cơ chế đồng bộ phù hợp, việc đọc và ghi đồng thời có thể gây data race.

### Cấp phát không đồng nghĩa với chia sẻ

Một đối tượng được tạo trong một phương thức không mặc nhiên được chia sẻ giữa các luồng. Nếu tham chiếu chỉ được giữ trong luồng tạo ra đối tượng và không thoát khỏi luồng đó, đối tượng có thể được xem là thread-confined.

~~~java
void calculate() {
    List<Integer> values = new ArrayList<>();
    values.add(10);
    values.add(20);
    // Chỉ luồng hiện tại sử dụng values.
}
~~~

Ngược lại, khi tham chiếu được đưa vào một trường static, một singleton, một queue dùng chung hoặc một tác vụ chạy trên thread pool, đối tượng có thể trở thành dữ liệu chia sẻ.

### Cấu trúc heap là chi tiết của JVM implementation

Đặc tả JVM xác định hành vi quan sát được, không bắt buộc một sơ đồ thế hệ heap cụ thể. Với HotSpot và một số collector, heap có thể được tổ chức thành các vùng phục vụ cấp phát ngắn hạn và lưu giữ dài hạn. Ví dụ, cách tổ chức generational thường nói đến Eden, Survivor và Old Generation; G1 tổ chức heap thành các region. Các collector khác nhau có cách tổ chức và thuật toán khác nhau.

Trong HotSpot, luồng thường có thể cấp phát nhanh trong Thread-Local Allocation Buffer (TLAB), một vùng cấp phát nhỏ lấy từ heap. Tên gọi thread-local ở đây mô tả vùng cấp phát riêng của luồng, không có nghĩa các object đã cấp phát trong đó luôn riêng tư hoặc không thể được chia sẻ. Một object được đưa ra ngoài luồng vẫn có thể được luồng khác truy cập.

Không nên suy luận rằng object thuộc một thế hệ cụ thể chỉ dựa trên thời gian tồn tại trong mã nguồn. Việc di chuyển object, cấp phát và thu hồi phụ thuộc collector, cấu hình JVM và trạng thái runtime.

## 3. Vì sao chia sẻ object giữa các luồng có thể gây lỗi?

Khi nhiều luồng cùng truy cập trạng thái có thể thay đổi, cần xem xét ba khía cạnh riêng biệt:

1. **Atomicity (tính nguyên tử):** một thao tác có bị quan sát ở trạng thái dở dang hoặc bị xen kẽ với thao tác khác không?
2. **Visibility (tính nhìn thấy):** thay đổi của một luồng có được luồng khác quan sát đúng theo quan hệ bộ nhớ đã quy định không?
3. **Ordering (thứ tự):** JVM, JIT và CPU có được phép sắp xếp lại các thao tác mà không làm thay đổi hành vi đơn luồng hay không?

### Data race với bộ đếm

~~~java
class Counter {
    private int value = 0;

    void increment() {
        value++;
    }

    int get() {
        return value;
    }
}
~~~

Nếu hai luồng cùng gọi **increment()** trên một instance, phép **value++** không phải một thao tác nguyên tử. Về khái niệm, nó gồm đọc giá trị, tính giá trị mới rồi ghi lại. Hai luồng có thể cùng đọc **0**, cùng tính **1** và cùng ghi lại **1**. Kết quả cuối cùng là **1** dù đã có hai lần tăng.

Đây là lost update. Việc trường **value** là một biến **int** không làm cho toàn bộ phép tăng trở thành nguyên tử.

Một **data race** xảy ra khi hai luồng truy cập cùng một biến, ít nhất một truy cập là ghi, và các truy cập xung đột không được sắp thứ tự bằng quan hệ happens-before. Data race có thể gây kết quả không ổn định, lỗi logic hoặc trạng thái mà lập trình viên không dự đoán được.

### Visibility: luồng khác có nhìn thấy thay đổi không?

~~~java
class Worker {
    private boolean running = true;

    void stop() {
        running = false;
    }

    void work() {
        while (running) {
            // Làm việc.
        }
    }
}
~~~

Nếu một luồng chạy **work()** và luồng khác gọi **stop()**, mã trên không có cơ chế thiết lập quan hệ happens-before giữa thao tác ghi **running = false** và thao tác đọc trong vòng lặp. Luồng làm việc không được bảo đảm sẽ quan sát thay đổi theo cách chương trình mong đợi.

JIT có thể tối ưu việc đọc biến khi không có đồng bộ phù hợp. Không nên dựa vào việc một luồng tình cờ nhìn thấy thay đổi trong một lần chạy để kết luận mã là an toàn.

## 4. Java Memory Model và quan hệ happens-before

Java Memory Model (JMM) định nghĩa những quy tắc về thứ tự và khả năng nhìn thấy dữ liệu giữa các luồng. JMM cho phép JVM và phần cứng tối ưu hiệu năng, đồng thời xác định những bảo đảm mà chương trình đa luồng có thể dựa vào.

**Happens-before** là quan hệ thứ tự bộ nhớ. Nếu thao tác A happens-before thao tác B, các hiệu ứng bộ nhớ của A được bảo đảm nhìn thấy bởi B theo quy tắc JMM.

Một số quan hệ thường gặp:

| Quan hệ | Bảo đảm |
|---|---|
| Program order | Trong một luồng, thao tác đứng trước theo thứ tự chương trình happens-before thao tác đứng sau. |
| Monitor unlock → lock | Thao tác mở khóa một monitor happens-before lần khóa tiếp theo trên cùng monitor. |
| Volatile write → volatile read | Ghi vào một biến volatile happens-before lần đọc tiếp theo của cùng biến đó theo thứ tự đồng bộ. |
| Thread start | Lệnh gọi **Thread.start()** happens-before mọi thao tác trong luồng mới được khởi chạy. |
| Thread join | Mọi thao tác của một luồng happens-before luồng khác phát hiện luồng đó đã kết thúc thông qua **join()**. |
| Transitivity | Nếu A happens-before B và B happens-before C thì A happens-before C. |

Các lớp tiện ích đồng thời trong **java.util.concurrent** cũng định nghĩa các bảo đảm memory consistency. Ví dụ, hành động trước khi submit một tác vụ vào executor happens-before việc thực thi tác vụ đó; hành động trong tác vụ happens-before kết quả được lấy thành công qua **Future.get()**.

### Visibility khác atomicity

Một biến volatile giúp các luồng phối hợp thông qua một biến trạng thái và tạo quan hệ visibility/order phù hợp. Nhưng volatile không biến một chuỗi thao tác đọc-sửa-ghi thành một thao tác nguyên tử.

~~~java
class Counter {
    private volatile int value = 0;

    void increment() {
        value++; // Vẫn không nguyên tử.
    }
}
~~~

Đoạn mã trên vẫn có thể mất lần tăng. Nếu cần tăng bộ đếm an toàn giữa nhiều luồng, dùng **AtomicInteger**, khóa hoặc một cơ chế tương đương.

## 5. Các cách chia sẻ dữ liệu an toàn

Không có một cơ chế duy nhất phù hợp cho mọi trường hợp. Hãy chọn cách thể hiện rõ quyền sở hữu và quy tắc cập nhật của dữ liệu.

### 5.1. Ưu tiên object bất biến

Object bất biến không cho phép thay đổi trạng thái quan sát được sau khi khởi tạo. Nhiều luồng có thể đọc cùng object mà không phải phối hợp khóa cho từng lần đọc.

~~~java
import java.util.List;

public final class UserProfile {
    private final String name;
    private final List<String> roles;

    public UserProfile(String name, List<String> roles) {
        this.name = name;
        this.roles = List.copyOf(roles);
    }

    public String name() {
        return name;
    }

    public List<String> roles() {
        return roles;
    }
}
~~~

**final** giúp bảo đảm ngữ nghĩa của final field khi constructor hoàn tất đúng cách và **this** không thoát ra ngoài trước khi khởi tạo xong. **List.copyOf** tạo một danh sách không thể sửa đổi thông qua tham chiếu trả về, tránh việc bên gọi sửa danh sách đầu vào sau khi tạo profile.

Tuy nhiên, đây chỉ là bất biến ở mức nông nếu phần tử bên trong danh sách vẫn mutable. Muốn object bất biến sâu, các object được tham chiếu cũng phải bất biến hoặc được bảo vệ bằng cách sao chép và đóng gói phù hợp.

### 5.2. Dùng synchronized để bảo vệ trạng thái và invariant

~~~java
class SafeCounter {
    private int value;

    public synchronized void increment() {
        value++;
    }

    public synchronized int get() {
        return value;
    }
}
~~~

Mọi thao tác đọc và ghi **value** đều dùng cùng monitor của instance. Một luồng chỉ có thể thực thi một trong các phương thức synchronized trên instance đó tại một thời điểm. Việc unlock monitor cũng tạo quan hệ happens-before với lần lock tiếp theo trên cùng monitor, giúp bảo đảm visibility.

Nếu dùng synchronized trên các khối mã, phải bảo vệ tất cả thao tác liên quan đến cùng trạng thái bằng cùng một khóa:

~~~java
class Account {
    private final Object lock = new Object();
    private long balance;

    void deposit(long amount) {
        if (amount < 0) {
            throw new IllegalArgumentException("amount must be non-negative");
        }

        synchronized (lock) {
            balance += amount;
        }
    }

    long balance() {
        synchronized (lock) {
            return balance;
        }
    }
}
~~~

Khóa nên được đóng gói và có phạm vi nhất quán. Không khóa trên object có thể bị mã bên ngoài giữ hoặc thay thế ngoài ý muốn. Khi một invariant liên quan đến nhiều trường, hãy bảo vệ cả nhóm thao tác bằng cùng một cơ chế; khóa riêng từng trường có thể vẫn để lộ trạng thái trung gian không hợp lệ.

### 5.3. Dùng volatile cho trạng thái đơn giản

~~~java
class Worker {
    private volatile boolean running = true;

    void stop() {
        running = false;
    }

    void work() {
        while (running) {
            doOneUnitOfWork();
        }
    }

    private void doOneUnitOfWork() {
        // Xử lý một đơn vị công việc.
    }
}
~~~

Khi một luồng ghi **false** vào **running**, luồng khác đọc biến volatile này sẽ nhận được bảo đảm visibility theo JMM. Mẫu này phù hợp với cờ dừng hoặc trạng thái đơn giản khi mỗi lần cập nhật không phụ thuộc vào thao tác đọc-sửa-ghi nhiều bước.

Không dùng volatile thay cho khóa khi cần bảo vệ một invariant phức tạp hoặc cập nhật nhiều biến như một giao dịch nguyên tử.

### 5.4. Dùng atomic cho thao tác nguyên tử trên một giá trị

~~~java
import java.util.concurrent.atomic.AtomicInteger;

class AtomicCounter {
    private final AtomicInteger value = new AtomicInteger();

    void increment() {
        value.incrementAndGet();
    }

    int get() {
        return value.get();
    }
}
~~~

Các lớp như **AtomicInteger**, **AtomicLong** và **AtomicReference** cung cấp thao tác nguyên tử dựa trên cơ chế đồng bộ phù hợp của runtime, thường tận dụng compare-and-set (CAS). Chúng hữu ích cho bộ đếm, trạng thái đơn giản và tham chiếu được cập nhật đồng thời.

Atomic trên một biến không tự động bảo vệ một invariant trải rộng qua nhiều biến hoặc nhiều object. Khi cần cập nhật một nhóm trạng thái nhất quán, hãy cân nhắc khóa hoặc thiết kế lại dữ liệu.

### 5.5. Dùng cấu trúc dữ liệu đồng thời

Nếu nhiều luồng cùng truy cập một collection, các collection thông thường như **ArrayList** và **HashMap** không tự trở nên thread-safe chỉ vì chúng nằm trên heap.

Có thể dùng cấu trúc trong **java.util.concurrent** khi phù hợp:

~~~java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

class UserCache {
    private final ConcurrentMap<String, UserProfile> profiles =
            new ConcurrentHashMap<>();

    void put(UserProfile profile) {
        profiles.put(profile.name(), profile);
    }

    UserProfile get(String name) {
        return profiles.get(name);
    }
}
~~~

**ConcurrentHashMap** hỗ trợ truy cập đồng thời với các bảo đảm được định nghĩa cho các thao tác của nó. Tuy vậy, nếu giá trị trong map là object mutable, việc lấy giá trị an toàn không có nghĩa các lần thay đổi bên trong object đó cũng an toàn. Cần bảo vệ trạng thái mutable của value bằng thiết kế riêng.

### 5.6. Thread confinement và truyền bản sao

Một cách đơn giản để tránh tranh chấp là không chia sẻ trạng thái mutable. Mỗi luồng sở hữu dữ liệu của riêng nó, hoặc mỗi tác vụ nhận một bản sao độc lập.

~~~java
void processRequest(Request input) {
    Request localCopy = input.copy();
    // Tác vụ hiện tại sở hữu và thay đổi localCopy.
}
~~~

Bản sao phải thực sự tách khỏi các object mutable được chia sẻ. Một shallow copy chỉ sao chép tham chiếu tới object con; hai bản sao vẫn có thể cùng trỏ tới dữ liệu mutable bên trong.

Thread confinement phù hợp với biến cục bộ, object chỉ dùng trong một tác vụ, hoặc mô hình actor nơi mỗi đơn vị xử lý sở hữu trạng thái riêng và nhận thông điệp.

### 5.7. ThreadLocal cho trạng thái gắn với luồng

**ThreadLocal** cho mỗi luồng một giá trị độc lập:

~~~java
private static final ThreadLocal<String> REQUEST_ID = new ThreadLocal<>();

void handle(String requestId) {
    REQUEST_ID.set(requestId);
    try {
        process();
    } finally {
        REQUEST_ID.remove();
    }
}
~~~

Mẫu này có thể hữu ích cho context gắn với luồng, nhưng cần đặc biệt chú ý khi dùng thread pool. Luồng trong pool thường được tái sử dụng cho nhiều tác vụ; nếu không gọi **remove()** khi hoàn tất, dữ liệu của tác vụ trước có thể còn được giữ và bị đọc nhầm ở tác vụ sau. ThreadLocal cũng có thể góp phần giữ object lâu trong heap nếu vòng đời giá trị không được quản lý.

## 6. Safe publication: làm thế nào để luồng khác nhận object đúng cách?

Một object có thể được khởi tạo đầy đủ trong một luồng nhưng vẫn cần được **publish** qua một cơ chế có bảo đảm bộ nhớ để luồng khác sử dụng đúng theo JMM.

Ví dụ, một tham chiếu được ghi vào trường shared thông thường rồi được luồng khác đọc mà không có đồng bộ có thể tạo data race. Luồng đọc không có bảo đảm rằng nó quan sát trạng thái khởi tạo theo cách mong đợi.

Một số cách publish an toàn:

- Ghi và đọc tham chiếu qua cùng một trường volatile.
- Ghi trong synchronized và đọc sau khi lock cùng monitor.
- Đưa object vào một cấu trúc đồng thời có bảo đảm memory consistency phù hợp.
- Khởi tạo object trong static initializer.
- Khởi tạo object trước khi gọi **Thread.start()** và để luồng mới truy cập sau khi được khởi chạy.
- Dùng object bất biến với final field đúng cách; vẫn cần thiết kế đường truyền tham chiếu hợp lý cho toàn bộ trạng thái.

Ví dụ với volatile reference:

~~~java
final class Config {
    final int timeoutMillis;
    final String endpoint;

    Config(int timeoutMillis, String endpoint) {
        this.timeoutMillis = timeoutMillis;
        this.endpoint = endpoint;
    }
}

class ConfigHolder {
    private volatile Config current;

    void install(Config config) {
        current = config;
    }

    Config current() {
        return current;
    }
}
~~~

Luồng cài đặt tạo **Config** rồi ghi tham chiếu vào trường volatile. Luồng đọc lấy tham chiếu qua cùng trường volatile. Quan hệ volatile write-read bảo đảm các thao tác khởi tạo trước lần ghi được nhìn thấy bởi luồng đọc theo JMM.

Tránh để **this** thoát khỏi constructor. Ví dụ, đăng ký listener dùng **this**, khởi chạy thread truyền **this**, hoặc ghi **this** vào trường static trước khi constructor hoàn tất có thể khiến luồng khác quan sát object chưa được khởi tạo xong.

## 7. Heap và Garbage Collector khi object được chia sẻ

GC thu hồi object dựa trên khả năng reachability, không dựa đơn giản vào việc một luồng đã kết thúc hay một biến cục bộ đã ra khỏi phạm vi nguồn.

### Reachability và GC roots

Một object còn reachable nếu có đường tham chiếu từ một GC root tới object đó. Các loại root thường gặp gồm:

- Tham chiếu đang được sử dụng trong stack của luồng.
- Trường static và các tham chiếu được giữ bởi class đang được nạp.
- Tham chiếu từ JNI hoặc vùng native mà JVM phải xem xét.
- Một số tham chiếu runtime khác như monitor hoặc cấu trúc nội bộ của JVM.

Nếu hai luồng cùng giữ tham chiếu tới một object, object đó vẫn reachable khi ít nhất một đường tham chiếu từ GC root còn tồn tại. Khi một luồng kết thúc, object không nhất thiết được thu hồi vì luồng khác, cache hoặc trường static có thể vẫn giữ nó.

### Chia sẻ object không làm object sống mãi

Một object được chia sẻ có thể được thu hồi khi không còn đường tham chiếu reachable nào từ GC roots. Việc chia sẻ chỉ làm tăng số đường tham chiếu có thể giữ object sống; nó không tự động ngăn GC.

Ngược lại, một object không còn hữu ích về mặt nghiệp vụ vẫn có thể sống vì bị giữ trong:

- Cache không có giới hạn hoặc không có chính sách eviction.
- Collection static tích lũy dữ liệu theo thời gian.
- Listener hoặc callback đã đăng ký nhưng không hủy đăng ký.
- Task queue giữ các tác vụ cũ hoặc payload lớn.
- ThreadLocal trên thread pool không được dọn.
- ClassLoader hoặc cấu trúc plugin bị giữ tham chiếu ngoài dự kiến.

Đây là những nguyên nhân phổ biến của memory leak ở cấp ứng dụng: object vẫn reachable nên GC không thể thu hồi, dù chương trình không còn cần object đó.

### Shallow size và retained heap

- **Shallow size** là lượng bộ nhớ trực tiếp chiếm bởi một object, không tính các object mà nó tham chiếu.
- **Retained heap** là lượng bộ nhớ có thể được giải phóng nếu object hoặc tập object đang xét không còn được giữ lại, theo phân tích dominator và đường tham chiếu trong heap graph.

Một object nhỏ như cache root có thể giữ hàng triệu object con. Vì vậy, chỉ nhìn shallow size hoặc class histogram có thể không đủ để tìm nơi giữ bộ nhớ. Cần xem đường dẫn tới GC roots và dominator tree trong heap dump.

### GC không giải quyết race condition

GC đảm bảo quản lý vòng đời bộ nhớ theo reachability. GC không tự khóa object, không biến collection thành thread-safe và không bảo đảm visibility cho các trường mutable. Một object có thể được GC quản lý hoàn toàn đúng nhưng ứng dụng vẫn gặp lost update, stale read hoặc invariant bị phá vỡ.

## 8. Điều tra dữ liệu dùng chung bằng công cụ runtime

Khi điều tra lỗi, hãy bắt đầu từ triệu chứng và chọn dữ liệu quan sát phù hợp. Một heap dump trả lời câu hỏi về object đang được giữ trong bộ nhớ; thread dump cho thấy luồng đang chạy hoặc chờ ở đâu; GC log thể hiện hoạt động thu hồi; JFR giúp liên kết cấp phát, GC, khóa và hoạt động luồng theo thời gian.

Các lệnh dưới đây dùng **jcmd**, **jstack** và **jfr** từ JDK. Thay **<pid>** bằng process ID của JVM cần điều tra.

### 8.1. Xem thông tin heap và class histogram

~~~bash
jcmd <pid> GC.heap_info
jcmd <pid> GC.class_histogram
~~~

**GC.heap_info** cung cấp thông tin tổng quan về heap theo collector đang chạy. **GC.class_histogram** thống kê số lượng instance và dung lượng theo class. Histogram giúp xác định nhóm class đang chiếm nhiều object hoặc dung lượng, nhưng một class có nhiều instance chưa đủ chứng minh có memory leak.

### 8.2. Tạo và phân tích heap dump

~~~bash
jcmd <pid> GC.heap_dump /tmp/runtime-heap.hprof
~~~

Mở heap dump bằng công cụ phân tích như Eclipse MAT hoặc công cụ tương đương. Tập trung vào:

1. Tổng dung lượng và nhóm class có retained heap lớn.
2. Dominator tree để tìm object đang giữ nhiều object con.
3. Path to GC Roots để tìm tham chiếu nào đang giữ object sống.
4. Các collection, cache, listener, ThreadLocal hoặc queue có kích thước bất thường.
5. So sánh nhiều heap dump ở các thời điểm khác nhau nếu cần xác nhận xu hướng tăng.

Heap dump có thể làm ứng dụng tạm dừng và tạo file lớn; cần tính đến dung lượng đĩa và cách bảo vệ dữ liệu trong dump. Object trong heap có thể chứa thông tin nhạy cảm của ứng dụng.

### 8.3. Lấy thread dump để xem luồng truy cập dữ liệu

~~~bash
jcmd <pid> Thread.print
~~~

Hoặc dùng:

~~~bash
jstack <pid>
~~~

Thread dump giúp nhận diện:

- Luồng đang chạy phương thức nào.
- Luồng đang **BLOCKED**, **WAITING** hoặc **TIMED_WAITING**.
- Monitor nào đang được giữ hoặc chờ.
- Nhiều luồng có đang tranh chấp cùng khóa hay không.
- Stack trace có lặp lại ở một điểm nghẽn hay không.

Thread dump không hiển thị đầy đủ mọi quan hệ tham chiếu trong heap. Khi cần biết object nào đang giữ một object khác, hãy kết hợp với heap dump.

### 8.4. Thu thập Java Flight Recorder

Có thể ghi một phiên JFR ngắn bằng **jcmd**:

~~~bash
jcmd <pid> JFR.start name=runtime-check settings=profile duration=60s filename=/tmp/runtime-check.jfr
~~~

Sau khi ghi xong, xem tổng quan và các sự kiện:

~~~bash
jfr summary /tmp/runtime-check.jfr
jfr print --events jdk.ObjectAllocationInNewTLAB,jdk.ObjectAllocationOutsideTLAB,jdk.JavaMonitorEnter /tmp/runtime-check.jfr
~~~

JFR có thể cung cấp dữ liệu về cấp phát object, GC, thời gian dừng, contention trên monitor và hoạt động luồng. Tùy phiên bản JDK, cấu hình recording và sự kiện được bật, tên hoặc dữ liệu sự kiện có thể khác nhau. Hãy xem **jfr summary** và cấu hình recording thực tế trước khi kết luận.

### 8.5. Đọc GC log

Trên JDK 9 trở lên, có thể bật unified logging:

~~~bash
-Xlog:gc*,safepoint:file=gc.log:time,uptime,level,tags
~~~

Khi phân tích, chú ý:

- Heap sau GC có giảm đáng kể hay tiếp tục tăng qua nhiều chu kỳ?
- Tần suất và thời gian pause có tăng không?
- Có dấu hiệu allocation rate cao hoặc promotion bất thường không?
- Một đợt tăng bộ nhớ có trùng với thời điểm tải tăng hoặc một loại tác vụ cụ thể không?
- Sau full GC, lượng heap còn sử dụng có xu hướng tăng dần không?

Heap sau GC vẫn cao có thể là dấu hiệu nhiều object đang được giữ lại, nhưng chưa đủ để kết luận memory leak. Cần kết hợp heap dump, class histogram, JFR và hiểu biết về tải ứng dụng.

### 8.6. Quy trình điều tra thực tế

Giả sử một dịch vụ Java tăng bộ nhớ liên tục sau mỗi lần xử lý request:

1. Xác định xu hướng bằng metric heap used, thời gian GC và số request.
2. Đọc GC log để xem heap sau các chu kỳ thu hồi có tăng dần không.
3. Dùng class histogram để tìm class có số lượng instance hoặc dung lượng tăng bất thường.
4. Lấy heap dump và lần theo Path to GC Roots của object đại diện.
5. Kiểm tra thread dump nếu nghi ngờ nhiều luồng đang giữ khóa hoặc cùng cập nhật một cấu trúc chia sẻ.
6. Dùng JFR để xác định thời điểm cấp phát, nơi cấp phát và contention liên quan.
7. Đối chiếu với vòng đời cache, listener, task, request context hoặc ThreadLocal trong mã ứng dụng.

Một kết luận tốt cần chỉ ra được object nào tăng, ai đang giữ tham chiếu tới nó, vì sao tham chiếu còn tồn tại và thay đổi thiết kế nào sẽ kết thúc vòng đời đó.

## 9. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Biến nằm trong stack nên object cũng nằm trong stack. | Stack có thể chứa tham chiếu; object được quản lý theo mô hình heap. |
| Heap dùng chung nghĩa là mọi luồng tự động truy cập mọi object. | Luồng cần có đường tham chiếu tới object. |
| **int++** là một thao tác nguyên tử. | Phép tăng là thao tác đọc-sửa-ghi; cần atomic hoặc đồng bộ khi chia sẻ. |
| Dùng volatile là mọi thao tác trên object đều thread-safe. | Volatile áp dụng cho lần đọc/ghi biến volatile và các bảo đảm ordering liên quan; nó không bảo vệ invariant tùy ý. |
| Object được chia sẻ sẽ không bao giờ được GC. | Object được thu hồi khi không còn reachable từ GC roots. |
| GC dọn được lỗi race condition. | GC quản lý bộ nhớ; JMM và cơ chế đồng bộ mới quyết định hành vi chia sẻ dữ liệu. |
| Dùng ConcurrentHashMap là mọi object value đều thread-safe. | Map bảo vệ các thao tác của map; trạng thái mutable bên trong value cần cơ chế riêng. |
| ThreadLocal không thể gây memory leak. | Thread pool tái sử dụng luồng; giá trị ThreadLocal không dọn có thể bị giữ lâu. |
| Histogram có nhiều instance chứng minh có leak. | Cần xem xu hướng theo thời gian và đường tham chiếu giữ object. |

## 10. Bài tập tự kiểm tra

### Bài 1: Hai tham chiếu, một object

~~~java
User a = new User("Lan");
User b = a;
b.setName("Mai");
~~~

**Câu hỏi:** **a.getName()** trả về gì? Vì sao?

**Gợi ý:** Vẽ object graph và xác định số object được tạo. Hai biến tham chiếu có cùng trỏ tới một object không?

### Bài 2: Bộ đếm dùng chung

Một instance **Counter** được truyền cho hai luồng. Mỗi luồng gọi **increment()** một triệu lần. Trường đếm là **int** và phương thức không đồng bộ.

**Câu hỏi:** Có thể kỳ vọng kết quả luôn là hai triệu không? Hãy giải thích vai trò của atomicity và đề xuất hai cách sửa.

**Gợi ý:** So sánh **synchronized** với **AtomicInteger**. Giải thích vì sao chỉ đổi **int** thành **volatile int** vẫn chưa đủ.

### Bài 3: Publish cấu hình

Một luồng tạo **Config** rồi gán vào trường static thông thường. Luồng khác đọc trường đó trong khi ứng dụng đang chạy.

**Câu hỏi:** Những bảo đảm nào còn thiếu? Hãy sửa bằng volatile reference hoặc synchronized và chỉ ra quan hệ happens-before.

### Bài 4: Object không được thu hồi

Một ứng dụng xử lý request bằng thread pool. Mỗi request đặt một object lớn vào ThreadLocal nhưng không gọi **remove()**.

**Câu hỏi:** Vì sao object có thể còn reachable sau khi request kết thúc? Hãy mô tả đường tham chiếu có thể giữ object và cách dọn đúng vòng đời.

### Bài 5: Đọc dấu hiệu runtime

Sau nhiều chu kỳ GC, heap used sau GC tăng dần. Histogram cho thấy số lượng **SessionContext** tăng. Heap dump cho thấy một collection static giữ các context này.

**Câu hỏi:** Đâu là bằng chứng về nguyên nhân giữ object? Cần kiểm tra chính sách xóa session hoặc giới hạn collection nào trước khi sửa?

## 11. Ghi nhớ khi thiết kế dữ liệu dùng chung

Khi một object có thể được nhiều luồng truy cập, hãy trả lời rõ bốn câu hỏi:

1. Luồng nào sở hữu object và những luồng nào được phép truy cập?
2. Object có mutable không? Nếu có, cơ chế nào bảo vệ từng thao tác và invariant?
3. Tham chiếu được publish bằng quan hệ happens-before nào?
4. Điều kiện nào kết thúc vòng đời object để GC có thể thu hồi?

Ưu tiên dữ liệu bất biến hoặc thread confinement khi mô hình nghiệp vụ cho phép. Khi cần chia sẻ trạng thái mutable, chọn khóa, volatile, atomic hoặc concurrent collection dựa trên loại thao tác cần bảo vệ. Khi runtime có dấu hiệu tăng bộ nhớ hoặc tranh chấp, kết hợp GC log, heap dump, thread dump và JFR để xác định object, đường tham chiếu và luồng đang tác động tới nó.
