# Xác định phạm vi thay đổi, điều kiện hoàn nguyên và tiêu chí thành công

Một dịch vụ thanh toán có tỷ lệ `TCP connect timed out` tăng sau khi triển khai chính sách firewall. Người trực ca phát hiện thiếu một rule cho TCP/443 giữa subnet ứng dụng và private endpoint. Một người đề nghị “mở tạm mọi nguồn tới cổng 443 rồi theo dõi”; người khác đề nghị sửa đúng source CIDR, destination và port bị chặn. Cả hai phương án có thể làm phép `curl` trên một máy thành công, nhưng **mức rủi ro, khả năng hoàn nguyên và tiêu chí nghiệm thu rất khác nhau**. Thậm chí khi sửa xong rule, traffic có thể vẫn lỗi vì DNS cache, đường trả về hoặc TLS trust store; nếu chỉ thử “một lần 200 OK” rồi đóng incident, nhóm có thể bỏ sót nguồn khác đang bị chặn hoặc vô tình mở truy cập ngoài ý muốn.

Bài thuộc chương **Khắc phục và xác minh**, module `NETWORK_TROUBLESHOOTING`. Module rèn tư duy chẩn đoán dựa trên triệu chứng, phạm vi ảnh hưởng, kiểm DNS/IP/routing/TCP/TLS/HTTP và phân tích gói tin/log — **không thay cấu hình bằng phỏng đoán**. Bài này tập trung vào ba câu hỏi trước một thay đổi khắc phục: **(1) chính xác những gì sẽ thay và ảnh hưởng tới ai? (2) tình huống nào buộc phải dừng hoặc hoàn nguyên, và hoàn nguyên bằng cách nào? (3) bằng chứng nào đủ để gọi là thành công, gồm cả không làm mất ranh giới bảo mật?** Các ví dụ hostname/IP/thời gian/threshold là giả định, chỉ dùng trong môi trường được cấp phép.

> **Nguyên tắc:** Biện pháp khắc phục là một **giả thuyết có thể kiểm chứng**. Thay đổi được đề xuất từ chứng cứ trước đó, triển khai có phạm vi/giới hạn, đo bằng tiêu chí đã định sẵn và được **giữ hoặc hoàn nguyên dựa trên dữ liệu** — không dựa vào cảm giác “hình như mạng chạy nhanh hơn”.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Biến kết luận chẩn đoán thành **change hypothesis** cụ thể: hiện tượng, điểm lỗi, đối tượng sẽ sửa, kết quả dự đoán và rủi ro.
- Xác định **blast radius** theo source/destination, CIDR, DNS suffix, app/identity, cluster/namespace, region/AZ, IPv4/IPv6, protocol/port và time window.
- Phân biệt **thay đổi cấu hình, biện pháp giảm thiểu tạm thời, canary, feature flag, failover và rollback**, không dùng một nhãn “rollback” cho tất cả.
- Lập **điểm xuất phát (baseline)** và tiêu chí thành công theo DNS, IP route, TCP, TLS, HTTP, business outcome, SLI/SLO và bảo mật.
- Đặt **abort/rollback triggers** dựa trên chính metric được đo, sample sizes, confidence, thời gian quan sát và guardrails ngoài mục tiêu ban đầu.
- Tạo runbook **pre-check → change → verification → monitor → keep/rollback → handoff** có owner, permission, audit trail và bản sao cấu hình đúng nguồn.
- Hiểu giới hạn của rollback: DNS TTL/cache, TLS certificate rotation, stateful sessions/conntrack, BGP convergence, schema/data migration và phiên bản không tương thích.
- Thực hiện **positive tests và negative security tests**, xác minh nhiều nguồn/đường mạng mà không mở rule toàn cục, tắt TLS verify hoặc phát lại transaction có side effects.
- Viết biên bản nghiệm thu với bằng chứng trước/sau, mức chắc chắn, lỗi chưa giải quyết và kế hoạch quan sát.

## 2. Định nghĩa: phạm vi, hoàn nguyên và thành công

| Khái niệm | Câu hỏi chính | Ví dụ |
| --- | --- | --- |
| **Change scope** | Điều gì được phép thay, không thay gì? | Chỉ inbound TCP/443 từ security group app A tới endpoint ENI E, không sửa mọi SG |
| **Blast radius** | Những flow, tenant, user, app nào *có thể* bị ảnh hưởng? | Zone-b checkout→payments, cả luồng IPv4 mới và các connections đang mở |
| **Mitigation** | Làm giảm tác động trong lúc chưa xử lý root cause? | Chuyển canary traffic qua healthy endpoint được phê duyệt |
| **Remediation** | Xử lý điểm lỗi đã chứng minh? | Sửa route prefix bị thiếu theo source of truth |
| **Rollback** | Trả thay đổi đã thực hiện về **trạng thái an toàn có kiểm chứng** nào? | Revert revision firewall R-28 về R-27 và xác nhận dataplane |
| **Abort condition** | Khi nào dừng tăng phạm vi hoặc dừng thực thi? | Unauthorized access xuất hiện, 5xx tăng vượt guardrail |
| **Success criteria** | Đủ bằng chứng nào để giữ thay đổi? | DNS/TCP/TLS/HTTP PASS theo nguồn cần thiết; negative access vẫn DENY |
| **Observation window** | Theo dõi bao lâu/qua chu kỳ nào? | Sau DNS TTL và LB idle timeout; gồm sample đủ và ca low traffic |
| **Backout owner** | Ai có quyền phê duyệt và thực thi hoàn nguyên? | Network on-call + change owner, phân quyền rõ |

**Rollback thành công không đồng nghĩa hệ thống đã trở lại đúng trạng thái trước sự cố.** Ví dụ một route lỗi đã tồn tại trước thay đổi: revert bản cấu hình sau cùng có thể **khôi phục chính lỗi cũ**. Cần phân biệt **pre-change config snapshot**, **last known good (LKG)**, và **desired safe state** đã được phê duyệt. Việc khôi phục LKG chỉ hợp lý nếu có chứng cứ phiên bản đó thực sự phù hợp kiến trúc/các thay đổi liên quan hiện tại.

### 2.1. Ba câu hỏi phải trả lời bằng chứng cứ

~~~text
1. SCOPE
   Sửa object/revision/field nào, ở đâu, cho source→destination nào?
   Ai có thể chịu tác động gián tiếp? Những vùng nào cố ý KHÔNG sửa?

2. ROLLBACK
   Có bản cấu hình/manifest/route/cert trước change và cách khôi phục?
   Trigger/owner/timing/window nào yêu cầu abort hoặc rollback?
   Điều kiện nào khiến không thể rollback đơn giản (state/data/TTL)?

3. SUCCESS
   Chỉ số nào phải trở về ngưỡng, trên cohorts nào, trong bao lâu?
   DNS→TCP→TLS→HTTP và functional checks nào phải PASS?
   Những nguồn trái phép/negative tests nào vẫn phải FAIL theo thiết kế?
~~~

## 3. Từ chứng cứ sang giả thuyết thay đổi có thể bác bỏ

Trước khi mở ticket, viết một **change hypothesis** liên kết trực tiếp các artifacts của điều tra:

~~~text
INC-247 / CHANGE-HYP-03

Quan sát trước thay đổi:
  Checkout Pod trong zone-b chọn IP 10.42.7.12:443.
  Client SYN retrans, không thấy SYN/ACK; connect timeout ~3s.
  Firewall decision logs DENY exact flow ở hub rule R-24.
  Zone-a source được allow, TCP/TLS/HTTP cùng target PASS.

Giả thuyết:
  Rule R-24 thiếu allow case source zone-b → endpoint 10.42.7.12/32:443.

Thay đổi dự kiến:
  Sửa đúng rule theo source identity/CIDR, dst endpoint IP/SG,
  TCP 443, tại enforcement point R-24, giữ default deny.

Dự đoán kiểm chứng:
  SYN/SYN-ACK/ACK hoàn tất, TLS verified,
  HTTP operation test PASS từ zone-b;
  denied sources vẫn DENY, zone-a không suy giảm.

Giới hạn:
  DNS TTL và endpoint IP có thể thay theo provider; rule phải dùng
  reference/identity phù hợp source of truth, không hardcode IP vô thời hạn.
~~~

Nếu không có firewall matched DENY, chỉ có SYN retrans ở client, **không ghi root cause là firewall chắc chắn**. Khi đó thay rule vẫn là một experiment giả thuyết rủi ro, có thể chưa được phép; nên bổ sung route/flow capture hoặc policy evidence trước khi đổi.

### 3.1. Định nghĩa “điểm lỗi đầu tiên”

~~~mermaid
flowchart TD
  A["Yêu cầu thất bại"] --> B{"DNS answer đúng và app chọn IP dự kiến?"}
  B -->|"Không"| DNS["DNS/cache/resolver/view trước tiên"]
  B -->|"Có"| C{"Route tới IP đích đúng?"}
  C -->|"Không"| ROUTE["Route/VPN/PBR/CIDR trước tiên"]
  C -->|"Có"| D{"TCP established?"}
  D -->|"Không"| TCP["SYN/RST/drop, listener, ACL/return path"]
  D -->|"Có"| E{"TLS verified?"}
  E -->|"Không"| TLS["SNI/SAN/CA/mTLS/ALPN"]
  E -->|"Có"| F{"HTTP/operation đáp ứng SLO?"}
  F -->|"Không"| APP["Proxy/backend/auth/DB/queue/HTTP"]
  F -->|"Có"| OK["Kiểm coverage, security và regression"]
~~~

**Không sửa DNS để che một route thiếu, không mở TCP để chữa certificate sai, không tăng read timeout để chữa connection refused.** Nếu nhiều lớp cùng lỗi, tách thành các change hypotheses có thứ tự, trước/sau evidence riêng và dependency rõ.

## 4. Xác định change scope theo 9 chiều

Một change có thể ảnh hưởng rộng hơn resource được chỉnh. Ghi ít nhất các chiều:

| Chiều | Ví dụ phải xác định | Lý do |
| --- | --- | --- |
| **Nguồn (source)** | CIDR, SG/NSG, Pod label, identity, user site, VPN pool | Tránh mở nguồn không cần thiết |
| **Đích (destination)** | FQDN→IP, Service VIP/Pod IP, backend/PE, region | Tên logic có thể trỏ nhiều IP |
| **Protocol/port** | TCP/443 vs UDP/443; DNS UDP/TCP53; TLS SNI | Allow TCP443 không tự allow QUIC/DNS |
| **Direction/state** | Ingress/egress, return path, stateful/stateless | NACL có thể cần chiều về; SG semantics khác |
| **IP family** | IPv4 A/CIDR, IPv6 AAAA/prefix, NAT64 | Sửa IPv4 có thể không sửa lỗi IPv6 |
| **Network topology** | VPC/VNet, subnet/AZ, peering, TGW, hub, VPN | PBR/route propagation tạo tác động gián tiếp |
| **Application/business** | Service, tenant, operation GET/POST, priority | Một port có thể phục vụ nhiều critical flows |
| **Time/lifecycle** | Session age, DNS TTL, conntrack, cert rotation | Existing flows khác new flows |
| **Administrative ownership** | IaC module, resource revision, team, approval | Tránh chỉnh tay rồi bị controller reconcile ghi đè |

### 4.1. Change envelope: định nghĩa “không được vượt quá”

~~~text
Change envelope (ví dụ):
  Provider/project: cloud-prod-1
  Account/VPC: app-prod VPC only
  Source: SG checkout-prod (không toàn VPC)
  Destination: SG private-api-endpoint
  Protocol: TCP
  Port: 443
  Allowed action: insert/adjust one scoped rule with change approval
  Excluded: public CIDR 0.0.0.0/0, ::/0; unrelated DNS/route/TLS
  Environment: canary cohort zone-b first
  Time: approved maintenance/change window
  Automated controllers: IaC/GitOps source of truth must be respected
  Owner/backout: network-oncall and security reviewer
~~~

Nếu thay đổi đòi **mở rộng ra ngoài envelope**, phải dừng và đánh giá lại: phát hiện thiếu rule cho nhiều subnet không cho phép tự động thêm `0.0.0.0/0`. Tham số `source=SG` hay `source=CIDR` phụ thuộc cloud/network product; mô hình chỉ là ví dụ, không giả định mọi firewall chấp nhận source security group references.

### 4.2. Blast radius thực tế khác “số object được sửa”

Sửa **một DNS suffix**, **một default route** hay **một firewall rule ưu tiên cao** có thể tác động hàng nghìn workflows. Blast radius cần đánh giá:

- **Trực tiếp:** flows match đúng rule/suffix/prefix, including healthy consumers.
- **Gián tiếp:** transit VPC/VNet/peering, shared recursive DNS, proxy gateway, egress NAT, service mesh.
- **Theo thời gian:** existing long-lived TCP connections, new connections, cache expiration, drain/rollout.
- **Theo security:** nguồn vốn bị DENY nay được ALLOW; route làm đổi egress path/inspection/geo policy.
- **Theo vận hành:** thay controller rule có gây reconcile loop, mất emergency access, mất monitoring/health check?

Không thể chỉ nói “sửa một rule nên rủi ro nhỏ”. Rủi ro phụ thuộc **bao nhiêu traffic match rule** và vai trò của rule trong hệ thống.

## 5. Lập bản đồ phụ thuộc trước khi chạm cấu hình

~~~mermaid
flowchart LR
  CL["Client Pod/VM"] --> DNS["DNS resolver / private zone"]
  CL --> RT["Source route / PBR"]
  RT --> VPN["VPN / transit / NAT / firewall"]
  VPN --> PE["Endpoint / LB / Service"]
  PE --> TLS["TLS termination / trust"]
  TLS --> HTTP["Gateway / backend / DB"]
  GW["IaC/GitOps controller"] -. "Reconcile" .-> RT
  GW -. "Reconcile" .-> VPN
  GW -. "Reconcile" .-> PE
~~~

