# Network segmentation

Trong module **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE**, bài học này thuộc chương **Hardening controls**. Bài học hướng dẫn cách chia hạ tầng mạng thành các vùng có mục đích và mức độ nhạy cảm khác nhau, sau đó giới hạn luồng kết nối giữa các vùng theo nhu cầu thực tế. Network segmentation giúp giảm khả năng di chuyển ngang, giới hạn phạm vi ảnh hưởng khi một máy hoặc workload bị xâm nhập và bảo vệ các tài sản quan trọng như database, hệ thống danh tính và control plane.

## 1. Network segmentation là gì?

**Network segmentation** là cách chia mạng thành các vùng hoặc miền kết nối riêng, áp dụng chính sách kiểm soát giữa chúng. Một vùng có thể được xác định bằng subnet, VLAN, VRF, security group, network policy, firewall zone hoặc ranh giới logic của nền tảng cloud.

Segmentation tạo ra các ranh giới kiểm soát cho lưu lượng:

- **North-south:** lưu lượng đi từ bên ngoài vào hệ thống hoặc từ hệ thống ra ngoài.
- **East-west:** lưu lượng giữa các hệ thống, service hoặc workload bên trong môi trường.
- **Management:** lưu lượng quản trị hạ tầng, thiết bị, cluster và control plane.
- **Data access:** lưu lượng đến database, object storage, message broker và kho dữ liệu nhạy cảm.

Một mạng phẳng (flat network) cho phép nhiều thiết bị hoặc workload kết nối rộng rãi với nhau. Khi một máy bị xâm nhập, kẻ tấn công có thể dò tìm và thử truy cập nhiều hệ thống khác. Segmentation thu hẹp các đường kết nối có thể dùng, khiến việc di chuyển ngang khó hơn và giới hạn phạm vi sự cố.

Segmentation không tự xác thực người dùng hoặc workload. Nó kiểm soát khả năng kết nối ở lớp mạng; ứng dụng và dịch vụ vẫn phải xác minh danh tính, quyền trên tài nguyên và dữ liệu ở lớp phù hợp.

## 2. Mục tiêu và nguyên tắc thiết kế

Một thiết kế segmentation tốt cần đạt các mục tiêu sau:

1. Chỉ cho phép các luồng có mục đích nghiệp vụ rõ ràng.
2. Tách tài sản theo độ nhạy cảm, vai trò, chủ sở hữu và mức độ phơi bày.
3. Giới hạn kết nối từ vùng ít tin cậy đến vùng quan trọng.
4. Giảm khả năng một credential hoặc workload bị xâm nhập có thể tiếp cận toàn bộ mạng.
5. Dễ kiểm tra, theo dõi, thay đổi và thu hồi rule khi kiến trúc thay đổi.

Các nguyên tắc cơ bản:

- **Default deny:** từ chối lưu lượng không có rule cho phép rõ ràng.
- **Least connectivity:** chỉ mở nguồn, đích, giao thức và cổng cần thiết.
- **Separation of duties:** tách quyền quản trị mạng khỏi quyền vận hành ứng dụng khi phù hợp.
- **Defense in depth:** kết hợp segmentation với identity, authorization, endpoint protection và logging.
- **Explicit ownership:** mỗi vùng và rule có chủ sở hữu, mục đích và thời hạn rà soát.
- **Fail safely:** khi policy không thể xác minh hoặc thành phần kiểm soát lỗi, hành vi phải theo thiết kế an toàn đã được phê duyệt.

Không nên chia vùng chỉ để tạo nhiều subnet. Mỗi ranh giới cần có mục tiêu bảo vệ và policy thực sự được thực thi.

## 3. Xác định vùng mạng theo tài sản và mức độ tin cậy

Bắt đầu bằng việc kiểm kê workload, dữ liệu, người dùng, dịch vụ dùng chung và luồng kết nối. Nhóm tài sản theo chức năng và mức độ nhạy cảm. Mô hình tham khảo:

| Vùng | Thành phần thường gặp | Mục tiêu kiểm soát |
|---|---|---|
| Internet / Untrusted | Người dùng Internet, đối tác chưa xác minh | Không cho truy cập trực tiếp tài sản nội bộ |
| Edge / DMZ | WAF, reverse proxy, public load balancer, API gateway | Chỉ nhận và chuyển tiếp lưu lượng công khai đã định nghĩa |
| Application | Web service, API, worker | Cho phép luồng giữa các service theo quan hệ nghiệp vụ |
| Data | Database, cache, object storage, data warehouse | Chỉ workload cần thiết được truy cập dữ liệu |
| Management | Bastion, admin console, orchestration API, network controller | Truy cập quản trị riêng, xác thực mạnh và audit |
| Build / CI | Runner, registry, artifact repository, signing service | Tách pipeline khỏi production và bảo vệ credential build |
| Partner / Integration | VPN hoặc private link với đối tác | Giới hạn subnet, endpoint và dữ liệu trao đổi |

Ranh giới cần phản ánh cả mức độ tin cậy lẫn quyền kiểm soát. Hai service cùng chạy trong một cluster vẫn có thể cần tách policy nếu một service nhận dữ liệu công khai còn service kia xử lý bí mật. Ngược lại, không nhất thiết tạo một subnet riêng cho mọi service nếu policy có thể được thực thi chính xác ở lớp workload.

## 4. Lập bản đồ luồng và ma trận kết nối

Trước khi tạo rule, lập sơ đồ luồng hợp lệ. Ghi lại nguồn, đích, protocol, port, danh tính workload, mục đích và chủ sở hữu. Dùng log kết nối, service discovery, tài liệu kiến trúc và trao đổi với owner để xác nhận luồng thực sự cần thiết.

Ví dụ ma trận kết nối:

| Nguồn | Đích | Luồng cần thiết | Quyết định |
|---|---|---|---|
| Internet | Edge load balancer | HTTPS 443 | Allow |
| Edge load balancer | Public API | HTTPS 8443 | Allow |
| Public API | Database | TCP 5432 | Chỉ qua service identity và rule riêng |
| Worker | Message broker | Broker port | Allow theo workload cần thiết |
| Internet | Database | Không có mục đích | Deny |
| Developer workstation | Production database | Không có truy cập trực tiếp thường xuyên | Deny; dùng quy trình quản trị được duyệt |
| Build runner | Production control plane | Chỉ pipeline phát hành được phê duyệt | Allow có điều kiện, audit và quyền giới hạn |

Không suy đoán rằng hai service cần kết nối chỉ vì chúng nằm cùng subnet hoặc cùng team. Với luồng chưa rõ mục đích, xác định owner và thời hạn điều tra trước khi cấp quyền dài hạn.

## 5. Kiến trúc phân đoạn tham khảo

```mermaid
flowchart TB
    U[Internet / External users]
    subgraph EDGE[Edge zone]
        W[WAF / Load balancer]
        G[API gateway]
    end
    subgraph APP[Application zone]
        A[Public API]
        S[Internal services]
        Q[(Message broker)]
    end
    subgraph DATA[Data zone]
        D[(Database)]
        O[(Object storage)]
    end
    subgraph MGMT[Management zone]
        B[Bastion / ZTNA]
        C[Control plane]
    end
    U -->|HTTPS 443| W --> G --> A
    A -->|Approved service flow| S
    S -->|Scoped broker access| Q
    S -->|Required DB access| D
    S -->|Required object access| O
    B -->|Admin access with MFA| C
    C -->|Approved management flow| A
```

Sơ đồ minh họa nguyên tắc: lưu lượng từ Internet đi vào edge; ứng dụng chỉ kết nối đến service và kho dữ liệu cần thiết; quản trị đi qua vùng management. Database và object storage không được mở trực tiếp cho Internet.

