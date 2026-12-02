# Sticky session, jvmRoute và định tuyến phiên

## 1. Bài toán khi nhiều Tomcat cùng phục vụ một ứng dụng

Một ứng dụng web Java trên Apache Tomcat có thể chạy nhiều bản sao phía sau reverse proxy hoặc load balancer để chia tải, triển khai cuốn chiếu và giảm tác động khi một máy ngừng hoạt động. Tuy nhiên, khi ứng dụng sử dụng `HttpSession` lưu trạng thái trong bộ nhớ JVM, request thứ hai của một người dùng có thể đến **node khác** với node đã tạo session.

Ví dụ:

~~~text
                         Browser
                       JSESSIONID=...
                            |
                            v
                    Load balancer
                     /           \
                    v             v
              Tomcat A          Tomcat B
              /shop             /shop
              Session S         Không có S
~~~

Nếu request đầu tiên tạo session S trong bộ nhớ của Tomcat A nhưng request tiếp theo đến Tomcat B, node B có thể không tìm thấy S. Người dùng có thể mất trạng thái giỏ hàng, phiên đăng nhập hoặc dữ liệu màn hình dù cả hai node đều đang khỏe.

**Sticky session** (*session affinity*) là chính sách giúp load balancer cố gắng chuyển các request thuộc cùng một phiên đến cùng backend. **`jvmRoute`** là một định danh node trong cấu hình Tomcat, thường được thêm vào session ID, giúp proxy hỗ trợ route-aware stickiness biết phiên đó thuộc node nào.

Bài học tập trung vào cách phối hợp Tomcat, proxy và session; phân biệt sticky routing với replication/persistence; thiết kế failover, rollout và khả năng quan sát trong production.

## 2. Những khái niệm cần tách biệt

| Khái niệm | Mục tiêu | Thành phần chính | Điều không bảo đảm |
|---|---|---|---|
| Load balancing | Phân phối request giữa nhiều backend | Reverse proxy/load balancer | Request cùng phiên luôn đến một node |
| Sticky session / affinity | Ưu tiên đưa cùng phiên đến một backend | Proxy với cookie/hash/route | Giữ session khi node chết |
| `jvmRoute` | Gắn tên route của Tomcat Engine vào session ID | Tomcat Engine/Session Manager | Proxy tự hiểu route nếu chưa cấu hình |
| Session replication | Sao chép trạng thái session tới node khác | Tomcat cluster/session manager | Mọi attribute đều tương thích hoặc cập nhật tức thì |
| Persistent/external session store | Lưu trạng thái bên ngoài heap một node | Manager/Redis/database/hệ thống session | Không cần chiến lược concurrency hay bảo mật |
| Stateless application | Hạn chế trạng thái người dùng phụ thuộc vào một node | Ứng dụng/IAM/kho dữ liệu | Mọi request không còn cần xác thực/phân quyền |

Sticky session giải quyết bài toán **request đến đúng nơi đang giữ phiên**. Replication hoặc shared store giải quyết bài toán **node khác có thể tìm được trạng thái khi cần**. Hai mục tiêu liên quan nhưng không đồng nhất.

Một ứng dụng chỉ đọc dữ liệu từ database, không dùng session server-side hoặc chỉ sử dụng token đã được xác thực đúng cách, có thể không cần affinity. Đừng bật sticky routing theo thói quen nếu hệ thống không sử dụng trạng thái gắn với node.

## 3. Session ID và cookie JSESSIONID

Khi Servlet gọi:

~~~java
HttpSession session = request.getSession();
session.setAttribute("cartId", "cart-42");
~~~

Tomcat tạo hoặc lấy `HttpSession` hiện có. Client thường giữ một cookie `JSESSIONID`, ví dụ minh họa:

~~~http
HTTP/1.1 200 OK
Set-Cookie: JSESSIONID=4F0A8B23C5.tomcatA; Path=/shop; Secure; HttpOnly
Content-Type: text/plain

OK
~~~

Request tiếp theo:

~~~http
GET /shop/cart HTTP/1.1
Host: shop.example.com
Cookie: JSESSIONID=4F0A8B23C5.tomcatA

~~~

Trong mẫu này, phần trước dấu chấm là chuỗi định danh phiên opaque, phần sau `.tomcatA` là **route suffix** minh họa do Tomcat thiết lập khi Engine có `jvmRoute="tomcatA"`. Session ID thực tế cần đủ ngẫu nhiên và khó đoán; chuỗi trên đã được rút ngắn chỉ để dễ đọc.

Các điểm quan trọng:

- Cookie thường chỉ chứa session identifier, **không chứa object giỏ hàng hoặc thông tin phân quyền**.
- Giá trị cookie là thông tin xác thực phiên nhạy cảm, không được in vào log hoặc dashboard công khai.
- Route suffix chỉ là gợi ý điều hướng, **không phải bằng chứng quyền truy cập**.
- Nếu browser xóa cookie, đổi Path/Domain hoặc không gửi vì SameSite/Secure, proxy không thể dùng route đó để giữ affinity.
- Servlet container có thể hỗ trợ session ID trong URL qua `;jsessionid=...` khi cookie không dùng được, nhưng cách này cần cân nhắc bảo mật riêng.

Trong mô hình nhiều ứng dụng trên cùng Host, Path và cookie naming cần được thiết kế để tránh nhầm session giữa các Context.

## 4. jvmRoute được cấu hình ở cấp Engine

`jvmRoute` là thuộc tính của **Tomcat Engine**, thường đặt trong `conf/server.xml`. Ví dụ node A:

~~~xml
<Service name="Catalina">
    <Connector port="8080"
               address="10.20.10.11"
               protocol="org.apache.coyote.http11.Http11NioProtocol" />

    <Engine name="Catalina"
            defaultHost="shop.internal"
            jvmRoute="tomcatA">
        <Host name="shop.internal"
              appBase="webapps"
              unpackWARs="true"
              autoDeploy="false" />
    </Engine>
</Service>
~~~

Node B tương ứng:

~~~xml
<Engine name="Catalina"
        defaultHost="shop.internal"
        jvmRoute="tomcatB">
    <Host name="shop.internal"
          appBase="webapps"
          unpackWARs="true"
          autoDeploy="false" />
</Engine>
~~~

Các fragment chỉ minh họa cấu trúc; phải đặt đúng trong file server.xml hiện có, không tạo nhiều Engine/Service trùng nhau một cách tùy tiện.

Quy tắc vận hành:

1. Mỗi Tomcat Engine tham gia **cùng backend pool** cần có route ID phân biệt và ổn định.
2. Giá trị `jvmRoute` của node phải khớp route mà proxy dùng để ánh xạ backend.
3. Nếu chạy nhiều instance trên một host, đừng lấy hostname vật lý chung làm route cho mọi instance.
4. Nếu tạo Pod mới thay Pod cũ, cần chính sách route ID theo vòng đời Pod/backend; không dùng cùng route cho hai backend đang chạy nếu proxy không có cơ chế xác định duy nhất.
5. Đổi `jvmRoute` khi session còn sống có thể gây thay đổi định tuyến; hãy xem đây là thay đổi triển khai cần kiểm thử.

**Cấu hình jvmRoute không tự biến Tomcat thành một load balancer.** Nó cung cấp định danh để một thành phần phía trước có thể hiểu và sử dụng. Proxy phải được cấu hình tương ứng.

## 5. Tên route phải nhất quán ở hai đầu

Một ánh xạ đơn giản:

| Tomcat backend | Engine `jvmRoute` | Route trong proxy | Context |
|---|---|---|---|
| 10.20.10.11:8080 | `tomcatA` | `tomcatA` | /shop |
| 10.20.10.12:8080 | `tomcatB` | `tomcatB` | /shop |
| 10.20.10.13:8080 | `tomcatC` | `tomcatC` | /shop |

Nếu Tomcat A sinh `JSESSIONID=...tomcatA` nhưng proxy chỉ biết một backend có route `node01`, affinity route-based có thể thất bại hoặc fallback theo policy của proxy.

Không nên coi route suffix là một địa chỉ IP hay DNS record. Đây là **nhãn định tuyến**; cách ánh xạ nhãn sang backend thuộc proxy. Nó có thể là tên ngắn không liên quan đến IP, miễn sao được quản lý nhất quán và không trùng không mong muốn.

Với một instance chứa nhiều Host và Context dưới cùng Engine, `jvmRoute` vẫn là thuộc tính ở Engine, không phải cấu hình riêng cho từng Servlet hoặc WAR.

## 6. Ai quyết định backend cho request đầu tiên?

Một request đầu tiên chưa có `JSESSIONID`, nên proxy không có route suffix để tra cứu. Proxy cần chọn backend theo thuật toán cân bằng tải như round robin, least connections, weighted hoặc một chính sách phù hợp.

Ví dụ:

~~~text
Request #1, chưa có cookie
      |
      v
Proxy chọn Tomcat B theo load balancing
      |
      v
Tomcat B tạo session S.tomcatB
      |
      v
Response Set-Cookie: JSESSIONID=S.tomcatB
      |
      v
Browser lưu cookie

Request #2, có cookie S.tomcatB
      |
      v
Proxy nhận ra route tomcatB
      |
      v
Tomcat B xử lý và đọc cùng session S
~~~

Đây là điểm khác biệt giữa **chọn backend lần đầu** và **duy trì affinity**. Một thuật toán round robin có thể hoàn toàn hợp lý cho request đầu tiên; sticky policy mới quyết định các request tiếp theo có ưu tiên backend cũ hay không.

Nếu request đầu tiên không tạo session vì Servlet không gọi `getSession()`, có thể chưa có cookie để định tuyến. Proxy có thể gửi request tiếp theo đến node khác mà không gây mất state, vì state server-side chưa tồn tại. Khi ứng dụng tạo session ở request sau, route sẽ bắt đầu có ý nghĩa.

## 7. Proxy phải thực sự đọc được session route

Một proxy hỗ trợ session affinity theo route có thể:

1. Nhận header `Cookie`.
2. Tìm `JSESSIONID` của Context tương ứng.
3. Trích phần route từ session ID hoặc đọc routing token riêng.
4. Tra route trong danh sách backend.
5. Chuyển request đến backend còn sẵn sàng, hoặc áp dụng chính sách failover nếu không thể.

Không phải proxy nào cũng hiểu cú pháp `JSESSIONID=...tomcatA` theo mặc định. Một cấu hình “sticky sessions enabled” có thể sử dụng **cookie riêng do proxy cấp** thay vì đọc suffix của Tomcat. Hai cơ chế cần được phân biệt để không triển khai nhầm.

Cũng không thể dựa vào IP affinity để chứng minh route suffix đang được sử dụng: cùng một IP có thể được giữ vào node A trong khi cookie chỉ ra tomcatB, và kết quả phụ thuộc cấu hình proxy.

Cần kiểm thử trực tiếp bằng node marker và access logs được bảo vệ, không chỉ nhìn thấy cookie có dấu chấm rồi kết luận cấu hình đúng.

## 8. Ví dụ Apache HTTP Server với mod_proxy_balancer

Apache HTTP Server có thể cân bằng tải HTTP tới nhiều Tomcat và gắn route của thành viên backend bằng thuộc tính `route`.

Ví dụ cấu hình **minh họa**:

~~~apache
<Proxy "balancer://shopcluster">
    BalancerMember "http://10.20.10.11:8080" route=tomcatA
    BalancerMember "http://10.20.10.12:8080" route=tomcatB
    ProxySet lbmethod=byrequests stickysession=JSESSIONID|jsessionid
</Proxy>

ProxyPreserveHost On

ProxyPass        "/shop/" "balancer://shopcluster/shop/"
ProxyPassReverse "/shop/" "balancer://shopcluster/shop/"
~~~

Phối hợp với:

~~~xml
<!-- Node A -->
<Engine name="Catalina" defaultHost="shop.internal"
        jvmRoute="tomcatA">
    <!-- Host ... -->
</Engine>

<!-- Node B -->
<Engine name="Catalina" defaultHost="shop.internal"
        jvmRoute="tomcatB">
    <!-- Host ... -->
</Engine>
~~~

Giải thích:

- `BalancerMember` khai báo từng backend và tên route.
- `lbmethod=byrequests` đưa ra cách chọn backend khi không có stickiness.
- `stickysession=JSESSIONID|jsessionid` là cú pháp thường dùng với Apache mod_proxy_balancer để đọc session ID từ cookie hoặc URL path parameter tương ứng.
- `ProxyPass` và `ProxyPassReverse` định tuyến URL cùng cập nhật một số redirect từ backend.
- `ProxyPreserveHost On` có thể chuyển tiếp Host gốc, nhưng phải phù hợp virtual host và chính sách tin cậy của môi trường.

Các module Apache cần thiết phải được bật, và cú pháp/chức năng cụ thể phải đối chiếu phiên bản HTTP Server, mod_proxy, mod_proxy_balancer và các module balancing. Đây chưa phải file vhost hoàn chỉnh: TLS, logging, timeout, firewall, header controls và quyền truy cập Manager cần được cấu hình riêng.

