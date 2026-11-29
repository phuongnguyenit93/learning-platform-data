# Chi phí mạng, bộ nhớ và tính nhất quán của session

Một ứng dụng web Java chạy trên hai Apache Tomcat có thể phục vụ hàng nghìn request mỗi giây và vẫn mất giỏ hàng hoặc trạng thái đăng nhập khi một node ngừng hoạt động. Bật session replication giúp các node có cơ hội tiếp quản HttpSession, nhưng **replication không miễn phí và không đồng nghĩa hệ thống có strong consistency**. Mỗi thay đổi session có thể phải được phát hiện, serialize, chuyển qua mạng, deserialize và lưu trong bộ nhớ node khác. Việc tăng số node có thể làm traffic replication, chi phí CPU/GC và thời gian phục hồi sau sự cố tăng theo những quy luật khác nhau.

Vì vậy, thiết kế session availability cần cân bằng **ba trục**: chi phí mạng, chi phí bộ nhớ và tính nhất quán khi request được điều hướng hoặc failover. Ví dụ một session chỉ chứa user ID vài chục byte khác rất xa session chứa hàng megabyte ảnh, giỏ hàng, ORM entities hoặc đối tượng không serializable. Cũng không thể xem mọi callback session đã chạy là bằng chứng trạng thái mới nhất đã tới backup: chế độ truyền bất đồng bộ, lỗi kết nối, hai request đồng thời và trình tự invalidate/expire đều có thể tạo một khoảng không nhất quán.

Bài thuộc chương **Cụm và tính sẵn sàng** của module **RUNTIME_SERVLET_CONTAINER_TOMCAT**, phục vụ lộ trình học kiến trúc/vận hành Tomcat như servlet container cho ứng dụng Java: Connector, vòng đời Servlet, classloader, WAR, session, JNDI, TLS, logging, giám sát, hiệu năng và sự cố production. Bài tập trung vào session replication của Tomcat 10.1 (SimpleTcpCluster, DeltaManager, BackupManager, Tribes), giải thích cách định lượng chi phí, nhận diện consistency windows và chọn kiến trúc phù hợp với yêu cầu RPO/RTO. Cú pháp và thuộc tính cụ thể cần đối chiếu tài liệu của đúng phiên bản Tomcat khi triển khai.

## 1. Mục tiêu học tập và các giả định

Sau khi học, người đọc có thể:

- Phân biệt sticky routing, Tomcat session replication, session persistence, external session store và stateless authentication.
- Ước lượng tương đối network fan-out, memory multiplier và thời gian state transfer bằng mô hình có biến số rõ ràng.
- Giải thích request-boundary replication, dirty attributes, serialization, channel send options và sự khác nhau giữa truyền async/sync.
- Phân tích stale state, concurrent updates, lost updates, invalidate/logout races và failover windows.
- Thiết kế HttpSession nhỏ, serializable, không chứa các đối tượng không nên nhân bản; kiểm chứng tương thích phiên bản WAR.
- Chọn cảnh báo, load test, crash test, rolling deployment và phương án giảm thiểu phù hợp mục tiêu business.

### 1.1. Sơ đồ hệ thống mẫu

~~~mermaid
flowchart TB
    U[Browser / API Client] --> L[Load balancer]
    L --> A[Tomcat A /inventory]
    L --> B[Tomcat B /inventory]
    L --> C[Tomcat C /inventory]
    A <-->|Tribes cluster channel| B
    B <-->|Tribes cluster channel| C
    A <-->|Tribes cluster channel| C
    A --> DB[(Shared business database)]
    B --> DB
    C --> DB
~~~

Mũi tên giữa các node tượng trưng kênh truyền của clustering chứ không ngụ ý mọi message đều đi theo mọi mũi tên với cùng cơ chế. Với DeltaManager, thay đổi session đủ điều kiện có thể được phân phối tới tất cả thành viên; với BackupManager, mỗi session thường chỉ có một backup được chọn. Database nghiệp vụ là hệ thống khác với session replication channel, không tự trở thành transaction coordinator cho HttpSession.

### 1.2. Các thuật ngữ quan trọng

| Khái niệm | Cách hiểu trong bài |
|---|---|
| HttpSession | Trạng thái trên server gắn với phiên của client theo Jakarta Servlet |
| Session ID | Opaque identifier do container quản lý; thường được truyền bằng cookie JSESSIONID |
| Primary/owner | Node đang xử lý hoặc sở hữu trạng thái chính theo manager/routing cụ thể |
| Replica/backup | Bản trạng thái phiên tại node khác phục vụ failover |
| Sticky session/affinity | LB cố chuyển các request cùng phiên đến cùng backend |
| Delta | Phần thay đổi được manager nhận diện để sao chép, thay vì luôn gửi cả snapshot |
| Serialization | Biểu diễn object graph thành bytes để chuyển/lưu; không phải mã hóa bảo mật |
| Replication lag | Khoảng trễ giữa trạng thái mới tại node xử lý và trạng thái đã sử dụng được ở replica |
| RPO | Mức mất trạng thái chấp nhận được sau sự cố |
| RTO | Thời gian khôi phục chức năng chấp nhận được |
| Consistency | Quy tắc về việc request sau thấy phiên bản trạng thái nào, kể cả khi failover |

Với session, RPO có thể được diễn đạt thành “mất tối đa một bước cập nhật giỏ hàng” hoặc “không được mất trạng thái xác thực sau khi logout”, không chỉ bằng số giây. Hai quy tắc có độ nghiêm trọng khác nhau và có thể yêu cầu kiến trúc khác nhau.

## 2. Vòng đời một session có replication

Một luồng phổ biến khi client đã có session:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant L as Load balancer
    participant A as Tomcat A
    participant B as Tomcat B
    C->>L: GET /inventory/cart + JSESSIONID
    L->>A: Route theo affinity
    A->>A: Đọc/sửa HttpSession
    A->>B: Gửi delta hoặc snapshot theo Manager
    Note over A,B: Thời điểm hoàn tất phụ thuộc chế độ truyền
    A-->>L: HTTP response
    L-->>C: Response
    Note over A,B: Khi A chết, B có thể tiếp quản nếu bản sao đủ mới
~~~

Sơ đồ là mô hình khái quát, không cố định thứ tự gửi replication và hoàn tất HTTP response cho mọi send mode. Với cấu hình truyền đồng bộ, việc đợi xác nhận từ phía channel có thể kéo dài response; với async, application response có thể đến client trước khi replica nhận/apply trạng thái. Tomcat thường dùng ReplicationValve để kiểm tra thay đổi ở ranh giới kết thúc xử lý request và kích hoạt replication khi cần.

### 2.1. Session mới được tạo

Một Servlet gọi request.getSession(true), container tạo session và ID. Để session này sẵn sàng trên node khác, manager phải có cơ chế sao chép/truyền state phù hợp. Nếu primary crash ngay trước khi trạng thái được gửi hoặc bên nhận áp dụng, backup có thể chưa biết session vừa tạo.

Không dựa vào việc client đã nhận cookie JSESSIONID như bằng chứng backup đã ghi xong. Cookie chứng minh client có identifier do server phát; mức độ bảo đảm của bản sao nằm ở cluster manager, channel, timing và tình trạng network.

### 2.2. Session được thay đổi

Ứng dụng gọi session.setAttribute, removeAttribute hoặc invalidate. Tomcat cluster manager có thể ghi nhận thay đổi và xử lý delta hoặc sự kiện tương ứng. Việc thay đổi **nội bộ object** mà không gọi setAttribute không phải lúc nào cũng được nhận diện là delta, tùy manager/config; đây là nguồn lỗi kinh điển cần kiểm thử bằng failover.

### 2.3. Session hết hạn

Session timeout/expiration chịu sự quản lý của session manager và lifecycle. Thông báo expire/invalidate có thể được đồng bộ qua cluster theo loại manager và options; không suy rằng mọi node nhận timeout event đồng thời trong cùng một mili-giây. Nếu nghiệp vụ cần cưỡng chế thu hồi quyền ngay, phải có cơ chế xác thực/thu hồi độc lập với việc replica nhận event.

### 2.4. Session được kích hoạt sau failover

LB ngừng gửi request tới Tomcat A, chuyển tới B hoặc C. Nếu node mới có bản session tương thích và đủ mới, client có thể tiếp tục mà ít gián đoạn. Nếu chưa có bản sao, object không serializable, replication bị lỗi hoặc thay đổi cuối chưa được truyền, phiên có thể bị mất hoặc lùi về trạng thái trước đó.

Do đó, **node healthy không bảo đảm session state healthy**. Readiness của HTTP Connector và health của replication channel là hai tín hiệu cần quan sát riêng.

## 3. Các cách giữ session qua nhiều node

| Mô hình | Dữ liệu ở đâu | Network mỗi request | Khả năng failover | Điểm đánh đổi |
|---|---|---|---|---|
| In-memory local + sticky | Chỉ tại node sở hữu | Không có replication state | Mất local state khi node chết nếu không persistence | Đơn giản, rẻ nhưng dễ mất session |
| DeltaManager | Copy tới các node trong cluster | Có fan-out khi session thay đổi | Replica có thể tiếp quản | Network và memory tăng theo số node |
| BackupManager | Primary + một backup | Truyền tới backup khi đổi state | Thường chịu được lỗi một bản node nếu replica còn tốt | Backup placement, failover window, recovery |
| PersistentManager + Store | Memory và backing store theo cấu hình | I/O tới store theo policy | Phụ thuộc shared storage và cách load | Store latency, consistency và persistence semantics |
| External session store | Redis/DB/session service do ứng dụng/framework dùng | Remote read/write tùy cache/policy | Có thể tách state khỏi app node | Thêm dependency, TTL, atomicity, store HA |
| Stateless/token | Không cần server session cho phần phù hợp | Token theo request; xác minh/chỗ lưu revocation nếu có | Dễ scale stateless node | Revocation, token size, bảo mật, thiết kế nghiệp vụ |

Không coi các phương án là tương đương về consistency. Ví dụ external Redis có thể hỗ trợ atomic operations, nhưng cách framework lưu toàn bộ session vẫn có nguy cơ lost update. Còn DeltaManager và BackupManager giải quyết **khả năng di chuyển state của HttpSession**, không thay thế giao dịch ACID của database.

### 3.1. DeltaManager: all-to-all

DeltaManager của Tomcat sao chép các session deltas tới những thành viên cluster. Theo hướng dẫn Tomcat 10.1, cách all-to-all phù hợp hơn với cluster nhỏ; khi số node lớn, chi phí gửi và số bản sao tăng rõ. Một số cấu hình DeltaManager có các yêu cầu đồng nhất deployment vì node nhận có thể cần deserialize những classes của web application.

Ví dụ 4 nodes, một session do A sở hữu được cập nhật:

~~~text
             A (primary)
           / | \
          v  v  v
          B  C  D  (replicas)
~~~

Nếu ứng dụng có 10.000 sessions sống, một mô hình all-to-all có thể giữ nhiều bản tương ứng trên nhiều nodes. Nhưng số byte thực phụ thuộc object graph, compression/serialization, delta, expiration, GC overhead và số session thực sự tồn tại trên từng manager; không tính mỗi session đúng bằng độ dài serialized bytes.

### 3.2. BackupManager: một backup được chọn

BackupManager lưu primary và một bản sao backup cho từng session theo chiến lược primary-secondary. Ví dụ:

~~~text
Session S1: primary A --> backup B
Session S2: primary B --> backup C
Session S3: primary C --> backup A
~~~

Với cùng tập sessions, số bản sao hữu hiệu thường gần hai cho mỗi session thay vì N như DeltaManager, **nhưng** overhead thực tế còn gồm replicated map, member metadata, ownership movement, invalidation và state transfer. Vì backup chỉ có một, mất primary và đúng backup gần nhau có thể làm mất state.

### 3.3. PersistentManager và backing Store

Tomcat còn có PersistentManager dùng Store như FileStore hoặc JDBCStore, tùy thiết kế có thể swap/backup state xuống storage. Đây là mô hình persistence chứ không phải cùng semantics với in-memory all-to-all replication. Tính bền vững/failover phụ thuộc cách viết/đọc store, thời gian sao lưu, transaction của store, lock và mức sẵn sàng của storage.

Không mặc định cấu hình file store nằm trên ổ cục bộ của node A sẽ giúp node B đọc được sau khi A hỏng. Một shared file system hoặc database store phải được thiết kế riêng, kiểm soát concurrent access, security và availability.

### 3.4. Không có session cũng là một phương án

Với REST API có thể dùng stateless access token và backend transactional state, việc đưa toàn bộ object nghiệp vụ vào HttpSession rồi replicate có thể làm complexity tăng vô ích. Nếu ứng dụng cần server-side session cho login, cart hoặc workflow, tối ưu phiên nhỏ hoặc đưa phần dữ liệu nặng sang database/external cache; không cần ép mọi use case vào một mô hình.

## 4. Mô hình chi phí — đặt biến trước khi tính

Để so sánh có kỷ luật, định nghĩa:

| Ký hiệu | Ý nghĩa |
|---|---|
| N | Số Tomcat nodes thuộc cùng một cluster/session domain |
| S | Số session còn sống có state phải được giữ |
| H | Kích thước object graph trung bình của một session trong Java heap trên một node, bytes |
| D | Kích thước payload serialized của một lần thay đổi session, bytes |
| f | Số lần cập nhật session cần replicate mỗi giây trên toàn cluster |
| k | Số đích nhận replication mỗi lần cập nhật; với DeltaManager điển hình k=N-1 |
| a | Tỷ lệ bytes overhead do headers/protocol/batching/metadata so với payload, không âm |
| r | Số bản sao in-memory hữu hiệu của một session trong cluster |
| L | Latency truyền/serialization/ACK liên quan replica |
| F | Tần suất failover/rebalance/transfer state trong thời gian đo |

Các ký hiệu dùng cho **ước lượng sơ bộ**. H và D khác nhau vì Java object graph có headers/references/alignment còn serialized form có kiểu dữ liệu, field encoding, metadata và có thể compression. D không luôn bằng “delta nhỏ nhất”: ứng dụng và manager có thể serialize một object attribute lớn mỗi lần setAttribute, hoặc gửi snapshot trong một số quy trình.

### 4.1. Mô hình traffic replication đơn giản

Giả sử mỗi lần cập nhật tạo một payload D gửi đến k destinations, bỏ qua retries/control messages:

~~~text
Bytes/sec gửi đi xấp xỉ:  f × k × D × (1 + a)

Với DeltaManager all-to-all: k ≈ N - 1
Với BackupManager one-backup: k ≈ 1
~~~

Đây là **mô hình logical send volume**, không phải số đo network wire bytes chính xác. Nó chưa tính TCP/TLS, retransmission, batching, membership heartbeat, session creation/invalidation, concurrent updates, state transfer khi node gia nhập và nhiều yếu tố implementation.

