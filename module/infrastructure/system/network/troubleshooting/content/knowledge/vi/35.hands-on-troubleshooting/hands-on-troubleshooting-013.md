# Tổ chức một phiên xử lý sự cố từ giả thuyết đến bằng chứng và xác minh phục hồi

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. **Điều phối một phiên xử lý sự cố mạng đầu cuối** từ tiếp nhận, xác định triệu chứng và phạm vi, xây dựng giả thuyết, thu bằng chứng, giảm ảnh hưởng, sửa nguyên nhân tới xác minh phục hồi và bàn giao.
2. Phân công rõ vai trò **incident commander, operator, evidence recorder, subject-matter expert, communications owner và change approver** khi quy mô sự cố phù hợp; một người có thể kiêm nhiệm nhưng phải nêu trách nhiệm và điểm dừng.
3. Chuyển câu “mạng chập chờn” thành **điều kiện tái hiện và mục tiêu đo** gồm nguồn, đích, giao thức, IP family, thời gian, request ID, tỷ lệ lỗi và ảnh hưởng người dùng.
4. Viết **giả thuyết có dự đoán kiểm chứng được**, chọn phép đo ít tác động nhất có khả năng phân biệt các giả thuyết, tránh thay nhiều biến cùng lúc.
5. Thu và liên kết bằng chứng từ **DNS, route/FIB, NAT/firewall, TCP/UDP, TLS, HTTP/gRPC, proxy, backend, packet capture và log**, bao gồm chiều request và response.
6. Lập nhật ký phiên theo thời gian UTC, phân biệt **sự kiện, quan sát, diễn giải và kết luận**; công bố giới hạn của dữ liệu thiếu/sampling/clock skew.
7. Đưa ra quyết định **tiếp tục quan sát, bác bỏ giả thuyết trong phạm vi, yêu cầu thêm evidence, mitigation, canary sửa lỗi hoặc rollback** bằng các gate cụ thể.
8. Chứng minh phục hồi trên **chính nhóm từng bị lỗi**, so trước/sau cùng đơn vị đo và mẫu số; kiểm thêm đường khác, client khác, kết nối cũ/mới và regression.
9. Hoàn tất handoff, cập nhật runbook, action items, người phụ trách và tiêu chí đóng sự cố mà không tự nhận đã xác định root cause khi chưa đủ bằng chứng.
10. Tự luyện một ca mạng tổng hợp qua bộ thẻ dữ kiện, mốc thời gian, câu hỏi tình huống, phiếu chấm và mẫu báo cáo có thể tái sử dụng.

Bài thuộc chương **Thực hành tổng hợp** của mô-đun **NETWORK_TROUBLESHOOTING**. Mục tiêu là rèn quy trình chẩn đoán từ triệu chứng và phạm vi ảnh hưởng đến kiểm tra DNS, IP, routing, TCP, TLS, HTTP và log/packet capture, **khoanh vùng bằng chứng thay vì chỉnh cấu hình theo phỏng đoán**.

> **Nguyên tắc an toàn:** Đây là bài thực hành mô phỏng. FQDN `api.example.test`, IPv4 `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, IPv6 `2001:db8::/32`, request IDs và số liệu đều giả định, không trỏ đến dịch vụ sản xuất. Chỉ chạy phép thử lên endpoint được phép, với xác thực hợp lệ và lưu lượng nhỏ. Không quét dải IP, flood, tự tạo packet drops, disable firewall/TLS verification, xóa DNS records, restart pods, chuyển routing hay thu thông tin nhạy cảm trên production ngoài quyền và change control.

## 1. Một phiên xử lý sự cố khác gì một danh sách lệnh?

### 1.1. Phiên có đầu vào, trạng thái, kết quả và người chịu trách nhiệm

Một kỹ sư có thể chạy `ping`, `dig` và `curl` rồi thấy đều thành công. Nhưng incident vẫn chưa kết thúc nếu người dùng đang lỗi, phiên TCP cũ vẫn rớt hoặc lỗi chỉ xuất hiện trên một backend.

Một **phiên xử lý có kỷ luật** phải trả lời:

- **What:** Triệu chứng chính xác ở lớp nào? Timeout tại DNS, TCP, TLS hay HTTP/gRPC?
- **Who/where:** Nhóm user/tenant/region/source IP/NAT pool/backend nào bị ảnh hưởng?
- **When:** Mốc đầu tiên đã biết, hiện tại, baseline, window và timezone?
- **Hypothesis:** Những cơ chế nào phù hợp với dữ liệu? Mỗi cơ chế dự đoán điều gì?
- **Evidence:** Phép đo nào có thể xác nhận hoặc bác bỏ cơ chế đó, thu tại đâu?
- **Decision:** Tiếp tục đo, mitigation có duyệt, sửa hẹp hay rollback?
- **Verification:** Khi nào có đủ dữ liệu để gọi là recovered, không chỉ một request PASS?
- **Handoff:** Rủi ro nào còn mở, dữ liệu nào thiếu, ai phụ trách?

### 1.2. Vòng lặp chẩn đoán

~~~text
  TRIỆU CHỨNG / IMPACT
           |
           v
   XÁC ĐỊNH COHORT + WINDOW
           |
           v
   LẬP GIẢ THUYẾT H1/H2/H3
           |
           v
   CHỌN MỘT PHÉP ĐO PHÂN BIỆT
           |
           v
    BẰNG CHỨNG + GIỚI HẠN
           |
           v
       CẬP NHẬT H
       /    |    \
      v     v     v
   ỦNG HỘ  LOẠI  CHƯA RÕ
      |     |     |
      +-----+-----+
           |
           v
    CÓ ĐỦ CĂN CỨ SỬA?
       /             \
      NO              YES
      |                |
  ĐO/ESCALATE       APPROVAL/CANARY
                       |
                       v
                   VALIDATION
                       |
                  PASS / FAIL
                   |      |
                   v      v
                MONITOR  ABORT/ROLLBACK
                   |
                   v
             BÁO CÁO/HANDOFF
~~~

Lưu ý: các nhánh `SUPPORTED` hoặc `REJECTED_IN_SCOPE` không nhất thiết là “đã xác minh mọi đường đi”. Một incident có thể chứa hai nguyên nhân ở hai cohort, hoặc mitigation khôi phục service trước khi root cause được chứng minh.

### 1.3. Trạng thái được dùng nhất quán

| Trạng thái | Điều đã đạt | Không hàm ý |
| --- | --- | --- |
| `DETECTED` | Có tín hiệu lỗi và phạm vi sơ bộ | Đã biết nguyên nhân |
| `TRIAGING` | Có impact, event unit, time window | Có đủ logs mọi hop |
| `INVESTIGATING` | Đang kiểm các giả thuyết | Mọi H đều đã thử |
| `MITIGATED` | Đã giảm ảnh hưởng có đo đạc | Sửa được root cause |
| `REMEDIATING` | Đang triển khai fix đã duyệt | Canaries đều PASS |
| `VERIFYING` | Đang đo phục hồi và regression | Có thể đóng ngay |
| `RECOVERED_IN_SCOPE` | Affected cohort đạt success gates | Toàn hệ thống không còn nguy cơ |
| `MONITORING` | Theo dõi ổn định/tái phát | Follow-up đã xong |
| `CLOSED` | Đã đáp ứng tiêu chí đóng, handoff | Không cần postmortem |
| `BLOCKED/ESCALATED` | Thiếu quyền/log/owner, cần bàn giao | Có thể đoán thay evidence |

### 1.4. Tại sao “đổi thử một cấu hình” dễ làm hỏng phiên?

Thay DNS TTL, firewall allow rule, LB target weight, TCP MSS và TLS truststore cùng lúc có thể làm triệu chứng biến mất, nhưng **không biết biến nào tạo ra hiệu quả**. Còn có thể:

- Che lỗi gốc, khiến sự cố lặp lại khi cache hoặc flow thay đổi.
- Phá security posture (bỏ hostname verification/mTLS).
- Gây chuyển traffic tới backend quá tải hoặc mất session.
- Làm sai timeline/packet evidence do config đã đổi.
- Tạo tác động phụ ở IPv6/region/tenant không thuộc cohort ban đầu.

Giữ một thay đổi có lý do, có scope, snapshot trước, approver, canary, metrics và rollback, thay vì “chỉnh đến khi curl xanh”.

## 2. Vai trò, nhịp phiên và các đầu ra

### 2.1. Nhóm tối thiểu và trách nhiệm

| Vai trò | Nhiệm vụ | Quy tắc |
| --- | --- | --- |
| Incident commander (IC) | Ưu tiên impact, thống nhất hypothesis/decision, phân công, gate và status | Không phải người chạy mọi lệnh |
| Diagnostics/operator | Đọc cấu hình hiệu lực, chạy probes được phép, ghi raw outcome | Không tự thay production |
| Evidence recorder/scribe | Timeline UTC, E-ID, H-ID, source, uncertainty và change events | Không suy diễn thay người đo |
| Network/SRE SME | DNS/IP/route/NAT/TCP/MTU/LB evidence | Phân biệt logical vs physical path |
| Application/PKI SME | TLS/SNI, HTTP/gRPC, app logs/DB, clients/retries | Không đổ mọi lỗi cho “network” |
| Communications owner | Update ngắn, status/impact, next update window | Chỉ công bố phần có bằng chứng |
| Change owner/approver | Review scope, rollout, abort and rollback | Phân tách quyền nếu quy trình yêu cầu |

Ở ca nhỏ, một người có thể là IC + scribe; nhưng **ai có quyền phê duyệt thay đổi** vẫn cần rõ. Khi cuộc gọi nhiều người, tránh hai người đồng thời chỉnh cùng target mà không thông báo.

### 2.2. Nhịp thực hành gợi ý (không phải SLA bắt buộc)

| Giai đoạn | Mục tiêu, không phải deadline tuyệt đối | Kết quả hữu hình |
| --- | --- | --- |
| Khởi động | Nhận triệu chứng, tạo incident ID, vai trò và impact | Incident brief |
| Triage nhanh | Xác định user cohort, event unit/time window, top suspects | Baseline/first H-list |
| Điều tra có hướng | Chọn phép đo phân biệt, ghi kết quả và bác bỏ | Evidence table + updated H-list |
| Quyết định | Mitigate / thêm evidence / canary fix / escalate | Decision log |
| Thực hiện | Change được duyệt, quan sát effect | Audit trail + actual config |
| Xác minh | Affected cohort + negative regression + long-lived paths | Verification worksheet |
| Kết thúc | Handoff, open risks, action items, timeline | Incident report |

Thời gian có thể ngắn hoặc dài tùy SEV và quyền đo. Đừng đặt ép buộc “phải sửa trong 10 phút” rồi bỏ qua change control.

### 2.3. Quy tắc một người nói một điều có thể kiểm tra

Thông điệp tốt trên bridge:

> “E-07: Từ 03:20 đến 03:25 UTC, gateway East ghi 120/800 upstream connection attempts tới Pod B bị TCP connect timeout; A là 3/790 trong cùng route. Sampled=false theo counters. H2 ‘Pod B path lỗi’ được ưu tiên; chưa biết firewall hay return route. Mình đề xuất kiểm flow logs của B trước khi restart.”

Thông điệp kém:

> “Có vẻ Pod B lag. Restart thử đi.”

Lời báo cáo nên phân biệt `OBSERVED`, `SUPPORTED`, `NOT_TESTED` và `REJECTED_IN_SCOPE`. Việc người khác không trả lời ngay không có nghĩa họ chấp thuận thay đổi.

### 2.4. Bốn tài liệu trong phiên

1. **Incident brief:** ai/đâu/khi nào/ảnh hưởng/các thước đo.
2. **Hypothesis board:** H-ID, dự đoán, phép đo, kết quả, trạng thái, owner.
3. **Evidence & decision log:** E-ID, observer, raw link, hạn chế, UTC time, change/gates.
4. **Verification & handoff:** trước/sau, affected cohort, regressions, new/old sessions, owner, next actions.

Có thể nằm trong cùng một ticket/document nếu phân quyền phù hợp. Không upload raw PCAP, access tokens hay key material vào kênh công khai.

## 3. Đề bài mô phỏng: HTTP 504 gián đoạn ở một backend sau failover

### 3.1. Tình huống đầu vào, cố tình chưa đủ để kết luận

Ngày giả định **2026-12-08**, một API trả HTTP 504 ngắt quãng khi gọi `https://api.example.test/v1/orders` từ một số client branch qua VPN. Tổng dashboard vẫn hiển thị thành công cao; vài người dùng phản ánh timeout. Hai backend `app-A` và `app-B` sau regional load balancer phục vụ cùng route. Gần thời điểm lỗi có một đợt VPN/NAT gateway failover và một rollout backend revision.

