# Network policy

Network policy (chính sách kiểm soát lưu lượng mạng) là tập hợp quy tắc xác định nguồn nào được phép kết nối tới đích nào, theo hướng nào, qua giao thức và cổng nào, trong điều kiện nào. Policy có thể được thực thi tại firewall, cloud security group, network ACL, host, container platform, Kubernetes hoặc service mesh. Mục tiêu là giới hạn đường truyền cần thiết giữa người dùng, workload, dịch vụ và vùng mạng, đồng thời giảm khả năng truy cập ngoài dự kiến khi một thành phần bị xâm nhập.

Trong network attack surface, network policy giúp chuyển sơ đồ kết nối thành các kiểm soát có thể triển khai, kiểm tra và giám sát. Nếu không có policy rõ ràng, các subnet hoặc workload thường có thể kết nối rộng hơn nhu cầu. Khi đó, một điểm yếu ở ứng dụng public có thể tạo đường tới database, cache, management endpoint hoặc dịch vụ nội bộ khác.

Network policy không thay thế xác thực và phân quyền ở ứng dụng. Policy mạng quyết định kết nối có thể đi qua hay không; service identity xác định workload nào đang gọi; authorization quyết định caller được làm gì. Ba lớp này cần phối hợp để giảm rủi ro di chuyển ngang và truy cập dữ liệu ngoài phạm vi.

## 1. Mục tiêu và phạm vi của network policy

Một policy tốt trả lời các câu hỏi:

- Nguồn nào cần kết nối?
- Đích nào cần nhận kết nối?
- Kết nối theo hướng ingress hay egress?
- Giao thức và port nào được yêu cầu?
- Kết nối phục vụ chức năng nghiệp vụ hoặc vận hành nào?
- Caller được xác định bằng IP, subnet, workload identity, namespace, service account hay thuộc tính khác?
- Policy được thực thi ở lớp nào và có thể bị bypass qua đường nào?
- Ai sở hữu rule, ai phê duyệt và khi nào cần rà soát lại?

Network policy có thể áp dụng cho nhiều phạm vi:

| Phạm vi | Ví dụ | Mục đích |
|---|---|---|
| Network zone | User, application, database, management subnet | Phân tách vùng theo mức độ tin cậy |
| Host | Firewall trên máy chủ hoặc VM | Giới hạn kết nối tới tiến trình trên host |
| Cloud resource | Security group, network ACL, firewall policy | Kiểm soát lưu lượng giữa resource và subnet |
| Container | Network policy của nền tảng container | Giới hạn traffic giữa container hoặc pod |
| Kubernetes workload | NetworkPolicy theo pod và namespace | Kiểm soát east-west và north-south traffic trong cluster |
| Service mesh | Authorization và traffic policy giữa service | Kiểm soát ở tầng service/application protocol |

Cần ghi rõ policy nào đang là nguồn thực thi chính. Một rule trong tài liệu hoặc manifest chưa chắc đã có hiệu lực nếu controller, CNI, firewall hoặc route không áp dụng nó.

## 2. Mô hình luồng và ranh giới tin cậy

Trước khi viết rule, hãy lập bản đồ luồng dữ liệu và kết nối. Phân vùng theo vai trò và mức độ nhạy cảm giúp xác định nơi cần đặt ranh giới.

Ví dụ các vùng thường gặp:

- **Internet/edge:** người dùng, đối tác và lưu lượng từ mạng công cộng.
- **DMZ/ingress:** CDN, WAF, reverse proxy, ingress gateway và load balancer.
- **Application:** frontend, API và workload xử lý nghiệp vụ.
- **Data:** database, cache, search và object storage endpoint.
- **Management:** SSH/RDP, control plane, deployment agent và giao diện quản trị.
- **Observability:** metrics, logging, tracing và monitoring collector.
- **Shared services:** DNS, identity provider, time service, message broker và secrets service.

Một luồng cần mô tả nguồn, đích, hướng, giao thức, port, danh tính, dữ liệu và mục đích. Ví dụ: API workload trong application zone cần kết nối TCP tới database service trên port database; database không cần nhận kết nối trực tiếp từ user subnet hoặc Internet.

Không nên chỉ chia mạng theo vị trí vật lý hoặc CIDR. Các workload cùng subnet có thể có mức tin cậy khác nhau. Ngược lại, các dịch vụ ở subnet khác nhau có thể cần trao đổi nếu có danh tính và policy rõ ràng. Phân vùng nên dựa trên chức năng, dữ liệu, mức đặc quyền và đường tấn công.

