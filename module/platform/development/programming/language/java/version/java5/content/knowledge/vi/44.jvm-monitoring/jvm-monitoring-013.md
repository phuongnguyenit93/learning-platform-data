# Thuộc tính, thao tác và thông báo của MBean ứng dụng

## 1. MBean ứng dụng dùng để làm gì?

JMX cho phép một ứng dụng công bố trạng thái và thao tác quản trị thông qua các đối tượng được quản lý gọi là **MBean**. Công cụ giám sát hoặc thành phần vận hành có thể đọc trạng thái dịch vụ, theo dõi bộ đếm, yêu cầu drain một instance hoặc nhận thông báo khi trạng thái thay đổi.

Một MBean thường cung cấp ba nhóm thành phần:

- **Attribute**: dữ liệu quản lý có thể đọc, hoặc đọc/ghi nếu có setter.
- **Operation**: hành động được gọi tường minh, ví dụ yêu cầu dừng nhận request hoặc reset bộ đếm.
- **Notification**: sự kiện MBean phát ra để báo một thay đổi hoặc điều kiện cần chú ý.

JMX và mô hình MBean là công nghệ quản lý chuẩn của Java, vẫn được dùng với JDK hiện đại. Trong Java 5, JMX được tích hợp cùng mô hình Platform MXBean và MBean Server; ứng dụng có thể dùng cùng cơ chế để công bố trạng thái nghiệp vụ riêng.

Bài này tập trung vào MBean ứng dụng. Nó bổ sung cho các Platform MXBean có sẵn của JVM, chẳng hạn `MemoryMXBean` và `ThreadMXBean`. MBean ứng dụng phản ánh trạng thái domain/service mà JVM không thể tự suy ra.

Sau bài học, bạn có thể:

- Thiết kế Standard MBean với interface công khai theo naming convention.
- Phân biệt attribute, operation và notification.
- Đăng ký MBean vào Platform MBean Server bằng `ObjectName`.
- Phát và nhận notification với `NotificationBroadcasterSupport`.
- Lọc sự kiện, gỡ listener và quản lý vòng đời MBean.
- Thiết kế API quản trị an toàn, có kiểm soát quyền và chi phí.

## 2. Mô hình MBean: Attribute, Operation, Notification

Một MBean có thể được nhìn như một hợp đồng quản trị:

```text
Ứng dụng
  |
  v
ServiceControl MBean
  |
  +-- Attributes
  |     +-- State                 (read-only)
  |     +-- AcceptingRequests     (read/write)
  |     +-- ProcessedCount        (read-only)
  |
  +-- Operations
  |     +-- drain()
  |
  +-- Notifications
        +-- service.state.changed
                |
                v
       JMX NotificationListener
                |
                v
       Monitoring / Operations tool
```

Ba thành phần phục vụ các mục đích khác nhau:

| Thành phần | Câu hỏi được trả lời | Ví dụ |
| --- | --- | --- |
| Attribute | Trạng thái hiện tại là gì? | `State`, `ProcessedCount` |
| Operation | Người vận hành có thể yêu cầu hành động nào? | `drain()` |
| Notification | Sự kiện nào vừa xảy ra? | Dịch vụ chuyển sang `DRAINING` |

Attribute phù hợp cho polling và dashboard. Operation phù hợp cho hành động có chủ đích. Notification phù hợp cho sự kiện cần được đẩy tới listener mà không phải liên tục polling.

Notification không phải message queue bền vững. Listener ngắt kết nối có thể bỏ lỡ sự kiện; trạng thái hiện tại vẫn phải đọc được qua attribute hoặc một API trạng thái khác.

## 3. Standard MBean và naming convention

Standard MBean là cách đơn giản để công bố một hợp đồng quản trị tĩnh. Interface phải theo quy ước tên:

- Interface có tên `ServiceControlMBean`.
- Class triển khai có tên `ServiceControl`.
- Class `ServiceControl` triển khai interface `ServiceControlMBean`.

Ví dụ interface:

```java
public interface ServiceControlMBean {
    String getState();

    boolean isAcceptingRequests();

    void setAcceptingRequests(boolean accepting);

    long getProcessedCount();

    void drain();

    void resume();
}
```