~~~text
Branch clients
   |
   | DNS A/AAAA api.example.test
   | IPv4 over enterprise VPN or dual-stack direct
   v
Corporate egress / NAT / IPsec VPN
   |
   v
Cloud regional HTTPS gateway (VIP 203.0.113.20)
   |
   +---- app-A: 10.40.5.10:8080 (AZ-a, revision r42)
   |
   +---- app-B: 10.40.6.20:8080 (AZ-b, revision r42/r43?)
           |
           v
      Shared DB/cache
~~~

**Lưu ý:** Sơ đồ này là **đường đi giả định**, chưa được xác nhận bằng actual client socket/gateway target logs. Client→gateway có thể dùng IPv6 trong một số trường hợp, gateway→backend IPv4; báo cáo phải ghi family cho từng leg.

### 3.2. Ticket ban đầu được phát cho nhóm

~~~yaml
incident_id: LAB-NET-20261208-013
reported_at: "2026-12-08T03:24:00Z"
initial_symptom: "Một số người dùng gặp HTTP 504 hoặc timeout"
url: "https://api.example.test/v1/orders"
first_known_failure: "khoảng 03:20Z, chưa xác minh clock"
suspected_scope: "branch-east qua VPN"
error_rate_global: "0.8% theo dashboard, event unit chưa rõ"
recent_changes:
  - "VPN gateway failover quanh 03:18Z"
  - "Backend rollout r43 quanh 03:19Z"
known_good: "Một curl từ laptop SRE báo HTTP 200"
missing:
  - "Actual remote IP và IP family của failing requests"
  - "Gateway response source, upstream target và request IDs"
  - "NAT/conntrack state, forward/return path"
  - "Client final outcomes vs retries"
  - "Effective backend revision at incident window"
~~~

**Nhiệm vụ:** Không dựa vào “failover gần thời điểm lỗi” hoặc “curl từ laptop PASS” để chốt root cause. Bắt đầu bằng event definition và bằng chứng thực tại **cohort bị ảnh hưởng**.

### 3.3. Thành công của bài thực hành được định nghĩa trước

Người học đạt khi trình bày được:

- Tỷ lệ lỗi với **numerator/denominator** cho logical requests và/or gateway attempts, đúng window.
- Một bảng ≥3 giả thuyết có **falsifiable predictions**, kết quả và trạng thái.
- Flow chart ghi đúng source/destination IP, NAT stage, IP family và request/response hop.
- Ít nhất hai nguồn chứng cứ độc lập (client/gateway, network flow/PCAP, backend logs).
- Một phép thử **có kiểm soát, read-only**, giữ các biến không thử.
- Một root-cause candidate được giới hạn bởi scope, hoặc lý do hợp lệ để **không khẳng định**.
- Mitigation/fix proposal có owner/approval/abort/rollback, không yêu cầu chạy thật trên production.
- Verification plan tách **new connection, existing sessions, user-facing outcome**, regression và monitoring.
- Báo cáo tình trạng, timeline và open risks có thể bàn giao.

Đây là bài học về **quy trình giải quyết**, không đòi người học “đoán trúng thủ phạm” khi chưa nhận các thẻ bằng chứng.

## 4. Khởi tạo phiên và xác định đại lượng cần đo

### 4.1. Năm câu hỏi triage đầu tiên

1. **Ai** đang lỗi (client/tenant/branch/source NAT/ISP/client version) và ai đã kiểm chứng?
2. **Lỗi gì**: DNS, TCP connect/refused, TLS, HTTP 504, gRPC deadline, app timeout? Có request ID và exception chain không?
3. **Ở đâu**: FQDN, port, actual remote IP, backend/AZ, network namespace, proxy/VPN/route, IPv4/IPv6?
4. **Khi nào**: UTC incident window, last-known-good/first-known-bad, recent deploy/failover, clock synchronization?
5. **Bao nhiêu**: logical requests failed/total, upstream attempts failed/total, user-visible p95/p99, retries và ảnh hưởng business?

Không trả lời bằng các suy luận kiểu “tất cả branch-East lỗi” nếu chỉ một user báo, hoặc “DNS OK” nếu chỉ có một `nslookup` sau sự cố.

### 4.2. Đếm đúng final requests và upstream attempts

~~~text
Logical request R-42 from branch-East
  Attempt 1 -> backend B -> gateway timeout
  Attempt 2 -> backend A -> HTTP 200
  Final response: 200, high latency
~~~

- User-facing: `0 failed / 1 logical request`.
- Upstream attempts: `1 failed / 2 attempts`.
- Backend B: `1/1`, backend A: `0/1`.
- Một TCP connection có thể carry nhiều HTTP/2 streams; counts khác nữa.

Một dashboard global rate 0,8% có thể che một backend/region có 18% failed attempts. Report **source metric, unit, numerator, denominator, exact UTC window, sampling policy và retry behavior**.

### 4.3. Mẫu triage ban đầu

| Field | Giá trị ban đầu | Trạng thái |
| --- | --- | --- |
| FQDN/route | `api.example.test/v1/orders` | Từ ticket, cần so app config |
| Source | branch-east clients | Chưa biết egress public IP |
| Destination | Gateway VIP `203.0.113.20:443` | Cần actual socket logs |
| Backend | A/B | Chưa chứng minh request vào B |
| Symptom | HTTP 504 + client timeout | Cần tách response source |
| Window | 03:20–03:30Z | Ước lượng |
| Global failures | 0,8% | Chưa biết đơn vị/sample |
| Client IP family | Unknown | Không được suy từ A/AAAA |
| VPN failover | ~03:18Z | Chỉ là temporal correlation |
| Deployment r43 | ~03:19Z | Chỉ là temporal correlation |
| User impact | Unknown | Cần số client/logical requests |

Đừng đưa “failover làm lỗi” vào cột sự thật trước khi chứng minh return route/NAT/session impact.

### 4.4. Mốc UTC và clock uncertainty

~~~text
Client log: 2026-12-08T10:21:03.100+07:00
Gateway log: 2026-12-08T03:21:03.090Z
Backend log: 2026-12-08T03:21:03.160Z
~~~

Cùng phút UTC, không cách 7 giờ. Chênh 10–70 ms giữa các host **không tự là latency** nếu chưa biết NTP/PTP offset/precision; ưu tiên duration đo bằng monotonic clock cùng host. Event time, ingestion time và time of observation phải tách. Không tự nhận mốc first-known-failure là thời điểm bắt đầu tuyệt đối.

### 4.5. Hỏi mức tác động và tiêu chí escalations

Nếu checkout/payment đang thất bại, tăng mức ưu tiên theo policy ngay cả khi overall error rate thấp. Kênh hỗ trợ khách hàng, incident commander và service owner cần nhận **mức ảnh hưởng đang xác minh**; không chờ root cause mới thông báo. Nếu có nguy cơ thay firewall/routing/PKI hoặc đụng dữ liệu nhạy cảm, chỉ owner có thẩm quyền thực hiện sau approval.

## 5. Lập bảng giả thuyết kiểm chứng được trước khi chạy lệnh

### 5.1. Công thức viết một giả thuyết tốt

Mỗi giả thuyết nên có:

1. **Cơ chế:** Thành phần/hop nào có thể tạo ra symptom?
2. **Dự đoán:** Nếu cơ chế đúng, log/counter/packet/trace **phải** cho thấy điều gì?
3. **Phép kiểm:** Quan sát hoặc thử nghiệm read-only nào phân biệt được với giả thuyết khác?
4. **Điều kiện bác bỏ:** Kết quả nào làm giả thuyết không còn giải thích được **cohort và window đang xét**?
5. **Phạm vi & giới hạn:** Trường hợp nào chưa đo hoặc có confounder?
6. **Owner:** Ai có quyền đọc bằng chứng/thực hiện test?
7. **Trạng thái:** `NOT_TESTED`, `SUPPORTED`, `REJECTED_IN_SCOPE`, `INCONCLUSIVE`, `CONFIRMED_IN_SCOPE`.

Không viết “H1: lỗi mạng” hoặc “H2: do firewall” nếu không có điểm quan sát cụ thể và prediction có thể sai.

### 5.2. Bảng H1–H7 của ca mô phỏng

| H | Cơ chế nghi ngờ | Dự đoán nếu đúng | Phép đo có giá trị phân biệt | Trạng thái lúc đầu |
| --- | --- | --- | --- | --- |
| H1 | Resolver trả DNS NXDOMAIN/SERVFAIL hoặc IP cũ | Failing request không có remote IP hợp lệ, lỗi trước TCP | Client DNS/cache logs và actual socket IP | `NOT_TESTED` |
| H2 | IPv6 path/client Happy Eyeballs gây timeout | Failures tập trung first IPv6 attempts hoặc một AAAA VIP, IPv4 độc lập PASS | Per-attempt family/remote IP, `curl -4/-6` cùng source | `NOT_TESTED` |
| H3 | VPN failover gây thiếu return route/conntrack state | SYN tới gateway nhưng SYN-ACK hoặc response không trở về ở affected 5-tuple | Pre/post-NAT flow logs, captures ở cả hai đầu, return FIB | `NOT_TESTED` |
| H4 | LB phân phối requests lỗi tới app-B/AZ-b | Per-target attempts tới B lỗi cao; A cùng route/timing tốt | Gateway upstream target+flags, Pod UID, route/revision | `NOT_TESTED` |
| H5 | TLS SNI/chain/CA không hợp lệ | TLS handshake verify failure/alert xảy ra **trước** HTTP và liên quan SNI/IP | Gateway/client TLS logs, certificate chain cùng IP/SNI | `NOT_TESTED` |
| H6 | Backend B r43 xử lý chậm do DB pool exhaustion | Gateway gửi request tới B, app span chờ pool, response sau deadline; revision/rate tương quan | App trace R-ID, DB pool active/pending, HTTP upstream timeout | `NOT_TESTED` |
| H7 | Gateway own timeout/queue policy quá ngắn | App hoàn thành nhưng gateway cắt trước; per-try deadline hoặc overflow ở gateway | Gateway config, response flags, per-hop timing, app completion | `NOT_TESTED` |

**Giải thích:** H4 có thể là điều kiện phân phối, H6 là mechanism của B; chúng có thể cùng đúng. H7 có thể là **contributing factor** làm HTTP 504 dễ xuất hiện khi B chậm, không nhất thiết một root cause cạnh tranh. H3 hợp thời điểm VPN failover nhưng chưa có evidence packet.

### 5.3. Điều kiện loại phải hẹp và được định nghĩa trước

- H1 dạng “R-42 không resolve được IP nên 504” bị bác bỏ nếu R-42 có client→gateway TCP/TLS established, gateway request ID và backend attempt. **Không** loại mọi DNS failures của mọi user.
- H2 dạng “mọi lỗi nằm ở IPv6 leg” bị bác bỏ nếu cùng signature xảy ra trên flow IPv4 đã xác nhận. **Không** loại một lỗi IPv6 độc lập trên nhóm khác.
- H3 dạng “SYN bị mất trên đường forward” bị bác bỏ cho R-42 nếu backend nhận HTTP request. Nhưng **không** loại mọi VPN/return route issues, nhất là flows khác.
- H5 dạng “gateway→backend TLS fail” bị bác bỏ nếu leg đó dùng plain HTTP và gateway/Pod chứng minh request HTTP được nhận; client→gateway TLS vẫn cần đánh giá riêng.
- H6 không bị bác bỏ chỉ vì một `GET /health` tại B trả 200: health path có thể không dùng DB pool.
- H7 “mọi 504 do proxy overflow trước target selection” bị bác bỏ nếu gateway đã chọn B, gửi request và timeout ở upstream response; vẫn có thể còn timeout policy gây amplification.

**Quan trọng:** `Không thấy lỗi trong log` chỉ là negative evidence nếu logging đủ, đúng target/time/filter, không sampled, không trễ ingest và request ID được truyền qua hop. Thiếu dữ liệu là `INCONCLUSIVE`, không phải `REJECTED`.

### 5.4. Quy tắc ưu tiên phép đo

Một phép đo tốt nên:

- Thật sự **phân biệt** các H còn khả dĩ.
- Dùng dữ liệu **đã có** trước khi tạo traffic mới.
- Có mức tác động, quyền truy cập và chi phí thấp.
- Có điều kiện PASS/FAIL rõ, khả năng tái lập và observer được xác minh.
- Không làm thay đổi nhiều biến/cấu hình cùng lúc.
- Hỗ trợ quyết định tiếp theo (giữ H, loại H, escalate hoặc canary).

Ví dụ, nếu gateway access logs sẵn có cho request IDs, việc phân tích `upstream_target`, `response_flags` và `duration` có thể tách H4/H6/H7 nhanh hơn hàng trăm lần ping đến VIP. Nếu chưa biết IP thực, bắt đầu bằng log client socket và DNS/cache trước khi chạy path test.

### 5.5. Dòng nhật ký giả thuyết cập nhật qua thời gian

~~~yaml
hypothesis_id: H6
description: "Backend B r43 chờ DB connection pool quá lâu"
status: NOT_TESTED
scope:
  route: "/v1/orders"
  source: "branch-east"
  backend: "Pod UID chưa xác minh"
  window_utc: "[03:20,03:30)"
prediction:
  - "Request có ID trùng ở gateway và app B"
  - "Gateway đã gửi request, upstream timeout sau configured deadline"
  - "App trace cho thấy DB pool wait tăng và response muộn"
safe_tests:
  - "Đọc gateway target/timeout flags"
  - "Đọc app traces và DB pool gauges"
  - "So B r43 với A r42 cùng method/window"
falsifiers:
  - "Các failing requests không hề tới B"
  - "B xử lý và trả trước gateway deadline, transport mất response"
limitations:
  - "Nếu logs sampled hoặc clocks lệch cần mở rộng evidence"
owner: "service SRE + application owner"
~~~

Một H có thể đổi từ `NOT_TESTED` → `SUPPORTED` → `CONFIRMED_IN_SCOPE`, hoặc ngược lại. **Giữ lịch sử** vì nó cho thấy tại sao team đổi hướng, thay vì xóa những giả thuyết từng sai.

## 6. Chọn đơn vị quan sát và thu chứng cứ đủ liên kết

### 6.1. Phân biệt các luồng thực

~~~text
Logical user request R-42
  Client TCP C1 -> HTTPS gateway: 203.0.113.20:443
     Gateway upstream attempt U1 -> B: 10.40.6.20:8080
       Application handler -> DB connection pool wait
     Gateway returns 504 after timeout
  Optional client retry R-42/U2 -> A: 10.40.5.10:8080 -> 200
~~~

Một request có thể tạo **hai upstream attempts**, mỗi attempt là TCP connection khác hoặc stream trên connection lâu dài. Khi proxy terminate TLS, client IP family không đồng nghĩa upstream family. `Gateway HTTP 504` không tự có nghĩa backend ứng dụng trả 504.

### 6.2. Các trường quan trọng để join client/gateway/backend

| Trường | Ví dụ | Lý do |
| --- | --- | --- |
| `logical_request_id` | R-42 | Nối user-facing outcome qua retries |
| `gateway_request_id` | gw-419 | Nối client→gateway và upstream |
| `attempt_id` | U1/U2 | Không đếm lẫn retries |
| `timestamp/event_time` | 2026-12-08T03:22:05Z | Xếp timeline có clock caveat |
| `source_ip:port` | `198.51.100.44:51002` | NAT/return flow |
| `dest_ip:port` | `203.0.113.20:443` | Actual socket endpoint |
| `upstream_target` | `10.40.6.20:8080` | Biết app A/B |
| `backend_pod_uid` | UID-B-21 | IP tái sử dụng sau rollout |
| `revision/zone` | r43/AZ-b | Phân biệt release/zone confounder |
| `client_ip_family` | IPv4 | Family ở leg client→gateway |
| `upstream_ip_family` | IPv4 | Family ở leg gateway→B |
| `response_origin` | gateway-local | Gateway tạo 504 hay backend |
| `response_flags` | UT (ví dụ tùy proxy) | Proxy timeout/upstream reasons |
| `duration/deadline` | 1000ms | So app span và gateway limit |
| `retry_attempt` | 1/2 | Tách first attempt và final result |

Không phải hệ nào cũng có các field này; ghi `UNKNOWN` thay vì suy đoán. Header request ID do internet client gửi có thể bị spoof; dùng IDs đáng tin của gateway/trace nếu có và bảo vệ PII.

### 6.3. Mẫu sổ bằng chứng

| E-ID | Nguồn/điểm quan sát | Cửa sổ UTC | Kết quả | Giới hạn |
| --- | --- | --- | --- | --- |
| E-01 | Client SDK logs | 03:20–03:30 | Requests và final statuses | Retry/sampling cần xác minh |
| E-02 | Resolver logs | 03:22 | A/AAAA và TTL | App cache khác |
| E-03 | Gateway access/metrics | 03:20–03:30 | Per-upstream target, 504/flags | Proxy local vs app status |
| E-04 | Backend B tracing | 03:21–03:26 | Handler/DB pool spans | Sampling và clock |
| E-05 | VPN/NAT flow logs | 03:18–03:30 | Pre/post-NAT tuples, verdict | Aggregated counters |
| E-06 | Safe client probe | 03:25 | DNS/TCP/TLS/HTTP phase timings | Không đại diện mọi user |
| E-07 | Deployment audit | 03:19 | Revision r43 rollout target | Temporal correlation |
| E-08 | Controlled canary | Sau approval | Same route, fix vs baseline | Traffic mix/volume |

`E-ID` phải trỏ tới evidence bundle hoặc truy vấn lưu lại trong hệ thống có RBAC, không phải dòng chữ do operator nghĩ ra. Nêu tool version, filters, time, exit code khi cần, packet loss của capture và thông tin độ đầy đủ của logs.

### 6.4. Một bằng chứng không thấy có thể là lỗi telemetry

Nếu client thấy HTTP 504 mà backend B không có request ID, các khả năng:

- Gateway chưa gửi upstream request (no healthy target, circuit breaker, connect timeout).
- Request đi A/target khác hoặc Pod B đã restart, IP đổi.
- Header ID bị proxy đổi; trace bị sampled.
- App access log bị tắt/ingest trễ/drop.
- Request tới B nhưng process fail trước logging.
- Query sai timezone/namespace/filter.

Bởi vậy cần **gateway target selection** và logs của đúng UID/version/time. Không kết luận “gói bị rơi giữa gateway và B” chỉ từ absence of one app log.

### 6.5. Đếm tỷ lệ lỗi đúng

\[
\operatorname{error\_rate} = \frac{\text{failed eligible events}}{\text{all eligible events}}
\]

Ví dụ giả định:

~~~text
Gateway upstream attempts:
  app-A 4 / 500 = 0.8% failed
  app-B 96 / 480 = 20% failed

User logical requests:
  final errors 18 / 1600 = 1.125%

Global service SLO:
  must use same logical-event definition and actual total traffic.
~~~

Không thay `20% app-B attempts` cho `20% users failed`; SDK retries có thể che lỗi và tăng latency. Backend bị LB eject với `0 errors / 0 attempts` là **N/A**, không phải 0% healthy.

### 6.6. Tính đối chứng và yếu tố gây nhiễu

Nếu B nằm AZ-b **và** chỉ B chạy r43, tỉ lệ lỗi theo backend, zone và revision là các biến chưa tách độc lập. Cần cùng revision ở AZ khác hoặc same AZ với revision cũ trong canary **được phép**, hoặc đọc app error mechanism trực tiếp.

Các confounders khác: client source NAT pool, IPv4 vs IPv6, HTTP method, payload size, gRPC vs HTTP/1.1, connection reuse, time-of-day/peak, DB replica và cache HIT/MISS.

Không lấy trung bình cộng các tỷ lệ trên groups có denominator khác; không nhận `0/4 errors` làm chứng minh group không lỗi; không dùng error-biased sampled traces để suy tỷ lệ population.

## 7. Bộ công cụ quan sát: chọn theo lớp lỗi và phạm vi

### 7.1. Bản đồ công cụ và giới hạn

| Tầng | Công cụ thường dùng | Kết quả tốt cần ghi | Không tự chứng minh |
| --- | --- | --- | --- |
| DNS | `dig`, `getent`, `Resolve-DnsName` | Resolver/TTL/A/AAAA và time | App dùng chính IP đó |
| IP/route | `ip route get`, `ip rule`, `Find-NetRoute` | Source/next hop/interface/FIB hiện tại | Return route/trạng thái quá khứ |
| TCP | `ss`, `Test-NetConnection`, `tcpdump` | 5-tuple/SYN/SYN-ACK/RST/timers | TLS/HTTP thành công |
| VPN/flow | Tunnel counters, NAT/conntrack, cloud flow logs | Forward/return mappings/verdict | Apps nhận request |
| TLS | `openssl s_client`, JSSE/gateway TLS logs | SNI/chain/verify/alert | Business HTTP success |
| HTTP | `curl`, gateway/app access logs | Remote IP, code, timing, response source | Toàn bộ backend/region khỏe |
| gRPC/HTTP2 | App traces, Envoy/gRPC logs | Method, grpc-status, stream/deadline | TCP connect lỗi chỉ vì RPC lỗi |
| Backend | Pod UID/revision, app logs/DB pool metrics | Handler latency/queue/pool wait | WAN không có lỗi |
| Correlation | Tracing/metrics, E-ID register | Same ID/attempt/time across hops | Causality nếu thiếu kiểm soát |

### 7.2. Kiểm nhanh nguồn và network namespace

Trong môi trường Linux read-only có công cụ sẵn:

~~~bash
date --iso-8601=seconds
hostname
ip -br addr
ip -4 rule show
ip -6 rule show
ip -4 route get 203.0.113.20
ip -6 route get 2001:db8:40::20
~~~

Đọc `source`, interface, default route, VRF/policy tables và IP family **tại namespace nơi app thực chạy**. Một laptop bên ngoài VPN hoặc container khác có route/proxy/DNS khác; cùng FQDN không bảo đảm cùng CDN PoP/remote IP.

### 7.3. DNS: so lookup với IP socket thực

~~~bash
dig +time=2 +tries=1 api.example.test A
dig +time=2 +tries=1 api.example.test AAAA
getent ahostsv4 api.example.test
getent ahostsv6 api.example.test
~~~

`dig` và `getent` có thể dùng paths khác nhau; ứng dụng/JVM/proxy lại có DNS cache khác. Ghi actual `remote_ip` từ socket/curl/gateway log. Không gọi H1 “bị bác bỏ toàn hệ” chỉ vì truy vấn DNS mới trả A record hợp lệ.

### 7.4. Kết nối HTTPS: tách family và phase

Ví dụ GET endpoint read-only được phép:

~~~bash
curl -4 -sS --connect-timeout 3 --max-time 10 \
  -o /dev/null \
  -w 'ip=%{remote_ip} code=%{http_code} tcp=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total}\n' \
  'https://api.example.test/health'

curl -6 -sS --connect-timeout 3 --max-time 10 \
  -o /dev/null \
  -w 'ip=%{remote_ip} code=%{http_code} tcp=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total}\n' \
  'https://api.example.test/health'
~~~

`time_connect`, `time_appconnect` và `time_starttransfer` là **mốc tích lũy**, không phải durations độc lập; để tính một phase có thể lấy hiệu nếu cùng connection và semantics phù hợp. `http_code=000` biểu thị không có HTTP response hợp lệ, không phải status 000 từ server. `curl` có thể đi qua proxy và SSL backend khác app; ghi proxy, CA trust, remote IP và IP family thực.

### 7.5. Ghim IP giữ URL hostname/SNI và xác thực TLS

~~~bash
curl -v \
  --resolve 'api.example.test:443:203.0.113.20' \
  --connect-timeout 3 --max-time 10 \
  'https://api.example.test/health' -o /dev/null
~~~

Lệnh ghim **client-facing endpoint IP** trong phép thử mà vẫn dùng `api.example.test` cho URL/SNI/Host/hostname validation (khi direct path). Đây không phải cách ép LB chọn backend B và không kiểm chứng DNS resolver đã hoạt động đúng. Nếu qua CONNECT proxy/CDN anycast, actual route/PoP có thể khác; phải kiểm output. Không dùng URL IP literal + HTTP Host giả làm TLS equivalent; không dùng `curl -k` để “sửa” certificate errors.

### 7.6. TCP sockets và path

~~~bash
ss -tn
ss -tin
ss -s
tracepath -4 203.0.113.20
~~~

