# Session trong triển khai song song và nâng cấp ứng dụng

Khi nâng cấp một ứng dụng Java web chạy trên Apache Tomcat, đội vận hành thường muốn đưa mã nguồn mới vào phục vụ mà không buộc mọi người dùng đang đăng nhập phải mất phiên làm việc. Tomcat có cơ chế **parallel deployment**: nhiều phiên bản của cùng một web application có thể cùng tồn tại dưới **một context path**, trong khi session đang hoạt động tiếp tục được định tuyến tới phiên bản đã tạo hoặc đang quản lý session đó. Những request chưa gắn với session hợp lệ thường đi tới phiên bản mới nhất.

Đây là một cơ chế hỗ trợ chuyển đổi phiên bản trong **một Host của Tomcat**, không phải giải pháp zero-downtime, session migration hoặc high availability hoàn chỉnh. Khi có nhiều node Tomcat sau load balancer, mỗi node còn có Session Manager, bộ nhớ JVM, trạng thái triển khai và cách định tuyến riêng. Bài học này tập trung vào quan hệ giữa `HttpSession`, `JSESSIONID`, tên WAR có version, Webapp ClassLoader, quản lý phiên bản cũ và quy trình nâng cấp an toàn cho production.

## 1. Bài toán: nâng cấp mà không cắt ngang phiên người dùng

Giả sử `/shop` đang phục vụ phiên bản v1. Người dùng A đã đăng nhập và có giỏ hàng trong `HttpSession`. Đội phát triển phát hành v2 để sửa luồng thanh toán. Nếu thay thế toàn bộ WAR rồi khởi động lại Context ngay, session của A có thể bị mất, không thể deserialize hoặc phải xử lý lại theo cơ chế persistence của hệ thống.

Với parallel deployment, cùng lúc Tomcat có thể giữ:

```text
Tomcat Host: shop.example.com
└── context path /shop
    ├── /shop##20261128-01  -> ứng dụng v1, quản lý session cũ
    └── /shop##20261128-02  -> ứng dụng v2, tiếp nhận session mới
```

Cả hai bản đều được truy cập qua URL như `https://shop.example.com/shop/cart`; người dùng **không** thêm `##version` vào URL. Tomcat chọn phiên bản Context dựa trên thông tin request và session hiện có. Khi các session cũ hết hạn hoặc người dùng chuyển sang phiên mới, đội vận hành có thể đưa phiên bản cũ ra khỏi hệ thống.

Mục tiêu thực tế là **giảm gián đoạn khi nâng cấp**. Nếu v1 tồn tại rất lâu do session không hết hạn hoặc có người dùng liên tục hoạt động, không thể giả định rằng vài phút sau deploy sẽ có thể xóa nó mà không ảnh hưởng ai.

## 2. `HttpSession` và Session Manager thuộc một Context

Servlet API định nghĩa `HttpSession` và các thao tác như `getAttribute()`, `setAttribute()`, `invalidate()`, `getId()` và `getMaxInactiveInterval()`. Tomcat quản lý dữ liệu phiên thông qua **Manager** gắn với web application Context. Khi parallel deployment, mỗi phiên bản được triển khai thành một Context riêng với vòng đời, Webapp ClassLoader và Session Manager riêng.

| Thành phần | Phiên bản v1 | Phiên bản v2 |
|---|---|---|
| URL context path phía browser | `/shop` | `/shop` |
| Context version của Tomcat | `20261128-01` | `20261128-02` |
| Webapp ClassLoader | Loader v1 | Loader v2 |
| Servlet, Filter, Listener | Đối tượng của v1 | Đối tượng của v2 |
| Session Manager | Manager v1 | Manager v2 |
| Session attribute trong RAM | Thuộc phiên v1 | Thuộc phiên v2 |

**Quan trọng:** hai bản cùng context path không có nghĩa chúng dùng chung một `HttpSession` object hoặc chia sẻ trực tiếp các attribute trong RAM. Cơ chế định tuyến giữ người dùng tới Context phù hợp; nó **không tự sao chép giỏ hàng hay đối tượng Java từ Session Manager v1 sang v2**.

Nếu hệ thống lưu dữ liệu quan trọng trong database hoặc một external session store, những tài nguyên đó có vòng đời riêng. Chúng vẫn cần quy tắc phân quyền, schema và versioning để hai bản ứng dụng truy cập an toàn.

## 3. Tên WAR có `##version`: cơ chế triển khai song song

Tomcat nhận diện version từ quy tắc đặt tên artifact, ví dụ:

```text
CATALINA_BASE/webapps/
├── shop##20261128-01.war
└── shop##20261128-02.war
```

Tomcat triển khai chúng như hai phiên bản của ứng dụng có context path `/shop`. Tên version sau `##` là **deployment version**, không phải URL path. Với ứng dụng ở root context, tên thường có dạng `ROOT##20261128-01.war` và `ROOT##20261128-02.war`.

Nên dùng quy ước tên version nhất quán và có thứ tự rõ ràng, chẳng hạn timestamp/build sequence được chuẩn hóa, vì Tomcat dùng thứ tự version để quyết định phiên bản mới nhất. Không đổi từ tên có số 0 ở đầu sang tên không cùng chuẩn nếu chưa xác minh cách phiên bản Tomcat đang chạy so sánh version.

**Không nên** vừa dùng tên `shop.war`, vừa thêm `shop##20261128-02.war` mà không xác định chính sách phiên bản mặc định và nguồn deployment đang có. Sự tồn tại của Context descriptor hoặc `docBase` bên ngoài `appBase` cũng có thể ảnh hưởng đến cách Tomcat nhận diện artifact. Hãy kiểm tra danh sách Context thực tế sau khi triển khai.

## 4. Tomcat chọn phiên bản nào cho một request?

Với parallel deployment trong cùng Host, Tomcat về nguyên tắc tìm phiên bản có **session hợp lệ khớp ID request gửi tới**. Nếu không tìm được phiên bản có session tương ứng, request được đưa tới phiên bản mới nhất phù hợp.

