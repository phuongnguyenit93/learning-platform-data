# MBeanServer, ObjectName và đăng ký Standard MBean

Java Management Extensions (JMX) cung cấp cơ chế để ứng dụng công bố trạng thái và thao tác quản trị thông qua các MBean. Trong Java 5, `MBeanServer` là registry và điểm điều phối thao tác trên MBean; `ObjectName` định danh duy nhất một MBean trong server; Standard MBean là kiểu MBean phổ biến có hợp đồng được xác định bằng một Java interface theo quy ước đặt tên.

Ba khái niệm này thường đi cùng nhau:

- **Standard MBean interface** mô tả attributes và operations được phép quản lý.
- **ObjectName** đặt tên cho instance MBean trong một MBeanServer.
- **MBeanServer** đăng ký, tra cứu, đọc/ghi attributes, gọi operations và cung cấp metadata.

Các API JMX cốt lõi này có trong Java 5 và vẫn được dùng trong hệ thống Java hiện đại. Bài tập trung vào Standard MBean và các thao tác chuẩn; không phụ thuộc implementation nội bộ của một JVM cụ thể.

## 1. Mô hình JMX cơ bản

MBean là một đối tượng Java được công bố qua giao diện quản lý. Công cụ như JConsole hoặc một JMX client có thể đọc attributes, gọi operations và nhận notifications nếu MBean hỗ trợ.

```text
Application object
      |
      | implements Standard MBean interface
      v
  Standard MBean
      |
      | registerMBean(mbean, objectName)
      v
   MBeanServer
      |
      +---- getAttribute / setAttribute
      |
      +---- invoke operation
      |
      +---- getMBeanInfo
      |
      +---- notifications
      |
      v
JMX client / monitoring tool
```

MBeanServer quản lý vòng đời đăng ký và cung cấp một giao diện thống nhất để truy cập MBean. Nó không tự biến mọi object trong ứng dụng thành MBean; object phải tuân theo một mô hình MBean hợp lệ và được đăng ký.

Một JVM có thể có platform MBeanServer chứa các platform MXBean và MBean do ứng dụng đăng ký. Dùng chung server này giúp công cụ quản trị quan sát cả JVM lẫn thành phần ứng dụng trong một nơi.

## 2. MBeanServer là gì?

`javax.management.MBeanServer` là interface trung tâm của JMX. Các thao tác thường dùng:

| Method | Công dụng |
| --- | --- |
| `registerMBean(object, name)` | Đăng ký object dưới ObjectName |
| `unregisterMBean(name)` | Hủy đăng ký MBean |
| `isRegistered(name)` | Kiểm tra tên đã được đăng ký |
| `getObjectInstance(name)` | Lấy thông tin instance đã đăng ký |
| `getAttribute(name, attribute)` | Đọc một attribute |
| `setAttribute(name, attribute)` | Ghi một attribute |
| `getAttributes(name, names)` | Đọc nhiều attributes |
| `setAttributes(name, attributes)` | Ghi nhiều attributes |
| `invoke(name, operation, params, signature)` | Gọi operation |
| `getMBeanInfo(name)` | Đọc metadata của MBean |
| `queryNames(pattern, query)` | Tìm ObjectName theo pattern/query |
| `getMBeanCount()` | Đếm MBean đã đăng ký |

Trong ứng dụng chạy trong cùng JVM, lấy platform server bằng:

```java
import java.lang.management.ManagementFactory;
import javax.management.MBeanServer;

MBeanServer server =
        ManagementFactory.getPlatformMBeanServer();
```

`ManagementFactory.getPlatformMBeanServer()` có từ Java 5. Phương thức trả về platform MBeanServer, tạo hoặc lấy server dùng chung của JVM. Không tạo một MBeanServer mới cho mỗi MBean nếu mục tiêu là để các công cụ giám sát JVM nhìn thấy MBean ứng dụng.

Nếu cần một server độc lập, JMX cung cấp `MBeanServerFactory`; nhưng cần có chủ đích về lifecycle, connector và cách công cụ quản trị tìm server đó.

## 3. ObjectName định danh MBean

`ObjectName` định danh một MBean trong phạm vi một MBeanServer. Cú pháp tổng quát:

```text
domain:key1=value1,key2=value2,...
```

