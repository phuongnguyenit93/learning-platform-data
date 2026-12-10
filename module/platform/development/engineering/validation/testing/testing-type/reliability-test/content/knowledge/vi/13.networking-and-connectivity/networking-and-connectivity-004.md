# DNS lỗi, kết quả cũ và thay đổi địa chỉ dịch vụ

DNS thường là bước đầu tiên để một client tìm được địa chỉ của dịch vụ. Khi tên miền không phân giải được, trả về địa chỉ cũ hoặc cập nhật địa chỉ chậm, request có thể thất bại dù ứng dụng đích vẫn khỏe. Ngược lại, DNS có thể trả về đúng địa chỉ mới nhưng kết nối vẫn bị gián đoạn do NAT, firewall, proxy hoặc load balancer chưa cho phép đường đi mới. Vì vậy, kiểm thử độ tin cậy cần theo dõi toàn bộ chuỗi từ phân giải tên, chọn địa chỉ, thiết lập kết nối đến khi request hoàn tất.

Bài học này thuộc module `VALIDATION_TESTING_TYPE_RELIABILITY_TEST`, tập trung vào mục tiêu SLI/SLO, kiểm thử chạy dài hạn, fault injection, failover và khả năng khôi phục sau sự cố. Trong chương Mạng và kết nối, nội dung đi sâu vào lỗi DNS, cache kết quả cũ, thay đổi địa chỉ dịch vụ và cách các tầng NAT, firewall, proxy, load balancer có thể làm gián đoạn kết nối. Mục tiêu là thiết kế phép đo đầu cuối, xác định đúng tầng gây lỗi và chứng minh client hội tụ về endpoint mới mà không làm mất request hoặc tạo tác dụng phụ trùng.

## 1. DNS nằm ở đâu trong đường đi của request?

DNS (Domain Name System) ánh xạ tên sang dữ liệu như địa chỉ IP hoặc thông tin dịch vụ. Ứng dụng thường gọi dịch vụ bằng tên ổn định, ví dụ `orders.internal.example`, thay vì lưu cứng một địa chỉ IP. Khi cần kết nối, hệ điều hành hoặc runtime phân giải tên, sau đó client chọn một địa chỉ và thiết lập kết nối.

Một đường đi điển hình có thể gồm:

```mermaid
flowchart LR
    A[Ứng dụng / client] --> B[Cache trong runtime]
    B --> C[Stub resolver / OS]
    C --> D[Recursive resolver]
    D --> E[Authoritative DNS]
    E --> D
    D --> C
    C --> B
    B --> F[Địa chỉ được chọn]
    F --> G[NAT / Firewall]
    G --> H[Proxy hoặc Load Balancer]
    H --> I[Backend service]
```

Sơ đồ là mô hình khái quát. Một số client dùng DNS-over-HTTPS hoặc DNS-over-TLS; một số proxy tự phân giải tên upstream; một số service mesh có sidecar và control plane riêng. Vì vậy, phải xác định thành phần nào thực sự thực hiện DNS query và thành phần nào thực sự mở kết nối đến địa chỉ đã phân giải.

### 1.1. Các lớp phân giải tên

- **Application/runtime cache:** thư viện hoặc tiến trình có thể lưu kết quả DNS riêng, độc lập với cache của hệ điều hành.
- **Stub resolver:** thành phần trên máy client tiếp nhận yêu cầu phân giải và gửi đến resolver được cấu hình.
- **Recursive resolver:** truy vấn thay client, có thể lấy dữ liệu từ cache hoặc hỏi các máy chủ DNS khác.
- **Authoritative DNS:** nguồn có thẩm quyền trả lời cho zone và record được quản lý.
- **Service discovery/control plane:** trong một số nền tảng, thành phần này cập nhật record, endpoint hoặc cấu hình định tuyến dựa trên trạng thái dịch vụ.

Một thay đổi tại authoritative DNS không có nghĩa mọi client lập tức dùng địa chỉ mới. Kết quả cũ có thể còn trong nhiều lớp cache, hoặc ứng dụng giữ kết nối hiện tại mà không cần phân giải lại tên.

### 1.2. Phân biệt lỗi phân giải và lỗi kết nối

Khi request thất bại, cần xác định lỗi xảy ra ở bước nào:

1. Client không lấy được câu trả lời DNS.
2. DNS trả về tên hoặc địa chỉ không đúng.
3. Client chọn địa chỉ đúng nhưng không thiết lập được TCP/QUIC connection.
4. Kết nối tới proxy/load balancer thành công nhưng proxy không tới được upstream.
5. Load balancer nhận request nhưng không có backend healthy.
6. Backend nhận request nhưng xử lý lỗi hoặc timeout.

Thông báo chung như “connection timeout” không đủ để kết luận DNS lỗi. Nếu DNS trả đúng IP nhưng firewall chặn port, vấn đề nằm ở đường kết nối. Nếu client vẫn dùng IP cũ do cache, thay đổi ở authoritative DNS chưa được áp dụng đến điểm sử dụng.

## 2. Các loại DNS record liên quan đến địa chỉ dịch vụ

| Record | Chức năng | Tình huống thường gặp |
|---|---|---|
| A | Ánh xạ tên sang IPv4 | Service có địa chỉ IPv4 |
| AAAA | Ánh xạ tên sang IPv6 | Service có địa chỉ IPv6 hoặc dual-stack |
| CNAME | Bí danh trỏ đến một tên khác | Tên ổn định trỏ đến tên do nền tảng quản lý |
| SRV | Mô tả đích và port của một dịch vụ | Service discovery có port/protocol trong record |
| TXT | Chứa dữ liệu văn bản theo mục đích của giao thức | Một số cơ chế xác minh hoặc metadata |
| PTR | Ánh xạ địa chỉ IP về tên | Reverse lookup, log và chẩn đoán |