### 4.2. Mô hình memory replication

Nếu mỗi session có H bytes live heap trên mỗi bản và tồn tại r bản:

~~~text
Cluster session heap footprint (xấp xỉ): S × H × r

DeltaManager: r có thể gần N với all-to-all homogeneous cluster
BackupManager: r thường gần 2 cho primary + backup
~~~

Không dùng công thức này tính chính xác -Xmx: còn session manager maps, serialized buffers, Netty/Tribes transport buffers, thread stacks, application caches, JVM metadata, replication queues và allocation spikes. Khi object graphs được nén/không hoàn toàn replicated hoặc có classloader/backup khác, r thực tế thay đổi.

### 4.3. Ví dụ số học minh họa

Giả sử N=4, S=20.000, mỗi session trung bình H=8 KiB trong heap, một mutation serialized D=2 KiB, f=300 updates/s và tạm bỏ protocol overhead:

| Phương án | Bản sao r | Session heap cluster gần đúng | Logical payload send rate |
|---|---:|---:|---:|
| DeltaManager | 4 | 20.000 × 8 KiB × 4 ≈ 625 MiB | 300 × 3 × 2 KiB ≈ 1,76 MiB/s |
| BackupManager | 2 | 20.000 × 8 KiB × 2 ≈ 312,5 MiB | 300 × 1 × 2 KiB ≈ 0,59 MiB/s |

Các kết quả chỉ là **mô hình có điều kiện**; không khẳng định network traffic đo thực tế chính xác bằng bảng. Với DeltaManager, có thể có state transfer lớn khi thành viên mới tham gia; với BackupManager, ownership/recovery và backup selection cũng gây traffic. Nếu H tăng từ 8 KiB lên 100 KiB hoặc update rate f tăng gấp 10, capacity có thể đổi mạnh.

### 4.4. Những giả định cần xác minh

1. S đo bằng số sessions có thực và đúng phạm vi webapp/cluster, không chỉ số user online.
2. H đo bằng live heap/retained size phân bổ cho session objects, không dùng serialized byte size thay.
3. D đo theo replication messages (payload bytes thực), không suy chỉ từ Java object count.
4. f tính mutation events cần replicate, không đồng nhất với tổng HTTP RPS.
5. k và r đúng manager, topology và distribution policies.
6. Overhead a và retransmissions được đo dưới tải, không lấy số từ blog chung.

Khi lượng session update rất nhỏ nhưng login/logout nhiều, control messages/session creation có thể chiếm tỷ lệ đáng kể. Khi một node join lại, state transfer burst có thể lớn hơn traffic delta bình thường nhiều lần.

## 5. Chi phí mạng: không chỉ là kích thước session

### 5.1. Một mutation thực sự gây những thao tác nào?

Khi session cần đồng bộ, hệ thống có thể phải:

1. Nhận biết session hoặc attribute đã thay đổi ở request boundary.
2. Serialize dữ liệu cần truyền; có thể tạo byte arrays tạm trong heap.
3. Đưa message vào channel/transport buffer và gửi TCP tới replica.
4. Nhận ACK tùy send option; xử lý errors/retries hoặc membership events.
5. Deserialize ở replica, cập nhật session map và gọi callbacks tương ứng khi bật.
6. Duy trì state, expiry và metadata cho các bản sao.

Ngoài bytes trên NIC, đây còn là chi phí **CPU, allocations, network sockets, GC pressure và request latency**. Số message có thể ít nhưng payload serialization lớn; ngược lại dữ liệu nhỏ mà thay đổi liên tục cũng có thể tạo nhiều packets/context switches.

### 5.2. Fan-out tăng theo số node

Giữ f=1.000 updates/s và D=1 KiB, không tính overhead:

| N | DeltaManager destinations/update | Logical send MiB/s, xấp xỉ |
|---:|---:|---:|
| 2 | 1 | 0,98 |
| 3 | 2 | 1,95 |
| 5 | 4 | 3,91 |
| 10 | 9 | 8,79 |

Bảng giữ nguyên **tổng update rate trên cluster**, vì vậy traffic gửi đi tăng theo N-1. Nếu tải cũng tăng theo N (mỗi node đều phục vụ cùng update rate), tổng replication volume có thể tăng xấp xỉ theo N×(N-1) trong mô hình đơn giản. Không phải Tomcat luôn gửi toàn bộ session trong mỗi lần mutation: DeltaManager phân phối deltas và data size thực phải được đo.

Với BackupManager, logical destinations per update thường là một; tổng gửi tỷ lệ gần hơn với f×D, nhưng failover/state placement, delivery/retry và cluster metadata vẫn tăng theo N và topology. Không xem one-backup là bảo đảm throughput luôn cao hơn trong mọi workload; serialization và receiver hotspot có thể chi phối.

### 5.3. Session writes per request là chỉ số quan trọng

HTTP RPS cao không nhất thiết làm replication cao:

- GET /catalog stateless, không đụng session: thường không có session mutation để nhân bản.
- GET /cart nhưng chỉ đọc session: có thể không có delta mới, tùy manager/activity.
- POST /cart/items sửa cart attribute: cần replicate khi manager phát hiện.
- Middleware setAttribute("lastSeen", now) **ở mọi request**: biến gần như mọi request thành session write.

Ví dụ ứng dụng 2.000 requests/s, trong đó 10% thật sự cần session mutation. Với f≈200 updates/s, replication tải nhỏ hơn nhiều so với trường hợp một filter luôn setAttribute khiến f≈2.000 updates/s. Trước khi tăng băng thông, hãy tìm các writes không cần thiết như lastAccessTime custom, CSRF token regeneration mọi request hoặc flash messages không được tối ưu.

Lưu ý container tự quản lý lastAccessedTime/session timeout theo cơ chế của Manager; không biến một giá trị timestamp ứng dụng vào HttpSession nếu chỉ cần thông tin quan sát không yêu cầu replicate.

### 5.4. Kích thước serialized delta có thể lớn bất ngờ

Ví dụ một session attribute cart là List<CartItem> gồm 2.000 phần tử. Ứng dụng thêm một mục rồi gọi:

~~~java
session.setAttribute("cart", updatedCart);
~~~

Tomcat có thể serialize **giá trị attribute cart** trong delta theo manager, chứ không nhất thiết serialize chỉ một CartItem vừa thêm. Một mutation nghiệp vụ nhỏ không tự trở thành một payload mạng nhỏ nếu toàn bộ attribute là object graph lớn.

Thiết kế tốt hơn có thể là giữ cart ID trong session, còn các items trong database/cache giao dịch riêng. Nếu vẫn để cart trong session, chọn DTO serializable nhỏ, đặt giới hạn số items và đo serialized bytes theo kịch bản thực.

### 5.5. Network capacity không chỉ Mbps

Các chỉ số cần đặt cạnh nhau:

| Nhóm | Tín hiệu |
|---|---|
| Payload | Bytes sent/received cho replication, average/max bytes per message |
| Message rate | Số messages/s, queued messages, retry/failure count |
| Latency | Replication send/ACK/application time, p95/p99 nếu instrument |
| Network | RTT, packet loss, retransmission, NIC utilization, drops |
| CPU/GC | Serialization CPU, allocation rate và GC pauses |
| Cluster state | Node joins/leaves, state transfer duration, membership stability |

Một NIC 10 Gbps không bảo đảm tail latency ổn nếu serialization của object phức tạp hoặc receiver bị GC pause. Ngược lại, tăng network bandwidth cũng không xử lý được attribute không serializable.

### 5.6. State transfer khi node gia nhập

DeltaManager có thể cần chuyển trạng thái hiện có khi node mới tham gia hoặc khởi động lại. Với S sessions, serialized size trung bình B bytes/session:

~~~text
State transfer payload gần đúng ≈ S × B
Transfer time tối thiểu lý tưởng ≈ payload / effective network throughput
~~~

Thời gian thực còn gồm serialize/deserialize, source CPU, GC, protocol, throttle, shared network và thời gian quét/tạo state. Nếu có 100.000 sessions × 20 KiB serialized, chỉ riêng payload đã khoảng 1,9 GiB, không thể kỳ vọng readiness session ngay tức thì.

**Bắt buộc tách HTTP readiness khỏi replication readiness** nếu ứng dụng yêu cầu failover bảo toàn session. Một node vừa khởi động có thể trả 200 cho /health/live nhưng chưa sẵn sàng nhận affinity của những sessions cũ.

## 6. Chi phí bộ nhớ: bản sao, object graph và buffers

### 6.1. Serialized bytes không đại diện toàn bộ heap

Một object Java chiếm bộ nhớ do:

- Object headers, field alignment, object references.
- Mảng, String values, nested collections và entries của Map/Set.
- Session manager bookkeeping, timestamps và metadata.
- Hash table over-allocation trong cache hoặc manager.
- Serialized byte arrays và channel send queues tạm thời.
- Deserialized copies trên replica.
- Session attributes giữ references tới object graphs khác.

Vì thế, 5 KiB serialized payload có thể tương ứng nhiều hơn hoặc ít hơn 5 KiB live heap tùy cấu trúc; không có hệ số chung đúng cho mọi object.

### 6.2. All-to-all nhân bản live set

Với DeltaManager, giả sử S sessions active, H bytes live heap mỗi session và N nodes, phần live set chứa session replication có thể tiến gần S×H trên **mỗi node** trong cấu hình all-to-all đã đồng bộ. Trong khi đó, nếu sticky-only không replication và sessions phân bố đều, một node chỉ giữ xấp xỉ S×H/N.

Điều này tạo một điểm ít được chú ý: tăng node để phân tán request có thể **không giảm memory session state ở mỗi node** đối với all-to-all; node mới còn thêm một bản sao. Chi phí heap và GC phải được tính ngay cả khi CPU business logic giảm nhờ phân tải.

### 6.3. BackupManager giảm copies nhưng có skew

Với one-backup, mỗi session thường có một owner và một backup. Nếu phân bổ cân bằng, session heap per node trung bình gần 2×S×H/N. Nhưng backup assignment có thể không đều, và sự thay đổi membership có thể tạo một node nhận quá nhiều backup sessions.

Các panel nên có:

- Session count/estimated bytes theo node và theo role nếu metric hỗ trợ.
- Peak per-node heap after-GC, không chỉ cluster average.
- Replication queue bytes và state-transfer memory.
- Frequency/size distribution của session mutation.

Một node có backup skew có thể chạm -Xmx khi join/rebalance dù traffic HTTP của nó thấp.

### 6.4. Concurrent session mutations làm tăng transient allocations

Một node nhận đồng thời 500 requests, mỗi request sửa object cart và serialize 64 KiB, có thể tạo nhiều megabyte temporary buffers trong thời gian ngắn. Khi dùng async transport, queue backlog cũng giữ serialized messages thêm một thời gian. Nếu quá tải network, memory pressure không chỉ do sessions sống mà còn do **messages chưa gửi hoặc chưa được xử lý**.

Đo cùng thời điểm:

- Tomcat in-flight requests và busy threads.
- Heap allocation rate và after-GC occupancy.
- Replication send queue depth/bytes nếu instrument được.
- Channel delays, drops, retries.

Không tăng -Xmx để “chữa” queue backlog nếu root cause là receiver quá chậm hoặc channel network packet loss kéo dài.

### 6.5. Session expiry và garbage collection

Session hết hạn không có nghĩa JVM RSS ngay lập tức giảm. Khi manager xóa session references, các objects chỉ được thu hồi khi không còn references khác và JVM GC chạy; heap committed có thể vẫn được JVM giữ để dùng lại. Với DeltaManager, session invalidation/expiry cần đi qua cơ chế cluster; một node miss notification có thể giữ bản cũ tới khi timeout hoặc reconciliation xử lý.

Các metrics cần so sánh là **session counts**, live heap after GC, JVM allocated/committed và replication expire events. Đừng dùng RSS không đổi sau expire làm bằng chứng duy nhất rằng session leak.

## 7. Serialization: điều kiện trước khi nói đến replication

### 7.1. Đánh dấu distributable webapp

Với ứng dụng Jakarta Servlet dùng Tomcat 10.1, trong WEB-INF/web.xml:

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

Trong Tomcat cluster configuration, ứng dụng được đánh dấu distributable thường được gắn với cluster Manager phù hợp, theo cấu hình/tên Manager của Context. **Chỉ có distributable không tự tạo cluster**, cũng không biến mọi Java object thành Serializable hoặc kiểm tra mọi failover case trước khi bạn triển khai.

### 7.2. Java serialization và phiên bản class

Session attributes cần tương thích với cơ chế serialization của Manager được chọn. Trong thực hành với Tomcat replication, nên dùng các kiểu DTO implements java.io.Serializable, hạn chế nested object graphs và bảo đảm các field cần serialize cũng hợp lệ.

~~~java
package com.example.inventory.session;

import java.io.Serializable;

public final class CartSummary implements Serializable {
    private static final long serialVersionUID = 1L;

    private final String cartId;
    private final int itemCount;

    public CartSummary(String cartId, int itemCount) {
        this.cartId = cartId;
        this.itemCount = itemCount;
    }

    public String getCartId() {
        return cartId;
    }

    public int getItemCount() {
        return itemCount;
    }
}
~~~

Ví dụ chỉ lưu cartId và itemCount là **snapshot convenience**, không phải nguồn chân lý cho số lượng items nếu cart database thay đổi từ request khác. Khi cần độ chính xác, đọc cart state từ transactional store.

### 7.3. Những object không nên đặt trong HttpSession

| Object | Vấn đề |
|---|---|
| java.sql.Connection / ResultSet | Tài nguyên sống gắn DB/driver, không phù hợp serialize/chia sẻ |
| DataSource/JNDI Context | Container-managed resource, lifecycle cục bộ |
| Thread, ExecutorService, ScheduledFuture | Execution state gắn JVM/node |
| HttpServletRequest/Response | Request scope, không phải session state |
| FileInputStream, Socket, Channel | Handle cục bộ OS, không thể clone sang node |
| EntityManager/Hibernate Session | Persistence context, non-thread-safe/lifecycle-bound |
| Lớn byte[] ảnh, PDF, report | Tăng serialized payload, network, heap và GC |
| Object chứa credentials/token bí mật | Gia tăng bản sao, quyền tiếp cận và bề mặt lộ dữ liệu |
| Framework bean có reference container | Classloader/lifecycle và serialization phức tạp |

Thay chúng bằng identifier nhỏ hoặc DTO bất biến, rồi lấy lại resource từ container/DB trên node mới. Nếu session cần một object được hỗ trợ cơ chế externalizable/custom serialization, phải kiểm thử bảo mật và tương thích version; không tự chế Java serialization từ dữ liệu không tin cậy.

### 7.4. Bẫy NotSerializableException

Một DTO implements Serializable nhưng chứa field không Serializable vẫn có thể làm serialize thất bại:

~~~java
public final class BadSessionValue implements java.io.Serializable {
    private static final long serialVersionUID = 1L;

