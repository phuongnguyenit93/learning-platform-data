# Nhân bản session trong cụm Tomcat

Khi một ứng dụng Java web chạy trên nhiều Apache Tomcat instance phía sau load balancer, **mỗi HTTP request có thể được xử lý bởi một node khác nhau**. Nếu ứng dụng lưu đăng nhập, giỏ hàng hoặc trạng thái phiên trong `HttpSession` cục bộ, việc một node dừng có thể làm người dùng mất phiên. **Session replication** là một cơ chế của Tomcat để sao chép trạng thái phiên tới node khác, hỗ trợ phục hồi sau sự cố và duy trì trải nghiệm khi định tuyến thay đổi.

Tuy nhiên, bật replication **không tự tạo hệ thống luôn sẵn sàng, nhất quán tuyệt đối hoặc không mất dữ liệu**. Cần phối hợp cấu hình cluster, session manager, transport của Tomcat Tribes, đánh dấu ứng dụng `distributable`, dữ liệu có thể tuần tự hóa, load balancer, timeout và kiểm tra failover. Nếu thiết kế không đúng, replication còn có thể gây tiêu thụ mạng/bộ nhớ, tranh chấp ghi session hoặc làm lộ dữ liệu nhạy cảm giữa các node.

Bài học này trình bày hai triển khai session manager thường gặp của Tomcat — **DeltaManager** và **BackupManager** — cùng nguyên tắc vận hành, ví dụ cấu hình, phương án thử nghiệm và giới hạn bảo đảm trong production.

## 1. Vấn đề của session cục bộ khi có nhiều node

Một ứng dụng web truyền thống có thể ghi trạng thái phiên như sau:

~~~java
HttpSession session = request.getSession();
session.setAttribute("cartId", "cart-103");
~~~

Ở chế độ thông thường, session được giữ trong bộ nhớ của **Tomcat instance đang xử lý request**. Ví dụ có hai node:

~~~text
              Người dùng
                 |
                 v
           Load balancer
              /     \
             v       v
         Tomcat A  Tomcat B
         Session   Session
         #123      (không có #123)
~~~

Request đăng nhập được gửi tới A. Nếu request tiếp theo được gửi tới B nhưng B không có trạng thái session phù hợp, ứng dụng có thể coi người dùng chưa đăng nhập hoặc tạo một session mới.

Các chiến lược phổ biến:

- **Sticky session / session affinity:** cố gắng đưa các request cùng một phiên về cùng node.
- **Session replication:** sao chép một phần hoặc toàn bộ trạng thái `HttpSession` tới node khác để failover.
- **External session store:** đưa trạng thái vào một kho chia sẻ (ví dụ Redis hoặc database qua thư viện/tích hợp phù hợp).
- **Stateless authentication:** sử dụng thiết kế giảm phụ thuộc vào `HttpSession`, khi phù hợp nghiệp vụ.

Các cách này không hoàn toàn loại trừ nhau. Thực tế thường sử dụng **sticky sessions kết hợp replication** nhằm giảm traffic sao chép không cần thiết và vẫn có node dự phòng.

## 2. Session replication là gì?

**Session replication** là quá trình lưu các thay đổi của một phiên HTTP từ node đang xử lý request tới một hoặc nhiều node khác của cụm.

Ví dụ:

~~~mermaid
sequenceDiagram
    participant C as Browser
    participant LB as Load balancer
    participant A as Tomcat A
    participant B as Tomcat B

    C->>LB: Request đăng nhập
    LB->>A: Route tới node A
    A->>A: Tạo HttpSession, setAttribute
    A-->>B: Truyền session state/delta qua cluster
    A-->>C: Set-Cookie JSESSIONID
    Note over A,B: B có bản sao dự phòng theo cấu hình
    C->>LB: Request tiếp theo, A gặp sự cố
    LB->>B: Failover tới B
    B->>B: Khôi phục/tiếp tục từ session replica
    B-->>C: Response theo trạng thái còn hợp lệ
~~~

Sơ đồ mô tả logic. **Thời điểm gửi, thời điểm bản sao có thể sử dụng và mức dữ liệu mất** phụ thuộc loại manager, cấu hình truyền (sync/async), thời điểm hoàn tất request và sự cố xảy ra ở đâu.

Replication thông thường giúp xử lý **trạng thái phiên HTTP**, không tự sao chép heap, database transactions, WebSocket connections hoặc các tài nguyên Java đang chạy trong process.

## 3. Phân biệt session affinity với session replication

| Tiêu chí | Sticky sessions | Session replication |
|---|---|---|
| Mục tiêu | Định tuyến các request cùng session về một node | Giữ bản sao session trên node khác |
| Thực hiện chủ yếu | Load balancer/ingress | Tomcat cluster + session manager |
| Ảnh hưởng mạng | Không tự nhân bản session | Phát sinh traffic sao chép |
| Khi node chính chết | Có thể phải tạo session mới | Có thể tiếp tục nếu bản sao hợp lệ/sẵn sàng |
| Khi session thay đổi | Trạng thái nằm ở node đang xử lý | Thay đổi được gửi theo cơ chế manager |
| Đòi hỏi Serializable state | Không phải điều kiện của affinity đơn thuần | Thường cần cho state được sao chép |
| Giải quyết mất database transaction? | Không | Không |
| Thay thế load balancer health check? | Không | Không |

**Chỉ có sticky:** người dùng ổn định khi node còn sống nhưng mất trạng thái khi node chết.

**Chỉ có replication:** về lý thuyết có thể chuyển node, nhưng mọi request có thể khiến state đồng thời bị cập nhật trên nhiều node; nếu thiết kế không có affinity và đồng bộ phù hợp, dễ sinh xung đột.

**Sticky + replication:** cách kết hợp phổ biến cho stateful servlet applications, nhưng vẫn phải thử failover, rolling deployment và network partition.

## 4. Tomcat cluster gồm những thành phần nào?

Trong kiến trúc Tomcat HA, một cấu hình cluster có thể gồm:

| Thành phần | Vai trò |
|---|---|
| `SimpleTcpCluster` | Thành phần cluster mức Catalina quản lý các phần phối hợp replication |
| `Cluster Manager` | Quản lý session nhân bản cho ứng dụng, ví dụ DeltaManager/BackupManager |
| `Tomcat Tribes Channel` | Kênh truyền thông các message giữa node |
| `Membership` | Cơ chế nhận biết các thành viên của cụm |
| `Sender` | Gửi message tới peer |
| `Receiver` | Nhận message từ peer |
| `Channel Interceptors` | Hỗ trợ xử lý truyền message, phát hiện lỗi, dispatch... tùy cấu hình |
| `ReplicationValve` | Tham gia xử lý thay đổi session gắn với vòng đời request |
| `ClusterSessionListener` | Nhận message session từ cụm và chuyển tới manager phù hợp |
| `JvmRouteBinderValve` (khi sử dụng) | Hỗ trợ thay đổi route trong session ID sau failover theo cấu hình |

Cấu hình cụ thể thay đổi giữa Tomcat 9, 10.1 và các phiên bản khác. Không chỉ copy các class names rồi kỳ vọng mọi network topology hoạt động giống nhau.

**Tomcat Tribes không phải load balancer.** Cluster membership/replication phải được phối hợp với lớp LB để quyết định node nào nhận traffic.

## 5. Cluster nằm ở Engine hay Host?

Tomcat tổ chức container theo thứ bậc:

~~~text
Server
  Service
    Connector
    Engine
      Host
        Context
~~~

Một `Cluster` có thể được đặt ở phạm vi **Engine** hoặc **Host** theo hỗ trợ/cấu hình của Tomcat. Cách đặt ảnh hưởng những web application nào trong phạm vi được cluster manager quản lý.

Ví dụ về vị trí, không phải cấu hình đủ để chạy:

~~~xml
<Engine name="Catalina"
        defaultHost="localhost"
        jvmRoute="nodeA">

    <Cluster
        className="org.apache.catalina.ha.tcp.SimpleTcpCluster">
        <!-- Manager, Channel, Valve và Listener -->
    </Cluster>

    <Host name="localhost"
          appBase="webapps" />
