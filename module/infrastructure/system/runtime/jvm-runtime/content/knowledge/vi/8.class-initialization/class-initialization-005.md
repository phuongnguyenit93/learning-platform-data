# Khóa khởi tạo lớp khi nhiều luồng truy cập đồng thời

Khi nhiều luồng cùng sử dụng một lớp lần đầu, JVM phải bảo đảm phần khởi tạo static của lớp chỉ chạy một lần và các luồng khác chỉ tiếp tục sử dụng lớp sau khi quá trình khởi tạo đã hoàn tất thành công. JVM thực hiện điều đó bằng một cơ chế đồng bộ hóa nội bộ gắn với từng lớp hoặc interface, thường được gọi là **initialization lock** (khóa khởi tạo lớp).

Khóa này là một phần của giao thức khởi tạo lớp trong JVM. Nó bảo vệ trạng thái khởi tạo, điều phối các luồng đang cạnh tranh và bảo đảm các giá trị static được thiết lập trong quá trình khởi tạo có thể được các luồng sử dụng sau đó nhìn thấy. Hiểu cơ chế này giúp giải thích vì sao một luồng có thể chờ ở lần gọi static đầu tiên, vì sao static initializer không nên chờ đợi công việc phụ thuộc ngược vào chính lớp đó, và vì sao vòng phụ thuộc giữa hai lớp có thể gây deadlock.

## Mục tiêu

Sau bài học, bạn có thể:

- Giải thích vì sao JVM cần đồng bộ hóa quá trình initialization của một lớp.
- Mô tả các trạng thái khởi tạo và cách JVM xử lý nhiều luồng cùng truy cập.
- Phân biệt truy cập đệ quy từ chính luồng khởi tạo với truy cập từ luồng khác.
- Giải thích tính nhìn thấy của dữ liệu static sau khi initialization thành công.
- Nhận diện lỗi khởi tạo thất bại, deadlock do phụ thuộc vòng và các dấu hiệu trong thread dump.
- Áp dụng cách thiết kế static initializer an toàn và dễ chẩn đoán.

## 1. Vì sao khởi tạo lớp cần một khóa riêng?

Một lớp có thể chứa trường static, biểu thức khởi tạo trường và static block:

~~~java
public class DatabaseConfig {
    static final String URL = System.getProperty("db.url");
    static final ConnectionPool POOL = createPool(URL);

    static {
        System.out.println("DatabaseConfig initialized");
    }

    private static ConnectionPool createPool(String url) {
        return new ConnectionPool(url);
    }
}
~~~

Lần đầu một luồng thực hiện hành động chủ động như gọi static method hoặc truy cập một static field không phải constant variable, JVM có thể phải khởi tạo lớp. Trong khi đó, một luồng khác cũng có thể đồng thời thực hiện cùng hành động.

Nếu cả hai luồng cùng chạy các phép gán static, chúng có thể tạo hai connection pool, ghi đè dữ liệu của nhau hoặc quan sát trạng thái chỉ được khởi tạo một phần. JVM cần một giao thức để bảo đảm:

- Chỉ một luồng thực hiện quá trình khởi tạo lớp tại một thời điểm.
- Các luồng khác chờ kết quả của lần khởi tạo đang diễn ra.
- Khi khởi tạo thành công, mọi luồng tiếp tục sử dụng lớp đều nhìn thấy trạng thái đã được thiết lập.
- Nếu khởi tạo thất bại, JVM ghi nhận trạng thái lỗi và không âm thầm chạy lại initializer như một lần khởi tạo mới.

Đó là vai trò của initialization lock.

## 2. Khóa khởi tạo được gắn với lớp như thế nào?

Mỗi lớp hoặc interface có một trạng thái initialization và một khóa nội bộ mà JVM dùng để điều phối quá trình đó. Khóa này thuộc về định danh lớp trong một JVM, tức lớp được định nghĩa bởi một class loader cụ thể.

Điều này có nghĩa:

- Hai luồng cùng dùng một đối tượng Class sẽ chia sẻ cùng trạng thái initialization của lớp đó.
- Hai class loader khác nhau có thể định nghĩa hai lớp khác nhau dù tên nhị phân giống nhau. Mỗi lớp có trạng thái initialization và khóa riêng.
- Khóa initialization là cơ chế nội bộ của JVM; chương trình Java không có API để lấy hoặc mở khóa này trực tiếp.

### 2.1. Initialization lock không phải monitor của đối tượng Class

Không nên nhầm initialization lock với monitor có thể lấy qua:

~~~java
synchronized (DatabaseConfig.class) {
    // Đồng bộ hóa do ứng dụng chủ động
}
~~~

Đoạn synchronized trên khóa monitor của đối tượng Class mà ứng dụng có thể truy cập. JVM sử dụng một khóa nội bộ riêng cho giao thức initialization. Đặc tả không yêu cầu hai khóa này là cùng một đối tượng.

Tương tự, một static synchronized method đồng bộ hóa trên đối tượng Class, nhưng điều đó không có nghĩa nó đang nắm initialization lock. Đây là hai cơ chế đồng bộ hóa có mục đích và vòng đời khác nhau.

### 2.2. Trạng thái khởi tạo của lớp

Để hiểu hành vi nhiều luồng, có thể mô hình hóa trạng thái initialization thành bốn trạng thái:

| Trạng thái | Ý nghĩa |
|---|---|
| Chưa khởi tạo | Lớp đã được nạp và liên kết đến mức cần thiết nhưng chưa bắt đầu initialization |
| Đang khởi tạo | Một luồng đã được ghi nhận là luồng thực hiện initialization |
| Đã khởi tạo | Quá trình initialization hoàn tất bình thường |
| Khởi tạo lỗi | Quá trình initialization kết thúc bất thường và lớp bị đánh dấu erroneous |

Trạng thái này gắn với lớp, không gắn với từng luồng gọi phương thức. Vì vậy, sau khi lớp được khởi tạo thành công, các luồng khác không chạy lại static initializer khi tiếp tục sử dụng lớp.

### 2.3. Những hành động nào có thể kích hoạt initialization?

Trước khi phân tích cạnh tranh giữa các luồng, cần biết hành động nào thực sự yêu cầu JVM khởi tạo lớp. Theo quy tắc Java, các hành động chủ động thường gặp gồm:

- Tạo instance bằng toán tử new.
- Gọi một static method được khai báo bởi lớp.
- Đọc hoặc ghi một static field được khai báo bởi lớp, nếu field đó không phải constant variable.
- Một số thao tác reflection yêu cầu khởi tạo lớp, chẳng hạn Class.forName(name) với chế độ khởi tạo mặc định.

Việc dùng class literal như SomeType.class hoặc chỉ kiểm tra một kiểu bằng instanceof không tự nó khởi tạo lớp theo quy tắc active use. Đọc một constant variable cũng không kích hoạt initialization của lớp khai báo hằng số đó.

Nếu nhiều luồng cùng thực hiện một trong các hành động chủ động này trước khi lớp được khởi tạo, chúng sẽ đi vào giao thức initialization của JVM.

## 3. JVM xử lý các luồng cạnh tranh ra sao?

Đặc tả JVM mô tả một giao thức dựa trên initialization lock. Có thể rút gọn thành các bước sau:

1. Luồng muốn khởi tạo lớp lấy initialization lock của lớp đó.
2. JVM kiểm tra trạng thái hiện tại.
3. Nếu lớp đã được khởi tạo, luồng nhả khóa và tiếp tục.
4. Nếu lớp đang được chính luồng này khởi tạo, yêu cầu active use đệ quy hoàn tất bình thường mà không chờ; trạng thái lớp vẫn là đang khởi tạo cho đến khi initializer bên ngoài hoàn tất.
5. Nếu một luồng khác đang khởi tạo lớp, luồng hiện tại chờ cho đến khi được đánh thức rồi kiểm tra lại trạng thái.
6. Nếu lớp chưa được khởi tạo, JVM ghi nhận luồng hiện tại là luồng khởi tạo, chuyển trạng thái sang đang khởi tạo rồi nhả khóa.
7. JVM thực hiện các bước khởi tạo cần thiết, bao gồm lớp cha và các interface có default method theo quy tắc của Java, rồi chạy class initializer nếu có.
8. Khi hoàn tất bình thường, JVM ghi nhận trạng thái đã khởi tạo và đánh thức các luồng đang chờ.
9. Nếu xảy ra lỗi, JVM ghi nhận trạng thái khởi tạo lỗi và cũng đánh thức các luồng đang chờ để chúng xử lý trạng thái mới.

