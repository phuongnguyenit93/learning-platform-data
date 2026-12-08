# Kiểm tra private endpoint, DNS riêng và kết nối dịch vụ quản lý

Một dịch vụ chạy trên máy ảo trong cloud không truy cập được object storage qua `https://storeexample.blob.core.windows.net` sau khi doanh nghiệp triển khai **private endpoint**. DNS từ laptop của người vận hành trả IP công khai; DNS từ máy ảo trả `10.42.7.12`; `Test-NetConnection` từ máy ảo đến IP riêng lại timeout. Nhóm ứng dụng cho rằng “DNS đã đúng nên storage hỏng”, còn nhóm mạng cho rằng “TCP/443 được mở nên chắc lỗi chứng thư”. Cả hai kết luận đều thiếu bằng chứng: private endpoint có thể chưa được **phê duyệt**, subnet có network policy hoặc firewall chặn, VNet/VPC không có đường nối đúng, DNS bị chuyển tiếp sai theo nguồn, hoặc TCP/TLS đã hoạt động nhưng **service identity/resource authorization** từ chối API.

Bài thuộc chương **Mạng đám mây**, module `NETWORK_TROUBLESHOOTING`: rèn phương pháp chẩn đoán từ triệu chứng và phạm vi ảnh hưởng, kiểm DNS → IP/routing → TCP → TLS → HTTP/API và dựa vào đo đạc/log thay vì thay đổi cấu hình theo phỏng đoán. Nội dung áp dụng tư duy chung cho **AWS PrivateLink/interface VPC endpoint**, **Azure Private Endpoint/Private Link**, **Google Cloud Private Service Connect (PSC)**, đồng thời phân biệt những dịch vụ tương tự nhưng **không cùng ngữ nghĩa** như gateway endpoint, service endpoint, Private Google Access. Ví dụ hostname, IP, resource ID và response đều minh họa; kiểm công cụ, quyền và tính năng đúng cloud, dịch vụ, region, edition/version hiện hành trước khi thao tác.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **private endpoint** với **private network path**, **private DNS**, **dịch vụ đích được quản lý**, **gateway/service endpoint** và **public endpoint access**.
- Giải thích quá trình ứng dụng gọi **hostname dịch vụ công khai quen thuộc** nhưng resolver riêng trả **IP của endpoint trong mạng riêng**; hiểu CNAME, A/AAAA, TTL và split-horizon.
- Kiểm **trạng thái provisioning/approval**, attachment/NIC/ENI, endpoint/subresource/service association, region/zone và IP chính xác.
- Kiểm định tuyến từ VM, Pod, VPN/on-premises qua VPC/VNet/subnet/peering/transit/hub tới endpoint và đường trả lời; nhận diện CIDR overlap.
- Phân biệt security group, NSG, NACL, cloud firewall, proxy/secure web gateway, service firewall/resource policy và IAM/Entra ID/service-account authorization.
- Sử dụng các lệnh **chỉ đọc hoặc phép thử có giới hạn** trên Windows/Linux và các công cụ cloud CLI để tách DNS, TCP, TLS/HTTP với API authorization.
- Diễn giải lỗi **NXDOMAIN/SERVFAIL**, timeout, TCP RST, TLS SAN/issuer failure, HTTP 403/401, cloud service error code và request correlation IDs.
- Thu bằng chứng theo **cùng máy nguồn, resolver, FQDN, IP family, thời điểm, private endpoint resource và service subresource**, rồi đề xuất chỉnh sửa phạm vi nhỏ có phê duyệt và rollback.

## 2. Private endpoint thực chất là gì?

Trong nhiều thiết kế cloud, dịch vụ quản lý như object storage, database, key management hoặc messaging có một **dịch vụ phía nhà cung cấp**. Private endpoint/PrivateLink/PSC tạo một **điểm vào có địa chỉ IP riêng** hoặc một forwarding target ở mạng khách hàng nhằm đưa traffic đến dịch vụ mà **không cần đi qua địa chỉ công khai của dịch vụ theo đường truy cập thông thường**.

Tuy nhiên, private endpoint **không có nghĩa toàn bộ đường truyền tự động private trong mọi kiến trúc**, và không phải một VM chứa ứng dụng dịch vụ được đưa vào VPC/VNet của bạn. Cách triển khai thực tế là **nhà cung cấp quản lý forwarding/data plane**; bạn cần kiểm dịch vụ hỗ trợ, endpoint association, routing, DNS và kiểm soát truy cập.

### 2.1. Sơ đồ tổng quát

~~~mermaid
flowchart LR
  APP["Workload nguồn<br/>VM / Pod / on-prem"] --> DNS["DNS resolver theo nguồn<br/>split-horizon"]
  DNS -. "A/AAAA hoặc alias tới private endpoint" .-> APP
  APP --> ROUTE["Route / VPN / peering / hub<br/>đến IP endpoint riêng"]
  ROUTE --> EP["Private endpoint/forwarding target<br/>10.42.7.12:443"]
  EP --> SERVICE["Managed service provider data plane<br/>storage / DB / KMS"]
  SERVICE --> AUTH["Service authz / resource policy<br/>identity, action, resource"]
~~~

**Điểm mấu chốt:** Ba điều kiện **độc lập** cần kiểm:

1. **Tên → IP:** FQDN được resolver thực sự của client phân giải tới đích dự định?
2. **IP → kết nối:** client có đường TCP/UDP phù hợp tới IP endpoint private, qua các ACL/firewall/route đúng?
3. **Kết nối → dịch vụ:** endpoint association đã sẵn sàng, TLS hostname/SNI đúng, và API auth/resource policy cho phép?

Một DNS A record trả `10.42.7.12` mới chỉ hỗ trợ điều kiện 1; TCP/443 PASS chưa chứng minh điều kiện 3; HTTP 403 có thể nghĩa đường mạng và TLS đã hoạt động nhưng service policy từ chối.

## 3. Các dịch vụ cùng tên “private” nhưng hành vi không giống nhau

| Nền tảng | Khái niệm phổ biến | Cơ chế địa chỉ/đường đi | Không được suy |
| --- | --- | --- | --- |
| **AWS** | **Interface VPC Endpoint / AWS PrivateLink** | Endpoint network interfaces (ENIs) với private IP trong VPC subnets, DNS có thể tích hợp dịch vụ | Không phải mọi endpoint đều có private DNS tự động hoặc cùng security group |
| **AWS** | **Gateway endpoint** (ví dụ các dịch vụ hỗ trợ) | Route table target và prefix-list liên quan; không phải interface ENI endpoint giống PrivateLink | Không thể debug như SG attached to endpoint ENI |
| **Azure** | **Private Endpoint** | NIC/private IP ở VNet subnet, kết nối đến **resource và subresource/group ID** | Private endpoint tạo xong không tự đảm bảo DNS zone/link đúng |
| **Azure** | **Service Endpoint** | Tối ưu/bảo vệ đường từ VNet đến public service endpoint theo dịch vụ | Không đồng nghĩa private endpoint có IP riêng trong subnet |
| **Google Cloud** | **Private Service Connect endpoint** | Consumer-side private IP/forwarding rule nối đến target dịch vụ/service attachment | DNS cho mọi service không tự cấu hình giống nhau |
| **Google Cloud** | **Private Google Access** | Cho VM không có external IP truy cập Google APIs/services theo cơ chế tương ứng | Không đồng nghĩa PSC endpoint/producer service attachment |
| **Cloud khác / multi-cloud** | PrivateLink, private ingress, service attachment | Phụ thuộc khả năng product/region/VPC architecture | Không dùng CLI/semantics AWS thay cho Azure/GCP |

**Khả năng có thể thay đổi theo dịch vụ hoặc phiên bản.** Một số managed databases có **private access tích hợp qua peering/network attachment** thay vì endpoint NIC; một số dịch vụ cần **endpoint theo từng subresource**. Luôn bắt đầu bằng câu hỏi: **“Dịch vụ cụ thể đang dùng private connectivity loại nào?”**

### 3.1. Endpoint, NIC/ENI, resource, DNS zone là bốn đối tượng khác nhau

~~~text
Managed service resource:  storage account / DB instance / KMS endpoint
Private endpoint object:   kết nối/consumer endpoint tới resource/subresource
Private endpoint NIC/ENI:  IP riêng dùng để nhận traffic trong mạng khách
Private DNS zone/record:   chỉ đạo hostname dịch vụ resolve về IP riêng đó
~~~

Nếu xóa DNS record, **endpoint object có thể vẫn tồn tại**. Nếu endpoint bị rejected/disconnected, **DNS record vẫn có thể trỏ IP riêng cũ**. Nếu resource mới đổi endpoint, old A record có thể còn do cache/TTL hoặc quy trình thay đổi chưa đồng bộ. Phải kiểm từng đối tượng.

## 4. Ví dụ hành trình HTTPS đến storage qua private endpoint

Giả sử trong Azure, ứng dụng gọi:

~~~text
URL yêu cầu:      https://storeexample.blob.core.windows.net/container/blob
DNS view private: storeexample.blob.core.windows.net → alias → 10.42.7.12
Private endpoint: subnet app-pe 10.42.7.0/24, NIC 10.42.7.12
Service backend:  storage account storeexample / blob subresource
Client VM:        10.42.3.20 ở VNet có đường hợp lệ tới endpoint
TCP:              10.42.3.20:ephemeral → 10.42.7.12:443
TLS SNI:          storeexample.blob.core.windows.net
HTTP Host:        storeexample.blob.core.windows.net
~~~

Đây là **ví dụ conceptual**; DNS alias có thể xuất hiện là CNAME `storeexample.privatelink.blob.core.windows.net` rồi A record từ private zone, tùy resolver/zone design và dịch vụ. Không lấy một DNS chain giả định thay cho **`nslookup`/`Resolve-DnsName` thực**.

### 4.1. Không tự đổi URL thành hostname privatelink

Một nguyên tắc vận hành phổ biến là ứng dụng tiếp tục dùng **hostname chính thức của dịch vụ** như `storeexample.blob.core.windows.net`; DNS private view đưa nó tới IP endpoint. Gọi trực tiếp `10.42.7.12` bằng `https://10.42.7.12` hoặc tự thay URL sang tên private alias có thể dẫn đến:

- **TLS certificate SAN/hostname mismatch** hoặc sai SNI.
- **Host/authority** không đúng, làm service routing chọn nhầm tenant/resource.
- SDK cloud ký request (SigV4, service-specific canonical host, token audience) sai.
- Connection qua proxy/bypass khác so với app thật.

Muốn tách DNS khỏi TCP/TLS, nên **giữ URL hostname chuẩn** và dùng cách pin IP trong test lab như `curl --resolve host:443:IP` (nếu tool/protocol cho phép) thay vì tắt TLS verification.

## 5. Split-horizon DNS: cùng FQDN, kết quả theo nguồn khác nhau

**Split-horizon DNS** cho phép cùng một hostname nhận câu trả lời khác nhau theo resolver/view/network. Với private endpoint, DNS của workload trong VPC/VNet có thể trả IP riêng, trong khi một máy bên ngoài không dùng resolver private tiếp tục nhìn thấy public chain/IP.

~~~mermaid
flowchart TD
  C1["VM trong VNet/VPC A"] --> R1["Resolver private view A"]
  C2["On-prem qua VPN"] --> FWD["DNS nội bộ<br/>conditional forwarder"]
  FWD --> RIN["Cloud inbound resolver<br/>nếu thiết kế"]
  RIN --> R1
  C3["Laptop ngoài VPN"] --> PUB["Public recursive DNS"]
  R1 --> PA["FQDN → private endpoint IP<br/>10.42.7.12"]
  PUB --> PB["FQDN → public answer/chain<br/>theo dịch vụ"]
