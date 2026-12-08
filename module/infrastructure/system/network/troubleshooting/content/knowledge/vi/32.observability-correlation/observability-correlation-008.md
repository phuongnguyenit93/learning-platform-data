# Tổ chức hồ sơ bằng chứng để người khác tái kiểm tra được kết luận

Một nhóm vận hành nhận incident: **“Ứng dụng thanh toán trả HTTP 504 sau khi thay đổi đường mạng”**. Người thứ nhất gửi ảnh chụp một dòng log `upstream timed out`, người thứ hai đính kèm một file PCAP nhưng không nói bắt ở giao diện nào, người thứ ba nhận định “DNS chắc chắn sai” vì `nslookup` sau sự cố trả IP khác. Sau khi incident kết thúc, đội trực ca tiếp theo không thể trả lời các câu hỏi cơ bản: *request nào thực sự lỗi, tại thời điểm nào, app đã kết nối tới IP nào, ai ghi log, đồng hồ giữa máy có lệch không, và có bằng chứng loại trừ firewall hay DNS không?* Không có hồ sơ kiểm chứng, một kết luận đúng cũng khó tin cậy và không thể vận hành tiếp.

Bài thuộc chương **Liên kết dữ liệu quan sát**, module `NETWORK_TROUBLESHOOTING`. Mục tiêu của module là chẩn đoán mạng dựa trên triệu chứng, phạm vi ảnh hưởng, DNS/IP/routing/TCP/TLS/HTTP, packet capture và logs — **không thay cấu hình theo phỏng đoán**. Bài này tập trung vào **cách tổ chức hồ sơ bằng chứng có thể tái kiểm tra**: tách quan sát khỏi suy luận, xác định nguồn gốc và độ toàn vẹn, ghép mốc thời gian và correlation IDs, mô tả giới hạn phép đo, ghi các giả thuyết đã bác bỏ, quản lý dữ liệu nhạy cảm và bàn giao được cho người khác. Ví dụ tên miền, IP, ID, output và kết quả đo là **giả lập** trừ khi nêu khác.

> **Định nghĩa thực hành:** Một hồ sơ có thể tái kiểm tra (*re-checkable evidence dossier*) không nhất thiết cho phép tái tạo đúng **gói tin quá khứ** hay làm lỗi tái xuất hiện. Nó phải cho phép một người có đủ quyền truy cập **lần theo kết luận đến bằng chứng gốc**, kiểm công thức/bộ lọc/mốc thời gian, tự áp lại quy tắc phân tích và biết chính xác điều nào *đã được quan sát*, điều nào *chỉ là giả thuyết*, điều nào *chưa thể kiểm chứng*.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Thiết kế hồ sơ bằng chứng cho một incident mạng gồm **phạm vi, timeline, nguồn gốc, artifact register, giả thuyết, kết luận và khả năng tái kiểm tra**.
- Phân biệt **sự kiện quan sát trực tiếp**, **số đo suy ra**, **lập luận nguyên nhân**, **cách khắc phục đã kiểm chứng** và **phần chưa biết**.
- Thu và liên kết logs, metrics, distributed traces, DNS records, route snapshots, socket/PCAP/flow logs, firewall/proxy/server events và trạng thái cloud/Kubernetes.
- Định nghĩa **mốc UTC, độ lệch đồng hồ, độ bất định, time window** và phân biệt wall-clock time với elapsed/monotonic duration.
- Sử dụng các khóa đối chiếu phù hợp: **trace/span ID, request ID, DNS transaction, TCP five-tuple, NAT mapping, Pod UID, IP:port và deployment version**.
- Lưu trữ đúng **dữ liệu gốc**, bản đã lọc/biên tập, lệnh chạy/phiên bản công cụ, SHA-256 digest và chuỗi bàn giao — đồng thời hiểu hash **không tự chứng minh nguồn thu đáng tin**.
- Tạo **ma trận claim → evidence → counter-evidence → confidence → next test** thay cho bảng kết luận khẳng định suông.
- Viết **cách người khác có thể kiểm lại** từng nhận định mà không yêu cầu thay firewall, khởi động lại production hoặc cố ý tạo sự cố.
- Giảm dữ liệu thu thập, che secrets, hạn chế quyền, kiểm soát retention và phân quyền chia sẻ mà không phá giá trị chứng cứ.
- Hoàn thành một runbook chẩn đoán và mẫu bàn giao incident có thể đánh giá PASS/FAIL bằng tiêu chí minh bạch.

## 2. “Tái kiểm tra” có nghĩa gì trong chẩn đoán sự cố mạng?

Cần phân biệt ba mức độ thường bị gom chung:

| Mức | Người nhận có thể làm gì? | Điều kiện | Điều không được hứa |
| --- | --- | --- | --- |
| **Audit trail** | Xem ai thu chứng cứ, khi nào, bằng cách nào, thuộc phạm vi nào | Artifact ID, nguồn, metadata và quyền truy cập | Hash/ảnh chụp tự động chứng minh nội dung đúng |
| **Re-analysis** | Áp lại filter/query/công thức trên **cùng dữ liệu gốc** | Raw artifacts còn nguyên, filter, query, timezone, tool versions | Một query hôm nay vào dữ liệu đang thay đổi sẽ trả đúng snapshot hôm qua |
| **Reproduction** | Lặp phép đo trong điều kiện tương đương để xác minh hành vi | Điều kiện mạng/phiên bản/source và policy đủ giống, được phép thử | Sự cố thoáng qua phải tái xuất hiện; không nên cố gây lỗi production |

**Yêu cầu tối thiểu của bài:** mọi phát biểu quan trọng phải đạt **audit trail + re-analysis** trong giới hạn dữ liệu được giữ. **Reproduction** là mục tiêu thêm khi an toàn và khả thi, không phải điều kiện để gọi mọi incident analysis là có giá trị.

### 2.1. Kết luận không đủ chứng cứ

~~~text
KẾT LUẬN: "Firewall chặn TCP/443."
BẰNG CHỨNG: "Không telnet được."
~~~

Thiếu ít nhất: source IP/namespace, destination IP/port, thời điểm, DNS answer, cách thử TCP, timeout vs RST, route, firewall decision/counter hoặc capture, host/container context và các nguyên nhân cạnh tranh. Có thể là DNS trỏ sai IP hoặc server không listen.

### 2.2. Kết luận có thể tái kiểm tra

~~~text
CL-04 — Trong khoảng 09:14:21.0–09:14:27.0 UTC,
source Pod checkout-7b6d (Pod UID ...), IP 10.20.2.15,
đã gửi TCP SYN tới 10.42.7.12:443 trên cổng mạng quan sát,
nhưng không thấy SYN/ACK tại source trước connect timeout 3s.

EVIDENCE:
E-014 — Client PCAP, capture interface eth0, filter,
        clock +20ms ±10ms, 172 packets, original SHA-256.
E-015 — DNS response lúc 09:14:20.8 UTC: A=10.42.7.12.
E-016 — ip route get 10.42.7.12: route via eth0.
E-017 — Firewall flow log theo flow/source/dst cùng window,
        action=DENY tại đúng enforcement point (nếu có).

KẾT LUẬN CÓ GIỚI HẠN:
TCP connect từ nguồn này chưa hoàn tất; với E-017 được xác minh
match cùng flow và thời điểm, firewall DENY là nguyên nhân phù hợp.
Chưa chứng minh server/backend hỏng hay mọi nguồn đều bị ảnh hưởng.
~~~

Nếu E-017 **không có**, không được tự viết “firewall DENY” dựa vào absence of SYN/ACK; chỉ ghi “đường đi trước phản hồi chưa xác định; route/SG/NACL/server return path còn là giả thuyết”.

## 3. Sơ đồ vai trò: dữ liệu thô → nhận định có thể kiểm chứng

~~~mermaid
flowchart LR
  S["Nguồn quan sát<br/>logs / metrics / traces / PCAP<br/>DNS / route / cloud config"] --> C["Thu có metadata<br/>source, UTC, scope, query"]
  C --> R["Raw artifact bất biến<br/>quyền truy cập, digest"]
  R --> D["Derived view<br/>filter, normalize, aggregate"]
  D --> X["Correlation<br/>request ID, 5-tuple, timeline"]
  X --> H["Giả thuyết và phản chứng<br/>alternative explanations"]
  H --> K["Claim có mức chắc chắn<br/>dẫn link artifact IDs"]
  K --> V["Người khác tái phân tích<br/>query/filter + expected output"]
  V -. "Sai khác được giải thích hoặc kết luận điều chỉnh" .-> H
~~~

**Không gộp raw và derived thành một file duy nhất** rồi xóa bản gốc. Biên tập log để che dữ liệu nhạy cảm là cần thiết, nhưng bản chia sẻ đã redact phải được ghi là **derived copy**, có mô tả những fields bị che và cách người có quyền có thể đối chiếu bản gốc.

### 3.1. Bốn vai trò cần xác định

| Vai trò | Trách nhiệm | Ví dụ |
| --- | --- | --- |
| **Evidence collector** | Thu và ghi metadata, giữ raw ít nhất đến mức policy cho phép | On-call network engineer |
| **Evidence custodian** | Quản quyền truy cập, integrity/retention/bàn giao | SOC/SRE/incident platform owner |
| **Analyst** | Correlation, lập claim và ghi counter-evidence | SRE/DB/network analyst |
| **Independent reviewer** | Đọc evidence từ đầu, chạy lại filters, kiểm kết luận | Người trực ca khác, security reviewer |

Một người có thể kiêm nhiều vai trò trong incident nhỏ, nhưng **người review phải biết chính xác dữ liệu nào do người phân tích đã biến đổi**, không chỉ xem ảnh dashboard hoặc nhận tóm tắt.

## 4. Phạm vi sự cố là một phần của bằng chứng

Khi mở hồ sơ, cần viết **đối tượng bị ảnh hưởng** trước khi tranh luận nguyên nhân:

- **Nguồn:** ứng dụng/process, Pod UID, namespace, node/VM, OS, subnet/VPC/VNet, người dùng/site, IP family.
- **Đích:** FQDN, IP thực (A/AAAA/chosen IP), protocol/port, Service VIP, load balancer, backend resource và region/AZ.
- **Khoảng thời gian:** onset, detection, mitigation, recovery, UTC có độ bất định nếu cần.
- **Triệu chứng có thể đo:** timeout lớp DNS/TCP/TLS/HTTP, reset, 5xx, retrans, RTT/latency percentiles; **numerator/denominator và sample size**.
- **So sánh:** nguồn/backend khỏe mạnh cùng loại, giai đoạn trước/sau thay đổi, attempts retry; tránh “tất cả” khi chỉ có một mẫu.
- **Thay đổi gần đây:** deployment, policy, route, DNS, certificate, proxy, cloud service hoặc traffic pattern — *thay đổi gần thời điểm lỗi không tự chứng minh quan hệ nhân quả*.

Ví dụ mô tả phạm vi tốt:

~~~text
Từ 09:14 đến 09:20 UTC:
  31/420 HTTP requests từ namespace checkout ở zone-b
  tới payments.internal.example:8443 trả HTTP 504 (7,38%),
  còn zone-a: 1/399 (0,25%).

Nguồn metrics: gateway.requests_total; query + filters E-031.
Ghi rõ retries: metric đếm gateway attempts, không phải
unique business transactions (chưa có phép khử trùng).
~~~

Con số minh họa được tính từ **raw counters đã lọc trong cùng cửa sổ**; không suy “7,38% người dùng lỗi” từ một metric đếm attempts. Nếu counter resets hoặc series mới được scrape, `increase`/`rate` phải được dùng/diễn giải theo loại metric, scrape interval và missing series.

## 5. Tách “quan sát”, “diễn giải”, “kết luận” và “đề xuất”

| Loại câu | Ví dụ | Trạng thái đúng |
| --- | --- | --- |
| **Observation** | “Tại client capture thấy 4 SYN retransmissions, chưa thấy SYN/ACK trong window.” | Dữ kiện quan sát trong phạm vi filter/time |
| **Derived measurement** | “Client read timeout sau 2.98s giữa request send và exception.” | Có công thức, clock source và event IDs |
| **Inference** | “Đường return path có thể bị chặn.” | Giả thuyết, chưa khẳng định |
| **Cause claim** | “Firewall rule #R-24 tại hub DENY đúng flow theo matched decision log.” | Kết luận có điều kiện khi rule/action và flow được đối chiếu |
| **Mitigation claim** | “Sau change R-24, test từ source Pod PASS 100/100 và flow logs ALLOW.” | Phạm vi/đợt thử cụ thể, không khẳng định mọi thời điểm |
| **Recommendation** | “Tách rule chính xác theo source CIDR và port, triển khai canary có rollback.” | Hành động được cân nhắc, chưa thực hiện |

Mỗi nhận định cần có **mã claim** `CL-001`, liên kết **artifact IDs** và mức chắc chắn: `OBSERVED`, `SUPPORTED`, `PLAUSIBLE` hoặc `UNVERIFIED`. Có thể dùng từ khác nếu tổ chức có chuẩn, nhưng định nghĩa phải cố định trong hồ sơ.

### 5.1. Một quy tắc chống kết luận quá mức

**Không thấy gói phản hồi trong một PCAP không phải bằng chứng chắc chắn rằng phản hồi không từng tồn tại.** Phải hỏi: capture ở interface nào, filter đã loại traffic nào, máy có packet drops/offload, nằm trước hay sau NAT, host clock lệch bao nhiêu và có kết thúc capture sớm không? Ghi **điều kiện giới hạn** ngay trong claim.

## 6. Một đơn vị bằng chứng: metadata bắt buộc

Hãy coi mỗi tập log/query result/capture/snapshot là một **artifact có ID riêng**. Những trường tối thiểu:

| Field | Nội dung nên ghi | Ví dụ |
| --- | --- | --- |
| `evidence_id` | Mã duy nhất, không tái sử dụng | `E-014` |
| `type` | PCAP, LOG, TRACE, METRIC_QUERY, DNS_QUERY, ROUTE_SNAPSHOT... | `PCAP` |
| `origin` | Nguồn sản sinh và điểm quan sát | `checkout-pod UID..., eth0 netns` |
| `collector` | Người/tool/service thu có quyền | `oncall-network` |
| `time_range_utc` | Từ/đến và timestamp source | `09:14:18–09:14:30Z` |
| `clock_quality` | Offset/uncertainty/sync status | `+20ms ±10ms` |
| `scope` | Host/namespace, flow, filters, region, labels | `dst=10.42.7.12:443` |
| `collection_method` | Lệnh/API/query, arguments, tool version | `tcpdump -i eth0 ...` |
| `source_version` | OS/kernel/app/service/config, khi liên quan | `kernel 6.x, image digest...` |
| `raw_location` | Vị trí vault/object reference, không chia sẻ secret URL | `incident://INC-247/E-014/raw` |
| `digest` | SHA-256 bản raw, nếu có file | `sha256:...` |
| `transformation` | Bản normalized/redacted, filter, script/version | `Wireshark display filter...` |
| `access_and_retention` | Nhóm được đọc, hạn giữ/xóa | `SRE+SOC; 30d theo policy` |
| `limitations` | Drops, sampling, missing segments, ACL, timezone | `client-side only; snaplen 128` |
| `linked_claims` | Các claim dùng artifact | `CL-002, CL-004` |