    // Không được đưa trực tiếp service/connection pool vào session.
    private final Object resource;

    public BadSessionValue(Object resource) {
        this.resource = resource;
    }
}
~~~

Nếu resource thực tế tham chiếu đến đối tượng không serializable, session serialization có thể ném java.io.NotSerializableException tại thời điểm replication. Đặt field transient chỉ hợp lý khi object thực sự **không cần sau failover** và code có thể tái tạo an toàn. Transient che lỗi serialization nhưng có thể gây NullPointerException trên node khác nếu business logic vẫn kỳ vọng field có giá trị.

### 7.5. serialVersionUID và rolling deployment

Khi thay đổi class structure giữa WAR version A và B, việc deserialize object session từ A trên B có thể gặp InvalidClassException hoặc lỗi type/class not found. serialVersionUID giúp kiểm soát compatibility của Java serialization nhưng **không bảo đảm business semantics tương thích**. Một field mới null/default sau deserialize vẫn có thể làm code B hành xử khác.

Hãy có compatibility policy cho session DTO:

- Giữ DTO nhỏ và schema ổn định.
- Thêm field backward-compatible với default handling rõ.
- Không xóa/đổi kiểu field mà chưa có migration plan.
- Test A→B và B→A qua load balancer khi rollout trộn versions.
- Nếu không thể hỗ trợ cross-version session, lên kế hoạch draining/relogin hoặc external store có schema versioning.

### 7.6. Serialization không phải encryption

Serialized session có thể chứa user state và thông tin bảo mật, nhưng Java serialization chỉ là encoding object graph, không phải mã hóa. Replication channel phải được bảo vệ khỏi truy cập/mạo danh/snooping. Nếu dữ liệu đặc biệt nhạy cảm, giảm tối đa nội dung trong session và sử dụng secret management, access controls và TLS theo kiến trúc thực tế.

## 8. Replication timing và ý nghĩa của consistency

### 8.1. Request boundary là một mốc, không phải transaction commit

Trong cấu hình Tomcat SimpleTcpCluster phổ biến, ReplicationValve là thành phần nhận biết kết thúc request để kích hoạt replication phù hợp. Việc ứng dụng đã gọi session.setAttribute trong request **không tự đồng nghĩa** data ngay lập tức đã có trên mọi node.

~~~text
t0  Bắt đầu request trên A
t1  A sửa session attribute
t2  Application commit DB transaction (nếu có)
t3  ReplicationValve xem xét thay đổi khi request kết thúc
t4  A gửi replication message
t5  B nhận / apply session state
t6  Client request tiếp theo trên B
~~~

Thứ tự và khoảng cách thời gian giữa t2–t5 phụ thuộc code và send mode. Nếu A crash giữa t2 và t5, database có thể đã commit trong khi replica còn session cũ. Không có **distributed transaction tự động** giữa HttpSession replication và database commit chỉ vì cùng chạy trong một Servlet.

### 8.2. Strong consistency không được mặc định bảo đảm

Trong một hệ thống nhiều writers, cần phân biệt:

- **Read-your-writes:** request sau của cùng client nhìn thấy thay đổi vừa ghi.
- **Monotonic reads:** request sau không lùi về state cũ hơn đã thấy.
- **Last-write-wins:** cập nhật sau ghi đè cập nhật trước theo một quy tắc nhất định.
- **Linearizability:** operations được quan sát như có thứ tự nguyên tử toàn hệ thống.
- **Eventual convergence:** replicas cuối cùng tiến tới cùng state khi không còn writes mới và hệ thống hoạt động bình thường.

Tomcat in-memory replication được thiết kế cho session failover, **không nên tự khẳng định có linearizable transactional store**. Even khi một network send báo success, các concurrent requests có thể đã cập nhật dựa trên snapshots khác nhau. Các bảo đảm chính xác phải được đánh giá theo Manager, channel options, ứng dụng và network failure model.

### 8.3. Read-your-writes khi sticky routing

Sticky LB giúp các request thông thường của một client tới cùng node A; vì vậy request sau thường đọc trực tiếp state đã ghi ở A. Nhưng nếu A crash hoặc LB đổi route, request chuyển sang B có thể nhìn thấy bản copy cũ trong replication window.

Affinity **giảm xác suất đọc stale session khi chuyển node**, không xóa nguy cơ mất state lúc node chết, cookie bị thay, route thay đổi hoặc concurrent requests đi qua nhiều backend.

### 8.4. Replication lag quan trọng hơn status 200

Một client nhận HTTP 200 sau thao tác sửa cart có thể kỳ vọng cart mới còn nguyên sau khi A chết. Với async replication, nếu B chưa kịp nhận delta, RPO session có thể không bằng zero. Với sync, có thể giảm risk window nhưng vẫn cần hiểu ACK semantics và ảnh hưởng của network partitions.

Không sử dụng “HTTP response=200” hay “TCP send thành công” làm bằng chứng duy nhất rằng mọi replica đã apply một phiên bản state bền vững.

## 9. Concurrent requests: nguy cơ lost update ngay cả khi mạng hoàn hảo

### 9.1. Hai request cùng session trên một node

Browser mở hai tab; request A và B cùng dùng một HttpSession, đọc cart count=2:

~~~mermaid
sequenceDiagram
    participant R1 as Request A
    participant S as Session state
    participant R2 as Request B
    R1->>S: Đọc count=2
    R2->>S: Đọc count=2
    R1->>S: setAttribute(count=3)
    R2->>S: setAttribute(count=3)
    Note over S: Kết quả 3, nhưng kỳ vọng 4 nếu hai lần tăng độc lập
~~~

Ngay cả khi cả hai chạy trên Tomcat A và chưa phát sinh replica traffic, cập nhật có thể bị mất vì **read–modify–write không nguyên tử**. HttpSession không tự biến mọi thuộc tính thành một transaction engine. Đặt synchronized trên một session object có thể giúp phạm vi một JVM nếu thiết kế đúng nhưng không giải quyết tương tranh ở nhiều nodes và cần cân nhắc deadlocks/blocking throughput.

### 9.2. Hai request đồng thời trên các node

Khi LB không sticky hoặc failover/routing thay đổi:

~~~text
Tomcat A đọc session version v10
Tomcat B đọc session version v10
A cập nhật cart -> v11(A)
B cập nhật shippingAddress -> v11(B)
Replicate hai deltas trong thứ tự không cố định
~~~

Nếu hai cập nhật đụng cùng attribute/object state hoặc không có conflict-resolution semantics, replica có thể nhận phiên bản cuối không chứa tất cả thay đổi. Không được suy rằng hai cập nhật tới hai attributes khác nhau luôn an toàn, vì object graphs, invalidate, expiration và manager change tracking có thể tương tác.

### 9.3. Giải pháp cho dữ liệu cần tính chính xác

Đối với inventory reservation, checkout, payment, quota, loyalty balance:

- Dùng database transaction/row version (optimistic locking) hoặc atomic server-side operations phù hợp.
- Yêu cầu idempotency key cho retry và duplicate POST khi nghiệp vụ có side effects.
- Lưu version hoặc revision trong authoritative store, kiểm tra conflict.
- Đặt dữ liệu session như UI cursor/cart ID thay vì nguồn chân lý của giao dịch.
- Dùng locking/distributed coordination chỉ khi nghiệp vụ thực sự cần, có timeout/failure policy rõ.

Một AtomicInteger trong session chỉ cung cấp atomicity **trên object ở một JVM**, không đồng bộ nguyên tử qua replicas. Một synchronized block trong Servlet cũng không khóa các threads trên Tomcat B.

### 9.4. Không xem delta replication là merge dữ liệu

“Delta” nghĩa là manager gửi một số thay đổi đã ghi nhận, **không** phải CRDT hoặc thuật toán tự động hợp nhất business-level concurrent updates. Với cart là List, hai phiên bản danh sách đã sửa độc lập không tự merge items an toàn chỉ nhờ gửi hai deltas.

Nếu bài toán có concurrent writes quan trọng, thiết kế ownership/single-writer hoặc authoritative transactional store riêng; không cố điều chỉnh sendOptions để biến HttpSession thành database phân tán.

## 10. Synchronous và asynchronous replication: độ trễ đổi lấy cửa sổ mất state

Tomcat Tribes có các channel send options như async, use_ack và sync. Các tùy chọn này cần hiểu theo **message delivery semantics của implementation**, không dịch tên tùy chọn thành “bảo đảm dữ liệu đã được ghi bền vững”.

### 10.1. Truyền bất đồng bộ

Trong async mode, request có thể hoàn tất trước khi phía nhận đã áp dụng update. Mô hình:

~~~text
Tomcat A:
  update session
  enqueue/send async message -------> Channel/receiver đang xử lý
  return HTTP 200                    Tomcat B chưa chắc có state mới

Nếu A chết tại thời điểm này:
  B có thể phục hồi từ version trước
~~~

Ưu điểm: request không phải đợi toàn bộ đường replication trong một số cấu hình, latency có thể thấp hơn. Đổi lại, cần chấp nhận replication lag, queue pressure và khả năng mất những cập nhật vừa được client xác nhận nếu primary chết trước khi replica áp dụng.

### 10.2. Truyền đồng bộ và ACK

Trong cấu hình sử dụng channel ACK, producer có thể đợi xác nhận theo send options và timeout phù hợp; ví dụ cấu hình mẫu chính thức của Tomcat dùng:

~~~xml
<Cluster
    className="org.apache.catalina.ha.tcp.SimpleTcpCluster"
    channelSendOptions="use_ack,sync">
    <!-- Các phần Manager, Channel, Valve, Listener cần cấu hình thêm -->
</Cluster>
~~~

Đây là **mẫu cú pháp minh họa một thuộc tính**, không phải cluster configuration hoàn chỉnh. Với DeltaManager, channelSendOptions trên SimpleTcpCluster ảnh hưởng message gửi theo kênh đó. BackupManager có cơ chế replicated map riêng và cấu hình tương ứng qua **mapSendOptions** trên BackupManager; đừng tưởng channelSendOptions luôn điều khiển toàn bộ đường send của cả hai managers.

Các mức ACK có thể phản ánh trạng thái đã nhận/đã xử lý bởi channel theo option và implementation. **Không tự đồng nhất ACK của Tomcat với durable fsync, transaction commit tại database hoặc tuyến tính hóa concurrent operations.** Nếu mạng bị phân hoạch, ACK timeout hoặc receiver crash, application cần có failure policy đã được thử nghiệm.

### 10.3. So sánh các chế độ theo mục tiêu

| Tiêu chí | Async | Sync có xác nhận |
|---|---|---|
| Độ trễ request | Có thể thấp hơn vì không chờ replica apply theo cùng cách | Có thể tăng bởi serialization, RTT, receiver/ACK wait |
| Cửa sổ mất update khi primary crash | Thường lớn hơn nếu message còn queued/in transit | Có thể giảm nếu xác nhận có ngữ nghĩa phù hợp |
| Tail latency khi backup chậm | Có thể dồn vào queue/lag | Có thể tăng rõ hoặc gặp send timeout |
| Khi network partition | Queue/failure handling tùy channel và manager | Chờ ACK, timeout và policy làm request chậm/lỗi |
| Bảo đảm ACID trên business DB | Không | Không |
| Tự xử lý lost update giữa hai writers | Không | Không |

Chọn mode theo **session RPO**, latency SLO và failure model của hệ thống. Đừng đặt sync mọi lúc rồi cho rằng đã an toàn tuyệt đối; cũng không đặt async vì benchmark nhanh mà chưa kiểm tra failover window.

### 10.4. Tính thêm RTT vào latency budget

Ví dụ giả định serialization 2 ms, network RTT 1 ms, receiver apply 3 ms và ACK/routing overhead 1 ms, một lần sync có thể bổ sung khoảng vài milliseconds trong tình huống lý tưởng. Trong thực tế p99 có thể cao hơn đáng kể khi GC pause, packet loss, retransmission hoặc receiver CPU saturation.

Với DeltaManager nhiều replicas, critical path phụ thuộc cách sender/channel xử lý acknowledgements và chậm nhất trong nhóm destinations, không nhất thiết bằng đúng k×RTT. Không nhân RTT với số replica để ước lượng latency khi chưa hiểu implementation truyền song song hay tuần tự.

### 10.5. Những chỉ số cần lấy khi đổi mode

- p50/p95/p99 HTTP latency theo route có session mutation.
- Replication message throughput/bytes và queue depth.
- ACK latency, timeouts, failed sends, dropped messages nếu instrument được.
- GC pause và CPU serialization của sender/receiver.
- Replication lag hoặc state revision chênh lệch trong test.
- Failover RPO từ crash test, không chỉ từ load test bình thường.

## 11. Sticky session, jvmRoute và load balancer

### 11.1. Sticky routing giải quyết điều gì?

Load balancer dùng session affinity để những request cùng phiên có xu hướng đến cùng Tomcat node. Điều này giảm cross-node context switches, tăng cơ hội đọc state local mới nhất và làm caching hiệu quả hơn. Nhưng affinity không tự tạo bản sao: khi node primary chết, dữ liệu chỉ ở node đó vẫn có thể mất.

~~~text
Client JSESSIONID -> Load balancer -> Tomcat A
                                ├-> Tomcat B (khi A unhealthy)
                                └-> Tomcat C
~~~

Sau failover, nếu session replica trên B đủ mới, ứng dụng có thể giữ phiên; nếu không, client cần được xử lý thiếu session một cách nhất quán (relogin, hồi phục cart từ DB hoặc thông báo thích hợp).

### 11.2. jvmRoute và suffix của session ID

Tomcat Engine có thuộc tính jvmRoute giúp một số load balancers nhận diện route trong session ID. Ví dụ cấu hình Engine **trên từng node**:

~~~xml
<!-- Tomcat A: -->
<Engine name="Catalina" defaultHost="localhost" jvmRoute="tc-a">
    <!-- Host, Cluster và cấu hình liên quan -->
</Engine>

<!-- Tomcat B dùng jvmRoute="tc-b" trong cấu hình của node B. -->
~~~

Khi dùng định tuyến dựa trên route suffix, giá trị jvmRoute phải **duy nhất trong tập workers mà LB quản lý và khớp cấu hình của LB/connector**. Không lấy cùng một jvmRoute cho tất cả nodes. Tên JSESSIONID được thể hiện có thể chứa phần route, nhưng không log nguyên session ID vì đây là thông tin nhạy cảm tương đương bearer token của session.

### 11.3. JvmRouteBinderValve và route sau failover

Trong một số mô hình Tomcat clustering, JvmRouteBinderValve có thể cập nhật route của session khi failover sang node mới để giúp load balancer tiếp tục sticky routing hợp lệ. Cần xem thứ tự Valve, loại LB connector, session manager và cách thay đổi ID/cookie. Không giả định chỉ bật một Valve là mọi load balancer đều hiểu affinity.

