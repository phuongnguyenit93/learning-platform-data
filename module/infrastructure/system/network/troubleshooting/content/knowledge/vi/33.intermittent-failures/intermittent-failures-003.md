# Đối chiếu sự cố với TTL, đổi DNS và tái phân phối endpoint

Một dịch vụ gọi `https://api.example.com` chỉ thất bại khoảng 10–15% yêu cầu trong 20 phút sau khi triển khai. Đội DNS xác nhận bản ghi A đã đổi sang IP khỏe và TTL chỉ 60 giây, nhưng một số tiến trình Java tiếp tục kết nối IP cũ. Cùng lúc, một đợt chuyển lưu lượng 90/10 sang phiên bản mới lại làm lỗi tập trung ở một endpoint. Kỹ sư quan sát dashboard tổng hợp thấy lỗi “ngẫu nhiên”, trong khi từng **IP đích, resolver, socket và thời điểm** cho thấy quy luật rất rõ.

Trong xử lý lỗi mạng gián đoạn, câu hỏi không phải chỉ là “DNS đang trả IP nào?”, mà là: **DNS trả gì cho ai, lúc nào, được cache ở đâu, ứng dụng thực sự chọn IP nào, kết nối đó còn sống bao lâu, và endpoint nào đã nhận request?** Thay một bản ghi DNS hoặc chỉnh TTL thường không tác động lập tức tới những kết nối TCP/TLS/HTTP/2/gRPC đã tồn tại; load balancer, service discovery và health check cũng có thể phân phối request không đúng tỷ lệ ta mong đợi trong thời gian ngắn.

Bài thuộc chương **Lỗi gián đoạn** của mô-đun **NETWORK_TROUBLESHOOTING**, rèn quy trình từ xác định triệu chứng/phạm vi ảnh hưởng đến kiểm tra DNS, IP, routing, TCP, TLS và HTTP bằng phép đo, log và packet capture để **khoanh vùng nguyên nhân thay vì thay cấu hình theo phỏng đoán**.

Các tên miền `api.example.com`, `old.api.example.com`, `new.api.example.com` cùng địa chỉ `192.0.2.10`, `192.0.2.20`, `198.51.100.40`, `203.0.113.80`, `2001:db8::10` chỉ là ví dụ dành cho tài liệu (không phải đích để phát traffic thực). Thí nghiệm cần sử dụng zone, resolver và ứng dụng thử nghiệm do bạn có quyền quản lý; không flush DNS cache, đổi weighted routing hoặc chuyển traffic production khi chưa có kế hoạch và phê duyệt.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt TTL trên câu trả lời DNS với **thời gian sử dụng IP trong ứng dụng** và **thời gian sống của kết nối TCP/HTTP/2/gRPC**.
2. Đọc các tầng cache: authoritative DNS → recursive resolver → OS stub/browser/runtime/application cache; xác định cơ chế nào đang giữ địa chỉ cũ.
3. Hiểu TTL của A/AAAA, CNAME, negative caching (`NXDOMAIN`/NODATA) và trường hợp resolver trả stale data; không đồng nhất “TTL 60s” với “mọi khách hàng đổi IP sau 60s”.
4. Lấy bằng chứng authoritative answer, recursive answer, effective DNS answer và **remote socket IP** ở đúng client, region, namespace, IP family và thời điểm.
5. Đối chiếu lỗi với thay đổi record, canary weight, DNS routing policy, load balancer target registration, readiness/health và drain/connection reuse.
6. Phân tích sai lệch tỉ lệ traffic mong đợi và thực tế vì DNS cache, resolver aggregation, keep-alive, session affinity và nhiều requests trên cùng connection.
7. Thiết kế thử nghiệm an toàn dùng `dig`/`Resolve-DnsName`/`resolvectl`/`curl --resolve`, log request ID, flow logs và TCP captures.
8. Nhận diện khi lỗi DNS chỉ là yếu tố chọn endpoint, còn nguyên nhân trực tiếp ở IPv6 route/TLS/SNI/firewall/backend; hoặc khi chính DNS lookup/cache gây lỗi.
9. Tạo timeline có tương quan TTL, sự kiện thay đổi, selected IP, socket age, HTTP status và network/TLS error, có negative controls để bác bỏ giả thuyết.
10. Viết incident report nêu mức chắc chắn, đề xuất sửa hẹp và nghiệm thu cả đường đi, đường về và kết quả nghiệp vụ.

## 2. Phân biệt ba lớp “đổi endpoint”

### 2.1. Đổi câu trả lời DNS

Authoritative DNS thay RRset, ví dụ từ `192.0.2.10` sang `192.0.2.20`, hoặc thêm A/AAAA. Recursive resolvers có thể tiếp tục giữ dữ liệu cũ tới khi cache hết hạn theo TTL còn lại. Cách chọn answer có thể khác theo resolver, geography, ECS, routing policy và thời điểm truy vấn.

### 2.2. Đổi đích của kết nối TCP/TLS mới

Application phải thực hiện **một DNS resolution/đọc cache có cập nhật**, chọn một address và bắt đầu **kết nối mới** tới endpoint tương ứng. DNS answer mới không buộc một socket đã `ESTABLISHED` với `192.0.2.10:443` chuyển sang `192.0.2.20:443`. TCP 5-tuple không đổi đích giữa chừng.

### 2.3. Đổi nơi xử lý request sau một VIP/load balancer

Ngay cả khi client luôn dial một VIP `203.0.113.80:443`, target group có thể đổi backend A→B theo health/readiness/weights/session affinity. Trong L7 reverse proxy, client→VIP và proxy→backend là **hai connection legs** có policies/lifetimes khác nhau. Một incident có thể không liên quan tới thay DNS public, dù backend distribution thay đổi.

~~~mermaid
flowchart LR
  APP["Ứng dụng client"] --> CACHE["Resolver/cache"]
  CACHE --> DNS["DNS answer: IP A hoặc IP B"]
  APP --> TCP["TCP/TLS connection tới selected IP"]
  TCP --> VIP["VIP / Load balancer nếu có"]
  VIP --> BE1["Backend v1"]
  VIP --> BE2["Backend v2"]
  LOG["Request ID / upstream logs"] -.-> BE1
  LOG -.-> BE2
~~~

**Phân biệt trên bảng sự cố:** `DNS answered A`, `socket connected A` và `request served by backend A` là **ba trường khác nhau**. Khi chỉ có log hostname, ta chưa biết endpoint nào thực nhận traffic.

## 3. TTL là gì và không phải là gì?

### 3.1. TTL gắn với DNS resource record

Trong DNS, TTL (time to live) đi kèm resource records; recursive caching resolver có thể giữ RRset tới một khoảng thời gian do authoritative trả (theo policy/implementation của resolver). Khi hỏi recursive resolver, TTL trong response thường là **thời gian cache còn lại**, có thể thấp dần tới 0. Cùng một record hỏi trực tiếp authoritative và hỏi recursive có thể thấy TTL khác nhau mà **không phải xung đột**.

~~~text
t=00s  Authoritative A api.example.com = 192.0.2.10, TTL=120s
t=10s  Resolver R1 truy vấn và cache A/TTL~120s
t=50s  Client X hỏi R1, nhận A=192.0.2.10, remaining TTL~80s
t=60s  Authoritative thay A thành 192.0.2.20, TTL=60s
t=65s  Client X hỏi R1, vẫn có thể nhận A=192.0.2.10 từ cache
t=130s R1 cache cũ hết; truy vấn lại, có thể nhận A=192.0.2.20
~~~

Timeline là ví dụ đơn giản, **giả sử không có serve-stale/prefetch, resolver policy overrides hoặc caches phía client**. Không suy tất cả resolvers hết cache cùng giây vì chúng truy vấn authoritative vào các thời điểm khác nhau.

### 3.2. TTL không phải hạn sử dụng socket

DNS cache hết hạn chỉ ảnh hưởng tới **lần resolution sau**. Một HTTP/1.1 keep-alive connection hoặc HTTP/2/gRPC channel có thể sống thêm nhiều phút/giờ nếu không bị đóng và được reuse; client thậm chí không gọi DNS lại khi còn dùng socket/channel. Một application có manual IP cache hoặc connection pool riêng cũng có thể giữ endpoint theo policy khác.

### 3.3. TTL không phải mục tiêu rollout tuyệt đối

TTL thấp giúp các resolvers tuân thủ TTL tái truy vấn sớm hơn, nhưng tăng DNS query rate và không bảo đảm toàn bộ clients đổi đúng thời hạn vì cache hierarchy, DNS failure/serve-stale, local override, client libraries, sticky connections, DNS rebinding protection và traffic đã được kết nối. TTL cao có thể giảm query rate nhưng làm quá trình rút endpoint diễn ra chậm hơn.

### 3.4. TTL và thời gian kể từ thay đổi khác nhau

Nếu tăng tốc một đợt migration từ TTL 3600 xuống 60 **ngay lúc đổi IP**, một số resolvers vẫn giữ RRset **cũ với TTL 3600** cho tới khi hết hạn. Giảm TTL cần thực hiện **trước** planned change đủ lâu để caches với TTL cao có cơ hội hết. Không áp kế hoạch này vào emergency change một cách máy móc: khi sự cố hiện hữu, cần cân nhắc cách bảo vệ old endpoint/drain và rút traffic nhanh qua LB khi có thể.

## 4. A/AAAA, CNAME và chuỗi TTL nhiều tầng

### 4.1. Một hostname có thể đi qua CNAME

~~~text
api.example.com.      CNAME  edge.example.net.    TTL 300
edge.example.net.     A      192.0.2.10           TTL 60
edge.example.net.     AAAA   2001:db8::10         TTL 60
~~~

CNAME và A/AAAA có TTL **riêng**; resolver có thể cache từng thành phần. Khi thay A của `edge.example.net`, client/resolver giữ CNAME cũ nhưng hỏi lại A mới vẫn có thể ra endpoint mới; khi đổi **target CNAME**, cache CNAME có thể tiếp tục trỏ tới target cũ dù A TTL ngắn. Không áp TTL của record A lên mọi mắt xích trong chuỗi.

### 4.2. A và AAAA có thể đi đường khác

Client dual-stack có thể nhận A và AAAA. OS/library sử dụng chính sách địa chỉ, Happy Eyeballs hoặc family preference để chọn IP kết nối; logs DNS chứa cả hai địa chỉ nhưng **không cho biết IP thật được dial**. Một IPv6 path lỗi có thể làm kết nối chậm/không ổn định trong khi IPv4 luôn khỏe; test cần tách `curl -4`/`curl -6` và effective remote IP.

### 4.3. RRset nhiều địa chỉ không đảm bảo chia đều requests

~~~text
api.example.com  60  IN  A  192.0.2.10
api.example.com  60  IN  A  192.0.2.20
~~~

Resolver có thể trả cả RRset và reorder. Client không nhất thiết dùng round-robin đúng 50/50: một process chọn địa chỉ đầu tiên, một client pool giữ connection lâu, một resolver caching serve cùng thứ tự, hoặc Happy Eyeballs chọn theo network path. “DNS có hai A” không phải cam kết 50% HTTP requests tới mỗi backend.

### 4.4. DNS alias, CNAME flattening và provider-managed endpoint

Một số DNS providers có alias/ANAME/flattening, trả A/AAAA mà không hiện CNAME ở client, với behavior TTL/health/georouting riêng. Một managed load balancer hostname có thể resolve nhiều IP thay đổi theo provider. Đọc **effective authoritative and recursive answers** chứ không suy từ loại object hiển thị ở dashboard.

## 5. Cache ở đâu? Vẽ theo từng tầng

~~~mermaid
flowchart LR
  AUTH["Authoritative DNS"] --> REC["Recursive resolver R1/R2"]
  REC --> OS["OS stub / local forwarder"]
  OS --> RUN["Runtime: JVM/Netty/browser/app cache"]
  RUN --> CHAN["Client connection pool / HTTP2 channel"]
  CHAN --> EP["Remote socket / backend"]
~~~

Không phải mọi client có tất cả các tầng, hoặc đi qua chúng theo đúng một đường cố định. JVM có thể dùng name-service provider, OS APIs hay library DNS resolver; browser có thể dùng DNS-over-HTTPS (DoH); container thường dùng DNS forwarder/CoreDNS. Khi một tầng trả answer cũ, tầng kế tiếp có thể giữ lại độc lập.

### 5.1. Authoritative DNS

Trả record set theo cấu hình/health policy/geo/ECS; TTL là thuộc tính của record được trả. Nếu authoritative ở các nameservers khác nhau trả dữ liệu không đồng nhất sau change, có thể là replication/control-plane lag hoặc cấu hình split DNS; cần hỏi **từng authoritative NS** khi có quyền. Không gọi đó là “Internet DNS propagation” mà không biết điểm nào khác.

### 5.2. Recursive resolver

Cache positive records, negative answers và có thể thực hiện serve-stale/prefetch/TTL clamp. Hai recursive resolvers có thể trả địa chỉ khác nhau trong cùng phút. Hỏi một public resolver bằng `@1.1.1.1` **không chứng minh** ứng dụng sử dụng resolver đó.

### 5.3. OS stub/local cache

Windows DNS Client, systemd-resolved, nscd, dnsmasq hoặc resolver trong container có thể giữ cache hoặc chuyển tiếp. Không mặc định Linux nào cũng có `systemd-resolved`/`nscd`; `getent hosts` có thể sử dụng NSS, `/etc/hosts`, mDNS và các nguồn khác, không chỉ DNS. Đây là lý do `dig` và kết quả của application API có thể khác.

### 5.4. Runtime/application cache

Java `InetAddress`, Netty DNS resolver, OkHttp/JDK HttpClient, browser cache hoặc custom service discovery có cache/selection riêng, tùy version và configuration. Một JVM duy trì IP cũ không nhất thiết do recursive resolver trả cũ: có thể Java đã cache record, pool đang reuse socket, application tự giữ `InetSocketAddress` hoặc client không resolve lại.

### 5.5. Connection pool là một tầng kéo dài endpoint lifetime

Ngay cả khi mọi cache DNS hết hạn, pool đang chứa sockets tới IP cũ vẫn có thể phục vụ requests. Vì vậy **DNS TTL histogram và active connection age** cần được xem cạnh nhau. Nếu một app restart làm lỗi tạm biến mất, điều đó có thể do vừa xóa runtime cache vừa đóng sockets cũ; **không** chứng minh duy nhất DNS cache lỗi.

