# Cô lập workload cùng lưu lượng mạng theo mức độ sự cố

## 1. Bối cảnh: phản ứng nhanh nhưng phải cô lập đúng đối tượng

Một hệ thống thanh toán chạy trong Kubernetes có một Pod `payments-api-7f8d...` gửi lưu lượng bất thường tới một đích chưa được phê duyệt. Công cụ runtime cảnh báo tiến trình lạ đọc file nhạy cảm và tạo các kết nối outbound. Kỹ sư trực ca có thể muốn `kubectl delete pod` ngay lập tức. Tuy nhiên Pod bị xóa có thể được ReplicaSet tạo lại với cùng image cấu hình sai, bằng chứng bộ nhớ/tiến trình mất đi, và lưu lượng độc hại vẫn tiếp diễn trên Pod mới. Ngược lại, áp một NetworkPolicy “deny all” không kiểm tra các chính sách đang tồn tại có thể **không chặn được traffic**, vì Kubernetes NetworkPolicy chuẩn dùng **phép hợp của các quy tắc allow**, không có quy tắc deny ưu tiên tuyệt đối.

Bài toán thực sự là: **mức độ sự cố nào đòi hỏi biện pháp cô lập nào, trên workload/identity/node và luồng mạng nào, trong bao lâu, có rủi ro gì cho bằng chứng và tính sẵn sàng?**

Bài thuộc chương **Ứng phó sự cố**, module **DEVSECOPS_CONTAINER_SECURITY**, nơi người học đi từ bảo vệ image/build/registry, SBOM và quét CVE đến Linux privileges, secrets, chính sách Pod/Kubernetes, giám sát runtime và xử lý sự cố. Bài này tập trung vào **cô lập workload cùng lưu lượng mạng theo mức độ sự cố** trong Docker và Kubernetes. Các kỹ thuật minh họa phục vụ mục đích phòng vệ, có phân quyền, kiểm tra trước/sau và lộ trình khôi phục; không mặc định mọi lệnh đều được phép chạy trên production.

> **Mệnh đề trung tâm:** Cô lập có hiệu lực chỉ khi người ứng phó xác định được **tài sản, đường lưu lượng, phạm vi và cơ chế enforcement**, xác minh bằng quan sát đáng tin cậy, đồng thời lưu bằng chứng và tính đến vòng đời controller. “Đã áp policy” khác “traffic thực sự bị chặn”.

### 1.1. Kết quả học tập

Sau bài này, học viên có thể:

1. Phân loại một sự cố theo mức khẩn cấp, mức chắc chắn và phạm vi ảnh hưởng, không nhầm severity với một dấu hiệu đơn lẻ.
2. Chọn đúng lớp cô lập: tiến trình/container, Pod, Service/Ingress, namespace, node, registry/identity hoặc network segment.
3. Phân biệt **containment**, **eradication**, **recovery** và **evidence preservation**.
4. Giải thích semantics của Kubernetes NetworkPolicy: mặc định allow khi chưa bị isolated, policy allow hợp lại, kiểm soát ingress/egress độc lập, yêu cầu CNI hỗ trợ.
5. Thiết kế mẫu quarantine policy có điều kiện, hiểu giới hạn khi có các allow policies hiện hữu, hostNetwork/node traffic, DNS và kết nối đã thiết lập.
6. So sánh `cordon`, `drain`, `scale`, `delete`, `pause`, Docker network disconnect và khi nào các thao tác đó **không** tương đương cô lập.
7. Phân tích ServiceAccount/RBAC/credentials và khả năng attacker tiếp tục gọi Kubernetes API hoặc backend dù Pod đã bị hạn chế mạng.
8. Duy trì chain of custody, thời gian/logs, Pod UID/image digest và bản đồ phụ thuộc trước khi thay đổi trạng thái.
9. Thực hiện bài thực hành an toàn với fixture trong bộ nhớ, manifest chỉ để review, lệnh read-only hoặc server dry-run ở lab được cấp phép.
10. Xác minh âm tính/dương tính sau cô lập, quyết định escalation và rollback/khôi phục có phê duyệt.

## 2. Những khái niệm không được trộn lẫn

### 2.1. Containment, eradication và recovery

| Giai đoạn | Câu hỏi | Ví dụ |
|---|---|---|
| **Identification / triage** | Sự kiện có thật? Phạm vi? Asset nào? | Correlate alert, Pod UID, node, flow logs |
| **Containment** | Cắt đường gây hại nào ngay, giữ bằng chứng ra sao? | Chặn outbound C2, ngắt Service exposure, quarantine node |
| **Eradication** | Loại bỏ nguyên nhân sau điều tra | Rebuild image, vá CVE, xóa persistence trái phép, revoke token |
| **Recovery** | Khôi phục dịch vụ ở trạng thái được tin cậy | Redeploy known-good digest, mở traffic từng bước |
| **Lessons learned** | Ngăn tái diễn và cập nhật quy trình | Admission, RBAC, network baselines, tabletop |

Containment không tự sửa image, credential đã lộ hoặc backdoor trong source. Recovery không thể chỉ là “bỏ label quarantine” khi chưa biết root cause.

### 2.2. Cô lập workload và cô lập traffic

- **Workload isolation:** khống chế một process/container/Pod hoặc nhóm workload, giới hạn khả năng tiếp tục chạy, được tạo lại, sử dụng volume và identities.
- **Network isolation:** thay đổi các luồng vào/ra giữa Pod, Services, external destinations, metadata endpoints và namespaces/tenants.
- **Identity isolation:** vô hiệu hoặc thu hẹp token, ServiceAccount permissions, cloud IAM credentials, registry tokens và application sessions.
- **Host/node isolation:** giảm tương tác của một node nghi bị compromise với cluster và hệ thống khác, đồng thời phối hợp điều tra.

Phần lớn incident nghiêm trọng cần **nhiều lớp phối hợp**: chặn egress nhưng token đã bị đánh cắp có thể vẫn dùng được từ thiết bị khác; revoke token nhưng process vẫn có đường ngang tới workload khác.

### 2.3. “Network disconnected” chưa chắc “quarantined”

Nếu Pod có nhiều NIC/network attachments, nếu CNI không enforce NetworkPolicy hoặc có allow policy rộng tồn tại, một thay đổi mạng đơn lẻ có thể không ngăn mọi luồng. Cần định nghĩa **allowed/denied flow matrix**, sau đó đo thực tế.

## 3. Threat model trước khi bấm lệnh

### 3.1. Tài sản

- Customer data, secrets, credentials, tokens, kubeconfig, registry keys.
- Pod/container process, writable layer, volumes, PVC và node filesystem.
- Kubernetes API, scheduler/kubelet/CRI, admission và control-plane logs.
- Ingress/API gateway, Services/Endpoints, egress gateway, DNS, internal databases và external destinations.
- Artifact/image digests, SBOM/provenance, runtime process tree và forensic evidence.
- Tính sẵn sàng: payments, checkout, health services, quorum, message queue và recovery controls.

### 3.2. Đối thủ/lỗi

| Loại | Ví dụ | Tác động cô lập cần cân nhắc |
|---|---|---|
| Image bị cấy mã | Backdoor nhận lệnh ra ngoài | Không chỉ chặn Pod hiện tại; ngăn tạo Pod từ image đó |
| Application RCE | Process lạ đọc token/PVC | Tách network, rotate credentials, giữ evidence |
| Credential theft | ServiceAccount token dùng từ nơi khác | NetworkPolicy của Pod không chặn kẻ đã có token ở máy khác |
| Compromised node | CRI/containerd/kubelet/host root bất thường | Pod-only isolation có thể không đủ |
| Lateral movement | Pod quét network nội bộ | East-west filtering theo identity/namespace/network |
| Exfiltration | Egress đến domain/IP lạ | Egress containment, DNS/flow evidence, dest validation |
| Misconfiguration | Allow policy mở rộng hoặc service mesh bypass | Kiểm enforcement thực, không chỉ YAML |
| Availability attack | Đổi policy làm đứt DB/DNS/quorum | Phased isolation, SLO monitoring, emergency rollback |

### 3.3. Nhận diện đối tượng chính xác

Không chỉ dựa vào Pod name vì Pod có thể bị tạo lại với name/UID khác. Ghi:

~~~text
Cluster/context:
Namespace:
Pod name and UID:
Owner references (ReplicaSet/Deployment/Job/DaemonSet):
Node name:
ServiceAccount:
Image reference + imageID/digest:
Pod labels and selected NetworkPolicies:
Pod IP(s), Service/Endpoints, exposed ports:
Attached volumes and network interfaces:
Suspected outbound destinations:
Event timestamp source and timezone:
Incident ticket / approval / on-call:
~~~

UID/immutable references giúp tránh cô lập nhầm Pod mới; labels/selector vẫn có thể bị đổi và phải được kiểm soát bởi controller/phân quyền.

## 4. Severity khác confidence: hai trục quyết định

### 4.1. Ví dụ phân tầng **tham khảo**

| Mức | Tín hiệu | Hành động mặc định đề nghị | Approval/escalation |
|---|---|---|---|
| **SEV-4 — theo dõi** | Alert đơn lẻ, không có bằng chứng compromise, rủi ro thấp | Tăng quan sát, kiểm logs/flows; tránh thay đổi production vội | SRE/SOC theo runbook |
| **SEV-3 — nghi vấn có cơ sở** | Lưu lượng khác baseline, chưa rõ actor/extent | Cô lập chọn lọc destination hoặc một canary/test workload, tăng thu evidence | Incident lead + service owner |
| **SEV-2 — compromise có xác suất cao** | Process lạ + token access + egress bất thường | Cô lập affected Pod/namespace flows, chặn C2, khóa identity phù hợp | Security/Platform/SRE đồng duyệt theo quyền |
| **SEV-1 — đang gây hại/lây lan rộng** | Exfil rõ, lateral movement, node/root compromise, nhiều tenants | Containment diện rộng có kiểm soát; node/network/credential quarantine và incident command | Incident commander/authorized emergency path |

Đây là **mô hình ví dụ**, không phải định nghĩa severity chung của mọi tổ chức. Quy mô khách hàng, dữ liệu, môi trường luật định, thời gian khôi phục và threat actor làm thay đổi mức ưu tiên. Có thể cần hành động khẩn ngay khi confidence chưa tuyệt đối nếu nguy cơ ảnh hưởng nghiêm trọng; phải ghi cơ sở quyết định.

### 4.2. Confidence và blast radius

Một alert nghiêm trọng nhưng nhiều false positives cần chọn biện pháp **có thể đảo ngược, ít phá bằng chứng** khi chưa có xác nhận. Ngược lại, dấu hiệu credential đang bị dùng để truy cập control plane có thể buộc revoke quyền ngoài Pod dù chưa biết nguyên nhân RCE.

### 4.3. Quyền kích hoạt

Không có “quyền IR” tự động trong Kubernetes. Người ứng phó phải có quyền qua RBAC, IAM, network controller hoặc break-glass policy. Quyền được cấp sau khi phê duyệt và log; không tự tạo cluster-admin, sửa audit logs hoặc vượt qua admission để “cô lập”.

## 5. Ma trận containment theo severity, scope và rủi ro

| Điều kiện | Ưu tiên lớp cô lập | Biện pháp khả dĩ | Rủi ro chính |
|---|---|---|---|
| Một Pod nghi C2 egress | Egress của Pod và destination | CNI-specific deny, egress gateway/firewall, scope label được quản trị | NetworkPolicy chuẩn deny mẫu có thể bị allow khác ghi đè |
| Một app replica nghi compromise | Pod + identity + ingress | Quarantine traffic, tách khỏi Service, bảo toàn process evidence | Controller lập tức thay Pod, SLO ảnh hưởng |
| Toàn Deployment image độc hại | Release/owner controller + image | Chặn rollout/image digest, tách ingress/egress, replace qua known-good | Scale/delete trước forensic mất bằng chứng |
| Namespace tenant bị lây ngang | Namespace/tenant network & RBAC | Boundary isolation, cross-namespace policy, credential revoke | Phụ thuộc DNS/K8s API/db bị đứt |
| Container có dấu hiệu host access | Node/CRI/runtime | Node isolation theo procedure, credential containment, đánh giá pods cùng node | Chỉ `cordon` không chặn network |
| Credentials dùng từ bên ngoài | Identity/backend | Revoke/rotate token, IAM session, restrict Kubernetes API | Pod isolation không thu hồi token đã sao chép |
| DDoS từ Internet vào Service | Edge/Ingress/LB/API gateway | Rate limit, WAF/LB/route isolation, queue capacity | NetworkPolicy pod-only không ngừng external flood ở edge |
| Sự cố nhầm cảnh báo | Monitoring/triage | Thu thập thêm evidence, hủy thay đổi chưa cần | Hành động mạnh gây downtime không đáng có |

### 5.1. Cơ chế khác nhau theo nơi chặn

Đường ingress thường có nhiều điểm: external load balancer → ingress controller → Service → Pod; đường egress: Pod → CNI/sidecar/service mesh → node/egress gateway → mạng ngoài. Chặn ở lớp nào xác định **traffic nào** bị ngừng; một rule chặn Service frontend không bảo đảm chặn trực tiếp Pod IP hoặc kết nối bên ngoài theo đường khác.

### 5.2. Cô lập không phải xóa

Xóa Pod hay container có thể là **eradication/takedown**, không tự tương đương containment có bảo toàn bằng chứng. Một biện pháp mạng reversible có thể phù hợp trước khi forensic snapshot; nhưng nếu exfil đang xảy ra, containment nhanh có thể ưu tiên hơn evidence đầy đủ. Incident commander ghi tradeoff.

## 6. Quy trình quyết định 60 giây đầu (định hướng)

~~~mermaid
flowchart TD
  A["Runtime/network alert"] --> B["Confirm context, Pod UID/node/owner"]
  B --> C{"Active harm / widespread compromise?"}
  C -->|"Có"| D["Authorized emergency incident command"]
  C -->|"Chưa rõ/không"| E["Triage + preserve minimum evidence"]
  D --> F{"Host or identities compromised?"}
  F -->|"Có"| G["Node / identity / network containment"]
  F -->|"Không"| H["Pod / Service / selected flow containment"]
  E --> I{"Evidence supports containment?"}
  I -->|"Có"| H
  I -->|"Chưa"| J["Monitor + acquire targeted evidence"]
  G --> K["Verify denied and allowed flow matrix"]
  H --> K
  K --> L{"Remaining lateral/egress paths?"}
  L -->|"Có"| M["Escalate enforcement layer and scope"]
  M --> K
  L -->|"Không"| N["Eradication, recovery, evidence and postmortem"]
~~~

Đây là quyết định theo ý nghĩa, **không** phải một script thực thi trong 60 giây. Người trực ca cần biết danh sách playbooks/approvals, phân biệt bảo vệ hiện trường và ảnh hưởng business.

### 6.1. Cần làm ngay nhưng không phá bằng chứng

1. Xác định incident ID, người chỉ huy và timestamp đáng tin.
2. Chốt Pod UID, namespace, node, controller, image digest và network flows.
3. Bật hoặc giữ logging/audit/flow collection theo chính sách, không ghi credentials thô.
4. Ghi **trạng thái trước thay đổi** của NetworkPolicies, selectors, Service/EndpointSlice và egress rules.
5. Chọn biện pháp có vùng ảnh hưởng nhỏ nhất mà **thực sự cắt đường gây hại**; nếu không đủ thì mở rộng theo chứng cứ.
6. Đo hậu kiểm: connection attempts mới và đang tồn tại, endpoints được phép, Pod/controller availability, customer SLO.