Khi change ở chặng nào, liệt kê **upstream consumers, downstream dependencies và controllers**. Một network policy do GitOps quản lý có thể tự revert manual fix; ngược lại một change IaC có thể update nhiều resources hơn diff nhìn qua. Phải đọc **planned diff/effective policy/ownership** từ nguồn được phê duyệt trước khi thi hành.

### 5.1. Source of truth và drift

| Resource | Source of truth thường gặp | Bẫy |
| --- | --- | --- |
| DNS zone | Authoritative DNS/IaC | Sửa resolver cache không sửa record gốc |
| VPN pushed routes | VPN profile/controller | Sửa route local bị reset khi reconnect |
| Cloud SG/NSG | IaC/policy controller | Console hotfix có thể bị reconcile |
| Kubernetes NetworkPolicy | GitOps/Helm/Kubernetes API | Pod labels/namespace selectors thay theo deploy |
| Service mesh policy | Mesh config revision/CRD | Proxy config rollout bất đồng bộ |
| TLS certificate | Secret manager/cert automation | Manual cert rotate không cập nhật các replicas |
| LB listener/targets | Controller/Ingress/TargetGroup/IaC | Backend health và targetPort không đồng nhất |

**Rollback cần trở về state hợp lệ ở cả source of truth và dataplane**, không chỉ đổi lại một dòng config tại một node.

## 6. Baseline: đo điều gì trước khi sửa?

Một change không có baseline sẽ khó kết luận **có thực sự cải thiện hay do traffic thay đổi**. Thu snapshot/read-only và metrics trong cửa sổ đủ đại diện:

- **Tình trạng lỗi:** error counts, tỷ lệ failures theo request attempts và unique operations (nếu có), các exception `UnknownHost`/`ConnectException`/`Read timed out`/`Connection reset`.
- **Hiệu năng:** TCP connect latency, RTT/loss/retrans, TLS handshake latency, HTTP p50/p95/p99, 4xx/5xx, gateway upstream timeout.
- **Security:** deny events expected, allow policy hits, unauthorized source attempts, TLS verification/identity checks, DNS leak alarms.
- **Capacity:** traffic mix/QPS, pending/active pool connections, CPU, conntrack/NAT port pressure, BGP route stability.
- **Topology/config:** effective DNS answers, route get, firewall rule rev/priority, Pod/service endpoints, certificate ID/expiry.
- **Controls:** cùng operation từ một nguồn khỏe, public control nếu private networking, source khác AZ, IPv4 và IPv6 khi hệ thống hỗ trợ.

### 6.1. Một bảng baseline đúng nghĩa

| Chỉ số | Window trước (ví dụ) | Nguồn và cách tính | Lưu ý |
| --- | --- | --- | --- |
| TCP connect failure zone-b | 61/500 attempts (12,2%) | App client logs, exact query E-031 | Count attempts, có retry |
| TCP connect failure zone-a | 1/520 (0,19%) | Cùng query/labels | Healthy control |
| HTTP 5xx | 85/540 gateway responses (15,7%) | Gateway metric E-032 | Population khác client attempts |
| TLS verify failures | 0/200 thử được ghi | Client TLS metrics E-033 | Không suy toàn service |
| Unauthorized connection ALLOW | 0 trong test scope | Firewall/negative test E-034 | Không phải bảo đảm tuyệt đối |
| Connect p95 (success only) | 110 ms | Client histogram E-035 | **Loại timeouts**, có selection bias |

Đây là **số liệu giả định**. Baseline phải có **timestamp UTC, query text, metric labels, numerator/denominator và sample size**, không chỉ “đỏ trước, xanh sau”. Percentile **chỉ tính successful connects** có thể đẹp lên khi các connect chậm **timeout và bị loại khỏi mẫu**; cần theo dõi **failure rate song song**.

### 6.2. Không so hai cửa sổ khác dân số

Nếu trước change có 500 requests từ zone-b và sau change chỉ có 5 vì traffic đã chuyển vùng, tỷ lệ lỗi 0/5 **không đủ** nói thay đổi đã chữa lỗi. So **cùng cohort, identity, operation, address family, traffic class, retry behavior**; nếu không thể, nêu sự khác biệt và dùng canary/controlled synthetic probes an toàn.

## 7. Định nghĩa tiêu chí thành công theo từng lớp

| Lớp | Positive success criterion | Negative/security criterion | Bằng chứng |
| --- | --- | --- | --- |
| **DNS** | FQDN hợp lệ nhận đúng A/AAAA/CNAME ở resolver/view được phép | Internal queries không rò public DNS; wrong view không được dùng | Client DNS logs, resolver answers, TTL |
| **IP route** | Route tới **DNS IP** và **service IP** qua đúng next hop/interface | Không tạo default route sai, không bypass inspection | Effective routes, flow logs |
| **TCP** | SYN/SYN-ACK/ACK; connect RTT/error rate về ngưỡng | Unauthorized source TCP vẫn bị deny | Client/server captures, firewall decisions |
| **TLS** | Hostname/SNI/SAN/CA và mTLS handshake verify PASS | Invalid cert/identity vẫn bị reject | TLS/client/proxy logs, policy |
| **HTTP** | Endpoint operation phù hợp có status/latency đạt SLO | Unauthorized operation vẫn 401/403, không fail-open | Gateway/backend request IDs |
| **Application/business** | Transaction **đúng** và không duplicate/loss | Retry không tạo double charge, authz còn áp | Business audit logs/idempotency |
| **Reliability** | Không regression ở healthy cohorts, p95/p99/retries trong guardrail | Không overload gateway/DB/conntrack | Metrics/traces, capacity alerts |
| **Observability** | Log/trace/flow correlation còn đầy đủ | Không vô hiệu security logging/sensitive-data controls | Telemetry completeness |

**Một TCP probe PASS không phải tiêu chí đầy đủ** khi sự cố là TLS handshake hoặc HTTP application latency. Ngược lại, HTTP 200 qua một **proxy** chưa chứng minh direct private path đã khôi phục; ghi rõ nơi DNS giải tên và actual TCP peer.

## 8. Viết tiêu chí thành công thành điều kiện đo được

Các câu “dịch vụ chạy lại”, “network ổn định”, “không còn lỗi”, “latency tốt” khó nghiệm thu vì thiếu **định nghĩa dữ liệu**. Một tiêu chí tốt cần đủ: **chỉ số + nguồn đo + ngưỡng + mẫu số + cửa sổ + cohort + ngoại lệ + người xác nhận**.

### 8.1. Chuyển câu mơ hồ thành tiêu chí S.M.A.R.T.

~~~text
Mơ hồ:
  Sau khi mở rule, API thanh toán phải khỏe.

Có thể nghiệm thu (ví dụ, chưa phải production SLO):
  Trong 15 phút sau khi policy được xác nhận active ở zone-b,
  với ít nhất 300 authorized synthetic GET /ready từ
  3 source Pods thuộc nhóm checkout (mỗi Pod ≥50 attempts):

    - TCP connect success ≥99% (successful attempts / all attempts)
    - TLS hostname verification PASS trên tất cả samples
    - HTTP 2xx/expected response ≥99%, theo exact request identity
    - TCP connect p95 <250ms trong mẫu successful connects,
      và connect failure rate phải được đánh giá độc lập
    - Không có unauthorized traffic được ALLOW trong
      negative tests đã được duyệt
    - Healthy zone-a không tăng 5xx hoặc p95 > guardrail

  Điều kiện phụ:
    Fresh connections bắt buộc được thử; pooled connections
    không được dùng làm bằng chứng duy nhất cho rule mới.
~~~

Ngưỡng `99%`, `250ms`, `300 attempts`, `15 phút` chỉ là **ví dụ giả định** để luyện kỹ thuật viết tiêu chí. Production phải chọn theo baseline, traffic, SLO, rủi ro và chính sách; một transaction phụ thuộc business state có thể không phù hợp để gửi 300 lần. Với low traffic hoặc request có side effects, dùng **synthetic endpoint an toàn**, identity test, read-only operation hoặc telemetry đã được cấp phép thay vì spam request.

### 8.2. Công thức tỷ lệ và bẫy retry

Với attempts:

\[
\text{ConnectSuccessRate}=\frac{\text{số TCP attempts thành công}}{\text{tổng TCP attempts được quan sát}}\times100\%.
\]

Với logical operations:

\[
\text{BusinessSuccessRate}=\frac{\text{unique operations thành công}}{\text{tổng unique operations hợp lệ}}\times100\%.
\]

**Hai tỷ lệ này không bằng nhau** khi mỗi operation có nhiều retries; một operation cuối cùng thành công sau hai lần timeout vẫn để lại **hai failed TCP attempts** và có thể làm tăng tải hệ thống. Nên công bố cả **attempt-level** và **logical-operation-level** tùy mục tiêu, kèm query/how-to-deduplicate.

### 8.3. Percentile và điều kiện phủ mẫu

- So p95/p99 **trên cùng loại requests/cohorts**; không so p95 của healthy traffic với failure window đã loại timeout.
- Nếu metric latency chỉ ghi những requests trả lời thành công, phải hiển thị **error/timeout ratio** bên cạnh.
- Nếu `0/5` failures trong 5 attempts, không thể suy “tỷ lệ lỗi chắc chắn 0%”. Có thể báo **0 lỗi quan sát trên 5 phép thử** và uncertainty lớn.
- Guardrail cần độ phủ đủ: sample count, interval, missing telemetry, exact labels và scrape delay.
- Nếu có vùng traffic cực ít, dùng **sentinel probes đã được phê duyệt** và đặt điều kiện riêng; không tự gộp vào traffic lớn để làm đẹp chỉ số.

## 9. Đặt rollback triggers trước khi bấm áp dụng

**Rollback trigger** không nên phụ thuộc một người nhận xét “khách hàng phản ánh nhiều”. Các mức quyết định nên phân biệt:

| Mức | Điều kiện điển hình | Hành động |
| --- | --- | --- |
| **STOP/ABORT ngay** | Thay đổi ra ngoài envelope, vi phạm bảo mật, mất đường quản trị, unauthorized traffic thành ALLOW, TLS verify bị tắt | Dừng rollout, khôi phục an toàn theo runbook, báo security/incident commander |
| **ROLLBACK có điều kiện** | Metric guardrail vượt ngưỡng trong cửa sổ đã định, canary regression đủ mẫu, route loop, reconnect failure | Đóng băng tăng phạm vi, xác minh dữ liệu, revert về safe revision theo owner |
| **HOLD/INVESTIGATE** | Telemetry thiếu/sampling thấp, kết quả nhiễu, DNS TTL chưa hết, low traffic, log ingestion lag | Không tăng canary; thu thêm bằng chứng/đợi điều kiện định trước |
| **CONTINUE** | Primary success + safety guardrails PASS, sample/coverage đủ, không có blockers | Tăng dần theo approved phases |
| **ACCEPT/CLOSE** | Đạt nghiệm thu trên phạm vi yêu cầu và observation window, reviewer ký | Giữ cấu hình, theo dõi và bàn giao |

### 9.1. Một bảng điều kiện minh họa

~~~text
Change: CHG-247 — allow scoped TCP/443 to endpoint E

Abort ngay (zero tolerance trong phạm vi test):
  - Any unexpected successful connection from explicitly
    unauthorized negative-test source
  - Rule scope ngoài SG checkout-prod hoặc dst endpoint E
  - TLS verification disabled hoặc public ingress bị mở
  - Emergency admin access tới network controller mất

Rollback khi metrics vượt ngưỡng (mẫu giả định):
  - 5xx của healthy zone-a tăng >2 điểm phần trăm so baseline
    trên hai cửa sổ liên tiếp 5 phút, min 200 requests/window
  - p95 TCP connect zone-a tăng >50% và >200 ms tuyệt đối
    trong 2 cửa sổ liên tiếp, min 200 successful attempts
  - Endpoint policy deny count tăng mạnh ở cohort healthy,
    sau khi kiểm traffic volume/measurement semantics

Hold, chưa rollout rộng:
  - Client/proxy logs missing >20% so gateway attempts
  - DNS TTL propagation chưa đủ, canary có <50 attempts
  - Flow logs chưa phản ánh policy revision mới
  - Divergent IPv6 result mà chưa biết root cause

Go (canary):
  - ≥300 safe test attempts / 15 min
  - success criteria và safety criteria đều đạt
  - hai nguồn DNS/transport/application độc lập nếu có thể
~~~

**Không áp dụng nguyên xi các threshold ví dụ.** Với outage đang diễn ra, incident commander có thể phê duyệt emergency change có guardrails khác, nhưng vẫn phải ghi **ai quyết định, vì sao, rủi ro và cách xác minh**. Nếu một trigger không thể đo do telemetry không sẵn có, **không giả vờ nó đang được giám sát**: ghi blocker và chọn biện pháp an toàn hơn.

### 9.2. Ngưỡng dừng có thể do một tín hiệu duy nhất

Tín hiệu bảo mật có thể **không cần hai cửa sổ hoặc 300 samples**. Chỉ cần một successful connection ngoài phạm vi allowlist trong negative test được phê duyệt đã đủ dừng ngay. Đây là **guardrail bất đối xứng**: giảm 5xx cần mẫu đủ; vi phạm policy có thể đòi fail closed ngay.

### 9.3. Ngưỡng về dịch vụ phải tính độ trễ của telemetry

Nếu metrics scrape mỗi 30 giây, flow logs aggregate 60 giây, backend traces tail-sample và query có lag vài phút, trigger “rollback sau 1 giây khi không thấy log” không có nghĩa. Cần:

- Sampling/evaluation interval rõ.
- Alarm delay và rule cho missing data.
- Phạm vi cohort/region/family.
- Event time vs ingest time.
- Nguồn thứ hai để xác nhận khi dữ liệu nhiễu.

**Đừng biến thiếu telemetry thành bằng chứng hệ thống khỏe.**

## 10. Phân biệt STOP, ROLLBACK, FAILOVER và FORWARD FIX

