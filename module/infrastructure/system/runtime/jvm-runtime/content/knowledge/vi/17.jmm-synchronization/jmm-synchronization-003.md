# Data race, sắp xếp lại và giới hạn của thử nghiệm chạy nhiều lần

Một chương trình Java có thể chạy đúng trong hàng nghìn lần thử nhưng vẫn chứa lỗi concurrency. Nguyên nhân là một lần chạy chỉ quan sát được một lịch thực thi cụ thể; trong khi Java Memory Model (JMM) cho phép nhiều cách sắp xếp và quan sát thao tác khác nhau nếu chương trình không tạo đủ quan hệ đồng bộ. Một kết quả không xuất hiện trong thử nghiệm không chứng minh rằng kết quả đó bị JMM cấm.

Ba khái niệm cần hiểu cùng nhau là **data race**, **reordering** và **happens-before**. Data race xuất hiện khi các truy cập xung đột tới cùng một biến không được sắp thứ tự bởi happens-before. Reordering là cách compiler, JIT hoặc CPU thay đổi thứ tự thực hiện nội bộ trong giới hạn JMM cho phép. Happens-before là quan hệ mà chương trình dùng để công bố dữ liệu và ràng buộc thứ tự quan sát giữa các thread.

Bài học thuộc chương **JMM và đồng bộ** của module RUNTIME_JVM_RUNTIME. Nội dung tập trung vào cách nhận diện data race, hiểu những kết quả hợp lệ theo JMM, chọn cơ chế đồng bộ và đánh giá đúng giới hạn của stress test.

## 1. Data race là gì?

Theo JMM, hai thao tác truy cập cùng một biến là xung đột nếu ít nhất một thao tác là ghi. Một **data race** tồn tại khi có hai thao tác xung đột không được sắp thứ tự bởi quan hệ happens-before.

Biến ở đây có thể là:

- Một instance field của object.
- Một static field.
- Một phần tử của array.
- Một biến được truy cập thông qua nhiều object reference nhưng thực tế là cùng một vị trí lưu trữ.

Ví dụ:

    class Counter {
        int value;
    }

    Counter counter = new Counter();

    // Thread A
    counter.value = 10;

    // Thread B
    int current = counter.value;

Nếu hai thread có thể thực hiện hai thao tác này mà không có happens-before và không dùng cơ chế đồng bộ phù hợp, thao tác ghi và đọc xung đột tạo data race. Thread B không có bảo đảm sẽ quan sát giá trị 10 chỉ vì Thread A đã thực hiện phép gán trước đó theo thời gian thực mà người quan sát nhìn thấy.

Data race là khái niệm của memory model. Nó không đòi hỏi hai thao tác phải chạy đúng cùng một thời điểm trên hai lõi CPU. Điều quan trọng là không có quan hệ happens-before sắp thứ tự các truy cập xung đột.

### 1.1 Data race khác race condition

Hai thuật ngữ có liên quan nhưng không đồng nghĩa:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Data race | Các truy cập xung đột tới cùng biến không được happens-before sắp thứ tự. | Một thread ghi field thường, thread khác đọc field đó mà không đồng bộ. |
| Race condition | Kết quả nghiệp vụ phụ thuộc vào thứ tự hoặc thời điểm các thao tác đồng thời. | Hai request cùng kiểm tra số lượng còn lại rồi cùng trừ tồn kho. |

Một chương trình có thể tránh data race nhưng vẫn có race condition ở mức nghiệp vụ. Ví dụ, từng thao tác trên ConcurrentHashMap đều thread-safe, nhưng chuỗi thao tác containsKey rồi put vẫn có thể không nguyên tử nếu hai thread cùng thực hiện. Ngược lại, một data race có thể làm kết quả không xác định theo kỳ vọng của lập trình viên ngay cả khi chưa nhìn thấy lỗi nghiệp vụ trong thử nghiệm.

### 1.2 Không phải mọi chia sẻ đều tạo data race

Nhiều thread cùng đọc một trạng thái bất biến sau khi được công bố an toàn không tạo data race vì không có thao tác ghi cạnh tranh. Chia sẻ dữ liệu có thể an toàn nếu:

- Object immutable và được công bố an toàn.
- Các truy cập mutable được bảo vệ bởi cùng monitor.
- Các field thích hợp được khai báo volatile.
- Dữ liệu được quản lý bằng atomic hoặc concurrent utilities có hợp đồng memory consistency.
- Quyền sở hữu được phân chia để mỗi mutable state chỉ do một thread truy cập.

Mục tiêu không phải tránh mọi chia sẻ dữ liệu, mà là làm rõ ai được đọc/ghi, khi nào dữ liệu được công bố và cơ chế nào sắp thứ tự các thao tác.

## 2. JMM, program order và happens-before