```mermaid
flowchart TD
    R[Request tới /shop] --> I{Có session ID được gửi tới?}
    I -->|Không| N[Chọn phiên bản mới nhất: v2]
    I -->|Có| S{Session ID còn hoạt động trong Manager của phiên bản nào?}
    S -->|v1| V1[Chuyển tới Context v1]
    S -->|v2| V2[Chuyển tới Context v2]
    S -->|Không khớp| N
    V1 --> A[Servlet v1 xử lý]
    V2 --> B[Servlet v2 xử lý]
    N --> B
```

Ví dụ:

| Tình huống | Phiên bản được chọn (điển hình) | Lý do |
|---|---|---|
| Người dùng mới chưa có `JSESSIONID` | v2 | Chưa có session để gắn với v1 |
| Người dùng A có session hợp lệ trong Manager v1 | v1 | Cần duy trì phiên đã có |
| Người dùng B tạo session sau khi v2 được triển khai | v2 | Session mới thuộc Context mới |
| Browser gửi ID cũ nhưng phiên đã hết hạn hoặc không tồn tại trên node | v2 | Không tìm được session hợp lệ để giữ về v1 |
| Người dùng logout và sau đó mở phiên mới | Thường v2 | Session cũ bị invalidate; session mới được tạo ở phiên bản hiện hành |

Đây là mô hình vận hành cho một Host và một tập phiên bản được Tomcat quản lý. Ở môi trường nhiều node, **request phải tới đúng node hoặc node phải có trạng thái session thích hợp** thì Tomcat trên node đó mới tìm thấy ID. Không suy từ cơ chế parallel deployment một node ra hành vi cluster mà chưa thiết kế sticky session hoặc replication.

## 5. Timeline nâng cấp từ v1 sang v2

```mermaid
sequenceDiagram
    participant A as Browser A (session v1)
    participant B as Browser B (chưa có session)
    participant T as Tomcat Host /shop
    participant V1 as Context v1
    participant V2 as Context v2

    A->>T: Request có JSESSIONID của v1
    T->>V1: Chọn v1 theo session
    V1-->>A: Response của v1
    Note over T: Deploy thêm shop##v2.war
    B->>T: Request mới, chưa có session
    T->>V2: Chọn phiên bản mới nhất v2
    V2-->>B: Response của v2, tạo session v2 nếu cần
    A->>T: Request tiếp theo, ID v1 vẫn hợp lệ
    T->>V1: Tiếp tục xử lý bằng v1
    V1-->>A: Response của v1
    Note over T: Khi session v1 hết hạn/được đóng, có thể retire v1
```

Quy tắc có ích là **người dùng cũ có xu hướng ở lại v1, người dùng mới đi vào v2**. Đây không phải tách traffic theo tỷ lệ canary định sẵn như 5%/95%. Nếu 80% người dùng còn session v1, phần lớn request có session có thể tiếp tục chạy v1 dù v2 đã được cài đặt.

Mức độ dịch chuyển traffic phụ thuộc tỷ lệ phiên cũ còn sống, timeout, hoạt động người dùng, cách login/logout và các request không dùng session. Cần quan sát thực tế trước khi lập lịch ngắt v1.

## 6. Vai trò của cookie `JSESSIONID`

Browser thường chỉ thấy một cookie session có tên `JSESSIONID` và `Path` gắn với `/shop`. Cookie mang **ID**, không mang version của Context hay object session.

Ví dụ HTTP đã rút gọn:

```http
HTTP/1.1 200 OK
Set-Cookie: JSESSIONID=<opaque-id>; Path=/shop; Secure; HttpOnly; SameSite=Lax
```

Request tiếp theo:

```http
GET /shop/cart HTTP/1.1
Host: shop.example.com
Cookie: JSESSIONID=<opaque-id>
```

Tomcat dùng ID đó để xác định phiên bản có session phù hợp. **Không cần** đặt hai cookie tên `JSESSIONID_v1` và `JSESSIONID_v2`, không bắt browser gọi `/shop##v2` và không dựa vào cấu trúc chuỗi ID để đoán version.

Nếu app đang ở sau reverse proxy, hãy kiểm tra `Path`, `Domain`, `Secure` và `SameSite` trong `Set-Cookie` thực tế. Một lần rewrite cookie sai ở proxy có thể khiến browser ngừng gửi lại ID; Tomcat sẽ coi request không có session hợp lệ và chọn bản mới nhất, dẫn tới hiện tượng người dùng bị chuyển phiên bản bất ngờ.

## 7. Session hợp lệ không đồng nghĩa trạng thái đăng nhập hợp lệ

Một `HttpSession` có thể tồn tại mà người dùng chưa đăng nhập. Ứng dụng hoặc security framework quyết định trạng thái xác thực và quyền truy cập. Tomcat dùng session ID để tìm phiên nhưng không thay cho authentication/authorization.

Các tình huống cần phân biệt:

- Session vô danh của v1 vẫn tồn tại: request có thể tiếp tục vào v1 dù chưa login.
- Người dùng login trên v1: các request sau thường vẫn vào v1 nếu ID còn hợp lệ.
- `changeSessionId()` được gọi khi login: ID được xoay trong cùng session đang hoạt động; Context tiếp tục quản lý session đó theo cơ chế container.
- `invalidate()` khi logout: session v1 kết thúc; request tiếp theo không còn ID hợp lệ có thể đi đến v2.
- Browser giữ cookie cũ sau timeout: ID không còn ánh xạ đến Manager v1, nên không bảo đảm vào v1.

Đừng cố ép người dùng sang v2 bằng cách sửa `JSESSIONID` ở browser. Đó là bearer token nhạy cảm, và đổi cookie tùy tiện không tạo dữ liệu session tương ứng trong Manager v2. Muốn chuyển người dùng cần chiến lược nâng cấp phiên có kiểm soát hoặc chấp nhận một lần đăng nhập/khởi tạo lại session.

