# DeltaManager, BackupManager và phạm vi lựa chọn

Trong một hệ thống Java web chạy trên **Apache Tomcat**, việc đặt nhiều Tomcat sau load balancer giúp phân phối tải và tăng khả năng tiếp tục phục vụ khi một node ngừng hoạt động. Nhưng nếu ứng dụng lưu trạng thái trong **HttpSession** của riêng từng JVM, request chuyển từ node A sang node B có thể không còn tìm thấy giỏ hàng, danh tính đăng nhập hoặc bước đang làm dở.

Tomcat cung cấp cơ chế **session replication** thông qua hệ thống clustering, trong đó **DeltaManager** và **BackupManager** là hai lựa chọn quan trọng. Chúng đều giải quyết một phần bài toán duy trì HTTP session khi node gặp lỗi, nhưng khác nhau đáng kể về số bản sao, lưu lượng mạng, bộ nhớ, độ phức tạp và hành vi failover.

Bài học thuộc chương **Cụm và tính sẵn sàng** của module **RUNTIME_SERVLET_CONTAINER_TOMCAT**. Nội dung đi từ kiến trúc cluster Tomcat/Tribes, cơ chế quản lý session, cách đánh đổi của từng Manager, cấu hình và kiểm thử đến giám sát, bảo mật và quyết định production. Trọng tâm là hiểu **khi nào DeltaManager hợp lý, khi nào BackupManager hợp lý, và khi nào không nên dùng cả hai**.

## 1. Vấn đề ban đầu: Tomcat cluster không đồng nghĩa session HA

Giả sử hai instance:

~~~text
                          +------------------+
Browser --HTTPS--> LB --->| Tomcat A         |
                          | /orders          |
                          | HttpSession S123 |
                          +------------------+

                          +------------------+
                      --->| Tomcat B         |
                          | /orders          |
                          | Không có S123    |
                          +------------------+
~~~

Với Manager lưu session cục bộ như **StandardManager** thông thường, session S123 trên A không tự xuất hiện trên B chỉ vì hai Tomcat dùng chung load balancer.

Nếu A chết:

1. LB phát hiện A không còn khỏe.
2. Request tiếp theo được đưa tới B.
3. B không tìm thấy session tương ứng nếu trạng thái chưa được chia sẻ/replicate.
4. Người dùng có thể phải đăng nhập lại hoặc mất dữ liệu chưa được lưu bền vững.

**Load balancing** giải quyết việc định tuyến request và phân phối tải. **Session replication** giải quyết việc nhân bản một phần trạng thái phiên HTTP. **High availability** cần phối hợp cả hai cùng các dependency và chiến lược phục hồi.

### 1.1. Không phải ứng dụng nào cũng cần replication

Một REST API stateless dùng token, hoặc ứng dụng lưu session trong một external store đáng tin cậy, có thể không cần session replication giữa các Tomcat JVM.

Nếu ứng dụng giữ nhiều trạng thái trong HttpSession và cần tránh mất phiên khi node fail, cần xem xét các giải pháp chia sẻ trạng thái, trong đó có DeltaManager và BackupManager.

### 1.2. Mục tiêu HA phải được xác định trước

| Mục tiêu | Ví dụ câu hỏi |
|---|---|
| Availability | Node hỏng, người dùng có tiếp tục truy cập được không? |
| Session continuity | Giỏ hàng và trạng thái đăng nhập có còn không? |
| RTO | Mất bao lâu để request được chuyển tới node khỏe? |
| RPO cho session | Có thể mất những thay đổi session mới nhất không? |
| Capacity sau failover | Các node còn lại có đủ sức nhận traffic không? |
| Consistency | Hai request đồng thời có cập nhật session xung đột không? |
| Operability | Có quan sát và xử lý được cluster partition hoặc stale state không? |

Tomcat session clustering **không mặc định cung cấp giao dịch phân tán với RPO bằng 0**. Cần làm rõ giới hạn này trước khi quyết định dùng Manager nào.

## 2. HTTP session khác user, connection và dữ liệu nghiệp vụ

Một **HttpSession** do Servlet container quản lý, thường được browser tham chiếu qua cookie **JSESSIONID**. Nó không phải:

- Một TCP connection.
- Một WebSocket Session.
- Một transaction JDBC.
- Một user account duy nhất.
- Một bản ghi database đã commit.
- Toàn bộ state của JVM.

Ví dụ:

~~~java
jakarta.servlet.http.HttpSession session =
        request.getSession();

session.setAttribute("cartId", "cart-123");
~~~

Đối với ứng dụng sử dụng Tomcat 9, các Servlet types tương ứng nằm trong namespace **javax.servlet**; với Tomcat 10.1+ là **jakarta.servlet**. Quy tắc replication không biến HttpSession thành database.

Một người dùng có thể mở nhiều HttpSession trên nhiều trình duyệt. Việc replicate session không tự đồng bộ state nghiệp vụ giữa các tab nếu application xử lý update không an toàn.

### 2.1. Chỉ lưu điều cần thiết vào session

Nên ưu tiên:

- ID hoặc DTO nhỏ, Serializable theo yêu cầu.
- Trạng thái tạm thời có thể khôi phục.
- Danh tính/role tối thiểu, được kiểm tra lại khi cần.
- Metadata thuộc phiên, không phải resource sống của JVM.

Không nên giữ:

- JDBC Connection, Statement, ResultSet.
- Thread, ExecutorService, socket, WebSocket connection.
- EntityManager/ORM Session sống lâu.
- File handle, native resource.
- Object graph cực lớn hoặc chứa secret không cần thiết.

Ngay cả object Serializable cũng chưa chắc phù hợp: dung lượng, chi phí serialization và khả năng tương thích qua phiên bản vẫn là vấn đề.

## 3. Các thành phần của Tomcat clustering

Tomcat clustering thường dựa trên các thành phần:

| Thành phần | Vai trò |
|---|---|
| **SimpleTcpCluster** | Điều phối các thành phần cluster trong phạm vi Engine hoặc Host |
| **Session Manager** | Quản lý HTTP sessions của Context, chọn DeltaManager hoặc BackupManager |
| **Apache Tribes Channel** | Truyền thông tin giữa các member: membership, messaging và transport |
| **Membership** | Nhận biết node nào thuộc cluster |
| **Sender/Receiver** | Truyền/nhận thông điệp qua các kết nối giữa các node |
| **ReplicationValve** | Tham gia phát hiện và gửi các thay đổi session theo lifecycle request |
| **ClusterSessionListener** | Nhận các thông điệp session replication phù hợp |
| **JvmRouteBinderValve** | Hỗ trợ tình huống đổi route của session ID khi failover với LB affinity, khi cấu hình |

~~~mermaid
flowchart TD
    A["Client / LB"]
    B["Tomcat A /orders"]
    C["HttpSession Manager A"]
    D["Tribes Channel A"]
    E["Tribes Channel B"]
    F["HttpSession Manager B"]
    G["Tomcat B /orders"]

    A --> B
    B --> C
    C --> D
    D <-->|"Cluster messages"| E
    E --> F
    F --> G
~~~

Một cluster có thể nằm ở scope **Engine** hoặc **Host** trong cấu hình Tomcat. Lựa chọn scope ảnh hưởng những web applications nào có thể dùng cluster.

### 3.1. Cluster không tự triển khai WAR

Thêm SimpleTcpCluster **không** làm các node tự sao chép WAR, class files, context descriptor hoặc cấu hình JNDI. Mọi node được kỳ vọng phục vụ cùng Context phải được deploy ứng dụng tương thích bằng quy trình riêng.

### 3.2. Apache Tribes không đồng nghĩa một database phân tán

Tribes hỗ trợ membership và message delivery. Nó không cung cấp đầy đủ durable storage, transaction log hoặc strong consistency như một database phân tán.

Nếu hai node chết đồng thời hoặc cluster partition, dữ liệu chưa được ghi bền vững vẫn có nguy cơ mất.

### 3.3. Kênh cluster là bề mặt bảo mật

Membership và replication traffic phải đi trên mạng tin cậy, với firewall/ACL và chính sách bảo mật tương ứng. Không mở cổng receiver hoặc multicast membership cho client Internet.

Nếu yêu cầu mã hóa/authentication giữa các node, cần kiểm tra giải pháp transport/điều khiển phù hợp với Tomcat/Tribes version đang dùng; **không giả định replication traffic mặc nhiên được mã hóa** chỉ vì public HTTPS dùng TLS.