| Chiến lược | Khi phù hợp | Rủi ro/điều kiện |
| --- | --- | --- |
| **Stop rollout** | Chưa mở rộng canary, chưa cần revert cohort đang tốt | Giữ tình trạng partial rollout, cần theo dõi |
| **Rollback** | Thay đổi reversible, có previous safe revision và quyền thực thi | Có thể gây gián đoạn sessions/convergence |
| **Failover** | Primary path/zone hỏng, alternate path đã test và đủ capacity | DNS TTL, LB drain, data consistency, security boundaries |
| **Forward fix** | Không thể hoàn nguyên an toàn hoặc rollback gây lỗi lớn hơn | Bắt buộc có approval, limited scope, observation |
| **Traffic isolation** | Một backend/canary IP lỗi | Cần giữ healthy capacity và tránh bỏ kiểm bảo mật |
| **Kill switch / feature flag** | Tính năng client/app có đường tắt được thiết kế | Không tương đương rollback route/firewall nếu dataplane còn sai |

**Forward fix không phải lựa chọn mặc định để tránh trách nhiệm rollback.** Nếu rollback không khả thi do schema/data/cert hoặc kết nối dài hạn, phải ghi rõ **point of no return** và biện pháp hồi phục an toàn thay thế trước change.

### 10.1. Ví dụ rollback bị chặn bởi phiên bản không tương thích

Giả sử change triển khai ứng dụng v2 và DB schema được migrate theo hướng chỉ v2 đọc. Revert application image về v1 có thể khiến v1 **không đọc được dữ liệu** hoặc phá tính toàn vẹn; đây **không còn là rollback một lệnh**. Cần thiết kế **expand/contract schema**, compatibility window, data backup/restore constraints và owner liên quan. Bài mạng vẫn phải xét khi thay DNS/LB/proxy đi kèm release ứng dụng — rollback network có thể trỏ về backend version không còn tương thích.

## 11. Chụp trạng thái và rollback plan có thể thực thi

Một rollback plan tốt trả lời:

1. **Target state** là gì: previous config revision, last known good hay safe approved alternative?
2. **Snapshot** có đầy đủ những resource liên quan không: ingress, egress, route/forwarding, DNS zone links, TLS cert refs, controller revisions?
3. **Ai có quyền** revert? Account/project/cluster/region/tenant đúng? Có MFA/approval/out-of-band access không?
4. **Thứ tự phụ thuộc** khi revert? Ví dụ rollback app before/after changing LB targets; route path and firewall dependencies.
5. **Lệnh/quy trình** đã dry-run/validated trong staging được cấp phép chưa, nếu có?
6. **Dấu hiệu tiến trình:** controller accepted ≠ dataplane converged; cần check effective state.
7. **Thời gian và quan sát:** TTL, convergence, drain, connection lifetime, stale DNS caches.
8. **Khi rollback không hiệu quả:** escalation/forward-fix runbook, owners, communication channel.

### 11.1. Bảng rollback readiness

| Thành phần | Pre-change evidence | Revert method | Post-revert validation |
| --- | --- | --- | --- |
| SG/NSG/firewall | Rule ID, priority, scope, revision, effective policy | Revert IaC/policy revision được approved | Dataplane verdict đúng, allow+deny tests |
| Route/PBR/VPN | Route table version, next hop, propagation status | Revert prefix/next hop/controller policy | Route lookups, bidirectional TCP, no blackhole |
| DNS A/AAAA/CNAME | Zone/record TTL, authoritative view, revision | Restore record/zone version qua owner | Resolution theo nhiều resolvers sau TTL |
| Kubernetes policy | Git commit/CRD revision, selectors, Pod labels | Revert manifest/GitOps commit | Policy effective on Pods, ingress/egress |
| TLS cert/trust | Secret version, serial/SAN/expiry, trust chain | Rotate back chỉ khi cert/key còn hợp lệ | TLS verify, mTLS, revocation/security |
| LB/mesh targets | Listeners/target group/routes/health states | Restore policy/weight/targets | New+existing connections, HTTP response |

### 11.2. “Apply thành công” không phải “rollback thành công”

~~~text
IaC/controller:
  Revision R-27 restored successfully.

Dataplane:
  Zone-b vẫn có old connections qua R-28,
  conntrack state/Proxy config chưa được refresh
  hoặc các edge nodes chưa hội tụ.

Result:
  Controller reports SUCCESS,
  nhưng TCP flow checks còn sai.
~~~

Nghiệm thu hoàn nguyên yêu cầu **effective state và traffic outcome**, không dừng ở exit code 0 của CLI. Đọc logs/route/firewall counters/canary theo thời gian phù hợp; không xóa conntrack/kill sockets toàn cục để “ép rollback có tác dụng” nếu chưa có thay đổi riêng được phê duyệt.

## 12. Các điểm khó hoàn nguyên theo tầng mạng

| Tầng | Vì sao rollback không tức thời? | Cách lên kế hoạch |
| --- | --- | --- |
| **DNS** | TTL/negative cache, JVM/browser cache, resolver propagation | Window vượt TTL, theo dõi client chosen IP và old/new answers |
| **BGP/routing** | Neighbor convergence, route dampening, BFD policy, asymmetric paths | Check active routes và chiều về; tránh route flap |
| **VPN** | Rekey/session lifecycle, pushed routes, per-app policy, reconnect | Kiểm existing sessions vs fresh reconnect |
| **NAT/conntrack** | Old state lưu mapping/decision, ephemeral ports, sticky flows | Check new flows và established flows riêng |
| **Firewall/SG** | Stateful established traffic có thể sống khác new traffic | New connection positive/negative checks |
| **LB/service mesh** | Health/drain, proxy xDS/config propagation, connection pools | Check per proxy/zone, new/reused connections |
| **TLS cert/trust** | Secret propagation, cert revocation, client trust cache/session reuse | Xác minh cert chain/hostname/serial sau rotate |
| **MTU/MSS** | Session MSS negotiated lúc SYN, PMTUD state | Fresh TCP sessions/bidirectional path |
| **App/database** | Stateful side effects, schema/data compatibility | Expand/contract, backup, data integrity/idempotency |

**Đối với TLS certificates:** rollback về chứng thư cũ có thể **không an toàn** nếu nó đã bị compromise/revoked/expired. Trong trường hợp đó phải **forward-fix trust/cert** được security owner phê duyệt, không phục hồi một private key không còn đáng tin.

## 13. Thiết kế canary theo luồng mạng, không chỉ theo Pod

Canary tốt giảm blast radius nhưng vẫn chạm **đúng đường lỗi**. Tăng 5% traffic qua app deployment chưa chắc đủ thử route giữa zone-b và private endpoint, vì 5% ấy có thể toàn từ zone-a.

### 13.1. Chọn cohort theo lỗi

~~~text
Observed defect:
  TCP connect timeout chỉ ở source Pods zone-b → endpoint E.

Canary:
  3 authorized source Pods zone-b, tất cả cùng policy route path,
  với test operations read-only/health được chủ dịch vụ chấp thuận.

Control:
  3 source Pods zone-a đang healthy;
  một nhóm source không được phép (negative test, trong lab).

Phases:
  P0: read-only precheck + exact config diff
  P1: canary zone-b scoped rule (không phải toàn subnet)
  P2: đủ mẫu/guardrails → expand zone-b đúng affected workloads
  P3: cross-zone regression + watch recovery window
~~~

Nếu policy không hỗ trợ isolate theo Pod/security-group/cohort ở cùng resource, **không giả vờ rằng đã làm canary 5%**; cần cơ chế triển khai tuần tự ở vùng/route table khác hoặc maintenance window, hoặc đánh dấu full blast radius và tăng mức phê duyệt.

### 13.2. Một thay đổi shared DNS thường khó canary

Sửa record A cho hostname dùng toàn công ty có thể tác động mọi client theo TTL khác nhau. Có thể dùng **test FQDN/split-horizon view riêng, weighted routing, scoped resolver policy hoặc staging zone** nếu được thiết kế và được phép. Nhưng **không tạo một tên test trông giống production với certificate không hợp lệ** rồi suy từ test ấy sang production; giữ Host/SNI/trust và đường đi tương đương khi đánh giá.

### 13.3. Đừng để canary che sự cố hiếm

Canary chỉ PASS 10 requests không đại diện long-lived sessions hoặc client reconnect mỗi 30 phút. Nếu lỗi liên quan idle timeout 60s, phải có phép thử **sau ít nhất một chu kỳ idle**; nếu lỗi DNS cache TTL 300s, cần kiểm **client fresh lookup và cache-expiry**. Observation window phải **phản ánh cơ chế lỗi**, không tùy tiện 5 phút cho mọi change.

## 14. Positive tests, negative tests và regression tests là ba nhóm riêng

Một lỗi đã biến mất trên nguồn bị ảnh hưởng **chưa đủ** để chấp nhận change. Cần các phép thử xác minh:

1. **Positive** — flow *được phép* và *từng lỗi* nay hoạt động đúng theo hợp đồng.
2. **Negative/security** — flow *không được phép* **vẫn thất bại theo chính sách**, không fail-open.
3. **Regression** — những flow trước đó khỏe vẫn khỏe, gồm ứng dụng, đường khác, IPv6, site/AZ và session lifecycle.

### 14.1. Ma trận test đầy đủ cho firewall TCP/443

| Test | Source | Destination | Expected | Vì sao |
| --- | --- | --- | --- | --- |
| P1 | Checkout zone-b (authorized) | Private endpoint E TCP/443 | Connect + TLS + safe HTTP PASS | Chứng minh lỗi gốc đã hết |
| P2 | Checkout zone-a (authorized control) | E TCP/443 | Không regression | Chứng minh không phá đường đang khỏe |
| P3 | Checkout zone-b | E qua FQDN/certificate chuẩn | DNS + Host/SNI PASS | Tránh TCP-by-IP che DNS/TLS |
| P4 | Checkout zone-b | E IPv6, nếu được hỗ trợ | Theo thiết kế IPv6 | Chặn giả thành công chỉ IPv4 |
| N1 | Namespace/team **không được phép** | E TCP/443 | DENY theo policy | Không mở allow-all |
| N2 | Authorized source | Destination ngoài change scope | Không tự mở thêm | Bảo vệ destination boundary |
| N3 | Authorized source | E TCP/22 hoặc port không định | DENY theo policy | Chứng minh port scope |
| N4 | App identity không có API permission | E đúng network path | HTTP 401/403/AccessDenied | Mạng mở không bỏ qua authz |
| R1 | Healthy service khác chung gateway | Các endpoint cũ | Không tăng 5xx/latency | Bảo vệ shared infrastructure |
| R2 | Long-lived/pooled connection | E | Không reset/timeout bất thường | Chặn regression stateful |

**Chỉ dùng N1/N2/N3 nếu được security/network owner cho phép test.** Trên production, có thể dùng **existing deny logs hoặc lab** thay vì chủ động tạo probes trái policy. Một phép thử “DENY” có thể hiện timeout, RST, ICMP reject hoặc HTTP 403 tùy tầng; định nghĩa expected outcome phải **đúng với loại policy**, không mặc định “mọi DENY đều có TCP timeout”.

### 14.2. Không dùng một HTTP 200 để nghiệm thu

HTTP 200 có thể đến từ **proxy cache**, trang health không có DB dependencies, hoặc backend khác. Ghi:

- Actual client **process/source** và **remote peer** (direct endpoint hay HTTP proxy).
- FQDN/Host/SNI, certificate verification và IP family.
- HTTP method/path expected, response code/body semantics, request ID.
- Account/role/test identity đúng phạm vi.
- Operation có side effects hay không; không replay production mutation.
- Quan sát backend/gateway log để xác nhận **đúng resource được test**.

## 15. DNS remediation: TTL, views, cache và tiêu chí hoàn nguyên

### 15.1. Sai lầm phổ biến

Một người sửa bản ghi A `portal.corp.example` từ `10.42.7.11` sang `10.42.7.12`, chạy `dig @authoritative` thấy answer mới và kết luận **thành công**. Nhưng:

- Resolver phụ của client còn answer cũ trong cache.
- JVM/client giữ TCP pooled socket đến IP cũ.
- Private DNS view ở VPC A đúng nhưng resolver trên VPN/on-prem vẫn public/sai.
- AAAA record trỏ sang IPv6 không reachable.
- TTL/negative cache khiến một số clients chưa thấy record mới.
- CNAME chain có target không thuộc cùng zone/view.

### 15.2. Ghi expected answers theo nguồn

~~~text
Before:
  app client in VPC A: portal.corp.example → 10.42.7.11
  VPN client on-prem:  portal.corp.example → 10.42.7.11
  other VPC:           public DNS answer (bất thường so với policy)

Desired:
  VPC A + approved VPN: A=10.42.7.12, TTL theo chính sách
  Untrusted public resolvers: không nhận private record (fail closed)
  IPv6 AAAA: theo dual-stack design; không tự xóa/disable

Validation:
  OS default lookup theo process source + explicit trusted resolver
  chosen-IP của ứng dụng, route đến IP mới, TCP/TLS/HTTP
~~~

**Không query tên nội bộ qua public DNS để “test leak” nếu policy cấm.** Dùng resolver logs/telemetry/lab được phê duyệt và kiểm DNS leak dưới quyền an toàn.

### 15.3. Các phép đo chỉ đọc theo nguồn

~~~bash
# Linux; không sửa record hay xóa cache.
date -u '+%Y-%m-%dT%H:%M:%SZ'
getent ahosts portal.corp.example
dig portal.corp.example A
dig portal.corp.example AAAA
dig portal.corp.example CNAME
ip -4 route get 10.42.7.12

# Hỏi DNS server trusted cụ thể CHỈ khi đã được phép:
dig @10.20.0.53 portal.corp.example A
~~~

~~~powershell
# Windows: DNS và route, không clear cache.
(Get-Date).ToUniversalTime().ToString('o')
Get-DnsClientServerAddress
Resolve-DnsName portal.corp.example -Type A
Resolve-DnsName portal.corp.example -Type AAAA
Get-DnsClientCache | Where-Object { $_.Entry -like '*corp.example*' }
~~~

`dig @10.20.0.53` trả đúng **không chứng minh OS/app chọn resolver đó**. `getent`/`Resolve-DnsName`/Java DNS cache cũng có thể khác; cần ghi resolver policy, chosen IP và giai đoạn request thực.