</Engine>
~~~

Đây là **sơ đồ XML** để phân biệt cấu trúc, không đủ thông số để vận hành. Trong một cụm thực tế cần cấu hình channel membership, receiver address, transport, manager, listener và firewall cho các node tương ứng.

Không chèn nhiều Cluster/Manager trùng lặp ở Engine và Host khi chưa hiểu phạm vi; cũng không mặc định mọi Context đều được sao chép nếu ứng dụng không khai báo distributable.

## 6. Điều kiện bắt buộc ở ứng dụng: distributable

Một ứng dụng muốn Tomcat nhân bản session cần được cấu hình phù hợp với cluster manager, thường gồm thẻ **`<distributable/>`** trong `WEB-INF/web.xml`.

Ví dụ tối giản cho ứng dụng Jakarta Servlet:

~~~xml
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         version="6.0">

    <display-name>Shop Web</display-name>
    <distributable />

</web-app>
~~~

Đây là dạng minh họa cho Tomcat 10.1 / Servlet 6.0; Tomcat 9 dùng namespace/schema Servlet thuộc thế hệ `javax.servlet` tương ứng.

Ý nghĩa:

- Ứng dụng tuyên bố rằng session có thể được phân phối giữa các JVM.
- Tomcat có thể chọn manager phù hợp với cluster khi Context nằm trong phạm vi cluster.
- Trạng thái phiên cần phù hợp với các ràng buộc phân phối và tuần tự hóa.
- Việc đánh dấu distributable **không tự mở kênh mạng hoặc tự lập cụm** khi chưa cấu hình cluster.

**Không đánh dấu `distributable` khi app vẫn đặt các object không thể serialize vào session.** Cần kiểm tra cả framework/session attributes do thư viện thêm, không chỉ code do nhóm trực tiếp viết.

## 7. HttpSession lưu gì và sao chép phần nào?

`HttpSession` có thể chứa tên thuộc tính và object:

~~~java
session.setAttribute("currentUserId", "user-42");
session.setAttribute("selectedLocale", "vi");
session.setAttribute("cart", cartSnapshot);
~~~

Giải pháp replication phải chuyển được trạng thái cần thiết giữa các JVM. Điều này đặt ra các yêu cầu:

- Những giá trị session cần được serializable theo cơ chế manager.
- Class định nghĩa object phải hiện diện và tương thích trên các node.
- Dữ liệu không nên phụ thuộc đến process-local resource.
- Không lưu Connection, thread, open socket, `ServletContext` hay service bean sống trong session.
- Không coi `HttpSession` là distributed database hoặc source of truth cho giao dịch quan trọng.

`Serializable` là điều kiện kỹ thuật quan trọng, nhưng **không bảo đảm logic chính xác**. Một object serializable vẫn có thể chứa trạng thái quá lớn, nhạy cảm hoặc thay đổi không đồng bộ giữa hai request.

## 8. Một session attribute không nên chứa gì?

Các ví dụ cần tránh:

| Loại object | Vì sao không phù hợp |
|---|---|
| `java.sql.Connection` | Gắn với connection pool/JVM cụ thể; không thể mang sang node khác đúng nghĩa |
| `Thread`, `ExecutorService` | Tài nguyên thực thi process-local |
| HTTP client/socket/open stream | Gắn với network/resource của node gốc |
| `ServletContext`, Spring ApplicationContext | Vòng đời ứng dụng và classloader |
| Entity/JPA object graph lớn | Lazy proxy, phiên bản class và khối lượng serialization |
| Toàn bộ danh sách sản phẩm/cache | Session tăng rất lớn, nhân bản tốn RAM/network |
| Password/access token raw lâu hạn | Tăng số bản sao dữ liệu nhạy cảm, rủi ro log/dump |
| Per-user lock/monitor object | Không tạo distributed lock giữa các node |

Tốt hơn là lưu **user ID, tenant ID, cart ID, phiên bản trạng thái hoặc snapshot nhỏ**, rồi đọc dữ liệu nghiệp vụ từ kho dữ liệu có tính nhất quán phù hợp.

Nếu app lưu một đối tượng không thể serialize, kết quả có thể là lỗi replication, attribute bị bỏ qua hoặc hành vi khác tùy phiên bản/manager. **Không giả định Tomcat sẽ an toàn bỏ qua mà không mất trạng thái.**

## 9. Serializable và tương thích phiên bản object

Ví dụ một snapshot session đơn giản:

~~~java
package com.example.session;

import java.io.Serializable;
import java.util.List;

public final class CartSnapshot implements Serializable {
    private static final long serialVersionUID = 1L;

    private final List<String> itemIds;
    private final long revision;

    public CartSnapshot(List<String> itemIds, long revision) {
        this.itemIds = List.copyOf(itemIds);
        this.revision = revision;
    }

    public List<String> itemIds() {
        return itemIds;
    }

    public long revision() {
        return revision;
    }
}
~~~

`List.copyOf` dùng được trong JDK hiện đại; các phần tử String và list được tạo ở đây phù hợp cho serialization Java. Trong ứng dụng thực, cần kiểm tra chính sách dữ liệu/cart ownership và giới hạn kích thước danh sách.

Các lưu ý:

- `serialVersionUID` giúp kiểm soát compatibility checks của Java serialization, **không tự bảo đảm object schema tương thích**.
- Khi rolling deploy các WAR khác phiên bản, object serialized từ node mới có thể không deserialize đúng trên node cũ.
- Đổi class name/package/field semantics có thể làm lỗi session sau failover.
- Các class lồng nhau cũng phải có thể serialize.
- Nên tránh đặt cả entity graph và proxy của ORM trong session.

**Các node dự kiến phục vụ cùng ứng dụng nên có kế hoạch tương thích session state**, không chỉ cùng URL. Nếu không bảo đảm tương thích, cần chiến lược drain, session migration hoặc cho phép người dùng đăng nhập lại theo chính sách.

## 10. Tránh sửa object tại chỗ mà không báo thay đổi

Một lỗi khó tìm là lấy một object mutable từ session rồi sửa nó mà không đưa lại vào session:

~~~java
CartMutable cart =
    (CartMutable) session.getAttribute("cart");
cart.addItem("sku-100");  // mutate in-place
// Không gọi session.setAttribute("cart", cart) lần nữa.
~~~

Một số session replication manager dựa trên việc **theo dõi thay đổi session attributes**, nên thao tác mutate sâu trong object graph có thể không được nhận biết đầy đủ. Trong tình huống đó bản sao trên node khác vẫn giữ giá trị cũ.

Cách dễ kiểm soát hơn:

~~~java
CartSnapshot current =
    (CartSnapshot) session.getAttribute("cart");

List<String> newIds = new ArrayList<>(
    current == null ? List.of() : current.itemIds()
);
newIds.add("sku-100");

long nextRevision =
    current == null ? 1L : current.revision() + 1L;

session.setAttribute(
    "cart",
    new CartSnapshot(newIds, nextRevision)
);
~~~

Đây là excerpt của service, cần import và kiểm tra quyền, input validation, CSRF protection trước khi dùng production.

**Tạo object mới và gọi `setAttribute`** giúp biểu đạt rõ thời điểm state đổi, giảm rủi ro missed updates và side effects của mutable shared state. Tuy vậy, nó không tự giải quyết concurrent modifications từ nhiều request song song hoặc conflict giữa node.

## 11. DeltaManager: gửi bản sao tới các thành viên

`org.apache.catalina.ha.session.DeltaManager` là một session manager HA của Tomcat, thiết kế nhân bản các session changes qua cluster channel.

Mô hình khái niệm với ba node:

~~~text
          Tomcat A (primary active request)
            session S version 7
             /             \
            v               v
       Tomcat B           Tomcat C
       copy of S          copy of S
~~~

Đặc điểm cần hiểu:

- Các session changes có thể được gửi tới **các thành viên khác trong cụm**.
- Mỗi node có thể cần giữ bản sao của các session phù hợp, tạo chi phí bộ nhớ tăng theo node và lượng session.
- Broadcast nhiều node có thể tạo traffic đáng kể khi số member lớn.
- Dễ hiểu cho cụm nhỏ, ít node và session nhỏ.
- Không biến cụm thành hệ thống nhất quán mạnh; delivery/ordering phụ thuộc channel và tình trạng sự cố.