## 6. Negative caching: NXDOMAIN và NODATA có TTL riêng

### 6.1. Negative result cũng có thể được cache

Nếu `api.example.com` chưa tồn tại trong một khoảng ngắn khi rollout, recursive resolver có thể cache **NXDOMAIN** (tên không tồn tại) hoặc **NODATA** (tên tồn tại nhưng không có loại record được hỏi) theo thông tin SOA/negative caching policy. Sau khi tạo record mới, một số clients tiếp tục nhận lỗi đến khi negative cache hết hiệu lực.

~~~text
t=00s  Client R hỏi new-api.example.com A, authoritative trả NXDOMAIN
t=02s  R cache negative response theo negative TTL
t=30s  Team tạo A mới ở authoritative
t=35s  R vẫn trả NXDOMAIN từ negative cache
t=??   Cache negative hết; R hỏi lại và nhận A mới
~~~

Negative TTL không phải TTL của một A record chưa tồn tại; semantics theo DNS protocol/SOA và implementation. Không đoán từ một số cố định 30s/60s.

### 6.2. Phân biệt NXDOMAIN, NODATA và SERVFAIL

| Response | Ý nghĩa cơ bản | Điều cần kiểm |
| --- | --- | --- |
| `NXDOMAIN` | QNAME bị đánh giá không tồn tại | Cấu hình zone, authoritative, negative cache |
| `NOERROR` nhưng không có A/AAAA thích hợp | Tên có thể tồn tại, record type đang hỏi không có | A vs AAAA, CNAME chain, NODATA handling |
| `SERVFAIL` | Resolver/server xử lý thất bại | DNSSEC, authoritative reachability, resolver health, recursion |
| `REFUSED` | Resolver/server từ chối truy vấn | ACL/policy, recursion restriction |
| Timeout | Không nhận DNS response trong deadline | UDP/TCP 53, DoH/DoT, resolver loss/overload |
| Trả A/AAAA khác mong đợi | Có thể hợp lệ do policy/region/cache | Actual resolver, ECS, TTL, split horizon |

Đừng gọi `SERVFAIL` là NXDOMAIN: bộ nhớ đệm negative và retry semantics có thể khác. Một record được tạo không sửa được lỗi resolver unreachable. Một query A thành công không chứng minh AAAA hay DNSSEC cũng ổn.

### 6.3. Cẩn trọng khi “xóa cache” để thử

Xóa cache toàn hệ thống hoặc restart DNS resolvers trên production có thể tăng đột ngột query load, thay toàn traffic distribution và làm mất evidence. Trước tiên so authoritative và recursive answers, TTL remaining, log/traces tại application; dùng test resolver/namespace riêng khi cần. Chỉ flush cache của một client được phép, có rollback/canary rõ ràng.

## 7. Serve-stale, prefetch và TTL overrides

### 7.1. Serve stale có thể trả record quá tuổi

Một số recursive resolvers hỗ trợ trả dữ liệu cũ khi authoritative/forwarders không reachable hoặc theo policy. Do đó ngay cả khi TTL hiển thị về 0, một answer cũ có thể xuất hiện để giữ availability. Cần xem resolver configuration/metrics và upstream DNS health; **không** khẳng định mọi resolver đều tuân theo “hard cutoff TTL”.

### 7.2. Resolver có thể giảm hoặc nâng minimum TTL

DNS forwarder/caching provider có thể clamp/min/max TTL, negative TTL hoặc prefetch tùy policy. Nếu authoritative TTL 30s nhưng resolver/Java vẫn giữ answer nhiều phút, cần phân biệt resolver TTL override, runtime cache TTL, socket reuse và log thời gian. Không kết luận DNS provider vi phạm TTL khi thực chất app không truy vấn lại.

### 7.3. Split-horizon và policy-based answers

Nội bộ cùng hostname có thể trả private IP, Internet trả public IP. Corporate resolver/VPN split DNS, Kubernetes namespace search suffix, geo/ECS routing và CDN health policies làm cùng tên có nhiều câu trả lời **đều đúng với context riêng**. Để so, ghi resolver IP, source network/region, client subnet nếu EDNS Client Subnet được dùng, DNS query type và time.

### 7.4. Authoritative TTL thấp không chứng minh request re-resolve

Quan sát authoritative query metrics tăng sau khi giảm TTL không có nghĩa từng Java process đã đổi IP; recursive resolver có thể hỏi thay cho hàng nghìn clients, và pooled sockets vẫn ở endpoint cũ. Đo **actual remote IP distribution** theo request mới là phép đối chiếu quyết định.



## 8. Địa chỉ DNS trả về khác IP socket thực sự kết nối

### 8.1. Bốn câu hỏi, bốn điểm đo

~~~text
Q1: Authoritative DNS trả gì?       A/AAAA/CNAME, TTL, policy
Q2: Resolver ứng dụng đang dùng trả gì?  Cache, TTL remaining, DNS error
Q3: Process đã chọn địa chỉ nào?    OS/JVM resolver, address family, proxy
Q4: TCP/TLS socket đang peer với ai? Remote IP:port, connection age, LB backend
~~~

Chỉ sau khi trả lời Q4 mới có thể quy “10% request tới endpoint B bị lỗi”. Một `dig api.example.com` chạy trên jumpbox không thay thế Q2/Q3 của Java process khác hoặc một Pod có resolver riêng.

### 8.2. Socket peer không nhất thiết là origin IP

Nếu ứng dụng dùng HTTP CONNECT proxy hoặc service mesh egress gateway, TCP peer của ứng dụng là **proxy**, proxy mới resolve origin và mở một connection khác. Với L7 proxy, có ít nhất hai legs: client→proxy và proxy→origin. Nếu app log chỉ có `remote=10.42.0.20` (proxy), phải lấy upstream selected destination từ proxy log/traces thay vì gán 10.42.0.20 là origin v1/v2.

### 8.3. Remote IP đổi nhưng backend không đổi, hoặc ngược lại

VIP/CDN/anycast có thể dùng nhiều IP nhưng chọn chung backend pool; một VIP không đổi lại có thể được LB tái phân phối tới backend khác. DNS answered IP, TCP remote IP và selected backend ID nên được ghi riêng.

| Quan sát | Chứng minh được | Chưa chứng minh |
| --- | --- | --- |
| `dig A` có IP B | Resolver được hỏi trả B | App đã dial B |
| Java DNS result có B | Java resolver trả/giữ B | HTTP pool đã tạo socket tới B |
| Client socket remote IP B | TCP connection đang peer B | LB chọn backend B |
| LB log `upstream=B` | Request/flow đến backend B theo log | Backend xử lý nghiệp vụ thành công |
| HTTP 503 + request ID | Có L7 responder báo 503 | Chính DNS sai hoặc B là endpoint lỗi |

### 8.4. Không quên source IP và family

Hai clients cùng remote IP có thể dùng source IP/NIC/subnet khác và chịu firewall/NAT/route khác; một dùng IPv6, một IPv4. Ghi source process/Pod/node, actual remote tuple, DNS answer, IP family, UTC và request ID khi điều tra lỗi ngắt quãng.

## 9. Java, Netty và runtime DNS caching

### 9.1. Java `InetAddress` và TTL của cache

Java có các chính sách DNS cache trong security properties (ví dụ `networkaddress.cache.ttl` và `networkaddress.cache.negative.ttl`). Effective behavior phụ thuộc JDK/version, security manager legacy behavior, security policy, name-service provider và application/framework DNS implementation; **không giả định Java mặc định cache vĩnh viễn hoặc luôn đúng TTL authoritative**.

Một application tự giữ `InetAddress` hoặc cấu hình cache dài có thể dùng IP cũ ngay cả sau khi recursive resolver đã cập nhật. Ngược lại, một runtime trả IP mới không buộc HTTP pool đổi socket sẵn có.

### 9.2. Kiểm cấu hình của JVM đang chạy

~~~bash
# Trong môi trường có quyền, lấy PID và command line của JVM đúng process.
jcmd -l
jcmd PID VM.system_properties
jcmd PID VM.command_line
~~~

Các lệnh trên là **read-only diagnostics** nhưng có thể hiển thị environment/system properties nhạy cảm; không chia sẻ nguyên output chứa secrets. Một số security properties không hiện trong `VM.system_properties` vì được đọc từ `java.security` hoặc cấu hình runtime theo provider; **sự vắng mặt trong output không chứng minh giá trị mặc định**. Không tự sửa `java.security` ở production hay restart JVM chỉ để đoán.

Nếu cần kiểm effective cache policy, dùng source code/config và application-level instrumentation có kiểm soát để ghi DNS lookup timing/answers, JDK version, framework client DNS resolver. Tránh dùng private JDK APIs hoặc reflection production chỉ để đọc cache.

### 9.3. Netty/Reactor DNS resolver có policy riêng

Netty `DnsNameResolver`/client framework có thể dùng cache TTL/min/max/negative TTL và channel pooling khác Java `InetAddress`. Với Reactor Netty/Netty, không suy từ `networkaddress.cache.ttl` của JVM rằng event-loop resolver cũng có cùng cache. Kiểm resolver implementation, current configuration, connection provider metrics và client logs.

### 9.4. JDK HttpClient, Apache, OkHttp và gRPC

Mỗi client có cách resolve/connect/pool khác nhau. JDK HttpClient có thể reuse connections theo protocol; Apache HttpClient có route pools và connection TTL/idle policies; OkHttp có connection pool/DNS interface; gRPC Java channels thường giữ HTTP/2 transport và có resolver/load-balancing policy riêng. Không có một lời giải “set JVM TTL=30” chữa mọi HTTP/gRPC endpoints.

### 9.5. Phân biệt DNS cache tồn tại với socket tồn tại

~~~text
t0:  Java resolve api.example.com -> 192.0.2.10
t1:  Java HTTP client connects to 192.0.2.10
t2:  DNS cache record expires; resolver now returns 192.0.2.20
t3:  Existing keep-alive socket to 192.0.2.10 is reused
t4:  A new connection may choose 192.0.2.20 if client resolves again
~~~

Nếu Java logs cho thấy new DNS answer nhưng socket peer vẫn old IP, việc tăng DNS refresh frequency **không đủ**: phải xem connection drain/lifetime, connection pool behavior và HTTP/2/gRPC channel refresh. Ngược lại, nếu new connections vẫn chọn old IP, kiểm runtime cache/resolver/OS/authoritative.

## 10. Keep-alive, HTTP/2, gRPC và connection pinning

### 10.1. HTTP/1.1 persistent sockets

Sau một HTTP response, client có thể giữ TCP/TLS connection nhàn rỗi để reuse. Giảm DNS TTL xuống 30s không làm socket đã established đổi remote IP. Idle/max lifetime và server/LB close policy quyết định thời gian nó có thể tiếp tục dùng. Một pool có nhiều sockets tới cả old/new IP có thể khiến lỗi xen kẽ cho đến khi old sockets được đóng.

### 10.2. HTTP/2 và gRPC multiplexed channels

Một HTTP/2 connection hỗ trợ nhiều streams; gRPC channel có thể giữ transport lâu và gửi nhiều RPCs tới một backend/endpoint đã được chọn. HTTP/2 SETTINGS, GOAWAY, max concurrent streams, keepalive và resolver re-resolution/load-balancing policy ảnh hưởng điều phối. Không suy “TTL 60s nên mọi gRPC call sau 60s sẽ chuyển IP”.

Một số clients hỗ trợ DNS resolver refresh và LB policies như pick-first/round-robin hoặc nhiều subchannels, nhưng semantics theo client/version/config. Phải kiểm actual channel state/subchannel selected address thay vì chỉ DNS answers.

### 10.3. HTTP/2 connection coalescing và CDN

Client có thể tái sử dụng một HTTP/2 connection cho nhiều origins khi các điều kiện certificate, DNS/IP, connection policy và implementation cho phép. Điều này càng khiến hostname không map 1:1 với TCP socket. Nếu điều tra SNI/Host/authority, ghi hostname request và remote IP/port, TLS ALPN, chosen server certificate và relevant CDN/proxy logs.

### 10.4. “Restart ứng dụng thì hết lỗi” chứng minh gì?

Restart đóng sockets, reset runtime DNS caches, làm lại handshake, chọn endpoint mới và có thể đổi instance/node. Đó là **nhiều biến cùng lúc**; hết lỗi sau restart không chứng minh nguyên nhân chỉ là DNS TTL. Để tách, kiểm trước/sau **new vs reused sockets**, resolver answers, backend health, route/NAT và thời điểm deploy. Dùng canary có phê duyệt thay vì restart cả fleet.

### 10.5. Convergence của requests không đồng thời convergence của connections

Khi một số persistent sockets vào IP cũ vẫn khỏe, request distribution có thể bị “dính” vào old endpoint dù DNS RRset mới không còn nó. Ngược lại, một old endpoint đã đóng sockets tạo transient errors ngay khi client còn cache IP. Cần đo cả **new connections per IP** và **requests per IP/backend**.

## 11. Tái phân phối endpoint: DNS, LB và service discovery

### 11.1. Ba kiểu phân phối phổ biến

| Cơ chế | Điểm quyết định | Tác động chính |
| --- | --- | --- |
| DNS nhiều A/AAAA | Resolver/client chọn IP khi resolve/connect | New connections có thể tới IP khác; sockets cũ không đổi |
| DNS weighted/latency/geo routing | Authoritative policy trả record set khác theo query context | Resolver caching và nguồn query tạo độ lệch so với request rate |
| L4/L7 load balancer | LB chọn target trong mỗi flow/request tùy mode | Backend có thể đổi dù client giữ cùng VIP |
| Kubernetes Service/EndpointSlice | Proxy/eBPF/iptables/mesh/channels theo triển khai | Pod IP targets thay đổi, DNS Service name có thể vẫn giữ ClusterIP |
| gRPC service discovery | Resolver/LB policy chọn subchannel/address | HTTP/2 connection pinning/health ảnh hưởng phân phối |
| CDN/Anycast/edge | Network edge/PoP và DNS/anycast policy | Cùng hostname/IP có thể nhận ở địa điểm khác |

Không gọi mọi thay đổi backend là “DNS round-robin” nếu client chỉ dùng VIP cố định. Tìm **thành phần sở hữu quyết định chọn endpoint** và log request-to-target ở đúng tầng.