Một tên có thể có nhiều A/AAAA record. Client hoặc resolver có thể trả về nhiều địa chỉ và thứ tự có thể thay đổi. Ứng dụng phải xử lý đúng trường hợp một địa chỉ không kết nối được và thử địa chỉ khác theo chính sách đã định, đồng thời tránh retry vô hạn.

### 2.1. CNAME chain và TTL của từng record

Khi tên dịch vụ là CNAME, quá trình phân giải có thể đi qua nhiều record trước khi đến A/AAAA cuối cùng. Mỗi record có TTL riêng. Một phần chuỗi có thể được cache lâu hơn phần khác, nên thay đổi target hoặc địa chỉ cuối không nhất thiết được nhìn thấy đồng thời ở mọi resolver.

Khi điều tra, ghi cả tên được truy vấn, CNAME chain, A/AAAA cuối cùng, TTL của từng câu trả lời và resolver đã trả kết quả. Chỉ ghi IP cuối có thể bỏ qua việc client đang dùng alias cũ hoặc target đã thay đổi.

### 2.2. Dual-stack và lựa chọn IPv4/IPv6

Nếu một tên có cả A và AAAA, client có thể thử IPv6 và IPv4 theo thuật toán lựa chọn địa chỉ của runtime/hệ điều hành. Một AAAA record cũ hoặc đường IPv6 bị chặn có thể gây chậm nếu client chờ timeout trước khi thử IPv4. Ngược lại, xóa AAAA trong DNS không đảm bảo mọi client lập tức ngừng dùng địa chỉ IPv6 đã cache.

Kiểm thử cần đo riêng kết quả phân giải và kết nối theo address family. Xác minh firewall, NAT/IPv6 routing, proxy và backend đều hỗ trợ đường đi mà client có thể chọn.

## 3. Các dạng lỗi DNS thường gặp

DNS có thể thất bại theo nhiều cách. Phân loại đúng giúp xác định liệu cần sửa record, resolver, đường mạng hay chính sách bảo mật.

| Kết quả | Ý nghĩa khái quát | Hướng điều tra |
|---|---|---|
| `NXDOMAIN` | Tên được hỏi không tồn tại theo câu trả lời của DNS | Kiểm tra spelling, zone, record, search suffix và negative cache |
| `NOERROR` nhưng không có record phù hợp (NODATA) | Tên tồn tại nhưng không có loại record được hỏi | Kiểm tra A/AAAA/SRV và cấu hình record type |
| `SERVFAIL` | Resolver hoặc authoritative path không thể hoàn tất truy vấn | Kiểm tra upstream, DNSSEC validation, zone, resolver và network |
| `REFUSED` | Máy chủ từ chối truy vấn theo policy | Kiểm tra ACL, recursion policy và nguồn truy vấn |
| Timeout/no response | Không nhận được câu trả lời trong thời gian chờ | Kiểm tra UDP/TCP 53 hoặc kênh DNS được dùng, firewall, routing và resolver health |
| `FORMERR` | Query hoặc message không đúng định dạng được chấp nhận | Kiểm tra client, middlebox và khả năng tương thích giao thức |

Không gom tất cả kết quả thành “DNS down”. `NXDOMAIN` có thể là cấu hình sai hoặc record chưa được tạo; `SERVFAIL` có thể do DNSSEC hoặc upstream; timeout có thể do packet bị chặn. Mỗi loại có hành vi cache và cách khôi phục khác nhau.

### 3.1. Negative caching

Resolver có thể cache câu trả lời âm như NXDOMAIN hoặc NODATA trong một khoảng thời gian. Vì vậy, sau khi record được tạo hoặc sửa, client vẫn có thể nhận câu trả lời âm cũ cho đến khi negative cache hết hạn hoặc bị xóa theo cơ chế được hỗ trợ.

Thời gian negative caching phụ thuộc cấu hình và dữ liệu zone, bao gồm thông tin SOA liên quan. Không giả định negative TTL bằng TTL của A/AAAA. Khi kiểm thử triển khai record mới, cần thử cả client vừa truy vấn lần đầu và client đã cache NXDOMAIN trước đó.

### 3.2. DNSSEC và xác thực câu trả lời

Nếu zone sử dụng DNSSEC, resolver xác thực chữ ký và chuỗi tin cậy. Chữ ký hết hạn, key rollover không đúng hoặc dữ liệu DS/DNSKEY không khớp có thể khiến resolver trả SERVFAIL dù record tại authoritative server nhìn có vẻ đúng.

Khi kiểm thử, phân biệt câu trả lời authoritative với kết quả qua validating recursive resolver. Ghi trạng thái DNSSEC validation và thời điểm hiệu lực chữ ký. Không tắt xác thực như một cách xử lý mặc định cho lỗi production; cần sửa chuỗi tin cậy hoặc dữ liệu zone theo quy trình.

### 3.3. Split-horizon DNS và search domain

Một tên có thể trả địa chỉ khác nhau tùy resolver, mạng nguồn hoặc view DNS. Đây là hành vi có chủ đích trong split-horizon DNS, nhưng cũng có thể gây lỗi nếu client ở sai network hoặc dùng resolver không đúng.

Search suffix có thể khiến tên ngắn được nối thêm domain theo cấu hình client. Hai môi trường có thể truy vấn các FQDN khác nhau dù code dùng cùng một hostname ngắn. Nên dùng FQDN trong kiểm thử khi cần loại bỏ sự mơ hồ, đồng thời kiểm tra cấu hình search domain nếu ứng dụng dựa vào tên ngắn.

## 4. TTL, cache và kết quả DNS cũ