Không phải artifact nào cũng có file raw và SHA-256 (ví dụ metric query kết quả live), nhưng **sự thiếu phải ghi rõ**. Nếu có file, lưu **digest tính trên bytes gốc**; khi chỉnh newline, encoding hoặc redaction, hash của bản derived tất nhiên khác.

### 6.1. Vòng đời một artifact

~~~text
E-014 raw capture
  → A-014.original.pcapng (raw bytes, encrypted storage)
     SHA-256 raw digest
  → A-014.filtered-summary.txt (derived, no payload)
     query/display filter + tool version
  → CL-004 statement in report
     cites E-014 time span + packet numbers + limits
~~~

Trong workflow worker này, ví dụ trên **chỉ là cấu trúc được giảng dạy**, không tạo thư mục/file minh họa nào ngoài Markdown được giao.

## 7. Đặt tên và lập registry để người đọc không phải đoán

Tên file như `capture2.pcap`, `latest.log` hoặc `screenshot-final-new.png` không cho người kiểm duyệt biết nội dung. Trường **ID độc lập** quan trọng hơn tên file: đường dẫn có thể đổi nhưng ID liên kết trong manifest/report không được đổi.

Một naming convention dễ kiểm:

~~~text
Incident: INC-247
Artifacts:
  E-001  dns-client-before-change
  E-002  dns-client-during-failure
  E-003  app-log-request-id-rq-8d2
  E-004  proxy-access-log-window
  E-005  tcp-client-capture
  E-006  tcp-server-capture
  E-007  firewall-decision-log
  E-008  change-record-and-effective-config
  E-009  validation-after-change

Claims:
  CL-01  client DNS trả đúng private IP tại failure time
  CL-02  TCP connect không hoàn tất
  CL-03  firewall decision matched drop
  CL-04  sau rule fix canary success trong window kiểm chứng
~~~

Mã `E-xxx` không có ý nghĩa bằng chứng mạnh/yếu, chỉ cho phép **citing chính xác**. Không đặt lại ID sau khi thêm artifact; ghi trạng thái `SUPERSEDED`/`RETRACTED` nếu nhận định cũ bị sửa và giữ lịch sử thay đổi.

### 7.1. Registry mẫu

| ID | Loại | Nguồn/điểm đo | UTC window | Digest hoặc query | Giới hạn |
| --- | --- | --- | --- | --- | --- |
| E-001 | DNS | Pod checkout-1, CoreDNS | 09:14:18Z | `dig output SHA-256` | Query lúc sau lỗi 1s |
| E-002 | PCAP | Pod checkout-1, netns eth0 | 09:14:19–09:14:31Z | `sha256:...` | Client-only, snaplen128 |
| E-003 | LOG | Proxy gateway-2 | 09:13–09:16Z | `query_id=q-29` | Log sampling=100% nếu chứng minh |
| E-004 | METRIC | `gateway.requests_total` | 09:10–09:30Z | `PromQL + snapshot reference` | Scrape 30s, counter reset |
| E-005 | CONFIG | Firewall R-24 effective policy | 09:14:25Z | `resource version/etag` | Control-plane snapshot |

**Không dùng dấu `...` hoặc `sha256:...` như digest thật**: chúng là placeholder trong bài. Hồ sơ sản xuất phải chứa digest đủ ký tự và nguồn truy xuất hợp lệ, không dán ID giả.

## 8. Bảo toàn chứng cứ: raw, checksum, provenance và chain of custody

Để người khác tin rằng file đang đọc là đúng tập dữ liệu bạn dùng khi kết luận, cần phân biệt:

1. **Integrity (toàn vẹn):** bytes của artifact có thay đổi không? Có thể so **SHA-256 digest** lúc thu và lúc mở lại.
2. **Provenance (nguồn gốc):** file được thu từ máy/ứng dụng nào, bằng tài khoản/công cụ nào, qua API/log pipeline nào, ở thời điểm nào?
3. **Chain of custody (lịch sử nắm giữ):** ai lưu, chuyển, đọc, redaction và dùng bản nào ở bước nào?
4. **Authenticity (tính xác thực):** nguồn thu và bản ghi có đáng tin không? Hash **không tự chứng minh** file đến từ đúng server hoặc log chưa bị sửa **trước khi** hash.

Vì thế không viết “PCAP chắc chắn thật vì SHA-256 đúng”. Hash chỉ giúp phát hiện **thay đổi bytes** khi so với digest được lưu tại một nguồn đáng tin đã có trước.

### 8.1. Tính digest không sửa file

~~~bash
# Linux/macOS: tính SHA-256 của file evidence có sẵn, read-only.
sha256sum incident-247-client.pcapng

# macOS nếu không có sha256sum:
shasum -a 256 incident-247-client.pcapng
~~~

~~~powershell
# Windows PowerShell: hash file có sẵn, chỉ đọc.
Get-FileHash -LiteralPath 'C:\Evidence\incident-247-client.pcapng' -Algorithm SHA256
~~~

**Dùng các lệnh này trên file evidence đã được phép truy cập**. Không ghi hash một bản đã bị sửa/redact rồi tuyên bố là bản gốc. Bản raw cần có digest riêng, bản redacted/normalized có digest riêng, cùng metadata transformation.

### 8.2. Chuỗi bàn giao mẫu

~~~text
2026-12-08T09:15:40Z
  Collector A xuất PCAP từ approved capture job,
  ghi source interface, capture filter, snaplen và drop counter.
  E-014 raw digest: SHA256_FULL_HEX_64_CHARS

2026-12-08T09:16:00Z
  Artifact E-014 raw được tải vào evidence vault,
  quyền đọc: incident responders, retention: policy-30d.
  Vault object version: v3, integrity digest verified.

2026-12-08T09:20:00Z
  Analyst B mở bản raw read-only, xuất E-014-D1
  (bản lọc chỉ SYN/RST và đã ẩn IP user theo quy định),
  ghi filter, Wireshark version, digest của D1.

2026-12-08T10:00:00Z
  Reviewer C tái áp filter với raw E-014,
  xác nhận kết quả liên quan CL-004 và ghi review status.
~~~

`SHA256_FULL_HEX_64_CHARS` là placeholder, **không phải mã hash hợp lệ**. Trong hệ thống thật dùng object ID/version có kiểm soát, audit logs và cơ chế ký số khi yêu cầu pháp lý/forensics. Không ghi username/password, credential URLs hoặc private key vào manifest chỉ để “chứng minh provenance”.

### 8.3. Chọn bản gốc không thể sửa và bản phân tích có thể sinh lại

| Bản | Tính chất | Cách quản lý |
| --- | --- | --- |
| **Raw** | Bản thu đầu tiên từ nguồn | Immutable/object version, hash, giới hạn truy cập |
| **Normalized** | Chuyển timezone, parse JSON, mapping labels | Lưu transform version và mapping rules |
| **Filtered** | Chỉ packet/log entries liên quan request | Lưu filter expression, time window, sample count |
| **Redacted** | Che tokens, user/IP theo policy | Lưu bản raw có quyền riêng và redaction map bảo vệ |
| **Reported** | Summary, charts, claim-evidence matrix | Link rõ artifact IDs, tránh coi chart là raw |

**Không nên xóa raw ngay sau khi có screenshot**. Nếu data retention/compliance buộc xóa sau hạn, ghi **expiration date và việc raw không còn để re-analysis**; không giả vờ rằng hồ sơ vẫn kiểm lại được từng packet.

## 9. Timestamp: thống nhất UTC và phân biệt wall clock với thời lượng

Một trong những lỗi lập luận phổ biến: ứng dụng log lỗi lúc “16:14:23”, proxy log lúc “09:14:22”, database log lúc “09:14:25”, rồi người điều tra kết luận request đi ngược thời gian. Có thể chỉ vì **ứng dụng dùng UTC+07**, proxy dùng UTC và database clock **đang lệch**.

### 9.1. Những thuộc tính bắt buộc của thời gian

- **Time zone:** UTC `Z` hoặc offset rõ, ví dụ `2026-12-08T16:14:23.000+07:00` tương đương `2026-12-08T09:14:23.000Z`.
- **Clock source:** NTP/chrony/Windows Time/VM-host clock hoặc đồng hồ appliance.
- **Offset estimate:** nguồn đồng hồ A chạy nhanh/chậm so với UTC tham chiếu bao nhiêu?
- **Uncertainty:** phạm vi sai số của timestamp và clock correction, ví dụ `±30 ms`.
- **Event semantics:** thời điểm phát sinh ở nguồn, lúc agent nhận, lúc collector ingest và lúc index vào search engine **là các timestamp khác nhau**.
- **Duration source:** elapsed time nên dùng clock monotonic nếu runtime hỗ trợ; tránh lấy wall-clock subtraction để đo timeout khi có NTP step/VM clock adjustment.

### 9.2. Mốc event time, collect time, ingest time

~~~text
event_time_utc:  09:14:20.100Z  (JVM ghi sự kiện)
collect_time:    09:14:20.650Z  (agent nhận log)
ingest_time:     09:14:24.800Z  (log search index nhận)

Độ trễ ingest gần 4.7s KHÔNG phải network RTT,
và không thể kết luận server phản hồi sau 4.7s.
~~~

Nếu search dashboard lọc `ingest_time` thay vì `event_time`, các sự kiện có thể bị lệch thứ tự với PCAP. Ghi rõ time field được dùng trong query/biểu đồ.

### 9.3. Bảng đồng hồ trước khi ghép timeline

| Nguồn | Biểu diễn log | Offset so UTC tham chiếu, giả định | Độ bất định |
| --- | --- | --- | --- |
| JVM checkout | UTC ISO 8601 | `+120 ms` (nhanh) | ±20 ms |
| Proxy gateway | UTC ISO 8601 | `-80 ms` (chậm) | ±25 ms |
| DB | UTC ISO 8601 | `+550 ms` (nhanh) | ±100 ms |
| PCAP collector | UTC ISO 8601 | `+15 ms` (nhanh) | ±10 ms |

Muốn chuẩn hóa: **timestamp UTC đã sửa = timestamp quan sát − offset của đồng hồ nguồn** (với quy ước `offset = source_clock − reference_clock`). Ví dụ proxy log `09:14:19.920Z` và offset `−80 ms` thì event corrected ≈ `09:14:20.000Z`. Độ bất định tối thiểu vẫn ±25 ms chưa tính độ trễ log emission.

**Không tự nhận định sự kiện cách nhau 10 ms có quan hệ trước–sau** nếu nguồn A và B có clock uncertainty ±100 ms và không có packet sequence/causal link bổ sung.

### 9.4. Khoảng thời gian với độ bất định

~~~text
Client says:  09:14:20.000Z ±100ms
Server says:  09:14:20.050Z ±100ms

Client event interval: [09:14:19.900, 09:14:20.100]
Server event interval: [09:14:19.950, 09:14:20.150]

Khoảng giao nhau → không thể chứng minh thứ tự tuyệt đối
chỉ bằng hai timestamp này.
~~~

Khi timestamp windows overlap, cần dùng **causality từ protocol** (TCP SYN phải xảy ra trước SYN/ACK nhận được, parent span phải start trước child span trong context hợp lệ) và correlation IDs thay vì cưỡng ép thứ tự chỉ dựa vào wall clock.

### 9.5. Linux và Windows đọc trạng thái đồng hồ

~~~bash
# Linux: chỉ đọc nếu có sẵn.
date -u '+%Y-%m-%dT%H:%M:%S.%NZ'
timedatectl status
chronyc tracking
chronyc sources -v
~~~

~~~powershell
# Windows: UTC và nguồn đồng bộ thời gian.
(Get-Date).ToUniversalTime().ToString('o')
w32tm /query /status
w32tm /query /source
~~~

Lệnh có thể không khả dụng hoặc đòi quyền trên từng OS; không tự cài/khởi động lại NTP khi chưa được cho phép. Output đồng hồ **tại lúc lấy** không chứng minh offset **trong cửa sổ incident trước đó**: dùng logs thời gian lịch sử hoặc ghi rõ giả định.

## 10. Correlation keys: liên kết đúng thực thể, tránh ghép nhầm

**Không có một khóa duy nhất luôn hoạt động từ browser đến backend.** Một logical request có thể sinh nhiều retry attempts, nhiều TCP connections, và đi qua NAT/proxy làm đổi source port/IP. Vì vậy nên tổ chức **nhiều lớp khóa**.

| Lớp | Khóa hữu ích | Rủi ro khi sử dụng |
| --- | --- | --- |
| **Business operation** | Operation ID/idempotency key, order ID đã mã hóa | Không tự đồng nhất một operation với một request attempt |
| **HTTP/API request** | `X-Request-ID`, request correlation ID, server request ID | Header có thể bị client tự tạo/collision/spoof hoặc gateway thay đổi |
| **Distributed tracing** | `trace_id`, `span_id`, parent span, tracestate | Sampling, context propagation đứt, có thể nhiều spans cho retry |
| **TCP conversation** | Protocol + src IP:port + dst IP:port + time | NAT/LB đổi tuple, port reuse theo thời gian |
| **DNS transaction** | QNAME/QTYPE, server/client IP:port, DNS transaction ID, time | ID 16-bit tái sử dụng/collision; DoH/DoT mã hóa |
| **Infrastructure identity** | Pod UID, container ID, node, ENI/NIC, deployment revision | Pod name có thể tái sử dụng, IP có thể đổi |
| **Network policy** | Rule ID, action, interface, VPC, flow record | Sampling/aggregation; DENY có thể không khớp đúng attempt |

### 10.1. Sơ đồ các khóa theo đường đi

~~~mermaid
flowchart LR
  USER["Request RQ-71<br/>trace T1"] --> APP["App span S1<br/>attempt A1"]
  APP -->|"TCP five-tuple F1"| PROXY["Gateway log<br/>upstream request U9"]
  PROXY -->|"TCP five-tuple F2"| BACK["Backend span S2<br/>request ID U9"]
  APP -->|"DNS transaction D3"| DNS["Resolver answer<br/>IP list, TTL"]
  PROXY -->|"NAT/proxy mapping"| FLOW["Cloud flow logs<br/>policy rule R24"]
~~~

`F1` và `F2` có thể **khác nhau**: nếu proxy terminate TCP, client↔proxy và proxy↔backend là **hai kết nối độc lập**. Ghép bằng `trace_id`/proxy request IDs/timestamps/source map, không ép PCAP client cùng tuple với server.

### 10.2. Dữ kiện ghép một TCP attempt