### 15.4. Điều kiện rollback DNS

~~~text
Abort:
  - Internal FQDN rò ra public DNS/view trái policy.
  - VPC/region unrelated resolve sai private IP.
  - TLS SAN/SNI mismatch do đổi hostname/target.

Rollback candidate:
  - Restore record revision old qua authoritative source.
  - Verify answer across each approved resolver/view after
    TTL/cache propagation; new sessions kiểm lại.

Important:
  Nếu old endpoint đã bị xóa/compromised, không khôi phục
  record về IP chết; cần safe forward fix hoặc traffic isolation.
~~~

**Thời điểm rollback DNS bắt đầu không phải thời điểm mọi client sẽ thấy kết quả cũ.** Phải ghi **TTL/negative TTL, cache invalidation policy, recursive resolver coverage** và giới hạn quan sát.

## 16. Route/VPN/BGP remediation: kiểm hai chiều và điều kiện hội tụ

Một route mới từ `10.20.0.0/16` qua VPN hub đến `10.42.7.0/24` có thể sửa TCP timeout ở chiều đi nhưng tạo asymmetric routing, CIDR overlap hoặc bypass firewall. Trước thay đổi, thu:

- Source/destination IPs, route table/PBR/VRF, next hop, more-specific routes.
- **Return path** đến source subnet, NAT/SNAT behavior và firewall statefulness.
- VPN tunnel session/BGP peer state, advertised/received prefixes, route priority.
- Control-plane revision và effective dataplane routes.
- Network guardrails: default route, private/public egress policy, peering/transit connectivity.

### 16.1. Linux route probes chỉ đọc

~~~bash
# Trên source/client đúng namespace:
ip -4 route get 10.42.7.12
ip -4 route
ip -4 rule
ip -6 route

# Route to DNS resolver có thể khác route to service.
ip -4 route get 10.20.0.53
~~~

### 16.2. Kiểm định tuyến không chỉ từ client

~~~text
Client route to service:     via vpn0 -> hub
Hub route to endpoint:       via transit -> endpoint VPC
Endpoint return to client:   via ? -> transit/VPN
Firewall path:               allow TCP/443 và established return

Expected after:
  Both forward and return path satisfy policy.
  SYN/ACK reaches client; TLS/HTTP operation passes.
~~~

**`traceroute`/`tracert` dừng một hop không tự chứng minh route hỏng**, vì ICMP TTL exceeded có thể không được hỗ trợ hoặc bị lọc trong cloud fabric/VPN. Dùng route metadata, flow logs, counters và TCP probes đúng port.

### 16.3. Điều kiện rollback định tuyến

- Route loop/blackhole mới ở một prefix ngoài change envelope.
- BGP route flapping/convergence không dừng trong window đã phê duyệt.
- Default route public egress bị chuyển sang đường bypass inspection.
- Reachability của critical management/control-plane endpoints bị mất.
- Positive tests chỉ pass một chiều hoặc một AZ, healthy cohorts regression.

Khi rollback cần tránh route flap: không liên tục đổi route theo vài kết quả `ping`. Chốt stabilization window và owner có quyền quan sát BGP/VPN dataplane; nếu không có out-of-band access thì **dừng trước khi thực hiện change có thể cắt đường quản trị**.

## 17. Firewall remediation: stateful/stateless và negative tests

Trong môi trường cloud hoặc on-prem:

- **Stateful SG/firewall** thường theo dõi connection state: flow đã established có thể vẫn hoạt động khi thay rule, nhưng **new connections** nhận verdict mới.
- **Stateless NACL/filter** cần xét ingress/egress và ports ở chiều return; TCP ephemeral source port không phải destination port của service.
- **Rule order, priority, group references, implicit deny** khác nhau theo product: “rule R-24 added” không chứng minh nó là rule **effective** được match.
- **Kubernetes NetworkPolicy** có semantics riêng, cần xét Pod selectors/namespace/egress+ingress và CNI enforcement. Một NetworkPolicy chuẩn thường drop packets, không trực tiếp trả HTTP 403.
- **Firewall TCP/443** không đồng nghĩa allow DNS UDP/TCP53, ICMPv6 PMTUD/ND, UDP/443 QUIC hoặc UDP VPN transport.

### 17.1. Counter và session effects

~~~text
T0 before:
  New SYN from source A → deny R-24.
  Existing unrelated established sessions → PASS.

T1 after scoped rule:
  New SYN from source A → allow R-28, SYN/ACK received.
  Unauthorized source B → deny R-24/default rule.

T2 after rollback R-28:
  New SYN source A → deny again (the original state).
  Existing connections may persist for a time because of
  conntrack/stateful behavior; inspect before closing incident.
~~~

**Không kết luận rollback policy bị lỗi chỉ vì một established TCP connection vẫn nhận data.** Muốn kiểm thay đổi rule, phải có **fresh connection attempts**, và separately đo existing sessions nếu policy yêu cầu cắt ngay. Nếu xử lý incident an ninh yêu cầu chấm dứt connections đang sống, đó là một **biện pháp riêng có blast radius** (session termination/conntrack eviction) cần security approval.

### 17.2. Read-only diagnostics

~~~bash
# Linux nếu quyền cho phép; không chỉnh rules.
sudo nft -a list ruleset
sudo iptables -S
sudo ip6tables -S
ss -tan
~~~

Các lệnh có thể không phản ánh dataplane của CNI eBPF, cloud SG, service mesh hoặc proxy; cần telemetry tại enforcement point phù hợp. Một rule trong `nft list ruleset` không bảo đảm packet thực đi qua chain đó. Không dùng `iptables -F`, `nft flush ruleset` hay mở `0.0.0.0/0` để “thử”.

## 18. MTU/MSS/TLS và HTTP: sửa đúng tầng, nghiệm thu đúng tải

### 18.1. MTU/PMTUD

Triệu chứng: TCP handshake PASS, request nhỏ PASS, HTTPS upload/response lớn treo qua VPN tunnel. Giả thuyết: **PMTUD black hole/MTU mismatch**, không phải DNS. Trước khi đổi MTU/MSS:

- Ghi **inner path MTU và outer tunnel overhead**, IPv4/IPv6, header/IPsec/VXLAN, actual packet size.
- Ghi ICMPv6 Packet Too Big (PTB) hoặc IPv4 Fragmentation Needed có được phát/chuyển tới source không.
- Ghi TCP MSS trong SYN/SYN-ACK; MSS clamp thay đổi **chỉ ảnh hưởng new TCP connections**.
- Xem TCP retrans/packet loss và large-vs-small response control.

**MTU 1500 → MSS 1460 trên IPv4/TCP cơ bản** giả định 20B IPv4 + 20B TCP không options, còn IPv6 base header 40B + TCP 20B cho MSS 1440 khi MTU 1500; khi có TCP options/tunnels phải tính thực tế. **IPv6 routers không fragment packets trên đường**; PTB/PMTUD đặc biệt quan trọng. Không thay MTU toàn host theo phỏng đoán, vì có thể phá traffic khác.

### 18.2. TLS certificates/trust và rollback

Thay TLS cert hoặc trust store để chữa `SSLHandshakeException` cần:

- FQDN/SNI, SAN, CA chain, expiry, mutual TLS identity và thuật toán được policy cho phép.
- Chứng minh kết nối TCP đã established, TLS failure xảy ra ở handshake/verification.
- Cert/trust distribution tới các replicas/edge proxies và clients, rotated secret versions.
- Negative security tests: **invalid hostname/cert và identity không được phép vẫn bị từ chối** (trong lab hoặc logs hợp lệ).
- Rollback chỉ nếu cert cũ **còn hợp lệ và không compromised/revoked**, nếu không dùng safe forward fix.

**Không dùng `curl -k`/`--insecure`, tắt hostname verification hoặc chuyển HTTP plaintext làm acceptance test.** Một test “200 OK” khi client đã vô hiệu TLS validation là **regression bảo mật**, không phải success.

### 18.3. HTTP/backend timeout

Nếu JVM nhận HTTP 504 từ gateway sau 2s, tăng TCP connect timeout không sửa proxy upstream deadline hay backend DB pool. Tiêu chí nên phân:

~~~text
DNS:       correct answer at request time
TCP:       established + actual remote peer
TLS:       certificate/hostname verified
Gateway:   504 rate, upstream elapsed time, request ID
Backend:   accepted timestamp, queue/DB/processing, response sent
Business:  operation result/idempotency status
~~~

Rollback của client read timeout có thể **không hủy side effects đã xảy ra** trên backend. Với `POST /charge`, retry chỉ theo API idempotency contract; không replay production transactions để chứng minh “đã sửa”.

## 19. Kubernetes, cloud và shared infrastructure: khắc phục cần đúng owner

Một Service Kubernetes trả `Connection refused` có thể do port/targetPort sai, Pod chưa listen, EndpointSlice không có endpoints, CNI policy, mesh route, node/zone network path hoặc phía proxy tạo RST. Đừng sửa NetworkPolicy chỉ vì có từ “network” trong exception.

### 19.1. Thu metadata Kubernetes chỉ đọc trước thay đổi

~~~bash
kubectl config current-context

# Source/destination Pods và labels thực tế:
kubectl get pods -n checkout -o wide --show-labels
kubectl get pods -n payments -o wide --show-labels

# Service, port mapping và actual backend endpoints:
kubectl get svc payments -n payments -o yaml
kubectl get endpointslices -n payments \
  -l kubernetes.io/service-name=payments -o yaml

# Current policies tại cả source và destination:
kubectl get networkpolicy -n checkout -o yaml
kubectl get networkpolicy -n payments -o yaml
~~~

Các tên namespace/Service là ví dụ, không chạy ở cluster bất kỳ trước khi xác nhận context. `kubectl get -o yaml` có thể chứa annotations/config nhạy cảm; xử lý theo quyền truy cập. **Snapshot hiện tại không chứng minh trạng thái ở thời điểm lỗi trước đó**: với case sau rollout, cần audit events, GitOps revision, image digest và timestamps.

### 19.2. Scope và rollback cho NetworkPolicy/Service

| Object | Scope và rủi ro | Điều kiện nghiệm thu |
| --- | --- | --- |
| NetworkPolicy | Pod/namespace selectors, egress/ingress, selected ports | Affected source allowed; unauthorized source remains isolated |
| Service | `port/targetPort`, selectors, traffic distribution | Client → Service VIP → correct endpoints; backend listener đúng |
| EndpointSlice | Readiness/terminating flags, endpoint IPs/zones | Correct targets Ready; rollout/drain không gây reset |
| Ingress/Gateway | Host/path/SNI/route weights, TLS termination | Correct HTTP backend, security policy, certificate verified |
| Service mesh policy | mTLS/authorization/upstream cluster, proxy propagation | Envoy/waypoint effective config và proxy logs khớp |

Rollback Kubernetes manifest **không tự động quay lại Pod UID hay network sockets cũ**; controllers có thể recreate Pods và existing connections có thể reset. Ghi canary cohort, drain strategy và source of truth. **Không dùng `kubectl delete pod` hoặc nới NetworkPolicy để thử** khi chưa có phê duyệt.

### 19.3. Cloud private endpoint và hybrid networks

Đối với AWS interface/gateway endpoint, Azure Private Endpoint, Google Cloud PSC hoặc hybrid VPN/peering:

- Khẳng định **endpoint type** trước khi chọn rule: gateway endpoint và interface endpoint có semantics DNS/routes/security khác nhau.
- Kiểm control-plane **approval/provisioning** và effective private IP/ENI/NIC, VPC/VNet association, DNS private view.
- Nếu traffic hybrid, kiểm source VPN pool, forwarder DNS, routing 2 chiều, transit hub, security policy và endpoint access restrictions.
- **Không bật public access để thử** nếu yêu cầu private-only; đây là thay đổi security posture có thể rất rộng.
- Rollback có thể để lại stale DNS cache và LB/endpoint connections, vì vậy test **actual chosen remote IP** và fresh connections.

### 19.4. Thay đổi cloud resource không luôn có tính nguyên tử

Một operation cloud API có thể báo success khi control-plane đã chấp nhận nhưng dataplane **đang hội tụ**. Một số provider resources có version, ETag, propagation delay và eventual consistency. Runbook cần:

~~~text
Precondition: resource revision R1, correct account/region
Request:       desired update R2 (approved)
Accepted:      control-plane reports success
Converged:     all required dataplane/edge endpoints show R2
Validated:     expected flows from approved cohorts PASS
Rollback:      restore approved safe revision R1 or LKG, then
               independently verify dataplane, not just API response
~~~

**Không suy “API response 200” là toàn bộ traffic đã dùng policy R2.** Tương tự, Terraform/Helm/GitOps báo sync success chưa chứng minh network probe đạt. Ghi một thời điểm **effective state** theo phép đo.

## 20. Thiết kế bộ phép đo thực tế nhưng không phá hệ thống

Để test một change mạng, chọn **phép thử đơn giản nhất có tính phân định**, rồi tăng dần qua các lớp. Không lấy một công cụ làm thước đo duy nhất.

### 20.1. Read-only inventory Linux

~~~bash
# Quan sát interface, source route và DNS theo nguồn:
date -u '+%Y-%m-%dT%H:%M:%SZ'
ip -br address
ip -4 route get 10.42.7.12
ip -6 route
getent ahosts portal.corp.example
ss -tan
~~~

### 20.2. TCP probe giới hạn, chỉ tới endpoint đã được phép

~~~bash
# Nếu nc có sẵn; chỉ TCP connect, không xác minh TLS/HTTP.
nc -vz -w 3 10.42.7.12 443

# HTTP GET an toàn chỉ trên endpoint test được service owner cấp phép:
curl --connect-timeout 3 --max-time 10 \
  -sS -o /dev/null \
  -w 'remote=%{remote_ip} connect=%{time_connect}s tls=%{time_appconnect}s total=%{time_total}s status=%{http_code}\n' \
  https://portal.corp.example/health
~~~