JMX introspection dùng các getter/setter để nhận diện attribute:

| Method | Thành phần MBean |
| --- | --- |
| `getState()` | Attribute `State`, read-only |
| `isAcceptingRequests()` | Attribute `AcceptingRequests`, read-only nếu không có setter |
| `setAcceptingRequests(boolean)` | Làm `AcceptingRequests` thành read/write |
| `getProcessedCount()` | Attribute `ProcessedCount`, read-only |
| `drain()` | Operation `drain` |
| `resume()` | Operation `resume` |

Tên attribute được tạo từ phần tên property sau `get`, `is` hoặc `set`. Attribute không phải field Java được truy cập trực tiếp; JMX gọi method tương ứng để đọc hoặc ghi.

Nên dùng kiểu dữ liệu đơn giản và ổn định cho hợp đồng quản trị. Đặt tên rõ nghĩa, giữ kiểu trả về nhất quán và tránh đổi tên attribute/operation tùy tiện vì client JMX có thể phụ thuộc vào hợp đồng này.

## 4. Attribute đọc và ghi

Một attribute có thể là:

- **Read-only**: chỉ có getter.
- **Read/write**: có cả getter và setter.
- **Write-only**: chỉ có setter; thường nên tránh vì công cụ quản trị không thể đọc lại giá trị hiện tại.

Ví dụ:

```java
public interface WorkerPoolMBean {
    int getActiveWorkers();

    int getQueueSize();

    boolean isPaused();

    void setPaused(boolean paused);
}
```

`ActiveWorkers` và `QueueSize` là metric chỉ đọc. `Paused` là thuộc tính có thể thay đổi qua setter.

Setter cần xác thực giá trị, kiểm tra trạng thái hiện tại và bảo đảm thread-safety. Không xem setter MBean là nơi bỏ qua validation nghiệp vụ. Nếu thay đổi có nhiều bước hoặc có thể gây gián đoạn, một operation có tên cụ thể thường diễn đạt ý định rõ hơn một setter tổng quát.

### 4.1. Getter nên nhanh và không có side effect

Một công cụ JMX có thể đọc attribute nhiều lần hoặc cùng lúc từ nhiều client. Getter nên:

- Trả về snapshot hoặc giá trị trạng thái đã được bảo vệ thread-safety.
- Có thời gian thực thi ngắn và chi phí dự đoán được.
- Không gọi mạng, truy vấn database hoặc chờ lock lâu.
- Không làm thay đổi trạng thái ứng dụng.
- Không trả về object nội bộ mutable mà caller có thể sửa.

Nếu một giá trị cần tính toán tốn kém, hãy cập nhật snapshot ở một thành phần riêng rồi để getter đọc snapshot đó.

## 5. Operation và thiết kế thao tác quản trị

Operation là method được công bố để client yêu cầu một hành động. Ví dụ:

```java
public interface ServiceControlMBean {
    String getState();

    void drain();

    void resume();
}
```

`drain()` và `resume()` biểu đạt hành động quản trị rõ hơn một attribute kiểu `Mode` có nhiều giá trị và side effect ẩn.

Một operation tốt nên:

- Có tên thể hiện chính xác hành động.
- Xác thực điều kiện trước khi thay đổi trạng thái.
- Có hành vi lặp lại an toàn khi phù hợp (idempotent).
- Trả kết quả hoặc lỗi có thể hiểu được.
- Không giữ request JMX chờ một công việc dài không giới hạn.
- Có quyền truy cập riêng nếu thao tác ảnh hưởng vận hành.

Với thao tác dài như drain hoặc reload, có thể để operation khởi tạo yêu cầu rồi trả về; trạng thái tiến trình được phản ánh qua attribute và notification. Tránh để remote client phải giữ một lời gọi đồng bộ trong thời gian dài.

## 6. Cài đặt MBean có trạng thái thread-safe

Ví dụ sau công bố trạng thái dịch vụ, bộ đếm request đã xử lý, khả năng nhận request và operation `drain()`. Việc thay đổi trạng thái phát notification:

```java
import java.util.concurrent.atomic.AtomicLong;
import javax.management.Notification;
import javax.management.NotificationBroadcasterSupport;
import javax.management.MBeanNotificationInfo;

public interface ServiceControlMBean {
    String getState();

    boolean isAcceptingRequests();

    void setAcceptingRequests(boolean accepting);

    long getProcessedCount();

    void drain();

    void resume();
}

public final class ServiceControl
        extends NotificationBroadcasterSupport
        implements ServiceControlMBean {

    private static final String STATE_CHANGED =
            "com.example.service.state.changed";
    private static final String NOTIFICATION_SOURCE =
            "com.example.app:type=ServiceControl,name=orders";

    private final Object stateLock = new Object();
    private final AtomicLong sequence = new AtomicLong();
    private final AtomicLong processedCount = new AtomicLong();

    private String state = "RUNNING";
    private boolean acceptingRequests = true;

    public String getState() {
        synchronized (stateLock) {
            return state;
        }
    }

    public boolean isAcceptingRequests() {
        synchronized (stateLock) {
            return acceptingRequests;
        }
    }

    public long getProcessedCount() {
        return processedCount.get();
    }

    // Được ứng dụng gọi nội bộ sau khi xử lý request.
    // Method này không nằm trong interface MBean nên không được công bố.
    public void recordProcessedRequest() {
        processedCount.incrementAndGet();
    }

    public void setAcceptingRequests(boolean accepting) {
        Notification notification = null;

        synchronized (stateLock) {
            if (acceptingRequests != accepting) {
                acceptingRequests = accepting;
                state = accepting ? "RUNNING" : "DRAINING";

                notification = new Notification(
                        STATE_CHANGED,
                        NOTIFICATION_SOURCE,
                        sequence.incrementAndGet(),
                        System.currentTimeMillis(),
                        "Service state changed to " + state);
                notification.setUserData(state);
            }
        }

        // Gửi notification ngoài synchronized block để listener
        // không giữ stateLock trong lúc xử lý sự kiện.
        if (notification != null) {
            sendNotification(notification);
        }
    }

    public void drain() {
        setAcceptingRequests(false);
    }

    public void resume() {
        setAcceptingRequests(true);
    }

    @Override
    public MBeanNotificationInfo[] getNotificationInfo() {
        String[] types = new String[] { STATE_CHANGED };
        String className = Notification.class.getName();
        String description = "Service state transition";

        return new MBeanNotificationInfo[] {
            new MBeanNotificationInfo(
                    types, className, description)
        };
    }
}
```

Trong ví dụ, interface MBean quyết định những gì client được phép gọi. `recordProcessedRequest()` chỉ là method nội bộ vì nó không có trong interface. `AtomicLong` bảo vệ bộ đếm khi nhiều request cập nhật đồng thời; getter đồng bộ trên `stateLock` để đọc trạng thái nhất quán với setter; cùng lock đó bảo vệ cập nhật cặp `state` và `acceptingRequests`.

Notification được tạo trong vùng đồng bộ nhưng gửi ra ngoài vùng đó. Listener có thể thực hiện công việc khác hoặc gọi lại MBean; không nên giữ lock nội bộ của service trong lúc phát sự kiện.

Trong source thực tế, đặt interface và class public trong các file Java riêng theo quy tắc tổ chức mã. Ví dụ được trình bày liền nhau để thể hiện quan hệ hợp đồng và implementation.

## 7. Đăng ký MBean vào Platform MBean Server

JVM cung cấp Platform MBean Server qua `ManagementFactory`. Ứng dụng có thể đăng ký MBean riêng vào server này:

```java
import java.lang.management.ManagementFactory;
import javax.management.MBeanServer;
import javax.management.ObjectName;
import javax.management.JMException;

MBeanServer mBeanServer =
        ManagementFactory.getPlatformMBeanServer();

ObjectName objectName;
ServiceControl serviceControl;
try {
    objectName = new ObjectName(
            "com.example.app:type=ServiceControl,name=orders");
    serviceControl = new ServiceControl();
    mBeanServer.registerMBean(serviceControl, objectName);
} catch (JMException e) {
    throw new IllegalStateException(
            "Cannot register ServiceControl MBean", e);
}
```

`ObjectName` định danh MBean trong MBean Server. Cấu trúc thường gồm domain và các key property:

- Domain: `com.example.app`.
- Type: `ServiceControl`.
- Name: `orders`.

Tên phải duy nhất trong cùng MBean Server. Nếu đăng ký trùng, JMX ném `InstanceAlreadyExistsException`; không nên âm thầm thay thế MBean đang được thành phần khác quản lý.

Nên đăng ký MBean trong lifecycle khởi động của service và unregister khi component kết thúc nếu ứng dụng tự quản lý vòng đời đó. Tránh đăng ký lại mỗi request.

## 8. Truy cập attribute và gọi operation qua MBeanServer

Ngoài việc công cụ JMX truy cập từ xa, ứng dụng có thể thao tác qua `MBeanServer` trong cùng tiến trình. Ví dụ giả định MBean Server đã được lấy và MBean đã đăng ký như phần trước:

```java
import javax.management.Attribute;
import javax.management.JMException;
import javax.management.ObjectName;

try {
    ObjectName name = new ObjectName(
            "com.example.app:type=ServiceControl,name=orders");
    String state = (String) mBeanServer.getAttribute(name, "State");
    Boolean accepting = (Boolean) mBeanServer.getAttribute(
            name, "AcceptingRequests");

    mBeanServer.setAttribute(
            name,
            new Attribute("AcceptingRequests", Boolean.FALSE));

    mBeanServer.invoke(
            name,
            "drain",
            new Object[0],
            new String[0]);
} catch (JMException e) {
    throw new IllegalStateException("JMX operation failed", e);
}
```

Ví dụ này minh họa cách JMX nhìn thấy attribute và operation. Trong ứng dụng thực tế, nếu code nội bộ đã có reference tới service thì nên gọi service API trực tiếp; MBean Server chủ yếu là ranh giới quản trị và tích hợp công cụ.

Tên attribute và operation là một phần hợp đồng công khai. Khi đổi chúng, cần xem xét tương thích với dashboard, script và client JMX đã triển khai.

## 9. Notification và NotificationBroadcasterSupport

MBean có thể phát notification bằng cách:

1. Kế thừa `NotificationBroadcasterSupport`, hoặc tự triển khai `NotificationBroadcaster`/`NotificationEmitter`.
2. Tạo đối tượng `Notification`.
3. Gọi `sendNotification()`.
4. Công bố loại notification qua `getNotificationInfo()`.

Notification thường chứa:

| Trường | Ý nghĩa |
| --- | --- |
| `type` | Mã loại sự kiện |
| `source` | Đối tượng phát sự kiện |
| `sequenceNumber` | Số thứ tự tăng dần trong nguồn phát |
| `timeStamp` | Thời điểm phát |
| `message` | Mô tả ngắn |
| `userData` | Dữ liệu bổ sung |

Type nên dùng namespace ổn định, ví dụ `com.example.service.state.changed`. Sequence number giúp listener nhận biết thứ tự tương đối trong cùng nguồn, nhưng không biến notification thành log bền vững.

`getNotificationInfo()` mô tả các loại notification mà MBean có thể phát. Metadata này giúp công cụ JMX biết MBean công bố sự kiện gì; nó không thay thế kiểm tra quyền hoặc xác thực nội dung sự kiện.

## 10. Đăng ký NotificationListener

Client trong cùng tiến trình có thể đăng ký listener trực tiếp:

```java
import javax.management.Notification;
import javax.management.NotificationListener;
import javax.management.NotificationFilter;
import javax.management.JMException;

NotificationListener listener = new NotificationListener() {
    public void handleNotification(
            Notification notification, Object handback) {
        System.out.println(
                notification.getType()
                + ": " + notification.getMessage());
    }
};

NotificationFilter filter = new NotificationFilter() {
    public boolean isNotificationEnabled(
            Notification notification) {
        return "com.example.service.state.changed"
                .equals(notification.getType());
    }
};

try {
    mBeanServer.addNotificationListener(
            objectName,
            listener,
            filter,
            null);
} catch (JMException e) {
    throw new IllegalStateException("Cannot register listener", e);
}
```

Listener chỉ nhận sự kiện thỏa filter. `objectName` là tên MBean đã đăng ký ở phần trước. `handback` là đối tượng context do bên đăng ký truyền vào và được trả lại trong callback; với remote JMX, phải chú ý giới hạn serialization và vòng đời đối tượng.