Trong thực tế, có thể triển khai bằng VLAN và firewall trong trung tâm dữ liệu, subnet và security group trong cloud, hoặc namespace và NetworkPolicy trong Kubernetes. Nhiều môi trường kết hợp các lớp này để kiểm soát từ mạng đến workload.

## 6. Các cơ chế triển khai segmentation

### VLAN, subnet và VRF

VLAN chia miền broadcast ở lớp liên kết dữ liệu; subnet chia phạm vi địa chỉ IP; VRF tách bảng định tuyến. Các cơ chế này giúp tổ chức topology và giảm kết nối trực tiếp, nhưng cần firewall hoặc policy định tuyến để kiểm soát lưu lượng đi qua ranh giới. Chỉ tạo VLAN mà không giới hạn routing không đủ để bảo vệ vùng.

### Firewall và security group

Firewall stateful có thể kiểm soát kết nối theo nguồn, đích, protocol, port và trạng thái phiên. Security group trong cloud thường gắn với interface hoặc workload, cho phép rule theo địa chỉ hoặc nhóm tài nguyên. Network ACL thường áp dụng ở cấp subnet và có thể không stateful tùy nền tảng. Cần hiểu đúng semantics của nền tảng, thứ tự rule và chiều lưu lượng.

### Host firewall và workload policy

Host firewall giới hạn kết nối ngay trên máy. Kubernetes NetworkPolicy có thể giới hạn ingress/egress giữa pod theo namespace, label, port và selector khi CNI hỗ trợ. Policy cần được kiểm thử với cách nền tảng thực thi DNS, service routing, host network và traffic từ node.

### Microsegmentation và service identity

Microsegmentation áp dụng kiểm soát chi tiết giữa workload hoặc nhóm workload thay vì chỉ chia mạng lớn. Có thể kết hợp policy theo danh tính service, nhãn workload và ngữ cảnh. Service mesh hỗ trợ mTLS và policy ở lớp service, nhưng không thay thế kiểm soát routing và egress ở hạ tầng.

## 7. Bảo vệ lưu lượng east-west

Sau khi một endpoint công khai bị khai thác, kẻ tấn công thường tìm các service nội bộ, credential hoặc kho dữ liệu để mở rộng quyền. East-west segmentation giới hạn đường đi này.

Các bước thực hiện:

1. Xác định các service có thể giao tiếp và lý do nghiệp vụ.
2. Tạo rule cho từng luồng cần thiết, tránh cho phép toàn subnet nếu chỉ một workload cần truy cập.
3. Tách database, broker, cache và control plane khỏi vùng ứng dụng có mức phơi bày cao.
4. Giới hạn quyền quản trị, remote shell và giao thức điều khiển giữa các máy.
5. Dùng service identity hoặc workload identity để gắn kết nối với một principal xác định.
6. Theo dõi kết nối bị từ chối và lưu lượng mới để phát hiện phụ thuộc chưa được ghi nhận.

Không mở rộng rule chỉ vì một kết nối bị từ chối. Trước hết xác định service owner, mục đích và dữ liệu đi qua. Nếu luồng hợp lệ, cấp rule nhỏ nhất và ghi lại lý do.

## 8. Tách biệt môi trường và vùng quản trị

Dev, test, staging và production cần ranh giới rõ ràng. Không dùng chung subnet, credential hoặc đường quản trị rộng nếu điều đó cho phép môi trường ít tin cậy truy cập production. Pipeline phát hành chỉ nên có quyền truy cập control plane trong khoảng thời gian và phạm vi cần thiết.

Vùng quản trị nên có:

- Điểm truy cập tập trung qua ZTNA, VPN hoặc bastion.
- MFA và danh tính cá nhân, không dùng tài khoản dùng chung.
- Quyền tạm thời hoặc just-in-time access cho thao tác nhạy cảm.
- Audit phiên quản trị và thay đổi network policy.
- Tách biệt lưu lượng quản trị khỏi lưu lượng ứng dụng thông thường.
- Quy trình thu hồi quyền khi nhân sự hoặc nhà thầu kết thúc nhiệm vụ.

Đối với đối tác, dùng private link hoặc VPN nếu phù hợp, nhưng chỉ route đến subnet và endpoint cần thiết. Không nối toàn bộ mạng đối tác với mạng nội bộ nếu nghiệp vụ chỉ cần một API.

## 9. Kiểm soát DNS, shared services và đường vòng

DNS, NTP, identity provider, logging, update service và artifact registry là shared services mà nhiều vùng cần sử dụng. Hãy định nghĩa rõ vùng nào được truy cập, port nào cần thiết và cách xác thực. Nếu shared service có quyền rộng hoặc bị xâm nhập, nó có thể trở thành đường vượt qua nhiều ranh giới.

Kiểm tra các đường vòng có thể phá vỡ segmentation:

- Máy chủ có nhiều interface nằm trong nhiều vùng và có thể forward traffic.
- Route peering, transit gateway hoặc VPN mở rộng hơn mục đích.
- NAT hoặc proxy cho phép workload truy cập vùng bị cấm.
- IPv6 có route hoặc policy khác IPv4.
- Host network, privileged pod hoặc node port bỏ qua policy dự kiến.
- Shared account hoặc credential cho phép truy cập nhiều zone.
- DNS rebinding hoặc SSRF khiến workload gọi đến địa chỉ nội bộ.

Segmentation phải được đánh giá trên đường đi thực tế, bao gồm route, DNS, NAT, proxy và interface của workload, không chỉ trên một bảng firewall.

## 10. Ví dụ: phân đoạn ứng dụng thương mại điện tử

Một ứng dụng có public web, API, worker xử lý đơn, database, Redis cache, message broker và trang quản trị. Thiết kế ban đầu cho phép mọi workload trong VPC kết nối lẫn nhau.

Thiết kế phân đoạn lại:

1. Edge zone chỉ nhận HTTPS từ Internet và chuyển đến public API.
2. Application zone chứa API và worker; API chỉ gọi service nội bộ cần thiết.
3. Data zone chứa database, Redis và broker; chỉ workload có nhiệm vụ tương ứng được kết nối.
4. Management zone chứa bastion và control plane; truy cập qua MFA và audit.
5. Build zone không được truy cập database production; pipeline chỉ được cấp quyền deploy cần thiết.
6. Egress của worker chỉ đến broker, storage và dịch vụ ngoài đã phê duyệt.

Ví dụ policy khái niệm:

```text
ALLOW edge -> public-api : TCP/8443
ALLOW public-api -> order-service : TCP/9443
ALLOW order-service -> database : TCP/5432
ALLOW order-worker -> broker : approved broker port
ALLOW cache-client -> redis : TCP/6379
ALLOW admin-bastion -> management-api : approved admin port

DENY internet -> database
DENY internet -> redis
DENY build-runner -> production-database
DENY unapproved-workload -> management-api
DENY all-other-unmatched-flows
```

Danh sách này chỉ minh họa cách mô tả policy. Trong hệ thống thật, xác định chính xác nguồn/đích, danh tính, port, chiều trả lời và yêu cầu nghiệp vụ. Không sao chép nguyên mẫu vào môi trường production.

## 11. Triển khai, vận hành và quản lý thay đổi

Segmentation cần được triển khai theo từng giai đoạn để tránh làm gián đoạn luồng hợp lệ:

1. Thu thập flow log và baseline trong một khoảng thời gian phù hợp với chu kỳ nghiệp vụ.
2. Xác định owner và xác nhận luồng cần giữ.
3. Tạo policy ở chế độ quan sát hoặc staging khi nền tảng hỗ trợ.
4. Áp dụng từng nhóm rule, theo dõi từ chối, latency và lỗi ứng dụng.
5. Loại bỏ rule tạm sau khi xác nhận policy mới hoạt động.
6. Ghi nhận ngoại lệ với owner, lý do, phạm vi và ngày hết hạn.
7. Rà soát lại khi service, subnet, identity hoặc kiến trúc thay đổi.

Quản lý network policy bằng Infrastructure as Code hoặc policy-as-code để review, versioning và rollback. Phát hiện cấu hình drift giữa policy mong muốn và thực tế. Tránh chỉnh sửa thủ công trên một instance mà không cập nhật nguồn cấu hình vì rule có thể bị ghi đè ở lần deploy tiếp theo.

## 12. Kiểm thử và giám sát segmentation

Kiểm thử từ từng vùng và từng loại principal. Các tình huống cần có:

1. Kết nối từ Internet đến database, cache, broker và management endpoint phải bị từ chối.
2. Workload không thuộc allowlist thử truy cập service nội bộ; policy phải chặn.
3. Service được phép truy cập đúng port nhưng thử port khác; kết nối không được cấp ngoài phạm vi.
4. Credential của workload A được dùng từ workload B; identity policy phải phát hiện hoặc từ chối.
5. Thử đường đi qua NAT, proxy, peering, IPv6 và host network để tìm bypass.
6. Thay đổi label, namespace hoặc security group; policy phải giữ đúng phạm vi mong muốn.
7. Mô phỏng một workload bị xâm nhập và đo các vùng, service cùng tài sản mà nó có thể tiếp cận.
8. Thu hồi một luồng không còn cần thiết; xác nhận kết nối mới bị chặn mà không ảnh hưởng luồng khác.
9. Kiểm tra logging để xác định source, destination, port, principal và policy decision.
10. Thử thay đổi IaC tạo rule quá rộng; pipeline phải phát hiện hoặc yêu cầu phê duyệt.

Theo dõi số lượng luồng được phép, luồng bị từ chối, rule quá rộng, ngoại lệ quá hạn, thay đổi policy, kết nối cross-zone bất thường và số workload có thể tiếp cận vùng dữ liệu. Kết hợp firewall log, flow log, service mesh telemetry, cloud audit và inventory để điều tra.

## 13. Checklist network segmentation

- [ ] Vùng mạng được xác định theo tài sản, chủ sở hữu, chức năng và mức độ nhạy cảm.
- [ ] Có sơ đồ luồng và ma trận source/destination/protocol/port.
- [ ] Policy mặc định từ chối và chỉ cho phép luồng có mục đích rõ ràng.
- [ ] Edge, application, data, management và build zone được tách phù hợp.
- [ ] East-west traffic được giới hạn theo workload và service identity.
- [ ] Database, cache, broker và control plane không bị mở rộng không cần thiết.
- [ ] DNS, NAT, proxy, peering, IPv6 và host network không tạo đường vòng.
- [ ] Dev/test/staging được tách khỏi production theo yêu cầu rủi ro.
- [ ] Rule có owner, lý do, thời hạn và quy trình thu hồi.
- [ ] Policy được quản lý bằng IaC/policy-as-code và có kiểm soát drift.
- [ ] Kiểm thử từ nhiều vùng xác nhận policy thực tế.
- [ ] Log và metric đủ để phát hiện di chuyển ngang và điều tra sự cố.

## Kết luận

Network segmentation giảm khả năng di chuyển ngang bằng cách giới hạn các đường kết nối giữa vùng và workload. Thiết kế bắt đầu từ tài sản và luồng nghiệp vụ, sau đó áp dụng default deny, quyền kết nối nhỏ nhất, kiểm soát east-west và vùng quản trị riêng. Kết hợp policy mạng với danh tính workload, audit, kiểm thử và quản lý cấu hình giúp duy trì ranh giới khi hạ tầng thay đổi.