## 4. DeltaManager là gì?

**DeltaManager** là một Session Manager hỗ trợ phân phối thay đổi session giữa các thành viên cluster. Mô hình điển hình là **all-to-all replication**: những session thuộc ứng dụng được nhân bản tới các node liên quan trong cluster, thay vì chỉ lưu một bản sao dự phòng duy nhất.

~~~mermaid
flowchart LR
    A["Tomcat A<br/>Primary request"]
    B["Tomcat B<br/>Session replica"]
    C["Tomcat C<br/>Session replica"]
    D["Tomcat D<br/>Session replica"]

    A -->|"Session delta"| B
    A -->|"Session delta"| C
    A -->|"Session delta"| D
~~~

Khi request được xử lý trên A và ứng dụng cập nhật HttpSession, cơ chế session replication có thể gửi những thay đổi đó qua channel tới các thành viên còn lại.

**Delta** ở đây nghĩa là truyền những cập nhật được theo dõi, không nhất thiết serialize và gửi lại toàn bộ session sau mọi HTTP request. Khi một node mới tham gia, có thể phát sinh hoạt động state transfer/đồng bộ ban đầu với chi phí khác hẳn một bản delta nhỏ.

### 4.1. Ưu điểm của DeltaManager

- Mô hình dữ liệu tương đối dễ hình dung trong một cluster nhỏ.
- Nhiều node có thể giữ bản sao session để xử lý failover.
- Không phải quyết định một backup node duy nhất cho mỗi session.
- Hữu ích để học và kiểm thử clustering trên hai hoặc vài node.

### 4.2. Đánh đổi của all-to-all

Giả sử N node cùng nhân bản sessions:

- Một thay đổi session có thể phải được chuyển tới nhiều node khác.
- Mỗi node có thể giữ nhiều bản sao session.
- Khi N tăng, replication network traffic, serialization và memory footprint tăng.
- Khi node join/restart, việc đồng bộ ban đầu có thể tạo tải đáng kể.
- Cluster rộng và nhiều ứng dụng stateful có thể vượt ngân sách mạng/bộ nhớ.

Vì vậy DeltaManager thường hợp với **cluster nhỏ, số node ổn định, session nhỏ và update rate kiểm soát được**, hơn là cluster lớn có hàng nghìn session cập nhật liên tục.

### 4.3. DeltaManager có chống được mọi mất session không?

Không. Ví dụ:

- A chết trước khi delta được gửi/nhận xong.
- Node đích vừa mất kết nối mạng.
- State transfer chưa hoàn tất.
- Session object không thể serialize hoặc deserialize.
- Ứng dụng có hai request đồng thời ghi xung đột state.
- Cả một failure domain hoặc nhiều node cùng hỏng.

Nên coi replication là **giảm xác suất mất session**, không phải bảo đảm mọi thay đổi cuối cùng luôn sẵn ở mọi nơi.

## 5. BackupManager là gì?

**BackupManager** cũng là Tomcat Session Manager cho clustering, nhưng theo mô hình **một bản sao dự phòng cho mỗi session** thay vì nhân bản đầy đủ đến mọi node.

~~~mermaid
flowchart LR
    A["Tomcat A<br/>Session primary"]
    B["Tomcat B<br/>Session backup"]
    C["Tomcat C<br/>Không mặc định giữ replica đó"]
    D["Tomcat D<br/>Không mặc định giữ replica đó"]

    A -->|"Session changes"| B
~~~

Hệ thống cluster sử dụng metadata/cơ chế phân phối để nhận biết backup và quản lý các session backup. Backup có thể thay đổi khi thành viên rời/vào cluster theo hành vi của implementation.

### 5.1. Ưu điểm của BackupManager

- Mỗi session không cần một bản sao ở mọi node.
- Thường tiết kiệm bộ nhớ và network bandwidth hơn all-to-all khi cluster lớn.
- Giảm số bản sao tạo ra bởi mỗi lần cập nhật session.
- Có thể phù hợp với số node nhiều hơn, với điều kiện ứng dụng và cluster topology được kiểm thử kỹ.

### 5.2. Đánh đổi của BackupManager

- Phải quản lý vị trí backup và sự thay đổi membership.
- Failover phức tạp hơn khi request tiếp theo tới node không giữ bản sao tương ứng.
- Backup availability và đường phục hồi phải được xác minh, không chỉ giả định LB chọn đúng node.
- Nếu primary và backup cùng bị mất, session có thể mất.
- Join/leave/partition và việc di chuyển trạng thái tạo thêm tình huống lỗi.
- Cần giám sát cluster map, replication failures và session recovery thật.

**BackupManager không tự tạo ra một shared session database và không bảo đảm một node bất kỳ có ngay mọi session.** Luồng tìm/khôi phục session phải được thử trên đúng version/topology của Tomcat và LB.

### 5.3. Vì sao BackupManager không phải bản nâng cấp mặc định?

Một pool có 2 node và vài trăm session nhỏ có thể không nhận được lợi ích đáng kể từ kiến trúc phức tạp hơn. Khi tăng số node và session update rate, lợi ích tiết kiệm replication có thể rõ hơn.

Quyết định phải dựa trên yêu cầu RTO/RPO, độ phức tạp vận hành và kết quả failover tests, chứ không chỉ chữ "backup".

## 6. So sánh DeltaManager và BackupManager

| Tiêu chí | DeltaManager | BackupManager |
|---|---|---|
| Phạm vi bản sao | Nhân bản session tới các node cluster liên quan | Primary và một backup cho mỗi session |
| Mô hình thường gọi | All-to-all replication | Primary–backup replication |
| Chi phí mỗi lần thay đổi | Tăng theo số node đích | Ít bản sao hơn; có metadata quản lý backup |
| Memory footprint toàn cụm | Có thể lớn khi mỗi node giữ nhiều sessions | Thường thấp hơn với cluster nhiều node |
| Node mới tham gia | Có thể cần state transfer lớn | Cần quản lý lại backup/metadata |
| Failover | Nhiều node có thể đã có replica | Phụ thuộc vị trí backup và cơ chế recovery |
| Quy mô thường phù hợp | Nhỏ, ít node, session nhỏ | Cluster nhiều node hơn, muốn giảm all-to-all |
| Độ phức tạp vận hành | Thường dễ hiểu hơn | Cần kiểm thử membership/backup placement |
| Bảo đảm không mất session | Không tuyệt đối | Không tuyệt đối |
| Thay thế JNDI/DB replication? | Không | Không |

Bảng là định hướng kiến trúc, không phải cam kết mức throughput hoặc downtime cụ thể. Với cùng node count, hiệu quả thực tế còn phụ thuộc session size, change rate, số Context và network.

### 6.1. Ước lượng số bản sao

Nếu toàn hệ thống có S đơn vị state session và N node:

- Với all-to-all, trong mô hình đầy đủ đơn giản, tổng bản sao có thể xấp xỉ **N × S**.
- Với primary + một backup, tổng bản sao có thể xấp xỉ **2 × S**.

Đây chỉ là cách hình dung, **không phải công thức chính xác cho bộ nhớ JVM**: còn object overhead, serialization buffers, metadata, placement, session expiration và implementation-specific caches.

### 6.2. Network fan-out

Nếu một node có K thay đổi session:

- DeltaManager có thể gửi thay đổi tới nhiều node khác, fan-out khoảng N−1 trong mô hình đơn giản.
- BackupManager thường gửi tới một backup, cộng traffic cho membership/map management.

Khi update rate hoặc payload lớn, chi phí all-to-all có thể cao hơn đáng kể. Tuy nhiên phải đo bytes/giây, serialization CPU và failover under load trước khi chọn.

## 7. Những điều kiện chung trước khi bật session replication

Cluster chỉ hoạt động hữu ích khi ứng dụng tuân thủ một số điều kiện.

### 7.1. Đánh dấu webapp distributable

Trong web.xml của ứng dụng, sử dụng phần tử **distributable** theo Servlet specification.

Ví dụ cấu trúc cho Servlet 6.0/Tomcat 10.1:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="https://jakarta.ee/xml/ns/jakartaee
                             https://jakarta.ee/xml/ns/jakartaee/web-app_6_0.xsd"
         version="6.0">
    <distributable/>
</web-app>
~~~

Đối với Tomcat 9/Servlet 4, namespace và web.xml version tương ứng khác. Phần tử distributable thể hiện ứng dụng được thiết kế cho môi trường phân tán; nó **không tự làm session Serializable** hoặc bật Tribes network nếu cluster chưa được cấu hình.