TTL (Time To Live) chỉ thời gian một DNS record được phép giữ trong cache theo semantics của DNS. Khi TTL hết hạn, resolver cần lấy lại dữ liệu trước khi tiếp tục dùng câu trả lời đó theo hành vi cache thông thường. TTL không bảo đảm mọi ứng dụng lập tức phân giải lại đúng thời điểm hết hạn.

Kết quả cũ có thể đến từ:

- Recursive resolver còn cache record hợp lệ theo TTL.
- Resolver hoặc client có chính sách serve-stale khi upstream không truy cập được.
- Application/runtime cache có TTL hoặc chính sách riêng.
- Proxy hoặc service mesh tự phân giải và cache upstream hostname.
- Connection pool tiếp tục dùng kết nối đã thiết lập đến địa chỉ cũ.
- Một thành phần cấu hình địa chỉ tĩnh hoặc cache endpoint ngoài DNS.
- Resolver trung gian áp dụng giới hạn TTL tối thiểu/tối đa theo policy.

### 4.1. TTL không phải thời gian chuyển đổi end-to-end

Giả sử authoritative DNS đổi A record từ IP cũ sang IP mới với TTL 60 giây. Một resolver vừa cache IP cũ ngay trước khi thay đổi có thể tiếp tục trả IP cũ gần hết 60 giây. Sau đó, client còn có thể giữ cache riêng hoặc tái sử dụng TCP connection đến IP cũ. Vì vậy, thời gian user recovery có thể dài hơn TTL.

Nếu một proxy resolve hostname upstream và cache riêng, việc client resolve lại tên front door không làm proxy tự động cập nhật upstream. Cần xác định cache và refresh policy của từng hop.

### 4.2. Serve-stale và khả năng sẵn sàng

Một số resolver có thể trả dữ liệu đã hết TTL trong thời gian ngắn khi không liên hệ được authoritative server, nhằm giữ khả năng phân giải. Cách này có thể tăng availability của DNS nhưng cũng làm client tiếp tục nhận địa chỉ cũ.

Serve-stale cần được đánh giá theo tính chất dịch vụ. Với endpoint cũ vẫn hoạt động trong giai đoạn chuyển tiếp, stale answer có thể chấp nhận được. Nếu địa chỉ cũ đã bị thu hồi hoặc chuyển cho workload khác, stale answer có thể gây lỗi hoặc định tuyến sai.

### 4.3. Giảm TTL trước khi thay đổi địa chỉ

Một quy trình migration thường giảm TTL trước thời điểm thay đổi để rút ngắn thời gian cache cũ tồn tại. Trình tự khái quát:

1. Giảm TTL ở authoritative record trước khi cutover.
2. Chờ ít nhất khoảng TTL cũ tối đa đã được công bố để cache cũ dần hết hạn.
3. Xác minh các resolver đại diện đã quan sát TTL mới.
4. Thêm địa chỉ mới và bảo đảm endpoint mới đã sẵn sàng.
5. Chuyển traffic theo kế hoạch và theo dõi kết nối thực tế.
6. Giữ endpoint cũ hoạt động trong thời gian overlap đã định.
7. Chỉ gỡ địa chỉ cũ sau khi cache, connection và traffic drain đáp ứng tiêu chí.

Giảm TTL ngay trước cutover không xóa được cache đã nhận TTL cũ. Một số resolver còn áp dụng TTL cap hoặc chính sách serve-stale. Vì vậy, phải xác minh bằng phép đo, không chỉ dựa trên giá trị cấu hình.

## 5. Thay đổi địa chỉ dịch vụ an toàn

Địa chỉ dịch vụ có thể thay đổi do failover, scale, thay node, chuyển vùng, thay load balancer, thay subnet hoặc migration hạ tầng. Tên dịch vụ nên ổn định, còn địa chỉ có thể thay đổi theo control plane.

### 5.1. Overlap giữa địa chỉ cũ và mới

Khi có thể, duy trì cả endpoint cũ và mới hoạt động trong giai đoạn overlap. Cập nhật DNS, xác minh client chuyển dần sang địa chỉ mới, rồi drain endpoint cũ. Cách này giảm nguy cơ client cache cũ bị mất kết nối ngay lập tức.

Không phải kiến trúc nào cũng cho phép overlap, chẳng hạn một địa chỉ IP ảo chỉ có thể được sở hữu bởi một node tại một thời điểm hoặc một primary stateful chỉ có một writer. Trong trường hợp đó, cần cơ chế failover và fencing phù hợp, đồng thời thông báo rõ khoảng gián đoạn có thể xảy ra.

### 5.2. Thời gian sống của kết nối

DNS chỉ ảnh hưởng tới bước tìm địa chỉ khi cần mở kết nối mới. Một TCP keep-alive, HTTP/2 connection, gRPC channel hoặc WebSocket có thể tồn tại lâu hơn TTL và tiếp tục gắn với địa chỉ cũ.

Khi đổi địa chỉ, cần xem xét:

- Tuổi tối đa của connection pool.
- Keep-alive timeout và idle connection timeout.
- DNS refresh behavior của client và runtime.
- Chính sách drain của load balancer/proxy.
- Retry khi connection reset và khả năng idempotency.
- Session state có được chia sẻ giữa endpoint cũ và mới không.

Đóng mọi kết nối ngay lập tức có thể làm mất request đang xử lý. Giữ kết nối vô hạn có thể làm traffic tiếp tục đi đến endpoint cũ. Chính sách cần cân bằng drain an toàn và thời gian hội tụ.

### 5.3. CNAME, A/AAAA và nhiều endpoint