~~~

Một câu “DNS đúng” chỉ có ý nghĩa khi kèm **nguồn truy vấn, DNS server thực được hỏi, record type (A/AAAA/CNAME), kết quả cuối, TTL/cache, network context và thời điểm**.

### 5.1. Ba kiểu DNS có thể gây sai lệch

1. **Private view thiếu:** VPC/VNet có endpoint nhưng không có private zone record, không gắn DNS zone với đúng network hoặc application query resolver ngoài → nhận IP public.
2. **Private zone chặn phần còn lại:** Tạo private zone quá rộng hoặc conditional forwarding sai, khiến hostname không có record trong zone trả **NXDOMAIN** hoặc không chuyển tiếp đến public resolver; không tự giả định resolver sẽ “fallback public”.
3. **Split view giữa mạng:** Client VM bên trong VNet resolve private, Pod trong khác VNet hoặc on-prem resolver đi DNS khác và resolve public hoặc địa chỉ private **không reachable**.

### 5.2. DNS private không tự mang packet đi private

Một resolver có thể trả IP `10.42.7.12` cho client on-prem, nhưng đường VPN/hub/firewall không có route tới `10.42.7.0/24`. Khi đó **DNS private view hoạt động**, TCP vẫn timeout. Ngược lại, route tới private endpoint đúng nhưng hostname resolve public IP thì traffic có thể đi public egress hoặc bị public endpoint firewall từ chối.

## 6. Lệnh kiểm DNS từ đúng nguồn: Windows và Linux

### 6.1. Windows: xác nhận resolver, A, AAAA và CNAME

~~~powershell
# Chạy trên máy Windows đúng nguồn sự cố; read-only.
Get-DnsClientServerAddress
Get-NetIPConfiguration

# Hostname chuẩn ứng dụng gọi; dùng đúng FQDN thực đã được phép.
Resolve-DnsName -Name storeexample.blob.core.windows.net -Type A
Resolve-DnsName -Name storeexample.blob.core.windows.net -Type AAAA
Resolve-DnsName -Name storeexample.blob.core.windows.net -Type CNAME

# Chỉ định DNS server cụ thể khi được phép để so views.
Resolve-DnsName -Name storeexample.blob.core.windows.net -Server 10.42.0.4 -Type A
~~~

**Lưu ý:** Nhiều API/hệ thống có A-only hoặc AAAA tùy dịch vụ/đường endpoint; không suy “không có AAAA” là lỗi nếu kiến trúc chỉ yêu cầu IPv4. `Resolve-DnsName -Server` là phép thử **resolver được chỉ định**, chưa chứng minh SDK/OS process thực đã dùng resolver ấy. Client có DNS cache, custom resolver, DoH, proxy DNS hoặc container DNS khác.

### 6.2. Linux: đọc DNS thực và records

~~~bash
# Nếu các công cụ đã có; đừng cài package vào production chỉ để debug.
cat /etc/resolv.conf
resolvectl status
getent ahosts storeexample.blob.core.windows.net

# dig có thể hiển thị ANSWER chain, TTL và server đã trả.
dig storeexample.blob.core.windows.net A
dig storeexample.blob.core.windows.net AAAA
dig storeexample.blob.core.windows.net CNAME

# Thử resolver cụ thể khi chính sách cho phép.
dig @10.42.0.4 storeexample.blob.core.windows.net A
~~~

`getent` quan sát **NSS resolution path** có thể chịu `/etc/nsswitch.conf`, cache và hosts file; `dig` gửi DNS trực tiếp theo cấu hình/hệ thống hoặc @server. Hai kết quả có thể khác nhau mà không có nghĩa một lệnh “sai”. Trong Kubernetes, phải thử **từ đúng Pod** hoặc DNS log của Pod, vì NodeLocal DNSCache/CoreDNS/sidecar có thể khác VM host.

### 6.3. Biên bản DNS kết quả kép

| Điểm đo | Resolver | FQDN | Kết quả ví dụ | Hướng suy |
| --- | --- | --- | --- | --- |
| VM VNet A | Cloud/custom private resolver | Service FQDN | A=10.42.7.12 | Private record được dùng, chưa kết luận network |
| On-prem server | Enterprise DNS | Cùng FQDN | A=198.51.100.42 | Conditional forwarder/private view có thể thiếu |
| Pod VNet B | CoreDNS → custom resolver | Cùng FQDN | NXDOMAIN | Private zone/link/forwarder hoặc record thiếu |
| Laptop ngoài VPN | Public DNS | Cùng FQDN | Public answer | Có thể đúng thiết kế ngoài private DNS scope |
| VM VNet A sau thay đổi | DNS cache | Cùng FQDN | A=10.42.7.99 (cũ) | TTL/cache/stale record, cần đối chiếu endpoint NIC |

`198.51.100.42` thuộc dải **TEST-NET dành cho tài liệu**, không dùng làm endpoint đo thật. Khi ghi incident thực, có thể che IP công khai/nội bộ theo chính sách dữ liệu.

## 7. CNAME, A/AAAA, TTL và đường phân giải

Giả sử DNS chain private endpoint được triển khai:

~~~text
Client hỏi: storeexample.blob.core.windows.net A
  CNAME → storeexample.privatelink.blob.core.windows.net
  A     → 10.42.7.12          (từ private zone view)

TLS và HTTP vẫn dùng:
  SNI  = storeexample.blob.core.windows.net
  Host = storeexample.blob.core.windows.net
~~~

**CNAME không tự tạo route.** Nó chỉ chuyển tên truy vấn sang tên canonical để lấy record tiếp; DNS private resolver phải có cách trả lời đúng private record. Địa chỉ IP thực cần khớp **endpoint NIC/ENI/forwarding rule** được tạo và đúng subresource. TTL thay đổi theo zone/provider và cache; nếu endpoint NIC IP đổi nhưng private record chưa cập nhật, sự cố có thể chỉ xảy ra ở những clients còn cache.

### 7.1. Không sửa TTL hoặc xóa cache như bước đầu

Đổi TTL, flush DNS cache, sửa private zone hoặc override `/etc/hosts` là **thao tác có ảnh hưởng** đến khách hàng khác và có thể che lỗi cấu hình. Trước hết:

1. Ghi **server DNS** mà client đang dùng, time và TTL quan sát.
2. So **answer từ resolver riêng**, **answer từ client cache**, và **NIC/ENI IP hiện hành**.
3. Xem private zone **có record đúng tên, loại, IP và VPC/VNet association**.
4. Kiểm conditional forwarding/hybrid DNS **đi vào đúng resolver private view**.
5. Nếu cần điều chỉnh, xin change approval và rollback, theo dõi TTL khi nghiệm thu.

### 7.2. Một private DNS zone quá rộng gây NXDOMAIN

Nếu doanh nghiệp tự tạo private zone cho cả `blob.core.windows.net` nhưng chỉ ghi record `storeexample`, các storage accounts khác có thể **không được phân giải** bởi resolver đang authoritative cho zone đó (tùy forwarding/delegation design). Nên dùng private zone naming/forwarding **theo khuyến nghị của dịch vụ cụ thể**, không tự chặn cả parent zone. Đối với AWS/GCP, DNS model và names hoàn toàn khác; **không áp quy tắc Azure privatelink suffix lên mọi cloud**.

## 8. Hybrid DNS: on-premises đến private endpoint qua VPN/leased line

Đường truyền riêng hoặc tunnel (VPN, AWS Direct Connect, Azure ExpressRoute, Google Cloud Interconnect) **không tự mang private DNS zone resolution** đến resolver on-prem. Thường cần **conditional forwarding** qua DNS resolver phù hợp, ví dụ:

- **AWS:** Route 53 Resolver **inbound endpoint** trong VPC phù hợp để DNS on-prem có thể truy vấn private zones/VPC DNS view theo cấu hình; outbound endpoint + Resolver rules giải quyết chiều VPC→on-prem, hai chức năng không thay thế nhau.
- **Azure:** Azure DNS Private Resolver **inbound endpoint** hoặc DNS forwarder được quản trị trong VNet có liên kết zone thích hợp; on-prem DNS forward những zones/canonical names chính xác tới resolver đã thiết kế.
- **Google Cloud:** Cloud DNS inbound server policies/forwarding/peering hoặc giải pháp hybrid DNS được hỗ trợ; Private Service Connect DNS records/zones phải được associate với đúng network.

Đây là **mô hình kiến trúc**, không phải một recipe phổ quát: từng provider có vùng áp dụng, network association, resolver IP, giới hạn forwarding, pricing, HA và firewall port/protocol riêng. Kiểm sản phẩm cụ thể trước khi cấu hình.

### 8.1. Chuỗi kiểm DNS hybrid

~~~mermaid
flowchart TD
  ON["On-prem app dùng enterprise DNS"] --> Q["Resolver doanh nghiệp"]
  Q --> RULE{"Có conditional forwarding<br/>cho suffix cần thiết?"}
  RULE -->|"Không"| PUB["Có thể đi DNS public / NXDOMAIN"]
  RULE -->|"Có"| CLOUD["Cloud inbound resolver<br/>IP reachable qua hybrid path"]
  CLOUD --> VIEW["Private zone/VPC DNS view<br/>network link/association"]
  VIEW --> REC["Private A/AAAA record<br/>trỏ endpoint đang hoạt động"]
  REC --> ANSW["Trả IP riêng cho on-prem"]
  PUB --> VERIFY["Cần so cùng FQDN trên đúng resolver"]
  ANSW --> VERIFY
~~~

Khi DNS chập chờn, kiểm các **cặp resolver inbound endpoints**, routing tới IP resolver, UDP/TCP 53 (TCP cần cho responses lớn/zone behaviors), loop forwarding và timeouts. Không suy DNS khỏe chỉ vì `ping` resolver (ICMP có thể bị cấm). Một resolver forwarder có thể chuyển sai hướng tạo **loop**, cache SERVFAIL hoặc trả public fallback ngoài ý định; phải xem query logs đúng TTL/transaction.

## 9. Endpoint provisioning và connection state: DNS đúng chưa chắc endpoint sẵn sàng

Private endpoint thường có **ít nhất hai trạng thái quan trọng**:

1. **Hạ tầng endpoint đã được cấp phát/đang sẵn sàng?** Ví dụ VM-side NIC/ENI/forwarding rule có địa chỉ IP, subnet/zone và trạng thái provisioning phù hợp.
2. **Kết nối consumer→service đã được chấp nhận/approved?** Một số private service providers hoặc cross-account/cross-subscription connections yêu cầu **manual approval**; không thể suy “endpoint object tạo xong” là kết nối dịch vụ usable.

| Kiểu trạng thái/tình huống | Dấu hiệu | Cách kiểm |
| --- | --- | --- |
| Provisioning đang chạy/lỗi | Resource pending/failed, interface chưa đầy đủ | Trạng thái resource, control-plane events, quotas |
| Connection pending manual approval | DNS có thể được tạo nhưng producer chưa cho phép | Private endpoint connection status tại **consumer và provider** |
| Rejected/disconnected | Endpoint IP cũ có thể còn trong DNS | Status connection, resource lifecycle, DNS record |
| Approved nhưng NIC/ENI sai subnet hoặc IP | DNS trỏ IP chưa được route từ nguồn | Endpoint NIC/ENI, IP association, subnet/route tables |
| Endpoint trỏ sai service/subresource | TCP/443 có thể tới một điểm nhưng API resource sai | Service ID, resource ID, group ID/service name, hostname |
| Endpoint ở zone/region khác dự kiến | Chỉ một số nguồn/zone fail | Endpoint AZ/zone, DNS answers, reachable path, service support |

