# Khởi tạo vòng và khả năng quan sát giá trị tạm thời

Một class Java có thể bắt đầu khởi tạo, gọi sang một class khác, rồi class thứ hai lại truy cập class đầu tiên trước khi quá trình khởi tạo ban đầu hoàn tất. Đây là tình huống **khởi tạo vòng (circular class initialization)**. JVM không chạy lại bộ khởi tạo của class đang được chính thread hiện tại khởi tạo; yêu cầu khởi tạo đệ quy đó được xem là hoàn tất bình thường để thread tiếp tục. Vì thế, mã trong vòng gọi có thể đọc được giá trị static mặc định hoặc giá trị mới chỉ được gán một phần.

Hiện tượng này dễ tạo ra lỗi khó phát hiện: class A đọc một giá trị từ class B, B lại đọc một field của A khi field đó chưa tới lượt khởi tạo. Giá trị mặc định được đọc có thể được lưu vào field khác và tiếp tục tồn tại ngay cả sau khi cả hai class đã khởi tạo xong.

Trong runtime JVM, cần hiểu ba điều: mọi static field có giá trị mặc định trước khi initializer chạy; các initializer được thực thi theo thứ tự văn bản; và JVM xử lý yêu cầu khởi tạo đệ quy khác nhau tùy thread yêu cầu có phải thread đang khởi tạo class hay không.

## 1. Giá trị mặc định xuất hiện trước static initializer

Trước khi JVM thực thi các biểu thức khởi tạo static và các khối static, các static field đã có giá trị mặc định theo kiểu dữ liệu:

| Kiểu field | Giá trị mặc định |
|---|---|
| byte, short, int, long | 0 |
| float, double | 0.0 |
| char | ký tự null, mã 0 |
| boolean | false |
| Kiểu tham chiếu, array | null |

Ví dụ:

~~~java
class Settings {
    static int retries;
    static boolean enabled;
    static String endpoint;

    static {
        retries = 3;
        enabled = true;
        endpoint = "https://example.internal";
    }
}
~~~

Trước khi khối static chạy, các field lần lượt có giá trị 0, false và null. Khi class được khởi tạo, khối static gán các giá trị mới.

Điều này không có nghĩa chương trình Java thông thường có thể đọc tùy ý các field của class chưa khởi tạo mà không kích hoạt khởi tạo. Một thao tác sử dụng chủ động như đọc static field không phải constant variable sẽ yêu cầu JVM khởi tạo class trước. Giá trị tạm thời thường lộ ra trong tình huống đặc biệt: chính thread đang khởi tạo class quay lại truy cập class đó thông qua một vòng phụ thuộc.

## 2. JVM xử lý yêu cầu khởi tạo đệ quy

Theo quy trình khởi tạo kiểu trong JVMS §5.5 và JLS §12.4.2, JVM phải đồng bộ việc khởi tạo một class hoặc interface. Có thể tóm tắt ba tình huống quan trọng:

| Trạng thái khi có yêu cầu khởi tạo | Hành vi |
|---|---|
| Kiểu đã khởi tạo thành công | Hoàn tất yêu cầu ngay, không chạy initializer lần nữa |
| Chính thread hiện tại đang khởi tạo kiểu | Hoàn tất yêu cầu đệ quy ngay, tiếp tục thực thi |
| Một thread khác đang khởi tạo kiểu | Thread yêu cầu phải chờ quá trình khởi tạo kết thúc rồi kiểm tra lại trạng thái |

Trường hợp thứ hai là nguyên nhân trực tiếp khiến giá trị tạm thời có thể bị quan sát. JVM tránh để một thread chờ chính nó, vì điều đó sẽ làm vòng khởi tạo tự deadlock. Nhưng khi yêu cầu đệ quy được bỏ qua, các field của class vẫn chỉ có giá trị mặc định hoặc giá trị mà initializer đã gán tới thời điểm đó.

Luồng khái quát:

~~~mermaid
flowchart TD
    A["Thread yêu cầu khởi tạo class C"] --> B{"Trạng thái khởi tạo C"}
    B -- "Đã hoàn tất" --> C["Tiếp tục sử dụng C"]
    B -- "Thread hiện tại đang khởi tạo C" --> D["Cho yêu cầu đệ quy hoàn tất"]
    D --> E["Có thể đọc giá trị mặc định hoặc giá trị đã gán một phần"]
    B -- "Thread khác đang khởi tạo C" --> F["Chờ thread khởi tạo"]
    F --> G{"Khởi tạo thành công?"}
    G -- "Có" --> C
    G -- "Không" --> H["Nhận lỗi khởi tạo"]
    B -- "Chưa có thread khởi tạo" --> I["Đánh dấu thread hiện tại là thread khởi tạo"]
    I --> J["Khởi tạo superclass / interface cần thiết"]
    J --> K["Chạy static field initializer và static block"]
    K --> L["Đánh dấu hoàn tất hoặc lỗi"]
~~~

Quy tắc này áp dụng cho class và interface. Tuy nhiên, thứ tự khởi tạo các kiểu cha có khác biệt: khởi tạo class sẽ xử lý superclass và các superinterface khai báo default method theo quy tắc JVM; khởi tạo một interface không tự động khởi tạo các superinterface của nó.

## 3. Ví dụ: hai class khởi tạo vòng

Xét hai class trong cùng package:

~~~java
class Alpha {
    static int early = 7;
    static int fromBeta = Beta.value;
    static int late = 11;
}

class Beta {
    static int value = Alpha.late;
}

public class CircularInitDemo {
    public static void main(String[] args) {
        System.out.println("Alpha.fromBeta = " + Alpha.fromBeta);
        System.out.println("Alpha.early = " + Alpha.early);
        System.out.println("Alpha.late = " + Alpha.late);
        System.out.println("Beta.value = " + Beta.value);
    }
}
~~~

Nếu chạy chương trình từ trạng thái class chưa được khởi tạo, kết quả là:

~~~text
Alpha.fromBeta = 0
Alpha.early = 7
Alpha.late = 11
Beta.value = 0
~~~

Vì sao Beta.value bằng 0 dù Alpha.late cuối cùng bằng 11? Hãy lần theo thứ tự thực thi:

1. Main đọc Alpha.fromBeta. JVM bắt đầu khởi tạo Alpha. Trước khi chạy initializer, các field early, fromBeta và late đều có giá trị mặc định 0.
2. JVM chạy initializer của Alpha theo thứ tự văn bản. Field early được gán 7.
3. Đến field fromBeta, JVM cần đọc Beta.value nên bắt đầu khởi tạo Beta.
4. Trong khi khởi tạo Beta, biểu thức Beta.value đọc Alpha.late.
5. Alpha đang được khởi tạo bởi chính thread hiện tại. Yêu cầu khởi tạo Alpha đệ quy được JVM cho hoàn tất ngay, không chạy lại initializer của Alpha.
6. Field Alpha.late chưa tới lượt gán nên vẫn bằng 0. Beta.value nhận 0 và quá trình khởi tạo Beta hoàn tất.
7. Quay lại Alpha, field fromBeta nhận Beta.value, tức 0.
8. Initializer của Alpha tiếp tục và gán late bằng 11. Alpha hoàn tất khởi tạo.

Giá trị 0 đã được sao chép vào Beta.value và Alpha.fromBeta. Việc Alpha.late được gán 11 sau đó không tự cập nhật hai field này. Đây là một lỗi logic có thể tồn tại lâu dài mà không có exception nào được ném ra.

### 3.1. Vì sao thứ tự khai báo quan trọng?

Nếu đổi thứ tự các field trong Alpha:

~~~java
class Alpha {
    static int early = 7;
    static int late = 11;
    static int fromBeta = Beta.value;
}
~~~

Khi Beta đọc Alpha.late, field này đã được gán 11. Kết quả vòng phụ thuộc có thể khác:

~~~text
Alpha.fromBeta = 11
Alpha.early = 7
Alpha.late = 11
Beta.value = 11
~~~

Thay đổi thứ tự khai báo đã thay đổi hành vi chương trình. Vì vậy, thứ tự static field initializer và static block trong cùng class là một phần quan trọng của ngữ nghĩa, không chỉ là cách trình bày mã nguồn.

## 4. Static initializer và static block chạy theo thứ tự văn bản

JVM thực thi các biểu thức khởi tạo biến static và các khối static theo thứ tự chúng xuất hiện trong thân class. Ví dụ:

~~~java
class Sequence {
    static int first = log("first", 1);

    static {
        log("static block", 2);
    }