## 3. Ingress và egress policy

Network policy thường kiểm soát hai hướng:

- **Ingress:** lưu lượng đi vào workload, host, subnet hoặc service.
- **Egress:** lưu lượng đi ra từ workload tới đích khác.

Kiểm soát ingress giúp giới hạn ai có thể gọi dịch vụ. Kiểm soát egress giúp ngăn workload kết nối tùy ý tới Internet, mạng nội bộ hoặc dịch vụ nhạy cảm.

Ví dụ:

| Workload | Ingress cần thiết | Egress cần thiết |
|---|---|---|
| Web frontend | Từ ingress/load balancer | API, DNS, dịch vụ cần thiết |
| API service | Từ frontend hoặc API gateway | Database, identity provider, message broker |
| Database | Từ các API workload được duyệt | Backup, monitoring hoặc replication |
| Monitoring agent | Từ collector hoặc control plane theo thiết kế | Monitoring backend |
| Management service | Từ admin network hoặc bastion | Identity, logging và control plane cần thiết |

Không nên chỉ tập trung ingress. Một workload bị xâm nhập có thể dùng egress để tải công cụ, gửi dữ liệu ra ngoài hoặc dò tìm dịch vụ khác. Egress allowlist giúp hạn chế đường đi và tạo tín hiệu phát hiện bất thường.

Cần xác định cả traffic khởi tạo từ workload lẫn traffic phản hồi. Với firewall stateful, traffic trả lời của một kết nối đã được thiết lập thường được theo dõi tự động. Với ACL hoặc firewall stateless, cần quy định cả hai chiều và dải port tạm thời theo cơ chế nền tảng.

## 4. Default deny và allowlist

Default deny nghĩa là từ chối lưu lượng nếu không có rule cho phép rõ ràng. Cách tiếp cận này giúp policy dễ giải thích và giảm nguy cơ một dịch vụ mới tự động được mở cho toàn mạng.

Quy trình thiết kế:

1. Xác định các luồng hợp lệ từ ứng dụng, dependency và vận hành.
2. Ghi lại source, destination, protocol, port, direction và owner.
3. Bắt đầu với policy từ chối mặc định trong phạm vi phù hợp.
4. Thêm các rule allow tối thiểu cho luồng đã xác nhận.
5. Kiểm tra DNS, health check, monitoring, backup và các dependency nền tảng.
6. Thử nghiệm từ nguồn được phép và không được phép.
7. Theo dõi log deny để phát hiện dependency bị bỏ sót.
8. Rà soát và loại bỏ rule tạm thời hoặc không còn sử dụng.

Default deny cần triển khai theo từng vùng hoặc workload với kế hoạch chuyển đổi. Áp dụng đột ngột ở phạm vi lớn có thể làm gián đoạn DNS, identity, monitoring, backup hoặc các luồng vận hành quan trọng. Nên thu thập flow evidence, thử nghiệm ở staging và triển khai theo từng bước có rollback.

Allowlist cần cụ thể. Rule “mọi nguồn trong private CIDR tới mọi port” thường quá rộng. Nếu không thể dùng identity-based selector, hãy giới hạn subnet, security group, interface, protocol và port theo nhu cầu đã xác minh.

## 5. Thành phần của một network rule

Một rule dễ quản trị cần có đủ thông tin để hiểu vì sao nó tồn tại và cách kiểm tra.

| Trường | Mô tả |
|---|---|
| Rule ID | Định danh duy nhất |
| Direction | Ingress hoặc egress |
| Source | IP, CIDR, subnet, security group, namespace, pod hoặc service identity |
| Destination | Resource, workload, subnet hoặc service đích |
| Protocol | TCP, UDP, ICMP hoặc giao thức được hỗ trợ |
| Port | Port đơn, dải port hoặc tập port cần thiết |
| Action | Allow, deny hoặc hành vi theo thứ tự ưu tiên của nền tảng |
| Environment | Production, staging, development hoặc sandbox |
| Purpose | Luồng nghiệp vụ hoặc vận hành được phục vụ |
| Owner | Nhóm chịu trách nhiệm |
| Approver | Người hoặc vai trò phê duyệt |
| Expiration | Thời điểm hết hạn đối với ngoại lệ tạm thời |
| Evidence | Ticket, flow log, sơ đồ hoặc tài liệu hỗ trợ |
| Review date | Ngày rà soát gần nhất |