Khi chọn DeltaManager, phải kiểm tra **cluster membership và network bandwidth** chứ không chỉ tính số session.

## 12. BackupManager: primary và bản sao dự phòng

`org.apache.catalina.ha.session.BackupManager` dùng một cách tổ chức khác: với mỗi session đang hoạt động, cluster có thể chọn một hoặc một số vai trò node để giữ bản sao dự phòng theo cơ chế của manager.

Mô hình khái niệm:

~~~text
          Tomcat A
          session S (active)
               |
               | session backup traffic
               v
          Tomcat B
          session S (backup)

          Tomcat C
          không nhất thiết giữ đủ bản sao của S
~~~

So sánh phổ biến:

| Tiêu chí | DeltaManager | BackupManager |
|---|---|---|
| Phân phối bản sao | Có thể gửi tới tất cả peer phù hợp | Thường hướng tới một backup cho session |
| Chi phí khi số node tăng | RAM/network replication có thể tăng mạnh | Có thể giảm lượng bản sao và traffic |
| Failover | Nhiều peer có thể có replica | Phụ thuộc vị trí backup và khả năng định vị/lấy phiên |
| Độ phức tạp | Dễ lý giải trên cụm nhỏ | Cần hiểu backup ownership và membership |
| Tính nhất quán tuyệt đối | Không | Không |
| Phù hợp thường gặp | Cụm nhỏ và yêu cầu đơn giản | Cụm lớn hơn hoặc cần giảm replication overhead |

**BackupManager không bảo đảm chịu được mọi tổ hợp lỗi node.** Nếu active và backup đều gặp sự cố gần nhau hoặc cluster bị phân vùng, trạng thái mới nhất có thể mất hoặc không sẵn sàng. Cần thử đúng topology/failure model thay vì tin một cam kết “không mất session”.

## 13. Chọn DeltaManager hay BackupManager theo tiêu chí nào?

Một cách suy nghĩ:

- **2–3 node, session nhỏ, traffic vừa:** DeltaManager có thể dễ triển khai và theo dõi hơn.
- **Nhiều node, lượng session lớn:** BackupManager đáng cân nhắc để giảm số bản sao.
- **Cần chạy trên nhiều vùng mạng/site:** xem xét độ trễ và kiến trúc session store khác; không mặc định Tribes HA phù hợp với WAN.
- **Ứng dụng đa số stateless:** có thể loại bỏ nhu cầu replication thay vì bật tính năng tốn phí.
- **Thay đổi state rất thường xuyên:** định lượng bytes/update, request rate, retry và bandwidth.
- **Bảo mật/tuân thủ cao:** xét thêm việc dữ liệu session đi qua nhiều node và transport trust.

Không chọn chỉ dựa trên số node. Cần **đo session size, cập nhật mỗi giây, failover recovery time và tỷ lệ mất state** trong lab.

## 14. Ví dụ khung cấu hình SimpleTcpCluster

Một ví dụ tối giản mang tính **tham khảo trên mạng staging cô lập**, dùng DeltaManager và cơ chế membership multicast để dễ hình dung các thành phần:

~~~xml
<Engine name="Catalina"
        defaultHost="localhost"
        jvmRoute="nodeA">

    <Cluster
        className="org.apache.catalina.ha.tcp.SimpleTcpCluster"
        channelSendOptions="8">

        <Manager
            className="org.apache.catalina.ha.session.DeltaManager"
            expireSessionsOnShutdown="false"
            notifyListenersOnReplication="true" />

        <Channel
            className="org.apache.catalina.tribes.group.GroupChannel">

            <Membership
                className="org.apache.catalina.tribes.membership.McastService"
                address="228.0.0.4"
                port="45564"
                frequency="500"
                dropTime="3000" />

            <Receiver
                className="org.apache.catalina.tribes.transport.nio.NioReceiver"
                address="10.0.0.11"
                port="4000"
                autoBind="0"
                selectorTimeout="5000"
                maxThreads="6" />

            <Sender
                className="org.apache.catalina.tribes.transport.ReplicationTransmitter">
                <Transport
                    className="org.apache.catalina.tribes.transport.nio.PooledParallelSender" />
            </Sender>

            <Interceptor
                className="org.apache.catalina.tribes.group.interceptors.TcpFailureDetector" />
        </Channel>

        <Valve
            className="org.apache.catalina.ha.tcp.ReplicationValve" />

        <ClusterListener
            className="org.apache.catalina.ha.session.ClusterSessionListener" />
    </Cluster>

    <Host name="localhost" appBase="webapps" />
</Engine>
~~~

**Quan trọng:** đây là ví dụ giảng dạy, **không dùng nguyên văn trên production**. Cần ít nhất:

- Mỗi node có receiver address/port thực tế riêng và reachable từ các peer.
- Firewall chỉ cho phép thành viên cụm truy cập kênh Tribes.
- Multicast membership hoạt động trong mạng staging; rất nhiều cloud/VPC/Kubernetes không hỗ trợ multicast theo giả định này.
- Các tham số/class names phù hợp với **đúng phiên bản Tomcat** đang dùng.
- Bố trí cluster ở phạm vi Engine/Host thích hợp với ứng dụng `distributable`.
- LB health check, sticky affinity, session state compatibility và test failover.
- Cấu hình security và observability đầy đủ trước khi sử dụng trên production.

`channelSendOptions=8` trong các bản Tomcat HA phổ biến biểu thị chế độ gửi asynchronous; **không coi đây là bảo đảm bản sao đã được ghi an toàn trước response**. Cần kiểm tra constants/defaults và thử dưới lỗi mạng ở phiên bản đang chạy.

## 15. Membership qua multicast và membership tĩnh

**Membership** giúp các node biết thành viên nào đang tham gia cụm, từ đó quyết định nơi gửi replication.

Hai mô hình thường gặp:

| Cơ chế | Ý tưởng | Lưu ý |
|---|---|---|
| Multicast membership | Node thông báo/nhận thông tin thành viên qua multicast group | Mạng phải hỗ trợ multicast; giới hạn phạm vi, tránh lộ ra mạng không tin |
| Static membership | Khai báo thành viên hoặc cơ chế phát hiện cụ thể theo config | Cần bảo trì cấu hình/IP/port khi thay node, đặc biệt autoscaling |
| Custom/cloud-aware discovery | Tích hợp cơ chế discovery đã được hỗ trợ/kiểm chứng | Kiểm tra implementation, IAM, health và lifecycle |

Không mặc định **Kubernetes Service discovery** tự cung cấp Tomcat Tribes membership. Pod IP thường thay đổi, multicast thường không khả dụng trong nhiều môi trường, và việc mở rộng node đòi hỏi cơ chế membership/transport thực sự tương thích.

Đặc biệt tránh trộn các node staging và production chung multicast group/cluster identity. Cluster messages có thể mang session state nhạy cảm và bị các peer không mong muốn nhận được.

## 16. Tomcat Tribes: Sender, Receiver và network trust

Trong cấu hình HA, một `Receiver` lắng nghe traffic replication trên port riêng, còn `Sender` kết nối tới các peer. Cổng Tribes **không phải** cổng HTTP Connector 8080 hoặc cổng JMX.

Ví dụ sơ đồ mạng:

~~~text
                     Public HTTPS
                          |
                     Load balancer
                      /        \
                     v          v
               Tomcat A       Tomcat B
              HTTP :8080     HTTP :8080
              Tribes:4000    Tribes:4000
                     <---------->
                  Private cluster VLAN
                     |
                  Database
~~~

Những điều cần bảo đảm:

- Chỉ node được phép kết nối tới receiver port của các node khác.
- Không publish replication receiver ra Internet.
- Xác định network routing/NAT/advertised address chính xác.
- Quan sát firewall drops, retries và cluster membership flapping.
- Tách production/test cluster bằng network policy và danh tính.
- Áp dụng bảo vệ transport/authentication được hỗ trợ bởi kiến trúc của tổ chức nếu có; **đừng giả định channel mặc định đã có TLS**.
- Kiểm soát phiên bản và quyền triển khai code giữa các peer.