**Bảo mật:** Backend 8080 trong ví dụ phải chỉ chấp nhận kết nối từ proxy hoặc các nguồn nội bộ được phê duyệt. Không cho phép người dùng Internet bỏ qua proxy và gửi request trực tiếp khi policy bảo mật chỉ đặt ở proxy.

## 9. mod_jk và AJP: cùng nguyên lý nhưng khác giao thức

Trong hệ thống Tomcat cũ hoặc các kiến trúc chủ động dùng AJP, Apache HTTP Server có thể sử dụng **mod_jk** và file cấu hình worker.

Ví dụ khái niệm trong `workers.properties`:

~~~properties
worker.list=shoplb

worker.tomcatA.type=ajp13
worker.tomcatA.host=10.20.10.11
worker.tomcatA.port=8009

worker.tomcatB.type=ajp13
worker.tomcatB.host=10.20.10.12
worker.tomcatB.port=8009

worker.shoplb.type=lb
worker.shoplb.balance_workers=tomcatA,tomcatB
worker.shoplb.sticky_session=1
~~~

Các ví dụ về lệnh mount ở Apache:

~~~apache
JkWorkersFile "/etc/httpd/conf/workers.properties"
JkMount "/shop/*" shoplb
~~~

Trong cơ chế mod_jk phổ biến, tên worker tham gia load balancer được phối hợp với `jvmRoute` của Tomcat để xử lý phiên. Vì thế các tên worker `tomcatA`, `tomcatB` ở ví dụ khớp với route của Engine.

AJP cần chính sách bảo mật riêng: giới hạn mạng, bind Connector đúng interface, cấu hình secret theo yêu cầu của phiên bản và kiểm soát request attributes. Ví dụ trên **không** thể dùng nguyên trạng trong production nếu AJP Connector yêu cầu secret mà proxy chưa cấu hình tương ứng.

Không bật AJP chỉ để có sticky session. HTTP reverse proxy cũng có thể duy trì affinity, thường đơn giản hơn về ranh giới giao thức. Chọn AJP khi có nhu cầu kỹ thuật được đánh giá và có đội vận hành hiểu cấu hình của nó.

## 10. Nginx và HAProxy: không nhầm các kiểu affinity

Nginx, HAProxy và các bộ cân bằng tải cloud có nhiều cơ chế định tuyến, nhưng không nên coi chúng đều đọc `jvmRoute` từ `JSESSIONID` như Apache mod_proxy_balancer.

Một số cơ chế thường gặp:

| Cơ chế | Dữ liệu dùng để định tuyến | Quan hệ với jvmRoute |
|---|---|---|
| IP hash | IP client nhìn thấy ở proxy | Không tự sử dụng `jvmRoute` |
| Hash theo cookie | Một hoặc nhiều giá trị cookie | Có thể giữ lựa chọn backend theo hash nhưng chưa chắc hiểu suffix route |
| Persistence cookie do load balancer cấp | Cookie route riêng của proxy | Có thể không cần `jvmRoute` |
| Route extraction từ JSESSIONID | Suffix được backend gắn vào session ID | Cần proxy hỗ trợ hoặc rule rõ ràng |
| Application-provided route token | Cookie/header do ứng dụng cấp cho proxy | Cần kiểm soát bảo mật và lifecycle riêng |

Ví dụ Nginx OSS có thể dùng một số chiến lược `ip_hash` hoặc `hash` trên upstream, nhưng đó **không đồng nghĩa** với đọc route `tomcatA` trong JSESSIONID. Trong môi trường NAT lớn, IP hash có thể làm nhiều người dùng cùng dồn vào một node; khi IP client thay đổi, affinity cũng có thể thay đổi.

HAProxy có các kỹ thuật persistence qua cookie và stick table, nhưng cách cấu hình còn phụ thuộc phiên bản, mode HTTP/TCP và cách chọn cookie. Không sao chép một policy `cookie prefix` hoặc `stick on` khi chưa kiểm thử cơ chế đặt cookie và route thực tế.

**Quy tắc:** viết rõ trong tài liệu vận hành “Proxy đang dính phiên bằng cái gì?” và kiểm thử bằng cookie jar/node marker; không dùng từ “sticky” chung chung.

## 11. Sticky session theo route và sticky theo cookie proxy

Hai ví dụ khái niệm:

**A. Tomcat route suffix**

~~~text
Tomcat A sinh cookie:
JSESSIONID=session123.tomcatA

Proxy đọc tomcatA -> gửi về backend A.
~~~

**B. Cookie riêng do proxy tạo**

~~~text
Tomcat sinh:
JSESSIONID=session123

Proxy sinh thêm:
BACKEND_ROUTE=tomcatA

Proxy đọc BACKEND_ROUTE -> gửi về backend A.
~~~

Cả hai có thể giữ request cùng phiên ở một backend nếu được cấu hình đúng. Nhưng trường hợp B không yêu cầu Tomcat thêm suffix nếu proxy quản lý route theo cách khác. Một hệ thống cũng có thể dùng hai lớp cookie, nhưng cần đánh giá việc chúng xung đột khi failover hoặc rotation.

Nếu proxy dùng cookie riêng, thiết lập `Secure`, `HttpOnly`, `SameSite`, Path và Domain phải tương thích với kiến trúc HTTPS. Các giá trị route không cần là secret, nhưng vẫn không nên để client điều khiển khả năng truy cập backend vượt qua policy bảo mật.

Dù dùng kiểu nào, backend phải tự thực hiện authentication và authorization. Cookie route không phải credential cấp quyền; nó chỉ định hướng.

## 12. Session affinity có phải là một dạng caching không?

Không. Affinity là quyết định **chọn backend**. Session data vẫn nằm ở đâu tùy Session Manager và kiến trúc.

Ví dụ:

~~~text
Client -> Proxy -> Tomcat A (session memory)
                        |
                        +-- userId
                        +-- cartId
                        +-- preference
~~~

Nếu Tomcat A restart, các attribute có thể biến mất dù proxy vẫn giữ route tomcatA. Nếu proxy tiếp tục chuyển request đến A sau khi nó khởi động lại, session cũ chỉ được phục hồi nếu có cơ chế persistence/replication khác và các điều kiện phù hợp.

Một mô hình lý tưởng cho ứng dụng có thể tái tạo trạng thái là lưu trong session **ID nhỏ** chứ không lưu toàn bộ object graph, còn dữ liệu nghiệp vụ nằm trong database hoặc service bền vững.

Không dùng sticky session để thay thế transaction, distributed locking hoặc idempotency. Hai request của cùng user có thể chạy đồng thời trên **cùng node** nhưng vẫn đua cập nhật một `HttpSession`; affinity không giải quyết vấn đề thread safety.

