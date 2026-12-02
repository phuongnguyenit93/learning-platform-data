# Khám phá thành viên cụm và bảo vệ kênh trao đổi

Khi một ứng dụng web Java chạy trên nhiều Apache Tomcat nodes sau load balancer, việc bật session replication không chỉ là cấu hình một phần tử `<Cluster>`. Các node phải **biết nhau là ai**, **gửi được thông điệp tới đúng địa chỉ**, **phát hiện thành viên rời cụm**, và **bảo vệ luồng trao đổi** khỏi lỗi mạng hoặc truy cập không được phép. Nếu chỉ kiểm tra webapp trên HTTP Connector rồi kết luận “cluster đã hoạt động”, hệ thống có thể vẫn không truyền session; tới lúc một node chết, người dùng mới mất trạng thái.

Tomcat sử dụng **Apache Tribes** làm lớp giao tiếp cho `SimpleTcpCluster`. Tribes có membership service để khám phá thành viên, sender/receiver để truyền bản tin, và interceptor chain để kiểm tra, lọc hoặc điều chỉnh thông điệp. Hai cách membership quan trọng là **multicast discovery** với `McastService` và **static membership qua TCP** với `StaticMembershipService`. Trong môi trường yêu cầu bảo mật, static membership với **TLS PSK** hoặc một mạng riêng thực sự tin cậy giúp xác định ranh giới trao đổi rõ hơn.

Bài thuộc chương **Cụm và tính sẵn sàng** của module kiến trúc và vận hành Apache Tomcat. Nội dung dùng tài liệu **Tomcat 10.1.62 (tháng 11/2026)** làm mốc cho khả năng TLS hiện đại; hướng dẫn discovery, heartbeat, member identity, fail detection, sender/receiver, trust boundaries, cấu hình TLS PSK, migration, troubleshooting, lab và checklist triển khai production.

> **Nguyên tắc:** Cùng multicast address, cùng `domain` hoặc cùng application name **không phải chứng thực**. Cluster Receiver và membership traffic phải được giới hạn cho các peers được phép. Với network không tin cậy, không dùng cluster plaintext; chọn mạng riêng/VPN/IPsec hoặc TLS PSK theo đúng phiên bản Tomcat và kiểm thử cả trường hợp handshake thất bại.

## 1. Vì sao phải khám phá thành viên?

Ví dụ `shop.war` chạy trên A, B, C. Khi A cập nhật `HttpSession`, Session Manager cần biết nên gửi state tới member nào. Khi B chết hoặc C mới gia nhập, danh sách thành viên phải thay đổi kịp thời.

~~~mermaid
flowchart TD
    L["Load balancer"] --> A["Tomcat A"]
    L --> B["Tomcat B"]
    L --> C["Tomcat C"]
    A <-->|"Tribes cluster channel"| B
    A <-->|"Tribes cluster channel"| C
    B <-->|"Tribes cluster channel"| C
    A --> DB["Shared database"]
    B --> DB
    C --> DB
~~~

| Thành phần | Nhiệm vụ |
|---|---|
| Load balancer | Chọn node phục vụ HTTP request và kiểm tra readiness |
| Membership | Xác định node nào đang tham gia group |
| Sender/Receiver | Truyền cluster messages giữa các JVM |
| Session Manager | Gửi và áp dụng session state/delta |
| Interceptor | Kiểm tra membership, gửi bất đồng bộ, lọc group, thu metrics |
| Observability | Đo lỗi truyền, member flapping và khả năng khôi phục state |

**LB readiness 200 không chứng minh session replication khỏe.** Một node có thể phục vụ HTTP nhưng không trao đổi được với member khác.

## 2. Kiến trúc Apache Tribes

~~~mermaid
flowchart TD
    C["SimpleTcpCluster"] --> M["Manager: DeltaManager/BackupManager"]
    C --> V["ReplicationValve"]
    C --> G["GroupChannel"]
    G --> MB["Membership"]
    G --> I["Interceptor chain"]
    G --> S["Sender / Transport"]
    G --> R["Receiver"]
    MB --> P["Known members"]
    S --> N["Peer Receiver"]
    N --> R
~~~

- `SimpleTcpCluster` điều phối việc replication của cluster.
- `GroupChannel` là lớp communication của Tribes.
- `Membership` phát thông báo node join/disappear và cung cấp member list.
- `Sender` quản lý outbound connections; `Receiver` nhận inbound messages.
- `Interceptor` tác động lên messages/membership theo thứ tự trong XML.
- `ReplicationValve` và Session Manager quyết định các mốc replicate state.

`<Cluster>` có thể đặt trong `<Engine>` hoặc `<Host>`. Phạm vi này ảnh hưởng virtual hosts/contexts cùng dùng messaging channel; phải quyết định theo kiến trúc triển khai thực tế.

## 3. Membership traffic khác replication traffic

Với multicast truyền thống:

~~~text
Membership (UDP):
  A, B, C --> multicast 228.0.0.4:45564

Replication data (TCP):
  A Sender --> B/C Receiver ports
  B Sender --> A/C Receiver ports
~~~

**Multicast** dùng để thông báo sự hiện diện và hỗ trợ member discovery; session payload chủ yếu đi qua kênh Receiver/Sender. Do đó UDP multicast thành công chưa chứng minh session replication TCP hoạt động.

| Loại cổng | Ví dụ | Mục đích |
|---|---|---|
| HTTPS ingress | 443/tcp | Client tới reverse proxy |
| Tomcat HTTP Connector | 8080/tcp | Proxy tới web application |
| Mcast group | 45564/udp | Heartbeat membership nếu dùng McastService |
| Tribes Receiver | 4000/5000 tcp | Cluster messages mặc định/được cấu hình |
| Tribes secure Receiver | 5443/tcp (ví dụ) | Cluster TLS PSK data channel |
| JMX | Theo service | Monitoring, không phải replication |

Port chỉ để phân biệt khái niệm. `Receiver.autoBind` có thể chọn port khác nếu cấu hình cho phép; static peers và firewall phải đồng bộ với cổng lắng nghe **thực tế**.

## 4. McastService: khám phá động bằng UDP

Tomcat có `org.apache.catalina.tribes.membership.McastService`, gửi heartbeat định kỳ tới IPv4 multicast group. Các node cùng address/port có thể nhận biết nhau khi network cho phép.

~~~mermaid
sequenceDiagram
    participant A as Tomcat A
    participant G as Multicast group
    participant B as Tomcat B
    A->>G: Heartbeat
    G-->>B: Heartbeat của A
    B->>B: Add/refresh member A
    B->>A: Gửi session update qua Receiver
    Note over A: Crash hoặc network partition
    B->>B: Không heartbeat quá dropTime
    B->>B: Suspect; optional TCP failure check
~~~

| Thuộc tính | Mặc định theo Tomcat 10.1 docs | Vai trò |
|---|---|---|
| `address` | `228.0.0.4` | Multicast group |
| `port` | `45564` | UDP group port |
| `frequency` | `500 ms` | Heartbeat send interval |
| `dropTime` | `3000 ms` | Thời gian không nhận heartbeat trước suspect |
| `bind` | Network interface/bind address | Chọn NIC cho multicast |
| `domain` | Theo cấu hình | Logical grouping, không chứng thực |
| `ttl` | Tùy JVM/network | Multicast hop limit |
| `recoveryEnabled` | `true` | Hỗ trợ phục hồi multicast socket lỗi |

### 4.1. Fragment multicast trong mạng lab

~~~xml
<Membership className="org.apache.catalina.tribes.membership.McastService"
            address="228.0.0.4"
            port="45564"
            frequency="500"
            dropTime="3000"
            bind="10.10.20.11"
            domain="shop-lab" />
~~~

Đây là fragment nằm **bên trong Channel**, không phải `server.xml` hoàn chỉnh. Node B/C dùng địa chỉ bind tương ứng. Trong nhiều hạ tầng cloud/Kubernetes multicast không khả dụng hoặc không được phép, nên không nên mặc định mô hình này sẽ hoạt động.

### 4.2. Multicast không phải bảo mật

