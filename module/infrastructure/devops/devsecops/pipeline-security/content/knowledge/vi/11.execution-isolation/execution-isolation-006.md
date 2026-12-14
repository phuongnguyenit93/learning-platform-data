# Tách mạng kiểm thử khỏi hệ thống quản trị và môi trường sản xuất

Trong `DEVSECOPS_PIPELINE_SECURITY`, job kiểm thử thường chạy mã và dependency chưa được xác minh hoàn toàn. Nếu runner kiểm thử có thể kết nối trực tiếp tới hệ thống quản trị hoặc production, một lỗ hổng trong test, build script hay dependency có thể trở thành đường di chuyển ngang tới tài nguyên quan trọng. Tách mạng kiểm thử khỏi mạng quản trị và môi trường sản xuất giúp giới hạn phạm vi ảnh hưởng khi job hoặc runner bị xâm nhập.

Phân đoạn mạng phải được thực thi ở lớp mạng và hệ thống đích, không chỉ bằng điều kiện trong workflow. Runner test không nên có route, quyền firewall hoặc credential cho phép truy cập production. Những luồng cần thiết như tải dependency, gửi log hoặc điều phối job phải đi qua endpoint và policy được xác định rõ. Hành động triển khai production nên đi qua một miền thực thi riêng, có danh tính, phê duyệt và đường mạng giới hạn.

## 1. Vì sao phải tách mạng kiểm thử

Job test có thể thực thi mã từ pull request, script do contributor sửa, package hook hoặc công cụ bên ngoài. Những thành phần này có thể tạo kết nối mạng, đọc thông tin trong môi trường hoặc khai thác dịch vụ mà runner truy cập được. Nếu cùng một mạng cho phép runner test kết nối tới control plane, secret manager, hypervisor, registry quản trị hoặc production database, một job bị xâm nhập có thể tiếp cận các tài sản ngoài mục tiêu kiểm thử.

Các rủi ro chính gồm:

- **Di chuyển ngang:** runner test dùng route hoặc credential để tiếp cận máy chủ quản trị, runner khác hay dịch vụ nội bộ.
- **Lộ credential:** mã trong job truy cập metadata service, secret endpoint hoặc management API mà runner được phép gọi.
- **Truy cập production trái phép:** test script kết nối tới database, cluster, queue hoặc API production do network policy quá rộng.
- **Tác động tới control plane:** runner bị xâm nhập tìm cách truy cập API quản trị CI, cloud, virtualization hoặc hệ thống cấu hình.
- **Exfiltration:** dữ liệu source, artifact, test data hoặc secret được gửi tới endpoint ngoài dự kiến.
- **Tấn công chéo môi trường:** job trong test network tác động tới staging/production do peering, route hoặc firewall rule vô tình mở rộng.

Tách mạng không thay thế phân quyền ứng dụng. Một API production vẫn cần xác thực và authorization ngay cả khi chỉ có deploy network được kết nối tới nó. Ngược lại, credential mạnh không phải lý do để mở kết nối mạng rộng cho runner.

## 2. Xác định các vùng mạng và ranh giới tin cậy

Trước khi cấu hình firewall, lập sơ đồ các vùng mạng, thành phần và luồng dữ liệu. Một mô hình tham khảo gồm:

| Vùng | Thành phần điển hình | Mục đích và mức tin cậy |
|---|---|---|
| Mạng quản trị (management) | Bastion, hệ thống quản trị runner, hypervisor/control plane, cấu hình cloud, directory service, quản trị mạng | Chỉ dành cho tài khoản và hệ thống quản trị được kiểm soát. Không nhận kết nối tùy ý từ job test. |
| Mạng CI control plane | Orchestrator, scheduler, webhook receiver, artifact metadata service | Điều phối workflow và quản lý trạng thái; giao tiếp với runner qua kênh được xác thực. |
| Mạng runner kiểm thử | Runner xử lý pull request, build và test | Miền có thể chạy mã chưa tin cậy; chỉ được truy cập các dịch vụ cần cho test. |
| Mạng dependency/mirror | Package mirror, source cache, container registry read endpoint | Cung cấp dependency và image theo quyền đọc; không phải cầu nối tới production. |
| Mạng artifact/release | Artifact store, signing service, registry publish | Nhận artifact đã xác minh và chỉ cấp quyền ghi cho job publish riêng. |
| Mạng staging/test environment | Ứng dụng thử nghiệm, database test, mock service | Dùng cho kiểm thử tích hợp; dữ liệu và credential tách khỏi production. |
| Mạng production | Workload, database, API, cluster và dịch vụ đang vận hành | Chỉ nhận lưu lượng từ nguồn triển khai/vận hành được phê duyệt. |
| Mạng giám sát/log | SIEM, log collector, metrics và audit storage | Nhận telemetry theo chiều được kiểm soát; job không được sửa/xóa bằng chứng. |