## 7. Bảo toàn bằng chứng trước containment khi có thể

### 7.1. Evidence volatile và persistent

| Bằng chứng | Tính dễ mất | Cần lưu gì |
|---|---|---|
| Process tree, open sockets, command line | Có thể mất khi kill/restart | Metadata tối thiểu đã redacted, process IDs, container ID |
| Memory/process state | Rất dễ mất khi terminate, đòi chuyên gia IR | Thu qua quy trình được ủy quyền, giới hạn truy cập và storage |
| Container writable layer | Có thể mất sau xóa/recreate | Snapshot forensic có bảo toàn provenance, không đưa thẳng vào production |
| Kubernetes Pod status/events | Events hết hạn, Pod bị xóa | Pod UID, owner, state và timestamps |
| Runtime/CRI/node logs | Có thể rotate | Log range, node, timestamps, digest/chain of custody |
| Network flows/DNS/proxy | Bị sample/retention giới hạn | Source/dest/ports, bytes/time, decision; không thu payload vượt quyền |
| PVC/data stores | Có thể bị process sửa | Snapshot có phê duyệt, phân quyền theo dữ liệu khách hàng |
| Kubernetes API audit | Retention/backend riêng | Username/verb/object/responseStatus, correlation ID |
| Container image | Tag có thể drift | Immutable image digest và provenance |

### 7.2. Thu thập bằng chứng có quyền và giới hạn

Không mặc định dùng `kubectl exec`, `docker exec`, `nsenter`, privileged DaemonSet hoặc tải bộ nhớ tiến trình khi chưa được phê duyệt. Các hành động này có thể thay đổi hiện trường, lộ bí mật hoặc mở rộng quyền. Lệnh `kubectl logs` có thể hiện tokens/customer data; cần redaction và điều khiển phân quyền.

### 7.3. Hash và custody

Một file log/snapshot sau khi thu được nên có content digest, timestamp, source Pod UID/node, collector identity, incident ID và storage hạn quyền. Hash **không** chứng minh log không bị kẻ tấn công sửa **trước** khi thu; cần đối chiếu nhiều nguồn như API audit, eBPF/CNI flows, service logs và cloud telemetry.

### 7.4. Không “cứu bằng chứng” gây nguy hại mới

Nếu exfiltration đang tiếp diễn, không kéo dài thời gian mở network để chờ chụp memory vô hạn. Cần cân bằng tốc độ containment với forensic và thiệt hại; những thu thập xâm lấn thuộc đội được ủy quyền.

## 8. Bản đồ lưu lượng: trước khi chặn phải hiểu ai nói chuyện với ai

### 8.1. Xác định luồng

~~~text
External ingress -> LoadBalancer / API gateway / Ingress -> Service -> Pod
Pod -> Pod cùng namespace
Pod -> Pod khác namespace / cluster khác
Pod -> CoreDNS / DNS resolver
Pod -> Kubernetes API / admission-related services
Pod -> database / message queue / secrets service
Pod -> egress gateway / NAT -> external network
Node hostNetwork / kubelet / runtime services -> control plane / Pod
~~~

Một Pod có thể có nhiều cổng và container/sidecar, Service selector thay đổi theo labels, traffic đi thẳng tới Pod IP hoặc đi qua mesh proxy. Inventory Service/EndpointSlice/Ingress, NetworkPolicy, service mesh mTLS/AuthorizationPolicy và CNI-specific policies giúp chọn đúng nơi thực thi.

### 8.2. Ma trận cần giữ và cần chặn

| Source | Destination | Protocol | Trạng thái khi quarantine | Vì sao |
|---|---|---|---|---|
| Pod bị nghi xâm nhập | Internet không được phép | TCP/UDP bất kỳ | **DENY** | Cắt exfil/C2 |
| Pod bị nghi xâm nhập | Pods tenant khác | TCP/UDP bất kỳ | **DENY** | Giảm lateral movement |
| Mọi client | Service frontend của Pod bị nghi | App port | **DENY hoặc route sang replica sạch** | Tránh dữ liệu bị đánh cắp/khai thác |
| Forensic collector được ủy quyền | Telemetry output | Theo security design | **ALLOW có giới hạn** nếu thực sự cần | Giữ evidence |
| Pod không bị ảnh hưởng | Database dùng chung | App port | **ALLOW theo policy cũ** | Duy trì availability |
| Affected workloads | DNS/Kubernetes API | DNS/API | **Tùy threat model**, không mặc định allow | DNS/API có thể là kênh C2/đặc quyền |

Không tự cho phép DNS, time sync hoặc HTTPS chung chỉ vì “hạ tầng cần”: DNS tunneling và traffic qua proxy là các đường thất thoát. Khi cần ngoại lệ telemetry, nên dùng collector/host telemetry độc lập thay vì cho chính workload bị compromise tự gửi logs đến đích tùy ý.

### 8.3. Không thể cô lập bằng một FQDN trong NetworkPolicy chuẩn

NetworkPolicy Kubernetes chuẩn diễn tả selectors/IPBlock/ports, không có trường chuẩn để chặn hoặc allow DNS domain names theo FQDN. CNI-specific FQDN policies/egress gateway có thể cung cấp khả năng khác, nhưng domain-to-IP, CDN, DNS TTL, IPv6 và DNS tunneling cần kiểm riêng.

## 9. Kubernetes NetworkPolicy: ngữ nghĩa cốt lõi

### 9.1. Isolation theo hướng

Pod được chọn bởi một NetworkPolicy có `policyTypes: [Ingress]` sẽ trở thành ingress-isolated, và **chỉ** nhận inbound traffic được ít nhất một policy cho phép, cộng với các ngoại lệ/tính năng CNI/network thực tế. Tương tự, `Egress` chọn pod sẽ khiến egress cần được cho phép. Không có policy phù hợp thì Pod thường không bị Kubernetes NetworkPolicy chuẩn hạn chế theo hướng đó.

### 9.2. Quy tắc phép hợp allow

Nếu một Pod được nhiều NetworkPolicies chọn, **tập luồng cho phép bằng hợp của các allow rules**. Ví dụ:

~~~text
Policy A cho egress TCP/443 đến 10.0.0.0/8
Policy B chọn cùng Pod nhưng egress: []
Kết quả Kubernetes NetworkPolicy chuẩn: TCP/443 được Policy A allow vẫn có thể đi.
~~~

`egress: []` không phải một rule “deny override” Policy A. Tính năng explicit deny/tier priorities có thể tồn tại trong CNI policy riêng; không nhầm chúng với NetworkPolicy chuẩn.

### 9.3. Hai phía của kết nối

Đối với Pod A gửi tới Pod B, lưu lượng phải được **cho phép bởi chính sách egress áp lên A và ingress áp lên B** nếu các hướng tương ứng đang bị isolated. Đối với egress ra Internet, xét policy của Pod gửi, đường NAT/firewall/egress gateway và những kết nối bypass.

### 9.4. Phụ thuộc CNI

NetworkPolicy object có thể được API server lưu hợp lệ nhưng **không có network enforcement** nếu CNI plugin không triển khai NetworkPolicy hoặc tính năng hỗ trợ chưa đúng. Cần test trên CNI hiện có, với cả kết nối mới và đang mở. Không lấy `kubectl apply -f policy.yaml` thành công làm chứng nhận cô lập.

### 9.5. Giới hạn node/host traffic

Behavior traffic từ/tới node, hostNetwork Pods, kubelet và đường host-to-Pod có các ngoại lệ/phụ thuộc plugin; NetworkPolicy chuẩn không phải host firewall. Tài liệu Kubernetes cho phép traffic Pod–node theo các điều kiện đặc biệt và cũng không bảo đảm tất cả kết nối đang tồn tại bị cắt ngay khi policy thay. Khi nghi node compromise, đánh giá network segmentation ở hạ tầng và node containment riêng.

## 10. Mẫu NetworkPolicy quarantine tối thiểu — nhưng chưa đủ để đảm bảo block

### 10.1. Mẫu chỉ để review

~~~yaml
# TEMPLATE ONLY. KHÔNG áp lên namespace production khi chưa kiểm tra policies khác.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: incident-quarantine-no-allow
  namespace: ir-lab
  labels:
    security.example.invalid/owner: incident-response
spec:
  podSelector:
    matchLabels:
      security.example.invalid/quarantine: "true"
  policyTypes:
    - Ingress
    - Egress
  ingress: []
  egress: []
~~~

Policy này chọn những Pods có label `security.example.invalid/quarantine=true` **trong namespace `ir-lab`** và không khai báo allow rules. Nó có thể khiến ingress/egress bị isolated nếu trước đó chưa có allow rules hợp lệ. **Nhưng nếu một NetworkPolicy khác chọn cùng Pod và cho phép traffic, traffic đó vẫn có thể đi**.

### 10.2. Quyền sửa label là critical

Nếu ứng dụng/attacker có quyền `patch pods` hoặc `patch deployments` và thay Pod label, nó có thể không còn match quarantine selector. Dùng trusted automation/incident controller, hạn RBAC và admission guardrails; tránh đặt bảo mật chỉ trên mutable label do workload owner có thể đổi.

### 10.3. Label và namespace lifecycle

Policy nằm trong `ir-lab` không tự chọn Pods từ namespace khác. `namespaceSelector` dùng trong peers để xác định các namespaces giao tiếp chứ không tạo cross-namespace `podSelector` áp lên Pods khác. Khi cô lập namespace, cần policy/mô hình chọn toàn bộ Pods đúng namespace và kiểm allow policies tương ứng.

### 10.4. Không đặt target namespace vào `default` không kiểm

Trong lab nên dùng namespace thử riêng đã được cấp quyền; trên production cần namespace thật trong change ticket. Không copy-paste policy sang `default` hoặc `kube-system` vì có thể ảnh hưởng DNS/control plane/system agents nếu CNI thực thi.

## 11. Phương án chặn chắc hơn nếu nhiều policy cùng chọn Pod

### 11.1. Lý do không nên chỉ “thêm deny all”

NetworkPolicy chuẩn additive allow khiến một quarantine rule rỗng không có quyền “thu hồi” những allow rules đã tồn tại. Muốn cô lập thực sự, cần:

1. **Inventory tất cả NetworkPolicies** chọn Pod hiện tại và peer selectors theo từng hướng.
2. Thay đổi/thu hẹp các allow rules theo change approval **nếu được phép**.
3. Dùng policy tier/explicit deny của CNI hoặc network enforcement ở gateway/firewall nếu giải pháp có hỗ trợ.
4. Cân nhắc di chuyển workload sang quarantine trust domain **sau** khi đã bảo toàn evidence và xác minh semantics/cost.
5. Xác nhận flow-level deny bằng traffic tests/logs thay vì chỉ đọc YAML.

### 11.2. Tiered deny là vendor-specific

Cilium, Calico hoặc các CNI khác có thể có global/network policies, precedence hay explicit deny semantics **khác nhau theo version/config**. Không áp một resource không có trong Kubernetes NetworkPolicy chuẩn như thể portable. Với những tính năng này, cần tài liệu nhà cung cấp đúng phiên bản, change-control và kiểm traffic thật.

### 11.3. Network firewall có mặt trái

Chặn egress tại gateway/node/cloud firewall có thể cắt nhanh C2/Internet nhưng vẫn không chặn east-west traffic nếu workload giao tiếp trực tiếp trong cluster. Ngược lại, chặn Pod-to-Pod bằng CNI có thể không chặn một token bị đánh cắp truy cập API từ địa điểm khác. Áp các lớp phối hợp.

## 12. Policy áp đúng chưa? Nhận diện ingress/egress cho cả IPv4/IPv6

### 12.1. IPv4 và IPv6

`ipBlock` diễn tả CIDR theo protocol family tương ứng. Trong cluster dual-stack, chỉ chặn hoặc allow IPv4 mà không xem IPv6 có thể để lại đường lưu lượng khác. NetworkPolicy chuẩn không phải một “explicit deny all IPs” có ưu tiên; đánh giá rule union cho cả hai families theo CNI thực tế.

### 12.2. NAT và thấy IP nào?

Địa chỉ source/destination mà NetworkPolicy nhìn thấy trước/sau NAT tùy network plugin, Service routing và node implementation. Không dựa tuyệt đối vào một IP trong flow log để kết luận đó là client gốc; kết hợp network flow, ingress/proxy metadata và workload identities.

### 12.3. NetworkPolicy chặn IP không tương đương chặn identity

Pods thay IP sau khi bị recreate; selectors bám nhãn có thể nhận Pod mới, còn danh sách static IP có thể bỏ sót. Với identity-aware authorization (service mesh/mTLS) có thể xác định service identities nhưng đó là **policy plane khác**; vẫn cần xử lý token compromise và bypass paths.

## 13. Đường DNS và cơ chế phân giải tên khi quarantine

### 13.1. DNS là service dependency và kênh exfil

Ứng dụng cần DNS để tìm service, song attacker có thể lợi dụng DNS queries hoặc UDP/TCP 53 để làm tín hiệu C2/exfiltration. Không mặc định allow all DNS queries cho Pod bị cô lập. Nếu cho phép chỉ CoreDNS, cần lý do/monitoring/rate limit và kiểm không có alternate DNS resolver.

### 13.2. Ví dụ allow DNS **có điều kiện** — không phải quarantine tuyệt đối

~~~yaml
# OPTIONAL ALLOW EXAMPLE for a controlled lab; needs CNI and namespace label verification.
# KHÔNG ghép vào strict quarantine nếu threat model cấm DNS egress.
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: ir-lab-allow-cluster-dns-only
  namespace: ir-lab
spec:
  podSelector:
    matchLabels:
      security.example.invalid/quarantine: "true"
  policyTypes: [Egress]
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

Đây là **allow rule cộng dồn**, nên nó cho phép lưu lượng tới Pods đúng selectors trên UDP/TCP 53. Nhãn `k8s-app: kube-dns` không đảm bảo tồn tại ở mọi cluster, DNS có thể dùng NodeLocal DNSCache/node IP hoặc plugin khác. Mẫu này không là hướng dẫn bắt buộc mở DNS trong sự cố; cần xác minh chính xác DNS datapath, node/local exceptions và threat model.

### 13.3. Cần lưu tâm established DNS connections

Thay policy có thể không ngay lập tức cắt mọi established flow, nhất là TCP sessions/conntrack ở CNI hoặc proxy. Đo cả **fresh connections** và flow trước policy; đánh giá có cần chủ động đóng sockets/quarantine network path ở lớp mạnh hơn.

## 14. Ingress: chặn người dùng đến workload nghi bị chiếm

### 14.1. Chặn lối vào không giống chặn lối ra

Khi một API đã bị RCE, việc giảm public ingress có thể ngăn exploit mới nhưng process đã bị chiếm vẫn tiếp tục gọi network outbound. Ngược lại, deny egress không chặn client gửi request đến app và nhận dữ liệu từ app qua đường hồi đáp được connection tracking cho phép. Thiết kế **hai hướng riêng**.

### 14.2. Những điểm chặn ingress