### 7.2. Các node phải phục vụ ứng dụng tương thích

- Cùng Context path (ví dụ /orders).
- WAR và class definitions tương thích để deserialize session.
- Cấu hình authentication/session policies tương thích.
- Cùng loại Manager khi cùng cơ chế cluster.
- Thống nhất phiên bản Tomcat/Tribes được phép hoạt động chung.
- Đảm bảo database/schema và downstream đủ tương thích với mixed-version rollout.

Không deploy /orders v1 trên A và /orders v2 không tương thích serialization trên B rồi kỳ vọng session luôn failover được.

### 7.3. Session attributes phải hỗ trợ serialization

~~~java
import java.io.Serializable;

public final class CartSnapshot implements Serializable {
    private static final long serialVersionUID = 1L;

    private final String cartId;
    private final int itemCount;

    public CartSnapshot(String cartId, int itemCount) {
        this.cartId = cartId;
        this.itemCount = itemCount;
    }

    public String getCartId() { return cartId; }
    public int getItemCount() { return itemCount; }
}
~~~

Với nhiều Tomcat session replication configurations, các giá trị đặt vào HttpSession cần **Serializable** để có thể chuyển tới node khác.

Object có field non-serializable, references quá lớn hoặc thay đổi class không tương thích có thể khiến replication hoặc restore thất bại. Dùng DTO nhỏ và ổn định thay vì object graph nghiệp vụ phức tạp.

### 7.4. Đừng giữ resource sống trong HttpSession

Không lưu Connection, ServletRequest, ServletResponse, live sockets, ExecutorService, lock, classloader hoặc web application context nặng vào HttpSession.

Ngay cả nếu object được bọc kiểu Serializable, nó có thể không có ý nghĩa khi giải mã trên JVM khác.

## 8. Cập nhật session đúng cách để delta được ghi nhận

Một lỗi phổ biến là lấy object từ session, sửa field bên trong rồi không gọi lại setAttribute().

**Ví dụ dễ gây thay đổi không được theo dõi đầy đủ:**

~~~java
Cart cart = (Cart) session.getAttribute("cart");
cart.addItem(item);
// Không gọi session.setAttribute("cart", cart) sau thay đổi.
~~~

Tùy Manager và cơ chế dirty tracking, việc sửa object in-place có thể **không được ghi nhận như một thay đổi session attribute để replicate**.

**Thực hành an toàn hơn:**

~~~java
Cart cart = (Cart) session.getAttribute("cart");
Cart updated = cart.withAddedItem(item);

session.setAttribute("cart", updated);
~~~

Ý tưởng là dùng đối tượng immutable/DTO và **setAttribute** rõ ràng sau khi cập nhật. Nếu dùng mutable object, vẫn phải có chính sách concurrency và serialization đúng.

### 8.1. Delta không phải theo dõi từng field Java

Tomcat không tự quan sát mọi thay đổi field của bất kỳ object nào thông qua bytecode instrumentation. Delta replication dựa trên các thao tác session được Manager theo dõi theo implementation.

Không mặc định một lệnh **cart.getItems().add(x)** sẽ tạo delta gửi sang node khác.

### 8.2. Những đường thay đổi cần test

- setAttribute / removeAttribute.
- Invalidate/logout.
- Tạo mới session.
- Thay đổi object nhiều lần trong một HTTP request.
- Request async hoặc background thread thay đổi session.
- Hai tab gửi request cập nhật cùng session đồng thời.
- Session expire đúng giữa request và failover.

Replication behavior có thể phụ thuộc thời điểm kết thúc request, ReplicationValve và tùy chọn session Manager; không xem setAttribute là một distributed transaction commit.

## 9. Thời điểm replication và giới hạn consistency

Một luồng đơn giản:

~~~mermaid
sequenceDiagram
    participant Client as Browser
    participant LB as Load Balancer
    participant A as Tomcat A
    participant B as Tomcat B

    Client->>LB: Request với JSESSIONID
    LB->>A: Route request
    A->>A: Xử lý Servlet, setAttribute()
    A->>B: Session update qua Tribes
    A-->>LB: HTTP response
    LB-->>Client: Response
    Note over A,B: Thứ tự và xác nhận replication phụ thuộc cấu hình
~~~

Sơ đồ chỉ mô tả tương tác khái niệm. Trong thực tế, cách dispatch, thời điểm gửi, synchronous/asynchronous channel send options và failure handling có thể thay đổi thứ tự quan sát và độ trễ.

### 9.1. Không coi response 200 là session đã có bản sao bền vững

Một request có thể trả 200 trong khi replication message chưa được các node nhận đủ, đặc biệt với chế độ gửi bất đồng bộ. Nếu primary hỏng đúng thời điểm đó, thay đổi mới nhất có thể chưa xuất hiện ở node failover.

### 9.2. Replication cũng không hoàn toàn giải quyết lost update

Hai request chạy đồng thời trên cùng hoặc hai node có thể đọc cùng trạng thái và ghi hai giá trị không tương thích. Session replication không tự làm việc cập nhật giỏ hàng thành transaction tuyến tính hóa.

Đối với dữ liệu quan trọng, dùng versioning/optimistic locking hoặc database transaction thay vì chỉ dựa vào session.

### 9.3. RPO và RTO phải được đo bằng failover test

- **RPO của session:** mức dữ liệu session tối đa có thể mất ở lần failover.
- **RTO:** mất bao lâu cho LB phát hiện node lỗi, route sang node khác và client hoạt động bình thường.

Không khẳng định RPO=0 hay RTO dưới một giây nếu chưa có kiểm thử thực tế của đúng topology.

## 10. Cấu hình tối thiểu để học Tomcat clustering

Ví dụ sau minh họa một **SimpleTcpCluster sử dụng DeltaManager** trong Host của Tomcat. Chỉ nên thử trên **mạng staging cô lập cho phép multicast**; đây không phải mẫu production có thể copy nguyên trạng.

Phần cấu hình trong **server.xml**, đặt dưới Host thích hợp:

~~~xml
<Host name="localhost"
      appBase="webapps"
      deployOnStartup="true"
      autoDeploy="false">

    <Cluster className="org.apache.catalina.ha.tcp.SimpleTcpCluster"
             channelSendOptions="8">

        <Manager className="org.apache.catalina.ha.session.DeltaManager"
                 expireSessionsOnShutdown="false"
                 notifyListenersOnReplication="true" />

        <Channel className="org.apache.catalina.tribes.group.GroupChannel">

            <Membership
                className="org.apache.catalina.tribes.membership.McastService"
                address="228.0.0.4"
                port="45564"
                frequency="500"
                dropTime="3000" />

            <Receiver
                className="org.apache.catalina.tribes.transport.nio.NioReceiver"
                address="auto"
                port="4000"
                autoBind="100"
                selectorTimeout="5000"
                maxThreads="6" />

            <Sender className="org.apache.catalina.tribes.transport.ReplicationTransmitter">
                <Transport className="org.apache.catalina.tribes.transport.nio.PooledParallelSender" />
            </Sender>

            <Interceptor className="org.apache.catalina.tribes.group.interceptors.TcpFailureDetector" />
        </Channel>

        <Valve className="org.apache.catalina.ha.tcp.ReplicationValve" />
        <Valve className="org.apache.catalina.ha.session.JvmRouteBinderValve" />

        <ClusterListener className="org.apache.catalina.ha.session.ClusterSessionListener" />
    </Cluster>
</Host>
~~~

Đoạn trên là một **mảnh của server.xml**, không phải toàn bộ server.xml. Nó phải nằm trong cấu trúc Service/Engine/Host hợp lệ theo cấu hình Tomcat đang dùng. Các class, properties và cách tạo cluster cần được đối chiếu với **version Tomcat thực tế** trước khi triển khai.

### 10.1. Ý nghĩa từng thành phần

- **SimpleTcpCluster:** bật integration cluster trong scope Host.
- **DeltaManager:** chọn chiến lược quản lý session.
- **GroupChannel:** kênh messaging của Apache Tribes.
- **McastService:** phát hiện members bằng multicast UDP trong ví dụ.
- **NioReceiver:** nhận thông điệp qua TCP.
- **ReplicationTransmitter/PooledParallelSender:** gửi thông điệp tới peers.
- **TcpFailureDetector:** hỗ trợ phát hiện node không còn reachable.
- **ReplicationValve:** gắn quá trình replication với request lifecycle.
- **JvmRouteBinderValve:** hỗ trợ thay đổi route session ID sau failover trong cấu hình tương ứng.
- **ClusterSessionListener:** nhận các thông điệp session qua cluster.