## 8. `getSession(false)` và nguy cơ tạo session ngoài ý muốn

Trong môi trường parallel deployment, một ứng dụng tạo session cho mọi request vô danh có thể giữ người dùng ở phiên bản cũ lâu hơn dự kiến. Khi một URL công khai, health endpoint hoặc ảnh tĩnh làm phát sinh `getSession(true)` không cần thiết, số lượng session tăng mà không mang giá trị nghiệp vụ.

Ví dụ kiểm tra session hiện có mà không tạo mới:

```java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpSession;

public boolean hasActiveCart(HttpServletRequest request) {
    HttpSession session = request.getSession(false);
    return session != null && session.getAttribute("cartId") != null;
}
```

Chỉ gọi `getSession(true)` khi tính năng thực sự cần lưu trạng thái. Với JSP hoặc framework, cần kiểm tra cơ chế tạo session mặc định của chúng; không chỉ tìm lời gọi `getSession()` trong Servlet tự viết.

Tuy nhiên, **không nên vô hiệu hóa session bừa bãi** nếu authentication framework sử dụng nó. Mục tiêu là tránh session không cần thiết, không phải phá luồng bảo mật của ứng dụng.

## 9. Vì sao session không tự di chuyển từ v1 sang v2?

Manager của v1 giữ object session và các attribute trong không gian ứng dụng v1. Manager của v2 có thể sử dụng Webapp ClassLoader khác và class model khác. Tomcat parallel deployment không tự lấy object của Manager v1 rồi nhét vào Manager v2 khi người dùng gửi request.

Ví dụ v1 lưu:

```java
HttpSession session = request.getSession(true);
session.setAttribute("cart", new CartV1(items));
```

V2 có thể định nghĩa `CartV2` với cấu trúc dữ liệu hoặc invariant mới. Chuyển trực tiếp object `CartV1` qua ranh giới classloader có thể gây lỗi class identity, serialization hoặc nghiệp vụ. Dù hai class cùng tên và bytecode gần giống, chúng vẫn có thể được định nghĩa bởi hai classloader khác nhau.

Vì vậy, muốn duy trì trạng thái qua phiên bản cần một trong các cách:

1. Giữ request của session cũ tại v1 cho tới khi session kết thúc.
2. Lưu trạng thái nghiệp vụ bền vững ở database/object storage và chỉ giữ ID tham chiếu trong session.
3. Thiết kế session persistence/replication hoặc external session store với format, version và cơ chế migration tương thích.
4. Chấp nhận logout hoặc tạo phiên mới theo quy trình đã thông báo nếu nâng cấp không tương thích.

Không mặc định mọi phương án tương đương. Dùng external store vẫn đòi hỏi serializer, key namespace, TTL, idempotency và các quy tắc đọc/ghi an toàn giữa hai phiên bản.

## 10. Webapp ClassLoader của mỗi version khác nhau

Với `shop##v1.war` và `shop##v2.war`, Tomcat thường tạo một Webapp ClassLoader riêng cho từng Context version. Ví dụ cùng tên class:

```text
shop v1: (com.example.shop.Cart, WebappClassLoader v1)
shop v2: (com.example.shop.Cart, WebappClassLoader v2)
```

Chúng là hai runtime type khác nhau dù Java source hoặc class name có thể giống nhau. Hệ quả:

- Trạng thái `static` thuộc WAR v1 không tự dùng chung với WAR v2.
- Bean singleton của Spring v1 không phải bean singleton của v2.
- Cache trong heap của từng Context không tự đồng bộ.
- Thread/Executor của v1 phải kết thúc khi Context v1 bị undeploy.
- Một session object serialized ở v1 có thể không deserialize được ở v2 nếu model thay đổi.

Ngược lại, hai version vẫn có thể cùng dùng một thư viện cấp Common ClassLoader, `System` properties, datasource hoặc file system. Nếu một singleton ở Common giữ object của version cũ, nó có thể gây leak hoặc chia sẻ trạng thái ngoài ý muốn. Parallel deployment không biến các version thành những JVM độc lập.

## 11. Tương thích dữ liệu khi v1 và v2 cùng chạy

Trong khoảng chuyển đổi, cả hai bản có thể đồng thời truy cập cùng database và dịch vụ phụ thuộc. Do đó, tương thích **data contract** thường quan trọng hơn việc WAR mới tự khởi động thành công.

Ví dụ v2 cần thêm trường `discount_policy` cho đơn hàng. Nếu migration xóa cột mà v1 còn đọc, người dùng giữ session v1 sẽ gặp lỗi dù phiên bản mới phục vụ người dùng mới bình thường.

Một chiến lược phổ biến là **expand–migrate–contract**:

1. **Expand:** bổ sung cột, bảng hoặc API mới theo cách v1 vẫn hoạt động.
2. **Deploy v2:** v1 và v2 cùng đọc/ghi theo contract tương thích.
3. **Migrate:** chuyển dữ liệu cũ sang format mới khi cần, với job có kiểm soát.
4. **Retire v1:** đợi phiên cũ kết thúc và đưa v1 ra khỏi traffic.
5. **Contract:** chỉ sau đó mới xóa trường, API hoặc schema mà v1 vẫn sử dụng.

Không thể cam kết rollback về v1 nếu v2 đã ghi dữ liệu theo format mà v1 không hiểu. Một kế hoạch rollback hợp lệ phải bao gồm schema, queue message, cache key, session serialization và cách ứng dụng xử lý dữ liệu được tạo bởi phiên bản mới.

## 12. Session attribute nào nên đưa vào session?

Giữ session nhỏ và ít phụ thuộc vào class implementation giúp nâng cấp thuận lợi hơn:

| Kiểu dữ liệu | Trong `HttpSession`? | Nhận xét |
|---|---|---|
| User ID, cart ID, locale | Có thể phù hợp | Dữ liệu nhỏ, rõ nghĩa, có thể truy vấn lại từ hệ thống nguồn |
| Trạng thái đăng nhập do security framework quản lý | Theo framework | Không tự can thiệp format nếu chưa hiểu contract |
| Giỏ hàng đầy đủ gồm object JPA/Hibernate | Thường không nên | Object graph lớn, lazy proxy và dependency vào version class |
| `HttpServletRequest`, `HttpServletResponse` | Không | Chỉ hợp lệ theo vòng đời request |
| JDBC Connection, transaction, EntityManager | Không | Tài nguyên không phù hợp lưu qua request và khó serialize |
| Executor, thread, callback hoặc classloader | Không | Dễ gây leak và xung đột khi retire version |
| Secret/token dài hạn chưa được bảo vệ | Không nên | Tăng rủi ro khi session bị chiếm hoặc log/serialize sai |

Lưu một `cartId` thay vì cả `Cart` object cho phép v1 và v2 cùng truy cập database theo giao diện ổn định hơn. Khi dùng Session Manager có replication/persistence, attribute còn phải tương thích với cơ chế serialization và các ràng buộc của Manager đó.

## 13. Parallel deployment khác rolling deployment

Hai thuật ngữ này thường bị nhầm:

| Tiêu chí | Tomcat parallel deployment | Rolling deployment qua nhiều node |
|---|---|---|
| Đơn vị chính | Nhiều Context version dưới một Host | Nhiều Tomcat instance/pod/node |
| Cách route session | Tomcat tìm Manager có ID phù hợp trong các Context version | Load balancer, sticky affinity và session sharing quyết định node |
| Mức cô lập | Cùng JVM, khác Webapp ClassLoader/Context | Có thể khác JVM/process/container |
| Session cũ | Tiếp tục dùng version cũ nếu còn session hợp lệ | Cần chính sách giữ/di chuyển phiên khi node bị thay |
| Rủi ro tài nguyên | Hai phiên bản cạnh tranh heap, CPU và thread trong cùng JVM | Nhiều instance có thể tăng/giảm capacity theo rollout |
| Rollback | Giữ version cũ trong Host, nhưng cần xác minh session routing | Chuyển traffic về pool/instance cũ theo chính sách |

Chúng có thể kết hợp, nhưng **không tự thay thế nhau**. Một cụm Kubernetes rolling update chỉ chạy một WAR/version trong mỗi pod vẫn là rolling deployment, không phải Tomcat parallel deployment trên từng pod.

## 14. Hai lớp định tuyến khi có load balancer

Giả sử có hai node Tomcat A và B, mỗi node triển khai v1 và v2:

```mermaid
flowchart TD
    C[Browser + JSESSIONID] --> LB[Load Balancer]
    LB --> A[Tomcat Node A]
    LB --> B[Tomcat Node B]
    A --> A1[Context /shop v1 + Manager A1]
    A --> A2[Context /shop v2 + Manager A2]
    B --> B1[Context /shop v1 + Manager B1]
    B --> B2[Context /shop v2 + Manager B2]
```

Có **hai quyết định khác nhau**:

1. **Load balancer chọn node:** sticky cookie, route hoặc chính sách cân bằng tải.
2. **Tomcat trên node đó chọn Context version:** dựa trên ID và các session mà các Manager của node biết.

Nếu session v1 chỉ nằm trong RAM của node A, request bị chuyển sang B có thể không tìm thấy ID ở Manager B1. Khi đó Tomcat B có thể chọn phiên bản mới nhất và tạo session mới, khiến người dùng thấy mất giỏ hàng hoặc đăng nhập dù WAR v1 vẫn tồn tại trên B.

Hướng khắc phục cần chọn từ kiến trúc: sticky session, Tomcat clustering/replication, external session store hoặc cơ chế stateless phù hợp. Sticky routing giúp giảm việc chuyển node, nhưng không tự bảo đảm giữ session nếu node A chết. Cần kiểm thử failover, timeout và trạng thái khi một node đang nâng cấp.

## 15. `jvmRoute` không phải phiên bản ứng dụng

Tomcat có thể sử dụng cấu hình `jvmRoute` ở Engine để hỗ trợ session affinity trong một số kiến trúc. Session ID có thể mang hậu tố route như:

```text
JSESSIONID=<opaque-id>.nodeA
```

Hậu tố `nodeA` (nếu được bật) giúp thiết bị định tuyến nhận diện node, không có nghĩa request phải tới Context `shop##nodeA`. **Node route** và **Context version** là hai khái niệm riêng. Không dùng string parsing của `JSESSIONID` trong logic ứng dụng để suy ra server, phiên bản hoặc quyền của người dùng.

Trong một số cơ chế failover, route có thể được thay đổi khi session được phục hồi trên node khác; cách thực hiện phụ thuộc cấu hình Tomcat, load balancer và Session Manager. Hãy xác minh kết quả thay vì dựa vào format ID như một API ổn định.

## 16. Parallel deployment không bảo đảm zero downtime

Dù v1 và v2 cùng chạy, vẫn có những điểm gián đoạn tiềm ẩn:

- Khi deploy v2, container phải nạp class, framework, bean, connection pool và có thể chạy migration.
- Nếu hai phiên bản cùng một JVM làm tăng heap, GC hoặc thread, hiệu năng của cả v1 có thể giảm.
- Nếu cùng backend thay đổi không tương thích, session v1 có thể lỗi mà không có thao tác undeploy nào.
- Khi node bị restart, các session chỉ nằm trong RAM có thể mất.
- Khi xóa v1 quá sớm, client vẫn mang ID v1 nhưng không còn Manager xử lý.
- Async, WebSocket hoặc SSE kết nối dài có thể có lifecycle khác request HTTP ngắn.

Muốn giảm downtime trong production nên phối hợp readiness check, capacity planning, health check, deployment slot/instance riêng, timeout cho request dài và kế hoạch rollback. Parallel deployment là **một cơ chế chuyển tiếp session**, không phải một SLA bảo đảm không gián đoạn.