Không phải nền tảng nào cũng dùng cùng mô hình ưu tiên rule. Một số firewall xử lý theo thứ tự, một số dùng tập rule hợp nhất, một số có allow/deny riêng và một số policy được cộng dồn. Cần hiểu chính xác semantics của lớp thực thi trước khi kết luận một rule allow hoặc deny sẽ thắng rule khác.

## 6. Stateful và stateless filtering

Stateful firewall theo dõi trạng thái kết nối và có thể tự cho phép traffic phản hồi thuộc một kết nối đã được thiết lập. Stateless filtering đánh giá từng packet theo rule mà không duy trì đầy đủ trạng thái phiên.

| Đặc điểm | Stateful | Stateless |
|---|---|---|
| Theo dõi kết nối | Có bảng trạng thái hoặc cơ chế tương đương | Không dựa vào trạng thái kết nối |
| Traffic phản hồi | Thường được cho phép theo phiên đã mở | Cần rule phù hợp cho chiều phản hồi |
| Quản lý rule | Có thể đơn giản hơn cho luồng hai chiều | Cần xem cả hai chiều và port tạm thời |
| Tài nguyên | Có chi phí lưu trạng thái kết nối | Ít phụ thuộc trạng thái phiên |
| Rủi ro cấu hình | Session timeout và state handling | Thiếu rule phản hồi hoặc mở dải port quá rộng |

Security group ở nhiều nền tảng cloud thường có tính stateful, trong khi network ACL thường hoạt động stateless; tuy nhiên cần xác minh tài liệu và hành vi của nền tảng cụ thể. Không nên áp dụng giả định của một cloud provider cho mọi firewall hoặc thiết bị mạng.

Với stateless rule, cần hiểu port nguồn tạm thời của client, traffic phản hồi và cách hệ điều hành chọn ephemeral port. Không mở một dải port quá rộng nếu có thể giới hạn theo kiến trúc và tài liệu nền tảng.

## 7. Network policy trong cloud

Cloud network policy có thể gồm security group, network ACL, route table, cloud firewall, private endpoint policy và policy gắn với load balancer hoặc network interface.

Các lớp này có vai trò khác nhau:

- **Security group:** thường gắn với network interface hoặc resource, kiểm soát ingress/egress theo nguồn, đích, protocol và port.
- **Network ACL:** thường áp dụng ở subnet, có thể là stateless và xử lý rule theo thứ tự.
- **Cloud firewall:** cung cấp policy tập trung cho lưu lượng đi qua một ranh giới hoặc điểm kiểm soát.
- **Route table:** quyết định đường đi, nhưng route tồn tại không đồng nghĩa policy cho phép traffic.
- **Private endpoint policy:** giới hạn consumer hoặc resource có thể truy cập dịch vụ private.
- **Load balancer policy:** xác định listener, backend và đường chuyển tiếp tới service.

Cần đánh giá kết hợp route và filtering. Một kết nối chỉ thành công khi có đường đi phù hợp và mọi lớp kiểm soát trên đường đó cho phép. Tuy nhiên, một lớp allow rộng có thể không tạo exposure nếu lớp khác chặn; ngược lại, thay đổi route hoặc peering có thể làm một rule cũ trở nên nguy hiểm.

Rà soát cloud policy cần xem cả IPv4 và IPv6, cross-account access, peering, transit gateway, VPN, NAT, public endpoint và các rule được tạo tự động bởi service. Không chỉ kiểm tra console; hãy đối chiếu IaC, API export và trạng thái runtime.

## 8. NetworkPolicy trong Kubernetes

Kubernetes NetworkPolicy là tài nguyên API để kiểm soát lưu lượng tới và từ pod được chọn trong một namespace. Policy được thực thi bởi network plugin (CNI) hỗ trợ NetworkPolicy. Chỉ tạo manifest không bảo đảm traffic đã bị lọc nếu cluster dùng CNI không hỗ trợ hoặc cấu hình thực thi chưa đúng.

Một số quy tắc quan trọng:

- NetworkPolicy là tài nguyên namespaced và chọn pod bằng podSelector.
- policyTypes xác định hướng ingress, egress hoặc cả hai được policy áp dụng.
- Khi một pod bị cô lập cho một hướng, chỉ traffic được cho phép bởi các NetworkPolicy áp dụng cho pod đó mới được đi qua theo hướng đó.
- Các rule allow từ nhiều NetworkPolicy áp dụng cho cùng pod được cộng dồn; một policy allow không ghi đè policy allow khác.
- podSelector và namespaceSelector trong cùng một peer kết hợp theo logic AND.
- NetworkPolicy chuẩn không cung cấp mô hình deny rule có thứ tự ưu tiên giống mọi firewall; các policy allow có tính additive.
- NetworkPolicy chuẩn chủ yếu kiểm soát theo pod, namespace, IP block, protocol và port; không tự cung cấp policy theo FQDN hoặc đầy đủ ngữ nghĩa L7.

Ví dụ default deny ingress và egress cho mọi pod trong namespace:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-all
  namespace: app
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
~~~

Policy trên chọn mọi pod trong namespace app và cô lập cả hai hướng. Vì không khai báo rule allow, các kết nối mới tới và từ những pod đó bị chặn, ngoại trừ hành vi đặc biệt của nền tảng hoặc traffic không nằm trong phạm vi thực thi của NetworkPolicy.

Ví dụ cho phép API pod nhận traffic từ frontend namespace và kết nối tới database pod:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-traffic
  namespace: app
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes:
    - Ingress
    - Egress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: frontend
          podSelector:
            matchLabels:
              app: web
      ports:
        - protocol: TCP
          port: 8080
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: data
          podSelector:
            matchLabels:
              app: database
      ports:
        - protocol: TCP
          port: 5432
~~~

Trong mỗi peer ở ví dụ, namespaceSelector và podSelector cùng nằm trong một phần tử nên cả hai điều kiện phải khớp. Cần điều chỉnh label, namespace và port theo cluster thực tế. Nếu API cần DNS, identity provider, telemetry hoặc dịch vụ khác, phải bổ sung egress rule tương ứng.

## 9. DNS và các dependency nền tảng

Khi bật default deny egress, workload có thể mất khả năng phân giải DNS. Một ứng dụng không thể gọi service bằng hostname nếu không truy cập được resolver được cấu hình.

Cần xác định:

- Resolver nào được pod, host hoặc VM sử dụng.
- DNS chạy qua UDP, TCP hay cả hai.
- Resolver nằm trong namespace, subnet hoặc network zone nào.
- Có DNS proxy, node-local cache hoặc service mesh DNS interception không.
- DNS query có đi tới resolver bên ngoài cluster không.
- Có yêu cầu giới hạn domain hoặc ghi nhận truy vấn không.

Kubernetes NetworkPolicy chuẩn thường cho phép rule tới pod DNS theo label và port, nhưng label và topology khác nhau theo cluster. Một số CNI cung cấp FQDN policy mở rộng; đây không phải khả năng portable của NetworkPolicy chuẩn. Cần xác minh cách plugin xử lý DNS, IP được resolve, cache và thay đổi địa chỉ.

Ngoài DNS, default deny egress có thể ảnh hưởng identity provider, secret manager, time service, logging, metrics, backup, package registry và endpoint metadata của cloud. Mỗi dependency cần được xác định theo luồng thực tế và chỉ mở đúng đích cần thiết.

## 10. Network policy và service identity

IP hoặc subnet chỉ mô tả vị trí mạng tại một thời điểm. Trong môi trường autoscaling, container và cloud, địa chỉ có thể thay đổi nhanh. Policy dựa hoàn toàn vào IP có thể khó duy trì và có thể cấp quyền cho workload khác khi IP được tái sử dụng.

Khi nền tảng hỗ trợ, nên kết hợp policy mạng với danh tính workload:

- Service account hoặc workload identity.
- mTLS giữa service.
- Certificate hoặc SPIFFE-like identity theo kiến trúc.
- Security group reference hoặc selector theo resource.
- Authorization policy theo service, namespace hoặc thuộc tính workload.
- Token có audience và scope giới hạn cho dịch vụ đích.

Network policy giảm khả năng kết nối từ nguồn không cần thiết. Service identity xác minh caller. Authorization policy giới hạn hành động và tài nguyên. Không nên dùng một lớp thay thế hoàn toàn các lớp còn lại.

Với dịch vụ nhạy cảm, có thể yêu cầu cả network path được cho phép lẫn danh tính service hợp lệ. Điều này giúp giảm rủi ro khi một host hoặc pod được phép kết nối bị xâm nhập.

## 11. Egress control và giới hạn kết nối ra ngoài

Egress policy giới hạn nơi workload được phép kết nối. Đây là biện pháp quan trọng để giảm khả năng command-and-control, exfiltration và lateral movement.