Ví dụ:

```java
ObjectName name = new ObjectName(
        "com.example.monitoring:type=QueueMonitor,name=orders");
```

Trong đó:

- `com.example.monitoring` là domain, thường dùng tên package hoặc namespace của ứng dụng.
- `type=QueueMonitor` mô tả loại MBean.
- `name=orders` phân biệt instance cụ thể.

Một ObjectName hoàn chỉnh trong cùng MBeanServer phải xác định một MBean duy nhất. Không đăng ký hai MBean khác nhau dưới cùng ObjectName.

Nên đặt domain riêng cho ứng dụng hoặc module để tránh đụng tên với platform MBean hay thư viện khác. Dùng key properties có ý nghĩa ổn định như `type`, `name`, `component` hoặc `tenant` theo mô hình quản trị.

## 4. Tạo ObjectName an toàn

Khi giá trị key property lấy từ dữ liệu động, không nối chuỗi tùy ý. Các ký tự như dấu phẩy, dấu hai chấm, dấu bằng, dấu nháy hoặc wildcard có ý nghĩa đặc biệt trong ObjectName. Dùng `ObjectName.quote()` để quote giá trị:

```java
String queueName = "orders,priority=high";
ObjectName name = new ObjectName(
        "com.example.monitoring:type=QueueMonitor,name="
        + ObjectName.quote(queueName));
```

Khi cần đọc lại giá trị đã quote, dùng `ObjectName.unquote()` cho key property được quote. Không tự xóa dấu nháy hoặc escape bằng replace thủ công.

ObjectName hỗ trợ pattern để tìm MBean:

```java
ObjectName pattern = new ObjectName(
        "com.example.monitoring:type=QueueMonitor,*");
Set<ObjectName> names = server.queryNames(pattern, null);

for (ObjectName candidate : names) {
    System.out.println(candidate.getCanonicalName());
}
```

Wildcard pattern phù hợp cho truy vấn, không phải tên instance để đăng ký. Kiểm tra `isPattern()` khi nhận ObjectName từ cấu hình hoặc API bên ngoài. Không dùng pattern thay cho tên cụ thể trong `registerMBean()`.

`getCanonicalName()` trả về biểu diễn canonical với key properties theo thứ tự chuẩn, hữu ích cho log và so sánh. Không nên dựa vào thứ tự chuỗi key properties do người gọi tự ghép.

## 5. Standard MBean và quy ước đặt tên

Standard MBean dùng một interface có tên kết thúc bằng `MBean`. Nếu implementation class tên `QueueMonitor`, interface tương ứng là `QueueMonitorMBean`:

```text
QueueMonitorMBean.java
        |
        | implemented by
        v
QueueMonitor.java
        |
        | registered under
        v
com.example.monitoring:type=QueueMonitor,name=orders
```

Quy ước:

- Interface phải được đặt tên theo dạng `<ImplementationClassName>MBean`.
- Interface và implementation class cần có visibility phù hợp để JMX introspection; thông thường cả hai là public top-level type. Implementation class phải triển khai đúng interface đó.
- Các method public của interface là hợp đồng quản lý.
- Getter/setter theo JavaBeans convention trở thành attributes.
- Các method còn lại được công bố như operations.

Ví dụ, `getQueueDepth()` tạo attribute `QueueDepth` dạng chỉ đọc; `getCapacity()` và `setCapacity(int)` tạo attribute `Capacity` có thể đọc/ghi; `resetStatistics()` là operation.

Interface MBean nên nhỏ, ổn định và chỉ công bố thông tin/thao tác cần thiết cho vận hành. Không đưa mọi method nghiệp vụ của object vào management interface.

## 6. Khai báo Standard MBean interface

Tạo file `QueueMonitorMBean.java`:

```java
package com.example.monitoring;

public interface QueueMonitorMBean {

    int getQueueDepth();

    int getCapacity();

    void setCapacity(int capacity);

    long getAcceptedCount();

    void resetStatistics();
}
```

Quy tắc ánh xạ:

| Method trong interface | Attribute/operation |
| --- | --- |
| `int getQueueDepth()` | Attribute `QueueDepth`, read-only |
| `int getCapacity()` | Attribute `Capacity`, read-write nếu có setter |
| `void setCapacity(int)` | Setter của attribute `Capacity` |
| `long getAcceptedCount()` | Attribute `AcceptedCount`, read-only |
| `void resetStatistics()` | Operation `resetStatistics` |