`ss` cho local TCP sockets và retransmit/timers tùy kernel; forwarded flows ở gateway cần conntrack/flow logs. `tracepath`/traceroute có ICMP replies/filter/ECMP khác TCP application path, không chứng minh chính xác hop đã drop. Không dùng các lệnh liên tục nếu có traffic limit.

### 7.7. Đối chứng TLS đúng SNI và hostname

~~~bash
openssl s_client -connect 203.0.113.20:443 \
  -servername api.example.test \
  -verify_hostname api.example.test \
  -verify_return_error </dev/null
~~~

Lệnh dùng OpenSSL trust roots/provider riêng; `CONNECTED` không phải chain validation success nếu không xem verify outcome/hostname. Nếu app gặp 504 **sau** TLS client→gateway thành công, đừng tự đổi CA khi chưa biết gateway→backend có TLS hay không.

### 7.8. PowerShell và Windows: đối chiếu từ đúng client host

~~~powershell
Get-Date -Format o
Get-NetIPConfiguration -All
Resolve-DnsName -Name api.example.test -Type A
Resolve-DnsName -Name api.example.test -Type AAAA
Find-NetRoute -RemoteIPAddress 203.0.113.20
Test-NetConnection -ComputerName 203.0.113.20 -Port 443 -InformationLevel Detailed
Get-NetTCPConnection -State Established |
  Select-Object LocalAddress,LocalPort,RemoteAddress,RemotePort,OwningProcess
~~~

`Test-NetConnection` mở **một TCP connection mới**, không chứng minh TLS/HTTP hoặc một kết nối đang reuse là khỏe. Browser có thể dùng DNS-over-HTTPS; corporate proxy PAC/NRPT/VPN driver có path khác PowerShell shell. Lệnh host Windows cũng không nhất thiết đại diện ứng dụng trong WSL, Docker hoặc Hyper-V.

Trong Windows PowerShell 5.1, `curl` có thể là alias của `Invoke-WebRequest`; nếu cần syntax libcurl, dùng `curl.exe` khi đã có:

~~~powershell
curl.exe -4 -v --connect-timeout 3 --max-time 10 --resolve "api.example.test:443:203.0.113.20" -o NUL "https://api.example.test/health"
curl.exe -V
~~~

`curl.exe -V` giúp xác định TLS backend của bản build (Schannel/OpenSSL...), HTTP/2 support và sự khác biệt với Java/browser. Giữ certificate verification bật; không dùng `-k` chỉ để tạo kết quả PASS giả.

### 7.9. Kubernetes: service VIP không phải Pod backend

Với RBAC read-only sẵn có:

~~~bash
kubectl config current-context
kubectl get pods -n shop -o wide
kubectl get deployments -n shop
kubectl get services -n shop
kubectl get endpointslices -n shop
kubectl get pods -n shop -o wide --show-labels
~~~

Đọc Pod UID, creation timestamp, revision, node/AZ, Ready state và EndpointSlices IPv4/IPv6. Pod IP có thể tái sử dụng sau rollout; join evidence bằng UID + time. `kubectl get pods` không chứng minh gateway đã chọn đúng B. Cần proxy upstream target logs/traces.

Nếu hệ có Istio sidecars và tool/permission tương ứng:

~~~bash
istioctl proxy-status
istioctl proxy-config endpoints ingress-gw-example -n shop
istioctl proxy-config clusters ingress-gw-example -n shop
~~~

Cú pháp/khả dụng phụ thuộc phiên bản và deployment; ambient/waypoint có khác biệt. `SYNCED` không bảo đảm request thực tới backend. Không tạo privileged debug Pod hay `kubectl exec` production ngoài quyền và quy trình.

### 7.10. Packet capture tại các điểm phù hợp

~~~text
C1 Branch client / VPN inner endpoint
  -> C2 VPN egress NAT (pre/post translation)
  -> C3 Regional HTTPS gateway VIP 203.0.113.20
  -> C4 Gateway upstream to B 10.40.6.20:8080
  -> C5 Pod B to DB dependency
  -> Return path (source/destination reversed with NAT)
~~~

Một CDN/gateway terminate TLS/TCP rồi mở upstream connection **mới** làm 5-tuple và đôi khi family khác. Không so TCP sequence numbers của client và B như một connection nếu có proxy.

Ví dụ giới hạn capture tại interface được phép:

~~~bash
sudo tcpdump -i eth0 -nn -tttt -s 96 -c 120 \
  'host 203.0.113.20 and tcp port 443'

sudo tcpdump -i eth0 -nn -tttt -s 96 -c 120 \
  'host 10.40.6.20 and tcp port 8080'
~~~

`-c 120` giới hạn packet count nhưng có thể chưa tự dừng nếu traffic thấp; cần cơ chế stop theo runbook. Snaplen 96 vẫn có thể lộ payload/metadata, nên giữ raw PCAP theo RBAC và retention. Capture drops, offloads, VPN outer/inner interfaces, NAT mapping và ECMP có thể làm quan sát sai lệch.

### 7.11. Đọc packet mà không kết luận quá mức

| Mẫu quan sát | Gợi ý | Cần bằng chứng bổ sung |
| --- | --- | --- |
| SYN, không thấy SYN-ACK | Route/firewall/return/listener | C2/C3 both directions, NAT mapping |
| SYN/SYN-ACK/ACK rồi HTTP 504 | Client TCP connection hoàn thành | Gateway response source, upstream phase |
| Gateway gửi bytes tới B, B ACK | TCP stack B nhận bytes | App handler/queue/response logs |
| App trả sau gateway deadline | App processing chậm hoặc downstream wait | Traces, DB pool, timeout config |
| Retransmits chỉ với payload lớn | PMTU/MSS/packet loss/congestion | ICMP PTB, size, path captures |
| Reused C1 lỗi, new C2 PASS | Connection reuse/NAT/state issues | Connection generation/5-tuples |
| TLS alert trước HTTP | PKIX/SNI/mTLS/protocol | Peer TLS logs và actual certificate |
| Proxy 503 no healthy upstream | LB health/ejection/overflow | Target selection/response flags |

Một packet không thấy không tự chứng minh firewall DROP vì capture có thể sai interface/namespace, filter/NAT tuple, ECH/TLS encryption hoặc packet drops. TCP ACK từ kernel không chứng minh app handler đã xử lý xong.

### 7.12. TCP, TLS, HTTP là ba mốc xác minh khác nhau

- TCP 3-way handshake PASS cho **flow/hop** đó; không chứng minh TLS và HTTP.
- TLS handshake + hostname verification PASS cho **đúng TLS leg**; không chứng minh backend business.
- HTTP 200 từ health endpoint không kiểm tra DB/POST/tenant/long-lived streams.
- gRPC `grpc-status=OK` đo method theo ngữ cảnh RPC; HTTP/2 status 200 không tự đồng nghĩa gRPC success.
- User-facing final 200 có thể nhờ retries, vẫn tăng latency, load và nguy cơ duplicate writes.

Đừng dùng `ping PASS` hoặc một `curl GET /health PASS` để bác bỏ mọi HTTP 504 ngắt quãng.

## 8. Thẻ bằng chứng của lab: phát lần lượt rồi cập nhật giả thuyết

Toàn bộ thẻ dưới đây là **dữ liệu giả định**. Khi thực hành, scribe nên chỉ công bố thẻ kế tiếp sau khi nhóm đã ghi rõ giả thuyết, phép đo ưu tiên và điều kiện có thể bác bỏ. Mục tiêu là luyện **ra quyết định từ evidence mới**, không đọc trước lời giải.

### Thẻ E-09 — Gateway counters theo target

~~~text
Observer: gateway-east, route GET /v1/orders
UTC window: [03:20,03:30)
Unit: upstream attempt; unsampled counters (lab assumption)

Target A 10.40.5.10:8080:
  4 failures / 500 attempts = 0.8%
Target B 10.40.6.20:8080:
  96 failures / 480 attempts = 20.0%

B failure class: upstream request/response timeout (example UT flag)
Gateway per-try deadline: 1000 ms
~~~

**Câu hỏi:** H4 có thêm evidence không? Có: attempts tới B có tỷ lệ lỗi cao. Nhưng **chưa** chứng minh B application bug, AZ networking, database, DNS hay VPN. Cần response source, kết nối tới B và app traces.

### Thẻ E-10 — Một request đi trọn tới B nhưng gateway timeout

~~~text
Gateway R-42 / attempt U1:
  selected target B, upstream TCP established
  request forwarded at 03:22:05.100Z
  gateway local 504 at 03:22:06.100Z (1000ms from its timer)

Application B trace with matching U1:
  request handler started at about 03:22:05.11xZ
  DB connection pool acquisition wait ~1320 ms (monotonic duration)
  handler completed ~1600 ms after app receipt
~~~

**Câu hỏi:** Giả thuyết H3 “SYN từ gateway không tới B” còn giải thích U1 không? Không, vì app B nhận đúng request. Nhưng chỉ được `REJECTED_IN_SCOPE` cho cơ chế này trên U1. H6 có cơ chế latency phù hợp; phải kiểm cùng source/window và effective pool config.

### Thẻ E-11 — Phân định DNS/TCP/TLS cho request U1

~~~text
Client R-42 DNS cache: api.example.test A -> 203.0.113.20
Actual client->gateway peer: 203.0.113.20:443, IPv4
Client->gateway TCP: established
Client->gateway TLS: handshake and hostname verification PASS
Gateway->B: plain HTTP/TCP to 10.40.6.20:8080
Gateway: HTTP 504 after upstream response deadline
~~~

**Câu hỏi:** Có nên import CA hoặc xóa AAAA để xử lý U1? Không. Nó đã đi qua client DNS, TCP và TLS. Các client/flow khác vẫn cần đo nếu có signatures khác; không gọi toàn hệ thống IPv6/TLS khỏe chỉ từ U1.

### Thẻ E-12 — NAT/VPN/source network có liên quan thế nào?

~~~text
Client branch-east egress after SNAT: 198.51.100.44
For U1: gateway received HTTP request, then sent to B
B app confirmed matching request ID U1
Branch-west also had some slow B requests at similar time
Branch-east traffic had a higher share assigned to B
~~~

**Câu hỏi:** VPN failover có là root cause trực tiếp của U1? Không có bằng chứng về packet bị mất trước B trên U1. VPN failover có thể vẫn gây **một incident khác** cho SSH hoặc flow cũ, nên chỉ loại H3 cụ thể trong U1, không loại mọi return-path problems.

### Thẻ E-13 — Backend revision và DB pool

~~~text
Backend B:
  Pod UID: B-2026, revision r43
  Effective DB pool max active: 4
  DB pool active ~= 4, pending acquisitions elevated
  GET /v1/orders p99 handler duration > 1600 ms
Backend A:
  Pod UID: A-2026, revision r42
  Effective DB pool max active: 32
  Pending acquisitions near zero for same request class
Change audit:
  r43 applied to B at 03:19Z
  Config diff: DB pool max active 32 -> 4
~~~

**Câu hỏi:** Bây giờ có thể nói gì? Có evidence hợp lý cho H6: pool size thay đổi, pool saturation và wait có trace. Thời gian rollout là trigger có config diff; vẫn cần canary/controlled validation và loại traffic mix khác biệt trước khi gọi root cause confirmed.

### Thẻ E-14 — Canaries đã được phê duyệt trong môi trường giả lập

~~~text
Approved lab change LAB-C07:
  Restore backend B DB pool maximum from 4 to 32
  Scope: staging/canary only, no simultaneous DNS/VPN/LB/TLS changes
  Workload: limited read-only GET /v1/orders
  Before: B pool wait p95 ~940 ms, response deadlines exceeded
  After:  B pool wait p95 ~18 ms, no canary deadline violations

Abort gates:
  DB overload, new 5xx/latency regressions, DB connection pressure
Rollback:
  Approved, safe previous configuration; capacity review required
~~~

**Câu hỏi:** H6 có thể nâng mức kết luận chưa? Trong **canary scope**, có bằng chứng mạnh nếu cùng workload/DB/deployment state và change chỉ một biến. Đừng dùng một canary PASS để nói production recovered; cần production acceptance gates.

### Thẻ E-15 — Production recovery window giả định

~~~text
Approved rollout of corrected DB pool config to B: 03:35Z
Validation window: [03:37,03:57) UTC, unsampled gateway counters

Target A: 3 failed / 510 attempts = 0.59%
Target B: 4 failed / 520 attempts = 0.77%
Client final errors: 7 / 1650 logical requests = 0.42%