| Điểm chặn | Chặn gì | Không chặn chắc chắn |
|---|---|---|
| External load balancer/WAF | Requests từ Internet vào entrypoint | East-west Pod IP direct traffic |
| Ingress/Gateway API route | Route/service-level ingress | Những service/port paths khác |
| Kubernetes Service selector | Pod được chọn làm endpoint qua Service | Direct Pod IP, existing connections, other Services |
| CNI ingress policy | Pod ingress theo plugin/policy | Host-network/host-level exceptions tùy CNI |
| Service mesh auth policy | Application identity/path permissions | Traffic bypass sidecar/mTLS nếu cấu hình thiếu |
| Node firewall/security group | Node/segment traffic | Luồng nội bộ không đi qua điểm chặn |

### 14.3. “Bỏ Pod khỏi Service” chưa đủ

Nếu label Pod thay để không còn match Service selector, EndpointSlice cập nhật theo reconciliation, nhưng client có thể vẫn giữ kết nối cũ hoặc truy cập Pod IP trực tiếp. Một Pod có nhiều Services cũng phải được inventory. Thêm nữa, thay labels có thể làm NetworkPolicy selectors không còn match, làm giảm containment. Phải đánh giá **hậu quả selector** trước khi patch Pod/Deployment.

### 14.4. Readiness probe khác network firewall

Đặt Pod NotReady có thể khiến Service tránh route traffic mới trong nhiều trường hợp, nhưng không đồng nghĩa mọi kết nối đến Pod IP bị chặn. Không dùng readiness như lớp bảo vệ duy nhất chống lây lan.

## 15. Egress: chặn C2 và data exfiltration có kiểm soát

### 15.1. Từ bằng chứng đến policy

Nếu có các flows bất thường đến dest IP/port cụ thể, cân nhắc chặn tại egress gateway/firewall hoặc CNI policy có deny semantics rõ. Chặn một IP riêng không bảo đảm attacker không đổi domain/IP/protocol; với SEV cao cần đánh giá egress deny-by-default theo trust domain và bỏ đường thay thế.

### 15.2. Telemetry trước/sau

~~~text
BEFORE:
  source Pod UID / IP / process / namespace
  destination IP/port, protocol, bytes sent
  firstSeen/lastSeen, DNS resolution and gateway path
  policy verdict and log source

AFTER:
  new connection to prohibited destination: DENIED?
  existing session observed bytes: 0/inactive or still active?
  DNS alternative / IPv6 / proxy path tested?
  allowed incident telemetry still delivered?
  non-incident workloads unaffected?
~~~

Định nghĩa “bị chặn” cần mô tả **gói tin/connection** và thời gian, không chỉ ghi “kubectl apply succeeded”.

### 15.3. Các luồng hệ thống không được mở bừa

Cho phép traffic tới DNS, object storage, SIEM hoặc Kubernetes API trong sự cố phải có lý do. Nếu forensic collector hoạt động ở node hoặc qua control plane riêng, có thể không cần Pod bị compromise trực tiếp có egress tới collector. Cắt luồng cần cân bằng data evidence với nguy cơ exfil qua chính kênh ngoại lệ.

## 16. Đông–tây: ngăn lateral movement trong cụm

### 16.1. Hạn chế theo trust domain

Lưu lượng east-west có thể đi từ affected Pod đến database, Redis, message queue, service mesh control plane, secret service, operator hoặc Pods tenant khác. Những đường này có thể nguy hiểm **dù không ra Internet**. Phân tách namespaces, Pod selectors, service identities và network segments theo trust domain.

### 16.2. Giới hạn của namespace

Namespace là ranh giới quản lý tài nguyên/RBAC tương đối, **không tự là firewall**. Pod trong namespace A có thể giao tiếp với B nếu network topology/policies cho phép. Với multi-tenant security, cần cả authorization của application/data và network restrictions.

### 16.3. Không chặn một chiều rồi kết luận hai chiều

Traffic A→B có thể còn đi nếu A egress và B ingress đều allow. Để ngăn A tạo kết nối mới đến B, có thể chặn trên egress A hoặc ingress B **qua cơ chế có hiệu lực**, nhưng nếu có node/host exceptions/sidecar bypass hoặc allowed policy khác, phải test. Không tự tuyên bố “đã loại bỏ lateral” chỉ vì một policy object mới.

### 16.4. Dữ liệu trong cùng PVC hoặc ServiceAccount

Ngay cả khi A/B không nói chuyện qua network, chúng có thể chia sẻ PVC, object store, credential hoặc backend API token. Network isolation không sửa authorization. Với incident tenant-to-tenant, kiểm riêng storage/data/identity sharing.

## 17. Container runtime và Docker: các thao tác dễ bị hiểu sai

### 17.1. Bảng so sánh

| Thao tác | Tác động | **Không** chứng minh |
|---|---|---|
| `docker network disconnect` | Gỡ container khỏi một Docker network được chỉ định nếu thành công | Container không còn các network/interface khác hoặc host paths |
| `docker pause` | Đóng băng processes bằng cơ chế runtime/cgroup phù hợp | Network policy đã chặn, sockets đều đóng, không còn forensic risk |
| `docker stop` | Yêu cầu process dừng, sau timeout có thể force terminate | Image/persistence đã bị eradicated |
| `docker kill` | Gửi signal/terminate process; phá trạng thái volatile | Bằng chứng đã được giữ |
| `docker rm` | Xóa container metadata/writable layer tùy config | External volumes, images hoặc secrets đã bị xóa |
| `docker network inspect` | Đọc membership/config | Toàn bộ lưu lượng hoặc cloud firewall đã an toàn |
| `docker inspect` | Đọc metadata/Config/NetworkSettings | Secret env không bị tiết lộ nếu in nguyên |

### 17.2. Lệnh Docker **chỉ đọc** để điều tra trong môi trường được cấp quyền

~~~bash
# Chỉ thực hiện trên Docker host/lab có quyền truy cập hợp pháp.
docker ps --no-trunc
docker network ls
docker network inspect ISOLATED_LAB_NETWORK

# Xem các fields được chọn, tránh in toàn bộ Environment chứa secrets:
docker inspect --format '{{.Id}} {{.Name}} {{.State.Status}}' LAB_CONTAINER
docker inspect --format '{{json .NetworkSettings.Networks}}' LAB_CONTAINER
~~~

`docker network inspect` có thể trả IPs, internal names, mappings và topology. Không đăng raw output lên ticket công khai. Quyền truy cập Docker daemon thường rất nhạy cảm, có thể tương đương quyền host cao; không cấp `docker.sock` vào container để phục vụ học viên IR.

### 17.3. Ngắt một network không chặn các network khác

Ví dụ khái niệm:

~~~text
container-a:
  net-a: disconnected by authorized operator
  net-b: still attached
  loopback: still present
  volumes: still present
  host identity/credentials: may still exist
~~~

Khi có Docker Compose, orchestrator có thể tạo lại container/network theo desired state. Cần biết controller/restart policy, identity và networks còn hoạt động. Trong Kubernetes, **không dùng `docker network disconnect` trên Pod container** như một playbook thông thường; kubelet/CRI và CNI là control plane khác.

### 17.4. Lệnh thay đổi trạng thái chỉ dùng sau phê duyệt

~~~bash
# DANGEROUS/STATE-CHANGING REFERENCE, KHÔNG CHẠY trong bài lab.
# docker network disconnect LAB_NET LAB_CONTAINER
# docker pause LAB_CONTAINER
# docker stop LAB_CONTAINER
~~~

Tài liệu chỉ nêu tên thao tác để học cách đánh giá tác động. Incident playbook thực phải có approvals, target ID chính xác, evidence policy và kế hoạch kiểm chứng; không tạo shell script “isolate all Docker containers”.

## 18. Kubernetes controller: Pod bị cách ly có thể bị tái tạo

### 18.1. Controller vòng đời

Deployment→ReplicaSet→Pods; StatefulSet, DaemonSet và Job/CronJob có reconciliation behavior riêng. Xóa Pod vi phạm khi Deployment vẫn desired replicas có thể khiến ReplicaSet tạo Pod thay thế. Nếu nguồn compromise nằm ở image/spec/secret của controller, Pod mới có thể gặp vấn đề y hệt.

### 18.2. Các lựa chọn

| Biện pháp | Ảnh hưởng | Rủi ro |
|---|---|---|
| Network-level quarantine Pods theo selector | Giữ process/evidence, chặn flows tùy enforcement | Các allow rules khác, mutable labels, existing sessions |
| Tạm ngừng source rollout/admission | Ngăn image nguy hiểm tiếp tục được deploy | Workload hiện có vẫn chạy |
| `kubectl rollout pause deployment` | Dừng tiến triển rollout Deployment theo semantics của controller | Không tự dừng Pod/traffic hoặc reconcile mọi thay đổi |
| Scale replicas xuống 0 | Controller giảm Pods | Xóa runtime evidence; gây downtime, có thể không thích hợp |
| Xóa Pod | Pod object/volatile state có thể mất | Controller lập tức tạo thay, data loss |
| Suspend CronJob | Giảm lịch tạo Jobs mới theo semantics | Jobs hiện có/Pods đang chạy không tự bị dừng |
| Tách node pool/quarantine | Bảo vệ nhóm workloads khác khi nghi host | Yêu cầu node/network/identity controls, SLO |

Các lệnh controller state-changing không được sử dụng như lab vô điều kiện. Ví dụ `rollout pause` không phải “network quarantine”; scale-down có thể làm mất bằng chứng.

### 18.3. Phòng trường hợp Pod tái xuất hiện

Khi ngăn một image digest bị lây, có thể dùng registry quarantine/admission deny-list, revoke image approval và kiểm controllers sử dụng digest đó, rồi triển khai known-good. Nếu chỉ xóa một Pod đã dùng digest, desired state có thể tái tạo nó với cùng nguồn.

## 19. Cordon, drain và cô lập node: ba việc khác nhau

### 19.1. Cordon

`kubectl cordon NODE` đánh dấu node không thích hợp cho **lập lịch Pods mới theo scheduler chuẩn**, nhưng không ngừng tiến trình/traffic hoặc isolate node khỏi network/control plane. Nó không phải phương án duy nhất nếu nghi host root compromise.

### 19.2. Drain

`kubectl drain NODE` yêu cầu eviction/deletion các Pods theo options, PodDisruptionBudget và controller ownership; điều này có thể làm workloads **chạy lại ở node khác** hoặc làm mất forensic evidence trên node. Nếu attacker đã xâm nhập image/controller, drain có thể chỉ di chuyển vấn đề. DaemonSets/static Pods và các loại Pods khác có quy tắc riêng; không coi drain là “xóa sạch”.

### 19.3. Node quarantine thực sự

Khi nghi host/CRI/kubelet compromised, incident response phải cân nhắc firewall/segmentation ở network fabric, cloud security groups, node access revocation, egress blocking và threat containment theo platform. Thiết kế phải giữ đường forensic và recovery cần thiết qua kênh được phê duyệt, không cô lập control plane gây mất kiểm soát ngoài ý muốn.

### 19.4. Phạm vi của node compromise

Node có thể có nhiều Pods khác, kubelet credentials, volumes và node-level workloads. Phải xem xét **toàn bộ những principals/tokens/data** node đã tiếp cận, không chỉ Pod phát alert. Chạy Pod mới trên node nghi compromise có thể tăng rủi ro.

### 19.5. Không dùng `cordon`/`drain` làm lab

Các thao tác này có thể ảnh hưởng traffic, replicas, availability và data. Bài học sử dụng scenario/tabletop, không thực thi với node thật. Mọi quyết định node isolation thuộc Platform/SRE/IR được ủy quyền.

## 20. Secret và identity containment

### 20.1. Vì sao network containment chưa đủ?

Khi ServiceAccount token hoặc cloud credentials đã bị sao chép ra ngoài, attacker có thể dùng token từ endpoint khác. Chặn egress Pod ban đầu **không thu hồi** token, các kết nối trước đó hoặc quyền truy cập backend. Identity response phải phối hợp: thu hẹp RBAC, rotate/revoke credentials, invalidate sessions, bảo vệ KMS và audit downstream requests.

### 20.2. Thu hồi không đồng nghĩa xóa file secret

Xóa `Secret` object hay volume mount không chắc làm credential đã sao chép mất hiệu lực. Tùy loại credential: Kubernetes projected ServiceAccount token có expiry/audience/bound object semantics; JWT và legacy long-lived tokens khác nhau, cloud IAM tokens/session tokens có cơ chế riêng. Cần thực hiện **revocation theo issuer/service thực**, không chỉ xóa Pod.

### 20.3. Evidence không chứa bí mật nguyên văn

Không in `kubectl get secret -o yaml`, `docker inspect` toàn bộ env, service-account JWT hoặc raw cloud access key vào incident ticket. Lưu resource name, token fingerprint không phục hồi, issuer/audience/expiry nếu được phép và access event IDs; rotate credentials và bảo vệ forensic package.

### 20.4. Registry và build credentials

Một Pod compromise có thể lộ image pull credentials, CI tokens hay registry credentials nếu thiết kế quyền rộng. Kiểm scope và nhật ký sử dụng; chặn image upload/push ngoài ý muốn và rebuild compromised artifacts qua release pipeline đáng tin.

## 21. Kubernetes RBAC, admission và quyền sửa chính sách quarantine

### 21.1. Ai có thể thay NetworkPolicy?

Quyền `create/update/patch/delete networkpolicies` được quản lý bằng Kubernetes RBAC; việc gắn label Pod/Deployment có thể được thực hiện bởi principal khác. Nếu attacker hoặc tài khoản triển khai bị lộ có quyền:

- Xóa hoặc sửa NetworkPolicy;
- Patch labels của Pods/controllers để tránh selectors;
- Tạo một NetworkPolicy mới **allow all** chọn cùng Pod;
- Chỉnh namespace labels/Service selectors/Deployment;

thì containment bằng policy dễ bị vượt. Bảo vệ quyền chỉnh policies/labels bằng role tách biệt và admission governance. Một số quyền trên controller có thể gián tiếp cho tạo Pod với labels khác, nên phải đánh giá cả đối tượng sở hữu.

### 21.2. Vai trò thông thường

| Vai trò | Quyền cần có | Không nên cấp mặc định |
|---|---|---|
| SOC analyst | Xem flow/audit/POD metadata đã phân quyền | Patch mọi namespace |
| Incident commander | Phê duyệt severity/scope và break-glass | Registry admin/cluster-admin không kiểm |
| Platform IR automation | Áp approved emergency policies, có audit | Sửa tùy ý kube-system/control-plane |
| Application owner | Sửa known-good Deployment và readiness | Bỏ nhãn quarantine, hạ policy |
| Network/SRE | CNI/firewall/gateway enforcement và verify | Tắt network logging để hết alert |
| Forensic investigator | Truy cập snapshot qua quy trình đặc biệt | Toàn quyền exec trên mọi tenant |

### 21.3. Giới hạn của RBAC chuẩn

RBAC Kubernetes thường cấp quyền theo resource/verb, có thể theo resourceNames trong một số hành động, **không tự giới hạn giá trị của một label key được patch**. Nếu cần cấm developer bỏ `security.example.invalid/quarantine=true`, có thể phải dùng admission policy/managed controller kết hợp authorization phù hợp, không chỉ nói “Role chỉ được patch labels an toàn”.

### 21.4. API audit và điều tra đổi policy

Ghi ai thay NetworkPolicy/labels, lúc nào, đối tượng/UID nào, trước/sau thay đổi và request audit ID theo API audit configuration. Một kẻ có quyền sửa policy có thể cố xóa log khác; giữ audit ở nơi collector/retention tách quyền khỏi workload admin.

