# Phát hiện kết nối lạ, di chuyển ngang và đào tiền mã hóa

> **Module:** DEVSECOPS_CONTAINER_SECURITY  
> **Chương:** Giám sát runtime  
> **Bài học:** Phát hiện kết nối lạ, di chuyển ngang và đào tiền mã hóa  
> **Mục tiêu:** Thu thập và liên kết telemetry mạng, DNS, danh tính, process và tài nguyên để phát hiện hoạt động bất thường trong container/Kubernetes; phân biệt dấu hiệu, giả thuyết và bằng chứng; điều tra, cô lập và phục hồi an toàn.

## 1. Mục tiêu học tập và phạm vi

Một container có thể chạy đúng image đã ký, không có CVE nghiêm trọng tại thời điểm deploy, nhưng vẫn bị khai thác thông qua lỗi ứng dụng, credential bị lộ hoặc dependency bị lạm dụng. Khi đó, các tín hiệu quan trọng thường xuất hiện **sau khi workload đã chạy**: Pod bắt đầu kết nối đến đích chưa từng thấy, một ServiceAccount gọi API Kubernetes ngoài hành vi thường ngày, một process mở nhiều kết nối east-west, hoặc CPU/GPU tăng cao trong thời gian dài cùng với traffic ra ngoài.

Bài học tập trung vào ba nhóm hoạt động cần phát hiện:

1. **Kết nối lạ:** egress tới domain/IP/port/protocol chưa được workload sử dụng, DNS bất thường, kết nối kéo dài hoặc tăng đột biến, giao tiếp trái với dependency map.
2. **Di chuyển ngang (lateral movement):** một workload hoặc identity bị xâm phạm tìm cách tiếp cận dịch vụ, Pod, node, API hoặc tenant khác trong cùng môi trường.
3. **Đào tiền mã hóa trái phép (unauthorized cryptomining):** tài nguyên CPU/GPU bị dùng bất thường, process/network patterns liên quan mining, binary lạ hoặc persistence trái với mục đích workload.

Sau bài này, người học có thể:

- Giải thích vì sao một alert đơn lẻ hiếm khi đủ để kết luận compromise.
- Thiết kế baseline mạng theo workload, namespace, ServiceAccount, node pool và thời gian.
- Thu thập/đọc network flow, DNS, proxy, service mesh, cloud flow logs, Kubernetes audit và runtime process events.
- Phát hiện egress bất thường, kết nối east-west, discovery/scanning patterns và API activity khác baseline.
- Phân biệt workload hợp lệ có CPU/GPU cao với hành vi đào coin trái phép.
- Xây detection logic có cửa sổ thời gian, ngưỡng, allowlist, suppression và severity.
- Liên kết process identity với Pod UID, container/image digest, namespace, ServiceAccount, node và network flow.
- Điều tra theo timeline, giữ evidence, xác định blast radius và phân biệt confirmed/suspected/unknown.
- Cô lập workload/egress/identity theo quy trình có phê duyệt, tránh phá chứng cứ hoặc làm gián đoạn diện rộng.
- Thực hành 8 lab an toàn bằng telemetry giả lập, read-only commands và tabletop; không chạy miner hay mô phỏng xâm nhập thật.

**Phạm vi:** container Linux và Kubernetes là ví dụ chính; nguyên tắc cũng áp dụng cho VM, cloud workloads và service mesh. Tên công cụ, schema flow log và runtime event phụ thuộc CNI, CRI, cloud provider, SIEM/EDR và phiên bản triển khai.

**Quy tắc an toàn:** Không tải/chạy miner, malware, scanner hoặc exploit để tạo tín hiệu. Không thử kết nối sang tenant khác, dò port, truy cập node/metadata/Secret, thực hiện lateral movement hay làm cạn CPU/GPU. Dùng dữ liệu synthetic, endpoint dummy, policy test và cluster sandbox được cấp quyền. Các lệnh trong bài là ví dụ read-only; chỉ chạy trong đúng context/namespace được phép.

## 2. Threat model: điều gì cần phát hiện?

### 2.1. Tài sản và ranh giới

- Dữ liệu ứng dụng, customer records, database, object storage, queues và secrets.
- Kubernetes API server, etcd, kubelet, node OS, container runtime và admission controllers.
- ServiceAccount tokens, cloud workload identity, CI/CD credentials và registry credentials.
- East-west services, service mesh identities, DNS, ingress/egress gateways và network policy.
- CPU/GPU, memory, storage, bandwidth, quota và cluster capacity.
- Image registry, signing/attestation services, logs, audit pipeline và detection rules.

### 2.2. Kịch bản đe dọa

| Kịch bản | Dấu hiệu có thể quan sát | Điều cần xác minh |
|---|---|---|
| App RCE hoặc dependency bị lạm dụng | Process mới, DNS/egress mới, child shell/tool bất thường | Process lineage, image, request/timeline, data access |
| Credential bị lộ | ServiceAccount/cloud identity gọi API ngoài baseline | Actor, token audience/scope, API audit, source Pod |
| Workload discovery | Nhiều kết nối tới service/port chưa dùng, DNS queries tăng | Dependency map, policy, intended job behavior |
| Lateral movement | Một Pod tiếp cận nhiều workload hoặc management endpoint | Flow direction, identity, allowed paths, auth results |
| Node/host reconnaissance | Kết nối tới node services hoặc metadata paths | CNI/host firewall, node audit, cloud logs |
| Unauthorized mining | CPU/GPU kéo dài, egress tới endpoint mining-like, process lạ | Workload purpose, image, binary provenance, pool/proxy evidence |
| Abuse of legitimate compute | Batch/ML job tăng tài nguyên ngoài lịch/owner | Job schedule, model/run ID, queue and quota |
| Egress data theft | Upload volume/timing/destination bất thường | Proxy/DLP/storage audit, data classification |
| Persistence | Cron/job/sidecar/container thay đổi trái change window | Kubernetes audit, GitOps drift, runtime file events |

Một attacker có thể dùng giao thức hợp lệ và một workload hợp lệ có thể tạo traffic hiếm. Vì vậy detection phải kết hợp **identity + context + behavior + asset criticality**, không chỉ match IP hoặc port.

### 2.3. Những điều bài học không giả định

- Không giả định mọi kết nối mới đều độc hại.
- Không giả định CPU cao đồng nghĩa đào coin.
- Không giả định Pod ở namespace khác đã được cô lập mạng.
- Không giả định NetworkPolicy có hiệu lực nếu CNI không hỗ trợ/enforce.
- Không giả định TLS/SNI/DNS logs luôn đầy đủ hoặc luôn nhìn thấy hostname.
- Không giả định thiếu telemetry là không có hoạt động.
- Không khẳng định host/kernel đã bị compromise chỉ vì thấy Pod có process lạ.

## 3. Mô hình telemetry: kết nối dữ liệu thành một câu chuyện

### 3.1. Nguồn dữ liệu chính

| Nguồn | Trường hữu ích | Câu hỏi trả lời được | Giới hạn |
|---|---|---|---|
| CNI/eBPF flow logs | src/dst IP, port, protocol, bytes, packets, verdict, time | Pod nào nói chuyện với endpoint nào? | Cần map IP→Pod UID; visibility phụ thuộc CNI |
| Cloud VPC flow logs | src/dst, accept/reject, bytes, interface, time | Traffic qua cloud network path? | Có thể aggregate/sample, thiếu process identity |
| DNS resolver logs | query name/type, response, client, rcode | Workload tra cứu domain nào? | Cache, DoH, encrypted DNS, shared resolver |
| Egress proxy | principal, host, method, bytes, status, policy | Workload gửi request ra đâu? | Bypass proxy hoặc TLS visibility giới hạn |
| Service mesh telemetry | source/destination workload identity, service, status, latency | East-west traffic theo service identity? | Sidecar/ambient mode, sampling và config ảnh hưởng |
| Kubernetes audit | user, verb, resource, namespace, subresource, response | Ai tạo Pod, exec, token/API action? | Không ghi mọi packet/process |
| Runtime/EDR events | process, parent, executable, UID, capabilities, file events | Process nào khởi tạo kết nối? | Agent coverage, overhead, node visibility |
| Container/Pod status | image, imageID, restart, node, SA, container ID | Workload identity và lifecycle? | Không chứa đầy đủ network behavior |
| Metrics | CPU, GPU, memory, network, filesystem, throttling | Tài nguyên có khác baseline? | Metrics thường aggregate, không giải thích nguyên nhân |
| Cloud IAM/audit | principal, API, resource, result, region | Identity đã truy cập cloud API nào? | Có thể không map trực tiếp về Pod nếu identity share |
| Registry/CI provenance | digest, signer, build workflow, deploy record | Artifact có đúng release không? | Không cho biết runtime process đang làm gì |

### 3.2. Bản ghi sự kiện chuẩn hóa

Nên chuẩn hóa các trường tối thiểu:

```json
{
  "timestamp": "2026-12-14T03:00:00Z",
  "cluster": "prod-example",
  "namespace": "payments",
  "pod": "payments-api-7d9f",
  "pod_uid": "synthetic-pod-uid",
  "container": "api",
  "container_id": "runtime://synthetic-id",
  "node": "worker-pool-a-03",
  "service_account": "payments-runtime",
  "image_digest": "sha256:synthetic-digest",
  "process": {
    "pid": 418,
    "executable": "/app/server",
    "parent": "/usr/bin/container-entrypoint",
    "uid": 10001
  },
  "network": {
    "direction": "egress",
    "destination_ip": "203.0.113.40",
    "destination_port": 443,
    "protocol": "TCP",
    "bytes_out": 12000,
    "bytes_in": 8500,
    "verdict": "allowed"
  },
  "dns_name": "api.partner.example",
  "sensor": "synthetic-flow"
}
```

Đây là schema minh họa với địa chỉ TEST-NET và dữ liệu giả. Production cần định nghĩa timestamp UTC, schema version, source sensor, sampling, data retention, tenant/privacy scope và cách map IP/container ID sang Pod UID tại thời điểm sự kiện.

### 3.3. Entity resolution quan trọng hơn một IP

Pod IP có thể được tái sử dụng; container restart có thể tạo container ID mới; Pod có thể được reschedule sang node khác. Để tránh gán nhầm:

- Dùng **Pod UID**, không chỉ Pod name.
- Ghi namespace, cluster và node cùng timestamp.
- Map container ID tới runtime event và process tree.
- Lưu ServiceAccount, workload owner (Deployment/Job/DaemonSet) và image digest.
- Ghi source/destination identity trong service mesh khi có.
- Không coi một IP private là danh tính đáng tin cậy.
- Lưu lịch sử IP assignment/IPAM đủ để đối chiếu event cũ.

### 3.4. Thời gian và đồng bộ

Flow logs, DNS, audit và runtime sensors có thể đến SIEM trễ hoặc lệch đồng hồ. Chuẩn hóa UTC, giữ event time và ingest time, theo dõi clock drift, watermark/late events và correlation window. Một event tới muộn không có nghĩa hành vi xảy ra sau alert.

## 4. Baseline hành vi: “bình thường” phải có ngữ cảnh

### 4.1. Baseline theo nhiều chiều

Baseline không phải một danh sách IP toàn cluster. Xây theo:

- Workload/service và owner.
- Namespace/tenant/environment.
- ServiceAccount hoặc cloud principal.
- Container image digest và version/release.
- Node pool/runtime class.
- Destination service/domain/ASN/region theo policy.
- Port/protocol, direction và traffic volume.
- Time-of-day, weekday, batch schedule, deployment windows.
- CPU/GPU/memory/network usage và concurrency.
- Job type, queue, request volume, model/run ID.

### 4.2. Baseline không được “học” mọi thứ rồi tự tin

Nếu attacker đã có mặt trong thời gian training, adaptive baseline có thể học hành vi độc hại như bình thường. Cách giảm rủi ro:

1. Khởi đầu từ dependency inventory và approved architecture.
2. Dùng telemetry lịch sử đã được review, loại incident windows.
3. Tách baseline theo release/rollout; không trộn versions khác hành vi.
4. Có minimum observation window và confidence score.
5. Không auto-allow destination chỉ vì traffic xuất hiện vài lần.
6. Giữ deny policy/allowlist riêng cho các đường nhạy cảm.
7. Rebaseline có owner, change ticket và audit.

### 4.3. Ví dụ baseline cho ba workload

| Workload | Hành vi bình thường giả định | Hành vi cần xem xét |
|---|---|---|
| payments-api | Ingress qua gateway; egress tới payments-db và approved payment provider | DNS query tới domain mới; egress tới node/metadata; nhiều kết nối east-west |
| image-worker | Nhận queue; đọc object storage; upload kết quả tới approved bucket | Kết nối tới database không liên quan; outbound long-lived stream tới unknown host |
| nightly-report | Batch theo lịch; CPU cao trong cửa sổ 02:00–03:00 | CPU cao cả ngày ngoài lịch; ServiceAccount gọi Kubernetes API; binary mới trong writable path |

Bảng chỉ là giả định. Baseline production cần từ owner, architecture, release docs và quan sát đủ dài.

## 5. Kết nối mạng: các khái niệm cần phân biệt

### 5.1. Ingress, egress và east-west

- **Ingress:** traffic đi vào workload từ client/gateway/peer.
- **Egress:** traffic rời workload tới service, proxy, DNS, Internet hoặc cloud API.
- **North-south:** traffic giữa môi trường nội bộ và bên ngoài (khái niệm phụ thuộc sơ đồ mạng).
- **East-west:** traffic giữa workloads/services bên trong môi trường.
- **Node-local:** traffic tới node services/host endpoints.
- **Control-plane:** traffic tới Kubernetes API, cloud APIs, management services.

Một workload có thể không có Internet egress nhưng vẫn di chuyển ngang qua east-west services hoặc Kubernetes API. Detection phải theo dõi từng vùng.

### 5.2. Flow fields và diễn giải

| Trường | Ý nghĩa | Bẫy |
|---|---|---|
| 5-tuple (src/dst IP, src/dst port, protocol) | Kết nối mạng | Không nhận diện process/identity |
| Direction | Ingress/egress | Cần xác định theo workload perspective |
| Bytes/packets | Khối lượng | Không nói nội dung đã exfiltrate |
| Start/end/duration | Thời gian | Sampling có thể làm méo duration |
| TCP flags/state | Handshake/termination clues | Không thay packet capture/endpoint state |
| Verdict | Allowed/denied | Deny logs có thể bị sampling |
| NAT/translated address | Địa chỉ sau/before NAT | Mapping cần timestamp |
| Interface/zone | Vị trí network | Cloud/provider-specific |
| Workload labels | Pod/namespace/service | Labels có thể đổi; lưu identity snapshot |
| Sensor confidence | Độ tin cậy nguồn | Cần biết coverage và failure state |

### 5.3. Kết nối mới có thể hợp lệ

Một rollout có thể thêm telemetry exporter, external API, certificate authority, object store hoặc service discovery. Trước khi alert được đóng, đối chiếu change ticket, release, dependency owner và destination identity. Một domain hợp lệ cũng có thể bị DNS takeover hoặc tài khoản bị chiếm; “đã allow” không có nghĩa miễn điều tra.

### 5.4. Kết nối bị deny vẫn là tín hiệu

Một workload liên tục thử các đích bị NetworkPolicy chặn có thể chỉ là misconfiguration, nhưng cũng có thể là discovery hoặc credentialed process bị lạm dụng. Theo dõi denied flow theo source Pod UID, destination class, attempt rate và process context. Không tắt NetworkPolicy để “xem có phải app cần không”.