JMM quy định những giá trị mà một lần đọc có thể quan sát trong chương trình nhiều thread. JVM có thể tối ưu, nhưng kết quả phải phù hợp với các quy tắc của memory model.

### 2.1 Program order

Trong một thread, các thao tác được thực hiện theo ngữ nghĩa của chương trình tuần tự. JMM gọi quan hệ thứ tự trong một thread là program order. Compiler có thể thay đổi thứ tự lệnh máy nếu việc đó không làm thay đổi hành vi mà thread đó có thể quan sát theo ngữ nghĩa Java và không vi phạm các ràng buộc liên thread của JMM.

Ví dụ:

    int first = 1;
    int second = 2;
    int total = first + second;

Compiler có thể giữ giá trị trong register, gộp phép tính hoặc thay đổi thứ tự lệnh máy, miễn là kết quả quan sát được của thread vẫn tương đương với chương trình Java hợp lệ.

### 2.2 Happens-before

Happens-before là quan hệ thứ tự bộ nhớ. Nếu thao tác A happens-before thao tác B, các hiệu ứng của A được bảo đảm có thể quan sát tại B theo các quy tắc JMM.

Quan hệ này được hình thành từ:

1. **Program order:** mỗi thao tác trong một thread happens-before các thao tác đứng sau nó trong cùng thread.
2. **Synchronizes-with:** một số thao tác đồng bộ tạo cạnh giữa các thread.
3. **Transitivity:** nếu A happens-before B và B happens-before C thì A happens-before C.

Một số quan hệ synchronizes-with quan trọng:

| Cơ chế | Quan hệ |
|---|---|
| Volatile | Ghi vào một volatile field synchronizes-with các lần đọc tiếp theo của cùng field theo synchronization order. |
| Monitor | Unlock một monitor synchronizes-with lần lock tiếp theo trên cùng monitor. |
| Thread start | Các thao tác trước khi gọi Thread.start() happens-before các thao tác trong thread mới. |
| Thread termination | Các thao tác trong thread happens-before thread khác phát hiện thread đó đã kết thúc, ví dụ join() trả về. |
| Class initialization | Hoàn tất initialization của class được đồng bộ với các lần sử dụng class tiếp theo theo quy tắc Java. |
| Concurrent utilities | Các API như BlockingQueue, ExecutorService, Future và concurrent collections định nghĩa memory consistency effects riêng. |

Happens-before không phải đồng hồ thời gian. Hai thao tác có thể xảy ra trước/sau theo thời gian thực nhưng vẫn không có happens-before nếu chương trình không tạo cạnh đồng bộ phù hợp.

### 2.3 Default initialization là bảo đảm riêng

JMM quy định default initialization của object xảy ra trước hành động đầu tiên của mọi thread. Vì vậy, field và array component có giá trị mặc định theo kiểu, không phải dữ liệu ngẫu nhiên chưa được khởi tạo.

Điều đó không tự động công bố các giá trị mà constructor hoặc một thread ghi sau đó. Muốn thread khác quan sát những giá trị nghiệp vụ này, cần safe publication thông qua happens-before.

## 3. Reordering: vì sao thứ tự quan sát có thể khác source code?

### 3.1 Reordering không nhất thiết là CPU đổi chỗ hai lệnh

Reordering là cách gọi chung cho những tối ưu có thể làm thứ tự quan sát giữa các thread khác với cách đọc tuần tự từng dòng source code. Nó có thể đến từ:

- Compiler tối ưu biểu thức, loại bỏ load/store dư thừa hoặc giữ giá trị trong register.
- JIT biên dịch dựa trên giả định và profiling, sau đó thay đổi cách truy cập bộ nhớ.
- CPU thực thi lệnh theo thứ tự nội bộ khác với thứ tự chương trình, dùng store buffer hoặc cache coherence protocol.
- Hệ thống bộ nhớ và kiến trúc phần cứng cung cấp các mức ordering khác nhau.

Không cần chứng minh một CPU cụ thể đã thực hiện thao tác đổi chỗ nào. Điều cần hỏi là: kết quả quan sát đó có được JMM cho phép khi chương trình thiếu happens-before hay không?

### 3.2 JMM bảo vệ chương trình đúng cách, không cấm mọi tối ưu

Khi chương trình được đồng bộ đúng, JMM đặt ra các ràng buộc để các thao tác quan trọng được quan sát theo thứ tự cần thiết. Khi có data race, nhiều kết quả khác với trực giác tuần tự có thể trở thành hợp lệ.

Điều này không có nghĩa JVM được phép tùy tiện trả về mọi giá trị tưởng tượng. Kết quả vẫn phải tuân thủ quy tắc đọc/ghi, program order, synchronization order, causality và các ràng buộc khác của JMM. Tuy nhiên, nếu code có data race, không thể dựa vào một thứ tự cụ thể mà chương trình không thiết lập.

