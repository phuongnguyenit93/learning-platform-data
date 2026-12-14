# Bảo vệ DNS và đường phân giải tên trong container

## 1. Vì sao DNS là một phần của bảo mật container?

Container thường giao tiếp với API, cơ sở dữ liệu, registry, service trong Kubernetes và dịch vụ Internet bằng **tên** thay vì địa chỉ IP cố định. Khi ứng dụng gọi **https://payments.example.com**, hệ thống phải xác định IP nào tương ứng với tên đó. Nếu luồng phân giải tên bị chiếm quyền, cấu hình sai hoặc đi đến resolver không được phép, container có thể kết nối sai đích, rò rỉ tên nội bộ, tải dependency giả mạo hoặc mất khả năng liên lạc.

Một cấu hình network tưởng như nhỏ có thể gây sự cố lớn:

- Pod production dùng resolver công cộng, gửi các tên nội bộ như **db.prod.svc.cluster.local** ra ngoài.
- Container tin IP nhận được từ DNS mà không xác minh TLS server identity.
- Một NetworkPolicy chỉ cho DNS UDP/53 nhưng ứng dụng kết nối DNS khác qua TCP/53 hoặc DNS-over-HTTPS (DoH) trên cổng 443.
- CoreDNS ngừng hoạt động; các Pod mới không tìm được Service dù ứng dụng và Service vẫn chạy.
- Search domain và **ndots** khiến một tên ngoài được thử như nhiều tên nội bộ, làm tăng độ trễ và lưu lượng truy vấn.

Bài học **Bảo vệ DNS và đường phân giải tên trong container** thuộc chương **Mạng container** của module **DEVSECOPS_CONTAINER_SECURITY**. Kiểm soát DNS kết nối trực tiếp với các lớp bảo vệ khác: image được ký và quét, secrets được cấp quyền tối thiểu, registry đáng tin, NetworkPolicy cho Pod, hạn chế đặc quyền runtime, giám sát và ứng phó sự cố.

**Sau bài học, bạn có thể:**

1. Mô tả chuỗi phân giải tên từ ứng dụng qua **/etc/hosts**, **/etc/nsswitch.conf**, **/etc/resolv.conf**, DNS stub, Docker embedded DNS hoặc Kubernetes CoreDNS.
2. Cấu hình và kiểm tra DNS trong Docker user-defined network và các chế độ **dnsPolicy**/**dnsConfig** ở Kubernetes.
3. Nhận diện rủi ro spoofing, poisoning, exfiltration, DNS tunneling, search-domain leakage, DoH bypass và sự cố upstream.
4. Chọn biện pháp phòng vệ theo lớp: resolver tin cậy, egress control, TLS/service identity, policy cho workload, log và metric.
5. Viết NetworkPolicy chặn egress mặc định nhưng cho phép UDP/TCP 53 đến CoreDNS phù hợp với CNI thực tế.
6. Thực hiện hai lab có phép thử âm/dương, thu thập bằng chứng và lập runbook khi DNS bất thường.

**Giới hạn:** Cấu hình chính xác phụ thuộc Docker Engine/BuildKit, containerd, phiên bản Kubernetes, CNI, CoreDNS và cách tổ chức triển khai NodeLocal DNSCache. Luôn kiểm tra cấu hình thật trong môi trường test trước khi áp dụng vào cluster production.

## 2. DNS hoạt động như thế nào bên trong container?

### 2.1. Từ tên dịch vụ tới kết nối mạng

Một ứng dụng không nhất thiết truy vấn DNS trực tiếp. Với nhiều chương trình Linux, thư viện hệ thống dùng một chuỗi dịch vụ phân giải tên (NSS). Cấu hình có thể tìm trong **/etc/hosts** trước rồi mới gọi DNS. Thứ tự phụ thuộc OS, libc và **/etc/nsswitch.conf**; Alpine/musl, BusyBox và các chương trình dùng resolver riêng có thể hành xử khác glibc.

~~~mermaid
flowchart TD
    A["Ứng dụng: kết nối db.service"] --> B["Name resolution API / libc / resolver trong app"]
    B --> C["/etc/hosts hoặc nguồn NSS khác"]
    C -->|"Không tìm thấy"| D["/etc/resolv.conf: nameserver, search, options"]
    D --> E["Resolver trong mạng container"]
    E --> F["Docker embedded DNS / CoreDNS / NodeLocal cache"]
    F --> G["DNS nội bộ hoặc upstream được phép"]
    G --> H["A/AAAA/CNAME/SRV và dữ liệu trả về"]
    H --> I["Ứng dụng kết nối IP và xác minh danh tính dịch vụ"]
~~~

**DNS chỉ giải quyết tên và thông tin địa chỉ.** DNS không mặc nhiên chứng minh server đích là dịch vụ đáng tin. Với HTTPS, ứng dụng còn phải xác minh chain chứng thư, hostname/SNI và các điều kiện TLS; với mTLS phải xác minh danh tính máy chủ/máy khách. Không bỏ kiểm tra TLS vì “đã dùng DNS nội bộ”.

### 2.2. Ba file thường thấy

| File | Vai trò | Điểm kiểm tra |
| --- | --- | --- |
| **/etc/hosts** | Ánh xạ tên trực tiếp sang IP cho một số API phân giải | Không đặt thông tin mâu thuẫn hoặc alias trỏ nhầm nguồn |
| **/etc/nsswitch.conf** | Quy định thứ tự tra cứu hosts của hệ thống hỗ trợ NSS | Đánh giá khác biệt glibc/musl và ứng dụng có resolver riêng |
| **/etc/resolv.conf** | Khai báo DNS nameserver, search domains, options | Resolver có được phép? Search path có làm lộ tên nội bộ? |

Ví dụ cấu hình resolver trong một Pod Kubernetes (chỉ minh họa; IP và cluster domain thay đổi theo cluster):

~~~text
nameserver 10.96.0.10
search payments.svc.cluster.local svc.cluster.local cluster.local
options ndots:5
~~~

**10.96.0.10 không phải DNS IP mặc định cho mọi cluster.** Cần đọc cấu hình thực tế. Container có thể dùng **127.0.0.11** trên Docker user-defined network, hoặc địa chỉ local của NodeLocal DNSCache nếu cluster bật cơ chế này.

### 2.3. Record DNS thường gặp

| Record | Chức năng | Tình huống |
| --- | --- | --- |
| **A** | Tên tới IPv4 | Service API, registry |
| **AAAA** | Tên tới IPv6 | Cluster dual-stack |
| **CNAME** | Tên bí danh đến tên khác | Endpoint qua DNS alias |
| **SRV** | Tên dịch vụ cùng port/protocol trong một số cơ chế discovery | Headless Service hoặc app dùng SRV |
| **PTR** | Reverse DNS IP đến tên | Quan sát/log, không phải bằng chứng identity |
| **TXT** | Metadata DNS, tùy ứng dụng/protocol | Kiểm tra domain, chính sách xác thực khác |

Ứng dụng có thể dùng A/AAAA cùng Happy Eyeballs, hoặc cơ chế discovery riêng; không được giả định một tên chỉ trả một IP. Trong Kubernetes, Service có thể có nhiều endpoint; headless Service có thể trả nhiều địa chỉ Pod. Giải pháp bảo mật phải xét cả IPv4, IPv6 và các địa chỉ được trả về.