## 13. Failover khi không có replication

Giả sử Browser có `JSESSIONID=S.tomcatA`, A đang giữ session S. Khi A ngừng hoạt động:

~~~text
Browser cookie: S.tomcatA
          |
          v
Proxy thấy tomcatA đang DOWN
          |
          +--> Policy 1: trả lỗi / không fail over
          |
          +--> Policy 2: gửi request sang Tomcat B
                                    |
                                    v
                             Không có session S
                                    |
                                    v
                         Tạo session mới hoặc
                         yêu cầu login lại
~~~

Cách phản ứng tùy balancer policy và ứng dụng:

- **Strict stickiness:** nếu backend được đánh dấu không khả dụng, proxy có thể từ chối chuyển phiên sang node khác để tránh mất trạng thái hoặc các hệ quả khó đoán.
- **Failover allowed:** proxy gửi sang backend còn sống; nếu không có session S, ứng dụng phải xử lý tình trạng session không còn.
- **Externalized state:** node B có thể truy vấn kho chung và tạo/đọc phiên theo cơ chế được thiết kế riêng.
- **Replication:** B có thể có bản sao session theo cơ chế cluster, với giới hạn đồng bộ và tương thích.

Không diễn giải “load balancer có failover” thành “user không bao giờ bị logout”. Nếu state chỉ ở heap của A, không có cách nào để B tự suy ra đầy đủ attribute của A từ một chuỗi cookie.

## 14. Affinity, availability và trade-off

Đánh giá hai mục tiêu riêng:

| Mục tiêu | Sticky-only | Replicated/shared session | Thiết kế ít state |
|---|---|---|---|
| Giảm chuyển node giữa request | Tốt khi route ổn định | Có thể vẫn dùng affinity để giảm load | Có thể không cần |
| Node chết nhưng giữ session | Không bảo đảm | Có khả năng, tùy cách đồng bộ và dữ liệu | Có thể tái tạo trạng thái |
| Dễ vận hành | Tương đối đơn giản | Phức tạp hơn | Yêu cầu ứng dụng thiết kế lại |
| Chi phí network/state | Thấp ở tầng session copy | Có overhead replication/store | Dịch chuyển chi phí sang token/DB/cache |
| Scale-out/scale-in linh hoạt | Hạn chế do phiên dính node | Tốt hơn khi thiết kế đúng | Thường linh hoạt hơn |
| Rủi ro khi route đổi | Mất session nếu không có state chung | Giảm nhưng không hết | Thấp hơn nếu logic stateless |

Sticky-only có thể là lựa chọn hợp lệ nếu ứng dụng chấp nhận người dùng đăng nhập lại khi node lỗi và có cơ chế tái tạo dữ liệu quan trọng. Với dịch vụ có yêu cầu HA cao hoặc quy trình dài, cần đánh giá replication, shared session store hay chuyển trạng thái nghiệp vụ ra nơi bền vững.

## 15. Session replication trong Tomcat

Tomcat có các cơ chế clustering/session manager hỗ trợ sao chép trạng thái session giữa node trong những cấu hình thích hợp. Những implementation quen thuộc trong các nhánh Tomcat là `DeltaManager` và `BackupManager`, nhưng cách sử dụng/khả năng phụ thuộc version và topology.

Nguyên tắc:

- Một thay đổi session trên node A có thể được truyền sang node B theo cơ chế cluster.
- Thuộc tính session cần được serialization/marshalling theo yêu cầu của Manager.
- Độ trễ mạng, node membership, phân mảnh cluster và thay đổi không tương thích có thể làm replication thất bại hoặc chậm.
- Đồng bộ không biến session thành cơ sở dữ liệu transaction ACID.
- Sticky session vẫn có thể hữu ích để giảm lưu lượng và tranh chấp khi có replication.

Không bật clustering bằng cách copy một fragment cấu hình cũ mà không biết multicast/unicast membership, transport security, bind interface, Manager type và cấu hình firewall của cluster hiện tại.

Một cluster có session replication cũng cần kế hoạch failover test; không chỉ kiểm tra app khởi động thành công.

## 16. jvmRouteBinderValve và đổi route sau failover

Trong một số cấu hình Tomcat clustering, `JvmRouteBinderValve` có thể được dùng để điều chỉnh phần route của session ID khi request được chuyển sang node khác sau failover. Mục đích là giảm hiện tượng client cứ mang route cũ rồi lại phải fallback qua load balancer.

Luồng khái niệm:

~~~text
Ban đầu:
  Cookie = S.tomcatA
  Node A quản lý session S.

Node A lỗi; proxy fail over đến Node B.
  Node B có thể tiếp cận session S nhờ replication.
  Route binder có thể thay đổi ID/route phù hợp:
    S.tomcatA -> S.tomcatB

Client dùng cookie đã cập nhật.
  Các request sau được định tuyến trực tiếp tới Node B.
~~~

Đây là cơ chế **có điều kiện** và phụ thuộc topology, Manager/cluster Valve, phiên bản Tomcat và cách proxy xử lý cookie. Không mặc định Tomcat đơn node hoặc một cấu hình `jvmRoute` đơn thuần đã có route binder.

Việc đổi session identifier là sự kiện nhạy cảm. Hãy kiểm tra khả năng ứng dụng nhận diện session cũ, các session ID trong URL, sticky routing, logout/login và audit. Không ghi raw session ID vào log chỉ để xác minh route binder hoạt động.

Nếu proxy có cơ chế sửa route/session cookie riêng, tránh để cả proxy và Tomcat độc lập sửa cùng giá trị mà không có hợp đồng.

## 17. Session persistence trên disk không đồng nghĩa failover

`StandardManager` có thể hỗ trợ lưu session qua shutdown/startup bình thường trong những điều kiện nhất định; `PersistentManager` có thể dùng Store. Nhưng các cơ chế này **không tự có nghĩa một node B khác có bản sao session của A**.

Phân biệt:

- **Restart cùng instance:** session có thể được nạp lại nếu shutdown sạch, dữ liệu đã lưu, file còn, class tương thích và session chưa timeout.
- **Failover sang instance khác:** cần replication/shared store hoặc ứng dụng thiết kế theo trạng thái chung, không chỉ một file local của A.
- **Crash/mất volume:** dữ liệu session trong heap/file cục bộ có thể mất.
- **Redeploy WAR mới:** class session attribute có thể không deserialize được dù dữ liệu đã được copy.

Sticky routing chỉ cải thiện việc **gửi đúng node** khi node còn sống; nó không làm dữ liệu trên disk thành distributed state.