Khi chuyển từ một IP sang nhiều IP hoặc thay CNAME target, kiểm tra toàn bộ chain và record type. Nếu client chỉ hỗ trợ một address family, record mới có thể không tương thích. Nếu có nhiều endpoint, một client có thể chọn endpoint lỗi nhiều lần nếu thuật toán chọn địa chỉ và retry không đa dạng.

Nên đo tỷ lệ kết nối thành công theo địa chỉ đã chọn, không chỉ tỷ lệ DNS query thành công. Một DNS response hợp lệ chứa một địa chỉ không reachable vẫn có thể dẫn đến failure ở bước TCP.

## 6. NAT, firewall, proxy và load balancer có thể làm gián đoạn kết nối như thế nào?

Sau khi DNS trả về địa chỉ, request vẫn phải đi qua đường mạng và các điểm kiểm soát. Những thành phần này có thể tạo triệu chứng giống DNS lỗi hoặc làm một thay đổi DNS không phát huy tác dụng.

### 6.1. NAT và connection tracking

NAT thay đổi địa chỉ nguồn, đích hoặc cả hai khi packet đi qua ranh giới mạng. Stateful NAT thường lưu trạng thái mapping/connection tracking để định tuyến gói phản hồi về đúng client.

Các tình huống có thể gây gián đoạn:

- NAT mapping cũ trỏ tới địa chỉ hoặc port không còn hợp lệ.
- Connection tracking table đầy, khiến kết nối mới không tạo được mapping.
- SNAT ephemeral port cạn khi nhiều client mở kết nối đồng thời đến cùng đích.
- Return path không đi qua thiết bị giữ state tương ứng, gây asymmetric routing.
- Địa chỉ nguồn sau NAT thay đổi, làm allowlist ở firewall hoặc dịch vụ đích không còn khớp.
- Hairpin NAT hoặc NAT loopback không được hỗ trợ như client kỳ vọng.

Khi service IP thay đổi, kiểm tra cả chiều đi và chiều về. Một client có thể resolve đúng IP mới nhưng NAT hoặc route trả về không tương thích với mapping hiện tại.

### 6.2. Firewall và network policy

Firewall có thể chặn DNS query, kết nối đến IP/port mới hoặc traffic giữa các subnet. Rule có thể chỉ cho phép IP cũ, một source range hoặc một port cụ thể. Khi endpoint thay đổi, DNS đã đúng nhưng kết nối vẫn bị drop hoặc reject.

Phân biệt:

- **DROP:** packet bị loại bỏ im lặng; client thường thấy timeout.
- **REJECT:** firewall trả lỗi từ chối hoặc reset theo policy; client có thể thất bại nhanh hơn.
- **Stateful rule:** traffic phản hồi có thể được cho phép dựa trên connection state.
- **Egress allowlist:** client chỉ được kết nối đến các địa chỉ đích đã phê duyệt.
- **Network policy/security group:** quyền kết nối phụ thuộc identity, namespace, subnet hoặc label.

Khi thay IP, cần cập nhật policy theo cơ chế có thứ tự và xác minh rule đã được áp dụng ở mọi vùng liên quan. Không mở rộng firewall toàn cục chỉ để làm test pass; dùng phạm vi và nguồn traffic của môi trường thử nghiệm.

### 6.3. Proxy và DNS ở phía proxy

Trong mô hình explicit proxy, client có thể chỉ kết nối tới proxy. Proxy mới là thành phần resolve hostname upstream. Do đó, client và proxy có thể nhìn thấy kết quả DNS khác nhau.

Các vấn đề thường gặp:

- Proxy giữ upstream DNS cache cũ sau khi authoritative record đã đổi.
- Proxy không thể resolve tên do resolver hoặc network path của nó lỗi.
- Proxy policy chặn hostname, port hoặc IP mới.
- HTTP CONNECT hoặc TLS tunnel thất bại do policy, certificate hoặc SNI.
- Proxy connection pool giữ kết nối upstream đến backend cũ.
- Proxy health check chỉ kiểm tra process nhưng không kiểm tra upstream route.

Khi điều tra, xác định DNS query phát sinh ở client hay proxy. Thu log resolution, upstream address, connection result và policy decision ở đúng điểm thực hiện.

### 6.4. Load balancer và health check

DNS có thể trả về một virtual IP của load balancer. Client kết nối thành công tới VIP nhưng load balancer không có backend healthy hoặc không thể mở kết nối đến backend mới. Ngược lại, DNS failover có thể thay VIP nhưng client vẫn giữ kết nối đến VIP cũ.

Kiểm tra:

- Listener có lắng nghe đúng port và protocol không?
- Health check backend có phản ánh chức năng cần phục vụ không?
- Backend pool có chứa endpoint mới và đã được đánh dấu ready chưa?
- Security rule giữa load balancer và backend có cho phép kết nối không?
- Connection draining và session affinity có giữ traffic ở backend cũ không?
- Proxy protocol, TLS termination, SNI và certificate có tương thích sau thay đổi không?

Một health check xanh không chứng minh mọi luồng nghiệp vụ hoạt động. Kết hợp probe từ ngoài và bằng chứng backend thực tế nhận request.

## 7. Phân biệt DNS failure với network path failure

Triệu chứng người dùng có thể giống nhau: request không hoàn tất. Để phân loại, quan sát từng tầng theo cùng một correlation/run ID.