### 3.3 Compiler có thể giữ giá trị trong register

Ví dụ:

    class StopFlag {
        boolean done;

        void run() {
            while (!done) {
                // chờ thread khác đặt done = true
            }
        }
    }

    StopFlag flag = new StopFlag();

    // Thread reader
    flag.run();

    // Thread writer
    flag.done = true;

Field done không volatile và không được bảo vệ bằng monitor. Reader có data race với writer. JIT có thể tối ưu vòng lặp dựa trên giả định rằng không có ghi đồng bộ nào làm thay đổi giá trị mà thread đang đọc; chương trình có thể tiếp tục lặp ngay cả khi writer đã gán true.

Khai báo volatile:

    class StopFlag {
        volatile boolean done;

        void run() {
            while (!done) {
                Thread.onSpinWait();
            }
        }
    }

Volatile khiến các lần đọc thực sự tham gia vào quy tắc đồng bộ của JMM. Khi reader quan sát volatile write đặt done thành true, nó có thể thoát vòng lặp theo đúng hợp đồng.

## 4. Litmus test: message passing

Litmus test là một ví dụ nhỏ được thiết kế để hỏi liệu một kết quả quan sát cụ thể có được memory model cho phép hay không. Nó hữu ích để hiểu JMM, nhưng một test thủ công chạy nhiều lần không phải bằng chứng đầy đủ về mọi hành vi có thể.

### 4.1 Phiên bản không đồng bộ

    class Message {
        int data = 0;
        boolean ready = false;
    }

    Message message = new Message();

    // Writer thread
    message.data = 42;
    message.ready = true;

    // Reader thread
    if (message.ready) {
        System.out.println(message.data);
    }

Lập trình viên có thể mong đợi rằng nếu reader thấy ready là true thì data chắc chắn là 42. Nhưng ready và data đều là field thường. Việc đọc ready thấy true không tạo synchronizes-with edge với writer. Không có happens-before bảo đảm constructor writes hoặc data write được công bố thông qua ready.

Kết quả reader thấy ready = true nhưng data = 0 là kết quả có thể được JMM cho phép. Nguyên nhân có thể được giải thích qua visibility hoặc reordering; không cần giả định rằng source code thực sự được chạy theo đúng thứ tự dòng lệnh ở mọi tầng.

### 4.2 Sửa bằng volatile flag

    class Message {
        int data = 0;
        volatile boolean ready = false;
    }

    Message message = new Message();

    // Writer thread
    message.data = 42;
    message.ready = true; // volatile write

    // Reader thread
    if (message.ready) {  // volatile read
        System.out.println(message.data);
    }

Nếu reader đọc được giá trị true do volatile write của writer công bố, volatile write synchronizes-with volatile read tương ứng. Theo transitivity:

    writer: data = 42
        happens-before
    writer: volatile write ready = true
        synchronizes-with
    reader: volatile read ready == true
        happens-before
    reader: đọc data

Vì vậy reader quan sát được data = 42. Volatile flag công bố các thao tác xảy ra trước volatile write; nó không tự bảo vệ những mutation xảy ra sau đó.

### 4.3 Sửa bằng monitor

    class Message {
        int data;
        boolean ready;
    }

    final Object lock = new Object();
    Message message = new Message();

    // Writer
    synchronized (lock) {
        message.data = 42;
        message.ready = true;
    }

    // Reader
    synchronized (lock) {
        if (message.ready) {
            System.out.println(message.data);
        }
    }

Unlock monitor của writer happens-before lần lock tiếp theo trên cùng monitor của reader. Vì cả hai thread dùng cùng lock, reader quan sát được các ghi trước khi writer unlock.

Nếu writer và reader dùng hai object lock khác nhau, quan hệ này không được tạo ra. Việc có từ khóa synchronized ở cả hai nơi không đủ; chúng phải đồng bộ trên cùng monitor hoặc một cơ chế có hợp đồng tương đương.

## 5. Litmus test: store buffering

Một ví dụ nổi tiếng khác cho thấy hai thread có thể cùng đọc giá trị ban đầu dù mỗi thread đã ghi một biến trước khi đọc biến còn lại.

    int x = 0;
    int y = 0;
    int r1 = -1;
    int r2 = -1;

    // Thread 1
    x = 1;
    r1 = y;

    // Thread 2
    y = 1;
    r2 = x;

Với x và y là field thường, kết quả r1 = 0 và r2 = 0 được JMM cho phép. Một cách giải thích trực giác là mỗi thread có thể đọc giá trị cũ của biến do thread kia ghi, trong khi store của chính nó chưa được quan sát ở thread còn lại.

Nếu cả x và y đều là volatile:

    volatile int x = 0;
    volatile int y = 0;

    // Thread 1
    x = 1;
    r1 = y;

    // Thread 2
    y = 1;
    r2 = x;