Các vùng có thể là VPC/VNet riêng, subnet, VLAN, security zone, namespace với network policy hoặc kết hợp nhiều lớp. Tên vùng không tạo ra isolation nếu chúng vẫn chia sẻ route, firewall rule hoặc credential. Cần ghi rõ ranh giới nào được thực thi bởi router, firewall, security group, network policy, proxy và hệ thống đích.

## 3. Mô hình luồng mạng an toàn

Sơ đồ dưới đây minh họa cách runner test truy cập các dịch vụ cần thiết mà không có đường trực tiếp tới management hoặc production. Job publish và deploy chạy trong miền riêng.

```mermaid
flowchart TD
    subgraph TEST[Testing network - low trust]
        PR[Pull request / source] --> TR[Runner test]
        TR -->|Read only| MIRROR[Dependency mirror]
        TR -->|Upload candidate| ART[Artifact staging]
        TR -->|Telemetry| LOG[Central log collector]
    end
    subgraph CONTROL[CI control plane]
        ORCH[Orchestrator / scheduler]
    end
    subgraph MGMT[Management network - restricted]
        ADMIN[Admin bastion / management APIs]
        RUNNERCTL[Runner management]
    end
    subgraph RELEASE[Release network]
        VERIFY[Artifact verification]
        PUB[Publish runner]
        REG[Release registry]
    end
    subgraph PROD[Production network]
        DEPLOY[Dedicated deploy runner]
        TARGET[Production services]
    end
    ORCH <-->|Authenticated control channel| TR
    ORCH --> RUNNERCTL
    ART --> VERIFY --> PUB --> REG --> DEPLOY --> TARGET
    ADMIN --> RUNNERCTL
    LOG -.-> ORCH
```

Trong triển khai thật, artifact store và log collector có thể nằm ở vùng riêng hoặc dùng dịch vụ quản lý. Điều quan trọng là runner test chỉ có luồng cần thiết; nó không có route tới management subnet hoặc production resource. Orchestrator có thể điều phối runner qua kết nối outbound được xác thực hoặc kênh agent được thiết kế riêng, nhưng job không được phép sử dụng kênh quản trị để thực hiện lệnh tùy ý.

## 4. Xây dựng chính sách ingress và egress

### Ingress vào mạng runner

Runner test thường không cần nhận kết nối inbound từ Internet hoặc mạng người dùng. Ưu tiên runner chủ động kết nối tới control plane bằng TLS và xác thực workload/agent. Nếu cần inbound cho quản trị, chỉ cho phép từ mạng quản trị hoặc bastion được phê duyệt, không mở trực tiếp tới dải mạng rộng.

Các kiểm soát cần có:

- Không public IP cho runner test nếu không cần.
- Chặn inbound mặc định; chỉ mở endpoint quản trị cần thiết từ nguồn quản trị cụ thể.
- Không cho runner test kết nối trực tiếp tới cổng quản trị của hypervisor, cloud control plane hoặc runner pool khác.
- Tách kênh quản trị agent khỏi kênh job; xác thực và phân quyền từng giao thức.
- Ghi log kết nối bị từ chối và thay đổi firewall/security group.

### Egress từ mạng runner test

Egress là điểm quan trọng vì mã độc thường cần kết nối ra ngoài để tải payload hoặc gửi dữ liệu. Mặc định nên từ chối kết nối không được phép, sau đó mở các endpoint cụ thể theo nhu cầu.