## 6. DNS telemetry và phát hiện domain bất thường

### 6.1. DNS là tín hiệu discovery/egress

DNS query có thể cho thấy workload tìm service mới, domain hiếm, subdomain tăng bất thường hoặc domain ngoài allowlist. Các tín hiệu hữu ích:

- Domain mới đối với workload/namespace/ServiceAccount.
- Tỷ lệ NXDOMAIN tăng đột ngột.
- Nhiều query tới các subdomains không có trong service inventory.
- Query rate hoặc độ dài tên khác baseline.
- DNS response trỏ tới IP/region/ASN ngoài expected destinations.
- Một Pod hỏi tên service thuộc namespace/team khác.
- Query lặp lại tới domain có reputation xấu theo threat-intel đã được xác minh.

### 6.2. DNS không cho biết toàn bộ kết nối

- Cache resolver có thể khiến flow không đi kèm query mới.
- DoH/DoT có thể làm mất visibility ở resolver logs nếu policy không kiểm soát.
- Một ứng dụng có thể dùng hardcoded IP.
- Shared node resolver có thể khiến mapping client không rõ.
- DNS query có thể thành công nhưng ứng dụng không kết nối.
- Một domain có nhiều IP/CDN/geo responses hợp lệ.

### 6.3. Phát hiện an toàn bằng logic

```text
IF workload queries a new external domain
AND domain is not in approved dependency inventory
AND query volume or follow-up connection exceeds baseline
THEN create an investigation signal

IF DNS NXDOMAIN ratio rises sharply for one Pod UID
AND the same workload creates many distinct queries
THEN raise discovery/misconfiguration suspicion

Do not classify a domain as malicious from novelty alone.
```

### 6.4. Kiểm tra domain theo owner

Threat-intel feed có thể sai hoặc stale. Ghi source, confidence, last-updated, domain age/reputation và evidence. Domain mới do business partner triển khai cần owner xác nhận; domain bị compromise có thể vẫn có reputation bình thường.

## 7. TLS, SNI, certificate và giới hạn quan sát

### 7.1. TLS bảo vệ nội dung nhưng vẫn có metadata

Trong nhiều kiến trúc, flow logs vẫn thấy IP/port/duration/bytes, proxy hoặc service mesh có thể ghi identity/host/status. SNI có thể quan sát trong một số TLS handshakes nhưng có thể bị ẩn hoặc thay đổi theo TLS version/Encrypted ClientHello; certificate subject/SAN không luôn phản ánh business owner đáng tin.

### 7.2. Không giải mã TLS mặc định để giám sát

TLS interception có tác động tới privacy, legal obligations, certificate pinning, application behavior và secrets. Ưu tiên telemetry ở client/proxy/service mesh, workload identity, destination metadata và egress policy. Nếu tổ chức có TLS inspection hợp lệ, phải có legal/security approval, scope, retention và access controls.

### 7.3. Các tín hiệu đáng chú ý

- Workload bắt đầu dùng certificate chain/issuer chưa được kỳ vọng.
- TLS handshake failures tăng sau rollout.
- Destination IP/port thay đổi nhưng service identity không rõ.
- Một Pod tạo nhiều TLS sessions tới endpoints không thuộc dependency map.
- mTLS identity không match service account/workload identity.
- Certificate hết hạn hoặc chain thay đổi ngoài maintenance window.

Không kết luận "TLS lạ = exfiltration". Kiểm certificate rotation, service mesh config, egress proxy và provider/CDN change trước.

## 8. Egress monitoring: biết workload có thể nói chuyện với ai

### 8.1. Egress inventory

Một service nên có danh sách egress có owner:

| Destination class | Ví dụ | Policy |
|---|---|---|
| Internal database | payments-db | Chỉ workload được phép, port cụ thể |
| Internal API | inventory-service | Service identity/auth |
| DNS | cluster resolver | Chỉ resolver được quản lý |
| Telemetry | approved collector | Egress hẹp, TLS/auth |
| Registry | approved OCI registry | Pull/push theo identity |
| Cloud API | object storage/KMS | Workload identity scope hẹp |
| External partner | payment provider | Domain/API owner, TLS and change process |
| General Internet | arbitrary hosts | Deny by default cho workload nhạy cảm hoặc qua proxy kiểm soát |

### 8.2. Vì sao egress quan trọng?

Kẻ tấn công trong workload có thể dùng quyền sẵn có để gọi APIs, tải thêm components, gửi dữ liệu hoặc điều khiển hoạt động từ xa. Nếu egress unrestricted, network boundary không giúp giới hạn blast radius. Nhưng egress allowlist phải đủ để ứng dụng hoạt động và cần quy trình thêm dependency có kiểm soát.

### 8.3. Kết hợp ba nguồn

1. **CNI/cloud flow:** xác định IP/port/bytes/verdict.
2. **DNS/proxy:** xác định domain/host và request metadata.
3. **Runtime/process:** xác định process và parent tạo socket.

Khi thiếu một nguồn, hạ confidence và ghi gap. Ví dụ flow log cho thấy Pod IP tới một IP lạ, nhưng không có process identity do runtime sensor chưa triển khai; đây là signal đáng điều tra, chưa đủ kết luận binary nào thực hiện.

### 8.4. Bảng điều tra egress

| Quan sát | Giả thuyết | Bằng chứng cần thêm |
|---|---|---|
| Destination mới, bytes outbound lớn | Data transfer hoặc partner API mới | Proxy request, data owner, change ticket |
| Kết nối dài, traffic đều | Streaming/telemetry hoặc command channel | Process, domain reputation, app owner |
| Nhiều port/đích nội bộ | Discovery hoặc service mesh misconfig | Denied flows, process tree, service map |
| DNS query lặp và NXDOMAIN cao | Misconfiguration/discovery | Query names, release change, client identity |
| Egress tới cloud metadata range | Workload config hoặc credential access attempt | Provider metadata logs, node/Pod route |
| Nhiều outbound attempts bị deny | App retry hoặc probing | Retry logic, process, policy and destination |

## 9. East-west traffic và phát hiện di chuyển ngang

### 9.1. Di chuyển ngang trong container/Kubernetes

Di chuyển ngang là việc một actor đã có chỗ đứng trong một workload/identity tìm cách tiếp cận tài sản khác trong cùng môi trường hoặc trust domain. Trong Kubernetes, mục tiêu có thể là:
- Service/Pod của team khác.
- Database, queue, object store hoặc internal admin API.
- Kubernetes API server, kubelet hoặc node-local services.
- Cloud metadata/API, KMS, secret manager.
- Registry, CI runners, GitOps controllers và observability endpoints.
- Shared volumes, caches hoặc management networks.

Không phải mọi east-west call đều là lateral movement. Một API gateway gọi service downstream, worker đọc queue hoặc sidecar gửi telemetry là hành vi hợp lệ nếu được kiến trúc phê duyệt.

### 9.2. Các tín hiệu mạng

- Một Pod bắt đầu kết nối tới nhiều service/port chưa từng nằm trong dependency map.
- Một workload gọi các endpoint theo thứ tự/nhịp độ khác bình thường, đặc biệt khi có denied flows.
- Nhiều Pod khác nhau cùng tạo kết nối bất thường tới một target nhạy cảm.
- Một ServiceAccount/namespace mới bắt đầu gọi service thuộc tenant khác.
- Kết nối trực tiếp tới node IP/host services không có trong thiết kế.
- Nhiều connection attempts, short-lived connections hoặc fan-out tăng mạnh.
- Source workload không có business dependency nhưng trao đổi dữ liệu đáng kể với target.
- Một workload mới mở listener hoặc bắt đầu nhận traffic inbound ngoài service declaration.

### 9.3. Sơ đồ east-west cần theo dõi

```mermaid
flowchart LR
    GW["API Gateway"] --> API["payments-api"]
    API --> DB["payments-db"]
    API --> PSP["approved payment provider"]
    QUEUE["message queue"] --> WORKER["image-worker"]
    WORKER --> OBJ["object storage"]
    MON["telemetry collector"] <-->|"approved telemetry"| API
    API -.->|"unexpected flow"| ADMIN["internal admin endpoint"]
    WORKER -.->|"unexpected flow"| KUBE["Kubernetes API"]
    API -.->|"unexpected flow"| OTHER["other tenant service"]
```

Đường nét đứt là **signal cần điều tra**, không tự là bằng chứng tấn công.

### 9.4. Dependency map phải có owner

Với mỗi service edge, lưu source workload, destination service, protocol/port, purpose, owner, environment, authentication method, approval/change ID và thời gian review. Nếu edge không còn dùng, gỡ policy sau khi xác nhận; nếu edge mới cần mở, yêu cầu owner và change review thay vì tự allow vì đã thấy traffic.

## 10. Phát hiện discovery, scanning và service enumeration

### 10.1. Pattern đáng chú ý

Một workload bình thường thường có tập destination tương đối ổn định theo chức năng. Discovery có thể biểu hiện qua:
- Nhiều destination IP/port mới trong một cửa sổ ngắn.
- Nhiều kết nối bị deny tới các service khác nhau.
- DNS queries cho nhiều tên service/namespace không liên quan.
- Connection attempts có fan-out cao hoặc thứ tự bất thường.
- Một process không phải service discovery agent bắt đầu tạo lượng lớn outbound sockets.
- Traffic từ workload user-facing tới node/control-plane endpoints.

### 10.2. Phân biệt với hoạt động hợp lệ

Có nhiều hoạt động gây fan-out hợp lệ: service mesh health checks, Kubernetes probes, autoscaler, monitoring, backup, inventory scanner được phê duyệt, deployment rollout và distributed batch jobs. Detection cần loại trừ dựa trên **identity, owner, schedule và approved scope**, không chỉ allow theo source IP.

### 10.3. Logic phát hiện minh họa

```text
For each Pod UID and 5-minute window:
  count distinct destination services
  count distinct destination ports
  count denied connections
  compare with workload baseline and approved dependency map

Raise an investigation signal when:
  fanout is materially above the workload baseline
  AND destinations are not approved
  AND the actor is not an authorized scanner/monitor

Increase severity if:
  targets include control-plane, node, secret, registry, or other-tenant assets
  OR runtime process lineage is unexpected
```

Không dùng một ngưỡng cố định cho mọi namespace. Một ingress controller có fan-out khác một cron worker.

## 11. Kubernetes API activity và identity bất thường

### 11.1. API calls là telemetry di chuyển ngang

Một attacker có thể không cần kernel escape nếu workload identity đã có quyền API rộng. Các hành vi cần theo dõi:

- ServiceAccount gọi verbs/resources không có trong expected role.
- Workload đọc/list nhiều Pods/Secrets/Namespaces ngoài scope.
- Tạo hoặc sửa Pod/Job/DaemonSet/RoleBinding.
- Gọi subresources nhạy cảm như `pods/exec`, `pods/attach`, `pods/portforward` hoặc `pods/ephemeralcontainers`.
- Token requests/audience/identity changes ngoài flow được phê duyệt.
- Request từ namespace hoặc node không phù hợp với ServiceAccount.
- Thay Namespace labels, admission policies, webhook configs, RuntimeClass hoặc Node labels.
- Một principal dùng API vào giờ, cluster hoặc source network chưa từng thấy.

### 11.2. Không đồng nhất API audit với network logs

Network flow có thể chỉ cho biết Pod tới API server IP/port. Kubernetes audit có thể cho biết user/verb/resource/namespace/subresource và response. Runtime/process telemetry có thể cho biết process nào khởi tạo kết nối. Kết hợp cả ba giúp nâng confidence.

### 11.3. Bảng audit fields

| Trường | Ý nghĩa |
|---|---|
| `user.username` | User/ServiceAccount identity được xác thực |
| `user.groups` | Nhóm identity |
| `verb` | get/list/watch/create/update/patch/delete/... |
| `objectRef.resource` | Resource bị truy cập |
| `objectRef.namespace` | Namespace scope |
| `objectRef.subresource` | Ví dụ exec/attach/ephemeralcontainers |
| `sourceIPs` | Nguồn theo API server audit |
| `requestURI` | API path; cần sanitize khi có data nhạy cảm |
| `responseStatus.code` | Kết quả request |
| `userAgent` | Client metadata, không phải identity đáng tin một mình |
| `auditID` | Correlation identifier |

### 11.4. Detection ideas

- ServiceAccount không được phép đọc Secrets nhưng phát sinh `list secrets`: high severity, kiểm role và audit.
- App SA vốn chỉ gọi một API nhưng bắt đầu `create pods` hoặc `create rolebindings`: high severity.
- Một actor thêm ephemeral debug container ngoài incident/change ticket: investigate.
- Pod thường xuyên gọi Kubernetes API dù `automountServiceAccountToken: false` được kỳ vọng: kiểm identity/credential path.
- API request denied liên tục cũng là signal; denied không có nghĩa actor đã thành công.

**Lưu ý:** Không log hoặc xuất nội dung Secret, bearer token hay private key vào SIEM/ticket. Audit policy phải cân bằng forensic value với privacy/data minimization.

## 12. Process lineage và runtime events

### 12.1. Network event cần được gắn với process

Một flow log chỉ có Pod IP có thể không phân biệt app server, sidecar, debug shell hay process mới. Runtime sensor có thể cung cấp:
- PID và parent PID/process lineage.
- Executable path, inode/hash/signature khi có.
- UID/GID, capabilities, namespaces và container ID.
- Exec event/time, cwd và command metadata theo privacy policy.
- File create/rename/permission changes ở đường nhạy cảm.
- Socket open/connect/listen/accept events.
- Process exit, restart, signal và cgroup/container mapping.

### 12.2. Các tín hiệu process bất thường

- App container vốn chỉ chạy một binary nhưng xuất hiện shell/interpreter hoặc package tool không nằm trong image design.
- Process executable chạy từ writable temporary path hoặc volume không expected.
- Parent process chain không phù hợp entrypoint/worker architecture.
- Process UID/capability khác policy.
- Process mở listener hoặc network sockets không thuộc app.
- Một sidecar bắt đầu spawn child processes không có trong behavior contract.
- Process sống lâu sau khi Job hoàn thành hoặc xuất hiện lại sau restart.
- Binary hash/path không khớp image/approved package inventory.

Một shell trong container có thể là hoạt động vận hành hợp lệ nếu có approved debug session; một process lạ có thể là plugin hợp lệ. Đối chiếu audit actor, ticket, image digest, release notes và owner.

### 12.3. Không thu thập command line quá mức

Command-line arguments có thể chứa PII, URL có token, credentials hoặc customer data. Chọn field cần thiết, redaction ở sensor/collector, RBAC chặt và retention phù hợp. Không bật process memory dump hoặc đọc raw environment variables để điều tra mặc định.

## 13. Node, host và container runtime signals

### 13.1. Tín hiệu cấp node

- Kubelet/containerd/CRI-O restart hoặc configuration drift.
- Node CPU/memory/disk/network tăng khác baseline.
- Process/daemon mới chạy ngoài approved package/service inventory.
- Thay đổi kernel modules, BPF programs, sysctl hoặc host firewall ngoài change window.
- Unexpected listening ports trên node.
- Container runtime socket access bất thường.
- Kubelet certificate/identity hoặc node cloud role có hoạt động bất thường.
- Kernel audit/LSM denials tăng hoặc host intrusion alerts.

### 13.2. Phân biệt node agent với workload tenant