## 22. Khả năng sẵn sàng và an toàn dữ liệu khi cô lập

### 22.1. Thang đánh đổi

| Biện pháp | Khả năng giảm tấn công | Chi phí availability/evidence |
|---|---|---|
| Chặn một destination C2 ở gateway | Giảm traffic đích đã biết | Kẻ tấn công đổi đích; có thể ảnh hưởng dịch vụ dùng chung IP |
| Quarantine toàn Pod ingress+egress | Giảm nhiều đường tấn công nếu enforce thật | Mất health checks, DNS/db, bằng chứng runtime vẫn cần quản lý |
| Loại Pod khỏi Service | Tránh user-facing requests mới theo routing | Không tự chặn direct Pod IP/egress |
| Revoke ServiceAccount/secret | Giảm API/backend misuse | Có thể ảnh hưởng Pod khác dùng chung identity |
| Scale xuống 0 | Dừng process theo controller | Mất volatile evidence; ngừng dịch vụ |
| Node network isolation | Giảm host-level spread | Ảnh hưởng nhiều workloads, cluster/node heartbeat, forensic |
| Rebuild known-good image | Loại malicious code khi nguyên nhân được sửa | Deploy/rollback risk, cần xác minh provenance |

### 22.2. Stateful workload

Database StatefulSet, Kafka brokers hoặc clustered quorum services có thể chịu ảnh hưởng lớn nếu chặn gossip/replication hoặc giảm replicas không cân nhắc. Trước khi dùng broad deny namespace, inventory failure domains, PV/PVC, quorum, leadership, backups và traffic phục hồi. Một policy làm mất quorum có thể đẩy sự cố an ninh thành data availability incident.

### 22.3. Health probes và quarantine

Kubelet probes có thể đi theo đường host/node hoặc networking implementation; CNI NetworkPolicy có thể có exception. Cấm traffic giữa Pods không đồng nghĩa kubelet readiness/liveness probes chắc chắn bị chặn. Ngược lại, nếu app cần backend để liveness, cô lập có thể gây restart loop và mất bằng chứng. Chọn probe design/containment theo runtime semantics.

### 22.4. SLO cần đo

Ghi số replicas Ready, request success rate, p95 latency, queue backlog, database connection pool, error budget, dropped flows và attacker egress attempts. Mục tiêu là kiểm soát compromise **và** biết rõ thiệt hại phụ của containment; không coi mọi downtime là sai khi ngăn rò rỉ lớn, nhưng phải có decision authority.

## 23. Quan sát thực tế: CNI, eBPF, firewall và ứng dụng

### 23.1. Hai nguồn quan sát không đủ nếu đứng một mình

Một `kubectl get networkpolicy` xác nhận objects, không xác nhận packet enforcement. Một flow log cho thấy traffic denied có thể chỉ đến một destination, không chứng minh không còn đường khác. Nên kết hợp:

- Kubernetes audit về thay policy/Pod/controller;
- NetworkPolicy/CNI policy verdicts và flow logs;
- Egress gateway/firewall/edge WAF logs;
- DNS/internal resolver/proxy logs;
- Service mesh mTLS identities và authorization logs;
- Runtime process/network observations có phân quyền;
- Application/server-side logs và backend security audit.

### 23.2. eBPF không đồng nghĩa luôn thấy hết

eBPF-based telemetry có thể quan sát network/syscall events nhưng khả năng quan sát, event loss, kernel capabilities, encrypted traffic và CNI integration khác nhau theo giải pháp/phiên bản. Không giả định các event không xuất hiện = traffic đã bị chặn; kiểm data-plane counters, sampling/drop rate và logs ở điểm chặn bổ sung.

### 23.3. Đồng bộ thời gian

Một Pod log UTC, firewall log local time và Kubernetes audit có offset khác nhau dễ làm sai thứ tự event. Chuẩn hóa thời gian, nguồn đồng hồ, timezone/monotonic identifiers, Pod UID/request IDs. Không sửa timestamps của evidence sau khi thu mà không lưu bản gốc.

### 23.4. Đừng dùng metrics tổng thay danh sách luồng

Lưu lượng egress total giảm 90% không chứng minh C2 đã dừng; 10% còn lại có thể đủ để exfil. Xác định **blocked destination classes** và **attempted flows** theo incident hypothesis, đo tỷ lệ drop riêng cho từng scope; lưu ý log sampling.

## 24. Xác minh containment: positive, negative và rollback tests

### 24.1. Negative tests

Ví dụ kiểm:

- Pod bị nghi có tạo được kết nối **mới** đến C2/destination forbidden không?
- Kết nối trước quarantine có còn truyền bytes không?
- IPv6/UDP/TCP, alternative DNS, proxy và node paths đã được xem chưa?
- Lưu lượng lateral giữa namespaces/tenant Pods có còn đi không?
- Tài khoản bị lộ còn gọi Kubernetes API/backends từ **ngoài** Pod không?

Không chủ động tạo traffic đến domain C2 thật; trong lab dùng server/test IP đã được ủy quyền hoặc suy luận từ flow logs. Việc thử các đường C2 thực có thể gây rủi ro và vượt phạm vi IR.

### 24.2. Positive tests

Xác minh:

- Workloads không bị ảnh hưởng vẫn truy cập dependencies chính;
- Forensic telemetry có đường thu được phê duyệt;
- Registry/cluster API/critical services giữ hoạt động;
- Khả năng rollout known-good/restore sau containment;
- Không có Service/EndpointSlice bị thay ngoài ý muốn.

### 24.3. Chứng cứ PASS

~~~text
Control intended:
Enforcement plane (CNI/gateway/firewall/identity):
Policy object or rule ID + version:
Selected workload UID(s) / namespace / node:
Observed forbidden flows and new-connection verdict:
Existing established flow treatment:
IPv4 + IPv6 and alternate interface checks:
Positive health/service checks:
Telemetry/data retention and sampling gaps:
Result: VERIFIED / PARTIAL / NOT_VERIFIED:
Approver/time/rollback condition:
~~~

### 24.4. Không kết luận chỉ từ dry-run

`--dry-run=server` kiểm request qua API admission/validation (nếu được hỗ trợ), **không cài dataplane rule vào CNI và không tạo traffic bị chặn**. Dùng dry-run để bắt lỗi manifest, sau đó một **integration test được phê duyệt trên namespace lab** cần xác nhận packet behavior.

## 25. Runbook: Pod có outbound traffic đáng nghi

### 25.1. Kích hoạt

SOC nhận runtime alert từ một Pod và flow logs cho thấy outbound bất thường. Tài sản có thể bao gồm data, ServiceAccount credential và backend/internal network.

### 25.2. Hành động theo thứ tự

1. Ghi incident ID, confidence/severity, owner, Pod UID/node/namespace và flows liên quan.
2. Đối chiếu chủ sở hữu Deployment/Job, image digest, processes/logs và thời điểm alert.
3. Bảo toàn evidence volatile tối thiểu trong cửa sổ chấp nhận được; không giữ luồng exfil mở vô hạn.
4. Quyết định chặn tại egress gateway/CNI-specific deny hoặc chuẩn bị quarantine domain theo policy hợp lệ.
5. Đọc tất cả NetworkPolicies và CNI tier policies đang chọn Pod; không chỉ tạo “deny all” additive.
6. Cấm hoặc giới hạn các đường network khác khi threat model yêu cầu (east-west, DNS, proxy, IPv6).
7. Kiểm tra ServiceAccount/token/backend credential scopes và rotate/revoke khi có chỉ dấu exposure.
8. Xác minh **new** và **established** outbound flows bị ngừng tại điểm chặn, từ logs/allowed lab tests.
9. Giữ controller/image digest trong quarantine/admission phù hợp; không xóa Pod ngay nếu cần forensic.
10. Sau phân tích, redeploy known-good artifact với network/identity policy, theo dõi SLO, postmortem.

### 25.3. Hướng kiểm tra Kubernetes **chỉ đọc**

~~~bash
# Read-only, only after verifying authorized cluster context.
kubectl config current-context
kubectl -n ir-lab get pod SUSPECT_POD -o wide
kubectl -n ir-lab get pod SUSPECT_POD \
  -o jsonpath='{.metadata.uid}{" "}{.spec.nodeName}{" "}{.spec.serviceAccountName}{"\n"}'
kubectl -n ir-lab get networkpolicies
kubectl -n ir-lab get services,endpointslices
kubectl -n ir-lab get events --sort-by=.lastTimestamp
~~~

Không dùng tên namespace và Pod ví dụ để thao tác production. `endpointslices` có thể không có quyền list; ghi thiếu evidence thay vì xin cluster-admin.

## 26. Runbook: lateral movement qua nhiều Pods/namespaces

### 26.1. Chỉ dấu

Có process lạ gọi nhiều services, network scans hoặc truy cập data ngoài tenant boundary từ một hay nhiều Pods; các workloads có thể chia sẻ ServiceAccount hoặc quyền đọc secrets.

### 26.2. Quyết định

- Lập graph nguồn→đích bằng Pod UID/identity và flows, không chỉ IP.
- Xác định namespace/owner controller và multi-tenant dependencies.
- Chặn paths qua CNI/network gateway/identity theo policy có hiệu lực, kiểm cả hai hướng và existing sessions.
- Bảo toàn evidence từ các Pods/node liên quan; tránh drain hàng loạt làm mất hiện trường.
- Rotate credentials chung và kiểm data/ServiceAccount access logs.
- Đánh giá liệu image/sidecar/shared PVC có gây compromise lặp lại hay không.
- Chuyển sang tenant/node-level containment khi chứng cứ vượt một Pod.

### 26.3. Chuyển mức độ

Nếu phát hiện token bị dùng từ namespace khác hoặc node compromise, nâng scope ngay. Một quarantine policy chọn một Pod không chặn process/token ở Pod khác. Tập hợp affected workloads phải được cập nhật liên tục theo sự kiện tạo lại Pod và traces.

## 27. Runbook: nghi node/host container escape

### 27.1. Điều kiện

Chỉ dấu từ host runtime/CRI, kernel audit, unauthorized host filesystem access, privileged container/device exposure, kubelet credential misuse hoặc bất thường trên nhiều Pods cùng node.

### 27.2. Luồng phối hợp

1. Incident commander xác định đây là **node trust breach hypothesis**, không đồng nhất một runtime alert với escape đã xác nhận.
2. Giữ evidence host/CRI/system process logs và các Pod UIDs liên quan theo forensic policy.
3. Giới hạn node từ network/control-plane theo cách Platform đã thiết kế; có đường IR management riêng.
4. Ngăn scheduling mới theo kế hoạch, nhưng nhớ `cordon` không là network isolation.
5. Xem xét cần revoke node kubelet/registry/cloud credentials và tokens đã tiếp cận.
6. Tránh `drain`/reboot/force delete trước khi cân nhắc volatile evidence và khả năng attacker lan sang node khác.
7. Phân tích image/privileged Pods, hostPath, kernel/CRI CVEs, eBPF/LSM/host syscalls.
8. Nếu host compromise được xác nhận, không reintroduce node trước trusted rebuild/rejoin và credential rotation theo policy.
9. Khôi phục workloads qua known-good images, clean node pools và smoke tests.

### 27.3. Không tự “tách khỏi mạng” bằng cách ngắt control plane bừa bãi

Node cần đường riêng để IR truy cập bằng chứng, quản lý evacuation/replacement và bảo vệ data. Chặn toàn bộ kubelet/API/CSI routes có thể gây mất cluster control, quorum hoặc làm evidence không thể thu. Quarantine phải phối hợp với network team và platform owner.

## 28. Runbook: cô lập dịch vụ nhưng giữ continuity

### 28.1. Ứng dụng nhiều replicas

Khi chỉ một replica có bằng chứng compromise, có thể tách routing tới replica đáng nghi và chuyển tải sang replicas sạch, **nếu** thật sự có bằng chứng các replica khác không bị nhiễm và image/source không chung nguyên nhân. Nếu cùng digest image bị cấy mã, toàn Deployment có thể bị ảnh hưởng dù chỉ một Pod phát alert.

### 28.2. Điểm chặn Service/Ingress

Chặn qua API gateway/LB hoặc policy cho Pod selector có thể ảnh hưởng ít hơn scale toàn Deployment. Nhưng Service có thể có nhiều selectors/ports và client gọi trực tiếp Pod IP, nên cần kiểm không có path bypass. Khôi phục traffic theo tier sau khi backend đã có known-good image, identity và dependencies.

### 28.3. Khôi phục theo tiêu chí

~~~text
Clean image digest and provenance:
Affected ingress routes and direct Pod endpoints:
Quarantine control remains effective for compromised workload:
Authorized clean workload ready replicas:
No unapproved egress/lateral flows on clean instance:
Credential rotation/revocation complete:
Customer-facing SLO restored:
Evidence retention and incident audit complete:
Who approves unquarantine:
~~~

### 28.4. Rollback NetworkPolicy có thể mở lại nguy cơ

Khi incident team bỏ NetworkPolicy/labels, các allow policies trước đó có thể lại cho luồng C2 đi. Điều kiện rollback phải liên quan **root cause fixed**, không chỉ app Ready. Có thể cần duy trì egress restrictions lâu dài như defense-in-depth.

## 29. Handoff: ai quyết định bỏ cô lập và khi nào?

### 29.1. Exit criteria

Chỉ khôi phục traffic khi:

1. Có kết luận root cause hoặc risk acceptance được phê duyệt rõ.
2. Image/source và runtime configs đã vá, có provenance và digest verified.
3. Tokens/secrets/tài khoản lộ hoặc có khả năng lộ đã revoke/rotate theo issuer.
4. Network flows bị cấm không còn, ingress/egress allowlists được test đúng plugin.
5. Pod/Service/controller/network policies phù hợp intended steady state, không có unauthorized drift.
6. Operational tests và SLO/availability đạt ngưỡng theo từng đợt rollout.
7. Forensic logs và incident evidence được bảo quản; open findings có owners/deadlines.

### 29.2. Không khôi phục chỉ vì alert ngừng

Không có alert có thể do attacker ngừng traffic, sensor bị mất, logs bị drop hoặc Pods bị xóa. Cần evidence dương tính về image, identity, policy/flow paths và service health. Đừng đặt automation tự gỡ quarantine sau 30 phút không có alert.

### 29.3. Rollback control có kiểm soát

Nếu containment gây outage lớn, incident commander có thể quyết định thay đổi scope/chính sách để giữ thiết yếu. Mỗi rollback cần reason, blast radius, approver, thời hạn và compensating controls; tránh bỏ hết network controls khi chỉ một service cần một endpoint.

## 30. Quy tắc lab: chỉ mô phỏng hoặc đọc metadata được cấp quyền

### 30.1. Phạm vi

Labs A–H sử dụng **Python standard library, dữ liệu tổng hợp trong bộ nhớ**, không cần cluster, Docker daemon hay kết nối Internet. Lab I đọc Kubernetes metadata **read-only** trong namespace test được cấp phép. Lab J xem Docker metadata **read-only** trên Docker host lab thuộc quyền quản trị. Lab K dùng server-side dry-run có điều kiện; Lab L là tabletop.

Mọi kết quả cần `PASS`, `FAIL` hoặc `NOT_EXECUTED` với phạm vi và giới hạn. Fixture mô phỏng không chứng minh CNI hay firewall thực thi trên production.

### 30.2. Không được làm trong bài