Kết quả cả r1 = 0 và r2 = 0 không còn hợp lệ theo synchronization order của volatile. Để cả hai lần đọc thấy 0, thứ tự cần có sẽ tạo thành một chu trình mâu thuẫn với thứ tự đồng bộ tổng thể và program order.

Ví dụ này cho thấy volatile không chỉ là “đọc lại từ RAM”. Nó tham gia vào quy tắc ordering của JMM và giới hạn những kết quả mà các thread có thể quan sát.

## 6. Các cơ chế tạo happens-before

### 6.1 Volatile

Volatile phù hợp khi cần công bố trạng thái hoặc giá trị đơn lẻ mà thao tác đọc/ghi có semantics phù hợp.

    class ServiceState {
        private volatile boolean running = true;

        void stop() {
            running = false;
        }

        void work() {
            while (running) {
                doOneUnit();
            }
        }
    }

Ghi volatile có semantics release; đọc volatile có semantics acquire trong cách diễn giải thông dụng. Việc đọc cùng volatile field sau một volatile write tạo quan hệ đồng bộ theo JMM.

Volatile không làm một chuỗi thao tác trở thành nguyên tử. Ví dụ:

    volatile int count;
    count++; // không phải một thao tác atomic

Phép tăng gồm đọc, cộng và ghi. Hai thread có thể cùng đọc một giá trị rồi cùng ghi kết quả giống nhau, làm mất một lần tăng. Dùng AtomicInteger.incrementAndGet() hoặc bảo vệ bằng monitor nếu cần cập nhật nguyên tử.

### 6.2 Synchronized

Synchronized bảo vệ critical section bằng monitor:

    class SafeCounter {
        private int count;

        synchronized void increment() {
            count++;
        }

        synchronized int get() {
            return count;
        }
    }

Các lần gọi trên cùng instance dùng cùng monitor. Unlock của một lần gọi happens-before lock tiếp theo trên monitor đó. Các truy cập được bảo vệ cùng lock có thứ tự và tính nguyên tử ở cấp critical section.

Nếu truy cập cùng state bên ngoài synchronized, bảo đảm có thể bị phá vỡ. Cần một quy tắc nhất quán: mọi truy cập mutable state phải tuân thủ cùng cơ chế bảo vệ.

### 6.3 Atomic classes

Các lớp như AtomicInteger, AtomicLong và AtomicReference cung cấp thao tác nguyên tử cùng memory effects được tài liệu hóa. Chúng thường dùng compare-and-set (CAS) để cập nhật trạng thái mà không cần khóa monitor ở tầng API.

    AtomicInteger counter = new AtomicInteger();

    int next = counter.incrementAndGet();

Atomic không có nghĩa mọi chuỗi nghiệp vụ nhiều bước tự động nguyên tử. Nếu cần kiểm tra và cập nhật nhiều field cùng nhau, hãy xem xét một object state bất biến được thay qua AtomicReference, hoặc dùng lock phù hợp.

### 6.4 Thread start, join và concurrent utilities

Các thao tác trước Thread.start() happens-before thao tác trong thread mới. Các thao tác trong thread happens-before thread khác phát hiện thread đã kết thúc, ví dụ join() trả về.

Các concurrent utilities có memory consistency effects:

- Đưa object vào BlockingQueue và lấy object từ queue tạo quan hệ công bố theo hợp đồng API.
- ExecutorService bảo đảm các thao tác trước khi submit task được công bố tới task.
- Future.get() có memory consistency effect giữa computation và thread lấy kết quả.
- Concurrent collections quy định quan hệ giữa cập nhật và quan sát entry.

Không suy luận rằng một collection bất kỳ là thread-safe chỉ vì nhiều thread cùng gọi được method của nó. Cần đọc hợp đồng của API và bảo đảm toàn bộ chuỗi thao tác nghiệp vụ được phối hợp đúng.

## 7. Safe publication và object immutable

Một object được khởi tạo ở thread A rồi chia sẻ cho thread B cần được công bố qua cơ chế tạo happens-before. Các cách thường dùng:

- Ghi reference vào volatile field rồi thread khác đọc cùng field.
- Ghi và đọc reference trong các critical section dùng cùng monitor.
- Khởi tạo object trước Thread.start() và truyền reference cho thread mới.
- Đưa object vào concurrent queue hoặc collection có memory consistency contract.
- Dùng static holder/class initialization cho lazy singleton phù hợp.

Object immutable giúp giảm nhu cầu đồng bộ sau khi công bố. Các field final cần được gán trong constructor và không để this escape trước khi constructor hoàn tất để nhận initialization safety đặc biệt của final fields.