### 10.2. Cấu hình phải phù hợp mạng thực

Multicast có thể bị tắt hoặc không được hỗ trợ trong cloud, container networks và Kubernetes. Khi đó, cần một chiến lược membership discovery khác, ví dụ static membership theo công cụ/extension/version hỗ trợ, thay vì cố mở multicast ra mạng không được cấp phép.

Không tự tạo cấu hình StaticMembershipInterceptor bằng cách sao chép các giá trị member ID/port từ tài liệu của version khác mà không kiểm tra.

### 10.3. Receiver port, firewall và nhiều Tomcat trên một máy

Nếu chạy hai Tomcat JVM trên cùng host, chúng không thể dùng các địa chỉ/cổng lắng nghe trùng nhau. NioReceiver có thể có cơ chế chọn cổng khác trong phạm vi autoBind, nhưng production nên có **network inventory và firewall policy rõ**.

Cho phép traffic membership/replication **chỉ giữa các cluster members tin cậy**, không đưa các cổng đó ra Internet.

### 10.4. channelSendOptions cần hiểu đúng

Ví dụ dùng channelSendOptions="8" thường đại diện cấu hình gửi bất đồng bộ theo option của Apache Tribes; nó ảnh hưởng latency và mức bảo đảm biết được thông điệp đã được gửi/nhận.

Đừng coi thay một số option là cách đạt "synchronous durable replication" tự động. Cần xem đúng hằng số/options của Tribes version và thử failure modes, chi phí latency, acknowledgement cùng khả năng mất update.

## 11. Thay DeltaManager bằng BackupManager

Trong cùng vị trí khai báo Manager bên trong Cluster, có thể chọn:

~~~xml
<Manager
    className="org.apache.catalina.ha.session.BackupManager"
    expireSessionsOnShutdown="false"
    notifyListenersOnReplication="true" />
~~~

Đây là ví dụ **lựa chọn strategy**, không phải chỉ cần sửa một dòng rồi bỏ qua kiểm thử. Toàn bộ Cluster, membership, channel, valves, ứng dụng distributable và LB phải được cấu hình/phối hợp đúng.

### 11.1. Không cấu hình hai Session Managers cùng lúc

Không đặt đồng thời DeltaManager và BackupManager cho cùng một Context với kỳ vọng hai cơ chế sẽ hỗ trợ lẫn nhau. Chọn một chiến lược cho ứng dụng và một topology nhất quán.

### 11.2. Đồng nhất lựa chọn giữa các node

Những node tham gia cùng cluster và cùng Context cần tương thích về Manager, protocol, session data format và ứng dụng.

Không nên để một phần nodes dùng DeltaManager còn phần khác dùng BackupManager mà không có thiết kế chuyển đổi được hỗ trợ và test kỹ. Sự khác biệt này không tự là rolling upgrade an toàn.

### 11.3. Host scope và Context scope

Một Cluster đặt ở Host có thể ảnh hưởng những Context distributable thuộc Host đó. Điều này thuận tiện khi các ứng dụng cùng cần replication, nhưng tạo rủi ro nếu không phải ứng dụng nào cũng có payload Serializable hoặc cần cluster.

Trước khi bật ở Host/Engine, lập inventory các Context, Manager policy, session size, traffic và memory budget. Với nhiều ứng dụng khác yêu cầu, cần cân nhắc scope hẹp và các tùy chọn cấu hình Manager phù hợp version.

## 12. jvmRoute, sticky session và LB failover

Trong Tomcat, Engine có thể đặt **jvmRoute** riêng trên từng node:

~~~xml
<!-- Tomcat A: bên trong cấu trúc Engine của server.xml -->
<Engine name="Catalina" defaultHost="localhost" jvmRoute="node-a">
    <!-- Host và ứng dụng -->
</Engine>
~~~

~~~xml
<!-- Tomcat B -->
<Engine name="Catalina" defaultHost="localhost" jvmRoute="node-b">
    <!-- Host và ứng dụng -->
</Engine>
~~~

Một số load balancer có thể sử dụng route suffix của JSESSIONID để đưa request tới node tương ứng. Cần cấu hình LB thật sự hiểu routing này; **đặt jvmRoute trên Tomcat không tự làm LB sticky**.

### 12.1. Sticky routing đem lại lợi ích gì?

- Giảm số lần request đi tới node không trực tiếp sở hữu trạng thái phiên.
- Giảm áp lực truy cập/khôi phục replica trong nhiều topology.
- Hỗ trợ tính địa phương của cache/session dữ liệu.
- Giảm khó khăn khi request cùng session đến nhiều node xen kẽ.

Tuy nhiên affinity cũng có thể gây **mất cân bằng tải**, ví dụ nhiều user hoạt động đều dồn vào một node.

### 12.2. Khi node A mất

~~~mermaid
sequenceDiagram
    participant User as Browser
    participant LB as Load balancer
    participant A as Tomcat A
    participant B as Tomcat B

    User->>LB: Request với session route node-a
    LB->>A: Forward
    Note over A: Node A không phản hồi
    LB->>B: Failover request theo policy
    B->>B: Tìm/recover session replica nếu có
    B-->>LB: Response
    LB-->>User: Response
~~~

B có phục hồi được state hay không phụ thuộc việc session đã được replicate, BackupManager/DeltaManager strategy, network membership, app compatibility và đường recovery. Failover không được bảo đảm chỉ bởi LB.

### 12.3. Vai trò JvmRouteBinderValve

Khi failover được xử lý đúng, JvmRouteBinderValve có thể hỗ trợ cập nhật route suffix của session ID theo node mới để LB affinity ổn định trở lại.

Điều này không đồng nghĩa quản lý session tạo mới ở mọi request hay biến LB thành session store. Cần kiểm chứng cookie Set-Cookie, route và identity sau failover trên đúng Tomcat/LB version.

### 12.4. Health checks và drain

LB nên loại node không ready khỏi những kết nối mới, nhưng readiness chỉ đại diện khả năng phục vụ ứng dụng nếu được cấu hình đúng Context. Khi rolling deployment, cần drain theo chiến lược session/long-running request và capacity headroom.

Không dùng HTTP 200 ở trang ROOT mặc định làm health check cho ứng dụng thực nằm trong Context /orders.

## 13. Bài toán bộ nhớ theo quy mô cluster

Một ví dụ ước lượng đơn giản:

~~~text
Tổng logical HTTP sessions: 10.000
Dữ liệu ứng dụng mỗi session: 20 KiB
Nodes: 4

Logical session data: khoảng 200 MiB

DeltaManager, mô hình full replica trên mỗi node:
  khoảng 4 bản sao toàn tập -> khoảng 800 MiB dữ liệu application

BackupManager, primary + một backup:
  khoảng 2 bản sao toàn tập -> khoảng 400 MiB dữ liệu application
~~~

Các con số cố ý bỏ qua overhead object, hash maps, buffers, serialization, JVM, replication metadata, khác biệt size theo node và cache. Chúng chỉ giúp thấy **số bản sao thay đổi memory budget**.

### 13.1. Session size quan trọng hơn số user đơn lẻ

Hai ứng dụng cùng 10.000 sessions nhưng:

- App A lưu 2–3 định danh nhỏ.
- App B giữ hàng trăm objects, giỏ hàng và dữ liệu tra cứu lớn.

B sẽ có chi phí serialization, memory và network lớn hơn nhiều dù activeSessions giống nhau.

### 13.2. Đo chi phí cập nhật

Một session ít thay đổi sau login khác session được setAttribute vài lần ở mỗi API request. Với all-to-all replication, update frequency cao tạo fan-out nhiều hơn.

Phân tích:

- Số session updates/giây.
- Kích thước serialized delta.
- Số node đích.
- Replication network throughput.
- CPU serialization/deserialization.
- Tail latency của HTTP requests.
- Latency state transfer khi node restart.

### 13.3. Không coi replication là giải pháp unlimited scale-out

Khi số node tăng, không chỉ HTTP capacity tăng: session copies, network membership, cluster startup/recovery cũng thay đổi. Với ứng dụng rất lớn, cần đánh giá external session store hoặc giảm state ở server thay vì kéo all-to-all lên hàng chục node.

## 14. Failover với DeltaManager: kỳ vọng và giới hạn