### 11.2. DNS weights không đồng nghĩa percent HTTP traffic

Nếu một DNS provider trả endpoint A weight 90 và B weight 10, tỷ lệ này có thể áp dụng cho **quyết định trả answer ở authoritative/query level** theo policy chứ không cam kết 90/10 tất cả request HTTP. Một recursive resolver phục vụ 10.000 clients có thể cache một answer và làm nhiều request cùng endpoint; connection pooling, source geolocation, health/canary policy và cache timing còn tạo skew.

### 11.3. Weighted LB khác weighted DNS

LB có thể phân phối từng connection/request theo weights với các ngoại lệ (sticky session, slow start, zone affinity, backend health và HTTP/2 streams); weighted DNS lại chịu cache/resolver aggregation trước khi client kết nối. Khi đo actual canary exposure, lấy tỷ lệ **server-side requests** gắn version/endpoint, không lấy tỷ lệ DNS queries làm đại diện.

### 11.4. Rút endpoint và scale down

Một target bị mark unhealthy hoặc bị remove khỏi DNS không có nghĩa connections đang hoạt động tự bị đóng an toàn. Cần drainage/connection termination semantics của LB/proxy, application SIGTERM readiness, Kubernetes preStop/termination grace, client retries và long-lived streams. Không xóa old endpoint ngay khi authoritative trả RRset mới nếu còn resolver caches/sockets phụ thuộc nó.

### 11.5. DNS failover không tự chữa backend-layer errors

Nếu DNS health policy loại IP unreachable, clients vẫn có thể cache IP cũ hoặc reuse sockets. Nếu VIP vẫn tới backend unhealthy do health check không phản ánh business path, DNS public có thể hoàn toàn chính xác trong lúc HTTP 503. Cần kiểm root cause ở **đúng tầng distribution**.

## 12. Tỷ lệ lỗi và lựa chọn endpoint: đo theo thống kê

### 12.1. Mô hình hai endpoints

Giả sử endpoint A khỏe với failure rate 0,2%, endpoint B lỗi với failure rate 80%, và thực tế 12% requests đến B (đo ở backend):

\[
P(\text{fail}) \approx 0{,}88 \times 0{,}002 + 0{,}12 \times 0{,}80
  = 0{,}09776 \approx 9{,}8\%.
\]

Đây là trung bình có trọng số dưới giả định mỗi nhóm có rate ổn định trong cùng time window; không chứng minh mọi request độc lập. Dùng **actual request share**, không lấy DNS weight 12% làm xác suất khi resolver/cache làm sai lệch.

### 12.2. Vì sao lỗi gián đoạn có thể chỉ ở một số clients?

- Một nhóm users dùng recursive resolver R1 trả IP cũ; nhóm khác dùng R2 trả IP mới.
- Một nhóm Java processes giữ gRPC channels tới backend lỗi.
- Một Availability Zone/PoP có route/NAT/TLS behavior khác.
- Weighted DNS/canary chỉ đưa một phần new connections tới v2 lỗi.
- Session affinity giữ một user tới bad backend.
- IPv6 capable clients chọn AAAA tới endpoint có firewall/route lỗi; IPv4-only clients không gặp.
- Cache negative NXDOMAIN tác động chỉ nhóm đã truy vấn tên mới quá sớm.

Lỗi “10% toàn hệ” không có nghĩa mọi users hỏng 1 trên 10 request; có thể là **10% users lỗi 100%**. Đo **per-client/per-resolver/per-endpoint rate** để không gộp hai phân phối khác nhau.

### 12.3. Quy tắc tính tỷ lệ có mẫu số

~~~text
Window: 09:00–09:10 UTC
Backend A: 36,000 requests, 72 failures   -> 0.2%
Backend B: 4,000 requests, 3,200 failures  -> 80%
Total:     40,000 requests, 3,272 failures -> 8.18%
~~~

Ghi rõ requests/flows được đếm trước hay sau retries. Nếu tính user-facing failures sau retry, error rate có thể thấp hơn backend attempt error rate; nếu tăng retries, backend QPS có thể cao hơn original user demand. Tách user request, network attempt và target selected để tránh double-count.

### 12.4. Confidence và sample size

Canary 1% trên 100 requests chỉ có khoảng 1 request kỳ vọng tới B; không thể kết luận B khỏe từ một vài successes. Tỷ lệ 90/10 cũng có dao động ngẫu nhiên trong cửa sổ ngắn và bị lệch do sticky caches. Dùng đủ samples, theo dõi confidence interval/stratification và đừng khẳng định DNS weighting “sai” chỉ vì phân phối 85/15 trong 100 requests.

### 12.5. Chọn đơn vị quan sát phù hợp

- DNS query-level: hỏi authoritative policy ra answer nào.
- Resolver-level: cache nào trả answer nào.
- Connection-level: remote IP nào được dial, bao nhiêu TCP/TLS sessions.
- Request-level: backend/version nào xử lý bao nhiêu HTTP/gRPC calls.
- User-level: người dùng nào lỗi liên tục, phiên nào bị stick.
- Business-level: tỷ lệ giao dịch thành công sau retries.

Không thay thế các chỉ số trên bằng một biểu đồ “DNS errors total” không có dimensions.

## 13. Endpoint health, readiness, drain và rolling changes

### 13.1. Chạy được port chưa chắc phục vụ được nghiệp vụ

Một health check L4/TCP có thể pass trong khi HTTP `/checkout` fail vì database dependency hoặc app chưa ready. DNS failover/LB health policy có thể giữ endpoint “healthy” sai. Khi lỗi chỉ sau rollout, cần đối chiếu **health check path/method/Host/auth/dependency** với request thật, không chỉ route và TTL.

### 13.2. Khi chuyển 90/10 sang v2

~~~text
09:00  Weighted DNS: v1 100%, v2 0%
09:10  Change policy to v1 90%, v2 10%
09:10  Resolver R1 cached answer v1 until 09:12
09:11  Resolver R2 selects v2, many clients behind R2 reuse it
09:12  R1 refresh; new connections may choose v2
09:15  v2 error rate rises on certain API path
09:20  Policy restored v1 100%
09:30  Some pooled sockets still point to v2, or stale cached answers remain
~~~

Các timestamp chỉ là minh họa. Rollback DNS policy có thể **không rút ngay toàn bộ traffic khỏi v2** vì còn caches/sockets, và v2 có thể nhận long-lived connections. Quan sát actual backend version traffic trước khi tuyên bố rollback hoàn tất.

### 13.3. Drain an toàn cần phối hợp nhiều tầng

- Dừng nhận **new requests/new connections** vào endpoint theo LB/discovery.
- Giữ đủ thời gian cho in-flight requests/streams hoàn tất nếu có thể.
- Client retry có kiểm soát đối với requests an toàn/idempotent.
- Health/readiness và target deregistration phản ánh phục vụ nghiệp vụ.
- DNS caching/connection lifetime của clients được tính vào kế hoạch.
- Có rollback nếu endpoint mới không khỏe, nhưng không kill old path trước khi clients chuyển.

### 13.4. DNS TTL thấp không thay thế LB draining

Một old endpoint đã bị xóa khỏi authoritative nhưng vẫn có in-flight gRPC streams có thể cần drain từng stream; ép đóng socket sẽ làm requests fail ngay. Ngược lại, giữ old endpoint vô hạn có thể gây phát sinh traffic khó kiểm. Chọn deadline/drain window từ **measured connection age, cache behavior và business SLO**, không chỉ lấy TTL làm sole window.

### 13.5. Health changes có độ trễ và flapping

LB health thresholds, probe intervals, readiness propagation, DNS failover decision và clients caching tạo độ trễ tích lũy. Khi endpoint flaps healthy/unhealthy, weighted selection có thể thay liên tục và mỗi resolver/connection nhìn một trạng thái khác nhau. Ghép **health transition log** với DNS answer/remote IP và request IDs theo UTC; tránh tái cấu hình liên tiếp gây khó quan sát.



## 14. Timeline: planned change, cache window và rollback

### 14.1. Chuẩn bị trước thay đổi có kế hoạch

Với migration A→B, nếu old TTL đang 3600 giây, nhóm vận hành thường cần giảm TTL **trước change** và quan sát authoritative/recursive TTL còn lại, sau đó mới đổi record. Các bước mẫu:

~~~text
T-2h:  Reduce old RRset TTL (and relevant CNAME TTL) with approval
T-1h:  Observe recursors refreshing with new TTL
T0:    Switch/weight answers toward B
T+5m:  Measure requests actually reaching B, errors by endpoint
T+10m: If failures exceed stop criteria, restore DNS weights
T+...: Keep A/B safe during observed cache + connection drain window
~~~

Không có mốc T-1h đúng cho mọi hệ: cần biết **TTL cũ lớn nhất có hiệu lực**, cache overrides, resolver lag và actual connection lifetime. DNS convergence không chuyển tất cả clients cùng một thời điểm.

### 14.2. Emergency mitigation không giống planned migration

Khi B gây lỗi nghiêm trọng, không nhất thiết chờ hết TTL mới giảm DNS weight hoặc deregister target. Nhưng phải biết **thành phần nào thật sự chọn backend**: LB/VIP có thể rút target cho các kết nối mới nhanh hơn đổi authoritative DNS, trong khi old pooled TCP/gRPC streams vẫn tồn tại. Thực hiện theo stop criteria có owner, giữ old path đủ an toàn trong thời gian drain.

### 14.3. Đọc graph sau rollback

Sau rollback, DNS query share tới B có thể giảm trước; new TCP connections tới B giảm sau; requests tới B giảm chậm hơn vì keep-alive/gRPC streams. Một số recursive resolvers vẫn giữ TTL của answer B. Không gọi rollback thất bại chỉ vì còn traffic cũ trong drain window, nhưng nếu endpoint B gây nguy hiểm cần áp target-level mitigation thay vì chờ cache tự hết.

### 14.4. Ghi từng phiên bản cấu hình

| UTC | Authoritative RRset | Recursive R1/R2 | New connections | Requests A/B | Error |
| --- | --- | --- | --- | --- | --- |
| 09:00 | A TTL300 | R1=A, R2=A | A | A 100% | 0,2% |
| 09:05 | A/B weighted | R1=A, R2=B | A/B | B 15% | 12% |
| 09:10 | A/B weighted | TTL khác nhau | mixed | B 25% | 20% |
| 09:15 | A only | còn cache B | mixed | B 8% | 6% |
| 09:25 | A only | mostly A | mostly A | B 1% | 1% |

Ví dụ giả định. Đo **cùng time buckets, cách đếm attempts và source group**; tỷ lệ DNS queries không nhất thiết bằng tỷ lệ HTTP requests.

## 15. Dual-stack, Happy Eyeballs và IPv6 “chỉ lỗi ở một số máy”

### 15.1. A và AAAA đồng thời

~~~text
api.example.com A     192.0.2.20
api.example.com AAAA  2001:db8::20

Client IPv4-only:
  TCP -> 192.0.2.20:443 -> HTTP 200

Client dual-stack:
  Try/choose 2001:db8::20:443 -> timeout due to IPv6 route/ACL
  May fall back to IPv4, depending on implementation and timers
~~~

Một số runtime/browser có cơ chế Happy Eyeballs để cạnh tranh các families và chọn kết nối khả dụng, nhưng fallback timing khác nhau. Kết quả lỗi chỉ xảy ra ở dual-stack clients không chứng minh TTL sai: có thể IPv6 route/NSG/NACL/TLS/backend chưa đồng bộ IPv4.

### 15.2. Kiểm riêng IP family từ nguồn thật

~~~bash
# Chỉ chạy tới hostname và endpoint do bạn có quyền kiểm thử.
dig api.example.com A
dig api.example.com AAAA

curl -4 --retry 0 --connect-timeout 3 --max-time 10 \
  -sS -o /dev/null \
  -w 'IPv4 remote=%{remote_ip} code=%{http_code} connect=%{time_connect}s\n' \
  https://api.example.com/health

curl -6 --retry 0 --connect-timeout 3 --max-time 10 \
  -sS -o /dev/null \
  -w 'IPv6 remote=%{remote_ip} code=%{http_code} connect=%{time_connect}s\n' \
  https://api.example.com/health
~~~

Nếu không có IPv6 assigned/route, `curl -6` fail không đủ khẳng định authoritative AAAA record sai. Kiểm architecture và expected dual-stack. Với IPv6, ICMPv6 Packet Too Big phục vụ PMTUD; chặn tất cả ICMPv6 có thể tạo lỗi payload lớn dù TCP connect pass.

### 15.3. Địa chỉ mới đúng nhưng TLS chưa đúng

DNS trả IP B, TCP connect B pass, nhưng TLS báo certificate mismatch/incorrect SNI hoặc ALPN. Đó là lỗi cấu hình TLS/virtual host hoặc endpoint B, **không** tự là DNS propagation. Chỉ clients/resolvers chọn B gặp lỗi, tạo cảm giác gián đoạn. Giữ hostname/Host/SNI khi ép IP để đo đúng.

## 16. Đo authoritative và recursive DNS bằng dig

### 16.1. Đọc answer và remaining TTL

~~~bash
# Ví dụ tên tài liệu; thay bằng tên trong zone được phép.
dig api.example.com A +noall +answer +ttlid
dig api.example.com AAAA +noall +answer +ttlid
dig api.example.com CNAME +noall +answer +ttlid

# Hỏi resolver cụ thể (địa chỉ trong ví dụ là placeholders).
dig @192.0.2.53 api.example.com A +noall +answer +ttlid
dig @192.0.2.54 api.example.com A +noall +answer +ttlid

# Xem response status, authority, DNS timing.
dig @192.0.2.53 api.example.com A
~~~

`192.0.2.53`/`192.0.2.54` là địa chỉ tài liệu, **không** có nghĩa các resolver thực ở đó. Không lập vòng lặp query dày đặc tới public nameservers; DNS provider/recursor có thể rate limit.

### 16.2. Hỏi từng authoritative NS nếu có quyền

~~~bash
# Chỉ khi ns1 thực sự authoritative cho zone và bạn có quyền kiểm thử.
dig @ns1.example.com api.example.com A +norecurse +noall +answer +ttlid
dig @ns1.example.com api.example.com AAAA +norecurse +noall +answer +ttlid
~~~