~~~text
Connection attempt #2 của logical request RQ-71:
  Client: checkout pod UID=..., 10.20.2.15:52144
  Frontend: gateway 10.20.10.7:8443
  Protocol: TCP; address family IPv4
  Start: 2026-12-08T09:14:20.000Z ±30ms
  Connection pool: NEW, not reused
  DNS answer: 10.20.10.7 A,  TTL=60s, E-021
  PCAP flow: 10.20.2.15:52144 → 10.20.10.7:8443, E-022
  Gateway downstream request ID: RQ-71, E-023
  Gateway upstream: 10.30.4.6:9443, connection F2, E-024
  Error: gateway 504 upstream timeout, E-025
~~~

Lưu ý: một `trace_id` còn tồn tại xuyên retries chưa đủ xác định `attempt #2`; nên có **attempt number/span** và thông tin socket new/reused. Nếu không có upstream request ID, ghi rõ cách correlate bằng time window + source/dst (độ chắc chắn thấp hơn), không khẳng định 1:1.

### 10.3. TCP five-tuple cần địa chỉ trước/sau NAT

~~~text
Tại client PCAP:
  TCP 10.20.2.15:52144 -> 10.20.10.7:8443

Qua NAT gateway:
  TCP 10.99.3.9:61002 -> 10.30.4.6:9443

Tại backend:
  TCP 10.99.3.9:61002 -> 10.30.4.6:9443

Không ghép chỉ vì port hoặc timestamp gần giống:
  cần NAT translation log / proxy request mapping
  hoặc những đặc trưng causal đủ mạnh khác.
~~~

Một PCAP không có NAT map không chứng minh hai flows là cùng request. Khi NAT logs không có, ghi **correlation confidence thấp** và giới hạn kết luận.

## 11. Trace, span và context propagation: mạnh nhưng không toàn năng

Trong hệ thống hỗ trợ chuẩn phổ biến như **W3C Trace Context** và OpenTelemetry, header `traceparent` thường mang `trace-id`, `parent-id` và flags, hỗ trợ liên kết các spans. **Trace là góc nhìn ứng dụng/instrumentation**, không tự thay thế network packet evidence:

- Trace có thể bỏ sót request do **head/tail sampling**, context không được forward qua proxy hoặc thư viện không instrument.
- Timestamp span chịu clock skew hoặc export batching; **duration** có thể dựa monotonic clock trong SDK, không đồng nhất wall clock.
- Một request có thể **retry nhiều lần**, cần spans/attributes cho attempts.
- HTTP proxy, service mesh hoặc LB có thể tạo spans riêng; đảm bảo propagation/trust boundary phù hợp, không tin tùy tiện mọi header client cung cấp.
- `trace_id` có thể là dữ liệu tương quan nhạy cảm; không đưa ra public logs không có quyền.

### 11.1. Span metadata cần có

~~~text
trace_id:                  0af7651916cd43dd8448eb211c80319c
span_id:                   7336de08d7894292
parent_span_id:            optional
service.name:              checkout-api
service.instance.id:       instance-7
http.request.method:       POST
server.address:            payments.internal.example
server.port:               8443
network.peer.address:      10.20.10.7 (nếu instrument có và đúng)
attempt.number:            2 (custom attr với schema rõ)
exception.type:            java.net.SocketTimeoutException
exception.message:         Read timed out
start/end timestamps:      UTC + clock quality
duration_ms:               3001, nguồn đo/cơ chế rõ
sampling_state:            sampled
~~~

Các tên attributes **mang tính minh họa**, cần dùng semantic conventions tương ứng phiên bản OpenTelemetry thực tế, không gán chúng là bắt buộc mọi SDK xuất. Không nhét payload, tokens, passwords hoặc thông tin định danh nhạy cảm vào span attributes.

### 11.2. Khi không có trace ID xuyên hệ thống

Có thể xây “bridge correlation table” từ:

- Client `request_id` trong log, gateway `x-request-id`/response header.
- Proxy downstream và upstream connection IDs.
- Backend application request ID và timestamp đã hiệu chỉnh.
- TCP five-tuple + source NAT mappings + HTTP host/method (nếu có quyền xem).

**Đánh dấu độ chắc chắn**: `DETERMINISTIC` khi có ID bất biến được forward, `STRONG` khi có nhiều khóa khớp, `WEAK` khi chỉ dùng timestamp và IP, `UNKNOWN` khi không có bridge. Từ “đã correlate” không nên che việc chỉ là ghép suy đoán.

## 12. Log là chứng cứ theo phạm vi ghi log, không phải camera toàn năng

Một dòng log có thể được ghi bởi ứng dụng, proxy, service mesh, OS kernel, firewall, DNS resolver hoặc cloud control plane. **Cùng chuỗi “timeout” ở hai nguồn không chứng minh cùng một timeout**. Mỗi artifact log cần biết:

- **Emitter:** source application/process/container instance, JVM, proxy hay cloud provider? Nguồn ghi log có đứng **trước hay sau** request transformation?
- **Severity và event schema:** các field có ý nghĩa gì, có được chuẩn hóa/đổi tên ở pipeline không?
- **Event timestamp:** lúc event, lúc log generated, lúc collected, hay lúc ingested?
- **Cardinality và sampling:** mọi request đều có log hay chỉ errors/1% requests?
- **Request/flow identity:** request ID, trace ID, client IP/port, upstream ID, retry attempt, TLS SNI, HTTP method/status.
- **Version và config:** log schema giữa hai release có khác không? Có giữ exact query/filter của dashboard không?
- **Retention, gaps và dropped log records:** agent backlog, rate limits, shipping errors, sampling, Pod restart, rotated files.

### 12.1. Log có cấu trúc hỗ trợ correlation

~~~json
{
  "timestamp": "2026-12-08T09:14:22.700Z",
  "service": "checkout-api",
  "instance": "checkout-7b6d",
  "request_id": "rq-8d2",
  "trace_id": "0af7651916cd43dd8448eb211c80319c",
  "attempt": 2,
  "target_host": "payments.internal.example",
  "remote_ip": "10.20.10.7",
  "remote_port": 8443,
  "network_phase": "read_response_headers",
  "exception_type": "java.net.SocketTimeoutException",
  "exception_message": "Read timed out",
  "elapsed_ms": 3001
}
~~~

Về mặt nghiệp vụ, log này **chỉ chứng minh client ghi rằng read đã timeout**; muốn biết backend có nhận request hoặc firewall drop packet không, cần server/proxy/flow/PCAP evidence. `remote_ip` cũng cần biết là **actual socket peer** do client instrument hay chỉ DNS lookup gần nhất.

### 12.2. Mẫu câu hỏi khi người nhận tái chạy log query

~~~text
Log source/index:
  app-logs-prod, retention policy, object snapshot nếu có

Time filter:
  event_time UTC [09:14:18, 09:14:32]

Filter:
  service=checkout-api
  request_id=rq-8d2
  attempt=2

Selected fields:
  event_time, instance, trace_id, target_host, remote_ip,
  network_phase, exception_type, elapsed_ms

Expected result:
  1 failed read attempt at 09:14:22.700Z;
  no claim about other attempts until they are queried.

Query provenance:
  index/schema version, permission scope, number of matching rows,
  retrieval time, whether sampled/backfilled.
~~~

Một search URL với bộ lọc chưa được đóng băng có thể **thay kết quả khi logs được ingest trễ hoặc retention xóa dữ liệu**. Để người khác kiểm lại, cần lưu **query text + snapshot/result + source version/time window** và ghi giới hạn khả dụng.

### 12.3. Không lạm dụng “không có log”

**Không thấy request trong server log** có thể do:

- Request chưa đến server.
- Server chỉ log sau khi hoàn tất, chưa hoàn tất hoặc crash trước khi log.
- Log bị sample/drop, wrong index/tenant/timezone hoặc Pod khác.
- Request được xử lý bởi gateway/cache/bên thứ ba.
- Tracing context bị mất hoặc request ID bị thay.

“Không tìm thấy” chỉ là **negative observation trong một hệ thống log có coverage đã mô tả**. Nó không chứng minh gói tin chưa từng đến server.

## 13. Metrics: lưu đúng query, cửa sổ và định nghĩa mẫu

Dashboards có ích để thấy **phạm vi và xu hướng**, nhưng screenshot không thay thế query/data provenance. Nếu kết luận “error rate tăng gấp 10 lần” cần nói chính xác:

- Tên metric, loại counter/gauge/histogram và labels được lọc.
- **Tử số:** errors nào? HTTP 5xx? Client timeout? Có tính 499/cancelled và retry không?
- **Mẫu số:** tất cả attempts, unique requests, active connections hay users?
- Time window, timezone, scrape interval, evaluation step, missing series/counter reset.
- Series aggregation: by region/AZ/service/pod/version, tránh bình quân che nhóm hỏng.
- Backend exporter có sampling/aggregation hoặc cardinality dropping không?

### 13.1. Ví dụ PromQL tự chứa

~~~promql
# Prometheus-style classic counter: số HTTP 5xx trong 5 phút.
sum(increase(http_requests_total{
  service="payments",status=~"5.."
}[5m]))

# Tổng attempts (không tự suy là unique business requests).
sum(increase(http_requests_total{
  service="payments"
}[5m]))

# Tỷ lệ theo AZ, nếu các labels tồn tại và cardinality cho phép.
sum by (zone) (rate(http_requests_total{
  service="payments",status=~"5.."
}[5m]))
/
sum by (zone) (rate(http_requests_total{
  service="payments"
}[5m]))
~~~

Các metric/label names là **ví dụ tùy ứng dụng**; phải thay theo instrument đã triển khai. `increase`/`rate` hoạt động cho **counter** với semantics phù hợp và có xử lý resets; nếu metric là gauge hoặc backend không có mẫu đầy đủ, kết quả khác. Khi mẫu số bằng 0/thiếu series, phải định nghĩa xử lý `NaN`/no data, không tự ghi “0% lỗi”.

### 13.2. Percentile latency cần giữ population

Với histogram cổ điển có bucket `le`:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (rate(http_request_duration_seconds_bucket{
    service="payments"
  }[5m]))
)
~~~

Với **native histograms**, summary metrics hoặc sản phẩm observability khác, cách query khác; không áp công thức này lên mọi histogram. Nêu **đơn vị (giây/ms)**, request population, client-side hay server-side latency, có bao gồm errors/timeouts/queued requests hay không. **p95 ở gateway không phải p95 DNS**, và `avg(p95_per_pod)` thường **không phải** p95 toàn cụm.

### 13.3. Coverage và sample bias

~~~text
09:10-09:15 UTC:
  Gateway counted:          420 attempts
  App structured log:       399 entries
  Traces exported:           48 sampled traces
  Client PCAP:                1 source Pod, 12 attempts

Không được giả định:
  "PCAP cho thấy 0/12 errors → toàn bộ 420 attempts đều healthy"
  hoặc "48 spans = đủ 420 HTTP attempts".
~~~

Ghi **sampling policy**: head-based, tail-based, error-only, probabilistic, log drop; metric/log/trace không cùng denominator nếu không có instrument chứng minh. Một tỷ lệ error tăng có thể đến từ deployment làm thay đổi label/traffic mix, không chỉ từ lỗi mạng.

## 14. Packet capture: raw PCAP, filter và hạn chế điểm quan sát

PCAP cung cấp bằng chứng ở **điểm quan sát mạng cụ thể**, hữu ích cho TCP SYN/SYN-ACK/RST/FIN, retrans, TLS handshake metadata, DNS query/response, ICMP lỗi. Nó không tự thấy application logs sau TLS encryption, không tự nhìn mọi hop sau NAT và không chứng minh packet không đi qua nơi **không có capture**.

### 14.1. Metadata tối thiểu của một PCAP

~~~yaml
evidence_id: E-014
capture_source: checkout-pod-7b6d
source_identity: pod-uid-placeholder
network_namespace: pod-network-namespace
interface: eth0
capture_start_utc: "2026-12-08T09:14:18Z"
capture_end_utc: "2026-12-08T09:14:32Z"
clock_offset_ms: 20
clock_uncertainty_ms: 10
capture_filter: "host 10.42.7.12 and tcp port 443"
snaplen_bytes: 160
packet_count: 172
capture_drops: "0 reported by tcpdump; not proof of zero loss"
original_digest: "sha256:<64-hex-digest>"
retention_class: restricted-incident
limitations: "client-side only; not all IP families; no backend capture"
~~~

Đây là **schema ví dụ trong bài**, không phải một YAML file cần tạo trong module. Giá trị `<64-hex-digest>` chỉ là placeholder; khi sử dụng thật thay bằng digest thực. Nếu công cụ không báo packet drops, ghi `NOT_REPORTED` thay vì 0.

### 14.2. Thu PCAP có giới hạn, chỉ khi được cấp phép

~~~bash
# Linux: capture tác động đến host và tạo file evidence,
# CHỈ thực hiện trên máy được phép với giới hạn thời gian/công suất.
# Thay eth0 và địa chỉ theo incident. Không copy lệnh này lên prod
# nếu chưa có chính sách thu dữ liệu và quyền phù hợp.
sudo tcpdump -i eth0 -nn -s 160 -c 200 \
  -w incident-client.pcap \
  'host 10.42.7.12 and tcp port 443'

# Sau khi lưu: ghi tool version và hash raw file.
tcpdump --version
sha256sum incident-client.pcap
~~~

**Capture filter (BPF)** trong `tcpdump` khác **display filter** trong Wireshark. Để tái kiểm tra, cần lưu **hai bộ lọc** nếu đã dùng: filter lúc capture xác định packet nào **có thể được thu**; filter khi xem chỉ là chọn subset **từ những packet đã thu**. Người review không thể tái tạo packet bị BPF loại ngay từ đầu.

### 14.3. Một số Wireshark display filters có giá trị

~~~text
tcp.flags.syn == 1 && tcp.flags.ack == 0
tcp.flags.reset == 1
tcp.analysis.retransmission
tcp.stream == 12
dns
tls
ip.addr == 10.42.7.12 && tcp.port == 443
~~~

`tcp.stream` là **index do công cụ đánh số trong capture**; nó không phải ID toàn cục khi ghép hai PCAP khác nhau. Muốn người review tái tạo, ghi **PCAP digest + Wireshark/TShark version + exact display filter + packet numbers/time range**, không chỉ “stream 12”.

### 14.4. TShark tái phân tích file có sẵn

~~~bash
# Offline read-only trên PCAP đã được phép tải về trong vault/lab:
tshark -r incident-client.pcap \
  -Y 'tcp.flags.reset == 1' \
  -T fields \
  -e frame.number -e frame.time_epoch \
  -e ip.src -e tcp.srcport -e ip.dst -e tcp.dstport
~~~

Trên trace IPv6, fields `ipv6.src`/`ipv6.dst` cần thay tương ứng; nếu capture dùng tunnels/encapsulation, phải biết outer vs inner IP. `-Y` là **display filter**, có thể được tái áp từ raw PCAP. Không claim rằng tshark output trống là không có RST trong hệ thống nếu capture filter, snaplen/packet drops hoặc điểm quan sát không đầy đủ.