Before:
  Target B 96 / 480 attempts = 20%
  Client final errors 18 / 1600 requests = 1.125%

B pending DB pool acquisitions returned near preincident baseline.
No significant new regression seen in monitored nonaffected cohorts.
~~~

**Câu hỏi:** Đã phục hồi tuyệt đối 100% chưa? Không. Có thể nói error rate gần baseline **trong nhóm/cửa sổ đã đo**, khi mẫu số, sampling, request mix, LB target selection và rollback gates được xác nhận. Hãy đọc 504/retry/p99 và cohort khác thay vì chỉ báo 0.77%.

### Thẻ E-16 — Dữ liệu chưa đủ

~~~text
Still unknown/not verified:
  Existing SSH/gRPC sessions across the earlier VPN failover
  Why release r43 mistakenly reduced max DB connections from 32 to 4
  Long-lived streaming session recovery after correction
  Full client-side telemetry sampling coverage for all tenants
~~~

**Câu hỏi:** Có nên đánh dấu các giả thuyết này `REJECTED`? Không; ghi `NOT_TESTED/INCONCLUSIVE`, owner và evidence needed. Một ca có thể recovered cho HTTP requests mà vẫn có follow-up về connection continuity và quy trình release.

### 8.1. Lịch phát thẻ để thực hành khách quan

Sau từng thẻ, IC hỏi đội:

1. Điều gì **quan sát trực tiếp**? Đơn vị/mẫu số và observer đã rõ chưa?
2. H nào tăng/giảm độ tin cậy? Có H nào bị bác bỏ **trong scope cụ thể**?
3. Phép kiểm read-only phân biệt được hai H còn lại là gì?
4. Nếu chưa đủ bằng chứng, escalations và quyền truy cập cần bổ sung?
5. Đã thay đổi impact/severity hoặc cần stakeholder update chưa?
6. Có dữ liệu nào có thể đảo ngược kết luận vừa đưa ra?

Không chọn lại time buckets chỉ để số liệu khớp một H đã ưa thích. Giữ lịch sử thay đổi H-board cùng evidence IDs để người trực ca sau biết vì sao hướng điều tra đổi.

## 9. Cập nhật bảng giả thuyết sau khi đọc các thẻ

### 9.1. Kết quả được phép kết luận trong ca giả lập

| H | Evidence liên quan | Kết luận hợp lý |
| --- | --- | --- |
| H1 — R-42 không resolve DNS | E-11 có remote socket IP và HTTP tới gateway | `REJECTED_IN_SCOPE` với R-42, không phủ nhận DNS ở user khác |
| H2 — U1 timeout do IPv6 leg | E-11 cho U1 IPv4 cả client-facing và upstream | `REJECTED_IN_SCOPE` với U1, chưa kiểm toàn IPv6 |
| H3 — VPN chặn request U1 trước B | E-10/E-12 app B đã nhận U1 | `REJECTED_IN_SCOPE` cho cơ chế loss-before-B của U1 |
| H4 — Lỗi gắn với LB target B | E-09: 96/480 B vs 4/500 A | `OBSERVED` về tương quan; target selection chưa phải root cause |
| H5 — TLS CA/SNI fail gây U1 504 | E-11 TLS client leg PASS, gateway→B HTTP plain | `REJECTED_IN_SCOPE` cho U1; không phủ nhận TLS issue khác |
| H6 — B r43 bị nghẽn DB pool | E-10/E-13 wait và effective config; E-14 controlled canary; E-15 recovery | `CONFIRMED_IN_SCOPE` nếu baseline/verification gates được thỏa |
| H7 — Gateway deadline 1000ms làm xuất hiện 504 | E-09/E-10 xác nhận gateway timeout trước app hoàn tất | `OBSERVED contributing condition`, chưa chứng minh gateway timeout setting “sai” |

Các H không hoàn toàn loại trừ nhau. H4 cho biết **request đi vào target nào**, H6 giải thích **tại sao B chậm**, H7 giải thích **vì sao B chậm trở thành client-visible HTTP 504**. VPN failover vẫn có thể làm ngắt existing sessions nhưng không giải thích cơ chế này ở U1.

### 9.2. Claim chuẩn về root cause và mức độ chắc chắn

Mẫu kết luận:

> “Đối với route `GET /v1/orders` tới backend B revision r43 trong 03:20–03:30Z, gateway ghi 96/480 failed upstream attempts (20%). Gateway đã chuyển request đến B; app B trace có thời gian chờ DB pool ~1320 ms, vượt per-try timeout 1000 ms. Audit và runtime cho thấy r43 giảm DB pool max 32→4. Sau canary giới hạn và correction được duyệt, pool wait giảm, production B còn 4/520 failures trong 03:37–03:57Z. Điều này xác nhận cơ chế saturation/timeout **trong cohort đã đo**; VPN failover chỉ có tương quan thời gian, các SSH/gRPC sessions cũ chưa được xác minh.”

**Không viết:** “Do VPN nên DNS chập chờn, restart backend là hết.” Câu ấy thiếu kiểm tra đường đi, ngược với observed trace và không giải thích response deadline.

### 9.3. Khi thiếu E-10 hoặc E-13 thì sao?

Nếu app owner chưa cung cấp traces/pool metrics, nhóm vẫn có thể đạt một phần bài học nếu:

- Chỉ ghi `SUPPORTED H4` từ gateway target counts.
- Giữ H6 `NOT_TESTED/INCONCLUSIVE` vì thiếu data ở app.
- Đề xuất đọc request IDs, exact Pod UID/revision và DB pool metrics.
- Escalate tới application owner theo quyền.
- Nếu impact lớn, cân nhắc mitigation hẹp, có capacity/rollback gates, không khẳng định root cause.
- Không bịa một trace để lấp chỗ trống hoặc tăng gateway timeout đại trà.

Một kỹ sư có kỷ luật biết **dừng suy luận khi chưa đủ bằng chứng**, chứ không phải “đoán nhanh cho xong”.

## 10. Dòng thời gian phiên, quyết định và phân công

### 10.1. Timeline chính: sự kiện không đồng nghĩa nguyên nhân

| UTC | Hoạt động và thông tin | Evidence/actor | Kết quả |
| --- | --- | --- | --- |
| 03:18 | VPN gateway failover | Network audit, chưa phân tích packet | Sự kiện tương quan |
| 03:19 | r43 được áp dụng tới B | Deploy audit E-13 | Sự kiện tương quan + diff |
| 03:20 | First known HTTP 504 tăng ở branch cohort | Client/gateway events | T0 observed, chưa biết true start |
| 03:24 | Monitoring alert/incident opened | IC + alert | `DETECTED` |
| 03:25 | Define route/window/unit; H1–H7 | IC/scribe | `INVESTIGATING` |
| 03:26 | Gateway B 96/480 vs A 4/500 | E-09 | Tập lỗi gắn target B |
| 03:27 | R-42 gateway và app B trace đồng nhất | E-10/E-11 | H1/H2/H3/H5 hẹp lại; H6 tăng |
| 03:28 | VPN/NAT egress, other source cohorts | E-12 | Failover không giải thích U1 |
| 03:29 | B DB pool max 4, wait cao; audit r43 | E-13 | H6 được ủng hộ mạnh |
| 03:30 | Incident decision: scoped canary plan | IC/owner | Approval gate, no blind restart |
| 03:33 | Canary restore pool max 32 (lab) | E-14 | Pool wait và deadlines cải thiện |
| 03:35 | Approved production correction | Change owner | `REMEDIATING` |
| 03:37–03:57 | Recovery observation window | E-15 | B errors gần baseline |
| 03:58 | Stakeholder update, open issues | IC + E-16 | `RECOVERED_IN_SCOPE/MONITORING` |

Đây là **timeline ví dụ**. Trong thực tế, cần ghi E-ID chính xác, raw event time, ingest delay, NTP skew, người thao tác, change ID/approval và whether config actually became effective. Không suy network RTT từ chênh timestamps trên hai host nếu clock uncertainty chưa đo.

### 10.2. Nhịp điều phối trong buổi trực

Một người điều phối có thể dùng “5 câu cố định” sau mỗi vòng:

1. **Điều đã biết:** Một claim mới, E-ID và observer nào?
2. **Điều chưa biết:** H nào còn mở, dữ liệu nào thiếu?
3. **Đo tiếp cái gì:** Một phép đo có khả năng phân biệt mạnh nhất?
4. **Quyết định:** Có cần mitigation/change? Ai phê duyệt và điều kiện dừng?
5. **Truyền thông:** Ai cần được cập nhật, mốc update tiếp theo theo quy trình?

Một câu cập nhật ngắn gửi bridge:

> “03:29 UTC: Gateway 504 chủ yếu từ upstream B, 96/480 attempts, trong khi A 4/500 (E-09). Trace B cho cùng request U1 thấy DB connection acquisition wait ~1320ms, lớn hơn gateway per-try deadline 1000ms (E-10). Revision r43 thay DB pool max 32→4 (E-13). H6 được ưu tiên; VPN failover chưa chứng minh là cơ chế của U1. Đề xuất canary read-only theo change owner, có abort gates.”

Đây là **observations + hypothesis + next safe action**, không phải yêu cầu team khác restart B ngay.

### 10.3. Decision log: ghi cả quyết định không thay đổi

~~~yaml
decision_id: D-004
time_utc: "2026-12-08T03:30:00Z"
incident_id: LAB-NET-20261208-013
question: "Có sửa DNS, route hoặc drain B ngay không?"
observed_evidence: ["E-09", "E-10", "E-11", "E-13"]
decision: "Không sửa DNS/VPN; xin duyệt canary cấu hình DB pool B"
rationale:
  - "R-42 đã qua DNS/TCP/TLS và được B app nhận"
  - "B app span DB pool wait vượt gateway timeout"
  - "Effective config r43 giảm pool max từ 32 xuống 4"
risks:
  - "Tăng pool có thể tăng áp lực DB; cần DBA capacity review"
  - "Có thể còn lỗi độc lập trong VPN existing sessions"
owner: "application + DBA + incident commander"
approval: "Required before production change"
rollback: "Define known-safe prior config and abort metrics"
status: "PROPOSED; NOT EXECUTED"
~~~

Ghi “quyết định không đổi DNS” có giá trị: người nhận ca sau hiểu phương án đó đã được xem xét và lý do không thực hiện, tránh lặp “thử đổi DNS”.

### 10.4. Tách ba loại dòng thời gian

- **Incident event timeline:** failover, deploy, alert, ticket, mitigation, stable recovery.
- **Single-request flow timeline:** R-42 tới gateway, selected B, app DB wait, gateway 504, app completion.
- **Change/audit timeline:** ai phê duyệt, canary start/end, config committed/effective, rollback gates và kết quả.

Không gộp các timestamps có semantics khác nhau thành một chuỗi nhân quả chắc chắn. Thu actual time offset/NTP state và time resolution nếu phân tích mức millisecond.

## 11. Kế hoạch khắc phục có gate và quyền rõ

### 11.1. Trước khi thay cấu hình, trả lời bảy câu hỏi

1. **Mechanism nào đã có evidence?** Trace DB pool wait/limit và target selection, hay vẫn chỉ correlation?
2. **Điều gì có thể thay theo scope nhỏ?** Ứng dụng B canary, không thay global DNS/VPN.
3. **Rủi ro của giải pháp?** Tăng DB connection pool có thể gây quá tải DB; cần DBA capacity review.
4. **Ai có thẩm quyền?** Application owner, DBA, change approver, IC.
5. **Success metric nào được xác định trước?** Gateway B failed attempts, DB pool wait, user final error rate, p99.
6. **Abort trigger nào?** DB max connections, queue spikes, new 5xx, read-only canary overload.
7. **Rollback về đâu?** Known-safe config/version với review, không khôi phục một giá trị đã chứng minh gây lỗi chỉ vì nhanh.

Một change trong mạng còn cần xét NAT/conntrack, stateful sessions, source IP/return route, firewall/PKI policies. Không bỏ verification bảo mật để đổi lấy HTTP 200.

### 11.2. Mitigation khác permanent remediation