Giả sử 3 Tomcat nodes A/B/C cùng chạy /orders và dùng DeltaManager.

1. Client bắt đầu request trên A.
2. A tạo session và cập nhật giỏ hàng.
3. State được gửi đến B/C theo cơ chế replication.
4. A chết khi client đang gửi request mới.
5. LB chuyển request tới B hoặc C.
6. Nếu replica tương thích và đã nhận cập nhật cần thiết, session có thể tiếp tục.
7. Nếu cập nhật gần nhất chưa đến hoặc replica lỗi, client có thể thấy state cũ hoặc mất phiên.

### 14.1. Thử cả mất node đột ngột và shutdown có kiểm soát

- **Graceful shutdown/drain:** có thể giảm in-flight requests và cho replication hoàn tất.
- **Crash/power loss:** mô phỏng node biến mất không có cơ hội cleanup.
- **Network isolation:** node còn sống nhưng không giao tiếp được với peers.
- **Restart/join:** cần xử lý state transfer/catching up.

Chỉ test shutdown lịch sự sẽ không đủ để đánh giá HA khi host hoặc process chết đột ngột.

### 14.2. Đừng giả định mọi replica mới nhất như nhau

Trong asynchronous delivery, nếu A gửi update và mất trước khi peer xử lý, các node khác có thể giữ state cũ. Cần ứng dụng chấp nhận trạng thái phiên cũ trong một số trường hợp hoặc lưu những dữ liệu quan trọng vào database có transaction phù hợp.

## 15. Failover với BackupManager: đường dự phòng

Giả sử A là node hiện xử lý session và B được chọn làm backup của session đó, còn C không mặc định giữ replica.

~~~text
A: primary S123
B: backup  S123
C: không mặc định có bản S123
~~~

Khi A hỏng:

- Cơ chế BackupManager và cluster cần giúp tìm/khôi phục session dựa trên bản backup.
- LB sẽ chuyển request tới node khỏe theo health/routing policy.
- Đường tìm/khôi phục có thể phức tạp hơn việc session đã sẵn trên mọi node.
- Phải kiểm chứng đúng hành vi khi request tới B và khi tới C, không chỉ một đường may mắn.

### 15.1. Primary và backup cùng hỏng

Nếu A và B cùng thuộc một máy vật lý, rack, availability zone hoặc failure domain dễ bị mất đồng thời, việc có backup không bảo đảm mức HA kỳ vọng.

Cần quan sát **backup placement/failure domains**, không chỉ số node logical.

### 15.2. Node membership thay đổi

Khi backup node rời cluster, cần có quá trình chọn/chuyển backup khác theo implementation và membership state. Trong giai đoạn chuyển tiếp, mức bảo vệ session có thể thay đổi.

Đo thời gian phục hồi backup và tỷ lệ session còn khôi phục được sau khi một node rời/nhập cluster.

### 15.3. Bao nhiêu node là đủ?

Không có một ngưỡng node count phổ quát. Khi cluster chỉ có hai node, khác biệt về số bản sao của mỗi session giữa all-to-all và primary–backup có thể không lớn. Với nhiều node hơn, chi phí all-to-all tăng, nhưng BackupManager cần vận hành cơ chế backup/recovery phức tạp.

Quyết định bằng kết quả performance/failover tests, không chỉ theo số node.

## 16. Session consistency trong hai request đồng thời

Giả sử người dùng mở hai tab:

~~~text
Tab 1 đọc cart phiên bản 7
Tab 2 đọc cart phiên bản 7

Tab 1 thêm item A -> cart phiên bản 8
Tab 2 thêm item B -> cart phiên bản 8 khác

Replicated state sau cùng phụ thuộc thứ tự xử lý,
không tự đảm bảo có cả item A và B
~~~

Đây là vấn đề **application-level lost update**, không được giải quyết triệt để bằng việc chọn DeltaManager hoặc BackupManager.

### 16.1. Tránh ghi state nghiệp vụ quan trọng bằng overwrite đơn giản

Với shopping cart, checkout, quyền truy cập hoặc order state quan trọng, nên dùng:

- Database transactions.
- Optimistic locking/version columns.
- Idempotency keys.
- Atomic operations trong storage hỗ trợ.
- Business event log khi cần audit/replay.

Session chỉ nên giữ định danh giỏ hàng hoặc state có thể khôi phục từ kho dữ liệu bền vững.

### 16.2. Không ghi session từ background thread tùy tiện

Một scheduler/async task thay đổi HttpSession ngoài lifecycle request có thể không được replication valve phát hiện theo cách dự kiến. Nếu cần cập nhật theo background event, thiết kế storage/event model tương ứng và kiểm thử replication.

### 16.3. Không nhầm replication với đồng bộ dữ liệu dùng chung

Một static ConcurrentHashMap trong JVM A không tự xuất hiện trên B. Các services, caches, scheduled jobs và WebSocket subscriptions phải có chiến lược HA riêng nếu cần.

## 17. Replication không thay thế các tầng HA khác

| Thành phần | Có tự được Delta/Backup replicate? | Giải pháp cần xem xét |
|---|---|---|
| HttpSession attributes được hỗ trợ | Có, theo Manager/config/conditions | Session replication đúng |
| JDBC transaction đang chạy | Không | DB transaction/retry/idempotency |
| Database records | Không | Database HA/replication riêng |
| WAR và Context XML | Không | Deployment automation |
| File upload trên local disk | Không | Shared/object storage phù hợp |
| Static JVM map/cache | Không | Distributed cache/pub-sub nếu cần |
| WebSocket TCP connection | Không | Reconnect/resubscribe |
| Background scheduler | Không | Leader election, distributed scheduling |
| In-flight HTTP request | Không | Client retry/idempotency, graceful drain |
| Authentication secret/keys | Không | Secret management thống nhất |
| Reverse proxy/LB health | Không | LB HA, health checks và routing |

### 17.1. WebSocket là một kết nối vật lý

Một WebSocket connection đang mở trên A sẽ đứt nếu A chết. HttpSession replication không di chuyển socket sang B.

Client phải reconnect, xác thực lại nếu cần, resubscribe và khôi phục event cursor/state qua cơ chế ứng dụng.

### 17.2. Database vẫn là điểm lỗi chung

Hai Tomcat có thể hoàn hảo về session replication, nhưng nếu dùng một database đơn lẻ bị hỏng, thao tác nghiệp vụ vẫn thất bại. Kiến trúc HA end-to-end phải đánh giá DB, cache, message broker, DNS và LB.

### 17.3. Sticky session không phải durable storage

Affinity giúp cùng user vào đúng node khi node còn sống. Khi node mất, cần replica/shared store hoặc chấp nhận session loss. Không báo hệ thống "clustered" chỉ vì LB đang sticky.

## 18. Khi nào nên chọn DeltaManager?

DeltaManager là ứng viên phù hợp khi:

1. **Cluster nhỏ**, số node ít và ít thay đổi topology.
2. Session có dữ liệu **nhỏ, Serializable và tương đối ổn định**.
3. Tần suất update session không quá cao.
4. Memory/network đủ chỗ cho nhiều bản sao.
5. Muốn mô hình failover dễ hình dung khi mỗi node có session replica.
6. Có chiến lược tương thích session class giữa các lần deploy.
7. Đã thử fault injection, không chỉ chạy health checks.

Ví dụ: một portal nội bộ có hai Tomcat nodes và vài trăm sessions, mỗi session chỉ chứa user ID, role IDs và lựa chọn giao diện. All-to-all có thể đủ đơn giản, nhưng vẫn cần đo serializing, session count và failover.

### 18.1. Những dấu hiệu cần đánh giá lại DeltaManager

- Thêm node làm replication bandwidth tăng nhanh.
- Heap bị chiếm bởi session replicas.
- p95 request tăng khi session updates nhiều.
- Node restart/state transfer kéo dài.
- Cluster membership thường xuyên thay đổi.
- Session object graph lớn, khó migrate qua các bản WAR.

Khi đó, cần xem BackupManager, external session store hoặc giảm state thay vì chỉ tăng heap.

## 19. Khi nào nên chọn BackupManager?

BackupManager đáng cân nhắc khi:

- Cluster có nhiều nodes và all-to-all quá tốn.
- Session count/update rate đủ cao để lợi ích giảm bản sao rõ rệt.
- Đội vận hành hiểu backup placement, membership change và session recovery.
- Có test request sau failover tới **node giữ backup** và **node không giữ backup trực tiếp**.
- Primary và backup được phân bố theo failure domain hợp lý.
- Có telemetry cho replication failures, member loss và user session continuity.
- RPO/RTO yêu cầu tương thích với in-memory replica.