    static int third = log("third", 3);

    private static int log(String name, int value) {
        System.out.println(name);
        return value;
    }
}
~~~

Khi Sequence được khởi tạo, thứ tự in là:

~~~text
first
static block
third
~~~

Nếu một trong các biểu thức trên truy cập class khác và tạo ra vòng khởi tạo, class kia có thể đọc được field đã được gán ở các bước trước, nhưng sẽ nhận giá trị mặc định đối với field nằm sau điểm truy cập.

Khi điều tra, hãy đánh dấu thứ tự tất cả khai báo static và khối static trong class, sau đó lần theo từng biểu thức có thể kích hoạt class khác. Đừng chỉ nhìn danh sách field hoặc giả định mọi field được gán xong trước khi static block chạy.

## 5. Phân biệt khởi tạo vòng với constant variable

Không phải mọi lần truy cập static field đều kích hoạt khởi tạo class. Một constant variable là biến final có kiểu nguyên thủy hoặc String, được khởi tạo bằng constant expression. Compiler thường inline giá trị của nó vào class sử dụng.

Ví dụ:

~~~java
class Limits {
    static {
        System.out.println("Limits initialized");
    }

    static final int MAX_RETRIES = 3;
    static final Integer RETRY_COUNT = 3;
}
~~~

Đọc Limits.MAX_RETRIES không tự kích hoạt khởi tạo Limits nếu compiler thay lần đọc bằng hằng số 3. Ngược lại, RETRY_COUNT không phải constant variable vì kiểu của nó là Integer; đọc field này là một active use.

Khi điều tra một vòng khởi tạo, hãy xác định chính xác truy cập nào thật sự kích hoạt class initialization. Một tên class xuất hiện trong source không đủ để kết luận initializer của class đó đã chạy. Dùng javap để kiểm tra bytecode nếu cần xác nhận compiler đã inline hằng số hay sinh instruction getstatic.

## 6. Vòng khởi tạo liên quan đến interface

Interface cũng có static field và static initializer. Field khai báo trong interface mặc định là public static final, nhưng không phải tất cả đều là constant variable. Một field được khởi tạo bằng lời gọi method hoặc biểu thức không phải constant expression vẫn cần quá trình khởi tạo interface.

Ví dụ:

~~~java
interface Left {
    int VALUE = Right.VALUE + 1;
}

interface Right {
    int VALUE = Left.VALUE + 1;
}
~~~

Các field trên không phải constant variable vì giá trị của chúng phụ thuộc vào field không phải constant variable ở interface kia. Khi truy cập một field để bắt đầu khởi tạo, interface còn lại có thể được khởi tạo theo cùng cơ chế đệ quy. Nếu cùng thread quay lại interface đang khởi tạo, yêu cầu đệ quy được cho hoàn tất; giá trị được đọc có thể là giá trị mặc định.

Có hai quy tắc interface cần nhớ:

- Khởi tạo trực tiếp interface không tự khởi tạo các superinterface của nó.
- Khởi tạo class sẽ khởi tạo các superinterface có khai báo default method trước khi chạy initializer của class.

Do đó, khi lần theo vòng phụ thuộc giữa class và interface, hãy xác định thao tác active use và thứ tự khởi tạo thực tế. Đừng suy luận rằng chỉ vì một interface extends interface khác thì initializer của interface cha luôn chạy trước.

## 7. Giá trị tạm thời và an toàn khi có nhiều thread

Cần phân biệt hai tình huống:

**Cùng một thread đang khởi tạo class:** nếu đường gọi quay lại class đó, JVM không chờ và không chạy lại initializer. Code có thể đọc field đang ở trạng thái mặc định hoặc đã được gán một phần. Đây là trường hợp trong ví dụ Alpha/Beta.

**Một thread khác yêu cầu sử dụng class:** nếu class đang được thread khác khởi tạo, thread yêu cầu phải chờ cho đến khi quá trình khởi tạo hoàn tất hoặc thất bại. Khi khởi tạo thành công, các thread tiếp tục active use sẽ quan sát trạng thái đã được thiết lập bởi quá trình khởi tạo.

Cơ chế đồng bộ khởi tạo class tạo ra bảo đảm visibility cho các thao tác sử dụng class sau khi khởi tạo hoàn tất. Vì vậy, không nên nhầm trường hợp thread khác chờ khởi tạo với vòng đệ quy trong cùng thread.