Địa chỉ group và `domain` không xác thực nguồn heartbeat, không mã hóa membership traffic. Một workload khác trên network có quyền multicast có thể gây nhiễu member view. Phải dùng network isolation/ACL; nếu cần TLS data channel, nên ưu tiên static membership vì **multicast discovery vẫn plaintext ngay cả khi replication Channel bật TLS**.

## 5. StaticMembershipService: danh sách peer định nghĩa rõ

`org.apache.catalina.tribes.membership.StaticMembershipService` dùng TCP để quản lý/kiểm tra các thành viên được cấu hình sẵn.

| Tiêu chí | McastService | StaticMembershipService |
|---|---|---|
| Discovery | UDP multicast | TCP tới danh sách đã biết |
| Multicast network | Bắt buộc | Không cần |
| Node join | Có thể tự phát hiện cùng group | Phải cập nhật peer list/deployment config |
| Khả năng vận hành | Đơn giản khi network hỗ trợ | Dễ kiểm soát allowlisted endpoints |
| Bảo mật tự thân | Không | Không: vẫn cần ACL/TLS/trusted network |
| Kết hợp Channel TLS | Discovery vẫn không mã hóa | Khuyến nghị trong tài liệu Tomcat mới |

### 5.1. Fragment node A (chưa bật TLS)

~~~xml
<Membership className="org.apache.catalina.tribes.membership.StaticMembershipService"
            connectTimeout="500"
            expirationTime="5000"
            rpcTimeout="3000">
    <LocalMember className="org.apache.catalina.tribes.membership.StaticMember"
                 domain="shop-staging"
                 uniqueId="{0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15}"/>
    <Member className="org.apache.catalina.tribes.membership.StaticMember"
            host="10.10.20.12"
            port="5000"
            securePort="-1"
            domain="shop-staging"
            uniqueId="{16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31}"/>
</Membership>
~~~

- Node B cần cấu hình local/peer tương ứng với unique IDs riêng.
- `LocalMember` có thể không cần nếu tất cả members, bao gồm local, được liệt kê và Tomcat tự nhận diện local.
- `securePort=-1` ở đây nghĩa là chưa có secure receiver port được khai báo.
- `domain` chỉ là nhóm logic; không phải khóa truy cập.
- `uniqueId` phải có 16 bytes và duy nhất cho mỗi member.
- `host`/`port` phải là địa chỉ reachable, không phải tên tùy ý.

### 5.2. channelStartOptions

Tomcat yêu cầu `SimpleTcpCluster.channelStartOptions` giữ giá trị **15** (mặc định `Channel.DEFAULT`) khi dùng `StaticMembershipService`. Không tự tắt membership start flags để “loại bỏ multicast” nếu đã chọn static service; phải để các thành phần Channel được khởi tạo đúng.

## 6. StaticMembershipInterceptor khác StaticMembershipService

Tomcat còn có `org.apache.catalina.tribes.group.interceptors.StaticMembershipInterceptor`, cho phép thêm static peers **ở interceptor chain** thay vì chỉ dùng `Membership className=StaticMembershipService`.

Theo tài liệu, interceptor này được đặt **sau** `TcpFailureDetector` khi sử dụng, ví dụ:

~~~xml
<Interceptor className="org.apache.catalina.tribes.group.interceptors.TcpFailureDetector"/>
<Interceptor className="org.apache.catalina.tribes.group.interceptors.StaticMembershipInterceptor">
    <LocalMember className="org.apache.catalina.tribes.membership.StaticMember"
                 domain="shop-staging"
                 uniqueId="{0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15}"/>
    <Member className="org.apache.catalina.tribes.membership.StaticMember"
            host="10.10.20.12"
            port="5000"
            securePort="-1"
            domain="shop-staging"
            uniqueId="{16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31}"/>
</Interceptor>
~~~

Đây chỉ là fragment. **Không nhầm class StaticMembershipInterceptor với StaticMembershipService**. Khi kết hợp static/dynamic discovery trong một cấu hình cũ, phải test duplicate identity, host/port mismatch và behavior theo changelog đúng Tomcat release.

## 7. Receiver và Sender: endpoint cluster data

`Receiver` là listener nhận cluster messages, không phải HTTP Connector. Ví dụ:

~~~xml
<Receiver className="org.apache.catalina.tribes.transport.nio.NioReceiver"
          address="10.10.20.11"
          port="5000"
          autoBind="1"
          maxThreads="8"/>
~~~

| Thuộc tính | Ý nghĩa |
|---|---|
| `address` | NIC/IP dành cho cluster traffic |
| `port` | Cluster receiver TCP |
| `autoBind` | Dải thử các port khác nếu port chính bận |
| `securePort` | TLS-enabled receiver port, khi cấu hình |
| `maxThreads` | Thread pool nhận cluster messages; không phải Servlet worker pool |

Sender điển hình:

~~~xml
<Sender className="org.apache.catalina.tribes.transport.ReplicationTransmitter">
    <Transport className="org.apache.catalina.tribes.transport.nio.PooledParallelSender"/>
</Sender>
~~~

Sender có thể gửi tới nhiều peers, quản lý pool connections/timeout. Cần kiểm tra đường mạng **cả hai chiều**. Node A truy cập được B không bảo đảm B truy cập được A nếu firewall/route/NAT bất đối xứng.

### 7.1. Cổng thực tế có thể khác cổng cấu hình

Nếu Receiver tự bind port khác do `autoBind`, static Member hoặc firewall tiếp tục trỏ port cũ sẽ thất bại. Theo phiên bản Tomcat, JMX có thể cung cấp `boundPort`/`boundSecurePort` để xem port đã bind. Khi cần cổng cố định cho ACL, nên cấu hình và kiểm tra trực tiếp.

### 7.2. Không expose Receiver ra Internet

Receiver có thể nhận serialized session data. Giới hạn ingress source là các cluster peers được phép và bind interface nội bộ. Một IP private không tự đủ nếu nhiều workload không đáng tin cùng subnet.

## 8. TcpFailureDetector và timeout phát hiện node chết

`org.apache.catalina.tribes.group.interceptors.TcpFailureDetector` xác minh node bị nghi mất heartbeat bằng TCP nhằm giảm false positive.

~~~text
Heartbeat missing > dropTime
              |
              v
       Mark member suspect
              |
              v
          TCP check
           /    \
       Alive    Failed
        |         |
   Keep member  Report disappearance
~~~

| Cấu hình/metric | Mục đích |
|---|---|
| `McastService.frequency` | Heartbeat interval |
| `McastService.dropTime` | Thời hạn nghi mất member |
| `StaticMembershipService.connectTimeout` | TCP connect timeout |
| `StaticMembershipService.expirationTime` | Freshness threshold |
| `TcpFailureDetector.connectTimeout` | Thời gian TCP verification |
| LB health interval/threshold | Phát hiện backend HTTP không sẵn sàng |

**Membership failure detection khác LB failover timing.** Kể cả memberDisappeared sau 3 giây, session recovery còn phụ thuộc replication state, LB detection, client retry và application compatibility.

Trong secure Channel hiện hành, `TcpFailureDetector` không gửi test message như trường hợp không TLS; tránh dựa trên `performSendTest` của ví dụ cũ để suy diễn kiểm tra thành viên đã được xác thực.

### 8.1. False positives

GC stop-the-world, CPU throttling, multicast packet loss, network jitter, firewall state hoặc receiver saturation đều có thể gây member flapping. Tune theo đo đạc, không hạ `dropTime` xuống quá thấp chỉ để có con số RTO đẹp.

## 9. Interceptor chain và thứ tự

Tribes xử lý outbound messages theo thứ tự interceptor khai báo, inbound theo chiều ngược lại.

~~~text
Outbound:
  App -> Interceptor 1 -> Interceptor 2 -> Transport

Inbound:
  Transport -> Interceptor 2 -> Interceptor 1 -> App
~~~

Một số interceptor:

- `TcpFailureDetector`: xác minh suspected members.
- `MessageDispatchInterceptor`: hàng đợi gửi asynchronous.
- `ThroughputInterceptor`: metric/log throughput theo cấu hình.
- `DomainFilterInterceptor`: lọc members theo domain logic.
- `StaticMembershipInterceptor`: thêm static members theo interceptor mechanism.

**Thứ tự không mang tính trang trí.** Đổi chỗ có thể tác động thông điệp và failure checks. Với TLS PSK hiện đại, không cần thêm `EncryptInterceptor` vào stack.