**Ranh giới trách nhiệm:** Một connection **approved** chứng minh nhà cung cấp chấp nhận liên kết ở cấp control plane, **không chứng minh** DNS, route, SG/NSG hay IAM policy đúng. Ngược lại, timeout ở TCP không đủ xác định provider đang pending approval.

### 9.1. Bộ nhận dạng endpoint cần ghi vào biên bản

~~~text
Cloud account/subscription/project, region:
Managed resource ID và service/subresource/group:
Private endpoint ID và consumer VPC/VNet:
NIC/ENI/forwarding rule ID, subnet và IP private:
Connection status (pending/approved/rejected/...), provisioning state:
Attached SG/NSG/policy/route table, endpoint policy nếu hỗ trợ:
Private DNS zone, record, VPC association/VNet link:
On-prem/peered clients và FQDN/port/protocol cần sử dụng:
~~~

Đừng đưa toàn bộ resource IDs, keys, tokens hoặc connection strings lên ticket công khai; che theo policy. **Không đọc secrets** để xác định network; dùng metadata và kết quả xác thực đã redact.

## 10. AWS: Interface VPC Endpoint và PrivateLink

Với **interface VPC endpoint**, AWS tạo **endpoint network interfaces** ở các subnet được chọn trong VPC, với private IPs. Khi **private DNS** được bật và dịch vụ hỗ trợ, tên DNS công khai/chuẩn của một số **AWS services** có thể resolve thành endpoint private IP trong đúng VPC DNS context. Với **customer/provider endpoint services**, DNS verification/private DNS name, acceptance và route semantics có thể khác; không áp giả định “mọi PrivateLink tự ghi override toàn bộ service hostname”.

### 10.1. Sơ đồ kiểm AWS

~~~text
EC2 / EKS Pod / On-prem client
  ↓ DNS: Route 53 Resolver (private view/VPC associations)
  ↓ resolve AWS service hostname hoặc endpoint-specific DNS
Endpoint ENI private IP:443
  ↓ Security Group attached to endpoint ENI
  ↓ PrivateLink service association + endpoint policy (nếu hỗ trợ)
AWS managed service / endpoint service provider
  ↓ IAM / resource-based policy / API authorization
HTTP/API response
~~~

**Security Groups là stateful**: thường cần endpoint ENI security group cho phép **inbound** TCP/443 từ client IP/SG phù hợp, và source SG/host firewall cho outbound. Replies của connections được stateful tracking cho phép theo semantics SG; **NACLs là stateless**, cần rule chiều đi và chiều về với ephemeral ports đúng. Endpoints có thể tồn tại ở nhiều AZ/subnets; DNS trả các IP tương ứng, client/route phải xử lý được theo thiết kế.

### 10.2. AWS read-only metadata commands

~~~bash
# Ví dụ CLI đã được xác thực đúng account/region, không đổi tài nguyên.
aws sts get-caller-identity

# Endpoint ID phải lấy từ inventory đúng account; lệnh chỉ đọc.
aws ec2 describe-vpc-endpoints \
  --vpc-endpoint-ids vpce-0123456789abcdef0 \
  --region us-east-1

# Truy ENIs cụ thể từ VpcEndpoints.NetworkInterfaceIds.
aws ec2 describe-network-interfaces \
  --network-interface-ids eni-0123456789abcdef0 \
  --region us-east-1

# Nếu được cấp quyền xem Route 53 private hosted zones / Resolver:
aws route53 list-hosted-zones-by-vpc \
  --vpc-id vpc-0123456789abcdef0 --vpc-region us-east-1
~~~

Các IDs, region là **placeholder có hình thức hợp lệ**, phải thay giá trị thật từ nguồn đã được phép. `describe-vpc-endpoints` cho biết `VpcEndpointType`, `State`, `ServiceName`, `VpcId`, `SubnetIds`, `NetworkInterfaceIds`, `Groups`, `PrivateDnsEnabled`, `DnsEntries`, `PolicyDocument` (khi có). Không xuất full `PolicyDocument` chứa thông tin nội bộ ra ticket rộng.

### 10.3. AWS gateway endpoint khác interface endpoint

**Gateway endpoint** cho các AWS services hỗ trợ thường định tuyến theo **prefix-list destination** và route table entries, không tạo endpoint ENI+SG inbound giống interface endpoint. Nếu `VpcEndpointType=Gateway`, điều tra:

- Route tables gắn với source subnets có **target gateway endpoint** đúng không?
- IAM/service policies/endpoint policy có chặn action không?
- Client VPC/hybrid đang dùng đúng đường gateway endpoint được hỗ trợ chưa (gateway endpoint thường không được truy cập theo cùng cách từ on-prem/peered VPC như interface endpoint)?
- DNS của service và security controls theo gateway semantics, không suy “private DNS bật/tắt” như interface endpoint.

**Đừng dùng một sơ đồ PrivateLink interface để kết luận về gateway endpoint.**

### 10.4. Các tình huống AWS dễ nhầm

| Triệu chứng | Câu hỏi ưu tiên |
| --- | --- |
| EC2 trong VPC A resolve private, EC2 VPC B resolve public | VPC B có endpoint/private DNS association hoặc Resolver rule đúng? |
| On-prem resolve public khi Direct Connect VPN tốt | On-prem DNS có forward tới Route 53 Resolver inbound đúng VPC? |
| DNS private đúng, TCP/443 timeout | Endpoint ENI SG inbound, source SG egress, NACL, route, peering/Transit Gateway? |
| Endpoint pending acceptance | Provider đã phê duyệt `AcceptanceRequired`/connection chưa? |
| TLS/API thành công nhưng HTTP AccessDenied | Endpoint policy, IAM identity, resource policy, action/resource scope? |
| Một IP/AZ endpoint timeout, IP khác PASS | ENI subnet/SG/NACL/path và DNS answers theo AZ? |

## 11. Azure: Private Endpoint, Private DNS zone và group ID

Với **Azure Private Endpoint**, một managed resource như Storage account, SQL database hoặc Key Vault có thể hỗ trợ private connectivity theo **subresource/group ID**. Azure tạo private endpoint NIC với private IP trong subnet. **DNS vẫn phải được cấu hình và liên kết đúng**: một private endpoint ở VNet A không tự đưa private zone view đến mọi VNet B hoặc on-prem.

### 11.1. Azure Storage ví dụ: blob khác dfs/file/queue/table

Một Storage account có nhiều endpoints/subresources như `blob`, `dfs`, `file`, `queue`, `table` theo dịch vụ sử dụng. Nếu ứng dụng gọi cả `account.blob.core.windows.net` và `account.dfs.core.windows.net`, việc tạo private endpoint cho **blob** không mặc nhiên bao phủ mọi hành vi của **dfs**. Kiểm chính xác **SDK/API đang gọi hostname nào** và subresource private endpoint hỗ trợ; một số thao tác ADLS Gen2 có yêu cầu kết nối cả blob và dfs theo chức năng.

| Resource/subresource minh họa | Hostname dịch vụ | Private DNS zone thường gặp |
| --- | --- | --- |
| Storage blob | `storeexample.blob.core.windows.net` | `privatelink.blob.core.windows.net` |
| Storage dfs | `storeexample.dfs.core.windows.net` | `privatelink.dfs.core.windows.net` |
| Azure Key Vault | `myvault.vault.azure.net` | `privatelink.vaultcore.azure.net` |
| Azure SQL Database | `mydb.database.windows.net` | `privatelink.database.windows.net` |

**Lưu ý:** Đây là các ví dụ dịch vụ/đám mây Azure public phổ biến, **không phải danh mục đầy đủ**. Suffix có thể khác trong sovereign clouds/nhà cung cấp dịch vụ hoặc theo product; kiểm hướng dẫn private endpoint DNS chính thức của **service cụ thể**.

### 11.2. Azure read-only CLI

~~~bash
# Xác định tenant/subscription chính xác (read-only).
az account show --query "{id:id,tenantId:tenantId,name:name}" -o json

# Xem endpoint metadata và connection state theo resource group.
az network private-endpoint show \
  --resource-group rg-network --name pe-storage-blob -o json

# Xem các private DNS zones có quyền trong resource group.
az network private-dns zone list \
  --resource-group rg-dns -o table

# Xem A records của zone và các VNet links.
az network private-dns record-set a list \
  --resource-group rg-dns --zone-name privatelink.blob.core.windows.net -o table
az network private-dns link vnet list \
  --resource-group rg-dns --zone-name privatelink.blob.core.windows.net -o table
~~~

Names là **giả định**, không thay production. Kiểm `provisioningState`, `privateLinkServiceConnections[].privateLinkServiceConnectionState.status` hoặc nhánh **manualPrivateLinkServiceConnections**, `groupIds`, `networkInterfaces`, `subnet.id` và `customDnsConfigs` nếu có. Trạng thái approval có thể phải xác minh **cả ở managed service resource/provider side**, tùy sản phẩm và quyền.

### 11.3. Lấy IP đúng của endpoint NIC

Sau khi lấy `networkInterfaces[].id` trong output endpoint:

~~~bash
# NIC_ID là placeholder: thay bằng resource ID của NIC đã đọc.
az network nic show --ids "$NIC_ID" \
  --query "ipConfigurations[].{privateIp:privateIPAddress,subnet:subnet.id}" -o json
~~~

So **private NIC IP** với câu trả lời `Resolve-DnsName` từ client. Nếu DNS trả `10.42.7.99` còn NIC đang `10.42.7.12`, ưu tiên kiểm **record/link/TTL/cache**, không vội mở firewall cho IP cũ.

### 11.4. Network security policy cho Azure private endpoints: không suy từ NSG giao diện

Khả năng áp **NSG và User Defined Routes (UDR)** đối với private endpoints tùy **private endpoint network policies setting của subnet**, VNet topology, route specificity và tính năng/phiên bản. Không mặc định rằng mọi NSG hoặc UDR trong subnet endpoint đều được áp như VM NIC, cũng không mặc định chúng hoàn toàn không có hiệu lực. Cần đọc:

- Subnet `privateEndpointNetworkPolicies` và các network policy/route table associations thực.
- NSG inbound/outbound có tác động trong thiết kế đó, Azure Firewall/NVA nếu traffic đi qua.
- Route/peering/ExpressRoute/hub design và đường return.
- Network Watcher/flow logs/Connection Monitor trong đúng scope/quyền, nếu đã được tổ chức cấu hình.

**Không bật/tắt subnet policies để thử**: nó có thể thay đường của nhiều endpoints và có tác động bảo mật. Đọc rule effective và kiểm traffic trước khi thay đổi.

## 12. Google Cloud: Private Service Connect và DNS consumer-side

**Private Service Connect (PSC)** cho phép một consumer network sử dụng một **endpoint/forwarding rule với IP nội bộ**, kết nối đến các **Google APIs/dịch vụ hỗ trợ** hoặc **published service attachment** của nhà cung cấp khác. Tùy target type (Google APIs, published service, Google-managed services), DNS và connection state **khác nhau**:

- Với **published services**, producer có service attachment, có thể giới hạn/cho phép consumer project/connection; endpoint consumer có forwarding rule target và reserved private IP.
- Với **Google APIs**, PSC endpoint và DNS configuration có yêu cầu riêng về bundle/API domain và network reachability; không mặc định cứ tạo forwarding rule là mọi `*.googleapis.com` resolve đúng IP mới.
- **Private Google Access** và **Private Service Connect** là hai tính năng khác; một VM không có public IP có thể truy cập một số Google APIs qua cơ chế Private Google Access mà **không đi qua PSC endpoint bạn đang xem**.
- Shared VPC, service networking, managed service producer networks và VPC peering có giới hạn và cách route khác nhau; xác định **producer/service attachment/consumer network**.

### 12.1. Read-only gcloud commands