**Chú ý về proxy:** `curl` có thể đọc `HTTPS_PROXY/NO_PROXY`; khi đó `remote_ip` có thể là IP proxy. Đừng thêm `--noproxy '*'` nếu policy không cho direct path. Khi muốn phân biệt DNS và network path, có thể thử `curl --resolve FQDN:443:IP` trong lab được phép, giữ Host/SNI chuẩn; phép thử pin IP **không thay thế** kiểm DNS mặc định của ứng dụng.

### 20.3. TLS identity check

~~~bash
# Minh họa, yêu cầu endpoint có TLS và client được cấp quyền:
openssl s_client \
  -connect portal.corp.example:443 \
  -servername portal.corp.example \
  -verify_hostname portal.corp.example \
  -brief
~~~

Phiên bản OpenSSL có thể khác flags. Không bỏ verification hoặc ép TLS version/cipher yếu để đạt PASS. Nên ghi certificate chain/serial/SAN/trust context để người khác tái kiểm.

### 20.4. Windows read-only và TCP tests

~~~powershell
# Đúng Windows client/server bị ảnh hưởng:
(Get-Date).ToUniversalTime().ToString('o')
Get-NetIPConfiguration
Get-NetRoute -AddressFamily IPv4
Get-NetRoute -AddressFamily IPv6
Resolve-DnsName -Name portal.corp.example -Type A
Resolve-DnsName -Name portal.corp.example -Type AAAA

# TCP connect test only:
Test-NetConnection -ComputerName portal.corp.example -Port 443 -InformationLevel Detailed
Test-NetConnection -ComputerName 10.42.7.12 -Port 443 -InformationLevel Detailed
~~~

`Test-NetConnection` không kiểm HTTPS certificate, HTTP response hay app identity. Một TCP test từ host Windows không tương đương JVM trong Pod/netns hoặc người dùng đi ZTNA proxy. Ghi **test source** và mạng thực.

### 20.5. Packet capture có phê duyệt và lọc chặt

~~~bash
# Chỉ khi được cho phép; bắt gói tạo file và có thể chứa dữ liệu nhạy cảm.
sudo tcpdump -i eth0 -nn -tttt -s 160 -c 100 \
  'host 10.42.7.12 and tcp port 443'
~~~

Ở overlay/VPN/mesh, interface capture phải đúng namespace và inner/outer path. **Không thấy SYN/ACK** trong capture một phía chưa chứng minh firewall chặn; có thể filter sai, packet drops, NAT hoặc return path. Khi xác minh thay đổi, lưu **capture metadata, query time, UTC, filter, source/dst, counts, limits**.

## 21. Phân kỳ triển khai và quyết định chuyển pha

Một kế hoạch thay đổi đủ an toàn nên mô tả state machine thay vì “chạy script và xem dashboard”:

~~~mermaid
flowchart TD
  A["P0 Preflight: evidence, diff, owner, rollback ready"] --> B{"Prerequisites/approval PASS?"}
  B -->|"Không"| STOP["STOP: không triển khai"]
  B -->|"Có"| C["P1 Canary tại affected source/cohort"]
  C --> D{"Security violation hoặc<br/>hard abort trigger?"}
  D -->|"Có"| RB["ROLLBACK / safe containment"]
  D -->|"Không"| E{"Success + sample + coverage<br/>đủ sau stabilization?"}
  E -->|"Không"| HOLD["HOLD/INVESTIGATE, không expand"]
  E -->|"Có"| F["P2 Expand theo approved envelope"]
  F --> G{"Guardrails + positive/negative tests PASS?"}
  G -->|"Không"| RB
  G -->|"Có"| H["P3 Soak/observation window"]
  H --> I{"All cohorts + security + SLO PASS?"}
  I -->|"Không"| RB
  I -->|"Có"| DONE["ACCEPT + handoff; keep monitoring"]
  HOLD --> E
  RB --> VERIFY["Verify effective reverted state + traffic"]
  VERIFY --> POST["Incident/change review, next safe action"]
~~~

### 21.1. Điều kiện P0 trước khi deploy

~~~text
[ ] Incident root-cause evidence hoặc hypothesis được chỉ rõ
[ ] Change scope/resource/owner/revision và excluded areas
[ ] Dependency impact + route/DNS/security risks reviewed
[ ] Baseline metrics và healthy controls đã thu
[ ] Positive/negative tests + thresholds + observation window
[ ] Abort/rollback triggers, responsible operator, escalation path
[ ] Safe rollback target, artifact/config snapshot và quyền thực thi
[ ] Cơ chế canary hoặc full blast radius được nêu trung thực
[ ] Change approval, maintenance window và out-of-band access nếu cần
[ ] Telemetry/counters/flow logs đủ cho các triggers
~~~

### 21.2. Transition P1 → P2

Không chuyển P2 vì “canary một lần HTTP 200”. Cần quan sát:

- **Coverage:** canary thật sự đi đường lỗi, đủ số nguồn, IP families, fresh connections, app identity.
- **Success:** primary SLI đạt ngưỡng trong window, không chỉ synthetic nhưng thiếu traffic thực.
- **Safety:** negative tests hoặc approved deny telemetry vẫn đúng.
- **Health controls:** nhóm không đổi không bị regression.
- **Convergence:** effective rule/route/DNS/LB config đã triển khai, timeout/cache state đã được xét.
- **Authority:** operator và reviewer có quyền quyết định go/no-go, không để script tự tăng scope ngoài approved envelope.

Nếu monitoring đang hỏng hoặc baseline mất, chọn **HOLD** và giải thích; không tự ngầm coi missing data là pass.

## 22. Cửa sổ quan sát sau change phải theo cơ chế lỗi

| Loại lỗi khắc phục | Cửa sổ tối thiểu cần xét về mặt cơ chế | Không được kết luận quá sớm |
| --- | --- | --- |
| DNS/negative cache | TTL và resolver/client cache lifecycle | Authoritative record đúng ngay chưa đủ |
| TCP port/firewall | New SYN attempts và existing connections nếu yêu cầu | Pooled socket cũ có thể che rule |
| LB idle timeout | Idle > timeout cũ, test reuse/new sessions | 5 phút active traffic có thể không kích hoạt |
| BGP/route | Control/data plane convergence và stability, return path | CLI config success ≠ route ổn định |
| VPN reconnect | Tắt/bật trong lab được phép, user/device tunnel, DNS pushed policies | Session đã kết nối không chứng minh reconnect |
| MTU/MSS | Small/large payload, fresh TCP SYN MSS, tunnel overhead | Small GET 200 không đủ |
| TLS cert rotation | All replicas/proxies, clients trust, old/new TLS sessions | Một edge certificate PASS chưa đủ |
| Service mesh rollout | Proxy config propagation và app route/gateway health | Controller accepted != all Envoys updated |
| DB/backend SLO | Normal traffic mix/peak sample, queue/GC/capacity | Healthy QPS thấp không chứng minh peak |

**Không có “15 phút” phù hợp mọi thay đổi**. Observation window có thể gồm các pha: initial smoke, steady-state, after-cache-expiry, after-idle/reconnect và business peak. Nếu không thể kiểm ngay điều kiện dài hạn, kết thúc ở `PARTIALLY_VERIFIED` với owner và mốc follow-up, không báo toàn bộ completed.

### 22.1. Thống kê có mẫu nhỏ: tránh kết luận quá tự tin

Một thử nghiệm `0 lỗi/10 requests` không chứng minh xác suất lỗi thật bằng 0. Với giả định phép thử **độc lập và cùng phân phối**, quy tắc “rule of three” ước tính giới hạn trên một phía khoảng `3/n` cho tỷ lệ lỗi khi quan sát 0 lỗi trong n trials (gần 95% confidence). Ví dụ `n=10` cho giới hạn rất rộng khoảng **30%**; `n=300` cho khoảng **1%**. Đây là **xấp xỉ**, không còn đáng tin khi requests phụ thuộc nhau (cùng Pod, cùng pooled socket, cùng lỗi theo thời gian).

**Bài học:** cần sample size/đa dạng cohorts phù hợp, không phải spam một endpoint. Nhiều phép thử độc lập, từ nhiều đường thực và đủ chu kỳ thời gian có giá trị hơn 300 cached responses từ cùng TCP connection.

## 23. Case study hoàn chỉnh: firewall thiếu allow ở một AZ

### 23.1. Triệu chứng và bằng chứng đầu vào

~~~text
Incident: INC-247
Change candidate: CHG-247
App: checkout → payments private endpoint
Source affected: zone-b, checkout-prod SG
Source healthy control: zone-a, same app version
Destination: endpoint E, approved TCP/443
Symptom: Java ConnectException/Connect timed out
Window: 09:00–09:15 UTC, before change
~~~

Kết quả điều tra:

| Evidence ID | Nguồn | Kết quả | Điều chứng minh |
| --- | --- | --- | --- |
| E-01 | App chosen-IP log | `payments.internal.example → 10.42.7.12` | App dùng đúng private IP ở failures được log |
| E-02 | Client PCAP zone-b | SYN retrans, không thấy SYN/ACK | TCP connect chưa hoàn tất ở source |
| E-03 | Firewall decision log | `R-24 DENY` exact src→dst:443 matched cùng window | Rule deny là ranh giới có chứng cứ |
| E-04 | Zone-a PCAP + app log | SYN/SYN-ACK/ACK, TLS verify, health 200 | Control cohort hoạt động |
| E-05 | Config/IaC revision | R-24 chưa cho source SG zone-b | Source-of-truth scope cho change |
| E-06 | Baseline query | 61/500 failed attempts zone-b | Error impact đo được |

**Giới hạn:** Logs sample/chosen-IP phải thực sự match cùng request ID/tuple, clock quality cần được ghi; nếu E-03 thiếu NAT mapping, confidence phải giảm. Các ID chỉ dùng để học, không phải artifacts đã được thu trong cuộc hội thoại này.

### 23.2. Change proposal

~~~text
CHANGE ID: CHG-247
SCOPE:
  Add scoped TCP/443 allow for checkout-prod SG source zone-b
  to endpoint E's destination SG, priority relative R-24 verified.
  Exclude public CIDRs, unrelated destinations/ports/IPv6 rules.

BEFORE:
  IaC commit/revision R-27, effective firewall rule R-24.
  Baseline/logs E-01..E-06 preserved.

CANARY:
  Authorized checkout Pods zone-b, safe GET /ready, fresh TCP.
  Healthy zone-a as non-changed control.
  Unauthorized source test via approved lab/deny logs.

ROLLBACK:
  Restore approved policy revision R-27 through source of truth.
  Verify effective policy+new TCP flows; owner network-oncall.

APPROVAL:
  Network owner + security reviewer + incident/change commander.
~~~

### 23.3. Phase-by-phase validation

| Pha | Điều kiện | Kết quả mô phỏng |
| --- | --- | --- |
| P0 Preflight | Snapshot, owner, rollback, metrics/capture ready | PASS |
| P1 Canary | 3 source Pods zone-b, 320 safe GET attempts, TCP/TLS/HTTP | 319/320 success, **99,69%** |
| P1 Security | Negative source/port rules đúng, no public fallback | PASS trong test scope |
| P1 Control | Zone-a healthy, baseline và current p95/5xx guardrails | PASS |
| P2 Expand | Only affected authorized cohorts, controller converged | PASS |
| P3 Soak | Qua ít nhất LB idle+DNS TTL, monitoring zones/versions | PASS trong measured window |

Trong P1, `319/320 = 99.6875%`, làm tròn **99,69%**; đây là **sample ratio**, không tự bảo đảm true success rate hay p95/SLO. Một lỗi còn lại cần được phân loại (DNS/TLS/HTTP/timeout?) trước khi accept; nếu lỗi là unauthorized ALLOW, **abort ngay** dù tỷ lệ success đạt. Trong thực tế có thể không thích hợp gửi 320 requests; dùng volume phù hợp với service-owner-approved synthetic endpoint và SLO.

### 23.4. Before/after so sánh có control

| Metric | Trước (09:00–09:15) | Sau (09:30–09:45) | Cách diễn giải |
| --- | ---: | ---: | --- |
| Zone-b connect failures | 61/500 = **12,2%** | 1/320 = **0,31%** | Cải thiện lớn trong sample quan sát |
| Zone-a connect failures | 1/520 = **0,19%** | 2/530 = **0,38%** | Độ biến động nhỏ, vẫn cần guardrail/số mẫu |
| Zone-b TLS verify failures | 0/200 | 0/320 | Chưa thấy TLS regression trên các trials |
| Unauthorized source TCP success | 0/10 allowed outcomes | 0/10 | Trong phạm vi test không có ALLOW trái phép |
| Zone-b TCP p95 success | 150 ms | 105 ms | Phải xem thành phần timeouts bị loại khỏi p95 |
| Gateway 5xx zone-b | 35/510 = **6,86%** | 2/330 = **0,61%** | Population/mẫu số khác TCP, không gộp trực tiếp |

**Không tuyên bố `causality 100%` chỉ từ before/after**: route/sampling/time-of-day/traffic mix có thể thay. Trong case này E-03 matched DENY trước, policy revision sau và flow allow mới, cùng control cohort là bằng chứng mạnh hơn screenshot đơn thuần.

### 23.5. Các điều kiện chặn chấp nhận

Dù success đạt 99,69%, **KHÔNG accept** nếu:

- Firewall effective rule mở `0.0.0.0/0` hoặc `::/0` ngoài scope.
- Unauthorized source trong test được phép kết nối tới E:443.
- Chỉ zone-b IPv4 PASS nhưng IPv6 là đường supported và đang FAIL.
- Client HTTP 200 đến **proxy/cache khác resource** thay vì endpoint mục tiêu.
- Không đo được trạng thái sau DNS TTL/idle timeout, dù change cần điều kiện đó.
- Controller báo synced nhưng edge/dataplane chưa converged.
- Một trong số các required cohorts chưa được test hoặc monitoring có lỗ hổng đáng kể.

### 23.6. Kết luận đúng phạm vi