Nếu cần lưu trạng thái bền vững, tránh để thông tin thanh toán, đơn hàng hoặc giao dịch chính chỉ nằm trong HttpSession.

## 18. Alternative: external session store và thiết kế stateless

Một hướng kiến trúc khác là đưa session data ra kho dùng chung, chẳng hạn giải pháp session store được hỗ trợ bởi framework, hoặc giảm phụ thuộc vào server-side session.

~~~text
           Browser
              |
              v
        Load balancer
           /     \
          v       v
       Node A    Node B
          \       /
           v     v
        Shared session store
                |
                v
        Durable business data
~~~

Cần phân biệt **shared session store** với **database nghiệp vụ**. Hai kho có vòng đời, TTL và mức nhất quán khác nhau. Một store chung có thể yêu cầu atomic updates, optimistic concurrency, session expiration, eviction, encryption và khả năng chịu lỗi.

Nếu sử dụng token stateless như JWT:

- Mỗi request vẫn phải kiểm tra chữ ký, thời hạn, audience, issuer và authorization.
- Revocation/logout, rotation và token replay cần thiết kế.
- Không nhúng nhiều dữ liệu nhạy cảm hoặc biến đổi thường xuyên vào token.
- Token stateless không có nghĩa toàn hệ thống không cần database/cache.

Không đổi từ session stateful sang JWT chỉ vì thiếu cấu hình sticky; đó là thay đổi bảo mật và kiến trúc cần phân tích riêng.

## 19. Vì sao route không phải yếu tố xác thực người dùng?

Suffix `.tomcatA` có thể bị client sửa trong Cookie header. Proxy có thể chọn route khác dựa trên giá trị đó nếu cấu hình tin cookie. Vì thế:

- Không gắn vai trò, quyền hoặc user ID vào route.
- Không coi “được định tuyến đến backend A” là bằng chứng user đã đăng nhập.
- Backend phải kiểm tra session ID đủ ngẫu nhiên và trạng thái xác thực chính xác.
- Không cấp quyền nội bộ chỉ vì request đến qua một backend route riêng.
- Network firewall vẫn phải chặn client truy cập thẳng Tomcat và bypass proxy security controls.

Nếu client đổi suffix từ `.tomcatA` sang `.tomcatB` nhưng session thực tế chỉ có ở A, B không được tự suy ra người dùng hợp lệ từ phần ID còn lại. Phản hồi an toàn thường là session không hợp lệ/mới và yêu cầu xác thực lại theo quy tắc ứng dụng.

Một kẻ tấn công có thể gửi cookie với route không tồn tại để cố gây lỗi routing hoặc tải bất thường. Proxy cần có fallback/error policy rõ ràng và không đưa route không hợp lệ thành tên host tùy ý (tránh biến route thành cơ chế SSRF).

## 20. Session fixation, ID rotation và login/logout

Khi một người dùng được xác thực thành công, ứng dụng nên chống **session fixation** bằng cách đổi session ID theo API phù hợp và chính sách của framework.

Ví dụ với Jakarta Servlet:

~~~java
HttpSession session = request.getSession();
request.changeSessionId();
session.setAttribute("userId", authenticatedUserId);
~~~

`changeSessionId()` thay đổi session identifier của session hiện có theo container. Khi Tomcat dùng `jvmRoute`, session ID mới cần tiếp tục phù hợp với routing của node đang xử lý; phải kiểm thử cả proxy routing khi login, logout và nâng cấp framework.

Khi logout, hủy session theo chính sách:

~~~java
HttpSession session = request.getSession(false);
if (session != null) {
    session.invalidate();
}
~~~

Lưu ý:

- Xóa cookie trên client và hủy server-side session là các công việc khác nhau.
- Rotation có thể làm đổi giá trị `JSESSIONID`; proxy không được cache route cũ trái với hợp đồng.
- Suffix route không được xem là secret, nhưng phần session ID **là** secret.
- Không ghi header `Cookie` hoặc `Set-Cookie` đầy đủ vào access log, distributed trace hoặc hệ thống thống kê.

Một luồng login có thể phát sinh nhiều request đồng thời; hãy kiểm thử khi có AJAX/WebSocket và request cũ đang sử dụng cookie trước rotation.

## 21. Cookie Path, Domain, Secure, HttpOnly và SameSite

Sticky routing phụ thuộc vào việc browser thực sự gửi cookie đúng request. Ví dụ:

~~~http
Set-Cookie: JSESSIONID=opaque.tomcatA; Path=/shop; Secure; HttpOnly; SameSite=Lax
~~~

| Thuộc tính | Ý nghĩa | Tác động tới affinity |
|---|---|---|
| `Path` | Phạm vi URL gửi cookie | Sai Path có thể khiến request không mang session ID |
| `Domain` | Phạm vi hostname gửi cookie | Chuyển hostname hoặc cấu hình Domain sai có thể mất cookie |
| `Secure` | Chỉ gửi cookie qua kết nối an toàn theo semantics browser | Cần HTTPS đúng ở phía client |
| `HttpOnly` | Giảm khả năng JavaScript đọc cookie | Không ảnh hưởng proxy đọc Cookie header nhưng bảo vệ session ID |
| `SameSite` | Hạn chế việc gửi cookie cross-site theo ngữ cảnh | Có thể ảnh hưởng SSO hoặc luồng nhúng/cross-site |
| `Max-Age`/`Expires` | Thời gian lưu cookie | Cookie có thể mất trước khi session server hết hạn |

Tomcat và framework có thể quản lý cookie session bằng `SessionCookieConfig`, Context CookieProcessor hoặc chính sách riêng theo phiên bản. Không hardcode `Set-Cookie` cho cùng `JSESSIONID` ở Servlet khác nếu chưa hiểu việc container cũng đang sinh cookie; dễ tạo trùng cookie cùng tên nhưng khác Path/Domain.

Khi TLS kết thúc ở reverse proxy, cần cấu hình proxy-aware scheme và security flags phù hợp. Một backend HTTP nội bộ không nên làm ứng dụng phát hành cookie thiếu `Secure` nếu người dùng bên ngoài luôn dùng HTTPS.

## 22. URL rewriting và ;jsessionid

Servlet API hỗ trợ cơ chế URL rewriting khi cần mang session ID trong URL, ví dụ:

~~~text
https://shop.example.com/shop/cart;jsessionid=opaque.tomcatA
~~~

Cơ chế này có những bất lợi:

- Session ID có thể xuất hiện trong browser history, referrer, proxy/access logs và link được chia sẻ.
- Có thể gây khó khăn cho cache/CDN và canonical URL.
- Route có thể được proxy đọc từ path parameter nếu hỗ trợ.
- Khi URL được bookmark hoặc chia sẻ, session ID có nguy cơ rò rỉ.