Nếu authoritative nameservers không đồng nhất sau change, kiểm config replication/version/zone serial, health/geopolicy và timestamp trước khi gọi là vấn đề cache client. Query trực tiếp một NS không nhất thiết tái hiện geo/ECS policy của một resolver khác.

### 16.3. Đọc TTL còn lại trên recursive

~~~text
R1 query at 09:00:
api.example.com. 55 IN A 192.0.2.10

Same R1 15 seconds later:
api.example.com. 40 IN A 192.0.2.10

After refresh:
api.example.com. 60 IN A 192.0.2.20
~~~

Giảm từ 55 xuống 40 phù hợp cache remaining TTL, nhưng không xác định chính xác mọi behavior (prefetch, serve-stale, minimum TTL, anycast resolver instance). Ghi resolver IP/identity và thời điểm cùng DNS result, không đọc TTL ở một công cụ rồi gọi nó là cache của Java.

### 16.4. Tách negative DNS responses

~~~bash
dig @192.0.2.53 new-api.example.com A
dig @192.0.2.53 new-api.example.com AAAA
~~~

Đọc `status: NXDOMAIN`, `NOERROR` answer rỗng/authority SOA, `SERVFAIL`, `REFUSED` và timeout riêng. NXDOMAIN/NODATA có thể cache âm theo negative caching semantics, không dùng TTL của A record chưa tồn tại; SERVFAIL có thể do DNSSEC/authoritative unreachable, không đồng nghĩa tên không tồn tại.

### 16.5. Hạn chế của dig

`dig` có thể truy vấn DNS mà bỏ qua `/etc/hosts` và NSS name-service path. Browser DoH, custom Netty resolver, JVM/app cache hoặc proxy DNS có thể khác. Do đó `dig` trả IP mới **không phủ định** application vẫn dùng IP cũ.



## 17. OS resolver, Windows và container runtime

### 17.1. Linux name-service path

~~~bash
# Đọc lookup gần với một số ứng dụng sử dụng NSS.
getent ahosts api.example.com

# Nếu systemd-resolved có mặt:
resolvectl status
resolvectl query api.example.com

# Đọc resolver của namespace hiện tại.
cat /etc/resolv.conf
cat /etc/nsswitch.conf
~~~

Không mặc định `systemd-resolved`, `nscd` hay `dnsmasq` hiện diện ở mọi distro. `getent` có thể lấy từ `/etc/hosts`, DNS và NSS plugins, khác `dig`. Các lệnh trên **không nhất thiết đọc cache riêng của JVM/browser**. Khi chạy trong container, `/etc/resolv.conf` có thể khác host.

### 17.2. Windows DNS Client

~~~powershell
Resolve-DnsName -Name api.example.com -Type A
Resolve-DnsName -Name api.example.com -Type AAAA
Resolve-DnsName -Name api.example.com -Type A -Server 192.0.2.53

# Đọc cache, không xóa ở bước đầu.
ipconfig /displaydns
Get-DnsClientServerAddress
Get-NetIPConfiguration
~~~

`ipconfig /flushdns` là thay đổi cache, có thể làm traffic chọn endpoint khác; không thực hiện mặc định trên production. Nếu được phép thử trên một canary client, ghi trước/sau, đồng thời xem socket reuse và selected remote IP để tránh kết luận sai “do cache” khi nhiều biến đổi cùng lúc.

### 17.3. Kubernetes Pods và DNS Service

Xác định `dnsPolicy`, search domains, CoreDNS/NodeLocal DNSCache nếu có, actual Pod namespace, resolver và Service type. Nếu gọi external FQDN, queries có thể đi qua CoreDNS forwarders; nếu `service.namespace.svc` trỏ ClusterIP, **ClusterIP có thể không đổi khi EndpointSlices thay PodIPs**. Không gán mọi backend rescheduling thành public DNS record change.

~~~bash
# Chỉ dùng trên namespace/pods có quyền, resource names là placeholders.
kubectl -n LAB_NAMESPACE get pod CLIENT_POD -o wide
kubectl -n LAB_NAMESPACE exec CLIENT_POD -- cat /etc/resolv.conf
kubectl -n LAB_NAMESPACE exec CLIENT_POD -- getent ahosts api.example.com
~~~

Nếu container không có `getent` hoặc Pod không cho exec, dùng instrumentation/điểm đo hợp lệ; debug Pod có resolver/policy identity khác phải được ghi rõ, không coi là cùng client.

### 17.4. Browser, VPN và DNS-over-HTTPS

Browser có thể có cache và DoH khác system resolver, VPN/PAC có split DNS và HTTP proxy. Khi lỗi chỉ ở browser, ghi browser profile, network/VPN state, selected resolver path và actual remote IP từ developer tools/network logs; terminal `dig` không tự đại diện browser.

## 18. Ép endpoint bằng cURL để tách DNS khỏi TCP/TLS/HTTP

### 18.1. `--resolve` giúp giữ hostname

~~~bash
# Dùng IP/hostnames thật của môi trường thử nghiệm được cấp quyền.
curl --retry 0 --connect-timeout 3 --max-time 15 \
  --resolve api.example.com:443:192.0.2.10 \
  -sS -o /dev/null \
  -w 'old remote=%{remote_ip} http=%{http_code} total=%{time_total}s\n' \
  https://api.example.com/health

curl --retry 0 --connect-timeout 3 --max-time 15 \
  --resolve api.example.com:443:192.0.2.20 \
  -sS -o /dev/null \
  -w 'new remote=%{remote_ip} http=%{http_code} total=%{time_total}s\n' \
  https://api.example.com/health
~~~

`--resolve` gắn hostname:port với IP trong cache nội bộ của cURL cho lần gọi, giữ hostname URL để HTTP Host/TLS SNI/certificate verification đúng. Không dùng `-k`/`--insecure` để làm một endpoint TLS sai trông như khỏe. Chọn GET/health read-only có quyền và giới hạn tốc độ.

### 18.2. IP literal là phép thử HTTPS khác

~~~text
Dễ sai:
  curl https://192.0.2.20/health

Giữ Host/SNI đúng:
  curl --resolve api.example.com:443:192.0.2.20 \
    https://api.example.com/health
~~~

Gọi IP literal có thể không match certificate hostname/virtual host, làm bạn tưởng endpoint B lỗi mạng. Với reverse proxy/CDN, Host/SNI có thể quyết định upstream khác.

### 18.3. `--connect-to` và proxy exceptions

Có thể dùng `curl --connect-to api.example.com:443:192.0.2.20:443 https://api.example.com/health` để thay đích connect, giữ URL/Host/SNI theo cURL semantics. Nhưng nếu có `HTTPS_PROXY` hoặc service mesh, client có thể dial proxy trước và proxy mới resolve origin; `--resolve`/`--connect-to` có thể không kiểm đúng chặng bạn nghĩ. Xem verbose và actual socket peer, CONNECT tunnel, proxy config.

### 18.4. New connection khác pooled reuse

Một lần gọi cURL độc lập thường tạo TCP/TLS connection mới; Java HTTP/2/gRPC có thể giữ socket nhiều phút. “10 cURL tới B đều pass” không chứng minh old Java sockets đã drain. So **new vs reused** connection telemetry của app, pool age và backend request distribution.

### 18.5. Chia thời gian DNS/TCP/TLS/HTTP

~~~bash
curl --retry 0 --connect-timeout 3 --max-time 15 \
  -sS -o /dev/null \
  -w 'ip=%{remote_ip} dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s first=%{time_starttransfer}s total=%{time_total}s status=%{http_code}\n' \
  https://api.example.com/health
~~~

Các giá trị thời gian của cURL thường là **mốc tích lũy**, không cộng các mục trực tiếp. `status=000` yêu cầu đọc exit code/stderr để phân biệt DNS/connect/TLS/read/timeout. Khi có proxy, các mốc phản ánh những chặng được cURL thực hiện, không phải toàn upstream proxy→origin.

## 19. Packet capture: DNS query và TCP request không luôn đi kèm

### 19.1. Bắt TCP flow của endpoint thực

~~~bash
# Chỉ trong lab hoặc production khi có approval capture.
sudo tcpdump -ni any 'host 192.0.2.20 and tcp port 443'
~~~

Đọc SYN/SYN-ACK/ACK, FIN/RST, retransmissions, 5-tuple và connection age. Nếu TCP được tạo **trước DNS change** rồi reuse, có thể không thấy DNS query hay SYN mới trong lúc HTTP requests fail. Điều này chứng minh flow vẫn dùng socket cũ ở vantage đó, **không tự chứng minh runtime DNS cache sai**.

### 19.2. Capture DNS cần biết resolver thực

~~~bash
# BPF filter cho DNS truyền thống UDP/TCP 53.
sudo tcpdump -ni any 'port 53'
~~~

Không thấy port 53 **không** chứng minh client không phân giải tên: resolver có thể là local cache/JVM, DNS over TLS port 853, DNS over HTTPS port 443 hoặc proxy resolve thay. DoH/DoT mã hóa DNS payload, PCAP bên ngoài tunnel không cho biết QNAME/answer. Dùng resolver telemetry và application logs khi được phép.

### 19.3. Wireshark display filters

~~~text
dns.qry.name == "api.example.com"
dns.flags.response == 1
dns.resp.ttl
tcp.flags.syn == 1
tcp.flags.reset == 1
tcp.analysis.retransmission
ip.addr == 192.0.2.20 && tcp.port == 443
~~~

Đây là **display filters**, không phải BPF capture filter cho `tcpdump`. Không thấy packets cũng có thể do sai interface, quá ngắn duration, capture drops, tunnel/sidecar, offload hoặc encrypted resolver. Không suy “không có traffic” khi capture coverage chưa được xác nhận.

### 19.4. Packet path và đường về

Client PCAP thấy SYN rời nguồn nhưng không thấy SYN-ACK có thể do forward path **hoặc return path**. Cần capture/log tại destination, LB/NAT/firewall để biết đúng endpoint IP B đang nhận SYN không, có gửi RST/FIN/TLS alert không. Một TLS alert sau TCP pass là bằng chứng nghi SNI/cert/ALPN/backend, không tự là lỗi TTL.

## 20. Log và metrics: xây timeline theo actual endpoint

### 20.1. Bắt buộc ghi “ai chọn ai”

Để điều tra DNS migration/weighted rollout, tạo record sanitized trên mỗi request/connection:

| Field | Ví dụ | Mục đích |
| --- | --- | --- |
| UTC/request ID | 2026-12-08T09:10Z, req-001 | Ghép các hệ log |
| Client instance/Pod | api-worker-7 | Phân nhóm cache/socket |
| Resolver/lookup source | R1 / JVM / proxy | Xác định tầng chọn IP |
| DNS result/TTL | A=192.0.2.20, TTL remaining 40s | Answer tại thời điểm lookup |
| Selected destination IP/family | 192.0.2.20 / IPv4 | Lỗi theo IP |
| TCP peer/port | 192.0.2.20:443 | Remote socket thực |
| Connection age/reuse | age 600s, reused | Phân biệt DNS mới vs socket cũ |
| SNI/Host/ALPN | api.example.com, h2 | Lỗi TLS/virtual host |
| LB selected backend/version | backend-b/v2 | Tỷ lệ request thực |
| Phase/error | connect timeout, TLS alert, HTTP 503 | Tầng lỗi |
| Retry attempt/outcome | attempt 1/2 | Không đếm trùng attempts |
| Source region/AZ/namespace | zone-b, prod | Geo/zone/identity differences |

Không phải thư viện nào cũng cung cấp mọi trường. Không invent “connection age” nếu instrumentation thiếu; ghi `unknown` và giới hạn, có thể bổ sung qua client event hooks/JFR/connection manager logs trong canary.

### 20.2. Không log bí mật/PII

DNS names, remote IP và TLS SNI có thể là thông tin nội bộ; request headers/Cookie/Authorization, raw URLs với token và DNS logs theo user có thể chứa dữ liệu cá nhân. Không đặt raw request ID, source port, email hay user ID thành high-cardinality metric labels. Dùng sanitized trace IDs trong logs, hashed identifiers khi cần và retention/access policies.

### 20.3. Đo theo từng bucket nhỏ nhưng có số mẫu

- Failure rate **per remote IP**, per backend version, per resolver, region/AZ và address family.
- Queries per resolver, positive/negative result rate, SERVFAIL/NXDOMAIN, TTL remaining nếu có.
- New TCP connections/reused connections, socket age, connection resets và errors theo TCP/TLS/HTTP phase.
- LB health transitions, target deregistration/drain state, retries, selected backend.
- User-facing error rate khác **attempt-level** error rate khi retry.
- Cùng UTC bucket với change events và route/firewall/endpoint deploy.

Nếu một endpoint B nhận 0 request trong window, “B error rate 0%” là **không có mẫu**, không phải bằng chứng B khỏe. Nếu cache DNS có refresh từng phút, đo với buckets quá lớn có thể che đổi endpoint; quá nhỏ thì noise. Chọn cả 1 phút và 5–15 phút kèm counts khi cần.

### 20.4. Không trộn timestamps event và ingestion

Cloud DNS/LB/flow logs có thể đến storage sau vài phút. Một record ingested lúc 09:20 có thể mô tả request 09:05. Ghép **event UTC** và config change audit, ghi clock skew, không suy “lỗi xảy ra sau rollback” từ thời điểm log xuất hiện.

### 20.5. Kết luận mẫu: IP B là yếu tố giải thích mạnh

~~~text
Window 09:00–09:15 UTC, same client service + HTTP GET /health:
  Remote 192.0.2.10: 18,000 requests; 36 errors (0.2%)
  Remote 192.0.2.20:  2,000 requests; 1,600 errors (80%)

DNS weighted policy switched at 08:58.
Request ID correlation: errors observed on B, not A.
Selected-IP measured at client; B receives failing requests.
~~~

Bằng chứng mạnh rằng failures **tập trung ở endpoint B**, nhưng root cause cụ thể ở B còn cần backend logs/TLS/route/firewall analysis. Không chỉ sửa TTL nếu B bản thân lỗi; TTL/weight quyết định tỷ lệ exposure, không nhất thiết là nguyên nhân endpoint hỏng.



## 21. Thiết kế phép đối chứng: chỉ thay một biến mỗi lượt

### 21.1. Ma trận cần chạy