Một số LB sử dụng cookie riêng, cookie-based affinity của ingress/cloud provider hoặc IP hashing. **IP hash không tương đương session-ID affinity**: nhiều users đứng sau cùng một NAT có thể dồn tải lên một node, và khi node thêm/bớt, mapping cũng có thể đổi.

### 11.4. Affinity và rolling upgrades

Nếu người dùng dính vào Tomcat A bản WAR v1, còn B đã deploy v2, một request chuyển từ A sang B sau failover có thể phải deserialize state tạo bởi class v1. Vì vậy affinity không loại bỏ yêu cầu session DTO compatibility giữa hai bản triển khai trong thời gian mixed versions.

### 11.5. Quản lý failure detection riêng

LB thường dựa trên HTTP health/readiness hoặc TCP checks, còn Tomcat cluster membership dựa trên channel/heartbeat và node messages. **Hai hệ phát hiện lỗi này có thể không đồng bộ về thời điểm**:

- LB có thể đã loại A nhưng channel vẫn nghĩ A là member.
- Cluster có thể thấy A rời nhưng LB vẫn gửi request tới A.
- Một node nhận HTTP request bình thường nhưng replication receiver đã ngừng hoạt động.

Cần giám sát cả hai. Không dùng HTTP 200 của /health/live làm bằng chứng channel là healthy.

## 12. Session attribute mutation và cơ chế dirty tracking

### 12.1. Sửa object in-place có thể không tạo delta

Ví dụ:

~~~java
@SuppressWarnings("unchecked")
java.util.List<String> cart =
        (java.util.List<String>) session.getAttribute("cart");
cart.add("sku-100"); // Chỉ mutate List cũ, không gọi setAttribute.
~~~

Không nên dựa vào việc thay đổi nội bộ List sẽ được DeltaManager ghi nhận trong mọi cấu hình. Theo hướng dẫn Tomcat, replication của DeltaManager xem các actions liên quan setAttribute/removeAttribute; các lựa chọn dirty tracking/full-session state có thể ảnh hưởng hành vi. Để ứng dụng dễ kiểm thử, nên **tạo giá trị session mới hoặc gọi setAttribute rõ ràng** khi state thay đổi.

### 12.2. Cập nhật rõ ràng bằng DTO bất biến

~~~java
CartSummary old =
        (CartSummary) session.getAttribute("cartSummary");
int nextCount = (old == null ? 1 : old.getItemCount() + 1);
CartSummary next = new CartSummary("cart-opaque-id", nextCount);
session.setAttribute("cartSummary", next);
~~~

Đây vẫn **không phải** giải pháp chống lost update cho concurrent requests. Hai request có thể cùng đọc old count trước khi một request setAttribute, rồi ghi đè nhau. Nếu số lượng item cần chính xác, cập nhật trong authoritative DB bằng transaction/row version rồi lưu summary mới vào session như cache phụ.

### 12.3. Replication filter có thể bỏ qua attributes

Các manager cung cấp các thuộc tính như sessionAttributeNameFilter và sessionAttributeValueClassNameFilter để giới hạn những attributes được đưa vào replication. Chúng rất hữu ích khi cố ý không replicate thông tin tạm, nhưng cũng tạo rủi ro **session còn trên primary, mất một phần state trên backup**.

Ví dụ minh họa trong Manager:

~~~xml
<Manager className="org.apache.catalina.ha.session.BackupManager"
         sessionAttributeNameFilter="(userState|cartSummary)"
         sessionAttributeValueClassNameFilter="(java\.lang\.String|com\.example\.inventory\.session\.CartSummary)" />
~~~

Đây là cú pháp minh họa policy và class names, phải đối chiếu các thuộc tính/regex matching trên Tomcat version đang dùng trước khi áp dụng. Regex patterns trong XML attribute không phải wildcard đơn giản; pattern có thể được **anchored/fully matched** theo implementation, và viết sai regex có thể làm bỏ qua toàn bộ attribute cần thiết. Cần test chính session thực được deserialize trên node backup, không chỉ xem Tomcat startup không lỗi.

### 12.4. Session attribute key và type cần ổn định

Nếu WAR v1 dùng "cartSummary" kiểu CartSummary, WAR v2 đổi cùng key thành NewCartState không đọc được kiểu cũ, class cast hoặc deserialize có thể lỗi. Khi đổi contract session, dùng version field/migration hoặc giữ compatibility trong kỳ rollout.

Không lưu framework service bean trong HttpSession rồi rely vào transient fields/factory tự tái tạo ngầm nếu sau failover code không có cách khởi tạo đúng dependency.

### 12.5. Khi nào bỏ qua replication là hợp lý?

Ví dụ không nên replicate:

- Giá trị UI có thể suy ra lại trong một request (search result cache).
- Temporary buffers, upload streams, network clients.
- Metrics counters và tracing context tạm.

Ví dụ cần cân nhắc kỹ:

- Đăng nhập/session principal.
- CSRF/token state với chính sách bảo mật rõ.
- Cart state nếu không có authoritative copy.
- Locale/timezone và user preferences có thể tái tạo từ profile.

Quyết định phải dựa trên **hành vi sau failover mà người dùng chấp nhận**, không chỉ kích thước attribute.

## 13. Logout, invalidate, session fixation và giới hạn bảo mật

### 13.1. Invalidate cần xét replica lag

Khi user logout, ứng dụng thường gọi session.invalidate(). Trong cluster, việc bản sao trên node khác đã nhận invalidation hay chưa phụ thuộc channel và trạng thái network. Nếu A trả logout success rồi client cố sử dụng một session ID cũ trên B trong replication window, ứng dụng cần biết liệu B có thể còn nhìn thấy state cũ không.

**Không dùng eventual session invalidation làm cơ chế thu hồi quyền duy nhất** khi nghiệp vụ yêu cầu logout tức thì hoặc account suspension có hiệu lực ngay. Có thể dùng authoritative revocation/session version store hoặc đối chiếu trạng thái tài khoản trong một cơ chế phân quyền được thiết kế; áp dụng đúng threat model và chi phí latency.

### 13.2. Login state không phải business transaction

Session có thể giữ user ID, roles hoặc auth claims đã xác thực, nhưng:

- Không lưu raw password, session secrets không cần thiết hoặc toàn bộ principal object graph lớn.
- Quyền user có thể bị đổi giữa lúc session còn sống.
- Hai node có thể giữ bản claims khác nhau trong một khoảng thời gian.
- Các thao tác nhạy cảm cần kiểm tra quyền ở authoritative source hoặc theo policy cache/revocation chấp nhận được.

Nếu data permission thay đổi ngay lập tức là yêu cầu bắt buộc, không chỉ chờ session timeout hoặc TTL của bản replicated session.

### 13.3. Session fixation protection

Servlet API hỗ trợ đổi session ID khi chuyển trạng thái xác thực, chẳng hạn HttpServletRequest.changeSessionId() trong hoàn cảnh phù hợp. Trong clustered setup, cần test behavior khi ID/route thay đổi, cookies được cập nhật và bản sao cũ bị vô hiệu/không dùng sai.

Không nhầm việc đổi ID với sao chép mọi attributes thành công. Các node còn cần đồng thuận về state và security policy. Nên dùng Secure, HttpOnly và SameSite cookie policy thích hợp, TLS ở frontend và cơ chế rotation/logout phù hợp.

### 13.4. Replication channel chứa dữ liệu nhạy cảm

Không cho rằng Java serialization đã mã hóa. Traffic cluster có thể chứa user attributes, token-like values, roles, locale, cart hoặc định danh khác. Triển khai trên mạng riêng được tin cậy; nếu trust boundary đòi hỏi, dùng TLS/supported encryption cho channel theo tài liệu Tomcat của đúng bản.

Không expose Tribes receiver/membership ports ra public Internet. Cho phép node tham gia cluster không chỉ là quyền đọc dữ liệu; một node không tin cậy có thể gây lỗi, gửi dữ liệu hoặc tác động tính sẵn sàng. Quyền thay cấu hình cluster, secret và authentication phải được bảo vệ và kiểm toán.

### 13.5. Tomcat clustering không thay thế API authorization

Ngay cả khi cluster đồng bộ hoàn hảo, một user không được phép xem order của user khác chỉ vì session hợp lệ. Authorization phải kiểm tra tài nguyên nghiệp vụ ở mỗi request theo rule của ứng dụng. **Session availability** và **access control correctness** là hai mục tiêu khác nhau.

## 14. Expiration, session passivation và listener side effects

### 14.1. Các loại listener liên quan

| Listener | Khi nào có liên quan |
|---|---|
| HttpSessionListener | Session creation/destruction theo lifecycle |
| HttpSessionAttributeListener | Attribute added/replaced/removed |
| HttpSessionBindingListener | Object được bind/unbind trong session |
| HttpSessionActivationListener | Object biết session passivation/activation khi container hỗ trợ |

Các callbacks có thể diễn ra khác nhau khi session được deserialize/activate trên replica, hoặc manager bật các lựa chọn notifyListenersOnReplication, notifySessionListenersOnReplication. **Không mặc định mỗi callback luôn chỉ xảy ra đúng một lần trên toàn cluster**.

### 14.2. Không thực hiện side effects không idempotent trong listener

Nếu listener gửi email “session destroyed” hoặc trừ inventory khi session expired, nhiều nodes có thể nhận event liên quan và gây side effects trùng lặp hoặc out-of-order. Expiration event của session **không nên là authoritative trigger duy nhất** cho thanh toán, hoàn hàng hoặc tài chính.

Giải pháp: business events bền vững trong database/message broker với idempotency và ownership rõ; session listeners chỉ làm cleanup nội bộ hoặc emit telemetry phù hợp.

### 14.3. Timeouts và clock differences

Session idle timeout phụ thuộc last access/lifecycle mà manager theo dõi. Nếu nodes có clock skew lớn, handling timeout và log timeline có thể gây khó đoán. Cần NTP/time synchronization, cấu hình timeout nhất quán và kiểm thử khi failover.

Không dùng session idle timeout làm thời hạn bảo mật bắt buộc duy nhất nếu hệ thống có session revocation, administrative suspension hoặc hard expiration rules; những giới hạn này cần kiểm soát tại authoritative security layer.

### 14.4. Session persistence khác replication

Passivation/activation ở PersistentManager có thể lưu state xuống disk/DB Store theo policy. Replication giữa cluster nodes cũng có deserialize/reconstruct session, nhưng **các listener events và persistence hooks không tự có cùng semantics trong mọi Manager**. Đọc behavior của manager cụ thể và test callbacks khi deploy, failover, expire, invalidate.

Một class Implements HttpSessionActivationListener không chứng minh object hoàn toàn serializable hoặc phù hợp load ở node khác. Phải kiểm tra object graph và nghiệp vụ.

## 15. Rolling deployment: tương thích serialized state giữa hai bản WAR

Trong rollout không downtime, các node thường không cập nhật cùng thời điểm. Nếu A dùng Inventory v1 và B dùng Inventory v2, session replication hoặc failover có thể khiến B deserialize dữ liệu do v1 tạo. Điều này là một **bài toán tương thích schema**, không chỉ bài toán copy bytes.

### 15.1. Những rủi ro thường gặp

- v2 đã xóa một class mà v1 lưu trong session.
- v2 đổi package/class name hoặc serialVersionUID không tương thích.
- v2 đổi field type từ String sang một object khác.
- v1 ghi enum value mà v2 không còn định nghĩa.
- Hai bản dùng framework serialization/caching khác nhau.
- Attribute không lỗi deserialize nhưng business logic của v2 hiểu meaning khác.
- Một session được update tại v2 rồi sau failover quay về v1 (backward direction).

Không thể chỉ test v1→v2 nếu LB có khả năng đưa request ngược về node v1 trong rollout. **Mixed-version bidirectional compatibility** quan trọng đối với một cluster không cô lập traffic theo version.

### 15.2. Chiến lược triển khai

| Chiến lược | Hành vi | Đánh đổi |
|---|---|---|
| Duy trì session DTO schema ổn định | v1/v2 deserialize được cùng attributes | Giới hạn thay đổi schema |
| Versioned DTO + migration | Đọc phiên bản cũ và chuyển dần sang mới | Code migration/test phức tạp |
| Blue/green với session affinity | Tránh chuyển session giữa hai nhóm khác version | Cần quản lý draining và giới hạn cutover |
| Buộc relogin khi major schema change | Xóa state không tương thích theo kế hoạch | Trải nghiệm người dùng và support |
| External transactional session store với versioned schema | Các node truy cập dữ liệu tách khỏi JVM object serialization | Dependency mới và concurrency policy |

Một chiến lược blue/green không tự giải quyết session loss tại thời điểm chuyển traffic. Nếu group cũ bị tắt trong khi state không có bản tương thích ở group mới, người dùng vẫn cần relogin hoặc khôi phục state từ nguồn bền vững.

### 15.3. Bảng kiểm thử deployment compatibility

| Producer version | Consumer version | Ca cần thử |
|---|---|---|
| v1 | v1 | Baseline session failover |
| v1 | v2 | v2 nhận state cũ |
| v2 | v1 | Rollback về v1 khi state đã được v2 cập nhật |
| v2 | v2 | Trạng thái sau rollout |
| v1 đang xử lý | v2 bắt đầu join | Transfer khi deploy đồng thời |
| v2 đang invalidate | v1 còn request | Race logout/expire giữa versions |

Đối với cart, auth state và CSRF state, xác minh **business output** chứ không chỉ response 200. Một trang có thể trả 200 dù cart mất một item; một security filter có thể cho phép request dựa trên claims đã lỗi thời mà không ném exception.

### 15.4. Session classloader và memory leaks

Cluster manager có thể giữ object graphs từ nhiều classloader versions trong lúc redeploy/state transfer. Nếu webapp cũ vẫn có threads, ThreadLocal, logging handler hoặc JDBC driver references, classloader cũ có thể không unload, tăng Metaspace/heap pressure. Điều này làm việc quan sát **network replication** phải đi cùng **classloader lifecycle metrics** trong một rollout.

Không sửa vấn đề session schema bằng cách đưa tất cả application classes vào CATALINA_BASE/lib; điều đó phá isolation, tạo version conflicts giữa WARs và có thể giữ classes qua vòng đời webapp lâu hơn dự kiến.

## 16. Cluster membership, phân vùng mạng và tính nhất quán

Tomcat SimpleTcpCluster sử dụng Apache Tribes cho group communication và membership. Hướng dẫn Tomcat mô tả membership discovery bằng heartbeat multicast trong cấu hình mặc định; data replication đi qua TCP. Các môi trường không hỗ trợ multicast (nhiều Kubernetes/cloud networks) cần mô hình membership phù hợp như static members hoặc cơ chế tích hợp được hỗ trợ.

### 16.1. Membership view không phải sự thật tuyệt đối tức thời