Dữ liệu session được serialize và chuyển giữa JVM. Một node không tin cậy hoặc channel bị can thiệp là **rủi ro bảo mật nghiêm trọng**. Chỉ triển khai replication qua hạ tầng tin cậy, có segmentation và kiểm tra quyền thành viên.
## 17. Sticky session và jvmRoute phối hợp như thế nào?

Tomcat `Engine` có thuộc tính `jvmRoute`. Với cơ chế routing dựa trên route suffix, session ID có thể mang hậu tố xác định node:

~~~text
JSESSIONID=3A8E...B125.nodeA
                         ^^^^^
                         route
~~~

Ví dụ ở node A:

~~~xml
<Engine name="Catalina"
        defaultHost="localhost"
        jvmRoute="nodeA">
    <!-- Host / Cluster cấu hình ở đây -->
</Engine>
~~~

Node B dùng `jvmRoute="nodeB"` nếu load balancer và chiến lược định tuyến dựa trên hậu tố tương ứng.

Quy trình bình thường:

1. Request lần đầu đi tới A.
2. A tạo session và phát `JSESSIONID` mang route của A theo cơ chế cấu hình.
3. Load balancer đọc route hoặc dùng cơ chế affinity tương đương để đưa request tiếp theo về A.
4. Khi A thất bại, LB loại A khỏi pool và chuyển request tới B.
5. B phải có session state được replicate hoặc phục hồi được; nếu không, người dùng có thể mất phiên.
6. Route trong session ID/cookie có thể cần cập nhật để các request sau không tiếp tục tìm A.

**`jvmRoute` không tự cấu hình load balancer.** LB phải được cấu hình hiểu route suffix hoặc dùng affinity mechanism của nó. Có LB dùng cookie riêng nên không dựa vào suffix này. Cần kiểm tra hành vi thực tế của cả hai đầu.

## 18. JvmRouteBinderValve sau khi failover

Tomcat có `org.apache.catalina.ha.session.JvmRouteBinderValve` để hỗ trợ điều chỉnh route trong session ID khi request được chuyển tới một node khác, theo cơ chế manager/cluster và phiên bản.

Khung cấu hình:

~~~xml
<Cluster
    className="org.apache.catalina.ha.tcp.SimpleTcpCluster">

    <!-- Manager, Channel, ReplicationValve... -->

    <Valve
        className="org.apache.catalina.ha.session.JvmRouteBinderValve" />
</Cluster>
~~~

Đoạn XML chỉ minh họa vị trí Valve trong cấu hình cluster, **chưa phải cấu hình hoàn chỉnh**.

Điều cần thử trong staging:

- Session ID mới có route của node nhận request sau failover không?
- Cookie `JSESSIONID` được trả lại và browser dùng nó ở request sau không?
- LB có tiếp tục cố đi tới route của node chết không?
- Node nhận session có đúng user/cart state không?
- Có login loop hoặc tạo nhiều session liên tiếp không?
- Khi node A quay lại, LB có giữ affinity ổn định không?

Không dùng `JvmRouteBinderValve` như giải pháp “có thể sửa mọi LB config”. Nó không thể cứu một session mà backup chưa hề nhận được.

## 19. Thời điểm session được nhân bản

Trong xử lý Servlet đồng bộ, Tomcat HA thường có cơ chế gắn với **vòng đời HTTP request**, điển hình qua `ReplicationValve`. Thay đổi session được ghi nhận trong khi xử lý request, rồi manager/channel truyền state phù hợp ở giai đoạn kết thúc request hoặc theo cơ chế triển khai.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Tomcat A
    participant V as ReplicationValve / Manager
    participant B as Tomcat B

    C->>A: POST /cart/add
    A->>A: session.setAttribute(cart, newSnapshot)
    A->>V: Request processing hoàn tất
    V->>B: Gửi session delta/state theo cấu hình
    Note over A,B: Delivery có thể async hoặc có cơ chế xác nhận
    A-->>C: HTTP response
    C->>A: Request tiếp theo (sticky)
~~~

Sơ đồ không cam kết thứ tự ACK/response cụ thể cho mọi `channelSendOptions`. Trong cấu hình **asynchronous**, response và thời điểm bản sao đã nhận đủ dữ liệu có thể khác nhau.

Cần thận trọng khi state thay đổi trong:

- Async Servlet callback hoặc công việc tách khỏi vòng đời request.
- Background scheduler không gắn với HTTP request.
- WebSocket message callback sau HTTP Upgrade.
- Hai request đồng thời sửa cùng session.
- Code mutate object tại chỗ nhưng không gọi `setAttribute`.

**Đừng giả định mọi mutation ngoài request đều tự được replicate đúng và ngay.** Nếu nghiệp vụ cần bền vững, lưu vào DB/store được thiết kế cho điều đó thay vì dựa vào HttpSession replication.

## 20. Replication đồng bộ và bất đồng bộ

Hai yếu tố cần phân biệt: **khi nào node gửi** và **node gửi có chờ kết quả hay không**.

| Tiêu chí | Asynchronous send | Synchronous/acknowledged send theo cấu hình |
|---|---|---|
| Latency trên request | Có thể thấp hơn | Có thể tăng do chờ transport/ack |
| Khả năng response xong trước bản sao sẵn sàng | Có | Giảm trong một số failure window, không mất hết |
| Khi network chậm | Có thể tích tụ queue | Có thể kéo dài request/đẩy lỗi lên ứng dụng |
| Khi node chết tức thì | Có rủi ro mất delta cuối | Vẫn có khả năng lỗi trước/ngoài điều kiện được xác nhận |
| Đảm bảo transaction/consensus | Không | Không |
| Mục tiêu | Hiệu năng tốt hơn khi chấp nhận cửa sổ mất state | Hạn chế một số cửa sổ mất state với chi phí cao hơn |

Một số cấu hình Tomcat sử dụng `channelSendOptions` là một **bitmask** điều khiển hành vi gửi và xác nhận. Ví dụ `8` phổ biến tương ứng asynchronous send. **Không áp dụng một số bitmask tự đoán**: kiểm tra constants và documentation của Tomcat Tribes đúng phiên bản.

Ngay cả khi đã có ACK transport, cần hiểu ACK xác nhận **điều gì**: message được transport/receiver xử lý ở mức nào, không phải một database commit phân tán hoặc durability guarantee sau mất điện.

Session replication thường là cơ chế **high availability với giới hạn RPO/RTO**, không phải cơ chế transactional durable storage.

## 21. Cửa sổ mất cập nhật khi node chết

Giả sử state đã replicate tại thời điểm T1. Tới T2, request mới cập nhật cart và HTTP response trả thành công; node A chết trước khi delta cuối được B áp dụng.

~~~text
T1  B có cart revision 7
T2  A xử lý thêm item, cart revision 8
T3  Response trả client
T4  A chết
T5  Client chuyển sang B
T6  B chỉ còn revision 7
~~~

Người dùng có thể thấy item vừa thêm “biến mất”. Mức xác suất phụ thuộc thời gian gửi/delivery và failure mode.

Giải pháp lựa chọn theo nghiệp vụ:

- Chấp nhận mất trạng thái UI nhỏ, cho phép client refresh/retry.
- Lưu cart/order quan trọng vào database bền vững trước khi xác nhận thành công.
- Lưu trong session chỉ cache hoặc ID tham chiếu tới dữ liệu bền vững.
- Dùng version/revision và idempotency để phát hiện/khắc phục thiếu cập nhật.
- Nếu cần state chia sẻ nhất quán hơn, đánh giá external session store và transaction model tương ứng.
- Đo **RPO session** bằng thử lỗi thực tế, không cam kết RPO=0 mặc định.

Nếu request ghi đơn hàng thành công vào DB nhưng session chưa replicate, **đơn hàng vẫn có thể tồn tại**; ứng dụng phải dựa vào DB và idempotency khi kiểm tra/trả lại kết quả thay vì tạo đơn trùng.

## 22. Cập nhật session đồng thời trên hai node