Giả sử sự cố sau khi DNS chuyển từ A sang B. Thiết kế 2×2 theo nguồn và destination, giữ cùng URL/Host/SNI/protocol/port:

| Source | Đích ép bằng `--resolve` | Câu hỏi |
| --- | --- | --- |
| Client X, resolver R1 | Old IP A | Old endpoint còn khỏe không? |
| Client X, resolver R1 | New IP B | New endpoint có lỗi độc lập DNS cache không? |
| Client Y, resolver R2 | Old IP A | Có source/route/geo policy khác không? |
| Client Y, resolver R2 | New IP B | B lỗi với mọi sources hay chỉ một nhóm? |

Sau đó thử **không ép IP** từ đúng các clients và ghi DNS answer thực, selected remote IP. Nếu ép IP B fail từ cả X/Y nhưng IP A pass, lỗi bám theo B; nếu B chỉ fail từ Y, kiểm Y route/firewall/NAT/IPv6/PoP trước khi quy lỗi backend toàn cục.

### 21.2. Giữ nguyên protocol/Host và workload

Một HTTPS GET với Host/SNI chuẩn **không tương đương** TCP connect tới IP literal hoặc ping. Một query tới `/health` chưa giống `/api/orders` khi auth/dependency/large payload khác. Test cần read-only endpoint đại diện và timeout gần client; không thử POST sản xuất có side effects chỉ để tái hiện.

### 21.3. Mức lặp đủ quan sát nhưng an toàn

Khi lỗi intermittent 1% với source IP B, thử 3 request chưa đủ kết luận B khỏe. Tuy vậy không gửi 10.000 RPS vào production để “có thống kê”. Dùng log hiện có với request counts theo endpoint; nếu cần active probe, lập giới hạn attempts/rate/concurrency và stop criteria. Tính confidence interval/bounds phù hợp mẫu thay vì phán từ vài successes.

### 21.4. Cần đo cả cache và socket

Hai lần thử:
1. **New connection:** mỗi attempt tạo TCP mới, DNS từ resolver đã định hoặc ép IP. Ghi connect/TLS/status.
2. **Pooled connection:** dùng client đúng loại mà app sử dụng, giữ sockets giữa requests qua các khoảng idle khác nhau; đo actual remote IP, reuse, connection age và request outcome.

Nếu new connections tới B đều khỏe nhưng pooled old connections tới A fail, root cause có thể là endpoint A đã bị cắt/drain sai; chỉ “tăng DNS lookup” không đảm bảo chữa.

### 21.5. Thay đổi từng yếu tố

Các yếu tố cần giữ cố định hoặc phân tầng: source client/zone, resolver, DNS type (A/AAAA), target IP, Host/SNI, protocol h1/h2/gRPC, method/path/payload, timeout, connection reuse, auth identity và backend version. Nếu đổi cùng lúc DNS resolver, client process, source zone và endpoint IP, không thể kết luận thay đổi nào giải thích lỗi.

## 22. Lab an toàn: DNS TTL thấp, hai HTTP endpoints và connection reuse

### 22.1. Điều kiện

Sử dụng **zone thử nghiệm** do học viên sở hữu, resolver lab có quan sát được cache, hai HTTP/TLS endpoints A/B được phép, và HTTP client có connection logs. Không sửa public production DNS, không route users thật và không chạy load test nặng. Mọi commands bên dưới là hướng dẫn vận hành; phải thay hostname/IP placeholders và chứng thực TLS hợp lệ của lab.

~~~text
lab-api.example.com
  A = 192.0.2.10 (endpoint A, HTTP /health => body version=A)
  B = 192.0.2.20 (endpoint B, HTTP /health => body version=B)
  test TTL = 30s (configuration choice in lab)

Resolvers:
  R1 and R2, có cache counters/TTL logs
Client:
  C1 (fresh cURL), C2 (persistent HTTP client)
~~~

Các địa chỉ tài liệu **không phải endpoint để phát traffic thật**. Trong lab thực, nên dùng internal test range được tổ chức cấp, hoặc local network được cô lập.

### 22.2. Giai đoạn 1 — Baseline

- Cấu hình chỉ A, đo authoritative TTL và TTL remaining từ R1/R2.
- Từ C1 dùng cURL tới hostname, ghi remote IP, TLS, HTTP 200/body version A.
- Từ C2 tạo HTTP keep-alive/gRPC channel tới A, ghi socket remote IP, session age và requests handled.
- Xác minh A health check thật, đồng hồ UTC và endpoint logs đầy đủ.

### 22.3. Giai đoạn 2 — Đổi A sang B

- Thay RRset A→B theo change process trong lab, ghi exact change timestamp.
- Mỗi 10–30 giây, đo authoritative, R1/R2 cache TTL, C1 new connection peer và C2 existing connection peer.
- **Không flush cache** trong giai đoạn này; mục tiêu là quan sát convergence tự nhiên.
- So HTTP body version, request ID và backend received count.

Một kết quả kỳ vọng **có thể xảy ra nhưng không bắt buộc**:

~~~text
09:00 Authoritative A=192.0.2.20, TTL=30
09:00 R1 cache still A=192.0.2.10, remaining 18s
09:01 R1 refresh to B
09:01 C1 new TCP connects B, HTTP body version=B
09:01 C2 pooled socket still connects A, HTTP body version=A
09:02 C2 old socket drains, new TCP connects B, HTTP body version=B
~~~

Điểm học: TTL và connection lifetime là hai đồng hồ khác nhau. Nếu C2 đã có connection maxAge nhỏ thì chuyển sớm hơn; nếu A đóng chủ động, có thể thấy RST/EOF và retry behavior thay vì graceful migration.

### 22.4. Giai đoạn 3 — Weighted 90/10 và endpoint lỗi

Ở **lab**, thiết lập weighted policy theo DNS provider nếu hỗ trợ, hoặc LB weighted targets theo cách có thể quan sát rõ; không đánh đồng hai cơ chế. Làm endpoint B cố ý trả HTTP 503 cho path lab `/test-readonly`, không tạo ảnh hưởng ra ngoài.

Ghi mỗi request: authoritative/recursive answer khi có lookup, client selected IP, connection reused/new, backend version, response status. Tính actual **request share** A/B và failure rate by endpoint. Đối chiếu với configured weight, nêu lý do sai lệch: caching resolver, connection reuse, LB affinity, sample size.

### 22.5. Giai đoạn 4 — Rollback và drain

Trả DNS weights về A-only hoặc rút backend B tại LB **đúng tầng đang phân phối**. Tiếp tục quan sát requests tới B cho đến khi caches/sockets hết hoặc đạt drain window. Nếu B vẫn nhận traffic, xác định từ old DNS answer hay old connection. Không kill B khi còn in-flight requests nếu lab yêu cầu graceful behavior.

### 22.6. Tiêu chí lab PASS

Người học phải trình bày được:
- Timeline authoritative vs recursive TTL, với **thời gian còn lại**.
- DNS answer của OS/runtime không mặc định là peer IP của pooled socket.
- Tỷ lệ DNS answers, new TCP connections và HTTP requests là **ba phân phối khác nhau**.
- Lỗi HTTP 503 của B không được “sửa” bằng tăng TTL nếu B đang lỗi nghiệp vụ.
- Rollback chỉ được xem hoàn tất khi actual request path/biz SLO đạt theo tiêu chí, không chỉ khi authoritative RRset là A-only.
- Có ghi test limitations, no unauthorized flush/restart, no load overrun và no sensitive capture.

## 23. Quy trình điều tra 12 bước có bằng chứng

1. **Chốt symptom và cửa sổ UTC:** lỗi DNS, connect timeout, TLS alert, HTTP 502/503 hay gRPC error; phần trăm, regions/clients, deploy/change time và tần suất gián đoạn.
2. **Chốt FQDN và đường client thật:** app process/Pod, resolver, proxy/mesh, URL/method/path, Host/SNI, protocol h1/h2/gRPC, selected IPv4/IPv6.
3. **Lấy authoritative DNS RRset:** A/AAAA/CNAME, TTL, health/routing/weighted policy và config revision trên các authoritative NS có liên quan.
4. **Lấy recursive/OS/runtime answers:** hỏi đúng resolvers R1/R2 và app lookup behavior, TTL remaining/negative cache/serve-stale; không dùng public dig của admin thay client.
5. **Lấy remote socket IP và age:** new vs reused, connection pool, client route, TCP peer, gRPC subchannel, proxy legs; đây là bước bắt buộc để biết endpoint thực.
6. **Đọc backend distribution:** LB/upstream logs, selected target/version, health readiness/drain, session affinity, retries và request IDs; tách DNS selection khỏi LB selection.
7. **Đo failures theo endpoint:** error rates với mẫu số requests, client/resolver/region/IP family/time bucket; phân biệt 10% users fail 100% với mọi users fail 10%.
8. **Tách lớp lỗi:** DNS rcode/latency, TCP SYN/SYN-ACK/RST, TLS SNI/cert/ALPN, HTTP status/body, backend app/dependency; không gọi mọi 503 là DNS timeout.
9. **Thử đối chứng hẹp:** fixed IP old/new với same Host/SNI, new vs pooled sockets, A vs AAAA, R1 vs R2, same source/zone; giữ concurrency/rate thấp.
10. **Ghép timeline:** authoritative change, resolver cache expiry, JVM cache, LB target health, endpoint deregistration, socket drain, flow logs/event time.
11. **Chọn thay đổi nhỏ nhất có owner:** sửa endpoint B/health, rút bad target, rollback weight, bảo vệ old endpoint, điều chỉnh TTL/cache/lifetime nếu có bằng chứng; canary/stop/rollback.
12. **Nghiệm thu:** DNS/connection/backend distribution hội tụ theo yêu cầu, business success, p95/error rate, positive/negative controls, không tăng query storm/retry và không mất in-flight sessions.

### 23.1. Flow quyết định

~~~mermaid
flowchart TD
  A["Có biết selected remote IP?"] -->|Chưa| B["Application/PCAP/proxy logs"]
  A -->|Rồi| C{"Lỗi tập trung theo IP?"}
  C -->|Có| D["Probe old/new IP cùng Host/SNI"]
  D --> E["TCP/TLS/HTTP/backend health theo IP"]
  C -->|Không| F["So resolver/client/region/time/protocol"]
  B --> G["So authoritative, recursive, OS/JVM caches"]
  E --> H{"App vẫn dùng old IP?"}
  H -->|Có| I["TTL/connection reuse/draining evidence"]
  H -->|Không| J["Backend/route/TLS và request layer"]
  F --> J
  G --> I
  I --> K["Fix hẹp, canary + post-change"]
  J --> K
~~~

Sơ đồ không phải trình tự sửa tự động. Chỉ khi có matched evidence mới nâng một giả thuyết thành root cause. Một app vẫn dùng old IP có thể là **đúng thiết kế connection reuse**, còn endpoint cũ bị shutdown quá sớm mới là lỗi trực tiếp.

## 24. Ma trận triệu chứng và phép kiểm phân biệt

| Triệu chứng | Giả thuyết ưu tiên | Bằng chứng phân biệt |
| --- | --- | --- |
| Vài phút sau đổi A, một nhóm vẫn gọi old IP | Recursive/JVM cache hoặc pooled sockets | Remaining TTL, app lookup, remote socket IP/age |
| `dig` trả B nhưng app gọi A | Runtime cache, socket reuse, proxy resolve | JVM DNS config, connection pool, proxy upstream logs |
| 10% requests 503 sau canary 90/10 | B lỗi nghiệp vụ hoặc LB health sai | Request share và errors by backend, health/logs |
| DNS requests 90/10 nhưng HTTP traffic 70/30 | Resolver aggregation, keepalive, affinity | New TCP rate, client/resolver grouping, backend request count |
| Old IP không còn DNS nhưng vẫn nhận requests | Pooled connections, stale cache, late clients | Socket age, cache TTL, access logs, drain state |
| Cùng hostname, R1 và R2 trả khác | Cached answer, geo/ECS policy, split-horizon | Query each resolver, TTL remaining, source network |
| Chỉ dual-stack users chậm | AAAA/IPv6 route/TLS path | `curl -4/-6`, selected peer, SYN/TLS |
| Tên mới thêm nhưng NXDOMAIN kéo dài | Negative cache | SOA/negative TTL, rcode, recursive cache |
| DNS SERVFAIL xen kẽ | Resolver/upstream DNSSEC/authoritative reachability | Rcode by resolver, TCP/UDP 53, DNSSEC errors |
| Browser lỗi, command line pass | DoH/proxy/browser cache/H3 | Browser DNS/network logs, actual socket/IP/protocol |
| Lỗi đầu tiên sau idle, retry pass | Stale TCP connection/LB/NAT timeout | FIN/RST, socket age, new vs reused |
| gRPC requests vẫn tới old endpoint sau rollback | HTTP/2 channel/subchannel pinning | gRPC LB policy/connection IDs, backend logs |
| Endpoint B TCP pass nhưng TLS fail | SNI/cert/ALPN/virtual host | `curl --resolve` with TLS verification, cert logs |
| Endpoint B HTTP 503, A 200 | Backend readiness/dependency | Correct Host/path, request IDs, target health |
| Lỗi chỉ một zone/PoP | Geo DNS, region path, different endpoint/ACL | Resolver/source/PoP mapping, route/flow logs |
| Same VIP, backend changes | LB/Service discovery, not public DNS | Target selection, EndpointSlice/health logs |
| New TCP B pass, pooled A fails | Old target/drain mismatch | Socket age, A readiness/FIN/RST |
| Traffic shifting takes longer than TTL | Existing sockets/cache override | Connection/request distribution timeline |
| Flapping distribution | Health thresholds or endpoint flap | Health transitions, RRset changes and request logs |
| Errors rise under load, not after TTL | Capacity/connection saturation | Pool/NAT/LB metrics, retries, backend CPU |

Bảng định hướng kiểm tra, không quy kết lỗi chỉ từ pattern. Một hiện tượng có thể do nhiều nguyên nhân đồng thời (ví dụ resolver chọn B và B có firewall IPv6 sai).



## 25. Tình huống A — Giảm TTL ngay lúc đổi IP không làm cache cũ biến mất