### 2.4. Search domains, ndots và rủi ro rò rỉ

Giả sử file resolver có:

~~~text
search frontend.svc.cluster.local svc.cluster.local cluster.local
options ndots:5
~~~

Tên **api.vendor.example** chỉ có hai dấu chấm, ít hơn **ndots:5**; resolver phổ biến có thể thử các tổ hợp thêm search suffix trước khi hỏi tên ngoài. Điều này gây thêm truy vấn, tăng latency, có thể lộ tên dịch vụ hoặc domain ngoài vào hạ tầng DNS nội bộ. Cách xử lý phụ thuộc resolver, cache, thư viện và ứng dụng; không suy luận thứ tự tuyệt đối từ một lệnh **nslookup**.

Khi cần một FQDN tuyệt đối, dấu chấm cuối **api.vendor.example.** có thể ngăn search suffix trong nhiều resolver. Chỉ chỉnh **ndots** khi đã đo tác động tới tên Service viết ngắn và các ứng dụng hiện hữu.

**Thử nghiệm cần phân biệt:** **getent hosts** đi qua NSS trên hệ thống hỗ trợ, còn **dig/nslookup** thường gọi DNS theo cơ chế riêng và có thể không phản ánh thứ tự **/etc/hosts**. Kết quả khác nhau không nhất thiết là lỗi CoreDNS.

## 3. Threat model: kẻ tấn công có thể lợi dụng DNS ra sao?

| Mối đe dọa | Kịch bản | Ảnh hưởng | Kiểm soát |
| --- | --- | --- | --- |
| Resolver không được phép | Pod đặt nameserver công cộng | Rò rỉ tên nội bộ, bypass logging | Hạn nameserver, egress policy, policy Pod |
| DNS spoofing/cache poisoning | Trả IP hoặc record giả | Kết nối sai dịch vụ, tải mã không tin | Resolver đáng tin, DNSSEC phù hợp, TLS/service identity |
| DNS tunneling/exfiltration | Dữ liệu mã hóa trong subdomain gửi tới domain kẻ tấn công | Thất thoát dữ liệu qua kênh DNS | Egress restrictions, phát hiện truy vấn bất thường, phân tích domain |
| Search-domain leakage | Tên bên ngoài bị thêm suffix nội bộ hoặc ngược lại | Tiết lộ tên nội bộ, request thừa | Rà soát search/ndots và forward zones |
| DoH/DoT bypass | Ứng dụng tự truy vấn 443/853 | Vượt chính sách chỉ quan sát port 53 | Egress proxy, allowlist endpoint, ứng dụng được quản lý |
| DNS rebinding hoặc trỏ IP nội bộ | Domain ngoài đổi từ public IP sang private IP | SSRF và truy cập dịch vụ nội bộ | Egress IP/range policy, HTTP/TLS policy, chống SSRF ở ứng dụng |
| CoreDNS bị tấn công | Kẻ tấn công sửa Corefile/image/quyền | Ảnh hưởng phân giải cả cluster | RBAC, config review, ký image, NetworkPolicy, audit |
| Resolver mất khả dụng | CoreDNS quá tải, upstream lỗi, loop | Timeout, giảm khả năng kết nối | HA, cache, resource limits, metric, runbook |
| Tên trùng/alias bị chiếm | Service name hoặc Docker network alias bị gán nhầm | Kết nối sai workload | Quyền tạo Service/Pod/alias và namespace isolation |
| Lộ dữ liệu qua DNS logs | Log toàn bộ query, client identity | Rò tên nội bộ/dữ liệu nhạy cảm | Giới hạn quyền xem, lọc, retention và không log payload nhạy cảm |

**Không coi tên DNS là cơ chế ủy quyền.** Service tên **database** trong Docker hoặc **db.prod.svc.cluster.local** trong Kubernetes chỉ là địa chỉ discovery. Tiến trình nào được phép kết nối và được cấp quyền dữ liệu phải dựa vào NetworkPolicy, ServiceAccount/RBAC khi thích hợp, TLS/mTLS, token hoặc cơ chế ứng dụng.

## 4. Docker: DNS nội bộ và đường forward tới upstream

### 4.1. Default bridge khác user-defined network

Với Docker Engine:

- **Default bridge** có cơ chế phân giải khác và thường không tự cấp discovery bằng tên giữa các container như một user-defined bridge; legacy links là cơ chế cũ không nên dùng làm mô hình service discovery mới.
- **User-defined bridge** thường cung cấp **Docker embedded DNS** ở **127.0.0.11** trong container. Nó phân giải tên container/network alias cùng mạng, rồi forward các tên ngoài theo cấu hình DNS của Docker host/daemon.
- **Docker Compose** trên mạng riêng cho project cho phép dịch vụ tìm nhau theo tên service, nhưng tên này chỉ hợp lệ trong phạm vi mạng tương ứng.
- **--network host** (khi runtime hỗ trợ) bỏ network namespace riêng, thay đổi ranh giới DNS và khả năng quan sát; không dùng như giải pháp mặc định khi DNS gặp lỗi.

**127.0.0.11** là địa chỉ embedded resolver **bên trong namespace mạng của container**, không phải một resolver công cộng cần mở egress và không nhất thiết xuất hiện trong mọi chế độ mạng.

Ví dụ kiểm tra:

~~~bash
docker run --rm --network bridge busybox:1.36 \
  sh -c 'cat /etc/resolv.conf'

# Sau khi đã tạo user-defined network:
docker run --rm --network dns-sec-net-006 busybox:1.36 \
  sh -c 'cat /etc/resolv.conf'
~~~

Các lệnh trên chỉ minh họa; câu lệnh thứ hai cần mạng **dns-sec-net-006** được tạo trước trong lab mục 8. Không đưa ra kết luận chỉ từ file nameserver: Docker có thể quản lý upstream riêng sau embedded DNS.

### 4.2. Cấu hình DNS của Docker

Docker có các tùy chọn theo container:

~~~bash
# Cú pháp minh họa: chỉ dùng IP resolver nội bộ đã được phê duyệt.
docker run --rm \
  --dns 10.20.0.53 \
  --dns-search corp.example \
  --dns-opt ndots:2 \
  busybox:1.36 \
  sh -c 'cat /etc/resolv.conf'
~~~

**10.20.0.53** và **corp.example** là ví dụ, không phải DNS thực tế. Trên user-defined network, file **/etc/resolv.conf** có thể vẫn cho thấy **127.0.0.11** vì Docker embedded resolver forward tới upstream đã cấu hình. Dùng IP resolver công cộng trong lệnh **--dns** có thể bỏ qua split-horizon/internal DNS và chính sách audit của tổ chức.

Ở cấp daemon, Docker Engine cũng có thể nhận cấu hình DNS mặc định qua daemon settings, nhưng thay đổi ảnh hưởng nhiều container; phải thử trên staging và xem tài liệu bản Docker đang dùng.

### 4.3. Quyền quản lý mạng và alias

Tên container/network alias có thể được phân giải bởi container có mặt cùng user-defined network. Nếu người dùng hoặc hệ thống CI có quyền tạo và kết nối container vào mạng ứng dụng, họ có thể bổ sung endpoint hoặc alias gây nhầm lẫn. Do đó:

1. Không cho tác vụ không tin cậy quyền điều khiển Docker daemon hoặc Docker socket của host.
2. Tách mạng theo ứng dụng, môi trường và mức độ tin cậy.
3. Giới hạn quyền tạo container, quyền attach network, quyền đổi alias và quyền publish port.
4. Xác minh endpoint dịch vụ bằng TLS/mTLS và identity ứng dụng, kể cả khi tên DNS phân giải thành công.
5. Giữ image base, registry và đường tải dependency trong chính sách chuỗi cung ứng của module.

## 5. Kubernetes: từ Pod tới CoreDNS và upstream

Kubernetes thường cung cấp DNS service trong **kube-system**, được vận hành bằng **CoreDNS**; Service có thể mang tên **kube-dns** để tương thích với công cụ cũ. Kubelet cấu hình resolver cho Pod tùy **dnsPolicy**, **dnsConfig**, node và cluster domain.

~~~mermaid
flowchart LR
    APP["Pod ứng dụng"] --> RES["/etc/resolv.conf"]
    RES -->|DNS/53| CDNS["kube-dns Service / CoreDNS Pods"]
    CDNS -->|Tên *.svc.cluster.local| API["Kubernetes Service / Endpoint records"]
    CDNS -->|Tên ngoài| UP["Upstream resolver được quản lý"]
    APP -->|Khi bật NodeLocal DNSCache| NL["NodeLocal cache"]
    NL --> CDNS
    NL --> UP
~~~

Sơ đồ mô tả các đường phổ biến, không phải cấu hình duy nhất. NodeLocal DNSCache nếu được bật có thể thay đổi nameserver trong Pod, địa chỉ local và cách forward. CoreDNS có thể chuyển tiếp truy vấn tới resolver của node hoặc resolver doanh nghiệp tùy Corefile.

### 5.1. Tên Service

Nếu cluster dùng domain mặc định **cluster.local**, Service **payments** trong namespace **shop** có thể dùng:

~~~text
payments
payments.shop
payments.shop.svc
payments.shop.svc.cluster.local
payments.shop.svc.cluster.local.
~~~

Không phải tên nào cũng hoạt động giống nhau ở mọi namespace: tên ngắn phụ thuộc search list của Pod. Hình thức đầy đủ **payments.shop.svc.cluster.local.** (dấu chấm cuối) thường là FQDN tuyệt đối. Cluster domain có thể được cấu hình khác **cluster.local**, vì vậy nên kiểm tra thực tế, không hardcode trên mọi cluster.

**Headless Service** có thể trả nhiều địa chỉ Pod thay vì ClusterIP. Application resolver và retry logic phải chịu được IP thay đổi, nhiều record và TTL.

### 5.2. dnsPolicy và dnsConfig

| dnsPolicy | Tác dụng khái quát | Khi phù hợp |
| --- | --- | --- |
| **ClusterFirst** | Ưu tiên cluster DNS cho tên trong cluster; tên ngoài được forward theo cấu hình | Mặc định thường dùng cho Pod bình thường |
| **Default** | Kế thừa cấu hình DNS của node thông qua kubelet | Ngoại lệ đã được đánh giá; có thể không phân giải Service Kubernetes |
| **ClusterFirstWithHostNet** | Hỗ trợ cluster DNS cho Pod có **hostNetwork: true** | Workload hostNetwork thật sự cần, có review |
| **None** | Tự cung cấp cấu hình DNS qua **dnsConfig** | Workload chuyên biệt, kiểm soát resolver riêng |

Cấu hình **None** cần đủ **dnsConfig.nameservers**, và các search/options phải được thiết kế đúng. Nếu chỉ định DNS công cộng, Pod có thể mất phân giải Service nội bộ hoặc làm lộ tên nội bộ.

Ví dụ giảm số lần tìm search suffix mà vẫn dùng ClusterFirst:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: dns-config-example
spec:
  dnsPolicy: ClusterFirst
  dnsConfig:
    options:
      - name: ndots
        value: "2"
  containers:
    - name: demo
      image: busybox:1.36
      command: ["sleep", "3600"]
~~~

Đoạn trên là ví dụ riêng, không phải đề xuất thay đổi mọi Pod. **ndots:2** có thể giảm một số truy vấn khi dùng tên ngoài nhưng ảnh hưởng tên ngắn nội bộ và hành vi DNS theo resolver. Đo trong môi trường test trước khi chuẩn hóa. Production cần bổ sung resource requests/limits, securityContext, image digest và các policy khác.

### 5.3. hostNetwork và DNS

Pod dùng **hostNetwork: true** có ranh giới mạng khác Pod thông thường. Nếu Pod đó cần DNS Service trong cluster, **ClusterFirstWithHostNet** là chính sách phù hợp hơn khi được hỗ trợ. Không bật **hostNetwork** chỉ để xử lý sự cố DNS; nó mở thêm truy cập vào network namespace của node và gây phức tạp cho isolation.

### 5.4. NodeLocal DNSCache

NodeLocal DNSCache chạy resolver/cache gần Pod/node, có thể giảm latency và số request tới CoreDNS tập trung. Tuy nhiên:

- Địa chỉ DNS có thể là link-local (ví dụ triển khai sử dụng **169.254.20.10**) hoặc địa chỉ khác do cluster quyết định.
- Một NetworkPolicy chỉ cho phép egress tới Pod CoreDNS có thể **không** khớp đường đi tới NodeLocal DNSCache.
- Cơ chế DNS capture, iptables/IPVS, CNI và việc xử lý địa chỉ link-local khác nhau theo hạ tầng.
- NodeLocal cache cần theo dõi health, resource và cấu hình forward; nó cũng là một điểm có thể gặp sự cố.

Luôn nhìn **/etc/resolv.conf** của Pod thật, DNS Service IP, node runtime và metric trước khi viết rule egress DNS.

## 6. Nguyên tắc bảo vệ DNS theo lớp

### 6.1. Resolver được tin và phân vùng tin cậy

Quy định rõ resolver nào được Pod/runner dùng; resolver đó forward các domain công cộng đến upstream nào và các zone nội bộ đến đâu. Với split-horizon DNS, cùng một tên có thể trả lời khác nhau tùy môi trường; phải kiểm tra ứng dụng không vô tình hỏi public DNS cho zone nội bộ.

**Cần phân tách quyền:**

- Developer không mặc nhiên được sửa CoreDNS ConfigMap ở kube-system.
- Chỉ nhóm platform DNS được phép thay upstream, Corefile, namespace label và policy có thể ảnh hưởng toàn cluster.
- Pod ứng dụng không cần quyền điều khiển node, sửa DNS Service hoặc thay iptables.
- Hạn chế quyền của CI và admission controller để tránh một thay đổi DNS nhỏ trở thành thay đổi cluster-wide không kiểm duyệt.

### 6.2. Tính toàn vẹn và danh tính dịch vụ

DNS query thành công không chứng minh đích an toàn. Khi kết nối tới registry, API hoặc database, yêu cầu ứng dụng kiểm tra TLS server certificate/hostname. Với mTLS hoặc service mesh, dùng service identity gắn với policy truy cập; DNS chỉ cung cấp địa chỉ để thử kết nối.