| Quan sát | Diễn giải có thể | Bằng chứng tiếp theo |
|---|---|---|
| Resolver trả NXDOMAIN | Tên hoặc view DNS không có record | Kiểm tra zone, FQDN, search suffix, negative cache |
| Resolver trả SERVFAIL | Recursive/authoritative validation hoặc upstream lỗi | So sánh resolver, kiểm tra DNSSEC và authoritative response |
| DNS query timeout | Resolver hoặc đường DNS không phản hồi | Kiểm tra UDP/TCP 53 hoặc transport DNS đang dùng, firewall và routing |
| DNS trả IP cũ | Cache cũ, TTL chưa hết, serve-stale hoặc runtime cache | So sánh authoritative, recursive, OS và application cache |
| DNS trả IP mới nhưng TCP timeout | Route, NAT, firewall hoặc endpoint không reachable | Kiểm tra SYN/SYN-ACK, route, conntrack và policy |
| TCP tới proxy thành công nhưng request lỗi | Proxy không tới được upstream hoặc policy chặn | Kiểm tra proxy resolution, upstream connect và access log |
| Kết nối VIP thành công nhưng 503 | Load balancer không có backend healthy hoặc backend lỗi | Kiểm tra pool, health check và backend response |
| Một address family lỗi | A/AAAA hoặc IPv4/IPv6 path không đồng nhất | Thử riêng IPv4/IPv6 và kiểm tra policy tương ứng |

Không dùng ping thành công làm bằng chứng service port hoạt động. ICMP có thể bị chặn trong khi TCP được phép, hoặc ngược lại. Kiểm tra đúng protocol, port, TLS và hành trình nghiệp vụ.

## 8. Thiết kế SLI/SLO cho DNS và kết nối dịch vụ

Đối với người dùng, DNS chỉ là một phần của khả năng sử dụng dịch vụ. Có thể xây các SLI riêng để xác định tầng suy giảm và một SLI đầu cuối để phản ánh trải nghiệm.

Ví dụ các SLI:

- **DNS resolution success:** tỷ lệ query hợp lệ trả lời đúng loại record và dữ liệu trong deadline.
- **DNS resolution latency:** p50/p95/p99 của thời gian phân giải theo resolver và client group.
- **Address freshness:** tỷ lệ client quan sát địa chỉ trong tập endpoint được phép theo thời gian hội tụ đã định.
- **Connection establishment success:** tỷ lệ kết nối TCP/TLS/QUIC tới endpoint được chọn thành công.
- **Service request success:** tỷ lệ request nghiệp vụ hoàn tất đúng sau khi resolve và connect.
- **Recovery time:** thời gian từ khi bắt đầu thay đổi địa chỉ hoặc gây lỗi đến khi client hoàn tất request ổn định trở lại.

Một SLI đầu cuối có thể là:

\[
SLI_{success} = \frac{\text{Request hợp lệ hoàn tất đúng}}{\text{Tổng request hợp lệ được thử}} \times 100\%
\]

Mẫu số cần bao gồm request thất bại do DNS, connect timeout, firewall reject, proxy error và backend failure. Không loại bỏ request không resolve được khỏi mẫu số chỉ vì ứng dụng chưa gửi HTTP request.

### 8.1. SLO cho quá trình thay đổi địa chỉ

Một SLO migration có thể quy định: sau khi cutover bắt đầu, ít nhất một tỷ lệ xác định của client probe phải kết nối tới endpoint mới trong một thời hạn; endpoint cũ tiếp tục phục vụ trong thời gian overlap; không có giao dịch bị mất hoặc tạo trùng; sau thời điểm drain, không còn request mới đến endpoint cũ ngoài ngoại lệ đã định.

Các con số và thời hạn cần dựa trên TTL, cache policy, connection lifetime, topology và yêu cầu nghiệp vụ. Không chọn thời gian chỉ dựa trên TTL DNS.

## 9. Bằng chứng và telemetry cần thu thập

Để dựng lại đường đi, ghi nhận ở mỗi tầng:

1. **Client:** hostname, qtype, resolver được dùng, câu trả lời, địa chỉ được chọn, connect start/end, lỗi và retry.
2. **Resolver:** query name/type, response code, latency, cache hit/miss, TTL còn lại và serve-stale/negative-cache nếu có.
3. **Authoritative DNS:** record version, serial, TTL và thời điểm thay đổi được publish.
4. **NAT/network:** source/destination sau translation, connection tracking state, port allocation và route result.
5. **Firewall/policy:** rule decision, source/destination, port, drop/reject reason và policy version.
6. **Proxy:** client connection, upstream hostname/IP, resolution result, pool reuse, connect error và policy decision.
7. **Load balancer:** VIP/listener, backend được chọn, health state, traffic share, drain và response code.
8. **Backend:** request arrival, service instance, transaction ID, result và latency.

Dùng timestamp có timezone rõ, đồng bộ clock và correlation ID để liên kết các sự kiện. DNS query thường không mang cùng request ID của HTTP; có thể dùng run ID, client instance, hostname, thời gian và địa chỉ để tương quan. Không ghi dữ liệu nhạy cảm hoặc thông tin người dùng vào metric label.

### 9.1. Metric gợi ý

| Nhóm | Metric | Câu hỏi |
|---|---|---|
| DNS | Query rate, response code, latency, timeout, cache hit | Resolver có trả lời đúng và nhanh không? |
| DNS cache | TTL remaining, stale answer count, negative cache hit | Client còn dùng kết quả cũ không? |
| Service discovery | Endpoint count, address version, update propagation | Danh sách địa chỉ đã hội tụ chưa? |
| Connection | Connect success, TCP reset, TLS handshake error, connect latency | Địa chỉ mới có reachable không? |
| NAT | Conntrack occupancy, allocation failure, SNAT port usage | NAT có đủ mapping và port không? |
| Firewall | Drop/reject count theo rule và destination | Policy nào đang chặn traffic? |
| Proxy | Upstream resolution error, connect error, pool reuse, 5xx | Proxy có dùng địa chỉ upstream mới không? |
| Load balancer | Healthy backend count, selected backend, 5xx, drain count | Traffic có được đưa đến backend đúng không? |
| User-facing | Request success, p95/p99, recovery time | Người dùng đã sử dụng lại được dịch vụ chưa? |

