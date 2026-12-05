# Ngữ nghĩa trường `final` sau khi hàm tạo hoàn tất

## 1. Bối cảnh và mục tiêu

Trong Java, từ khóa `final` thường được học như một quy tắc ở mức ngôn ngữ: trường `final` chỉ được gán một lần. Nhưng khi nhiều luồng cùng truy cập một đối tượng, `final` còn có **ngữ nghĩa đặc biệt trong Java Memory Model (JMM)**. Nếu trường được gán đúng trong hàm tạo và đối tượng không thoát ra ngoài trước khi hàm tạo kết thúc, luồng khác nhìn thấy đối tượng sau khi nó được khởi tạo hoàn chỉnh sẽ thấy giá trị được thiết lập cho các trường `final`.

Quy tắc này được đưa vào Java từ Java 5 và vẫn là nền tảng của thiết kế đối tượng bất biến trong Java hiện đại. Nó giúp bảo vệ trạng thái đã khởi tạo của đối tượng ngay cả trong một số tình huống tham chiếu được truyền giữa các luồng mà không có cơ chế đồng bộ thông thường. Tuy vậy, `final` không thay thế mọi hình thức safe publication và không làm các trường có thể thay đổi trở nên thread-safe.

Sau bài học, bạn có thể:

- Giải thích `freeze action` xảy ra khi hàm tạo ghi trường `final` kết thúc.
- Phân biệt bảo đảm dành riêng cho trường `final` với quan hệ `happens-before` thông thường.
- Hiểu vì sao trường `final` được khởi tạo đúng có thể được đọc chính xác dù tham chiếu được công bố bằng một data race.
- Nhận diện lỗi khi `this` thoát ra khỏi hàm tạo trước khi khởi tạo hoàn tất.
- Phân biệt trường `final`, đối tượng được tham chiếu bởi trường `final`, và trạng thái thay đổi sau khi hàm tạo kết thúc.
- Chọn cách công bố đối tượng an toàn bằng `volatile`, `synchronized` hoặc các cơ chế đồng thời phù hợp.

## 2. `final` ở cấp trường và ngữ nghĩa trong JMM

Một trường instance `final` được gán một lần trong quá trình khởi tạo:

~~~java
final class ServerConfig {
    private final String host;
    private final int port;

    ServerConfig(String host, int port) {
        this.host = host;
        this.port = port;
    }

    String host() {
        return host;
    }

    int port() {
        return port;
    }
}
~~~

Ở mức ngôn ngữ, trình biên dịch kiểm tra trường `final` được gán đúng một lần trước khi hàm tạo kết thúc. Ở mức bộ nhớ, JMM còn quy định cách những luồng khác quan sát các giá trị đó sau khi đối tượng được khởi tạo.

JMM gọi thời điểm hoàn tất việc ghi trường `final` trong hàm tạo là **freeze action** (*hành động đóng băng*). Với lớp đối tượng thông thường, freeze action của trường `final` xảy ra khi hàm tạo ghi trường đó kết thúc, dù kết thúc bình thường hay bằng ngoại lệ. Nếu một hàm tạo gọi hàm tạo khác và hàm được gọi ghi trường `final`, freeze action tương ứng xảy ra khi hàm tạo được gọi kết thúc.

Hãy hình dung trình tự:

~~~text
new ServerConfig("api.example", 443)
             |
             v
       Chạy constructor
             |
             +--> ghi final host
             |
             +--> ghi final port
             |
             v
       Constructor kết thúc
             |
             v
       Freeze action cho final fields
             |
             v
       Đối tượng được công bố cho luồng khác
~~~

Freeze action không phải một lệnh Java mà lập trình viên gọi. Đây là khái niệm trong đặc tả bộ nhớ để xác định những bảo đảm khi luồng khác đọc trường `final`.

## 3. Bảo đảm đọc trường `final` sau khi đối tượng khởi tạo hoàn chỉnh

Xét ví dụ:

~~~java
final class Config {
    final int timeout;
    int retryCount;

    Config() {
        timeout = 30;
        retryCount = 3;
    }
}
~~~

Giả sử một luồng tạo đối tượng bằng `new Config()`, sau khi constructor kết thúc mới ghi tham chiếu vào một biến chia sẻ. Nếu luồng đọc thấy tham chiếu đó, JMM bảo đảm nó thấy giá trị khởi tạo đúng của trường `timeout`: `30`.