**DNSSEC** có thể bảo vệ tính xác thực của một số DNS record khi zone được ký và resolver thực sự xác minh chuỗi tin cậy. Nó **không tự mã hóa truy vấn DNS**, không hoạt động tự động cho mọi record nội bộ của Kubernetes và không bảo đảm server ở IP trả lời là đáng tin cho ứng dụng. Không được nói “đã có DNSSEC là khỏi cần TLS”.

**DNS-over-TLS (DoT)** và **DNS-over-HTTPS (DoH)** có thể mã hóa lưu lượng giữa client và resolver phù hợp. Tuy nhiên, chúng cũng có thể trở thành đường bypass nếu app tự chọn resolver ngoài. Quyết định dùng DoT/DoH phải đi kèm trust policy, egress proxy, certificate validation, log và quyền sử dụng.

### 6.3. Egress policy kiểm soát đường DNS

Một chính sách egress an toàn thường gồm:

1. Default-deny cho Pod cần bảo vệ.
2. Cho phép DNS đến **đúng** resolver được quản lý (UDP và TCP port 53, hoặc phương thức/kênh khác nếu kiến trúc yêu cầu).
3. Cho phép traffic ứng dụng tới endpoint nghiệp vụ rõ ràng, không tự mở mọi cổng chỉ để DNS “chạy được”.
4. Giới hạn TCP/443, UDP/443 và TCP/853 tới endpoint ngoài không được phép nếu threat model bao gồm DoH/DoT/quic bypass.
5. Kết hợp firewall/VPC/egress gateway, bởi Kubernetes NetworkPolicy chuẩn chỉ xử lý L3/L4 và **không** mặc định có điều kiện FQDN.
6. Xác minh thật bằng lưu lượng và log, không chỉ xem YAML policy.

**DNS dùng cả UDP/53 và TCP/53.** TCP được dùng khi phản hồi lớn, bị truncated hoặc theo cách resolver lựa chọn. Chỉ mở UDP có thể khiến một số truy vấn lỗi không ổn định.

### 6.4. Bảo vệ CoreDNS như một workload quan trọng

- Chạy CoreDNS từ image đã phê duyệt, pin version/digest theo chính sách, quét lỗ hổng và theo dõi advisory.
- Hạn quyền RBAC của ServiceAccount, chỉ cấp đọc thông tin cần để phục vụ DNS; kiểm tra quyền sửa Corefile và Deployment.
- Giới hạn Pod securityContext, capabilities, đặc quyền node, syscalls và mount.
- Dùng nhiều replica theo tải/availability, anti-affinity/topology spreading khi hạ tầng cho phép.
- Bật readiness/liveness/metrics theo cách sản phẩm hỗ trợ và theo dõi timeout, SERVFAIL, NXDOMAIN, upstream latency.
- Có quy trình review Corefile, thay đổi có rollback; tránh recursion/forward loop với DNS stub của node.
- Giới hạn query logging vì tên domain có thể chứa dữ liệu nhạy cảm.
- Giữ kết nối upstream theo egress allowlist và khả năng giám sát.

## 7. Kiểm tra hiện trạng Kubernetes trước khi sửa DNS

Các lệnh sau dành cho người quản trị có quyền đọc. Không tự động sửa namespace kube-system hoặc CoreDNS trong môi trường production.

~~~bash
# Kiểm tra DNS Service; nhiều cluster đặt tên Service là kube-dns.
kubectl -n kube-system get svc kube-dns -o wide

# Xem CoreDNS Pod/Deployment và các label thực tế.
kubectl -n kube-system get pods --show-labels
kubectl -n kube-system get deployments

# Kiểm tra endpoint của DNS Service trên cluster hỗ trợ EndpointSlice.
kubectl -n kube-system get endpointslices \
  -l kubernetes.io/service-name=kube-dns

# Chỉ đọc cấu hình khi bạn được cấp quyền audit.
kubectl -n kube-system get configmap coredns -o yaml
~~~

**Kết quả phải được diễn giải theo cluster đang dùng.** Một số cluster đổi tên Service, không dùng CoreDNS mặc định hoặc dùng DNS do nền tảng quản lý. Nếu **kube-dns** không tồn tại, cần xác minh thành phần DNS thực tế, không xóa/tạo lại Service vội vàng.

Trong Pod mẫu:

~~~bash
kubectl -n default exec POD_NAME -- cat /etc/resolv.conf
kubectl -n default exec POD_NAME -- cat /etc/hosts
~~~

**POD_NAME** phải thay bằng tên Pod đang chạy có quyền exec. Nếu image distroless không có **cat**, hãy dùng Pod debug được cho phép trong cùng namespace/network policy hoặc ephemeral debug container đã qua review. Không thay image production hay cấp privileged chỉ để xem file.

### 7.1. Đọc Corefile với tư duy bảo mật

Một fragment CoreDNS cho zone nội bộ có thể trông như sau:

~~~text
corp.example:53 {
    errors
    cache 30
    forward . 10.20.0.53
}
~~~

Đây là **minh họa khái niệm**, không phải Corefile đủ để thay thế ConfigMap của cluster. **10.20.0.53** phải là resolver nội bộ đã được xác minh; cấu hình **forward**, **cache**, **kubernetes** plugin và thứ tự server block phải nhất quán. Nếu DNS của node trỏ ngược về CoreDNS trong khi CoreDNS lại forward tới file resolver của node, có thể tạo **DNS loop** và lỗi hàng loạt.

Việc tăng cache TTL có thể giảm upstream request nhưng làm kéo dài thời gian trả dữ liệu đã đổi trong khoảng TTL. Cân bằng dựa trên dịch vụ, SLO và đặc tính record, không dùng một TTL tùy tiện cho mọi zone.

## 8. Lab A — Docker: DNS chỉ trong mạng được phép

**Mục tiêu:** Chứng minh Docker embedded DNS phân giải tên trong cùng user-defined network, và tên đó không mặc nhiên được phát hiện qua một mạng riêng khác. Bài lab không sử dụng dữ liệu thật hay registry nội bộ.

**Điều kiện:** Docker Engine đang chạy, quyền tạo/xóa network riêng và kéo image **busybox:1.36**. Các tên **dns-sec-net-006**, **dns-sec-other-006**, **api-dns-006** được dành riêng cho lab. Nếu các tên đã tồn tại và không chắc thuộc lab của mình, hãy chọn tên khác, không xóa của người khác.

### 8.1. Tạo hai mạng độc lập

~~~bash
docker network create dns-sec-net-006
docker network create dns-sec-other-006

# Một container giả làm dịch vụ; chỉ kết nối mạng thứ nhất.
docker run -d \
  --name api-dns-006 \
  --network dns-sec-net-006 \
  busybox:1.36 \
  sh -c 'sleep 3600'
~~~

Đây là các bridge network user-defined. **Không publish port** ra host, không mount Docker socket và không cấp quyền privileged.

### 8.2. Positive test: cùng network

~~~bash
docker run --rm \
  --network dns-sec-net-006 \
  busybox:1.36 \
  sh -c 'cat /etc/resolv.conf; nslookup api-dns-006'
~~~

**Kỳ vọng:** Trong nhiều Docker Engine trên Linux, **nameserver 127.0.0.11** được hiển thị, **api-dns-006** phân giải thành IP của container ở mạng tương ứng. Đây là kiểm tra service discovery nội bộ, **chưa** chứng minh ứng dụng đã xác thực peer.