### 14.5. Các bẫy capture phải ghi rõ

| Bẫy | Hậu quả đối với kết luận | Cách ghi hồ sơ |
| --- | --- | --- |
| PCAP chỉ một phía | Không biết packet bị mất trước/sau thiết bị nào | `client-only`, request capture peer nếu có quyền |
| NAT/proxy/LB | IP:port biến đổi giữa hai hop | NAT mapping/connection IDs, không ghép sai |
| TSO/GSO/GRO/checksum offload | Packet size/checksum giả trong host capture | Ghi capture interface và offload context |
| `-i any`/overlay/eBPF | Có thể duplicate hoặc không thấy packet tại hook | Ghi netns/veth/node/outer vs inner |
| Snaplen ngắn | Thiếu payload/metadata lớp trên | Ghi snaplen, không kết luận HTTP body |
| Capture packet drops | “Không thấy” có thể do drop ở capture | Ghi drop counters và limit |
| TLS/QUIC encryption | Không đọc HTTP payload trực tiếp | Ghép application/proxy logs/trace |
| Đồng hồ lệch | Timeline sai thứ tự | Ghi clock offset, uncertainty, packet sequence |

**Không bật TLS key logging/SSLKEYLOGFILE hoặc decrypt production payload** để xử lý DNS/TCP đơn giản: đó là thao tác nhạy cảm cần đánh giá pháp lý, secrets và phạm vi được phê duyệt riêng.

## 15. DNS evidence: query path khác với một ảnh `nslookup`

Với một kết luận “DNS trả sai IP”, cần thu:

1. **Client context:** host/Pod, resolver thực, namespace, network/zone/VPN, `/etc/hosts` hoặc Windows hosts nếu liên quan.
2. **Query:** FQDN tuyệt đối, QTYPE A/AAAA/CNAME, thời điểm, DNS server, transport UDP/TCP/DoH/DoT.
3. **Response:** RCODE, answer chain, TTL, canonical name/private-public view, DNSSEC status nếu có.
4. **JVM/browser cache:** cached answer có thể khác query `dig` sau incident.
5. **Chosen remote IP:** giá trị ứng dụng thực kết nối sau lookup, có thể bị proxy chọn lại.
6. **Route tới resolver và tới service IP:** một DNS answer đúng chưa chứng minh TCP reachability.

### 15.1. Linux và Windows read-only queries

~~~bash
# Từ đúng source Linux namespace, công cụ có sẵn.
getent ahosts payments.internal.example
dig payments.internal.example A
dig payments.internal.example AAAA
dig payments.internal.example CNAME

# Query server cụ thể khi được phép để so DNS views.
dig @10.20.0.53 payments.internal.example A
ip -4 route get 10.20.0.53
ip -4 route get 10.20.10.7
~~~

~~~powershell
# Windows: read-only, ghi timestamp và server context.
(Get-Date).ToUniversalTime().ToString('o')
Get-DnsClientServerAddress
Resolve-DnsName -Name payments.internal.example -Type A
Resolve-DnsName -Name payments.internal.example -Type AAAA
Resolve-DnsName -Name payments.internal.example -Server 10.20.0.53 -Type A
~~~

**Chú ý:** `dig @server` và `Resolve-DnsName -Server` hỏi **server được ép**, không chứng minh process thật đã dùng server đó. `getent` đi theo NSS/OS resolver path (có thể chịu hosts/cache). `NXDOMAIN` chứng minh resolver trả “không tồn tại” trong **view đang hỏi**, không chứng minh mọi resolver/zone đều thiếu record.

### 15.2. Hồ sơ claim DNS đúng mẫu

~~~text
CL-DNS-01:
  Trong request rq-8d2/attempt2, ứng dụng đã sử dụng
  IP 10.20.10.7:8443; E-021 ghi chosen-IP tại connection creation.

E-021: Java connection log + request ID + timestamp.
E-022: DNS response client side A=10.20.10.7 lúc 09:14:19.8Z.
E-023: /etc/resolv.conf + CoreDNS config snapshot tại T1.

Giới hạn:
  E-022 là query đo riêng. Nếu JVM cache không log chosen IP,
  chưa được kết luận chính JVM đã dùng kết quả này.
~~~

**Không suy từ DNS hiện tại về DNS quá khứ** khi records/TTL/route đã đổi sau deploy. Nếu không có historical answer và chosen IP, đánh dấu `UNVERIFIED` thay vì ghi “DNS chắc chắn đúng lúc lỗi”.

## 16. Route, firewall và flow logs: phải chứng minh enforcement point

Một firewall rule có tên “Allow TCP443” không cho biết packet đi qua nó. Một route table có prefix đúng không chứng minh end-to-end. Muốn kết luận packet bị chặn tại lớp mạng cần đối chiếu **source IP, destination IP, port, protocol, NAT, VPC/VNet/subnet/interface, time window và policy decision**.

### 16.1. Linux/Windows route snapshots (đọc, không sửa)

~~~bash
# Linux:
ip -br address
ip -4 route
ip -4 rule
ip -4 route get 10.42.7.12
ip -6 route
ss -tan
~~~

~~~powershell
# Windows:
Get-NetIPConfiguration
Get-NetRoute -AddressFamily IPv4
Get-NetRoute -AddressFamily IPv6
Test-NetConnection -ComputerName 10.42.7.12 -Port 443 -InformationLevel Detailed
~~~

`ip route get` trong guest/Pod namespace không mô tả toàn bộ **cloud fabric, SDN ACL, NAT, VPN gateway hay firewall chain**. `Test-NetConnection` xác nhận một TCP connect probe tại thời điểm đo, không chứng minh một HTTP request trước đó đã dùng cùng peer.

### 16.2. Firewall/flow log mapping đúng phạm vi

~~~text
E-032 firewall decision:
  event_time: 09:14:20.135Z ±15ms
  enforcer: fw-hub-2 / policy revision 17
  src: 10.20.2.15:52144
  dst: 10.42.7.12:443
  protocol: TCP
  action: DENY
  rule_id: R-24
  direction/interface: ingress/eth2
  original/pre-NAT tuple: documented

E-014 PCAP:
  src: 10.20.2.15:52144
  dst: 10.42.7.12:443
  SYN at 09:14:20.120Z

CL-04:
  Tại điểm enforcement được xác định, flow trùng tuple và
  time window bị deny bởi R-24; kết luận áp dụng cho attempt này.
~~~

Một cloud flow log có thể **sample/aggregate** nhiều gói trong khoảng, ghi ACCEPT/REJECT theo semantics của provider hoặc thiếu coverage với endpoint/ENI managed. Nếu chỉ có flow log `REJECT` cho **prefix rộng**, chưa chắc nó match exact request. Ghi độ trễ, sampling, log format version và lý do không thể truy cập source raw khi có.

### 16.3. Negative evidence tại server

Nếu server capture **không thấy SYN** trong lúc client thấy SYN đi ra, câu “SYN rơi trước server” chỉ đáng tin khi:

- Hai capture đúng interface/namespace/subnet và đủ thời gian.
- Source/destination tuple được ánh xạ qua NAT/LB/proxy.
- BPF filter không bỏ tuple sau NAT, packet drop counter ổn.
- Server clock offset đã hiệu chỉnh, listener/Pod IP không đổi giữa hai window.

Nếu chưa đạt, ghi `NO_MATCH_IN_CAPTURE` với những giới hạn trên, **không** gọi đó là proof firewall/drop.

## 17. TCP, TLS và HTTP: cần bằng chứng khác nhau cho từng lớp

| Kết luận cần kiểm | Bằng chứng đủ mạnh trong phạm vi cụ thể | Bằng chứng chưa đủ |
| --- | --- | --- |
| DNS đã phân giải | Query/response + actual chosen IP hoặc app resolver trace | `nslookup` từ laptop sau sự cố |
| TCP connect refused | SYN→RST/ACK, stack frame connect, peer/source | HTTP 503 hoặc screenshot browser |
| TCP connect timed out | SYN retrans, timeout config, route/flow visibility | Một phép `ping` mất gói |
| TCP established | SYN/SYN-ACK/ACK hoặc socket state/log xác nhận | Chỉ DNS A record |
| Read timeout | Client timing ở read + server/proxy request timeline | Chỉ HTTP 504 từ proxy |
| TCP connection reset | RST ở đúng flow + Java socket exception, hướng reset | `HTTP/2 RST_STREAM` đơn lẻ |
| TLS certificate hợp lệ | Hostname/SNI + chain/trust verified theo client | TCP/443 PASS |
| HTTP responder hoạt động | Response status/headers/request ID | TLS handshake hoàn tất |
| Backend nhận request | Backend access/trace/correlation + request time | Client đã gửi TCP ACK |
| API được phép | Identity cụ thể + operation 2xx/expected result | Một HTTP 200 của health check khác |

### 17.1. Một flow gồm nhiều giai đoạn

~~~mermaid
sequenceDiagram
  participant APP as Java client
  participant DNS as Resolver
  participant GW as Gateway
  participant S as Backend
  APP->>DNS: A payments.internal.example
  DNS-->>APP: A 10.20.10.7
  APP->>GW: TCP SYN
  GW-->>APP: SYN/ACK
  APP->>GW: ACK + TLS handshake
  APP->>GW: HTTP request RQ-71
  GW->>S: Upstream request U9 (TCP khác)
  Note over S: Chờ DB connection pool
  GW-->>APP: HTTP 504 upstream timeout
  S-->>GW: Response muộn / client đã hủy
~~~

Ví dụ này cho thấy **HTTP 504 từ gateway không phải Java TCP connect timeout** và “server xử lý chậm” cần server logs để chứng minh. Một người review có thể đối chiếu theo `RQ-71/U9`, mốc UTC/clock skew, và biết rằng `F1` (client→gateway) **không giống** `F2` (gateway→backend).

### 17.2. Kết luận giới hạn theo phép đo

Khi `curl` trả `HTTP 200` từ gateway, chỉ có thể nói “operation/endpoint **được phép thử** đã cho kết quả 200 từ đường đang dùng”; nếu client dùng `HTTPS_PROXY` hoặc cache, chưa chứng minh direct private route tới origin. Khi `openssl s_client` verify hostname thành công, chứng minh **TLS identity trong trust context đó**, không chứng minh authorization của tất cả API actions.

## 18. Cloud và Kubernetes: lưu resource identity, không chỉ tên hiển thị

Với hệ thống hiện đại, một tên `payments` có thể tương ứng nhiều Pods/Service/Ingress/Gateway/Endpoints theo thời điểm. Địa chỉ IP hoặc Pod name cũng có thể tái sử dụng. Hồ sơ cần giữ **identity ổn định trong khoảng sự cố**:

- Kubernetes: cluster/context, namespace, **Pod UID**, node, container/image digest, deployment revision, labels, Service `spec.ports`, EndpointSlice readiness và NetworkPolicy/CNI version.
- Cloud: account/subscription/project, region/AZ, VPC/VNet/subnet, NIC/ENI, load balancer listener/target group, route table/policy **resource ID/version**, security policy/flow log scope.
- DNS: private zone/link/Resolver forwarding rules và lúc query của client.
- Proxy/mesh: gateway instance ID, listener/cluster/upstream endpoints, routing policy/revision, mTLS/authorization state.
- CI/CD: deployment/change ID, image digest, rollout start/end, có/không rollback; không chỉ ghi “deploy lúc gần lỗi”.

### 18.1. Lệnh đọc inventory Kubernetes khi được cấp quyền

~~~bash
kubectl config current-context
kubectl get pods -n checkout -o wide --show-labels
kubectl get pod checkout-api-1 -n checkout -o json
kubectl get svc payments -n payments -o yaml
kubectl get endpointslices -n payments \
  -l kubernetes.io/service-name=payments -o yaml
kubectl get networkpolicy -n checkout -o yaml
kubectl get networkpolicy -n payments -o yaml
~~~

**Hãy redaction metadata trước khi chia sẻ**; `-o json/yaml` có thể chứa environment values, annotations và service-account references nhạy cảm. Commands chỉ đọc trạng thái hiện tại, **không tái tạo chắc chắn state quá khứ**. Nếu Pod bị recreate, phải lấy audit/deployment events hoặc resource snapshots từ trước khi thay đổi. Không truy cập secrets/credentials chỉ để chứng minh Pod UID.

### 18.2. Log container có thể mất sau restart

~~~bash
# Đọc trong phạm vi đúng Pod/container:
kubectl logs -n checkout pod/checkout-api-1 -c app \
  --since=20m --timestamps

# Nếu container vừa restart và nền tảng còn previous logs:
kubectl logs -n checkout pod/checkout-api-1 -c app \
  --previous --since=20m --timestamps
~~~

`--previous` chỉ có ý nghĩa nếu container previous logs còn theo kubelet/runtime retention; không có output không chứng minh container chưa từng lỗi. Thời điểm ingress log collector nhận records có thể trễ so với log của container.

### 18.3. Cloud flow logs và permission context

Trong AWS VPC Flow Logs, Azure network/flow telemetry hoặc Google Cloud VPC Flow Logs, độ phủ, sampling và field semantics khác nhau theo loại network interface/subnet/resource và cấu hình tổ chức. Để người review kiểm được:

1. Ghi **log product/config version, resource scope, aggregation interval, sampling**, action/reason field và log retention.
2. Ghi cloud resource ID theo **đúng account/project/subscription/region**.
3. Giữ **pre-NAT/post-NAT tuple** khi nguồn log có field đó.
4. So flow time window với PCAP, tránh suy 1 dòng aggregated flow = 1 HTTP request.
5. Không bật logging trên toàn VPC/VNet chỉ để bổ sung bằng chứng nếu chưa được phép; có thể tốn chi phí, tăng dữ liệu nhạy cảm và tải quan sát.

Một `ACCEPT` tại lớp SG/VPC không chứng minh service process chấp nhận TCP hoặc TLS; một `REJECT` cần xác định **rule/hop/tuple** trước khi quy trách nhiệm.

## 19. Ma trận Claim–Evidence–Counterevidence–Confidence

Mỗi kết luận nên được lưu thành một **đơn vị lập luận**. Cấu trúc đề xuất:

~~~text
Claim ID:
Kết luận diễn đạt hẹp, có nguồn, thời gian và điều kiện:
Độ chắc chắn: OBSERVED / SUPPORTED / PLAUSIBLE / UNVERIFIED
Evidence IDs (nguyên bản):
Derived evidence IDs (bộ lọc/công thức):
Counter-evidence hoặc giả thuyết trái chiều:
Điều kiện để claim sai (falsifier):
Những phép thử đã thực hiện và kết quả:
Những phần chưa có nguồn/giới hạn coverage:
Người đưa ra, thời điểm, người review:
Đường dẫn tái kiểm tra từ raw và expected outcome:
~~~