Ví dụ: một cụm sáu Tomcat nodes với hàng nghìn sessions thay đổi nhiều lần mỗi phút. Chỉ giữ primary + backup có thể giảm đáng kể chi phí so với nhân bản toàn bộ tới mọi node.

### 19.1. Không chọn BackupManager chỉ theo node count

Nếu ứng dụng không dùng HttpSession hoặc chỉ lưu state trong external store, BackupManager thêm complexity mà không tạo lợi ích tương ứng.

Với cluster chỉ hai node, số replica trong hai mô hình có thể gần nhau, nên chi phí vận hành và test reliability có thể quan trọng hơn tiết kiệm memory.

### 19.2. Không có bảo đảm khi primary và backup cùng hỏng

Một backup trên cùng physical host/rack/availability zone với primary có thể mất cùng lúc. Backup placement phải xét **failure domain**, không chỉ số lượng JVM.

## 20. Khi nào không nên dùng cả hai?

| Điều kiện | Hướng thiết kế đáng cân nhắc |
|---|---|
| REST API stateless, không dùng HttpSession | Không cần session replication |
| State cần tồn tại qua restart nhiều node | Shared/durable session store |
| Cluster autoscale liên tục trong cloud | Stateless hoặc shared session model |
| Session quá lớn hoặc khó serialize | Giảm state, lưu business state vào DB |
| Checkout/order cần consistency nghiêm ngặt | Database transaction, versioning, idempotency |
| RPO gần zero với dữ liệu quan trọng | Durable storage/transaction architecture |
| Ứng dụng chủ yếu dùng WebSocket | Reconnect/subscription recovery |
| Network cluster không được bảo vệ | Tránh mở Tribes không an toàn |
| Mixed-version rollout liên tục | Versioned schema/externalized state |

### 20.1. External session store không miễn phí

Một shared store (như Redis khi ứng dụng/framework hỗ trợ) có thể giảm phụ thuộc session local và dễ scale-out, nhưng lại tạo dependency mới: replication/HA cho store, expiry semantics, schema compatibility, TLS/auth, latency và capacity.

Đừng coi lựa chọn store ngoài luôn tốt hơn Tomcat Manager; cần đo đúng SLO.

### 20.2. Stateless không xóa bài toán bảo mật

Token-based authentication vẫn cần expiry, revocation, key rotation, cookie/CSRF policy tương ứng và replay protection. Không dùng token dài hạn thiếu kiểm soát chỉ để tránh server-side session.

## 21. Ma trận phạm vi lựa chọn

| Tiêu chí | DeltaManager | BackupManager | Stateless/shared store |
|---|---|---|---|
| Hai node, session nhỏ | Thường hợp lý | Có thể nhưng lợi ích giới hạn | Tùy thiết kế |
| Nhiều node, update rate cao | Fan-out có thể đắt | Đáng đánh giá | Đáng đánh giá |
| State lớn | Không khuyến khích | Vẫn có chi phí replica | Nên giảm state trước |
| Cluster thay đổi topology liên tục | State transfer có thể nặng | Backup reassignment cần test | Có thể phù hợp hơn |
| Cần consistency transaction nghiêm | Không bảo đảm | Không bảo đảm | Cần durable business storage |
| Mixed-version WAR rollout | Cần tương thích Serializable | Cần tương thích Serializable | Cần schema compatibility |
| Network replication không tin cậy | Rủi ro | Rủi ro | Chọn phương án hạ tầng hỗ trợ |
| Chỉ cần session failover | Phù hợp | Phù hợp | Tùy SLO |
| Cần HA cho DB/file/WebSocket | Không giải quyết | Không giải quyết | Giải pháp HA riêng |

### 21.1. Các bước quyết định

1. Inventory session attributes của mọi Context.
2. Đo session count, serialized size và update rate.
3. Xác định mức mất session/last update chấp nhận được.
4. Định nghĩa RPO, RTO và capacity sau failover.
5. Tính số node và failure domains.
6. Đánh giá LB route/affinity/health checks.
7. Kiểm tra mạng nội bộ, security và support của Tomcat version.
8. Chạy test cùng workload với DeltaManager và BackupManager khi khả thi.
9. Đo memory/network/latency, failover và recovery.
10. Chọn kiến trúc đơn giản nhất đáp ứng mục tiêu.

Không chọn chỉ vì một sơ đồ hoặc một benchmark của hệ thống khác.

## 22. Membership, failure detector và network partition

Một node có thể biến mất khỏi membership vì:

- Process hoặc host crash.
- Network segmentation.
- Firewall sai hoặc multicast bị chặn.
- GC pause dài, CPU starvation.
- Receiver port conflict.
- Lỗi DNS/member discovery.
- Delay/loss trên đường replication.

### 22.1. Partition có thể khiến session stale

~~~text
Partition A: Tomcat 1, Tomcat 2
Partition B: Tomcat 3, Tomcat 4

LB vẫn có thể đưa request tới cả hai nhóm
nhưng replication messages không thông nhau
~~~

Khi đó, hai nhóm có thể có các phiên bản session khác nhau. Tomcat SimpleTcpCluster không tự tạo ra một distributed database có quorum/consensus và giải quyết mọi split-brain.

### 22.2. Ứng phó partition

- Đánh dấu node/partition không healthy theo policy.
- Giảm khả năng cùng user bị route qua hai nhóm.
- Thu thập Tribes membership/replication errors.
- Không dựa vào session state để commit dữ liệu nghiệp vụ quan trọng.
- Xác nhận state consistency sau khi network phục hồi.
- Tránh restart hàng loạt làm mất tất cả bản sao in-memory.

### 22.3. Backup node theo failure domain

Nếu cần chịu được mất một zone, việc primary và backup nằm cùng zone không đạt yêu cầu. Phải xét topology/routing và giới hạn phát hiện/thay thế backup của đúng cluster implementation.

## 23. Rolling deployment và Serializable compatibility

Một rollout hai node:

~~~text
T0: A(v1), B(v1)
T1: A(v2), B(v1)  => mixed-version period
T2: A(v2), B(v2)
~~~

Session tạo ở v1 có thể được deserialize trên v2 trong giai đoạn failover. Nếu class/session attribute không tương thích, có thể gặp **InvalidClassException**, **ClassNotFoundException** hoặc mất state khi restore.

### 23.1. Quy tắc bảo vệ phiên

- Dùng DTO session nhỏ với schema/version rõ.
- Tránh lưu ORM entity, framework context và object graph phức tạp.
- Kiểm thử session được tạo **trước khi deploy** và truy cập **sau khi deploy**.
- Giữ Context path/cookie settings nhất quán.
- Kiểm tra auth secret/keys và role logic.
- Thử chuyển request qua các node mixed-version.
- Đảm bảo database schema tương thích trước/sau rollback nếu cần.

### 23.2. Không mặc định rolling deploy luôn zero-session-loss

Nếu release thay đổi mạnh session schema, cần một chiến lược rõ:

- Migration/versioned state.
- Drain và login lại có thông báo.
- Shared session store có schema migration.
- Tránh mixed-version window không tương thích.
- Rollback policy tính đến trạng thái session đã được viết bởi v2.

Tomcat cluster không tự chuyển đổi object Java giữa hai phiên bản ứng dụng.

## 24. Bảo mật replication và serialization

Session có thể chứa user identity, roles và metadata nhạy cảm. Dữ liệu này được truyền giữa các node; cluster channels là bề mặt cần bảo vệ.

### 24.1. Các kiểm soát cần có

- Mạng nội bộ tách biệt, network ACL/firewall.
- Chỉ các members được phép kết nối vào Receiver/Membership.
- Không mở Tribes ports ra Internet.
- Chính sách encryption/authentication tương ứng với version và topology.
- Cập nhật Tomcat/JDK định kỳ.
- Cảnh báo member lạ hoặc replication traffic bất thường.
- Giới hạn quyền truy cập logs và diagnostics.

**Public HTTPS không tự mã hóa cluster traffic.** Phải kiểm tra đường truyền Tomcat-to-Tomcat riêng.

### 24.2. Serialization không phải public API an toàn

Peer nhận serialized session data nên chỉ tin các node đã được xác thực/kiểm soát. Không cho client tùy ý gửi dữ liệu Java serialized vào cluster receiver.