~~~bash
# Xác định project/account và VPC routing context, chỉ đọc.
gcloud config list
gcloud compute networks list --project=example-project
gcloud compute networks subnets list --project=example-project

# PSC endpoint có thể xuất hiện như forwarding rule; lọc đúng region.
gcloud compute forwarding-rules list \
  --project=example-project \
  --regions=us-central1

# Tìm forwarding rule cụ thể theo tên/region.
gcloud compute forwarding-rules describe psc-endpoint-example \
  --project=example-project \
  --region=us-central1

# Kiểm DNS managed zones/private visibility theo quyền.
gcloud dns managed-zones list --project=example-project
~~~

`example-project`, `us-central1` và `psc-endpoint-example` là placeholders. Ở PSC published service, kiểm `target` là service attachment, consumer accept/reject status ở phía producer nếu có quyền, IP endpoint, network/subnetwork, region và DNS record trong **đúng Cloud DNS private zone**. Với Google APIs, kiểm **PSC endpoint target/bundle** tương ứng thay vì giả định có producer-owned service attachment.

### 12.2. Chú ý DNS của PSC

Giả sử service provider đã công bố một hostname riêng `db.internal.example` được consumer đặt CNAME/A record về PSC IP. Nếu test query từ VM consumer trả public IP hoặc một private IP của VPC khác, cần kiểm:

1. **DNS private zone visibility**: zone gắn với đúng VPC hay dùng DNS peering/forwarding phù hợp?
2. **Record**: hostname chính xác, A/AAAA, CNAME/alias chain và TTL.
3. **Target**: PSC forwarding rule private IP thực, trạng thái connection và region/network.
4. **Routing từ source**: VPC subnet, firewall egress, hybrid path, peering/hub limitations.
5. **TLS/hostname**: một consumer custom domain phải phù hợp certificate/SNI/Host của producer.

Không thay `googleapis.com` hoặc domain managed service bằng custom hostname tùy ý; SDK có thể cần **service canonical hostname**, OAuth audience và certificate đúng.

## 13. Private endpoint routing: cùng VPC/VNet, peering và hub-and-spoke

Một private endpoint dùng IP nội bộ, nhưng **không tự tạo route end-to-end từ mọi mạng**. Phải xét **nguồn nằm ở đâu**, có đường đến subnet endpoint và các chế độ peering/transit/hybrid có truyền/chấp nhận route hay không.

~~~mermaid
flowchart LR
  A["VM/Pod ở spoke A<br/>10.20.2.15"] --> HUB["Hub firewall/router<br/>10.40.0.0/16"]
  HUB --> B["Spoke B chứa private endpoint<br/>10.42.7.12"]
  ON["On-prem qua VPN/ER/DX/Interconnect<br/>172.25.3.20"] --> HUB
  B --> S["Managed service"]
  DNS["Private DNS resolver/view"] -. "trả 10.42.7.12" .-> A
  DNS -. "forwarding theo topology" .-> ON
~~~

### 13.1. Checklist routing hai chiều

1. **Source address:** VM/Pod IP thật, subnet, NIC, default gateway, source SNAT nếu có.
2. **Destination private IP:** IP endpoint **hiện tại**, không chỉ hostname/VIP cũ.
3. **Route lookup ở source:** route cho endpoint IP chọn local VPC/VNet, peering, transit/hub hay VPN?
4. **Mạng trung gian:** VPC peering/Transit Gateway/VNet peering/Virtual WAN/NVA routes, trạng thái attachment, policy/firewall, propagation.
5. **Forwarding/next hop:** NVA/hub firewall có thể bị route asymmetry hoặc thiếu UDR.
6. **Return traffic:** stateful SG/firewall, SNAT, asymmetric return path, endpoint provider implementation.
7. **DNS resolver IP:** nếu hybrid, **DNS query path** và **application TCP path** có thể đi các routes khác nhau.

**Không mặc định peering có tính transit.** Nhiều nền tảng không tự cho VPC A đi xuyên VPC B đến VPC C chỉ vì A↔B và B↔C có peering; cần topology transit/gateway được hỗ trợ. Tương tự, DNS zone link/Resolver association **không được suy** từ network peering.

### 13.2. Kiểm route ở Linux và Windows

~~~bash
# Linux source thực, chỉ đọc:
ip -br address
ip -4 route
ip -4 rule
ip -4 route get 10.42.7.12
ip -6 route
~~~

~~~powershell
# Windows source thực, chỉ đọc:
Get-NetIPConfiguration
Get-NetRoute -AddressFamily IPv4 |
  Select-Object DestinationPrefix,NextHop,InterfaceAlias,RouteMetric
Get-NetRoute -AddressFamily IPv6

# TCP tới IP riêng được trả, trong phạm vi được phép.
Test-NetConnection -ComputerName 10.42.7.12 -Port 443 -InformationLevel Detailed
~~~

**Hạn chế:** `ip route get` trên VM chỉ biết route bên trong guest OS; cloud virtual network route tables, VPC/VNet fabric và policy NVA vẫn là các điểm khác. `Test-NetConnection` chứng minh TCP reachability tới **đích IP/port**, không xác thực đúng managed resource/TLS/API.

### 13.3. CIDR overlap với on-prem/VPN

Ví dụ:

~~~text
Private endpoint subnet:  10.42.7.0/24
On-prem LAN:              10.42.0.0/16
Endpoint private IP:      10.42.7.12
On-prem source:           10.42.13.25/16

On-prem route lookup có thể coi 10.42.7.12 là on-link LAN
  → ARP ngay trên mạng cục bộ
  → không đưa TCP SYN qua VPN/ER tới endpoint.
~~~

Một **/24 route cụ thể hơn qua tunnel** trong bảng đúng có thể thay lựa chọn; nhưng policy routing, source VRF, connected route và route filtering phải được kiểm thực tế. Không sửa route bừa bãi; giải pháp bền vững thường cần **địa chỉ không overlap** hoặc translation/segmentation có thiết kế, vì cả DNS và network fabric không tự phân biệt hai thực thể cùng địa chỉ.

## 14. SG/NSG/NACL/firewall: phân biệt stateful và stateless

| Lớp bảo vệ | Ví dụ cloud | Thuộc tính/giới hạn đáng chú ý |
| --- | --- | --- |
| **Source-side security** | EC2/VM SG, Azure NSG, GCP VPC firewall egress | Có cho traffic từ source tới endpoint IP:port không? |
| **Endpoint-side security** | AWS endpoint ENI SG; Azure PE subnet NSG khi policy bật | Có cho inbound tới endpoint từ đúng source IP/SG không? |
| **Subnet stateless ACL** | AWS VPC NACL | Cần cả inbound/outbound rules, ephemeral return port |
| **VNet/VPC routing/firewall** | Azure Firewall/NVA, AWS Network Firewall, GCP Cloud NGFW | Tùy route có đi qua inspection point, policy có match NAT/source |
| **Service firewall** | Azure Storage public network rules, AWS resource policy, service ACL | Có thể kiểm public/private access theo product; đừng đồng nhất với TCP firewall |
| **IAM/resource policy/endpoint policy** | AWS IAM, Azure RBAC/data-plane roles, GCP IAM | Từ chối API sau khi network/TLS đã tốt |

**Stateful:** Security Groups của AWS có tracking cho traffic cho phép; bạn không cần đối xứng outbound return rule theo cùng cơ chế stateless NACL. **Stateless:** AWS NACL yêu cầu đường trả lời, bao gồm **ephemeral destination port** ở phía client, đúng hướng theo subnet thực. GCP/Azure rule semantics khác: không được viết một ACL áp cho cả ba cloud rồi suy đồng nhất.

### 14.1. Ví dụ chiều TCP qua AWS interface endpoint

~~~text
Client EC2 10.20.2.15:52938 → Endpoint ENI 10.42.7.12:443

Source outbound:
  TCP dst 10.42.7.12:443 được phép?

Endpoint ENI security group inbound:
  TCP/443 source 10.20.2.15 hoặc SG/source range phù hợp?

NACL ở source/endpoint subnets:
  Client→endpoint TCP dst 443 được phép?
  Endpoint→client TCP dst 52938 (ephemeral) được phép?

Managed service IAM / resource policies:
  Authenticated principal có quyền operation/service resource?
~~~

Địa chỉ `10.42.7.12` thuộc subnet ví dụ; khi kiểm NACL phải xác minh **subnet liên quan và mỗi hướng**. Không khuyến nghị “mở tất cả cổng 1024–65535 cho mọi nguồn” trước khi xác định client ephemeral range và network policy cụ thể.

### 14.2. Cloud security rules không được chứng minh bằng một nút “Allow”

Một security group/NSG có allow TCP/443 **không tự chứng minh**:

- Rule đã attach đúng ENI/NIC/subnet chưa.
- NACL/UDR/NVA/route có drop trước hoặc sau không.
- Private endpoint connection đã approved chưa.
- Service hostname đang resolve private IP đó chưa.
- Managed service đang chấp nhận operation và identity chưa.
- Proxy/security agent không chuyển request sang một IP/port khác.

Thu **effective rules và flow logs** ở đúng scope khi quyền cho phép; không thay rule để xem “có chạy không” trên production.

## 15. Đo TCP mà không nhầm với TLS và HTTP

### 15.1. Cùng source, hai đích khác nhau

~~~powershell
# Phép TCP/443 qua tên: phụ thuộc DNS và routing tại máy Windows.
Test-NetConnection -ComputerName storeexample.blob.core.windows.net -Port 443 -InformationLevel Detailed

# Phép TCP/443 đến đúng private endpoint IP đã kiểm từ NIC/ENI.
Test-NetConnection -ComputerName 10.42.7.12 -Port 443 -InformationLevel Detailed
~~~

Khi FQDN resolve public IP và TCP PASS, bạn **chưa chứng minh private endpoint được dùng**. Ngược lại, private IP TCP PASS chỉ chứng minh có một listener/forwarding path ở TCP/443, **không chứng minh** certificate, service resource, API authorization.

### 15.2. Linux TCP

~~~bash
# Chỉ gửi một kết nối thử tới endpoint được phép, timeout ngắn.
nc -vz -w 3 10.42.7.12 443

# TCP tới hostname theo resolver của container/VM.
nc -vz -w 3 storeexample.blob.core.windows.net 443
~~~

`nc` flags khác giữa netcat flavors; ghi version và dùng tool sẵn có. Một RST có thể do service/proxy/router reject, không khẳng định endpoint pending; một timeout có thể do route/firewall hoặc không có listener. **TCP SYN/SYN-ACK/ACK** phân biệt được destination reachability với TLS negotiation.

## 16. TLS/SNI và cloud SDK: tại sao không gọi thẳng IP?

Một managed service thường dựa vào **canonical hostname, SNI, HTTP Host/authority và credentials** để route và xác minh đúng resource. Sau khi DNS private view trả `10.42.7.12`, application **vẫn cần dùng** hostname `storeexample.blob.core.windows.net` như thiết kế.

### 16.1. Kiểm TLS giữ hostname

~~~bash
# Kiểm HTTPS từ chính VM/Pod được phép, không tắt TLS validation.
# --resolve buộc curl kết nối IP private nhưng giữ URL hostname/SNI.
curl --noproxy '*' \
  --resolve storeexample.blob.core.windows.net:443:10.42.7.12 \
  --connect-timeout 5 --max-time 15 \
  -sS -v -o /dev/null \
  https://storeexample.blob.core.windows.net/
~~~

`--noproxy '*'` chỉ dùng trong **test direct đã được cho phép**; nếu chính sách bắt buộc đi HTTP proxy/egress gateway, đừng bypass. `curl -v` có thể in headers và thông tin nhạy cảm; không dùng tokens thật hoặc bỏ toàn bộ output vào ticket. Với API storage, `GET /` không có credentials có thể trả **HTTP 400/403** dù DNS/TCP/TLS đều chạy; đây có thể là **kết quả dự kiến** của test không xác thực.