| Đích | Quyền gợi ý cho runner test | Lưu ý |
|---|---|---|
| Source control | HTTPS read/clone tới repository được phép | Không cấp token ghi nhánh; hạn chế repository và event. |
| Dependency mirror | Read-only tới mirror được quản lý | Ưu tiên mirror nội bộ; không mở package manager tới mọi host Internet. |
| Container registry | Pull image theo namespace được phép | Không cấp quyền push release từ runner test. |
| CI orchestrator | Kết nối agent/control channel cần thiết | Xác thực TLS, token agent ngắn hạn và giới hạn giao thức. |
| Artifact staging | Upload candidate theo run/repository | Chỉ ghi vùng tạm; không ghi release store chính thức. |
| Log/metrics collector | Gửi telemetry theo endpoint và giao thức được phê duyệt | Không cho job sửa hoặc truy vấn log nhạy cảm. |
| Secret manager | Mặc định không truy cập secret production | Nếu cần secret test, chỉ đọc path test bằng workload identity riêng. |
| Management subnet | Không cho phép | Quản trị qua bastion/kênh riêng. |
| Production subnet/API | Không cho phép | Chỉ deploy runner được phê duyệt mới có đường mạng. |
| Internet tùy ý | Chặn hoặc qua proxy có policy | Chỉ mở theo yêu cầu được review và có thời hạn. |

### Tránh allowlist quá rộng

Cho phép toàn bộ dải IP cloud, toàn bộ Internet hoặc mọi cổng outbound làm giảm hiệu quả phân đoạn. Dùng endpoint/domain allowlist qua proxy hoặc private endpoint khi có thể. Với dịch vụ dùng IP thay đổi, quản lý danh sách từ nguồn chính thức và cập nhật theo quy trình có kiểm soát. Không tự động thêm destination mới vào allowlist chỉ vì job bị lỗi khi kết nối.

## 5. Tách mạng test khỏi management plane

Management plane có quyền điều khiển runner, VM, cluster, network, identity và cấu hình pipeline. Đây là tài sản có mức tin cậy cao. Job test không nên truy cập trực tiếp các API quản trị hoặc giao diện điều khiển.

Các biện pháp:

- Đặt API quản trị trong subnet/VPC/VNet riêng, không có route từ runner test.
- Chỉ cho phép quản trị qua bastion, VPN hoặc thiết bị quản trị có xác thực mạnh và audit.
- Tách danh tính quản trị khỏi service account của runner/job.
- Không cung cấp token quản trị, registration token dài hạn hoặc cloud admin credential cho job.
- Bảo vệ metadata service và endpoint cấp credential; chặn truy cập từ runner test nếu không cần.
- Tách endpoint quản lý runner khỏi endpoint job; job không được phép thay đổi runner group, registration hoặc policy.
- Kiểm tra cả IPv4, IPv6, DNS, proxy và route phụ để tránh đường đi ngoài dự kiến.

Không giả định rằng subnet riêng là đủ. Peering, transit gateway, VPN, route propagation, NAT và firewall stateful có thể tạo đường kết nối ngoài sơ đồ. Cần kiểm tra route thực tế từ runner tới từng vùng quản trị và thử kết nối âm tính.

## 6. Tách mạng test khỏi production

Runner test không nên kết nối tới production database, cluster API, message broker, secret endpoint hoặc service management. Môi trường test cần dữ liệu, credential và endpoint riêng. Nếu kiểm thử tích hợp cần mô phỏng production, dùng staging/test environment với cấu hình tương đương nhưng không chia sẻ quyền hoặc dữ liệu nhạy cảm.

Các nguyên tắc:

- Không tạo route từ test subnet tới production subnet; không dựa vào việc job “không biết địa chỉ” để bảo vệ.
- Production security group/firewall chỉ nhận từ nguồn deploy/operation được phê duyệt.
- Tách DNS zone và service discovery; runner test không phân giải hoặc truy cập tên nội bộ production nếu không cần.
- Không dùng production credential trong test; tạo danh tính và secret riêng cho staging.
- Không sử dụng production data thật nếu không có phê duyệt và biện pháp bảo vệ dữ liệu phù hợp; ưu tiên dữ liệu tổng hợp hoặc đã ẩn danh.
- Tách registry read/write và package namespace; test không thể ghi đè artifact production.
- Không dùng chung cache, volume hoặc file share giữa test và production runner.
- Mọi kết nối tạm thời để chẩn đoán phải có ticket, owner, nguồn/đích, thời hạn và tự đóng khi hết nhu cầu.

### Luồng triển khai production có kiểm soát