Khi không còn cần nhận sự kiện, gỡ listener:

```java
try {
    mBeanServer.removeNotificationListener(objectName, listener);
} catch (JMException e) {
    throw new IllegalStateException("Cannot remove listener", e);
}
```

Không giữ listener lâu hơn vòng đời component sở hữu nó. Listener bị quên có thể giữ reference tới object lớn, tạo memory leak hoặc tiếp tục xử lý sự kiện sau khi component đã dừng.

## 11. NotificationFilter và dữ liệu userData

Filter nên kiểm tra type và điều kiện đơn giản. Không thực hiện truy vấn database hoặc công việc tốn thời gian trong `isNotificationEnabled()`.

`userData` nên nhỏ, có schema ổn định và có thể truyền qua connector. Nếu client remote nhận notification, object dữ liệu phải tương thích với cơ chế truyền/serialization của connector và chính sách JMX. Các kiểu đơn giản như `String`, wrapper số hoặc `CompositeData` thường dễ quản lý hơn object domain tùy ý.

Không đưa mật khẩu, access token, session secret hoặc payload nghiệp vụ nhạy cảm vào `message` hay `userData`. Notification có thể được chuyển tiếp tới nhiều listener và hệ thống logging.

## 12. MXBean và kiểu dữ liệu quản trị

Standard MBean phù hợp với hợp đồng kiểu Java đơn giản. Nếu cần công bố kiểu dữ liệu phức hợp mà client JMX ở môi trường khác có thể hiểu, MXBean ánh xạ kiểu Java sang Open Types của JMX.

Quy ước phổ biến:

- Standard MBean: interface có hậu tố `MBean`, ví dụ `ServiceControlMBean`.
- MXBean: interface có hậu tố `MXBean`, ví dụ `ServiceMetricsMXBean`, hoặc được đánh dấu bằng annotation MXBean theo API.

MXBean có ích khi công bố dữ liệu như map, list, enum hoặc kiểu dữ liệu tùy chỉnh có thể ánh xạ sang Open Type. Dù vậy, cần thiết kế schema ổn định; thay đổi cấu trúc dữ liệu vẫn có thể ảnh hưởng client.

Không trả về trực tiếp object nội bộ như connection pool, executor, thread, database session hoặc domain entity mutable. Hãy tạo DTO quản trị hoặc kiểu Open Type có trường được kiểm soát.

## 13. Vòng đời MBean: đăng ký và hủy đăng ký

MBean cần có lifecycle rõ:

```text
Application startup
      |
      v
Create MBean implementation
      |
      v
Register with ObjectName
      |
      v
Monitoring clients attach
      |
      v
Read attributes / invoke operations
      |
      v
Application shutdown
      |
      v
Remove listeners and unregister MBean
```

Khi ứng dụng tự quản lý việc hủy đăng ký:

```java
if (mBeanServer.isRegistered(objectName)) {
    mBeanServer.unregisterMBean(objectName);
}
```

Chỉ unregister MBean mà component thực sự sở hữu. Không xóa MBean của JVM hoặc thành phần khác. Nếu ứng dụng dùng framework/container quản lý lifecycle, nên tích hợp đăng ký và hủy đăng ký vào lifecycle callback của framework.

## 14. MBeanInfo và metadata

Với Standard MBean, JMX có thể introspect interface để tạo metadata về attributes và operations. `MBeanInfo` mô tả:

- Tên và kiểu attribute.
- Attribute có readable/writable hay không.
- Operation, tham số và kiểu trả về.
- Notification được công bố.
- Mô tả của MBean.

Nếu cần schema thay đổi động theo runtime, `DynamicMBean` cho phép cung cấp metadata và xử lý get/set/invoke thủ công. Đây là cơ chế linh hoạt hơn nhưng cũng đòi hỏi tự duy trì tính nhất quán giữa metadata và implementation. Với phần lớn service, Standard MBean hoặc MXBean dễ kiểm thử và bảo trì hơn.

Không cần triển khai `DynamicMBean` chỉ để thay đổi giá trị attribute. Getter/setter và operation trong interface đã đủ cho hợp đồng tĩnh.