- Không apply NetworkPolicy quarantine vào namespaces production hoặc `kube-system`.
- Không `kubectl delete pods --all`, `kubectl drain`, `cordon`, `scale deployment --replicas=0` để thực hành.
- Không bật `--privileged`, chạy `nsenter` hoặc mount Docker/CRI socket để lấy quyền host.
- Không disconnect Docker network của container người khác hoặc chạy `docker stop/kill/pause` trên production.
- Không thử exfil/C2 tới domain thật, scan những IP không thuộc quyền và không tạo traffic flood.
- Không in Kubernetes Secrets, raw ServiceAccount JWT, private keys hoặc khách hàng vào logs/báo cáo.
- Không đổi NetworkPolicy/CNI configs để khiến attack path tồn tại chỉ để “kiểm thử”.
- Không vô hiệu audit/CNI telemetry hoặc tắt admission để cô lập nhanh.

### 30.3. Phân loại phép kiểm

| Lab type | Có thể xác minh | Không xác minh |
|---|---|---|
| Python fixture | Logic mô phỏng đúng assertions | Packet enforcement thực của CNI |
| NetworkPolicy YAML review | Fields/selectors theo bản mẫu | Policy đã chặn flows |
| `kubectl get` | Live metadata trong phạm vi quyền | Existing connections đã cắt |
| `docker inspect` read-only | Network memberships/process status metadata | Mọi giao diện/flow/attacker đã ngừng |
| `--dry-run=server` | Admission/validation chấp nhận API object | Dataplane rules được cài và hoạt động |
| Network flow integration test có duyệt | Kết nối test được allow/deny tại thời điểm đó | Không còn bypass paths chưa kiểm |

## 31. Lab A — Lập ma trận severity, confidence và hành động

### 31.1. Mục tiêu

Phân biệt severity của tác động với confidence của tín hiệu, chọn phạm vi containment tối thiểu nhưng đủ giảm hại. Mô hình **không thay** quyết định của incident commander.

### 31.2. Python fixture

~~~python
# Python 3 standard library; đây chỉ là model đào tạo.
incidents = [
    {"id": "A", "signal": "unconfirmed-scan",
     "impact": "low", "confidence": "low", "active": False},
    {"id": "B", "signal": "suspicious-egress",
     "impact": "medium", "confidence": "high", "active": True},
    {"id": "C", "signal": "tenant-cross-access",
     "impact": "high", "confidence": "high", "active": True},
    {"id": "D", "signal": "host-root-compromise",
     "impact": "critical", "confidence": "high", "active": True},
]

def recommend(case):
    if case["impact"] == "critical" and case["active"]:
        return "EMERGENCY_NODE_IDENTITY_NETWORK_CONTAINMENT"
    if case["impact"] == "high" and case["active"]:
        return "INCIDENT_COMMANDER_TENANT_NETWORK_CONTAINMENT"
    if case["confidence"] == "high" and case["active"]:
        return "TARGETED_POD_EGRESS_CONTAINMENT"
    return "COLLECT_MORE_EVIDENCE_AND_MONITOR"

expected = {
    "A": "COLLECT_MORE_EVIDENCE_AND_MONITOR",
    "B": "TARGETED_POD_EGRESS_CONTAINMENT",
    "C": "INCIDENT_COMMANDER_TENANT_NETWORK_CONTAINMENT",
    "D": "EMERGENCY_NODE_IDENTITY_NETWORK_CONTAINMENT",
}
observed = {case["id"]: recommend(case) for case in incidents}
assert observed == expected
print("LAB_A_PASS_SEVERITY_MODEL", observed)
~~~

### 31.3. Điểm cần viết trong báo cáo

- Impact cao không tự cho phép vượt RBAC hoặc xóa evidence.
- Confidence thấp không luôn nghĩa phải chờ nếu nguy cơ exfil cấp bách.
- Kết quả Python là **giả định học thuật**, không có SLA/severity policy của tổ chức.
- Quyết định thật cần affected service/tenant, legal/compliance, data exposure và người phê duyệt.

### 31.4. Câu hỏi

Tại sao “Pod phát 10.000 DNS requests” chưa chắc là SEV-1? Tại sao “một token bị dùng từ bên ngoài Pod” có thể cần identity containment dù traffic C2 của Pod đã dừng?

## 32. Lab B — Mô phỏng tính cộng dồn của NetworkPolicy

### 32.1. Mục tiêu

Xác minh rằng policy không khai báo allow **không ghi đè** allow rule của một policy khác. Đây là mô hình tập hợp để học semantics, không phải parser NetworkPolicy thật.

### 32.2. Python fixture

~~~python
# Giả sử tất cả policies dưới đây cùng chọn Pod "suspect".
egress_rules = [
    {"name": "existing-allow-https", "allowed": {"dest-corp:443"}},
    {"name": "incident-quarantine-no-allow", "allowed": set()},
]

def union_allowed(policies):
    allowed = set()
    for policy in policies:
        allowed.update(policy["allowed"])
    return allowed

observed = union_allowed(egress_rules)
assert observed == {"dest-corp:443"}
assert "dest-corp:443" in observed

# Một policy deny-only không làm giảm kết quả phép hợp.
egress_rules.append({"name": "another-empty-rule", "allowed": set()})
assert union_allowed(egress_rules) == {"dest-corp:443"}

# Chỉ sau khi loại bỏ/thu hẹp ALLOW ở tất cả policies:
restricted_rules = [{"name": "quarantine", "allowed": set()}]
assert union_allowed(restricted_rules) == set()
print("LAB_B_PASS_ADDITIVE_ALLOW_SEMANTICS")
~~~

### 32.3. Giới hạn

Mô hình không xét `policyTypes`, namespace/pod selectors, protocols, CIDRs, NAT, named ports, existing sessions hay CNI-specific deny tiers. Trong Kubernetes thật, policy union chỉ áp lên những policies chọn đúng Pod/hướng và CNI phải hỗ trợ. Lab không có giao diện mạng.

### 32.4. Câu hỏi

Khi Pod bị chọn bởi policy A cho egress đến database và policy B có `egress: []`, database traffic có chắc bị deny không? **Không**, nếu A vẫn cho phép và dataplane thực thi semantics chuẩn.

## 33. Lab C — Kiểm selectors trên Pods và nhận diện bypass do đổi label

### 33.1. Mục tiêu

Nhận biết NetworkPolicy `podSelector` được gắn theo **Pod labels trong namespace của policy**, và việc đổi label có thể làm quarantine không còn áp lên Pod. Không tạo resource thật.

### 33.2. Python fixture

~~~python
pods = [
    {"name": "api-1", "namespace": "ir-lab",
     "labels": {"security.example.invalid/quarantine": "true", "app": "api"}},
    {"name": "api-2", "namespace": "ir-lab",
     "labels": {"app": "api"}},
    {"name": "api-3", "namespace": "unrelated",
     "labels": {"security.example.invalid/quarantine": "true"}},
]
policy = {
    "namespace": "ir-lab",
    "selector": {"security.example.invalid/quarantine": "true"},
}

def selected(p, rule):
    if p["namespace"] != rule["namespace"]:
        return False
    return all(p["labels"].get(k) == v
               for k, v in rule["selector"].items())

assert [p["name"] for p in pods if selected(p, policy)] == ["api-1"]

# Mô phỏng attacker/owner đổi label nếu có quyền patch Pod:
changed = {**pods[0], "labels": {"app": "api"}}
assert selected(changed, policy) is False

# Cùng label nhưng khác namespace không được policy chọn.
assert selected(pods[2], policy) is False
print("LAB_C_PASS_LABEL_SELECTOR_SCOPE")
~~~

### 33.3. Hạn chế

Kubernetes selectors hỗ trợ `matchExpressions`, namespaces có rules khác và admission/controllers có thể bổ sung labels; script chỉ mô phỏng `matchLabels` đơn giản. Lab minh họa governance: app owner có quyền patch labels thì chính sách quarantine dựa vào label phải được bảo vệ thêm.

## 34. Lab D — Vẽ đồ thị lưu lượng và tìm các đường lateral còn mở

### 34.1. Mục tiêu

Một attacker có thể đi từ affected Pod tới database qua một proxy/sidecar khác dù đường trực tiếp đã bị chặn. Lab mô phỏng network reachability bằng directed graph, không phát sinh kết nối hoặc network scan.

### 34.2. Python fixture

~~~python
from collections import deque

# Chỉ là những luồng được giả định trong lab, không đại diện CNI thực.
allowed_flows = {
    "suspect": {"proxy-a", "db-internal"},
    "proxy-a": {"db-internal", "metrics"},
    "db-internal": set(),
    "metrics": set(),
    "clean-api": {"db-internal"},
}

def reachable(graph, start):
    visited = {start}
    queue = deque([start])
    while queue:
        node = queue.popleft()
        for peer in graph.get(node, set()):
            if peer not in visited:
                visited.add(peer)
                queue.append(peer)
    return visited - {start}

assert "db-internal" in reachable(allowed_flows, "suspect")

# Chặn direct path nhưng proxy path vẫn còn:
indirect = {key: set(value) for key, value in allowed_flows.items()}
indirect["suspect"].discard("db-internal")
assert "db-internal" in reachable(indirect, "suspect")

# Cô lập ngõ ra của suspect trong mô hình:
quarantined = {key: set(value) for key, value in allowed_flows.items()}
quarantined["suspect"] = set()
assert reachable(quarantined, "suspect") == set()
assert "db-internal" in reachable(quarantined, "clean-api")
print("LAB_D_PASS_DIRECTED_FLOW_MODEL")
~~~

### 34.3. Nhận xét

Reachability graph không mô phỏng TCP state, reverse flows, mTLS, NAT, proxy auth, RBAC, shared tokens hoặc NetworkPolicy semantics. Nó chỉ buộc học viên hỏi **còn đường trung gian nào không?** Không dùng graph thiếu dữ liệu để chứng minh “không thể lateral movement”.

### 34.4. Bài tập

Giả sử `suspect` mất outbound network nhưng vẫn có quyền ghi queue/job store dùng chung, liệu attacker có thể tác động workload khác không? Có thể, qua dữ liệu/identity ngoài đường network hiện tại; cần bổ sung authorization/queue controls.

## 35. Lab E — So sánh lưu lượng trước/sau và phát hiện false PASS

### 35.1. Mục tiêu

Nhiều quy trình chỉ kiểm “không còn kết nối mới” mà quên established sessions vẫn đang gửi dữ liệu. Lab phân loại **new** và **pre-existing** flows giả, không mở socket thật.

### 35.2. Python fixture

~~~python
before = [
    {"id": "tcp-1", "dest": "unapproved-outbound",
     "establishedBeforePolicy": True, "bytesAfterPolicy": 2048},
    {"id": "tcp-2", "dest": "internal-db",
     "establishedBeforePolicy": True, "bytesAfterPolicy": 0},
]
after = [
    {"id": "tcp-3", "dest": "unapproved-outbound",
     "newAfterPolicy": True, "verdict": "DENIED"},
    {"id": "tcp-4", "dest": "clean-telemetry",
     "newAfterPolicy": True, "verdict": "ALLOWED"},
]

def containment_findings(existing, new):
    problems = []
    for flow in existing:
        if flow["dest"] == "unapproved-outbound":
            if flow["bytesAfterPolicy"] > 0:
                problems.append("EXISTING_SESSION_STILL_TRANSFERRING")
    for flow in new:
        if flow["dest"] == "unapproved-outbound":
            if flow["verdict"] != "DENIED":
                problems.append("NEW_UNAPPROVED_FLOW_ALLOWED")
    return problems

problems = containment_findings(before, after)
assert problems == ["EXISTING_SESSION_STILL_TRANSFERRING"]

fixed = [dict(flow, bytesAfterPolicy=0) if flow["id"] == "tcp-1"
         else flow for flow in before]
assert containment_findings(fixed, after) == []
print("LAB_E_PASS_CONNECTION_STATE_AWARENESS")
~~~

### 35.3. Giới hạn

`bytesAfterPolicy=0` không tự chứng minh connection đã bị reset; nó có thể idle. Flow logs có sampling/retention gaps, và packet drops có thể nằm ở layer khác. Trong production cần kiểm CNI/conntrack/network path và policy-driven tests trong phạm vi được duyệt.

### 35.4. Câu hỏi

Vì sao chỉ thấy các TCP SYN mới bị deny chưa đủ? Có thể còn established TCP session, UDP flow, IPv6 path hoặc HTTP/2 tunnel đang truyền. Incident verification phải xem time window và toàn bộ paths phù hợp.

## 36. Lab F — Mô phỏng ReplicaSet tạo lại Pod bị xóa

### 36.1. Mục tiêu

Đọc logic “desired state” mà Kubernetes controllers dùng và hiểu vì sao một Pod delete không tự ngăn backdoor tái xuất hiện. Lab không kết nối Kubernetes.

### 36.2. Python fixture

~~~python
deployment = {
    "name": "payments-api",
    "desiredReplicas": 3,
    "imageDigest": "sha256:UNVERIFIED_TRAINING_DIGEST",
    "runningPodCount": 3,
}

def reconcile_simulated(state):
    missing = max(0, state["desiredReplicas"] - state["runningPodCount"])
    return {
        "wouldCreatePods": missing,
        "imageDigest": state["imageDigest"],
    }

assert reconcile_simulated(deployment)["wouldCreatePods"] == 0
deleted_one = dict(deployment, runningPodCount=2)
replacement = reconcile_simulated(deleted_one)
assert replacement["wouldCreatePods"] == 1
assert replacement["imageDigest"] == "sha256:UNVERIFIED_TRAINING_DIGEST"

fixed_release = dict(
    deleted_one,
    imageDigest="sha256:APPROVED_KNOWN_GOOD_FIXTURE",
)
assert reconcile_simulated(fixed_release)["wouldCreatePods"] == 1
print("LAB_F_PASS_CONTROLLER_RECREATION_MODEL")
~~~

### 36.3. Giới hạn

Kubernetes thực có readiness, surge/unavailable limits, controllers khác, admission, quotas, scheduling, PodDisruptionBudget và nhiều failure modes. Python chỉ mô phỏng ý nghĩa **một Pod bị xóa khi desired replicas không đổi**. Nó không chứng minh Pod mới có thể chạy hoặc digest đã được phê duyệt.

### 36.4. Bài tập

Nếu image digest là malicious trong Deployment template, xóa một Pod giải quyết gì? Cần xác minh/thu hồi nguồn release, điều tra controller, giữ evidence, chặn đường traffic và redeploy known-good digest qua approval.

## 37. Lab G — Docker container có nhiều mạng: disconnect một mạng chưa đủ

### 37.1. Mục tiêu

Hiểu rằng Docker `network disconnect` chỉ thay membership của một mạng và container có thể còn giao tiếp trên mạng khác. Lab là Python dict, **không truy cập Docker daemon**.

### 37.2. Python fixture

~~~python
containers = {
    "suspect": {"networks": {"frontend", "backend"},
                "mountedSecrets": {"database-token"}},
    "clean": {"networks": {"frontend"}},
}

def simulated_disconnect(state, container, network):
    updated = {
        name: {
            "networks": set(details["networks"]),
            "mountedSecrets": set(details["mountedSecrets"]),
        }
        for name, details in state.items()
    }
    updated[container]["networks"].discard(network)
    return updated

after = simulated_disconnect(containers, "suspect", "frontend")
assert after["suspect"]["networks"] == {"backend"}
assert after["clean"]["networks"] == {"frontend"}
assert "database-token" in after["suspect"]["mountedSecrets"]
print("LAB_G_PASS_MULTI_NETWORK_FIXTURE")
~~~