Getter boolean có thể dùng `isRunning()` để tạo attribute `Running`. Tên attribute lấy từ phần tên sau get/is/set theo quy tắc JavaBeans.

Các kiểu dữ liệu nên đơn giản và tương thích với JMX open data. Với Standard MBean, tránh trả về object nội bộ của ứng dụng hoặc class không có khả năng biểu diễn phù hợp cho client từ xa.

## 7. Cài đặt Standard MBean

Tạo file `QueueMonitor.java`:

```java
package com.example.monitoring;

public class QueueMonitor implements QueueMonitorMBean {

    private int queueDepth;
    private int capacity = 100;
    private long acceptedCount;

    public synchronized int getQueueDepth() {
        return queueDepth;
    }

    public synchronized int getCapacity() {
        return capacity;
    }

    public synchronized void setCapacity(int capacity) {
        if (capacity <= 0) {
            throw new IllegalArgumentException(
                    "capacity must be greater than zero");
        }
        if (capacity < queueDepth) {
            throw new IllegalArgumentException(
                    "capacity cannot be smaller than queue depth");
        }
        this.capacity = capacity;
    }

    public synchronized long getAcceptedCount() {
        return acceptedCount;
    }

    public synchronized void resetStatistics() {
        acceptedCount = 0L;
    }

    // Application methods not declared in QueueMonitorMBean
    // are not exposed as Standard MBean attributes or operations.
    public synchronized boolean recordAccepted() {
        if (queueDepth >= capacity) {
            return false;
        }
        queueDepth++;
        acceptedCount++;
        return true;
    }

    public synchronized void recordCompleted() {
        if (queueDepth > 0) {
            queueDepth--;
        }
    }
}
```

Chỉ các method trong `QueueMonitorMBean` được công bố theo hợp đồng Standard MBean. Các method ứng dụng khác như `recordAccepted()` và `recordCompleted()` không tự động trở thành operation quản lý.

Các method được gọi qua MBeanServer có thể chạy đồng thời với thread nghiệp vụ. Ví dụ dùng `synchronized` để giữ nhất quán các trường liên quan; trong ứng dụng thật, đồng bộ theo mô hình dữ liệu thực tế và tránh giữ lock lâu trong method quản trị.

Setter phải kiểm tra giá trị đầu vào. Một JMX client có quyền ghi attribute có thể thay đổi trạng thái ứng dụng; không xem thao tác quản trị là dữ liệu luôn đáng tin cậy.

## 8. Đăng ký Standard MBean

Sau khi tạo implementation, đăng ký object vào platform MBeanServer:

```java
package com.example.monitoring;

import java.lang.management.ManagementFactory;

import javax.management.MBeanServer;
import javax.management.ObjectName;

public final class MonitoringBootstrap {

    private MonitoringBootstrap() {
    }

    public static ObjectName registerQueueMonitor()
            throws Exception {
        MBeanServer server =
                ManagementFactory.getPlatformMBeanServer();

        ObjectName name = new ObjectName(
                "com.example.monitoring:type=QueueMonitor,name=orders");

        QueueMonitor monitor = new QueueMonitor();
        server.registerMBean(monitor, name);
        return name;
    }
}
```

`registerMBean()` trả về `ObjectInstance` và có thể ném các exception như:

- `InstanceAlreadyExistsException`: ObjectName đã được đăng ký.
- `NotCompliantMBeanException`: object không tuân thủ quy ước MBean.
- `MBeanRegistrationException`: callback đăng ký của MBean thất bại.
- `MalformedObjectNameException`: chuỗi ObjectName không hợp lệ.

Trong ví dụ, phương thức khai báo `throws Exception` để tập trung vào luồng chính. Code production nên bắt các exception cụ thể và xử lý theo lifecycle của ứng dụng. Không nuốt lỗi đăng ký rồi giả định MBean đã sẵn sàng.

Nếu ứng dụng có thể khởi động nhiều component cùng đăng ký một tên, xác định rõ component nào sở hữu ObjectName. Không tùy tiện unregister một MBean đang thuộc về component khác chỉ để đăng ký instance mới.