| Loại hành động | Ví dụ có điều kiện | Tác dụng | Không chứng minh |
| --- | --- | --- | --- |
| Mitigation | Tạm drain B nếu A còn headroom, sau approval | Giảm request tới target lỗi | B đã khỏe |
| Mitigation | Hạ workload noncritical theo policy | Giảm load lên DB pool | Root cause đã xử lý |
| Remediation | Sửa hiệu lực pool sizing của r43 có DBA review | Loại connection pool bottleneck | Mọi future deploy không tái diễn |
| Prevention | CI check pool sizing/config drift, alert pending acquisitions | Giảm rủi ro lặp | Mọi network paths đều tốt |
| Dangerous workaround | Tăng gateway timeout vô hạn | Che triệu chứng một phần, giữ slow requests lâu | Backend đã hết queue |
| Dangerous workaround | Restart mọi Pods hoặc đổi LB weights đồng thời | Có thể che, tạo outage/session loss | Giải thích được cơ chế |

Nếu buộc mitigation gấp, ghi rõ **why, capacity/impact, owner, change ID và thời gian tồn tại**. `0 failed / 0 attempts` tới B sau drain là **N/A**, không phải B recovery.

### 11.3. Ví dụ acceptance criteria trước khi canary

Các ngưỡng sau **chỉ là giả định lab**, không phải SLO chuẩn của tổ chức:

~~~yaml
change_id: LAB-C07
affected_route: "GET /v1/orders"
test_context: "Approved read-only canary, same gateway/backend B"
canary:
  use_same_request_class: true
  force_no_other_simultaneous_changes: true
  protect_DB_capacity: true
success_gates:
  - "Corrected pool config effective on B"
  - "DB pool pending/wait returns toward baseline"
  - "B response deadlines fall below approved threshold"
  - "No new DB connection exhaustion or error spikes"
production_validation:
  window: "20m, or SLO-specific longer window"
  minimum_B_upstream_attempts: 500
  B_failure_rate_below_pct: 2
  client_final_error_rate_below_pct: 1
  compare_baseline_and_p99: true
  compare_A_and_other_regions: true
  count_retries_and_attempts_separately: true
abort_gates:
  - "DB max connections pressure exceeds DBA threshold"
  - "New sustained 5xx/latency regression"
  - "Monitoring or rollback control lost"
  - "Backend B no longer receives representative traffic"
rollback:
  action: "Approved safe previous revision; do not restore known-bad config blindly"
  owner: "application+DBA+change manager"
~~~

Ngưỡng 2%, 1% và 500 attempts chỉ dùng cho tình huống giả lập. Hệ thật phải chọn SLO, error budget, traffic mix, sample size và observation window theo policy, không tự copy các con số này vào production.

### 11.4. Một lần canary PASS không phải chứng minh phục hồi

Canary `10/10 PASS` có thể tốt cho sanity check nhưng không cho biết tỷ lệ lỗi thật thấp nếu failures gián đoạn theo thời gian/backend. Cần:

- **Same affected cohort:** source/route/method/backend B/revision/IP family.
- **Same event unit:** upstream attempts so với upstream attempts, logical requests với logical requests.
- **Số mẫu và time window:** đủ đo theo agreed gates, không chỉ 1–2 requests.
- **Observed destination:** B nhận traffic thực sau fix, không bị LB eject.
- **No regression:** A/other regions/IPv4/IPv6 và business methods khác.
- **Latency/retry/queue:** p95/p99, DB pool pending, retries, rate-limit/circuit state.
- **Security and session health:** TLS/SNI/auth/proxy unchanged, new vs existing long-lived connections khi phù hợp.

Nếu traffic giảm đột ngột, cache HIT thay đổi, retries che lỗi hoặc log sampling lệch, ghi uncertainty và mở rộng quan sát.

### 11.5. Before/after với cùng mẫu số

| Chỉ số | Incident window | Recovery window | Nhận xét |
| --- | --- | --- | --- |
| B upstream failed/total | 96/480 = 20% | 4/520 ≈ 0,77% | Giảm rõ, còn nonzero |
| A upstream failed/total | 4/500 = 0,8% | 3/510 ≈ 0,59% | Đối chứng ổn định gần baseline |
| Client final errors/requests | 18/1600 = 1,125% | 7/1650 ≈ 0,424% | User-facing cải thiện |
| DB pool max B | 4 | 32 | Effective config cần kiểm |
| DB pool acquisition wait | Elevated/p95 ~940ms (lab) | Near baseline/p95 ~18ms (lab) | Định nghĩa measurement phải nhất quán |
| p99 latency | Abnormal (chưa có con số thật) | Near baseline (chưa đo chi tiết) | Không điền con số bịa |
| Other cohorts | Not fully verified | No regression observed in monitored scope | Không bảo đảm toàn bộ platform |

Không nói “lỗi đã biến mất” vì còn `4/520` attempts fail. Có thể nói **failure rate trở về mức gần baseline trong scope**, pending pool giảm và user outcome cải thiện; phần chưa đo ghi open.

### 11.6. New connections, existing sessions, rollback và failback

Nếu incident liên quan VPN/LB/NAT/routing, acceptance phải tách:

- **New-flow:** TCP/TLS/HTTP request mở sau change thành công.
- **Old-flow:** Existing TCP/gRPC/WebSocket/SSH session trước failover giữ state hay reset.
- **Application:** Client retry/reconnect, idempotency, duplicate side effects, message loss.
- **Security:** Egress NAT identity, firewall inspection, SNI/mTLS và return route vẫn đúng.

Với lab DB pool, connection continuity vẫn cần xét khi restart/rolling app B; không tự giả định một canary restart là không ảnh hưởng inflight operations. Có thể báo `HTTP recovery PASS; long-lived sessions NOT VERIFIED` như một kết quả trung thực.

### 11.7. Trạng thái phiên sau sửa

Nếu E-15 được xác minh:

~~~text
Incident state: RECOVERED_IN_SCOPE -> MONITORING
Direct mechanism: B r43 DB pool max 4 caused acquisition contention
Evidence: E-09, E-10, E-13, controlled E-14, validation E-15
Affected path: GET /v1/orders via gateway to backend B
User-facing response: improved toward baseline
Not verified: independent VPN old sessions, other tenants, release process
Next owners: application, DBA, network, release engineering
Closure: only after declared monitoring and handoff criteria are met
~~~

Đừng đánh dấu mọi H khác thành `REJECTED` khi chưa có dữ liệu cho chúng. Giữ H3 về existing VPN sessions ở một follow-up có owner, tránh tái phát khó hiểu.

## 12. Sáu ca biến thể để luyện phân biệt nguyên nhân

Ca chính không bao phủ mọi sự cố mạng. Các tình huống sau cho đội thực hành luyện lại cùng quy trình: **triệu chứng → hypotheses → phép đo phân biệt → evidence → mitigation/fix gates → validation**. Chỉ cần một case được phân công trong một lượt; không chạy tất cả lệnh lên cùng hệ thống production.

### 12.1. Case A — DNS SERVFAIL chỉ ở một resolver

**Đề:** Hai chi nhánh gọi `api.example.test`; chi nhánh X nhận DNS SERVFAIL gián đoạn từ resolver R1, chi nhánh Y dùng R2 luôn resolve được. Lúc lỗi X không có TCP SYN ra ngoài.

**H1:** DNS resolver/upstream R1 lỗi. **H2:** firewall chặn TCP 443. **H3:** HTTP backend trả 503.

**Phép đo phân biệt:** Resolver logs R1, query ID/timestamp/rcode, client NSS/cache, cùng tên và record type A/AAAA, actual socket attempts; kiểm R2 trong thời điểm gần đó và phương thức DNS tương đương. `dig` sau outage PASS không bác bỏ R1 timeout trong window trước.

**Bác bỏ trong scope:** Nếu client request không có IP vì `SERVFAIL`, H2/H3 chưa giải thích request ấy do nó chưa tới TCP/HTTP. Không khẳng định tất cả DNS của chi nhánh X lỗi nếu có clients dùng cache.

**Gate phục hồi:** R1 A/AAAA/rcode về baseline trên source/cohort lỗi, đủ mẫu theo cửa sổ, client app thực resolve và HTTP gọi được; không sửa TTL hay chuyển DNS resolver toàn công ty không có approval/rollback.

### 12.2. Case B — IPv6 response lớn stall qua VPN

**Đề:** IPv6 HTTPS small GET PASS; tải response lớn treo sau khi thêm encapsulation overhead. IPv4 cùng endpoint/payload PASS.

**H1:** IPv6 Path MTU Discovery/ICMPv6 Packet Too Big bị lọc. **H2:** TLS certificate không tin. **H3:** App body-size limit.

**Phép đo:** PCAP ở sender/receiver/VPN inner/outer, IPv6 remote IP, TCP MSS, retransmits theo packet size, ICMPv6 Type 2/PTB, HTTP response origin, app server logs và overlay MTU. Không dùng một `ping -6` để nói HTTPS lớn ổn.

**Bác bỏ trong scope:** Nếu TLS handshake, SAN check và small GET cùng FQDN PASS, H2 không giải thích riêng large payload stall trong những flows ấy. Tuy nhiên nếu large TLS handshake certificate flight khác thì phải đọc phase chính xác.

**Gate phục hồi:** Dùng same IPv6 source/path/payload-size buckets, tỷ lệ large response success và latency, so IPv4 và các tunnels khác; sửa ICMPv6/PMTU policy theo owner, không tắt IPv6/giảm MTU toàn fleet để thử.

### 12.3. Case C — Một origin IP trả chứng thư sai SNI

**Đề:** `api.example.test` có hai A records `203.0.113.20` và `.21`; Java báo `PKIX path building failed` khi kết nối .21, còn .20 PASS.

**H1:** Origin .21 thiếu intermediate/chain sai. **H2:** Client gửi sai SNI. **H3:** Java truststore thiếu CA. **H4:** HTTP app backend lỗi.

**Phép đo:** Actual socket IP, JSSE/edge TLS logs, `curl --resolve` giữ FQDN/SNI/certificate verification, `openssl s_client -servername ... -verify_hostname ... -verify_return_error` và certificate fingerprints, Java actual TrustManager. So cùng CA/SNI/IP/time.

**Bác bỏ trong scope:** Nếu lỗi xảy ra ở TLS verify trước HTTP, H4 “HTTP handler trả 502” không giải thích flow. Nhưng curl PASS với CA store khác **không tự bác bỏ** Java truststore mismatch.

**Gate phục hồi:** Server-sent chain đúng trên **mọi IP/SNI impacted**, TLS verification PASS theo Java/edge policy và HTTP app request hoạt động; không import leaf chưa tin hoặc bật trust-all.

### 12.4. Case D — Return path bị lệch sau VPN failover

**Đề:** Client gửi SYN tới server qua tunnel B; capture ở server thấy SYN và SYN-ACK phát ra, client không nhận SYN-ACK. Một flow mới từ nguồn khác PASS; old SSH sessions reset.

**H1:** Route chiều về/NAT mapping mất state hoặc asymmetric return. **H2:** Server listener đóng. **H3:** DNS trỏ sai IP.

**Phép đo:** Pre/post-NAT 5-tuples, TCP captures cả hai đầu, gateway state replication, source address/VRF, forward/return FIB và ESP counters. Một `ip route get` tại client không chứng minh server return route.

**Bác bỏ trong scope:** Server đã nhận SYN và phát SYN-ACK, nên H2 “listener hoàn toàn không nhận SYN” bị bác bỏ với flow ấy. H1 cần xác minh điểm mất SYN-ACK và mapping/firewall verdict; không quy firewall drop khi tap sai.

**Gate phục hồi:** New TCP/TLS, **existing session continuity**, NAT/conntrack state, return route cho source prefixes, failback được duyệt. New HTTPS curl PASS không thay thế SSH/gRPC continuity.

### 12.5. Case E — Connection reuse đến backend đã bị LB eject

**Đề:** LB ejected app-B và các kết nối mới đến A trả 200. Một gRPC client vẫn giữ HTTP/2 C1 tới B, liên tục gặp stream resets.

**H1:** Stale connection reuse/connection draining. **H2:** DNS sai. **H3:** Mọi backend down.

**Phép đo:** Client/gateway `5-tuple` và connection age, HTTP/2 GOAWAY/RST_STREAM, LB ejection logs, per-target connection count và app request IDs. Reproduce trong canary với existing connection và new connection riêng.

**Bác bỏ trong scope:** New C2 tới A PASS loại H3 “mọi target down” nhưng không chứng minh B healthy, không bác bỏ H1. DNS query mới cũng không đổi existing TCP destination.

**Gate phục hồi:** Existing clients reconnect theo thiết kế không mất message/duplicate effects, per-stream error rate/latency về baseline và target draining phù hợp. Không restart tất cả clients/sidecars mà không có impact plan.