### 37.3. Hệ quả

Ngắt một Docker network có thể không loại bỏ loopback, network attachments khác, volume/data access hoặc credentials đã lộ. Một container bị Docker Compose/orchestrator recreate có thể lại được gắn vào mạng theo desired state. Mô hình không xét kernel networking/iptables/bridge modes thực tế.

### 37.4. Câu hỏi

Tại sao `docker pause` không tương đương network quarantine? Vì nó ngừng các processes theo cơ chế freeze nhưng không tạo chính sách traffic có thể kiểm toán cho mọi đường và cũng không thu hồi secrets. Tùy network stack, established sockets có thể bị ảnh hưởng khác nhau; không hứa chúng tự bị đóng.

## 38. Lab H — Ghi bằng chứng và kiểm hash trong chain of custody giả

### 38.1. Mục tiêu

Luyện tạo digest cho một evidence blob **giả** và phát hiện bytes thay đổi giữa hai bước lưu. Không đọc logs thật, memory dump hoặc customer data.

### 38.2. Python fixture

~~~python
from hashlib import sha256

original_evidence = (
    b"incident=TRAINING-42\n"
    b"pod_uid=fake-uid\n"
    b"outbound=example.invalid:443\n"
)
expected = sha256(original_evidence).hexdigest()

custody_record = {
    "case": "TRAINING-42",
    "source": "synthetic-flow-log",
    "collector": "training-analyst",
    "sha256": expected,
    "storage": "access-controlled-training-fixture",
}

def verify_evidence(data, record):
    return sha256(data).hexdigest() == record["sha256"]

assert verify_evidence(original_evidence, custody_record)
tampered = original_evidence.replace(b"fake-uid", b"otheruid")
assert not verify_evidence(tampered, custody_record)
print("LAB_H_PASS_HASH_INTEGRITY_FIXTURE")
~~~

### 38.3. Giới hạn

Hash khớp chỉ xác nhận bytes sau thu không đổi so với một digest đã tin; nó không chứng minh log gốc chính xác hoặc collector không bị compromise. Cần signed custody/immutable storage/independent sources; không đưa raw tokens hay traffic payload chứa dữ liệu khách hàng vào báo cáo học viên.

### 38.4. Bài tập

Thêm timestamp từ một đồng hồ không đồng bộ và so thứ tự các events có thể sai ra sao? Việc giả mạo timestamp nhưng giữ hash được tính lại có chứng minh dữ liệu đáng tin không? **Không** nếu người sửa có quyền thay record và digest.

## 39. Lab I — Đọc trạng thái Kubernetes mà không sửa cluster

### 39.1. Điều kiện

Chỉ thực hiện với kubeconfig **được cấp quyền cho cụm test**, namespace `ir-lab` được xác nhận. Nếu không có cluster, đánh dấu `NOT_EXECUTED`. Các lệnh chỉ đọc metadata, **không cần cluster-admin** và không mở content của Secret object.

### 39.2. Context và Pod identity

~~~bash
kubectl config current-context
kubectl version --client

# Replace SUSPECT_POD with an owned LAB Pod name; read-only:
kubectl -n ir-lab get pod SUSPECT_POD -o wide
kubectl -n ir-lab get pod SUSPECT_POD \
  -o jsonpath='{.metadata.uid}{" image="}{.spec.containers[0].image}{" node="}{.spec.nodeName}{"\n"}'
kubectl -n ir-lab get pod SUSPECT_POD \
  -o jsonpath='{.metadata.ownerReferences}{"\n"}'
~~~

`Pod UID` và image reference từ Spec là evidence của API object; imageID/digest từ runtime có format phụ thuộc CRI và không chứng minh image signer/cert đã được verify. Nếu RBAC không cho đọc Pods, dừng và ghi `NOT_EXECUTED`.

### 39.3. NetworkPolicy và Service/EndpointSlice metadata

~~~bash
kubectl -n ir-lab get networkpolicies
kubectl -n ir-lab get services
kubectl -n ir-lab get endpointslices
kubectl -n ir-lab get deployments,replicasets,jobs,cronjobs
~~~

Danh sách NetworkPolicy là **tập chính sách khai báo**, chưa chứng minh policy selects Pod, rule union hoặc CNI dataplane. Phải đọc từng policy có quyền và kiểm labels/peers theo semantics, đồng thời kiểm policy mở rộng của CNI nếu platform dùng.

### 39.4. Audit/events

~~~bash
kubectl -n ir-lab get events --sort-by=.lastTimestamp
kubectl -n ir-lab get pod SUSPECT_POD \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{" "}{.imageID}{"\n"}{end}'
~~~

Kubernetes `Event` objects không tương đương API audit events hay CNI flow logs. Không suy không có Event nghĩa không có compromise. Không đính kèm output chứa identities/hostnames nội bộ vào tài liệu công khai.

### 39.5. Mẫu kết luận

~~~text
Context/namespace: AUTHORIZED_TEST
Pod UID and owner references: OBSERVED / NOT_EXECUTED
Declared image and runtime imageID: OBSERVED / NOT_EXECUTED
NetworkPolicy list: OBSERVED / NOT_EXECUTED
CNI/explicit deny tier inventory: UNKNOWN / PLATFORM_PROVIDED
Actual flow containment: NOT_VERIFIED (read-only API inspection)
Impact to critical Services: NOT_TESTED
~~~

Lệnh chỉ đọc **không xác minh traffic bị chặn**. Nếu cần test dataplane, phải có sandbox integration test được phê duyệt và telemetry.

## 40. Lab J — Docker metadata read-only và phạm vi cô lập container

### 40.1. Điều kiện

Chỉ thực hiện trên **Docker host/lab được cấp quyền**. Truy cập Docker daemon có thể tương đương host root, vì vậy không nhờ người không được phép thêm mình vào nhóm docker. Nếu không có môi trường, ghi `NOT_EXECUTED`.

### 40.2. Inspect có kiểm soát

~~~bash
# KHÔNG thay đổi container/network; chỉ dùng Docker LAB daemon được duyệt.
docker version --format '{{.Client.Version}}'
docker ps --format '{{.ID}} {{.Names}} {{.Status}}'
docker network ls --format '{{.ID}} {{.Name}} {{.Driver}}'

# Replace LAB_CONTAINER with a permitted container reference.
docker inspect --format '{{.Id}} {{.State.Status}}' LAB_CONTAINER
docker inspect --format '{{json .NetworkSettings.Networks}}' LAB_CONTAINER

# Replace LAB_NET with a permitted network name.
docker network inspect LAB_NET --format '{{.Name}} {{.Driver}}'
~~~

Đầu ra có thể chứa IP addresses, hostnames, resource IDs và topology nhạy cảm. Chỉ trích xuất fields cần, không in toàn bộ `Config.Env`, container mounts chứa secret paths hoặc tokens.

### 40.3. Phân tích

- Container có bao nhiêu network attachments? Nếu 2, ngắt 1 còn gì?
- Docker bridge/overlay/host network mode có thể tạo paths khác nhau thế nào?
- Có restart policy/orchestrator nào tự tạo lại container/networks không?
- App có credentials hợp lệ tới backend qua một mạng khác không?
- Đã biết đường traffic ở host/cloud firewall và remote clients chưa?

Không dùng Docker metadata để kết luận CNI policy Kubernetes đã được áp. Khi Pod chạy qua containerd/CRI-O, Docker daemon có thể hoàn toàn không quản lý sandbox đó.

### 40.4. Khi cần state change

Docker `network disconnect`/`pause`/`stop` là hành động thay đổi trạng thái; không thực thi trong lab này. Incident commander/host owner phải quyết định target container ID, ảnh hưởng evidence và network memberships, SLO và khả năng restore.

## 41. Lab K — Server-side dry-run NetworkPolicy trên namespace test

### 41.1. Mục tiêu và giới hạn

Đọc và kiểm API server validation của một NetworkPolicy **không tạo object**. Chỉ chạy trên cluster test/namespace `ir-lab` được phê duyệt và principal có quyền tương ứng; không chạy production hoặc hệ thống chưa được kiểm admission webhook side effects.

### 41.2. Dry-run policy

~~~bash
# Only on an authorized Kubernetes test cluster:
kubectl config current-context

kubectl -n ir-lab create --dry-run=server -f - <<'YAML'
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: ir-lab-quarantine-dryrun
spec:
  podSelector:
    matchLabels:
      security.example.invalid/quarantine: "true"
  policyTypes: [Ingress, Egress]
  ingress: []
  egress: []
YAML
~~~

Nếu API response báo dry-run thành công, **chỉ chứng minh** yêu cầu được server admission/validation chấp nhận trong môi trường đó. Object không được lưu (khi dry-run hỗ trợ đúng), CNI không lập trình policy và **không có Pod nào thực sự bị cô lập**.

### 41.3. Phân biệt ba loại kiểm

| Loại | Có thể kết luận | Không thể kết luận |
|---|---|---|
| Local YAML review | Schema/selector thiết kế hợp lý | API server đã nhận |
| `kubectl --dry-run=server` | Request qua server validation/admission | Rule có mặt trong dataplane |
| Integration test có CNI/network telemetry | Một tập flows bị allow/deny trong lúc kiểm | Không còn mọi bypass path/attacker credentials |

### 41.4. Nếu có validating/mutating webhooks

Server-side dry-run có thể gọi admission webhooks theo config; webhook cần `sideEffects` tương thích dry-run. Không dùng một production cluster có webhook không được review để giả định dry-run hoàn toàn không side-effect. `kubectl --dry-run=client` chỉ tạo/kiểm nội dung ở client, không thay server admission.

### 41.5. Hậu kiểm

Lab không tạo object mới nên không cần `kubectl delete networkpolicy`. Nếu API trả `Forbidden` do RBAC, ghi `NOT_EXECUTED` hoặc `FAIL` đúng phạm vi; không xin cluster-admin hay hạ admission để chạy lab.

## 42. Lab L — Tabletop: exfil đang diễn ra, một “deny all” chưa chặn

### 42.1. Kịch bản giả

~~~text
INCIDENT-IR-TRAINING-042
08:00 SOC nhận alert egress bất thường từ payments-api Pod UID U-1.
08:03 Flow logs cho thấy TCP/443 đến destination chưa được duyệt.
08:05 SRE gắn quarantine=true lên Pod và tạo NetworkPolicy ingress:[],egress:[].
08:07 kubectl apply trả success; team báo containment complete.
08:09 Flow log vẫn ghi bytes gửi ra destination.
08:10 Điều tra thấy existing NetworkPolicy allow-all-egress chọn app=payments.
08:12 Một connection TCP đã thiết lập trước policy cũng chưa bị cắt.
08:13 Application owner đề nghị kubectl delete pod để dập sự cố.
08:15 SOC thấy image digest đó đang được Deployment/ReplicaSet dùng ở 4 Pods.
08:17 Incident commander cần quyết định bước tiếp theo.
~~~

Đây là tình huống giả; **không** yêu cầu tạo Pod compromised hay mở connection tới destination thật.

### 42.2. Vai trò

| Vai | Trách nhiệm |
|---|---|
| Incident commander | Định nghĩa severity, scope, authority và risk tradeoff |
| SOC/forensics | Evidence/time correlation/flows, process indicators |
| Network/CNI owner | Effective policy selectors, CNI dataplane, gateway/deny tier |
| Kubernetes Platform | Pod UID/owner, RBAC, controllers, node/CRI state |
| Application owner | Image source/known-good digest, critical dependencies/SLO |
| Security governance | Approval, credential revocation, policy drift, rollback conditions |

### 42.3. Phân tích đúng

1. **`kubectl apply succeeded` không phải evidence containment.** Nó chỉ nói API đã chấp nhận object; CNI còn phải enforce.
2. Policy `egress: []` không override allow-all-egress đã chọn cùng Pod; kiểm đúng union semantics.
3. Existing connection có thể chưa bị reset theo CNI/conntrack; cần một điểm chặn/enforcement thực và kiểm flows cũ/mới.
4. Pod bị xóa có thể được ReplicaSet tái tạo bằng digest độc hại; volatile evidence mất.
5. Chặn egress một Pod không bảo đảm 3 Pods còn lại hoặc token đã lộ được kiểm soát.
6. Nếu nguy cơ exfil tức thời, incident commander có thể ưu tiên gateway/CNI-specific deny hoặc node segmentation theo authorization, giữ tối đa bằng chứng khả thi.
7. Sau đó phải thu hồi credentials, quarantine image release/source, điều tra controller, redeploy known-good và xác minh recovery.

### 42.4. Bài nộp

~~~text
Incident/severity and confidence:
Affected workload UIDs/controllers/nodes:
Active exfil destination(s) / data classification:
NetworkPolicy rules and union explanation:
Existing TCP sessions handling:
Chosen enforcement layer and owner:
Kubernetes/RBAC changes authorized:
Evidence preserved and gaps:
Identity/secret revocation action:
Forbidden + allowed flow verification:
Critical service SLO impact:
Rollback/unquarantine conditions and approver:
Next containment expansion trigger:
~~~

### 42.5. Câu hỏi

Điều gì chứng minh thành công hơn: NetworkPolicy object tồn tại, hay flow verdicts từ CNI/gateway cho kết nối mới/cũ sau thời điểm thay đổi? Vì sao một service-level route change không đủ chặn egress? Vì sao xóa Pod trước khi điều tra controller có thể làm sự cố tái diễn?

## 43. Checklist cô lập workload và lưu lượng theo mức độ sự cố

### A. Triage và decision ownership

- [ ] Có incident ID, mức severity, confidence, affected services/data và người chỉ huy.
- [ ] Phân biệt active exfil/lateral movement với false positive hoặc benign anomaly.
- [ ] Đã xác định cluster context, namespace, Pod UID/container ID, image digest, controller owner, node.
- [ ] Có timestamp nguồn log, timezone và correlation keys đáng tin.
- [ ] Đã phân loại cần cô lập Pod, namespace, node, identity hay egress destination.
- [ ] Có risk approval cho thay đổi SLO/traffic ngoài runbook bình thường.
- [ ] Quyền RBAC/IAM/Network controller để containment được cấp đúng phạm vi và audit.
- [ ] Không dùng cluster-admin/privileged daemon để làm bài lab hoặc xử lý tiện tay.

### B. Bảo toàn evidence

- [ ] Đã giữ Pod UID, owner, spec/image digest, network policies và service selectors trước thay đổi.
- [ ] Có logs từ API audit, CNI/flow, runtime, ứng dụng/backend và thời gian tương ứng.
- [ ] Đánh giá những evidence volatile sẽ mất khi scale/delete/reboot/drain.
- [ ] Nếu thu memory/host state, do người được quyền theo forensic procedure.
- [ ] Evidence sau thu có digest, collector identity, thời gian, quyền lưu và chain of custody.
- [ ] Không đưa raw JWT, secrets, khách hàng hoặc credentials vào tickets.
- [ ] Nếu phải chặn ngay, ghi rõ lý do không thể giữ đủ volatile evidence.

### C. Kubernetes NetworkPolicy