**Bối cảnh giả định:** hệ thống `api.example.com` ban đầu trỏ IP A `192.0.2.10` với TTL 3600 giây. Lúc 09:00, nhóm vận hành đồng thời thay A bằng B `192.0.2.20` và đặt TTL 60 giây. Mười phút sau, 15% users vẫn kết nối A; A đang được chuẩn bị shutdown nên xảy ra connection refused.

**Evidence mô phỏng:**

~~~text
08:55 UTC  Recursive R1 cache A=192.0.2.10, TTL remaining ~3300s
09:00 UTC  Authoritative changes A=192.0.2.20 TTL60
09:01 UTC  Direct authoritative query returns B TTL60
09:05 UTC  Recursive R1 still returns A with remaining TTL >3000s
09:05 UTC  Recursive R2 (cache miss) returns B TTL60
09:10 UTC  Client behind R1 new TCP -> A; TCP refused/timeout
09:10 UTC  Client behind R2 new TCP -> B; HTTP 200
~~~

**Phân tích:** DNS provider authoritative đã đổi đúng; resolver R1 có quyền giữ cached old RRset tới khi TTL cũ hết (theo chính sách). **Giảm TTL ở cùng thời điểm đổi A không retroactively giảm TTL record đã cache.** Các clients có sẵn socket A còn có thể tiếp tục dùng A lâu hơn TTL cache, nếu socket tồn tại.

**Điểm kiểm:** hỏi **đúng R1/R2** với TTL remaining, kiểm authoritative NS answers và timestamp, đo client selected IP/socket age; xác nhận A thực còn listen và timeline shutdown. Không gọi “lỗi Internet propagation không biết bao giờ xong” khi đã có cache TTL evidence cụ thể.

**Khắc phục:** với planned migration, giảm TTL từ trước đủ lâu rồi chuyển, giữ A hoạt động trong thời gian cache/connection drain hợp lý. Trong emergency nếu A nguy hiểm, dùng LB/routing cấp endpoint phù hợp để bảo vệ traffic, có owner/canary; không đồng loạt flush caches không kiểm soát.

**Hậu kiểm:** tỉ lệ new connections tới A giảm sau cache expiry, requests tới A giảm sau drain, TCP/TLS/HTTP B pass, không có DNS SERVFAIL/NXDOMAIN storm và old endpoint shutdown không làm rơi giao dịch.

## 26. Tình huống B — Java JVM và HTTP/2 channel tiếp tục dùng old IP

**Bối cảnh giả định:** một dịch vụ Java dài hạn gọi `catalog.example.com`. Authoritative A đổi từ `192.0.2.10` sang `192.0.2.20`, recursive resolver đã trả B sau 60 giây. CLI `dig` trên host cho B nhưng application logs từ một Pod vẫn gọi A suốt 30 phút.

~~~text
DNS tests from host at 10:05:
  authoritative -> B, TTL60
  recursive R1  -> B, TTL remaining 38

Application pod:
  JVM/custom client cached resolution at startup -> A
  gRPC/HTTP2 transport peer -> A:443
  Connection age -> 1,800s
  Requests keep arriving at A and some fail

Restart one canary client:
  new channel -> B, requests pass
~~~

**Phân tích:** có ít nhất hai khả năng cần tách: runtime/custom resolver cache vẫn giữ A, hoặc client đã biết B nhưng **HTTP/2 connection/channel tới A vẫn tồn tại**. `dig` trên host không phân biệt được. Restart canary reset **cả caches lẫn sockets**, nên “restart chữa” không chỉ đúng nguyên nhân.

**Kiểm chứng:** JVM/client resolver config và cache behavior theo version, app-level DNS lookup logs, connection peer/age, gRPC resolver policy/subchannel states, actual selected remote IP và pool/channel lifecycle; lấy sample từ chính Pod thay vì host.

**Sửa:** cấu hình resolver refresh/TTL đúng runtime nếu stale lookup; nếu old connection pinning là vấn đề, thiết kế connection lifetime/drain/channel reconnection an toàn, cho phép streams đang chạy kết thúc, GOAWAY/retry đúng idempotency. Tránh restart toàn fleet không có evidence.

**Hậu kiểm:** newly created channels chọn B theo policy, request share tới A giảm theo drain window, không bị GOAWAY-induced retry storm hoặc mất streams; latency và error rate đúng nghiệp vụ.

## 27. Tình huống C — Weighted DNS 90/10 tạo lỗi 10% do canary backend B

**Bối cảnh giả định:** đội triển khai áp weighted DNS để chuyển một phần traffic từ A sang phiên bản B. B có health check TCP pass nhưng route `/checkout` trả HTTP 503 do dependency config thiếu; chỉ một số resolvers/clients chọn B.

**Log giả định trên 10 phút:**

~~~text
Configured authoritative routing policy:
  A weight=90, B weight=10

Actual request logs:
  A -> 36,000 requests, 72 failed (0.2%)
  B -> 4,000 requests, 3,200 failed (80%)
  Total 40,000 requests, 3,272 failed (8.18%)

Independent direct-IP HTTPS tests with correct Host/SNI:
  A /checkout -> 200
  B /checkout -> 503
  B /health TCP connect -> success

Backend B logs:
  missing checkout dependency, request IDs match failures
~~~

**Phân tích:** sự cố bám theo **B business path**, không phải DNS lookup thất bại. Weighted policy làm một phần clients exposure tới B. Actual request share 10% ở ví dụ tình cờ gần weight; trong thực tế cache/resolver/keep-alive có thể khiến request share khác hoàn toàn query weight.

**Đối chứng:** so old/new IP từ cùng client/source, cùng Host/SNI/auth/path, backend logs, DNS answer/TTL, request ID. Kiểm health check có đo đúng business readiness; TCP health pass không đủ.

**Khắc phục:** dừng/rút B khỏi routing/target group theo đúng distribution layer và sửa dependency/health readiness trước khi rollout lại. Nếu DNS rollback, cần tính clients còn cache B hoặc open sockets; không xóa B lập tức khi còn requests inflight nếu có thể graceful drain.

**Hậu kiểm:** B không nhận new transactions ngoài canary đã phê duyệt, user-facing error rate trở về baseline, request share/version metrics tương ứng chính sách, retry/timeout/latency không regression.

## 28. Tình huống D — NXDOMAIN negative cache sau khi tạo tên mới

**Bối cảnh giả định:** microservice mới triển khai trước khi DNS record được tạo. 09:00 app gọi `new-api.example.com`, authoritative trả NXDOMAIN. 09:02 nhóm DNS tạo A record, nhưng một số clients tiếp tục log `UnknownHostException` tới 09:07.

~~~text
09:00 R1 queries new-api.example.com A -> NXDOMAIN
09:00 R1 caches negative result under SOA/negative TTL policy
09:02 Authoritative now has A=192.0.2.20, TTL60
09:03 Direct authoritative query -> A, correct
09:03 R1 recursive query -> NXDOMAIN from negative cache
09:03 JVM process -> UnknownHostException (could cache negative separately)
09:07 R1 negative cache expires, resolves A; JVM may need own refresh
~~~

**Phân tích:** phải phân biệt **recursive negative cache** với **JVM negative cache**; cả hai có thể giữ lookup failure theo chính sách riêng. Tạo positive A record không làm mọi negative caches lập tức hết hiệu lực. Không gọi `UnknownHostException` là TCP timeout: ứng dụng có thể chưa hề gửi SYN.

**Đối chứng:** DNS response code/SOA negative TTL from authoritative/recursive, DNS server identity, local Java cache policy và attempt timestamps; kiểm `NXDOMAIN` vs `SERVFAIL` và A/AAAA riêng. Nếu các resolvers vẫn SERVFAIL do DNSSEC, đó là giả thuyết khác.

**Sửa:** planned rollout tạo/kiểm DNS trước khi clients truy vấn, test đủ resolver views và negative caching timing. Với incident, dùng canary refresh/wait theo measured TTL hoặc controlled resolver fix, không flush toàn fleet khi chưa duyệt.

**Hậu kiểm:** authoritative và intended resolvers trả A/AAAA đúng, Java application successful DNS lookup, TCP/TLS/HTTP endpoint pass, không còn error rate concentrated ở một DNS client group.



## 29. Tình huống E — CNAME TTL cũ giữ alias dù target A đã cập nhật

**Bối cảnh giả định:** domain public `api.example.com` trỏ CNAME `edge-old.example.net` TTL 900 giây. Đội DNS muốn chuyển sang `edge-new.example.net`, nhưng chỉ giảm TTL của A records và thay CNAME lúc 14:00. Một nhóm users vẫn đến edge-old.

~~~text
13:58 Resolver R1:
  api.example.com CNAME edge-old.example.net TTL remaining 850s
  edge-old.example.net A 192.0.2.10 TTL remaining 40s

14:00 Authoritative:
  api.example.com CNAME edge-new.example.net TTL60
  edge-new.example.net A 192.0.2.20 TTL60

14:02 Resolver R1:
  CNAME still edge-old.example.net (cache)
  A for edge-old refreshed -> 192.0.2.10

14:02 Resolver R2:
  CNAME edge-new.example.net
  A for edge-new -> 192.0.2.20
~~~

**Phân tích:** thay/giảm TTL A của edge-new không rút **cached CNAME** cũ ở R1. Hai mắt xích có TTL riêng. Recursive resolver vẫn có thể refresh A của `edge-old` khi CNAME tới edge-old chưa hết; kết quả khác nhau ở các resolvers là phù hợp với cache timeline.

**Kiểm chứng:** `dig CNAME` và `dig A/AAAA` từ từng resolver, authoritative NS record chain, TTL remaining từng RRset, client actual remote IP và TLS SNI/Host. Với provider alias/flattening, client có thể không thấy CNAME; kiểm control-plane policy và effective answers, không tự kết luận chuỗi không tồn tại.

**Sửa:** planned migration giảm **TTL của mắt xích sẽ đổi**, đủ sớm; giữ endpoint cũ hoạt động trong cache+connection drain window. Nếu khẩn cấp, kiểm cách rút traffic ở layer LB/target phù hợp, không chỉnh DNS A không liên quan.

**Hậu kiểm:** resolver answers theo CNAME chain mới, new connections tới edge-new, HTTPS certificate/trust đúng và old edge chỉ còn lượng drain chấp nhận được.

## 30. Tình huống F — AAAA trỏ endpoint có IPv6 path hỏng, IPv4 vẫn khỏe

**Bối cảnh giả định:** nhóm rollout thêm record AAAA cho `api.example.com` song song A. IPv4 backend có HTTP 200. IPv6 endpoint cùng dịch vụ có route/ACL thiếu ở một Availability Zone. Từ lúc thêm AAAA, một phần clients dual-stack gặp kết nối timeout; IPv4-only clients vẫn bình thường.

~~~text
DNS:
  A    192.0.2.20
  AAAA 2001:db8::20

Client C1 (IPv4):
  selected remote=192.0.2.20:443 -> TCP/TLS/HTTP 200

Client C2 (dual stack):
  selected remote=2001:db8::20:443
  TCP SYN sent; no SYN-ACK in failing zone
  fallback to IPv4 may be delayed or absent in given client

Analyzer:
  IPv4 route healthy
  IPv6 route/ACL missing or return path invalid
~~~

**Phân tích:** DNS trả AAAA có thể hoàn toàn hợp lệ theo intended dual-stack policy, nhưng **IPv6 data path chưa hoạt động**. Nếu application client không fallback như mong đợi, lỗi gián đoạn theo client family. Một `dig A` thành công không chứng minh AAAA path; ngược lại, IPv4 route `0.0.0.0/0` không tạo IPv6 `::/0`.

**Kiểm chứng:** `curl -4`/`curl -6` từ đúng source, remote IP, TCP SYN/SYN-ACK IPv6, cloud route/ACL/security IPv6, listener bind `::`, TLS SNI/certificate và ICMPv6/PMTUD. Nếu chỉ payload lớn fail, điều tra Packet Too Big, không chỉ TCP handshake.

**Sửa:** làm đúng IPv6 routing/firewall/listener/PMTUD hoặc rollback AAAA có kiểm soát theo security/service owner nếu IPv6 chưa sẵn sàng; không tắt IPv6 toàn tổ chức. **Hậu kiểm:** business HTTPS trên cả IPv4/IPv6 đạt SLO, cache TTL/connection distribution phù hợp và không tăng timeouts.

## 31. Tình huống G — DNS rollback nhưng gRPC/HTTP2 channels còn tới endpoint B

**Bối cảnh giả định:** rollout endpoint B gây gRPC `UNAVAILABLE` cho một số RPC. 10:00 team đổi weighted DNS về A-only. 10:10 authoritative và recursive DNS đều trả A, nhưng backend B vẫn nhận RPCs từ vài client services.

~~~text
09:45 Weighted DNS A=90%, B=10%
09:50 Client grpc-7 resolves B and opens HTTP/2 channel to B
09:55 B begins returning UNAVAILABLE on /OrderService/Create
10:00 DNS rollback A-only
10:02 New resolver lookups return A
10:10 Client grpc-7 still has established HTTP/2 transport to B
10:10 RPC attempts continue on B until channel rebalances/drains
10:12 Client channel transitions / new connection to A -> success
~~~

**Phân tích:** DNS rollback không thay đổi remote peer của **established TCP/HTTP2 connection**. Một gRPC client có thể không re-resolve ngay hoặc có subchannel pick-first/connection policy giữ endpoint B; cần biết version/policy, không mặc định mọi gRPC client giống nhau.

**Kiểm chứng:** gRPC client channel/load-balancing policy, name resolver events, selected subchannel/server peer, connection age, B backend request IDs, HTTP/2 GOAWAY/draining, keepalive và retry behavior. Nếu `UNAVAILABLE` do server version B không hỗ trợ RPC method, DNS chỉ điều khiển exposure, không phải root cause.

**Sửa:** rollback/rút B ở đúng layer, graceful drain/GOAWAY và client reconnect/re-resolve an toàn theo architecture. Với side-effectful RPC, đòi idempotency/reconciliation; không retry vô hạn. Nếu cần khẩn cấp, làm canary channel recycle có approval thay vì restart toàn bộ clients.

**Hậu kiểm:** B không còn nhận RPC ngoài drain allowance, A trả đúng gRPC status/payload, no duplicate writes, client/server p95 và error rate về SLO.

## 32. Tình huống H — Geo DNS/ECS, resolver aggregation và chỉ một vùng bị lỗi