### 12.6. Case F — Gateway local 503 do circuit breaker overflow

**Đề:** Gateway trả HTTP 503 với response flag kiểu `UO`, backend app logs không có request, while queue/pending attempts tăng; có thể do backend chậm hoặc quá nhiều retries.

**H1:** Proxy local overflow trước target selection. **H2:** Backend handler tự trả HTTP 503. **H3:** Partner DNS NXDOMAIN.

**Phép đo:** Gateway response flags/details, cluster circuit breaker counters, selected target, pending/active connections, backend app logs và retry attempts. Ghi chính xác proxy version vì meaning của flags phụ thuộc implementation.

**Bác bỏ trong scope:** Nếu proxy log có local 503 trước upstream HTTP request, H2 không giải thích request đó; absence of app log chỉ bổ trợ khi logging đầy đủ. H1 không tự xác nhận vì overflow có thể là **hậu quả** của backend latency/connection exhaustion.

**Gate phục hồi:** Per-gateway overflow counters, backend pending/active pools, user-facing 503/retries/p99 và saturation về baseline; không tăng giới hạn không kiểm capacity hoặc retry storm.

### 12.7. Nguyên tắc chọn case biến thể

Không giao tất cả đội cùng “fix” vì học viên dễ học bằng mẹo (nhìn symptom rồi gán cause). Cho mỗi nhóm một tập evidence ban đầu **thiếu**, yêu cầu học viên yêu cầu dữ liệu tiếp và dự đoán một số kết quả **trước khi mở thẻ**. Giám khảo có thể đưa một thẻ phản chứng để xem học viên có đổi H-board hay bảo vệ phỏng đoán ban đầu.

## 13. Phiếu điều phối, phiếu bằng chứng và handoff có thể tái sử dụng

### 13.1. Mẫu phiếu phiên ở dạng YAML

Đây là mẫu học tập. Khi dùng thật, điền từ evidence thực hoặc ghi `UNKNOWN`, không copy số lab như dữ liệu incident.

~~~yaml
incident_id: LAB-NET-20261208-013
module: NETWORK_TROUBLESHOOTING
lesson: "Tổ chức một phiên xử lý sự cố từ giả thuyết đến bằng chứng và xác minh phục hồi"
status: INVESTIGATING
severity: "theo quy định và user impact thực, chưa tự gán"
session:
  started_at_utc: "2026-12-08T03:25:00Z"
  incident_commander: "được phân công"
  diagnostics_owner: "được phân công"
  evidence_recorder: "được phân công"
  change_owner: "chưa cần nếu read-only"
  approver: "theo change policy"
  communications_owner: "được phân công"
impact:
  symptom: "HTTP 504 gián đoạn /v1/orders"
  first_known_bad_utc: "2026-12-08T03:20:00Z"
  last_known_good_utc: "UNKNOWN"
  event_unit: "logical request / upstream attempt, tách riêng"
  affected_cohort: "branch-east suspected, chưa xác minh"
  request_method: GET
  route: "/v1/orders"
  client_fqdn: api.example.test
  destination_ip: "UNKNOWN actual socket remote IP"
  source_egress_ip: "UNKNOWN post-SNAT"
  client_ip_family: "UNKNOWN"
  upstream_target: "UNKNOWN"
  baseline_window: "UNKNOWN"
  failed_count: "UNKNOWN"
  total_count: "UNKNOWN"
  latency_p99: "UNKNOWN"
  log_sampling: "UNKNOWN"
topology:
  client_to_gateway: "TLS/TCP; IP family cần xác minh"
  vpn_nat: "possible, post-SNAT mapping cần xác minh"
  gateway_to_backend: "HTTP/TCP; target theo gateway log"
  backend_to_db: "DB pool/connection, cần trace"
  reverse_route: "NOT VERIFIED"
hypotheses:
  - id: H1
    description: "DNS fails before TCP for affected requests"
    predicted_observation: "No valid remote socket IP/handshake"
    test: "Client resolver/cache and actual socket logs"
    status: NOT_TESTED
    evidence_ids: []
  - id: H3
    description: "VPN/NAT return path drops affected flow"
    predicted_observation: "Asymmetric packet evidence on matching 5-tuple"
    test: "Capture and flow/NAT logs both directions"
    status: NOT_TESTED
    evidence_ids: []
  - id: H6
    description: "Backend B DB pool acquisition exceeds gateway deadline"
    predicted_observation: "Request received at B, long pool wait, timeout"
    test: "Gateway correlation, app trace, DB pool metrics"
    status: NOT_TESTED
    evidence_ids: []
evidence_register:
  - id: E-01
    source: "client SDK logs"
    window_utc: "UNKNOWN"
    observer: "UNKNOWN"
    filter: "request ID and route"
    raw_link: "RBAC-restricted, no invented URL"
    sampling: "UNKNOWN"
    observation: "UNKNOWN"
    limitations: "UNKNOWN"
decision_log:
  - id: D-001
    at_utc: "UNKNOWN"
    decision: "Read-only evidence collection first"
    rationale: "Root cause not confirmed"
    owner: "IC"
    approval: "No config change proposed"
change_control:
  proposed_change: "NONE until hypothesis supported"
  scope: "UNKNOWN"
  approver: "UNKNOWN"
  abort_gates: []
  rollback: "Define before execution"
verification:
  affected_attempts_before: "UNKNOWN"
  affected_attempts_after: "UNKNOWN"
  user_final_requests_before: "UNKNOWN"
  user_final_requests_after: "UNKNOWN"
  stable_window: "UNKNOWN"
  regressions_checked: []
  existing_sessions: "NOT VERIFIED"
  security_policies_unchanged: "NOT VERIFIED"
handoff:
  proven: []
  supported_hypotheses: []
  rejected_in_scope: []
  not_tested: []
  evidence_needed: []
  owners: []
  action_items: []
security:
  access_to_raw_pcap: restricted
  tokens_or_private_keys_in_ticket: false
  retention_policy: "follow organization rules"
~~~

### 13.2. Mẫu bảng cập nhật nhanh trên bridge

| UTC | Observer | E-ID | Số liệu / sự kiện | H-ID cập nhật | Người chịu trách nhiệm | Next safe test |
| --- | --- | --- | --- | --- | --- | --- |
| 03:24 | Monitoring | E-01 | 504 spike, unit chưa rõ | H1–H7 open | IC | Clarify unit/window |
| 03:26 | Gateway | E-09 | B 96/480 vs A 4/500 attempts | H4 SUPPORTED | SRE | Read B request trace |
| 03:27 | App B | E-10 | Pool wait ~1320ms, 1000ms deadline | H6 SUPPORTED | App/DBA | Read pool config |
| 03:29 | Release audit | E-13 | r43 pool max 4 vs 32 | H6 strong | Release | Approved canary |
| 03:35 | Change owner | E-14 | Canary passes guarded gates | H6 confirmed canary | App/DBA | Production validation |
| 03:57 | Gateway+client | E-15 | B 4/520; final 7/1650 | Recovered scope | IC | Monitor/open risks |

Bảng là **ví dụ đã điền của lab**. Trong incident thật, không dùng các số này nếu chưa đo trên hệ của mình. Timeline phải có raw/UTC timestamps, NTP offset và event/ingest time khi khác nhau.

### 13.3. Phiếu bàn giao khi ca trực đổi người

~~~text
INCIDENT / STATUS / SEVERITY:
Affected cohort and exact window:
Client-facing symptom + final failures/total:
Gateway upstream attempts failed/total:
Last known good and first known bad:
Topology / connection legs / NAT / IPv4-v6:
Main observations (E-IDs with links):
Top hypotheses and statuses:
Rejected in scope (test+scope):
Not tested / evidence gaps:
Changes made (audit ID, owner, before/after revision):
Current config effective state:
Canary and production acceptance gates:
Rollback/abort readiness:
Next evidence to collect + owner:
Next stakeholder update according to incident cadence:
Security/redaction/retention:
~~~

Handoff không phải lời hứa làm việc trong tương lai; nó là **bản ghi người trực mới cần có**. Nếu chưa có quyền/owner, ghi blocker cụ thể thay vì đề nghị người khác tự thử bypass security.

### 13.4. Không bỏ qua những khoảng trống telemetry

Một phiên có thể không thu được PCAP vì gateway thuộc nhà cung cấp hoặc privacy policy không cho phép. Khi đó:

- Dùng cloud/provider flow logs, proxy flags, counters, app traces có quyền.
- Ghi confidence thấp hơn cho cơ chế cần packet-level proof.
- Yêu cầu owner có quyền cung cấp bằng chứng hoặc phê duyệt test canary.
- Không tự tạo giả log, không đánh dấu `REJECTED` dựa trên missing data.
- Không đưa raw source IP/user tokens/authorization headers ra ticket chung.

Kết quả đúng có thể là `BLOCKED: INSUFFICIENT_EVIDENCE` và một handoff tốt, thay vì một config change không được kiểm chứng.

## 14. Bài tập theo vai trò và đáp án định hướng

Bài tập dùng dữ liệu **giả định** của ca LAB-NET-20261208-013 và các case biến thể. Người học nên ghi câu trả lời **trước khi đọc đáp án**. Đáp án nhấn mạnh scope, loại bằng chứng và điều gì chưa được chứng minh; có thể có hơn một cách đo tốt nếu phù hợp quyền và độ tác động.

### Bài A — Chọn đúng đơn vị đo

**Đề:** Một logical request thất bại lần đầu tại B, được retry tới A rồi trả HTTP 200. Có bao nhiêu logical request, upstream attempt và user-facing error?

**Đáp án:** 1 logical request, 2 upstream attempts, 1 failed attempt, 0 failed user request. Chỉ số retry attempts không được thay cho user error rate; thời gian user bị tăng vẫn có thể là impact.

### Bài B — Tính tỷ lệ per-backend

**Đề:** B 96/480 failed attempts, A 4/500 trong cùng UTC window. B có bao nhiêu phần trăm lỗi và A bao nhiêu?

**Đáp án:** B `20%`, A `0,8%`. Đây là per-upstream-attempt error rate, **chưa** chứng minh backend application tự tạo 504 hoặc root cause thuộc AZ-b.

### Bài C — Chọn một phép đo có giá trị hơn ping

**Đề:** Gateway 504 tập trung B. Người trực đề xuất `ping 203.0.113.20` liên tục để “chứng minh VPN khỏe”. Bạn chọn gì?

**Đáp án:** Đọc gateway request ID, selected upstream target, response flag/timing, app trace của same attempt và flow logs nếu nghi transport. ICMP ping tới VIP không exercise upstream request/DB pool, có thể bị filter và chỉ kiểm một path khác.

### Bài D — Giả thuyết phải dự đoán

**Đề:** Viết H “lỗi do DNS” dưới dạng kiểm tra được.

**Đáp án:** “Các failed logical requests thuộc client X trong window W không nhận A/AAAA hợp lệ; nếu đúng, client sẽ log resolver timeout/SERVFAIL/NXDOMAIN và không có actual TCP connection tới gateway cho request ID đó.” Test client DNS/socket logs theo cùng IDs, không chỉ `dig` sau incident.

### Bài E — DNS có IP nhưng user vẫn lỗi

**Đề:** R-42 đã có IPv4 socket peer, TLS established và gateway HTTP 504. Bác bỏ DNS toàn cầu?

**Đáp án:** Chỉ loại H “R-42 không thể resolve IP nên 504” trong scope R-42. Không khẳng định mọi resolver/AAAA/client caches khỏe.

### Bài F — HTTP 504 có chứng minh backend B phát 504?

**Đề:** Gateway log 504 và target B được chọn. Có đủ kết luận app B trả HTTP 504?

**Đáp án:** Chưa. Cần `response_origin` và upstream HTTP response presence/flags, app request trace. Nếu gateway tự timeout ở 1000ms trước khi B trả, 504 là gateway-local.

### Bài G — Packet ACK có chứng minh app xong việc?

**Đề:** Capture C4 thấy B ACK bytes của HTTP request. Đủ nói app đã xử lý xong request?

**Đáp án:** Không. TCP ACK có thể do kernel gửi trước khi handler xử lý. Cần app logs/traces và response bytes/timing.

### Bài H — Giới hạn của phép thử mới

**Đề:** Một curl từ laptop SRE sau failover trả 200. Có loại VPN return path hypothesis cho SSH sessions cũ không?

**Đáp án:** Không. Source network/VPN route và **connection generation** khác, new connection PASS không chứng minh session continuity. So captures/NAT state và existing C1 vs new C2 từ đúng source.