Nếu tham chiếu được truyền bằng một cách không tạo quan hệ `happens-before` thông thường, trường không phải `final` như `retryCount` vẫn có thể được đọc thành giá trị mặc định `0`. Đây là điểm khác biệt quan trọng: **ngữ nghĩa đặc biệt của `final` không tự mở rộng thành bảo đảm visibility cho mọi trường trong đối tượng**.

Ví dụ theo mô hình được JLS mô tả:

~~~java
final class FinalFieldExample {
    final int x;
    int y;

    static FinalFieldExample shared;

    FinalFieldExample() {
        x = 3;
        y = 4;
    }

    static void writer() {
        shared = new FinalFieldExample();
    }

    static void reader() {
        FinalFieldExample value = shared;
        if (value != null) {
            int finalValue = value.x; // Được bảo đảm là 3
            int normalValue = value.y; // Có thể thấy 0 nếu không có HB
            System.out.println(finalValue + ", " + normalValue);
        }
    }
}
~~~

Đây là ví dụ minh họa ngữ nghĩa JMM, **không phải mẫu công bố đối tượng nên dùng trong ứng dụng**. `shared` là trường thường, nên việc truyền tham chiếu giữa hai luồng có data race. Nếu luồng đọc thấy tham chiếu sau khi constructor kết thúc, `x` vẫn có bảo đảm đặc biệt; `y` không có bảo đảm visibility tương tự.

Kết quả quan trọng không phải là một chương trình chắc chắn sẽ in `3, 0`. Nó có thể in `3, 4`; điều cần nhớ là JMM **không cho phép trường `final` được đọc thành giá trị mặc định nếu các điều kiện của final-field semantics được đáp ứng**, trong khi trường thường không có cùng bảo đảm nếu thiếu quan hệ đồng bộ.

## 4. Freeze action và phạm vi bảo đảm

Đặc tả JMM mô tả ngữ nghĩa trường `final` bằng các quan hệ giữa:

- **Write:** thao tác ghi trường hoặc dữ liệu trong constructor.
- **Freeze:** hành động đóng băng trường `final` khi constructor kết thúc.
- **Read final:** luồng khác đọc trường `final`.
- **Dereference chain:** quan hệ truy cập tiếp theo thông qua tham chiếu đọc được từ trường `final`.

Không cần tự mô phỏng các quan hệ hình thức này trong mã ứng dụng. Có thể dùng quy tắc thực hành sau:

1. Gán trường `final` trong constructor của đối tượng.
2. Hoàn tất khởi tạo các đối tượng hoặc mảng mà trường `final` trỏ tới trước khi constructor kết thúc.
3. Không để tham chiếu `this` thoát ra ngoài trước khi constructor kết thúc.
4. Khi luồng khác nhận được tham chiếu sau khi đối tượng khởi tạo hoàn chỉnh, nó thấy giá trị đúng của trường `final` và trạng thái khởi tạo tương ứng của các đối tượng/mảng được tham chiếu qua trường đó.
5. Những thay đổi xảy ra sau freeze action không được bảo vệ bởi chính bảo đảm khởi tạo này.

### Bảo đảm mở rộng tới đối tượng được tham chiếu

JMM không chỉ bảo vệ giá trị tham chiếu của trường `final`. Nếu trường `final` trỏ tới một đối tượng hoặc mảng, các giá trị đã được ghi vào đối tượng/mảng đó trước freeze action cũng được bảo đảm quan sát ở trạng thái khởi tạo tương ứng khi luồng khác đi qua tham chiếu `final`.

Ví dụ:

~~~java
final class RoutingTable {
    final int[] weights;

    RoutingTable() {
        weights = new int[3];
        weights[0] = 10;
        weights[1] = 20;
        weights[2] = 30;
    }
}
~~~

Nếu một luồng khác nhận được tham chiếu tới `RoutingTable` sau khi constructor hoàn tất, nó thấy trường `weights` trỏ tới mảng đã được tạo và các giá trị `10`, `20`, `30` được ghi trước freeze action.