Kiểm tra từ phía Docker Engine:

~~~bash
docker network inspect dns-sec-net-006
docker inspect api-dns-006
~~~

Xem tên network, container endpoints, IP và alias. Đối chiếu IP trong kết quả **nslookup** với endpoint Docker cấp.

### 8.3. Negative test: một network khác

~~~bash
docker run --rm \
  --network dns-sec-other-006 \
  busybox:1.36 \
  sh -c 'nslookup api-dns-006'
~~~

**Kỳ vọng:** Tên nội bộ **api-dns-006** không được DNS của mạng thứ hai tự động phân giải; thường nhận NXDOMAIN hoặc lỗi không tìm thấy tên. Kết quả cụ thể có thể phụ thuộc DNS upstream và một sự trùng tên ngoài ý muốn. Nếu resolve được, kiểm tra alias, các network container đang tham gia, nguồn DNS upstream và quyền cấu hình Docker.

**Bài học:** Tách mạng giúp giới hạn discovery/connectivity, nhưng không nên dùng “không resolve được tên” làm bằng chứng duy nhất về chặn truy cập. Cần kiểm tra thực tế kết nối IP và network policy/firewall tương ứng.

### 8.4. Cô lập egress hoàn toàn

~~~bash
# Mạng none không có đường truyền thông mạng thông thường.
docker run --rm \
  --network none \
  busybox:1.36 \
  sh -c 'cat /etc/resolv.conf; nslookup example.com'
~~~

**Kỳ vọng:** Không hoàn thành được DNS lookup qua mạng ra ngoài (có thể timeout hoặc báo không có nameserver khả dụng). Đây là phép thử âm để đối chiếu: ứng dụng thật thường cần egress có kiểm soát nên không thể luôn dùng network none.

### 8.5. Cleanup

~~~bash
docker rm -f api-dns-006
docker network rm dns-sec-net-006
docker network rm dns-sec-other-006
~~~

Chỉ cleanup nếu các tài nguyên là của lab và không còn container dùng chung. Nếu bước tạo ban đầu thất bại, không chạy cleanup theo tên chưa xác nhận. Không dùng **docker network prune** trên host dùng chung để dọn một lab nhỏ.

## 9. Lab B — Kubernetes: default-deny egress và chỉ mở DNS

Lab này cho thấy hai điều riêng biệt:

1. Từ Pod, DNS có thể bị chặn bởi NetworkPolicy.
2. Cho phép UDP/TCP 53 đến DNS endpoint hợp lệ giúp DNS hoạt động lại, **trong khi truy cập dịch vụ TCP khác vẫn bị chặn**.

**Yêu cầu trước khi lab:**

- Cluster test/staging có CNI thực thi **Kubernetes NetworkPolicy egress**; nếu không hỗ trợ, YAML có thể được chấp nhận nhưng traffic không bị chặn.
- Có quyền tạo namespace, Pod, Deployment, Service và NetworkPolicy trong môi trường lab.
- Xác nhận **DNS Service** ở **kube-system** và label của CoreDNS Pod; ví dụ dùng **k8s-app: kube-dns**, nhưng cluster của bạn có thể khác.
- Xác định Pod dùng cluster DNS Service IP hay **NodeLocal DNSCache**, bởi điều này ảnh hưởng tới policy.
- Chỉ thao tác namespace **dns-sec-lab-006** do mình tạo. Không sửa CoreDNS, kube-system, CNI hoặc chính sách production.

### 9.1. Chuẩn bị namespace và Pod client

~~~bash
kubectl create namespace dns-sec-lab-006
~~~

Lưu manifest ví dụ sau thành **dns-client.yml** trong thư mục lab riêng của bạn:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: dns-client
  namespace: dns-sec-lab-006
  labels:
    app: dns-client
spec:
  automountServiceAccountToken: false
  dnsPolicy: ClusterFirst
  securityContext:
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: client
      image: busybox:1.36
      command: ["sleep", "3600"]
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
~~~

**Bước chuẩn bị:** Ví dụ sử dụng image public với tag để lab ngắn gọn; production phải pin digest và tuân thủ image verification. Nếu Pod không chạy do policy của cluster, phân tích lý do admission/scheduling trước khi thay đổi quyền. Không bật privileged.

~~~bash
kubectl apply -f dns-client.yml
kubectl -n dns-sec-lab-006 wait --for=condition=Ready \
  pod/dns-client --timeout=90s

kubectl -n dns-sec-lab-006 exec dns-client -- cat /etc/resolv.conf

# Lúc chưa áp policy, tên Kubernetes nội bộ thường phân giải được.
kubectl -n dns-sec-lab-006 exec dns-client -- \
  nslookup kubernetes.default.svc.cluster.local
~~~

**Ghi lại** nameserver và search list trong Pod. Nếu có NodeLocal DNSCache, dừng lại và thiết kế policy theo kiến trúc đó; rule chọn CoreDNS Pod trong phần sau có thể không khớp traffic thực tế.

### 9.2. Tạo endpoint thử kết nối TCP trong cùng namespace

Dùng một dịch vụ test không chứa secret. Service **egress-target** cung cấp endpoint HTTP để phân biệt DNS lookup với kết nối ứng dụng.

~~~bash
kubectl -n dns-sec-lab-006 create deployment egress-target \
  --image=nginx:1.27-alpine

kubectl -n dns-sec-lab-006 expose deployment egress-target \
  --port=80 --target-port=80

kubectl -n dns-sec-lab-006 rollout status \
  deployment/egress-target --timeout=90s

# Trước NetworkPolicy, DNS và HTTP tới target đều có thể hoạt động.
kubectl -n dns-sec-lab-006 exec dns-client -- \
  nslookup egress-target.dns-sec-lab-006.svc.cluster.local

kubectl -n dns-sec-lab-006 exec dns-client -- \
  wget -q -T 3 -O /dev/null \
  http://egress-target.dns-sec-lab-006.svc.cluster.local
~~~

**Chỉ so sánh nếu baseline này PASS.** Nếu nginx không chạy hoặc DNS của cluster hỏng từ đầu, test egress không thể kết luận NetworkPolicy là nguyên nhân.

### 9.3. Áp default deny egress

Lưu thành **deny-egress.yml**:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: deny-egress
  namespace: dns-sec-lab-006
spec:
  podSelector:
    matchLabels:
      app: dns-client
  policyTypes:
    - Egress
  egress: []
~~~

~~~bash
kubectl apply -f deny-egress.yml
kubectl -n dns-sec-lab-006 get networkpolicy
~~~

Thử lại:

~~~bash
# Kỳ vọng DNS lookup thất bại hoặc timeout vì egress bị chặn.
kubectl -n dns-sec-lab-006 exec dns-client -- \
  nslookup kubernetes.default.svc.cluster.local

# Kết nối tới HTTP target cũng phải thất bại.
kubectl -n dns-sec-lab-006 exec dns-client -- \
  wget -q -T 3 -O /dev/null \
  http://egress-target.dns-sec-lab-006.svc.cluster.local
~~~

Lệnh trả exit khác 0 ở bước này là **kết quả negative test mong đợi**. Nếu DNS vẫn hoạt động, kiểm tra CNI có thực thi egress NetworkPolicy, endpoint DNS có đi qua host/node bypass policy hoặc NodeLocal DNSCache đang xử lý luồng khác; đừng vội tuyên bố policy đã bảo vệ.