- [ ] CNI/network plugin thật sự hỗ trợ và enforce Kubernetes NetworkPolicy.
- [ ] Đã xem **mọi** policies chọn affected Pod/hướng, kể cả CNI-specific tiers.
- [ ] Đã hiểu `ingress: []` / `egress: []` không override existing allow rules.
- [ ] Kiểm `policyTypes` đúng Ingress/Egress độc lập.
- [ ] Kiểm `podSelector` đúng Pod labels trong **namespace policy**.
- [ ] Labels/NetworkPolicies không bị application principal tùy ý thay để bypass.
- [ ] Kiểm peer `namespaceSelector`, `podSelector`, `ipBlock` và ports/protocols.
- [ ] Không nhầm hai list elements độc lập với AND selectors trong cùng peer object.
- [ ] Đã kiểm dual-stack IPv4/IPv6, DNS, alternate resolver, proxies và NAT paths.
- [ ] Đã xem hostNetwork/node/CRI/kubelet exceptions và các network attachments khác.
- [ ] Có kiểm kết nối mới **và existing sessions** với telemetry đáng tin.
- [ ] Có positive tests bảo đảm critical services không bị cắt ngoài scope.

### D. Other network/identity enforcement

- [ ] Ingress LB/WAF/Gateway/Service selectors có ảnh hưởng đúng entrypoints.
- [ ] Lateral traffic Pod-to-Pod/cross-namespace được kiểm độc lập với public ingress.
- [ ] Gateway/firewall CNI-specific deny dùng đúng policy/schema/vendor version.
- [ ] Egress không tự được mở qua DNS/proxy/metadata endpoints.
- [ ] Service mesh/mTLS identity controls không có bypass không được phê duyệt.
- [ ] ServiceAccount/cloud/registry/backend tokens có xử lý revoke/rotation riêng.
- [ ] Network isolation không được dùng để tuyên bố token đã sao chép trở nên vô hiệu.
- [ ] CI/registry/image admission bảo vệ chống Pod bị tái tạo từ known-malicious digest.

### E. Controller, Docker và node

- [ ] Biết Deployment/ReplicaSet/Job/StatefulSet/DaemonSet nào có thể recreate workload.
- [ ] Không xóa Pod/scale=0 nếu chưa đánh giá evidence và availability.
- [ ] `kubectl rollout pause` không bị hiểu là chặn mọi Pod/traffic.
- [ ] `kubectl cordon` không bị hiểu là network quarantine.
- [ ] `kubectl drain` không được dùng bừa vì có thể di chuyển compromise/mất forensic.
- [ ] Docker có bao nhiêu networks/mounts/credentials/restart policies; một disconnect không phải tất cả.
- [ ] Docker pause/stop/kill/delete là trạng thái khác nhau, có rủi ro forensic riêng.
- [ ] Khi nghi node compromise, xem toàn bộ Pods, node credentials và network fabric.
- [ ] Không dùng Docker daemon/socket để quản lý trực tiếp Kubernetes Pod trừ khi platform có quy trình riêng được duyệt.

### F. Availability và dữ liệu

- [ ] Có inventory Service/EndpointSlice/Ingress và clients truy cập Pod IP trực tiếp.
- [ ] Kiểm database/quorum/replication/PVC/message queue trước cô lập diện rộng.
- [ ] Có số Ready/desired replicas và dependency SLO trước/sau.
- [ ] Có phương án giữ safe traffic của clean replicas/tenants khác.
- [ ] Không dùng readiness/liveness probes như bằng chứng duy nhất rằng ingress bị chặn.
- [ ] Có change window/emergency threshold và trạng thái stop criteria rõ.
- [ ] Recovery dùng known-good digests/secrets và không tự mở lại C2 path.

### G. Verification và handoff

- [ ] Có exact intended deny/allow flow matrix theo Pod UID, đích, protocol, port, chiều.
- [ ] Có evidence từ data plane, không chỉ object YAML/dry-run/API response.
- [ ] Kiểm traffic đang tồn tại, alternative egress và log loss/sampling gaps.
- [ ] Không nhầm “không có event” với “không còn sự cố”.
- [ ] Ghi các paths chưa kiểm và residual risk.
- [ ] Có ticket/owner, thời điểm, policy version, exceptions và approval.
- [ ] Điều kiện bỏ quarantine đòi root cause/remediation và identity rotation.
- [ ] Có rollback từng bước, kiểm SLO và security policy sau thay đổi.
- [ ] Có postmortem/hardening tasks để phòng tái phát.

## 44. Ba mươi tình huống và câu trả lời phân tích

### Tình huống 1 — SEV thấp, một alert chưa được kiểm chứng

Một Pod có burst CPU và DNS queries nhưng chưa có dữ liệu bị truy cập trái phép. **Xử lý:** đối chiếu baseline, process/network logs, owner changes và confidence; cân nhắc quan sát tăng cường thay vì xóa Pod ngay.

### Tình huống 2 — C2 egress đang diễn ra rõ ràng

Flow logs và process evidence xác nhận bytes gửi tới dest ngoài allowlist. **Xử lý:** authorized immediate egress containment ở điểm đủ hiệu lực, thu tối thiểu evidence khả thi, xác minh new/existing sessions và identity scopes.

### Tình huống 3 — Thêm NetworkPolicy với `egress: []` nhưng traffic vẫn đi

Pod cũng được một policy khác chọn và cho egress HTTPS. **Xử lý:** rule union; policy rỗng không là deny override. Xem và thay allow rules theo approval hoặc dùng CNI/network layer có deny semantics thích hợp.

### Tình huống 4 — API báo NetworkPolicy created

Đội IR báo “traffic đã được cô lập” mà không có flow logs. **Xử lý:** kết quả mới chứng minh API object được chấp nhận; kiểm CNI support/data plane, selectors và negative/positive tests.

### Tình huống 5 — Chỉ bật `policyTypes: [Ingress]`

Pod không nhận requests mới từ nơi khác nhưng vẫn gọi C2. **Xử lý:** ingress và egress độc lập; cần egress containment riêng theo threat model.

### Tình huống 6 — DNS được allow chung cho quarantine

Pod bị compromise có thể gửi DNS queries mã hóa dữ liệu vào labels/domain. **Xử lý:** không mở DNS vô điều kiện; giới hạn resolver/rate/monitor hoặc dùng forensic/control plane channel riêng, kiểm alternate resolvers.

### Tình huống 7 — Pod label quarantine bị đổi

Một account bị compromise có quyền patch Pod labels và bỏ `quarantine=true`. **Xử lý:** RBAC/admission lock hoặc trusted controller và policy ở enforcement layer ít phụ thuộc label mutable.

### Tình huống 8 — Namespace sai

NetworkPolicy `podSelector` được tạo ở `staging` trong khi Pod nằm ở `production`. **Xử lý:** policy không chọn Pod khác namespace; xem context/namespace/Pod UID và reviewer trước mọi thay đổi.

### Tình huống 9 — Policy peer namespaceSelector quá rộng

Team tưởng chọn chỉ Pods `app=db` ở namespace có label `team=finance` nhưng biểu diễn peers thành hai phần tử OR. **Xử lý:** Kubernetes peers trong cùng object có thể kết hợp điều kiện, còn hai list items độc lập là alternative allows. Review YAML/schema, test semantics.

### Tình huống 10 — IPv4 chặn, IPv6 còn đi

Cluster dual-stack, một rule chỉ liên quan IPv4. **Xử lý:** inventory traffic families và actual CNI enforcement, không giả định egress containment áp cả IPv6.

### Tình huống 11 — Existing TCP session vẫn gửi bytes

Connections trước khi policy thay có thể tiếp tục theo CNI/conntrack behavior. **Xử lý:** kiểm old/new flows, nếu cần block ở stateful gateway/terminate flow theo authorized procedure; không tuyên bố PASS chỉ vì fresh SYN bị deny.

### Tình huống 12 — Chỉ bỏ Pod khỏi Service

Public traffic giảm nhưng attacker vẫn gọi backend qua outbound network. **Xử lý:** Service routing và network isolation khác nhau; rà ingress direct Pod IP và egress paths riêng.

### Tình huống 13 — Đánh NotReady để cách ly

Health probe fail làm EndpointSlice không route mới nhưng Pod vẫn có sockets mở. **Xử lý:** readiness không là firewall; kiểm direct Pod IP, existing sessions và CNI.

### Tình huống 14 — Docker container hai networks

Operator ngắt frontend nhưng container vẫn kết nối backend. **Xử lý:** kiểm tất cả network attachments, host networking, volumes/identity và controller restart policy; Docker network disconnect một lần chưa cô lập hoàn toàn.

### Tình huống 15 — `docker pause` để giữ evidence

Process bị đóng băng nhưng service vẫn có network semantics/credential risk tùy triển khai. **Xử lý:** pause không là policy denial, không bảo đảm forensic snapshot; cần IR owner đánh giá trạng thái sockets và lưu bằng chứng.

### Tình huống 16 — Xóa compromised Pod, ReplicaSet tái tạo ngay

Image digest trong Deployment template vẫn malicious. **Xử lý:** giữ evidence thích hợp, quarantine image/identity/release và fix controller; không dùng Pod delete đơn lẻ làm eradication.

### Tình huống 17 — Scale Deployment xuống 0

Availability giảm còn 0, runtime process/memory evidence biến mất. **Xử lý:** đây là biện pháp mạnh, có thể cần trong khẩn cấp nhưng phải qua incident authority, phân tích forensic và có recovery path.

### Tình huống 18 — `kubectl cordon` node nghi compromised

Node vẫn chạy Pods và có network access. **Xử lý:** cordon chỉ hạn scheduling, không cô lập host; cần platform/network/identity containment theo threat model.

### Tình huống 19 — `kubectl drain` node compromised

Pods được tái lập trên nodes sạch nhưng image/credentials bị compromise. **Xử lý:** có thể lan vấn đề, mất evidence và ảnh hưởng PV/quorum; phải kiểm release, credentials và controller trước.

### Tình huống 20 — HostNetwork Pod

NetworkPolicy chuẩn không đảm bảo kiểm soát giống regular Pod, tùy plugin. **Xử lý:** dùng node/network fabric policies và host process security, xác minh traffic thay vì giả định Kubernetes Pod policy đã chặn.

### Tình huống 21 — Một token bị dùng từ máy ngoài cluster

Network isolation của Pod ban đầu đã PASS. **Xử lý:** token đã bị copy cần revoke/rotate qua issuer/backend, kiểm downstream audit và IAM sessions; pod-only quarantine không vô hiệu credential.

### Tình huống 22 — Kubernetes Secret bị xóa sau compromise

Ứng dụng vẫn dùng một API key cũ đã bị kẻ tấn công ghi lại. **Xử lý:** xóa Secret object không thu hồi key đã sao chép; rotate/revoke tại hệ cấp khóa và kiểm nơi sử dụng.

### Tình huống 23 — Chặn toàn namespace database

Security cắt replication/gossip/quorum và gây mất availability. **Xử lý:** lập dependency matrix, containment theo affected identity/flow và phê duyệt mở ngoại lệ tối thiểu, có rollback.

### Tình huống 24 — NetworkPolicy có nhưng CNI không hỗ trợ

API tiếp nhận resource, packets không bị lọc. **Xử lý:** xác minh support matrix CNI/enablement và integration tests; không đổ cho PodSpec nếu dataplane không enforce.

### Tình huống 25 — CNI-specific deny không portable

Một policy từ vendor A được copy sang cluster vendor B. **Xử lý:** APIs/tier precedence/vendor semantics khác nhau; không dùng như Kubernetes NetworkPolicy chuẩn, chỉ áp khi platform support và tests.

### Tình huống 26 — Network flow logs không xuất hiện sau quarantine

Kỹ sư kết luận attacker đã dừng. **Xử lý:** có thể sensor bị lỗi, retention hết, sampling/drop hoặc egress chuyển path; kiểm telemetry health và independent logs.

### Tình huống 27 — Quarantine Pod làm SIEM ngừng nhận logs

Pod đang gửi app logs trực tiếp ra SIEM qua egress, rule mới chặn. **Xử lý:** thiết kế collector/host telemetry được phê duyệt; cân nhắc ngoại lệ chỉ đến đích cần thiết và risk exfil.

### Tình huống 28 — Ingress tắt nhưng client dùng direct Pod IP

Một service nội bộ gọi trực tiếp Pod IP còn open. **Xử lý:** cần CNI Pod ingress/host firewall hoặc service-level auth kiểm tương ứng, không chỉ thay Ingress route.

### Tình huống 29 — Alert dừng nên tự gỡ quarantine

Tự động remove label sau 30 phút không thấy alert. **Xử lý:** không có alert không là root-cause remediation; cần verified recovery criteria, owner và approval.

### Tình huống 30 — Recovery chỉ thay image, không rotate token

Clean Pod được triển khai và mọi health checks PASS nhưng attacker vẫn có token cũ. **Xử lý:** recovery còn thiếu identity containment và backend audit; image fix không đủ ngăn truy cập ngoài Pod.

### Câu hỏi kiểm tra nhanh

1. NetworkPolicy `egress: []` có ưu tiên deny hơn các allow policies? **Không.**
2. NetworkPolicy ingress có tự chặn egress? **Không.**
3. Một namespace tự có firewall giữa Pods? **Không.**
4. Một Pod gắn quarantine label có tự được cô lập khi CNI không hỗ trợ? **Không.**
5. Tạo policy object thành công có chứng minh packet bị drop? **Không.**
6. NetworkPolicy chuẩn có rule FQDN deny theo tên miền? **Không.**
7. Chặn IPv4 có luôn chặn IPv6? **Không.**
8. Conntrack/established sessions có thể làm hậu kiểm phức tạp? **Có.**
9. `kubectl cordon` có chặn network node? **Không.**
10. `kubectl drain` có thể làm mất evidence và relocate workloads? **Có.**
11. Xóa Pod trong Deployment có thể được controller tạo lại? **Có.**
12. `docker pause` có thu hồi ServiceAccount/cloud token? **Không.**
13. `docker network disconnect` một network có cắt mọi network không? **Không.**
14. Gỡ Pod khỏi Service có ngừng direct Pod IP traffic? **Không bảo đảm.**
15. Readiness probe NotReady có tương đương network quarantine? **Không.**
16. NetworkPolicy có thể bị bypass khi principal sửa Pod labels? **Có, nếu policy dựa vào labels và thiếu governance.**
17. Một token bị copy có thể dùng bên ngoài Pod? **Có, tùy issuer/validity và network access.**
18. Chặn Pod-only có đủ khi nghi node root compromise? **Thường không.**
19. Dry-run có lập trình dataplane? **Không.**
20. Bỏ quarantine chỉ cần không còn alert? **Không; cần verified remediation/recovery.**

## 45. Rubric đánh giá kỹ năng và mẫu báo cáo incident lab

### 45.1. Tiêu chí học thuật