Ví dụ:

    final class Endpoint {
        final String host;
        final int port;

        Endpoint(String host, int port) {
            this.host = host;
            this.port = port;
        }
    }

Nếu object được công bố an toàn và không có mutation sau constructor, nhiều thread có thể đọc đồng thời mà không cần khóa cho từng lần đọc. Final không làm object được tham chiếu trở nên immutable nếu field đó trỏ tới một collection mutable.

## 8. Vì sao thử nghiệm chạy nhiều lần không chứng minh chương trình an toàn?

Một stress test có thể hữu ích để tìm lỗi, nhưng không thể thay thế phân tích JMM. Có nhiều lý do khiến một data race không tái hiện trong thử nghiệm.

### 8.1 Test chỉ quan sát một tập lịch thực thi

Scheduler quyết định thread nào chạy, chạy bao lâu và khi nào bị preempt. Một triệu lần chạy vẫn chỉ khám phá một tập con các lịch thực thi có thể xảy ra. Một interleaving hiếm có thể chỉ xuất hiện dưới tải, CPU count, GC timing hoặc trạng thái runtime khác.

Không có số lần lặp hữu hạn nào tự chứng minh mọi interleaving đã được kiểm tra. Nếu code thiếu happens-before, test không thể biến hành vi không được bảo đảm thành hành vi được bảo đảm.

### 8.2 Phần cứng có thể che giấu lỗi

Một kiến trúc CPU có ordering mạnh hơn kiến trúc khác có thể khiến một số chương trình data race dường như chạy ổn định. Ví dụ, code có thể ít biểu hiện lỗi trên một máy x86 nhưng bộc lộ trên ARM hoặc một nền tảng khác.

Điều này không có nghĩa JMM thay đổi theo CPU. JMM là hợp đồng Java; CPU và JVM chỉ có những cách triển khai khác nhau trong giới hạn hợp đồng đó. Code đúng phải dựa trên happens-before, không dựa vào một mức ordering tình cờ của phần cứng hiện tại.

### 8.3 JIT và trạng thái biên dịch thay đổi hành vi quan sát

Một test chạy ngắn có thể chủ yếu chạy interpreter hoặc mã biên dịch ở mức thấp. Sau warmup, JIT có thể inline, hoist load, giữ giá trị trong register hoặc tối ưu vòng lặp theo cách làm lỗi visibility dễ xuất hiện hơn.

Ngược lại, việc thêm logging, breakpoint hoặc debugger có thể làm thay đổi timing, khiến lỗi tạm thời biến mất. Tắt JIT hoặc bật một cờ debug cũng không phải cách sửa data race; nó chỉ thay đổi điều kiện thực thi.

### 8.4 Sleep, yield và println không tạo happens-before

Các cách sau không phải cơ chế công bố dữ liệu:

    Thread.sleep(10);
    Thread.yield();
    System.out.println("ready");

Sleep và yield tác động tới lịch chạy, không tạo quan hệ đồng bộ bộ nhớ giữa các thao tác nghiệp vụ. println có thể dùng lock nội bộ hoặc đồng bộ I/O trong implementation, nhưng không nên dựa vào hiệu ứng phụ đó để công bố object hay bảo vệ state.

Nếu test thêm sleep giữa writer và reader rồi thấy kết quả đúng, điều đó chỉ cho biết một lịch chạy cụ thể đã xảy ra. Nó không chứng minh reader luôn thấy dữ liệu mới.

### 8.5 Test có thể vô tình sửa lỗi

Một test harness có thể thêm synchronization ngoài ý muốn:

- Dùng CountDownLatch hoặc Barrier để điều khiển thứ tự.
- Dùng synchronized trong helper hoặc assertion.
- Đọc kết quả sau khi join tất cả worker.
- Ghi log qua một logger có lock.
- Dùng collection thread-safe trong khi production dùng field thường.

Những cơ chế này có thể tạo happens-before và làm hành vi test khác với production. Điều đó không làm test vô ích; chỉ cần hiểu test đang kiểm tra protocol nào và cơ chế đồng bộ nào được thêm vào.

## 9. Kiểm thử concurrency đúng mục tiêu

### 9.1 Unit test cho protocol đã đồng bộ

Nếu mục tiêu là kiểm tra một protocol có chủ đích, dùng latch, barrier, semaphore hoặc executor để điều khiển thứ tự một cách tường minh. Test này xác minh logic khi các bước xảy ra theo trình tự được thiết kế.