### 9.1. DomainFilter không phải authentication

`DomainFilterInterceptor.domain` lọc theo logical domain nhưng không chứng minh ai đang nói chuyện. Production/staging phải tách mạng và identity/secret, không chỉ đổi tên domain.

## 10. Threat model: thông điệp cluster là dữ liệu nhạy cảm

Session replication có thể chứa serialized objects, authentication state, user preferences và PII. Cần phân biệt bảo mật network với consistency của session.

| Rủi ro | Hậu quả | Kiểm soát |
|---|---|---|
| Nghe lén | Lộ serialized session data | Mạng tin cậy hoặc TLS PSK |
| Chèn/sửa thông điệp | Sai state, nguy cơ deserialize dữ liệu không tin cậy | Peer allowlist, integrity, hardened nodes |
| Member giả | Join/leave nhiễu, gửi state sai đích | Static membership + ACL/TLS |
| Flood/DoS | Receiver CPU, socket, log bị cạn | Firewall, segmentation, rate/capacity controls |
| Lộ PSK | Kẻ khác truy cập secure channel nếu có đường mạng | Secret management, rotate và incident response |
| Member hợp lệ bị chiếm | Một peer có thể phát dữ liệu nguy hiểm | Host hardening, least privilege, security updates |
| Staging nối nhầm production | Rò dữ liệu, sai membership | Network isolation, explicit peer lists |

Không chỉ dựa vào IP private để tuyên bố mọi node đều tin cậy; workload khác trong cùng subnet có thể truy cập nếu firewall quá rộng.

### 10.1. Defense in depth

- Chỉ cho peer đã phê duyệt kết nối vào Receiver/membership ports.
- Không expose kênh cluster ra public ingress hoặc Internet.
- Bảo vệ secret/config, theo dõi thay đổi danh sách member.
- Giám sát join/disappear events và TLS handshake failures.
- Tách staging/production bằng chính sách mạng, không chỉ `domain`.
- Với bảo mật cao, kiểm thử negative cases (peer không có key, source không được phép).

## 11. Mạng tin cậy: LAN, VPN và IPsec

Tomcat khuyến nghị hoạt động cluster trên mạng an toàn. Lựa chọn có thể là private LAN riêng, VPN hoặc IPsec; khi không có trust network, Tomcat hiện đại hỗ trợ Channel TLS PSK.

| Mô hình | Ưu điểm | Giới hạn |
|---|---|---|
| Private LAN + ACL | Latency thấp, dễ kiểm soát khi hạ tầng gọn | Vẫn cần host/network isolation |
| VPN | Bảo vệ traffic liên subnet | Tunnel failure, MTU, key lifecycle |
| IPsec | Bảo vệ ở tầng network | Cấu hình/routing phức tạp |
| Tribes TLS PSK | Confidentiality/integrity của cluster data channel | Phụ thuộc runtime và key, không giải quyết DoS |

Ví dụ policy logic:

~~~text
Tomcat A 10.10.20.11 <-> Tomcat B 10.10.20.12

Allow: A -> B TCP 5443, B -> A TCP 5443
Deny:  Internet -> A/B cluster ports
Deny:  Staging -> Production cluster ports
Deny:  Unrelated workloads -> A/B cluster ports
~~~

Nếu tồn tại Receiver plaintext port, phải giới hạn hoặc ngăn đường truy cập ngoài phạm vi cho phép. **TLS không thay thế firewall.**

## 12. Tomcat 10.1.62: TLS PSK trên Apache Tribes

Tài liệu Tomcat 10.1.62 mô tả **TLS với pre-shared key (PSK)** cho `GroupChannel`. Các điều kiện chính:

1. Có OpenSSL-FFM support (Java 22+ và OpenSSL) **hoặc Tomcat Native 1.2.17+**, theo tài liệu phiên bản này.
2. Trên mọi member: `Channel secure="true"`.
3. Cùng `pskIdentity` và `pskKey` giữa các members.
4. `pskKey` là secret đủ ngẫu nhiên, hex-encoded.
5. Mỗi `Receiver` có `securePort`.
6. Mỗi static `Member` khai báo `securePort` tương ứng của peer.
7. Ưu tiên static membership: multicast discovery vẫn **truyền plaintext** dù Channel dùng TLS.
8. Nếu runtime không có TLS support, Channel startup phải báo lỗi, không âm thầm fallback plaintext.

**Tribes TLS không dùng JSSE** trong tài liệu hiện hành; cấu hình HTTPS Connector hay `SSLHostConfig` không tự bảo vệ session replication.

| Thuộc tính | Vai trò |
|---|---|
| `Channel.secure` | Bật TLS-PSK khi runtime hỗ trợ |
| `Channel.pskIdentity` | PSK identity, phải đồng nhất |
| `Channel.pskKey` | Shared secret hex, phải bảo mật |
| `Channel.pskProtocol` | `TLSv1.2` hoặc `TLSv1.3` (mặc định TLSv1.3) |
| `Channel.pskDigest` | `SHA256`/`SHA384` cho TLS 1.3 |
| `Receiver.securePort` | Cổng cluster TLS của local member |
| `Member.securePort` | Cổng TLS của remote member |

### 12.1. Bẫy chữ “secure”

`<Channel secure="true">` là tính năng TLS. Trái lại `SimpleTcpCluster.channelSendOptions="secure"` (flag 16) được tài liệu ghi là **not implemented**. Không dùng riêng option flag đó làm bằng chứng dữ liệu đã mã hóa.

### 12.2. Yêu cầu đối với PSK

Một key 32 bytes random biểu diễn 64 hex characters thường đủ entropy cho cipher 256-bit; phải được tạo bằng bộ tạo ngẫu nhiên bảo mật và bảo vệ như credential. Không đưa key thật vào Markdown, git, ticket, log startup hoặc tham số CLI hiển thị công khai. Cấu hình `pskKey` chỉ sau khi hệ thống cấp secret qua cơ chế property/source được Tomcat triển khai hỗ trợ.

## 13. Kết hợp static membership và secure Channel

Mô hình hai node:

~~~mermaid
flowchart LR
    A["Tomcat A 10.10.20.11"] <-->|"Tribes TLS PSK TCP 5443"| B["Tomcat B 10.10.20.12"]
    A --> M1["Static peer B"]
    B --> M2["Static peer A"]
~~~

Hai node cần cùng PSK, nhưng `LocalMember.uniqueId` khác nhau. Mỗi node có danh sách member đúng, Receiver bind private IP và securePort cho peer. Cổng TCP/UDP không dùng phải được hạn chế qua firewall.

### 13.1. Fragment minh họa Channel trên node A

~~~xml
<Channel className="org.apache.catalina.tribes.group.GroupChannel"
         secure="true"
         pskProtocol="TLSv1.3"
         pskIdentity="shop-staging-psk"
         pskKey="REPLACE_WITH_64_RANDOM_HEX_CHARACTERS">
    <!-- Membership, Sender, Receiver và Interceptor
         phải được định nghĩa như các phần dưới đây. -->
</Channel>
~~~

**Không triển khai nguyên fragment**: giá trị `pskKey` là placeholder cố ý không hợp lệ và phải được lấy từ secret store được phê duyệt. `Channel` phải nằm trong `SimpleTcpCluster` có các component đầy đủ. Node B cũng dùng cấu hình Channel secure và PSK tương thích.

## 14. Static members và secure Receiver: cấu hình theo từng node

Phần trước đã giới thiệu `Channel secure="true"` và PSK. Những fragment sau minh họa các thành phần **bổ sung bên trong cùng Channel**, sử dụng hai Tomcat ở mạng lab. Không copy rời rạc fragment vào production; phải ghép đúng vị trí trong `SimpleTcpCluster` và dùng secret đã provision.

**Node A:**

~~~xml
<Membership className="org.apache.catalina.tribes.membership.StaticMembershipService">
    <LocalMember className="org.apache.catalina.tribes.membership.StaticMember"
                 domain="shop-staging"
                 uniqueId="{0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15}"/>
    <Member className="org.apache.catalina.tribes.membership.StaticMember"
            host="10.10.20.12" port="5000" securePort="5443"
            domain="shop-staging"
            uniqueId="{16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31}"/>