Điểm quan trọng là JVM không cần giữ initialization lock trong toàn bộ thời gian chạy mã static initializer. JVM ghi nhận trạng thái và luồng sở hữu quá trình khởi tạo, sau đó thực hiện initializer theo giao thức. Những luồng khác chờ kết quả khởi tạo thông qua trạng thái của lớp.

### 3.1. Luồng thứ nhất bắt đầu khởi tạo

Giả sử Thread-A là luồng đầu tiên gọi:

~~~java
DatabaseConfig.connect();
~~~

Nếu DatabaseConfig chưa được khởi tạo, Thread-A được ghi nhận là luồng khởi tạo. Nó thực hiện các bước khởi tạo lớp và chạy mã trong class initializer (thường là phương thức đặc biệt <clinit>).

Trong thời gian đó, nếu Thread-B cũng gọi DatabaseConfig.connect(), JVM thấy lớp đang được Thread-A khởi tạo. Thread-B phải chờ kết quả của quá trình đó.

### 3.2. Luồng chờ chỉ tiếp tục sau khi có kết quả

Nếu Thread-A khởi tạo thành công, JVM đánh dấu lớp đã khởi tạo và đánh thức các luồng đang chờ. Thread-B kiểm tra lại trạng thái, thấy lớp đã khởi tạo, rồi tiếp tục lời gọi của mình.

Mã static initializer chỉ chạy một lần cho lớp đó. Các lần gọi static method tiếp theo không chạy lại khối static.

~~~text
Thread-A                         Thread-B
   |                                |
   | active use DatabaseConfig      | active use DatabaseConfig
   v                                v
Chưa khởi tạo                  Kiểm tra trạng thái
   |                                |
Được chọn khởi tạo             Thấy A đang khởi tạo
   |                                |
Chạy <clinit>                  Chờ kết quả
   |
Hoàn tất thành công
   |
Đánh dấu initialized
   |
Đánh thức B ----------------------->|
                                    |
                              Kiểm tra lại trạng thái
                                    |
                              Tiếp tục sử dụng lớp
~~~

Thứ tự các lệnh ứng dụng sau khi hai luồng được tiếp tục có thể khác nhau. Điều JVM bảo đảm là phần initialization của lớp đã hoàn tất trước khi các luồng tiếp tục sử dụng lớp theo giao thức này.

## 4. Ví dụ hai luồng cùng truy cập một lớp lần đầu

Ví dụ sau dùng CountDownLatch để cho hai luồng bắt đầu gần như đồng thời. Lớp Shared chỉ được initialization khi một luồng gọi Shared.ping().

~~~java
import java.util.concurrent.CountDownLatch;

public class ClassInitRace {
    static final class Shared {
        static {
            System.out.println("init start: " +
                    Thread.currentThread().getName());
            pause();
            System.out.println("init end: " +
                    Thread.currentThread().getName());
        }

        static void ping() {
            System.out.println("ping: " +
                    Thread.currentThread().getName());
        }

        private static void pause() {
            try {
                Thread.sleep(700);
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                throw new ExceptionInInitializerError(e);
            }
        }
    }