## 9. Kiểm tra và hủy đăng ký MBean

Kiểm tra trước khi truy cập:

```java
if (server.isRegistered(name)) {
    ObjectInstance instance = server.getObjectInstance(name);
    System.out.println(instance.getClassName());
}
```

Khi component dừng, hủy đăng ký đúng MBean mà component sở hữu:

```java
if (server.isRegistered(name)) {
    server.unregisterMBean(name);
}
```

`isRegistered()` hữu ích để kiểm tra trạng thái, nhưng cặp kiểm tra rồi đăng ký không phải thao tác atomic. Nếu nhiều thread hoặc component có thể đăng ký cùng ObjectName, vẫn phải xử lý `InstanceAlreadyExistsException`.

Hủy đăng ký chỉ loại MBean khỏi MBeanServer; nó không tự đóng executor, socket hoặc tài nguyên ứng dụng mà MBean đang tham chiếu. Hãy quản lý lifecycle tài nguyên của component một cách tường minh.

## 10. Đọc và ghi attributes qua MBeanServer

JMX client hoặc code trong cùng JVM có thể thao tác qua tên attribute:

```java
Integer depth = (Integer) server.getAttribute(
        name, "QueueDepth");

server.setAttribute(
        name,
        new Attribute("Capacity", Integer.valueOf(200)));

Long accepted = (Long) server.getAttribute(
        name, "AcceptedCount");
```

Các kiểu primitive được đóng gói khi đi qua API trả về `Object`: `int` thành `Integer`, `long` thành `Long`. Tên attribute phân biệt chữ hoa/thường theo metadata; `QueueDepth` không phải `queueDepth`.

Đọc/ghi nhiều attributes:

```java
String[] requested = new String[] {
        "QueueDepth", "Capacity", "AcceptedCount"
};

AttributeList values = server.getAttributes(name, requested);
```

`getAttributes()` có thể trả về danh sách chỉ gồm các attribute đọc được thành công; không giả định số phần tử luôn bằng số tên đã yêu cầu. Tương tự, `setAttributes()` có thể bỏ qua attribute không hợp lệ hoặc không ghi được. Nếu cần biết kết quả từng trường, kiểm tra AttributeList trả về và xử lý lỗi cụ thể.

## 11. Gọi operation qua MBeanServer

Các method không phải getter/setter được công bố thành operation. Gọi operation bằng `invoke()`:

```java
server.invoke(
        name,
        "resetStatistics",
        new Object[0],
        new String[0]);
```

Hai mảng cuối lần lượt chứa tham số và tên kiểu tham số. Với operation có tham số, signature phải khớp tên class theo hợp đồng MBean:

```java
Object result = server.invoke(
        name,
        "changeMode",
        new Object[] { "safe" },
        new String[] { "java.lang.String" });
```

Trong ví dụ trên, `changeMode(String)` phải được khai báo như operation trong MBean interface. Tránh đặt operation có tên `setX(...)` hoặc `getX()` nếu mục tiêu là một operation thông thường, vì các tên đó được JMX introspector diễn giải theo quy ước attribute.

`invoke()` có thể ném `ReflectionException` khi không tìm thấy operation/signature, `MBeanException` khi operation ném exception, hoặc `InstanceNotFoundException` nếu MBean không còn đăng ký. Không biến lỗi quản trị thành thành công giả.

## 12. Metadata qua MBeanInfo

MBeanServer cung cấp metadata để công cụ quản trị khám phá MBean mà không cần biết class implementation:

```java
MBeanInfo info = server.getMBeanInfo(name);

MBeanAttributeInfo[] attributes =
        info.getAttributes();
for (int i = 0; i < attributes.length; i++) {
    System.out.println(
            attributes[i].getName() +
            " readable=" + attributes[i].isReadable() +
            " writable=" + attributes[i].isWritable());
}

MBeanOperationInfo[] operations =
        info.getOperations();
for (int i = 0; i < operations.length; i++) {
    System.out.println(operations[i].getName());
}
```

`MBeanInfo` mô tả class name, description, attributes, constructors, operations và notifications. Standard MBean metadata được suy ra từ interface theo quy ước; công cụ JMX dùng metadata để hiển thị attribute read-only/read-write và danh sách operation.