Hai node có thể tạm thời nhìn nhận thành viên khác nhau trong network partition:

~~~text
Trước partition: A <--> B <--> C

Khi link lỗi:
  A thấy B/C không phản hồi
  B và C vẫn liên lạc với nhau
  LB còn có thể route vào A nếu health check chưa phát hiện
~~~

Nếu requests vẫn đến nhiều phía và cùng session bị ghi ở các nhóm bị tách mạng, state có thể **phân kỳ**. Khi network hồi phục, Tomcat cluster replication không được mặc định xem là database consensus tự động hòa giải mọi divergent writes.

### 16.2. Định nghĩa rõ failure model

| Failure | Điểm cần kiểm chứng |
|---|---|
| Primary process crash | Backup có state và LB loại primary nhanh không? |
| Backup process crash | Manager có chọn backup mới và tái nhân bản không? |
| Replication TCP blocked | Ứng dụng fail-open, fail-closed hay lag không giới hạn? |
| Multicast membership không hoạt động | Node discovery/cluster view có đúng không? |
| Latency/packet loss cao | p99 HTTP và ACK/send timeout có tăng không? |
| Dual-node failure | RPO/session loss có nằm trong mục tiêu không? |
| AZ/network partition | Có concurrent writers ở hai phía không? |
| Sudden join/restart | State transfer và readiness có gây spike CPU/network không? |

Một hệ thống chấp nhận occasional relogin có failure policy khác hệ thống yêu cầu logout thu hồi hiệu lực ngay. Không có một cấu hình channel send options duy nhất tối ưu cho cả hai.

### 16.3. Security của membership

Membership và replication traffic phải được giới hạn trong trust boundary. Với Tomcat 10.1 hiện đại, tài liệu Cluster mô tả các lựa chọn TLS cho channel với điều kiện native/OpenSSL support và cấu hình secure/PSK phù hợp; cần đối chiếu chính xác version và môi trường trước khi bật. Nếu dynamic multicast discovery vẫn dùng, traffic discovery có thể không được TLS bảo vệ như channel data trong một số cấu hình.

Không copy nguyên multicast address/port mặc định vào một mạng nhiều clusters rồi kỳ vọng chúng tách biệt. Cần chọn cluster identity/discovery và ACL/network policy rõ, tránh node không liên quan vô tình tham gia nhóm.

### 16.4. Không lấy health check của LB làm membership check

LB có thể đánh giá /health/ready đạt nhưng replication channel đã lỗi. Trong hệ thống phải giữ session sau failover, readiness nên tổng hợp những yêu cầu quan trọng:

- Application/Servlet startup hoàn tất và WAR version tương thích.
- Session manager/replication state đạt mức sẵn sàng theo policy.
- Kênh cluster hoạt động hoặc degradation được quyết định có chủ đích.
- Business dependencies đạt điều kiện thiết yếu.

Không làm health endpoint thực hiện DB query hoặc cluster handshake nặng mỗi lần được probe, gây thêm tải cho hệ thống. Dùng cached health state và policies rõ ràng.

## 17. Cân bằng tính sẵn sàng và tính nhất quán theo nghiệp vụ

### 17.1. Session state nào có thể mất?

Lập bảng phân loại:

| Attribute/use case | Nếu mất 1 update | Có chấp nhận stale không? | Hướng thiết kế |
|---|---|---|---|
| Locale, theme | UI về mặc định | Thường có | Session nhỏ, profile có thể nạp lại |
| Flash message | Mất một thông báo | Tùy UX | Best effort hoặc notification store |
| Pagination/filter | Mất vị trí trang | Thường có | URL/client state |
| Shopping cart summary | Mất một món hàng | Có thể khó chấp nhận | Cart ID + authoritative cart DB |
| Authentication session | Bị logout ngoài ý muốn | Tùy SLA | Session replication/external auth session |
| Logout/revoke | State cũ vẫn dùng được | Thường không | Authoritative revocation/check |
| Checkout/payment | Đơn/lệnh bị duplicate/mất | Không | Transactional DB, idempotency keys |
| Inventory reservation | Sai số lượng hàng | Không | Atomic DB operations/locking |

Đừng đưa mọi thứ vào HttpSession chỉ vì tiện: khi failover, những thứ không cần tồn tại có thể tái tạo; những thứ buộc chính xác phải sống trong một store có semantics tương ứng.

### 17.2. Session RPO/RTO trong SLO

Một SLO khả dụng cho ứng dụng stateful có thể thêm:

- 99,9% requests thành công trong 28 ngày.
- p95 latency dưới ngưỡng đã công bố.
- Tỷ lệ session continuity thành công sau **một node crash có kiểm soát** đạt mục tiêu.
- Mức mất update session trong cửa sổ failover được xác định.
- RTO cho việc LB chuyển primary không vượt thời gian UX chấp nhận.

Các con số cụ thể cần business/product và SRE đồng thuận; Tomcat config không tự đặt ra SLO. Nếu người dùng phải login lại sau crash nhưng ứng dụng vẫn trả 200 trang login, HTTP availability SLI có thể xanh trong khi session continuity SLI đã thất bại.

### 17.3. Phân biệt session continuity với business correctness

Một session vẫn tồn tại trên B nhưng cart có thể cũ, auth claims có thể outdated, một POST có thể được xử lý hai lần. Vì vậy test phải kiểm tra:

- Session ID/identity còn được nhận hay không.
- Những attributes cần giữ còn đúng phiên bản hay không.
- Không mất dữ liệu giao dịch trong database.
- Không thực thi side effects lặp do retry.
- Không dùng quyền đã bị thu hồi sau logout/account suspension.

Số lượng session active trên B tăng sau failover không đủ chứng minh các điều kiện này đạt.

## 18. External session store và lựa chọn stateless

Nếu chi phí replication hoặc consistency complexity cao hơn lợi ích, cân nhắc tách state khỏi Tomcat JVM:

~~~mermaid
flowchart TB
    Client --> LB[Load balancer]
    LB --> A[Tomcat A]
    LB --> B[Tomcat B]
    A --> SS[(External session store)]
    B --> SS
    A --> DB[(Business DB)]
    B --> DB
~~~

Mô hình external store do application/framework cung cấp, ví dụ Redis-backed session management theo integration phù hợp. **Đây không đồng nghĩa Tomcat BackupManager tự kết nối Redis**: cần dependency/session repository/framework/filter và security config phù hợp.

### 18.1. Ưu điểm

- Các app nodes có thể stateless đối với phần lớn session state, dễ scale/replace.
- Không phải sao chép trực tiếp mỗi session tới N JVMs theo all-to-all.
- Có thể centralize TTL, revocation và data ownership policy.
- Dễ phân biệt application heap với session state footprint hơn.

### 18.2. Chi phí và rủi ro mới

- Remote read/write RTT trên session accesses, hoặc cache coherence nếu cache tại node.
- Store availability trở thành dependency của login/cart.
- Atomicity của concurrent updates phụ thuộc session repository.
- TTL/eviction, serialization, version compatibility và memory/disk của store.
- Redis replication/failover cũng có RPO/RTO của riêng nó, không mặc nhiên zero-loss.
- Network ACL, TLS/auth, credentials và data retention phải được thiết kế.

Không mặc định external store bảo đảm strong consistency: nếu framework đọc entire session object, sửa rồi ghi lại không có version compare, nó vẫn có lost updates.

### 18.3. Stateless token có giới hạn

Một access token ký số có thể mang claims để API verify không cần HttpSession; điều này giảm server session footprint. Nhưng token cũng có:

- Kích thước tăng ở mỗi request.
- Revocation và credential rotation semantics.
- Quyền thay đổi trong khi token còn sống.
- Browser cookie/token storage và CSRF/XSS risks.
- Những workflow vẫn cần business state trong database.

Không chuyển một cart/checkout state cần transaction vào JWT chỉ để tránh replication. Giữ token ngắn, bảo mật, không chứa PII/secret không cần thiết và thiết kế refresh/revocation theo threat model.

### 18.4. Một ma trận quyết định

| Điều kiện nổi bật | Hướng nên đánh giá trước |
|---|---|
| 2–3 nodes, session DTO nhỏ, chấp nhận best-effort failover | Tomcat DeltaManager |
| Nhiều nodes, muốn hạn chế copies và quản lý session trong cluster Tomcat | BackupManager |
| Shared/persistent state cần dùng qua nhiều deployments | External session repository hoặc persistence, đánh giá consistency |
| Chủ yếu là stateless REST API | Giảm HttpSession, token và transactional business store |
| Cần logout/revocation mạnh | Authoritative auth/session store, không chỉ async replication |
| Session chứa large cart/report bytes | Đưa dữ liệu lớn sang DB/object storage; giữ ID trong session |
| Multi-region, network partition và high latency | Tránh xem in-memory all-to-all là global strong-consistency layer |

Không chọn mô hình chỉ dựa trên số nodes. Mức độ session writes, size, network topology, login/logout policy, failure model, deployment versioning và cost ownership đều quan trọng.

## 19. Cấu hình Tomcat cluster: các thành phần cần kiểm soát

Cluster có thể được khai báo trong Engine hoặc Host của server.xml. Với mỗi node cần tên jvmRoute riêng, địa chỉ receiver chính xác, membership được giới hạn theo cụm và cùng ứng dụng/tên Context tương thích. Không chỉ thêm một tag Cluster rồi coi failover đã hoạt động.

| Thành phần | Vai trò |
|---|---|
| SimpleTcpCluster | Tạo và kết nối các bộ phận cluster |
| DeltaManager/BackupManager | Chọn thuật toán lưu/replicate session |
| GroupChannel | Kênh truyền của Apache Tribes |
| Membership | Xác định thành viên cluster |
| Receiver và Sender | Nhận/gửi dữ liệu replication |
| ReplicationValve | Kích hoạt kiểm tra thay đổi ở ranh giới request |
| ClusterSessionListener | Nhận/thực thi các session cluster messages |
| JvmRouteBinderValve | Hỗ trợ điều chỉnh route khi failover trong cấu hình phù hợp |

Ví dụ một Cluster tối giản trong Host:

~~~xml
<Cluster className="org.apache.catalina.ha.tcp.SimpleTcpCluster" />
~~~

Ví dụ này dựa trên hướng dẫn Tomcat để **giải thích cơ chế mặc định** và không nên dùng nguyên trạng ở production. Mặc định liên quan DeltaManager/all-to-all và lựa chọn discovery/network; một hệ thống thực phải cấu hình rõ manager, channel, permissions, filtering, nhận diện thành viên, monitoring và chính sách backup.

### 19.1. Manager template và lựa chọn BackupManager

Ví dụ chọn BackupManager làm template khi webapp được đánh dấu distributable:

~~~xml
<Cluster className="org.apache.catalina.ha.tcp.SimpleTcpCluster"
         channelSendOptions="async">
    <Manager className="org.apache.catalina.ha.session.BackupManager"
             expireSessionsOnShutdown="false"
             mapSendOptions="use_ack,sync" />
    <!-- Cần Channel, Receiver, Sender, Membership, Valve, Listener. -->
</Cluster>
~~~

Đoạn XML này chỉ là **khung minh họa**, không đủ phần Channel để vận hành như một cluster được kiểm soát. Với BackupManager, mapSendOptions điều khiển đường replicated map của manager, khác với DeltaManager thường dùng channelSendOptions của SimpleTcpCluster. Một ứng dụng có thể override Manager ở Context; cần kiểm tra instance Manager thực được chọn và cấu hình nhất quán ở mọi node.

### 19.2. Khai báo ứng dụng distributable

Trong WEB-INF/web.xml, khai báo:

~~~xml
<distributable/>
~~~

Điều này thông báo ứng dụng yêu cầu khả năng phân phối session và cho phép Tomcat chọn cluster Manager theo policy. Nó không bảo đảm những giá trị được đặt trong session đều serialize thành công; phải thực hiện test failover/serialization. Nếu Spring Session hoặc external session repository đang quản lý HttpSession, cần kiểm tra cơ chế tương tác để tránh **hai lớp session storage/replication chồng lên nhau** ngoài chủ đích.

### 19.3. Membership, receiver và sender

Các thành phần thường thấy trong tài liệu Tomcat:

~~~xml
<Channel className="org.apache.catalina.tribes.group.GroupChannel">
    <Membership className="org.apache.catalina.tribes.membership.McastService"
                address="228.0.0.4"
                port="45564"
                frequency="500"
                dropTime="3000" />
    <Receiver className="org.apache.catalina.tribes.transport.nio.NioReceiver"
              address="auto"
              port="5000"
              selectorTimeout="100"
              maxThreads="6" />
    <Sender className="org.apache.catalina.tribes.transport.ReplicationTransmitter">
        <Transport className="org.apache.catalina.tribes.transport.nio.PooledParallelSender" />
    </Sender>
    <Interceptor className="org.apache.catalina.tribes.group.interceptors.TcpFailureDetector" />
    <Interceptor className="org.apache.catalina.tribes.group.interceptors.MessageDispatchInterceptor" />
</Channel>
~~~

Đây là ví dụ tài liệu về **các nested components**, không phải lời khuyên dùng multicast địa chỉ 228.0.0.4 trong production. Trên cloud/Kubernetes, multicast có thể bị chặn; địa chỉ Receiver auto có thể resolve không phù hợp, port cần riêng và network policy phải chặt. Chọn static membership hay discovery được hỗ trợ và TLS theo đúng bản Tomcat/network.

### 19.4. ReplicationValve, ClusterSessionListener

~~~xml
<Valve className="org.apache.catalina.ha.tcp.ReplicationValve" />
<ClusterListener className="org.apache.catalina.ha.session.ClusterSessionListener" />
~~~

Ví dụ này cũng thuộc bên trong Cluster, nhưng chỉ có ý nghĩa khi các phần còn lại đã được cấu hình đúng. Có thể dùng ReplicationValve filter để tránh kiểm tra các static resource paths chắc chắn không sửa session, nhưng **không** filter những URL mà filter/controller còn thay session (ví dụ security middleware). Sai filter có thể làm replication không chạy cho những request quan trọng.

### 19.5. Một bản cấu hình “chạy được” chưa có nghĩa “an toàn”

Trước khi vận hành:

- Xác minh members thực tế bằng logs/JMX, không chỉ thấy Tomcat start thành công.
- Chỉ expose replication receiver tới nodes tin cậy.
- Phân tách cluster identity của staging và production.
- Chọn manager, send/ACK options, routes và timeout đã kiểm thử.
- Bảo đảm WAR/class/session contracts tương thích giữa các nodes.
- Giám sát payload bytes, replication failures, state transfer và memory.
- Xác nhận LB failover và readiness không gửi session cũ tới node chưa nhận state.

Không bật FarmWarDeployer hoặc dynamic deployment features chỉ để “replication hoạt động”; phân phối WAR là một chức năng khác, thêm quyền và rủi ro bảo mật cần đánh giá riêng.