### 16.2. Đọc chứng chỉ riêng không thay API auth

~~~bash
# TLS handshake và certificate chain metadata từ đúng hostname,
# dùng môi trường lab có quyền và trust store phù hợp.
openssl s_client -connect 10.42.7.12:443 \
  -servername storeexample.blob.core.windows.net \
  -verify_hostname storeexample.blob.core.windows.net \
  -brief
~~~

Tùy phiên bản OpenSSL, `-verify_hostname` và `-brief` có thể không có; kiểm `openssl version`/help. Kết quả certificate verify thành công chứng minh **TLS identity/chain theo trust store đang dùng**, không chứng minh user/service principal được phép đọc blob hoặc đúng API operation.

### 16.3. Phân biệt lỗi TLS

| Tín hiệu | Hướng kiểm |
| --- | --- |
| TCP established, TLS `unknown ca` | Client trust store, enterprise inspection CA, server chain |
| Certificate SAN mismatch | App URL/SNI/Host đang dùng IP/private alias sai hay custom domain thiếu SAN |
| TLS alert ngay sau ClientHello | TLS version/ciphers/SNI, proxy interception, managed service policy |
| Certificate valid, HTTP 403 | Identity/RBAC/resource policy/endpoint policy/public access rules, không phải certificate |
| HTTP 200/206 từ API auth đúng | Chỉ chứng minh operation đã thử; chưa chứng minh mọi subresources |

**Không dùng** `curl -k`, `--insecure`, `openssl -verify 0` hoặc tắt certificate checking trong SDK để “giải quyết” lỗi. Có thể tạo MITM surface và che nguyên nhân, nhất là hệ thống private endpoint đi qua proxy/inspection.

## 17. HTTP/API authorization: private không đồng nghĩa trusted

Private endpoint chỉ thay đổi **network ingress path** đến dịch vụ. Managed service vẫn có **xác thực và phân quyền**:

- **AWS:** principal có cần IAM action đối với resource? Có **VPC endpoint policy** cho service đó? Resource-based policy có `aws:SourceVpce` hoặc condition theo network identity không? Credential/region/service endpoint ký SigV4 đúng?
- **Azure:** Service có public network access setting/firewall rules, data-plane RBAC/ACL/SAS/key/OAuth? Có đúng **Storage subresource blob/dfs** và resource ID? Network access qua PE không tự cấp Azure data role.
- **Google Cloud:** Service account/IAM permission, PSC consumer authorization, producer service attachment access, API endpoint/audience và service-specific ACL có hợp lệ? Endpoint approved không cấp mọi Google Cloud roles.

### 17.1. HTTP status: mạng đã qua bước nào?

| Kết quả | Điều thường đã vượt qua | Giới hạn suy luận |
| --- | --- | --- |
| DNS NXDOMAIN/SERVFAIL | Chưa xác nhận IP đích | Không suy IAM/managed service outage |
| TCP timeout | Có thể DNS trả IP nhưng transport chưa xong | Có thể route/firewall/endpoint state; cần packet/flow logs |
| TCP established, TLS fail | Network tới một TLS endpoint có thể tốt | Certificate/trust/SNI hoặc middlebox vẫn lỗi |
| HTTP **401** | HTTP responder đã trả status | Có thể auth scheme/token sai, không phải DNS |
| HTTP **403** / cloud `AccessDenied` | TCP/TLS/HTTP responder hoạt động với request đó | Có thể IAM/resource/endpoint policy, public network rule hoặc proxy 403; xác minh nguồn |
| HTTP **404** | Server/proxy xử lý host/path | Có thể sai resource/container/path hoặc gateway route |
| HTTP **429** | Request đã tới nơi tạo throttle | Quota/rate limit, không tự tăng TCP timeout |
| HTTP **5xx** | Có responder, nhưng upstream/backend có lỗi | Phân biệt cloud-managed 5xx với app/proxy upstream 5xx |
| HTTP 2xx | Operation cụ thể thành công | Không chứng minh mọi region, identity, action và private path |

**Nguồn mã lỗi rất quan trọng.** Azure Storage có thể dùng response header `x-ms-request-id` và XML/JSON error code, AWS S3 có `x-amz-request-id` hoặc `x-amz-id-2` tùy API, Google APIs có request correlation metadata riêng theo dịch vụ. Ghi **request ID + thời điểm + operation** để tra server logs/support; không gán HTTP 403 mặc định cho firewall subnet.

### 17.2. Quyền API có thể bị ràng buộc vào endpoint

Một IAM/resource policy có điều kiện “chỉ cho từ private endpoint/VPC” là **kiểm soát lớp dịch vụ**, khác SG/NSG. Ví dụ IAM AWS điều kiện `aws:SourceVpce` (chỉ khi service và request context hỗ trợ): một request đi qua public path dù credential đúng có thể bị `AccessDenied`, còn request qua endpoint được phép mới PASS. Đừng xử lý 403 bằng cách mở public access hoặc gỡ policy khi chưa biết condition.

### 17.3. Quy trình kiểm chứng an toàn

1. Dùng **identity của ứng dụng thật** hoặc test role được cấp quyền, không dùng admin credentials chỉ để chứng minh network.
2. Chọn operation **ít tác động** như List/Read/metadata nếu được phép; tránh thử DELETE/PUT trên production.
3. Ghi FQDN, endpoint ID/private IP, HTTP status, **cloud service error code**, request ID và client SDK version/region.
4. Nếu có 403, xem **authorization policy, endpoint policy, public/private access settings** đúng resource và request context.
5. Không chụp hoặc xuất access token, private key, SAS token, connection string, signed URL vào ticket.

## 18. Proxy, firewall egress và SDK endpoint override

Một ứng dụng có thể dùng `HTTPS_PROXY`/PAC/secure web gateway, trong khi bạn test `Test-NetConnection` direct tới endpoint IP. Khi HTTPS đi qua **HTTP proxy CONNECT**, client TCP peer là **proxy**, và proxy có thể tự resolve hostname bằng DNS view khác.

~~~text
App → HTTP proxy.corp.example:8080 → CONNECT storage-host:443
    → Proxy DNS view (public/private?) → managed service IP

Ngược lại:
App → private DNS → endpoint IP:443 → managed service
~~~

Kiểm các nguồn proxy:

- Env `HTTP_PROXY`, `HTTPS_PROXY`, `ALL_PROXY`, `NO_PROXY` theo process/service.
- Windows WinHTTP/WinINet proxy, PAC, browser vs Windows Service identity.
- Java JVM properties, .NET HttpClient, Python requests, Node/Go SDK proxy settings.
- Kubernetes sidecar/egress gateway, cloud NAT/firewall proxy và explicit SDK endpoint overrides.

**Không in raw proxy environment variables vào ticket:** chúng có thể chứa user:password hoặc secrets. Một proxy TCP/8080 reachable không chứng minh private endpoint reachable từ VM; một HTTP 200 qua proxy không chứng minh direct private network đã hoạt động. Muốn đánh giá “data path private”, hãy xác nhận **actual peer, destination IP, DNS view và proxy routing**.

### 18.1. Ví dụ sai lệch phổ biến

~~~text
Windows VM direct DNS:
  storeexample.blob.core.windows.net → 10.42.7.12

Ứng dụng thực:
  HTTPS_PROXY=http://egress.proxy.corp:8080
  HTTP CONNECT storeexample.blob.core.windows.net:443

Proxy DNS:
  hostname → public service address

Kết quả:
  VM Resolve-DnsName = private
  App thực đi proxy→public, có thể bị resource firewall 403.
~~~

**Hướng điều tra:** Xem application proxy config, proxy access logs và dịch vụ error code. Không kết luận private endpoint lỗi chỉ vì app HTTP 403; cũng không kết luận policy egress đạt yêu cầu chỉ vì hostname ở VM trả IP riêng.

## 19. Kubernetes, container và serverless: thử tại đúng network context

Một phép thử thành công trên **cloud VM/node** không bảo đảm một **Pod/container** hay managed runtime đi cùng đường:

- Pod có **CoreDNS/NodeLocal DNSCache** hoặc stub resolver khác host, có thể forward `privatelink` zone ra resolver sai.
- Pod IP/CNI egress được **SNAT** sang node hoặc egress gateway; SG-for-Pods, Kubernetes NetworkPolicy egress và service mesh có thể chặn trước cloud endpoint.
- Container có biến proxy, trust store hoặc custom SDK endpoint override khác node VM.
- Kubernetes cluster có **private DNS zone association** với VPC/VNet đúng nhưng DNS forwarding qua CoreDNS còn sai; cần so Pod `/etc/resolv.conf`, CoreDNS config (đọc theo quyền) và NodeLocal.
- Managed Kubernetes có các tính năng **workload identity**, VPC endpoints cho image pulls, API server hoặc secret managers riêng; không suy mỗi product cùng host/port.
- Serverless/private-function/cloud runtime có **VPC/VNet attachment/connector** khác VM; đường DNS/egress do runtime config quyết định, không phải lệnh trên laptop.

### 19.1. Đọc Pod context trước

~~~bash
# Chỉ đọc metadata và DNS của đúng source Pod; ví dụ Kubernetes.
kubectl config current-context
kubectl get pod api-abc123 -n app -o wide
kubectl get pod api-abc123 -n app -o yaml

# Nếu có quyền exec và image có cat:
kubectl exec -n app api-abc123 -- cat /etc/resolv.conf

# Nếu image đã có getent/curl; không tự cài package lên production.
kubectl exec -n app api-abc123 -- \
  getent ahostsv4 storeexample.blob.core.windows.net
~~~

`kubectl get pod -o yaml` có thể chứa environment references, service-account names và metadata nhạy cảm; redact khi chia sẻ. `kubectl exec` chạy process mới trong container, chỉ dùng khi được phép và kiểm target đúng, giới hạn tải. Với distroless image không có công cụ, dùng observability logs hoặc test harness được phê duyệt, **không tự tăng quyền chạy privileged debug Pod**.

### 19.2. Mối quan hệ giữa Kubernetes NetworkPolicy và cloud endpoint

~~~text
Pod source → Kubernetes egress NetworkPolicy / CNI
  → Node/egress gateway, SNAT hoặc SG for Pods
  → VPC/VNet route/firewall/NACL
  → Private endpoint NIC/ENI/forwarding target
  → Managed service authorization
~~~

Ví dụ NetworkPolicy chỉ cho phép Pod `10.96.0.10:53` (DNS) và một IP internal DB. Khi DNS trả `10.42.7.12` cho object storage, Pod có thể **egress-isolated** và không được phép TCP/443 tới IP này. Cloud SG ở endpoint cho phép TCP/443 vẫn **không đủ** để Pod gửi SYN ra ngoài. Ngược lại NetworkPolicy cho phép TCP/443 không thay route peering/VPN hoặc service IAM.

### 19.3. Khi có service mesh/egress gateway

Một request đến cloud storage có thể được sidecar/waypoint/egress gateway thực hiện; nơi DNS được resolve, source identity và outgoing IP có thể đổi. Phải đánh dấu **request từ application → proxy → endpoint** thành các chặng riêng và thu access log ở đúng hop. Gọi trực tiếp private endpoint IP từ một debug Pod bỏ proxy không tái hiện auth/TLS/route của app thật.

## 20. Packet capture và flow logs: chứng minh chỗ mất packet

Khi DNS và route trong guest đã đúng nhưng TCP timeout, cần phân biệt:

1. **Client không gửi SYN**: app proxy config sai, route on-link sai, local firewall/NetworkPolicy hoặc DNS/SDK chưa tới giai đoạn TCP.
2. **Client gửi SYN nhưng không có SYN/ACK tại client**: packet bị chặn trên đường cloud/hybrid, endpoint không nhận, provider/SG/NACL hoặc return path.
3. **Client nhận RST**: một thiết bị/service đã từ chối kết nối; cần xác minh nguồn RST và listener/policy.
4. **TCP handshake hoàn tất, TLS fail**: chuyển sang SNI/cert/trust/inspection, không tăng SG ports.
5. **TLS và HTTP hoàn tất nhưng 401/403/5xx**: xem API identity/resource policy/backend, không coi “private route hỏng” chỉ từ status.

### 20.1. Bắt gói có giới hạn trên Linux client

~~~bash
# Chỉ sau khi được phép; thay interface và IP đúng.
# Giới hạn số gói và snaplen để tránh thu payload nhạy cảm.
sudo tcpdump -i eth0 -nn -tttt -s 160 -c 120 \
  'host 10.42.7.12 and tcp port 443'

# Nếu cần xem DNS query/response, lọc resolver thực.
sudo tcpdump -i eth0 -nn -tttt -s 160 -c 100 \
  'host 10.42.0.4 and (udp port 53 or tcp port 53)'
~~~

Capture trên VM có thể hiển thị SYN rời guest nhưng **không chứng minh** cloud virtual network đã forward tới endpoint ENI. Dùng cloud **VPC Flow Logs, Azure flow logs/Network Watcher/Connection Monitor hoặc GCP VPC Flow Logs/Connectivity Tests** theo sản phẩm và quyền để bổ sung. Flow log sampling/aggregation, visibility của managed NIC/endpoint và semantics allow/deny thay đổi theo cloud; **thiếu log entry không tự chứng minh không có packet**.

### 20.2. Ma trận hai điểm đo

| Client capture | Network/security telemetry | Kết luận có thể thử | Chưa đủ |
| --- | --- | --- | --- |
| Không có SYN | Không có relevant flow | App có thể không tạo kết nối trực tiếp | Kiểm proxy/runtime/route/filter/time window |
| Có SYN, không SYN/ACK | Cloud flow DENY nếu có | Security policy hoặc route drop đáng nghi | Quy rõ SG/NSG/NACL hay provider nếu chưa đối chiếu rule |
| SYN và SYN/ACK, ACK | ACCEPT/allow tương ứng | TCP reachability tới peer đã chứng minh | TLS và service IAM chưa được kiểm |
| TCP handshake + TLS alert | Flow allow | TLS SNI/issuer/version hoặc inspection | Chưa chứng minh service resource đúng |
| TCP/TLS OK, HTTP 403 | Flow allow và HTTP responder | Service auth/network-restriction policy/proxy status | Không xác định thủ phạm chỉ từ 403 |
| RST trước TLS | Một thiết bị từ chối | Listener/forwarder/host/network device | Không tự gọi “managed resource down” |

**Bẫy packet capture:** NAT đổi source/destination trước/sau điểm đo, VPN outer tunnel mã hóa IP bên trong, TX offload tạo checksum giả, `-i any` có duplicate trên nhiều interfaces, và capture filter có thể bỏ packet quan trọng. Ghi snaplen, filter, timestamps/clock offset và packet drop counters trước khi kết luận.

### 20.3. Quan sát không nên gây ảnh hưởng

Cloud flow logs/Connection Monitor có thể cần **bật tính năng hoặc tạo probe**, tốn chi phí và thay đổi trạng thái môi trường. Chỉ đọc **dữ liệu logging đang có** nếu chưa được phê duyệt. Không bật packet capture toàn VPC hoặc ghi TLS payload/credentials bằng công cụ không có giới hạn.

## 21. Sơ đồ quyết định khi managed service không kết nối

~~~mermaid
flowchart TD
  A["App không gọi được managed service"] --> B["Chốt source, FQDN, endpoint ID, UTC, cloud/region"]
  B --> DNS{"DNS thực từ nguồn<br/>trả IP private dự kiến?"}
  DNS -->|"Không / NXDOMAIN"| D["Private zone record/link, CNAME, conditional forwarder, cache"]
  DNS -->|"Có"| ST{"Endpoint provisioned<br/>và connection approved?"}
  ST -->|"Chưa"| E["Resource/service/subresource/approval/ENI/PSC state"]
  ST -->|"Có"| TCP{"TCP tới đúng private IP/port?"}
  TCP -->|"Timeout"| R["Route source, peering/hybrid, SG/NSG/NACL/CNI, return path"]
  TCP -->|"RST"| L["Endpoint listener/service association, source of RST"]
  TCP -->|"PASS"| TLS{"TLS verification & SNI/hostname đúng?"}
  TLS -->|"Không"| T["Certificate/SAN/CA, proxy inspection, SDK hostname"]
  TLS -->|"Có"| API{"HTTP/API result?"}
  API -->|"401/403"| P["Identity, endpoint/resource policy, service firewall, exact API error"]
  API -->|"5xx/429"| Q["Provider/service error, quota, region, backend, retry policy"]
  API -->|"2xx"| OK["Ghi positive evidence, test các nguồn/nhánh khác"]
  D --> EVID["Ghép evidence theo request/time"]
  E --> EVID
  R --> EVID
  L --> EVID
  T --> EVID
  P --> EVID
  Q --> EVID
  OK --> EVID
  EVID --> CHANGE["Thay đổi scope hẹp có phê duyệt, rollback và negative tests"]
~~~

Không được chuyển từ nút “DNS trả private” thẳng tới “service down”. **TCP path**, **endpoint approval** và **service-level authorization** vẫn là các điểm kiểm độc lập.

## 22. Chín tình huống chẩn đoán thực tế

### A. Azure private endpoint approved, on-prem vẫn resolve public

**Triệu chứng:** VM trong VNet gọi Blob qua private endpoint PASS; ứng dụng on-prem qua ExpressRoute nhận HTTP 403 do public access policy, DNS trả public record.

**Bằng chứng:** VM trong VNet dùng resolver gắn private zone `privatelink.blob.core.windows.net`, trả `10.42.7.12`; on-prem DNS query bị forward ra public resolver, không qua Azure DNS Private Resolver inbound. TCP từ on-prem đến private IP chỉ được phép nếu route/hybrid link phù hợp.

**Kết luận:** **Hybrid DNS forwarding/view mismatch**, không có bằng chứng endpoint NIC hỏng. **Hướng xử lý:** phối hợp DNS/network team thiết kế conditional forwarding đúng zone/resolver và kiểm TCP path; không bật public network access chỉ để chữa 403.

### B. Azure Storage blob PASS nhưng dfs FAIL

**Triệu chứng:** SDK đọc blob thành công, thao tác ADLS Gen2 với `storeexample.dfs.core.windows.net` thất bại.

**Bằng chứng:** Private endpoint chỉ có group `blob` và DNS zone `privatelink.blob.core.windows.net`; DNS `dfs` vẫn trả public result hoặc private alias thiếu IP; dịch vụ bật hạn chế public access.

**Kết luận:** **Thiếu private endpoint/DNS coverage cho subresource dfs** trong thiết kế. **Hướng xử lý:** xác định APIs cần thiết và support matrix của dịch vụ, bổ sung group/zone riêng theo change approval và kiểm cả blob+dfs từ source.

### C. AWS interface endpoint SG inbound chưa cho source

**Triệu chứng:** EC2 A trong cùng VPC resolve service endpoint thành ENI IP private nhưng TCP/443 timeout; EC2 B cùng subnet khác SG gọi được.

**Bằng chứng:** Endpoint ENI SG chỉ allow inbound TCP/443 từ SG của EC2 B; A SG outbound cho phép, route tốt; flow logs nếu có phù hợp deny.

**Kết luận:** **Endpoint-side SG inbound scope** là giả thuyết mạnh nhất. **Hướng xử lý:** xin phép thay rule least privilege cho đúng source SG/port; không mở `0.0.0.0/0` hoặc sửa NACL rộng khi không cần.

### D. AWS endpoint approved, IAM endpoint/resource policy từ chối

**Triệu chứng:** DNS private, TCP và TLS PASS; AWS API trả `AccessDenied`/HTTP 403 chỉ với một role/operation.

**Bằng chứng:** Endpoint State available; ENI SG/route OK; IAM hoặc VPC endpoint/resource policy không cho `Action`/`Resource` của request, có thể giới hạn `SourceVpce`.

**Kết luận:** Lỗi **service authorization**, không phải network reachability. **Hướng xử lý:** phối hợp IAM/security, xem policy evaluation/CloudTrail liên quan theo quyền và mở đúng action/resource nếu business cần; không tắt endpoint policy toàn phần.

### E. GCP PSC consumer endpoint pending acceptance

**Triệu chứng:** Consumer DNS trả PSC forwarding rule IP private; VPC route có đường, nhưng request chưa tới producer backend như kỳ vọng.

**Bằng chứng:** PSC endpoint/producer service attachment connection state yêu cầu acceptance; consumer project chưa được producer allow hoặc quota/region association không phù hợp.

**Kết luận:** **Control-plane connection acceptance** là nghi vấn trọng tâm, không vội sửa DNS hoặc đổi IP. **Hướng xử lý:** kiểm producer allowlist/approval, service attachment, IP/region và quyền theo quy trình; chỉ khi approved mới test TCP/TLS/HTTP.

### F. VPN subnet overlap làm IP endpoint bị coi on-link

**Triệu chứng:** VM trong cloud VNet truy cập endpoint `10.42.7.12`, on-prem không; on-prem route tới địa chỉ này chọn mạng LAN `10.42.0.0/16`.

**Bằng chứng:** Source on-prem phát ARP tìm IP endpoint trên LAN thay vì TCP đi VPN; DNS private trả đúng `10.42.7.12`, nhưng route lookup không chọn VPN.

**Kết luận:** **CIDR overlap** ở on-prem. **Hướng xử lý:** design IPAM/route/translation được network team phê duyệt; không sửa DNS thành public để tránh route overlap khi yêu cầu private-only.

### G. Endpoint NIC IP đổi nhưng DNS A record cũ

**Triệu chứng:** Sau recreate PE, một số clients timeout, một số clients vẫn PASS.

**Bằng chứng:** NIC IP hiện là `10.42.7.12` nhưng private DNS record/cache ở một zone/view còn `10.42.7.99`; clients có khác resolver/TTL.

**Kết luận:** **Stale private DNS record/view**. **Hướng xử lý:** xác minh record owner/integration/zone links, cập nhật đúng source of truth với change control; không ép `/etc/hosts` ở từng máy.

### H. VM direct PASS nhưng Kubernetes Pod bị egress policy chặn

**Triệu chứng:** Node VM của cluster có thể TCP/443 tới endpoint; Pod workload timeout.

**Bằng chứng:** Pod DNS private đúng; Kubernetes NetworkPolicy egress hoặc CNI policy không allow destination private IP/TCP443; flow verdict ghi drop. App có thể có sidecar/proxy khác.

**Kết luận:** **Pod network/identity egress restriction**, không phải cloud endpoint outage. **Hướng xử lý:** mở đúng Pod selector/destination/port hoặc egress gateway theo policy và kiểm negative tests.

### I. Proxy đi public dù VM DNS trả private

**Triệu chứng:** Application SDK trả 403 do public network access disabled; operator trên cùng VM thấy `Resolve-DnsName` private IP và cho rằng cloud lỗi.

**Bằng chứng:** App env dùng `HTTPS_PROXY`; proxy có DNS public view, CONNECT tới public service IP; VM direct TCP private endpoint vẫn PASS. Proxy log xác nhận actual route.

**Kết luận:** **Application proxy path mismatch**. **Hướng xử lý:** phối hợp security/proxy team cấu hình đúng egress/private DNS view hoặc bypass được phê duyệt, không mặc định bỏ proxy để “mở mạng”.