Một phiên có thể được truy cập gần cùng thời điểm bởi nhiều tab, các request song song hoặc sau khi LB chuyển route.

~~~text
Session S, revision 5

Tomcat A: đọc revision 5, thêm item X -> revision 6
Tomcat B: đọc revision 5, thêm item Y -> revision 6
Cả hai gửi update theo các đường khác nhau
~~~

Nếu ứng dụng không kiểm soát concurrent updates, một thay đổi có thể ghi đè thay đổi còn lại. Replication **không phải distributed transaction manager**, không tự giải quyết mọi race condition hoặc cung cấp lock chung xuyên JVM.

Thực hành giảm rủi ro:

- Giữ sticky affinity ổn định cho request thông thường.
- Tránh write-heavy mutable session state.
- Lưu nghiệp vụ quan trọng vào DB/store có transaction hoặc compare-and-set.
- Dùng revision/version và conflict handling.
- Không đặt distributed lock giả bằng `synchronized(session)`: lock này chỉ có tác dụng trong JVM hiện tại.
- Thử hai request POST song song tới A và B trong staging để quan sát lost updates.

Ngay cả khi các node có session replica, **consistency semantics cần được xác định bởi thiết kế ứng dụng**.

## 23. Session creation, invalidation và expiration

Bên cạnh `setAttribute`, session lifecycle còn có:

- `request.getSession(true)`: tạo session mới nếu chưa có.
- `setMaxInactiveInterval(...)`: đặt idle timeout.
- `session.invalidate()`: hủy session và các thuộc tính liên quan.
- Session hết hạn do idle timeout/Manager background processing.
- Session ID được thay đổi trong các tình huống bảo mật, ví dụ sau authentication.

Trong cluster, cần xác minh session creation/invalidation/expiration được **truyền và xử lý nhất quán** giữa các node theo manager/configuration thực tế.

Các tình huống cần thử:

1. Login tạo session; B có bản sao hợp lệ.
2. Logout làm session bị vô hiệu hóa; B không tiếp tục chấp nhận session cũ.
3. Session idle quá hạn; node khác không phục hồi trạng thái đã hết hạn.
4. App đổi session ID để chống fixation; route/cookie phản ánh thay đổi.
5. Node bị cô lập nhận invalidate chậm; cần chính sách giới hạn thời gian truy cập và xác thực lại.

**Replication không thay thế authentication và authorization.** Với ứng dụng nhạy cảm, logout hoặc revoke role nên có cơ chế thu hồi server-side đáng tin cậy, không chỉ mong delta session tới mọi node ngay lập tức.

## 24. Session replication không sao chép WebSocket connections

WebSocket connection là một **socket đang hoạt động gắn với một node**. Khi node đó chết, kết nối bị ngắt; session replication không chuyển TCP/WebSocket connection đang mở sang node khác.

Nếu ứng dụng vừa dùng HttpSession để xác thực vừa dùng WebSocket:

~~~text
Browser -- WSS --> Tomcat A (WebSocket đang mở)
                      |
                      | HTTP session được replicate
                      v
                   Tomcat B
~~~

Khi A chết:

- Browser cần reconnect WebSocket tới node còn sống.
- Tomcat B có thể nhận session HTTP đã replicate nếu phù hợp.
- Socket cũ, subscriptions in-memory, pending writes và local room registry không tự chuyển.
- Application cần reauthorize và tái đăng ký các subscriptions.
- Thông điệp quan trọng cần broker/queue có cơ chế delivery thích hợp.
- Không dựa vào HttpSession replication để đảm bảo message delivery hay replay.

Tương tự, request đang thực thi khi A chết không được Tomcat tự “tiếp tục đúng dòng Java” trên B. Cần retry/idempotency và lưu trạng thái nghiệp vụ phù hợp.

## 25. Session size ảnh hưởng RAM và network thế nào?

Với DeltaManager trên nhiều node, chi phí lưu bản sao và gửi updates có thể đáng kể. Ước lượng thô:

\[
\text{Replica memory per node} \approx S \times B
\]

Trong đó:

- `S`: số session active mà node phải giữ bản sao.
- `B`: kích thước state trung bình mỗi session khi lưu trên JVM, gồm overhead của object graph.

Ví dụ 100.000 phiên × 4 KiB state hữu ích ≈ 390,6 MiB **trước khi tính object overhead, manager metadata và serialization buffer**. Số này chỉ để hiểu cấp độ, không phải đo chính xác heap.

Để ước lượng lượng dữ liệu replication gửi từ một node DeltaManager:

\[
\text{Bytes/s} \approx U \times D \times (N-1)
\]

- `U`: số lần session update/s từ node đó.
- `D`: kích thước serialized delta/update trung bình.
- `N`: số node nhận bản sao trong mô hình toàn cụm.

Ví dụ 500 cập nhật/giây, 2 KiB mỗi update, gửi cho 3 peer: khoảng **3.000 KiB/s** trước header, retransmit và transport overhead.

Nếu session chứa list hoặc object graph lớn, thay một thuộc tính nhỏ có thể tạo payload serialize lớn hơn dự kiến theo manager và cấu trúc object. **Đo kích thước thực tế trên wire** thay vì giả định delta luôn rất nhỏ.

## 26. Replication traffic và tác động lên p95/p99

Trong workload có request rates cao:

- Serialization của session state tiêu CPU.
- Allocations tạm làm tăng GC pressure.
- Cluster channel gửi/nhận message tốn mạng.
- Receiver thread và message processing tiêu CPU/heap.
- Async queues có thể tích tụ khi peer chậm.
- ACK/synchronous options có thể tăng request latency.
- Khi membership thay đổi, session state transfer có thể tạo burst.

Một cấu hình `maxThreads` lớn hơn không xử lý được bottleneck của replication channel. Cần đo cùng lúc HTTP SLI, session update frequency, bytes replicated, queues, GC và network.

**Giảm state lưu trong HttpSession** là một đòn bẩy thường hiệu quả hơn tăng băng thông hoặc nhân số thread một cách mù quáng.

## 27. Khi một node tham gia cụm: state transfer

Giả sử A và B đang phục vụ, sau đó node C khởi động hoặc quay lại sau sự cố. C có thể cần nhận trạng thái session hiện có hoặc dựa trên cơ chế lookup/backup của manager để tiếp tục xử lý phù hợp.

Các vấn đề cần xem xét:

- Member discovery cần xác định chính xác C là node hợp lệ.
- Ứng dụng và các class serialized phải tương thích.
- Transfer nhiều session có thể tạo CPU/heap/network burst.
- Readiness của C có thể cần chờ các điều kiện khởi tạo/session manager phù hợp.
- LB không nên gửi toàn bộ traffic sang C khi node chưa sẵn sàng.
- Với DeltaManager, startup/state transfer behavior và timeout cần được đo trên phiên bản thực.
- Với BackupManager, cách phân bổ primary/backup có thể thay đổi khi membership đổi.

Không mặc định “Context started” nghĩa là **session state transfer đã hoàn tất**. Nên thử node join trên staging với số session đủ lớn và đo latency, memory, replication queue và số lỗi sau join.

## 28. Rolling deployment và phiên bản của session state

Ví dụ rolling deploy:

~~~text
Trước rollout: A(v1) B(v1)
Trong rollout: A(v2) B(v1)
Sau rollout:   A(v2) B(v2)
~~~

Vấn đề:

- V2 có thể serialize class với fields hoặc `serialVersionUID` khác.
- V1 có thể không deserialize class chỉ tồn tại trong V2.
- Security principal/framework object trong session có thể khác phiên bản.
- App có thể thay đổi cách hiểu session attribute, không chỉ class schema.
- Cụm có thể tái phân phối session khi node join/leave giữa rollout.

Cách giảm rủi ro:

1. Dùng schema session nhỏ, ổn định và có version.
2. Kiểm tra backward/forward compatibility ở object và business semantics.
3. Không thêm non-Serializable object vào session sau upgrade.
4. Canary với cả login mới và user giữ session cũ.
5. Thử session replication giữa các phiên bản cùng tồn tại trong rolling window.
6. Khi không bảo đảm tương thích, thiết kế drain/forced re-login minh bạch.
7. Có rollback plan; **rollback cũng phải xử lý session object từ version mới**.