CNI, CSI, logging, monitoring, service mesh và security agents có thể cần host-level access. Xác định DaemonSet/host service được phê duyệt, image digest, signer, owner, node scope và update window. Không cho tenant workload dùng host privileges chỉ vì platform agent cần chúng.

### 13.3. Node telemetry có thể thiếu

Nếu sensor chạy trong container trên node bị compromise, attacker có thể tìm cách làm mù sensor hoặc thay log path. Đối với high assurance, cân nhắc node/host-based telemetry, remote write, tamper detection và provider audit. Ghi rõ coverage: node nào có agent, version nào, event nào bị sampling/dropped.

## 14. Phát hiện hoạt động đào tiền mã hóa trái phép

### 14.1. Vì sao crypto mining xuất hiện trong môi trường container?

Workload bị xâm phạm có thể bị lạm dụng CPU/GPU để thực hiện công việc không thuộc business purpose. Kẻ tấn công có thể tận dụng tài nguyên miễn phí, quota yếu, image bị thay hoặc job/plugin được phép chạy arbitrary code. Dấu hiệu thường là **tổ hợp tài nguyên + process + network + identity**, không phải một metric.

### 14.2. Nhóm tín hiệu tài nguyên

- CPU utilization cao và kéo dài so với workload baseline.
- GPU utilization/compute engine usage xuất hiện ở workload không đăng ký GPU.
- CPU throttling, run queue, load average hoặc node pressure thay đổi.
- Memory/cache/network usage khác lịch batch đã biết.
- Pod vượt quota hoặc tạo nhiều replicas/jobs bất thường.
- Tài nguyên tăng trong giờ/namespace không có workload schedule tương ứng.

### 14.3. Nhóm tín hiệu process và image

- Executable/process mới không thuộc image inventory hoặc workload manifest.
- Process chạy trong container không có business need cho compute-intensive tasks.
- File/binary xuất hiện ở writable paths hoặc volume sau runtime.
- Image digest/release provenance thay đổi không theo rollout.
- Một Pod có nhiều child processes hoặc CPU-bound processes không tương ứng job.
- Sidecar/init container hoặc debug container mới xuất hiện ngoài approval.

Không dựa vào tên process để kết luận; tên có thể giả mạo, binary có thể đổi tên, và một số ứng dụng hợp lệ cũng dùng CPU/GPU cao.

### 14.4. Nhóm tín hiệu network

- Outbound connections dài tới endpoint không có trong dependency inventory.
- Egress tới domain/IP/ASN mới, proxy hoặc relay không được duyệt.
- Traffic pattern lặp lại, bytes nhỏ đều đặn hoặc connection duration không phù hợp app.
- DNS queries tới domain reputation xấu theo threat-intel đáng tin.
- Workload dùng port/protocol không thuộc application design.
- Egress bị deny lặp lại sau khi workload bắt đầu tiêu CPU/GPU bất thường.

Một mining-like endpoint reputation chỉ là indicator. Cần kiểm DNS history, TLS/proxy metadata, process identity, image provenance và workload owner.

### 14.5. Mining hợp lệ và false positives

Các workload hợp lệ có thể dùng nhiều compute:
- ML training/inference, video encoding, image processing.
- Cryptographic services, compression, scientific computing.
- Batch analytics, compilation, simulation và data transformation.
- GPU device plugin tests, benchmark được phê duyệt.
- Scheduled jobs có peak resource theo giờ.

Phân biệt bằng **service purpose, job ID, model/run ID, owner, approved schedule, resource requests, node/GPU allocation và release**. Không auto-kill một ML job chỉ vì GPU utilization cao.

### 14.6. Kết hợp signal

```text
Potential unauthorized mining:
  sustained CPU/GPU above service baseline
  AND process/image provenance is unexpected
  AND outbound destination or DNS is unusual
  AND no approved batch/ML/compute job explains the behavior

Raise severity based on:
  sensitive data/namespace criticality
  resource impact and number of affected nodes
  confirmed unauthorized binary/identity
  egress and lateral movement evidence

CPU/GPU alone = capacity/performance alert, not compromise verdict.
```

### 14.7. Không săn tìm bằng cách tự chạy miner

Không tải miner hoặc kết nối mining pool để tái tạo tín hiệu. Dùng synthetic metrics, test events hoặc dữ liệu lab. Khi cần kiểm detector trên hệ thống thật, sử dụng approved simulation framework do SOC/platform phê duyệt, không chạy code đào tiền mã hóa.

## 15. Detection engineering: từ tín hiệu tới cảnh báo có thể xử lý

### 15.1. Một detection tốt có gì?

- **Scope:** cluster/namespace/workload/identity/host rõ.
- **Signal:** trường dữ liệu cụ thể và sensor nguồn.
- **Baseline:** so với workload class và time window.
- **Threshold:** có lý do, được hiệu chỉnh bằng lịch sử.
- **Correlation:** thêm process/image/identity/asset context.
- **Severity:** dựa criticality, confidence và potential impact.
- **False positives:** allowlist có owner, expiry và audit.
- **Response:** playbook rõ, không auto destructive trừ trường hợp được duyệt.
- **Test:** positive/negative fixtures, version và review cadence.

### 15.2. Detection confidence khác severity

- **Confidence:** mức độ chắc chắn event được diễn giải đúng.
- **Severity:** mức tác động nếu giả thuyết đúng.
- **Priority:** urgency xử lý kết hợp confidence, severity, asset criticality và blast radius.

Một event confidence thấp trên namespace chứa dữ liệu nhạy cảm vẫn cần triage nhanh, nhưng không nên ghi thành “confirmed intrusion”. Một alert confidence cao về scanner đã được phê duyệt có thể severity thấp.

### 15.3. Ví dụ detection rule — egress novelty

```text
RULE: workload-new-egress

SCOPE:
  one cluster + namespace + Pod UID

SIGNAL:
  outbound flow to a destination not in approved dependency inventory

CONTEXT:
  DNS/proxy destination is new for this workload
  OR denied-flow attempts exceed workload baseline
  OR process identity is unexpected

SUPPRESS:
  approved rollout window with matching change ID
  approved scanner/monitor identity and exact scope

OUTPUT:
  workload identity, destination, bytes, process (if available),
  first_seen, baseline comparison, sensor coverage, confidence
```

### 15.4. Ví dụ detection rule — lateral movement suspicion

```text
RULE: east-west-fanout-anomaly

WINDOW: 5 minutes per Pod UID

FEATURES:
  distinct internal destination services
  distinct destination ports
  denied connection attempts
  new target namespaces / sensitive service class
  unexpected process lineage

TRIGGER:
  multiple features exceed service-specific baseline
  AND targets are not in approved dependency map

BOOST:
  Kubernetes API activity or node/metadata target
  confirmed unapproved ServiceAccount usage

OUTPUT:
  source Pod UID, SA, owner, destinations, API audit links,
  process evidence, allowed/denied split, confidence
```

### 15.5. Ví dụ detection rule — mining suspicion

```text
RULE: compute-abuse-candidate

WINDOW: sustained 15 minutes, adjusted by workload class

FEATURES:
  CPU/GPU above approved profile
  unknown process or image/runtime drift
  new long-lived outbound destination
  no approved job/model/run ID or schedule

TRIGGER:
  resource anomaly AND at least one independent behavior signal

DO NOT TRIGGER solely on:
  CPU/GPU high
  one rare DNS query
  a single external connection
```

Các khoảng thời gian/threshold ở trên chỉ là ví dụ để viết rule; cần hiệu chỉnh theo workload, sampling, batch schedule và alert latency requirements.

## 16. Correlation và dựng timeline

### 16.1. Chuỗi bằng chứng mẫu

```text
10:02:11Z  Pod UID P-123 starts new child process
10:02:18Z  Process PID 418 opens outbound TCP connection
10:02:19Z  DNS log resolves a previously unseen domain
10:02:22Z  Proxy records sustained upload to external destination
10:03:01Z  Same ServiceAccount performs unexpected API list request
10:04:10Z  CPU rises above workload baseline
10:06:00Z  Node runtime sensor reports new executable in writable path
```

Đây là dữ liệu giả, không phải attack sequence cần thực hiện. Một timeline như vậy nâng confidence vì nhiều sensor độc lập cùng hỗ trợ giả thuyết. Vẫn phải kiểm deployment change, job owner, approved integration, process image and audit identity.

### 16.2. Join keys

- UTC event time + ingest time.
- Cluster, namespace, Pod UID, node.
- Container ID, image digest, process PID/parent PID.
- ServiceAccount, cloud principal, workload owner.
- Source/destination IP/port/protocol, DNS name, proxy host.
- Kubernetes auditID/request identity.
- Release/change ticket, Job ID, incident ID.

### 16.3. Correlation traps

- Pod name giống nhau sau recreation nhưng UID khác.
- Pod IP tái sử dụng sau khi Pod bị xóa.
- NAT/proxy làm flow source thành node/proxy IP.
- Shared ServiceAccount khiến nhiều workloads có cùng identity.
- DNS cache hoặc DoH khiến không có query event.
- Sensor sampling làm bytes/duration khác thực tế.
- Event time và ingest time lệch.
- Một process PID được reuse sau exit.
- Sidecar/proxy tạo connection thay app process.
- Autoscaler/monitoring tạo fan-out bình thường.

### 16.4. Ghi mức độ tin cậy

Báo cáo nên tách:
- **Observed:** điều gì sensor ghi trực tiếp.
- **Inferred:** kết luận suy ra từ nhiều event.
- **Hypothesis:** giải thích đang cần kiểm.
- **Unknown:** sensor/permission/time gap chưa xác minh.

Không biến "process lạ" thành "malware", "outbound bytes" thành "data exfiltration confirmed", hoặc "Pod API request" thành "cluster admin compromise" nếu evidence không đủ.

## 17. Thiết kế pipeline telemetry cho Kubernetes và container runtime

### 17.1. Kiến trúc tham chiếu

```mermaid
flowchart LR
    NODE["Nodes: CNI/eBPF/CRI/runtime sensors"] --> COLLECT["Node-local collectors"]
    K8S["Kubernetes API audit/status"] --> COLLECTOR["Control-plane collector"]
    DNS["DNS / egress proxy / service mesh"] --> COLLECT
    CLOUD["Cloud flow / IAM audit"] --> COLLECTOR
    COLLECT --> BUS["Authenticated event pipeline"]
    COLLECTOR --> BUS
    BUS --> NORM["Normalize, enrich, deduplicate"]
    NORM --> STORE["Hot search + retention archive"]
    NORM --> DETECT["Rules / baselines / correlation"]
    DETECT --> ALERT["Alert queue / case management"]
    ALERT --> SOC["SRE / SOC / workload owner"]
    SOC --> RESP["Approved containment and recovery"]
```

### 17.2. Collector và event pipeline

- Agent trên node cần integrity protection, signed image, least privilege và update/rollback process.
- Agent/DaemonSet có thể cần host visibility; chỉ cấp host mounts/capabilities đúng phần việc, không chia sẻ socket cho tenant.
- Collector xác thực producer, phân biệt cluster/node identity và chặn spoofing event metadata.
- Pipeline dùng TLS/mTLS hoặc cơ chế xác thực tương đương; hạn chế ai có quyền publish event.
- Chuẩn hóa schema version, UTC timestamp, event source và sensor coverage.
- Deduplicate/reconcile sampled events nhưng vẫn giữ raw evidence theo retention policy.
- Queue/buffer có backpressure, disk limits, encryption, retry và dead-letter handling.
- SIEM/indexing access theo RBAC; không cho mọi developer xem toàn bộ network/process logs.
- Remote/immutable storage cho critical audit khi threat model yêu cầu.
- Theo dõi collector health, dropped events, sampling, clock drift và pipeline latency.

### 17.3. Node-local vs remote collection

Node-local collection có thể enrich event với Pod/container metadata nhanh hơn nhưng có rủi ro nếu node bị compromise hoặc agent bị tắt. Remote collection tách quyền lưu trữ và điều tra khỏi node, nhưng cần bảo vệ transport/identity và có thể mất context. Thiết kế kết hợp: collect gần nguồn, authenticate, stream ra hệ thống độc lập và giám sát sensor tampering.

### 17.4. Retention và chi phí

Giữ dữ liệu thô ở độ chi tiết cao rất tốn kém và có thể chứa sensitive metadata. Phân tầng:
- High-value security/audit events: retention dài hơn theo policy.
- Flow summaries: aggregation/retention phù hợp điều tra.
- DNS/proxy/process events: giới hạn theo data classification và privacy.
- Metrics: downsampling sau thời hạn chi tiết.
- Incident evidence: legal hold/retention riêng theo case.
- Sampling phải được ghi rõ; không tuyên bố full visibility khi chỉ lưu sampled flow.

## 18. Chọn sensor: eBPF, CNI, service mesh, EDR và audit

### 18.1. CNI/eBPF flow visibility

CNI có thể ghi flow theo Pod/namespace/identity, verdict và byte counts; một số triển khai dùng eBPF để quan sát/enforce ở kernel. Ưu điểm là có network context gần workload và khả năng quan sát allowed/denied flows. Giới hạn gồm kernel support, CNI version, node coverage, sampling, NAT mapping, encryption và host-level privileges của agent.

Không tự bật một eBPF program ngoài quy trình platform change; eBPF có thể tác động kernel/network và đòi quyền cao.

### 18.2. Service mesh telemetry

Service mesh có thể bổ sung source/destination workload identity, mTLS status, HTTP/gRPC metadata, status code và latency. Nhưng:
- Sidecar/ambient components có thể tạo traffic riêng.
- Traffic ngoài mesh hoặc bypass path không được nhìn thấy như mong đợi.
- TLS passthrough/encrypted traffic giới hạn HTTP visibility.
- Proxy version/config changes có thể tạo false positives.
- Mesh identity không thay Kubernetes API audit hoặc process identity.

### 18.3. Runtime/EDR telemetry

Runtime sensors quan sát process/file/socket/capabilities theo node/container. Đây là nguồn quan trọng để biết process nào tạo network behavior. Tuy nhiên phải kiểm:
- Coverage theo node, runtime và kernel.
- Agent privileges và tamper resistance.
- Process/container identity mapping.
- Event loss/rate limits/overhead.
- Data redaction và privacy.
- False-positive handling và version update.

### 18.4. Kubernetes audit và cloud logs

Audit cho biết API actor/verb/resource/result; cloud logs cho biết identity gọi storage/network/KMS APIs. Hai nguồn này giúp phát hiện lateral movement qua management plane, kể cả khi network traffic đi qua HTTPS hợp lệ. Hạn chế là audit policies có thể không ghi mọi event hoặc có thể sanitize/truncate; cloud principal có thể được chia sẻ nếu workload identity không được tách.

### 18.5. Sensor coverage matrix

| Tín hiệu | Flow/CNI | DNS/proxy | Mesh | Runtime/EDR | K8s audit | Cloud audit |
|---|---:|---:|---:|---:|---:|---:|
| Egress destination | Mạnh | Mạnh | Có | Có process context | Yếu | Một phần |
| DNS novelty | Gián tiếp | Mạnh | Gián tiếp | Có thể | Không | Không |
| Process tạo socket | Hạn chế | Không | Workload identity | Mạnh | Không | Không |
| Lateral service fan-out | Mạnh | Có | Mạnh | Có | Một phần | Một phần |
| API misuse | Không | Không | Không | Một phần | Mạnh | Một phần |
| Cloud data access | Flow-level | Proxy-level | Không | Process context | Không | Mạnh |
| Crypto mining | Resource/flow clues | Domain clues | Một phần | Process/CPU/GPU | Job identity | Cost/compute events |