### 19.1. Ma trận ví dụ cho incident TCP timeout

| Claim | Dữ kiện ủng hộ | Phản chứng/giới hạn | Confidence | Test tiếp theo |
| --- | --- | --- | --- | --- |
| CL-01: DNS client trả `10.42.7.12` trong cửa sổ lỗi | E-001 DNS client query, E-002 app chosen IP | Query riêng có thể không phản ánh JVM cache nếu E-002 thiếu | SUPPORTED | So connection log |
| CL-02: Client không hoàn tất TCP connect | E-014 SYN retrans, E-016 Java connect timeout | PCAP chỉ một interface, có drops? | OBSERVED tại source | Server-side capture |
| CL-03: Firewall R-24 chặn exact flow | E-017 matched DENY với tuple/time, policy revision | NAT mapping thiếu thì correlation yếu | SUPPORTED hoặc PLAUSIBLE | Xác minh NAT map/policy owner |
| CL-04: Backend chậm làm client read timeout | App/server logs request ID, backend DB metrics | Phải chứng minh TCP/TLS trước đó đã xong | PLAUSIBLE trước khi ghép logs | Backend timeline |
| CL-05: Sau change, client canary PASS 100/100 | E-090 post-change test, E-091 flow allow | Không chứng minh mọi region/giờ cao điểm | OBSERVED cho canary | Theo dõi đa nguồn và negative tests |

Một claim có thể **bị hạ mức chắc chắn** khi tìm thấy dữ liệu mới. Hồ sơ tốt lưu điều chỉnh này cùng lý do; không xóa claim sai trong bản lịch sử để tạo cảm giác nhóm điều tra “chưa từng nhầm”.

### 19.2. Phân biệt mức chắc chắn với mức nghiêm trọng

“`PLAUSIBLE`” không có nghĩa “ít nghiêm trọng”, còn “`OBSERVED`” không có nghĩa “root cause đã biết”. Ví dụ `OBSERVED: 504 tăng` có thể là sự cố nghiêm trọng, nhưng nguyên nhân `firewall rule` còn `UNVERIFIED`. **Severity (tác động)** và **confidence (sự chắc chắn của lập luận)** phải là hai field khác nhau.

## 20. Phản chứng và giả thuyết cạnh tranh: bắt buộc phải ghi

Tổ chức hồ sơ chỉ chứa dữ kiện ủng hộ một nguyên nhân dễ dẫn đến **confirmation bias**. Với kết luận “lỗi do DNS”, hãy hỏi:

- Nếu DNS thật sai, **IP mà ứng dụng kết nối** có khác expected ngay tại thời điểm lỗi không?
- Nếu DNS sai, phép **pin IP giữ Host/SNI** (trong lab được phép) có khôi phục TCP/TLS/HTTP không?
- Nếu Java DNS cache cũ, **OS resolver query bây giờ** có đủ mô tả cache trước đó không?
- Nếu tuyến trả lời bị chặn, có SYN/ACK phía server nhưng mất phía client?
- Nếu gateway gửi HTTP 504, tại sao lại gọi DNS là root cause khi TCP/TLS có thể đã hoàn tất?

**Phản chứng tốt có khả năng làm bạn bỏ giả thuyết yêu thích**, không chỉ là phép thử vốn luôn trả PASS.

### 20.1. Bảng loại trừ từng lớp

| Giả thuyết | Kỳ vọng nếu đúng | Dữ kiện làm yếu/bác bỏ |
| --- | --- | --- |
| DNS trả sai IP | Chosen IP sai hoặc không resolve ở thời điểm request | App chosen IP đúng và DNS query/trace khớp |
| Route/firewall DROP SYN | Client SYN retrans, không nhận SYN/ACK | Client ghi SYN/SYN-ACK/ACK và TLS thành công |
| Server không listen | SYN→RST/refused tại correct backend | Server listener active đúng IP:port và connect established cùng thời gian |
| TLS certificate lỗi | SSLHandshakeException/verify fail, TLS alert | TLS verified bằng đúng hostname/SNI trong cùng request |
| Backend queue/DB chậm | Request nhận ở server, response vượt deadline | Server đã trả response sớm, client không nhận bytes |
| LB idle timeout gây reset | Reset đầu tiên sau idle, pooled socket reuse, LB log close | Reset cả new connections ngay sau TCP connect, idle policy không khớp |
| Proxy/NAT đổi peer | Client tuple khác backend tuple, proxy correlation | End-to-end direct connection đã chứng minh không proxy |

### 20.2. Một thay đổi gần thời gian incident không tự là root cause

~~~text
09:10:00  Deploy v17
09:14:00  Error rate tăng
09:20:00  Rollback v16
09:21:00  Error rate giảm
~~~

Đây là **quan hệ thời gian** đáng điều tra, chưa tự đủ chứng minh code v17 là root cause. Có thể đồng thời có thay firewall/DB failover, cache TTL, traffic shift, metric label changes. Muốn nâng mức chắc chắn:

1. Xác định **thay đổi cụ thể** trong v17 liên quan network path.
2. Có **bằng chứng về cơ chế** (ví dụ targetPort v17 đổi, EndpointSlice rỗng, client SYN→RST).
3. Đối chiếu **cùng cohort** trước/sau với sai số, baseline, sample size.
4. Nếu được phép, dùng **canary có kiểm soát** để quan sát kết quả và negative tests.

Rollback cải thiện là bằng chứng có giá trị, nhưng vẫn cần ghi **các yếu tố gây nhiễu** trước khi tuyên bố cơ chế chính xác.

## 21. Timeline có kiểm chứng: sự kiện nguồn, offset và chuỗi nhân quả

Xây timeline gồm **các event có ID** thay vì chỉ liệt kê câu văn:

| Event ID | Event time UTC đã hiệu chỉnh | Nguồn | Artifact | Giai đoạn | Giới hạn |
| --- | --- | --- | --- | --- | --- |
| T-001 | 09:14:19.780 ±30ms | Client DNS | E-001 | DNS response A private | Query riêng hoặc app query? |
| T-002 | 09:14:20.010 ±15ms | Client PCAP | E-014 | TCP SYN phát | Client-only capture |
| T-003 | 09:14:20.035 ±25ms | Firewall flow log | E-017 | DENY matched tuple | Aggregation? NAT mapping? |
| T-004 | 09:14:21.010 ±15ms | Client PCAP | E-014 | SYN retrans | TCP retry interval |
| T-005 | 09:14:23.015 ±30ms | Java log | E-016 | Connect timed out | 3s deadline, request ID |
| T-006 | 09:15:11.000 ±50ms | Change management | E-061 | Rule rollback approved | Không tự chứng minh network effect |
| T-007 | 09:15:20.000 ±30ms | Client/flow logs | E-090 | TCP/HTTPS canary PASS | Một source và test window |

Mọi timestamp trong bảng là **dữ liệu mô phỏng**. Nếu uncertainty ranges overlap, không suy thứ tự tuyệt đối chỉ từ event time; dùng TCP causality, request ID và log event semantics.

### 21.1. Sequence mô phỏng và điểm gắn evidence

~~~mermaid
sequenceDiagram
  participant App as App JVM
  participant DNS as Internal DNS
  participant FW as Hub Firewall
  participant S as Service
  Note over App,S: Window 09:14:18–09:14:27 UTC
  App->>DNS: Resolve payments (E-001)
  DNS-->>App: A 10.42.7.12 (E-001)
  App->>FW: TCP SYN to 10.42.7.12:443 (E-014)
  Note over FW: Rule R-24 DENY (E-017)
  App->>FW: SYN retrans (E-014)
  Note over App: Connect timed out (E-016)
  Note over FW: Approved policy correction (E-061)
  App->>FW: Fresh TCP SYN (E-090)
  FW->>S: Forward allowed flow (E-091)
  S-->>App: TLS/HTTP response (E-092)
~~~

Sơ đồ mô tả **kết luận được giả định từ các evidence IDs**; nếu không thực sự có E-017 matched DENY, phải sửa sơ đồ thành “unknown drop point”, không vẽ firewall như thủ phạm chắc chắn.

### 21.2. Cách tái kiểm tra timeline

Người review cần có:

1. Bảng offset/uncertainty của từng nguồn.
2. Raw event timestamps và **field được dùng** (`event_time` hay `ingest_time`).
3. Rule chuyển timezone + offset và ý nghĩa của dấu `+/-`.
4. Correlation keys/joins: request ID, flow tuple, NAT mapping, packet sequence.
5. Cách xử lý missing events và delayed ingestion.
6. **Expected event ordering** chỉ ở những quan hệ có causal proof.

Nếu không cung cấp phần này, timeline chỉ là **hình minh họa** do analyst sắp xếp, chưa đủ để người khác chứng minh lại trình tự.

## 22. Chất lượng và độ phủ của dữ liệu: xác định blind spots trước khi kết luận

Một hồ sơ đủ dài vẫn có thể sai nếu các nguồn thu thập có **lỗ hổng hệ thống**:

- **Metrics sampling:** downsampling của time series theo retention làm mất spikes vài giây; bước 60s có thể che lỗi 3s.
- **Trace sampling:** chỉ một phần requests có spans, trace của errors có thể bị ưu tiên/không đều.
- **Log drop:** agent queue bị đầy hoặc application rate limiting, nên “không có log” không đáng tin.
- **PCAP packet loss:** capture system drop, BPF filter hẹp, offloads hoặc điểm đo sai network namespace.
- **Cloud control plane vs data plane:** một rule `ALLOW` trong policy snapshot chưa chứng minh dataplane tại giây lỗi đã áp revision đó.
- **Clock skew:** event ingestion trễ hoặc đồng hồ lệch khiến các events bị sắp sai.
- **Snapshot race:** Kubernetes Pod, DNS record, route, LB target có thể thay khi thu từ các nguồn khác nhau.
- **Health check vs real transaction:** `GET /health` 200 không chứng minh `POST /checkout` hoặc SQL write đúng quyền/đúng backend.
- **Bias do chỉ chọn ca lỗi:** chỉ lưu failed requests mà không có healthy controls làm khó tìm ranh giới ảnh hưởng.

### 22.1. Ghi coverage có tính định lượng

~~~text
Window UTC: 09:14:00–09:15:00
Gateway HTTP attempts:  420 (metric)
Gateway access log rows: 419 (unexplained missing row)
Client structured logs:  380 (client sampling policy unknown)
Traces sampled:           45 (head sampling configured 10%)
Client PCAP:               12 attempts từ một Pod
Server PCAP:                0 (không được cấp quyền capture)
Flow logs:                 60-second aggregation

Confidence notes:
  Phạm vi toàn cụm: metrics hỗ trợ xu hướng, không phân tích từng flow.
  Request rq-8d2: log+PCAP chỉ ở một Pod.
  Không có server PCAP => chưa thể khẳng định gói nào đến backend.
~~~

“0 server PCAP” nghĩa **không thu được PCAP**, không phải “0 packets ở server”! Trong hồ sơ, phân biệt **MISSING_DATA**, **ZERO_OBSERVED** và **NOT_APPLICABLE** để tránh báo cáo sai.

### 22.2. Source quality checklist

| Câu hỏi | Kỳ vọng ghi |
| --- | --- |
| Có nguồn gốc/owner rõ? | Emitter, account/cluster và permission scope |
| Thời gian có đáng tin? | UTC, clock offset, uncertainty, event vs ingest |
| Dữ liệu đủ window? | Start/end, gaps, backfill, retention, drop |
| Có sampling/filtering? | Rate/policy và packet capture filter |
| Có cùng request/flow? | Trace/request IDs, NAT tuple, retry attempt |
| Có dữ liệu đối chứng? | Healthy cohort, trước/sau change |
| Có bản raw/snapshot? | Hash, source version, access control |
| Người khác đọc được? | Tool version, exact query, runbook, quyền |

## 23. Bảo mật và quyền riêng tư khi xây hồ sơ

“Thu càng nhiều càng tốt” **không** phải một nguyên tắc đúng của observability. PCAP, DNS logs và HTTP traces có thể chứa **PII, access tokens, cookie, database identifiers, khách hàng và tên miền nội bộ**. Một hồ sơ có thể kiểm tra được phải **đủ chứng cứ** nhưng vẫn tuân thủ least privilege, data minimization và retention policy.

### 23.1. Phân lớp dữ liệu

| Loại dữ liệu | Rủi ro khi chia sẻ | Hành động khuyến nghị |
| --- | --- | --- |
| HTTP Authorization/Cookie, API keys, SAS URLs | Lộ quyền truy cập | Không thu nếu không cần; redact/không xuất khỏi vault |
| Raw TLS/HTTP request payload | PII, credentials, giao dịch | Snaplen/filter ngắn, không decrypt theo mặc định |
| DNS query names | Tên service/user/project nội bộ | Giới hạn FQDN/time window, pseudonymize khi chia sẻ |
| Source IP/POD UID/hostname | Mapping topology/tenant/user | Role-based access, pseudonymize nhưng giữ mapping có bảo vệ |
| Trace/request IDs | Liên kết nhiều hệ thống và người dùng | Hạn chế scope, retention phù hợp |
| Firewall rules/resource IDs | Kiến trúc và control paths nhạy cảm | Chia sẻ theo need-to-know |
| Secret-bearing env/Java system properties | Credential leak nghiêm trọng | **Không dump nguyên trạng** vào ticket |

**Không lấy `kubectl get secret -o yaml` hoặc toàn bộ environment chỉ để có “đủ evidence”.** Thường chỉ cần tên/phiên bản policy, rule ID, configured endpoint, exit code và thời gian.

### 23.2. Raw vault và reviewer view tách nhau

~~~text
Restricted raw vault:
  Raw PCAP, full logs, resource IDs và trace links
  Chỉ người được cấp quyền có thể mở, audit access.

Reviewer dataset:
  Filtered packets/logs, sanitized identities,
  provenance + IDs + transformation/version.

Public/management summary:
  Impact, cause confidence, time range, remediation,
  không kèm tokens, internal IPs hay network secrets.
~~~

Một **bản redacted** vẫn có thể tái kiểm tra **nếu dữ kiện cần so vẫn còn**: timestamp/sequence, HTTP status, tương quan giữa cùng identity, flow direction, rule action. Nếu redact toàn bộ IP và port thành `[REDACTED]`, reviewer khó phân biệt flow; nên dùng **pseudonyms ổn định** như `SRC-A`, `DST-PE-1`, có mapping giữ trong vault.

### 23.3. Redaction có tính xác định và những bẫy

- Pseudonymize source IP **nhất quán trong một scope** để correlation vẫn dùng được.
- Ghi transformation/version và bản derived digest; đừng sửa raw.
- Không hash trần các trường có không gian nhỏ (IP/user IDs) rồi coi là ẩn danh hoàn toàn; có nguy cơ **dictionary/reidentification**. Nếu cần ổn định, dùng keyed mapping/HMAC do security owner quản lý, với key **không nằm trong tài liệu**.
- Giữ timestamp precision đủ để correlate nhưng hạn chế khả năng nhận diện cá nhân theo policy.
- Nếu reviewer không có quyền raw, ghi **“verification limited to redacted data”** và tên người/nhóm có thể xác minh raw khi được phê duyệt.
- Giữ audit logs khi có yêu cầu forensics, nhưng không tự nâng cấp incident thường thành thu thập dữ liệu giám sát người dùng hàng loạt.