## 17. Capacity planning: hai phiên bản cùng tiêu thụ tài nguyên

Khi v1 chưa retire và v2 đã hoạt động, Tomcat có thể cần giữ hai bộ:

- Webapp ClassLoader, class metadata và nhiều thư viện riêng.
- Servlet/Filter/Listener instance và framework application context.
- Cache trong heap, thread nền và scheduler nếu ứng dụng tạo.
- Connection pool hoặc các kết nối backend theo từng Context.
- Session Manager cùng dữ liệu session tương ứng.

Ví dụ, nếu mỗi phiên bản dùng datasource pool tối đa 40 kết nối, deploy song song có thể tăng khả năng mở kết nối lên khoảng 80 **trên mỗi JVM**, chưa kể phiên bản khác hoặc resource chung. Không được tự cộng mọi giá trị nếu pool được chia sẻ qua JNDI cấp container; phải xác định chính xác owner của từng pool.

Theo dõi heap, Metaspace, GC pause, `currentThreadsBusy`, số thread nền, connection pool, số session và CPU khi cả hai version chạy. Benchmark chỉ một version không đủ để chứng minh instance có đủ headroom trong giai đoạn song song.

## 18. Quy trình phát hành v2 bằng parallel deployment

Một quy trình tham khảo cho một Host:

1. **Chuẩn bị:** build `shop##20261128-02.war` và ghi checksum/build ID; xác nhận v1 đang chạy từ `shop##20261128-01.war`.
2. **Kiểm tra tương thích:** xác nhận v1 và v2 có thể dùng chung database schema, API phụ thuộc và queue message.
3. **Đánh giá tài nguyên:** bảo đảm JVM đủ headroom để hai Context và hai tập session cùng tồn tại.
4. **Stage artifact:** đưa WAR mới vào nơi staging và xác thực checksum, quyền file, cấu hình bảo mật.
5. **Deploy phiên mới:** triển khai WAR đã hoàn chỉnh với version tăng theo quy ước; không ghi đè WAR v1.
6. **Kiểm tra startup:** đọc log Context v2, xác nhận JNDI/resource/secret, health endpoint và build ID.
7. **Kiểm thử session:** client mới tới v2; client có session hợp lệ ở v1 tiếp tục vào v1.
8. **Quan sát:** theo dõi request, lỗi, latency, session count và backend dependency của từng version.
9. **Chờ/điều phối session cũ:** để session v1 hết hạn/đăng xuất hoặc thực hiện chuyển tiếp có kế hoạch.
10. **Retire v1:** chỉ khi đạt tiêu chí an toàn, undeploy đúng version cũ và theo dõi lỗi sau retire.

Trong cluster, lặp lại quy trình theo kế hoạch cho từng node. Không để một số node không hề có v2 rồi vẫn kỳ vọng người dùng mới luôn vào v2. Mọi node phục vụ traffic cần có bộ version/capacity phù hợp với chiến lược rollout.

## 19. Quản lý version và Context qua Tomcat Manager

Tomcat Manager text API có thể hỗ trợ quan sát hoặc triển khai các Context. Ví dụ truy vấn danh sách ứng dụng trên một instance:

```bash
curl --fail --silent --show-error \
  --user "$TOMCAT_USER:$TOMCAT_PASSWORD" \
  "https://tomcat-admin.example.internal/manager/text/list"
```

Với parallel deployment, nhiều Context version có thể được liệt kê cho cùng context path theo cách trình bày của phiên bản Manager. Khi thao tác theo version qua Manager, API có thể sử dụng `path` kết hợp `version`; cần kiểm tra cú pháp trên bản Tomcat đang vận hành và xác nhận lệnh chỉ tác động đúng phiên bản.

Ví dụ minh họa ý tưởng **undeploy có version cụ thể**, chỉ dùng sau khi đã kiểm tra session và có phương án rollback:

```bash
curl --fail --silent --show-error \
  --user "$TOMCAT_USER:$TOMCAT_PASSWORD" \
  "https://tomcat-admin.example.internal/manager/text/undeploy?path=/shop&version=20261128-01"
```

Manager là API đặc quyền, thường cần role `manager-script` cho text interface. Bảo vệ nó bằng HTTPS, network allowlist, secret store và audit log; không mở công khai để vận hành hàng ngày. Không đưa mật khẩu trực tiếp vào command được commit hoặc báo cáo chạy lệnh.

Lệnh undeploy có thể xóa artifact do Manager quản lý trong `appBase` tùy cách deploy. Không thực thi trước khi biết `docBase`, backup và dữ liệu nghiệp vụ nằm ở đâu. Không coi việc app không còn request trong vài giây là bằng chứng có thể xóa an toàn.

## 20. Khi nào có thể gỡ phiên bản cũ?

Một version cũ chỉ nên được retire khi các điều kiện vận hành được thỏa mãn:

- Không còn session active cần duy trì ở version đó, hoặc đã có chính sách bắt buộc kết thúc/di chuyển session được phê duyệt.
- Không còn request dài hoặc kết nối/async task cần phục vụ.
- Background worker/consumer của version đó không còn sở hữu job chưa hoàn tất hoặc có khả năng tiếp tục an toàn.
- V2 đã qua kiểm tra chức năng, bảo mật, hiệu năng và phụ thuộc.
- Dữ liệu/Schema đã tương thích, có rollback hoặc forward-fix hợp lý.
- Hệ thống monitoring phân biệt được lỗi v1/v2 và có ngưỡng quyết định rõ ràng.

Trong một số phiên bản Tomcat, Host có cơ chế tự undeploy version cũ khi không còn session, chẳng hạn tùy chọn `undeployOldVersions` khi phù hợp với cơ chế `autoDeploy`. Hành vi, giá trị mặc định và điều kiện hoạt động cần được xác nhận theo đúng bản Tomcat đang dùng. **Không bật tự động cleanup chỉ vì một phiên bản đã trở thành “cũ”** nếu tổ chức còn dùng version đó để rollback hoặc có kết nối dài.