> Trong cửa sổ canary và soak được đo, thay đổi CHG-247 đã cải thiện tỷ lệ TCP connect của nhóm checkout zone-b từ 61/500 thất bại xuống 1/320, đồng thời các phép thử TLS/HTTP và negative access trong phạm vi được phê duyệt đạt. Firewall decision logs và TCP handshake mới ủng hộ cơ chế rule R-24 là nguyên nhân của các failed attempts khớp tuple trước change. Chưa thể bảo đảm tuyệt đối cho mọi source/site/giờ cao điểm; cần theo dõi tiếp và giữ rollback revision đã kiểm chứng.

## 24. Case study đối chứng: một change nên rollback ngay dù HTTP cải thiện

**Bối cảnh:** Team sửa DNS split-view để internal FQDN trỏ private endpoint, đồng thời vô tình thêm public resolver fallback cho `corp.example` khi corporate resolver timeout.

~~~text
Positive tests:
  Authorized VPN clients resolve portal.corp.example → 10.42.7.12.
  HTTPS GET /ready returns 200, latency improved.

Negative security evidence:
  Resolver logs/approved lab show private QNAME forwarded to
  external public recursive DNS while VPN is disconnected.

Abort trigger:
  Internal DNS query leak/fail-open is prohibited by policy.

Required action:
  STOP rollout; use approved safe rollback/forward-fix for DNS policy,
  verify private queries fail closed, retain read-only public DNS.
  Re-evaluate caches/TTL and client resolver paths.
~~~

Trong tình huống này, **“tất cả positive tests PASS” không đủ để giữ change** vì ranh giới bảo mật bị phá. Rollback cần đưa DNS policy về trạng thái **fail closed an toàn**, nhưng nếu record gốc đã thay hoặc public resolver đã nhìn thấy QNAME, revert không thể “xóa đi sự kiện lộ thông tin” đã xảy ra: ghi security incident, phân tích phạm vi rò rỉ và retention/log access theo policy.

## 25. Case study: rollback một route có nguy cơ cắt đường quản trị

**Bối cảnh:** Route mặc định của branch office được chuyển qua VPN hub để kiểm tra egress; change làm mất đường truy cập gateway quản trị và BGP neighbor flaps.

**Giới hạn thay đổi:** Source router remote, `0.0.0.0/0` và một số more-specific routes có thể bị ảnh hưởng; **blast radius rất rộng**, kể cả đường điều khiển/monitoring. Nếu không có out-of-band management, operator có thể **không thể rollback từ xa** sau khi áp default route.

### 25.1. Preflight bắt buộc

~~~text
1. Identify control-plane management path + out-of-band access.
2. Snapshot route/policy/BGP neighbor states (approved).
3. Identify route precedence for management and VPN peer traffic.
4. Confirm remote operator/console access available if dataplane cut.
5. Define roll-forward/rollback plan and timed revert if platform supports.
6. Set hard-stop trigger for management/control plane reachability.
7. Prepare positive tests (branch→app, DNS, TCP/TLS/HTTP)
   and negative tests (inspection/security path not bypassed).
~~~

Một **timed revert** hoặc vendor “commit confirmed” chỉ nên dùng khi đã hiểu cơ chế và có quyền/phê duyệt; không coi mọi router có tính năng này. Nếu mất remote access nhưng không có out-of-band plan, **không thực hiện experiment trực tiếp**. Thay vì “thử route rồi xem”, yêu cầu staging/digital twin/lab hoặc maintenance plan với network owner.

### 25.2. Điều kiện nghiệm thu rollback

Không chỉ cần `show route` trở lại như trước; phải có:

- Management/control-plane access đã phục hồi và được owner xác nhận.
- BGP neighbors/route advertisements ổn định đủ window.
- DNS/TCP/TLS/HTTP của các luồng critical đi đúng path.
- Không có default route bypass inspection, asymmetric return hoặc route loops.
- Fresh và long-lived sessions được xem nếu có chuyển đường.
- Audit record của config version, time và operator.

## 26. Case study: TLS certificate rotation không thể quay lại cert cũ

Một proxy rotate certificate A→B. Một nhóm Java clients không trust intermediate CA mới, nên gặp `SSLHandshakeException`. Đề nghị rollback về A, nhưng cert A vừa bị **revoked vì nghi lộ private key**. **Rollback A là không an toàn.**

**Scope:** FQDN/SNI nào sử dụng cert B, edge/proxy replicas, clients trust stores, mTLS identities, certificate issuance chain. **Sự cố là TLS trust**, không thể sửa bằng mở firewall hay bỏ verification.

**Hướng phù hợp:** Security owner chọn certificate/trust chain hợp lệ C hoặc triển khai CA/trust cập nhật theo thiết kế, có canary, tránh tắt TLS verification. Kiểm:

~~~text
Positive:
  All affected client cohorts verify SAN/CA/trust correctly
  under normal hostname/SNI and TLS policy.
  HTTP authorized operation works without --insecure.

Negative:
  Revoked/expired/incorrect certificates remain rejected.
  mTLS client identity without permission remains denied.

Rollback logic:
  Never restore compromised A; forward fix to approved C.
  Record why "rollback to pre-change" is forbidden.
~~~

**Bài học:** “revert config” có thể là sai mục tiêu. **Desired safe state** có thể khác pre-change snapshot; mọi kế hoạch rollback phải có một quyết định an toàn có điều kiện và security sign-off.

## 27. Nghiệm thu ứng dụng: timeout, retries và rủi ro giao dịch lặp

Một request `POST /charge` có thể:

~~~text
T0: Client sends POST with idempotency key K1.
T1: Backend processes charge successfully.
T2: Response lost / client read timeout at 3s.
T3: Client retries POST without key or with K2.
T4: Backend may create duplicate charge.
~~~

**Read timeout không chứng minh transaction chưa commit.** Khi đổi route, LB hoặc timeout:

- Cần phân biệt **attempt success** và **unique business operation**.
- Dùng idempotency key và API contract khi retry mutations.
- Xác minh backend operation ID, result và settlement/audit log được phép, không chỉ client HTTP status.
- Nếu test production phải dùng **read-only health endpoint/test identity**; không phát lại dữ liệu thanh toán thật.
- Theo dõi retries, duplicate attempts, server queue, application error rate và latency; tăng timeout có thể làm giữ resources lâu hơn.

### 27.1. Tiêu chí rollback đặc thù cho transaction

~~~text
Abort immediately:
  - Unexpected duplicate charge/order or authorization bypass,
    even when API HTTP success rate is high.

Hold:
  - Unique-operation outcome cannot be reconciled with client attempts
    because request IDs/trace IDs are missing.

Accept only if:
  - Operation side effects consistent, idempotency preserved,
    retries bounded, data state verified by owner.
~~~

Không rollback dữ liệu/DB để “undo” duplicate transaction bằng thủ thuật mạng. Đó là quá trình **business compensation/reconciliation** riêng với owner và quy định kiểm toán.

## 28. Phân tích rủi ro và blast radius trước khi ra quyết định

Không có một thang điểm rủi ro áp dụng được cho mọi doanh nghiệp. Nhưng **bốn thành phần** sau thường cần ghi độc lập:

| Thành phần | Ví dụ thấp | Ví dụ cao | Cách giảm |
| --- | --- | --- | --- |
| **Exposure / blast radius** | Một source Pod → một endpoint và port | Default route/shared DNS resolver/global SG | Canary/scoped rules/test zone, precise ownership |
| **Likelihood of failure** | Sửa rule đã có matched DENY evidence | Đoán thiếu rule từ một `ping` thất bại | Thu chứng cứ trước change, validate planned diff |
| **Severity nếu lỗi** | Read-only test fail ở sandbox | Production payment outage/DNS data leak | Change window, fail-safe/least privilege |
| **Reversibility/Recovery** | IaC revert và dataplane verification rõ | Cert revoked/data migration/remote access có thể mất | Safe forward-fix strategy, out-of-band access |

Một cách định tính: **rủi ro tăng khi blast radius lớn, khả năng sai cao, hậu quả nghiêm trọng và việc hoàn nguyên khó**. Đừng tự biến nhận định này thành công thức điểm số gây ảo giác chính xác mà không có calibration/approval process.

### 28.1. Checklist đánh giá rủi ro theo nguồn

~~~text
What is the change scope?
  Change ID, resource ID, account/project/cluster/region.
  Exact source/destination, IP family/protocol/port, direction.

What could be unintentionally affected?
  Shared DNS, default routes, ingress proxy, NAT, peering/hub,
  long-lived sessions, other AZ/region, management plane.

What cannot be easily undone?
  DNS TTL/caches, cert rotation/revocation, connection state,
  data/schema state, 3rd-party managed resources.

What are the unsafe outcomes?
  Unauthorized access, data leak, inspection bypass, outages,
  duplicate transactions, security/audit logging lost.

Who signs off?
  Owner, service operator, network/security team,
  change/incident commander, backout operator.
~~~

### 28.2. Ưu tiên risk-reducing change

So với “mở toàn subnet”, một rule được ràng buộc **source SG/identity, destination SG/private endpoint, TCP/443 và audit logs** thường giảm blast radius. Nhưng điều kiện “least privilege” không chỉ là CIDR nhỏ; nếu source group chứa nhiều workloads, scope thực tế có thể rộng. Phải xác minh **thành viên/selector của group** và hành vi khi Pods/VMs auto-scale.

Một thay đổi mạng có thể **đúng kỹ thuật nhưng sai thẩm quyền**: chẳng hạn sửa NSG của managed service trong account khác không thuộc đội mình. Scope phải bao gồm **quyền hành chính và owner**; không dùng elevated admin account để bypass review.

## 29. Giám sát sau change: đo đúng cơ chế và giữ bằng chứng

### 29.1. Chọn SLI/guardrails có khả năng phản ánh nguyên nhân

| Hypothesis | Primary improvement metric | Guardrails và counter-metrics |
| --- | --- | --- |
| Firewall denied TCP | SYN→SYN/ACK ratio, connect failures, matched rule verdict | Unauthorized allows, unaffected cohorts |
| Route missing/asymmetric | End-to-end TCP success, forward/return flow logs | BGP flap, default route, public egress bypass |
| DNS wrong private view | Resolver response/actual chosen IP, NXDOMAIN/wrong answer | DNS leak, public name errors, cache consistency |
| PMTUD black hole | Large request success, TCP retrans, PTB visibility | Small flow regression, tunnels/IPv6 |
| TLS trust mismatch | Handshake verification success, cert/SAN/CA | Invalid cert still rejected, no TLS downgrade |
| LB idle reset | Connection resets after idle, fresh vs pooled requests | Connection count/CPU/ephemeral port pressure |
| HTTP gateway timeout | HTTP 504 rate, upstream latency, backend queue | Retry storms, DB pool pressure, HTTP 5xx elsewhere |
| VPN DNS cleanup | Public name resolution after disconnect, private fail closed | Kill switch, DNS leak, reconnect stability |

### 29.2. Exact query text và nguồn dữ liệu phải được lưu

Ví dụ **PromQL minh họa**, tên metric/labels tùy instrument:

~~~promql
# Zone-b TCP connect errors trên attempts trong 5 phút.
sum(increase(client_tcp_connect_attempts_total{
  service="checkout",zone="b",result="error"
}[5m]))
/
sum(increase(client_tcp_connect_attempts_total{
  service="checkout",zone="b"
}[5m]))

# HTTP 5xx theo zone, cùng population.
sum by (zone) (rate(http_requests_total{
  service="payments",status=~"5.."
}[5m]))
/
sum by (zone) (rate(http_requests_total{
  service="payments"
}[5m]))
~~~

Để dùng thực, cần kiểm **counter semantics, retries, denominator, missing series, counter resets, scrape interval**. Query trả `NaN` khi mẫu số bằng 0 không phải “error rate 0”; giá trị từ một service không đồng nghĩa tỉ lệ lỗi của operation khác. Lưu **query text, source index/version, time range, timezone, label filters, sample count** vào evidence register.

### 29.3. Alert hợp lệ cần đo trước cả positive và negative

~~~text
Primary:
  connect_failure_rate{zone="b",source="checkout"} < threshold

Safety:
  unauthorized_flow_allow_count = 0
  TLS_certificate_validation_disabled = false
  firewall_policy_revision = approved revision

Regression:
  checkout zone-a 5xx <= baseline guardrail
  network gateway CPU/conntrack within safe headroom
  DNS/IPv6 behavior according to design

Coverage:
  metrics age < tolerated age; required cohorts present;
  log/capture samples enough for confidence.
~~~

Không đưa các tên giả lập này trực tiếp vào production alert rules nếu exporter không có metric tương ứng. Nếu security control không có counter tự động, ghi **manual negative tests/log review** và owner, không mô tả đó là alert “đã bật”.

### 29.4. Sự khác nhau giữa canary green và production ready

Một canary có thể không đi qua đúng:

- Edge load balancer hoặc AZ gặp lỗi.
- Split DNS/private resolver của on-prem clients.
- Long-lived gRPC/WebSocket/VPN connections.
- MTU tunnel cho large payloads.
- TLS mTLS identities của batch jobs.
- Peak traffic khiến connection pool/ephemeral ports cạn.

**Chỉ accept phạm vi thực sự được test/giám sát.** Nếu còn những nhóm chưa đo, ghi `PARTIAL_ACCEPTANCE` và giao owner/time để hoàn tất; không gộp toàn bộ sản phẩm vào một trạng thái “fixed”.

## 30. Những sai lầm trong quyết định thay đổi và hoàn nguyên