Không có sensor nào bao trùm toàn bộ threat model; detection tốt thường kết hợp ít nhất hai nguồn độc lập.

## 19. Phát hiện tài nguyên bất thường và quota abuse

### 19.1. Resource metrics theo workload

Theo dõi:
- CPU usage, throttling, throttled periods, run queue/load.
- Memory working set/RSS, OOM kills, page faults.
- GPU utilization/memory/compute process khi platform hỗ trợ.
- Network bytes/packets, connection count và retransmissions.
- Filesystem write/read, ephemeral storage, inode usage.
- Pod restarts, replicas, Jobs, pending queues, scheduling latency.
- Node allocatable pressure và per-namespace quota.

### 19.2. Baseline theo mục đích

Một compiler/build runner có CPU cao trong vài phút là bình thường; một payments API giữ CPU 95% liên tục lúc traffic thấp thì đáng xem xét. ML training có GPU utilization cao nhưng phải gắn với approved model/run ID, namespace, job owner và schedule. Detection phải hiểu **resource request/limit và workload contract**, không chỉ ngưỡng phần trăm.

### 19.3. Đột biến và kéo dài

Dùng kết hợp:
- **Absolute threshold:** vượt ngưỡng bảo vệ node.
- **Relative threshold:** tăng nhiều lần so baseline workload.
- **Duration:** duy trì đủ lâu để bỏ transient spikes.
- **Rate of change:** tăng đột ngột sau deploy hoặc process start.
- **Peer comparison:** khác biệt với workloads cùng class.
- **Business context:** traffic, queue depth, schedule, model/run ID.
- **Independent signals:** process/egress/image/API behavior.

### 19.4. Tín hiệu resource exhaustion không phải mining

CPU/GPU cao có thể do memory leak, infinite loop, traffic spike, bad query, retry storm hoặc legitimate batch. Dùng alert tên trung tính như `compute-abuse-candidate`/`resource-anomaly` trước khi có evidence mining; phân loại incident sau triage.

## 20. Detection rules và query design có thể bảo trì

### 20.1. Không hard-code một threshold toàn cluster

Rule phải được scope theo workload class, namespace, job type và time window. Ví dụ 20 internal destinations có thể bình thường với service mesh gateway nhưng bất thường với một Pod payments API chỉ gọi hai downstream services.

### 20.2. Ví dụ truy vấn pseudocode — egress mới

```sql
-- PSEUDOCODE, field/table names phụ thuộc SIEM/data lake.
SELECT
  cluster, namespace, pod_uid, service_account,
  destination_domain, destination_ip, destination_port,
  COUNT(*) AS connection_count,
  SUM(bytes_out) AS bytes_out,
  MIN(event_time) AS first_seen,
  MAX(event_time) AS last_seen
FROM network_events
WHERE direction = 'egress'
  AND event_time >= NOW() - INTERVAL '15 minutes'
  AND approved_dependency = FALSE
GROUP BY
  cluster, namespace, pod_uid, service_account,
  destination_domain, destination_ip, destination_port
HAVING COUNT(*) >= workload_specific_threshold;
```

Bảng và cú pháp là minh họa; production cần parameterization, time zone, late events, sampling, NAT mapping và workload-specific threshold.

### 20.3. Ví dụ truy vấn pseudocode — API identity

```sql
-- PSEUDOCODE.
SELECT
  cluster, user_name, namespace, verb, resource, subresource,
  COUNT(*) AS request_count,
  COUNT_IF(response_code >= 400) AS denied_or_failed
FROM kubernetes_audit
WHERE event_time >= NOW() - INTERVAL '10 minutes'
  AND (
    resource IN ('secrets', 'roles', 'rolebindings', 'nodes')
    OR subresource IN ('exec', 'attach', 'portforward', 'ephemeralcontainers')
    OR verb IN ('create', 'patch', 'update', 'delete')
  )
GROUP BY cluster, user_name, namespace, verb, resource, subresource;
```

Không phải mọi event trong tập này là độc hại; correlate với RBAC grants, workload purpose, approved automation identity và change ticket.

### 20.4. Ví dụ truy vấn pseudocode — compute anomaly

```text
For each workload class:
  baseline_cpu = rolling_median(cpu_usage, healthy_period)
  baseline_gpu = rolling_median(gpu_usage, healthy_period)

  flag_resource_anomaly when:
    cpu_usage > class_threshold
    OR gpu_usage > class_threshold
    for sustained_window

  elevate only when independent signals exist:
    unknown process / image drift / new egress / missing job owner
```

### 20.5. Rule lifecycle

- Version control rule + test fixtures.
- Review by SOC, SRE và service owner.
- Unit tests positive/negative và regression cases.
- Canary/observe mode trước enforcement.
- Tuning có ticket/owner/expiry; không allowlist vô thời hạn.
- Measure precision, recall proxy, false-positive rate, time-to-detect.
- Re-evaluate sau Kubernetes/CNI/runtime/mesh upgrades.
- Rollback rule change nếu noise hoặc blind spot tăng.
- Document dependencies/sensor coverage and known limitations.

## 21. False positives, suppression và allowlist an toàn

### 21.1. False positives thường gặp

- Autoscaler/health probes/monitoring agents.
- Service mesh proxy updates và certificate rotation.
- New partner API/CDN/registry mirror.
- Batch/backup/ETL/ML workloads.
- Vulnerability scanner/approved penetration test trong scope.
- DNS retry, resolver outage hoặc service discovery churn.
- Rolling deployments, failover, autoscaling và node reschedule.
- Legitimate debugging theo incident ticket.
- Cloud provider control-plane and node maintenance.

### 21.2. Allowlist cần có chủ sở hữu

Một exception tốt chứa:
- Exact workload identity/namespace/cluster.
- Destination/service/process identity hoặc approved job type.
- Business purpose/change/incident ID.
- Source owner và approver.
- Start/end UTC, expiry và review cadence.
- Giới hạn port/protocol/rate/volume.
- Điều kiện thu hồi và audit.
- Positive/negative test sau thay đổi.

Không allowlist toàn bộ subnet/IP range chỉ vì một endpoint hợp lệ; không allow process name như `python`/`java` một cách rộng; không suppress mọi event từ namespace critical.

### 21.3. Suppression khác triage closure

Suppression ngăn lặp alert theo rule/scope; closure là kết quả điều tra case cụ thể. Một alert được suppress hôm nay vẫn có thể chứa evidence trong incident khác. Giữ raw events và suppression audit theo policy.

### 21.4. Theo dõi chất lượng detector

| Metric | Câu hỏi |
|---|---|
| Alert volume | Rule tạo bao nhiêu alert theo ngày/namespace? |
| True-positive rate | Bao nhiêu alert thành incident xác nhận? |
| False-positive rate | Bao nhiêu alert được giải thích bằng change/expected behavior? |
| Time to detect | Từ event đầu đến alert mất bao lâu? |
| Time to triage | SOC/SRE xác định owner và scope trong bao lâu? |
| Coverage | Bao nhiêu nodes/workloads có sensor đầy đủ? |
| Event loss | Có bao nhiêu event bị drop/sample/late? |
| Suppression age | Exception nào tồn tại quá hạn? |
| Rule drift | Rule nào chưa test sau upgrade? |

## 22. Bảo vệ telemetry: hệ thống giám sát cũng là tài sản

### 22.1. Rủi ro với sensor và pipeline

- Attacker hoặc workload có quyền cao tắt/kill agent, làm collector mất kết nối hoặc sửa config.
- Event metadata bị giả mạo qua labels/annotations không đáng tin.
- Logs bị xóa, retention bị giảm hoặc người có quyền sửa index.
- Shared SIEM credentials bị lạm dụng để publish/erase evidence.
- Process arguments/DNS/proxy logs vô tình chứa secrets hoặc PII.
- Clock drift làm sai timeline.
- Sampling/queue overload khiến critical events mất.
- Detection rule hoặc allowlist bị sửa trái change control.

### 22.2. Kiểm soát cần có

- Authenticate collectors/producers và protect node identities.
- Remote-write security logs tới domain tách khỏi workload nodes.
- Audit ai thay rules, suppression, retention và access.
- Alert khi sensor heartbeat, dropped events hoặc queue lag vượt ngưỡng.
- Integrity-protect agent config và version; chỉ platform owner được deploy.
- RBAC theo role/tenant; sanitize sensitive values.
- Encrypt transport/storage, rotate credentials.
- Dùng immutable retention/legal hold khi incident cần.
- Version-control detection logic và review changes.
- Kiểm health của pipeline như một service critical.

### 22.3. Sensor outage phải tạo signal

Nếu một node không gửi runtime events trong khi các node cùng pool vẫn bình thường, tạo alert về **telemetry gap**. Đừng diễn giải “không thấy process lạ” là “không có process lạ”. Dashboard nên hiển thị coverage, last event, agent version, sampling và missing nodes.

### 22.4. Tách quyền vận hành và quyền điều tra

- Node/platform operator quản lý agent lifecycle.
- SOC analyst tìm kiếm, tạo case và bảo toàn evidence.
- SIEM admin quản lý index/retention theo dual control.
- Workload owner xác nhận business behavior/change.
- Incident commander phê duyệt containment.
- Auditor có read-only access vào evidence đã được bảo vệ.

Không để một workload hoặc một admin identity vừa có quyền tạo event, xóa log và tự đóng alert mà không có audit.

## 23. Privacy, data minimization và quyền truy cập

Network/process telemetry có thể tiết lộ hành vi người dùng, tên miền, URL, customer IDs, command arguments hoặc dữ liệu nhạy cảm. Trước khi thu thập:

- Xác định mục đích security và trường dữ liệu tối thiểu.
- Redact tokens/passwords/query strings và payload.
- Phân loại data, retention, region và legal basis theo tổ chức.
- Giới hạn analyst access theo need-to-know.
- Log mọi truy cập/export/search nhạy cảm.
- Có quy trình legal hold/incident evidence.
- Tránh dump memory, environment variables hoặc request bodies trừ khi IR/legal phê duyệt rõ.
- Dùng pseudonymous tenant/workload IDs trong dashboard tổng hợp khi không cần tên người dùng.
- Kiểm tra vendor/SaaS telemetry processors, data residency và retention terms.

### 23.1. Process command line và URL có thể chứa secrets

Ví dụ command line có thể chứa query parameters, credentials hoặc object storage signed URL. Chỉ thu metadata cần thiết (process path/hash/parent/UID, socket event, redacted args) và không đưa raw command line vào mọi alert. Nếu cần evidence chi tiết, giới hạn access, thời gian lưu và phê duyệt.

### 23.2. DNS/proxy data có thể nhạy cảm

Domain/subdomain đôi khi chứa account IDs, user IDs hoặc workflow names. Proxy URLs có thể chứa query strings. Xây redaction ở collector trước khi index; giữ raw evidence theo case-specific legal hold khi cần, không mặc định lưu payload toàn bộ.

## 24. Severity, confidence và alert routing

### 24.1. Ba khái niệm không được trộn

- **Confidence:** mức độ chắc chắn event được diễn giải đúng.
- **Severity:** mức tác động nếu giả thuyết đúng.
- **Priority:** urgency xử lý, kết hợp confidence, severity, asset criticality, blast radius và response SLA.

Một event confidence thấp trên namespace chứa dữ liệu nhạy cảm vẫn cần triage nhanh, nhưng không nên ghi “confirmed intrusion”. Một alert confidence cao về scanner đã được phê duyệt có thể severity thấp.

### 24.2. Mức severity tham khảo

| Mức | Ví dụ | Hành động |
|---|---|---|
| Critical | Evidence rõ về unauthorized access tới control-plane/tenant data; active mining gây ảnh hưởng node pool critical | Incident commander/SOC/platform ngay |
| High | Workload critical có egress mới + process lạ + API activity bất thường | Triage khẩn, chuẩn bị containment |
| Medium | Egress novelty hoặc fan-out vượt baseline nhưng chưa có independent evidence | Owner/SRE xác minh trong SLA |
| Low/Info | Single rare DNS event, known scan hoặc resource spike có giải thích một phần | Observe/tune, giữ evidence |

Severity thực tế theo organizational incident policy; không tự đổi thành Critical chỉ từ domain reputation hoặc CPU cao.

### 24.3. Alert routing theo owner

- **SOC:** triage identity/network/runtime signals, correlate incidents.
- **Platform SRE:** node/CRI/CNI/RuntimeClass/NetworkPolicy, capacity.
- **Workload owner:** business dependency, deployment/job schedule, app behavior.
- **Cloud/IAM team:** metadata, storage, KMS, principal audit.
- **Network team:** egress gateway, DNS, VPC/flow logs.
- **Registry/CI owner:** image provenance, signer, artifact revoke.
- **Incident commander/legal/privacy:** impact, containment, notification và retention.

### 24.4. Alert payload tối thiểu

Một alert hữu ích phải có:
- Cluster, namespace, workload owner, Pod UID và node.
- ServiceAccount/cloud principal.
- Event/ingest UTC, sensor và rule version.
- Destination/process/image digest khi có.
- Baseline comparison và approved dependency status.
- Allowed/denied split, bytes/duration và API audit link.
- Confidence, severity, known sensor gaps.
- Change ticket/schedule/exception để xác minh.
- Next action được đề xuất và người nhận.

Không gửi raw Secret, bearer token, customer payload hay full URL có query parameters trong notification.

## 25. Investigation workflow: từ alert tới kết luận

### 25.1. Bước 1 — Xác thực alert

- Kiểm sensor/source, event time và ingest time.
- Kiểm sensor coverage, sampling, clock drift.
- Kiểm Pod UID/namespace/cluster/node.
- Kiểm deployment/Job/rollout/change window.
- Kiểm rule version, threshold, allowlist và suppression.
- Kiểm event có thể là retry, health probe, autoscaler hoặc scanner được duyệt không.

### 25.2. Bước 2 — Dựng context workload

- Owner, business function và expected dependencies.
- Image digest, signer/provenance, SBOM/CVE state.
- ServiceAccount/cloud identity và RBAC.
- Runtime class, securityContext, mounts, capabilities.
- NetworkPolicy, egress proxy, service mesh identity.
- Resource requests/limits, job schedule, CPU/GPU profile.
- Sidecars/init/ephemeral containers và recent API changes.

### 25.3. Bước 3 — Correlate signals

- Network flow: source/destination/direction/bytes/verdict.
- DNS/proxy/TLS: name, resolver, host, cert metadata.
- Runtime: process lineage, file events, socket owner.
- Kubernetes audit: identity/verb/resource/subresource/result.
- Cloud audit: principal/API/resource/result.
- Metrics: CPU/GPU/memory/network and baseline deviation.
- Registry/CI: image digest and release change.

### 25.4. Bước 4 — Scope blast radius

- Pod/containers/sidecars/init/ephemeral containers liên quan.
- ReplicaSet/Deployment/Job/DaemonSet và nodes.
- Same ServiceAccount hoặc shared cloud identity.
- Shared volumes, caches, secrets, data stores.
- Other namespaces/tenants reachable by network/API.
- Similar destinations/process/image digests trên cluster khác.
- Registry artifacts và CI runners dùng cùng credentials.

### 25.5. Bước 5 — Kết luận evidence

Ghi ba nhóm:

- **Confirmed:** có log/audit/telemetry trực tiếp hỗ trợ.
- **Suspected:** nhiều tín hiệu phù hợp nhưng còn giải thích hợp lệ chưa loại trừ.
- **Unknown:** thiếu sensor/identity/retention hoặc permission để xác minh.

Không cần chờ mọi unknown mới hành động nếu impact nghiêm trọng; nhưng containment phải nêu rõ lý do và scope.

### 25.6. Điều tra mining candidate

1. Xác minh job owner, business purpose, schedule và model/run ID.
2. So CPU/GPU theo workload class và request/limit.
3. Kiểm process lineage, image digest và runtime file changes.
4. Correlate DNS/proxy/flow destinations với approved egress inventory.
5. Kiểm cloud compute/GPU billing và resource allocation.
6. Tìm các Pods/Jobs khác cùng image, ServiceAccount, node hoặc destination.
7. Xác minh có persistence/rollout change hoặc unauthorized job creation không.
8. Không kết luận mining chỉ từ CPU/GPU; cần process/network/identity evidence độc lập.

### 25.7. Điều tra lateral movement candidate

1. Xác định source Pod UID, ServiceAccount và process/socket owner.
2. Xác định target service, namespace, node hoặc API resource.
3. Kiểm flow verdict và NetworkPolicy/CNI enforcement.
4. Kiểm target logs: request có thành công, auth principal là ai?
5. Kiểm Kubernetes audit/cloud IAM audit cho action và result.
6. Kiểm source identity có quyền hợp lệ hay credential bị dùng sai.
7. Kiểm target data access, shared secrets và subsequent activity.
8. Xác định node/host compromise chỉ khi có bằng chứng tương ứng.

## 26. Containment: hạn chế tác động mà không phá evidence

### 26.1. Quy tắc trước khi hành động

Containment có thể gây outage, làm mất volatile evidence hoặc khiến attacker đổi hành vi. Chỉ hành động theo IR/change authority; ghi approver, thời điểm, target, expected impact và rollback. Trong lab, chỉ viết runbook hoặc thao tác trên dummy namespace.

### 26.2. Các lựa chọn containment theo phạm vi

| Hành động | Khi nào cân nhắc | Rủi ro/cần xác minh |
|---|---|---|
| Block exact egress destination | Destination được xác minh độc hại hoặc không được phép | Shared endpoint/CDN có thể ảnh hưởng traffic hợp lệ |
| Apply temporary deny policy to Pod/namespace | Cần chặn lateral traffic | Có thể ngắt dependencies/business service |
| Quarantine workload via approved controller | Workload bị nghi compromise | Preserve evidence, replica availability |
| Scale/disable Job | Unauthorized batch/mining suspected | Job data/state và retry behavior |
| Revoke ServiceAccount/cloud token | Identity compromise evidence | Ảnh hưởng workloads share identity; cần scoped identity |
| Revoke registry credentials/signer | Supply-chain/credential compromise | CI/CD releases có thể bị dừng |
| Isolate node | Indicators node/runtime compromise | Pod eviction, capacity/HA and forensic evidence |
| Disable affected image rollout | Image digest/provenance compromised | Existing Pods không tự biến mất; cần runtime action |
| Preserve Pod/VM/node snapshot | Forensics cần thiết | Data sensitivity, encryption, legal retention |

### 26.3. Không dùng containment quá rộng theo mặc định

- Không block toàn Internet cho mọi namespace vì một Pod có egress lạ.
- Không drain toàn bộ cluster khi chưa có evidence node-level.
- Không delete Pods/Jobs trước khi capture metadata/evidence cần thiết.
- Không cấp cluster-admin để SOC “điều tra nhanh”.
- Không dump Secrets/memory/command lines vào chat hoặc ticket.
- Không xóa logs hay tắt sensor để giảm noise.

### 26.4. Containment cho mining candidate

Nếu có process/resource/egress evidence phù hợp:
1. Xác minh job owner/schedule và compute authorization.
2. Ghi Pod UID, node, image digest, process/network/metrics.
3. Nếu chưa được phép, dừng/đóng job qua workload owner/IR-approved path.
4. Cô lập egress exact scope và revoke credentials bị ảnh hưởng.
5. Kiểm các Pods/Jobs khác dùng cùng image/SA/node.
6. Giữ evidence và xác định source image/code.
7. Rebuild từ trusted source, redeploy bằng digest approved.
8. Theo dõi CPU/GPU/network sau containment.

### 26.5. Containment cho lateral movement

- Chặn đường tới target nhạy cảm theo identity/service/port hẹp.
- Revoke identity token/credentials theo scope.
- Kiểm API audit để biết hành động thành công hay bị deny.
- Kiểm target service logs/data audit.
- Kiểm shared ServiceAccount và RoleBindings.
- Xác định có node/host compromise evidence hay chỉ Pod/identity compromise.
- Không mở NetworkPolicy trở lại trước khi test positive/negative.

## 27. Eradication, recovery và xác nhận sạch

### 27.1. Xóa nguyên nhân, không chỉ xóa process

Sau khi containment, cần xác định và loại bỏ nguồn gốc:
- Vulnerable application/dependency hoặc exposed endpoint.
- Image digest không tin cậy hoặc CI/CD artifact bị thay.
- ServiceAccount/Cloud IAM quá rộng hoặc credential bị lộ.
- NetworkPolicy/egress rule sai.
- Runtime/Node agent/DaemonSet không được phê duyệt.
- Job/sidecar/ephemeral debug process trái change.
- Detection gap hoặc telemetry tampering.

Không chỉ kill process rồi đưa workload trở lại cùng image/credential/policy dễ bị lạm dụng.

### 27.2. Rebuild và redeploy

- Build từ source/commit đã review, builder identity đáng tin.
- Pin base images và dependency versions; quét lại SBOM/CVE.
- Ký image theo digest mới, giữ provenance/attestation.
- Promote qua registry/release gate được phê duyệt.
- Deploy canary với NetworkPolicy/ServiceAccount/runtime controls đúng.
- Xác nhận Pod UID, imageID, process tree và dependency map sau rollout.
- Thu hồi image/digest cũ theo quy trình; không xóa evidence cần thiết.
- Nếu credential bị ảnh hưởng, rotate/revoke theo scope và xác nhận không còn workload dùng token cũ.

### 27.3. Xác nhận khôi phục

Một workload được coi là phục hồi khi:
- Service health/SLO trở lại.
- Image digest và runtime identity đúng release.
- CPU/GPU/network behavior quay về baseline hợp lý.
- Destination/identity bất thường không còn hoặc có owner-approved explanation.
- Kubernetes/cloud audit không còn hành vi bất thường.
- Sensors hoạt động, coverage/event loss trong ngưỡng.
- Secrets/credentials bị nghi compromise đã được xử lý.
- Negative tests tiếp tục deny đường không được phép.
- Owner và incident commander xác nhận residual risk.

### 27.4. Không coi một cửa sổ yên lặng là bằng chứng tuyệt đối

Attacker có thể ngừng hoạt động, sensor có thể thiếu event hoặc traffic có thể chuyển sang một đường khác. Recovery cần nhiều nguồn, thời gian quan sát theo risk và re-evaluation sau khi workload scale/rollout.

## 28. Post-incident review và cải tiến

### 28.1. Câu hỏi cần trả lời

1. Initial access/trigger đã biết hay chưa?
2. Detection nào phát hiện đầu tiên và telemetry nào hỗ trợ?
3. Có bao nhiêu thời gian giữa event đầu, alert, triage và containment?
4. Sensor nào thiếu, event nào bị drop/sample hoặc không map được identity?
5. Workload có quyền/egress/API nào vượt nhu cầu?
6. Có image/provenance, secrets, runtime configuration hoặc registry issues?
7. Blast radius thực tế và các tenants/targets bị ảnh hưởng?
8. False positives hoặc suppression nào che khuất signal?
9. Containment có tạo outage hoặc phá evidence không?
10. Positive/negative tests nào chứng minh remediation?
11. Những action nào cần owner, due date và verification?
12. Có cần thay đổi risk tier, baseline hoặc ADR không?

### 28.2. Blameless nhưng có accountability

Mục tiêu là hiểu điều kiện hệ thống khiến hành vi xảy ra hoặc không bị phát hiện. Mỗi corrective action vẫn phải có owner, due date, severity, evidence hoàn thành và reviewer. Không đổ lỗi cho người on-call vì một rule thiếu context; cũng không bỏ qua việc quyền/exception bị cấp quá rộng.

### 28.3. Action items có thể đo

| Finding | Action | Success evidence |
|---|---|---|
| Shared ServiceAccount across services | Split identities and least privilege | RBAC diff + API audit tests |
| Unapproved egress | Default-deny and scoped allow | Positive/negative flow tests |
| Runtime sensor missing on node pool | Deploy supported agent via change | Coverage dashboard and heartbeat |
| CPU alert too noisy | Add workload-class baseline and independent signals | Precision/alert volume trend |
| Mining candidate lacked process context | Add runtime process/socket telemetry | Correlation test fixture |
| SIEM retention too short | Extend scoped security event retention | Retention policy and audit |
| Credentials reused by jobs | Short-lived per-job identity | IAM audit and revocation test |

### 28.4. Retest sau thay đổi

Một rule mới không được coi là hoàn tất nếu chỉ compile. Test fixture positive, negative, false positive, event late/missing, Pod restart, IP reuse, sensor outage và suppression expiry. Lưu rule version/hash và kết quả regression.

## 29. Metrics cho runtime detection và incident response

### 29.1. Security coverage metrics

- % nodes có runtime/network sensor healthy.
- % workloads có owner, namespace, Pod UID và ServiceAccount mapping.
- % critical services có dependency map/egress owner.
- % clusters có Kubernetes audit coverage theo policy.
- % cloud principals có workload mapping.
- % alerts có process/image/identity context.
- % network paths có allow/deny policy và test.
- Sensor dropped events, sampling rate và pipeline latency.

### 29.2. Detection/response metrics

| Metric | Định nghĩa gợi ý |
|---|---|
| MTTD | Thời gian từ event đầu có evidence đến detection |
| MTTA | Thời gian từ alert tới analyst acknowledgement |
| MTTI | Thời gian tới incident classification |
| MTTC | Thời gian tới containment được phê duyệt |
| MTTR | Thời gian khôi phục theo định nghĩa tổ chức |
| False-positive rate | Alert không phải threat sau điều tra / tổng alert đã review |
| Detection coverage | Tỷ lệ kịch bản ưu tiên có rule + telemetry test |
| Sensor availability | Thời gian sensor/pipeline healthy |
| Reopen rate | Case đóng nhưng tái mở do cùng root cause |
| Exception age | Tuổi của suppression/allowlist/temporary policy |

Định nghĩa metrics phải thống nhất event-time/ingest-time và cách tính pause/escalation; không so MTTD giữa các teams với cách đo khác nhau.

### 29.3. Đừng tối ưu một chỉ số làm hại chỉ số khác

Giảm alert volume bằng cách suppress toàn namespace có thể khiến false negatives tăng. Giảm MTTC bằng cách auto-delete mọi Pod có CPU cao có thể gây outage và phá evidence. Mỗi metric phải đi cùng guardrail về chất lượng, availability và auditability.

## 30. Playbook mẫu cho ba nhóm phát hiện

### 30.1. Playbook A — Kết nối egress lạ

**Trigger:** Pod UID tạo egress tới destination không nằm trong approved dependency map.

1. Gắn Pod UID, namespace, node, owner, SA, image digest và timestamp.
2. Kiểm DNS/proxy/flow details, direction, bytes, duration và verdict.
3. Correlate process/socket owner nếu sensor hỗ trợ.
4. Kiểm release/change/partner dependency và destination ownership.
5. Xác định data classification và endpoint có quyền truy cập gì.
6. Nếu confirmed unauthorized, request exact egress block hoặc isolate workload theo IR.
7. Preserve evidence, kiểm các Pods dùng cùng image/SA.
8. Rebuild/rotate credential nếu cần, verify positive/negative egress tests.

**Không tự block toàn bộ external traffic** nếu chỉ có một destination chưa xác minh.

### 30.2. Playbook B — Lateral movement suspicion

**Trigger:** workload có fan-out east-west/API activity vượt baseline, đặc biệt target là control-plane/node/tenant khác.

1. Xác định source identity và process.
2. Liệt kê destinations/ports/namespaces/API resources.
3. Kiểm allowed/denied flows và audit response.
4. Kiểm source/target ServiceAccounts, RoleBindings và cloud IAM.
5. Xác định request thành công hay bị deny.
6. Scope target data/service/other workloads.
7. Cô lập identity/path chính xác, preserve logs.
8. Review shared credentials và admission/runtime policy.
9. Re-test allowed service paths và denied cross-tenant paths.

### 30.3. Playbook C — Unauthorized mining candidate

**Trigger:** CPU/GPU anomaly kéo dài cộng process/image/network signal độc lập, không có approved compute job.

1. Xác nhận workload owner, job ID, schedule và resource purpose.
2. Ghi metrics, process lineage, image digest và node/GPU allocation.
3. Kiểm DNS/egress/proxy và destination reputation/source.
4. Kiểm Job/Pod creation audit, SA/IAM, recent deployment và writable paths.
5. Phân biệt ML/batch/cryptographic workloads hợp lệ.
6. Nếu không được phê duyệt, dừng job/cô lập egress qua IR-approved action.
7. Kiểm các Pods/Jobs khác có cùng artifact/identity.
8. Rebuild image, rotate credentials nếu evidence yêu cầu.
9. Verify resource/network baseline, alert quality và exception expiry.

### 30.4. Decision tree: có nên containment ngay?

```mermaid
flowchart TD
    A["Alert: unusual connection / lateral / compute"] --> B{"Is sensor data reliable and identity mapped?"}
    B -->|"No"| C["Raise confidence gap; collect more telemetry"]
    B -->|"Yes"| D{"Independent signals and critical asset impact?"}
    D -->|"No"| E["Owner validation, baseline/change review"]
    D -->|"Yes"| F{"Active access/resource harm confirmed or high risk?"}
    F -->|"No"| G["Preserve evidence; prepare scoped controls"]
    F -->|"Yes"| H["IR-approved scoped containment"]
    H --> I["Scope blast radius and preserve logs"]
    G --> I
    C --> I
    E --> I
    I --> J["Eradicate, recover, test, post-incident review"]
```

Đây là hướng dẫn suy luận, không thay thế incident severity matrix và emergency authority của tổ chức.

## 31. Lab 1 — Lập inventory telemetry và đánh giá sensor coverage

### 31.1. Mục tiêu

Xác định nguồn dữ liệu nào có thể chứng minh egress, lateral movement và mining signals; ghi rõ phần nào **không nhìn thấy**. Lab tabletop, không cài agent hay thay đổi cluster.

### 31.2. Kiến trúc giả định

```text
Cluster: prod-lab
Namespaces:
  payments
  image-processing
  sandbox-jobs

Sensors:
  CNI flow logs: all worker nodes, 5-minute aggregation
  DNS resolver logs: shared resolver, client Pod IP partially mapped
  Egress proxy: only workloads configured to use proxy
  Service mesh: payments namespace only
  Kubernetes audit: metadata and response status, no request bodies
  Runtime EDR: 80% of nodes, missing one GPU node pool
  Cloud flow logs: sampled
  Cloud IAM audit: enabled for storage/KMS
  Metrics: CPU/memory all namespaces, GPU only in image-processing
```

### 31.3. Nhiệm vụ