**Bối cảnh giả định:** CDN/API dùng DNS geo policy trả edge gần client. Users ở một chi nhánh qua corporate resolver R2 bị intermittent errors; users ở nơi khác qua R1 khỏe. Dashboard authoritative nhìn thấy nhiều queries từ R2 và nghĩ toàn bộ vùng đang chọn B ổn định, nhưng traffic thực có proxy/anycast/PoP changes.

~~~text
Resolver R1 (region X):
  api.example.com -> 192.0.2.10 (edge X)
  HTTP errors: 0.1%

Resolver R2 (corporate network, many clients):
  api.example.com -> 192.0.2.20 (edge Y)
  HTTP errors: 35%

App/edge request logs:
  selected remote IP 192.0.2.20
  client route via corporate proxy in region Y
  some requests hit edge Y backend pool with unhealthy target

Authoritative health:
  edge Y DNS policy healthy (network-level probe only)
~~~

**Phân tích:** resolver location/EDNS Client Subnet và routing policy có thể làm DNS trả edge khác theo query source; **không chắc chính client đang ở region mà authoritative suy ra**. Một corporate resolver phục vụ rất nhiều clients có cache, nên số authoritative queries không phản ánh số HTTP requests từ region tương ứng. Cũng có thể errors do proxy/edge backend health, không phải bản thân geo DNS sai.

**Đối chứng:** cùng URL/Host/SNI từ clients hai vùng, actual resolver, ECS nếu có, answers, remote socket IP, proxy CONNECT logs, edge/PoP selected server và backend health; kiểm B bằng `--resolve` từ cùng client và so trực tiếp TCP/TLS/HTTP. Không lấy kết quả `dig @publicresolver` làm chuẩn cho corporate proxy path.

**Sửa:** sửa edge Y backend/health/route hoặc DNS routing policy theo evidence; chỉ đổi geo weights khi đã xác minh path/PoP và rollback. Không mở rộng network access hoặc tắt toàn CDN geo features theo phỏng đoán. **Hậu kiểm:** lỗi tại vùng Y giảm trong cùng workload, backend version healthy, actual request share phù hợp và vùng X không regression.



## 33. Ba mươi bài tập tự kiểm tra có đáp án

### Bài 1 — TTL của recursive so với authoritative

Authoritative trả A TTL=300, recursive R1 trả cùng IP nhưng TTL=45. R1 có đang sai không?

**Đáp án:** Chưa. Recursive có thể đã cache record và trả **remaining TTL** 45 giây. Kiểm cùng resolver/time, TTL policies và cache state trước khi gọi sai. Một số resolvers có prefetch/serve-stale nên không suy chắc từ một giá trị.

### Bài 2 — Thay TTL và IP cùng lúc

Lúc 09:00 bạn đổi A từ old sang new và TTL 3600→60. Resolver R1 đã cache old tại 08:59 với TTL gần 3600. Đến 09:10 R1 còn có thể trả old không?

**Đáp án:** Có. Thay TTL trên authoritative không thay giá trị TTL của RRset **đã lưu trong cache**. Với planned change phải giảm TTL trước đủ lâu; giữ old endpoint trong cache/drain window.

### Bài 3 — TTL 60s và TCP connection 30 phút

Java client có HTTP/2 channel tới old IP từ 09:00, authoritative đổi sang new lúc 09:05 TTL60. 09:15 RPC vẫn đến old IP. Có mâu thuẫn không?

**Đáp án:** Không. DNS TTL chi phối cache answer, không buộc TCP socket đã established chuyển remote endpoint. Kiểm gRPC channel/subchannel/connection lifetime và resolver updates.

### Bài 4 — DNS answer khác selected peer

`dig` tại 10:00 trả `192.0.2.20`, app log vẫn có remote `192.0.2.10`. Nêu ba nguyên nhân khả dĩ.

**Đáp án:** Runtime/JVM cache khác resolver dig; HTTP pool/gRPC socket cũ vẫn reuse; proxy/mesh tự resolve/chọn origin ở nơi khác. Có thể `dig` hỏi resolver khác hoặc app dùng IP cấu hình tĩnh.

### Bài 5 — CNAME và A TTL

`api.example.com CNAME edge-old` TTL 900, `edge-old A` TTL 30. Bạn đổi CNAME sang `edge-new`, chỉ giảm A TTL. Sau 2 phút R1 vẫn đi edge-old. Vì sao?

**Đáp án:** CNAME RRset có TTL riêng và R1 đã cache mapping cũ. A TTL thấp không làm cached CNAME hết hạn sớm.

### Bài 6 — Negative caching NXDOMAIN

Application hỏi một tên chưa tạo và nhận NXDOMAIN; 1 phút sau record A được tạo nhưng cùng client vẫn `UnknownHostException`. Nên kiểm gì?

**Đáp án:** Recursive negative cache theo SOA/negative TTL và local/JVM negative cache; đọc rcode, authority SOA, resolver identity và runtime settings. Không gọi UnknownHostException là TCP timeout.

### Bài 7 — NXDOMAIN so với SERVFAIL

`dig` trả `SERVFAIL` thay vì `NXDOMAIN`. Có thể kết luận tên không tồn tại và chờ negative TTL không?

**Đáp án:** Không. SERVFAIL thường là failure khi resolver/server xử lý, có thể do DNSSEC, upstream reachability, recursion; cần kiểm resolver/auth path. NXDOMAIN thể hiện không tồn tại theo DNS response semantics.

### Bài 8 — A và AAAA khác paths

IPv4 `curl -4` HTTP 200, IPv6 `curl -6` timeout, DNS trả cả A và AAAA. Kết luận ưu tiên?

**Đáp án:** IPv6 route/security/listener/PMTUD/return path hoặc server family behavior. Không coi A thành công là proof cho AAAA; xác nhận selected IPv6 socket peer trước.

### Bài 9 — Health check TCP pass

Backend B trả TCP/443 accept nhưng GET `/checkout` HTTP 503. Weighted DNS 90/10 dẫn đến lỗi tổng khoảng 10%. DNS có phải nguyên nhân duy nhất?

**Đáp án:** Không. DNS policy đưa một phần traffic đến B, nhưng **B business endpoint** mới là nơi tạo HTTP failure. Kiểm health check mismatch, dependency/route và selected backend logs.

### Bài 10 — Tính tổng failure rate

A nhận 90% requests và lỗi 0,1%, B nhận 10% và lỗi 50%. Ước tính tổng failure rate?

**Đáp án:** \(0{,}9 \times 0{,}001 + 0{,}1 \times 0{,}5 = 0{,}0509\), tức **5,09%**, nếu các tỷ lệ share và error được đo cùng cửa sổ. Đây là actual request share, không nhất thiết là configured DNS weights.

### Bài 11 — DNS weights 90/10, actual requests 70/30

Có thể khẳng định DNS provider triển khai sai policy từ một cửa sổ 100 requests không?

**Đáp án:** Không. Weighted DNS có thể quyết định answer/query-level; recursive cache aggregation, connection reuse, session affinity và sample size gây lệch. Đo authoritative answer share, resolver/client IP selection và actual backend request share riêng.

### Bài 12 — 10% users lỗi 100% hay mọi users lỗi 10%

Hai hệ đều có overall 10% error rate. Có tương đương trong điều tra không?

**Đáp án:** Không. Nhóm resolver/region cố định gặp 100% failure có thể phản ánh endpoint/policy selection theo cohort; random per-request 10% có thể do backend LB distribution. Phân tầng theo client/resolver/endpoint.

### Bài 13 — `dig` trên host so với Pod

Host VM trả new IP; Pod ứng dụng vẫn old IP. Nên so những gì?

**Đáp án:** Pod `/etc/resolv.conf`, `dnsPolicy`, CoreDNS/NodeLocal cache, Java/Netty resolver, Pod actual remote peer và socket age. Host namespace không tương đương Pod namespace.

### Bài 14 — Browser DoH

Browser lỗi, terminal `dig` luôn đúng. Có loại trừ DNS không?

**Đáp án:** Không. Browser có thể dùng DoH/cache riêng hoặc proxy/VPN PAC. Xem browser network logs, resolver/selected IP và TLS/HTTP outcome.

### Bài 15 — Resolver hỏi trực tiếp authoritative

Bạn dùng `dig @ns1.example.com api.example.com A +norecurse` và được new IP. Đã chứng minh tất cả clients đang nhận new IP chưa?

**Đáp án:** Không. Recursive/OS/JVM caches có thể còn old, nhiều authoritative NS/routing policies trả khác nhau; sockets cũ còn kết nối old. Phải kiểm từng tầng và actual remote peer.

### Bài 16 — Không thấy UDP/53 trong PCAP

Client vẫn gọi API thành công, `tcpdump port 53` không thấy DNS. Đã chứng minh client không dùng DNS không?

**Đáp án:** Không. Có thể OS/runtime cache, DoH/DoT, local resolver, proxy DNS hoặc đã resolve trước capture. Cần telemetry tại tầng phù hợp.

### Bài 17 — `curl --resolve`

Vì sao nên dùng `curl --resolve api.example.com:443:192.0.2.20 https://api.example.com/health` hơn là `curl https://192.0.2.20/health`?

**Đáp án:** Giữ hostname URL cho HTTP Host/TLS SNI/certificate verification, tránh sai virtual host/identity khi ép IP. Không thêm `-k` để che lỗi TLS.

### Bài 18 — Corporate HTTPS proxy

`curl --resolve` báo thành công, nhưng client thực dùng proxy và vẫn lỗi. Lý do?

**Đáp án:** cURL có thể dial proxy/tunnel thay vì trực tiếp tới origin và proxy mới chọn IP/route. Cần xem `-v`, proxy variables, CONNECT và proxy upstream logs để biết `--resolve` đang kiểm leg nào.

### Bài 19 — IP literal và TLS cert

Ép gọi `https://192.0.2.20` thất bại hostname mismatch. Có thể kết luận endpoint B lỗi DNS không?

**Đáp án:** Chưa. URL bằng literal IP có SNI/cert/Host khác `api.example.com`. Thử với hostname giữ nguyên và `--resolve`, TLS verification bật.

### Bài 20 — Rollback DNS, old endpoint vẫn có requests

Sau DNS rollback A-only, B còn nhận 5% requests trong 10 phút. Có chắc rollback thất bại?

**Đáp án:** Không. Cached B answers và pooled HTTP/2/gRPC sockets tới B có thể tiếp tục. Đo TTL remaining, socket age, new connections, LB target drain và request share timeline. Nếu B nguy hiểm, cần mitigation đúng layer.

### Bài 21 — Source port và connection reuse

Bạn thấy 50 HTTP requests từ client đều dùng cùng TCP 5-tuple tới old IP, dù DNS new IP đã xuất hiện. Điều đó gợi ý gì?

**Đáp án:** HTTP persistent/HTTP2 multiplexed connection vẫn được reuse; không có new TCP connect để chọn new DNS answer. Kiểm protocol/connection lifetime và drain, không chỉ đổi TTL.

### Bài 22 — gRPC pick-first

gRPC client chọn một backend lúc channel khởi tạo rồi gửi nhiều RPCs, trong khi DNS A/AAAA đã cập nhật. Lỗi cần kiểm ở tầng nào?

**Đáp án:** gRPC resolver/load-balancing policy, subchannel/channel state, HTTP/2 transport lifetime/GOAWAY, selected backend và retry semantics. Không giả định mọi RPC resolve DNS mới.

### Bài 23 — DNS query-level vs request-level

R1 phục vụ 20.000 clients nhưng chỉ hỏi authoritative mỗi khi TTL hết. DNS query counts có đại diện số HTTP requests của từng endpoint không?

**Đáp án:** Không. Một cached answer có thể dẫn rất nhiều connections/requests, còn mỗi long-lived connection có thể gánh nhiều HTTP/2 streams. Phải dùng backend/request telemetry.

### Bài 24 — Cùng VIP, backend đổi

Client luôn kết nối VIP `203.0.113.80` và DNS không đổi, nhưng 503 xuất hiện khi LB thêm target v2. Có nên chỉnh public DNS TTL?

**Đáp án:** Không nếu không có evidence DNS liên quan. Điều tra LB target selection, readiness/health, backend app và route/security leg LB→backend.

### Bài 25 — Negative TTL trong SOA

Một resolver cache NXDOMAIN có thể tiếp tục trả lỗi sau khi record A được tạo. TTL cần xem là gì?

**Đáp án:** Negative caching TTL theo DNS/SOA và recursive policy, cộng local/JVM negative cache nếu có; không phải TTL của A record được tạo sau đó.

### Bài 26 — TTL thấp luôn tốt hơn?

Giảm TTL xuống 1 giây có bảo đảm failover tức thời mà không có tradeoff?

**Đáp án:** Không. Tăng DNS queries/cost, cache policy vẫn khác, pooled sockets không chuyển và active connections vẫn tồn tại. Quyết định TTL theo SLO, resolver characteristics và drain.

### Bài 27 — Stale after-idle vs cached IP

Request đầu sau idle 90 giây gặp RST, retry trên new TCP tới cùng IP thành công. Có đủ quy lỗi DNS cache old IP không?

**Đáp án:** Chưa. Pattern có thể là stale idle TCP/socket bị LB/NAT đóng; nếu cả attempt 1/2 cùng IP thì cần xem FIN/RST/connection age thay vì DNS change. Cũng kiểm backend deployment.

### Bài 28 — TCP timeout từ B

Ép kết nối B từ client X timeout nhưng A pass. Có thể khẳng định DNS B record sai không?

**Đáp án:** Không. B record có thể đúng nhưng B route/firewall/return path/backend listener lỗi. Thu SYN/SYN-ACK captures, cloud flow logs và B app health; DNS chỉ là cơ chế chọn B.

### Bài 29 — Sự cố xuất hiện sau DNS failover nhưng chỉ ở một region

R1 region X chọn A pass, R2 region Y chọn B fail. Ba nhóm cần kiểm?

**Đáp án:** Geo/ECS/split DNS answers/caches; region/PoP route/firewall/TLS path tới B; backend B/edge health/LB selection. So cùng Host/SNI/port/protocol và actual remote IP từ hai regions.

### Bài 30 — Khi nào kết luận incident đã khắc phục?

Authoritative đã trả A-only, nhưng JVM còn old channel tới B và 3% business calls fail. Có thể đóng incident vì DNS đúng chưa?