Tuy nhiên, điều đó **không làm mảng trở thành bất biến**. Một luồng vẫn có thể sửa `weights[0]` sau constructor; thay đổi sau freeze không tự được đồng bộ bởi trường `final`.

## 5. Trường `final` không đồng nghĩa đối tượng bất biến hoàn toàn

`final` trên trường tham chiếu chỉ ngăn gán lại tham chiếu sau khi đã khởi tạo:

~~~java
final class UserGroup {
    private final List<String> members;

    UserGroup(List<String> initialMembers) {
        this.members = new ArrayList<>(initialMembers);
    }

    void add(String name) {
        members.add(name); // Hợp lệ: tham chiếu final, đối tượng List vẫn mutable
    }
}
~~~

Lệnh `members = anotherList` sau khi constructor kết thúc không hợp lệ, nhưng `members.add(...)` vẫn hợp lệ. `final` bảo vệ **liên kết tham chiếu**, không tự cấm sửa trạng thái của đối tượng được tham chiếu.

Nếu muốn một đối tượng cấu hình bất biến thực sự:

- Dùng trường `private final`.
- Sao chép dữ liệu đầu vào để không giữ tham chiếu mutable do caller sở hữu.
- Không trả trực tiếp mảng hoặc collection mutable nội bộ.
- Trả bản sao hoặc view không sửa đổi phù hợp.
- Không cung cấp phương thức thay đổi trạng thái sau constructor.

Ví dụ:

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Objects;

public final class AccessPolicy {
    private final String resource;
    private final List<String> roles;

    public AccessPolicy(String resource, List<String> roles) {
        this.resource = Objects.requireNonNull(resource, "resource");
        Objects.requireNonNull(roles, "roles");
        this.roles = Collections.unmodifiableList(
                new ArrayList<>(roles));
    }

    public String resource() {
        return resource;
    }

    public List<String> roles() {
        return roles;
    }
}
~~~

`new ArrayList<>(roles)` tạo bản sao độc lập; `unmodifiableList` ngăn người gọi sửa danh sách qua tham chiếu trả về. Đây là một thiết kế bất biến nông phù hợp vì phần tử trong danh sách là `String` bất biến. Nếu phần tử là đối tượng mutable, cần xem xét sao chép sâu hoặc dùng kiểu phần tử bất biến.

## 6. Vì sao `this` không được thoát ra trong constructor?

Final-field semantics dựa trên việc đối tượng được khởi tạo hoàn chỉnh trước khi luồng khác quan sát nó. Nếu constructor công bố `this` trước khi gán hết trường `final`, một luồng khác có thể nhận được tham chiếu tới đối tượng **khi constructor vẫn đang chạy**. Khi đó không thể dựa vào bảo đảm thông thường sau freeze action.

Ví dụ không an toàn:

~~~java
final class UnsafeConfig {
    static volatile UnsafeConfig shared;

    final int port;

    UnsafeConfig() {
        shared = this; // this thoát ra trước khi constructor hoàn tất
        port = 8080;
    }
}
~~~

Luồng khác có thể đọc `shared` ngay sau phép gán volatile nhưng trước khi `port = 8080` chạy. Việc dùng `volatile` cho `shared` không cứu được lỗi này: phép ghi volatile xảy ra **trước** phép gán `port`, nên không công bố phép ghi `port` đi sau nó.

Một số cách làm khiến `this` thoát sớm:

- Gán `this` vào trường `static` hoặc registry toàn cục trong constructor.
- Đăng ký listener/callback bằng `this` khi constructor chưa hoàn tất.
- Khởi chạy thread hoặc gửi task cho executor truyền `this` trước khi khởi tạo xong.
- Gọi phương thức có thể bị override từ constructor, nếu phương thức đó làm lộ tham chiếu hoặc cho phép mã ngoài truy cập đối tượng khi lớp con chưa khởi tạo xong.

### Cách sửa: hoàn tất constructor trước, công bố sau

~~~java
final class SafeConfig {
    final int port;

    SafeConfig() {
        port = 8080;
    }
}

final class ConfigRegistry {
    private static volatile SafeConfig shared;

    static void install() {
        SafeConfig completed = new SafeConfig();
        shared = completed; // Công bố sau khi constructor hoàn tất
    }

    static SafeConfig current() {
        return shared;
    }
}
~~~