    public static void main(String[] args) throws InterruptedException {
        CountDownLatch ready = new CountDownLatch(2);
        CountDownLatch start = new CountDownLatch(1);

        Runnable task = () -> {
            ready.countDown();
            try {
                start.await();
                Shared.ping();
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        };

        Thread first = new Thread(task, "worker-A");
        Thread second = new Thread(task, "worker-B");
        first.start();
        second.start();

        ready.await();
        start.countDown();
        first.join();
        second.join();
    }
}
~~~

Một kết quả có thể quan sát:

~~~text
init start: worker-A
init end: worker-A
ping: worker-A
ping: worker-B
~~~

Worker-B có thể là luồng thực hiện initializer thay cho worker-A. Hai dòng ping cũng có thể đổi thứ tự. Tuy nhiên, dòng init start và init end chỉ xuất hiện một lần vì Shared chỉ được khởi tạo một lần trong class loader đang dùng.

Khoảng dừng trong ví dụ làm cho cửa sổ cạnh tranh dễ quan sát. Trong ứng dụng thật, static initializer thường không nên thực hiện công việc chậm như chờ mạng hoặc sleep.

## 5. Truy cập đệ quy từ chính luồng đang khởi tạo

Một trường hợp đặc biệt xảy ra khi mã trong initializer gọi lại phương thức hoặc truy cập dữ liệu của chính lớp đó. Luồng đang thực hiện initialization không được chờ chính nó. JVM nhận ra yêu cầu đệ quy và cho phép luồng tiếp tục.

Điều này tránh tự deadlock, nhưng có thể khiến mã nhìn thấy trạng thái chỉ được khởi tạo một phần.

~~~java
public class RecursiveInit {
    static int first = readSecond();
    static int second = 42;

    static int readSecond() {
        return second;
    }

    public static void main(String[] args) {
        System.out.println("first = " + first);
        System.out.println("second = " + second);
    }
}
~~~

Khi RecursiveInit được initialization:

1. JVM đã chuẩn bị cả first và second với giá trị mặc định 0.
2. Phép khởi tạo first gọi readSecond().
3. readSecond() đọc second trong khi cùng luồng vẫn đang thực hiện initialization của RecursiveInit.
4. Yêu cầu initialization đệ quy không làm luồng chờ; second vẫn chưa được gán 42 nên readSecond() trả về 0.
5. first nhận 0, sau đó phép gán second = 42 mới chạy.

Kết quả:

~~~text
first = 0
second = 42
~~~

Đây là lý do static initializer nên tránh gọi các phương thức có thể đọc trạng thái static chưa được thiết lập. Cơ chế khóa bảo đảm chỉ một luồng khởi tạo, nhưng không tự sửa được lỗi thứ tự hoặc phụ thuộc dữ liệu bên trong initializer.

## 6. Khởi tạo thành công và tính nhìn thấy giữa các luồng

Một mục đích quan trọng của giao thức initialization là bảo đảm các luồng sử dụng lớp sau khi khởi tạo nhìn thấy trạng thái mà initializer đã thiết lập.

Ví dụ:

~~~java
import java.util.Collections;
import java.util.HashMap;
import java.util.Map;

public class RuntimeRegistry {
    static final Map<String, String> VALUES;

    static {
        Map<String, String> values = new HashMap<>();
        values.put("mode", "production");
        values.put("region", "ap-southeast");
        VALUES = Collections.unmodifiableMap(values);
    }
}
~~~

Khi initialization hoàn tất bình thường, các luồng khác truy cập RuntimeRegistry.VALUES sẽ thấy tham chiếu và nội dung đã được thiết lập trong quá trình khởi tạo. Cơ chế đồng bộ hóa của JVM tạo ra sự bảo đảm cần thiết cho việc công bố trạng thái lớp sau initialization.

Điều này không có nghĩa mọi dữ liệu static sau đó tự động an toàn luồng. Nếu ứng dụng tiếp tục sửa một HashMap có thể thay đổi sau khi lớp đã khởi tạo, các thao tác đọc/ghi đồng thời vẫn cần cơ chế đồng bộ hóa phù hợp. Bảo đảm initialization áp dụng cho việc công bố trạng thái đã được thiết lập trong quá trình khởi tạo; nó không thay thế các quy tắc đồng bộ hóa cho những thay đổi về sau.

### 6.1. Initialization-on-demand holder idiom

Có thể dùng lớp lồng nhau để trì hoãn khởi tạo singleton đến lần truy cập đầu tiên:

~~~java
public class ServiceLocator {
    private ServiceLocator() { }