Tuy nhiên, vẫn có thể tự tạo lỗi visibility nếu static initializer làm rò rỉ tham chiếu tới một object hoặc trạng thái đang được thiết lập sang một kênh khác trước khi hoàn tất. Ví dụ, initializer đăng ký một callback với một registry dùng chung, rồi tiếp tục thay đổi object sau khi đã đăng ký. Thread khác có thể gọi callback thông qua registry trước khi toàn bộ cấu hình sẵn sàng. Quy tắc chờ class initialization không bảo vệ mọi đường truy cập gián tiếp như vậy.

### 7.1. Không khởi chạy thread rồi chờ nó đọc class đang khởi tạo

Một mẫu nguy hiểm là khởi chạy thread mới từ static initializer rồi gọi join:

~~~java
class StartupState {
    static final String STATUS = initialize();

    private static String initialize() {
        Thread worker = new Thread(
            () -> System.out.println(StartupState.STATUS),
            "startup-reader"
        );

        worker.start();

        try {
            worker.join();
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }

        return "ready";
    }
}
~~~

Luồng có thể bị deadlock:

1. Thread chính đang khởi tạo StartupState và thực thi initialize().
2. initialize() tạo worker rồi chờ worker kết thúc bằng join().
3. Worker đọc StartupState.STATUS. Vì một thread khác đang khởi tạo StartupState, worker phải chờ khởi tạo hoàn tất.
4. Thread chính chỉ hoàn tất khởi tạo sau khi initialize() trả về, nhưng nó đang chờ worker.

Không thread nào có thể tiến lên. Hãy tránh chờ thread khác trong static initializer nếu thread đó có thể truy cập class đang được khởi tạo.

### 7.2. Vòng khởi tạo giữa hai thread có thể tạo deadlock

Một tình huống khác xảy ra khi hai thread bắt đầu khởi tạo hai class khác nhau cùng lúc:

- Thread T1 bắt đầu khởi tạo Alpha; initializer của Alpha cần Beta.
- Thread T2 bắt đầu khởi tạo Beta; initializer của Beta cần Alpha.
- T1 phải chờ Beta do T2 đang khởi tạo.
- T2 phải chờ Alpha do T1 đang khởi tạo.

Đây là deadlock trong quá trình khởi tạo class. Không nhất thiết có một Java synchronized block rõ ràng trong source; việc chờ trạng thái khởi tạo do JVM quản lý. Vì vậy, công cụ phát hiện deadlock dựa trên monitor thông thường có thể không giải thích đầy đủ tình huống này.

Thread dump thường là bằng chứng quan trọng: tìm các thread đang ở trong hoặc chờ hoàn tất các static initializer, thường được biểu diễn bằng method <clinit>. Đối chiếu các class mà từng initializer đang truy cập để xác định chu trình phụ thuộc.

## 8. Điều gì xảy ra nếu static initializer ném exception?

Khởi tạo vòng không nhất thiết gây exception. Nó có thể hoàn tất bình thường với các giá trị sai do đọc quá sớm. Nhưng nếu một biểu thức static initializer ném exception, class có thể chuyển sang trạng thái erroneous.

Ví dụ:

~~~java
class BrokenConfig {
    static final int VALUE = load();

    private static int load() {
        throw new IllegalStateException("configuration unavailable");
    }
}
~~~

Nếu quá trình khởi tạo kết thúc bất thường:

- JVM đánh dấu class là đã khởi tạo lỗi.
- Nếu exception ban đầu không phải Error, lần khởi tạo đầu tiên thường nhận ExceptionInInitializerError bọc nguyên nhân.
- Các lần active use tiếp theo có thể nhận NoClassDefFoundError vì JVM không thử chạy lại initializer của class đó trong cùng định nghĩa runtime.

Điều này khác với vòng khởi tạo đọc giá trị mặc định: class có thể được đánh dấu khởi tạo thành công dù field đã nhận giá trị không mong muốn. Do đó, chỉ kiểm tra log exception là chưa đủ; cần kiểm tra kết quả các field và thứ tự initializer.

## 9. Dùng javap để tìm vòng phụ thuộc

Compiler thường sinh một method đặc biệt tên <clinit> cho các biểu thức khởi tạo static và static block. Dùng javap để xem method này:

~~~shell
javap -c -p -v build/classes/com/example/Alpha.class
javap -c -p -v build/classes/com/example/Beta.class
~~~

Trong output, tìm phần:

- Method <clinit> để xem mã khởi tạo static.
- getstatic để xác định field static nào được đọc.
- putstatic để xác định field static nào được ghi.
- invokestatic nếu initializer gọi method hỗ trợ khởi tạo.
- Constant pool để xác định class và field được tham chiếu.

Ví dụ rút gọn:

~~~text
static {};
  Code:
     0: bipush        7
     2: putstatic     #...  // early:I
     5: getstatic     #...  // Beta.value:I
     8: putstatic     #...  // fromBeta:I
    11: bipush        11
    13: putstatic     #...  // late:I
    16: return
~~~

Đây là dạng minh họa cho Alpha. Nó cho thấy field early được gán trước khi đọc Beta.value, còn late chỉ được gán sau thao tác đó. Khi xem class thật, offset và instruction có thể khác tùy compiler.

Tạo sơ đồ phụ thuộc từ các lệnh getstatic và lời gọi method trong <clinit>. Một chu trình như Alpha → Beta → Alpha là dấu hiệu cần kiểm tra thứ tự field và giá trị có thể được đọc trong lần quay lại.

## 10. Quan sát quá trình khởi tạo ở runtime

Trên HotSpot JDK 9 trở lên, có thể bật unified logging để quan sát sự kiện khởi tạo class:

~~~shell
java -Xlog:class+init=info -cp build/classes com.example.CircularInitDemo
~~~

Nếu cần mức chi tiết cao hơn, có thể thử:

~~~shell
java -Xlog:class+init=trace -cp build/classes com.example.CircularInitDemo
~~~

Mức trace có thể tạo nhiều log; chỉ bật trong thời gian điều tra và lưu output có kiểm soát. Cú pháp logging và chi tiết sự kiện phụ thuộc phiên bản HotSpot.

Khi ứng dụng đang chạy hoặc bị treo, lấy thread dump:

~~~shell
jcmd <pid> Thread.print -l
~~~

Tìm các dấu hiệu:

- Thread có stack đi qua static initializer, thể hiện bằng <clinit>.
- Một thread đang khởi tạo class A và chờ class B.
- Thread khác đang khởi tạo B và chờ A.
- Main thread chờ worker trong khi worker chờ class đang được main thread khởi tạo.
- Các thread khác không tiến triển vì đang chờ quá trình khởi tạo hoàn tất.

Không nên chỉ dựa vào tên thread state để kết luận. Đọc call stack và quan hệ phụ thuộc giữa class mới xác định được vòng chờ.

## 11. Cách thiết kế để tránh khởi tạo vòng

Khởi tạo static nên đơn giản, có thứ tự rõ ràng và ít phụ thuộc vào class khác. Một số cách thiết kế hữu ích:

1. **Tránh gọi qua lại giữa static initializer.** Không để initializer của A đọc giá trị được tạo bởi initializer của B nếu B cũng phụ thuộc A.
2. **Tách dữ liệu bất biến khỏi logic khởi tạo.** Đưa giá trị mặc định hoặc hằng số thực sự vào nơi không tạo vòng gọi.
3. **Dùng một điểm điều phối khởi tạo.** Một bootstrap method hoặc composition root có thể tạo các thành phần theo thứ tự rõ ràng sau khi class đã được nạp.
4. **Không thực hiện I/O hoặc chờ thread trong static initializer.** Đọc file, gọi mạng, lấy secret hoặc chờ executor có thể kéo dài thời gian khởi tạo và tạo deadlock.
5. **Tránh rò rỉ tham chiếu sớm.** Chỉ đăng ký callback, listener hoặc object dùng chung sau khi cấu hình của nó đã hoàn tất.
6. **Dùng lazy holder khi phù hợp.** Idiom initialization-on-demand holder cho phép trì hoãn khởi tạo một instance cho tới khi thật sự cần, đồng thời tận dụng bảo đảm đồng bộ của class initialization.

Ví dụ lazy holder:

~~~java
public final class ClientProvider {
    private ClientProvider() {}

    private static class Holder {
        static final Client INSTANCE = createClient();
    }

    public static Client get() {
        return Holder.INSTANCE;
    }