## 23. Lab mô phỏng: đối chiếu DNS, route và xác thực dịch vụ

### 23.1. Dữ liệu giả lập

~~~text
Cloud: Azure, VNet app-vnet 10.42.0.0/16
Private endpoint pe-storage-blob:
  Managed resource: storeexample, group=blob
  Connection status: Approved
  Provisioning: Succeeded
  NIC IP: 10.42.7.12, subnet 10.42.7.0/24

Private DNS zone: privatelink.blob.core.windows.net
  record storeexample A=10.42.7.12
  VNet link: app-vnet

VM app source 10.42.3.20 in app-vnet:
  storeexample.blob.core.windows.net -> CNAME privatelink -> 10.42.7.12
  route to 10.42.7.12: VNet local
  Test-NetConnection 10.42.7.12:443 = PASS
  TLS SNI storeexample.blob.core.windows.net = verified
  Anonymous HTTP GET / = 403
  SDK authorized Blob GET by designated identity = 200

On-prem source 172.25.3.20, connected through ExpressRoute:
  enterprise DNS 172.25.0.53 -> public address
  TCP direct 10.42.7.12:443 = timeout
  no private-zone conditional forwarder
  no usable route to 10.42.7.0/24 over hybrid path
~~~

### 23.2. Câu hỏi tự kiểm tra kèm đáp án

**Câu 1.** Vì sao anonymous HTTP 403 trên VM không chứng minh private endpoint lỗi?

*Đáp án:* DNS trả IP private, TCP kết nối và TLS verified. HTTP 403 là response API cho yêu cầu **không được xác thực/ủy quyền**; một SDK operation dùng identity hợp lệ trả HTTP 200.

**Câu 2.** DNS record có khớp IP endpoint NIC trong lab không?

*Đáp án:* Có, cùng `10.42.7.12`. Nhưng kết quả này chỉ chứng minh tên→IP đúng trong VNet; client ở nơi khác vẫn cần DNS và route riêng.

**Câu 3.** Hai nguồn trả public và private IP có nhất thiết là DNS bị hỏng toàn bộ?

*Đáp án:* Không; split-horizon tạo những câu trả lời khác nhau theo thiết kế. Nhưng nếu on-prem bắt buộc private-only, DNS view public là **mismatch với yêu cầu nguồn on-prem**.

**Câu 4.** Chỉ thêm DNS conditional forwarder có chữa TCP timeout on-prem không?

*Đáp án:* Chưa. Route tới `10.42.7.0/24` cũng đang thiếu; DNS trả private IP mà không có route vẫn timeout.

**Câu 5.** Chỉ thêm route mà DNS on-prem còn trả public IP thì sao?

*Đáp án:* App có thể vẫn kết nối IP public, route mới cho private IP **không được sử dụng**. Cần đồng bộ cả hai đường DNS và network.

**Câu 6.** Khi DNS trả IP private, TLS SNI/Host cần dùng gì?

*Đáp án:* Hostname dịch vụ chuẩn `storeexample.blob.core.windows.net`, không thay bằng IP hoặc private alias tùy ý.

**Câu 7.** `curl --resolve` có vai trò gì trong lab?

*Đáp án:* Ép IP để tách lỗi DNS, nhưng giữ hostname URL/SNI cho TLS; nó không sửa DNS hoặc chứng minh policy cho phép bypass proxy.

**Câu 8.** `Test-NetConnection IP -Port 443` PASS chứng minh role có quyền đọc storage chưa?

*Đáp án:* Chưa. TCP không gửi API operation và không kiểm authorization.

**Câu 9.** Nếu endpoint state là Pending, ưu tiên kiểm gì?

*Đáp án:* Connection acceptance/provider approval, service target/subresource, provisioning/ENI trước khi sửa DNS hay firewall.

**Câu 10.** Vì sao Blob endpoint không tự bao phủ DFS?

*Đáp án:* `blob` và `dfs` là nhóm/hostname khác khi dịch vụ hỗ trợ; cần biết SDK dùng subresource nào và DNS zone nào.

**Câu 11.** Với AWS interface endpoint, SG cần được kiểm ở đâu?

*Đáp án:* Endpoint ENI SG inbound theo source/port và source SG egress; AWS gateway endpoint có route target/prefix-list semantics khác.

**Câu 12.** Tại sao AWS NACL có thể làm timeout dù SG allow?

*Đáp án:* NACL **stateless**, cần cho phép chiều reply tới **client ephemeral port**, bên cạnh chiều TCP/443.

**Câu 13.** AWS API trả AccessDenied chỉ cho role B; điều tra gì?

*Đáp án:* IAM action/resource, endpoint policy, resource policy và điều kiện endpoint/VPC identity, không vội mở route/SG rộng khi TCP/TLS đã tốt.

**Câu 14.** GCP PSC endpoint có IP riêng nhưng connection pending; sửa DNS có đủ không?

*Đáp án:* Không. Consumer/producer connection phải được chấp thuận nếu loại target yêu cầu, đồng thời đúng service attachment, project và region.

**Câu 15.** VM host truy cập được endpoint, Pod Kubernetes timeout; kiểm đâu?

*Đáp án:* Pod DNS, CNI NetworkPolicy/egress, proxy/sidecar, SNAT/SG-for-Pods và actual route, không lấy node test thay Pod.

**Câu 16.** VM resolver trả IP private nhưng app dùng HTTPS_PROXY; có chắc app đi private không?

*Đáp án:* Không. App có thể TCP tới proxy; proxy tự resolve hostname ra public IP. Cần proxy logs và peer thực.

**Câu 17.** CIDR on-prem trùng endpoint subnet; dấu hiệu gì?

*Đáp án:* On-prem route lookup chọn LAN/on-link và phát ARP tìm endpoint IP thay vì gửi TCP qua tunnel. Cần route + capture làm chứng cứ.

**Câu 18.** DNS A record cache cũ; có nên flush DNS cả doanh nghiệp lập tức?

*Đáp án:* Không. Kiểm source of truth, NIC IP, record, TTL và những resolver bị ảnh hưởng; thay đổi có phê duyệt và theo dõi propagation.

**Câu 19.** HTTP 403 từ proxy giống HTTP 403 managed service không?

*Đáp án:* Không. Phân biệt qua response source, proxy log, cloud service error code và request ID.

**Câu 20.** Positive test một lần có chứng minh private endpoint HA đủ không?

*Đáp án:* Chưa. Kiểm nhiều source/AZ/region theo thiết kế, DNS answers/TTL, IP families, authenticated operations, failover và negative tests.

**Câu 21.** Vì sao không sửa app URL thành `https://10.42.7.12`?

*Đáp án:* Có thể phá certificate SAN/SNI, HTTP Host/resource routing và SDK signing/audience.

**Câu 22.** Negative tests nào quan trọng sau khi sửa?

*Đáp án:* Nguồn và identity không được phép vẫn bị từ chối, public access vẫn chặn nếu private-only, proxy policy không bị bypass và TLS verification còn bật.



## 24. Ma trận phân biệt DNS, mạng và API auth

| DNS tại source | TCP private IP | TLS verify | HTTP/API | Hướng kết luận |
| --- | --- | --- | --- | --- |
| NXDOMAIN | Chưa có IP | — | — | Zone/forwarder/record, không chỉnh IAM |
| Trả public | Private IP test PASS | Có | Public path 403 | App không dùng private DNS/proxy path dự kiến |
| Trả private | Timeout | — | — | Endpoint approval, route/SG/NSG/NACL/VPN/return path |
| Trả private | TCP PASS | FAIL | — | TLS SNI/CA/certificate/inspection |
| Trả private | TCP PASS | PASS | 401/403 | IAM/resource/endpoint policy hoặc HTTP proxy |
| Trả private | TCP PASS | PASS | 404 | Resource/URL/API route sai |
| Trả private | TCP PASS | PASS | 429 | Quota/rate limit |
| Trả private | TCP PASS | PASS | 5xx | Upstream/provider/backend/SDK, tra request ID |
| Trả private | TCP PASS | PASS | 2xx | Operation cụ thể đã thành công; vẫn cần negative tests |

`traceroute`/`tracert` dừng giữa cloud fabric chưa chứng minh mất kết nối: ICMP TTL exceeded có thể không được hỗ trợ hoặc bị lọc. Ưu tiên route metadata, flow logs và TCP probes đúng endpoint/port.

## 25. Runbook chẩn đoán 15 bước

1. **Chốt sự cố:** source workload, account/subscription/project, region, URL/FQDN, method/port, UTC window, error/request ID và phạm vi ảnh hưởng.
2. **Phân loại đường private:** AWS interface/gateway, Azure Private Endpoint/service endpoint, GCP PSC/Private Google Access hoặc peering-based managed service.
3. **Chốt managed resource:** resource ID, group/subresource, canonical hostname và actual API operation.
4. **Kiểm endpoint metadata:** connection approval, provisioning, NIC/ENI/forwarding rule, IP, subnet, AZ/region, control-plane errors.
5. **Kiểm DNS đúng source:** resolver, A/AAAA/CNAME chain, TTL, record IP so với NIC/ENI; kiểm proxy DNS view.
6. **Kiểm private zone/link:** VPC association, Azure VNet link, Cloud DNS visibility/PSC record.
7. **Nếu hybrid:** conditional forwarding/inbound resolver, UDP/TCP53, DNS loops, split-horizon.
8. **Xem actual app peer:** endpoint IP, public IP hay corporate proxy; Pod/VM/service khác environment không?
9. **Kiểm routing:** guest route, VPC/VNet peering/transit/hub/UDR, VPN/ER/DX/Interconnect, CIDR overlap/return path.
10. **Kiểm security:** source egress, endpoint SG/NSG, NACL hai chiều, firewall/NVA, Kubernetes CNI/NetworkPolicy.
11. **Đo TCP đúng IP:port:** SYN/SYN-ACK/ACK, timeout vs RST; ghép packet/flow logs theo quyền.
12. **Đo TLS giữ hostname/SNI:** SAN/issuer/chain/trust/proxy interception; không tắt TLS verification.
13. **Đo API đúng identity:** operation an toàn, IAM/resource/endpoint policies và service request ID.
14. **Kết luận theo bằng chứng:** chỉ rõ điểm đầu tiên flow lệch dự kiến và giả thuyết cạnh tranh chưa loại trừ.
15. **Chỉ sửa sau phê duyệt:** scope nhỏ nhất, owner, rollback, positive/negative tests và monitoring.

### 25.1. Tám câu hỏi trước khi thay một rule

~~~text
1. App thực dùng private endpoint IP này hay proxy/public path?
2. Resolver và DNS view của đúng process đã xác nhận?
3. Endpoint approved, resource/subresource đúng chưa?
4. Có packet/flow evidence chặn ở rule hoặc route cụ thể?
5. Proxy, VPN, NVA, CNI hoặc SNAT làm source khác?
6. Đã xem service error code/IAM nếu trả HTTP 403?
7. Rule mới có mở public egress/ingress ngoài ý định?
8. Có baseline, change approval và rollback?
~~~

Không dùng `az network private-endpoint delete`, `aws ec2 delete-vpc-endpoints`, `gcloud compute forwarding-rules delete` hoặc mở SG `0.0.0.0/0` để “thử”. Thay đổi không được phê duyệt có thể gây outage và làm mất ranh giới bảo mật.

## 26. Thay đổi an toàn và nghiệm thu theo từng lớp