Session count bằng 0 là tín hiệu quan trọng nhưng không luôn bao quát background job, WebSocket, kết nối SSE hoặc dữ liệu chưa flush. Cần phối hợp quan sát ở application/proxy thay vì chỉ dựa vào một chỉ số.

## 21. Vì sao session cũ có thể tồn tại rất lâu?

`HttpSession` thường hết hạn theo **khoảng thời gian không hoạt động**. Nếu người dùng liên tục gửi request, session có thể được gia hạn hoạt động và không tự hết hạn trong nhiều giờ/ngày tùy chính sách.

Điều này có hệ quả với parallel deployment:

1. V1 vẫn giữ người dùng thường xuyên truy cập, nên không thể nghỉ chỉ bằng cách chờ vài phút.
2. Một session tự động refresh hoặc background polling có thể liên tục cập nhật thời gian truy cập, kéo dài tuổi thọ v1.
3. Duy trì v1 vô thời hạn làm tăng nguy cơ bảo mật và chi phí vận hành.

Một số hướng xử lý là áp dụng absolute session lifetime ở tầng authentication, yêu cầu đăng nhập lại theo lịch nâng cấp, giới hạn thời gian hỗ trợ version cũ hoặc thiết kế cơ chế migration state. Cần thông báo và cân nhắc trải nghiệm người dùng; thay đổi timeout không kiểm soát có thể làm mất giỏ hàng hoặc công việc chưa lưu.

## 22. Nâng cấp bắt buộc vì lỗi bảo mật: không thể chờ vô hạn

Một bản vá bảo mật nghiêm trọng có thể khiến việc tiếp tục phục vụ session v1 trở thành rủi ro. Parallel deployment theo mặc định **vẫn để người dùng có session v1 chạy v1**. Do đó, chỉ deploy v2 chưa chắc đã vô hiệu hóa được code dễ bị khai thác của v1.

Trong trường hợp này, đội vận hành cần quyết định rõ:

- Có thể đặt v1 sau một lớp chặn/rate limit/feature flag bảo vệ tạm thời không?
- Có thể chuyển trạng thái nghiệp vụ quan trọng sang storage bền vững trước khi ép người dùng dùng v2 không?
- Có cần invalidate session v1 và yêu cầu login lại hay không?
- Có thể retire v1 ngay sau khi drain request ngắn thay vì chờ tất cả session hết hạn không?

**Bảo mật có thể yêu cầu cắt ngắn thời gian chuyển tiếp**, chấp nhận một mức gián đoạn có kiểm soát. Không đánh đổi duy trì phiên bằng cách giữ chạy một phiên bản chứa lỗ hổng nghiêm trọng vô thời hạn.

## 23. Rollback có thực sự đơn giản vì v1 còn tồn tại?

Parallel deployment giúp giữ artifact/Context v1 trong quá trình v2 được thử nghiệm, nhưng rollback không chỉ là xóa v2:

- Người dùng mới có session thuộc Manager v2; nếu undeploy v2, session của họ có thể mất.
- Dữ liệu hoặc schema do v2 ghi có thể không tương thích với v1.
- Queue message hoặc event do v2 phát ra có thể không đọc được bởi consumer v1.
- Các request dài, job nền và WebSocket của v2 cần chính sách dừng.
- Session v1 vẫn còn nhưng người dùng mới không tự quay về v1 mà không có quyết định về routing/session.

Một rollback an toàn nên có checkpoint ở database, artifact cũ, migration tương thích ngược và khả năng khôi phục trạng thái hoặc hướng người dùng tạo phiên mới. Nếu cần rollback lưu lượng nhanh mà giữ phiên, chiến lược blue-green ở cấp instance và external session store có thể phù hợp hơn, nhưng vẫn phải kiểm thử contract dữ liệu.

## 24. Quan sát số session theo phiên bản

Để quyết định retire v1, đội vận hành cần **thấy số session còn lại của từng Context version**, không chỉ tổng số session của Tomcat.

Các nguồn thông tin có thể dùng:

| Nguồn | Dữ liệu cần lấy | Lưu ý |
|---|---|---|
| JMX MBean của Manager từng Context | `activeSessions`, expired/session counters hoặc chỉ số tương đương | Tên MBean/attribute có thể thay đổi theo version/Manager implementation |
| Tomcat Manager | Danh sách Context và trạng thái của các version; một số chức năng session theo hỗ trợ của phiên bản | Không công khai API quản trị |
| Application metrics | Request count, auth/session events và build ID theo Context version | Không gắn session ID thật làm metric label |
| Proxy/load balancer logs | Request theo node, path, status và routing | Proxy thường không biết Context version nội bộ nếu không bổ sung telemetry |
| Logging/Tracing | Correlation ID, build/version, lỗi khởi tạo session | Mask token, cookie và thông tin người dùng |

Một ứng dụng có thể công bố build ID dưới dạng log startup hoặc metric thấp cardinality:

```java
@Override
public void contextInitialized(ServletContextEvent event) {
    String buildId = event.getServletContext().getInitParameter("buildId");
    event.getServletContext().log("Application build=" + buildId);
}
```

Ví dụ chỉ minh họa; `buildId` cần được cung cấp bởi pipeline/cấu hình. `ServletContext.getContextPath()` có thể cùng trả `/shop` cho cả hai version, nên không dùng **chỉ context path** để phân biệt v1/v2 trong dashboard. Không ghi nguyên `JSESSIONID` vào log hoặc metric.

## 25. Session timeout và tiêu chí retire

Trong `WEB-INF/web.xml`, một ứng dụng có thể đặt session inactivity timeout:

```xml
<session-config>
    <session-timeout>30</session-timeout>
</session-config>
```

`session-timeout` ở đây tính bằng **phút**, còn `HttpSession.setMaxInactiveInterval(int)` tính bằng **giây**. Nếu v1 còn người dùng hoạt động, 30 phút không phải thời gian chắc chắn để số session v1 về 0; mỗi request hợp lệ có thể làm cập nhật last accessed time.