| Sai lầm | Vì sao nguy hiểm | Cách làm đúng |
| --- | --- | --- |
| “Mở `0.0.0.0/0` để kiểm xem firewall lỗi không” | Phá ranh giới bảo mật, blast radius lớn | Chứng minh matched rule, sửa source/dst/port hẹp |
| “Chỉ thay một rule nên rủi ro thấp” | Rule shared/high priority có thể match nhiều flows | Mapping blast radius, effective policy |
| “Có một HTTP 200 tức xong” | Có thể proxy/cache/sai backend | App actual peer, Host/SNI, HTTP operation, controls |
| “Rollback bằng cách revert Git commit” | Controller sync/dataplane/state hội tụ trễ | Verify effective state và traffic |
| “Bất kỳ 5xx sau change đều rollback ngay” | Có baseline noise hoặc unrelated backend error | Guardrails đúng cohort + evidence/time window |
| “Chờ hai cửa sổ để xem vi phạm bảo mật” | Một unauthorized ALLOW có thể đã là incident | Hard abort on security trigger |
| “DNS authoritative trả mới thì mọi client đã dùng mới” | TTL, negative/JVM/browser cache | Multi-resolver, actual chosen IP, cache expiry |
| “SYN không thấy ACK nên chắc firewall” | Route/return path/capture gaps | Flow decisions, capture hai đầu, NAT mappings |
| “Connect p95 giảm nghĩa hết lỗi” | Timed-out connects bị loại khỏi percentile | Failures + p95 cùng population |
| “Tăng retry là cách tăng success” | Amplification, duplicate operations | Bounded retries/jitter/idempotency |
| “Cert cũ quay lại dễ nhất” | Có thể expired/revoked/compromised | Safe approved trust/cert state |
| “Sau rollback mọi phiên sẽ lập tức đổi policy” | Stateful conntrack, pooled connections | Fresh và existing flows riêng |
| “Default route đổi vẫn SSH được nên an toàn” | Có thể cắt access sau reconnect/route convergence | Out-of-band access/commit confirm plan |
| “Metrics không có lỗi tức là PASS” | Missing series, log sampling, ingestion delay | Telemetry coverage criteria |
| “Rollback rồi không cần kiểm nữa” | Có thể trở về tình trạng lỗi ban đầu hoặc security regression | Post-revert positive/negative validation |
| “Tối ưu app timeout để chữa DNS NXDOMAIN” | Không cùng tầng lỗi | Evidence-led layer diagnosis |
| “Canary 5% giống 5% các đường mạng” | Traffic bias theo zone/route/identity | Cohort matched to failure path |
| “Thay tạm console, sau sẽ cập nhật IaC” | Drift, controller overwrite, audit loss | Approved change source of truth + revision |
| “Đã khắc phục ở zone-b nên mọi AZ khỏe” | Lỗ hổng coverage | Test source/region/AZ/IP family matrix |
| “Rollback không chạy vì flow cũ vẫn sống” | Stateful connection còn hoạt động | Check new flows và explicit session policy |

**Điểm chung:** Những sai lầm trên đều bỏ qua một trong ba điều kiện: **thay đúng phạm vi, hoàn nguyên có thể thực thi an toàn, hoặc đo thành công theo tiêu chí có thể tái kiểm tra**.

## 31. Lab thực hành tư duy: 30 câu hỏi có đáp án

Các bài tập dùng **dữ liệu giả định** và không yêu cầu sửa cấu hình production. Khi thực hành trong lab, không cố mở firewall ngoài chính sách, replay requests có side effects, tắt TLS verification hoặc ngắt VPN của người khác.

### 31.1. Xác định phạm vi và giả thuyết thay đổi

**Câu 1.** JVM checkout ở zone-b gọi private endpoint `10.42.7.12:443` bị connect timeout. Network team thấy firewall `R-24 DENY` cùng source/dst/port/time. Một đề nghị mở inbound TCP/443 từ `0.0.0.0/0`. Nên chấp thuận?

*Đáp án:* Không. Cần sửa **đúng source identity/CIDR/SG, destination endpoint và TCP/443** tại rule/enforcement point đã chứng minh; giữ unauthorized traffic DENY. Rule toàn Internet mở rộng blast radius không cần thiết và phá least privilege.

**Câu 2.** DNS trả private A đúng, TCP/443 established, TLS verify fail do hostname không có trong SAN. Change hypothesis ưu tiên là gì?

*Đáp án:* Kiểm **URL Host/SNI và certificate SAN/CA/trust**; không mở thêm TCP port hay đổi route. Nếu sửa cert phải có negative test cho invalid identity và rollback chỉ về chứng thư còn hợp lệ.

**Câu 3.** Một default route trong hub thay đổi, có thể ảnh hưởng chỉ một subnet ứng dụng không?

*Đáp án:* Không thể giả định. Default/shared route có thể tác động nhiều VPC/VNet, VPN/peering, management plane và security inspection. Phải map effective route consumers, upstream/downstream và out-of-band access.

**Câu 4.** Một SG source reference chỉ gồm group ID, có đủ gọi là “scope hẹp” chưa?

*Đáp án:* Chưa. Phải biết **members/workloads/auto-scaling/label membership** trong SG, dest group và affected traffic; một SG có thể chứa nhiều service identities.

**Câu 5.** Chỉ xem `kubectl get svc` sau deploy, có khẳng định targetPort lúc lỗi trước đó không?

*Đáp án:* Không. Current snapshot không chứng minh historical state. Cần GitOps/IaC revision, audit events, EndpointSlice/Pod readiness và thời điểm hiệu lực.

**Câu 6.** `ip route get` trong container trả route qua eth0; có chứng minh packet đi qua cloud firewall và tới backend không?

*Đáp án:* Không. Route lookup trong namespace chỉ là chặng đầu. Cần CNI, NAT, cloud route/security logs, return path và TCP flow.

### 31.2. Baseline và success criteria

**Câu 7.** Trước change có 50 lỗi/500 TCP attempts; sau change 1 lỗi/200. Tỷ lệ trước/sau?

*Đáp án:* Trước **10%**, sau **0,5%**. Chỉ là observed rates; cần so cùng cohort/traffic type, confidence/sample size, healthy control và security guardrails.

**Câu 8.** Tại sao “HTTP 200 xuất hiện” không đủ xác minh sửa private endpoint?

*Đáp án:* Có thể response từ proxy/cache/other backend. Phải chứng minh đúng FQDN, actual chosen peer, Host/SNI/cert verify, request ID, operation và allowed source.

**Câu 9.** `connect p95` giảm mạnh sau change nhưng số connect timeouts tăng. Có thể kết luận thành công?

*Đáp án:* Không. Nếu percentile chỉ tính successful connects, các attempts chậm bị timeout rồi **biến mất khỏi latency distribution**. Theo dõi failures và latency cùng population, SLO và sample coverage.

**Câu 10.** `0/10` errors có đủ chứng minh fail rate dưới 1% không?

*Đáp án:* Không. Mẫu nhỏ có uncertainty rất lớn. Rule-of-three gần 95% cho `0/n` là ~`3/n` khi trials độc lập; n=10 cho giới hạn xấp xỉ 30%, không chứng minh 1%.

**Câu 11.** Vì sao kiểm 300 GET requests qua cùng một pooled socket chưa chắc tốt hơn 30 GETs qua nhiều nguồn?

*Đáp án:* Một TCP connection reuse có thể che lỗi **new SYN/firewall rule**, DNS cache hay route theo AZ. Sample độc lập và đúng failure mechanism quan trọng hơn số lượng requests thuần túy.

**Câu 12.** Positive test theo FQDN PASS từ zone-a, zone-b chưa thử. Có gọi issue zone-b resolved không?

*Đáp án:* Không. Source zone-b là affected cohort; cần test từ đúng source/netns/identity/path, hoặc ghi phạm vi chưa xác minh.

### 31.3. Rollback triggers và trạng thái

**Câu 13.** Canary giảm 5xx về dưới ngưỡng nhưng có một unauthorized source kết nối TCP/443 thành công. Quyết định?

*Đáp án:* **ABORT ngay**, containment/rollback an toàn theo owner/security approval. Một security violation có thể là hard stop, không chờ đủ 2 cửa sổ 5 phút.

**Câu 14.** Flow logs có ingest lag 3 phút. Rollback nếu trong 5 giây không thấy ALLOW logs có hợp lý?

*Đáp án:* Không. Trigger không phù hợp telemetry latency; cần guardrail với delay/coverage rõ hoặc nguồn kiểm live khác. Trong lúc thiếu dữ liệu, HOLD thay vì GO.

**Câu 15.** Controller báo rollback revision R1 thành công nhưng new TCP connections vẫn bị block. Rollback đã complete?

*Đáp án:* Chưa. Phải xác minh effective dataplane, rule priority, propagation, new flow verdict và dependencies. CLI/config success chưa tương đương network outcome.

**Câu 16.** Rule SG đã được revert nhưng existing TCP session vẫn truyền dữ liệu. Chắc rollback hỏng?

*Đáp án:* Không hẳn. **Stateful conntrack** có thể cho established flows sống tiếp; kiểm **fresh connections** và security policy. Nếu cần cắt sessions đang sống phải có hành động riêng được phê duyệt.

**Câu 17.** TLS cert cũ vừa bị revoke vì compromise, cert mới khiến một client lỗi trust. Có nên rollback cert cũ?

*Đáp án:* Không. Cert cũ không phải safe state. Cần forward fix cert/trust hợp lệ theo security owner, giữ hostname verification và xác minh unauthorized identity vẫn bị từ chối.

**Câu 18.** Thay default route có khả năng làm mất SSH/router management access. Bước preflight quan trọng nhất?

*Đáp án:* Bảo đảm **out-of-band access/remote console** và kế hoạch timed revert/commit confirm nếu product hỗ trợ và đã được approved, cùng route management/control-plane protection. Không thí nghiệm nếu không có đường backout.

**Câu 19.** Rollback DB schema sau khi v2 đã ghi data không tương thích với v1 có an toàn?

*Đáp án:* Chưa chắc. Cần compatibility/expand-contract, owner và data recovery/forward fix plan; rollback app image không tự undo side effects.

**Câu 20.** Khi failover LB qua zone-a, error rate giảm. Có thể xem zone-b đã được sửa?

*Đáp án:* Không. Traffic có thể đã **không còn đi qua zone-b**. Đó có thể là mitigation an toàn nhưng root cause còn; theo dõi capacity/latency/security của zone-a và ghi incident chưa khép.

### 31.4. DNS, TCP, MTU, TLS và nghiệp vụ

**Câu 21.** DNS authoritative trả IP mới ngay nhưng user còn thấy IP cũ. Đã đến lúc rollback DNS?

*Đáp án:* Chưa đủ cơ sở. Kiểm TTL/negative cache/resolver view/JVM cache/chosen IP và observation window. Nếu security leak hoặc hướng đến dead endpoint vượt guardrail thì có thể trigger change, nhưng cần biết propagation.

**Câu 22.** MSS clamp được sửa để giải quyết large upload nhưng test HTTP nhỏ PASS. Success đủ chưa?

*Đáp án:* Không. Phải đo **fresh TCP SYN MSS, large payload, tunnel overhead, TCP retrans/PTB**, IPv4/IPv6 theo support; small GET không stress path MTU.

**Câu 23.** Gateway HTTP 504 giảm khi tăng client `connectTimeout`. Có đủ chứng minh connect timeout là root cause không?

*Đáp án:* Không. HTTP 504 do proxy upstream timeout/latency, không tự tương đương Java TCP connect timeout. Cần gateway/backend request IDs và phase-level timings; traffic mix và retries có thể thay.

**Câu 24.** Client `POST /charge` read timeout, server có thể đã commit. Nên retry ngay để đạt success test?

*Đáp án:* Không. Cần idempotency key, API contract, operation status/reconciliation; test production phải dùng endpoint an toàn/identity test, không tạo duplicate transactions.

**Câu 25.** Rule cloud có action ALLOW, nhưng TLS handshake fail. Nên nới SG thêm?

*Đáp án:* Không có chứng cứ. Một policy-layer ALLOW không chứng minh TLS identity; kiểm TCP established, SNI/SAN/CA/mTLS, endpoint/proxy logs và certificate distribution.

**Câu 26.** IPv4 TCP/443 PASS nhưng IPv6 AAAA route không reachable. Success?

*Đáp án:* Chỉ nếu IPv6 **không nằm trong supported scope** đã được xác nhận. Nếu dual-stack là yêu cầu, fail/hold và kiểm IPv6 routing/ICMPv6/firewall; không xóa AAAA tùy tiện.

### 31.5. Nghiệm thu và vận hành

**Câu 27.** Một rollout canary 5% nhưng toàn bộ canary requests đến từ healthy zone-a trong khi lỗi ở zone-b. Canary có giá trị chứng minh không?

*Đáp án:* Không cho lỗi đang xét. Canary phải **đi đường lỗi và match source cohort**. Thể hiện test coverage thiếu, không tăng rollout.

**Câu 28.** Nếu sau rollback chỉ số 5xx về baseline cũ vốn vẫn cao, có thể báo “incident resolved”?

*Đáp án:* Không tự động. Rollback chỉ xác nhận trở lại một state cụ thể; nếu baseline cũ vẫn vi phạm SLO, sự cố/khắc phục root cause chưa xong. Ghi status mitigated/partial và owner tiếp tục.

**Câu 29.** Hệ thống ít traffic, một bài test 5 request không thấy lỗi. Cần quyết định gì?

*Đáp án:* **HOLD/PARTIALLY_VERIFIED** cho phần chưa đủ coverage, dùng synthetic/soak an toàn, kết hợp logs/metrics dài hơn hoặc approved low-volume criteria; không tuyên bố 100% thành công.

**Câu 30.** Điều kiện tối thiểu để một change được người khác kiểm lại độc lập là gì?

*Đáp án:* Có change ID, source-of-truth revision/config diff, baseline, exact affected/excluded scopes, thresholds & sample windows, raw/query evidence before-after, rollback target/triggers/owner, actual result + safety tests và reviewer sign-off, cùng các giới hạn chưa kiểm chứng.

## 32. Cây quyết định khắc phục và nghiệm thu