Nếu pipeline cần triển khai production, không mở kết nối production cho runner test. Dùng job deploy riêng trên runner/pool có network path và identity riêng. Job deploy nhận artifact theo digest sau khi security gate, provenance và phê duyệt đạt. Hệ thống đích xác thực danh tính deploy và giới hạn quyền vào đúng dịch vụ.

## 7. Phân đoạn theo lớp hạ tầng

Một hệ thống thường cần nhiều lớp kiểm soát đồng thời:

| Lớp | Cơ chế | Điều cần xác minh |
|---|---|---|
| Cloud network | VPC/VNet, subnet, route table, peering, NAT, security group/NSG | Không có route hoặc rule từ test tới management/production; egress giới hạn. |
| Firewall | Network firewall, host firewall, ACL | Default deny; rule có owner, mục đích, nguồn/đích và thời hạn. |
| Kubernetes | Namespace, NetworkPolicy, CNI policy, service account | Pod runner chỉ kết nối endpoint cần; không có quyền cluster-admin hoặc host network. |
| DNS | Private zone, resolver policy, filtering | Tách tên miền nội bộ; ghi nhận query; chặn DNS tunnel nếu policy yêu cầu. |
| Proxy | Egress proxy, authentication, destination allowlist | Runner không bypass proxy bằng route khác; log không chứa secret. |
| Identity | OIDC, IAM role, service account, mTLS | Credential chỉ cấp cho job/pool được phép; network không thay thế authorization. |
| Hệ thống đích | Firewall ứng dụng, API authn/authz, admission policy | Chỉ chấp nhận danh tính và hành động được phép kể cả khi request đi qua mạng nội bộ. |

### Ví dụ NetworkPolicy cho Kubernetes

Đoạn YAML sau minh họa nguyên tắc default-deny egress cho namespace runner và chỉ mở DNS cùng một số dịch vụ cụ thể. CIDR, label, port và endpoint cần thay theo cluster thực tế; cú pháp hỗ trợ phụ thuộc CNI và chính sách mạng đang dùng.

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: runner-test-egress
  namespace: ci-test
spec:
  podSelector:
    matchLabels:
      role: test-runner
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              name: dns-system
      ports:
        - protocol: UDP
          port: 53
        - protocol: TCP
          port: 53
    - to:
        - ipBlock:
            cidr: 10.40.12.0/24
      ports:
        - protocol: TCP
          port: 443