## 20. Observability: đo chi phí và consistency thay vì suy từ cấu hình

Tomcat có MBeans liên quan Cluster, Manager, ReplicationValve và membership. Tên ObjectName, attributes, counters có thể thay đổi theo Tomcat version, Manager type và exporter rules; một số chỉ số quan trọng như **serialized bytes per update hoặc end-to-end replication lag** có thể không tồn tại dưới dạng metric mặc định và cần instrument trong môi trường thử.

### 20.1. Tối thiểu nên có các lớp tín hiệu nào?

| Tầng | Metric logic cần có | Điều nó trả lời |
|---|---|---|
| Edge/LB | RPS, sticky hit/failover, 5xx, healthy backends | Request có đổi node và gây lỗi người dùng không? |
| Tomcat HTTP | Busy threads, connections, request duration, 5xx | Replication có tăng tail latency hoặc nghẽn thread không? |
| Session Manager | Active sessions, created/expired/invalidated | Số session và lifecycle đang đổi thế nào? |
| Replication channel | Members, sends/receives, failures, queue/ACK time | Node có thực sự gửi/nhận replication không? |
| JVM | Heap used/after-GC, metaspace, allocation rate, GC pauses | Session replicas và buffers có tăng memory/GC không? |
| Network | Bytes/s, retransmissions, RTT, drops | Fan-out có vượt capacity không? |
| Application | Session mutation rate, serialized bytes, state revision | Workload đang tạo bao nhiêu session writes? |
| Database | Transactions, locks, app errors | Session state có bị dùng thay dữ liệu nghiệp vụ không? |

**ActiveSessions không phải concurrent users.** Session có thể idle, một user có nhiều thiết bị và bản sao của cùng một session có mặt trên nhiều nodes. Khi tính toàn cluster, phải tránh cộng mọi bản sao để công bố số người dùng duy nhất.

### 20.2. Phân biệt exporter metrics thật và metrics tự instrument

Ví dụ các tên metric tự định nghĩa để phục vụ dashboard/staging:

~~~text
inventory_session_mutations_total
inventory_session_serialized_bytes_total
inventory_session_replication_send_failures_total
inventory_session_replication_ack_seconds_bucket
inventory_session_replication_lag_seconds_bucket
inventory_session_revision_mismatches_total
inventory_session_failover_success_total
inventory_session_failover_failure_total
~~~

Những tên trên **không phải tên mặc định của Tomcat 10.1**. Nếu ứng dụng không expose chúng, query Grafana sẽ No data. Cần xác định nơi đo, exporter và semantics:

- mutation counter tăng ở request nào, có đếm setAttribute không tạo thay đổi thực không?
- Serialized bytes là payload, network wire bytes hay kích thước object graph?
- ACK latency đo đến thời điểm nào; có bao gồm apply và durable write không?
- Lag đo bằng clock đồng bộ hoặc revision marker nào?
- Failover success được định nghĩa theo session presence hay đúng business attributes?

Một dashboard tốt ghi rõ những định nghĩa này trong panel description/runbook, không chỉ gắn label “replication latency”.

### 20.3. JMX có thể thấy những gì?

Tomcat clustering docs liệt kê MBeans cho Cluster, Manager, Member và ReplicationValve tùy cấp Host/Engine; có các Manager attributes và counters mà operator có thể xem qua công cụ quản trị được cấp quyền. Không công bố mọi JMX management port ra ngoài Internet. Dùng Prometheus JMX Exporter hoặc collector nội bộ theo quyền tối thiểu, xác minh từng ObjectName/attribute trong bản runtime đang dùng.

### 20.4. Dashboard đề xuất

~~~text
SERVICE INVENTORY | production | cluster | WAR version
  --------------------------------------------------------
  Client RPS | 5xx | p95/p99 | session continuity SLI
  --------------------------------------------------------
  Members healthy | LB routing | failover count | partitions
  --------------------------------------------------------
  Session count | mutations/s | serialized bytes/s | replication error rate
  --------------------------------------------------------
  Sender/receiver throughput | ACK p99 | queue depth | transfer time
  --------------------------------------------------------
  Per-node heap after-GC | GC pause | thread/CPU | RSS/cgroup limit
  --------------------------------------------------------
  Session revision mismatch | logout/revocation test | deploy annotations
~~~

Có các phiên bản per-node, per-app và top-N; không chỉ hiển thị trung bình cluster. Với all-to-all, xem traffic gửi từ một node cùng tổng cluster; với one-backup, xem **max load trên một backup node** để phát hiện skew.

### 20.5. PromQL mẫu với metrics tự instrument

Nếu ứng dụng đã cung cấp những metrics trong 20.2, tham khảo:

~~~promql
sum by (instance) (
  rate(inventory_session_serialized_bytes_total{
    environment="production"
  }[5m])
)
~~~

Lưu ý kết quả có đơn vị bytes/s khi counter ghi bytes. Metric là demo nên khi dùng thật phải map tên và nhãn đã được kiểm chứng. Tỷ lệ lỗi gửi replication:

~~~promql
sum(rate(inventory_session_replication_send_failures_total[5m]))
~~~

Không coi error count=0 là replica có trạng thái mới nhất; async queue đang backlog có thể chưa ghi nhận send failure. Thêm queue backlog, latest-applied-revision và synthetic failover tests.

### 20.6. Cảnh báo theo tác động

| Loại | Đề xuất |
|---|---|
| Page khi customer impact | Session continuity mất đáng kể, login/cart failures, 5xx/latency vượt SLO |
| Warning capacity | Replication queue tăng liên tục, throughput gần budget, ACK p99 tăng |
| Warning memory | After-GC heap/session count tăng, backup skew, GC pauses gần mức ảnh hưởng |
| Warning health | Cluster members thiếu, split membership views, state transfer thất bại |
| Security | Node không được ủy quyền cố join, bất thường channel/secret |

Alert có owner, threshold/window, volume guard, runbook, link dashboard và quy tắc No data. Nếu exporter chết, điều đó là mất quan sát, không tự đồng nghĩa session replication đã hỏng; cần kiểm tra service SLI và channel logs.

## 21. Workload sizing: so sánh mô hình với đo lường thực tế

### 21.1. Ví dụ cluster 8 nodes

Giả sử:

- N=8, S=50.000 sessions còn sống.
- H=40 KiB live heap/session/replica.
- f=1.000 session mutations/s.
- D=20 KiB serialized payload trung bình/update.
- Bỏ qua protocol overhead, retries và state transfer.

Số liệu ước lượng:

| Metric logic | DeltaManager | BackupManager |
|---|---:|---:|
| Số replica/session r | 8 | 2 |
| Tổng heap session cluster | Khoảng 15,26 GiB | Khoảng 3,81 GiB |
| Số recipients/update k | 7 | 1 |
| Logical payload send | Khoảng 136,72 MiB/s | Khoảng 19,53 MiB/s |

Đây là tổng toàn cluster, không phải tải trên một NIC duy nhất. Lưu ý 136,72 MiB/s lớn không phải số đo wire bytes; serialization overhead, network headers, control messages, retries và state transfer có thể thay đổi số đo.

### 21.2. Per-node capacity và traffic placement

Với DeltaManager, mỗi node có thể giữ toàn bộ 50.000 sessions (xấp xỉ 1,91 GiB session live heap theo H), trước cả application/GC overhead. Một Tomcat pod -Xmx 2 GiB sẽ không có headroom hợp lý cho session graph ở ví dụ này.

Với BackupManager nếu phân bố đều, mỗi node giữ gần hai phần tám tổng lượng sessions (khoảng 12.500 copies), tương đương khoảng 0,48 GiB session live heap/node; nhưng backup skew và replication queues có thể làm node cao hơn trung bình.

Các con số đòi hỏi **đo H thực**, không chỉ xem serialized bytes; nếu object graph bên trong session giữ object tham chiếu được chia sẻ với application cache, phép phân bổ retained bytes cần thận trọng để tránh đếm đôi.

### 21.3. Thêm thời gian state transfer

Giả sử S=50.000 sessions × 10 KiB serialized khi node mới cần đồng bộ, payload khoảng 488 MiB. Ngay cả khi effective throughput là 100 MiB/s, giới hạn dưới lý tưởng truyền bytes đã gần 4,9 giây, chưa có serialization/deserialization, GC, protocol, traffic tranh chấp và startup checks.

**State transfer nên được benchmark ở p95/p99 và dataset thực**, không chỉ đo một lần ở mạng local. Với nhiều nodes restart đồng thời, hàng loạt state transfer có thể chiếm băng thông và heap cùng lúc.

### 21.4. Việc nhỏ session đem lại lợi ích kép

Giảm H bằng cách chỉ giữ cart ID, role/version hoặc locale thay vì toàn DTO graph giúp:

- Giảm live heap trên mỗi replica.
- Giảm payload serialization cho nhiều mutations nếu graph được gửi kèm.
- Giảm CPU serialize/deserialize và GC allocations.
- Giảm state transfer khi node join.
- Hạn chế rủi ro class/version incompatibility.

Nhưng nếu dữ liệu bị chuyển sang DB, phải tính thêm DB reads/writes và consistency; không gọi đó là “miễn phí”. Mục tiêu là đưa dữ liệu đến **tầng sở hữu phù hợp** để tránh nhân bản trạng thái không cần thiết.

### 21.5. Đo theo hình dạng session, không chỉ trung bình

Một ứng dụng có 99% sessions nhỏ 2 KiB và 1% sessions rất lớn 5 MiB có thể có tail size chi phối bộ nhớ hoặc state transfer. Hãy đo **p50/p95/p99 serialized bytes/session và mutation payload**, cùng max allowed size. Đặt quota cho attributes/workflows quá lớn, không để một account gửi session graph tùy ý làm cả cụm bị GC pressure.

## 22. Bài thực hành staging: nhìn thấy stale state sau failover

Thực hành chỉ dành cho hệ thống **staging được cấp phép**, dùng dữ liệu giả và đường mạng giới hạn. Không cố làm mất node, chặn traffic cluster hoặc gây network partitions trên production. Kịch bản kiểm tra bao gồm cả tính đúng của state, không chỉ số lần server trả HTTP 200.

### 22.1. Chuẩn bị

- Hai Tomcat 10.1 độc lập: node A và node B, cùng bản WAR Inventory test.
- Context /inventory, WEB-INF/web.xml có distributable.
- Một Cluster Manager được cấu hình và có thể đo members/send failures; ví dụ BackupManager.
- Load balancer hoặc reverse proxy staging có cách chuyển traffic giữa hai node.
- Mỗi node có jvmRoute/hostname riêng; không trộn cookie sessions của production.
- Session state là serializable DTO hoặc Integer nhỏ.
- Có log và metric cho node, revision, request ID, session continuity, JMX/GC/network.

Trước khi chạy, xác nhận cả hai node có **cùng context path và phiên bản class phù hợp**, cluster membership hoạt động, replication receiver không public và backup có thông tin session thực. Một server Tomcat còn chạy không chứng minh đã tạo cluster.

### 22.2. Servlet thử nghiệm revision (chỉ dành staging)

~~~java
package com.example.inventory.diagnostics;

import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;
import java.io.IOException;

@WebServlet("/internal/session-revision")
public final class SessionRevisionServlet extends HttpServlet {
    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {
        HttpSession session = request.getSession(true);
        Integer old = (Integer) session.getAttribute("revision");
        int next = old == null ? 1 : old + 1;
        session.setAttribute("revision", next);

        String node = System.getProperty("inventory.node", "unknown");
        response.setContentType("text/plain;charset=UTF-8");
        response.getWriter().printf(
                "node=%s revision=%d%n", node, next);
    }
}
~~~

**Cảnh báo:** Đây là endpoint minh họa chẩn đoán, không phải counter nghiệp vụ an toàn cho concurrent requests. Hai request đồng thời vẫn có thể lost update. Chỉ triển khai ở staging, bảo vệ bằng access policy và loại khỏi artifact production. Tránh trả session ID nguyên văn hoặc ghi nó vào log.

### 22.3. Tạo session và lưu cookie trên máy test

Ví dụ nếu có endpoint staging qua local ingress:

~~~bash
curl -sS -c ./session-test-cookies.txt \
  https://inventory-staging.example.test/inventory/internal/session-revision

curl -sS -b ./session-test-cookies.txt \
  https://inventory-staging.example.test/inventory/internal/session-revision
~~~

Cookie jar chứa session credential. Chỉ lưu ở môi trường thử được bảo vệ, không commit vào Git, không đính kèm vào ticket và xóa sau test. Endpoint hostname và paths chỉ là ví dụ, không phải một hệ thống có thật cần truy cập.

Xác nhận node và revision tăng bình thường trên cùng một primary. Khi test concurrency, không dựa vào số revision tăng chuẩn vì Servlet demo không có atomic update across requests.

### 22.4. Test graceful failover

1. Ghi revision sau một request đã hoàn tất trên A.
2. Xem session được sao chép sang B qua công cụ kiểm tra đúng Manager.
3. Dùng chức năng drain/shutdown có kiểm soát để loại A khỏi LB ở staging.
4. Gửi request mới với **cùng cookie jar** qua LB.
5. Xác minh response được phục vụ trên B và state/revision tiếp tục đúng kỳ vọng.
6. Quan sát route suffix/cookie behavior, cluster events và session activation.
7. Cho A join lại; đo state transfer time và p95 latency.

Graceful drain có thể cho replication thời gian hoàn tất, do đó chưa chứng minh RPO khi primary chết đột ngột.

### 22.5. Test abrupt crash và cửa sổ mất update

Trong staging với dữ liệu giả:

1. Tạo session/revision trên A và xác nhận B là backup.
2. Tạo một mutation mới trên A trong điều kiện mạng kiểm soát.
3. Cho A crash theo cơ chế test được phê duyệt, thay vì graceful drain.
4. Chuyển request tiếp theo tới B qua LB.
5. Kiểm tra revision và object state; đo số cập nhật đã mất.
6. Lặp lại nhiều lần với async và sync/ACK options được cấu hình riêng.

Không tạo crash test trong cùng cluster production hoặc nơi có dữ liệu thật. Thời điểm crash có thể rất nhạy, vì vậy phải chạy nhiều lần để ước lượng risk window, không xem một lần test thành công chứng minh RPO=0.

### 22.6. Test mutation in-place

Làm hai biến thể:

- **Biến thể A:** lấy List từ session, thêm phần tử nhưng không gọi setAttribute.
- **Biến thể B:** tạo List mới rồi gọi session.setAttribute với giá trị đã sửa.

Sau mỗi biến thể, thực hiện failover và kiểm tra state. Quan sát cấu hình dirty tracking/delta behavior của Manager. Kết quả có thể khác khi bật một số flags; mục tiêu là học cách implementation **thực sự nhận diện thay đổi**.

### 22.7. Test không serializable