    private static class Holder {
        static final ServiceLocator INSTANCE = new ServiceLocator();
    }

    public static ServiceLocator getInstance() {
        return Holder.INSTANCE;
    }
}
~~~

Holder chỉ được khởi tạo khi getInstance() truy cập Holder.INSTANCE. Giao thức initialization của lớp vừa bảo đảm chỉ tạo một instance, vừa công bố instance an toàn cho các luồng gọi sau đó.

Mẫu này tránh phải tự viết double-checked locking cho trường hợp singleton khởi tạo lười. Tuy nhiên, nếu constructor hoặc static initializer tạo phụ thuộc vòng giữa các lớp, vẫn cần xem xét khả năng deadlock như các trường hợp khác.

## 7. Điều gì xảy ra khi initialization thất bại?

Nếu mã trong static initializer kết thúc bất thường, JVM không đánh dấu lớp là đã khởi tạo. Thay vào đó, lớp chuyển sang trạng thái erroneous (khởi tạo lỗi).

Quy tắc xử lý chính:

- Nếu initializer ném một đối tượng thuộc Error, luồng đang khởi tạo thường nhận chính Error đó.
- Nếu initializer ném một throwable không phải Error, JVM bọc lỗi trong ExceptionInInitializerError rồi ném cho luồng đang khởi tạo.
- JVM đánh dấu lớp là erroneous và đánh thức các luồng đang chờ.
- Các luồng khác khi tiếp tục và phát hiện lớp ở trạng thái erroneous sẽ nhận NoClassDefFoundError.
- JVM không chạy lại <clinit> như một lần thử mới cho cùng lớp đã bị đánh dấu erroneous.

Ví dụ:

~~~java
public class BrokenSettings {
    static final int PORT = Integer.parseInt("invalid");
}
~~~

Lần đầu một luồng kích hoạt initialization, NumberFormatException phát sinh trong <clinit> và thường được bọc trong ExceptionInInitializerError. Nếu một luồng khác đang chờ, nó sẽ được đánh thức và thấy lớp đã lỗi; lần sử dụng tiếp theo có thể nhận NoClassDefFoundError.

### 7.1. Vì sao lỗi xuất hiện ở nhiều nơi khác nhau?

Luồng đầu tiên nhận lỗi gốc hoặc ExceptionInInitializerError. Những luồng hoặc lần truy cập sau có thể nhận NoClassDefFoundError. Vì vậy, stack trace của các luồng khác nhau có thể trông không giống nhau dù nguyên nhân bắt đầu từ cùng một static initializer.

Khi điều tra, cần tìm lần initialization đầu tiên và cause chain của ExceptionInInitializerError. Chỉ nhìn NoClassDefFoundError ở một lời gọi về sau có thể không cho biết nguyên nhân gốc.

## 8. Deadlock do phụ thuộc vòng giữa các lớp

Initialization lock được quản lý riêng cho từng lớp. Vì vậy, hai lớp có thể được hai luồng khác nhau khởi tạo đồng thời. Nếu static initializer của mỗi lớp lại cần lớp còn lại, hai luồng có thể chờ nhau vô hạn.

Giả sử:

~~~java
class Alpha {
    static {
        Beta.touch();
    }

    static void touch() { }
}

class Beta {
    static {
        Alpha.touch();
    }