Ở đây, `volatile` giúp công bố đối tượng theo quy tắc `happens-before`: ghi vào `shared` xảy ra trước lần đọc volatile tương ứng. Các thao tác khởi tạo trong constructor xảy ra trước phép ghi volatile, vì vậy luồng đọc thấy tham chiếu cũng thấy những ghi trước đó, bao gồm cả trường thường.

Đối với ứng dụng nhiều luồng, hãy chọn một cơ chế công bố rõ ràng như trường `volatile`, khóa `synchronized`, trường `final static` được khởi tạo trong quá trình khởi tạo lớp, hoặc cơ chế truyền task của thư viện `java.util.concurrent` có hợp đồng bộ nhớ phù hợp.

## 7. So sánh final-field semantics với `volatile` và `synchronized`

Ba cơ chế có mục tiêu liên quan nhưng hợp đồng khác nhau:

| Cơ chế | Bảo đảm chính | Không tự bảo đảm |
| --- | --- | --- |
| Trường instance `final` được gán đúng trong constructor | Giá trị trường `final` được đọc đúng sau khi đối tượng khởi tạo hoàn chỉnh; trạng thái khởi tạo qua tham chiếu `final` cũng được bảo vệ theo JMM. | Visibility của mọi trường thường; an toàn cho thay đổi sau constructor; công bố `this` sớm. |
| Trường `volatile` | Ghi volatile đồng bộ với các lần đọc volatile tiếp theo của cùng trường; tạo visibility/order cho các thao tác trước phép ghi. | Tính nguyên tử của chuỗi thao tác như `count++`; bất biến nhiều trường nếu không có thiết kế phù hợp. |
| Khối/phương thức `synchronized` | Loại trừ tương hỗ trên cùng monitor và quan hệ happens-before giữa unlock và lock tiếp theo. | Tự bảo vệ code truy cập cùng trạng thái nếu các đường truy cập không dùng cùng monitor. |

Ví dụ `volatile` phù hợp cho một cờ trạng thái đơn giản:

~~~java
final class WorkerControl {
    private volatile boolean stopped;

    void requestStop() {
        stopped = true;
    }

    void runLoop() {
        while (!stopped) {
            doWork();
        }
    }

    private void doWork() {
        // Một bước công việc
    }
}
~~~

Nếu `stopped` chỉ là tín hiệu đọc/ghi độc lập, `volatile` là phù hợp. Nếu cần cập nhật đồng thời nhiều trường như `balance` và `version` theo một bất biến, hãy dùng khóa hoặc một cấu trúc atomic/đồng thời có thao tác phù hợp.

**Không khai báo một trường vừa `final` vừa `volatile`**: hai modifier này không thể kết hợp cho cùng một trường vì một bên yêu cầu không gán lại sau khởi tạo, bên kia dành cho biến có thể thay đổi và được đồng bộ qua volatile access.

## 8. Những thay đổi sau constructor không nằm trong bảo đảm khởi tạo

JMM cho phép tối ưu hóa mạnh việc đọc trường `final`. Bảo đảm final-field semantics hướng tới giá trị được ghi trong quá trình khởi tạo, không phải một giao thức cập nhật giá trị sau đó.

Đừng thiết kế hệ thống dựa trên việc sửa trường `final` bằng reflection để cập nhật cấu hình khi ứng dụng đang chạy. JLS có mô tả một số trường hợp đặc biệt như deserialization và các cơ chế implementation-dependent, nhưng đây không phải cách cập nhật trạng thái ứng dụng thông thường. Việc thay đổi trường `final` sau constructor có nhiều giới hạn và có thể không được các lần đọc quan sát theo cách mong đợi, đặc biệt với constant variable được thay thế ngay tại thời điểm biên dịch.

Nếu trạng thái cần thay đổi theo thời gian:

- Dùng trường thường cùng cơ chế đồng bộ phù hợp.
- Dùng `volatile` cho một giá trị độc lập cần visibility.
- Dùng `AtomicInteger`, `AtomicReference` hoặc lớp trong `java.util.concurrent` khi thao tác atomic phù hợp.
- Dùng đối tượng bất biến mới và thay thế tham chiếu qua một trường `volatile`/cơ chế đồng bộ nếu muốn giữ mô hình cấu hình bất biến.