Phân rã theo resolver, vùng, subnet, address family, client runtime và endpoint. Tránh gắn hostname động hoặc client ID không giới hạn vào metric có cardinality cao; dùng log có kiểm soát cho chi tiết truy vết.

## 10. Thiết kế kiểm thử lỗi DNS và thay đổi địa chỉ

Một bài thử tốt có baseline, fault được kiểm soát, phép đo ở nhiều điểm và tiêu chí phục hồi. Bắt đầu với môi trường thử nghiệm hoặc zone riêng, không thay đổi record hay policy dùng chung ngoài phạm vi đã cho phép.

### 10.1. Baseline trước khi gây lỗi

Trước khi tiêm fault, ghi:

- Record hiện tại, TTL, CNAME chain và A/AAAA/SRV liên quan.
- Kết quả từ authoritative DNS và các recursive resolver đại diện.
- Cache state ở client/runtime nếu có thể quan sát.
- Connection pool, tuổi kết nối và endpoint đang phục vụ.
- NAT/firewall/proxy/load balancer policy version.
- Tỷ lệ request thành công, latency và backend được chọn.
- Số operation đang chạy và trạng thái dữ liệu nghiệp vụ.

Baseline phải ổn định. Nếu đã có DNS timeout, endpoint unhealthy hoặc backlog, kết quả sau fault sẽ khó quy nguyên nhân.

### 10.2. Tiêm lỗi phân giải

Các tình huống có thể mô phỏng trong zone/resolver thử nghiệm:

- Trả NXDOMAIN cho tên dịch vụ.
- Trả NODATA cho AAAA hoặc A để kiểm tra fallback address family.
- Trả SERVFAIL hoặc làm recursive resolver không truy cập được upstream.
- Chặn một transport DNS mà client đang sử dụng để xác minh fallback/timeout.
- Tạo negative cache trước khi publish record mới.
- Giữ một resolver trả answer cũ trong thời gian đã định.
- Cấu hình CNAME target sai hoặc thiếu record cuối trong test zone.

Đo response code, resolver latency, số lần retry, thời gian client hội tụ và tỷ lệ request hoàn tất. Phân biệt client có thể dùng cache cũ để tiếp tục phục vụ với client hoàn toàn không có kết quả.

### 10.3. Thay đổi địa chỉ dịch vụ

Trong một bài migration thử nghiệm:

1. Dựng endpoint cũ và endpoint mới với cùng hợp đồng chức năng.
2. Xác minh endpoint mới healthy, certificate, firewall và route đã sẵn sàng.
3. Giảm TTL trước theo kế hoạch và chờ cache cũ đủ thời gian hội tụ.
4. Cập nhật record hoặc target trong zone thử nghiệm.
5. Theo dõi câu trả lời từ nhiều resolver/client group.
6. Mở traffic tới endpoint mới theo tỷ lệ hoặc policy đã định.
7. Theo dõi kết nối mới và connection pool cũ.
8. Drain endpoint cũ, đối soát request đang xử lý và dữ liệu.
9. Gỡ endpoint cũ sau khi đạt tiêu chí hội tụ.

Ghi thời điểm authoritative update, thời điểm resolver đầu tiên thấy mới, client đầu tiên dùng mới, request cuối đến cũ và thời điểm user-facing SLI ổn định.

### 10.4. Tiêm lỗi trên NAT, firewall, proxy hoặc load balancer

Để phân biệt lớp DNS với lớp mạng, giữ DNS answer đúng rồi gây lỗi riêng ở từng thành phần:

- NAT: giới hạn mapping/port trong môi trường thử hoặc làm gián đoạn một mapping đã chọn.
- Firewall: chặn có phạm vi một destination/port hoặc source range thử nghiệm.
- Proxy: làm upstream resolution fail, dùng cache cũ hoặc từ chối route theo policy thử.
- Load balancer: đánh dấu backend thử nghiệm unhealthy, thay đổi pool hoặc kiểm tra drain.

Không dùng một fault đồng thời ở mọi tầng trong lần thử đầu tiên vì sẽ khó xác định nguyên nhân. Sau khi hiểu từng failure mode, mới kết hợp các lỗi để kiểm tra khả năng phục hồi end-to-end.

## 11. Ma trận kịch bản và tiêu chí kiểm chứng

| Kịch bản | Tín hiệu mong đợi | Bằng chứng đạt |
|---|---|---|
| NXDOMAIN do record thiếu | Client nhận lỗi phân giải rõ ràng, cảnh báo đúng | Query log, response code, user-facing failure và recovery sau publish |
| Negative cache sau khi thêm record | Một số client còn answer âm đến hết TTL âm | Thời điểm cache hết hạn, resolver mới trả answer và client phục hồi |
| Resolver trả SERVFAIL | Client thử resolver/fallback theo policy hoặc báo lỗi trong deadline | Response code, retry timeline và không retry vô hạn |
| Stale answer trong TTL | Client dùng địa chỉ cũ theo thời gian cache được phép | Answer age, TTL, endpoint cũ vẫn an toàn trong overlap |
| Serve-stale khi authoritative lỗi | DNS vẫn trả dữ liệu cũ theo policy | Stale indicator, answer age và kết quả connect tới endpoint |
| Thay A/AAAA record | Client chuyển sang địa chỉ mới theo policy | Address selection, IPv4/IPv6 connect success và request result |
| CNAME target thay đổi | Toàn bộ chain hội tụ | CNAME/A/AAAA answers, TTL từng record và upstream thực tế |
| Proxy cache upstream cũ | Proxy tiếp tục dùng endpoint cũ đến khi refresh | Proxy resolver log, pool age và upstream address |
| Firewall chỉ cho IP cũ | DNS mới đúng nhưng connect bị drop/reject | Policy log, destination IP và recovery sau cập nhật rule |
| NAT mapping/port pressure | Kết nối mới thất bại hoặc reset | Conntrack, SNAT port usage, connect error và recovery |
| Load balancer không có backend healthy | VIP reachable nhưng request lỗi | Listener, pool health, selected backend và 5xx |
| Connection pool giữ IP cũ | Query mới trả IP mới nhưng request cũ vẫn tới endpoint cũ | Connection age, backend log và thời điểm pool refresh |
| Kết hợp DNS và network impairment | Phục hồi theo từng tầng có thể đo | Timeline thống nhất và user-facing SLI phục hồi |