## 15. Bảo mật MBean và thao tác quản trị

Attribute và operation có thể làm lộ thông tin hoặc thay đổi trạng thái production. Vì vậy, thiết kế MBean là một phần của bề mặt quản trị:

- Chỉ công bố thông tin cần thiết cho vận hành.
- Không đưa secret, token, private key hoặc dữ liệu cá nhân vào attribute.
- Phân biệt quyền đọc metrics với quyền gọi operation thay đổi trạng thái.
- Chỉ bật remote JMX khi có nhu cầu vận hành rõ ràng.
- Bảo vệ remote connector bằng xác thực, TLS và giới hạn network access.
- Cấp quyền tối thiểu cho từng nhóm operator/client.
- Ghi audit cho thao tác nhạy cảm, gồm chủ thể, thời điểm, hành động và kết quả.
- Validate mọi tham số operation như với API quản trị thông thường.

`getPlatformMBeanServer()` chỉ trả MBean Server trong tiến trình; bản thân lời gọi này không mở cổng remote. Remote JMX cần cấu hình connector riêng. Không phơi cổng quản trị không xác thực ra mạng công cộng.

Không dùng SecurityManager làm cơ chế bảo vệ mới; thiết kế bảo mật hiện đại cần dựa vào xác thực, phân quyền của connector/hạ tầng, network isolation và kiểm soát quyền ở tầng ứng dụng.

## 16. Hiệu năng và độ tin cậy

MBean được gọi bởi công cụ ngoài ứng dụng, có thể theo polling hoặc sự kiện. Hãy xem method công bố qua JMX như API có caller không hoàn toàn do ứng dụng kiểm soát:

- Getter không chặn lâu và không thực hiện I/O tùy tiện.
- Operation có timeout hoặc trả nhanh sau khi tiếp nhận yêu cầu dài.
- Không giữ application lock khi gọi listener hoặc thực hiện network I/O.
- Không phát notification cho mọi request thông thường nếu tần suất quá cao.
- Gộp sự kiện hoặc chỉ phát khi trạng thái thực sự đổi.
- Dùng sequence number và timestamp nhất quán.
- Xử lý listener disconnect và gỡ listener đúng lifecycle.
- Không giả định notification được lưu lại khi không có subscriber.

Nếu cần đảm bảo không mất sự kiện nghiệp vụ, hãy dùng event log hoặc message broker phù hợp. JMX notification là kênh quản trị/quan sát, không thay thế cơ chế event delivery bền vững của hệ thống.

## 17. Kiểm thử MBean

Một bộ kiểm thử nên bao gồm:

**Hợp đồng và introspection**

- Interface MBean đúng naming convention.
- Attribute getter/setter được nhận diện đúng tên và kiểu.
- Operation xuất hiện trong MBeanInfo.
- Read-only attribute không thể bị ghi.
- MBean đăng ký đúng ObjectName và phát hiện đăng ký trùng.

**Hành vi**

- Getter trả đúng snapshot và không có side effect.
- Setter từ chối giá trị không hợp lệ.
- Operation chuyển trạng thái đúng và có tính idempotent khi phù hợp.
- Notification chỉ phát khi có chuyển trạng thái.
- Sequence number tăng dần và notification type đúng.
- Filter nhận đúng loại sự kiện.
- Listener được remove khi component kết thúc.

**Bảo mật và vận hành**

- Client chỉ có quyền đọc không thể gọi operation quản trị.
- Remote JMX yêu cầu xác thực và kênh bảo vệ.
- Notification không chứa secret.
- Getter và operation không làm block request path ngoài dự kiến.
- MBean được unregister đúng lifecycle.

## 18. Những lỗi thường gặp