### Bài I — Vì sao H6 đáng ưu tiên?

**Đề:** E-10 có B DB pool wait ~1320ms, gateway per-try deadline 1000ms; E-13 cho B pool max 4, A 32. Điều gì được hỗ trợ?

**Đáp án:** H6 backend B queueing/DB pool contention giải thích response bị gửi chậm và gateway timeout. Để xác nhận root cause phải có effective config, controlled change, đủ samples và loại confounders như DB outage toàn vùng.

### Bài J — Vai trò của VPN failover trong timeline

**Đề:** VPN failover xảy ra 03:18, first known HTTP 504 03:20. Có thể viết “VPN gây lỗi” không?

**Đáp án:** Chưa. Temporal correlation chưa là causality. E-10 cho cùng U1 đã tới B và chậm vì DB wait; VPN vẫn có thể gây lỗi khác trên SSH/flows cũ, cần evidence độc lập.

### Bài K — Thay hai biến trong một lần

**Đề:** Có nên vừa tăng B DB pool, vừa tăng gateway timeout 1→10s để “giải quyết nhanh”?

**Đáp án:** Không trong phép kiểm nhân quả nếu không được duyệt; thay hai biến phá khả năng quy cause và có thể gây DB overload/queue bão hòa. Thử một thay đổi có scope, owner, capacity check, canary, abort, rollback.

### Bài L — Capacity review trước đổi pool

**Đề:** Tăng DB pool B 4→32 luôn an toàn vì A đang dùng 32?

**Đáp án:** Không. Tổng DB connections/tenant limits, số replicas, peak load, DB max connections và backpressure phải do DBA/app owner đánh giá; tăng pool có thể chuyển nghẽn xuống DB.

### Bài M — Sau drain target B, metrics B là 0/0

**Đề:** Có thể ghi B recovered 0% errors?

**Đáp án:** Không. `0/0=N/A`, target không nhận traffic; đó là mitigation chuyển tải, không chứng minh B fixed. Validation phải xác minh B nhận đủ requests sau fix.

### Bài N — Tính user-facing improvement

**Đề:** Trước 18/1600 final failed logical requests, sau 7/1650. Hai tỷ lệ?

**Đáp án:** Trước `1,125%`, sau khoảng `0,424%`. Ghi cùng observer/event definition, window, baseline và limitations; giảm user errors không đồng nghĩa mọi upstream attempts đã thành công.

### Bài O — Điều kiện đóng incident

**Đề:** Hết 20 phút, B còn 4/520 failures và A 3/510. Có thể viết “zero failures” không?

**Đáp án:** Không. Có thể ghi `RECOVERED_IN_SCOPE` khi tỷ lệ dưới approved threshold, traffic đại diện, retries/p99/pool metrics và các nhóm đối chứng đạt; vẫn có 4 failed B attempts và follow-up.

### Bài P — HTTP2/gRPC connection reuse

**Đề:** Health GET mới PASS, gRPC long-lived stream cũ lỗi. Phép đo kế tiếp?

**Đáp án:** Ghi connection generation/5-tuples, HTTP2 GOAWAY/RST_STREAM, client retry/reconnect, LB draining, NAT state và gRPC status/deadline. Không dùng new GET thay existing stream validation.

### Bài Q — Trùng lặp logs và sampling

**Đề:** Edge và backend cùng ghi request ID R-42; trace sampling giữ mọi errors và 1% success. Có tính lỗi bằng errors/log lines không?

**Đáp án:** Không. Đây là double-reporting và sampling thiên lệch. Dùng counters đúng observer/event unit hoặc dedup có thể kiểm tra, ghi missing logs/counter resets.

### Bài R — Windows curl khác Java

**Đề:** `curl.exe` trên Windows PASS với Schannel, Java HTTPS PKIX FAIL. Điều gì còn thiếu?

**Đáp án:** Actual Java truststore/SSLContext và certificate chain/hostname/SNI, curl TLS backend/proxy/CA roots, same IP/time. OS trust có thể khác JDK trust; không tắt verification của Java.

### Bài S — IPv6 large payload timeout

**Đề:** IPv6 TCP/TLS small requests PASS, response lớn timeout. Có nên xóa AAAA toàn cầu?

**Đáp án:** Không. Kiểm PMTU/MSS/ICMPv6 Packet Too Big, size thresholds, app body limits, overlay/NAT64 và source; sửa đúng policy/path sau approval, không dùng broad DNS change để che triệu chứng.

### Bài T — Giả thuyết chưa thể test

**Đề:** Firewall provider không cung cấp return-side flow logs, H3 asymmetric route vẫn còn. Trạng thái gì?

**Đáp án:** `NOT_TESTED/INCONCLUSIVE`, ghi exact evidence needed, owner, scope/risk và next safe action. Không gán `REJECTED` vì không nhìn thấy packet.

### Bài U — Thu raw PCAP và secrets

**Đề:** Người học muốn share raw `tcpdump -s 0` và toàn bộ JWT/headers lên ticket nhóm để “minh bạch”. Hợp lý?

**Đáp án:** Không. Chọn capture filter/snaplen giới hạn, RBAC/retention, redact secrets, dùng evidence ID và metadata/hash khi được phép. Không đưa private keys, Authorization headers, TLS session secrets vào báo cáo công khai.

### Bài V — Viết kết luận có giới hạn

**Đề:** Viết lại “Đã sửa mạng, tất cả đã ổn” dựa E-09/E-15.

**Đáp án gợi ý:** “Tại gateway-east với route GET /v1/orders, upstream attempts tới B r43 thất bại 96/480 (20%) trong 03:20–03:30Z. Trace B ghi DB pool acquisition wait vượt 1000ms gateway deadline, effective config pool max 4 (E-10/E-13). Sau correction được duyệt, B còn 4/520 (0,77%), client final errors còn 7/1650 (0,42%) trong 03:37–03:57Z. Recovery được xác minh **trong cohort đã đo**; ảnh hưởng của VPN failover lên existing sessions và release-process root cause vẫn mở.”

## 15. Thang đánh giá buổi thực hành

Một phương án chấm **100 điểm** để nhóm tự đánh giá, không phải chuẩn đánh giá bắt buộc của doanh nghiệp:

| Hạng mục | Điểm | Đủ đạt khi |
| --- | ---: | --- |
| Incident brief, scope, impact và time | 10 | FQDN/source/dest, symptom, cohort, UTC window, severity logic |
| Hypotheses testable & falsifiers | 15 | H-ID có prediction, test, status giới hạn rõ |
| Evidence and layer-aware diagnosis | 20 | ≥2 observers, DNS/IP/TCP/TLS/HTTP phân lớp, đúng connection legs |
| Controlled tests and safety | 15 | Read-only first, một biến, đúng quyền, không bypass security |
| Gated change and recovery validation | 20 | Owner/approval/abort/rollback; group before/after đủ mẫu |
| Timeline, communication, handoff | 10 | E-ID, decision log, open risks, next owner |
| Statistics, privacy, uncertainty | 10 | Same unit/denominator, retries/sampling, RBAC, confidence |
| **Tổng** | **100** | Không cần đoán “đúng root cause” khi evidence thật sự thiếu |

### 15.1. Những lỗi nặng làm thất bại phiên dù dashboard có vẻ xanh

- Tự xóa AAAA/tắt TLS verification/mở firewall allow-all để có PASS.
- Khẳng định root cause dựa trên một `ping` hoặc DNS lookup sau sự cố.
- Restart toàn bộ Pods làm mất evidence và có thể mất phiên mà không có owner/approval.
- Gộp failed attempts với logical requests hoặc coi `0/0` là 0%.
- Không ghi change ID/time/before-after/rollback khi sửa.
- Chỉ test new connection, bỏ user-facing impact và existing sessions.
- Đưa access tokens, raw packet contents hoặc private keys vào channel không được phân quyền.

### 15.2. Kết quả xuất sắc còn chứng minh được điều gì?

Người học có thể bảo vệ kết luận trước câu hỏi phản chứng: “Nếu B đã nhận HTTP request thì vì sao H3 packet loss còn được giữ?”, “Nếu tăng pool làm DB nghẽn thêm thì abort thế nào?”, “Nếu sau fix LB ngừng chọn B thì 0 error có giá trị gì?”, “Tại sao HTTP 200 ở health không bác bỏ /v1/orders 504?”. Câu trả lời phải gắn E-ID và điều kiện đo, không né bằng “kinh nghiệm thường như vậy”.

## 16. Checklist kết thúc phiên

1. Có incident ID, người điều phối, owner chẩn đoán, scribe và người phê duyệt thay đổi?
2. Có triệu chứng cụ thể, URL/port/method, client cohort và business impact?
3. Có last-known-good, first-known-bad, UTC window/timezone, clock caveat?
4. Có phân biệt DNS/TCP/TLS/HTTP/gRPC error phase và response source?
5. Có source IP local/post-NAT, destination VIP, IP family ở từng leg?
6. Có biết proxy/CDN/LB/TLS termination và actual upstream target/backend UID?
7. Có tách user final logical requests và upstream attempts, retries và connection counts?
8. Mọi error rate có tử số/mẫu số, reporter, sampling, time window?
9. Có đánh dấu `N/A` khi group 0 total và không đánh giá healthy từ 0/0?
10. Có ít nhất ba giả thuyết dự đoán được và câu trả lời nào bác bỏ chúng?
11. Có lưu H-ID và trạng thái `NOT_TESTED/SUPPORTED/REJECTED_IN_SCOPE` theo scope?
12. Có ưu tiên logs/metrics hiện có trước khi tạo traffic hoặc thay config?
13. Các probes có đúng source/namespace/proxy, đúng IP family và quyền được cấp?
14. Khi ghim IP, có giữ hostname/SNI/TLS certificate verification?
15. Có xem DNS A/AAAA/TTL/cache **và actual remote socket IP**?
16. Có xem route lookup ở source đúng, NAT/return path nếu cần?
17. TCP captures có đúng tap, filter, 5-tuple, chiều và giới hạn/retention?
18. Có phân biệt ACK của TCP và app handler hoàn thành?
19. Có ghi client/edge/gateway/app event IDs và kết hợp nhiều observers?
20. Có kiểm tra backend revision, AZ, DB pool và dependency thay vì chỉ ping LB?
21. Có phân biệt deploy/failover temporal correlation với causal mechanism?
22. Có ghi cụ thể vì sao một H bị bác bỏ **trong flow và window nào**?
23. Nếu còn thiếu data, có `NOT_VERIFIED`/owner/evidence needed, không tự bịa?
24. Mọi decision/change có timestamp, owner, approver và config before/after?
25. Có success/abort/rollback gates trước khi chạy canary/change?
26. Mitigation khác remediation; drain target không được gọi “đã sửa target”?
27. Post-change traffic thực sự tới target từng lỗi, không phải LB eject?
28. Recovery window có đủ mẫu so baseline, cùng method/unit/traffic mix?
29. Có đo p95/p99, retry amplification, DB pending/CPU và user-facing outcomes?
30. Có kiểm nonaffected cohorts, IP family, regions, security policies không hồi quy?
31. Nếu failover/NAT/mesh liên quan, có tách new vs existing sessions và replay/idempotency?
32. Có giữ raw evidence theo RBAC, redact secrets, tuân retention?
33. Stakeholder update có status/impact/next check, không suy diễn chắc chắn root cause?
34. Handoff có E-IDs, H statuses, config effective state, pending risks/owners?
35. Đóng incident theo criteria đã thỏa, không ép `CLOSED` vì một phép thử PASS?

## Ghi nhớ

**Tổ chức một phiên xử lý sự cố là quản lý một chuỗi quyết định dựa trên chứng cứ.** Bắt đầu bằng symptom, cohort, thời gian và mẫu số; viết giả thuyết có thể bác bỏ; chọn một phép đo an toàn để phân biệt chúng; liên kết DNS, IP/route, TCP, TLS, HTTP/gRPC với backend và chiều return thực. Khi có cơ chế đủ tin cậy, xin đúng approval, canary và rollback trước khi sửa. Sau đó xác minh **chính nhóm đã lỗi** với cùng đơn vị đo, mẫu số, sample size, retry/latency, security và existing sessions nếu liên quan. Kết luận tốt phải nói được **đã chứng minh gì, đã loại gì trong phạm vi nào và còn thiếu điều gì**; phục hồi được kiểm chứng có giá trị hơn việc thay cấu hình theo phỏng đoán.