### 9.4. Cho phép đúng DNS UDP/TCP 53

Chỉ tiếp tục khi đã xác nhận DNS Pod và namespace labels khớp. Trên nhiều cluster, CoreDNS Pod có label **k8s-app=kube-dns**, namespace **kube-system** có nhãn **kubernetes.io/metadata.name=kube-system**.

Lưu thành **allow-dns.yml**:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-dns-only
  namespace: dns-sec-lab-006
spec:
  podSelector:
    matchLabels:
      app: dns-client
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: kube-system
          podSelector:
            matchLabels:
              k8s-app: kube-dns
      ports:
        - protocol: UDP
          port: 53
        - protocol: TCP
          port: 53
~~~

~~~bash
kubectl apply -f allow-dns.yml

# DNS qua resolver được phép phải hoạt động lại khi CNI và DNS endpoint khớp.
kubectl -n dns-sec-lab-006 exec dns-client -- \
  nslookup kubernetes.default.svc.cluster.local

kubectl -n dns-sec-lab-006 exec dns-client -- \
  nslookup egress-target.dns-sec-lab-006.svc.cluster.local

# HTTP egress tới target vẫn phải bị chặn.
kubectl -n dns-sec-lab-006 exec dns-client -- \
  wget -q -T 3 -O /dev/null \
  http://egress-target.dns-sec-lab-006.svc.cluster.local
~~~

Kết quả mong đợi là **DNS PASS, kết nối HTTP FAIL**. Việc hai NetworkPolicy cùng chọn Pod là bình thường: các egress rule được kết hợp theo tính chất cộng quyền, nên **allow-dns-only** mở UDP/TCP 53 mà **deny-egress** vẫn giữ các đích/port khác bị chặn.

**Quan trọng:** Cấu hình trên là mẫu cho cluster có Pod CoreDNS được chọn bằng label trên. Ở một số CNI, thứ tự DNAT của Service ClusterIP và NetworkPolicy ảnh hưởng cách khớp địa chỉ Pod DNS; trên hệ thống dùng NodeLocal DNSCache, traffic đi tới địa chỉ local thay vì CoreDNS Pod. Nếu DNS không hoạt động dù label đúng, kiểm tra DNS packet path/CNI docs và thiết kế rule phù hợp, **không** mở **0.0.0.0/0:53** như cách sửa mặc định.

### 9.5. Kiểm chứng và cleanup

~~~bash
kubectl -n dns-sec-lab-006 describe networkpolicy deny-egress
kubectl -n dns-sec-lab-006 describe networkpolicy allow-dns-only
kubectl -n dns-sec-lab-006 get pod,svc,deploy,networkpolicy
~~~

Ghi lại kết quả baseline, default-deny, allow DNS, và HTTP denial. Có thể bổ sung packet/flow logs từ CNI để xác định đích DNS thực tế; không bắt packet production tràn lan hoặc thu thập payload DNS chứa dữ liệu nhạy cảm.

Khi đã xác nhận **dns-sec-lab-006** do mình tạo và không còn tài nguyên của nhóm khác:

~~~bash
kubectl delete namespace dns-sec-lab-006
~~~

Xóa namespace sẽ xóa các tài nguyên trong namespace đó, nên chỉ làm với namespace lab riêng đã kiểm tra owner. Không dùng script cleanup có wildcard trên nhiều namespace.

## 10. Một số trường hợp NetworkPolicy DNS dễ sai

### 10.1. Chỉ mở UDP mà bỏ TCP

DNS qua UDP phổ biến nhưng một số phản hồi lớn hoặc bị truncate cần TCP/53. Rule mở riêng UDP khiến **nslookup** với tên đơn giản thành công nhưng ứng dụng khác bị timeout. Kiểm tra cả UDP và TCP theo yêu cầu vận hành.

### 10.2. Chọn sai label hoặc namespace

Service tên **kube-dns** không đảm bảo Pod CoreDNS có label cố định trên mọi cluster. NetworkPolicy dùng **namespaceSelector** và **podSelector** trong *cùng một phần tử to* như mẫu sẽ chọn **Pod trong namespace đó**. Nếu tách thành hai phần tử riêng, policy có thể mở rộng lựa chọn ngoài ý muốn (OR), gây cấp quyền quá rộng.

### 10.3. Chọn Pod nhưng resolver thực là IP node-local

NodeLocal DNSCache có thể dùng hostNetwork/địa chỉ link-local; PodSelector tới CoreDNS không khớp luồng đầu tiên. Phải xác minh địa chỉ trong Pod **resolv.conf**, triển khai NodeLocal DNSCache và cách CNI thực thi egress tới node-local. Một số kiến trúc cần rule CIDR/host endpoint policy được kiểm soát, khác mẫu lab.

### 10.4. Chặn DNS xong tự mở toàn bộ TCP/443

Mở egress 443 đến Internet không giới hạn có thể cho phép ứng dụng dùng DoH tới resolver khác; tiêu chí “chỉ dùng CoreDNS” khi đó không được bảo đảm. Kubernetes NetworkPolicy chuẩn không lọc dựa theo FQDN/SNI hoặc payload DoH. Cần egress gateway/firewall, proxy cho HTTP/TLS và chính sách ứng dụng; nếu CNI có FQDN policy mở rộng, đánh giá giới hạn implementation riêng.

### 10.5. Tin NetworkPolicy có hiệu lực dù CNI không hỗ trợ

Kubernetes API có thể nhận một NetworkPolicy hợp lệ ngay cả khi dataplane thực tế không enforce. Phải làm **negative test** và quan sát flow log. Nếu negative test vẫn kết nối được, trạng thái “policy applied” chưa có ý nghĩa bảo mật.

### 10.6. Nhầm DNS failure với TCP failure

Một ứng dụng báo **connection timeout** có thể do tên không resolve được, DNS trả IP sai, Service không có endpoint, egress bị chặn hoặc TCP/TLS bị lỗi. Chẩn đoán từng lớp:

~~~text
DNS query thành công?
  ├─ Không → resolver, search domains, CoreDNS, upstream, NetworkPolicy/port 53
  └─ Có → IP trả về đúng và thuộc nguồn tin?
       ├─ Không → record, split-horizon, alias, cache, service/endpoints
       └─ Có → TCP/UDP egress, destination readiness, TLS identity, auth
~~~

## 11. DNS trong CI/build và chuỗi cung ứng image

Không chỉ Pod runtime mới dùng DNS. Docker build hoặc runner CI có thể resolve Git server, package registry, container registry và dịch vụ SBOM/scanning. Nếu tên **registry.example.com** bị chuyển tới endpoint giả, nguy cơ supply chain tăng lên kể cả image cuối có runtime policy tốt.

**Biện pháp:**

- Runner/buildkit dùng resolver nội bộ được cho phép; kiểm tra DNS policy riêng của builder (driver **docker**, **docker-container**, remote BuildKit có thể khác Docker daemon).
- Bảo vệ TLS/mTLS khi tải source, dependency và push image. Ghim digest, checksum và chữ ký nơi có hỗ trợ.
- Không mở DNS sang resolver công cộng chỉ để “sửa build lỗi” khi upstream nội bộ tạm ngừng; xác định nguyên nhân network/zone.
- Giới hạn egress runner tới Git/registry/pipeline endpoints được phép; cô lập build không tin cậy.
- Khi image được ký và SBOM được tạo, ghi digest và nguồn registry thật để giảm rủi ro thay tag hoặc resolver bị thay đổi.
- Nếu dùng mirror/pull-through cache, xác định client đã dùng mirror nào; DNS alias không tự thay thế xác minh chữ ký hoặc policy registry.