## 24. Cấu trúc hồ sơ gợi ý: dễ tìm raw, query và kết luận

Ví dụ cấu trúc logic **nếu tổ chức có kho hồ sơ**:

~~~text
INC-247/
├── 00-index.md
├── 01-scope-and-impact.md
├── 02-timeline.csv
├── 03-claims-and-hypotheses.md
├── 04-artifact-registry.yml
├── 05-analysis-methods/
│   ├── log-query-text.txt
│   ├── promql-query-text.txt
│   └── pcap-display-filters.txt
├── raw-restricted/
│   ├── E-001-dns.txt
│   ├── E-014-client.pcapng
│   ├── E-017-firewall-log.json
│   └── E-020-proxy-log.json
├── derived-sanitized/
│   ├── E-014-D1-packets.csv
│   └── E-017-D1-flow-summary.csv
├── 06-validation-before-after.md
├── 07-security-and-retention.md
└── 08-review-and-handoff.md
~~~

**Cây trên chỉ để minh họa cách tổ chức hồ sơ trong bài học**, không phải chỉ dẫn tạo những file này trong thư mục module. Trong bước worker hiện tại **chỉ có đúng một Markdown được viết và YAML status được cập nhật**; các artifact mẫu là code fences minh họa.

### 24.1. Một manifest có thể tái kiểm tra

~~~yaml
incident_id: INC-247
language: vi
time_basis: UTC
analysis_revision: "3"
analysis_author: "network-oncall"
analysis_last_updated_utc: "2026-12-08T11:00:00Z"
data_window_utc:
  start: "2026-12-08T09:10:00Z"
  end: "2026-12-08T09:30:00Z"
clock_assumptions:
  app: "source fast by 120ms ±20ms"
  proxy: "source slow by 80ms ±25ms"
artifacts:
  - id: E-014
    type: pcap
    origin: "checkout pod UID ...; interface eth0"
    raw_location: "incident://INC-247/raw/E-014"
    sha256: "<64-hex-digest>"
    captured_utc: "2026-12-08T09:14:18Z/2026-12-08T09:14:32Z"
    capture_filter: "host 10.42.7.12 and tcp port 443"
    caveat: "client capture only; snaplen=160"
  - id: E-017
    type: firewall_decision
    origin: "fw-hub-2 policy revision 17"
    source_snapshot: "incident://INC-247/raw/E-017"
    query_id: "q-2026-12-08-017"
    caveat: "aggregated logs; NAT mapping separately verified"
claims:
  - id: CL-02
    statement: "TCP connect to 10.42.7.12:443 did not complete"
    evidence_ids: [E-014]
    confidence: observed_at_client
  - id: CL-03
    statement: "R-24 denied the correlated attempt at fw-hub-2"
    evidence_ids: [E-014, E-017]
    confidence: supported
limitations:
  - "server-side capture unavailable"
  - "validation covers source checkout zone-b only"
~~~

**Điểm kiểm manifest:** nó không chỉ liệt kê file, mà mô tả **mối quan hệ giữa file và claim**. Dữ liệu `sha256: "<64-hex-digest>"` chỉ để minh họa; manifest thật phải ghi digest đủ 64 hex chars và reference tới vault có version/permission phù hợp. Nếu không có raw PCAP do policy, thể hiện rõ “raw unavailable” và giới hạn việc kiểm tra.

### 24.2. Tổ chức index theo câu hỏi người nhận

`00-index` nên trả lời trong 60 giây:

1. **Incident là gì?** Ảnh hưởng, mốc UTC, nguồn/đích, primary symptom.
2. **Kết luận hiện tại?** Claim IDs, confidence, decision owner và phần không chắc.
3. **Raw ở đâu?** Evidence registry, quyền và retention expiration.
4. **Làm sao tái kiểm?** Link recipe/query/filter cho từng claim.
5. **Những gì đã thay đổi?** Change ID, before/after test, rollback plan.
6. **Việc còn phải làm?** Hypothesis chưa loại, telemetry cần bổ sung, review status.

## 25. Recipe tái phân tích: đầu vào, lệnh, cách diễn giải, kết quả kỳ vọng

Một **recipe** là hướng dẫn cụ thể để reviewer làm lại **analysis trên raw**, không phải chỉ chạy lặp một `ping` ngẫu nhiên. Nó nên có:

~~~text
Recipe ID: RV-CL-02
Mục đích: kiểm claim "TCP SYN không nhận SYN/ACK ở source"
Prerequisites: quyền đọc raw E-014, tcpdump/tshark version phù hợp
Input: E-014 raw PCAP (digest đầy đủ), E-016 Java connect-timeout log
Time range: 09:14:18–09:14:32 UTC, clock offset +20ms ±10ms
Flow: TCP 10.20.2.15:52144 → 10.42.7.12:443
Exact filter: ip.src==... && tcp.dstport==443 (với Wireshark)
Method:
  1. Verify SHA-256 raw digest vs registry.
  2. Apply filter, inspect SYN, SYN/ACK, RST, retransmissions.
  3. Check frame numbers/pcap packet drops/capture interface.
  4. Correlate E-016 attempt#2 and timeout 3s.
Expected observed outcome:
  SYN at 09:14:20.010, retrans at 09:14:21.010,
  no SYN/ACK in E-014 client capture during window.
Failure to reproduce:
  Stop, note mismatch/version/filters and amend claim;
  do not overwrite original PCAP or quietly change time window.
Limit:
  Cannot by itself establish which device dropped the packet.
~~~

### 25.1. Recipe đọc HTTP 504 từ logs

~~~text
Recipe ID: RV-CL-07
Input: E-021 gateway access log snapshot + E-022 backend trace
Filters:
  request_id=rq-8d2, attempt=2, UTC [09:14:18,09:14:25]
Fields:
  upstream_response_time, downstream_status, response_origin,
  backend_span_start/end, proxy_instance, request_id
Expected:
  Gateway returned downstream status=504,
  upstream deadline at 09:14:22.000Z;
  backend span still processing at that point.
Conclusion supported:
  HTTP gateway upstream timeout, not JVM TCP connect failure.
Limit:
  Backend reason (DB/CPU/queue) requires separate evidence.
~~~

Không chạy `kubectl logs`, `tshark` hoặc query live bằng một bộ lọc mơ hồ rồi thay kết quả cũ. Recipe phải **nói rõ version/snapshot/time field**, vì data search thay đổi theo retention/backfill.

### 25.2. Re-analysis không đồng nghĩa replay production traffic

**Re-analysis:** đọc file/log/metric snapshot, chạy lại filter và tính toán — thường an toàn hơn.

**Reproduction:** tạo request/probe mới hoặc bật lại cấu hình cũ để tái hiện lỗi — có thể ảnh hưởng hệ thống và bảo mật. Chỉ làm khi có **ủy quyền, giới hạn QPS, test identity, cleanup và rollback**. Với POST, database writes, payment/order operations, phải dùng idempotency test data hoặc test environment; **không replay payload production**.

## 26. Quy trình review độc lập: người khác phải kiểm lại điều gì?

Một reviewer không nên chỉ xác nhận “file tồn tại”. Review chia thành **5 lớp**:

| Lớp kiểm | Câu hỏi | PASS khi nào? |
| --- | --- | --- |
| **Completeness** | Có scope, timeline, evidence index, claims, alternatives, gaps? | Không thiếu mốc/nguồn quan trọng được viện dẫn |
| **Integrity** | Raw digest có khớp, version/retention/access rõ? | Bản được dùng đúng raw artifact/version |
| **Correlation** | Cùng request/attempt/flow sau NAT và clock correction? | Có khóa/bridge/uncertainty rõ, không tự ghép dựa timestamp |
| **Inference** | Claim có thật sự theo từ evidence, có phản chứng? | Kết luận diễn đạt vừa phạm vi và không bỏ qua competing causes |
| **Re-analysis** | Có chạy lại query/filter theo recipe và ra kết quả? | Expected observations tái hiện hoặc sai khác được ghi nhận |

Nếu một phần FAIL, hồ sơ có thể được trả về trạng thái **REVIEW_REQUIRED**/`PARTIAL`, không nên xóa bằng chứng cũ hoặc nâng confidence để báo đóng ticket nhanh.

### 26.1. Bảng ký nhận có phạm vi

~~~text
Reviewer:
Review UTC:
Artifact versions reviewed:
Claims reviewed: CL-01, CL-02, CL-03
Hash integrity: PASS / FAIL / NOT_AVAILABLE
Timeline uncertainty documented: PASS / PARTIAL / FAIL
Re-analysis recipe results: PASS / DIFFERENT / NOT_POSSIBLE
Counter-evidence considered: YES / NO
Conclusions accepted:
Conclusions requiring narrower wording:
Missing raw/log permissions or retention blockers:
Next review owner and due date:
~~~

Không biến `PASS` thành “không còn rủi ro”; nó nghĩa **đã đạt tiêu chí review được định nghĩa** cho data và claims đó. Một claim hợp lệ hôm nay vẫn có thể được cập nhật khi có telemetry mới.

### 26.2. Sửa kết luận mà vẫn bảo toàn lịch sử

Ví dụ:

~~~text
Revision 1:
  CL-03 = "Firewall chặn SYN"; confidence PLAUSIBLE
  Evidence E-014 client PCAP only.

Revision 2:
  E-017 firewall log: action ALLOW cho exact flow.
  CL-03 marked RETRACTED; reason: contradicted by E-017.
  New CL-08 = "SYN/ACK có thể bị mất trên return path";
  confidence PLAUSIBLE; server PCAP pending.

Revision 3:
  E-041 server PCAP shows SYN/ACK sent, client does not see reply.
  CL-08 confidence SUPPORTED for this flow/window.
~~~

**Không chỉnh thẳng revision 1 thành revision 3 mà không log thay đổi**, vì người đọc cần biết vì sao quy trình điều tra chuyển hướng. Hồ sơ kiểm chứng được cả **quá trình sửa sai**.

## 27. Ca điển hình: từ HTTP 504 đến kết luận có thể tái kiểm tra

Giả sử production có kiến trúc:

~~~text
checkout JVM client
  → gateway/proxy
  → payments backend (Kubernetes Service)
  → database pool

URL: https://payments.internal.example:8443/charge
Hiện tượng: ~7% request attempts lỗi 504 ở zone-b sau deploy.
Không tự tái gửi POST trên production: charge là operation có side effect.
~~~

### 27.1. Những phán đoán ban đầu

| Giả thuyết | Lý do được nêu | Tình trạng trước kiểm |
| --- | --- | --- |
| H1: DNS sai | Sau deploy có đổi EndpointSlice | PLAUSIBLE, chưa có chosen IP ở request lỗi |
| H2: firewall drop TCP | Một vài client báo timeout | PLAUSIBLE, chưa biết connect vs read |
| H3: TLS lỗi | HTTPS dùng certificate mới | PLAUSIBLE, chưa có handshake log |
| H4: gateway upstream timeout | Có HTTP 504 trong access log | SUPPORTED về **symptom**, backend cause chưa biết |
| H5: backend DB pool chờ lâu | Metrics pending của DB pool tăng | PLAUSIBLE về nguyên nhân |

**Việc đầu tiên** là chọn một request ID rõ, ghi **attempt number**, chốt window và thu evidence cho cùng request, thay vì chạy hàng loạt lệnh trên nhiều host mà không gắn khóa.

### 27.2. Evidence registry đã thu (số liệu minh họa)

| ID | Nguồn | Dữ liệu chính | Giới hạn |
| --- | --- | --- | --- |
| E-101 | Java client log | `rq-8d2`, attempt 2, HTTP status 504, elapsed 2.15s | Java log ghi response, không có PCAP client cùng request |
| E-102 | DNS connection metadata | chosen upstream gateway IP `10.20.10.7` tại 09:14:20.0Z | Không chứng minh IP backend sau proxy |
| E-103 | Gateway access log | `rq-8d2` downstream=504, upstream timeout=2s | Gateway clock offset cần sửa |
| E-104 | Gateway→backend trace | Upstream request `U9`, backend Pod UID, span 4.5s | Sampling policy phải kiểm |
| E-105 | Backend structured logs | `U9` nhận ngay, chờ DB pool 2.6s, query 1.7s | Timing từ instrumentation đã nêu |
| E-106 | DB pool metrics snapshot | Pending connections tăng trên payments-v17 | Aggregated 10s, không chứng minh riêng U9 nếu thiếu log |
| E-107 | Gateway TCP capture | TCP handshake established, TLS OK ở downstream | PCAP gateway only, không giải mã HTTP |
| E-108 | Change record | Deploy payments-v17 trước window | Temporal association, không tự chứng minh cause |
| E-109 | Canary validation | Sau sửa DB pool behavior, 100/100 sandbox requests PASS | Chỉ sandbox, không cover production tải cao |

Các `E-101`... chỉ là dữ liệu mô phỏng, không có file thật. Với case thật cần lưu **raw digests, queries, tool versions và clock assumptions** theo các mẫu đã giới thiệu.

### 27.3. Ghép timeline với request ID

~~~text
09:14:20.000Z  JVM bắt đầu attempt 2              [E-101]
09:14:20.030Z  DNS/chosen gateway IP 10.20.10.7  [E-102]
09:14:20.080Z  Gateway nhận rq-8d2               [E-103]
09:14:20.100Z  Backend nhận upstream U9          [E-104/E-105]
09:14:20.120Z  Backend bắt đầu chờ DB pool       [E-105]
09:14:22.080Z  Gateway upstream deadline 2s      [E-103]
09:14:22.100Z  JVM nhận HTTP 504                  [E-101]
09:14:22.720Z  Backend lấy được connection DB    [E-105]
09:14:24.420Z  Backend query hoàn tất            [E-105]
09:14:24.600Z  Backend bắt đầu trả response muộn [E-105]
~~~

Để timeline này đáng tin trong thực tế, phải có **offset corrected UTC**, uncertainty và xác nhận E-103 gateway time vs E-105 backend time; các mốc được lựa chọn để giải thích, không phải packet timestamps đã quan sát trong môi trường thật.

### 27.4. Những gì có thể kết luận

**CL-101 — OBSERVED:** JVM đã nhận **HTTP 504 response** từ gateway cho `rq-8d2/attempt2`. Bằng chứng E-101/E-103 có request ID khớp. Đây **không phải** `java.net.ConnectException` của attempt đó.

**CL-102 — SUPPORTED:** Gateway đã nhận request và giao tiếp downstream TCP/TLS được thiết lập cho request đó (E-103/E-107). **Không** có bằng chứng DNS client bị sai ở selected gateway IP. Chưa thể nói không hề có lỗi DNS ở requests khác.