Tránh lưu password, long-lived secrets, private keys hoặc object nhạy cảm không cần thiết vào session. Không log raw JSESSIONID hay dump toàn bộ session attributes.

## 25. Monitoring và alerting

| Nhóm | Metrics/events cần quan sát |
|---|---|
| Session Manager | Active, created, expired, rejected theo Context |
| Membership | Members count, join/leave, peer unreachable |
| Replication | Send/receive failures, queue latency/bytes khi được hỗ trợ |
| JVM | Heap, GC, CPU, threads, classloader behavior |
| Application | HTTP 5xx, 401/login lại, p95/p99 |
| LB | Node health, sticky route, failover events |
| Business | Cart continuity, successful transactions |
| Deployment | Node WAR version, Context status, restart markers |

Tomcat JMX MBeans và tên attribute phụ thuộc phiên bản và implementation. Một Manager ObjectName có thể giống:

~~~text
Catalina:type=Manager,host=localhost,context=/orders
~~~

Đây là ví dụ. Duyệt MBeans trên đúng instance và kiểm chứng bằng test thay vì hardcode.

### 25.1. Không cộng số bản sao thành số users

Với DeltaManager, cùng logical session có thể hiện diện trên nhiều JVM; với BackupManager cũng có primary/backup. Tổng activeSessions trên mọi node không trực tiếp là số user online.

Muốn đo unique users phải có cơ chế nghiệp vụ/deduplication phù hợp.

### 25.2. Cảnh báo gắn với hành động

- Member count giảm bất thường -> kiểm tra mạng/JVM/deploy.
- Replication failure tăng -> kiểm tra receiver/sender/logs.
- 401 tăng sau failover -> kiểm tra cookie/affinity/session recovery.
- Heap/network peak sau node join -> kiểm tra state transfer.
- Node version khác kỳ vọng -> dừng rollout và kiểm tra inventory.
- Session continuity test fail -> xem failover trace và dữ liệu replica.

Phân biệt maintenance/deploy event có chủ đích với node loss bất thường để giảm cảnh báo sai.

## 26. Thực hành cấu hình và kiểm tra hai Tomcat nodes

Môi trường staging giả định:

~~~text
Tomcat A:
  host: node-a.internal.example
  Engine jvmRoute: node-a
  Context: /orders

Tomcat B:
  host: node-b.internal.example
  Engine jvmRoute: node-b
  Context: /orders

Load balancer:
  Public: https://staging.example.com/orders
  Health check: /orders/internal/health/ready
  Affinity: phù hợp jvmRoute nếu được chọn
~~~

Đây là topology minh họa. Chỉ chạy trong mạng cô lập và trên hệ thống bạn được phép kiểm thử.

### 26.1. Preflight

1. Hai Tomcat JVM dùng phiên bản/cấu hình cluster tương thích.
2. Cùng một WAR và Context path trên hai nodes.
3. web.xml có phần tử distributable.
4. Các session attributes cần thiết đều Serializable.
5. SimpleTcpCluster và kênh Tribes hoạt động giữa hai nodes.
6. Chọn **một** Manager nhất quán, thử DeltaManager trước.
7. Membership và Receiver ports được cấu hình đúng firewall.
8. LB health/affinity test được.
9. JMX/metrics/logs ghi đủ theo Context và node.
10. Có quyền restart một node staging và đường rollback rõ.

### 26.2. Endpoint kiểm tra session chỉ dùng trên staging

Ví dụ Jakarta Servlet (Tomcat 10.1+):

~~~java
package com.example.orders.testing;

import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;

import java.io.IOException;
import java.util.UUID;

@WebServlet("/internal/session-probe")
public class SessionProbeServlet extends HttpServlet {

    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {

        HttpSession session = request.getSession();

        String probe = (String) session.getAttribute("probe");
        if (probe == null) {
            probe = UUID.randomUUID().toString();
            session.setAttribute("probe", probe);
        }

        String node = System.getProperty("node.label", "unknown");

        response.setContentType("text/plain;charset=UTF-8");
        response.getWriter().write(
            "node=" + node + ", probe=" + probe
        );
    }
}
~~~

Probe này tạo một String Serializable trong session và trả về giá trị test. **Không triển khai endpoint không xác thực này trên public production**; giới hạn bằng network policy/auth và data test. Nó không trả JSESSIONID và không in session attributes nhạy cảm.

Đặt system property **node.label** theo runtime staging để phân biệt node, không nhầm nó với Engine jvmRoute.

### 26.3. Gửi request qua LB

Từ máy thử được cấp phép, sử dụng chứng chỉ HTTPS hợp lệ:

~~~bash
curl --fail-with-body \
  --cookie-jar ./probe-cookies.txt \
  --cookie ./probe-cookies.txt \
  https://staging.example.com/orders/internal/session-probe
~~~

Gọi nhiều lần và xác minh **probe không đổi** khi dùng cùng cookie. Cookie jar chứa session credential; không commit vào repository, không chia sẻ và cần xóa an toàn sau test.

### 26.4. Đo việc replication trước khi ngắt node

- Session trên node chủ được tạo thành công.
- Channel membership cho thấy các peers khỏe.
- Không có serialization/replication errors.
- Có session state tương ứng tại node backup/replica theo cơ chế của Manager.
- LB route request theo policy dự kiến.
- Client sử dụng cùng cookie, không vô tình mở session mới.

## 27. Fault injection: kiểm tra failover và recovery

Sau khi đã tạo session thử và xác minh cluster healthy:

1. Xác định node đang phục vụ request cùng session.
2. Ghi session probe, route, timestamp và Manager metrics.
3. Ngừng node đó đột ngột trong staging theo kế hoạch test.
4. Gửi request tiếp theo **bằng cùng cookie** qua LB.
5. Xác minh request chuyển tới node khỏe.
6. Xác minh session probe còn nguyên theo policy hay bị mất.
7. Ghi thời gian lỗi, HTTP status và **RTO**.
8. Đối chiếu state cuối cùng để ước lượng **RPO cho session**.
9. Đợi cluster membership cập nhật.
10. Khởi động lại node, quan sát join/state recovery.
11. Đo CPU, network và memory trong state transfer.
12. Chạy lại với BackupManager trong **một test run riêng**.

### 27.1. Những fault scenarios bắt buộc nên thử

| Tình huống | DeltaManager | BackupManager |
|---|---|---|
| Primary crash, peer khỏe | Session replica có thể giúp phục hồi | Backup/recovery path phải hoạt động |
| Peer/backup chết trước primary | Nhiều replicas có thể còn | Cần xử lý reassign backup |
| Primary và backup cùng chết | Tùy những replica khác | Nguy cơ mất session cao |
| Node join sau khi cluster đã có sessions | Xem state transfer | Xem backup/map rebuild |
| Network partition | Có nguy cơ stale/conflicting state | Có nguy cơ mất backup/recovery |
| Rolling WAR với class thay đổi | Deserialize compatibility | Deserialize compatibility |
| Load balancer gửi failover tới node khác | Phải có replica hợp lệ | Phải thử đường tìm/recover backup |
| Session attributes lớn | Đo all-to-all traffic/heap | Đo primary+backup traffic/heap |

### 27.2. Failover PASS nghĩa là gì?

Không chỉ HTTP 200. Cần đồng thời:

- Request thực sự đến node mới.
- Session identity/state theo test contract được giữ.
- Không tạo session rỗng bất ngờ.
- 401/login lại không tăng ngoài policy.
- Không mất hoặc nhân đôi một nghiệp vụ quan trọng.
- LB và membership phục hồi đúng.
- Replication không có lỗi kéo dài sau node join.
- RTO/RPO nằm trong mục tiêu được duyệt.

### 27.3. Kiểm thử dưới tải

Một test failover với một user có thể thành công nhưng khi 3.000 sessions cùng chuyển node, p95/JDBC pool/heap tăng mạnh.

Cần thêm bài test tải đại diện:

- Baseline trước sự cố.
- Kill một node.
- Đo RPS, 5xx, latency, session continuity.
- Theo dõi capacity node còn lại.
- Khôi phục node và đo state transfer.
- Xác minh hệ thống trở lại baseline.

Đây là fault-injection/load test, chỉ thực hiện khi có quyền, capacity headroom, isolation và abort plan.

## 28. Benchmark DeltaManager và BackupManager đúng cách

Nếu muốn chọn bằng dữ liệu, cần **cùng workload và hạ tầng**:

| Thành phần | Phải giữ tương đương |
|---|---|
| Tomcat/JDK/WAR | Version và checksum |
| Số nodes | Cùng số lượng và phân bố |
| Session population | Cùng session count, size và TTL |
| Update frequency | Cùng setAttribute/removeAttribute rate |
| HTTP workload | Cùng request mix và auth/session flow |
| Database | Cùng dữ liệu, schema và giới hạn |
| Network | Cùng độ trễ/bandwidth |
| JVM | Cùng heap/GC/container quotas |
| LB | Cùng routing/health policy |
| Test generator | Cùng arrival profile và capacity |

Đo:

1. CPU của từng JVM.
2. Heap và post-GC baseline.
3. Network bytes/giây giữa nodes.
4. Session serialization/replication errors.
5. HTTP p95/p99 và 5xx.
6. Active sessions/replica count khi có.
7. RTO/RPO khi failover.
8. Tốc độ state transfer/recovery khi node join.
9. Độ ổn định qua nhiều giờ hoặc nhiều lần restart.

### 28.1. Đừng nhầm giảm network với tăng HA

BackupManager có thể dùng ít replication traffic hơn, nhưng RTO/RPO lại khác nếu failover phải tìm đúng backup hoặc membership chưa ổn. Quyết định cần đánh giá **đồng thời performance và reliability**.

### 28.2. Giới hạn từ load generator và cache

Một benchmark chỉ gửi GET vào cache mà không cập nhật session sẽ không làm rõ chi phí của Delta/Backup replication.

Cần có thao tác setAttribute đúng tỷ lệ thực, session creation/expiry, logout và vài hành vi yêu cầu serializing state. Không tạo session lớn bất thường nếu production không có.

## 29. Bảng xử lý sự cố clustering

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Session mất khi failover | Không bật replication hoặc chưa nhận delta | web.xml distributable, Manager, Tribes logs |
| Cluster chỉ thấy một member | Multicast/network/Receiver lỗi | Firewall, discovery, ports, member list |
| Tomcat A khỏe, B không khôi phục session | Replica/backup chưa sẵn, WAR không tương thích | Backup placement, deserialization, context path |
| Có NotSerializableException | Session attribute không Serializable | Stack trace và object stored in session |
| Có InvalidClassException | Class schema/serialVersionUID mismatch | WAR/version inventory |
| Có ClassNotFoundException lúc restore | Node thiếu class/library | WAR checksum, common/app classloaders |
| Session object đổi trên A nhưng B vẫn cũ | In-place mutation không tracked | setAttribute, immutable DTO, test |
| RPS giảm khi thêm nodes | Replication overhead hoặc DB bottleneck | Session update rate, network, CPU/JDBC |
| Heap tăng sau node join | State transfer/copy session replicas | Heap, active sessions, join timeline |
| 401 tăng ngẫu nhiên | LB affinity hoặc cookie policy | jvmRoute, sticky routing, cookie Path/Domain |
| Session ID route không cập nhật | JvmRouteBinderValve/LB mismatch | Valve, Engine route, Set-Cookie behavior |
| Backup không phục hồi sau member leave | Backup map/reassignment issue | BackupManager/Tribes logs, failover drill |
| Network partition gây state không nhất quán | Cluster membership phân chia | Peers/network events, LB routing |
| Nhiều session trên mọi node | Replica counts chứ không phải users | Manager metrics và topology |
| WebSocket mất sau node restart | Không thể replicate socket | Reconnect/resubscribe |
| Checkout dữ liệu sai dù session còn | Business transaction không HA | DB transaction/idempotency |
| Session logout vẫn mở ở node khác | Revoke/replication/policy chưa đúng | Auth logic, invalidation propagation |
| Restart Tomcat tạm khắc phục | Memory/connection/state vấn đề gốc chưa sửa | Heap, JNDI, serialization logs |

### 29.1. Quy trình chẩn đoán theo thứ tự

1. Xác định node, Host, Context và release version liên quan.
2. Kiểm tra LB route, backend health và cookie behavior.
3. Kiểm tra cluster membership/Receiver/Sender connectivity.
4. Kiểm tra Manager type và web.xml distributable.
5. Kiểm tra Serializable/class compatibility.
6. Xem session create/update/remove/expire, đặc biệt setAttribute.
7. Kiểm tra errors trong logs và số phiên thực có trên node.
8. So sánh RTO/RPO của test với mục tiêu.
9. Chỉ sau đó mới điều chỉnh channel send options, timeouts hoặc Manager strategy.

## 30. Checklist triển khai production

- [ ] Có mục tiêu availability, session RPO/RTO và failover capacity.
- [ ] Đã xác định có thật sự cần HttpSession replication không.
- [ ] Session data nhỏ, Serializable và có versioning policy.
- [ ] web.xml có distributable khi ứng dụng cần clustered session.
- [ ] Không lưu JDBC Connection, socket, Thread hoặc object graph lớn trong session.
- [ ] Mọi node deploy Context/WAR/class definitions tương thích.
- [ ] Đã chọn một Session Manager nhất quán cho Context.
- [ ] Hiểu chi phí all-to-all của DeltaManager.
- [ ] Hiểu backup placement/recovery của BackupManager.
- [ ] Đã đánh giá external store hoặc stateless khi phù hợp.
- [ ] Cluster membership và receiver chỉ mở trong mạng tin cậy.
- [ ] Có kiểm soát bảo mật traffic replication/serialization.
- [ ] Multicast/static membership được thiết kế theo hạ tầng thực tế.
- [ ] Không có xung đột Receiver ports; firewall rules được kiểm tra.
- [ ] Engine jvmRoute riêng và LB affinity được cấu hình phù hợp nếu dùng.
- [ ] Có ReplicationValve/ClusterSessionListener theo cluster configuration.
- [ ] Đã test setAttribute, removeAttribute, session expiry và logout.
- [ ] Đã test request đồng thời của cùng session và conflict handling.
- [ ] Đã test crash primary, backup failure và restart/join.
- [ ] Đã test network partition theo khả năng môi trường.
- [ ] Đã test failover sang node không mặc định có replica với BackupManager.
- [ ] Đã đo serialization CPU, network bytes, heap và HTTP p95.
- [ ] Đã kiểm tra session continuity trong rolling deployment.
- [ ] Không coi session replica là database transaction hoặc durable storage.
- [ ] Session metrics không được coi là unique users nếu có replicas.
- [ ] Có dashboard/alerts cho member loss, replication failure và auth 401.
- [ ] Có kế hoạch rollback cấu hình và release.
- [ ] Failover test được thực hiện dưới tải đại diện với kill switch.

## 31. Tổng kết

**DeltaManager** và **BackupManager** là hai chiến lược session replication trong Apache Tomcat, có mục tiêu chung là giúp **HttpSession** có thể tiếp tục được sử dụng khi node ban đầu không còn phục vụ.

1. **DeltaManager** nhân bản session state tới các peers liên quan theo mô hình all-to-all; phù hợp để cân nhắc cho cụm nhỏ, nhưng chi phí mạng và bộ nhớ tăng khi số node/session update tăng.
2. **BackupManager** hướng tới một bản sao dự phòng cho mỗi session; có thể giảm replication fan-out trong cluster lớn hơn, nhưng yêu cầu vận hành placement, recovery và membership phức tạp hơn.
3. **Replication không tự bảo đảm zero data loss hoặc strong consistency.** Các update cuối cùng có thể mất khi primary chết đúng lúc; request đồng thời vẫn cần xử lý xung đột nghiệp vụ.
4. **Ứng dụng phải thực sự distributable:** session attributes Serializable, thay đổi được Manager theo dõi, WAR tương thích và không giữ live resources trong HttpSession.
5. **LB, jvmRoute, health checks và network** phải phối hợp với cluster; nếu một node failover mà session chưa có replica hợp lệ, sticky routing không thể tạo lại state bị mất.
6. **Lựa chọn không chỉ có hai Manager.** Với stateless workloads, external session store, durable business storage và yêu cầu scale-out linh hoạt, có thể không cần DeltaManager hoặc BackupManager.

Mục tiêu cuối cùng không phải chỉ nhìn thấy nhiều Tomcat JVM trong dashboard, mà là **chứng minh bằng phép thử failover rằng session còn đúng, request được chuyển đến node khỏe trong ngân sách RTO/RPO, và hệ thống vẫn đáp ứng nghiệp vụ khi một node gặp sự cố**.