### 11.1. Điều kiện dừng thử nghiệm

Đặt guardrail trước khi chạy:

- Tỷ lệ lỗi người dùng vượt ngưỡng đã thống nhất.
- Endpoint mới không đủ capacity hoặc không đạt health check.
- Request ghi có nguy cơ mất/trùng hoặc không thể đối soát.
- Fault ảnh hưởng traffic ngoài tenant/zone thử nghiệm.
- DNS hoặc network policy thay đổi vượt phạm vi đã định.
- Không thể gỡ fault hoặc khôi phục endpoint cũ theo runbook.

Mỗi fault cần có thời hạn tự hết hiệu lực hoặc kill switch. Sau khi dừng, xác minh record, route, firewall, proxy và backend pool đã trở về trạng thái dự kiến.

## 12. Ví dụ: chuyển service address khi endpoint cũ ngừng hoạt động

Giả sử service `orders.internal.example` đang trỏ đến load balancer VIP cũ. Nhóm cần chuyển sang VIP mới vì thay đổi vùng mạng. Các client gồm ứng dụng chạy trong Kubernetes, worker VM và một proxy egress dùng cho một nhóm workload. Một số client có connection pool dài hạn.

### 12.1. Chuẩn bị

- Dựng VIP mới và backend mới; kiểm tra listener, TLS certificate, health check và capacity.
- Cập nhật firewall/security group cho nguồn traffic cần thiết đến VIP mới.
- Kiểm tra NAT/route hai chiều và SNAT capacity.
- Cấu hình proxy có thể resolve và kết nối tới upstream mới.
- Ghi TTL hiện tại, giảm TTL theo lịch và chờ khoảng cache cũ được làm mới.
- Bật probe từ từng nhóm client và ghi backend/zone ID trong kết quả test.

### 12.2. Cutover

Authoritative DNS đổi record sang VIP mới. Một số resolver trả IP mới ngay; một số client vẫn dùng IP cũ do cache hoặc connection pool. Trong giai đoạn overlap, VIP cũ tiếp tục phục vụ và ghi log request. Probe kiểm tra cả DNS answer lẫn địa chỉ kết nối thực tế.

Nếu client resolve IP mới nhưng timeout, nhóm so sánh packet/connection evidence: firewall có drop port mới không, NAT có tạo mapping không, proxy có dùng upstream cũ không và load balancer mới có backend healthy không. Nhờ tách các mốc này, nhóm tránh kết luận nhầm rằng DNS chưa cập nhật.

### 12.3. Drain và kết luận

Sau khi phần lớn client dùng VIP mới, nhóm chờ connection pool cũ drain theo giới hạn đã đặt. Đối chiếu operation ID để xác minh không có giao dịch bị mất hoặc tạo trùng. Chỉ gỡ VIP cũ khi không còn request mới ngoài phạm vi drain, SLI ổn định và mọi nhóm client đã đạt tiêu chí hội tụ.

Nếu một worker vẫn dùng IP cũ sau thời hạn, kiểm tra runtime DNS cache, resolver riêng hoặc cấu hình endpoint tĩnh. Không chỉ tăng TTL hoặc restart toàn bộ client mà chưa xác định lớp đang giữ kết quả cũ.

## 13. Công cụ chẩn đoán và cách đọc kết quả

Các công cụ dưới đây minh họa những phép kiểm tra phổ biến; cú pháp và khả năng có thể khác theo hệ điều hành.

```bash
# Truy vấn A/AAAA và TTL từ resolver mặc định
dig orders.internal.example A
dig orders.internal.example AAAA

# Hỏi một recursive resolver cụ thể
dig @192.0.2.53 orders.internal.example A

# Xem đường phân giải và các máy chủ liên quan (nếu được hỗ trợ)
dig +trace orders.internal.example

# Kiểm tra phân giải trên Windows
Resolve-DnsName orders.internal.example -Type A

# Kiểm tra kết nối TCP tới port dịch vụ
nc -vz 192.0.2.80 443

# Kiểm tra HTTP/TLS qua hostname và địa chỉ đích chỉ định
curl --resolve orders.internal.example:443:192.0.2.80 https://orders.internal.example/health
```

Các địa chỉ trong ví dụ là địa chỉ tài liệu minh họa. Dùng resolver, hostname và endpoint của môi trường thử nghiệm được cấp. `dig +trace` có thể không phản ánh cùng đường đi với client dùng recursive resolver nội bộ; `curl --resolve` bỏ qua DNS cho lần gọi đó và hữu ích để tách lỗi DNS khỏi lỗi kết nối tới một địa chỉ cụ thể.

Khi phân tích, lưu output cùng thời điểm và nguồn chạy lệnh. Một kết quả từ laptop quản trị không chứng minh pod, VM hoặc proxy trong subnet khác có cùng DNS view và network path.

## 14. Những sai lầm thường gặp