    static void touch() { }
}
~~~

Một chuỗi thực thi có thể tạo ra deadlock nếu hai luồng bắt đầu khởi tạo hai lớp khác nhau cùng lúc:

~~~text
Thread-A                                  Thread-B
   |                                         |
Bắt đầu initialization Alpha            Bắt đầu initialization Beta
   |                                         |
Chạy Alpha.<clinit>                     Chạy Beta.<clinit>
   |                                         |
Gọi Beta.touch()                        Gọi Alpha.touch()
   |                                         |
Thấy Beta đang được B khởi tạo          Thấy Alpha đang được A khởi tạo
   |                                         |
Chờ Beta hoàn tất                       Chờ Alpha hoàn tất
   |                                         |
   +--------------- DEADLOCK ---------------+
~~~

Không cần giả định Thread-A đang giữ monitor Java của Alpha trong toàn bộ static initializer. JVM đã ghi nhận Alpha đang được A khởi tạo; tương tự Beta đang được B khởi tạo. Mỗi luồng cần lớp còn lại hoàn tất, nhưng lớp đó lại đang chờ luồng kia hoàn tất initializer của nó.

### 8.1. Chờ một luồng khác trong static initializer cũng có thể deadlock

Một biến thể thường gặp:

1. Luồng A bắt đầu khởi tạo lớp Registry.
2. Static initializer tạo một worker thread rồi gọi join() để chờ worker.
3. Worker cần gọi Registry.lookup().
4. Worker phải chờ Registry initialization hoàn tất.
5. Luồng A đang chờ worker, còn worker đang chờ luồng A hoàn tất initialization.

Đây là deadlock do phụ thuộc vòng giữa quá trình khởi tạo lớp và công việc bất đồng bộ. Tương tự, việc chờ Future, latch hoặc callback trong <clinit> có thể gây vấn đề nếu công việc được chờ cần dùng lớp đang khởi tạo.

### 8.2. Giảm nguy cơ deadlock

- Giữ static initializer ngắn, đơn giản và có thể dự đoán.
- Tránh thực hiện I/O mạng, truy cập dịch vụ từ xa hoặc chờ tài nguyên bên ngoài trong <clinit>.
- Tránh gọi các lớp có quan hệ phụ thuộc ngược nếu chưa hiểu thứ tự initialization.
- Không gọi join(), Future.get() hoặc chờ latch trong initializer nếu worker có thể truy cập lớp đang khởi tạo.
- Tách việc tạo tài nguyên nặng thành một phương thức khởi tạo tường minh có vòng đời và xử lý lỗi rõ ràng.
- Khi dùng lazy holder, kiểm tra đồ thị phụ thuộc giữa các lớp để tránh tạo chu trình ở lần truy cập đầu tiên.

## 9. Phân biệt initialization lock với các cơ chế đồng bộ hóa khác

| Cơ chế | Phạm vi | Mục đích |
|---|---|---|
| Initialization lock | Một lớp/interface trong một class loader | Điều phối trạng thái initialization và các luồng truy cập lớp lần đầu |
| Monitor của Class object | Đối tượng Class | Đồng bộ hóa do ứng dụng dùng synchronized trên Class object hoặc static synchronized method |
| Monitor của instance | Một object cụ thể | Đồng bộ hóa các đoạn synchronized trên instance đó |
| volatile | Một biến | Bảo đảm quy tắc visibility và ordering cho các lần đọc/ghi biến volatile |
| Lock/ReentrantLock | Đối tượng lock do ứng dụng quản lý | Cung cấp khóa tường minh, điều kiện chờ và các chính sách khóa khác |

Không nên dùng synchronized(ClassName.class) để cố gắng điều khiển hoặc thay thế khóa khởi tạo lớp. Ứng dụng không thể can thiệp trực tiếp vào trạng thái initialization nội bộ của JVM.

## 10. Đọc thread dump khi nghi ngờ luồng đang chờ class initialization

Khi ứng dụng dừng ở lần gọi static đầu tiên, thread dump giúp xác định luồng nào đang thực hiện initializer và luồng nào bị mắc kẹt trong chuỗi phụ thuộc.

Có thể lấy thread dump trên HotSpot bằng:

~~~bash
jcmd <pid> Thread.print -l
~~~

Hoặc:

~~~bash
jstack -l <pid>
~~~

Trong đó PID là mã tiến trình Java cần điều tra. Trên HotSpot từ JDK 9, có thể bật unified logging để ghi nhận sự kiện khởi tạo lớp:

~~~bash
java -Xlog:class+init=info -jar service.jar
~~~

Tùy phiên bản JDK và cách triển khai, phần mô tả chờ và thông tin log có thể khác nhau. Khi đọc dump:

1. Tìm thread có stack frame trong phương thức <clinit> hoặc mã được gọi từ static initializer.
2. Xem initializer đó đang gọi lớp, phương thức hoặc tài nguyên nào.
3. Tìm các thread khác có stack trace dừng ở active use của lớp liên quan.
4. Đối chiếu chuỗi phụ thuộc giữa các lớp để tìm vòng chờ.
5. Nếu initializer đang chờ Future, join hoặc latch, tìm thread được chờ và xác định liệu nó có cần dùng lớp đang initialization hay không.

Không nên kết luận deadlock chỉ vì thấy một thread chờ. Một luồng có thể đang chờ initialization hợp lệ và sẽ tiếp tục ngay khi initializer hoàn tất. Cần tìm chu trình phụ thuộc hoặc initializer bị treo để xác định deadlock thực sự.

### 10.1. Dấu hiệu thường gặp

- Một thread đang chạy mã static initializer trong khi nhiều thread khác cùng dừng ở lần truy cập lớp.
- Hai thread đang ở các initializer của hai lớp khác nhau và mỗi initializer gọi lớp còn lại.
- Thread initializer chờ một worker, nhưng worker lại cần gọi static method hoặc đọc static field của lớp đang khởi tạo.
- Không có tiến triển dù CPU thấp, vì các thread đang chờ điều kiện hoàn tất thay vì thực thi công việc hữu ích.

Thread dump chỉ là ảnh chụp tại một thời điểm. Nếu trạng thái không rõ, lấy thêm dump sau một khoảng thời gian ngắn và so sánh stack trace để biết luồng có tiến triển hay không.

## 11. Thiết kế static initialization an toàn

Khóa khởi tạo giúp bảo đảm tính nhất quán của quá trình initialization, nhưng không làm cho mọi mã static trở nên an toàn. Cách thiết kế initializer vẫn quyết định khả năng khởi động và tính dễ chẩn đoán của ứng dụng.

Nên:

- Chỉ thực hiện các phép gán đơn giản, khởi tạo dữ liệu nhỏ và xác định trong static initializer.
- Khai báo các dependency rõ ràng, tránh vòng phụ thuộc giữa các lớp.
- Dùng immutable object hoặc collection không thể thay đổi nếu dữ liệu cần được chia sẻ sau initialization.
- Đưa công việc I/O hoặc khởi tạo tài nguyên có thể thất bại sang phương thức khởi động tường minh.
- Ghi log đủ ngữ cảnh khi việc khởi tạo có khả năng thất bại, nhưng tránh tạo chuỗi phụ thuộc logging ngược vào lớp đang khởi tạo.
- Dùng holder idiom khi cần khởi tạo lười cho một đối tượng đơn giản và kiểm soát được đồ thị phụ thuộc.

Nên tránh:

- Chờ thread khác trong <clinit>.
- Gọi dịch vụ từ xa hoặc thực hiện I/O chậm trong initializer.
- Gọi qua nhiều lớp có thể quay ngược về lớp đang khởi tạo.
- Dựa vào thứ tự ngẫu nhiên giữa các luồng để hoàn tất initializer.
- Dùng synchronized trên Class object với kỳ vọng kiểm soát initialization lock.

Nếu một tài nguyên cần đóng, retry hoặc reload, static initializer thường không phải nơi phù hợp. Một thành phần có vòng đời rõ ràng như application lifecycle manager có thể quản lý start, failure, retry và shutdown tốt hơn.

## 12. Quy trình điều tra một lần khởi tạo bị treo

Khi ứng dụng bị treo ở lần truy cập lớp đầu tiên, hãy làm theo quy trình:

1. Lấy thread dump bằng jcmd hoặc jstack và ghi lại thời điểm lấy.
2. Tìm thread đang chạy <clinit> hoặc đang ở phương thức được gọi từ initializer.
3. Xác định lớp đó và các lớp khác được gọi trong chuỗi khởi tạo.
4. Tìm các thread đang chờ active use của lớp hoặc đang chạy initializer của lớp phụ thuộc.
5. Kiểm tra các thao tác chờ như join, Future.get, latch, I/O hoặc lock do ứng dụng quản lý.
6. Vẽ chuỗi phụ thuộc giữa thread và lớp để phát hiện chu trình.
7. Nếu initializer đã kết thúc bằng lỗi, tìm ExceptionInInitializerError đầu tiên và cause gốc.
8. Sau khi xác định nguyên nhân, chuyển công việc nặng hoặc có thể chờ sang lifecycle method tường minh, rồi kiểm thử lại tình huống khởi động đồng thời.

Nếu nhiều thread dump liên tiếp cho thấy cùng một chuỗi stack và không có tiến triển, khả năng initializer đang chờ vô hạn hoặc bị deadlock tăng lên. Đối chiếu với log khởi động để xác định thao tác cuối cùng trước khi tiến trình dừng.

## 13. Những nhầm lẫn thường gặp

1. **“Mỗi luồng có một bản sao class initializer.”** Không đúng. Initialization được quản lý theo lớp; chỉ một luồng thực hiện quá trình cho một định danh lớp.
2. **“Luồng thứ hai có thể đọc trường static ngay khi luồng đầu bắt đầu initializer.”** Không theo active use thông thường. Luồng thứ hai phải chờ lớp hoàn tất initialization; ngoại lệ cần hiểu riêng là truy cập đệ quy từ chính luồng đang khởi tạo.
3. **“Luồng khởi tạo giữ monitor của Class object suốt thời gian chạy <clinit>.”** Không đúng. Initialization lock là khóa nội bộ riêng; giao thức không yêu cầu giữ khóa đó trong toàn bộ thời gian thực thi initializer.
4. **“synchronized (MyClass.class) chính là initialization lock.”** Không đúng. Đây là monitor của đối tượng Class mà ứng dụng có thể truy cập.
5. **“Khóa initialization ngăn mọi deadlock.”** Không đúng. Các initializer của nhiều lớp có thể tạo phụ thuộc vòng giữa các luồng.
6. **“Nếu cùng luồng gọi lại lớp đang khởi tạo thì nó sẽ chờ.”** Không đúng. JVM xử lý yêu cầu đệ quy của chính luồng đó mà không chờ chính nó; mã có thể nhìn thấy giá trị static chưa được gán.
7. **“Initializer lỗi sẽ được JVM tự chạy lại ở lần gọi sau.”** Không đúng. Lớp bị đánh dấu erroneous; các lần active use sau có thể nhận NoClassDefFoundError.
8. **“Khởi tạo an toàn luồng nghĩa dữ liệu static luôn an toàn khi sửa.”** Không đúng. Bảo đảm initialization công bố trạng thái được tạo trong quá trình khởi tạo; các thay đổi về sau vẫn cần đồng bộ hóa thích hợp.

## Kết luận

JVM dùng initialization lock nội bộ gắn với từng lớp hoặc interface để điều phối việc khởi tạo khi nhiều luồng cùng truy cập lần đầu. Một luồng được ghi nhận là luồng thực hiện initializer; các luồng khác chờ kết quả. Khi initialization thành công, JVM đánh dấu lớp đã khởi tạo và đánh thức các luồng chờ. Khi thất bại, lớp chuyển sang trạng thái erroneous và các lần sử dụng sau có thể nhận NoClassDefFoundError.

Truy cập đệ quy từ chính luồng đang khởi tạo không gây tự chờ, nhưng có thể quan sát dữ liệu static chưa được gán. Phụ thuộc vòng giữa các initializer hoặc việc chờ worker trong <clinit> có thể gây deadlock. Khi điều tra, hãy kết hợp thread dump, stack frame <clinit>, log khởi động và đồ thị phụ thuộc giữa lớp với luồng. Static initializer ngắn, xác định và không chờ công việc bên ngoài sẽ giúp ứng dụng khởi động ổn định hơn.