Mẫu thay thế cấu hình bằng snapshot:

~~~java
final class FeatureConfig {
    final boolean enabled;
    final int maxRequests;

    FeatureConfig(boolean enabled, int maxRequests) {
        this.enabled = enabled;
        this.maxRequests = maxRequests;
    }
}

final class FeatureSwitch {
    private volatile FeatureConfig current =
            new FeatureConfig(false, 100);

    FeatureConfig snapshot() {
        return current;
    }

    void update(boolean enabled, int maxRequests) {
        current = new FeatureConfig(enabled, maxRequests);
    }
}
~~~

Mỗi `FeatureConfig` được khởi tạo hoàn chỉnh với các trường `final`; việc thay snapshot được công bố qua trường `volatile`. Luồng đọc nhận một cấu hình nhất quán của từng phiên bản mà không cần sửa các trường `final` của đối tượng đang được sử dụng.

## 9. Constructor chaining và kế thừa

Khi constructor gọi constructor khác trong cùng lớp bằng `this(...)`, trường `final` có thể được gán trong constructor được gọi. JMM quy định freeze action tương ứng xảy ra khi constructor thực hiện việc ghi trường kết thúc. Trong thiết kế thông thường, hãy tập trung vào quy tắc thực hành: **không công bố đối tượng trước khi chuỗi khởi tạo hoàn tất**.

Với kế thừa, constructor của lớp cha chạy trước phần khởi tạo của lớp con. Nếu constructor lớp cha gọi một phương thức có thể override, phiên bản của lớp con có thể chạy trong lúc các trường của lớp con chưa được gán. Vì vậy, tránh gọi phương thức có thể override từ constructor, nhất là khi phương thức đó đọc trường `final` của lớp con hoặc công bố `this`.

Ví dụ:

~~~java
class Base {
    Base() {
        initialize(); // Gọi phương thức override trong constructor
    }

    void initialize() {
    }
}

final class Child extends Base {
    private final String name;

    Child() {
        name = "ready";
    }

    @Override
    void initialize() {
        // Có thể chạy trước khi Child.name được gán.
        System.out.println(name);
    }
}
~~~

Trong quá trình tạo `Child`, constructor `Base` có thể gọi `Child.initialize()` trước khi phần thân constructor `Child` gán `name`. Lúc đó trường `name` chưa có giá trị mà lập trình viên mong đợi. Đây là vấn đề thứ tự khởi tạo trong cùng luồng; nếu phương thức còn làm lộ `this` cho luồng khác, nó cũng có thể phá điều kiện công bố an toàn.

## 10. Quy trình rà soát lớp có trường `final`

Khi review một lớp được chia sẻ giữa nhiều luồng, hãy kiểm tra:

1. **Mọi trường trạng thái bất biến có được khai báo `private final` không?** Không phải mọi trường đều cần `final`, nhưng trạng thái cấu hình/định danh không đổi nên ưu tiên.
2. **Mỗi trường `final` được gán trong constructor hoàn tất không?** Kiểm tra cả constructor overload và đường khởi tạo khác.
3. **Constructor có để `this` thoát ra không?** Tìm đăng ký listener, callback, ghi vào biến static, khởi tạo thread/task và gọi phương thức override.
4. **Các tham chiếu đầu vào có mutable không?** Nếu có, sao chép trước khi lưu vào trường `final`.
5. **Getter có trả ra cấu trúc mutable nội bộ không?** Trả bản sao hoặc view không sửa đổi nếu cần bảo vệ tính bất biến.
6. **Đối tượng được công bố bằng cách nào?** Dùng `volatile`, `synchronized`, class initialization hoặc API concurrent có hợp đồng phù hợp khi cần visibility cho toàn bộ trạng thái.
7. **Có trường thường bị đọc/ghi sau constructor không?** Final-field semantics không bảo vệ các lần cập nhật đó.

Một lớp có toàn bộ trường `final` vẫn có thể không an toàn nếu nó để `this` thoát ra trước khi khởi tạo hoàn tất, hoặc chứa một đối tượng mutable bị chia sẻ và thay đổi không đồng bộ.

## 11. Bài tập tự kiểm tra