1. Liệt kê nguồn có thể xác định destination IP/port.
2. Liệt kê nguồn có thể xác định DNS domain.
3. Nguồn nào map được process tới socket?
4. Nguồn nào cho biết API actor/verb/resource?
5. Có thể kết luận mọi egress đều đi qua proxy không? Không, chỉ workloads configured.
6. Runtime EDR thiếu GPU node có tạo blind spot nào?
7. Cloud flow logs sampled có thể bỏ lỡ event ngắn không? Có.
8. Shared DNS resolver partial mapping có thể gán nhầm Pod không?
9. Khi một sensor ngừng gửi dữ liệu, cần loại alert nào?
10. Những event nào có privacy risk cao và cần redaction?

### 31.4. Coverage matrix nộp bài

| Detection objective | Required telemetry | Available? | Gap/owner |
|---|---|---|---|
| New egress destination | CNI/cloud flow + Pod UID | Partial/Yes/No | |
| New domain | DNS/proxy with client mapping | Partial/Yes/No | |
| East-west fan-out | CNI/mesh service identity | Partial/Yes/No | |
| API lateral movement | Kubernetes audit | Partial/Yes/No | |
| Process-created connection | Runtime socket/process events | Partial/Yes/No | |
| Mining resource anomaly | CPU/GPU metrics | Partial/Yes/No | |
| Mining process provenance | Runtime EDR/image inventory | Partial/Yes/No | |
| Cloud data access | Cloud IAM/storage audit | Partial/Yes/No | |
| Sensor tampering/outage | Agent heartbeat/pipeline health | Partial/Yes/No | |

### 31.5. Tiêu chí đạt

Nêu đúng ít nhất năm sensor gaps, có owner và kế hoạch khắc phục; không tuyên bố “full coverage” nếu EDR/flow sampling hoặc DNS mapping còn thiếu.

## 32. Lab 2 — Xây baseline cho ba workload và xử lý thay đổi hợp lệ

### 32.1. Dữ liệu synthetic 7 ngày

| Workload | Dependency bình thường | CPU/GPU bình thường | Lịch |
|---|---|---|---|
| payments-api | gateway, payments-db, payment-provider, telemetry | CPU 10–35%, GPU none | 24/7 |
| image-worker | queue, object-store, telemetry | CPU 20–70%, GPU none | Theo queue |
| model-trainer | object-store, approved model registry, telemetry | CPU 20–80%, GPU 50–95% | 02:00–06:00, weekdays |

### 32.2. Event ngày 8

- payments-api bắt đầu egress tới `new-partner.example` sau release có ticket `CHG-100`.
- image-worker gọi thêm object-store endpoint mới do regional failover, có cloud change record.
- model-trainer dùng GPU 90% lúc 03:00 và có model run ID được duyệt.
- payments-api có CPU 92% lúc 14:00, traffic request bình thường, process inventory chưa được kiểm.
- image-worker hỏi DNS 200 tên khác nhau trong 2 phút, không có deployment/job change.

### 32.3. Phân loại

| Event | Initial assessment | Next evidence |
|---|---|---|
| Partner domain + approved change | Likely expected, still verify | Owner, cert, destination and release |
| Regional object-store failover | Likely expected | Cloud change, endpoint ownership, flow |
| Model-trainer GPU 90% during approved run | Expected candidate | Run ID, model, node/GPU allocation |
| payments-api CPU 92% without process context | Resource anomaly | Process, request latency, logs, egress |
| image-worker 200 new DNS names | High-interest discovery signal | Query names, process lineage, job config |

### 32.4. Nhiệm vụ

1. Viết baseline dependencies cho mỗi workload.
2. Xác định event nào cần suppression tạm thời, event nào không.
3. Nếu thêm partner domain vào allowlist, trường nào phải ghi? Owner, purpose, change ID, exact scope, expiry.
4. Vì sao không allowlist toàn bộ external domain suffix?
5. Nếu model-trainer chạy ngoài lịch, có chắc mining không? Không, cần job owner/run ID.
6. Nếu DNS spike do resolver retry, cần kiểm sensor/query context gì?
7. Baseline nào cần tách theo release version?
8. Khi nào rebaseline phải có approval?

### 32.5. Tiêu chí đạt

Mỗi workload có baseline riêng, ít nhất hai false positives được xử lý bằng context; không auto-allow tất cả event mới.

## 33. Lab 3 — Triage kết nối egress lạ bằng flow, DNS và process evidence

### 33.1. Dữ liệu giả

```text
Event A:
  Pod UID: P-A1, namespace payments, SA payments-runtime
  Destination: 203.0.113.40:443, domain api.partner.example
  Bytes out: 12 KB, bytes in: 8 KB
  DNS: first seen for this release
  Process: /app/server
  Change: approved CHG-100 for partner integration

Event B:
  Pod UID: P-B7, namespace image-processing, SA image-worker
  Destination: 198.51.100.55:443, domain unknown.example
  Bytes out: 85 MB over 20 minutes
  DNS: not in dependency inventory
  Process: unknown child process under worker entrypoint
  Change: none found

Event C:
  Pod UID: P-C2, namespace sandbox-jobs
  Destination: 192.0.2.25:443
  Flow: denied repeatedly by egress policy
  Process: approved job process
  Job: retry behavior changed in latest release
```

Địa chỉ IP thuộc TEST-NET dùng cho tài liệu; domain/identity là dữ liệu giả.

### 33.2. Nhiệm vụ

1. Phân loại A/B/C theo confidence và severity, không kết luận chỉ từ destination.
2. Event A có thể đóng ngay không? Cần xác minh partner endpoint, TLS/proxy identity, approved release và owner.
3. Event B có những independent signals nào? Destination mới, outbound volume lớn, process lạ, không có change.
4. Event B đã chứng minh data exfiltration chưa? Chưa, cần xác định dữ liệu/target/auth/access.
5. Event C có thể là probing không? Có thể, nhưng release retry behavior là giả thuyết cần test.
6. Nguồn nào map process B tới socket?
7. Nếu NAT làm source IP thành node IP, cần join key nào?
8. Có nên block toàn egress của namespace image-processing không? Không mặc định; cần scoped action.

### 33.3. Kết quả nộp

```text
Event ID:
Pod UID / namespace / SA / node:
Destination / domain / port:
Process / image digest:
Bytes and duration:
DNS / proxy / flow evidence:
Approved dependency/change:
Confidence:
Severity:
Confirmed / suspected / unknown:
Next action and owner:
```

### 33.4. Tiêu chí đạt

Event B được escalated để điều tra vì có nhiều tín hiệu độc lập; A được xác minh theo change; C được phân biệt retry misconfiguration với discovery. Không khẳng định exfiltration nếu chưa có evidence dữ liệu.

## 34. Lab 4 — Điều tra nghi vấn di chuyển ngang qua network và Kubernetes API

### 34.1. Timeline synthetic

```text
10:00 Pod payments-api P-123 healthy.
10:02 P-123 opens new connections to 6 internal services.
10:03 CNI logs show 3 allowed and 8 denied flows.
10:04 Same ServiceAccount makes an unexpected list request to a resource.
10:05 API audit shows request was denied (403).
10:06 Process telemetry maps connections to a newly spawned helper process.
10:07 Target service logs show no successful authentication.
```

### 34.2. Nhiệm vụ

1. Đây có phải lateral movement confirmed không? Có dấu hiệu discovery/lateral attempt, nhưng target auth denied.
2. Điều gì đã thành công? Kết nối được phép tới ba services; cần xác minh app-level requests.
3. API request denied có cần triage không? Có, nhưng không phải successful access.
4. Cần kiểm Role/RoleBinding và ServiceAccount nào?
5. Nếu source Pod có SA dùng chung với 10 workloads, blast radius mở rộng thế nào?
6. Process helper có thuộc image digest/entrypoint approved không?
7. Có cần node isolation ngay không? Chỉ khi evidence/indicators node compromise hoặc risk đủ cao.
8. Cần positive control gì để chứng minh policy vẫn cho phép approved dependencies?

### 34.3. API audit fields cần ghi

- user.username và groups.
- verb/resource/namespace/subresource.
- sourceIPs, response code, auditID, event time.
- source Pod UID/ServiceAccount mapping.
- Role/RoleBinding snapshot và change history.
- Target service authentication logs.

Không lưu request bodies chứa Secret/token. Trong bài tập, dùng dữ liệu giả.

### 34.4. Phản ứng theo evidence

- Nếu chỉ denied attempts: preserve, xác minh source process và RBAC, có thể apply temporary scoped block theo policy.
- Nếu successful access vào target: mở rộng scope, revoke identity, điều tra target data access.
- Nếu node/kernel signals cũng bất thường: escalate platform/host investigation.
- Nếu helper là approved release component: ghi exception/owner và tune detection có hạn.

**Tiêu chí đạt:** phân biệt attempted movement với successful access; không suy host escape từ Pod-to-Pod flow.

## 35. Lab 5 — Phân biệt mining trái phép với batch/ML workload hợp lệ

### 35.1. Dữ liệu synthetic

| Workload | CPU/GPU | Process/image | Network | Job context |
|---|---|---|---|---|
| A: model-trainer | GPU 92% trong 02:00–04:00 | Approved trainer image/digest | Model registry + object store | Approved model run ID |
| B: payments-api | CPU 88% trong 45 phút | New child process không có trong image inventory | Egress tới destination mới | Không có batch/job record |
| C: nightly-report | CPU 95% trong 02:00–03:00 | Approved report binary | Database + object store | Scheduled run đúng owner |
| D: image-worker | CPU 70%, GPU none | Unknown executable trong writable path | Long-lived egress tới host chưa biết | Không có release/job change |
| E: build-runner | CPU spike 10 phút | Approved compiler process | Internal artifact registry | Job ID và quota hợp lệ |

### 35.2. Nhiệm vụ phân loại

1. Workload A có phải mining không? Không thể kết luận; có approved run và dependencies phù hợp.
2. Workload B có đáng điều tra không? Có; CPU kéo dài + process mới + egress mới + không có job context.
3. Workload C có cần kill vì CPU 95% không? Không; lịch và process hợp lệ, vẫn kiểm node pressure.
4. Workload D có đủ bằng chứng mining không? Chưa; nhưng có nhiều independent indicators nên High-priority investigation.
5. Workload E có thể là false positive do build workload? Có; đối chiếu job ID/quota.
6. Nếu A chạy ngoài schedule, cần kiểm owner/model run/queue và change.
7. Nếu B chỉ có CPU cao mà không có process/network signal, severity nên thế nào? Resource anomaly; chưa kết luận mining.
8. Nếu D egress bị deny nhưng CPU cao, có thể là misconfiguration hoặc mining attempt; cần process provenance và runtime evidence.

### 35.3. Ma trận signal scoring minh họa

| Signal | A | B | C | D | E |
|---|---:|---:|---:|---:|---:|
| Resource anomaly vs baseline | Có | Có | Có theo baseline giờ khác | Có | Spike expected |
| Unknown process/image | Không | Có | Không | Có | Không |
| New/unapproved egress | Không | Có | Không | Có | Không |
| Approved job/run ID | Có | Không | Có | Không | Có |
| Independent corroboration | Thấp | Cao | Thấp | Cao | Thấp |
| Investigation priority | Low/verify | High | Low/monitor | High | Low/verify |

Điểm số chỉ là ví dụ, không thay severity matrix của tổ chức.

### 35.4. Kết quả nộp

```text
Workload:
Expected compute purpose:
CPU/GPU baseline and duration:
Image digest/process provenance:
DNS/flow/proxy destination:
Job/model/run ID and owner:
Independent corroborating signals:
False-positive explanation:
Confidence and severity:
Next action:
```

### 35.5. Tiêu chí đạt

Không gắn nhãn mining chỉ từ CPU/GPU; B và D được điều tra vì có nhiều tín hiệu độc lập, A/C/E được giải thích theo context và có owner.

## 36. Lab 6 — Correlate flow, DNS, process, audit và metrics thành timeline

### 36.1. Event set giả lập

```text
Event 1: 14:00:00Z, Pod UID P-77, payments namespace, image digest D1.
Event 2: 14:00:10Z, runtime sensor reports child process PID 412 under app entrypoint.
Event 3: 14:00:12Z, PID 412 opens outbound TCP to 203.0.113.55:443.
Event 4: 14:00:13Z, DNS resolver logs a first-seen domain for P-77.
Event 5: 14:00:20Z, egress proxy records 4 MB outbound.
Event 6: 14:01:00Z, ServiceAccount performs unexpected list request; audit response 403.
Event 7: 14:02:00Z, CPU rises from 22% baseline to 76%.
Event 8: 14:03:00Z, rollout record shows no matching deployment/change.
```

### 36.2. Nhiệm vụ correlation

1. Dùng Pod UID làm join key, không chỉ Pod name.
2. Map PID 412 tới container ID/image digest/node.
3. So DNS query và flow destination; xác minh domain→IP mapping tại event time.
4. Kiểm proxy bytes: outbound transfer có thực hay sampling/aggregation?
5. API audit 403 chứng minh request denied; không chứng minh data access.
6. CPU spike xảy ra sau process start; có thể liên quan nhưng cần kiểm app behavior.
7. Không có change ticket làm giảm khả năng giải thích hợp lệ, nhưng không tự chứng minh attack.
8. Tìm các Pod/ServiceAccount khác có cùng destination/process/image.
9. Xác định sensor gaps và event ingest delays.
10. Ghi confidence/severity và evidence còn thiếu.

### 36.3. Timeline report

```text
Event time UTC:
Ingest time UTC:
Cluster / namespace / Pod UID / node:
Container ID / image digest:
Process PID / parent / executable:
Source and destination:
DNS/proxy correlation:
API audit actor/verb/resource/status:
CPU/GPU and baseline:
Change/job context:
Observed:
Inferred:
Hypothesis:
Unknown:
Confidence / severity:
```

### 36.4. Bẫy cần tránh

- Pod name được tái sử dụng nhưng Pod UID khác.
- IP đã được NAT hoặc tái cấp cho Pod khác.
- PID đã reuse sau process exit.
- Proxy/sidecar tạo socket thay app.
- DNS query cache/DoH khiến thiếu query event.
- Event đến muộn do ingest lag.
- Flow logs sampled nên bytes không phải exact.
- ServiceAccount dùng chung khiến actor mapping mơ hồ.

### 36.5. Tiêu chí đạt

Timeline đúng thứ tự event-time, gắn đúng Pod UID/process và nêu rõ denied API action. Kết luận là **high-priority suspected behavior** chứ không tự tuyên bố exfiltration/host compromise confirmed.

## 37. Lab 7 — Lập kế hoạch containment có phạm vi và giữ evidence

### 37.1. Bối cảnh

Workload `image-worker` có process mới, egress chưa duyệt và CPU tăng. Pod thuộc một Deployment có 4 replicas, namespace phục vụ xử lý ảnh. Cùng ServiceAccount được dùng bởi hai Jobs khác. Chưa có bằng chứng node compromise.

### 37.2. Phương án

| Hành động | Ưu tiên | Điều kiện/kiểm soát |
|---|---|---|
| Preserve Pod UID, imageID, process/network/metrics evidence | Ngay | Sanitized, timestamp, evidence owner |
| Verify owner/job/deployment/change | Ngay | Workload owner/SRE |
| Block exact destination temporarily | Cân nhắc sớm | Network owner/IR approval, check shared endpoint |
| Revoke shared SA credential | Nếu credential compromise | Xác định hai Jobs bị ảnh hưởng, thay identity scoped |
| Scale Deployment to zero ngay | Không mặc định | Availability/state/evidence impact |
| Isolate whole node | Chưa đủ evidence | Chỉ khi node/runtime indicators xuất hiện hoặc IR quyết định |
| Delete all Pods/Jobs | Không | Mất evidence, blast radius rộng |
| Preserve snapshot | Nếu forensic need | Encryption/access/retention |
| Rebuild image and redeploy | Sau eradication | Signed digest and release gate |
| Re-run ALLOW/DENY tests | Trước close | Verify dependencies and denied paths |