</Membership>

<Receiver className="org.apache.catalina.tribes.transport.nio.NioReceiver"
          address="10.10.20.11"
          port="5000"
          autoBind="1"
          securePort="5443"
          maxThreads="8"/>
~~~

**Node B:** dùng cùng `pskIdentity` và `pskKey`, nhưng local uniqueId là bộ `{16,...,31}`, peer uniqueId là `{0,...,15}`, `Receiver.address` là `10.10.20.12` và `Member.host` là `10.10.20.11`. Hai node đều có `Receiver.securePort=5443`.

Những điểm cần kiểm tra:

1. Address bind thực sự có trên NIC của node.
2. Firewall chỉ cho peers dùng secure port.
3. Nếu port 5000 plaintext vẫn lắng nghe, nó không được để mở cho bất kỳ nguồn không tin cậy nào.
4. `Member.port` và `Member.securePort` được định nghĩa đúng theo `Receiver` của peer.
5. `uniqueId` không trùng; domain thống nhất nhưng không dùng domain làm auth.
6. `channelStartOptions=15` khi dùng StaticMembershipService.
7. Sender/Transport, ReplicationValve và Session Manager đã được đặt đúng trong cấu hình hoàn chỉnh.

## 15. Interceptor, phiên bản và tính tương thích

Một số triển khai còn dùng `EncryptInterceptor` để mã hóa replication. **Tomcat 10.1.62 đánh dấu EncryptInterceptor deprecated và khuyến cáo không dùng cho bảo vệ cluster traffic.** Hướng mới là TLS PSK của Channel khi có runtime phù hợp, hoặc một mạng private/VPN/IPsec tin cậy.

Theo migration guide, Tomcat 10.1.56 đã thay đổi cấu trúc dữ liệu của `EncryptInterceptor`; nâng cấp qua mốc này có thể cần stop/restart toàn bộ members để chuyển đổi, không thể chỉ rolling upgrade như thường lệ.

Đặc biệt:

- Không sao chép ví dụ `EncryptInterceptor` cũ vào cụm mới.
- Không coi thuật toán AES/GCM trong một interceptor cũ là giải pháp đầy đủ cho trust/DoS.
- Các peers phải dùng các phiên bản, protocol và serialization tương thích.
- Không để một node plaintext và node TLS PSK cùng hoạt động với kỳ vọng “tự đàm phán”.
- Xem changelog và compatibility notes trước rolling cluster upgrade.

## 16. Secret management và PSK rotation

PSK là **shared secret** của các members. Khi tất cả dùng cùng key, compromise một node có thể làm key của cả cụm bị lộ.

Một quy trình an toàn:

1. Tạo key mới bằng cryptographic random generator trong môi trường được phê duyệt.
2. Lưu trong secret manager với quyền đọc tối thiểu; không commit trong git.
3. Xác định Channel sử dụng property substitution/secret injection nào **thực sự được cấu hình**; không giả định Tomcat tự đọc mọi environment variable.
4. Lập kế hoạch thay đồng bộ các members vì key cũ/mới không tương thích; nếu không có cơ chế dual-key được hỗ trợ, cần maintenance window hoặc migration topology riêng.
5. Triển khai trên lab, xác minh members join và session replication.
6. Rotate production theo runbook, theo dõi member view và session loss.
7. Thu hồi key cũ và xử lý bản backup/log chứa secret theo policy.
8. Nếu nghi key bị lộ, coi đó là security incident và kiểm tra node compromise, không chỉ đổi chuỗi PSK.

Ví dụ tạo key **trên máy vận hành được phép**, không hiển thị key trong tài liệu/ticket:

~~~bash
# Chạy cục bộ trên thiết bị bảo mật được quản lý.
# Output là secret: không đưa vào chat/git/log.
openssl rand -hex 32
~~~

`pskIdentity` không phải một secret thay thế `pskKey`; giữ cả hai đồng bộ theo contract.

## 17. TLS PSK bảo vệ gì và không bảo vệ gì?

Khi cấu hình đúng và runtime hỗ trợ, Channel TLS PSK cung cấp cơ chế mã hóa và kiểm tra tính toàn vẹn cho data channel. Tuy nhiên không thể suy ra một cụm **an toàn vô điều kiện**.

| Bảo vệ | Đánh giá |
|---|---|
| Confidentiality/integrity trên kênh TLS | Mục tiêu chính của TLS PSK |
| Khóa truy cập được biết bởi các peers | PSK xác nhận khả năng sở hữu key chung, không phải danh tính chứng chỉ từng node |
| Multicast discovery plaintext | Không được bảo vệ bởi TLS data channel |
| Host đã bị chiếm và có PSK | TLS không giúp nếu peer hợp lệ đã trở thành độc hại |
| Flooding/DoS, SYN/resource exhaustion | Cần firewall/segmentation/capacity controls |
| Session replication conflict hoặc RPO | TLS không làm session updates trở thành transaction bền vững |
| Network path tới plaintext receiver | Cần chặn bằng ACL; bật TLS không thay network policy |

### 17.1. Bảo mật và khả dụng là hai thuộc tính khác nhau

TLS đúng vẫn có thể khiến cluster ngừng hoạt động nếu key mismatch, clock/runtime problem, socket không bind hoặc sender queue đầy. Ngược lại, cluster plaintext có thể replicate tốt trong lab nhưng không đủ an toàn production.

Nên xác nhận riêng **secure transport health**, **member health**, **replication success** và **user-facing session continuity**.

## 18. Container/cloud: thành viên cụm có địa chỉ thay đổi

Trong máy chủ tĩnh, cấu hình `Member.host=10.10.20.12` tương đối dễ giữ ổn định. Trong orchestrator:

- Pod/instance IP có thể đổi sau restart/replacement.
- Replica count thay đổi theo autoscaler.
- Multicast UDP có thể không được network overlay hỗ trợ.
- DNS service có thể trỏ nhiều endpoints, không đồng nghĩa một member identity cố định.
- Rolling deploy có thể chạy đồng thời hai phiên bản session serialization không tương thích.
- NetworkPolicy mặc định có thể chặn east-west cluster ports.

### 18.1. Đặt chính sách discovery rõ ràng

Có ba lựa chọn điển hình:

1. **Static nodes:** danh sách peer ổn định được quản lý bởi cấu hình.
2. **StaticMembershipService + automation:** hệ thống triển khai render lại peer list theo topology; phải kiểm soát restart/reconfigure, không mặc định Tomcat theo dõi DNS liên tục.
3. **Dynamic membership:** chỉ khi network multicast hỗ trợ và trust boundary phù hợp.

Nếu muốn node-independent session storage, cân nhắc external session store với integration rõ ràng thay vì ép Tribes all-to-all trên topology thay đổi liên tục. Đây là lựa chọn kiến trúc, không có nghĩa Tomcat cluster không thể dùng trên container.

### 18.2. Ví dụ checklist khi triển khai Kubernetes

- Dùng Pod/Stateful identity ổn định hoặc controller quản lý peer list.
- Tạo service/discovery record chỉ trong namespace/cluster phù hợp.
- Không assume headless Service tự cấu hình Tribes membership.
- NetworkPolicy cho đúng peer-to-peer ports; không dùng public Ingress cho Tribes.
- Không embed PSK trực tiếp trong ConfigMap không bảo vệ; dùng Secret management và RBAC.
- Nếu cluster TLS yêu cầu native library, xác minh nó thực sự tồn tại trong image.
- Test scale-up, scale-down, reschedule và key rotation.
- Giám sát Cluster membership khác với Kubernetes `Ready`.

## 19. Member identity, IP, port và topology consistency

Một member phải có một identity định nghĩa rõ:

~~~text
Member A
  domain=shop-prod
  uniqueId=16-byte stable identifier
  address=private address on replication NIC
  port=plain receiver (if configured)
  securePort=TLS receiver
~~~

Một lỗi cấu hình có thể khiến hai entries trỏ cùng node hoặc cùng unique ID trỏ hai instances.

### 19.1. Những tình huống nguy hiểm