Ngược lại, khi người dùng đóng browser, session phía server có thể vẫn sống cho tới khi inactivity timeout được áp dụng. Không dựa vào số tab đang mở hoặc lượt truy cập trong một phút để suy ra chính xác session cần giữ.

Đặt timeout quá ngắn chỉ để dọn v1 có thể làm người dùng mất trạng thái ngoài dự kiến. Hãy chọn chính sách rõ: thời hạn chuyển phiên, nhắc người dùng hoàn thành thao tác, giữ giỏ hàng trong database, hủy session có kiểm soát và thông báo điều kiện chuyển đổi.

## 26. Async, WebSocket, SSE và background worker

Không phải tất cả tương tác web kết thúc khi Servlet trả một HTTP response ngắn:

- Servlet async có thể giữ request mở qua `AsyncContext`.
- Server-Sent Events (SSE) có thể giữ kết nối lâu để gửi dữ liệu.
- WebSocket có thể sống lâu và có trạng thái riêng không tương đương `HttpSession`.
- Background job hoặc message consumer có thể tiếp tục chạy dù client không gửi request.

Tomcat parallel deployment dùng **HTTP session** để quyết định phiên bản cho request HTTP, nhưng không tự cung cấp chuyển tiếp trạng thái WebSocket hay background job từ v1 sang v2. Khi retire v1, cần dừng nhận việc mới, phát tín hiệu đóng kết nối theo protocol, cho task hoàn tất hoặc lưu checkpoint để worker khác tiếp tục.

Nếu một người dùng giữ WebSocket v1 nhưng các HTTP request mới đã vào v2 sau khi session cũ hết hạn, hệ thống có thể tạm thời có hai version xử lý các luồng khác nhau của cùng người dùng. Cần thiết kế protocol/client reconnect và kiểm soát version compatibility cho tình huống này.

## 27. Cảnh báo về cookie, proxy và hostname khi triển khai song song

Một số lỗi thường bị nhầm với lỗi session routing:

1. **Sai cookie Path:** proxy công khai `/store/shop` nhưng Tomcat đặt `Path=/shop`; browser không gửi cookie ở URL công khai.
2. **Sai Secure/TLS:** browser dùng HTTPS tới proxy, Tomcat thấy HTTP nội bộ và cấu hình cookie/redirect không đúng.
3. **Cookie trùng tên:** hai ứng dụng khác Context nhưng dùng `Path=/` và `JSESSIONID` gây ghi đè hoặc gửi cookie khó dự đoán.
4. **Khác hostname:** chuyển từ `shop.example.com` sang `app.example.com` không tự chuyển cookie host-only.
5. **SameSite:** callback đăng nhập từ identity provider có thể không gửi cookie như ứng dụng mong muốn.

Để kiểm tra, dùng browser DevTools ở tab Network/Storage để xem request `Cookie` và response `Set-Cookie`; đọc cảnh báo browser về Domain, Path, Secure và SameSite. Tránh chụp ảnh hoặc log giá trị session ID thật.

Không giải quyết một lỗi session bằng cách tắt `Secure`, mở rộng `Domain` quá mức hoặc vô hiệu hóa CSRF. Cần xác minh đường đi client → reverse proxy → Tomcat và cấu hình trusted proxy tương ứng.

## 28. Troubleshooting khi nâng cấp song song

| Triệu chứng | Nguyên nhân có thể | Hướng điều tra |
|---|---|---|
| Người dùng cũ vẫn nhìn thấy giao diện v1 | Session v1 còn hợp lệ; Tomcat giữ định tuyến về v1 | Kiểm tra session count của v1 và chính sách chuyển tiếp |
| Người dùng mới lại vào v1 | v2 chưa deploy đúng, version ordering sai hoặc node đang phục vụ chưa có v2 | Kiểm tra Context list, artifact name, build ID và node thực tế |
| Đột nhiên mất đăng nhập sau deploy v2 | Cookie không được gửi, session cũ hết hạn, request sang node thiếu session | Kiểm tra Set-Cookie, affinity và Manager trên node nhận request |
| V1 và v2 cùng chạy nhưng database báo lỗi | Migration/schema hoặc API không tương thích hai phiên bản | Kiểm tra query, event và migration expand–contract |
| Session v1 không về 0 sau nhiều giờ | Người dùng/automation liên tục hoạt động, timeout dài | Kiểm tra active session, timeout, polling và chính sách absolute lifetime |
| Undeploy v1 gây lỗi cho người dùng | Session v1 hoặc kết nối dài chưa được drain | So sánh session count trước undeploy, WebSocket/SSE và logs |
| Sau rollback người dùng mới mất phiên | Session v2 không tồn tại ở Manager v1 | Lập kế hoạch session preservation và phục hồi trạng thái |
| CPU/Metaspace tăng mạnh khi deploy v2 | Hai Context/framework cùng nạp thư viện và tạo thread/pool | Xem heap, classloader, GC, thread, connection pool |
| Login trên một node nhưng không duy trì trên node khác | Sticky session hoặc replication/external store chưa đúng | Kiểm tra LB route, JSESSIONID jvmRoute và Session Manager |
| Manager undeploy sai ứng dụng | Không chỉ định đúng version hoặc nhầm path/Host | Xem list, xác minh lệnh và backup trước khi thao tác |
| HTTP request v2 nhưng WebSocket vẫn dùng logic v1 | Kết nối dài tồn tại độc lập với session routing HTTP mới | Thiết kế close/reconnect và tương thích protocol |

Đừng kết luận session đã chuyển phiên bản chỉ từ màu giao diện. Một API, cache CDN hoặc frontend có thể được phục vụ từ nguồn khác với backend Context. Nên có build ID trong telemetry backend và giữ danh tính node, Context version rõ ràng trong môi trường test.

## 29. Bài lab: quan sát session v1 và v2 trên một Tomcat