Các nhóm đích cần phân loại:

- API nội bộ và database.
- Identity provider, secrets service và key management.
- DNS và time service.
- Package registry, container registry và artifact repository.
- SaaS hoặc API đối tác.
- Telemetry, logging và monitoring.
- Internet destination được nghiệp vụ phê duyệt.
- Metadata endpoint hoặc control plane của cloud.

Không nên cho mọi workload egress tới toàn Internet nếu chỉ cần một số dịch vụ cụ thể. Với đích thay đổi IP, có thể dùng egress proxy, service gateway, FQDN-aware firewall hoặc cơ chế tương đương của nền tảng. Phải đánh giá DNS resolution và TLS hostname validation để tránh cho phép nhầm đích.

Không nên chặn egress theo danh sách IP tĩnh mà không có quy trình cập nhật nếu nhà cung cấp sử dụng dải IP thay đổi. Ngược lại, allow toàn bộ domain gốc của một nhà cung cấp có thể rộng hơn nhu cầu. Chọn mức kiểm soát theo khả năng của nền tảng và mức độ nhạy cảm của workload.

## 12. Port, protocol và application-layer policy

Policy lớp mạng thường dựa trên IP, protocol và port. Điều này không nhất thiết xác định được ứng dụng thực tế đang chạy trên port đó. Dịch vụ có thể dùng port không chuẩn, tunnel hoặc multiplex nhiều giao thức trên cùng kết nối.

Khi cần kiểm soát chi tiết hơn, có thể bổ sung:

- L7 policy theo HTTP method, host, path hoặc header.
- Service mesh authorization theo service identity và operation.
- API gateway policy theo route, scope hoặc consumer.
- Database proxy hoặc broker ACL theo user, schema, topic hoặc action.
- TLS inspection chỉ khi có kiến trúc, quyền và yêu cầu phù hợp.

Không nên coi port 443 là traffic đáng tin cậy chỉ vì thường dùng HTTPS. Một workload có thể kết nối tới nhiều dịch vụ khác nhau qua port 443. Cần kết hợp destination, identity, TLS certificate và application authorization.

ICMP và các giao thức vận hành khác cũng cần được cân nhắc. Chặn toàn bộ ICMP có thể ảnh hưởng path MTU discovery và troubleshooting; cho phép quá rộng có thể làm lộ thông tin hoặc hỗ trợ reconnaissance. Xác định loại ICMP cần thiết thay vì dùng quy tắc chung không có lý do.

## 13. Thứ tự ưu tiên, chồng lấn và semantics của policy

Mỗi nền tảng có cách giải quyết rule khác nhau:

- Firewall có thể xử lý theo thứ tự ưu tiên, first-match hoặc policy object.
- Cloud security group có thể hợp nhất các rule allow gắn với một resource.
- Network ACL có thể dùng rule có thứ tự và xử lý stateless.
- Kubernetes NetworkPolicy cộng dồn các rule allow áp dụng cho pod theo từng hướng.
- Service mesh có thể có policy deny/allow và thứ tự ưu tiên riêng tùy implementation.

Vì vậy, không thể chuyển policy giữa các nền tảng chỉ bằng cách sao chép danh sách rule. Cần ghi lại semantics của engine, hành vi khi không có rule khớp, cách xử lý rule trùng, stateful return traffic và tương tác giữa policy ở nhiều lớp.

Khi review một policy set, cần đánh giá effective policy: kết quả cuối cùng sau khi tổng hợp tất cả security group, firewall, route, network policy, host firewall và service mesh policy. Đọc riêng một rule không đủ để biết một luồng có được phép hay không.

## 14. Rule sprawl, ngoại lệ và policy lifecycle

Rule sprawl xảy ra khi policy tích lũy nhiều rule trùng lặp, quá rộng, không còn owner hoặc không còn phục vụ nhu cầu hiện tại. Theo thời gian, các ngoại lệ tạm thời có thể trở thành quyền truy cập lâu dài.

Mỗi rule cần có:

- Mục đích và luồng nghiệp vụ.
- Owner chịu trách nhiệm.
- Nguồn và đích chính xác.
- Protocol, port và direction.
- Thời hạn nếu là ngoại lệ.
- Bằng chứng nhu cầu và phê duyệt.
- Ngày review và tiêu chí thu hồi.

Quy trình lifecycle:

1. Yêu cầu kết nối được tạo từ owner của ứng dụng.
2. Nhóm mạng và bảo mật xác minh luồng, dữ liệu và nguồn/đích.
3. Rule được kiểm tra theo baseline least privilege.
4. Thay đổi được review và triển khai qua IaC hoặc change process.
5. Test xác minh luồng hợp lệ và luồng không hợp lệ.
6. Telemetry được theo dõi sau triển khai.
7. Rule được rà soát định kỳ hoặc khi owner, workload và kiến trúc thay đổi.
8. Rule không còn cần được thu hồi và bằng chứng được lưu lại.

Rule khẩn cấp cần có owner, thời hạn ngắn và bước review sau sự kiện. Không để emergency change trở thành ngoại lệ vĩnh viễn.

## 15. Infrastructure as Code và kiểm soát drift

Network policy nên được quản lý theo cách có thể review, version control và tái triển khai. Infrastructure as Code (IaC) giúp theo dõi thay đổi và giảm cấu hình thủ công không nhất quán.

Cần áp dụng:

- Lưu policy trong repository có kiểm soát truy cập.
- Review diff trước khi áp dụng.
- Dùng module hoặc template chuẩn có default deny và rule tối thiểu.
- Validate schema và policy semantics trong CI.
- Phát hiện CIDR hoặc port quá rộng.
- So sánh trạng thái runtime với cấu hình khai báo.
- Theo dõi thay đổi ngoài pipeline.
- Quản lý secret và credential riêng khỏi policy file.
- Có rollback và quy trình xử lý khi policy mới gây gián đoạn.

IaC không tự bảo đảm policy an toàn. Một template có thể nhân bản rule quá rộng tới nhiều môi trường. Cần policy-as-code hoặc kiểm tra tự động để phát hiện wildcard, public exposure, port quản trị và ngoại lệ thiếu owner.

Drift cần được điều tra: thay đổi thủ công có thể là ứng phó sự cố hợp lệ, nhưng cũng có thể là dấu hiệu cấu hình bị sửa trái phép. Đối chiếu audit log, change ticket và deployment history trước khi khôi phục baseline.

## 16. Kiểm thử network policy

Kiểm thử cần xác minh policy được thực thi ở data plane, không chỉ xác nhận manifest hoặc API đã nhận cấu hình.

Các nhóm kiểm tra:

1. **Allowed flow:** nguồn hợp lệ kết nối được tới đúng service và port.
2. **Denied flow:** nguồn không được phép không thể kết nối.
3. **Ingress/egress:** kiểm tra riêng hai hướng.
4. **Return traffic:** xác minh stateful hoặc stateless behavior đúng như thiết kế.
5. **DNS và dependency:** workload vẫn truy cập được các dịch vụ nền tảng được phê duyệt.
6. **IPv4/IPv6:** policy áp dụng trên cả address family được sử dụng.
7. **Segmentation:** workload ở zone hoặc namespace khác không thể truy cập ngoài phạm vi.
8. **Identity:** kết nối từ nguồn được phép nhưng danh tính sai vẫn bị từ chối ở tầng service.
9. **Policy overlap:** xác minh effective policy khi nhiều rule hoặc policy cùng áp dụng.
10. **Failover và scaling:** endpoint mới hoặc pod mới nhận đúng policy.
11. **Bypass path:** kiểm tra node port, host network, direct backend, VPN và route thay thế.
12. **Performance:** đánh giá latency, connection tracking và tác động của policy tới tải.

Thực hiện trong môi trường, nguồn, đích và thời gian được phê duyệt. Dùng test workload hoặc endpoint an toàn; không tạo traffic có thể gây gián đoạn production. Lưu lại source, destination, protocol, port, policy version, thời điểm và kết quả.

## 17. Troubleshooting khi policy chặn nhầm

Một kết nối thất bại có thể do route, DNS, firewall, security group, network ACL, Kubernetes NetworkPolicy, service mesh, host firewall hoặc ứng dụng. Cần kiểm tra theo đường đi thay vì mở rộng rule ngay lập tức.

Trình tự điều tra:

1. Xác nhận hostname phân giải thành địa chỉ mong muốn.
2. Xác nhận service đang lắng nghe đúng interface và port.
3. Kiểm tra route từ nguồn tới đích và đường phản hồi.
4. Kiểm tra firewall, security group và network ACL ở từng lớp.
5. Kiểm tra NetworkPolicy selector và policyTypes nếu dùng Kubernetes.
6. Xác minh CNI hoặc plugin có hỗ trợ và đã áp dụng policy.
7. Kiểm tra service mesh, mTLS và authorization policy.
8. Kiểm tra host firewall và process log.
9. Xác nhận ứng dụng không từ chối request sau khi kết nối mạng thành công.
10. Dùng flow log hoặc packet metadata để xác định điểm bị drop.