**Đáp án:** Chưa. Nghiệm thu actual request share và socket drain, backend/gRPC/HTTP success, p95/error rate theo affected cohorts, TTL/cache behavior, retries và negative security controls. “DNS control plane đúng” chưa đủ cho business restoration.



## 34. Mẫu biên bản đối chiếu sự cố với TTL, DNS và endpoint

Mẫu dưới đây tránh kiểu báo cáo “DNS đã đổi, sao Internet chưa cập nhật?” mà không xác định resolver, cache, client IP selection và kết nối sống lâu. Nếu có nhiều path (client→proxy→backend), ghi **mỗi TCP leg** và nối bằng request ID/trace/connection identifiers.

~~~text
INCIDENT:
Ticket, UTC start/end, owner, impact/SLO:
Actual application URL/Host/SNI, method/path/protocol:
Symptoms exact: DNS rcode, UnknownHost, TCP timeout/RST, TLS, HTTP, gRPC:
Failure rate/concurrency/latency per time window and retry behavior:
First symptom relative to record change/deploy/health/failover:
Affected clients/users/source regions/AZ/PoPs/ISP/resolver groups:
Is failure persistent per user or random per request?

DNS CHANGE:
FQDN, zone authoritative, nameserver list:
Old RRset A/AAAA/CNAME + old TTLs:
New RRset A/AAAA/CNAME + new TTLs:
Change timestamp and revision/approval:
Weighted/geo/latency/failover policy and health criteria:
Which record actually changed: CNAME alias or target A/AAAA?
TTL pre-lowering time vs old TTL:
Propagation/config replication across authoritative NS:
SOA/negative caching response if new name previously absent:
Authoritative current answers from relevant viewpoints:

RESOLVER CACHE:
Client instance -> resolver(s)/forwarders/DoH/DoT/proxy DNS:
R1 answer at UTC, remaining TTL, DNS rcode:
R2 answer at UTC, remaining TTL, DNS rcode:
OS stub/Linux NSS/Windows cache or container/Pod DNS:
Java InetAddress/Netty/browser/custom cache configuration:
Positive/negative/serve-stale/prefetch/TTL clamp evidence:
Split DNS/private DNS/ECS/geo policy context:
Effective DNS lookup made by actual app, not jumpbox:
Does cache result differ from authoritative? Why and for how long?

REAL CLIENT PATH:
Source app process/Pod/VM, source IP/NIC/network namespace:
Selected remote IP:port + address family from actual socket:
Was request on newly created or reused TCP/TLS connection?
Connection creation timestamp, current age, last idle time:
HTTP/1.1 or HTTP/2, gRPC channel/subchannel/load-balancing policy:
Proxy/service mesh/VPN/LB/anycast: who actually opens TCP to origin?
Client TLS Host/SNI/ALPN/certificate verify outcome:
TCP SYN/SYN-ACK/RST/retransmission, first failure phase:
If proxy: client->proxy tuple and proxy->origin tuple:
Old vs new IP request counts and error rates:
Backend version/selected LB target, health/readiness, drain state:
Backend request ID/trace ID and actual business result:

TEMPORAL CORRELATION:
Authoritative update UTC:
Recursive cache expiry/refresh UTC:
OS/JVM cache refresh if observed:
First new connection to B UTC:
First request served by B UTC:
Endpoint B health changes/deploy UTC:
Rollback/target deregistration UTC:
Last request to B UTC and last old socket close UTC:
Log event time vs ingestion time, NTP/clock skew:
Is sample size sufficient for weighted/geo conclusion?

CONTROLLED TESTS:
Client X, fixed IP A, same Host/SNI/path, result:
Client X, fixed IP B, same Host/SNI/path, result:
Client Y/region, fixed IP A/B, results:
IPv4/IPv6 separately, if dual-stack:
New connection vs pooled connection, request outcomes:
Resolver R1 vs R2, authoritative vs recursive answer:
Low-volume authorized probe rate/timeout/stop criteria:
Health/body/result on actual business route, not TCP only:
Negative controls and security segmentation:
Any missing vantage or unsupported telemetry?

HYPOTHESES:
1. Cached old DNS? Evidence and falsification:
2. JVM/browser resolver cache? Evidence and falsification:
3. Old TCP/gRPC connection still reused? Evidence:
4. B backend/TLS/route faulty? Evidence:
5. LB target distribution vs DNS distribution? Evidence:
6. IPv6/region/ECS/proxy path? Evidence:
Which failure point is observed, which is inferred?
Root cause confidence, limitations and unknowns:

CHANGE:
What to fix: backend B health/TLS, DNS policy/TTL,
runtime cache, connection drain, gRPC channel, LB target?
Why this change addresses observed failure:
Owner/security approval, blast radius and affected cohorts:
Canary/stop criteria/rollback and old endpoint protection:
Avoid clearing all DNS caches or restarting entire fleet without plan:
Avoid retry non-idempotent requests blindly:
Impact on DNS query rate, connection churn, NAT/LB capacity:

POST-CHANGE:
Authoritative + relevant resolvers answers and TTL:
Selected client remote IP distribution and connection age:
Request share/errors per endpoint/version/source/region:
No unexpected traffic to removed endpoint after drain:
TCP/TLS/HTTP/gRPC business response and SLO:
Negative controls remain denied, no new sensitive exposure:
Rollback and in-flight requests handled without loss:
Monitoring duration covering prior TTL/longest connections:
UTC owner confirmation and unresolved follow-up:
~~~

### 34.1. Ví dụ kết luận yếu

“Đã đổi DNS lúc 09:00 với TTL 60 giây; 09:02 còn 503 nên DNS provider có lỗi. Đề nghị flush DNS toàn server và restart mọi Java services.”

**Thiếu chứng cứ:** old RRset TTL có thể cao, recursive caches refresh khác thời điểm, JVM/gRPC có cache/socket riêng và 503 có thể do backend B trả lỗi. Cả flush lẫn restart làm **nhiều biến đổi cùng lúc**, có nguy cơ gây DNS query surge và mất in-flight traffic; không chứng minh root cause.

### 34.2. Ví dụ kết luận có căn cứ: TTL cũ và source cohorts

“09:00 UTC authoritative đổi `api.example.com` từ A=`192.0.2.10` sang B=`192.0.2.20` và TTL từ 3600 xuống 60. Recursive R1 đã cache old A lúc 08:55, 09:05 vẫn trả old A với remaining TTL gần 3.000 giây; R2 đã refresh và trả B. App logs từ 2 client cohorts cho thấy R1 clients kết nối old IP, R2 clients kết nối B; fixed-IP tests cho thấy old endpoint đã ngừng listen, B trả HTTPS 200. Bằng chứng ủng hộ **shutdown old endpoint trước khi old cache/connection drain window kết thúc** là nguyên nhân lỗi theo resolver group. Đề xuất bảo vệ/khôi phục old path tạm hoặc rút target an toàn, đồng thời lập quy trình pre-lower TTL đủ sớm và giữ endpoints trong drain window. Hậu kiểm phải đo actual remote IP và request errors theo cohort, không chỉ authoritative RRset.”

Đây là **ví dụ giả định**; chỉ được phát biểu như vậy khi có DNS TTL, selected peer, endpoint tests và change timeline thực.

### 34.3. Ví dụ kết luận có giới hạn: lỗi chỉ trên backend B

“Trong 09:10–09:20 UTC, B nhận 4.000/40.000 requests và có 3.200 HTTP 503, A nhận 36.000 requests và chỉ có 72 errors. Các tests ép IP với cùng Host/SNI từ hai source zones cho thấy `/checkout` của B trả 503, còn TCP/443 health pass. Chưa có evidence DNS lookup lỗi; weighted DNS chỉ làm tăng exposure tới B. Backend B cần kiểm readiness/dependency và selected target logs. Đề xuất ngừng B rollout theo stop criteria, kiểm drain, sửa B và canary lại. Root cause ở B còn cần xác nhận từ application logs/DB traces.”

Điểm cốt lõi là **phân biệt vị trí triệu chứng với nguyên nhân sâu**: DNS đã chọn B không có nghĩa DNS provider làm B trả 503.

## 35. Checklist nghiệm thu

- [ ] Đã xác minh tiêu đề bài: **Đối chiếu sự cố với TTL, đổi DNS và tái phân phối endpoint**.
- [ ] Định nghĩa lỗi gián đoạn theo client/cohort/time, không chỉ tỷ lệ trung bình.
- [ ] Ghi FQDN, QTYPE (A/AAAA/CNAME), DNS rcode, authoritative RRset và TTL đúng.
- [ ] Ghi old TTL/record, new TTL/record, thời điểm update và config revision.
- [ ] Phân biệt authoritative TTL với recursive **remaining TTL**.
- [ ] Không coi giảm TTL sau khi change là xóa TTL của cached RRset cũ.
- [ ] Nếu planned migration, đã xét pre-lower TTL đủ lâu trước change và old endpoint protection.
- [ ] Kiểm tất cả mắt xích CNAME/A/AAAA với TTL riêng; không lấy A TTL thay CNAME TTL.
- [ ] Khi tên mới từng NXDOMAIN, đã xét negative cache/SOA và JVM local negative cache.
- [ ] Phân biệt NXDOMAIN/NODATA với SERVFAIL, REFUSED và DNS timeout.
- [ ] Có xem resolver serve-stale, prefetch, min/max TTL override khi nghi cache lâu bất thường.
- [ ] Không giả định mọi recursive resolvers cùng cập nhật một giây.
- [ ] Ghi đúng resolver mà **ứng dụng thực sự sử dụng**, không chỉ public resolver của admin.
- [ ] Đã xét OS NSS/hosts, browser DoH, VPN split DNS, JVM/Netty/custom caches.
- [ ] Trên Kubernetes, đã kiểm Pod `dnsPolicy`, search domains, CoreDNS/NodeLocal và namespace thực.
- [ ] Đã phân biệt **DNS answer** với **selected remote socket IP** và **backend selected by LB**.
- [ ] Ghi source process/Pod/NIC/IP, destination IP/port/protocol, IPv4/IPv6 và UTC.
- [ ] Có actual remote IP từ client connection/PCAP, không chỉ hostname trong application log.
- [ ] Phân biệt new connection và pooled connection, ghi socket age và last idle khi có thể.
- [ ] Với HTTP/2/gRPC, xem persistent channels, resolver/LB policy, subchannels và GOAWAY/draining.
- [ ] Không giả định TTL hết làm HTTP keep-alive/TCP socket chuyển IP.
- [ ] Với reverse proxy/LB, đã tách client→VIP và proxy→backend flow.
- [ ] Với VIP cố định, kiểm LB target health/readiness/deregistration thay vì đổ lỗi public DNS.
- [ ] Khi weighted DNS, không mặc định configured weight bằng HTTP request share.
- [ ] Đã tính failures theo **actual request counts/endpoint**, không chỉ DNS query counts.
- [ ] Có đủ mẫu số và phân tầng per-client/per-resolver/per-region/backend version.
- [ ] Đã xét geo DNS/ECS/anycast/CDN policy, corporate resolver aggregation.
- [ ] Kiểm A/AAAA riêng và IPv6 route/firewall/TLS/PMTUD khi lỗi tập trung dual-stack clients.
- [ ] Phép ép IP bằng cURL giữ Host/SNI/cert verification, không sử dụng `-k` để che lỗi TLS.
- [ ] Khi có proxy/mesh, xác nhận cURL/ứng dụng đang dial đúng chặng cần kiểm.
- [ ] Đã xét DNS query có thể qua DoH/DoT/cache, nên không thấy UDP/53 không chứng minh không dùng DNS.
- [ ] Đã thu packet evidence SYN/SYN-ACK/RST/FIN/retrans đúng 5-tuple và vantage khi cần.
- [ ] Không suy TCP timeout = DNS sai khi DNS đã trả IP và packet có thể mất ở route/return path.
- [ ] Không coi TCP connect/health pass là business API HTTP/gRPC success.
- [ ] Có selected endpoint/backend request IDs, health/readiness và transaction status.
- [ ] Có timeline cùng UTC: authoritative change, recursive refresh, socket creation, request routing, rollback và drain.
- [ ] Tách log event time khỏi ingestion time, ghi clock skew/coverage limitations.
- [ ] Khi rollback DNS, đã xác minh **actual requests/connection distribution** hội tụ, không chỉ authoritative A-only.
- [ ] Không shutdown old endpoint khi còn cache/connection drain nếu vi phạm SLO hoặc chưa có mitigation.
- [ ] Không flush DNS toàn fleet, restart toàn service hay đổi weighted policy liên tiếp khi thiếu approval/evidence.
- [ ] Test read-only, endpoint/zone được phép, có timeout/rate limit/concurrency/stop criteria.
- [ ] Không log credentials, cookies, headers nhạy cảm hoặc user identifiers làm metric labels.
- [ ] Biện pháp sửa nhắm đúng tầng: RRset/TTL, runtime cache, connection lifetime, health, backend, LB/drain, TLS hoặc IPv6 path.
- [ ] Có owner, impact/security review, canary, rollback và negative controls.
- [ ] Hậu kiểm cả authoritative/recursive answers, actual socket peer, backend request share, errors, p95 và kết quả nghiệp vụ.
- [ ] Có kiểm ứng dụng không tạo retry storm hoặc DNS query burst sau thay đổi.
- [ ] Biên bản nói rõ **quan sát**, **suy luận có điều kiện** và **điểm chưa có evidence**.

**Nguyên tắc cốt lõi:** **TTL quyết định thời hạn cache của một câu trả lời DNS theo policy; nó không quyết định khi nào một TCP/HTTP/2/gRPC connection đang mở phải đổi endpoint.** Khi lỗi gián đoạn xuất hiện lúc đổi DNS hoặc tái phân phối lưu lượng, phải lần từ **authoritative RRset/TTL → recursive/OS/runtime answer → selected remote IP và tuổi socket → LB/backend thực xử lý → TCP/TLS/HTTP/gRPC outcome**. Đo tỷ lệ lỗi **theo endpoint và từng nhóm client** với cùng time window, đối chiếu old/new IP bằng phép thử giữ Host/SNI, và giữ old endpoint/drain có kiểm soát. Chỉ thay TTL, DNS weights, client cache, connection lifetime hoặc backend policy khi có bằng chứng ở đúng tầng — không sửa cấu hình theo phỏng đoán.