Metadata là hợp đồng công khai. Khi thay đổi tên attribute, kiểu dữ liệu hoặc operation, có thể làm hỏng script quản trị, dashboard và JMX client. Hãy quản lý thay đổi MBean interface như thay đổi API.

## 13. Query và quản lý nhiều MBean

Một ứng dụng có thể đăng ký nhiều instance cùng loại dưới ObjectName khác nhau:

```java
Set<ObjectName> names = server.queryNames(
        new ObjectName(
                "com.example.monitoring:type=QueueMonitor,*"),
        null);

for (ObjectName candidate : names) {
    Integer depth = (Integer) server.getAttribute(
            candidate, "QueueDepth");
    System.out.println(
            candidate.getCanonicalName() + " depth=" + depth);
}
```

`queryNames()` trả về tập ObjectName phù hợp. Có thể dùng `queryMBeans()` nếu cần cả ObjectInstance. Query pattern có thể lọc theo domain và key properties; `QueryExp` cho phép điều kiện bổ sung nhưng không nên dùng query phức tạp tốn CPU trên MBeanServer lớn.

Không nên đặt ObjectName phụ thuộc vào secret hoặc dữ liệu cá nhân. Tên MBean thường được hiển thị trong công cụ giám sát và log.

## 14. Lifecycle callback với MBeanRegistration

Nếu MBean cần biết thời điểm được đăng ký hoặc hủy đăng ký, implementation có thể triển khai `MBeanRegistration`:

```java
public class QueueMonitor
        implements QueueMonitorMBean, MBeanRegistration {

    public ObjectName preRegister(
            MBeanServer server,
            ObjectName name) throws Exception {
        // Kiểm tra dependency hoặc lưu tham chiếu cần thiết.
        return name;
    }

    public void postRegister(Boolean registrationDone) {
        // registrationDone == TRUE nếu đăng ký thành công.
    }

    public void preDeregister() throws Exception {
        // Chuẩn bị dừng công việc nền nếu component sở hữu.
    }

    public void postDeregister() {
        // Hoàn tất cleanup sau khi đã bỏ đăng ký.
    }
}
```

Ví dụ chỉ minh họa các callback; khi thêm vào class `QueueMonitor` ở phần trước, giữ lại các method attributes/operations đã triển khai. `preRegister()` có thể trả về ObjectName khác để server dùng tên đó, nhưng nên tránh đổi tên ngầm nếu không có lý do rõ ràng.

Không thực hiện I/O chậm hoặc chờ vô hạn trong callback lifecycle. Nếu callback ném exception, thao tác đăng ký/hủy đăng ký có thể thất bại và MBeanServer báo lỗi tương ứng.

## 15. Notifications từ Standard MBean

MBean có thể phát notification để báo sự kiện thay vì buộc client polling liên tục. Implementation thường mở rộng `NotificationBroadcasterSupport` và công bố metadata notification:

```java
public class QueueMonitor
        extends NotificationBroadcasterSupport
        implements QueueMonitorMBean {

    private long sequenceNumber;

    public synchronized void publishQueueWarning(String message) {
        Notification notification = new Notification(
                "com.example.queue.warning",
                this,
                ++sequenceNumber,
                System.currentTimeMillis(),
                message);
        sendNotification(notification);
    }

    public MBeanNotificationInfo[] getNotificationInfo() {
        String[] types = new String[] {
                "com.example.queue.warning"
        };
        return new MBeanNotificationInfo[] {
            new MBeanNotificationInfo(
                    types,
                    Notification.class.getName(),
                    "Queue monitoring notifications")
        };
    }
}
```

Đây là biến thể implementation để minh họa notification; nếu áp dụng vào `QueueMonitor` trước đó, giữ các attributes/operations trong cùng class. Có thể đăng ký listener:

```java
server.addNotificationListener(
        name,
        new NotificationListener() {
            public void handleNotification(
                    Notification notification,
                    Object handback) {
                System.out.println(
                        notification.getType() + ": " +
                        notification.getMessage());
            }
        },
        null,
        null);
```

Notification giúp giảm polling, nhưng client vẫn cần xử lý reconnect, mất sự kiện và snapshot ban đầu. Không đưa password, token hoặc nội dung nhạy cảm vào notification message.