Docker **--network** trong **docker build** hoặc BuildKit **RUN --network** có thể thay đổi phạm vi network của bước build tùy driver/frontend. Chỉ dùng chế độ offline/none cho bước thực sự không cần tải dependency và xác minh dependency đã có từ nguồn tin cậy.

## 12. Monitoring, alerting và điều tra DNS

### 12.1. Tín hiệu cần theo dõi

| Chỉ số/tín hiệu | Ý nghĩa | Tình huống cảnh báo |
| --- | --- | --- |
| DNS query rate | Số truy vấn theo thời gian, source hoặc zone | Tăng đột biến so với baseline |
| Latency p95/p99 | Độ trễ resolver và upstream | App chậm vì resolver hoặc upstream |
| SERVFAIL / timeout | Resolver không trả lời hợp lệ | CoreDNS/upstream lỗi, network policy sai |
| NXDOMAIN ratio | Tên không tồn tại | Search suffix sai, domain generation, DNS tunneling |
| Cache hit/miss | Hiệu quả cache và tải upstream | Cache thay đổi, dữ liệu mới hoặc GC |
| Domain length/entropy | Dạng tên bất thường | Nghi vấn dữ liệu được mã hóa trong subdomain |
| Egress tới 53/853/443 | Kiểm tra resolver được phép và bypass | Query tới resolver không được phê duyệt |
| CoreDNS restarts / CPU / memory | Sức khỏe DNS server | Quá tải, OOM, config loop |
| Thay đổi Corefile và DNS Service | Kiểm soát cấu hình | Sửa trái phép hoặc thay đổi không theo change request |

Tên metric Prometheus của CoreDNS phụ thuộc phiên bản/plugin; phổ biến có nhóm metric DNS request, response, duration và forward. Không hardcode một tên metric chưa được xác minh trên cluster hiện tại.

### 12.2. Lệnh kiểm tra khi sự cố

~~~bash
# Xem trạng thái component DNS.
kubectl -n kube-system get pod,svc,deploy

# Nếu Deployment trên cluster thực sự tên coredns:
kubectl -n kube-system logs deployment/coredns --since=10m --tail=200

# Xem Corefile để phát hiện thay đổi (chỉ read-only).
kubectl -n kube-system get configmap coredns -o yaml

# Kiểm tra event Pod trong namespace cần điều tra.
kubectl -n dns-sec-lab-006 get events --sort-by=.lastTimestamp
~~~

Lệnh cuối chỉ áp dụng khi namespace lab còn tồn tại. Production cần dùng namespace/tên workload thực tế. Không bật CoreDNS query log toàn cluster không giới hạn: truy vấn DNS có thể chứa tên máy, tenant, hệ thống nội bộ hoặc payload của DNS tunneling.

### 12.3. Phân biệt kiểm tra DNS và kiểm tra ứng dụng

| Công cụ | Cung cấp bằng chứng gì? | Điều không tự chứng minh |
| --- | --- | --- |
| **cat /etc/resolv.conf** | Nameserver và search/options nhìn từ Pod | DNS server đang chạy hay policy egress đúng |
| **nslookup/dig** | DNS answer qua công cụ truy vấn | Thứ tự NSS của mọi ứng dụng, TLS identity |
| **getent hosts** | Phân giải qua NSS nơi hỗ trợ | Kết nối TCP/TLS thành công |
| **kubectl get svc/endpointslice** | Service và endpoint được Kubernetes quản lý | Node/dataplane cho phép kết nối |
| **kubectl describe networkpolicy** | Rule đã khai báo | CNI thực sự đang enforce |
| **CNI flow logs / egress logs** | Đường đi traffic được ghi nhận | Ứng dụng xác minh TLS hostname |
| **TLS client check** | Chain, hostname/SNI, identity theo policy | Record DNS toàn hệ thống không bị giả mạo |

Luôn ghi lại thời điểm, Pod ID, node, IP resolver, domain query, answer/rcode và policy liên quan. Không ghi raw Authorization header, token hoặc nội dung secret vào ticket.

## 13. Runbook khi DNS bị đầu độc, bị bypass hoặc bị gián đoạn

### Tình huống A — Nghi ngờ DNS spoofing/redirect

1. Xác định tên truy vấn, IP được trả, thời gian, Pod/node, resolver, nơi ứng dụng kết nối và TLS certificate mà ứng dụng nhận.
2. Kiểm tra DNS response qua resolver nội bộ tin cậy và đối chiếu record nguồn; không tự chuyển sang resolver công cộng chưa được phép.
3. Ngăn workload truy cập đích đáng ngờ bằng egress policy/proxy, và giữ lại bằng chứng theo quy trình sự cố.
4. Rà soát **/etc/hosts**, **resolv.conf**, Docker network alias, CoreDNS ConfigMap, Service/EndpointSlice và các thay đổi hạ tầng DNS.
5. Nếu credential đã gửi tới server giả, thu hồi/rotate theo phạm vi bị lộ; kiểm tra log ứng dụng và secrets.
6. Khôi phục record/config đáng tin, restart/reschedule thành phần cần thiết theo change process, test TLS và DNS trên node test.
7. Ghi kết luận về nguồn tấn công, đường bypass và bổ sung cảnh báo cho lần sau.

### Tình huống B — CoreDNS timeout/SERVFAIL trên diện rộng

1. Kiểm tra **kube-dns Service**, CoreDNS pods, readiness, restarts, CPU/memory và Deployment rollout.
2. Xác định sự cố chỉ xảy ra với tên **.svc** hay cả tên ngoài; nếu chỉ tên ngoài, kiểm tra upstream, egress, forwarding và DNS loop.
3. Kiểm tra tên resolver trong Pod, NodeLocal DNSCache nếu có và path mạng giữa Pod tới DNS.
4. Đối chiếu thời điểm thay đổi NetworkPolicy, Corefile, node resolv.conf, CNI hoặc firewall.
5. Khôi phục cấu hình ổn định hoặc scale/điều phối lại CoreDNS theo runbook; hạn chế rollback mù khi chưa biết nguyên nhân.
6. Kiểm chứng từ nhiều namespace/node, gồm truy vấn nội bộ và ngoại bộ, UDP/TCP nếu có công cụ test.
7. Xem lại SLO, capacity, cache và cảnh báo; tránh để DNS thành điểm lỗi đơn khi node tăng tải.

### Tình huống C — Phát hiện DNS tunneling

1. Xác định Pod/service account/namespace tạo tên domain dài, entropy cao hoặc tần suất bất thường.
2. Hạn egress tới resolver/domain đích theo chính sách, cô lập workload nghi ngờ và giữ lại log cần thiết.
3. Kiểm tra tiến trình trong container, image digest, thay đổi gần đây, token/secret có quyền truy cập và runtime events.
4. Xác định dữ liệu có thể bị rò; thu hồi credential nếu có dấu hiệu bị lộ.
5. Bổ sung rule egress, FQDN/proxy policy và detection theo baseline; tránh chặn bừa toàn bộ DNS của cluster.
6. Phục hồi workload từ image đã xác minh, tăng cường runtime security và theo dõi tái diễn.