| Lỗi | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| MBean không đăng ký được | Interface không theo naming convention hoặc không public | Dùng `ServiceControlMBean` cho class `ServiceControl` |
| Attribute không xuất hiện | Getter/setter sai quy tắc JavaBeans | Kiểm tra `getX`, `isX`, `setX` |
| Method nội bộ bị công bố ngoài ý muốn | Đặt method đó trong interface MBean | Chỉ đưa method quản trị cần thiết vào interface |
| Getter làm chậm ứng dụng | Getter truy vấn mạng/database hoặc chờ lock | Trả snapshot cập nhật sẵn |
| Operation thực hiện hành động không kiểm soát | Không validate trạng thái và quyền | Xác thực đầu vào, state transition và authorization |
| Listener nhận quá nhiều sự kiện | Phát notification theo từng thao tác nhỏ | Chỉ phát khi trạng thái đổi hoặc gộp sự kiện |
| Listener bị giữ sau shutdown | Không remove listener | Quản lý listener theo lifecycle |
| Gửi object lớn trong userData | Payload không ổn định hoặc khó serialize | Dùng dữ liệu nhỏ, schema rõ |
| Nghĩ notification là message queue | Notification không lưu bền khi listener vắng mặt | Dùng attribute để đọc trạng thái; dùng event store/broker cho delivery bền vững |
| Đăng ký trùng ObjectName | Hai component cùng dùng tên | Thiết kế namespace và lifecycle sở hữu rõ |
| Nghĩ getPlatformMBeanServer mở remote JMX | Nhầm local MBean Server với connector | Cấu hình remote connector riêng và bảo vệ nó |
| Công bố secret trong attribute | Xem MBean như dashboard nội bộ vô hại | Phân loại dữ liệu và chỉ công bố trường cần thiết |

## 19. Bài tập tự kiểm tra

1. Phân biệt attribute, operation và notification của MBean.
2. Vì sao Standard MBean cần interface theo naming convention?
3. `getState()` và `setAcceptingRequests()` được ánh xạ thành attribute nào?
4. Khi nào nên dùng operation thay vì setter?
5. Vì sao getter MBean nên nhanh, thread-safe và không có side effect?
6. Viết interface `ServiceControlMBean` có hai attribute và một operation.
7. Đăng ký MBean vào Platform MBean Server với ObjectName có domain và key properties.
8. Tạo notification có type, sequence number, timestamp và userData.
9. Vai trò của `getNotificationInfo()` là gì?
10. Đăng ký NotificationListener có filter và gỡ listener khi không còn cần.
11. Phân biệt Standard MBean với MXBean.
12. Vì sao notification không thay thế message broker?
13. Nêu các biện pháp bảo vệ remote JMX.
14. Thiết kế test cho operation drain có tính idempotent.

## 20. Nguyên tắc áp dụng trong Java hiện đại

- Dùng Standard MBean cho hợp đồng quản trị tĩnh, đơn giản; dùng MXBean khi cần ánh xạ kiểu dữ liệu sang Open Types.
- Chỉ công bố attribute, operation và notification phục vụ vận hành thực tế.
- Dùng getter/setter đúng quy ước và operation có tên thể hiện hành động.
- Giữ getter nhanh, không side effect; bảo vệ trạng thái bằng cơ chế đồng bộ phù hợp.
- Dùng `NotificationBroadcasterSupport` cho notification và công bố metadata qua `getNotificationInfo()`.
- Gửi sự kiện khi trạng thái thay đổi; không coi JMX notification là event log bền vững.
- Dùng ObjectName có namespace rõ, đăng ký khi startup và unregister theo lifecycle.
- Bảo vệ remote JMX bằng xác thực, TLS, phân quyền và network isolation.
- Không công bố secret hoặc object nội bộ mutable.
- Kiểm thử hợp đồng MBean, quyền truy cập, listener lifecycle và tác động hiệu năng.

## Tài liệu tham khảo

- [Java SE 25 API – javax.management](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/javax/management/package-summary.html) — MBean, attribute, operation, notification và MBean Server.
- [Java SE 25 API – ManagementFactory](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/ManagementFactory.html) — Platform MBean Server.
- [Java SE 25 API – NotificationBroadcasterSupport](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/javax/management/NotificationBroadcasterSupport.html) — phát notification từ MBean.
- [Java SE 25 API – NotificationListener](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/javax/management/NotificationListener.html) — nhận notification.
- [Java SE 25 API – MBeanInfo](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/javax/management/MBeanInfo.html) — metadata của MBean.
- [Java SE 25 JMX Technology Documentation](https://docs.oracle.com/en/java/javase/25/jmx/) — mô hình quản lý JMX, connector và bảo mật.