Mục tiêu là chứng minh việc request có session cũ tiếp tục dùng Context version cũ và request mới đi tới version mới nhất.

**Chuẩn bị:** hai WAR có cùng context path `shop`, nhưng khác build ID và một Servlet `/whoami` ghi trạng thái session theo cách không để lộ cookie ID. Ví dụ:

```java
@WebServlet("/whoami")
public class WhoAmIServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) throws IOException {
        HttpSession session = request.getSession(true);
        String build = getServletContext().getInitParameter("buildId");

        response.setContentType("text/plain;charset=UTF-8");
        response.getWriter().println("build=" + build);
        response.getWriter().println("sessionPresent=" + (session != null));
        // Không trả hoặc log session.getId() cho client trong production.
    }
}
```

**Các bước:**

1. Deploy `shop##20261128-01.war` với `buildId=v1` và bật session tracking cookie.
2. Gửi request bằng HTTP client A, lưu `JSESSIONID` trong cookie jar riêng và xác nhận response `build=v1`.
3. Deploy `shop##20261128-02.war` với `buildId=v2`, giữ nguyên artifact v1.
4. Gửi request tiếp theo bằng cookie jar A; kiểm tra server vẫn trả `build=v1` khi session A còn hợp lệ.
5. Gửi request bằng client B **không có cookie**; xác nhận response `build=v2` và tạo session của v2.
6. Cho session A hết hạn hoặc invalidate theo endpoint test có kiểm soát; truy cập lại và xác nhận session mới có thể được xử lý tại v2.
7. Quan sát JMX/Manager để so sánh active sessions của hai Context.
8. Chỉ undeploy v1 trong lab khi không còn phiên cần giữ; kiểm tra client A và B sau thao tác.

Đây là lab cho một instance. Muốn kiểm thử cluster, lặp lại trên hai node với/không có sticky routing và đánh giá replication. Cookie jar là dữ liệu nhạy cảm; không commit hoặc chia sẻ file chứa session ID.

## 30. Checklist production trước khi nâng cấp

- Xác nhận đúng Tomcat Host, context path, convention `##version` và tên WAR.
- Đảm bảo `buildId`/artifact checksum phân biệt được các phiên bản trong log và monitoring.
- Có baseline session count, session timeout, active request, WebSocket/SSE và số thread theo version.
- Kiểm tra khả năng chạy đồng thời của v1/v2 trên cùng database, cache và các downstream API.
- Có đủ heap, Metaspace, CPU, thread và connection pool cho hai Context.
- Không lưu trạng thái nghiệp vụ không thể mất chỉ trong `HttpSession` hoặc `static` field.
- Cấu hình cookie `Secure`, `HttpOnly`, Path/Domain và SameSite đúng topology.
- Với nhiều node, kiểm tra sticky routing, replication/external store và chiến lược phiên bản trên từng node.
- Không coi parallel deployment là phương án di chuyển session tự động.
- Đặt thời hạn giữ v1 và phương án xử lý session còn sống quá lâu.
- Khi phát hành bản vá bảo mật, đánh giá có cần ép kết thúc phiên cũ không.
- Chuẩn bị rollback bao gồm cả schema, queue/event và session v2.
- Dùng Manager/API quản trị có xác thực, TLS và network restriction; xác minh version trước undeploy.
- Kiểm thử client mới, client có session cũ, logout, timeout, failover và kết nối dài.
- Sau retire, kiểm tra thread, classloader, JDBC resource và cảnh báo leak của Context cũ.

## 31. Câu hỏi tự kiểm tra

1. Vì sao `shop##v1.war` và `shop##v2.war` cùng có thể phục vụ URL `/shop`?
2. Tomcat chọn v1 hay v2 như thế nào khi một request mang session ID hợp lệ thuộc v1?
3. Khi client không gửi session ID hợp lệ, phiên bản nào thường nhận request?
4. Vì sao `JSESSIONID` không cần chứa chuỗi `##version` để Tomcat chọn Context version?
5. Hai Context version có chung Session Manager và object `HttpSession` không?
6. Điều gì xảy ra nếu browser mang ID v1 nhưng request bị load balancer gửi tới node không có session đó?
7. Parallel deployment khác rolling deployment qua nhiều Tomcat pod như thế nào?
8. Vì sao `static` field và Java object trong session v1 không tự di chuyển sang classloader v2?
9. Tại sao migration phá vỡ database schema tương thích có thể làm người dùng v1 gặp lỗi sau khi deploy v2?
10. Một phiên bản v1 còn 100 session active có nên được undeploy ngay không? Cần kiểm tra thêm điều gì?
11. Vì sao một bản vá bảo mật có thể đòi hỏi retire v1 trước khi toàn bộ session hết hạn?
12. Vì sao rollback từ v2 sang v1 có thể làm mất session của người dùng mới?
13. Bạn sẽ dùng chỉ số nào để quyết định thời điểm gỡ phiên bản cũ?
14. Làm sao kiểm tra session routing đúng mà không log giá trị `JSESSIONID` thật?

## 32. Kết luận

Parallel deployment trong Tomcat cho phép **nhiều phiên bản cùng context path** tồn tại bằng cơ chế tên WAR `##version`. Request mang session ID còn hiệu lực thường tiếp tục vào Context version đang quản lý session, còn request mới hoặc không có session hợp lệ thường vào phiên bản mới nhất. Đây là cách bảo vệ trải nghiệm của người dùng cũ trong giai đoạn nâng cấp, nhưng **không tự di chuyển session giữa Webapp ClassLoader hoặc giữa nhiều node**. Để triển khai an toàn, cần đồng thời kiểm soát cookie, Session Manager, sticky/replication, tương thích schema, tài nguyên JVM, kết nối dài và thời điểm retire phiên bản cũ. Quy trình đo session theo version, rollout có kiểm soát và rollback có tính đến dữ liệu giúp khai thác tính năng này mà không nhầm nó với zero-downtime hay high availability hoàn chỉnh.