- Clone image với static `uniqueId` bị giữ nguyên ở mọi node.
- Peer list dùng hostname stale do deployment thay IP.
- Receiver autoBind sang port khác mà Member.port vẫn cũ.
- Peer được đặt vào domain production nhưng đang chạy staging WAR.
- A/B dùng PSK khác nhau sau rotation không đồng bộ.
- Network policy mở securePort nhưng chặn static membership control traffic cần thiết.
- Một node được dynamic và static discovery nhìn thấy như hai members nếu thông tin định danh không khớp.

Hãy có một source of truth cho topology, kèm ID, DNS/IP, active version, expected secure port và secret generation.

## 20. Membership health không phải LB readiness

Có thể xảy ra:

~~~text
Tomcat A /health/ready -> HTTP 200
Tomcat B /health/ready -> HTTP 200

Nhưng A <-> B cluster link bị đứt
=> LB vẫn route request bình thường.
=> Session update không được replicate.
=> B không có state mới khi A bất ngờ chết.
~~~

| Tín hiệu | Trả lời câu hỏi |
|---|---|
| LB TCP check | Connector còn nhận connection không? |
| HTTP readiness | App có nhận request mới đúng contract không? |
| Tribes membership | Node có nhìn thấy peer và thông báo join/leave không? |
| Receiver/Sender health | Messages có được vận chuyển không? |
| Session replication tests | State từ A có đọc được tại B không? |
| End-to-end failover probe | User workflow có tiếp tục không? |

### 20.1. Tại sao không gộp vào một liveness probe?

Nếu liveness của A fail chỉ vì B mất replication link, orchestrator có thể restart A và làm mất thêm session. Readiness cần phản ánh chính sách phục vụ request, nhưng liveness không nên quá phụ thuộc vào remote systems nếu gây restart storm.

Phân loại degraded mode rõ: traffic có còn được nhận không, có cần shed requests làm thay đổi session không, hoặc có thể buộc user login lại theo policy?

## 21. Replication ACK và RPO không phải một khái niệm

`SimpleTcpCluster.channelSendOptions` cho phép lựa chọn cách gửi:

| Option | Ý nghĩa khái quát |
|---|---|
| `asynchronous` (8, mặc định theo docs) | Queue và gửi riêng; có thể tạo điều kiện out-of-order hoặc mất update khi crash |
| `use_ack` (2) | Chờ ACK nhận message |
| `synchronized_ack` (4, cần use_ack) | ACK sau khi phía nhận xử lý message theo contract |
| `secure` (16) | **Không triển khai**, không phải TLS switch |

Cần cân đối độ trễ request, throughput và yêu cầu về mức mất session có thể chấp nhận. `use_ack`/`synchronized_ack` **không bảo đảm** một session update đã commit vào durable transaction store, cũng không cứu được một request đang thực thi khi JVM chết.

### 21.1. Những câu hỏi cần test

- Sau khi request sửa session trả 200, node B có bản mới chưa?
- Nếu A bị kill ngay sau response, B có thể đọc state gì?
- Nếu peer B không trả ACK, request từ A diễn ra thế nào?
- Nếu A/B mất kết nối 5 giây rồi hồi phục, state được xử lý thế nào?
- Khi có concurrent requests cùng session, có lost updates không?

Kết luận về RPO phải dựa trên thử nghiệm đúng Session Manager và send option đang triển khai.

## 22. Mối quan hệ với DeltaManager và BackupManager

Membership là đầu vào cho Session Manager nhưng chưa bảo đảm Session Manager được bật hoặc đã gửi thành công.

- `DeltaManager` thường replicate session state tới các members được biết; với nhiều nodes, chi phí serializing và network fan-out tăng.
- `BackupManager` phân bố primary/backup theo nhóm member; backup placement và membership churn rất quan trọng.
- `<distributable/>` trong webapp cho biết ứng dụng có khả năng chạy với distributed sessions, **không tự tạo cluster**.
- Các session attributes cần serializable và phiên bản class tương thích giữa nodes.
- Mutable session object thay đổi sâu mà không được `setAttribute` lại có thể không được delta replication phát hiện, tùy Manager và semantics.
- Session replication không đồng nghĩa lưu payment/order transaction trong durable database.

### 22.1. Khi member view sai, session continuity bị gì?

| Lỗi membership | Hệ quả có thể |
|---|---|
| B không hiện trong view của A | A không gửi updates tới B theo topology dự kiến |
| C bị nhận diện duplicate | Thông điệp có thể gửi trùng hoặc member state bất thường |
| Member A mất rồi xuất hiện liên tục | Replication/recovery quá tải hoặc không ổn định |
| Domain/uniqueId sai | Nhầm group hoặc không map đúng member |
| B nhận data nhưng không deserialize | Session state không được áp dụng dù link TCP thông |
| Sender queue đầy | Replication chậm/rớt theo policy, ảnh hưởng RPO |

Không dừng điều tra ở “TCP connected”; phải xác minh một session marker cập nhật tại A được đọc đúng trên B.

## 23. Security của session payload và Java serialization

Cluster có thể truyền serialized object graphs từ ứng dụng. Một object độc hại, không tương thích hoặc quá lớn có thể gây lỗi đọc/ghi, áp lực heap hoặc rủi ro an toàn dữ liệu.

Biện pháp:

- Chỉ kết nối **peer đáng tin**, không để Receiver nghe từ bất kỳ workload nào.
- Vá Tomcat/JDK và thư viện định dạng/serialization theo chính sách.
- Không giữ password, token, credential hoặc payload không cần thiết trong `HttpSession`.
- Giới hạn session size và frequency updates.
- Dùng DTO đơn giản/Serializable phù hợp với các versions đang rollout.
- Kiểm tra exceptions deserialize, missing classes và version mismatch trong logs.
- Không coi TLS là kiểm tra nội dung/semantics của serialized session.
- Với dữ liệu nghiệp vụ quan trọng, dùng database/store có transaction và idempotency rõ.

### 23.1. Tránh leak qua logs và packet capture

Heartbeat/replication logs hoặc packet capture có thể mang IP peers, session IDs, serialized state hay metadata khác. Chỉ capture trên lab/private network được phép, lưu file với ACL và retention ngắn. Không đăng raw captures lên ticket/chat công khai.

## 24. Giám sát và JMX cho cluster

`GroupChannel` và các components có thể expose JMX khi `jmxEnabled=true`, tùy phiên bản/cấu hình. Tên ObjectName có thể khác giữa nodes; không hardcode một đường JMX chưa kiểm chứng.

| Tín hiệu | Mục đích |
|---|---|
| Member count và expected peer IDs | Cluster có đủ nodes không? |
| Member joined/disappeared events | Flapping hoặc rollout |
| Receiver listen/bound ports | Đúng interface/port không? |
| Sender connect failures/timeouts | Lỗi egress/firewall/DNS |
| Replication messages sent/received | Có data flow không? |
| Async dispatch queue/overflow | Backpressure, risk of delayed updates |
| TLS handshake failures | Key mismatch, runtime không hỗ trợ, peer trái phép |
| Session replication/deserialization errors | State có áp dụng được không? |
| JVM CPU/GC/thread count | Bottleneck ảnh hưởng heartbeat |
| LB health/readiness | Có nhận HTTP request không? |
| Synthetic session failover | State continuity thực tế |

Tùy Tomcat release và exporter, không phải mọi metric trong bảng có sẵn tên cố định. Chỉ coi dashboard là hợp lệ khi đã đối chiếu MBeans/collector/đơn vị thực.

### 24.1. Gợi ý structured log event

~~~json
{
  "timestamp": "2026-11-28T14:00:00Z",
  "service": "shop-tomcat",
  "node": "tomcat-b",
  "event": "cluster_member_disappeared",
  "peer": "tomcat-a",
  "member_domain": "shop-prod",
  "reason_category": "heartbeat_timeout"
}
~~~

Không log `pskKey`, raw session cookie, serialized state hoặc auth headers. Event phải được correlate với JVM GC, network và load balancer logs cùng timestamp.

## 25. Điều tra khi “HTTP khỏe nhưng cluster không thấy nhau”

Bắt đầu từ ranh giới đơn giản:

1. Kiểm tra Tomcat logs về Channel startup/cluster errors.
2. Xác định `McastService` hay `StaticMembershipService` đang có hiệu lực.
3. Xác nhận Receiver thực sự bind đúng NIC/port.
4. Kiểm tra peer hostname/IP, domain, uniqueId và securePort.
5. Xác nhận firewall/NetworkPolicy ingress/egress **hai chiều**.
6. Với multicast, xác định network cho phép group và UDP port; tránh giả định Kubernetes hỗ trợ multicast.
7. Với TLS, kiểm tra OpenSSL-FFM/Tomcat Native hỗ trợ, PSK identity/key/protocol và handshake logs.
8. Kiểm tra các members có phiên bản và config tương thích.
9. Xem JMX member view và sender/receiver metrics.
10. Tạo session marker đã sanitize và kiểm tra replication thực tế.

### 25.1. Các lệnh read-only trong lab/Linux

~~~bash
# Xem các cổng TCP đang lắng nghe (cần quyền thích hợp).
ss -lntp

# Xem UDP sockets nếu dùng McastService.
ss -lunp

# Kiểm tra network route tới peer mà không thay cấu hình.
ip route get 10.10.20.12
~~~

Dùng công cụ/network diagnostics theo policy môi trường. `ss` cho thấy socket bind, không chứng minh peer có quyền hoặc TLS handshake/session replication thành công.

### 25.2. Khi nghi ACL

Kiểm tra từ đúng source node tới đúng destination secure port. Một connection probe thành công chỉ chứng minh TCP reachable, không chứng minh TLS PSK handshake. Không gửi raw cluster packet thủ công tới Receiver để “thử”; dùng Tomcat lab members và application-level session checks.

## 26. Bảng triệu chứng → nguyên nhân khả dĩ

| Triệu chứng | Nguyên nhân có thể | Kiểm tra |
|---|---|---|
| Không có member nào được phát hiện | Multicast không hỗ trợ, static list sai | Membership class, UDP/TCP reachability |
| Chỉ A thấy B, B không thấy A | Firewall/direction, peer config khác | ACL hai chiều, hostname/ports |
| Mỗi restart xuất hiện duplicate member | uniqueId/host/port mismatch, mixed discovery | Member definitions, version, logs |
| Member flapping | GC pause, packet loss, timeout quá thấp | GC/network/heartbeat distributions |
| TLS Channel startup fail | Thiếu OpenSSL/Tomcat Native, PSK/protocol sai | Native runtime, Channel config |
| TLS handshake fail liên tục | PSK identity/key mismatch, peer sai | Secret generation, ACL, release |
| Secure Channel hoạt động nhưng multicast log nhiều | Dynamic discovery plaintext/untrusted join attempts | Chuyển static, giới hạn multicast |
| HTTP readiness pass, failover mất session | Không replicate hoặc Session Manager lỗi | Replication test, manager, serialization |
| Session state khác giữa nodes | Updates chưa gửi, ordering/concurrency | Send options, app mutation semantics |
| Replication throughput thấp | Serialization, queue, receiver CPU/network | Message bytes, queue, JVM CPU |
| Update mấy giây mới tới peer | Async queue/backpressure | Queue metrics, load profile |
| Receiver port bị trôi | autoBind chọn port khác | boundPort, peer config |
| Node mới join rồi không có session | State transfer chưa xong, class incompatible | Manager logs, warm-up/readiness |
| Cluster sau upgrade không giao tiếp | Protocol/serialization/version mismatch | Release notes và migration plan |

## 27. Cảnh báo riêng cho thành viên trái phép

Trong TLS/static architecture, các dấu hiệu đáng nghi:

- Connection tới secure Receiver từ IP không thuộc peer allowlist.
- PSK handshake failures tăng bất thường.
- Member join với identity không thuộc inventory.
- Production thấy staging node/domain không mong muốn.
- Thay PSK hoặc peer list không có change record.
- Receiver plaintext port bị quét hoặc kết nối từ external source.

Hành động khởi đầu: giữ log đã redact, cô lập đường mạng không hợp lệ theo incident runbook, xác minh host/secret exposure và đánh giá session state bị ảnh hưởng. Không tự disable toàn bộ network trên production nếu hành động có thể gây outage nghiêm trọng mà chưa có quy trình/ủy quyền.

## 28. Bài lab: topology và mục tiêu

**Mục tiêu:** chứng minh một cụm Tomcat có thể khám phá/kiểm tra member, truyền session state qua đúng cổng, phản ứng với lỗi, và khi dùng TLS PSK thì từ chối peer thiếu key. Chỉ thực hiện trên lab/staging được phê duyệt.

~~~text
           Test client / Browser
                   |
               HTTPS LB
                   |
          +--------+--------+
          |                 |
      Tomcat A          Tomcat B
      10.10.20.11       10.10.20.12
      /shop             /shop
      secure 5443       secure 5443
          |                 |
          +-- Tribes TLS ---+
~~~

Chuẩn bị:

- Hai Tomcat 10.1 cùng patch level và JDK tương thích.
- Native/OpenSSL TLS support đúng yêu cầu nếu test secure Channel.
- WAR lab có `<distributable/>` và các session attributes Serializable.
- Một endpoint tạo/cập nhật marker giả trong session và endpoint đọc lại marker.
- Cấu hình mạng không public, firewall peer-only, fake user data.
- Snapshot config và cách rollback/stop test.
- Log/JMX cho membership, receiver, sender và session replication.
- Không dùng database/credential production hoặc public services của bên thứ ba.

### 28.1. Tiêu chí PASS

| Hành vi | Tiêu chí |
|---|---|
| Membership | A thấy B và B thấy A trong cửa sổ quan sát |
| Address | Peers dùng đúng IP/port của receiver đã bind |
| Replication | Marker cập nhật tại A có thể được đọc tại B |
| Member remove | Mất B được ghi nhận, không làm A crash |
| Member rejoin | B trở lại được phát hiện, state recovery theo Manager |
| TLS PSK | Secure mode hoạt động với key đúng, key sai bị từ chối |
| Isolation | Node không nằm trong allowlist không có đường vào cluster ports |
| LB | Chuyển request theo health policy; không nhầm membership với HTTP readiness |
| Safety | Không lộ secret/session ID trong logs/captures |

### 28.2. Lưu ý tính lặp lại

Ghi Tomcat/JDK version, native library, network namespace, cluster XML effective config, PSK generation ID (không phải key), version WAR, session manager, timeout và thời điểm test.

## 29. Lab 1: discovery trên mạng lab tin cậy

Để hiểu cơ chế cơ bản trước TLS:

1. Bật `SimpleTcpCluster` trên A và B với một Manager hỗ trợ replication.
2. Cho `McastService` hoạt động trên một mạng lab hỗ trợ multicast, hoặc chọn `StaticMembershipService` nếu không có multicast.
3. Với McastService, đặt cùng `address/port/domain` trên hai nodes, bind đúng NIC.
4. Với StaticMembershipService, tạo peer lists, unique IDs và receiver ports chính xác cho A/B.
5. Khởi động A, rồi B; ghi thời điểm member join và member count.
6. Tạo session marker an toàn trên A.
7. Đọc marker trên B thông qua đường test trực tiếp có kiểm soát hoặc bằng điều phối LB.
8. Dừng B; xem memberDisappeared và khả năng A tiếp tục phục vụ.
9. Khởi động B; xem memberAdded và state transfer/recovery.
10. Không kết luận bảo mật tốt chỉ vì session replication hoạt động.

Đừng thử multicast discovery trên public subnet. Khi chọn static service, kiểm tra `channelStartOptions=15`.

### 29.1. Cách xác minh session state

Dùng marker ngẫu nhiên chỉ trong lab, không dùng raw `JSESSIONID` làm giá trị log. Một request mới tới B với cookie phiên từ A có thể cần LB routing override trong lab; endpoint phải giới hạn quyền truy cập và chỉ đọc attribute đơn giản.

### 29.2. Kết quả cần ghi

~~~text
Start A -> member count:
Start B -> A sees B after:
A -> B marker visible after:
Stop B -> memberDisappeared after:
Restart B -> memberAdded after:
Observed receiver bound ports:
Any replication / serialization errors:
~~~

## 30. Lab 2: bật TLS PSK và thử trường hợp sai key

Chỉ chạy khi runtime **thực sự** có OpenSSL-FFM (Java 22+ và OpenSSL) hoặc Tomcat Native phiên bản được hỗ trợ. Cùng static peer list và securePort trên mỗi node.