Không nên xử lý lỗi bằng cách mở toàn bộ CIDR hoặc mọi port. Xác định lớp chặn, bổ sung rule tối thiểu có owner và kiểm tra lại cả negative test sau khi sửa.

## 18. Logging, giám sát và phát hiện bất thường

Giám sát network policy cần theo dõi cả thay đổi cấu hình và traffic thực tế.

Các sự kiện nên ghi nhận:

- Rule allow/deny được tạo, sửa hoặc xóa.
- CIDR, port hoặc protocol được mở rộng.
- Policy chuyển từ default deny sang allow rộng.
- Security group, route, peering hoặc NetworkPolicy thay đổi.
- Workload mới xuất hiện hoặc selector bắt đầu khớp với nhiều pod hơn.
- Kết nối từ source zone không thường lệ.
- Egress tới domain, IP hoặc ASN chưa được phê duyệt.
- Tăng đột biến deny, connection timeout hoặc reset.
- Listener hoặc endpoint mới xuất hiện ngoài baseline.
- Rule tạm thời hết hạn nhưng vẫn còn hiệu lực.

Log nên chứa rule ID, policy version, source/destination, protocol, port, action, workload identity nếu có, timestamp và request/flow identifier. Tránh ghi payload hoặc credential. Flow log thường chỉ cung cấp metadata mạng; cần liên kết với application log và identity audit để hiểu caller và hành động nghiệp vụ.

## 19. Chỉ số quản lý network policy

Có thể sử dụng các chỉ số sau để theo dõi mức độ bao phủ và chất lượng policy:

- **Tỷ lệ workload có policy ingress/egress:** số workload được bảo vệ theo baseline.
- **Tỷ lệ luồng có owner:** các kết nối được phép có mục đích và người chịu trách nhiệm.
- **Số rule quá rộng:** ví dụ toàn CIDR, mọi port hoặc mọi protocol không có lý do.
- **Số rule hết hạn hoặc không được sử dụng:** ứng viên cần thu hồi sau khi xác minh.
- **Tỷ lệ policy được quản lý bằng IaC:** phản ánh khả năng review và tái lập.
- **Số policy drift:** thay đổi runtime ngoài cấu hình khai báo.
- **Tỷ lệ test allowed/denied flow:** đo việc xác minh data plane.
- **Tỷ lệ egress được kiểm soát:** workload chỉ kết nối tới đích cần thiết.
- **Thời gian xử lý yêu cầu và ngoại lệ:** cân bằng an toàn với vận hành.
- **Số sự cố do policy quá rộng hoặc chặn nhầm:** đánh giá hiệu quả thiết kế.
- **Tỷ lệ rule có owner và ngày review:** đo chất lượng quản trị.

Không nên tối ưu chỉ theo số lượng rule bị xóa hoặc tỷ lệ default deny. Một policy quá chặt nhưng không phản ánh dependency có thể gây gián đoạn; một policy rộng nhưng có owner vẫn có thể tạo rủi ro lớn. Cần đo cả độ bao phủ, mức tối thiểu quyền, khả năng vận hành và kết quả kiểm thử.

## 20. Ví dụ: giới hạn kết nối API tới database

Một hệ thống có frontend, API và database trong ba vùng mạng. Trước khi rà soát, firewall cho phép toàn bộ application CIDR và management CIDR kết nối tới port database.

Nhóm xác định luồng hợp lệ:

- Frontend chỉ kết nối tới API qua HTTPS.
- API kết nối tới database trên port dịch vụ đã xác nhận.
- Monitoring collector được phép đọc metrics từ endpoint được giới hạn.
- Admin truy cập qua bastion và cơ chế xác thực quản trị.
- Database không cần kết nối trực tiếp tới frontend hoặc Internet.

Cách triển khai:

1. Tạo rule ingress cho API chỉ từ ingress gateway.
2. Tạo rule egress cho API tới database và các dependency cụ thể như DNS/identity.
3. Giới hạn database ingress tới workload API và monitoring được duyệt.
4. Chặn egress không cần thiết từ database, chỉ giữ backup, replication và monitoring theo thiết kế.
5. Bật xác thực service-to-service và TLS cho kết nối nhạy cảm.
6. Quản lý rule bằng IaC, gắn owner và review date.
7. Kiểm thử kết nối hợp lệ từ API và negative test từ frontend, user subnet và workload không được phép.
8. Theo dõi flow log sau khi triển khai và cập nhật inventory.

Kết quả mong muốn là API vẫn thực hiện được nghiệp vụ, trong khi các nguồn không cần thiết không thể mở kết nối trực tiếp tới database.

## 21. Sai lầm thường gặp

- **Cho phép toàn bộ private network:** nhầm mạng riêng với mạng đáng tin cậy.
- **Chỉ kiểm soát ingress:** bỏ qua egress và khả năng exfiltration.
- **Không có default deny:** workload mới tự động thừa hưởng khả năng kết nối rộng.
- **Nhầm route với permission:** có route không có nghĩa traffic được phép, và ngược lại cần kiểm tra mọi lớp.
- **Không hiểu stateful/stateless:** thiếu traffic phản hồi hoặc mở port tạm thời quá rộng.
- **Cho rằng Kubernetes NetworkPolicy có deny precedence:** bỏ qua semantics additive của allow rule.
- **Không xác minh CNI:** manifest tồn tại nhưng data plane không thực thi.
- **Quên DNS và dependency nền tảng:** default deny làm hỏng workload.
- **Dựa hoàn toàn vào IP:** bỏ qua danh tính workload và địa chỉ thay đổi.
- **Coi port 443 là đáng tin:** không xác định service và đích thực tế.
- **Để rule tạm thời tồn tại lâu dài:** tạo policy sprawl.
- **Chỉ test manifest:** không xác minh kết nối thực tế ở data plane.
- **Mở rộng rule khi troubleshooting:** che nguyên nhân và làm tăng exposure.
- **Không kiểm tra IPv6 hoặc đường bypass:** để lại access path ngoài baseline.

## 22. Checklist thực hành

Khi thiết kế hoặc rà soát network policy, hãy kiểm tra:

- [ ] Đã có sơ đồ source, destination, direction, protocol, port và purpose cho các luồng quan trọng chưa?
- [ ] Các vùng mạng có được phân loại theo chức năng, dữ liệu và mức đặc quyền không?
- [ ] Ingress và egress được xem xét riêng không?
- [ ] Default deny có được áp dụng theo phạm vi và kế hoạch chuyển đổi phù hợp không?
- [ ] Rule allow có giới hạn nguồn, đích, protocol và port tối thiểu không?
- [ ] Stateful/stateless behavior và traffic phản hồi đã được hiểu đúng không?
- [ ] Cloud security group, network ACL, route, firewall và private endpoint policy được đánh giá cùng nhau không?
- [ ] Kubernetes NetworkPolicy có CNI hỗ trợ, selector đúng và semantics được xác minh không?
- [ ] DNS, identity, secrets, monitoring, backup và dependency nền tảng có rule cần thiết không?
- [ ] Egress tới Internet và dịch vụ bên ngoài có được kiểm soát không?
- [ ] Network policy có kết hợp service identity, mTLS và authorization khi phù hợp không?
- [ ] IPv4, IPv6, node traffic, hostNetwork và đường bypass đã được rà soát chưa?
- [ ] Mỗi rule có owner, purpose, approver, evidence và review date không?
- [ ] Rule tạm thời có expiration và quy trình thu hồi không?
- [ ] Policy được quản lý bằng IaC, review diff và phát hiện drift không?
- [ ] Có test cả allowed flow và denied flow ở data plane không?
- [ ] Log có đủ metadata để điều tra và cảnh báo thay đổi hoặc traffic bất thường không?
- [ ] Có quy trình troubleshooting tránh mở rộng rule tùy tiện không?
- [ ] Inventory và sơ đồ luồng được cập nhật khi service hoặc kiến trúc thay đổi không?

Network policy là lớp kiểm soát cốt lõi của network attack surface vì nó quyết định workload và vùng mạng nào có thể trao đổi dữ liệu. Khi policy dựa trên luồng đã xác minh, áp dụng default deny theo từng phạm vi, giới hạn ingress và egress, kết hợp service identity, được quản lý có owner và kiểm thử trên data plane, tổ chức có thể giảm kết nối dư thừa, hạn chế di chuyển ngang và giữ các đường giao tiếp cần thiết cho hoạt động của hệ thống.