### 37.3. Nhiệm vụ

1. Chọn actions theo thứ tự và nêu approver.
2. Vì sao không drain toàn node pool? Chưa có evidence node-level; ảnh hưởng availability.
3. Shared ServiceAccount tạo blast radius nào? Hai Jobs khác có thể cùng credential.
4. Cần ghi evidence nào trước khi terminate Pod?
5. Nếu block destination làm hỏng partner traffic, cần rollback/exception gì?
6. Nếu Pod bị recreate, UID mới có làm mất correlation không? Phải giữ history.
7. Khi nào isolate node? Khi có runtime/kernel/node evidence hoặc risk đủ cao theo IR.
8. Sau containment, làm gì với image digest và credential?

### 37.4. Containment record

```text
Incident / change ID:
Scope: exact cluster/namespace/Pod UID/SA/destination:
Evidence preserved:
Action and rationale:
Approver:
Start/end UTC:
Expected business impact:
Rollback condition:
Related workloads/identities:
Credential rotation:
Recovery verification:
Residual risk:
```

### 37.5. Tiêu chí đạt

Containment hẹp, có approver/rollback/evidence preservation; không drain cluster/node pool hoặc xóa Pod theo suy đoán.

## 38. Lab 8 — Viết detection test, false-positive tuning và incident report

### 38.1. Mục tiêu

Tạo một rule có thể kiểm thử và vận hành được cho ba nhóm: egress novelty, lateral fan-out và mining candidate.

### 38.2. Test fixtures

| Test | Input | Expected |
|---|---|---|
| T1 | payments-api gọi approved DB/provider | No alert |
| T2 | payments-api egress domain mới, có approved change + signer | Low/owner validation |
| T3 | image-worker nhiều denied destinations + process lạ | High investigation |
| T4 | approved inventory scanner fan-out trong scope/time | Suppressed with ticket, still audited |
| T5 | ServiceAccount list secrets ngoài RBAC | High/Critical per policy |
| T6 | model-trainer GPU 90% trong approved run | No mining alert |
| T7 | payments-api CPU high only, no other signal | Resource alert, not mining verdict |
| T8 | CPU/GPU sustained + unknown process + new egress + no job owner | High mining candidate |
| T9 | EDR sensor missing on node | Telemetry-gap alert |
| T10 | Event arrives late, Pod IP reused | Resolve by event-time + Pod UID |
| T11 | Approved destination changes IP/CDN | Re-evaluate domain/service identity |
| T12 | Suppression expiry passes | Rule becomes active again |

### 38.3. Rule card

```text
Rule name:
Version/hash:
Threat behavior:
Data sources:
Required fields:
Workload scope:
Baseline source and period:
Threshold/window:
Correlation logic:
Allowlist/suppression conditions:
False-positive cases:
Severity/confidence:
Alert payload:
Response owner and SLA:
Positive tests:
Negative tests:
Sensor gaps:
Last reviewed:
```

### 38.4. Incident report tabletop

```text
Incident ID and UTC timeline:
Cluster / namespace / workload / Pod UID:
Image digest / ServiceAccount / cloud identity:
Initial detection rule and sensor:
Unusual destination/process/resource evidence:
Lateral movement attempts and results:
Mining indicators and approved job context:
Data access confirmed / suspected / unknown:
Other workloads/nodes/tenants in scope:
Containment actions and approvers:
Evidence preserved:
Eradication and recovery:
Credential rotation decision:
Detection rule tuning:
Positive/negative regression results:
Residual risks / owner / due date:
```

### 38.5. Câu hỏi tự đánh giá

1. Rule có thể phân biệt expected partner rollout và unknown egress không?
2. Có map process về Pod UID và node không?
3. Có audit API denied và successful actions riêng không?
4. Có xác định sensor coverage/dropped events không?
5. Mining detector có cần CPU/GPU và một independent behavior signal không?
6. False positives có owner và expiry không?
7. Containment có scoped destination/identity thay vì block toàn namespace không?
8. Có re-test sau runtime/CNI/mesh upgrade không?

### 38.6. Tiêu chí đạt

Có 12 fixtures với expected outcomes, ít nhất ba false-positive cases, alert payload đầy đủ, incident report phân biệt confirmed/suspected/unknown và có regression plan.

## 39. Checklist vận hành phát hiện kết nối lạ, lateral movement và mining

### 39.1. Asset inventory và identity

- [ ] Mọi cluster, namespace, node pool, workload owner và environment được inventory.
- [ ] Pod UID, container ID, image digest, node và ServiceAccount được map theo event time.
- [ ] Workload có owner, business purpose, expected dependencies và job schedule.
- [ ] Cloud workload identity, IAM principal và registry/CI identities được ghi rõ.
- [ ] Shared ServiceAccounts được giảm hoặc có lý do/owner/expiry.
- [ ] RuntimeClass, sidecar/init/ephemeral containers được inventory.
- [ ] Tenant boundaries, critical services và sensitive data stores được đánh dấu.
- [ ] Node/host sensors có coverage và owner.

### 39.2. Network/DNS/proxy baseline

- [ ] Ingress/egress/east-west/control-plane flows được phân biệt.
- [ ] Dependency map ghi source/destination, port/protocol, owner và purpose.
- [ ] CNI flow logs map được Pod UID/namespace/node theo timestamp.
- [ ] DNS logs có client identity mapping, rcode, query name/type và time.
- [ ] Proxy/service mesh logs ghi principal/destination/status theo policy.
- [ ] NAT/proxy address translation có lịch sử để correlation.
- [ ] Egress allowlist exact scope, owner, change ID và expiry.
- [ ] Denied flow attempts được theo dõi, không chỉ allowed traffic.
- [ ] DoH/DoT/hardcoded IP/bypass proxy visibility được threat-model.
- [ ] New domain/destination không auto-allow chỉ vì đã xuất hiện.

### 39.3. Kubernetes API và runtime telemetry

- [ ] Audit policy ghi user/verb/resource/namespace/subresource/response.
- [ ] Sensitive API actions (Secrets, RoleBindings, Pods, nodes, exec/ephemeral) được theo dõi.
- [ ] Audit data được sanitize để tránh Secret/token values.
- [ ] Runtime sensors ghi process lineage, executable, UID, container ID và socket events.
- [ ] Sensor coverage/version/heartbeat/drop rate được giám sát.
- [ ] Node/runtime configuration changes có audit.
- [ ] Pod restart/IP reuse/PID reuse được xử lý bằng identity/time mapping.
- [ ] Cloud IAM/storage/KMS audit có correlation tới workload identity.
- [ ] Registry/CI provenance hỗ trợ điều tra image digest.
- [ ] EDR/eBPF agents có least privilege, signed updates và tamper monitoring.

### 39.4. Baseline và detection rules

- [ ] Baseline tách theo workload class, owner, environment, release và schedule.
- [ ] Baseline data đã loại incident windows và được owner review.
- [ ] Không auto-learn mọi traffic mới thành allowlist.
- [ ] Egress novelty rule có threshold/window và approved change suppression.
- [ ] East-west fan-out rule có service-specific baseline.
- [ ] Kubernetes API rule xét identity, verb, resource và response.
- [ ] Mining rule yêu cầu sustained resource anomaly + independent signal.
- [ ] CPU/GPU high alone không tự kết luận mining.
- [ ] Rules có positive/negative fixtures và version/hash.
- [ ] Exceptions/suppressions có exact scope, owner, ticket, expiry và audit.
- [ ] Severity và confidence được lưu riêng.
- [ ] Re-test rules sau CNI/CRI/runtime/mesh/Kubernetes upgrades.

### 39.5. Telemetry security và privacy

- [ ] Collector/producers được authenticate.
- [ ] Logs được remote-write khỏi node/workload trust boundary.
- [ ] Retention, sampling, event loss và clock drift hiển thị.
- [ ] Sensor outage tạo telemetry-gap alert.
- [ ] Transport/storage encrypted và access RBAC.
- [ ] Process args/URL/DNS/proxy fields được redact tokens/PII.
- [ ] Không dump memory/environment variables theo mặc định.
- [ ] SIEM searches/exports nhạy cảm được audit.
- [ ] Immutable/legal hold có quy trình khi incident.
- [ ] Sensor config, detection rules và suppression changes được review.

### 39.6. Investigation, containment và recovery

- [ ] Alert có Pod UID/owner/SA/node/image digest/time/source sensor.
- [ ] Investigation kiểm release/change/job schedule và approved dependencies.
- [ ] Network, DNS, proxy, process, audit, cloud IAM và metrics được correlate.
- [ ] Confirmed/suspected/unknown được phân biệt.
- [ ] Blast radius bao gồm shared identities, Pods, Jobs, nodes, namespaces, tenants.
- [ ] Containment có approver, scope, UTC time, expected impact và rollback.
- [ ] Evidence được giữ trước khi delete/restart/scale khi phù hợp.
- [ ] Không block toàn egress, drain cluster hoặc kill all Pods theo mặc định.
- [ ] Credentials được revoke/rotate theo scope có evidence.
- [ ] Image được rebuild/sign/deploy qua release gate nếu bị ảnh hưởng.
- [ ] Runtime/network/resource behavior được xác minh sau recovery.
- [ ] Post-incident actions có owner, due date và regression evidence.

## 40. Những ngộ nhận phổ biến cần tránh

| Ngộ nhận | Thực tế |
|---|---|
| “Một kết nối mới là malicious.” | Có thể là partner rollout, failover, telemetry hoặc dependency mới. |
| “IP private là đáng tin.” | Private address không chứng minh identity hoặc authorization. |
| “Namespace khác nhau nghĩa network đã tách.” | Cần CNI/NetworkPolicy và application auth. |
| “Pod IP đủ để định danh lâu dài.” | IP có thể được tái sử dụng; dùng Pod UID và event time. |
| “Flow log cho biết process nào tạo socket.” | Thường cần runtime/EDR process telemetry để map. |
| “DNS query chứng minh ứng dụng đã kết nối.” | Query có thể cache, fail hoặc không được dùng. |
| “Không có DNS event nghĩa không có outbound.” | Hardcoded IP, cache, DoH/DoT hoặc sensor gaps. |
| “TLS/SNI luôn cho thấy domain thật.” | Encrypted ClientHello, passthrough và visibility limits có thể che metadata. |
| “TLS inspection luôn cần bật để detect.” | Proxy/mesh/identity/flow telemetry thường đủ cho nhiều detections; interception có privacy/legal cost. |
| “Egress bị deny không cần điều tra.” | Repeated denied attempts có thể là discovery hoặc credential abuse. |
| “CPU cao là crypto mining.” | Có thể là batch, ML, compile, retry storm hoặc performance bug. |
| “GPU cao là miner.” | ML training/inference có thể dùng GPU hợp lệ. |
| “Mining detection chỉ cần domain reputation.” | Cần process/resource/identity/network correlation. |
| “Tên process là bằng chứng malware.” | Tên có thể giả; cần path/hash/provenance và behavior. |
| “Một process shell luôn là attack.” | Có thể là approved debug; kiểm actor/ticket/time. |
| “Process lạ chứng minh host escape.” | Nó chỉ chứng minh process bất thường trong scope quan sát. |
| “Pod RCE nghĩa node đã bị chiếm.” | Cần evidence node/kernel/runtime compromise riêng. |
| “API request denied nghĩa lateral movement thành công.” | Denied response chứng minh request bị từ chối tại API layer. |
| “API audit thay network flow.” | Audit ghi API action, không ghi mọi packet/process. |
| “Network flow thay API audit.” | Flow không luôn biết actor/verb/resource/result. |
| “Service mesh nhìn mọi traffic.” | Traffic ngoài mesh/bypass paths có thể không được quan sát. |
| “eBPF agent không cần quyền cao.” | Nhiều sensor/enforcement cần quyền kernel; phải review scope. |
| “Không có alert nghĩa workload an toàn.” | Sensor gaps, sampling, suppression hoặc rule miss có thể che hoạt động. |
| “Baseline tự học mọi thứ là đủ.” | Attacker có thể poison baseline; cần approved dependency inventory và review. |
| “Allowlist một IP giải quyết lâu dài.” | IP/CDN/region có thể thay đổi; allowlist cần owner/expiry và identity. |
| “Suppression và incident closure là một.” | Suppression ngăn alert lặp; closure là kết quả điều tra. |
| “Tắt sensor để giảm noise là ổn.” | Mất coverage; phải tuning rule và audit thay đổi. |
| “Log càng nhiều càng tốt.” | Có privacy/secrets/cost risks; cần data minimization. |
| “Process command line không chứa secrets.” | URL/token/arguments có thể chứa credentials hoặc PII. |
| “Pod name đủ để correlate.” | Pod UID, container ID, node và timestamp mới giảm nhầm lẫn. |
| “NAT source IP cho biết Pod gốc.” | Cần translation mapping và time correlation. |
| “PID không bao giờ reuse.” | PID có thể reuse; cần container/cgroup/time context. |
| “Cloud IAM không liên quan lateral movement.” | Workload identity có thể truy cập API/data plane mà không cần kernel escape. |
| “VM hoặc sandbox chặn mọi cloud API.” | IAM/metadata/network controls vẫn độc lập. |
| “Network timeout chứng minh policy deny.” | Endpoint có thể down; cần positive control. |
| “Block toàn namespace là containment tốt nhất.” | Có thể gây outage và blast radius lớn hơn cần thiết. |
| “Delete Pod ngay là xóa threat.” | Có thể phá volatile evidence và workload sẽ được recreate. |
| “Drain cả cluster giúp chắc chắn an toàn.” | Chỉ dùng khi node/cluster-wide evidence và IR approval phù hợp. |
| “Credential rotation luôn nên làm toàn hệ thống.” | Scope theo evidence; broad rotation có thể gây outage. |
| “Một rule compile thành công là production-ready.” | Cần positive/negative fixtures, tuning, owner và regression. |
| “Một alert high confidence luôn Critical.” | Confidence và impact/severity là hai chiều khác nhau. |
| “CPU mining alert cần auto-kill.” | Cần xác minh job context và IR-approved containment. |
| “Đã chặn egress là incident đã kết thúc.” | Còn identity, process, data access, persistence và recovery. |
| “Không thấy exfiltration bytes nghĩa không có data theft.” | Telemetry/retention/sensor coverage có thể thiếu; kết luận phải nêu gap. |
| “Một destination lạ đủ kết luận exfiltration.” | Cần evidence data, process, authorization và transfer context. |
| “Tất cả flow logs đều đầy đủ, realtime.” | Có thể sampled, aggregated, delayed hoặc dropped. |
| “Alert chỉ cần gửi IP và severity.” | Cần workload identity, Pod UID, process, context, evidence links và owner. |
| “Runtime monitoring thay image signing và admission.” | Runtime detection bổ sung supply-chain controls, không thay chúng. |
| “Một lần rebaseline không cần approval.” | Baseline change có thể học hành vi độc hại; cần owner/ticket/audit. |
| “Incident chỉ cần SOC xử lý.” | SRE, workload, IAM, network, registry và legal/privacy owners có vai trò riêng. |
| “Không có evidence nghĩa không có rủi ro.” | Ghi UNKNOWN và sensor gap; không gán PASS. |