**Câu 1.** Một lớp gán `final int id = 10` trong constructor. Sau khi constructor kết thúc, luồng khác nhìn thấy tham chiếu tới đối tượng qua một biến chia sẻ không đồng bộ. Giá trị `id` có thể bị đọc thành `0` không?

**Đáp án:** Nếu đối tượng không thoát ra trước khi constructor hoàn tất và luồng đọc chỉ nhận được tham chiếu sau khi khởi tạo hoàn chỉnh, final-field semantics bảo đảm trường `id` có giá trị `10`.

**Câu 2.** Constructor gán `final int id = 10` và `int status = 1`. Không có quan hệ happens-before khi công bố tham chiếu. JMM có bảo đảm cả hai trường được đọc đúng không?

**Đáp án:** `id` được bảo đảm theo final-field semantics; `status` là trường thường nên không có cùng bảo đảm visibility nếu thiếu cơ chế đồng bộ.

**Câu 3.** Vì sao `final List<String> names` không đồng nghĩa danh sách không thể thay đổi?

**Đáp án:** `final` chỉ ngăn gán lại tham chiếu `names`. Đối tượng `List` vẫn có thể mutable và cho phép `add`, `remove` nếu implementation hỗ trợ.

**Câu 4.** Constructor thực hiện `shared = this` rồi mới gán `final int port = 8080`. Điều gì sai?

**Đáp án:** `this` thoát ra khi constructor chưa hoàn tất. Luồng khác có thể đọc đối tượng trước freeze action; không thể dựa vào bảo đảm khởi tạo thông thường của trường `final`.

**Câu 5.** Ghi một tham chiếu vào trường `volatile` trước khi gán các trường `final` có công bố những phép ghi diễn ra sau nó không?

**Đáp án:** Không. Quan hệ release/acquire của volatile chỉ công bố các thao tác xảy ra trước phép ghi volatile, không bao gồm những phép ghi sau đó.

**Câu 6.** Một trường `final int[] values` được gán một mảng đã điền dữ liệu trong constructor. Luồng khác có thể thấy dữ liệu ban đầu trong mảng không?

**Đáp án:** Có, nếu điều kiện final-field semantics được đáp ứng; trạng thái khởi tạo của mảng được tham chiếu qua trường `final` cũng được bảo vệ. Những sửa đổi mảng sau constructor vẫn cần cơ chế đồng bộ riêng.

**Câu 7.** Có nên sửa trường `final` bằng reflection để cập nhật cấu hình đang được các luồng sử dụng không?

**Đáp án:** Không. Đây không phải cơ chế cập nhật trạng thái thông thường và chịu các giới hạn tối ưu hóa/ngữ nghĩa. Dùng đối tượng cấu hình bất biến mới rồi công bố qua `volatile` hoặc cơ chế đồng bộ phù hợp.

## Ghi nhớ

JMM tạo một **freeze action** cho trường `final` khi constructor ghi trường kết thúc. Nếu trường được gán đúng trong constructor và đối tượng không thoát ra trước khi khởi tạo hoàn chỉnh, luồng khác nhận được tham chiếu sau thời điểm đó sẽ thấy giá trị `final` đã thiết lập; bảo đảm còn bao phủ trạng thái khởi tạo của đối tượng/mảng được tham chiếu qua trường `final`. Điều này không biến mọi trường thường thành visible, không bảo vệ thay đổi sau constructor và không làm đối tượng mutable trở thành immutable. Hãy giữ `this` trong constructor, sao chép dữ liệu mutable khi cần, và công bố đối tượng bằng `volatile`, `synchronized` hoặc API đồng thời phù hợp để có hợp đồng visibility rõ ràng cho toàn bộ trạng thái.

### Tài liệu tham khảo

- [Java Language Specification, mục 17.5 — `final` Field Semantics](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html#jls-17.5): ngữ nghĩa trường `final`, freeze action và các bảo đảm khi đọc.
- [Java Language Specification, mục 17.4.5 — Happens-before Order](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html#jls-17.4.5): quan hệ happens-before và data race.
- [Java Language Specification, mục 8.3.1.2 — `final` Fields](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.3.1.2): khai báo và quy tắc trường `final`.
- [Java SE API — `AtomicReference`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicReference.html): công bố/cập nhật tham chiếu bằng thao tác atomic khi phù hợp.