| Bằng chứng rõ | Thay đổi cân nhắc sau phê duyệt | Xác minh |
| --- | --- | --- |
| Private zone trỏ NIC/ENI IP cũ | Sửa DNS record/integration tại source of truth | FQDN→current private IP, TTL/cache trên nhiều resolvers |
| VNet/VPC chưa có private DNS view | Gắn zone association/link đúng network | Chỉ nguồn được phép dùng private answer |
| On-prem DNS forwarding sai | Conditional forwarding/inbound resolver đúng scope | On-prem FQDN→private, UDP/TCP53 qua tunnel |
| Endpoint approval pending | Service owner/producer approve đúng connection | Status approved rồi DNS, TCP/TLS/API |
| AWS endpoint ENI SG chặn client | Inbound TCP từ đúng SG/CIDR/port | Client cần thiết PASS, nguồn trái phép vẫn bị chặn |
| NACL thiếu return rule | Cân đối ingress/egress stateless đúng ports | SYN/SYN-ACK/ACK thành công không mở quá rộng |
| Route hybrid thiếu | Bổ sung prefix/next hop đúng route table | Private IP reachable, không phá route khác |
| App qua proxy public | Sửa proxy DNS/egress design hoặc bypass được phép | Actual peer đúng, public access vẫn bị giới hạn |
| Service AccessDenied | IAM/resource/endpoint policy đúng action/resource | Operation hợp lệ PASS, role khác vẫn denied |
| TLS SAN/issuer sai | Sửa URL/SNI/trust/chain theo security review | TLS verified không insecure, hostname hợp lệ |

### 26.1. Positive tests

- Hostname dịch vụ **chuẩn** được resolver thực trả về IP endpoint **hiện hành**, trong đúng VPC/VNet/VPN.
- Actual client TCP peer là đúng private endpoint hoặc egress gateway private theo thiết kế, không phải một public proxy ngoài ý định.
- TCP/TLS kết nối qua đúng port; hostname/SNI/certificate verification **không bị tắt**.
- API dùng đúng identity và least privilege, trả kết quả operation hợp lệ.
- Request IDs và telemetry chứng minh giao dịch thuộc endpoint/resource đã định, không phải HTTP 200 từ cache hoặc resource khác.

### 26.2. Negative tests

- Source SG/subnet/VPC/Pod ngoài allowlist vẫn không truy cập trái phép.
- Public endpoint tiếp tục bị hạn chế nếu yêu cầu private-only; DNS fallback không tạo fail-open.
- Identity không được cấp quyền vẫn nhận `AccessDenied`.
- Proxy/egress gateway policy còn hiệu lực; không bypass control ngoài phạm vi.
- FQDN/port/subresource ngoài scope không được mở do rule quá rộng.

Nếu negative tests không được ủy quyền tại production, dùng môi trường lab/tenant test hoặc existing allow/deny logs. Không phát requests vượt policy khi chưa được phép.

### 26.3. Regression, kết nối mới và HA

Endpoint có thể có nhiều ENIs/IPs/zones hoặc resolver endpoints theo dịch vụ. Khi thay đổi:

- Thử nhiều source subnets/AZ/regions theo thiết kế, không chỉ một máy.
- Kiểm DNS multiple answers và TTL; một IP unreachable có thể gây lỗi có vẻ ngẫu nhiên.
- Kiểm connection pools, retries, TLS session reuse và DNS cache; dùng **fresh connections** khi xác minh route đã đổi.
- So error rate/p95/p99 và API operations với baseline.
- Đảm bảo public fallback và failover không tạo rủi ro data exfiltration ngoài policy.

## 27. Những hiểu nhầm thường gặp

| Nhận định sai | Thực tế |
| --- | --- |
| “Private endpoint tồn tại nên DNS phải trả private ở mọi mạng” | Private zone/view/association và hybrid forwarding khác theo source |
| “DNS trả private nghĩa là private route thông” | Route, SG/NSG/NACL, VPN, endpoint state và TCP vẫn có thể lỗi |
| “TCP/443 PASS chứng minh role có quyền storage API” | TLS và IAM/resource authorization vẫn phải kiểm |
| “HTTP 403 là firewall chặn packet” | HTTP responder đã trả status: IAM/resource/endpoint policy hoặc proxy |
| “AWS gateway endpoint có endpoint ENI SG giống interface endpoint” | Gateway endpoint dùng route table/prefix-list target với semantics khác |
| “Azure Service Endpoint và Private Endpoint là một” | Service Endpoint không phải NIC private IP endpoint kiểu Private Link |
| “PSC luôn tự tạo private DNS cho mọi managed API” | PSC DNS phụ thuộc target/service/zone/consumer configuration |
| “Approved endpoint chứng minh app đi qua endpoint đó” | App có thể dùng public DNS, HTTP proxy hoặc route khác |
| “VM gọi được thì Kubernetes Pod cũng gọi được” | Pod có CoreDNS/CNI NetworkPolicy/proxy/identity khác |
| “Peering có route là DNS sẽ biết private zone” | DNS forwarding/zone association là bước riêng |
| “Đổi URL ứng dụng thành IP private sẽ đúng hơn” | Có thể sai TLS SAN/SNI, Host, API signatures và resource routing |
| “Bật public access để test là vô hại” | Có thể mở ingress/egress, mất private-only security posture |
| “Ping không trả lời là endpoint down” | ICMP có thể không được endpoint/network fabric hỗ trợ |
| “Hai VPC/VNet peered nghĩa là transit mọi spoke” | Peering/transit giới hạn theo provider và kiến trúc |
| “SG stateful nghĩa NACL khỏi cần return rule” | AWS NACL stateless, kiểm đủ hai chiều |
| “CNAME private alias là endpoint IP” | CNAME chỉ chuyển tên, cần record private A/AAAA và NIC/ENI IP thật |

## 28. Mẫu biên bản điều tra để đối chiếu nhiều đội

~~~text
Incident ID, owner, UTC window, timezone/clock offset:
Cloud provider, account/subscription/project, region/zone:
Managed service, resource ID, subresource/group ID, endpoint FQDN:
Private connectivity type: AWS Interface/Gateway, Azure PE, GCP PSC...
Endpoint object ID, provisioning/approval/connection state:
Endpoint NIC/ENI/forwarding rule, private IP, subnet/AZ:
Client workload (VM/Pod/serverless/on-prem), source IP/NIC/identity:
App URL/Host/SNI, SDK version, method/action, proxy environment:
DNS resolver thực, A/AAAA/CNAME, TTL, server/view/private zone:
Zone association/VNet link/conditional forwarder/Resolver:
IP answer so NIC IP; DNS cache/views khác nhau theo source:
Source route lookup, peering/TGW/hub/NVA/UDR/VPN/DX/ER/Interconnect:
SG/NSG/NACL effective rules, cloud firewall/CNI, return path:
TCP SYN/SYN-ACK/ACK/RST/timeout, destination IP:port thật:
TLS issuer/SAN/chain/SNI/trust, verify result:
HTTP status, API error code, cloud request/correlation ID:
IAM/resource/endpoint policy, managed service network restrictions:
PCAP/flow logs source/interface/time/filter/sample limitations:
Source-by-source positive/negative comparison, IPv4/IPv6:
Giả thuyết ủng hộ/bác bỏ và khoảng trống bằng chứng:
Proposed minimal change, blast radius, security review:
Approval, backup/GitOps, rollback plan và owner:
Validation fresh requests, DNS TTL, TCP/TLS/API, negative tests:
Error rate/latency monitoring và người nghiệm thu:
~~~

### 28.1. Ví dụ kết luận dựa trên bằng chứng

> **Triệu chứng:** VM trong VNet truy cập Storage Blob qua private endpoint thành công; ứng dụng on-prem qua ExpressRoute nhận HTTP 403. Doanh nghiệp yêu cầu private-only network access.
>
> **Bằng chứng:** Endpoint connection `Approved` và provisioning `Succeeded`, NIC `10.42.7.12`; private DNS zone có record đúng, gắn với VNet ứng dụng. VM resolve canonical hostname ra `10.42.7.12`, TCP/443/TLS PASS và authorized Blob GET trả 200. On-prem resolver trả **public IP**, không có conditional forwarding vào private view. Proxy/access logs cho thấy on-prem request đi theo public path bị service network policy từ chối; hybrid route đến `10.42.7.0/24` chưa có.
>
> **Kết luận:** Hai vấn đề được khoanh vùng ở **hybrid DNS forwarding** và **private TCP routing** của on-prem. Private endpoint tại VNet đã hoạt động với VM; không có căn cứ mở public access hoặc thay service IAM.
>
> **Hướng xử lý:** Network/DNS team thiết kế conditional forwarding tới resolver private đúng VNet/zone và bổ sung route/hybrid firewall cho `10.42.7.12:443` theo phạm vi cho phép. Sau phê duyệt, nghiệm thu DNS→private IP, TCP/TLS/SNI, Blob API 2xx với identity hợp lệ; public path và unauthorized identity tiếp tục bị từ chối.

## 29. Bài kiểm tra tư duy tổng hợp

Giả sử một AWS workload ở VPC B gọi managed service qua **interface endpoint ở VPC A** (thiết kế có VPC connectivity phù hợp). DNS trong VPC B trả **public service hostname answer**, trong khi ứng dụng bắt buộc truy cập private-only. Trên VPC A, endpoint State available, ENI security group inbound chỉ cho source SG của một nhóm workload trong VPC A. Có ba giả thuyết:

1. **DNS VPC B** không dùng private endpoint DNS view/Resolver routing phù hợp.
2. **VPC network path/security** từ VPC B tới endpoint ENI chưa được phép.
3. **IAM/resource policy** không cho role/operation của app.

**Thứ tự kiểm:** (a) từ app trong VPC B xác nhận DNS resolver, actual response IP, proxy; (b) kiểm VPC association/Resolver và actual destination; (c) kiểm peering/transit/SG/route/NACL và endpoint ENI reachable; (d) test TCP/TLS giữ hostname từ đúng nguồn; (e) chỉ khi có API response `AccessDenied` mới dùng IAM/endpoint policy như giả thuyết nguyên nhân **của response đó**. Có thể **nhiều lớp đồng thời sai**; sửa DNS không tự giải quyết SG.

**Câu hỏi cuối:** Nếu sau sửa DNS và SG, request API qua private endpoint đã PASS, vì sao vẫn cần negative test? Vì rule quá rộng có thể cho VPC/identity ngoài phạm vi truy cập. Phải xác minh **nguồn trái phép còn bị chặn, public path không được tự động dùng để fallback**, và TLS verification vẫn bật.

## 30. Ghi nhớ

**Private endpoint là một điểm vào mạng riêng đến managed service, không phải bảo đảm mọi workload đã dùng đúng đường hoặc có quyền gọi API.** Một kết nối private-only đòi hỏi đồng thời **DNS private view đúng theo nguồn**, **endpoint/resource/connection state hợp lệ**, **routing và SG/NSG/NACL/CNI cho protocol/port**, **TLS hostname/SNI/certificate phù hợp**, và **service identity/resource authorization** đúng. AWS interface endpoint, Azure Private Endpoint và Google Cloud PSC có tư duy chẩn đoán tương đồng nhưng **DNS, approval, network controls và endpoint type không giống hệt nhau**.

Trình tự nên nhớ: **chốt source/identity/FQDN/subresource → đối chiếu DNS A/AAAA/CNAME với endpoint NIC/ENI IP → kiểm private zone link/conditional forwarding trong VPC/VNet/on-prem → đọc endpoint approval/provisioning → kiểm route/peering/VPN và SG/NSG/NACL/CNI/proxy → xác minh TCP handshake → TLS giữ hostname/SNI → HTTP/API auth và request ID → chỉ sửa ranh giới đã chứng minh có lỗi, phạm vi hẹp, có phê duyệt/rollback và positive/negative tests**. Kiểm bằng chứng ở từng lớp là cách đáng tin hơn việc thay đổi DNS, firewall hoặc service policy theo phỏng đoán.