Với ứng dụng web hiện đại, nên ưu tiên cookie session an toàn và **tắt URL-based session tracking** nếu không có yêu cầu đặc biệt. Khi đó proxy chỉ cần xử lý cookie hoặc cơ chế affinity tương ứng.

Nếu ứng dụng bắt buộc dùng URL rewriting vì client không có cookie, phải rà soát bảo mật, proxy routing, link generation, encoding và chính sách log. Không coi URL rewriting là cách chữa mặc định khi cookie bị thiếu.

## 23. Reverse proxy headers và bảo mật đường backend

Trong kiến trúc:

~~~text
Browser --HTTPS--> Proxy --HTTP/HTTPS--> Tomcat
~~~

Proxy có thể gửi `X-Forwarded-For`, `X-Forwarded-Proto` và `Host`. Nhưng header forwarded **có thể bị client giả mạo** nếu proxy không ghi đè dữ liệu đầu vào và Tomcat tin mọi nguồn.

Các yêu cầu:

1. Chỉ nguồn proxy được phép truy cập backend Tomcat.
2. Proxy chuẩn hóa hoặc loại bỏ forwarded header do client gửi ngoài policy.
3. Tomcat cấu hình `RemoteIpValve` hoặc proxy-aware settings để tin đúng proxy được phép.
4. Redirect URL và cookie flags phải phản ánh HTTPS/hostname bên ngoài.
5. Không để public client gọi thẳng 8080/8009 nếu các lớp bảo vệ chỉ nằm ở proxy.

Một proxy route đúng nhưng header `X-Forwarded-Proto` sai có thể gây redirect vòng hoặc cookie session bị browser từ chối, khiến affinity có vẻ lỗi dù cấu hình `jvmRoute` không sai.

Nếu triển khai AJP, cần giới hạn mạng và cấu hình secret của Connector phù hợp. Sticky session không làm AJP trở nên an toàn khi cổng bị phơi ra mạng không tin cậy.

## 24. Một Tomcat có nhiều Context và nhiều session

Một Engine có thể chứa:

~~~text
Tomcat A, jvmRoute=tomcatA
  /shop
  /billing
  /reports
~~~

Các Context có Session Manager và namespace session riêng. Việc các session ID cùng mang suffix `.tomcatA` **không chứng minh** session của `/shop` có thể dùng để truy cập `/billing`. Cookie Path và scope của từng Context phải được xác định phù hợp.

Cần chú ý nếu nhiều Context cùng đặt `JSESSIONID` ở Path rộng `/` và trùng Domain: browser có thể gửi nhiều cookie cùng tên hoặc gửi một cookie không phù hợp cho application. Đây là nguồn lỗi khó chẩn đoán.

Các ứng dụng có thể có yêu cầu khác nhau về affinity:

- `/shop` dùng session memory và cần sticky.
- `/billing` stateless, có thể không cần sticky.
- `/reports` chạy tác vụ dài hạn, cần worker queue hơn là dựa vào session.

Không bật hoặc buộc affinity cho toàn bộ Host chỉ để giải quyết một Context nếu proxy có thể phân biệt route theo ứng dụng và policy vận hành cho phép.

## 25. WebSocket, Server-Sent Events và request dài

Session affinity liên quan đến HTTP request routing, nhưng với WebSocket và streaming cần phân biệt:

- **WebSocket:** sau khi handshake thành công, một kết nối TCP/WebSocket thường gắn với backend đã được chọn trong suốt thời gian tồn tại. Nếu backend chết, kết nối mất; sticky session không tự phục hồi trạng thái WebSocket.
- **Server-Sent Events (SSE):** kết nối HTTP dài; khi đứt client có thể tự kết nối lại. Request mới cần chọn backend phù hợp nếu ứng dụng giữ stream state theo node.
- **Long polling:** nhiều request nối tiếp, có thể cần affinity để truy cập state nội bộ.
- **Upload/download dài:** drain cần đủ thời gian hoặc chính sách chấm dứt rõ ràng.

Nếu hệ thống dùng WebSocket cho trạng thái tương tác, cần có cơ chế reconnect và đồng bộ trạng thái nghiệp vụ riêng. Không kỳ vọng suffix `jvmRoute` trong JSESSIONID đảm bảo quá trình tái kết nối khôi phục được mọi tin nhắn chưa xử lý.

## 26. Health check và readiness ảnh hưởng routing thế nào?

Load balancer cần biết backend nào có thể nhận request mới. Có thể sử dụng:

~~~text
GET /shop/internal/health/ready
Expected: 200 when READY; 503 when NOT_READY
~~~

Một backend được chọn theo sticky route nhưng đang NOT_READY tạo ra quyết định:

- Fail over sang backend khác: có thể mất session nếu state không chia sẻ.
- Trả lỗi hoặc chờ: giữ nguyên state nhưng gây gián đoạn trải nghiệm.
- Retry sau một khoảng: chỉ an toàn với request có thể retry; tránh retry mù quáng POST không idempotent.
- Drain có kiểm soát: ngừng cấp phiên mới, cho phiên cũ kết thúc theo policy nếu backend còn khỏe.

Do đó, **health policy và affinity policy phải được thiết kế cùng nhau**. Không chỉ cấu hình `failureThreshold` của health probe mà bỏ qua việc xử lý cookie đang trỏ vào node bị loại khỏi pool.

Readiness nên kiểm tra đúng Context và điều kiện thiết yếu; không dùng Tomcat Manager có quyền quản trị chỉ để kiểm tra socket hoặc trạng thái ứng dụng.

## 27. Draining và rolling deployment

Khi đưa node A ra để cập nhật:

~~~text
        Proxy pool: A, B, C
                  |
             A -> DRAINING
                  |
    Ngừng cấp session mới cho A
                  |
      Xử lý các request đang chạy
                  |
    Session cũ của A cần chiến lược:
      - chờ kết thúc,
      - migration/replication,
      - hoặc chấp nhận tạo session lại
                  |
             Stop / deploy A
                  |
             A -> READY
~~~

Điểm khó: nếu sticky-only và session timeout 30 phút, việc chờ **mọi** phiên tự kết thúc có thể làm rollout kéo dài. Trong nhiều hệ thống, không thể đồng thời đạt rollout rất nhanh, không sao chép session và không gián đoạn bất kỳ phiên nào.

Các lựa chọn thực tế:

1. **Rolling restart có thời gian drain hữu hạn:** chấp nhận một số user phải đăng nhập lại.
2. **Replication/external session store:** giảm mất session khi dịch chuyển.
3. **Blue/green:** duy trì môi trường cũ trong một khoảng chuyển tiếp, nhưng cần định tuyến session/version rõ ràng.
4. **Canary theo nhóm người dùng:** chuyển dần phiên mới; tránh chuyển phiên đang hoạt động tùy ý.
5. **Thiết kế ít state:** giảm nhu cầu phiên phải gắn với một node.

Trước khi cập nhật phiên bản ứng dụng, cần thử tính tương thích của session attribute giữa WAR cũ và mới. Replication thành công ở tầng byte không đảm bảo một object đã serialize có thể được ứng dụng mới diễn giải đúng.

## 28. Scale-out, scale-in và tính ổn định của route

Autoscaling làm backend xuất hiện và biến mất theo nhu cầu. Nếu route ID được gán ngẫu nhiên mỗi lần startup nhưng proxy chưa cập nhật ánh xạ tương ứng, session route cũ sẽ không tìm thấy.

Các nguyên tắc:

- Route ID là danh tính **của backend trong pool tại một thời điểm**, cần duy nhất và được đăng ký đồng bộ với proxy.
- Proxy service discovery phải cập nhật route mapping khi node join/leave.
- Không tái sử dụng một route cho hai node đang phục vụ đồng thời.
- Nếu route được tái sử dụng sau khi node cũ biến mất, phải xét nguy cơ request mang session ID cũ đến node mới không có state.
- Thời gian giữ session/cookie, drain time và tốc độ scale-in phải được điều phối.

Trong Kubernetes, Pod IP hoặc tên Pod có thể thay đổi. Không đặt `jvmRoute="tomcatA"` cứng vào cùng một image rồi chạy 10 replica giống hệt nếu affinity phụ thuộc route duy nhất. Có thể dùng một cơ chế cấu hình route per-Pod/instance hoặc lựa chọn một cơ chế stickiness khác phù hợp Service/Gateway đang dùng.

Kubernetes Service `sessionAffinity: ClientIP` là **IP-based affinity**, không tự đọc suffix của JSESSIONID; có giới hạn khi nhiều người dùng cùng NAT và khi Pod thay đổi. Không gọi đó là jvmRoute routing.

## 29. Quan sát affinity: cần đo gì?

Các chỉ số hữu ích:

| Tín hiệu | Câu hỏi |
|---|---|
| Requests theo backend | Load có phân phối cân bằng hay không? |
| Affinity hit/miss | Request có đúng route/session backend mong đợi không? |
| Fallback/failover count | Bao nhiêu phiên phải chuyển khi backend không sẵn sàng? |
| New session rate | Có đột biến tạo session mới sau deploy/failover? |
| HTTP 401/403/login redirect | Người dùng có bị logout/mất trạng thái? |
| Session count theo node | Một node có bị dồn state bất thường không? |
| Backend readiness và latency | Node dính phiên có đang quá tải không? |
| Route không nhận diện được | Proxy còn thấy route cũ/không tồn tại không? |
| Session serialization/replication errors | Node dự phòng có thực sự nạp được state? |
| Proxy 502/503 và retry | Request failover có bị lỗi hay thực hiện trùng? |

**Không ghi session ID đầy đủ** để phân tích affinity. Có thể ghi nhãn backend, route ID, trạng thái affinity, correlation ID độc lập và timestamp; nếu cần đối chiếu session trong một phiên điều tra đã được phê duyệt, phải che/hash theo chính sách bảo vệ thông tin và thời gian lưu.

Route labels thường có cardinality vừa phải khi số backend được kiểm soát. Tránh dùng raw cookie, user ID hoặc request ID làm nhãn metric; các giá trị này có thể tạo lượng chuỗi thời gian rất lớn và làm lộ dữ liệu.

## 30. Bài thực hành: hai node Tomcat và cookie jar

**Mục tiêu:** chứng minh route suffix và affinity bằng một ứng dụng lab nhỏ. Chỉ chạy trên môi trường staging do bạn quản lý.

### Chuẩn bị

1. Có Tomcat A và B dùng cùng bản WAR thử nghiệm `shop.war`.
2. Đặt `jvmRoute="tomcatA"` ở Engine A và `jvmRoute="tomcatB"` ở Engine B.
3. Cấu hình proxy balancer có route mapping tương ứng và health check đúng.
4. Không bật session replication ban đầu, để quan sát sự khác biệt giữa sticky và failover.
5. Chặn truy cập backend từ mạng không thuộc phạm vi thử nghiệm.
6. Có một cách xác định node xử lý request mà **không phải in toàn bộ session ID**.

Ví dụ Servlet lab:

~~~java
package com.example.lab;

import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;
import java.io.IOException;

@WebServlet("/lab/affinity")
public class AffinityLabServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) throws IOException {

        HttpSession session = request.getSession();
        Integer visits = (Integer) session.getAttribute("visits");

        // Chỉ dành cho lab với request tuần tự; code này không atomic
        // nếu nhiều request đồng thời dùng chung HttpSession.
        int next = (visits == null) ? 1 : visits + 1;
        session.setAttribute("visits", next);

        String node = System.getenv("HOSTNAME");
        if (node == null || node.isBlank()) {
            node = "node-unknown";
        }

        response.setHeader("Cache-Control", "no-store");
        response.setHeader("X-Lab-Node", node);
        response.setContentType("text/plain; charset=UTF-8");
        response.getWriter().println("visits=" + next);
        response.getWriter().println("isNew=" + session.isNew());
    }
}
~~~

Trong môi trường VM, biến `HOSTNAME` có thể không có hoặc khác với route ID của Tomcat; hãy đặt một biến node marker chuyên dụng nếu cần. Giá trị header `X-Lab-Node` ở ví dụ **không phải bằng chứng xác thực** và không nên dùng để quyết định quyền người dùng.

### Gửi request với cùng cookie jar

~~~bash
curl -i -c lab-cookies.txt -b lab-cookies.txt \
    https://shop.example.com/shop/lab/affinity

curl -i -c lab-cookies.txt -b lab-cookies.txt \
    https://shop.example.com/shop/lab/affinity

curl -i -c lab-cookies.txt -b lab-cookies.txt \
    https://shop.example.com/shop/lab/affinity
~~~

Kỳ vọng khi cấu hình sticky session đúng và không có sự cố:

- Request đầu được proxy chọn A hoặc B.
- Cookie được browser/curl giữ theo đúng Path, Secure và Domain.
- `X-Lab-Node` ở các lần sau giữ nguyên cùng backend.
- `visits` tăng dần 1, 2, 3 nếu test tuần tự và session giữ ở memory.
- `isNew` chỉ true ở lúc session mới được tạo, còn các lần sau là false.