    private static Client createClient() {
        return new Client();
    }
}
~~~

Class Holder chỉ được khởi tạo khi get() truy cập Holder.INSTANCE lần đầu. JVM bảo đảm việc khởi tạo class an toàn giữa các thread. Tuy nhiên, lazy holder không tự giải quyết được vòng phụ thuộc nếu createClient() lại truy cập ngược vào ClientProvider hoặc một class khác có chu trình khởi tạo.

Với cấu hình phụ thuộc môi trường, thường tốt hơn nếu tạo object trong giai đoạn bootstrap có kiểm soát thay vì đọc file hoặc gọi dịch vụ bên ngoài ngay trong static initializer.

## 12. Quy trình điều tra giá trị static bị sai

Khi một static field có giá trị mặc định ngoài dự kiến, hãy thực hiện lần lượt:

1. Xác định class khai báo field và thao tác active use đầu tiên.
2. Liệt kê static field initializer và static block theo thứ tự văn bản.
3. Tìm các lệnh gọi method hoặc truy cập field có thể khởi tạo class khác.
4. Vẽ đồ thị phụ thuộc giữa các class và interface; tìm đường đi quay lại kiểu đang khởi tạo.
5. Xác định thread thực hiện mỗi bước. Nếu cùng thread quay lại class đang khởi tạo, kiểm tra field đã gán tới đâu.
6. Dùng javap để xem <clinit>, getstatic, putstatic và invokestatic.
7. Dùng -Xlog:class+init và thread dump để đối chiếu thứ tự thực tế.
8. Kiểm tra class loader nếu có nhiều định nghĩa cùng tên; mỗi class runtime có trạng thái khởi tạo riêng.

Một bảng theo dõi đơn giản giúp tránh bỏ sót:

| Thời điểm | Thread | Hành động | Giá trị có thể quan sát |
|---|---|---|---|
| 1 | T1 | Bắt đầu Alpha | Alpha.early=0, Alpha.late=0 |
| 2 | T1 | Gán Alpha.early=7 | Alpha.early=7 |
| 3 | T1 | Truy cập Beta.value, bắt đầu Beta | Beta.value=0 |
| 4 | T1 | Beta đọc Alpha.late qua yêu cầu đệ quy | Alpha.late=0 |
| 5 | T1 | Gán Beta.value=0 | Beta.value=0 |
| 6 | T1 | Gán Alpha.fromBeta=0 | Alpha.fromBeta=0 |
| 7 | T1 | Gán Alpha.late=11 | Alpha.late=11 |
| 8 | T1 | Alpha hoàn tất | Các giá trị static ổn định theo kết quả initializer |

Bảng này tương ứng với ví dụ Alpha/Beta ở mục 3. Nó cho thấy một field đã được gán sau đó không tự sửa lại những field khác đã nhận giá trị tạm thời.

## 13. Ghi nhớ

- Mọi static field có giá trị mặc định trước khi các biểu thức khởi tạo và static block chạy.
- Các initializer trong cùng class chạy theo thứ tự văn bản.
- Khi cùng thread yêu cầu khởi tạo lại class đang được chính nó khởi tạo, JVM cho yêu cầu đệ quy hoàn tất ngay.
- Đường gọi quay lại có thể đọc giá trị mặc định hoặc giá trị đã gán một phần; giá trị đọc sớm có thể được lưu lại và không tự cập nhật.
- Thread khác yêu cầu active use của class đang được khởi tạo phải chờ quá trình đó hoàn tất.
- Khởi tạo vòng giữa hai thread có thể tạo deadlock; static initializer không nên chờ thread có khả năng truy cập ngược class đang khởi tạo.
- Dùng javap để đọc <clinit>, getstatic và putstatic; dùng unified logging và thread dump để quan sát thứ tự runtime.
- Tránh static initializer có phụ thuộc chéo, I/O, chờ thread hoặc rò rỉ object trước khi cấu hình hoàn tất.

Khi gặp một static field mang giá trị mặc định dù initializer của class đã chạy xong, hãy kiểm tra xem field đó có bị đọc trong một vòng khởi tạo cùng thread hay không. Lần theo thứ tự gán và class phụ thuộc thường giải thích được vì sao một giá trị tạm thời đã trở thành trạng thái cuối cùng của ứng dụng.