**CL-103 — SUPPORTED:** Trong upstream request `U9`, backend có thời gian chờ DB pool dài hơn deadline 2s của gateway (E-104/E-105/E-106). Đây là cơ chế phù hợp làm gateway trả 504. Nếu E-105 chỉ log ước lượng, cần giữ cách diễn đạt tương ứng.

**CL-104 — PLAUSIBLE:** Deploy v17 làm tăng DB pool wait. Có tương quan thời gian E-108/E-106, nhưng muốn nâng confidence cần chứng minh code/config change làm tăng pool contention và loại trừ traffic shift/DB incident.

**KHÔNG ĐƯỢC KẾT LUẬN:** “DNS không bao giờ lỗi”, “firewall toàn cụm khỏe”, “DB là nguyên nhân duy nhất của tất cả HTTP 504”, “rollback v17 chứng minh 100% root cause” từ bộ dữ liệu này.

### 27.5. Reviewer tái kiểm tra ra sao?

1. Xác minh E-101/E-103 cùng `rq-8d2` và `attempt2`, không phải hai requests trùng URL.
2. Đọc raw gateway log source E-103; kiểm HTTP status 504 là **gateway-generated**, không phải backend-generated.
3. Dùng mapping `U9` sang E-104/E-105; xem backend nhận request **trước** gateway deadline theo UTC corrected và uncertainty.
4. Tính lại DB pool wait và query duration từ raw spans/logs; không lấy số tròn trong summary.
5. Đối chiếu E-106 metrics xem trend có hỗ trợ queue pressure, nhưng không làm proof cho từng request nếu bucket 10s.
6. Đọc E-107 xác nhận TCP/TLS downstream, kiểm capture completeness/snaplen và proxy termination.
7. Trình bày H1/H2/H3 đã bị yếu đi **cho request này**, không gọi bác bỏ toàn hệ thống.
8. Đọc validation E-109 với identity, endpoint, QPS và limitation; nếu chỉ sandbox, ghi “canary PASS” chứ không ghi “production fixed”.

Đây là **một báo cáo có thể kiểm lại lập luận**, không chỉ là chồng log hoặc một screenshot màu xanh.

## 28. Sáu tình huống khác về bằng chứng dễ bị hiểu sai

### Tình huống A — Route thay nhưng ảnh dashboard vẫn “xanh”

Network team thay route table lúc 10:00 UTC; dashboard 5-minute average latency vẫn đẹp, nhưng 15 giây đầu có TCP connect failures. **Không có lỗi trên biểu đồ 5m** không chứng minh route change không tác động: cần query step 5–15s (nếu raw metric retention hỗ trợ), connection-level logs và request ID trong cửa sổ chính xác; tránh bịa granularity mà metric không có.

### Tình huống B — DNS hiện giờ đúng, JVM lúc lỗi dùng IP cũ

`dig` lúc 10:30 trả A=10.10.1.20, incident 10:00 Java client có chosen IP=10.10.1.21 từ cached answer và refused. **Kết luận “DNS đúng cả lúc lỗi” là không có cơ sở** nếu chỉ dùng `dig` sau đó. Hồ sơ phải giữ E-actual-choice và DNS/history/cache TTL.

### Tình huống C — PCAP phía client thấy RST, nhưng do proxy

Client mở TCP tới `proxy:3128`, proxy tạo upstream flow riêng. PCAP client thấy RST từ proxy tuple sau 60s idle; server backend không có RST của client tuple. **Không gắn reset cho backend app** khi chưa có upstream mapping, proxy close reason và connection pool metadata.

### Tình huống D — Cloud flow log `ACCEPT` nhưng Pod vẫn TCP timeout

VPC log ACCEPT ở một policy layer, nhưng Kubernetes CNI NetworkPolicy drop packet trước hoặc sau điểm đo; hoặc route tới Pod sai/return path thiếu. `ACCEPT` **không đồng nghĩa end-to-end ACK**. Thu CNI verdict/Service metadata/Pod capture nếu được phép và ghi enforcement scope.

### Tình huống E — Hai clocks lệch 500 ms đảo thứ tự giả

Server log “response sent” lúc 09:14:20.100Z, client log “request sent” lúc 09:14:20.300Z. Nếu server clock chậm 600 ms, sau correction server event có thể ở 09:14:20.700Z. Khi uncertainty ±150 ms, cần diễn giải cẩn thận; không kết luận response có trước request chỉ từ raw wall clock.

### Tình huống F — Không có logs backend do ingestion outage

Client/proxy vẫn có request IDs, nhưng collector log queue bị quá tải trong 2 phút. Search backend trả 0 rows. **Trạng thái đúng: MISSING_DATA / ingestion gap**, không phải “backend không nhận request”. Tìm log agent metrics, local logs/snapshots còn giữ hoặc synthetic control traces, tránh tự chế evidence.

### Tình huống G — Một correlation ID bị tái dùng sai

Reverse proxy tái sử dụng/mang tiếp `X-Request-ID` cho nhiều retry hoặc client cố tình gửi ID trùng. Nếu ghép theo ID duy nhất, có thể kéo request thành công vào timeline request lỗi. Thêm **attempt ID, span ID, method/path, clock window, connection ID và server-side trusted ID** để thu hẹp ambiguity.

### Tình huống H — Snapshot config sau change bị gọi là config trước lỗi

Một file `kubectl get svc` thu lúc 10:30 sau khi rollout xong có `targetPort=8443`, rồi analyst suy Service cũng có targetPort này lúc 10:00. Đây là **snapshot race/historical state gap**. Phải lấy audit/deployment revisions, IaC diff hoặc historical config export; nếu không có, ghi `UNVERIFIED_AS_OF_10:00`.

## 29. Thực hành: tự xây bộ hồ sơ và phản biện (24 câu có đáp án)

### 29.1. Bằng chứng gốc và khả năng tái kiểm

**Câu 1.** Vì sao screenshot dashboard “error rate cao” không đủ làm bằng chứng độc lập?

*Đáp án:* Thiếu exact query, source metric, labels, window/evaluation step, denominator, timezone, sampling và raw/snapshot. Bản screenshot có thể minh họa nhưng không cho tái tính tỷ lệ.

**Câu 2.** Có một PCAP `E-014` và hash SHA-256 đúng, có đủ xác nhận PCAP được thu từ đúng Pod không?

*Đáp án:* Chưa. Hash hỗ trợ integrity **sau lúc đã tạo digest đáng tin**, còn provenance đòi source Pod UID/netns/interface, collector/tool/permission, capture metadata và chain of custody.

**Câu 3.** Tại sao filtered PCAP nên có digest khác raw PCAP và phải giữ transform?

*Đáp án:* Filter/redaction tạo bytes khác. Reviewer cần biết bản raw nào, filter nào, version tool nào tạo bản derived; hash derived **không thay thế** hash raw.

**Câu 4.** Nếu raw PCAP bị policy xóa sau 30 ngày, hồ sơ có còn re-analysis đầy đủ sau 40 ngày không?

*Đáp án:* Không đối với các phép đo đòi raw. Ghi retention expiration, derived summaries còn lại, giới hạn re-analysis và cách xin exception hợp lệ nếu cần; không giả định người review còn truy cập raw.

**Câu 5.** Artifact ID `E-024` khác gì tên file `capture-new-final.pcap`?

*Đáp án:* ID là khóa trích dẫn ổn định trong registry/claims dù file được di chuyển hoặc đổi tên; tên file chỉ là gợi ý. Manifest vẫn cần source/hash/version để ID có giá trị.

**Câu 6.** Nếu analyst đổi timezone của logs để vẽ timeline, có cần lưu cả raw timestamp không?

*Đáp án:* Có. Lưu raw time, timezone/offset correction rule, clock uncertainty và normalized time; không chỉnh raw để biến mọi nguồn thành UTC rồi mất dấu lỗi nguồn.

**Câu 7.** Một request ID giống nhau ở client và server chứng minh chắc chắn cùng TCP flow không?

*Đáp án:* Không. Proxy terminate TCP, NAT và retries tạo multiple connections. Cần mapping request/attempt/spans và five-tuples trên từng hop.

**Câu 8.** Chỉ có raw files nhưng không có exact query/filter có đủ “reproducible analysis” chưa?

*Đáp án:* Chưa. Reviewer không biết phải lấy subset nào hoặc dùng công thức gì để ra cùng nhận định; cần recipe input/filter/version/expected output và limitations.

### 29.2. Timeline, nguồn và điều không được kết luận

**Câu 9.** Proxy log ghi 09:14:19.920Z, đồng hồ proxy **chậm 80 ms** so với UTC tham chiếu. Corrected time?

*Đáp án:* `09:14:20.000Z` vì corrected = observed − (−80ms). Phải giữ uncertainty của phép đo offset.

**Câu 10.** Client event at 09:14:20.000 ±100ms, server at 09:14:20.050 ±100ms. Có chứng minh server event sau client?

*Đáp án:* Không chỉ từ wall clock; intervals overlap. Cần request/packet causality, timestamp tin cậy hơn hoặc thứ tự events trong cùng source.

**Câu 11.** Log `ingest_time` muộn 5 giây, có thể gọi mạng client→server RTT 5 giây không?

*Đáp án:* Không. Ingest pipeline delay không phải network RTT; dùng event timestamps/socket timing hoặc PCAP có clock quality.

**Câu 12.** Client capture không thấy SYN/ACK. Kết luận “firewall chặn” đúng chưa?

*Đáp án:* Chưa. Có thể route, server listener, return path, capture filter/packet drops. Muốn xác định firewall cần rule/action/flow decision matched hoặc bằng chứng hai đầu với ranh giới rõ.

**Câu 13.** Firewall flow log ghi `ACCEPT`. Có thể khẳng định HTTP API đã thành công không?

*Đáp án:* Không. ACCEPT ở một network policy layer không chứng minh TCP reply, TLS, HTTP status hoặc application auth.

**Câu 14.** Không có dòng server log trong search index. Có thể kết luận server chưa nhận request không?

*Đáp án:* Không. Cần kiểm coverage, sampling, ingest lag, queue overflow, container restart, index/timezone/permission và server logging semantics; ghi `MISSING_DATA` hoặc `NO_MATCH` có giới hạn.

**Câu 15.** Prometheus counter `http_requests_total` có 420 requests; trace chỉ có 42 spans. Có thể nói 378 requests không đi qua service?

*Đáp án:* Không. Trace sampling 10% có thể là bình thường; phải biết tracing instrumentation/sampling rate, metric source, retries và log completeness.

**Câu 16.** Một request HTTP 504 từ gateway có tự chứng minh JVM `ConnectException` không?

*Đáp án:* Không. Gateway đã gửi HTTP response; client có thể TCP/TLS hoàn tất. Cần phân biệt HTTP status 504 với Java connect/read timeout exception.

### 29.3. Giả thuyết, kiểm chứng và bảo mật

**Câu 17.** Deploy xảy ra 4 phút trước lỗi, rollback giảm lỗi. Có đủ kết luận code change là root cause chính xác không?

*Đáp án:* Có quan hệ thời gian và cải thiện sau rollback nhưng chưa đủ cơ chế. Cần change diff, intermediate network/app evidence, cohort controls và đánh giá confounders.

**Câu 18.** Một claim nên có counter-evidence dù đã có 3 logs ủng hộ không?

*Đáp án:* Có. Ba logs có thể cùng một nguồn/proxy, cùng sampling bias. Cần xem giả thuyết cạnh tranh và dữ liệu có thể bác bỏ kết luận.

**Câu 19.** Dùng SHA-256 của IP nội bộ để chia sẻ có chắc là ẩn danh không?

*Đáp án:* Không. Không gian IP hữu hạn dễ dictionary attack/reidentify. Dùng mapping/pseudonymization có kiểm soát hoặc keyed HMAC của security team nếu cần; không đưa key vào báo cáo.

**Câu 20.** Reviewer không có quyền raw PCAP nhưng có bản đỏ hóa; ghi review PASS toàn phần được không?

*Đáp án:* Chỉ PASS cho các checks có thể thực hiện trên redacted data. Ghi `PARTIAL`/`RAW_ACCESS_REQUIRED` cho integrity/analysis cần raw, và đường escalation tới custodian có quyền.

**Câu 21.** Nếu analyst nhận ra claim firewall DROP bị log `ALLOW` exact flow phản bác, nên làm gì?

*Đáp án:* Giữ revision claim cũ với trạng thái `RETRACTED`, thêm counter-evidence và mở giả thuyết khác (return path, server), không xóa lịch sử hoặc âm thầm sửa.

**Câu 22.** Có nên bật full TLS payload capture trên production cho mọi nhân viên để “chứng minh HTTP 504” không?

*Đáp án:* Không. Nguy cơ lộ secrets/PII, chi phí/overhead và vượt scope. Ưu tiên gateway HTTP access logs với request IDs, response status, timing; capture chỉ giới hạn khi được phê duyệt.

**Câu 23.** Replay `POST /charge` từ production logs để người review tái hiện lỗi là phù hợp?

*Đáp án:* Không nếu có side effects/credentials thật và chưa được ủy quyền. Re-analysis trước; nếu cần reproduction, dùng sandbox/test identity/idempotency và change/safety approval.

**Câu 24.** Kết quả re-analysis khác summary ban đầu. Reviewer nên làm gì?

*Đáp án:* Kiểm digest, query/filter, timezone, tool/schema version, sampling/retention và cách tính; ghi sai khác, đề nghị sửa/retract claim nếu cần. Không chỉnh raw hoặc cố ép output khớp bản tóm tắt.

## 30. Cây quyết định: có đủ bằng chứng để kết luận chưa?

~~~mermaid
flowchart TD
  A["Có một kết luận sự cố mạng cần gửi"] --> B{"Claim có phạm vi<br/>source, dest, UTC, operation?"}
  B -->|"Chưa"| SCOPE["Bổ sung scope, impact, exact request/attempt"]
  B -->|"Có"| C{"Có evidence IDs trỏ tới<br/>raw/query snapshot?"}
  C -->|"Không"| RAW["Tạo registry/provenance, giữ raw nếu còn"]
  C -->|"Có"| D{"Nguồn và thời gian<br/>đáng tin?"}
  D -->|"Không rõ"| CLOCK["Clock offset, time field, sampling, ingestion delay"]
  D -->|"Có"| E{"Correlation có khóa tin cậy<br/>qua DNS/TCP/proxy/NAT?"}
  E -->|"Chỉ time/IP"| WEAK["Hạ confidence; cần request/trace ID và mappings"]
  E -->|"Đã xác minh"| F{"Claim có phản chứng<br/>và giới hạn phép đo?"}
  F -->|"Chưa"| ALT["Viết competing hypotheses và missing evidence"]
  F -->|"Có"| G{"Recipe re-analysis<br/>chạy lại được?"}
  G -->|"Không"| RECIPE["Lưu query/filter, versions, expected outcome"]
  G -->|"Có"| H{"Independent reviewer<br/>đạt tiêu chí?"}
  H -->|"Sai khác"| REVIEW["Ghi review failure, revise/retract claim"]
  H -->|"PASS"| DONE["Công bố claim với confidence và phạm vi hẹp"]
  SCOPE --> C
  RAW --> D
  CLOCK --> E
  WEAK --> F
  ALT --> G
  RECIPE --> H
  REVIEW --> F