Trong một WAR test riêng, thử đặt object có field không Serializable vào session rồi quan sát log replication và trạng thái trên backup. Nếu ứng dụng có thể tiếp tục bình thường trên primary nhưng failover mất state, đây là ví dụ vì sao endpoint HTTP 200 không phải chứng cứ session replication đúng.

Không dùng Serializable test để serialize credentials hoặc objects độc hại/không tin cậy. Từ chối attribute không phù hợp sớm trong CI bằng unit/integration tests sẽ rẻ hơn khi lỗi xảy ra sau deploy.

### 22.8. Test rolling v1/v2

Chạy matrix:

1. WAR v1 trên cả A/B, xác nhận session failover.
2. Deploy v2 lên B nhưng giữ A ở v1, test v1→v2.
3. Ghi state trên v2 rồi route quay lại v1, test v2→v1.
4. Rollback B về v1, kiểm tra session state sau migration.
5. So sánh latency, serialization errors, classloader/Metaspace và memory.

Không đổi DB schema theo cách không rollback được chỉ để kiểm thử session class compatibility. Nếu ứng dụng không support mixed-version, test đúng chiến lược blue/green/forced relogin đã được phê duyệt.

### 22.9. Test network budget và queue

Ở staging:

- Chạy workload gồm 95% read-only sessions và 5% writes.
- Chạy thêm workload có 50% writes để thấy replication rate đổi.
- Tăng payload/session size từng nấc có quota.
- Đo serialized bytes, packets, CPU/GC và p99 response.
- Thử network latency/packet loss bằng công cụ fault injection được phép, giới hạn tác động.

Không tăng mutation frequency/payload vô hạn vì mục tiêu là tìm **ngưỡng hoạt động an toàn**, không gây DoS không kiểm soát.

## 23. Ma trận chấp nhận: đúng state, latency và capacity

| Scenario | Kỳ vọng chức năng | Metric/đầu ra phải có |
|---|---|---|
| Session creation và update | Session có identity/revision phù hợp | App state, session counter, backup acknowledgement |
| Read-only request | Không bị replicate vô ích ngoài policy | Mutation rate và replication bytes |
| Graceful drain primary | Session tiếp tục hoặc fallback UX theo contract | Route, continuity result, failed requests |
| Abrupt primary crash | Mất state không vượt RPO chấp nhận | Stale revision count, lost update count |
| Backup crash | Manager tái lập backup hoặc báo degraded | Membership/backup assignment, errors |
| Async channel chậm | Rủi ro lag được đo và xử lý | Queue, lag, send failures |
| Sync ACK timeout | Policy xử lý request/alert rõ | p99 latency, timeouts, 5xx |
| Network partition | Không dùng session làm transaction source | Divergent revisions, business correctness |
| Large session payload | Không vượt heap/network budget | Payload p99, after-GC heap, channel throughput |
| v1/v2 mixed deployment | Không lỗi deserialize hoặc fallback có chủ đích | Compatibility result, class errors |
| Logout và failover | Revocation theo security policy | Old-session access attempts denied |
| Session expire/invalidate | Cleanup không tạo duplicate side effects | Listener events, authoritative business state |
| Scale-out/join | Node ready sau state transfer cần thiết | State transfer duration và readiness |
| Scale-in/drain | Không mất quá nhiều requests/sessions | Error rate, session continuity |

**Pass/fail phải có ngưỡng trước test.** Chẳng hạn product cho phép một số thao tác UI mất state khi crash nhưng không chấp nhận duplicate payment; test phải tách hai loại outcome. Không gọi pass chỉ vì LB nhanh chóng trả 200 nếu nội dung phiên đã sai.

### 23.1. Dữ liệu test cần có phân bố thực

Một workload toàn session nhỏ dễ khiến Demo DeltaManager trông rất tốt. Dùng phân phối:

- Nhiều sessions nhỏ chủ yếu read-only.
- Một số sessions cart lớn.
- Login/logout và ID rotation.
- Concurrent tabs/requests cùng cookie.
- Flash messages/attributes có TTL.
- Long polling/SSE/WebSocket nếu ứng dụng có dùng.

Đối với WebSocket, session HTTP ban đầu và connection WebSocket đang mở có lifecycle khác; failover của HttpSession **không tự chuyển socket đang mở sang node khác**. Client cần cơ chế reconnect/re-auth và state recovery phù hợp.

### 23.2. Thu bằng chứng nhất quán

Trước/sau mỗi scenario, ghi:

- Tomcat/JDK/Manager/Tribes version và exact config flags.
- WAR checksum/version của từng node.
- N, sessions, mutation rate, serialized size distribution.
- LB affinity/health policy, membership view và network RTT.
- JVM heap/GC, CPU, NIC bytes/s và channel metrics.
- Request IDs/traces, revision outcome và lost update count.
- Bản rollback config và cách cleanup sau test.

Không ghi raw JSESSIONID trong log; có thể dùng một test-only opaque correlation ID **khác session credential**, định dạng giới hạn và không được dùng làm authorization signal.

## 24. Case studies: khi replication hoạt động nhưng hệ thống vẫn sai

Các tình huống sau được dựng để luyện suy luận kỹ thuật, **không phải số liệu từ một production incident cụ thể**.

### 24.1. Case A — Thêm nodes làm mạng và heap bão hòa

Ban đầu Inventory có 3 Tomcat nodes với DeltaManager, average session size nhỏ. Sau chiến dịch marketing, traffic tăng và đội vận hành scale từ 3 lên 10 nodes, nhưng session count và mutation rate cũng tăng. Những triệu chứng:

- Replication bytes/s tăng mạnh hơn mức tăng RPS.
- Heap after-GC và GC pauses tăng trên cả những nodes ít HTTP traffic.
- Startup/join node mới mất thời gian dài do state transfer.
- p99 của POST /cart/items tăng khi replication receiver chậm.
- Cluster health logs có membership churn khi node restart liên tục.

**Phân tích:** DeltaManager có fan-out N-1 và mỗi node giữ nhiều session replicas. Tăng N có thể tăng replication load/network mà không giảm tương ứng session heap mỗi node. Nếu middleware còn cập nhật lastSeen trong session ở mọi request, f gần với RPS và làm vấn đề nặng hơn.

**Cách xử lý:** bỏ những session writes không cần, giữ cart ID thay toàn cart graph, đo session serialization bytes và payload p99, cân nhắc BackupManager hoặc external session store sau capacity test. Không chỉ nâng băng thông NIC khi after-GC heap và serialization CPU vẫn là giới hạn.

**Điều kiện xác minh:** RPS/latency của nghiệp vụ cải thiện, replication bytes/update giảm, node join không gây 5xx spike và failover continuity đạt SLO.

### 24.2. Case B — Async replication mất một cập nhật giỏ hàng

Tomcat A xử lý POST /cart/items, gọi setAttribute, trả HTTP 200. Ngay sau đó A crash; B trở thành primary nhưng cart thiếu món hàng vừa thêm. Logs cho thấy channel async message chưa được receiver apply.

**Giải thích:** Client đã thấy thành công từ application, nhưng bản sao session ở B vẫn cũ. Đây là cửa sổ replication lag; không được suy rằng rollback cart là hành vi bình thường cho mọi sản phẩm.

**Đối sách:** giữ cart authoritative trong transactional DB, yêu cầu idempotency với thao tác thay đổi quan trọng; session giữ cart ID. Nếu buộc cart sống trong session, đánh giá sync/ACK và test lại RPO, đồng thời chấp nhận rằng mất primary/backup hoặc network partition vẫn có failure mode.

### 24.3. Case C — Session vẫn còn nhưng logout không có hiệu lực ngay

Trong một network partition, user logout trên A; request sau được LB chuyển tới B vẫn thấy session state xác thực cũ trong một khoảng thời gian. Tomcat A có thể đã invalidate local session nhưng thông điệp chưa tới B.

**Nguyên nhân:** logout dựa độc quyền trên session replication thông qua channel không có khả năng bảo đảm thu hồi quyền ngay trên mọi node trong mọi network fault.

**Giải pháp bảo mật:** authoritative session/revocation version, time-bound authentication và kiểm tra quyền theo policy; test cố dùng session ID cũ sau logout. Không log session ID thật hoặc phát hành endpoint public để thử session hijacking.

### 24.4. Case D — Hai tab làm mất cập nhật dù chỉ có một node

Hai request cùng cookie đọc cart version 7, mỗi request thêm một sản phẩm rồi ghi lại một List. Vì read–modify–write không có concurrency control, kết quả chỉ chứa update sau cùng.

**Bài học:** session replication không sửa lỗi đồng thời ngay trên primary. Khi dữ liệu cần đúng, dùng database transaction, optimistic lock/version hoặc atomic operation; session chỉ làm cache/identifier.

### 24.5. Case E — Sau canary xuất hiện InvalidClassException

Node A deploy WAR v1, node B deploy WAR v2. Session v1 chứa com.example.CartPayload có serialVersionUID/type không tương thích. Khi load balancer failover sang B, log có InvalidClassException, một số user bị relogin và cart mất.

**Giải pháp:** nâng schema session DTO theo chiến lược backward/forward compatibility, kiểm thử mixed-version theo cả hai chiều, hoặc phân nhóm blue/green có draining và UX fallback rõ. Không đưa toàn bộ WAR classes vào Tomcat common/lib để “sửa ClassNotFoundException”.

### 24.6. Case F — Backup skew làm một node OOMKilled

Tám Tomcat nodes dùng BackupManager, traffic LB phân bố khá đều. Nhưng một node nhận phần lớn backup copies trong một giai đoạn rebalancing. CPU HTTP của node đó thấp, còn heap after-GC, replicated object count và GC pauses tăng; cuối cùng cgroup memory limit bị chạm.

**Kết luận:** tổng số sessions chia trung bình cho N không phản ánh đúng per-node backup placement. Giám sát **max per-node session footprint** và backup assignments; xem xét allocation logic, giới hạn memory/session size, rolling restart và capacity headroom. Chỉ nâng -Xmx có thể làm OOMKilled sớm hơn nếu không đủ native headroom.

### 24.7. Case G — Network partition tạo hai primary writers

Cluster thấy membership chia nhóm, nhưng LB health checks vẫn cho request đến cả A và B. Hai request của cùng user được xử lý độc lập dựa trên session version v10, lần lượt sửa cùng một attribute. Khi mạng hồi phục, không có transaction coordination để merge hai phiên bản như một database consensus system.

**Giải pháp:** không đặt business-critical state trong HttpSession replication; có ownership/single-writer policy khi khả thi, dùng authoritative store/version compare; đo LB route flapping và cảnh báo cluster partitions. Không chỉ rút ngắn heartbeat timeout: điều đó có thể làm false partitions tăng trong mạng jitter.

### 24.8. Case H — Request không hề mutate nhưng replication vẫn rất cao

Dashboard cho thấy 95% GET chỉ đọc nội dung, nhưng replication messages/update rate gần bằng toàn bộ requests. Điều tra phát hiện một filter lưu lastSeenTimestamp vào session ở mọi request; một đối tượng userState lớn bị serialize thường xuyên.

**Fix:** bỏ session write không cần, đưa analytics lastSeen sang telemetry/authoritative user activity store theo yêu cầu; chỉ cập nhật những attributes thật sự cần cho tính năng. Đo replication bytes/s và p99 latency trước/sau để xác minh.

## 25. Runbook xử lý sự cố session cluster

### 25.1. Khi người dùng bị logout sau khi một node chết

1. Xác minh LB đã chuyển traffic sang node khỏe và nguyên nhân node primary chết.
2. So sánh cluster membership view và backup availability tại thời điểm crash.
3. Kiểm tra session identity và business state (qua test data/telemetry an toàn), không log raw JSESSIONID.
4. Đọc logs serialize/deserialize, NotSerializableException, InvalidClassException, channel send failures.
5. Xác minh node nhận state có cùng WAR/context/manager configuration.
6. Đối chiếu RPO/session continuity outcome với mode async/sync và lag đang đo.
7. Nếu chưa có hướng khôi phục state, cung cấp UX fallback/relogin theo policy, không tạo session giả quyền cao.

### 25.2. Khi p99 tăng sau bật sync/ACK

1. So sánh chỉ endpoints có mutation với endpoints read-only.
2. Kiểm tra receiver CPU/GC, network RTT/loss và ACK timeout distribution.
3. Xem queue depth, send failures và cluster membership churn.
4. Kiểm tra session payload p95/p99 và các attribute lớn/không serializable.
5. Hạn chế writes không cần; giảm payload trước khi thay timeout/bandwidth.
6. Benchmark lại p99 request latency và failover RPO, không chỉ throughput.

Nếu sync mode gây latency vượt SLO, quyết định giữa giảm state, nâng hạ tầng và thay kiến trúc dựa trên session RPO yêu cầu. Không tự đổi sang async trong production mà chưa đánh giá nguy cơ mất state.

### 25.3. Khi một node có heap cao bất thường

1. So sánh per-node session counts, manager role và backup assignments.
2. So sánh live heap after-GC, allocation/GC pauses và replication queue bytes.
3. Xem liệu node vừa join/receive state transfer lớn không.
4. Dùng heap histogram/dump nếu đủ quyền/dung lượng, bảo vệ dữ liệu session nhạy cảm.
5. Xem classloader leak, old WAR versions và repeated redeploy nếu Metaspace cũng tăng.
6. Khôi phục tải bằng drain/rebalance/rollback có kiểm soát; tránh restart tất cả nodes đồng thời.

### 25.4. Khi không thấy replication hoạt động

Kiểm tra theo thứ tự:

~~~text
Context có <distributable/> không?
  -> Cluster/Manager thực sự đang có hiệu lực?
  -> Nodes có thấy membership đúng?
  -> Receiver/Sender reachable và được phép qua firewall?
  -> Session có mutation được nhận diện?
  -> Attribute serializable và không bị filter loại?
  -> ReplicationValve có chạy cho request liên quan?
  -> Channel send/receive và deserialize có lỗi?
  -> Node nhận có ứng dụng/class version tương thích?
  -> Test failover có đúng cookie và route?
~~~

Nếu webapp chạy với StandardManager thay vì cluster Manager, đừng chỉnh network channel trước khi xác định lý do Context không dùng cluster. Nếu membership chỉ có một node, không thể kỳ vọng bản backup từ một node khác xuất hiện.

### 25.5. Khi user report cart “lúc có lúc không”

Xác định request routes tới node nào, thời điểm delta applied, có concurrent tabs/requests không, có code mutate in-place không, có stale session DTO/cache và DB version mismatch không. Một lỗi business-level lost update có thể xảy ra **không có bất kỳ TCP replication error**. Vì vậy cần trace/log request ID, cart revision và authoritative DB changes; không chỉ tìm exception.

### 25.6. Thay đổi cấu hình nên theo từng bước