## 41. Câu hỏi ôn tập và đáp án định hướng

### 41.1. Telemetry, baseline và network behavior

1. **Vì sao Pod UID đáng tin hơn Pod name khi correlation?** Pod name có thể được tái sử dụng; UID định danh một Pod instance.
2. **Flow log 5-tuple cho biết điều gì?** Source/destination IP/port và protocol; không tự xác định process hoặc identity.
3. **Nguồn nào có thể map process tạo socket?** Runtime/EDR/eBPF process telemetry nếu coverage hỗ trợ.
4. **Kubernetes audit log cho biết gì?** Actor, verb, resource, namespace/subresource và response.
5. **Cloud flow logs sampled có thể bỏ sót điều gì?** Một số flow ngắn/ít packet hoặc chi tiết đã bị aggregation.
6. **DNS query có chứng minh kết nối thành công không?** Không; query có thể không được dùng hoặc connection fail.
7. **DoH/DoT ảnh hưởng DNS monitoring thế nào?** Resolver logs có thể thiếu hostname nếu encrypted DNS không được quan sát theo policy.
8. **SNI luôn nhìn thấy trong TLS không?** Không; TLS version/ECH/passthrough có thể hạn chế visibility.
9. **Egress novelty nên so với baseline nào?** Workload/namespace/SA/release/schedule và approved dependency map.
10. **Tại sao không dùng một baseline chung cho cả cluster?** Workload roles và dependency/compute patterns khác nhau.
11. **Baseline có thể bị poison như thế nào?** Hành vi xấu xuất hiện trong training window và bị học thành bình thường.
12. **Rebaseline cần những gì?** Owner, review, clean observation period, change ticket và audit.
13. **Denied flows có cần theo dõi không?** Có; repeated denied attempts có thể là discovery hoặc misconfiguration.
14. **Một private IP có chứng minh trusted workload không?** Không; cần identity và authorization.
15. **NAT có thể gây lỗi correlation gì?** Source IP không còn map trực tiếp về Pod; cần translation history/time.
16. **Sidecar có thể làm process-to-flow mapping phức tạp thế nào?** Proxy/sidecar có thể tạo socket thay app process.
17. **Event time khác ingest time ở đâu?** Event time là lúc hành vi xảy ra; ingest time là lúc hệ thống nhận event.
18. **Sensor coverage gap nên hiển thị thế nào?** Dashboard/alert về missing nodes, last event, version, sampling/drop rate.
19. **Tại sao telemetry cần schema version?** Để diễn giải fields nhất quán khi sensor/pipeline thay đổi.
20. **Network bytes outbound lớn chứng minh exfiltration không?** Không; cần data context, process, destination và authorization evidence.

### 41.2. Lateral movement và cryptomining

21. **Lateral movement là gì?** Actor/workload/identity đã có chỗ đứng tìm cách tiếp cận tài sản hoặc tenant khác.
22. **East-west traffic có luôn là lateral movement không?** Không; nhiều service dependencies là hợp lệ.
23. **Tín hiệu fan-out bất thường gồm gì?** Nhiều destination service/port/namespace mới, denied attempts và process lineage lạ.
24. **Kubernetes API request bị 403 chứng minh điều gì?** Request bị API server từ chối; không chứng minh truy cập thành công.
25. **ServiceAccount gọi `list secrets` ngoài role cần làm gì?** Kiểm RBAC/audit, identity và source Pod; xử lý theo severity.
26. **`pods/exec` và `pods/ephemeralcontainers` có phải cùng action không?** Không; là các subresources khác nhau cần audit riêng.
27. **Một Pod namespace khác có mặc định bị chặn network không?** Không; cần CNI/NetworkPolicy và application authorization.
28. **Process helper mới có tự là malware không?** Không; kiểm image inventory, release, owner và process provenance.
29. **CPU cao một mình có đủ để kết luận mining không?** Không; có thể là batch, ML, compile hoặc performance issue.
30. **GPU 90% trong approved model run có phải mining không?** Không tự động; cần job/model/run context.
31. **Mining detector nên kết hợp nhóm tín hiệu nào?** Sustained CPU/GPU anomaly, process/image provenance, unusual egress/DNS và thiếu job approval.
32. **Tại sao không dựa tên process miner?** Tên có thể giả hoặc hợp lệ; cần binary/provenance/behavior context.
33. **Một endpoint mining-like reputation có đủ bằng chứng không?** Không; threat-intel là một indicator cần xác minh.
34. **Workload có thể bị lạm dụng CPU mà không có egress lạ không?** Có; local compute abuse vẫn có thể xảy ra.
35. **Một VM có chặn lateral movement qua cloud IAM không?** Không; IAM/API authorization là plane riêng.
36. **Vì sao kiểm target service logs?** Để xác định request thành công, identity và data access thực tế.
37. **Tại sao cần kiểm shared ServiceAccounts?** Một credential có thể mở rộng blast radius tới nhiều workloads.
38. **Process lạ chứng minh host kernel bị compromise không?** Không; cần evidence node/kernel/runtime riêng.
39. **Egress lạ có thể do partner rollout không?** Có; kiểm change ticket, owner, endpoint identity và release.
40. **Tại sao cần positive control khi test NetworkPolicy?** Để chứng minh endpoint healthy và policy thực sự phân biệt allow/deny.

### 41.3. Detection engineering và incident response

41. **Confidence khác severity thế nào?** Confidence là độ chắc chắn của diễn giải; severity là impact nếu giả thuyết đúng.
42. **Priority được xác định bởi gì?** Confidence, severity, asset criticality, blast radius và response SLA.
43. **Một allowlist an toàn cần trường nào?** Exact workload/destination, purpose, owner, ticket, expiry, scope và audit.
44. **Suppression khác incident closure thế nào?** Suppression giảm alert lặp; closure là kết quả điều tra case.
45. **Rule production cần test gì?** Positive/negative fixtures, false positives, late/missing events và regression.
46. **Tại sao CPU/GPU anomaly không nên auto-kill mặc định?** Có thể là legitimate compute; cần xác minh owner/job và IR authority.
47. **Telemetry pipeline outage cần tạo loại alert nào?** Sensor/pipeline coverage-gap alert.
48. **Tại sao không dump process environment mặc định?** Có thể lộ tokens, credentials và PII.
49. **Khi nào nên block exact egress destination?** Khi destination được xác minh không được phép/độc hại và action được phê duyệt.
50. **Tại sao không block toàn namespace ngay?** Có thể gây outage và blast radius lớn hơn cần thiết.
51. **Khi nào isolate node?** Khi có indicators/evidence node/runtime compromise hoặc IR quyết định theo risk.
52. **Tại sao preserve evidence trước delete/restart?** Giữ timeline/process/network/audit state cần cho forensics.
53. **Credential rotation nên scope thế nào?** Theo identity/secret đã có evidence bị ảnh hưởng và phụ thuộc sử dụng.
54. **Admission/network containment có tự xóa running Pods không?** Không; runtime remediation/redeploy là bước riêng.
55. **Recovery cần xác minh những gì?** Approved image, identity, runtime behavior, network/resource baseline và sensor health.
56. **Post-incident action phải có gì?** Owner, due date, success evidence và reviewer.
57. **MTTD và MTTC đo gì?** Time to detect và time to contain theo định nghĩa thống nhất.
58. **False-positive tuning có thể tạo false negatives không?** Có nếu suppress quá rộng hoặc allowlist không expiry.
59. **Khi nào cần xem lại baseline/ADR?** Khi code trust, dependencies, tenants, runtime, data, policy hoặc threat changes.
60. **Nguyên tắc cuối cùng của runtime monitoring là gì?** Liên kết identity, behavior, context và evidence; phát hiện sớm nhưng chỉ kết luận/contain theo mức chắc chắn và blast radius.

## 42. Tài liệu tham khảo, sơ đồ tổng hợp và kết luận

### 42.1. Kubernetes và container runtime

Các nguồn sau giúp đối chiếu API/telemetry theo **Kubernetes version, CNI, CRI và runtime thực tế**. Tên fields/schema trong bài là ví dụ chuẩn hóa; không phải mọi nền tảng đều xuất đúng cùng format.

- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — Ingress/egress policy, namespace/pod selectors và giới hạn phụ thuộc CNI.
- [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) — Audit events, actors, verbs, resources, subresources và audit policy.
- [Kubernetes — Resource Metrics Pipeline](https://kubernetes.io/docs/tasks/debug/debug-cluster/resource-metrics-pipeline/) — Metrics API, metrics-server và resource metrics.
- [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — UID/GID, capabilities, seccomp, AppArmor/SELinux và privilege controls.
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/) — Workload identity và token behavior.
- [Kubernetes — Ephemeral Containers](https://kubernetes.io/docs/concepts/workloads/pods/ephemeral-containers/) — Debug container và subresource lifecycle.
- [OCI Runtime Specification](https://github.com/opencontainers/runtime-spec) — Container process/runtime configuration.

### 42.2. Network observability, eBPF và detection

- [Cilium Hubble — Observability](https://docs.cilium.io/en/stable/observability/hubble/) — Flow visibility, identities, verdicts và service dependencies.
- [Cilium — Network Policy](https://docs.cilium.io/en/stable/security/policy/) — CNI enforcement and policy visibility; chỉ áp dụng khi Cilium là CNI.
- [Falco Documentation](https://falco.org/docs/) — Runtime threat detection rules, events, engine and deployment.
- [Falco Rules](https://github.com/falcosecurity/rules) — Rule examples; phải review/tune theo workload và version.
- [Prometheus Documentation](https://prometheus.io/docs/introduction/overview/) — Metrics collection/querying và alerting concepts.
- [OpenTelemetry Documentation](https://opentelemetry.io/docs/) — Logs, metrics, traces, context propagation và collector pipeline.
- [eBPF Documentation](https://ebpf.io/what-is-ebpf/) — Tổng quan eBPF; triển khai production cần kernel/platform review.

### 42.3. Threat model, incident response và container security

- [MITRE ATT&CK — Containers Matrix](https://attack.mitre.org/matrices/enterprise/containers/) — Tactics/techniques liên quan container; dùng làm taxonomy, không xem technique match là proof.
- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final) — Container image, registry, orchestrator, runtime và host security.
- [NIST SP 800-61 Rev. 3 — Incident Response Recommendations](https://csrc.nist.gov/pubs/sp/800/61/r3/final) — Incident response gắn với cybersecurity risk management.
- [CISA — Logging Made Easy / Logging Guidance](https://www.cisa.gov/resources-tools/resources/guide-for-security-focused-configuration-management-logging) — Logging architecture và collection considerations.
- [NIST Cybersecurity Framework 2.0](https://www.nist.gov/cyberframework) — Governance, identify, protect, detect, respond và recover.

**Cách sử dụng nguồn:** Chọn phiên bản tài liệu phù hợp với cluster/runtime đang chạy. Một CNI có thể có schema flow logs riêng; service mesh có thể thay đổi identity fields; EDR có thể sample process events; cloud provider flow logs có thể aggregate. Lưu sensor/version/coverage trong detection documentation. Không coi một rule mẫu của Falco/Cilium/Prometheus là policy đã được kiểm chứng cho mọi môi trường.

### 42.4. Sơ đồ tổng hợp từ telemetry tới response

```mermaid
flowchart TD
    SOURCES["Flow / DNS / Proxy / Mesh / Runtime / K8s Audit / Cloud IAM / Metrics"] --> NORMAL["Normalize and map Pod UID, SA, process, image, node"]
    NORMAL --> BASE["Compare workload-specific baseline and approved dependencies"]
    BASE --> DETECT{"Independent anomaly signals?"}
    DETECT -->|"No"| OBSERVE["Keep telemetry, tune baseline, monitor coverage"]
    DETECT -->|"Yes"| CORR["Correlate process, network, API, resource and change context"]
    CORR --> CLASS{"Confirmed / suspected / unknown"}
    CLASS --> TRIAGE["Set confidence, severity, blast radius and owner"]
    TRIAGE --> CONTAIN["IR-approved scoped containment"]
    CONTAIN --> RECOVER["Eradicate, rebuild, rotate, restore"]
    RECOVER --> VERIFY["Positive/negative tests and runtime verification"]
    VERIFY --> IMPROVE["Post-incident review and detection improvement"]
    IMPROVE --> BASE
```

Sơ đồ mô tả quy trình logic, không phải một sản phẩm SIEM/EDR tự động có sẵn. Mỗi bước phải có owner, evidence, policy và failure handling.

### 42.5. Sáu nguyên tắc cần ghi nhớ

**Một — Hành vi bất thường phải gắn với identity.** IP/port một mình không đủ. Dùng Pod UID, container ID, ServiceAccount/cloud principal, process lineage, image digest, node và timestamp để xác định đúng workload.

**Hai — Baseline phải phản ánh business purpose.** Một egress mới có thể là partner integration; CPU/GPU cao có thể là ML training; fan-out cao có thể là service mesh. So sánh theo workload, release, schedule, owner và approved dependency map.

**Ba — Phát hiện lateral movement qua cả data plane và control plane.** CNI/flow logs cho biết kết nối; Kubernetes audit cho biết API actor/verb/resource/result; runtime telemetry cho biết process. Một API request bị deny là attempted action, không phải successful access.

**Bốn — Cryptomining cần nhiều tín hiệu độc lập.** CPU/GPU anomaly kéo dài là một signal. Kết hợp process/image provenance, egress/DNS, job/run ID và identity. Không chạy miner để test và không auto-kill workload hợp lệ chỉ vì compute cao.

**Năm — Detection quality phụ thuộc telemetry health.** Sensor coverage, event loss, sampling, clock drift, privacy/redaction và pipeline latency phải hiển thị. Không có alert khi sensor ngừng gửi không có nghĩa hệ thống an toàn.

**Sáu — Containment phải có phạm vi, phê duyệt và evidence.** Block exact destination/identity, quarantine workload hoặc isolate node theo bằng chứng và risk. Preserve logs, scope blast radius, recover bằng trusted image/identity và chạy regression tests.

### 42.6. Kết luận

**Phát hiện kết nối lạ, di chuyển ngang và đào tiền mã hóa là bài toán liên kết nhiều nguồn telemetry theo danh tính và hành vi, không phải tìm một IP, một process name hay một ngưỡng CPU.** CNI/flow logs, DNS/proxy, service mesh, runtime process events, Kubernetes audit, cloud IAM và CPU/GPU metrics mỗi nguồn trả lời một phần câu hỏi. Khi được chuẩn hóa và correlate theo Pod UID, ServiceAccount, image digest, node và event time, chúng tạo thành một timeline có thể điều tra.

Trong **DEVSECOPS_CONTAINER_SECURITY**, một quy trình runtime monitoring đáng tin cần đi theo chuỗi: **inventory assets và dependencies → xây baseline theo workload → thu thập telemetry có integrity/privacy → phát hiện egress và east-west anomalies → correlate process/API/resource context → phân loại confidence/severity → containment có phê duyệt → eradication/recovery → regression tests và cải tiến detection**.

**Câu hỏi chốt:** *Workload nào tạo ra hành vi này, hành vi có phù hợp chức năng và quyền đã cấp không, bằng chứng nào cho thấy truy cập đã thành công, và hành động hẹp nhất để giảm rủi ro mà vẫn giữ được chứng cứ là gì?*