**Bảo vệ lab-cookies.txt:** file chứa session ID. Không commit, không chia sẻ và xóa theo quy trình sau khi lab. Không sao chép raw `Set-Cookie` vào ticket hoặc dashboard chỉ để báo cáo kết quả.

### Thử failover

1. Chọn node đang giữ phiên, đưa nó khỏi pool theo cách được phép.
2. Gửi request tiếp theo bằng cùng cookie jar.
3. Ghi nhận proxy trả lỗi hay chuyển sang node còn sống.
4. Nếu chuyển sang node không có session replication, kiểm tra `isNew` và `visits`.
5. Bật một cơ chế state sharing/replication được thiết kế đúng trên staging, lặp lại và so sánh.
6. Kiểm tra khi node quay lại pool, route suffix/cookie/affinity được xử lý thế nào.

Đừng tắt node production đang phục vụ người dùng chỉ để thử session affinity. Mọi bài test cần giới hạn phạm vi và có rollback.

## 31. Bảng chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Mỗi request đến node khác dù có JSESSIONID | Proxy không bật sticky hoặc không nhận route suffix | Cấu hình route và cookie parsing; node marker |
| Cookie có `.tomcatA` nhưng proxy gửi sang B | Route mapping sai, A bị down hoặc fallback policy | So sánh Engine jvmRoute và BalancerMember route |
| Không thấy suffix trong JSESSIONID | Engine chưa đặt jvmRoute, app tạo cookie khác hoặc route được proxy cấp riêng | Kiểm tra server.xml, session creation và cookie thực |
| Thấy cookie nhưng session mới liên tục | Cookie Path/Domain/Secure/SameSite sai hoặc ID không khớp Manager | Dùng cookie jar, kiểm tra Context/cookie và Tomcat session logs |
| Login xong mất session | Session ID rotation, redirect/proxy scheme hoặc route sai | Theo dõi luồng login và cookie flags an toàn |
| Khi A chết, mọi user A bị logout | Sticky-only, session chỉ trong memory của A | Đánh giá replication/store hoặc fallback UX |
| Khi A chết, proxy trả 503 thay vì chuyển B | Strict affinity hoặc B không READY | Kiểm tra failover policy và readiness |
| Hai node cùng route | Image/config tạo trùng jvmRoute | Gán route duy nhất theo instance |
| Tải dồn vào một node | IP hash/NAT, long-lived sessions hoặc weighted policy lệch | Đo session count, request distribution và balancing method |
| Sau autoscale không tìm được route cũ | Backend route bị xóa hoặc Pod mới không có state | Service discovery, cookie TTL, failover |
| Cookie route đúng nhưng user bị 403 | Authorization thiếu role, không nhất thiết mất session | Kiểm tra Realm/security constraint và Principal |
| WebSocket đứt khi rollout | Kết nối gắn backend bị đóng | Thiết kế reconnect, drain timeout và state recovery |
| AJP không kết nối được | Firewall/secret/bind config không khớp | Kiểm tra mạng, Connector và proxy mod_jk |
| Proxy tạo redirect về HTTP | Forwarded scheme/host sai | Kiểm tra trusted proxy/RemoteIpValve |
| Replication bật nhưng session vẫn mất | Attribute không serializable, cluster communication lỗi, version lệch | Kiểm tra Manager, cluster logs, class compatibility |

Trình tự điều tra: **client cookie → public proxy → route mapping → backend health → Engine jvmRoute → đúng Host/Context → Session Manager → replication/store → nghiệp vụ**. Một HTTP 401 hoặc 403 không tự chứng minh sticky session lỗi; cần phân biệt mất session với thiếu quyền.

## 32. Checklist production

**Thiết kế và cấu hình**

- Xác định ứng dụng có thực sự cần server-side session affinity không.
- Chọn một cơ chế sticky rõ ràng: route suffix, proxy persistence cookie, IP hash hoặc policy khác.
- Nếu dùng `jvmRoute`, gán duy nhất và ổn định ở cấp Engine cho từng backend.
- Đồng bộ route ID Tomcat với cấu hình proxy/mod_jk.
- Đảm bảo health/readiness và failover policy có hợp đồng rõ ràng.
- Xác định hành vi khi node không thể phục vụ session đã dính vào nó.
- Kiểm tra đúng Host, Context path và cookie Path/Domain/Secure/SameSite.

**Bảo mật và dữ liệu**

- Không coi route suffix là authentication hoặc authorization.
- Dùng HTTPS ở biên, bảo vệ chặng backend theo mô hình đe dọa.
- Chặn client bypass proxy và tránh tin forwarded headers từ nguồn lạ.
- Bảo vệ `JSESSIONID`; không log/truyền session ID trong ticket hoặc metric label.
- Thực hiện session ID rotation khi login theo chính sách chống fixation.
- Không lưu dữ liệu nghiệp vụ quan trọng chỉ trong session memory.

**Vận hành và kiểm thử**

- Test ba request liên tiếp với một cookie jar và node marker.
- Test node failover có và không có replication/shared state.
- Test login/logout, URL rewriting (nếu được bật), session timeout và cookie rotation.
- Test rollout, draining, autoscale và route ID khi node bị thay thế.
- Theo dõi session mới bất thường, affinity hit/miss, fallback, error rate và tải từng node.
- Có kịch bản rollback khi cấu hình proxy và Engine jvmRoute không còn khớp.
- Xem xét loại bỏ sticky khi ứng dụng đã có kiến trúc stateless hoặc session store dùng chung đáp ứng yêu cầu.

## 33. Kết luận

**Sticky session** là một chính sách định tuyến giúp các request thuộc cùng một phiên quay lại backend đang giữ trạng thái. Trên Tomcat, **`jvmRoute`** cung cấp nhãn định tuyến ở cấp Engine, thường xuất hiện sau dấu chấm trong `JSESSIONID`. Để cơ chế này có tác dụng, proxy phải được cấu hình để hiểu đúng route và ánh xạ tới backend còn phục vụ.

Sticky routing **không phải session replication, session persistence, authentication hay bảo đảm high availability**. Khi node chết hoặc bị thay thế, ứng dụng có thể mất session trừ khi có cơ chế state sharing hoặc thiết kế phục hồi khác. Vì vậy, hãy phối hợp route mapping, cookie security, proxy health/readiness, chính sách failover, draining và kiểm thử trên nhiều node trước khi đưa vào production. Một hệ thống có khả năng mở rộng tốt là hệ thống biết rõ **trạng thái phiên được lưu ở đâu, ai quyết định đường đi của request và điều gì xảy ra khi backend đó không còn sẵn sàng**.