- Backup exact config + ghi Tomcat/Tribes/JDK version.
- Chỉ đổi Manager/mode/filter/timeout hoặc payload model theo một hypothesis tại một thời điểm.
- Test trong staging với cả steady state, node join, abrupt crash, network faults và rollback.
- Canary một nhóm node hoặc cluster riêng, tránh trộn hai session replication models không tương thích trong cùng domain.
- Giám sát SLO latency, failover continuity, memory/network và security revocation behavior.
- Có rollback plan cho config, WAR serialized schema, LB routing và session store.

Khi chưa có data đủ để chứng minh root cause, báo rõ uncertainty; đừng tuyên bố đạt strong consistency chỉ vì ngừng thấy exception.

## 26. Những sai lầm thường gặp khi đánh giá session cluster

**“Bật SimpleTcpCluster là có HA hoàn chỉnh.”** Không. Còn load balancer health/routing, backup membership, serialization compatibility, channel security, readiness, failover UX, RPO và business correctness.

**“Sticky session là session replication.”** Không. Sticky chỉ cố giữ client ở primary; nếu node chết và không có backup/persistence, state có thể mất.

**“DeltaManager chỉ gửi thay đổi nên network luôn nhỏ.”** Delta có thể chứa toàn bộ một attribute lớn; lượng recipients tăng với số node, state transfer cũng tốn bytes.

**“BackupManager có một backup nên không tốn memory.”** Primary và backup vẫn giữ copies; backup skew, transfer queues và metadata có overhead.

**“Tăng số node luôn giảm heap used trên mỗi node.”** Với all-to-all, mỗi node có thể giữ toàn bộ sessions, trong khi tổng cluster heap tăng theo N.

**“Async replication trả HTTP 200 nghĩa là replica đã apply xong.”** Không. Có thể còn lag hoặc queue; crash ngay sau response gây stale state.

**“Sync ACK là database transaction commit.”** Không. ACK trên cluster channel không biến updates thành durable ACID operations và không giải quyết lost update nhiều writers.

**“Hai node nhìn thấy cùng session ID thì state luôn giống nhau.”** Không. Lag, concurrent writes, filters, failed serialization và partition có thể làm diverge.

**“Serializable interface là đủ để failover chắc chắn.”** Không. Object graph/nested fields phải phù hợp; class versions, serialVersionUID và business semantics phải compatible.

**“Thay đổi List lấy từ session luôn được nhận diện.”** Không mặc định. Cần hiểu dirty tracking, setAttribute/removeAttribute và test behavior theo Manager.

**“Session object là transaction boundary.”** Không. Servlet requests song song có thể race trên cùng HttpSession ngay một JVM.

**“Nếu CartSummary có AtomicInteger thì hai node cộng dồn an toàn.”** Không. Atomicity của object trong một JVM không đồng nghĩa atomicity across replicas.

**“Dùng synchronized(session) là distributed lock.”** Không. Mỗi node giữ object/reference riêng, không có khóa xuyên JVM.

**“Session invalidation sẽ thu hồi quyền ngay trên mọi node trong mọi lỗi mạng.”** Không có bảo đảm tổng quát như vậy. Với quyền nhạy cảm, cần authoritative revocation.

**“Logout thành công là đã kiểm tra hết security.”** Không. Cần thử dùng trạng thái cũ qua failover/partition và xác minh authorization.

**“Cluster activeSessions cộng lại là người dùng online.”** Không. Nhiều bản sao/session cho cùng user và sessions idle làm số này sai.

**“Node readiness HTTP=200 chứng minh session transfer hoàn tất.”** Không. Replication readiness cần thiết kế và kiểm tra riêng.

**“One-backup luôn an toàn khi hai nodes chết.”** Không nếu primary và đúng backup hỏng gần nhau hoặc backup chưa nhận update.

**“Đặt maxActiveSessions tăng sẽ giải quyết mất session.”** Có thể che saturation và tăng heap; phải phân biệt capacity với replication correctness.

**“State transfer khi node join không ảnh hưởng tail latency.”** Có thể tạo burst serialization/network/GC; cần test cùng tải thật.

**“Rolling deployment chỉ cần cùng serialVersionUID.”** Không. Type/field và ý nghĩa nghiệp vụ còn phải tương thích hai chiều.

**“Không cần test production-like payload vì mọi session đều nhỏ.”** Phân bố session size có long tail, một số session lớn chi phối memory/network.

**“Có một lần failover thành công nghĩa là RPO bằng zero.”** Không. Failure windows hiếm cần repeated fault injection có giới hạn và so sánh revisions.

**“Dùng Redis/external session store thì tự có strong consistency.”** Không. Framework read-modify-write và consistency/replication của store vẫn phải được thiết kế.

**“Session replication thay thế database cho checkout.”** Không. Đơn hàng, thanh toán và inventory cần authoritative transactional state, retries/idempotency.

**“Replication channel có dữ liệu serialize nên tự an toàn khi đi trên mạng.”** Serialization không mã hóa; cluster ports và membership cần trust boundary/TLS khi cần.

**“Nếu không có NotSerializableException thì session đã replicate đúng.”** Có thể replication bị lọc, async lag, class version mismatch hoặc client routed sai.

**“Chỉ cần sửa timeout cluster để giải quyết mọi failover lỗi.”** Root cause có thể là LB stickiness, data model, serialization, backup placement hoặc network partition.

## 27. Checklist production: chi phí mạng, bộ nhớ và consistency

### 27.1. Mục tiêu và kiến trúc

- [ ] Đã xác định ứng dụng nào thực sự cần HttpSession và giá trị nào có thể stateless.
- [ ] Có session RPO/RTO và business acceptance criteria cho mất/stale state.
- [ ] Phân biệt session continuity với correctness của cart/checkout/auth.
- [ ] Chọn DeltaManager, BackupManager, persistence/external store hoặc stateless theo workload.
- [ ] Ghi chính xác topology LB/Ingress → Tomcat nodes → database/session store.
- [ ] Định nghĩa behavior khi một node chết, hai nodes chết, partition và restart.
- [ ] Có strategy cho request retry và non-idempotent business actions.

### 27.2. Tomcat cluster và cấu hình

- [ ] Cluster Manager thực sự có hiệu lực với Context được đánh dấu distributable.
- [ ] Mọi node có Host/Context/Manager configs và class versions tương thích.
- [ ] jvmRoute được đặt duy nhất và tương thích routing/affinity policy của LB nếu sử dụng.
- [ ] Membership và Receiver/Sender dùng địa chỉ/ports phù hợp; không expose public.
- [ ] Các nodes được nhận diện đúng trong JMX/logs, có cảnh báo membership churn.
- [ ] Chọn send/ACK mode có chủ đích, đọc đúng channelSendOptions/mapSendOptions.
- [ ] ReplicationValve không bỏ lọc những requests có session mutation.
- [ ] SessionAttributeNameFilter/ValueClassNameFilter không vô tình loại attributes quan trọng.
- [ ] Cơ chế TLS/cluster network isolation đáp ứng threat model và version Tomcat.
- [ ] Không bật FarmWarDeployer/management features không cần thiết.

### 27.3. Session data model và serialization

- [ ] Session giữ DTO/ID nhỏ, không chứa Connection, DataSource, threads, streams hoặc large buffers.
- [ ] Session attributes cần replicate có Serializable object graph tương thích.
- [ ] Không có code mutate object in-place mà không được manager nhận diện theo policy.
- [ ] serialVersionUID, class names, enum values và schema có migration/compatibility plan.
- [ ] Có test mixed WAR versions cả chiều forward và rollback.
- [ ] Không đưa credentials/private data không cần thiết vào serialized session.
- [ ] Có quota/session-size monitoring cho p95/p99 và outliers.
- [ ] Không dùng HttpSession làm nguồn chân lý cho business state giao dịch.
- [ ] Có idempotency/concurrency control cho checkout/payment/inventory updates.

### 27.4. Capacity mạng và memory

- [ ] Đo session count S, live heap H và serialized delta payload D bằng dữ liệu thật đã được phép.
- [ ] Đo mutation rate f, không suy từ HTTP RPS.
- [ ] Ước lượng N-1 fan-out của DeltaManager và one-backup traffic của BackupManager.
- [ ] Xem state transfer bursts khi node join, không chỉ steady-state bandwidth.
- [ ] Có session per-node memory/GC metrics và margin cho transient buffers/queues.
- [ ] Capacity plan tính theo **worst loaded node**, không chỉ trung bình cluster.
- [ ] Có alerts khi replication queue/ACK delays, send failures hoặc member churn tăng.
- [ ] Test với tail session sizes, concurrent tabs, slow network và failover.
- [ ] Memory limit/cgroup, -Xmx, metaspace/direct/native headroom đủ cho worst-case.
- [ ] Không để scale-out vô hạn làm tăng tổng replication cost ngoài budget.

### 27.5. Consistency và security

- [ ] Định nghĩa yêu cầu read-your-writes/monotonic reads khi failover.
- [ ] Đã test stale revision window ở async/sync modes.
- [ ] Đã test concurrent writes trên cùng node và cross-node.
- [ ] Đã test logout/revocation khi replication lag/partition.
- [ ] Cập nhật quyền nhạy cảm có authoritative validation ngoài eventual session copy.
- [ ] Session IDs/cookies được bảo vệ bằng HTTPS/cookie flags/rotation theo policy.
- [ ] Không log raw JSESSIONID hoặc secret session attributes.
- [ ] Replication channel, membership và config secrets được phân quyền/audit.
- [ ] Session lifecycle listeners không gây duplicate non-idempotent business side effects.

### 27.6. Kiểm thử và vận hành

- [ ] Graceful drain và abrupt crash tests thực hiện trên staging.
- [ ] Test primary fail, backup fail, node join, AZ/network partition theo mức được phép.
- [ ] Có đo session continuity outcome, không chỉ kiểm tra HTTP 200.
- [ ] Có test NotSerializableException, InvalidClassException và filtering.
- [ ] Có test session mutation không setAttribute và request concurrency.
- [ ] Có test rolling deployments với version mismatch và rollback.
- [ ] Có dashboard LB/HTTP, Tomcat session/JVM, channel metrics, network và DB.
- [ ] Có SLI cho cart/auth continuity và runbook theo từng failure class.
- [ ] Có deployment annotations, request IDs/traces và logs đúng quyền.
- [ ] Có rollback plan cho Manager, channel, LB routes và serialized state migration.

## 28. Tài liệu tham khảo chính thức

- [Apache Tomcat 10.1 — Clustering/Session Replication How-To](https://tomcat.apache.org/tomcat-10.1-doc/cluster-howto.html): lựa chọn DeltaManager/BackupManager, topology, channel, membership, replication, send options, failover và JMX.
- [Apache Tomcat 10.1 — Cluster Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/cluster.html): SimpleTcpCluster, Channel, Valve, Deployer, cluster membership và bảo mật/TLS.
- [Apache Tomcat 10.1 — Cluster Manager](https://tomcat.apache.org/tomcat-10.1-doc/config/cluster-manager.html): template Manager, DeltaManager vs BackupManager, attribute filters và state transfer.
- [Apache Tomcat 10.1 — Cluster Valve](https://tomcat.apache.org/tomcat-10.1-doc/config/cluster-valve.html): ReplicationValve, request-boundary replication và cấu hình filter.
- [Apache Tomcat 10.1 — Cluster Channel](https://tomcat.apache.org/tomcat-10.1-doc/config/cluster-channel.html): Apache Tribes channel, sender/receiver, membership và interceptors.
- [Apache Tomcat 10.1 — Cluster Interceptor](https://tomcat.apache.org/tomcat-10.1-doc/config/cluster-interceptor.html): interceptor chain và kênh truyền.
- [Apache Tomcat 10.1 — The Manager Component](https://tomcat.apache.org/tomcat-10.1-doc/config/manager.html): StandardManager, PersistentManager và session attribute serialization policy.
- [Apache Tomcat 10.1 — Load Balancer How-To](https://tomcat.apache.org/tomcat-10.1-doc/balancer-howto.html): load balancing, affinity và backend routing trong tài liệu Tomcat.
- [Apache Tomcat 10.1 — Class Loader How-To](https://tomcat.apache.org/tomcat-10.1-doc/class-loader-howto.html): cách Tomcat nạp classes theo WAR và classloader isolation.
- [Apache Tomcat 10.1 — DeltaManager Javadoc](https://tomcat.apache.org/tomcat-10.1-doc/api/org/apache/catalina/ha/session/DeltaManager.html): session delta replication implementation.
- [Apache Tomcat 10.1 — BackupManager Javadoc](https://tomcat.apache.org/tomcat-10.1-doc/api/org/apache/catalina/ha/session/BackupManager.html): primary/backup replicated map.
- [Apache Tomcat 10.1 — PersistentManager Javadoc](https://tomcat.apache.org/tomcat-10.1-doc/api/org/apache/catalina/session/PersistentManager.html): session persistence với Store.
- [Jakarta Servlet 6.0 Specification](https://jakarta.ee/specifications/servlet/6.0/): HttpSession, distributable applications, session lifecycle và concurrency.
- [Jakarta Servlet 6.0 API — HttpSession](https://jakarta.ee/specifications/servlet/6.0/apidocs/jakarta.servlet/jakarta/servlet/http/HttpSession): contract API session attributes, invalidate và timeout.
- [Java SE — Serializable](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/io/Serializable.html): Java object serialization và phiên bản class.
- [Java SE — Object Serialization Specification](https://docs.oracle.com/en/java/javase/21/docs/specs/serialization/index.html): object graph, serialVersionUID và tương thích serialized form.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): bảo vệ session identifier, cookie và session lifecycle.

Những tài liệu này phục vụ việc học các cơ chế và thuộc tính; đặc biệt, các flags và cấu hình mặc định có thể đổi giữa Tomcat 9, 10.1, 11 và những phiên bản JDK khác nhau. Các công thức trong bài là **mô hình sizing** cần được thay bằng dữ liệu đo trên traffic, Manager và cluster topology thực tế. Không sử dụng network fault injection, session credential thật hoặc file dumps có dữ liệu người dùng trong môi trường không được cấp phép.

**Kết luận:** Session replication của Tomcat giúp duy trì một phần trạng thái khi node ngừng hoạt động, nhưng đánh đổi bằng **chi phí network fan-out, bộ nhớ cho replicas, serialization/GC và một cửa sổ consistency khi requests hoặc cluster membership thay đổi**. DeltaManager phù hợp hơn với cluster nhỏ nhờ all-to-all; BackupManager giảm số bản sao bằng chiến lược một backup; những hệ có nhiều node hoặc yêu cầu giao dịch mạnh có thể cần external session store hay authoritative database thay vì nhân bản business state trong HttpSession. Thiết kế tốt phải bắt đầu từ session RPO/RTO và dữ liệu thật, dùng DTO nhỏ/serializable, test cả concurrent requests và failover đột ngột, bảo vệ replication channel, đo p99/memory/network, và không nhầm HTTP 200 hay ACK của channel với transactional correctness.