Ví dụ:

    CountDownLatch published = new CountDownLatch(1);
    AtomicReference<Config> shared = new AtomicReference<>();

    Thread writer = new Thread(() -> {
        shared.set(new Config(8080));
        published.countDown();
    });

    Thread reader = new Thread(() -> {
        try {
            published.await();
            Config config = shared.get();
            assertEquals(8080, config.port());
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
    });

Lệnh countDown/await và AtomicReference có hợp đồng đồng bộ. Test kiểm tra đường công bố an toàn, không phải chứng minh một field thường không đồng bộ cũng an toàn.

### 9.2 Stress test với nhiều thread và nhiều vòng

Stress test có thể làm tăng cơ hội gặp interleaving hiếm bằng cách lặp lại workload, thay đổi số worker và chạy trên nhiều môi trường. Nó hữu ích để phát hiện lỗi, nhưng kết quả âm tính không phải bằng chứng rằng không có data race.

Khi thiết kế stress test:

1. Giữ workload gần với đường code production.
2. Tránh thêm synchronization không có trong code đang kiểm tra.
3. Ghi rõ những kết quả được mong đợi, được chấp nhận và bị cấm.
4. Chạy nhiều fork/process nếu cần giảm ảnh hưởng trạng thái JVM cũ.
5. Thử các phiên bản JDK, kiến trúc và mức tải đại diện.
6. Dùng timeout và cơ chế dừng an toàn để test không treo vô hạn.
7. Khi tìm thấy kết quả bất thường, lưu lại seed, cấu hình, log và cách tái hiện.

### 9.3 Dùng OpenJDK jcstress

jcstress là harness chuyên cho kiểm thử concurrency và các hành vi liên quan JMM. Nó cho phép định nghĩa actor, state và các outcome hợp lệ hoặc bị cấm, sau đó chạy nhiều tổ hợp thực thi trên JVM.

Ví dụ skeleton cho store buffering:

    @JCStressTest
    @State
    @Outcome(id = "0, 0", expect = Expect.ACCEPTABLE)
    @Outcome(id = "0, 1", expect = Expect.ACCEPTABLE)
    @Outcome(id = "1, 0", expect = Expect.ACCEPTABLE)
    @Outcome(id = "1, 1", expect = Expect.ACCEPTABLE)
    public class PlainStoreBuffering {
        int x;
        int y;

        @Actor
        public void actor1(II_Result result) {
            x = 1;
            result.r1 = y;
        }

        @Actor
        public void actor2(II_Result result) {
            y = 1;
            result.r2 = x;
        }
    }

Đây là skeleton minh họa; dự án jcstress cần dependency và cấu hình build phù hợp. Với biến thường, kết quả 0,0 có thể chấp nhận được. Nếu đổi cả x và y thành volatile, 0,0 trở thành outcome bị cấm theo quy tắc volatile ordering.

jcstress giúp tăng độ tin cậy khi khảo sát một hành vi nhỏ, nhưng không chứng minh toàn bộ ứng dụng đúng. Nó cũng không thay thế code review, phân tích ownership, kiểm tra API contract và kiểm thử hệ thống.

### 9.4 Phân biệt công cụ kiểm thử và công cụ chẩn đoán

| Công cụ | Hữu ích cho | Không chứng minh được |
|---|---|---|
| Unit test | Logic nghiệp vụ và protocol đồng bộ đã định nghĩa. | Không có data race ở mọi lịch thực thi. |
| Stress test | Tìm lỗi hiếm qua nhiều lần chạy và lịch khác nhau. | Mọi kết quả không xuất hiện đều bị JMM cấm. |
| jcstress | Kiểm tra các outcome concurrency/JMM nhỏ. | Toàn bộ ứng dụng và mọi đường dữ liệu đều thread-safe. |
| Thread dump | Stack, trạng thái thread, deadlock và chờ khóa tại thời điểm chụp. | Một lần ghi đã được thread khác quan sát. |
| JFR | Scheduling, lock contention, thread park và sự kiện runtime. | Chứng minh một field không có data race. |
| Debugger/logging | Điều tra luồng điều khiển và dữ liệu quan sát được. | Hành vi production không bị ảnh hưởng bởi instrumentation. |

## 10. Các lỗi thiết kế thường gặp

### 10.1 Dùng volatile cho counter rồi nghĩ phép tăng là atomic

    class RequestCounter {
        volatile int count;

        void increment() {
            count++;
        }
    }

Hai thread có thể cùng đọc 10, cùng cộng 1 rồi cùng ghi 11. Một lần tăng bị mất. Volatile bảo đảm visibility/ordering cho từng read/write, nhưng không gộp read-modify-write thành một thao tác nguyên tử.

Sửa bằng AtomicInteger:

    class RequestCounter {
        private final AtomicInteger count = new AtomicInteger();

        void increment() {
            count.incrementAndGet();
        }
    }

Hoặc dùng synchronized nếu nhiều field cần cập nhật như một invariant chung.

### 10.2 Check-then-act trên nhiều thao tác riêng lẻ

    if (!cache.containsKey(key)) {
        cache.put(key, loadValue(key));
    }

Ngay cả khi cache là ConcurrentHashMap, hai thao tác containsKey và put không tạo thành một transaction. Hai thread có thể cùng thấy key chưa tồn tại và cùng gọi loadValue.

Nếu semantics phù hợp, dùng computeIfAbsent hoặc một protocol đồng bộ khác. Lưu ý hàm mapping cần tuân thủ hợp đồng của collection và tránh side effect không phù hợp.

### 10.3 Chia sẻ mutable object mà không quy định ownership

Một object có thể được công bố an toàn lúc đầu nhưng sau đó nhiều thread cùng sửa field. Safe publication không làm mọi mutation về sau tự an toàn.

Các hướng thiết kế:

- Dùng immutable object và thay toàn bộ reference khi cập nhật.
- Một thread sở hữu state và các thread khác gửi message.
- Dùng lock để bảo vệ toàn bộ invariant.
- Dùng atomic state nếu thao tác phù hợp với CAS.
- Dùng concurrent collection cho cấu trúc dữ liệu mà API hỗ trợ.

### 10.4 Dựa vào thứ tự source code để suy ra visibility

Đọc thấy writer gán field trước rồi gán reference không có nghĩa reader chắc chắn thấy cả hai ghi. Cần tìm cạnh happens-before giữa writer và reader. Nếu không có cạnh, source order trong một thread không tự động trở thành visibility guarantee cho thread khác.

## 11. Quy trình phân tích một nghi vấn data race

Khi một lỗi chỉ xuất hiện thỉnh thoảng hoặc biến chia sẻ có giá trị cũ, hãy phân tích theo thứ tự:

1. **Xác định biến cụ thể:** field, array element hay reference nào được nhiều thread truy cập?
2. **Liệt kê mọi read/write:** tìm cả accessor, callback, listener, lambda và đường reflection nếu có.
3. **Tìm xung đột:** có ít nhất một write và có thread khác đọc/ghi cùng biến không?
4. **Tìm happens-before:** volatile, cùng monitor, start/join, concurrent API hoặc cơ chế khác nào tạo cạnh?
5. **Kiểm tra transitivity:** có chuỗi đồng bộ nối thao tác ghi tới thao tác đọc không?
6. **Kiểm tra compound operation:** thao tác nghiệp vụ có gồm nhiều read/write mà từng thao tác riêng lẻ không đủ nguyên tử không?
7. **Đánh giá ownership:** object có bị chia sẻ hoặc this escape trước khi khởi tạo hoàn chỉnh không?
8. **Chọn cơ chế sửa:** immutable, volatile, synchronized, atomic, concurrent utility hoặc message passing.
9. **Viết test đúng mục tiêu:** unit test cho protocol, stress test/jcstress cho outcome concurrency.
10. **Đo lại hiệu năng:** đồng bộ có thể thêm contention; chỉ tối ưu sau khi đã giữ đúng semantics.

Một sơ đồ happens-before đơn giản có thể giúp kiểm tra:

    Thread A:
      write field
        |
      volatile write / unlock / queue put
        |
        | synchronizes-with
        v
    Thread B:
      volatile read / lock / queue take
        |
      read field

Nếu không thể chỉ ra đường nối từ write tới read, đừng giả định dữ liệu đã được công bố.

## 12. Những điều không thể kết luận từ một lần thử

| Quan sát | Không thể kết luận rằng |
|---|---|
| Test chạy 100.000 lần đều đúng | Không còn lịch thực thi nào làm lộ data race. |
| Chỉ lỗi trên máy ARM | JMM có quy tắc khác trên ARM; đây có thể là khác biệt trong cách implementation bộc lộ lỗi. |
| Thêm sleep thì lỗi biến mất | Sleep đã sửa visibility hoặc tạo happens-before. |
| Thêm println thì lỗi biến mất | Logging là cơ chế đồng bộ hợp lệ cho state của ứng dụng. |
| Chạy với interpreter thì đúng | JIT là nguyên nhân duy nhất; tắt JIT là giải pháp sửa. |
| Đọc reference atomic | Object được công bố an toàn và field bên trong luôn visible. |
| Dùng volatile reference | Các field mutable bên trong object tự động thread-safe. |
| Mọi method của concurrent collection đều thread-safe riêng lẻ | Chuỗi nhiều method tạo thành một thao tác nghiệp vụ nguyên tử. |
| Thread dump không thấy lỗi | Không có data race; thread dump không phải công cụ chứng minh JMM. |

## 13. Checklist trước khi kết luận code thread-safe

- Mỗi mutable field có quy tắc ownership rõ ràng.
- Mọi cặp truy cập xung đột được sắp thứ tự bằng happens-before hoặc được bảo vệ bởi một cơ chế tương đương.
- Không dựa vào timing, sleep, yield, println hoặc thứ tự source code để công bố dữ liệu.
- Các phép read-modify-write cần nguyên tử được thực hiện bằng lock hoặc atomic operation.
- Object được công bố sau khi constructor hoàn tất; không để this escape.
- Field final được gán đúng trong constructor; object con mutable có cơ chế bảo vệ riêng.
- Concurrent utility được dùng theo đúng memory consistency contract.
- Test không vô tình thêm synchronization làm thay đổi protocol đang được kiểm tra.
- Stress test và jcstress được xem là công cụ tìm lỗi, không phải chứng minh tuyệt đối.
- Kết luận dựa trên JMM và hợp đồng API, không dựa vào việc lỗi có xuất hiện trong một số lần chạy.

## 14. Những hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu đúng |
|---|---|
| Writer chạy trước reader theo thời gian thực thì reader phải thấy write. | Cần happens-before; thời gian quan sát không tự tạo quan hệ bộ nhớ. |
| Data race chỉ xảy ra khi hai thread ghi cùng một biến. | Một write và một read không được happens-before sắp thứ tự cũng đủ tạo data race. |
| Reordering luôn là CPU đổi chỗ lệnh. | Có thể do compiler/JIT, CPU hoặc cách tối ưu biểu diễn; điều quan trọng là kết quả quan sát theo JMM. |
| volatile làm mọi thao tác trên object nguyên tử. | Volatile tạo visibility/ordering cho field volatile; compound operations và field khác vẫn cần bảo vệ. |
| Atomic read/write đồng nghĩa không có race condition. | Một chuỗi thao tác nghiệp vụ có thể vẫn không nguyên tử. |
| Thread.sleep() cho thread khác thời gian nhìn thấy dữ liệu. | Sleep không tạo happens-before. |
| Test càng chạy lâu càng chứng minh đúng. | Test chỉ khám phá hữu hạn lịch thực thi; không thay thế lập luận memory model. |
| Chạy đúng trên x86 là đủ. | Kiến trúc khác có thể bộc lộ outcome JMM vốn đã được phép. |
| JIT gây ra data race. | JIT phải tuân thủ JMM; data race nằm trong cách chương trình truy cập/chia sẻ state. |
| jcstress chứng minh toàn bộ ứng dụng thread-safe. | jcstress khảo sát các test concurrency cụ thể, không bao phủ mọi hành vi ứng dụng. |

## 15. Tự kiểm tra

**Tình huống 1:** Thread A ghi field thường, Thread B đọc field đó. Không có lock hoặc volatile. Có data race không?

**Gợi ý:** Có nếu hai truy cập xung đột không được happens-before sắp thứ tự.

**Tình huống 2:** Writer gán data = 42 rồi ready = true; reader thấy ready = true nhưng data = 0. Kết quả này có thể được phép khi cả hai field đều thường không?

**Gợi ý:** Có. Đọc ready không tạo synchronizes-with edge nếu ready không volatile và không có cơ chế đồng bộ khác.

**Tình huống 3:** Đổi ready thành volatile có tác dụng gì?

**Gợi ý:** Volatile write/read tạo synchronizes-with; các thao tác trước write được công bố tới các thao tác sau read.

**Tình huống 4:** Hai thread cùng chạy count++ trên volatile int. Có thể mất update không?

**Gợi ý:** Có. Read-modify-write không phải một thao tác nguyên tử; dùng AtomicInteger hoặc monitor.

**Tình huống 5:** Stress test chạy một triệu lần không thấy stale value. Có thể kết luận không có data race không?

**Gợi ý:** Không. Test hữu hạn không bao phủ mọi lịch; cần phân tích happens-before.

**Tình huống 6:** Thêm Thread.sleep() sau phép ghi có sửa lỗi visibility không?

**Gợi ý:** Không. Sleep không tạo happens-before.

**Tình huống 7:** Vì sao một lỗi không xuất hiện trên máy x86 nhưng xuất hiện trên ARM?

**Gợi ý:** Hai nền tảng có thể bộc lộ khác nhau các outcome mà JMM cho phép khi code thiếu đồng bộ. Hãy sửa bằng happens-before, không phụ thuộc ordering phần cứng.

## Kết luận

Data race là xung đột đọc/ghi không được happens-before sắp thứ tự. Khi có data race, compiler, JIT và CPU có thể thực hiện các tối ưu hợp lệ khiến thứ tự quan sát khác trực giác đọc source code. Volatile, synchronized, atomic classes, thread lifecycle và concurrent utilities cung cấp các cơ chế đồng bộ với memory consistency contract cụ thể. Thử nghiệm chạy nhiều lần, sleep, logging hoặc debugger có thể giúp tìm lỗi nhưng không chứng minh code không có data race. Hãy xác định mọi truy cập xung đột, dựng đường happens-before và chọn cơ chế đồng bộ theo semantics cần bảo vệ.