1. Provision PSK mới từ secret store của lab, không in key ra logs.
2. Cấu hình `Channel.secure=true` và cùng `pskIdentity/pskKey`.
3. Cấu hình `Receiver.securePort` và `Member.securePort` khớp.
4. Giới hạn ACL nguồn/đích chỉ A↔B.
5. Khởi động và kiểm tra Channel startup, membership, session marker replication.
6. Kiểm tra secure transport thực tế qua Tomcat logs/runtime, kết nối peer và test có/không có PSK; không coi việc “TCP port open” là chứng minh TLS.
7. Trong lab cô lập, thay key trên B thành **một key khác** và restart B.
8. Kỳ vọng B không thể thiết lập session cluster TLS phù hợp; phải có lỗi dễ quan sát, không tự fallback plaintext.
9. Khôi phục key đúng và kiểm tra membership/state continuity lại.
10. Giữ dấu vết test đã redact, dọn key lab và cấu hình tạm.

### 30.1. Không dùng generic TLS client mà thiếu PSK

Một phép thử `openssl s_client -connect` không cấu hình đúng PSK/protocol có thể fail dù Tomcat secure Channel hoạt động; điều đó không chứng minh hệ thống hỏng. Ưu tiên member-to-member tests và diagnostic đúng protocol hỗ trợ.

### 30.2. Kiểm tra discovery control plane

Nếu cố dùng TLS + McastService, hãy nhớ các multicast heartbeat **vẫn truyền plaintext**. Trong lab có thể quan sát loại traffic, nhưng không ghi/đăng raw packet capture chứa dữ liệu ứng dụng. Production nên ưu tiên static membership và network isolation theo tài liệu.

### 30.3. Thử key rotation

Giả sử A dùng PSK thế hệ 1, B dùng thế hệ 2: hai members có thể không kết nối được. Hãy ghi rõ downtime/availability risk trong runbook thay khóa. Không tùy tiện rolling key trên một cụm dùng shared PSK nếu không có cơ chế tương thích được tài liệu hỗ trợ.

## 31. Lab 3: mô phỏng packet loss và network partition

Chỉ trên lab với quyền thay đổi network; không cắt mạng production hay mạng chung.

Các kịch bản:

| Fault injection | Quan sát |
|---|---|
| Chặn UDP multicast giữa A/B | McastService mất heartbeat, TCP checks có thể giúp phân biệt |
| Chặn TCP securePort một chiều | Sender failures, replication mất một chiều |
| Chặn TCP securePort cả hai chiều | Members không truyền state |
| Làm chậm mạng/GC pause nhân tạo ở lab | False positives/flapping và queue |
| Restart Receiver bằng port khác | Static member config không còn khớp |
| Thay uniqueId hoặc domain | Membership view mismatch |
| Stop peer đột ngột | Detection và recovery timeline |
| Làm receiver backlog | Queue/CPU latency và session update lag |

Đo:

- Member view trước/sau.
- Thời gian detection và rejoin.
- Error rate của session replication.
- Queued/failed messages.
- End-to-end marker/RPO behavior.
- HTTP readiness và LB routing, độc lập với member view.
- CPU, GC, network drops và Tomcat logs.

### 31.1. Không suy RTO từ heartbeat frequency

RTO phải đo từ thời điểm node không phục vụ được tới khi client nhận response thành công; gồm LB detection, routing, session rehydration và client retries. `frequency=500` không có nghĩa RTO 500 ms.

## 32. Runbook chẩn đoán production

### Trước khi thay cấu hình

1. Xác định cluster version và Session Manager thật đang chạy.
2. Lấy cấu hình peer/domain/unique IDs/ports đã được phê duyệt, không chép secret.
3. Ghi topology và expected peer count.
4. Kiểm tra network ACL giữa peers và native TLS availability.
5. Có baseline member/replication metrics, LB readiness và session continuity.
6. Chuẩn bị change window/rollback, không sửa hàng loạt node khi chưa kiểm thử.

### Khi member biến mất

1. Kiểm tra Host/JVM còn sống và HTTP readiness riêng.
2. Kiểm tra log memberDisappeared/failure detect có timestamp.
3. Xác nhận Receiver bind, static peer host/securePort/uniqueId.
4. Kiểm tra network/firewall/DNS/cgroup GC pause.
5. Với TLS, kiểm tra error category handshake, PSK generation và runtime support.
6. Xem replication queue/errors và session data freshness.
7. Phân biệt “mất membership” với “node mất HTTP availability”.
8. Đánh giá user impact, login failures, session loss và RTO/RPO.
9. Không bật debug toàn bộ cluster hoặc packet capture raw chứa session data khi chưa có approval.

### Khi khôi phục

1. Khôi phục đường mạng/secret/config tương thích.
2. Xác minh member view hai chiều.
3. Chạy synthetic session state check trên node mới.
4. Kiểm tra không còn duplicate member hoặc queue tăng liên tục.
5. Bật traffic LB từng bước nếu health và capacity đạt.
6. Theo dõi session failures, p99 và replication lag.
7. Ghi root cause, change record, điều kiện cảnh báo và bài test regression.

## 33. Hiệu năng: membership không miễn phí

Kênh cluster tạo thêm CPU, network, socket, thread và heap allocations. Khi Session Manager gửi nhiều updates, một thay đổi có thể bị chi phối bởi serialization, number of peers, replication strategy hoặc sender queue.

### 33.1. Tính nhanh bandwidth minh họa

Giả sử:

~~~text
600 session updates/giây trong cluster
Serialized payload trung bình: 12 KiB/update
Truyền tới 2 peers trong mô hình fan-out

Outbound raw bytes/s ~ 600 x 12 KiB x 2
                     = 14,400 KiB/s
                     ~ 14.1 MiB/s

Chưa tính protocol overhead, retransmits,
TLS, membership traffic, GC và các peak bursts.
~~~

Đây chỉ là ví dụ. `BackupManager`, `DeltaManager`, `channelSendOptions`, compression/fragmentation và topology có thể làm tổng traffic rất khác.

### 33.2. Điểm nghẽn cần xem

- Session attributes quá lớn hoặc cập nhật liên tục.
- Serialization/deserialization CPU cao.
- Receiver thread pool đầy.
- Sender pool/MessageDispatchInterceptor queue tăng.
- TCP packet loss/retransmission hoặc TLS overhead.
- Node A chậm nhưng vẫn nằm trong membership.
- Mạng replication dùng chung với traffic database, backup, hoặc logging.
- GC pause khiến heartbeat bị trễ và member flapping.

Đừng tăng `maxThreads` của HTTP Connector để sửa cluster receiver saturation. Hai thread pools khác nhau và yêu cầu tuning khác nhau.

## 34. Anti-patterns khi triển khai cụm

| Anti-pattern | Hậu quả | Thay bằng |
|---|---|---|
| Dùng multicast trên network không tin cậy | Member spoofing/traffic không được bảo vệ | Static + TLS hoặc mạng riêng tin cậy |
| Coi domain là password | Member trái phép vẫn có thể tiếp cận | ACL + peer identity/PSK |
| Expose Receiver port công khai | Tăng bề mặt tấn công | Bind private interface và firewall |
| Bật `channelSendOptions="secure"` để “mã hóa” | Flag chưa triển khai, false sense of security | `Channel.secure=true` + TLS PSK requirements |
| Copy EncryptInterceptor legacy | Deprecation và migration risk | Channel TLS hiện đại |
| Copy cùng uniqueId lên tất cả nodes | Member view sai | Unique ID cho từng node |
| Dùng static list với ephemeral IP không cập nhật | Peers stale, replication mất | Peer list controller/stable endpoint |
| Chỉ kiểm tra LB health | Replication có thể hỏng âm thầm | Channel/JMX + synthetic state test |
| Bỏ qua key rotation | Một secret bị lộ ảnh hưởng toàn cluster | Secret lifecycle/change plan |
| Đặt timeout cực ngắn | Member flapping/false positives | Tuning dựa trên GC/network metrics |
| Coi ACK là durable commit | Sai RPO/consistency expectation | Test state recovery, durable DB cho business state |
| Log session ID/PSK/capture raw | Lộ dữ liệu khách hàng | Redact/allowlist và hạn chế quyền |