```

Ví dụ chỉ minh họa allowlist ở lớp Kubernetes. Nó không chứng minh endpoint trong CIDR chỉ là dependency mirror, và cũng không thay thế cloud firewall, route table hoặc policy của hệ thống đích. Cần xác minh CNI thực thi NetworkPolicy, namespace label được bảo vệ và không có hostNetwork/privileged pod bỏ qua ranh giới.

## 8. DNS, proxy và kết nối tới dịch vụ ngoài

DNS có thể tiết lộ destination mà runner truy cập, nhưng cũng có thể bị lạm dụng để truyền dữ liệu. Dùng resolver được quản lý, ghi query metadata và giới hạn truy cập tới DNS resolver ngoài nếu kiến trúc cho phép. Với các runner không tin cậy, cân nhắc chặn DNS-over-HTTPS hoặc DNS-over-TLS tới endpoint không được phê duyệt để tránh bypass policy egress.

Proxy egress có thể thực thi allowlist hostname, xác thực workload và ghi metadata request. Tuy nhiên:

- Runner không được có route trực tiếp ra Internet để bypass proxy.
- Proxy không ghi header `Authorization`, cookie, token hoặc request body nhạy cảm.
- TLS inspection chỉ dùng khi có cơ sở pháp lý/chính sách, được phê duyệt và không làm lộ secret ký hoặc credential.
- Cần quản lý certificate trust và bảo vệ private key của proxy.
- Kết nối tới IP trực tiếp, alternate DNS hoặc IPv6 cũng phải được kiểm soát.

Đối với dịch vụ cần thiết nhưng có endpoint động, dùng private endpoint, service tag hoặc cơ chế allowlist được nhà cung cấp duy trì nếu có. Rà soát định kỳ nguồn của danh sách và thay đổi phạm vi.

## 9. Tách quyền mạng khỏi quyền danh tính

Phân đoạn mạng giới hạn nơi runner có thể kết nối; IAM và application authorization giới hạn hành động mà danh tính có thể thực hiện. Cần áp dụng cả hai. Một runner test có thể không có route production nhưng vẫn có token production trong environment; token đó có thể bị dùng từ một máy khác nếu bị đánh cắp. Ngược lại, một runner có route tới production nhưng không có credential vẫn có thể khai thác endpoint yếu hoặc dịch vụ chưa xác thực.

Các yêu cầu kết hợp:

- Runner test không có route tới production và không nhận credential production.
- Secret manager từ chối workload test khi yêu cầu secret production.
- Production API xác minh workload identity, audience, subject và role; không tin chỉ vì source IP nội bộ.
- Deploy runner chỉ nhận credential sau khi gate và environment approval đạt.
- Registry giới hạn quyền đọc/ghi theo package; test không có quyền publish release.
- Audit ghi cả quyết định mạng và quyết định IAM để điều tra được đường truy cập.

## 10. Kiểm thử phân đoạn mạng

Không nên chỉ dựa vào cấu hình firewall trên giấy. Cần kiểm tra từ đúng runner, namespace, subnet và user context để xác minh policy thực sự có hiệu lực.

| Kiểm thử | Kết quả mong đợi |
|---|---|
| Runner test truy cập dependency mirror được phép | Thành công qua endpoint/proxy đã cấu hình. |
| Runner test truy cập source control read endpoint | Thành công với quyền đọc cần thiết. |
| Runner test truy cập management subnet | Bị từ chối ở lớp mạng. |
| Runner test truy cập production database/API/cluster | Bị từ chối ở lớp mạng; hệ thống đích vẫn yêu cầu auth riêng. |
| Runner test truy cập cloud metadata service | Bị chặn nếu không có nhu cầu được phê duyệt. |
| Runner test truy cập registry ghi release | Bị từ chối bởi cả network path và IAM policy phù hợp. |
| Runner test kết nối Internet tùy ý | Bị chặn hoặc chỉ đi qua proxy allowlist. |
| Deploy runner truy cập đúng production endpoint | Thành công khi identity và phê duyệt hợp lệ. |
| Deploy runner truy cập management API không liên quan | Bị từ chối. |
| IPv6 hoặc IP trực tiếp bypass proxy | Bị chặn theo policy tương ứng. |
| DNS query tới resolver ngoài | Bị chặn hoặc được ghi nhận theo chính sách DNS. |

Thực hiện cả kiểm thử âm tính và dương tính. Nếu mọi kết nối đều thất bại, mạng có thể bị đóng quá mức và job không thể thực hiện nhiệm vụ. Nếu kết nối tới production thành công từ runner test, xem đó là lỗi phân đoạn cần khắc phục trước khi sử dụng runner cho mã không tin cậy.

## 11. Giám sát và audit luồng mạng

Log mạng cần liên kết được source runner, destination, process/job context và quyết định firewall/proxy. Các trường nên thu thập:

- Runner ID, host identity, pool, subnet/VPC/VNet và image digest.
- Repository, workflow, event, ref, commit SHA, run ID và job ID.
- Source/destination IP, port, protocol, hostname/SNI nếu có thể quan sát hợp pháp.
- DNS query, proxy request ID, firewall allow/deny và byte count.
- Process ID, executable path và user nếu host telemetry hỗ trợ.
- Environment/trust tier, policy version và owner của endpoint được phép.
- Thời gian bắt đầu/kết thúc, correlation ID và trạng thái job.

Không lưu token, header nhạy cảm hoặc payload đầy đủ chỉ để giám sát egress. Log cần được gửi tới hệ thống tập trung nằm ngoài quyền ghi của runner. Cảnh báo khi runner test kết nối tới production/management, truy cập metadata service, mở kết nối mới sau khi job kết thúc hoặc gửi lượng dữ liệu bất thường tới destination chưa được phê duyệt.

## 12. Xử lý khi phát hiện kết nối trái phép

Khi runner test tạo kết nối tới management hoặc production, cần coi đây là sự kiện bảo mật cho tới khi chứng minh được nguyên nhân hợp lệ.

1. **Cách ly nguồn:** ngừng cấp job mới, áp dụng network quarantine hoặc loại runner khỏi pool theo quy trình ứng phó.
2. **Xác định ngữ cảnh:** thu runner ID, run/job ID, repository, workflow, event, ref, commit và thời điểm.
3. **Bảo toàn bằng chứng:** lấy firewall/flow, DNS, proxy, host process, agent log và policy snapshot; không chỉ dựa vào console output của job.
4. **Xác định dữ liệu và quyền có thể bị ảnh hưởng:** kiểm tra secret, token, metadata service, production API và tài nguyên mà source runner có thể truy cập.
5. **Thu hồi credential:** thu hồi token/lease có nguy cơ; kiểm tra registry/cloud audit và hành động đã thực hiện.
6. **Khắc phục đường mạng:** loại route/peering/rule không cần; cập nhật network policy, proxy và security group qua review.
7. **Tái tạo runner:** nếu nghi host bị xâm nhập, hủy instance và dựng lại từ image đã xác minh.
8. **Kiểm chứng:** chạy lại kiểm thử âm tính từ runner test và kiểm thử dương tính từ deploy runner; lưu bằng chứng trước khi mở lại pool.

Nếu có khả năng production data hoặc workload đã bị truy cập, mở rộng điều tra sang hệ thống đích và quy trình ứng phó của môi trường đó. Chỉ đóng kết nối mạng không đảo ngược được thao tác đã thực hiện.

## 13. Quản lý ngoại lệ kết nối

Một job kiểm thử tích hợp có thể cần truy cập dịch vụ đặc biệt. Ngoại lệ phải được quản lý theo nguyên tắc tối thiểu:

- Nêu rõ repository, workflow, runner pool, nguồn/đích, port, protocol và mục đích.
- Dùng staging/test endpoint thay cho production nếu có thể.
- Nếu cần production read-only cho một bài kiểm tra đặc biệt, phải có đánh giá dữ liệu, credential riêng, owner và phê duyệt độc lập; ưu tiên dữ liệu tổng hợp hoặc bản sao đã bảo vệ.
- Giới hạn thời gian, phạm vi IP/endpoint và số job được áp dụng.
- Ghi audit cho người yêu cầu, người duyệt, policy version và thời điểm tự hết hạn.
- Kiểm tra lại sau khi thay đổi kiến trúc hoặc kết thúc mục đích sử dụng.

Không mở một route rộng cho toàn bộ runner pool chỉ để đáp ứng một job. Tạo runner pool hoặc network policy riêng cho nhu cầu ngoại lệ, sau đó thu hồi khi công việc hoàn tất.

## 14. Checklist triển khai

- [ ] Đã lập sơ đồ management, CI control plane, runner test, dependency, artifact, staging, production và logging zones.
- [ ] Runner test không có route hoặc firewall permission tới management subnet và production resources.
- [ ] Ingress vào runner bị chặn mặc định; quản trị chỉ qua mạng/bastion được phê duyệt.
- [ ] Egress của runner test chỉ tới source control, mirror, orchestrator, artifact staging và log endpoint cần thiết.
- [ ] Không cho runner test truy cập cloud metadata service hoặc control plane nếu không có nhu cầu được phê duyệt.
- [ ] DNS, proxy, IPv4, IPv6 và IP trực tiếp không tạo đường bypass policy.
- [ ] Runner test không có production credential; secret manager từ chối yêu cầu sai environment/workload.
- [ ] Production chỉ nhận kết nối từ deploy path được phê duyệt và vẫn xác minh identity ở lớp ứng dụng.
- [ ] Registry tách quyền đọc dependency, ghi artifact ứng viên và publish release.
- [ ] NetworkPolicy/security group/firewall được kiểm thử từ đúng runner context.
- [ ] Log mạng liên kết runner, job, process, destination và allow/deny decision mà không chứa secret/payload nhạy cảm.
- [ ] Có cảnh báo và quy trình cách ly khi runner test kết nối tới management/production hoặc endpoint ngoài baseline.
- [ ] Ngoại lệ mạng có owner, mục đích, phạm vi, thời hạn và audit.

Tách mạng kiểm thử khỏi hệ thống quản trị và production tạo ra ranh giới quan trọng giữa mã có thể chưa được tin cậy và tài nguyên vận hành. Khi route, ingress, egress, DNS, proxy và danh tính đều được giới hạn theo vai trò, runner test có thể thực hiện công việc cần thiết mà không trở thành điểm truy cập mặc định tới các hệ thống có mức đặc quyền cao hơn.