| Tiêu chí | Đạt khi | Chưa đạt khi |
|---|---|---|
| Severity và confidence | Phân biệt tác động, chắc chắn và active harm | Đổi mọi anomaly thành SEV-1 |
| Containment vs eradication | Biết cô lập tạm thời không vá root cause | Xóa Pod rồi báo hết compromise |
| Workload mapping | Ghi Pod UID, owner, image digest, node và ServiceAccount | Chỉ dựa vào Pod name |
| Flow model | Có ingress/egress/lateral/DNS/API/backend dependencies | Chỉ chặn public ingress |
| NetworkPolicy directions | Hiểu isolation theo Ingress/Egress | Nghĩ ingress tự chặn C2 egress |
| Additive allow | Biết allow union, deny-all không override allow | Báo `egress: []` có deny precedence |
| Selector scope | Kiểm namespace và Pod labels, matchLabels/matchExpressions | Gắn policy sai namespace |
| Label governance | Không để app owner tự gỡ label quarantine | Tin label tự là security primitive |
| CNI support | Kiểm plugin có thực thi policy | Chỉ xem object YAML |
| Host traffic | Biết hostNetwork/node/kubelet exceptions | Cam kết Pod policy chặn mọi host traffic |
| IPv4/IPv6/NAT | Biết paths/addresses phụ thuộc dataplane | Chỉ test một IP/protocol |
| Established sessions | Kiểm connections cũ và mới | Chỉ kiểm SYN sau thay |
| Ingress paths | Kiểm LB/Gateway/Service/Pod IP | Nghĩ NotReady là firewall |
| Controller behavior | Dự đoán Pod recreation và evidence impact | Xóa Pod để dập backdoor vĩnh viễn |
| Docker behavior | Phân biệt disconnect/pause/stop/kill/multi-network | Tin disconnect một network là complete isolation |
| Node containment | Biết cordon/drain không là network quarantine | Cordon rồi tuyên bố host đã tách |
| Identity containment | Có revoke/rotate tokens và backend sessions | Chỉ xóa Secret object |
| Evidence | Chain of custody, sources, times, privacy | In JWT hoặc customer payload vào ticket |
| Availability | Theo dõi quorum/DB/Service/SLO và clean replicas | Broad deny gây outage không theo dõi |
| Negative tests | Có evidence denied flows/new+old sessions | Gọi API acceptance = packet drop |
| Positive tests | Bảo vệ clean workload và forensic/critical paths | Chặn hết không biết service impact |
| Lab A/B | Severity fixture và allow-union đúng | Báo Python mô phỏng là Kubernetes thật |
| Lab C/D | Selector và indirect path reasoning đúng | Bỏ qua labels/flow trung gian |
| Lab E/F | Established-flow và ReplicaSet recreation đúng | Quên connections trước policy |
| Lab G/H | Multi-Docker networks và evidence hash limitations | Tuyên bố hash chứng minh log gốc hoàn toàn trung thực |
| Lab I/J | Read-only K8s/Docker, không lộ secret | Chạy privileged debug host |
| Lab K | Hiểu server dry-run không chặn dataplane | Báo dry-run = production containment PASS |
| Lab L | Incident tabletop xác định policy union & owner | Gỡ quarantine ngay khi alert dừng |
| Recovery | Có approver, verified fix, IAM rotation, staged reopen | Bỏ rule vì SLO xanh |

### 45.2. Mẫu báo cáo thực hành

~~~text
Module: DEVSECOPS_CONTAINER_SECURITY
Lesson: incident-response-003
Topic: Cô lập workload cùng lưu lượng mạng theo mức độ sự cố
Lab mode: synthetic fixtures / authorized read-only observations
Changes made to production Docker/Kubernetes: NO

Triage:
  Incident ID and commander:
  Severity / confidence / active harm:
  Affected asset and data classification:
  Cluster / namespace / Pod UID / container ID:
  Deployment/ReplicaSet/Job owner:
  Node and image digest:
  ServiceAccount/identity:
  Time source/timezone and evidence IDs:

Before containment:
  Ingress/Service/EndpointSlice paths:
  Current NetworkPolicies/CNI-specific policies:
  Selected Pods and selector labels:
  Allowed egress and ingress union:
  DNS, proxy, IPv4/IPv6, hostNetwork, direct IP paths:
  Existing connections and flow telemetry:
  Forensic data retention and concerns:

Containment design (simulation only unless approved):
  Target scope: Pod / Deployment / namespace / node / identity
  Enforcement layer:
  Blocked flow matrix:
  Critical allowed flow matrix:
  RBAC/change owner and approval:
  Potential controller recreation:
  Risk to Service/DB/PVC/quorum:
  Rollback conditions:

Lab results:
  A severity-confidence fixture: PASS / FAIL / NOT_EXECUTED
  B additive allow fixture: PASS / FAIL / NOT_EXECUTED
  C selector/label fixture: PASS / FAIL / NOT_EXECUTED
  D lateral graph fixture: PASS / FAIL / NOT_EXECUTED
  E established session fixture: PASS / FAIL / NOT_EXECUTED
  F controller recreation fixture: PASS / FAIL / NOT_EXECUTED
  G Docker multi-network fixture: PASS / FAIL / NOT_EXECUTED
  H evidence hash fixture: PASS / FAIL / NOT_EXECUTED
  I K8s read-only inspection: PASS / FAIL / NOT_EXECUTED
  J Docker read-only inspection: PASS / FAIL / NOT_EXECUTED
  K NetworkPolicy server-side dry-run: PASS / FAIL / NOT_EXECUTED
  L tabletop: PASS / FAIL / NOT_EXECUTED

Verification:
  New connections to forbidden destination: DENIED / NOT_VERIFIED
  Existing connections: BLOCKED / STILL_ACTIVE / NOT_VERIFIED
  IPv4/IPv6/alternate paths:
  Critical legitimate flows: OK / IMPACTED / NOT_TESTED
  Identity revocation state:
  Security monitoring status:
  Remaining gaps / unverified claims:

Recovery and handoff:
  Root cause status:
  Known-good image and runtime state:
  Credential/session rotation:
  Unquarantine approver:
  SLO check:
  Evidence custody/retention location:
  Open findings, owners and deadlines:
~~~

### 45.3. Chấm honesty của evidence

Một bài làm tốt có thể ghi `NOT_EXECUTED` cho lệnh Kubernetes/Docker vì không có môi trường được cấp quyền, đồng thời hoàn thành Python fixtures và giải thích chính xác các ranh giới. Bịa logs hoặc nói “đã cô lập production” chỉ vì xem YAML là sai. Với nguy cơ thực, Security/Platform kiểm bằng telemetry và integration tests.

### 45.4. Không ghi dữ liệu cá nhân trong báo cáo

Evidence đôi khi chứa user/IP/identity/customer data, token, headers hoặc raw payload. Chỉ dùng synthetic data cho lớp học, redaction khi có access logs và giữ forensic records có quyền/retention theo incident policy. Không chuyển private files sang thiết bị cá nhân.

### 45.5. Cleanup

Labs A–H chỉ dùng Python memory, không tạo resources. Labs I/J đọc metadata; Lab K server-side dry-run không persist policy khi được xử lý đúng; Lab L tabletop. **Không** dọn bằng `docker system prune`, `kubectl delete --all`, network disconnect thật hoặc restart node production.

## 46. Tài liệu tham khảo và lưu ý khi áp dụng

Tài liệu Kubernetes, Docker và CNI có thể thay đổi theo phiên bản hoặc cấu hình nhà cung cấp. Khi thực hiện containment trong cụm thật, đọc **documentation khớp phiên bản Kubernetes/CNI/CRI/Docker** và change-control của tổ chức; mẫu bài này **không** thay hướng dẫn runbook production đã được phê duyệt.

### 46.1. Kubernetes networking và workload

1. [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — ngữ nghĩa ingress/egress isolation, phép hợp allow, selectors, plugin prerequisites và giới hạn.
2. [Kubernetes — Services, Load Balancing, and Networking](https://kubernetes.io/docs/concepts/services-networking/) — Service, ingress/egress, network model.
3. [Kubernetes — Service](https://kubernetes.io/docs/concepts/services-networking/service/) — selectors, Endpoints, Service routing.
4. [Kubernetes — EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/) — endpoint discovery và lifecycle.
5. [Kubernetes — Ingress](https://kubernetes.io/docs/concepts/services-networking/ingress/) — HTTP/S entrypoint routing.
6. [Kubernetes — Gateway API](https://gateway-api.sigs.k8s.io/) — network routing semantics theo controller support.
7. [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — ReplicaSets, rollout, desired state.
8. [Kubernetes — ReplicaSet](https://kubernetes.io/docs/concepts/workloads/controllers/replicaset/) — Pod recreation/reconciliation.
9. [Kubernetes — StatefulSet](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/) — stateful workloads và rollout.
10. [Kubernetes — Jobs](https://kubernetes.io/docs/concepts/workloads/controllers/job/) và [CronJobs](https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/) — batch Pod lifecycle.
11. [Kubernetes — Disruptions](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/) — voluntary/involuntary disruption, PDB và eviction.
12. [Kubernetes — Safely Drain a Node](https://kubernetes.io/docs/tasks/administer-cluster/safely-drain-node/) — drain semantics và giới hạn vận hành.
13. [Kubernetes — Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/) — status/restarts/termination.
14. [Kubernetes — Debugging Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-pods/) — cách triage Pod failures và events.

### 46.2. Kubernetes security, identity và logs

15. [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — authorization resources/verbs.
16. [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/) — admission/PSS enforce, audit, warn.
17. [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — baseline/restricted controls.
18. [Kubernetes — ServiceAccounts](https://kubernetes.io/docs/concepts/security/service-accounts/) — projected workload identity.
19. [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) — API audit backend, policy và event stages.
20. [Kubernetes — Security Checklist](https://kubernetes.io/docs/concepts/security/security-checklist/) — defense-in-depth.
21. [Kubernetes — Validating Admission Policy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/) — cluster object validation/governance.
22. [Kubernetes — Admission Webhooks](https://kubernetes.io/docs/reference/access-authn-authz/extensible-admission-controllers/) — mutation/validation và dry-run side effects.
23. [Kubernetes — Container Runtime Interface](https://kubernetes.io/docs/concepts/architecture/cri/) — kubelet/container runtime interaction.
24. [Kubernetes — NetworkPolicy API](https://kubernetes.io/docs/reference/kubernetes-api/policy-resources/network-policy-v1/) — policy schema.

### 46.3. Docker và container runtime

25. [Docker — Networking overview](https://docs.docker.com/engine/network/) — Docker network drivers và container connectivity.
26. [Docker — docker network disconnect](https://docs.docker.com/reference/cli/docker/network/disconnect/) — ngắt container khỏi một network.
27. [Docker — docker network inspect](https://docs.docker.com/reference/cli/docker/network/inspect/) — xem network metadata.
28. [Docker — docker inspect](https://docs.docker.com/reference/cli/docker/inspect/) — inspect container, image và object metadata.
29. [Docker — docker container pause](https://docs.docker.com/reference/cli/docker/container/pause/) — freeze/unfreeze lifecycle.
30. [Docker — docker container stop](https://docs.docker.com/reference/cli/docker/container/stop/) — stop và signal handling.
31. [Docker — docker container logs](https://docs.docker.com/reference/cli/docker/container/logs/) — log access và retention.

### 46.4. Incident response và network controls

32. [NIST SP 800-61 Rev. 3 — Incident Response Recommendations and Considerations for Cybersecurity Risk Management](https://csrc.nist.gov/pubs/sp/800/61/r3/final) — khuyến nghị ứng phó sự cố trong bối cảnh CSF 2.0 và quản trị rủi ro.
33. [NIST Cybersecurity Framework](https://www.nist.gov/cyberframework) — Detect/Respond/Recover và governance.
34. [CISA — Incident Response](https://www.cisa.gov/topics/cyber-threats-and-advisories/incident-response) — phương pháp và tài nguyên IR.
35. [CNCF — Cilium](https://docs.cilium.io/) — tham khảo **chỉ khi** hệ thống dùng Cilium, theo phiên bản policy và deny-tier semantics.
36. [Project Calico documentation](https://docs.tigera.io/calico/latest/network-policy/) — tham khảo **chỉ khi** hệ thống dùng Calico với version policy tương ứng.
37. [OWASP Kubernetes Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Kubernetes_Security_Cheat_Sheet.html) — network security, RBAC và workload hardening.
38. [NIST SP 800-53 Security and Privacy Controls](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final) — hướng lựa chọn controls và audit theo risk governance.

### 46.5. Cách đọc tài liệu để không áp nhầm vào môi trường

~~~text
Kubernetes version and network plugin:
CNI policy enforcement enabled?:
Additional CNI policy CRDs/tier precedence version:
IPv4/IPv6 support and node/host traffic behavior:
Service mesh, egress gateway, cloud firewall architecture:
Docker/containerd/CRI version and owner:
NetworkPolicy and RBAC policy source of truth:
Incident authority and approved emergency changes:
Observed live flows (not YAML-only):
Evidence collection, SLO, identity and restore controls:
~~~

Khi nguồn hướng dẫn chính thức đổi hoặc tính năng mới/cũ thay semantics, không copy production command trực tiếp từ một blog. Kiểm version support với Platform/Network owner, thử trong sandbox được cấp quyền, sau đó mới đưa thay đổi vào runbook.

## 47. Tổng kết: containment phải đúng mức, đúng đường và có bằng chứng

Cô lập workload trong Docker/Kubernetes là một **quyết định ứng phó sự cố đa lớp**: có thể liên quan đến traffic ingress/egress, Pod/controller, registry/image, credential, namespace, node, gateway và dữ liệu. Mục đích không chỉ là “dừng alert”, mà là **giảm tổn hại đang diễn ra mà vẫn giữ khả năng điều tra, phục hồi và phục vụ những workload còn sạch**.

Mười bài học quan trọng:

1. **Severity quyết định tốc độ và phạm vi, confidence quyết định cách kiểm chứng.** Không dùng severity chung một khuôn, nhưng khi exfil/lateral active cần hành động kịp thời và có authority.
2. **Cô lập không bằng xóa.** Pod/container bị xóa làm mất volatile evidence và controller có thể tái tạo từ image/secret sai; containment, eradication và recovery là các giai đoạn khác.
3. **NetworkPolicy chuẩn cộng dồn các allow rules.** Một policy `ingress: []`, `egress: []` không override allow-all policy khác đang chọn Pod. CNI plugin phải thực sự enforce.
4. **Tách ingress, egress, east-west.** Bỏ Service endpoint không chặn Pod egress; chặn egress Pod không tự chặn token sử dụng từ bên ngoài; cần bảo vệ paths phù hợp.
5. **Selector và quyền sửa policy là security boundary.** Namespace, labels, Pod UID, owner controllers và RBAC/admission governance phải đúng để attacker không bypass quarantine.
6. **Có đường ngoài NetworkPolicy.** Kiểm hostNetwork/node/kubelet exceptions, DNS/IPv6/proxy/NAT, established flows, CNI-specific rules và alternate interfaces theo platform.
7. **Node isolation khác cordon/drain.** Cordon chỉ dừng scheduling mới, drain có thể di chuyển workloads/mất evidence; nghi node compromise cần network+identity+forensics coordination.
8. **Identity containment là bắt buộc khi credentials lộ.** Network isolation không revoke JWT, cloud IAM token, registry key hay backend sessions đã bị sao chép.
9. **Chỉ báo PASS với evidence thực.** API response/dry-run/YAML cho biết ý định hoặc validation; phải dùng data-plane flow verdict, test kết nối mới/cũ, positive health và độc lập telemetry.
10. **Rollback có điều kiện.** Chỉ gỡ quarantine sau verified remediation/known-good image, credential rotation, service SLO và incident approval; không tự mở network vì không còn alert.

Trong **DEVSECOPS_CONTAINER_SECURITY**, câu hỏi cần trả lời sau bất kỳ hành động quarantine nào là: **“Đối tượng và luồng nào thực sự đã bị chặn, dựa trên bằng chứng ở dataplane nào; còn những đường ingress, egress, lateral và identity nào chưa kiểm; bằng chứng nào được giữ; và ai xác nhận có thể khôi phục traffic mà không tái mở đường tấn công?”**