~~~mermaid
flowchart TD
  A["Đã có incident hypothesis dựa trên bằng chứng"] --> B{"Chứng cứ có chỉ đúng<br/>lớp lỗi và affected flows?"}
  B -->|"Chưa"| INVEST["Bổ sung DNS/route/TCP/TLS/HTTP evidence"]
  B -->|"Có"| C{"Change envelope & blast radius<br/>được owner phê duyệt?"}
  C -->|"Không"| STOP["STOP: không đổi configuration"]
  C -->|"Có"| D{"Safe rollback target, access,<br/>pre-change snapshot sẵn sàng?"}
  D -->|"Không"| HOLD["HOLD hoặc redesign safe forward fix"]
  D -->|"Có"| E{"Baseline, success, negative tests,<br/>abort triggers có thể đo?"}
  E -->|"Không"| HOLD
  E -->|"Có"| F["Canary đúng failure path"]
  F --> G{"Security hard-abort hoặc<br/>out-of-scope change?"}
  G -->|"Có"| RB["Rollback/containment theo owner"]
  G -->|"Không"| H{"Đủ sample, time, metrics<br/>và primary success PASS?"}
  H -->|"Chưa"| WAIT["HOLD: thêm data hoặc test window"]
  H -->|"Không"| RB
  H -->|"Có"| I{"Healthy controls, IPv4/IPv6,<br/>negative tests vẫn PASS?"}
  I -->|"Không"| RB
  I -->|"Có"| J["Expand đúng scope đã duyệt"]
  J --> K{"Soak window qua TTL/idle/<br/>convergence, guardrails PASS?"}
  K -->|"Không"| RB
  K -->|"Chưa đủ data"| WAIT
  K -->|"Có"| DONE["ACCEPT giới hạn, report & monitor"]
  RB --> VERIFY["Verify effective reverted state<br/>+ new/existing flows"]
  VERIFY --> POST["Đóng change hoặc lên safe remediation khác"]
~~~

### 32.1. Khi nào người điều tra chỉ được đánh giá là “hỗ trợ” thay vì “xác nhận”?

Một metric được cải thiện sau change thường **hỗ trợ** giả thuyết, nhưng không phải proof tuyệt đối về nhân quả nếu:

- Có những thay đổi đồng thời (deployment/traffic shift/DB failover).
- Cohort trước và sau không tương đương.
- Query sampling, log coverage hoặc clock skew không rõ.
- Chỉ có one-sided capture/không có NAT map.
- Security negative tests không đủ phạm vi.
- Canary sample quá nhỏ hoặc không chạm failure path.

Ghi `CONFIRMED_IN_TEST_SCOPE` cho điều đã đo rõ, `SUPPORTED` cho cơ chế có evidence, `PLAUSIBLE` cho giả thuyết chưa loại đủ cạnh tranh, `UNKNOWN` cho phần không có dữ liệu. **Không đổi confidence bằng cách bỏ bớt failed samples.**

## 33. Runbook 20 bước cho change networking có rollback

### Giai đoạn A — Trước thay đổi

1. **Xác nhận symptom và root-cause boundary:** thuộc DNS, IP route, TCP, TLS, HTTP hay application? Có artifacts và request IDs đủ hỗ trợ không?
2. **Ghi một câu change hypothesis:** sửa object/field nào sẽ cải thiện flow nào và expected packet/log/metric thay đổi ra sao?
3. **Xác định phạm vi:** exact source/destination identities, CIDR, IP family, protocol/port, directions, region/AZ, app/tenant và operation type.
4. **Đọc source of truth:** IaC/GitOps/policy/profile/zone/secret refs, planned diff, current effective revision và ownership; không dựa screenshot đã lỗi thời.
5. **Map blast radius:** affected and unaffected flows, shared DNS/route/NAT/LB/mesh, stateful connections, security inspection và management plane.
6. **Thu baseline:** metrics/logs/PCAP/route/DNS/TLS state có timestamp UTC, đúng cohort và sample size, gồm healthy control; ghi data coverage.
7. **Định nghĩa success:** primary SLIs, latency/error thresholds, numerator/denominator, observation window, positive application/business tests.
8. **Định nghĩa safety/abort:** unauthorized flows, TLS verify, DNS leak, 0.0.0.0/0 bypass, management connectivity, SLO regression và missing telemetry.
9. **Chuẩn bị rollback:** safe desired revision, config snapshot, owner/permission, từng bước/ordering, expected convergence và backout alternative khi không thể revert.
10. **Phê duyệt và giao vai trò:** change window, incident commander, operator, security reviewer, on-call observers và communication; xác nhận out-of-band access khi cần.

### Giai đoạn B — Triển khai có giới hạn

11. **Kiểm điều kiện P0:** controller state, system health và monitoring readiness, các dependency khác không đang deploy ngoài kế hoạch.
12. **Chỉ áp dụng đúng diff được duyệt:** không mở rộng rule, thay default route hoặc thêm public DNS fallback khi không có trong change envelope.
13. **Xác nhận effective state:** policy revision ở dataplane, DNS authoritative+resolver views, route next hop, cert distribution, Service/mesh target propagation.
14. **Chạy canary đúng đường lỗi:** safe read-only operation từ nguồn thật, fresh TCP connections, TLS verification, actual peer và request IDs; negative tests đúng phạm vi.
15. **Đánh giá GO/HOLD/STOP:** hard-abort security triggers trước, primary success và guardrails tiếp; nếu thiếu sample/telemetry thì HOLD, không tự expand.

### Giai đoạn C — Mở rộng, theo dõi và hoàn nguyên

16. **Expand theo pha đã phê duyệt:** tăng scope/traffic có kiểm soát; ghi số nguồn/zone/protocol đã thử và effective revision.
17. **Soak đủ vòng đời:** DNS TTL, BGP/route convergence, idle pooled sockets, VPN reconnect, cert propagation và normal/peak traffic theo cơ chế.
18. **Nếu trigger vi phạm:** dừng tăng scope, owner ra quyết định rollback/containment/forward-fix; không tự rollback về trạng thái không an toàn.
19. **Xác minh sau rollback hoặc sau keep:** controller và dataplane khớp safe state; fresh/existing flows, negative security tests, healthy controls và application outcomes được đo.
20. **Bàn giao:** before/after artifacts, exact queries, change ID, rollback target/triggers, observation window, các nhóm chưa test, reviewer sign-off và open items.

### 33.1. Điểm ra quyết định P0/P1/P2/P3

| Mốc | GO khi | HOLD khi | STOP/ROLLBACK khi |
| --- | --- | --- | --- |
| P0 | Evidence đủ, approval, scope, rollback ready | Chưa biết owner/source of truth/metrics | Out-of-scope, không có safe backout |
| P1 canary | Correct cohort + primary/safety PASS, đủ mẫu | Không đủ traffic, missing logs/convergence | Security violation, canary regression |
| P2 expand | Healthy controls và canary ổn định | Một AZ/IP family chưa kiểm | Unaffected cohorts vượt guardrail |
| P3 soak | Qua thời gian cơ chế, SLO/security PASS | Chưa qua TTL/idle/peak | Recurrent resets/route flaps/DNS leaks |
| Final | Reviewer chấp nhận phạm vi đã test | Partial verification có owner | Root cause còn active hoặc unsafe state |

### 33.2. Những câu hỏi owner phải trả lời tại thời điểm GO

~~~text
1. Change ID và planned diff có đúng object/revision chưa?
2. Actual source/destination match điều kiện của lỗi đã thấy?
3. Có source/port/region ngoài scope sẽ bị ảnh hưởng không?
4. Rollback target là safe approved state hay chỉ là old version?
5. Ai có quyền revert nếu operator mất kết nối tới controller?
6. Ngưỡng abort có nguồn đo và độ trễ đo được?
7. Các negative tests có được security owner chấp thuận?
8. Canary có thật sự đi qua đường lỗi không?
9. Có phải đợi DNS TTL/idle time/BGP convergence không?
10. Nếu kết quả không chắc chắn, trạng thái HOLD và owner tiếp theo là ai?
~~~

## 34. Mẫu kế hoạch thay đổi và nghiệm thu (điền trước khi thực thi)

~~~markdown
# CHANGE PLAN — CHG-<ID>

## A. Thông tin chung
- Incident ID và link evidence dossier:
- Loại: MITIGATION / REMEDIATION / ROLLBACK / FORWARD_FIX
- Owner/operator/security reviewer/incident commander:
- Thời gian UTC được phê duyệt, maintenance window:
- Tình trạng hiện tại / mức ưu tiên / mục tiêu:

## B. Change hypothesis
- Symptom có số đo:
- Root-cause boundary và confidence:
- Evidence IDs và competing hypotheses:
- Resource/field cần chỉnh, expected dataplane effect:
- Nếu hypothesis sai, dữ kiện nào chứng minh?

## C. Change envelope
- Account/project/cluster/region/AZ:
- Source identity/CIDR/SG, Pod namespace/labels:
- Destination FQDN/IP/endpoint/port:
- Protocol, direction, IPv4/IPv6, stateful/stateless:
- Exact controller/IaC revision và planned diff:
- Excluded flows/resources/public access:
- Dependencies (DNS/route/proxy/LB/mesh/VPN/cert):
- Blast radius and affected services/tenants:

## D. Pre-change baseline
- UTC window/time source/clock uncertainty:
- Requests/attempts numerator/denominator:
- Error rate/latency p95/p99 and healthy controls:
- DNS/chosen-IP/route/TCP/TLS/HTTP evidence:
- Security allow/deny baseline:
- Data coverage/sampling/ingest delay:
- Raw artifacts/hash/query IDs:

## E. Success & abort
- Primary success SLIs, thresholds, sources:
- Minimum sample size and cohorts per phase:
- Observation window: stabilization, TTL, idle, peak:
- Positive tests: DNS, route, TCP, TLS, HTTP, business:
- Negative tests: unauthorized sources, TLS/authz, leak:
- Guardrails for unaffected cohorts and capacity:
- Hard abort triggers and rollback thresholds:
- Missing telemetry rule (HOLD/FAIL):

## F. Execution / canary
- P0 preflight and approval:
- P1 source cohort, expected metrics, decision owner:
- P2 expansion scope and gates:
- P3 soak duration and monitoring:
- Version/resource/flow evidence after each phase:
- Communication/update cadence and on-call contacts:

## G. Rollback / safe-state
- Target safe state/LKG revision and why it is safe:
- Full prechange snapshot reference:
- Preconditions, exact approved revert steps/order:
- Out-of-band access and backout operator:
- Point of no return / irreversible effects:
- Controller vs dataplane convergence tests:
- Post-revert fresh/existing connections tests:
- If rollback impossible: approved forward-fix option:
- Escalation/incident commander:

## H. Result and handoff
- Decision: GO / HOLD / ABORT / ROLLBACK / ACCEPT / PARTIAL
- Actual before-after measurements, query/evidence IDs:
- Positive tests PASS/FAIL with exact scope:
- Negative/security tests PASS/FAIL:
- Missing coverage, untested IPv4/IPv6, zones/sessions:
- Reviewer sign-off, UTC, rationale:
- Monitoring owner and time window, rollback readiness:
- Open issues and follow-up owner/deadline:
~~~

**Chỉ điền những gì có bằng chứng.** Nếu chưa có source-specific DNS/cache hoặc không xác minh được proxy NAT map, ghi `UNKNOWN` hay `NOT_OBSERVED` cùng người phụ trách, **không tự bịa “PASS”**. Template này là ví dụ trình bày trong Markdown, không tạo một tài liệu khác trong thư mục module.

### 34.1. Ví dụ quyết định cuối trên ticket

~~~text
CHG-247 — PARTIALLY_ACCEPTED, 2026-12-08 10:30 UTC

SCOPE CHANGED:
  Scoped allow TCP/443 checkout zone-b → endpoint E.
  No public CIDR/routing/DNS/TLS config touched.

MEASURED OUTCOME:
  Zone-b connect failed attempts 61/500 before → 1/320 after.
  Actual chosen IP and TCP SYN/SYN-ACK confirmed at canary source.
  Authorized safe GET: HTTP/TLS verified in tested cohorts.

SAFETY:
  Negative source/port tests PASS in approved lab,
  effective firewall revision matches planned rule.

LIMITS:
  IPv6 traffic still untested; low-traffic night cohort pending.
  Production peak observation not yet available.

ROLLBACK:
  Approved safe revision R-27 and operator ready.
  Hard abort on unexpected ALLOW; monitor specific logs.

NEXT:
  Owner network-oncall to verify IPv6 and peak traffic
  before marking COMPLETE; security reviewer sign-off pending.
~~~

Điều kiện **PARTIALLY_ACCEPTED** được dùng vì chưa đủ phạm vi test/guardrails cho toàn sản phẩm dù affected IPv4 canary đã cải thiện. Một đội có thể có tên status khác, nhưng phải mô tả trạng thái **chính xác**.

## 35. Ghi nhớ

**Thay đổi mạng có thể “sửa lỗi” ở một phép thử mà vẫn tạo sự cố lớn hơn.** Vì vậy trước khi thực hiện, phải xác định **phạm vi thay đổi hẹp nhất tương ứng với điểm lỗi có chứng cứ**, **phạm vi ảnh hưởng trực tiếp/gián tiếp**, **state an toàn có thể trở về** và **tiêu chí thành công định lượng kèm ranh giới bảo mật**. Không lấy một lệnh CLI trả success, một `ping` thành công hay một HTTP 200 làm kết luận rằng mọi nguồn đã phục hồi.

Một kế hoạch đáng tin gồm **change hypothesis → source of truth và planned diff → baseline/counterfactual healthy controls → change envelope và blast radius → rollback readiness + hard stop triggers → canary đúng failure path → positive và negative tests → soak theo TTL/conntrack/idle/BGP/TLS lifecycle → quyết định GO/HOLD/ROLLBACK/ACCEPT → xác minh effective dataplane + bàn giao bằng chứng**. Nếu rủi ro không thể backout an toàn hoặc telemetry không đủ để ra quyết định, **dừng triển khai và củng cố kế hoạch**.

Phân biệt ba kết luận cuối: **“configuration applied”** là control-plane đã nhận; **“service improved in measured scope”** là outcome tốt trong cửa sổ/cohort đã thử; **“remediation validated”** là tất cả tiêu chí đã định sẵn, gồm security negative tests, coverage và observation window, đều đạt. Với thay đổi không thể rollback như certificate bị revoke, stateful data migration hoặc egress security incident, mục tiêu là **safe forward fix được phê duyệt**, không quay về quá khứ bằng mọi giá.