Một WAR mới deploy thành công không chứng minh bản sao session từ node cũ có thể đọc được.

## 29. Phân vùng mạng và nguy cơ split-brain

Network partition xảy ra khi A và B không trao đổi được Tribes messages dù cả hai vẫn phục vụ HTTP.

~~~text
         Load balancer
          /         \
         v           v
      Tomcat A      Tomcat B
       session S     session S
         |              |
         X--- network --X
         communication broken
~~~

Có thể xuất hiện:

- Mỗi node giữ bản session khác nhau.
- Membership views bất đồng.
- LB vẫn đưa user tới hai node, gây xung đột state.
- Sau khi mạng hồi phục, không có bảo đảm một cơ chế merge “đúng nghiệp vụ”.
- Session invalidate/logout không đến node còn lại kịp thời.

Tomcat session replication **không phải hệ thống đồng thuận phân tán**. Không coi “cluster 2 node” như cơ chế quorum/strong consistency tự động.

Giảm rủi ro:

- Giám sát membership/replication errors như tín hiệu quan trọng.
- Thực hiện network isolation và reliable routing.
- Khi cluster không khỏe, cân nhắc rút node khỏi traffic theo chính sách.
- Dữ liệu cần nhất quán mạnh phải lưu trong DB/store hỗ trợ semantics thích hợp.
- Thử failure models: mất peer, mất link một chiều, node chậm, partition ngắn/dài.
- Phân biệt **failover availability** với **data consistency**.

## 30. Khi nào nên dùng external session store?

Một phương án khác là tách session state khỏi heap của Tomcat, ví dụ dùng kho chia sẻ như Redis hoặc database **thông qua một thư viện/session manager được hỗ trợ và vận hành đúng**.

So sánh:

| Tiêu chí | Tomcat Tribes replication | External session store |
|---|---|---|
| Vị trí state | Phân phối giữa các Tomcat node | Kho trung tâm/cluster ngoài Tomcat |
| Phụ thuộc Tomcat-specific manager | Có | Tùy framework/library |
| Số bản sao theo node | DeltaManager/BackupManager quyết định | Store quyết định |
| Khi autoscale Tomcat | Membership/transfer cần hoạt động | Node mới kết nối store được cấu hình |
| Latency | Serialization/channel giữa JVMs | Network access tới store, caching policy |
| Failure domain | Tomcat nodes và replication links | Store, replication/HA của store |
| Consistency/durability | Theo manager/channel, có giới hạn | Theo store và access protocol, vẫn phải đánh giá |
| Migration khỏi Tomcat | Có thể phức tạp | Tùy framework, thường tách application state rõ hơn |

Không cho rằng “Redis là luôn nhất quán” hay “dùng DB thì tự nhiên không mất session”: phải đánh giá TTL, failover, write acknowledgment, cache invalidation, data size và chi phí truy cập.

Các connector/session-store integration **không mặc nhiên là tính năng sẵn có của mọi Tomcat**. Cần xác nhận phiên bản framework/library và bảo mật trước khi dùng.

## 31. Stateless design có thể đơn giản hơn replication

Nếu mỗi request được xác thực bằng token/session handle và trạng thái nghiệp vụ ở backend bền vững, ứng dụng có thể giảm hoặc bỏ các attribute mutable trong HttpSession.

Ví dụ:

~~~text
Browser:
  giữ cookie/session handle an toàn

Tomcat A/B/C:
  xác minh identity và authorization
  đọc cart/order từ shared data store
  không giữ business state quan trọng trong local heap
~~~

Lợi ích:

- Node failover ít phụ thuộc session replication.
- Rolling deploy có thể đơn giản hơn.
- Autoscaling giảm traffic state transfer.
- Tránh conflict của object graph trong memory.

Trade-offs:

- Phải quản lý token/session revocation, TTL và security.
- Store/backend trở thành dependency quan trọng.
- Có thể tăng số lần truy cập database/cache.
- Không tự giải quyết distributed consistency hoặc transaction business.

Không đặt JWT chứa dữ liệu nhạy cảm hoặc quyền thay đổi thường xuyên rồi nghĩ “stateless” đồng nghĩa không cần server-side revocation. Quyết định dựa trên use case và chính sách bảo mật.
## 32. Bảo mật session ID và cookie vẫn là yêu cầu riêng

Session replication không bảo vệ cookie session khỏi bị đánh cắp. Cần áp dụng các biện pháp:

- Chỉ truyền cookie qua HTTPS/WSS phù hợp với chính sách `Secure`.
- Dùng `HttpOnly` để giảm khả năng JavaScript đọc session ID.
- Cấu hình `SameSite` phù hợp luồng đăng nhập, CSRF và cross-site use case.
- Rotate/change session ID sau authentication để giảm session fixation.
- Giới hạn Domain/Path; không mở cookie sang subdomain không tin cậy.
- Vô hiệu hóa session khi logout/thu hồi quyền theo một chiến lược nhất quán.
- Không log `JSESSIONID` nguyên văn trong access log, trace hoặc monitoring.
- Nếu route suffix có trong session ID, chỉ dùng route để điều phối, **không coi suffix là bí mật hay bằng chứng xác thực**.

Ví dụ cookie config trong `web.xml`:

~~~xml
<session-config>
    <session-timeout>30</session-timeout>
    <cookie-config>
        <http-only>true</http-only>
        <secure>true</secure>
    </cookie-config>
</session-config>
~~~

Đây là đoạn cấu hình thuộc phần `web-app`, không phải file XML hoàn chỉnh. `SameSite` được điều khiển qua chính sách CookieProcessor/framework theo phiên bản, cần kiểm tra tương tác với SSO/OIDC.

Phần dữ liệu session được nhân bản có thể chứa identity/principal hoặc attributes nhạy cảm: vì vậy **phạm vi tin cậy của cluster có ý nghĩa bảo mật tương tự kho lưu session**.

## 33. Bảo vệ kênh Tribes và serialization

Kênh replication truyền những object đã được serialize và các cluster messages. Các rủi ro chính:

- Không có network ACL, peer không được phép gửi traffic tới receiver port.
- Cluster membership giả mạo hoặc cấu hình multicast quá rộng.
- Các bản session chứa credential/PII ở nhiều node hơn dự kiến.
- Serialization/deserialization của dữ liệu từ peer không được tin cậy.
- Phiên bản WAR/classes khác nhau làm `ClassNotFoundException` hoặc lỗi deserialize.
- Log/debug có thể lộ session attributes hoặc identifiers.
- Một node bị xâm nhập có thể ảnh hưởng cluster membership/traffic.

Checklist bảo vệ:

1. Chỉ triển khai cụm trong mạng nội bộ được phân đoạn.
2. Áp dụng firewall/security groups/network policies giới hạn peers.
3. Không expose Receiver port của Tribes ra public.
4. Không coi multicast discovery là một cơ chế authentication.
5. Kiểm tra các lựa chọn transport security/mTLS/tunnel được tổ chức hỗ trợ, **không giả định cấu hình mặc định đã mã hóa**.
6. Nâng cấp Tomcat/JDK/library theo chính sách bảo mật.
7. Không deserialize dữ liệu untrusted từ Internet thành object Java tùy ý.
8. Tránh lưu access token/password hoặc object graph quá sâu trong session.
9. Phân quyền truy cập file cấu hình/log/dump chứa chi tiết cluster.
10. Kiểm thử trên mạng staging tương đương topology production.

Khả năng Tomcat HA hoạt động không chứng minh cluster channel đã an toàn. Cần threat model riêng cho tầng replication.

## 34. Quan sát cluster để biết replication có thực sự hoạt động

Một số tín hiệu quan trọng:

| Nhóm | Chỉ số/tín hiệu | Diễn giải |
|---|---|---|
| Membership | Số node được nhận diện, join/leave events | Phát hiện thiếu peer hoặc membership flapping |
| Session Manager | Active sessions, expired sessions, replicated session counters nếu expose | Khối lượng state và vòng đời |
| Replication transport | Messages/bytes sent/received, retries/failures theo khả năng runtime | Theo dõi kênh replication |
| Queues/delays | Send queue, delay nếu monitoring hỗ trợ | Bản sao có thể nhận chậm |
| JVM memory | Heap/GC, metaspace, allocation rate | Chi phí serialization và session copies |
| Network | Bytes/sec, packet loss, connection failures | Băng thông và độ tin cậy giữa peer |
| HTTP | 5xx, latency p95/p99, login/session reset rate | Ảnh hưởng thực tế tới user |
| LB | Backend health, sticky route, failover count | User được điều phối sang node nào |
| Security | Invalidation propagation, unauthorized sessions | Khả năng thu hồi phiên |

Tên MBean, JMX attributes, logging package và counters cụ thể phụ thuộc **bản Tomcat/Manager/channel configuration**. Không hard-code một ObjectName tùy ý rồi kết luận “không có replication” khi truy vấn thất bại.

**Bằng chứng mạnh nhất** là staging test: ghi một session attribute trên node A, làm request tới B sau khi replication hoàn tất và kiểm tra giá trị đúng, không chỉ thấy hai node trong membership.

## 35. Dấu hiệu lỗi thường gặp trong log

Một số loại log/symptom cần chú ý:

- Peer kết nối thất bại hoặc bị timeout.
- Node join/leave liên tục do cấu hình membership/network.
- Serialization/`NotSerializableException` khi gửi state.
- Deserialization/`ClassNotFoundException` hoặc `InvalidClassException` sau deploy.
- Session not found khi LB chuyển node.
- Session ID route liên tục đổi hoặc LB dính route node đã chết.
- Delta update errors, replication send queue tăng.
- OOM/GC pause do giữ quá nhiều bản sao session.
- App logout thành công trên A nhưng B vẫn nhận session cũ trong một cửa sổ lỗi.
- Khi startup node mới, transfer session chậm làm readiness/liveness bất ổn.

Log cần gắn node ID, version, timestamp và correlation ID **không lộ raw session ID/secret**. Dùng độ nhạy log đủ điều tra nhưng không bật full serialized payload dump.

Chẩn đoán phải kết hợp log với membership, HTTP SLI, LB affinity, network ACL và kích thước session, không chỉ dựa một exception.

## 36. Một servlet demo để kiểm tra session qua hai node

Để học về replication, tạo endpoint **chỉ trong staging, có auth/network restriction** và không sử dụng dữ liệu cá nhân. Ví dụ Jakarta Servlet (Tomcat 10.1):

~~~java
package com.example.lab;

import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;

import java.io.IOException;

@WebServlet("/internal/session-lab")
public final class SessionLabServlet extends HttpServlet {

    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response)
            throws IOException {

        HttpSession session = request.getSession(true);
        Integer value = (Integer) session.getAttribute("counter");

        int current = value == null ? 0 : value;
        int next = current + 1;

        session.setAttribute("counter", next);

        response.setHeader("Cache-Control", "no-store");
        response.setContentType("text/plain;charset=UTF-8");
        response.getWriter().println("counter=" + next);
        response.getWriter().println(
            "node=" + System.getProperty("app.node", "unknown"));
    }
}
~~~

Trong ví dụ:

- `Integer` có thể được serialize, tránh object graph phức tạp.
- Mỗi request tăng counter để tạo sự thay đổi có thể quan sát.
- `app.node` là system property cần đặt **khác nhau trên mỗi Tomcat node**, ví dụ qua JVM startup config được phê duyệt.
- Không trả `JSESSIONID` hoặc các session attributes nhạy cảm.
- Endpoint phải được **bảo vệ** vì tạo session và thay đổi state; không triển khai public.
- Counter chỉ là bài lab, **không phải phép cộng phân tán an toàn với các request đồng thời**.

Nếu hai request cùng đọc counter rồi tăng trên hai node, kết quả có thể mất update. Vì thế test để chứng minh **replication xảy ra**, không dùng nó làm tính toán nghiệp vụ thực.

## 37. Thử failover theo từng bước trên staging

**Môi trường:** hai Tomcat nodes A/B chạy cùng WAR, cùng session class version; cluster channel hoạt động trên mạng riêng; LB có sticky affinity và health checks. `/internal/session-lab` chỉ truy cập từ mạng lab được phép.

### Bước 1 — baseline

1. Kiểm tra A và B chạy đúng Tomcat/JDK version theo kế hoạch.
2. Kiểm tra đúng `jvmRoute` hoặc LB affinity policy trên từng node.
3. Xác nhận ứng dụng có `<distributable/>` và đã deploy đúng Context.
4. Xác nhận membership nhận đủ node và replication receiver không mở public.
5. Kiểm tra trạng thái ready/health của mỗi node và đường qua LB.

### Bước 2 — tạo phiên

Với URL staging đã được bảo vệ, dùng cookie jar:

~~~bash
curl -i \
    --cookie-jar lab-cookies.txt \
    --cookie lab-cookies.txt \
    "https://shop-staging.example.test/shop/internal/session-lab"
~~~

Gọi thêm vài request với cùng cookie jar, quan sát `counter` tăng và `node` thường ổn định do sticky routing. Tệp cookie chứa session identifier; **chỉ lưu trên máy lab bảo vệ, không commit vào Git**.

### Bước 3 — xác minh replica

1. Chọn một session test trên A.
2. Chờ điều kiện replication delivery đã thiết kế/được quan sát.
3. Kiểm tra cluster logs/metrics không có lỗi serialize hoặc send.
4. Điều phối request kế tiếp tới B qua quy trình LB/staging đã chuẩn bị.
5. Kiểm tra counter/snapshot tiếp tục từ giá trị trước.
6. Kiểm tra session ID/route có thay đổi theo chính sách và cookies được cập nhật phù hợp.

Không chỉ gọi URL direct tới B mà quên giữ đúng Host/Context/cookie path. Không dùng `curl --insecure` để che lỗi certificate; thay bằng trust store/CA hợp lệ.

### Bước 4 — mô phỏng lỗi node

Trong môi trường lab có quyền điều khiển, cho A ngừng đáp ứng sau khi một request hoàn tất hoặc thử lỗi bất ngờ theo test plan. LB phải rút A và gửi request tiếp theo tới B.

Kiểm tra:

- User giữ được state nào và có bị tạo session mới không?
- Thời gian failover/RTO có đạt mục tiêu không?
- Có lost update trong cửa sổ truyền bất đồng bộ không?
- Response/login redirect có đưa về node chết không?
- Các request in-flight có thất bại hợp lý và client retry an toàn không?

**Dừng gracefully không giống crash đột ngột.** Dừng có kiểm soát có thể tạo cơ hội gửi trạng thái/cleanup, làm bài test dễ thành công hơn. Muốn đánh giá crash window, phải thử failure model khác trên staging được phép, không gây gián đoạn production.

### Bước 5 — node quay lại

1. Đưa A khởi động trở lại với config đã duyệt.
2. Xác minh membership hội tụ.
3. Đo thời gian state transfer hoặc backup redistribution.
4. Kiểm tra readiness và LB routing trước khi đưa tải đầy đủ.
5. Kiểm tra session không “quay ngược” khi request chuyển node.
6. Theo dõi heap, GC, replication traffic và error rate sau join.

Báo cáo lab nên ghi node IDs, thời gian, build version, session revision/counter, network config, mode async/sync, kết quả và giới hạn của bài thử.

## 38. Kiểm thử negative cases bắt buộc

Một bài lab thành công ở đường chuẩn chưa đủ. Hãy thử các điều kiện:

| Trường hợp | Kết quả cần quan sát |
|---|---|
| Không có `<distributable/>` | Session có thể không được replicate; xác minh actual manager |
| Session chứa non-Serializable object | Log/error và khả năng mất state theo manager |
| Mutable object bị sửa in-place | Bản sao có thể không nhận thay đổi |
| A chết ngay sau response | Kiểm tra delta cuối có đến B không |
| Replication channel bị chặn một chiều | Membership/delivery errors và hành vi failover |
| A/B dùng WAR version khác | Có lỗi deserialize/logic schema không |
| LB không sticky | Có conflict/mất counter khi request đồng thời không |
| Hai request đồng thời sửa cùng session | Lost update và consistency semantics |
| Một node rút khỏi LB nhưng vẫn sống | Thay đổi route/drain có ổn định không |
| Invalidate session khi peer lỗi | Session cũ có thể tiếp tục được dùng không |
| Node C join khi nhiều session | Transfer, CPU/heap/network burst và readiness |
| Receiver port bị gọi từ mạng không tin cậy | Phải bị ACL/firewall chặn |