## 16. Standard MBean và các kiểu MBean khác

JMX có nhiều mô hình MBean:

| Loại | Cách mô tả management interface | Khi dùng |
| --- | --- | --- |
| Standard MBean | Interface theo quy ước tên `ClassNameMBean` | API quản lý ổn định, đơn giản |
| MXBean | Hợp đồng MXBean và open types | Trao đổi kiểu dữ liệu chuẩn hóa, phù hợp platform management |
| Dynamic MBean | Tự cung cấp `MBeanInfo` và xử lý attribute/operation qua `DynamicMBean` | Metadata thay đổi động hoặc không muốn dùng naming convention |
| Model MBean | Mô hình metadata linh hoạt hơn qua descriptor | Hệ thống quản lý tổng quát, thường qua framework hỗ trợ |

Standard MBean là lựa chọn dễ hiểu và phù hợp khi hợp đồng ít thay đổi. Nếu class không theo naming convention nhưng vẫn muốn dùng Standard MBean model, JMX có `StandardMBean` wrapper để chỉ rõ implementation và interface.

Ví dụ dùng wrapper:

```java
QueueMonitor monitor = new QueueMonitor();
StandardMBean wrapper = new StandardMBean(
        monitor, QueueMonitorMBean.class);
server.registerMBean(wrapper, name);
```

`StandardMBean` kiểm tra implementation có tương thích với interface được chỉ định và cung cấp MBean wrapper cho server. Cách này hữu ích khi tên implementation class không khớp quy ước `ClassNameMBean`; với class đã theo đúng quy ước, có thể đăng ký trực tiếp instance như ví dụ trước.

Không chọn Dynamic MBean hoặc Model MBean chỉ vì chúng có nhiều khả năng hơn; thêm độ phức tạp khi không cần thiết. Với metric JVM, ưu tiên platform MXBean có sẵn thay vì tự tạo bean trùng lặp.

## 17. Bảo mật MBean và remote JMX

MBeanServer trong process không tự bật remote access. Muốn quản lý từ tiến trình khác, ứng dụng cần cấu hình JMX connector server. JMX Remote API có trong Java 5, nhưng remote management tạo ra một ranh giới bảo mật cần kiểm soát:

- Bật authentication cho JMX client.
- Mã hóa transport bằng TLS theo cấu hình JDK/provider.
- Giới hạn địa chỉ bind, firewall và network policy.
- Cấp quyền đọc metric riêng với quyền gọi operation hoặc ghi attribute.
- Không công bố MBean có thao tác nguy hiểm cho tài khoản chỉ cần giám sát.
- Không để credential trong command line, URL hoặc log.
- Kiểm tra quyền truy cập từ cả local và remote client.

Standard MBean interface là bề mặt quản trị. Một method như `resetStatistics()` hoặc setter thay đổi capacity có thể ảnh hưởng hệ thống thật. Chỉ công bố operation cần thiết, xác thực input và kiểm soát người được phép gọi.

Không dùng ObjectName làm cơ chế phân quyền. ObjectName định danh object; authorization phải được thực thi bởi connector/security layer và logic ứng dụng.

## 18. Lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Interface không theo quy ước `ClassNameMBean` | Đăng ký báo NotCompliantMBeanException | Đặt tên interface đúng theo implementation class |
| MBean interface không public | Provider không thể introspect hợp lệ | Công bố interface phù hợp và giữ hợp đồng ổn định |
| Hai instance dùng cùng ObjectName | InstanceAlreadyExistsException | Thiết kế domain/type/name duy nhất |
| Nối chuỗi giá trị động vào ObjectName | Lỗi parse hoặc tạo tên ngoài ý muốn | Dùng ObjectName.quote() cho key property |
| Dùng ObjectName pattern để đăng ký | Pattern không định danh một instance cụ thể | Dùng pattern chỉ cho queryNames/queryMBeans |
| Nhầm getter/setter với operation | Client không thấy attribute như mong đợi | Dùng JavaBeans naming convention |
| Đưa mọi method nghiệp vụ vào interface | Bề mặt quản trị quá rộng | Chỉ công bố attributes/operations cần thiết |
| Bỏ qua exception từ registerMBean | Ứng dụng tưởng MBean đã sẵn sàng | Xử lý lỗi đăng ký cụ thể và fail startup nếu bắt buộc |
| Kiểm tra isRegistered rồi giả định đăng ký chắc chắn | Race khi nhiều component cùng đăng ký | Xử lý InstanceAlreadyExistsException |
| Gọi operation tốn thời gian trong JMX thread | Làm chậm client và ảnh hưởng vận hành | Giới hạn thời gian, đưa việc dài vào job có trạng thái |
| Không đồng bộ MBean với thread nghiệp vụ | Snapshot không nhất quán | Thiết kế thread safety cho attributes và operations |
| Hủy đăng ký nhưng không cleanup tài nguyên | Thread/socket tiếp tục chạy | Quản lý lifecycle tài nguyên riêng |
| Mở remote JMX không xác thực | Lộ dữ liệu hoặc bị gọi operation trái phép | TLS, authentication, least privilege và network restriction |
| Đưa secret vào attribute/notification | Credential bị lộ qua công cụ quản trị | Không công bố secret; redact log và notification |