- **Coi TTL là thời gian failover:** cache runtime, serve-stale và kết nối hiện tại có thể kéo dài hơn TTL.
- **Chỉ kiểm tra authoritative DNS:** client có thể dùng recursive resolver, cache hoặc proxy khác.
- **Chỉ kiểm tra DNS query thành công:** địa chỉ trả về có thể không reachable qua NAT/firewall.
- **Coi timeout kết nối là DNS lỗi:** cần xác minh response code và địa chỉ được chọn trước khi mở kết nối.
- **Thay IP rồi tắt endpoint cũ ngay:** client cache hoặc connection pool có thể vẫn sử dụng endpoint cũ.
- **Quên negative caching:** NXDOMAIN cũ có thể tồn tại sau khi record đã được tạo.
- **Chỉ kiểm tra A record:** client có thể ưu tiên AAAA hoặc dùng CNAME/SRV.
- **Không kiểm tra DNS ở phía proxy:** proxy có thể tự resolve upstream và giữ cache riêng.
- **Không cập nhật firewall/allowlist:** DNS mới đúng nhưng địa chỉ mới bị chặn.
- **Không kiểm tra NAT state và return path:** SYN đi được nhưng phản hồi không về đúng client.
- **Chỉ nhìn load balancer VIP:** backend pool hoặc health check có thể chưa sẵn sàng.
- **Không theo dõi kết nối dài hạn:** DNS đổi không tự chuyển connection đã mở.
- **Gộp nhiều fault trong lần thử đầu:** khó xác định nguyên nhân và hiệu quả khắc phục.
- **Không đối soát request ghi:** retry trong lúc chuyển địa chỉ có thể tạo giao dịch trùng.

## 15. Quy trình kiểm thử DNS và thay đổi địa chỉ dịch vụ

1. **Xác định hành trình người dùng:** chọn chức năng, hostname, client group, resolver và endpoint cần kiểm tra.
2. **Vẽ đường đi:** xác định nơi resolve tên và các tầng NAT, firewall, proxy, load balancer trước backend.
3. **Định nghĩa SLI/SLO:** gồm resolution, address freshness, connection establishment và request success đầu cuối.
4. **Đo baseline:** ghi record, TTL, cache, connection pool, policy, backend health và tỷ lệ thành công.
5. **Chọn fault đơn lẻ:** NXDOMAIN, SERVFAIL, stale answer, thay A/AAAA/CNAME hoặc network path impairment.
6. **Thiết lập guardrail:** scope, thời hạn fault, kill switch, endpoint dự phòng và tiêu chí dừng.
7. **Tiêm lỗi/thay đổi record:** ghi run ID, timestamp, record version, resolver và địa chỉ được chọn.
8. **Quan sát từng tầng:** DNS response, connect, NAT/firewall, proxy, load balancer và backend.
9. **Đo hội tụ:** thời điểm client dùng địa chỉ mới, request cuối tới địa chỉ cũ, connection drain và user recovery.
10. **Đối soát và cleanup:** kiểm tra operation ID, gỡ fault, khôi phục policy/record và xác minh môi trường ổn định.
11. **Báo cáo:** nêu chênh lệch giữa TTL và recovery time, nhóm client còn stale, lỗi từng tầng và giới hạn phép đo.

Luồng tổng quát:

```mermaid
flowchart TD
    A[Chọn hostname và hành trình] --> B[Đo DNS, connection và backend baseline]
    B --> C[Định nghĩa SLI/SLO và guardrail]
    C --> D[Tiêm lỗi DNS hoặc thay đổi địa chỉ]
    D --> E[Theo dõi resolver và cache]
    E --> F[Kiểm tra NAT/firewall/proxy/load balancer]
    F --> G[Đo endpoint được chọn và user recovery]
    G --> H[Drain endpoint cũ và đối soát request]
    H --> I[Cleanup và báo cáo bằng chứng]
```

## 16. Tiêu chí hoàn tất và báo cáo

Một bài kiểm thử đáng tin cậy cần lưu:

- Hostname, record type, CNAME chain, authoritative zone và record version.
- TTL dương/âm, resolver, cache layer, response code và thời điểm quan sát.
- Client/runtime, subnet, region, address family và DNS transport.
- Địa chỉ client thực sự chọn và endpoint thực tế nhận request.
- Connection pool age, connect latency, TCP/TLS result và retry timeline.
- NAT mapping/port state, firewall decision, proxy upstream resolution và load balancer backend health.
- SLI/SLO resolution, connection và user-facing request; thời gian hội tụ và recovery.
- Request/operation ID, kết quả nghiệp vụ, duplicate/missing operation và trạng thái pending.
- Fault profile, scope, thời lượng, kill switch và cleanup verification.
- Giới hạn telemetry, client không quan sát được, cache policy chưa xác minh và giả định còn lại.

Trước khi kết luận, xác minh DNS answer đúng tại các resolver/client đại diện, client thực sự sử dụng địa chỉ mong đợi, đường NAT/firewall/proxy/load balancer cho phép kết nối, backend nhận request và thao tác nghiệp vụ hoàn tất đúng. Nếu chỉ có bằng chứng authoritative record đã đổi, chưa thể kết luận mọi client đã hội tụ. Nếu DNS đúng nhưng TCP/TLS thất bại, tiếp tục điều tra network path thay vì ghi lỗi DNS chung chung.

DNS lỗi, kết quả cũ và thay đổi địa chỉ dịch vụ ảnh hưởng đến độ tin cậy ở nhiều lớp. Khi đo từ resolver đến kết nối và backend, kiểm tra cache/TTL cùng thời gian sống của connection, và đưa NAT, firewall, proxy, load balancer vào đường quan sát, nhóm có thể phân biệt lỗi phân giải với lỗi truyền tải, kiểm soát quá trình cutover và chứng minh dịch vụ đã phục hồi từ góc nhìn người dùng.