Không cố ý làm lỗi môi trường production hoặc gửi traffic không được phép. Các negative tests nên chạy trên staging cô lập, với dữ liệu giả và giới hạn tải.

## 39. Runbook khi người dùng bị logout sau failover

**Triệu chứng:** sau khi một Tomcat node chết, phần lớn user bị chuyển sang login dù cookie `JSESSIONID` còn tồn tại.

Kiểm tra theo thứ tự:

1. LB đã phát hiện node down và route request sang node nào?
2. Header/cookie có đến đúng Context path và hostname không?
3. Session ID có route suffix và LB xử lý suffix thế nào?
4. Node nhận request có bản sao session đó không?
5. Webapp có `<distributable/>` và cluster manager thực sự được gắn không?
6. Cluster membership có đủ peer, channel Receiver/Sender reachable không?
7. Có lỗi serialization, incompatibility hoặc delta transfer timeout không?
8. Session đã hết hạn hoặc bị invalidate trước sự cố không?
9. Có ID rotation sau login/logout gây mismatch không?
10. Session attributes của security framework có được serialize và restore đúng không?
11. Bản session trên B có thể đã cũ vì async replication không?
12. Quy trình rollback/canary có đang chạy hai schema session không tương thích không?

**Không sửa bằng cách tắt authentication hoặc kéo dài cookie vô hạn.** Nếu không thể khôi phục session an toàn, một lần yêu cầu đăng nhập lại có thể đúng hơn việc tiếp tục dùng trạng thái xác thực không chắc chắn.

Khi phục hồi, kiểm tra tỷ lệ login failures/session resets, 5xx, p99, cluster membership và replication errors chứ không chỉ xem LB báo healthy.

## 40. Runbook khi nhân bản session làm cluster chậm

**Triệu chứng:** sau khi bật clustering, response latency tăng, CPU/GC cao hoặc network traffic giữa các node bất thường.

Các bước:

1. So sánh baseline trước/sau bật replication ở cùng workload.
2. Đo active sessions, average session size và số updates/second.
3. Tìm session attributes lớn hoặc bị cập nhật trên mọi request không cần thiết.
4. Kiểm tra DeltaManager đang gửi cho bao nhiêu peers.
5. Kiểm tra `channelSendOptions`, queues, send failures và Receiver capacity.
6. Tìm lỗi serialization/retries khiến traffic tăng.
7. Quan sát heap allocation, GC pause và process CPU.
8. Kiểm tra LB sticky routing để tránh concurrent writes và chuyển node không cần thiết.
9. Thử rút gọn session state thành IDs/snapshots nhỏ.
10. Nếu cụm lớn, benchmark BackupManager hoặc external session store thay vì mặc định scale DeltaManager.
11. Chỉ thay đổi cấu hình có canary và khả năng rollback.
12. Thử crash/failover sau tối ưu để chắc chắn không chỉ giảm overhead bằng cách làm mất khả năng phục hồi.

Không đơn thuần tăng `maxThreads`/`maxHeap` nếu nguyên nhân là session state quá lớn hoặc kênh replication nghẽn. Tối ưu bài toán dữ liệu và topology trước.

## 41. SLO, RPO và RTO cho session

Khi thiết kế high availability cần định nghĩa:

- **Availability SLO:** phần trăm request hoặc user journeys thành công qua thời gian.
- **RTO (Recovery Time Objective):** thời gian tối đa chấp nhận để traffic phục hồi sau sự cố node.
- **RPO (Recovery Point Objective):** mức dữ liệu/trạng thái có thể mất tính theo thời điểm hoặc số updates.
- **Blast radius:** số người dùng/session bị ảnh hưởng khi một node/đường replication lỗi.
- **Graceful drain window:** thời gian dành cho LB ngừng gửi traffic mới và hoàn tất request đang chạy.

Ví dụ mục tiêu sản phẩm có thể:

~~~text
Node failover detection: dưới 15 giây
Authenticated browsing: tiếp tục không login lại
Cart state: chấp nhận mất update UI gần nhất và refresh lại
Order/payment state: KHÔNG phụ thuộc session; phải bền vững trong DB
~~~

Các con số trên chỉ là ví dụ mục tiêu cần xác minh, không phải cam kết của Tomcat.

Nếu yêu cầu “không bao giờ mất cập nhật giỏ hàng” hoặc “logout tức thì trên mọi node”, chỉ dùng session replication có thể không đủ; cần một nguồn trạng thái bền vững/thu hồi trung tâm và thiết kế concurrency phù hợp.

## 42. Checklist production trước khi bật session replication

- [ ] Đã xác định chính xác vì sao cần replication thay vì sticky-only/stateless/external store.
- [ ] Ứng dụng có `<distributable/>` với đúng schema Servlet/Tomcat version.
- [ ] Mọi session attribute cần sao chép đều Serializable, có object graph gọn và compatibility plan.
- [ ] Không giữ Connection, Thread, sockets, caches lớn hoặc credentials lâu hạn trong HttpSession.
- [ ] Dùng `setAttribute` với state thay đổi rõ ràng, tránh mutate object không được tracking.
- [ ] Đã lựa chọn DeltaManager hoặc BackupManager dựa trên số node, session size và mục tiêu failover.
- [ ] Biết phạm vi Cluster ở Engine/Host và Context nào được cluster manager quản lý.
- [ ] Membership/Tribes Sender/Receiver và ports hoạt động đúng trong private network.
- [ ] Không giả định multicast hoạt động trong cloud/Kubernetes khi chưa thử.
- [ ] Replication receiver không truy cập được từ mạng không tin cậy.
- [ ] Network ACL, cluster trust, deserialization risk và data classification được đánh giá.
- [ ] Các node có JVM/Tomcat versions và serialized session schema tương thích.
- [ ] LB sticky policy và `jvmRoute` thống nhất với application/Manager configuration.
- [ ] Nếu dùng JvmRouteBinderValve, đã thử cookie/route sau failover.
- [ ] Đã kiểm tra hành vi asynchronous/synchronous send và cửa sổ mất cập nhật.
- [ ] Đã kiểm thử login, logout, session invalidation, ID rotation và idle timeout.
- [ ] Có chiến lược thu hồi quyền/session khi network partition xảy ra.
- [ ] Đã thử hai request đồng thời cập nhật một session trên các node khác nhau.
- [ ] Đã thử node join/leave, crash, network failure và rolling deployment.
- [ ] Đã tính heap/network/CPU chi phí replication theo session size và số node.
- [ ] Có metrics membership, replication errors, busy threads, GC, LB route và HTTP SLI.
- [ ] Có backup/failover policy cho các dependency khác như DB và message broker.
- [ ] Không coi session replication là backup bền vững cho order/payment transactions.
- [ ] Có runbook xử lý mất session, chậm do replication, schema mismatch và fallback đăng nhập lại.
- [ ] Có staging evidence và rollback plan trước khi bật cho toàn cluster.

**Kết luận:** Nhân bản session trong cụm Tomcat giúp các node chia sẻ trạng thái `HttpSession` để tăng khả năng phục vụ khi một instance mất kết nối hoặc dừng. **DeltaManager** thường phù hợp mô hình sao chép rộng trên cụm nhỏ; **BackupManager** có thể giảm số bản sao và chi phí trong cụm lớn hơn. Cả hai đều cần `distributable`, dữ liệu session có thể serialize, Tribes membership/network tin cậy, định tuyến LB phù hợp và kiểm thử failover thực tế. Replication không cung cấp distributed transactions, không chuyển WebSocket đang mở và không bảo đảm mất dữ liệu bằng không; trạng thái nghiệp vụ quan trọng phải được lưu trong hệ thống bền vững với concurrency, authorization và recovery semantics rõ ràng.