~~~

Nếu thiếu dữ liệu gốc do retention/permissions, vẫn có thể kết luận **có giới hạn** khi các nguồn còn lại đủ hỗ trợ, nhưng phải ghi rõ `NOT_REANALYZABLE_FULLY` hoặc mức review partial. **Đừng viết “ROOT_CAUSE_CONFIRMED” nếu người đọc chỉ có một ảnh dashboard và một giả thuyết.**

## 31. Runbook 18 bước để đóng gói hồ sơ bằng chứng

1. **Đặt incident ID và mục tiêu:** ai cần quyết định điều gì; sự cố đang active hay postmortem; xác định thông tin nào cần giữ ngay trước khi hết retention.
2. **Chốt scope:** nguồn, đích, FQDN/IP/port, namespace/account/project, affected cohorts, UTC window và symptoms đo được.
3. **Định nghĩa thuật ngữ:** `attempt` vs logical request, HTTP response vs socket exception, chosen IP vs DNS answer, event vs ingest time, success criteria.
4. **Giữ baseline/healthy control:** cùng loại workload, AZ/region, protocol và mốc thời gian tương đương; không chỉ thu failed samples.
5. **Thu raw artifact đúng quyền:** application/proxy/server logs, metrics snapshots, trace links, DNS/route/config, PCAP/flow records nếu đã được cấp phép. Không thay config chỉ để có log.
6. **Ghi provenance ngay lúc thu:** source ID, collector, method/filter/query, version, start/end UTC, network namespace, sampling, quyền và retention.
7. **Tính digest và gán ID:** SHA-256 cho raw files, object/version references, registry `E-xxx`; tách raw với derived/redacted.
8. **Chốt clock model:** UTC, timezone, source clock offset/uncertainty, event vs ingest time, monotonic durations và thời điểm đo offset.
9. **Chuẩn hóa mà không thay raw:** parse fields, map labels, clock correction và redaction; ghi transformation scripts/version/hash của derived.
10. **Ghép identities:** request/trace IDs, retry attempt, Pod UID, IP/port, DNS transaction, TCP five-tuple và NAT/proxy mappings.
11. **Dựng timeline có dẫn nguồn:** mỗi event có ID, corrected UTC ± uncertainty, artifact ID và event semantics; không ép thứ tự nếu khoảng sai số chồng lấn.
12. **Viết claims tách lớp:** DNS, route, TCP, TLS, HTTP/backend; một claim chỉ nói điều nguồn dữ liệu **thực sự hỗ trợ**.
13. **Ghi giả thuyết cạnh tranh và phản chứng:** cách claim có thể sai, các tests bác bỏ và khoảng trống cần bổ sung.
14. **Tính metrics minh bạch:** exact query/time window, numerator/denominator, counter reset, sample/label coverage, retries.
15. **Tạo recipe re-analysis:** input raw ID/hash, tool/schema versions, exact filters/queries, command/parameters, expected output, failure criteria.
16. **Đánh giá privacy/compliance:** redaction, pseudonymization, least privilege, restricted vault, retention expiration, audit/access, không leak secrets.
17. **Review độc lập:** kiểm integrity, correlation, inferred causality và recipe; ghi PASS/PARTIAL/FAIL, reviewer ID/time và claim revisions.
18. **Bàn giao và theo dõi:** root cause confidence, mitigation status, owner, open questions, security negative tests, rollback, observability gaps và việc nâng chất lượng telemetry.

### 31.1. Những lệnh được ưu tiên ở giai đoạn đầu

| Giai đoạn | Chứng cứ ít tác động nhất |
| --- | --- |
| Phạm vi ứng dụng | Existing structured logs, trace/request IDs, error counters |
| DNS | `getent`/`dig`/`Resolve-DnsName` theo source thật, resolver metadata |
| IP/routing | `ip route get`/`Get-NetRoute`, cloud existing route snapshots |
| TCP | Existing socket states/flow logs, PCAP đã có |
| TLS | Proxy/server TLS handshake logs và certificate metadata |
| HTTP | Gateway access status/upstream timings/request ID |
| Kubernetes | `kubectl get` inventory và `kubectl logs` được phép |
| Cloud | Read-only resource/flow log API đúng account/region |
| Phân tích | Offline filtered views trên artifacts trong vault |

**Lưu ý quan trọng:** “read-only command” ở đây nghĩa không trực tiếp chỉnh cấu hình, **không đồng nghĩa không tốn tài nguyên hoặc không lộ thông tin**. `kubectl get -o yaml`/debug logs/query logs vẫn cần permission scope và data handling.

### 31.2. Bài kiểm tra khi “kết luận đã được khắc phục”

- Có **E-before** chứng minh lỗi và **E-after** chứng minh outcome mới trên cùng loại nguồn/request?
- Thay đổi thực hiện **có change ID, policy/config version và approval**?
- Positive tests có kiểm **DNS→route→TCP→TLS→HTTP/operation** chứ không chỉ ping/health?
- Negative tests có chứng minh firewall/access/TLS vẫn chặn nguồn trái phép, không mở `0.0.0.0/0` hoặc tắt verification?
- Có metrics theo thời gian đủ dài và nhiều cohorts, biết request retries ảnh hưởng mẫu số?
- Có thể **đảo lại cách diễn giải** nếu reviewer tìm thấy packet hoặc log phản bác?
- Có rollback và người sở hữu open items nếu lỗi quay lại?

## 32. Checklist đánh giá chất lượng một bộ hồ sơ

| Tiêu chí | PASS | PARTIAL | FAIL |
| --- | --- | --- | --- |
| Scope và impact | Nguồn/đích/time/cohort đầy đủ | Thiếu một vài nhóm/mốc | Không xác định request nào |
| Timeline | Corrected UTC + offset/uncertainty | UTC nhưng clock quality thiếu | Giờ địa phương trộn lẫn, không quy đổi |
| Raw/provenance | Source/digest/version/access rõ | Chỉ derived/snapshot còn lại | Chỉ screenshot không nguồn |
| Claim-evidence links | Mọi claim quan trọng dẫn ID | Một số claim thiếu ID | Chỉ có kết luận |
| Correlation | Trace/request/attempt/NAT bridge hợp lệ | Chỉ tương quan theo time có caveat | Ghép nhầm flow/request |
| Counter-evidence | Có hypotheses cạnh tranh và falsifiers | Đã liệt kê nhưng chưa thử | Khẳng định một nguyên nhân không phản biện |
| Metrics quality | Query+window+coverage+denominator | Thiếu một phần sampling | Chỉ % không nguồn/mẫu |
| Capture quality | Interface/filter/drop/time/limitations | Capture một phía có caveat | Không rõ điểm đo/filter |
| Re-analysis | Recipe chạy lại được, expected output | Không đủ quyền/raw nhưng ghi giới hạn | Không có cách kiểm lại |
| Privacy | Raw vault và redaction hợp lệ | Một vài field cần xử lý | Lộ secrets hoặc thiếu kiểm soát |
| Mitigation validation | Before/after, positive+negative, rollback | Canary hạn chế scope | Chỉ nói “đã sửa” |
| Independent review | Reviewer/time/findings có dấu vết | Review chưa hoàn tất | Không ai khác kiểm |

**Tiêu chuẩn bàn giao tối thiểu:** không có `FAIL` trong các tiêu chí có tính chặn theo policy; nếu `PARTIAL` do dữ liệu không còn, phải diễn đạt claim tương ứng hẹp hơn và chỉ định owner của khoảng trống. Không “làm đẹp” hồ sơ bằng cách ẩn các hàng FAIL.

## 33. Những sai lầm thường làm hồ sơ không thể tái kiểm tra

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Chỉ gửi ảnh dashboard | Thiếu query/denominator/window | Lưu query, source, snapshot và time basis |
| Chỉ gửi PCAP, không ghi interface/filter | Không biết packet nào đã bị loại | Lưu metadata capture và drop counters |
| Hash bản redacted rồi gọi là raw | Phân biệt nhầm tính toàn vẹn | Hash raw/derived riêng, ghi transform |
| Dùng `ingest_time` làm event time | Sai thứ tự/cause timeline | Ghi event/collect/ingest riêng, offset |
| Nối request bằng timestamp gần nhất | Ghép nhầm retries/flows | Request/trace IDs, attempt, tuple, NAT mapping |
| Không có source/zone/user cohort | Kết luận quá toàn cục | Ghi scope, healthy controls, sample size |
| “Không có log” = “không có packet” | Sai do sampling/retention | Coverage report, mark MISSING_DATA |
| “TCP/443 PASS” = “API PASS” | Bỏ TLS/HTTP/identity | Phân từng lớp DNS→TLS→HTTP |
| “Firewall ALLOW” = “đã tới backend” | Bỏ route/CNI/return path | Evidence ở đúng enforcement point và endpoint |
| “Deploy gần lỗi” = “deploy gây lỗi” | Confirmation bias | Change diff, mechanism, controls, falsifiers |
| Không giữ các claim đã bị sửa | Reviewer không biết quá trình thay đổi | Revision history, RETRACTED claims |
| Không nêu cách chạy lại query | Reviewer chỉ đọc lời kể | Recipe input/version/filter/expected outcome |
| Lưu mọi headers/tokens/PCAP payload | Rủi ro bảo mật và pháp lý | Data minimization, restricted vault, redaction |
| Gọi retry success là “không có lỗi” | Che failed attempts/duplicate side effects | Tách attempts và unique operations |
| Gộp traffic ở nhiều AZ vào p95 chung | Che cohort yếu | Stratify by zone/version/source |
| Bật capture/full logging không xin phép | Overhead/PII/blast radius | Thu đúng phạm vi, approval, retention |
| Giữ kết luận mạnh khi raw hết hạn | Không còn tái kiểm được | Ghi expiration, narrow confidence, derived evidence |

## 34. Mẫu bàn giao cuối cùng: chép và điền có căn cứ

~~~markdown
# Incident evidence dossier — INC-<ID>

## 1. Tóm tắt
- Impact và affected users/requests:
- UTC window và clock quality:
- Cấp độ severity:
- Trạng thái: INVESTIGATING / MITIGATED / VERIFIED / PARTIAL
- Root cause hypothesis với confidence và giới hạn:
- Quyết định cần owner phê duyệt:

## 2. Phạm vi và control group
- Source: Pod UID/host/interface, account/project/region/AZ
- Destination: FQDN, chosen IP:port, protocol, proxy/NAT path
- HTTP/API operation, request ID, attempt ID
- Healthy cohort / before-after comparison
- Sampling/coverage, denominator, SLO definition

## 3. Đồng hồ và thời gian
- Event time field, timezone, UTC normalization
- Clock offsets/uncertainties, nguồn đồng bộ
- Timeline events T-001..T-N với artifact IDs

## 4. Evidence registry
- E-001..E-N: type, origin, time, tool/query/filter/version
- Raw location, hash SHA-256, access/retention
- Derived/redacted transforms, limitations

## 5. Claim matrix
| Claim ID | Kết luận phạm vi hẹp | Evidence | Counterevidence | Confidence |
| --- | --- | --- | --- | --- |
| CL-001 | ... | E-001 | E-004 | SUPPORTED |

## 6. Re-analysis recipes
- Recipe ID, raw input ID/digest, tool version
- Exact query/filters and time range
- Expected count/frame/event/derived figure
- Mismatch/error procedure và known gaps

## 7. Chẩn đoán xuyên lớp
- DNS/AAAA/CNAME/chosen IP
- IP route, network policy, NAT mapping
- TCP handshake/RST/FIN/timeout
- TLS/ALPN/verification
- HTTP status/server request and backend timings

## 8. Cause + alternatives
- Lập luận chính có thể bác bỏ thế nào
- Các hypotheses đã loại và chứng cứ
- Hypotheses chưa loại và dữ liệu còn thiếu

## 9. Mitigation/validation
- Change ID, owner, approval, rollback
- Before/after artifacts và phạm vi
- Positive tests
- Negative security tests
- Theo dõi error rate/latency/retry/identity

## 10. Review, privacy và bàn giao
- Raw vault/retention, redaction policy
- Reviewer, UTC, verdict PASS/PARTIAL/FAIL
- Revisions/retracted claims
- Open questions, owner và due date
~~~

Template này là **một cách trình bày tham khảo**; có thể dùng ticket, wiki, incident repository hoặc công cụ quản lý chứng cứ đã được doanh nghiệp phê duyệt. **Không bao giờ điền placeholder bằng giá trị tự phỏng đoán**: nếu thiếu dữ kiện, ghi `UNKNOWN` và chỉ rõ ai có thể thu tiếp hoặc vì sao nguồn không còn.

## 35. Ghi nhớ

**Hồ sơ bằng chứng tốt không phải hồ sơ dài nhất, mà là hồ sơ cho phép người khác đi từ một claim về đúng dữ liệu gốc, chạy lại phép phân tích và biết nơi lập luận có thể sai.** Với troubleshooting mạng, điều đó đòi hỏi **scope chuẩn xác, timeline UTC có clock uncertainty, artifact IDs/provenance/hash, correlation keys qua DNS–TCP–TLS–HTTP, phân biệt network logs với application logs, ma trận giả thuyết–phản chứng, phương pháp tái phân tích có thể lặp và giới hạn dữ liệu được công bố**.

Khi chưa có packet capture phía server hoặc NAT mapping, hãy nói **“chưa xác định drop point”** thay vì “firewall chắc chắn chặn”. Khi JVM nhận HTTP 504, đừng viết “TCP connect failed” nếu TCP/TLS đã hoạt động. Khi chỉ có `dig` sau thay đổi, đừng tuyên bố JVM đã dùng IP ấy trong quá khứ. Khi phục hồi, **positive tests** không thay **negative security tests**; khi xuất báo cáo, **redaction** không được phá hoàn toàn khả năng liên kết dữ liệu trong phạm vi đã cấp quyền.

Trình tự cuối cùng: **xác định claim và phạm vi → thu raw có provenance + hạn retention → hiệu chỉnh thời gian → liên kết request/attempt/flow qua các hop → lập timeline và so chứng cứ cạnh tranh → ghi confidence/limitations → lưu query/filter/recipe → review độc lập → khắc phục phạm vi hẹp có phê duyệt → nghiệm thu và bàn giao lịch sử điều tra**. Đây là cách chuyển một lời kể “có lẽ lỗi mạng” thành kết luận kỹ thuật mà người trực ca kế tiếp **có thể kiểm chứng lại một cách an toàn**.