## 35. Checklist trước production

### Topology và membership

- [ ] Đã xác định McastService, StaticMembershipService hay StaticMembershipInterceptor đang dùng.
- [ ] Mỗi member có host/port/domain/unique ID chính xác; unique ID duy nhất.
- [ ] Static service sử dụng `channelStartOptions=15`.
- [ ] Node có nhiều NIC bind đúng private replication interface.
- [ ] Peer list được quản lý cùng deployment lifecycle, tránh stale addresses.
- [ ] Nếu multicast: network cho phép UDP group và multicast không băng qua trust boundary.
- [ ] Nếu static: kiểm tra network reachability TCP **hai chiều**.
- [ ] Có giám sát member count, join/leave, flapping và actual bound ports.

### Bảo vệ kênh

- [ ] Cluster ports không được public hoặc mở cho unrelated workloads.
- [ ] Network ACL/NetworkPolicy/security groups được review và test.
- [ ] Nếu dùng TLS: runtime có OpenSSL-FFM hoặc Tomcat Native tương thích.
- [ ] `Channel secure=true`, `pskIdentity`/`pskKey` cùng thế hệ giữa các peers.
- [ ] `Receiver.securePort` và `Member.securePort` khớp.
- [ ] Secret được bảo vệ, không lưu plaintext trong repo/log/ticket.
- [ ] Có negative test sai key và block unauthorized peer.
- [ ] Không dùng `EncryptInterceptor` deprecated làm giải pháp mới.
- [ ] Không dùng channelSendOptions secure flag như TLS.
- [ ] Có kế hoạch rotate PSK và nâng cấp protocol/JDK/native libraries.

### Session và availability

- [ ] App triển khai phiên bản tương thích, Session Manager hoạt động.
- [ ] Session attributes có khả năng serialize/deserialize.
- [ ] Biết thời điểm replicate và RPO có thể xảy ra.
- [ ] Không lưu transaction quan trọng duy nhất trong HttpSession.
- [ ] Readiness/LB health độc lập với membership/replication health.
- [ ] Có synthetic session continuity test sau member changes.
- [ ] N-1 capacity và failover đã được test cùng workload.
- [ ] Có cách xử lý network partition, member flapping và recovery.
- [ ] Có runbook/canary/rollback, người chịu trách nhiệm và alert.

## 36. Case study: HTTP vẫn khỏe nhưng session failover thất bại

**Bối cảnh:** Một cụm hai Tomcat chạy `/shop`, sticky JSESSIONID route, Session Manager cấu hình replication. Sau thay đổi network policy, người dùng bình thường vẫn truy cập node A. Khi A bị restart đột ngột, người dùng được chuyển sang B nhưng mất cart/session.

### 36.1. Giả thuyết ban đầu

Đội vận hành ban đầu nghi load balancer route sai vì HTTP readiness vẫn xanh. Tuy nhiên nhìn log thấy:

~~~text
A readiness: 200
B readiness: 200
Cluster A -> B: connection timeout to securePort
A membership: B missing / inconsistent view
A session update: no successful transfer confirmation
~~~

Các dòng trên là **log mô phỏng**, không phải trích từ Tomcat thật. Việc đọc lỗi cụ thể cần dựa trên logger/version thực tế.

### 36.2. Phân tích

1. HTTP Connector trên A/B khỏe, chứng minh app phục vụ được request tại mỗi node.
2. Network policy cho ingress↔Tomcat nhưng quên **A↔B secure Receiver TCP**.
3. Cluster membership/data messages không đi qua được, state chỉ còn tại A.
4. Khi A chết, LB chuyển HTTP sang B đúng logic.
5. B thiếu session mới nên không thể duy trì cart/auth theo kỳ vọng.

### 36.3. Sửa và nghiệm thu

- Bổ sung rule A↔B đúng ports và scopes sau review.
- Xác minh TLS handshake, membership view và session replication.
- Chạy một synthetic marker test rồi kill A trong lab/staging.
- Quan sát B đọc lại marker và authentication state.
- Đo thời gian failover, errors, p99 và RPO window.
- Bổ sung alert khi replication healthy giảm trong khi HTTP readiness vẫn OK.

**Bài học:** LB, membership, secure transport và session continuity là bốn phép đo riêng. Một lớp hoạt động không chứng minh tất cả các lớp còn lại đúng.

## 37. Kết quả cần đạt sau bài học

Người học cần có thể:

1. Mô tả kiến trúc `SimpleTcpCluster`, `GroupChannel`, Membership, Sender/Receiver và interceptor chain.
2. Phân biệt multicast UDP discovery với static TCP membership.
3. Giải thích `frequency`, `dropTime`, `expirationTime` và `TcpFailureDetector`.
4. Tạo peer list tĩnh với đúng host, ports, domain và unique IDs.
5. Phân biệt `StaticMembershipService` với `StaticMembershipInterceptor`.
6. Giải thích vì sao `domain`, multicast address và private IP không phải authentication.
7. Nêu điều kiện TLS PSK của Tomcat 10.1.62: native/OpenSSL support, Channel secure, PSK và securePort.
8. Tránh cấu hình sai `channelSendOptions=secure` và `EncryptInterceptor` deprecated.
9. Thiết kế network ACL, secret lifecycle và key rotation plan.
10. Phân biệt LB readiness, cluster membership, replication transport và session availability.
11. Chẩn đoán member flapping, receiver port mismatch, key mismatch và network partitions.
12. Đo chi phí replication, rủi ro RPO và failover N-1.
13. Chạy lab có test thuận/nghịch để xác minh secure channel và member state.
14. Viết runbook, checklist và phương án rollback cho thay đổi cluster.

**Kết luận:** Một Tomcat cluster đáng tin cậy cần **membership chính xác**, **kênh truyền đã được bảo vệ**, **session state thật sự được đồng bộ** và **một quy trình phát hiện/khôi phục có thể đo**. Nếu chỉ thấy các nodes trả HTTP 200 hoặc cùng multicast group, chưa có bằng chứng đủ về bảo mật hoặc high availability.

## Tài liệu tham khảo

- [Apache Tomcat 10.1 — Cluster Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/cluster.html): bảo mật cluster, TLS PSK prerequisites, send options và Channel startup.
- [Apache Tomcat 10.1 — Cluster Membership](https://tomcat.apache.org/tomcat-10.1-doc/config/cluster-membership.html): McastService, StaticMembershipService, member attributes và heartbeat timeouts.
- [Apache Tomcat 10.1 — Cluster Channel](https://tomcat.apache.org/tomcat-10.1-doc/config/cluster-channel.html): GroupChannel secure, pskKey/pskIdentity, TLS provider, Sender/Receiver.
- [Apache Tomcat 10.1 — Cluster Receiver](https://tomcat.apache.org/tomcat-10.1-doc/config/cluster-receiver.html): Receiver address, port, autoBind, securePort, worker threads.
- [Apache Tomcat 10.1 — Cluster Sender](https://tomcat.apache.org/tomcat-10.1-doc/config/cluster-sender.html): transport, connection pools, send timeout.
- [Apache Tomcat 10.1 — Cluster Interceptor](https://tomcat.apache.org/tomcat-10.1-doc/config/cluster-interceptor.html): interceptor ordering, StaticMembershipInterceptor, failure detector và EncryptInterceptor.
- [Apache Tomcat 10.1 — Clustering How-To](https://tomcat.apache.org/tomcat-10.1-doc/cluster-howto.html): thiết lập và kiểm chứng session replication.
- [Apache Tomcat 10.1 — Security Considerations](https://tomcat.apache.org/tomcat-10.1-doc/security-howto.html): trusted networks, TLS, deprecated EncryptInterceptor.
- [Apache Tomcat 10.1 — Migration Guide](https://tomcat.apache.org/migration-10.1.html): các thay đổi tương thích, lưu ý EncryptInterceptor từ 10.1.56.
- [Apache Tomcat 10.1 — Changelog](https://tomcat.apache.org/tomcat-10.1-doc/changelog.html): các sửa đổi member identity, receiver bound ports và cluster behavior theo release.
- [Jakarta Servlet 6.0 Specification](https://jakarta.ee/specifications/servlet/6.0/): HttpSession, lifecycle và distributed servlet applications.