**Cần phân biệt:** Query bất thường hoặc NXDOMAIN cao chưa đủ để kết luận có tunneling; có thể do ứng dụng tạo ID động, cấu hình search sai hoặc thử health check. Cần kết hợp network flow, process lineage và audit.

## 14. Checklist triển khai DNS bảo mật

### Thiết kế resolver và naming

- [ ] Đã xác định DNS path của Docker, BuildKit và từng Kubernetes node/CNI thực tế.
- [ ] **/etc/resolv.conf**, search domain, **ndots** và DNS IP được kiểm tra trên Pod thật.
- [ ] Resolver nội bộ và upstream được allowlist; split-horizon zone có chủ sở hữu.
- [ ] Không để Pod production tự ý sử dụng DNS công cộng hoặc ghi đè dnsPolicy không kiểm duyệt.
- [ ] Tên Service ngắn/FQDN, headless Service và cả IPv4/IPv6 đều được đánh giá.

### Egress và danh tính

- [ ] NetworkPolicy default-deny có kiểm thử âm thực tế.
- [ ] Rule DNS chỉ tới đích phù hợp, mở cả UDP/TCP 53 khi kiến trúc yêu cầu.
- [ ] Đã đánh giá NodeLocal DNSCache, DNAT/Service IP và hành vi CNI.
- [ ] Egress tới DoH/DoT tùy tiện được xử lý bằng proxy/firewall/policy bổ sung.
- [ ] Ứng dụng vẫn xác minh TLS/mTLS và token; không coi DNS answer là identity.
- [ ] Đã hạn quyền thay Docker network alias, CoreDNS ConfigMap và DNS Service.

### Khả dụng và quan sát

- [ ] CoreDNS/NodeLocal có capacity, replicas và health checks phù hợp.
- [ ] Có metric request, SERVFAIL, NXDOMAIN, latency, cache và saturation.
- [ ] Query logs được hạn quyền, thời hạn lưu và lọc dữ liệu nhạy cảm.
- [ ] Có SLO và runbook cho outage, poisoning, misconfiguration, tunneling.
- [ ] Các thay đổi resolver/Corefile/NetworkPolicy có review, staged rollout và rollback.
- [ ] Đã chạy positive/negative test từ nhiều namespace/node thay vì chỉ kiểm tra YAML.

## 15. Bài tập tình huống và tiêu chí nghiệm thu

**Bối cảnh:** Một ứng dụng gồm API, PostgreSQL và dịch vụ thanh toán chạy trên Kubernetes. CoreDNS hoạt động nhưng API thỉnh thoảng timeout khi gọi **payments.example.net**. Một developer đề xuất thay resolver Pod thành **8.8.8.8**; một developer khác đề xuất mở egress **0.0.0.0/0:53** cho mọi Pod. Trong cluster có NodeLocal DNSCache và các Pod production đang có **ndots:5**.

**Nhiệm vụ:**

1. Vẽ lại DNS path từ API Pod → NodeLocal DNSCache → CoreDNS/upstream.
2. Thu thập **resolv.conf**, kube-dns Service IP, NodeLocal IP, CoreDNS ConfigMap và log thời gian timeout.
3. Tách lỗi DNS lookup, egress TCP/TLS và timeout ứng dụng bằng các phép đo độc lập.
4. Kiểm tra hậu quả của **ndots:5** với FQDN ngoài và tên Service nội bộ; đề xuất thay đổi có thử nghiệm.
5. Thiết kế NetworkPolicy chỉ cho resolver thực tế và ứng dụng đi đến endpoint thanh toán hợp lệ.
6. Đề xuất kiểm soát DoH/DoT bypass; giải thích vì sao NetworkPolicy L3/L4 không đủ.
7. Đề xuất cách phát hiện DNS tunneling và xử lý sự cố nếu truy vấn bất thường xuất hiện.
8. Trình bày lộ trình staged rollout, positive/negative tests và rollback nếu cấu hình DNS mới gây lỗi.

### Rubric nghiệm thu

| Tiêu chí | Bằng chứng cần nộp |
| --- | --- |
| Sơ đồ đúng thực tế | Có nguồn DNS ở Pod và NodeLocal/CoreDNS path |
| Phân biệt lớp lỗi | Bảng DNS answer, TCP connectivity, TLS identity và app latency |
| Policy có phạm vi | Rule DNS thực tế, UDP/TCP và egress app riêng |
| Không bypass vô ý | Test resolver không được phép và DoH/DoT theo threat model |
| Không làm mất service discovery | Internal Service/FQDN test PASS |
| Giảm nguy cơ lộ tên | Review search domains, ndots, split-horizon forwarding |
| Vận hành được | SLO/metrics/logging, cơ chế rollback và ownership rõ |

### Câu hỏi tự kiểm tra

1. Vì sao **127.0.0.11** thường xuất hiện trong Docker user-defined network, và nó có nghĩa mọi truy vấn đều ra Internet không?
2. **dnsPolicy: ClusterFirst**, **Default**, **None** và **ClusterFirstWithHostNet** khác nhau ở điểm nào?
3. Vì sao chỉ cho phép UDP/53 có thể khiến một số truy vấn DNS thất bại?
4. Vì sao một NetworkPolicy chọn CoreDNS Pod có thể không giải quyết được DNS nếu cluster dùng NodeLocal DNSCache?
5. Vì sao **nslookup** và **getent hosts** có thể khác kết quả?
6. DNSSEC và TLS giải quyết các lớp tin cậy khác nhau thế nào?
7. Nếu NetworkPolicy chặn các resolver DNS công cộng ở port 53 nhưng cho outbound HTTPS không giới hạn, liệu đã chặn được DoH chưa?
8. Vì sao DNS resolve thành công chưa chứng minh application được phép truy cập database?
9. Khi CoreDNS bị sự cố, vì sao một Pod vẫn truy cập được một số địa chỉ IP nhưng không mở kết nối theo hostname?
10. Trong lab B, vì sao phải làm **default-deny negative test** trước khi kết luận allow-dns policy có hiệu lực?

## 16. Ghi nhớ

- **DNS là thành phần điều hướng và khám phá dịch vụ, không phải bằng chứng danh tính hay quyền truy cập.** Ứng dụng cần TLS/mTLS và kiểm soát authorization riêng.
- Docker user-defined network thường dùng embedded DNS **127.0.0.11**; Kubernetes thường dùng CoreDNS, có thể thêm NodeLocal DNSCache. **Địa chỉ resolver thực tế phải được kiểm tra từ container/Pod**.
- Bảo vệ DNS bằng **trusted resolver, search/ndots review, egress policy, UDP/TCP 53 đúng đích, kiểm soát DoH/DoT và audit**.
- Kubernetes NetworkPolicy chuẩn không tự có FQDN/DoH filtering, cũng không chắc được thực thi nếu CNI không hỗ trợ; **negative test và flow evidence là bắt buộc**.
- Một thay đổi DNS có thể ảnh hưởng build, registry, secret access và runtime trên nhiều node. Cần giám sát availability, điều tra spoofing/tunneling và có quy trình rollback rõ ràng.