## 19. Bài tập thực hành

### Bài 1 — Vai trò của ba thành phần

MBeanServer, ObjectName và Standard MBean interface có nhiệm vụ gì?

**Đáp án:** interface mô tả hợp đồng quản lý; ObjectName định danh instance; MBeanServer đăng ký và điều phối thao tác lên instance.

### Bài 2 — Quy ước tên

Class tên `OrderMonitor` cần Standard MBean interface tên gì?

**Đáp án:** `OrderMonitorMBean`.

### Bài 3 — Attribute hay operation

`getQueueDepth()` và `resetStatistics()` được ánh xạ thế nào?

**Đáp án:** getQueueDepth tạo attribute QueueDepth chỉ đọc; resetStatistics là operation.

### Bài 4 — ObjectName

Trong `com.example:type=QueueMonitor,name=orders`, domain là phần nào?

**Đáp án:** `com.example`; các cặp key/value phía sau dấu hai chấm là key properties.

### Bài 5 — Duplicate registration

registerMBean ném InstanceAlreadyExistsException. Điều đó cho biết gì?

**Đáp án:** ObjectName đã có MBean đăng ký trong MBeanServer đó; cần xử lý ownership và naming, không tự unregister một instance không thuộc quyền quản lý.

### Bài 6 — Ghi attribute

API nào ghi Capacity thành 200?

**Đáp án:** gọi `setAttribute(name, new Attribute("Capacity", Integer.valueOf(200)))` sau khi kiểm tra quyền và giá trị.

### Bài 7 — Query

Muốn tìm mọi QueueMonitor trong domain com.example, dùng API nào?

**Đáp án:** tạo ObjectName pattern rồi gọi `queryNames(pattern, null)`.

### Bài 8 — Remote JMX

Có nên mở MBeanServer cho mạng công khai chỉ với ObjectName khó đoán?

**Đáp án:** không. ObjectName không phải cơ chế bảo mật; cần authentication, TLS, quyền tối thiểu và giới hạn mạng.

## Ghi nhớ

- `MBeanServer` là registry và điểm điều phối các thao tác quản lý; `ObjectName` định danh MBean trong server.
- ObjectName có dạng `domain:key=value,...`; dùng domain riêng và quote giá trị động bằng `ObjectName.quote()`.
- Standard MBean dùng interface tên `<ImplementationClassName>MBean`; getter/setter thành attributes, method khác thành operations.
- `ManagementFactory.getPlatformMBeanServer()` lấy platform MBeanServer dùng chung của JVM và có từ Java 5.
- Đăng ký bằng `registerMBean()`; xử lý duplicate, compliance và lifecycle exception rõ ràng.
- Dùng `getAttribute()`, `setAttribute()`, `invoke()` và `getMBeanInfo()` để đọc, ghi, gọi và khám phá metadata.
- ObjectName pattern dành cho query; không dùng pattern làm tên đăng ký.
- MBean methods có thể được gọi đồng thời với nghiệp vụ; thiết kế thread safety và tránh operation chặn lâu.
- MBeanRegistration và NotificationBroadcasterSupport hỗ trợ lifecycle callback và event notification.
- Remote JMX cần authentication, TLS, least privilege và giới hạn mạng; ObjectName không thay thế authorization.
