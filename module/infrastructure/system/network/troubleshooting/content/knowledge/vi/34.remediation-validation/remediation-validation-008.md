# Viết báo cáo sự cố với bằng chứng, dòng thời gian và giả thuyết đã loại

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Viết **báo cáo sự cố mạng có thể kiểm chứng lại**: triệu chứng, phạm vi ảnh hưởng, kết quả đo, dòng thời gian, giả thuyết, nguyên nhân được hỗ trợ bởi bằng chứng, cách khắc phục, xác minh và hành động ngăn tái diễn.
- Phân biệt **sự kiện quan sát**, **diễn giải**, **giả thuyết**, **giả thuyết đã bác bỏ trong phạm vi thử nghiệm**, **nguyên nhân xác nhận** và **phần chưa thể xác minh**; không biến sự thiếu log thành chứng cứ một điều không xảy ra.
- Xây dựng timeline từ log và counter thuộc nhiều lớp **DNS → IP/route/NAT → TCP/UDP → TLS → HTTP/gRPC → ứng dụng**; chuẩn hóa UTC/timezone, đo clock skew, biết giới hạn độ chính xác của timestamp.
- Gắn mỗi khẳng định vào **nguồn dữ liệu, điểm quan sát, thời gian, 5-tuple hoặc request ID, phép đo, mức đầy đủ và liên kết chứng cứ**.
- Viết giả thuyết có thể kiểm tra và tiêu chí loại rõ ràng; thực hành ghi **H1/H2/H3**, bằng chứng ủng hộ và bằng chứng chống, kết luận có điều kiện, lý do không thử tiếp.
- Phân biệt **phục hồi hiện tượng**, **xác định nguyên nhân**, **hành động giảm ảnh hưởng**, **sửa nguyên nhân**, **xác minh hiệu quả** và **rollback/failback** trong báo cáo.
- Viết số liệu có **tử số, mẫu số, cửa sổ đo, đơn vị, baseline và nguồn**; không nhầm retry attempts với logical requests hoặc “health check xanh” với toàn bộ traffic.
- Viết một báo cáo hoàn chỉnh về lỗi gián đoạn qua TLS reverse proxy, áp dụng bài học vào DNS, route/MTU, TCP và firewall/NAT.
- Bảo vệ thông tin khi chia sẻ PCAP/log và kết luận; chỉ phân phối thông tin theo quyền, không ghi credentials, private keys, tokens hoặc dữ liệu nhạy cảm không cần thiết.

Bài thuộc chương **Khắc phục và xác minh** trong mô-đun **NETWORK_TROUBLESHOOTING**. Mục tiêu của mô-đun là chẩn đoán lỗi mạng từ triệu chứng và phạm vi tới DNS, IP, routing, TCP, TLS và HTTP bằng công cụ đo đạc, packet capture và log, không thay cấu hình theo phỏng đoán.

> **Nguyên tắc bài học:** Báo cáo không phải danh sách lệnh đã chạy hoặc truyện kể “có vẻ do mạng”. Một báo cáo tốt phải đủ dữ kiện để một người **không trực tiếp tham gia xử lý** tái dựng được sự kiện, hiểu vì sao từng giả thuyết được giữ hoặc loại, đánh giá hiệu quả khắc phục, và biết chính xác điều gì **chưa được chứng minh**.

**Dữ liệu mẫu:** Địa chỉ IPv4 `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, IPv6 `2001:db8::/32` và các FQDN `api.example.test` là địa chỉ/tên dành cho ví dụ. Mốc thời gian, request ID, tỷ lệ lỗi và bản ghi chẩn đoán đều giả định. Chỉ thử endpoint được phép; không chạy stress test, restart, disable TLS verification, flush state, sửa DNS, routing hay firewall trong production nếu chưa có owner, approval, phạm vi và rollback.

## 1. Báo cáo sự cố nhằm trả lời điều gì?

### 1.1. Người nhận báo cáo có những câu hỏi khác nhau

| Người đọc | Câu hỏi cần được trả lời | Phần báo cáo liên quan |
| --- | --- | --- |
| Incident commander/on-call | Khi nào bắt đầu, ảnh hưởng ai, hiện đã phục hồi chưa? | Tóm tắt, impact, timeline, trạng thái |
| Network/infra owner | Packet đi tới đâu, bị chặn ở hop/chiều nào? | Topology, flow, route/FIB, counters, PCAP |
| App/SRE owner | Request lỗi/timeout ở đâu, retry có che lỗi không? | Traces, app logs, HTTP/gRPC status, SLO |
| Security/PKI owner | TLS trust/mTLS, ACL, NAT identity, policy có thay đổi không? | Chain, SNI, firewall/flow logs, change diff |
| Change approver | Vì sao sửa thay đổi này, giới hạn ảnh hưởng và rollback ra sao? | Giả thuyết, kế hoạch, canary, gates |
| Reviewer sau sự cố | Bài học nào có thể lặp lại, cần phòng ngừa gì? | Root cause/confounders, action items, owner |

Tạo **một nguồn sự thật có cấu trúc**, nhưng chỉnh độ chi tiết cho từng người đọc. Executive summary không cần toàn bộ `tcpdump`; phụ lục kỹ thuật phải đủ chi tiết để độc lập xác minh.

### 1.2. Các câu hỏi tối thiểu

1. **What:** Triệu chứng cụ thể tại lớp nào: DNS, TCP connect, TLS handshake, HTTP status, gRPC, application timeout?
2. **Who/where:** Tenant, client, CIDR, region, backend, source IP sau NAT, IP family nào bị ảnh hưởng?
3. **When:** Mốc lỗi đầu tiên đáng tin, mốc phát hiện, điều tra, can thiệp, khôi phục, xác minh và kết thúc; timezone/correction?
4. **How much:** Số logical requests thất bại, retries, duration, p95/p99 và business impact có mẫu số.
5. **Why:** Cơ chế lỗi có evidence, phân biệt triggering event với root/contributing causes; giả thuyết nào đã bác bỏ?
6. **What changed:** Ai thay cái gì, khi nào, theo change ID, phạm vi và kết quả từng bước?
7. **Did it work:** Điều kiện khôi phục và không hồi quy; quan sát bao lâu, trên nhóm nào, dựa vào metric nào?
8. **What remains:** Những khoảng trống telemetry/giả thuyết chưa thử, owner và action items.

Nếu không có câu trả lời, ghi rõ `UNKNOWN` hoặc `NOT VERIFIED`; không điền “không ảnh hưởng” chỉ vì dashboard không có cảnh báo.

### 1.3. Dàn ý một trang

~~~text
Incident ID / severity / status / owner
Summary (2–4 câu; có thời gian và impact)
Customer-facing impact & exact scope
Architecture / affected flow
Timeline with links to evidence
Observations and grouped measurements
Hypotheses: supported / rejected / not tested
Root cause and contributing factors (confidence)
Mitigation and permanent remediation (change control)
Validation before/after, regression and rollback gates
Open risks / owners / follow-up deadlines
Evidence register, appendices, redaction notes
~~~

Báo cáo **có thể đánh dấu INVESTIGATING/INTERIM**. Không cần giả làm “FINAL root cause” khi bằng chứng chỉ hỗ trợ giả thuyết ban đầu.

## 2. Ngôn ngữ bằng chứng: viết đúng mức chắc chắn

### 2.1. Sự kiện, suy luận và kết luận là ba mức khác nhau

Ví dụ:

- **Quan sát:** “Ở gateway `gw-b`, counter `upstream_cx_connect_fail` tăng từ 120 lên 176 trong cửa sổ 10:01–10:06 UTC.”
- **Diễn giải:** “Gateway ghi nhận thêm 56 kết nối upstream thất bại, trong phạm vi cluster/counter này.”
- **Giả thuyết:** “TLS handshake tới origin `203.0.113.21:443` gặp lỗi do certificate chain không phù hợp.”
- **Bằng chứng bổ sung:** “Log TLS upstream ghi `CERTIFICATE_VERIFY_FAILED` và fingerprint leaf/chain khác `.20` ở cùng SNI, same client context.”
- **Kết luận có điều kiện:** “Lỗi upstream TLS verification là cơ chế trực tiếp của nhóm HTTP 502 đã đo; thay chain trên edge `.21` bằng bản được PKI duyệt và canary xác minh lỗi về baseline.”
- **Điều chưa chứng minh:** “Chưa xác định tại sao deployment validation không phát hiện chain sai trước rollout.”

Đừng viết “firewall làm rớt packet” chỉ vì client `curl` timeout; cần packet, flow-log verdict, route và chiều về phù hợp.

### 2.2. Mức độ bằng chứng theo khả năng đối chiếu

| Loại evidence | Ví dụ | Nó trực tiếp chứng minh điều gì? | Giới hạn |
| --- | --- | --- | --- |
| Client socket outcome | Connect timeout to IP:443 | Client không hoàn tất kết nối trong timeout | Không xác định hop làm mất packet |
| Resolver log | A/AAAA result + TTL | Resolver tại thời điểm đó trả gì | App có thể cache/không dùng record |
| FIB lookup | `ip route get` theo source/VRF | Lookup hiện tại chọn route nào | Không chứng minh actual packet/return path |
| Flow logs | src/dst/port + verdict | Rule/flow ghi accept/reject/deny | Sampling, aggregated flow, NAT stage khác |
| Packet capture | SYN→SYN/ACK→ACK/RST, retransmit | Packet có mặt ở tap đúng thời điểm | Sai tap/offload/drop hoặc proxy đổi 5-tuple |
| TLS/JSSE logs | SNI, Certificate, alert, PKIX cause | Handshake phase và validator outcome | Không thay server-side/other client logs |
| Gateway access log | request ID, upstream target, response flags | Gateway xử lý request ra sao | Proxy-local reply có thể không tới backend |
| Backend app trace | DB call timeout, handler duration | Thời gian/chức năng bên backend | Không tự chứng minh WAN latency |
| Counter metrics | 503 rate, loss, RST delta | Xu hướng tổng hợp với scope label | Reset/sampling/mẫu số sai có thể đánh lừa |
| Change/audit event | Config revision, approved rollout | Có hành động thay cấu hình | Tương quan thời gian chưa chứng minh nhân quả |

“Log không có gì” chỉ có giá trị như **negative evidence** khi bạn biết chắc nguồn log được bật, không sampling, không mất sự kiện, điểm quan sát đúng, filter đúng, thời gian đồng bộ và loại lỗi ấy sẽ bắt buộc xuất hiện trong log.

### 2.3. Nhãn độ chắc chắn đề xuất

| Nhãn | Ý nghĩa | Cách viết |
| --- | --- | --- |
| `OBSERVED` | Được chứng minh bằng dữ liệu trực tiếp trong scope | “PCAP P1 có SYN tại 10:02:05.123Z.” |
| `SUPPORTED` | Nhiều evidence phù hợp giả thuyết, chưa đủ loại mọi cách giải thích | “SNI routing sai là giả thuyết ưu tiên.” |
| `REJECTED_IN_SCOPE` | Phép thử đã bác bỏ dự đoán cụ thể trong scope | “H1 không giải thích lỗi của flow X trên IP Y.” |
| `INCONCLUSIVE` | Dữ liệu ủng hộ và chống chưa phân định, sample nhỏ | “Chưa thể kết luận mất return path.” |
| `NOT_TESTED` | Chưa thử, không phải đã bác bỏ | “Chưa test IPv6 path.” |
| `CONFIRMED` | Cơ chế trực tiếp được tái hiện/đối chiếu và thay đổi cô lập xử lý | “Root cause trực tiếp trong scope này…” |
| `MITIGATED` | Tác động giảm, chưa chắc sửa nguyên nhân | “Route được chuyển sang backup, chưa sửa A.” |

Không dùng `REJECTED` vô điều kiện khi phép thử chỉ phủ định một dạng của giả thuyết. Ví dụ “DNS chưa từng lỗi” là khẳng định rộng; chứng cứ chỉ cho thấy “5 request được chụp đã resolve IP hợp lệ và bắt đầu TCP”.

### 2.4. Viết mỗi claim với nguồn và phạm vi

Mẫu câu:

> “Trong [cửa sổ thời gian UTC], ở [observer/namespace/region] đối với [client/source→dest/protocol], [metric/log/pcap ID] cho thấy [số liệu cụ thể]. Vì vậy [kết luận giới hạn]. Chưa chứng minh [điều còn thiếu].”

Ví dụ:

> “Từ 10:02:00 đến 10:07:00 UTC, gateway `edge-east` ghi 74/400 upstream TLS attempts tới `203.0.113.21` thất bại với `CERTIFICATE_VERIFY_FAILED` (E-014, không sampled). Điều này xác nhận lỗi xác thực certificate trên leg edge→origin, **không** chứng minh rằng mọi clients hoặc mọi destination IP đều thất bại.”

### 2.5. Không sử dụng “đã kiểm tra và bình thường” nếu thiếu thông số

Thay thế:

| Câu mơ hồ | Câu có thể kiểm chứng |
| --- | --- |
| “DNS bình thường.” | “Resolver R1 trả A .20/.21 tại 10:04Z; 20 failed requests đã có remote IP, DNS không giải thích trực tiếp các lỗi ấy.” |
| “Không mất gói.” | “Capture tại interface eth0 trong 30s thấy TCP retries=0 với 10 flows thử; chưa đánh giá return route ngoài điểm capture.” |
| “Firewall OK.” | “Flow logs FW1 cho 5-tuple X ghi ALLOW cả hai chiều trong window; chưa đối chiếu downstream FW2.” |
| “TLS lỗi.” | “Gateway log TLS upstream `verify_error` khi server-sent chain thiếu intermediate I; Java trust path fail.” |
| “Đã khắc phục.” | “Sau change C-15, 0/500 canary requests lỗi trong 20 phút và cohort production giảm từ 18% xuống 0,2%; vẫn theo dõi failback.” |
| “Loại DNS.” | “Bác bỏ giả thuyết sai A record cho 10 flows đã ghi actual dest .21 đúng với DNS response; chưa kiểm tra mọi resolver/AAAA.” |

## 3. Xác định chính xác phạm vi ảnh hưởng để báo cáo không sai mẫu số

### 3.1. Logical requests, attempts và TCP connections khác nhau

~~~text
User action R-42
  SDK attempt 1 -> origin .21 -> TLS error
  SDK attempt 2 -> origin .20 -> HTTP 200
  Final user outcome: success, latency 1.2 seconds
~~~

Có **1 logical request, 2 upstream attempts, 1 failed attempt, 0 failed user requests**. Nếu proxy ghi 1 lỗi và client ghi 1 success, **cả hai đúng**, nhưng không được dùng chung mẫu số.

| Thước đo | Unit | Trả lời |
| --- | --- | --- |
| User-facing errors | Logical request | Bao nhiêu user actions thất bại sau retry? |
| Upstream TLS errors | Origin connection attempt | Leg TLS nào không xác thực được? |
| HTTP 5xx responses | Gateway request | Ai trả mã HTTP? Gateway hay backend? |
| TCP resets | TCP connection | Flow nào bị reset? |
| HTTP/2 stream errors | HTTP/2 stream | Bao nhiêu RPC thất bại trên connection? |
| gRPC statuses | gRPC call | `UNAVAILABLE` hay `DEADLINE_EXCEEDED`? |
| Unique impacted users | User/session theo privacy | Blast radius và mức độ ảnh hưởng |

Trong báo cáo phải ghi **denominator** và loại bỏ double count giữa reporters/attempts trước khi nói “tỷ lệ lỗi”.

### 3.2. Định nghĩa thời gian và nhóm thống kê

~~~text
Window: [2026-12-08T10:02:00Z, 2026-12-08T10:07:00Z)
Reporter: edge gateway request counter
Event unit: upstream connection attempt
Target group: edge-east -> 203.0.113.21:443
Numerator: TLS verify failures = 74
Denominator: total eligible attempts = 400
Observed rate: 74 / 400 = 18.5%
Sampling: none (giả định, cần xác minh)
~~~

Dòng `0 errors / 0 attempts` phải là `N/A`, không phải “0%”. Nếu log chỉ sample 1% success nhưng giữ 100% errors, đếm log lines sẽ phóng đại tỷ lệ. Dữ liệu thiếu nguồn/observer phải gắn `unknown`.

### 3.3. Nhóm theo điều kiện có khả năng gây lỗi

Một request có thể được group theo:

- Client user/tenant/SDK version/ISP hoặc egress NAT pool (tuân thủ privacy).
- Region/zone: client origin, proxy egress, CDN PoP, backend AZ, DB region **là các field khác nhau**.
- IP source trước/sau NAT; destination VIP/DNS A/AAAA; actual backend target.
- IPv4/IPv6 **ở từng leg**: client→edge có thể IPv6 nhưng edge→backend là IPv4.
- TLS SNI, Host/:authority, certificate fingerprint.
- Backend Pod UID/revision, target health, method, retry count, connection reuse.
- Cửa sổ trước/sau deploy và cùng sampling policy.

Một tỷ lệ lỗi toàn cầu thấp có thể che tập **IPv6-East-to-B** lỗi 40%; báo cả global rate, group rate và absolute failed count, không chỉ dashboard chung.

### 3.4. Baseline, before/after và độ dài quan sát

Mỗi kết luận về phục hồi nên có ít nhất:

1. Baseline trước incident hoặc so cùng giờ/ngày có tính tương đồng.
2. Incident window với tử/mẫu và latency p95/p99.
3. Thời điểm change/mitigation.
4. Recovery window đủ mẫu tại **nhóm đã bị lỗi**, không chỉ health probe.
5. Theo dõi **tác động phụ** ở nhóm khác, source IP khác, IPv6 vs IPv4, new vs existing connections.
6. Limitations (traffic tự giảm, cache, retries, sampling/clock issues).

Không nói “100% thành công” khi chỉ 2/2 canary probes PASS. Có thể viết “2/2 PASS; cỡ mẫu chưa đủ đánh giá tỷ lệ production”.

**Bẫy Simpson’s paradox:** Một backend có thể có tỷ lệ lỗi **thấp hơn** backend khác trong từng region nhưng tỷ lệ **cao hơn khi gộp**, do nhận nhiều traffic từ region khó hơn. Trước khi so before/after hoặc quy lỗi cho backend, hãy phân tầng theo region, revision, request class và time bucket rồi tính `sum(failed)/sum(total)` cho các nhóm không trùng nhau. Ghi rõ traffic mix, retry và sampling; không tính trung bình số học các tỷ lệ nhóm có mẫu số khác nhau.

## 4. Xây dựng dòng thời gian có thể đối chiếu từ nhiều hệ thống

### 4.1. Có ít nhất ba loại “thời điểm”

- **Event time:** thời điểm event xảy ra theo đồng hồ của client, firewall, gateway, app hoặc máy chủ.
- **Observation/ingest time:** lúc log/metric được collector nhận; có thể trễ do queue, batching, backpressure.
- **Analysis time:** lúc người trực truy vấn, chụp màn hình hoặc kết luận.

Không lấy thời điểm bạn chạy `grep` thay cho thời điểm packet bị drop. Một hệ thống có thể đẩy log trễ nhiều phút, hoặc xử lý batch với event timestamps cũ. Trong timeline, ghi `event_time`, `observed_at` nếu khác, và độ chính xác.

### 4.2. Chuẩn hóa UTC nhưng giữ raw timestamps

Ví dụ:

~~~text
Client (Asia/Ho_Chi_Minh):
  2026-12-08 17:02:05.120 +07:00
Gateway (UTC):
  2026-12-08T10:02:05.118Z
Backend (UTC):
  2026-12-08T10:02:05.144Z
Log ingest:
  2026-12-08T10:03:02.400Z
~~~

Client và gateway đang nói **xấp xỉ cùng thời điểm**, không phải cách nhau 7 giờ. Gateway→backend 26 ms có thể phù hợp thứ tự nhưng **không tự chứng minh network latency là 26 ms** nếu đồng hồ chưa đồng bộ và events mô tả các giai đoạn khác nhau.

Dùng format ISO 8601 có offset, ví dụ `2026-12-08T17:02:05.120+07:00` và phiên bản chuẩn UTC `2026-12-08T10:02:05.120Z`. Giữ cả raw value trong evidence register để người khác audit quy đổi; không sửa log gốc.

### 4.3. Clock skew, độ phân giải và nguồn thời gian

Một host có NTP bị lệch `+650 ms` so với nguồn tin cậy; gateway lệch `-40 ms`. Khi so logs, sự kiện tưởng là “server trả trước khi client gửi” có thể chỉ do clock skew.

Ghi:

| Trường | Cần biết |
| --- | --- |
| Device clock and timezone | UTC/offset/timezone của timestamp gốc |
| NTP/PTP sync state | Có đồng bộ hay không; nguồn thời gian |
| Estimated offset | Độ lệch đã đo, thời điểm đo, phương pháp |
| Resolution | ns, μs, ms hay 1s; rounding/truncation |
| Collection delay | Gateway buffered logs, cloud flow log aggregation |
| Monotonic duration | Request elapsed time đo bằng đồng hồ monotonic nếu có |

Với timeline phân tích nhanh, có thể ghi mốc **khoảng** `10:02:05.1Z ± 1s` nếu nguồn chỉ chính xác tới 1 giây. Không xếp thứ tự tuyệt đối các sự kiện chỉ lệch 10 ms khi clock uncertainty là ±500 ms.

### 4.4. Mốc chuẩn khuyến nghị

| Mã | Sự kiện | Ghi thế nào |
| --- | --- | --- |
| T-1 | Baseline trước incident | Khoảng, error rate và traffic đủ đại diện |
| T0 | First known symptom | “Lỗi đầu tiên ghi nhận”, không tự gọi “bắt đầu tuyệt đối” |
| T1 | Monitoring detected | Alert fired và threshold/window |
| T2 | Triage bắt đầu | On-call acknowledged |
| T3 | Giả thuyết H1 được thử | Lệnh/log/capture E-ID, kết quả và observer |
| T4 | H1 bị bác bỏ trong scope | Điều kiện falsification đã đạt |
| T5 | Mitigation được duyệt | Change ID, chủ sở hữu, scope |
| T6 | Config/effective path changed | Thiết bị xác nhận revision/FIB reload |
| T7 | First recovered request | Chỉ một success, **chưa** đủ kết luận service recovered |
| T8 | Stable recovery window | Group/SLO/traffic/monitoring xác minh |
| T9 | Incident closed/handoff | Owner xác nhận, residual risks |
| T10 | Long-term action completed | Theo dõi sau sự cố, không trộn với incident closure |

**T0** có thể xảy ra trước alert; nếu chỉ biết “first observed request at 10:02”, không suy lỗi bắt đầu đúng 10:02. Phân biệt **incident start estimate**, **detection time** và **user-facing recovery**.

### 4.5. Hai loại timeline có thể cùng tồn tại

1. **Chronological incident timeline:** ai làm gì/nhận gì theo thời gian, thay đổi config và user impact.
2. **Causal flow timeline:** một request ID đi DNS→TCP→TLS→HTTP qua các hops, với thời gian từng bước.

Ví dụ incident:

~~~text
10:00Z config r43 deployed to one edge (change log)
10:02Z first verified 502 at edge-east (gateway)
10:03Z alarm fired (monitoring)
10:04Z Java client request R-42 sees 502 (client)
10:05Z same SNI/CA verification to .21 fails (diagnostic)
10:06Z alternative DNS hypothesis restricted/rejected for R-42
10:07Z rollback r43 on edge .21 starts (change audit)
10:08Z new cert/route active; canary PASS (edge)
10:09–10:29Z cohort error rate returns near baseline (metric)
~~~

Ví dụ per-request flow:

~~~text
R-42, approximate UTC:
  10:04:01.000 client writes HTTP request to edge
  10:04:01.010 edge selects origin .21
  10:04:01.025 edge sends TLS ClientHello SNI=api.example.test
  10:04:01.040 origin returns leaf/intermediate chain
  10:04:01.043 edge verifies certificate -> FAIL
  10:04:01.045 edge returns HTTP 502 to client
~~~

**Cảnh báo:** Thời điểm flow chỉ mang tính minh họa và phải được chuẩn hóa clock/trace. Một HTTP proxy có thể terminate TLS client→edge riêng, nên client vẫn TLS thành công và nhận HTTP 502 dù edge→origin TLS lỗi.

### 4.6. Duration phải tính từ hai mốc cùng semantics

Các phép tính nên ghi:

\[
T_{\text{detect}} = T_1 - T_0,\qquad
T_{\text{mitigate}} = T_5 - T_0,\qquad
T_{\text{recover}} = T_8 - T_0
\]

Nhưng `T_0` là **first known symptom**, không phải incident start tuyệt đối. `T_8` là stable recovery, không phải successful canary đầu tiên. Tránh công bố “MTTR=6 phút” nếu chỉ biết thời gian từ alert tới đổi config mà chưa chứng minh cohort production recovered.

Với packet-level durations, ưu tiên timestamps đo tại **cùng observer/monotonic clock** để tránh skew giữa hai hosts; khi phải ghép nhiều nguồn, ghi khoảng sai số.

### 4.7. Sự kiện “trùng thời gian” chưa chứng minh quan hệ nhân quả

Một deploy vào 10:00 và một outage bắt đầu 10:02 hỗ trợ **temporal association**. Chưa đủ để kết luận deploy gây outage nếu đồng thời có:

- Partner certificate rotation.
- DNS traffic switch/Anycast/BGP changes.
- Firewall policy update hoặc NAT pool change.
- Region traffic burst/overload.
- Clock/metric ingestion gaps.

Chứng minh cơ chế bằng config diff, affected cohorts, handshake/flow evidence và phép rollback/canary **được phê duyệt**. Nếu rollback phục hồi, nó tăng độ tin cậy nhưng vẫn cần loại tác động đồng thời như traffic tự giảm hoặc upstream tự hồi.

## 5. Sổ bằng chứng (evidence register): mỗi claim truy vết tới đâu?

### 5.1. Đặt mã định danh bền cho artifact

Bảng nên có ít nhất:

| ID | Nguồn/observer | Window/UTC | Đối tượng & filters | Kết quả | Giới hạn/đường dẫn nội bộ |
| --- | --- | --- | --- | --- | --- |
| E-001 | Client error log | 10:02–10:07 | Requests route /v1/status | 502/timeout counts | Sampled? |
| E-002 | DNS resolver R1 | 10:04 | A/AAAA api.example.test | A .20/.21 | App cache unknown |
| E-003 | Gateway edge-east | 10:02–10:07 | Upstream .21:443, SNI api | TLS verify errors | Counter reset checked? |
| E-004 | OpenSSL probe | 10:05 | IP .21, same SNI/CA | Verify failure | Not same JSSE policy |
| E-005 | Change audit | 10:00 | Edge config r43 | New cert chain deployed | Correlation only |
| E-006 | LB/edge logs | 10:09–10:29 | Affected cohort | Errors baseline | Traffic changed? |

Không để link artifact chứa access token trong query string. Nên dùng hệ thống có phân quyền (ticket/evidence bucket) và lifecycle. Khi báo cáo ra ngoài tổ chức, chỉ cung cấp **bản đã redact** cùng hash nếu policy yêu cầu.

### 5.2. Ghi provenance cụ thể

Với PCAP:

- Tên capture ID, nguồn/tap/interface, network namespace, hướng và filter.
- Thời điểm bắt đầu/kết thúc, clock sync, snaplen/capture drops, offloads.
- TCP/IP 5-tuple trước/sau NAT, VLAN/VRF, SNI/TLS leg nếu liên quan.
- Tool/phiên bản thu, hash SHA-256 của file để kiểm tra nguyên trạng nếu được phép.
- Redaction/retention và ai có quyền xem.

Với lệnh:

- Command **đã loại secrets**, môi trường thực, source host, run time, exit code.
- Đầu ra raw/đã redact theo quyền; không chỉ dán 3 dòng tùy chọn.
- Phiên bản tool, tham số đặc biệt (IPv4/IPv6, `-servername`, CA bundle, timeouts).
- Cấu hình mạng lúc thử, vì route/Pod IP có thể thay sau.

Với metrics:

- Tên metric, expression/query, unit (request/attempt/connection), labels, source.
- Time range, data resolution, scrape gaps, reset/sampling.
- Numerator và denominator rõ, baseline, grouping.

### 5.3. Chỉ ghi “không thấy” khi bao phủ đủ

Ví dụ: “Không có request ID R-42 trong backend logs” có thể do:

- Request bị proxy drop trước backend.
- Backend log sampling/off/ingestion delay.
- Request ID đổi ở hop.
- Filter sai namespace/timezone/Pod UID.
- Request đến backend khác.
- Pod restart, log rollover.
- HTTP2 multiplex hoặc retry tạo ID khác.

Câu đúng hơn:

> “Ở ba Pods A/B/C đã xác nhận target pool vào 10:02–10:07 UTC, truy vấn access logs không sampled theo trace R-42 không tìm thấy record (E-021); gateway log lại ghi `upstream_cx_connect_fail` trước khi chọn target. Điều này hỗ trợ lỗi xảy ra trước app handler, **chưa** phủ định request đến một target ngoài pool đã liệt kê.”

### 5.4. Link bằng chứng theo claim và không lặp full secrets

Một báo cáo gọn có thể ghi:

> “TLS verify failures tăng 74/400 ở origin .21 (E-003). OpenSSL với SNI, hostname check và CA bundle được PKI duyệt cũng xác thực thất bại (E-004). Chain được server gửi thiếu intermediate I (E-009).”

Không cần nhúng raw certificate/private key, full PCAP hay toàn bộ 100.000 dòng JSSE debug vào phần chính. Đặt phụ lục và chỉ cấp quyền tối thiểu. Với dữ liệu cá nhân, IP, session tokens, cookie, Authorization, DNS names nội bộ, API paths nhạy cảm: redact/aggregate theo chính sách.

### 5.5. Hạn chế tính tái lập theo thời gian

DNS A/AAAA, CDN PoP, Pod IP và IPsec SA có thể thay; một lệnh chạy **sau incident** không tự tái dựng quá khứ. Ghi change revision/Pod UID, DNS TTL và deployment epoch, lấy screenshot/log query anchored vào timestamp thực, không để người sau phải đoán trạng thái trước.

## 6. Bảng giả thuyết: chủ động tìm bằng chứng bác bỏ

### 6.1. Một giả thuyết tốt có dạng kiểm chứng được

Không viết “H1: do mạng”. Viết:

> **H1:** “Trong 10:02–10:07 UTC, các requests 502 đều do DNS trả IP không tồn tại cho `api.example.test`; nếu đúng, client sẽ fail DNS/không mở TCP tới một origin hợp lệ.”

Hoặc:

> **H2:** “Gateway edge-east bị TLS certificate verification failure riêng khi kết nối origin `203.0.113.21:443` với SNI `api.example.test`; nếu đúng, gateway logs/chain verification sẽ lỗi ở .21 mà không lỗi ở .20, trong cùng CA/policy.”

Mỗi H phải có **dự đoán quan sát được, phép thử an toàn, ngưỡng pass/fail, scope, owner và nguồn evidence**.

### 6.2. Trạng thái “đã loại” phải gắn điều kiện

Mẫu bảng:

| ID | Giả thuyết | Nếu đúng, phải quan sát | Phép thử/đối chứng | Kết luận |
| --- | --- | --- | --- | --- |
| H1 | DNS NXDOMAIN làm request R-42 502 | Client không có IP để kết nối | R-42 có TCP established tới edge, gateway có upstream TLS failure (E-001/E-003) | `REJECTED_IN_SCOPE`: không giải thích R-42 |
| H2 | TCP client→edge không thể kết nối | Không có TCP handshake ở edge | Edge log nhận R-42 và trả HTTP 502 (E-001) | `REJECTED_IN_SCOPE`: TCP đã tới edge |
| H3 | Origin .21 certificate chain không hợp lệ | Verify fail chỉ với .21 cùng SNI/CA | E-003/E-004/E-009, canary after approved fix | `SUPPORTED/CONFIRMED` theo evidence |
| H4 | All backends unhealthy | Không target nào trả hợp lệ | Cùng client/SNI CA, .20 TLS+HTTP 200 (E-010) | `REJECTED_IN_SCOPE` cho phạm vi “tất cả” |
| H5 | App business handler trả 502 | Gateway nhận HTTP 502 upstream từ app | Gateway đánh dấu `upstream_tls_error` trước HTTP, app log không nhận R-42 (E-003/E-021) | `REJECTED_IN_SCOPE` với R-42, không tổng quát |
| H6 | IPv6 path gây toàn bộ lỗi | Mọi failing flows dùng IPv6 ở leg có lỗi | Edge→origin leg IPv4 .21, client leg hỗn hợp (E-018) | `REJECTED_IN_SCOPE` cho sự cố này, chưa kiểm IPv6 độc lập |

Tránh dùng `REJECTED` khi không có log/điều kiện thử tương ứng. Ví dụ H1 “DNS bị lỗi một số thời điểm” **không** bị bác bỏ toàn cục chỉ vì một DNS query ở 10:05 trả IP.

### 6.3. Bốn dạng giả thuyết không nên gộp

1. **Alternative root causes:** DNS không phân giải, TCP route mất, certificate không tin, backend DB timeout.
2. **Contributing factors:** retry amplify, thiếu alert per-IP, chain health check quá đơn giản.
3. **Triggering event:** rollout config r43, route change, cert rotation.
4. **Mechanism of impact:** TLS upstream failure → gateway HTTP 502 → SDK retry → user p99 tăng.

Một deploy có thể là trigger, TLS chain sai là direct mechanism, thiếu preflight là preventive-process gap; đừng viết chúng thành một câu “nguyên nhân do deploy” chung chung.

### 6.4. Bằng chứng chống không phải không tồn tại vô thời hạn

Viết:

> “H1 bị bác bỏ cho 24 flows trong window W1: client đã nhận IP và hoàn tất TCP handshake trước khi HTTP 502; điều này không chứng minh toàn bộ resolver toàn cầu đều không có lỗi.”

Hoặc:

> “H4 ‘toàn bộ origin pool down’ bị bác bỏ bởi 82/82 controlled successful TLS+HTTP requests tới .20 và positive traffic trên .20; vẫn cần xác minh .21 và các edges khác.”

**Giới hạn claim là một phần của kỹ năng kỹ thuật**, không phải điểm yếu.

### 6.5. Giả thuyết chưa thử cũng phải được giữ

Một incident có thể phục hồi sau mitigation trước khi đủ dữ liệu để phân biệt NAT state loss và asymmetric return. Ghi:

~~~text
H7: Return path asymmetric after gateway failover
Status: NOT_TESTED
Reason: No reverse-side flow logs available in incident window
Needed: cloud return FIB for post-NAT client prefix; gateway session mapping
Owner: cloud networking
Risk: may recur at next failback
Decision: no production route change until evidence/design review
~~~

Không đánh dấu “loại” để làm báo cáo trông gọn. `NOT_TESTED` giúp người xử lý sau biết rủi ro nào đang mở.

### 6.6. Khi hai giả thuyết có thể cùng đúng

Ví dụ một backend có connection pool quá tải **đồng thời** IPv6 path PMTU blackhole. Nếu logs cho hai nhóm lỗi có chữ ký khác nhau, phải có H1/H2 riêng và có thể hai causes. Báo cáo không bắt buộc chỉ có một root cause, nhưng mỗi cause cần cohort/evidence rõ.

## 7. Tái dựng cơ chế lỗi theo từng tầng mạng

### 7.1. Vẽ luồng request và điểm terminate TCP/TLS

~~~text
Client
  | DNS to resolver
  | TCP/TLS client leg: SNI api.example.test
  v
CDN / edge HTTPS endpoint
  | independent TCP/TLS origin leg
  v
Regional load balancer / proxy
  | new source/destination IP:port, optional NAT
  v
Backend application -> database/cache/dependencies
  |
  v
Return traffic through relevant stateful hops
~~~

Một HTTP request có thể đi qua nhiều **TCP connections độc lập**. Client TLS PASS rồi nhận HTTP 502 **không** phủ định edge→origin TLS failure. Ghi source/destination 5-tuple, IP family, SNI, NAT stage, observer, request ID tại mỗi leg. Không giả sử request tới Pod backend chỉ vì DNS trả VIP.

### 7.2. Triệu chứng thuộc tầng nào và không tự chứng minh gì?

| Bằng chứng | Nhánh kiểm tra đầu | Chưa đủ kết luận |
| --- | --- | --- |
| `UnknownHostException`/SERVFAIL | DNS resolver, cache, delegation, upstream | TCP route chắc chắn hỏng |
| Client SYN timeout | Forward/return path, firewall, NAT, listener | Firewall chắc chắn drop |
| Server RST sau SYN | Listener/target reject, state, LB | TLS CA bị từ chối |
| JSSE `PKIX path building failed` | Server chain, truststore, SNI, algorithms | Client DNS sai |
| Hostname mismatch | URL FQDN, SNI-selected cert, SAN | Chỉ cần import CA |
| mTLS `bad_certificate` | Client identity/key alias, peer trust | Luôn do Java truststore |
| HTTP 502 | Proxy upstream connect/TLS/reset/bad response | Backend app phát 502 |
| HTTP 503 | No healthy upstream, overload, app maintenance | Mọi backend chết |
| HTTP 504 | Deadline ở gateway/backend, response path | Backend không nhận request |
| gRPC `UNAVAILABLE` | HTTP2 stream/ALPN, proxy, backend | IPv6 là root cause |
| Small payload PASS, large stall | PMTU/MSS, ICMP PTB, app limits | Toàn mạng khỏe |
| Final request PASS, upstream errors | Retries, fallback, stale connections | Không có incident |

### 7.3. DNS: trả IP không đồng nghĩa socket đã dùng IP

Nếu chạy phép kiểm tra được phép:

~~~bash
dig +time=2 +tries=1 api.example.test A
dig +time=2 +tries=1 api.example.test AAAA
getent ahostsv4 api.example.test
getent ahostsv6 api.example.test
~~~

Báo cáo cần DNS query time, resolver identity, A/AAAA, TTL/cache và **actual remote IP** của request bị lỗi. Một `dig` chạy sau sự kiện không đại diện app resolver, VPN split-DNS hoặc browser/Java cache lúc trước.

Để bác bỏ H1 “request R-42 lỗi vì NXDOMAIN”, chứng cứ là R-42 đã có IP đích và TCP connection tới đúng edge; điều này **không** chứng minh mọi DNS resolvers đều khỏe.

### 7.4. Routing/FIB: có lookup, chưa chắc có packet

~~~bash
ip -4 rule show
ip -6 rule show
ip -4 route get 203.0.113.21
ip -6 route get 2001:db8:40::21
ip -br addr
~~~

Ghi source/interface/namespace/VRF, table/policy/next hop và thời điểm. `ip route get` chỉ mô tả route lookup hiện tại; nó không chứng minh flow đã đi route đó khi sự cố, không chứng minh return path/NAT/session. Khi cần, kết hợp firewall logs và capture ở hai đầu.

### 7.5. TCP capture: báo giải thích cụ thể thay vì đính PCAP trống chú thích

Ví dụ filter hẹp, chỉ khi đã được quyền:

~~~bash
sudo tcpdump -i eth0 -nn -tttt -s 96 -c 120 \
  'host 203.0.113.21 and tcp port 443'
~~~

Báo cáo:

~~~text
E-031, client network namespace, 10:02:05–10:02:15Z:
  SYN client -> edge observed
  SYN-ACK edge -> client observed
  ACK client -> edge observed
  HTTP request sent over established TLS connection
Supported:
  TCP client-to-edge completed for this sampled flow.
Not proven:
  TCP/TLS on edge-to-origin leg; other clients/regions; return after proxy.
Limitations:
  eth0 tap, snaplen 96, possible NIC offloads and packet loss.
~~~

Khi capture không thấy packet, phải xem interface/VRF, NAT, IPsec inner vs outer, ECMP/anycast, capture loss và clock skew trước khi khẳng định packet bị drop.

### 7.6. TLS certificate/SNI: ghi cả nội dung phép thử

~~~bash
openssl s_client \
  -connect 203.0.113.21:443 \
  -servername api.example.test \
  -verify_hostname api.example.test \
  -verify_return_error </dev/null
~~~

`openssl` dùng CA store/provider riêng và có thể đi path khác Java/Envoy. Muốn kiểm cùng hostname nhưng ghim IP với curl:

~~~bash
curl -v --resolve 'api.example.test:443:203.0.113.21' \
  --connect-timeout 3 --max-time 10 \
  'https://api.example.test/health' -o /dev/null
~~~

Ghi actual remote IP, TLS SNI/CA bundle, certificate fingerprint, issuer/intermediates và proxy behavior. `CONNECTED` không đủ nếu OpenSSL chưa verify hostname. Không dùng `curl -k`, trust-all manager hay disable hostname verification trong báo cáo validation.

### 7.7. HTTP/gRPC: phải phân biệt ai tạo status

Một proxy có thể trả `503` do circuit breaker overflow mà backend không thấy request. Ghi `response_source`, gateway flags/details, selected upstream, request ID, per-try timeouts, retries, backend app spans và gRPC status. HTTP/2 stream reset khác TCP connection reset; một HTTP 200 từ backend **sau client deadline** không chứng minh người dùng nhận success.

### 7.8. Ghép chuỗi từ nhiều hops

~~~text
Client: HTTP 502 from edge for request R-42
Edge: upstream TLS verification failed to origin .21
Origin: TCP accepted and server Certificate sent
App: HTTP request for R-42 not observed (with log-coverage caveat)
~~~

Chuỗi này hỗ trợ lỗi TLS **edge→origin**, không hỗ trợ kết luận “backend application trả 502”. Để xác nhận root cause cụ thể, cần certificate chain/TrustManager/policy và phép đối chứng cùng IP/SNI. Một lỗi cùng thời gian ở DNS vẫn có thể là incident khác, không được xóa khỏi data nếu có bằng chứng.

### 7.9. Đặc thù IPv6/NAT và đường về

Nếu lỗi chỉ xảy ra ở một source subnet, NAT egress IP, VPN tunnel hoặc IPv6 family, ghi:

- A/AAAA, actual socket dest IP, family tại **đúng TCP leg**.
- Source IP local và sau SNAT/CGNAT; partner-observed IP.
- Forward/return FIB, firewall conntrack, post-NAT tuples.
- PMTU/MSS, IPv6 ICMP Packet Too Big khi payload lớn stall.
- Connection cũ và mới sau failover/route change.
- SNI/HTTP Host/backend target được chọn sau proxy.

Một traceroute không chứng minh end-to-end application route vì ICMP/hop policy, ECMP/source port và return path có thể khác.

## 8. Báo cáo hành động khắc phục, rollback và xác minh

### 8.1. Không gộp mitigation với permanent fix

| Giai đoạn | Mục tiêu | Ví dụ | Kết luận cần ghi |
| --- | --- | --- | --- |
| Detection | Phát hiện triệu chứng | 502 vượt ngưỡng | `DETECTED` |
| Triage | Khoanh nhóm/hop lỗi | TLS upstream origin .21 | `INVESTIGATING` |
| Mitigation | Giảm ảnh hưởng trước mắt | Drain .21 khỏi pool theo approval | `MITIGATED`, chưa sửa certificate |
| Permanent fix | Sửa cơ chế gây lỗi | Deploy chain đầy đủ trên .21 | `REMEDIATED` khi evidence xác nhận |
| Validation | Đo lại affected cohort/regressions | Same SNI/CA + production success | `VERIFIED_IN_SCOPE` |
| Observation | Theo dõi sau thay đổi | 5xx/PKIX/p99/target health | `MONITORING` |
| Closure | Chốt kết quả và action items | Incident reviewed | `CLOSED` theo quy trình |

Một service có thể **phục hồi nhờ traffic chuyển sang backup** dù root cause trên primary còn nguyên. Viết rõ “user impact mitigated, primary still faulty”, không báo “đã sửa tuyến” nếu chưa sửa.

### 8.2. Mỗi change phải có dấu vết

~~~text
Change ID: CHG-EXAMPLE-07
Owner: edge network + PKI
Approver: incident commander / change owner
Scope: only origin endpoint .21
Start/commit time: 10:07:00Z / 10:08:03Z
Before revision: edge config r43 (illustrative)
After revision: corrected chain config r44 (illustrative)
Expected: upstream certificate verification PASS with same SNI/CA
Rollback plan: approved version and safe route, not restore known-bad cert
Preflight: fingerprints verified through PKI owner
Canary: readonly HTTPS, same target IP/SNI/trust policy
Validation IDs: E-012 and E-016
Security: no keys, passwords, JWT in incident ticket
~~~

Ghi rõ **ai đã thực hiện, thiết bị/cluster/zone nào, đúng một biến đã đổi hay nhiều, config diff, hiệu lực thực tế và phản ứng ứng dụng**. Không viết “thử restart rồi ổn” khi restart làm mất TCP sessions và có thể che root cause.

### 8.3. Acceptance criteria cần có trước lúc sửa

Ví dụ điều kiện đạt theo một incident:

- Certificate chain/full trust path đúng với origin .21 tại **SNI và CA chính xác**.
- TLS upstream failures và HTTP 502 tại affected cohort trở về gần baseline với lượng traffic đủ.
- p95/p99 latency, retries và backend connection queue không còn bất thường.
- IP .20, region West, IPv4/IPv6 và các phương thức business quan trọng không regression.
- Source NAT identity, reverse route, firewall/inspection vẫn theo thiết kế.
- Existing-session continuity được kiểm nếu thay route/LB/HA ảnh hưởng state.
- Có **abort triggers** cho TLS trust khác dự kiến, route leak, 5xx tăng mới, mất observability/OOB.
- Rollback được phê duyệt; không quay lại config biết chắc sai chỉ vì “rollback tự động”.

**Không lập một acceptance criterion chỉ gồm “curl health returned 200 once”.**

### 8.4. Ví dụ bảng before/after có mẫu số

Tất cả là số giả định, cùng `upstream TLS connection attempt` unit:

| Phase | UTC window | .21 TLS verify failures/total | .20 failures/total | User symptom |
| --- | --- | --- | --- | --- |
| Baseline | 09:30–09:55 | 2/300 ≈ 0,67% | 1/310 ≈ 0,32% | Bình thường |
| Incident | 10:02–10:07 | 74/400 = 18,5% | 2/420 ≈ 0,48% | 502 và p99 tăng |
| Recovery | 10:09–10:29 | 1/600 ≈ 0,17% | 2/620 ≈ 0,32% | Trở về gần baseline |

Chỉ so trực tiếp khi reporter, sampling, request mix và unit giống nhau. Nếu .21 bị eject, không nhận traffic (`0/0`), việc không có errors **không chứng minh** .21 recovered. Ghi healthy target status và actual attempts after change.

### 8.5. Recovery event khác confirmation window

~~~text
10:08:03Z config r44 effective
10:08:05Z first canary HTTP 200
10:08:20Z first real client request 200
10:09–10:29Z cohort .21 1/600 failures; .20 stable
10:30Z incident command marks service recovered
~~~

Một canary thành công ở 10:08 **không đồng nghĩa** service recovered lúc 10:08. Phải ghi criterion stable window; nếu ngưỡng SLO yêu cầu 30 phút, không chọn 20 phút chỉ để có kết luận đẹp.

### 8.6. Đọc dữ liệu phục hồi với giả thuyết cạnh tranh

Error rate giảm có thể do:

- Load tự giảm hoặc upstream tự hồi phục.
- DNS caching/anycast shift chuyển traffic sang IP khác.
- Backend/LB ngừng chọn target lỗi.
- Retry policy thay đổi, che lỗi attempts.
- Metric reset/ingestion lag.
- Thay đổi đồng thời CA, route, timeout và proxy.

Do đó bằng chứng mạnh hơn là **same origin .21, same SNI/CA/traffic scope, exact certificate chain sửa, failure signature biến mất**, song song với before/after group metrics. Nếu thay nhiều biến cùng lúc, báo rõ causal confidence giảm.

### 8.7. Failover: ba kết quả cần tách

1. **New connection:** TCP/HTTPS mới qua đường B thành công.
2. **Existing connection:** TCP/gRPC/WebSocket phiên mở trước failover sống hay reset; NAT/conntrack/symmetric path.
3. **Application recovery:** App reconnect/retry, data replay/idempotency, HTTP p99 và business operation.
4. **Security/policy correctness:** Traffic vẫn đi đúng inspection/allowlist/egress identity và return route.

Nếu new `curl` PASS nhưng SSH cũ reset, ghi `new-flow PASS; session continuity FAIL`. Không báo “không gián đoạn” chỉ vì user dashboard tự reconnect.

## 9. Truyền thông, action items và giới hạn của báo cáo

### 9.1. Một câu root-cause tốt có cấu trúc

> “Trong scope edge-east→origin .21, lỗi xác thực TLS upstream xuất hiện vì certificate chain trình bày thiếu intermediate I. Gateway response flags/JSSE verification và chain fingerprint tại cùng IP/SNI cho thấy cơ chế này (E-003/E-009); origin .20 đối chứng PASS (E-010). Sau PKI-approved correction r44 (C-07), .21 TLS errors trở về baseline trong window E-016. Trigger tương quan là deploy r43; preventive gap là thiếu preflight full-chain verification. Chưa xác định vì sao packaging pipeline bỏ intermediate.”

Tách rõ **direct mechanism**, **trigger**, **contributing/process gap** và **chưa chứng minh nguyên nhân sâu**. Không gắn lỗi con người khi chỉ có process evidence.

### 9.2. Action item phải đo được

| Hành động | Owner | Done khi nào? |
| --- | --- | --- |
| Verify full server certificate chain ở mọi origin IP/SNI trước LB registration | PKI/edge | CI/canary fail đúng với chain thiếu intermediate |
| Alert per-origin upstream TLS verification errors | Observability/SRE | Fault injection lab có approval kích hoạt đúng alert |
| Ghi backend ID/route revision và response source vào logs | Platform | Query mẫu incident nối được flow |
| Document rollback/verification gates | Incident management | Runbook review và dry-run an toàn |
| Audit trust-anchor rotation across Java/proxy clients | Security/PKI | Fingerprint inventory và PKI review |

Trong ticket thật, bổ sung priority, owner cụ thể, target date và references do tổ chức xác nhận; không tạo deadline giả.

### 9.3. Hai mức báo cáo có thể dùng cùng dữ liệu

**Tóm tắt gửi stakeholder:**

> “Từ 10:02–10:08 UTC, một phần request đi qua edge East gặp HTTP 502. Lỗi tập trung tại TLS upstream tới origin .21, trong đó 74/400 attempts không xác thực được certificate. Chúng tôi triển khai chain đã được PKI xác minh theo change C-07. Theo dõi 20 phút sau khi áp dụng cho thấy cohort .21 giảm lỗi về gần baseline; tiếp tục rà các edges khác và bổ sung kiểm tra chain trước rollout.”

**Đoạn kỹ thuật:**

> “Client→edge TLS established và gateway trả 502 `upstream_tls_error`; edge→origin .21 gửi SNI `api.example.test` và verifier không xây dựng được path tới trust anchor vì thiếu intermediate I (E-003/E-009). Same CA/SNI tới origin .20 PASS (E-010). Sau correction, canary verify+HTTP PASS và unsampled counters của .21 1/600 failures (E-016).”

Không dùng “toàn hệ thống 100% hoạt động” khi chỉ đã đo một PoP/route.

### 9.4. Kết luận trung lập và có thể bàn giao

- Dùng “change r43 cùng thời điểm và có config diff phù hợp” thay vì “do đội X deploy ẩu”.
- Dùng “số liệu hiện tại chưa đủ để bác bỏ return-path hypothesis” thay cho “không thấy nên không có”.
- Ghi nguồn và confidence cho từng kết luận; người trực ca sau có thể tiếp tục từ H-ID đang mở.
- Phân biệt lỗi hệ thống, thiết kế quan sát, lỗi quy trình và owner của hành động; tránh phán xét cá nhân.

### 9.5. Bảo vệ artifact

Để khả năng audit không gây rò rỉ, lưu raw PCAP, firewall NAT maps, certificate details, HTTP headers, JWT/cookies, source IP cá nhân và JVM debug trong kho có RBAC/retention; báo cáo chính chỉ chứa mẫu đã redact và evidence IDs. Không công bố private keys, truststore passwords, mTLS keying material hoặc toàn bộ `jcmd VM.system_properties` vì có thể chứa secrets.

### 9.6. Báo cáo INTERIM vẫn có giá trị

~~~text
STATUS: INTERIM
Observed: TLS failures concentrated on origin .21 / edge East
Mitigation: removed .21 from rotation with approval
User impact: reduced after 10:10Z (measured cohort)
Hypothesis: certificate chain issue at .21
Not proven: precise deployment step dropping intermediate
Next evidence: PKI source chain, app truststore and edge config
Owner: PKI + edge
Risk: failback to .21 reintroduces failures until correction
~~~

Không áp lực “đã loại hết giả thuyết” khi incident đã được giảm ảnh hưởng nhưng một số hạng mục không có telemetry. Giữ `NOT_TESTED` minh bạch và chuyển follow-up.

## 10. Báo cáo sự cố mẫu hoàn chỉnh: chỉ một origin IP gây HTTP 502

Phần này là một **case giả định để học cách viết**, không có log hay hệ thống thật. Nó minh họa cách ghi đủ số liệu, chứng cứ, giả thuyết bị loại, action/validation nhưng vẫn để lộ vùng chưa biết.

### 10.1. Header và executive summary

| Thuộc tính | Giá trị minh họa |
| --- | --- |
| Incident ID | `INC-NET-20261208-008` |
| Severity | SEV-2 giả định, theo impact thực tế mới phân cấp |
| Trạng thái | `RESOLVED_IN_SCOPE; FOLLOW_UP_OPEN` |
| Owner | Edge/SRE, PKI, Network |
| Thời gian | Ngày 2026-12-08, mốc UTC |
| Ảnh hưởng | HTTP 502 trên cohort edge-east→origin .21 |
| Root-cause confidence | `CONFIRMED_IN_SCOPE` về server-sent chain thiếu intermediate |
| Tác động khác chưa xác minh | Region/clients ngoài scope edge-east và flow dài |

**Tóm tắt báo cáo (mẫu):**

> “Từ 10:02 UTC, một phần HTTPS requests tới `api.example.test` qua edge East nhận HTTP 502. Gateway logs và đối chứng TLS cho thấy lỗi tập trung ở upstream origin `203.0.113.21:443` khi SNI là `api.example.test`: certificate chain thiếu intermediate I, khiến edge không xác thực được origin. Trong 10:02–10:07 UTC, có 74/400 upstream TLS attempts tới .21 thất bại (18,5%); .20 cùng window là 2/420 (0,48%). Sau correction certificate chain r44 được PKI duyệt lúc 10:08, .21 giảm còn 1/600 trong 10:09–10:29 và client-facing 502 về baseline. Báo cáo chưa xác nhận vì sao bước packaging r43 bỏ intermediate; có action item bổ sung preflight full-chain validation.”

### 10.2. Kiến trúc và scope

~~~text
Client
  -> DNS api.example.test (A .20 and .21 candidates)
  -> CDN/edge-east terminates client TLS
  -> HTTPS upstream to origin .20 OR .21
      - origin .20: valid server certificate chain
      - origin .21: missing intermediate I after r43 rollout
  -> origin regional reverse proxy / backend app
~~~

**Affected scope:** Proxy upstream TLS leg tới .21 từ edge-east trong incident window. Một user client có thể nhận final success nhờ retry sang .20; không đánh đồng upstream 18,5% với user-facing error rate nếu chưa đếm logical requests. Chưa xác nhận khách hàng ở các vùng khác có bị ảnh hưởng hay không.

**Unchanged controls:** Client URL/SNI, CA policy/trust anchors của edge, origin port và request type được giữ giống nhau trong phép đối chứng .20 vs .21. Đây là điều cần chứng minh bằng E-IDs thật nếu thực hiện trong sản xuất.

### 10.3. Sổ chứng cứ

| ID | Loại/nguồn | Khoảng/thời điểm UTC | Giá trị đã quan sát trong ví dụ | Giới hạn |
| --- | --- | --- | --- | --- |
| E-001 | Client+edge access logs | 10:02–10:07 | HTTP 502 tập trung edge-east | User retry outcomes khác nhau |
| E-002 | Resolver logs | 10:04 | A-record candidates .20/.21 | App cache không hoàn toàn được biết |
| E-003 | Edge upstream TLS logs/counters | 10:02–10:07 | .21 có 74/400 verify fails, SNI api | Counter được giả định unsampled |
| E-004 | Approved OpenSSL probe | 10:05 | .21 verify failure với same SNI/CA | OpenSSL không phải edge JSSE |
| E-005 | Change audit | 10:00 | r43 deployed to origin .21 | Cần config diff để chứng minh tác dụng |
| E-006 | Edge metrics | 10:09–10:29 | .21 1/600, .20 2/620 | Traffic mix có thể khác baseline |
| E-009 | Certificate chain inventory | 10:05 | .21 thiếu intermediate I, leaf issuer là I | Cần bảo vệ certificate metadata |
| E-010 | Controlled IP .20 comparison | 10:05 | TLS+HTTPS PASS cùng SNI/CA | Cỡ mẫu/cùng proxy path cần ghi |
| E-012 | Post-fix canary | 10:08 | .21 trust path + HTTP success | Một canary chưa chứng minh toàn traffic |
| E-016 | App/edge recovery view | 10:09–10:29 | Client 502/p99 về gần baseline | Client final outcomes cần mẫu riêng |
| E-021 | Backend access logs | 10:04 | R-42 không tới app handler | Chỉ có giá trị khi log coverage đủ |

Các references trong bảng là **ID học thuật**. Với incident thật, chúng phải trỏ đến query snapshots/log bundles/PCAP có phân quyền; không chế tạo links hay giả mạo log.

### 10.4. Timeline có bằng chứng

| UTC | Sự kiện | Nguồn | Độ chắc chắn |
| --- | --- | --- | --- |
| 09:30–09:55 | Baseline .21 2/300 errors; .20 1/310 | E-015 (baseline metric, giả định) | OBSERVED trong case |
| 10:00:00 | r43 applied tới origin .21 | E-005 | OBSERVED |
| 10:02:00 | First known edge-east HTTP 502 spike | E-001 | OBSERVED; incident có thể bắt đầu trước |
| 10:03:00 | Alert fired, on-call acknowledged | E-013 (alert, giả định) | OBSERVED |
| 10:04:01 | Request R-42 tới edge, bị upstream TLS verify error | E-001/E-003 | OBSERVED |
| 10:04:30 | DNS hypothesis được đánh giá với socket IP của R-42 | E-002/E-001 | REJECTED_IN_SCOPE |
| 10:05:00 | Same SNI/CA thử .20 PASS, .21 FAIL | E-004/E-010 | SUPPORTED H3 |
| 10:05:30 | Chain inventory xác minh .21 thiếu intermediate I | E-009 | SUPPORTED/CONFIRMED |
| 10:06:00 | Sửa chain được PKI phê duyệt | Change C-07 | APPROVED |
| 10:07:00 | C-07 bắt đầu | Change audit | OBSERVED |
| 10:08:03 | Full chain config r44 active trên .21 | Change audit | OBSERVED |
| 10:08:05 | Canary TLS/HTTP tới .21 PASS | E-012 | OBSERVED, chưa phải stable recovery |
| 10:09–10:29 | .21 1/600 và cohort latency về baseline | E-006/E-016 | SUPPORTED RECOVERY |
| 10:30:00 | Incident chuyển MONITORING/CLOSED theo gates | Incident commander | Workflow event |

**Mốc cần cẩn thận:** Nếu logs thật có clock skew >1s thì thứ tự các events cách nhau vài trăm ms phải ghi khoảng sai số. Mốc baseline E-015 và alert E-013 phải có artifact thật khi áp dụng; không dùng ID giả mà không có dữ liệu gốc.

### 10.5. Các giả thuyết và phép bác bỏ

| ID | Giả thuyết | Evidence/đối chứng | Trạng thái và giới hạn |
| --- | --- | --- | --- |
| H1 | DNS trả NXDOMAIN, client R-42 không biết IP | R-42 có edge request ID và TCP/TLS đã tới edge; DNS answer có IP | `REJECTED_IN_SCOPE` cho R-42, không bác bỏ mọi DNS client |
| H2 | Client→edge TCP không kết nối được | Edge nhận và trả HTTP 502 cho R-42 | `REJECTED_IN_SCOPE` cho R-42 |
| H3 | Origin .21 server chain thiếu intermediate | E-003, E-004, E-009; same policy .20 PASS; fix cùng chain resolves | `CONFIRMED_IN_SCOPE` |
| H4 | Toàn bộ origin IPs đều không có listener | .20 có TLS/HTTP success và response counts | `REJECTED_IN_SCOPE` cho giả thuyết “tất cả” |
| H5 | App handler tự tạo 502 cho R-42 | Proxy `upstream_tls_error` trước gửi HTTP; app chưa nhận R-42 | `REJECTED_IN_SCOPE` nếu log coverage đầy đủ |
| H6 | IPv6 client leg gây toàn bộ 502 | Upstream edge→origin .21 IPv4 TLS chain lỗi, clients hỗn hợp | `REJECTED_IN_SCOPE` cho cơ chế trực tiếp này, không kiểm toàn IPv6 |
| H7 | Rollout pipeline luôn bỏ intermediate trên mọi edge | Chỉ có r43/.21 và một vài artifact | `NOT_TESTED` ở phạm vi toàn deployment |
| H8 | Proxy CA/truststore vừa bị thay | CA fingerprint unchanged (nếu E-ID xác nhận) | `REJECTED_IN_SCOPE` hoặc `NOT VERIFIED` nếu thiếu audit |
| H9 | Traffic burst là nguyên nhân chính | Lỗi verify theo chain/target, không chỉ load; .20 cùng tải tốt | `LOWER_PRIORITY`, chưa phủ định mọi overload |

**Điểm học thuật:** “Đã loại H1” phải ghi **dạng hẹp của H1**. Có thể có một lỗi DNS độc lập ở client ngoài nhóm R-42; không được xóa issue ấy khỏi báo cáo nếu có evidence riêng.

### 10.6. Direct cause, trigger và contributing factors

- **Direct cause (trong cohort):** Edge upstream TLS verification thất bại do .21 gửi thiếu intermediate certificate I.
- **Trigger có evidence:** Config revision r43 được deploy vào origin .21 trước khi lỗi tăng; diff/chain inventory chứng minh thay đổi ảnh hưởng server-sent chain.
- **Mechanism:** Gateway không tin origin TLS leg → tạo HTTP 502 cho client → SDK retries sang origin khác ở một số requests → final outcomes và latency bị tác động.
- **Contributing condition:** Preflight chỉ kiểm TCP/health endpoint hoặc không verify full chain ở từng SNI/IP. Điều này cần evidence pipeline để xác nhận, không đoán.
- **Still unknown:** Vì sao certificate packaging/rollout process bỏ intermediate và ai/chức năng nào cần thêm gate; chưa có review đầy đủ.

Nếu không có config diff cho r43, chỉ được ghi “temporal association” thay cho “trigger proven”.

### 10.7. Khắc phục và xác minh kết quả

**Mitigation:** Được phép drain .21 nếu sự cố nghiêm trọng để giảm 502, ghi rõ .21 không còn traffic → `0/0=N/A`, chưa chứng minh cert của .21 đã được sửa.

**Permanent remediation:** PKI/server owner triển khai full-chain certificate r44 vào đúng origin .21, tất cả vhosts/SNI liên quan theo config được duyệt; không thay truststore client theo phỏng đoán hoặc tắt verification.

**Validation:** Ghim đúng .21 và SNI/CA, xác minh chain fingerprint trước/sau, thực hiện canary read-only, đo per-target TLS error rates và client-facing 502/p99 trong cùng loại cohort. Kiểm tra .20, region West, IPv4/IPv6, HTTP2/gRPC và re-used connections để phát hiện hồi quy.

**Recovery status:** `VERIFIED_IN_SCOPE` sau 20 phút quan sát và số mẫu đủ trong dữ liệu minh họa, **không** khẳng định tất cả region/tenant trên thế giới đã được xác minh.

### 10.8. Follow-up và rủi ro còn lại

1. PKI owner bổ sung preflight kiểm đầy đủ server-sent chain trên mọi origin IP/SNI (proof: invalid-chain canary phải fail).
2. Edge owner bật alert theo `upstream_tls_verify_failures` per target/pool thay vì chỉ global 502.
3. Observability owner thêm `response_origin`, actual target IP, TLS error reason và request ID.
4. Release owner xem config diff/artifact provenance, xác minh rotation và cross-signed/intermediate policies.
5. Incident commander xác minh liệu nhóm IPv6/HTTP2 khác có lỗi đồng thời không; nếu chưa có dữ liệu, ghi NOT VERIFIED.
6. Security owner kiểm soát raw JSSE, certificate metadata, logs và retention; không upload private keys.

**Bài học:** Một báo cáo tốt cho biết **vì sao** DNS/TCP/app-handler hypotheses bị bác bỏ trong scope, không chỉ viết “đã kiểm tra mọi thứ đều OK”. Đồng thời nó phải chứng minh TLS chain được sửa trên target thực đã lỗi, không chỉ một request bất kỳ trả 200.

## 11. Ba biến thể báo cáo: không phải sự cố nào cũng là TLS

### 11.1. Tình huống A — VPN failover: kết nối mới PASS nhưng phiên cũ reset

**Triệu chứng:** Sau khi VPN chuyển Tunnel A→B, client new HTTPS `curl` 200, nhưng SSH và gRPC connections đang chạy trước chuyển đường reset.

**Evidence có thể cần:**

| ID | Nguồn | Tín hiệu |
| --- | --- | --- |
| V-001 | BGP/route/FIB logs | Next hop của prefix chuyển A→B tại T3 |
| V-002 | IPsec/SA counters | Packets bắt đầu encrypt/decrypt qua B |
| V-003 | Gateway HA/NAT/conntrack | C1 5-tuple/mapping trên A không có ở B |
| V-004 | Client TCP capture | C1 RST/retransmits, new C2 success |
| V-005 | App/gRPC logs | Stream reconnect và message replay |
| V-006 | Cloud return FIB | Source sau NAT có path về đúng tunnel B hay không |

**Giả thuyết đã loại một phần:**

- H1 “Tunnel B hoàn toàn down” bị bác bỏ bởi new TCP/TLS C2 qua B PASS + tunnel counters two-way. Không kết luận B healthy với mọi subnet/service.
- H2 “BGP chưa hội tụ” có thể bị bác bỏ nếu FIB B được cài **trước** C1 reset và C2 hoạt động; vẫn phải kiểm source/VRF, more-specific static routes.
- H3 “C1 giữ nguyên session identity” bị bác bỏ nếu NAT mapping/5-tuple thay, app reconnect; đây là bằng chứng session continuity FAIL.
- H4 “Cloud return path đúng cho mọi prefix” chưa thể loại nếu chỉ thử một source IP.

**Kết luận đúng:** `new-flow recovery PASS, existing-session continuity FAIL`. Một tunnel/BGP up không chứng minh stateful HA. Không đánh dấu toàn bộ sự cố đã resolved nếu hợp đồng yêu cầu giữ long-lived connections. Báo cáo phải có approval, abort/rollback và kiểm failback riêng.

### 11.2. Tình huống B — IPv6 response lớn stall, DNS không phải nguyên nhân trực tiếp

**Triệu chứng:** Client IPv6 kết nối TCP/TLS và GET nhỏ PASS, nhưng HTTP response lớn qua một overlay bị timeout; IPv4 cùng endpoint/gần thời điểm PASS.

**Evidence:**

- Network capture thấy TCP/IPv6 retransmissions của size lớn, ICMPv6 Packet Too Big thiếu hoặc không tới sender.
- A/AAAA/actual socket IPv6 và route path được ghi cụ thể.
- Server logs ghi gửi response bytes nhưng client chỉ nhận một phần.
- Trên cùng client/route, packet nhỏ PASS, packet lớn FAIL theo ngưỡng kích thước.
- Overlay/IPsec overhead và effective PMTU/MSS được đo, không suy từ interface MTU đơn lẻ.

**Bảng giả thuyết:**

| H | Phép dự đoán | Kết quả mô tả |
| --- | --- | --- |
| H-DNS: NXDOMAIN | Không thể chọn IP, không có TCP | `REJECTED_IN_SCOPE` cho flows đã có TLS |
| H-TLS-CA: root thiếu | Validation error trước ứng dụng | `REJECTED_IN_SCOPE` nếu handshake/identity verified và request nhỏ trả 200 |
| H-MTU: PMTU blackhole | Large-flight loss/PMTUD PTB problem | `SUPPORTED` nếu capture hai chiều và size threshold |
| H-App: body size limit | HTTP 413/4xx hoặc server log reject | `NOT VERIFIED` nếu chưa có app log/response source |

**Kết luận:** PMTUD là giả thuyết ưu tiên, nhưng **không đánh dấu CONFIRMED** trước khi đối chiếu ICMP/capture completeness/size controlled tests. Không giảm MTU toàn mạng hoặc tắt IPv6 chỉ dựa trên một curl large payload timeout.

### 11.3. Tình huống C — Một backend trả 503; overall rate thấp

**Triệu chứng:** Global user-facing error 0,8% nhưng nhóm backend B trong AZ-B có 18% failed attempts. Gateway retry B→A tạo final success ở nhiều requests.

**Evidence:**

- Gateway per-target attempts/5xx cùng window, response origin và selected Pod UID/revision.
- Backend B app logs và DB pool/queue saturation.
- Retry amplification và p99 client, không chỉ HTTP final 200.
- Deployment revision/zone của các Pods để tách confounder.
- Health check endpoint riêng không đại diện business method.

**Giả thuyết loại được:** H “mọi backend đều lỗi” không phù hợp nếu A/C có nhiều requests thành công cùng route/time. H “DNS NXDOMAIN giải thích HTTP 503” không phù hợp với requests đã tới gateway và được route B. H “B có lỗi do mạng AZ” **chưa bị loại cũng chưa được chứng minh** nếu app/DB pool saturation và route telemetry chưa đủ.

**Kết luận:** Báo cáo nhóm B riêng, không lấy global 0,8% để bỏ qua critical cohort. Nếu lỗi là DB pool, fix app/dependency theo owner thay vì thay WAN/firewall.

### 11.4. Một số khác biệt quan trọng giữa ba báo cáo

| Vấn đề | VPN failover | IPv6 PMTU | Backend 503 |
| --- | --- | --- | --- |
| Đơn vị đo | Connection C1/C2 + app stream | TCP packet/HTTP request | Upstream attempt + logical request |
| Điểm quan sát chính | Gateway/conntrack/route/PCAP | Client/server/tunnel captures | LB/Envoy/app/DB trace |
| Dự đoán bác bỏ | B down hoàn toàn vs C2 PASS | DNS failure vs established TCP | All backends fail vs per-target success |
| Recovery criterion | New + existing + policy | Payload-size/family/PMTU | User SLO + B target health |
| Rủi ro khi “sửa thử” | Route asymmetry/state loss | MTU side effects, ICMP policy | Retry storm/load, unsafe restarts |

## 12. Mẫu báo cáo có thể sao chép cho một incident mới

Mẫu sau là **khung Markdown**, không phải báo cáo đã điền. Người điều tra phải thay mọi placeholder bằng nguồn evidence thực hoặc đánh dấu `UNKNOWN`. Không làm mất raw timestamp, filter và origin của metric khi tổng hợp.

~~~~markdown
# Incident [INC-ID] — [triệu chứng ngắn, không quy nguyên nhân trước evidence]

**Status:** INVESTIGATING / MITIGATED / VERIFIED_IN_SCOPE / CLOSED  
**Severity/impact:** [định nghĩa theo tổ chức, có số liệu]  
**Start estimate:** [ISO 8601 UTC, độ bất định]  
**Detected at:** [ISO 8601 UTC]  
**Stable recovery at:** [ISO 8601 UTC hoặc NOT VERIFIED]  
**Owner(s):** [đội chức năng, incident commander, change owner]  
**Prepared/reviewed:** [người duyệt, revision, date]

## 1. Executive summary
[2–5 câu: when, who/where, symptom, mitigation, current confidence.]

## 2. Impact and exact scope
- Logical requests failed / total: [N / D; window; reporter]
- Upstream attempts failed / total: [N / D; window; reporter]
- Affected / unaffected cohorts: [backend, AZ, client source/egress IP,
  destination IP, IPv4/IPv6 per leg, SNI/route/protocol]
- Latency/p95/p99 / retries: [before/during/after, unit]
- Unknown scope and data quality: [sampling, gaps, skew]

## 3. Architecture and flow
[Client -> DNS -> NAT/proxy -> CDN/LB -> backend -> dependency]
[For each leg: source IP:port, destination IP:port, protocol/family,
 TLS termination and return path.]

## 4. Timeline (UTC)
| UTC event time | Event | Evidence ID | Confidence/clock caveat |
| --- | --- | --- | --- |
| [T0] | First known symptom | [E-...] | [uncertainty] |
| [T1] | Alert detected | [E-...] | [...] |
| [T2] | First safe experiment | [E-...] | [...] |
| [T3] | Approved mitigation | [change ref] | [...] |
| [T4] | Stable recovery | [metric ref] | [...] |

## 5. Observations and evidence
| E-ID | Observer | Window/filters | Observation | Sampling/limits | Link |
| --- | --- | --- | --- | --- | --- |
| E-001 | [client/edge/etc] | [...] | [...] | [...] | [RBAC link] |

## 6. Hypotheses and falsification
| H-ID | Falsifiable prediction | Test/evidence | Status | Scope/limitations |
| --- | --- | --- | --- | --- |
| H1 | [...] | [...] | REJECTED_IN_SCOPE | [...] |
| H2 | [...] | [...] | SUPPORTED | [...] |
| H3 | [...] | [...] | NOT_TESTED | [...] |

## 7. Root cause, trigger and contributors
- Direct mechanism: [CONFIRMED/SUPPORTED/UNKNOWN, evidence]
- Trigger and change correlation: [what was deployed and why causal]
- Contributing factors: [policy, monitoring, retries, architecture]
- What is *not* proven: [...]

## 8. Change, containment and rollback
| Time | Change ID | Owner/approval | Scope | Before/after revision | Result |
| --- | --- | --- | --- | --- | --- |
| [...] | [...] | [...] | [...] | [...] | [...] |
Rollback / abort criteria: [...]

## 9. Validation
- Canary and same-path proof: [FQDN/IP/SNI/source/family/method]
- Affected cohort recovery: [failed/total, time, comparison baseline]
- Global regressions: [other regions, protocols, NAT/return path]
- Session continuity when relevant: [old vs new]
- Monitoring window and limitations: [...]

## 10. Follow-up
| Item | Owner | Priority/due | Evidence of completion |
| --- | --- | --- | --- |
| [...] | [...] | [...] | [...] |

## 11. Restricted evidence and review
[Redaction, access/retention, reviewer, doc revision.]
~~~~

### 12.1. Cách dùng template mà không tạo kết luận giả

- Khi `Start estimate` không biết, ghi khoảng [last-known-good, first-known-bad], **không tự chọn** mốc deploy làm bắt đầu lỗi.
- Khi `Root cause` chỉ là giả thuyết, ghi `SUPPORTED` kèm phép thử tiếp theo, không điền `CONFIRMED`.
- Khi một group không có request, ghi `N/A (0 denominator)`; không điền “0% errors”.
- Khi rollback khôi phục service nhưng chưa sửa lỗi gốc, ghi `MITIGATED` và mở follow-up.
- Khi chưa có reverse-side capture, ghi `NOT VERIFIED` cho return route.
- Khi không có quyền PCAP, yêu cầu evidence từ owner; không tự nâng quyền và không ghi “packet không tồn tại”.
- Cập nhật timeline cùng evidence IDs khi có thông tin mới; giữ revision/audit history để không sửa lại lịch sử mà không giải thích.

### 12.2. Phiên bản báo cáo cho ca trực 5 phút

Trong lúc incident còn diễn ra, có thể gửi bản ngắn:

~~~text
STATUS / SEVERITY:
WHAT: exact client symptom and error phase
WHEN: first known error + UTC timestamp quality
WHERE: affected source/dest/region/family/backend
HOW MANY: failed/total + unit/window + confidence
TOP EVIDENCE: E-IDs and one-line observations
TOP HYPOTHESES: H-IDs with status
MITIGATION: change/owner/approval/abort/rollback
NEXT SAFE MEASURE: who/what/when
UNKNOWN: explicit gaps and risks
~~~

Sau khi ổn định, mở rộng bằng template đầy đủ. **Tốc độ thông báo** không cho phép hy sinh độ trung thực về confidence và scope.

## 13. Bài tập thực hành và đáp án định hướng

### Bài A — Viết lại câu “mạng chập chờn”

**Đề:** Ticket ghi “Mạng lỗi lúc 10 giờ, DNS bình thường và reboot xong hết”. Viết thành thông tin cần có trước khi chốt báo cáo.

**Đáp án:** Cần exact FQDN/source/dest/port, client error type, time UTC/timezone, affected cohort, requests failed/total, DNS query/log và actual socket IP, reboot change ID và before/after metrics. Hiện chưa đủ dữ kiện xác định root cause. Ghi `OBSERVED` cho reboot và giảm lỗi nếu có metrics, `NOT VERIFIED` cho DNS/root cause.

### Bài B — Lệch timezone

**Đề:** Client log `17:02:05.120+07:00`, edge log `10:02:05.118Z`. Có cách nhau 7 giờ không?

**Đáp án:** Không. Client tương ứng `10:02:05.120Z`, lệch 2 ms theo timestamps. Nếu chưa xác minh NTP/clock offset, không lấy 2 ms làm latency mạng.

### Bài C — First observed không phải true start

**Đề:** Alert nổ 10:05, first stored error lúc 10:02, hệ thống thiếu log trước 10:00. Incident bắt đầu lúc nào?

**Đáp án:** Chỉ có thể nói **first known symptom 10:02**, thời điểm thực có thể sớm hơn. Ghi `start estimate` và giới hạn log. Không gán 10:05 là start chỉ vì đó là mốc alert.

### Bài D — Counter reset

**Đề:** Gateway TLS error counter trước restart là 900, sau restart là 12. Người trực nói errors giảm 888. Đúng không?

**Đáp án:** Sai vì counter reset; phải tính rate/delta có xét reset, cùng scrape window/reporter và denominator, rồi kiểm client outcomes. Số tuyệt đối counter sau restart không so trực tiếp trước.

### Bài E — Có 503 nhưng app logs không có request

**Đề:** Client nhận 503, backend app log không thấy R-42. Đã chứng minh backend không được gọi?

**Đáp án:** Chưa. Cần xác minh logs không sampled, đúng Pod ID/namespace/time, request ID propagated, chưa bị log ingestion delay. Proxy `no healthy upstream`/circuit breaker flags hỗ trợ lỗi trước app handler, nhưng kết luận phải giới hạn.

### Bài F — Một request bị retry

**Đề:** Có 100 logical requests, 125 upstream attempts, 20 failed attempts, 3 final failed requests. Báo cáo gì?

**Đáp án:** User-facing failed rate `3/100=3%`, upstream failed attempt rate `20/125=16%`, retry amplification `125/100=1.25×`. Không báo “16% user bị lỗi”.

### Bài G — Không có mẫu

**Đề:** Sau khi drain origin .21, lỗi là 0/0. Có được ghi “.21 0% lỗi, đã sửa”?

**Đáp án:** Không; `0/0=N/A`. Drain là mitigation làm traffic tránh origin, chưa xác minh .21. Chỉ báo `MITIGATED`, cần canary/production traffic trở lại .21 và chain validation trước khi xác nhận remediation.

### Bài H — Bác bỏ DNS đúng phạm vi

**Đề:** 24 failed HTTP requests đều có valid IP và TCP established tới edge. Có thể viết “DNS toàn cầu không lỗi” không?

**Đáp án:** Không. Chỉ `REJECTED_IN_SCOPE` cho giả thuyết “24 requests này thất bại vì không resolve được IP”; DNS resolver khác, times khác, split DNS hoặc DNS64 chưa được kiểm.

### Bài I — Traceroute và firewall

**Đề:** Traceroute thiếu hop thứ ba rồi timeout. Operator ghi “FW3 chắc chắn drop application traffic”. Đúng?

**Đáp án:** Chưa. ICMP filtering, route ECMP, asymmetric return hoặc hop không phản hồi có thể xảy ra. Cần TCP/443 flow logs, firewall rule hit, capture trước/sau và return path để xác định drop.

### Bài J — Chain trust và HTTP 502

**Đề:** Client→edge TLS thành công và edge trả HTTP 502. Operator loại TLS khỏi mọi giả thuyết. Có đúng?

**Đáp án:** Không. Edge→origin là TLS leg độc lập; origin cert chain/SNI/mTLS có thể lỗi, proxy tự trả 502. Báo cáo cần TLS termination boundaries và edge upstream error details.

### Bài K — Bằng chứng “lệnh thành công”

**Đề:** OpenSSL `s_client` có dòng CONNECTED; Java vẫn hostname mismatch. Có thể bác bỏ TLS/SNI hypothesis?

**Đáp án:** Không. Phải có `-servername`, `-verify_hostname`, `-verify_return_error` và CA bundle tương ứng; CONNECTED chủ yếu cho biết TCP kết nối được, không chứng minh certificate identity accepted.

### Bài L — Tính tỷ lệ trước và sau

**Đề:** Trước sửa 74 failed/400 attempts, sau sửa 1/600 attempts tại cùng target. Tỷ lệ lần lượt?

**Đáp án:** Trước `18,5%`, sau `0,167%`. Muốn kết luận remediation cần same SNI/trust policy, target nhận traffic thực, logging completeness, baseline, regression và biến thay đổi không bị confounded.

### Bài M — Route hội tụ nhưng SSH cũ reset

**Đề:** BGP backup và new HTTPS probe đều PASS, SSH cũ reset. Báo gì?

**Đáp án:** `new-flow recovery PASS; existing-session continuity FAIL`. Xác minh NAT/conntrack/state sync, 5-tuple và return route; không nói zero downtime chỉ vì BGP backup UP.

### Bài N — Giả thuyết không test được

**Đề:** Không có cloud return-side logs trong incident VPN. H giả thuyết asymmetric return nên có trạng thái gì?

**Đáp án:** `NOT_TESTED`/`INCONCLUSIVE`, ghi thiếu FIB/flow logs và owner cần cung cấp, không đánh dấu `REJECTED` hoặc `CONFIRMED`.

### Bài O — Tương quan deploy và root cause

**Đề:** Deploy r43 lúc 10:00, incident bắt đầu 10:02. Có chắc deploy gây lỗi?

**Đáp án:** Chưa. Cần change diff, traffic/certificate/route behavior và controlled fix/rollback. Nếu đồng thời có upstream certificate rotation, traffic spike hoặc CDN reroute, phải phân biệt. Temporal correlation ≠ causality.

### Bài P — Giả thuyết được sửa nhưng nguồn lỗi chưa được biết

**Đề:** Rollback giảm 502, nhưng chưa biết nó thay CA, DNS routing hay TCP timeout. Ghi `CONFIRMED ROOT CAUSE` được không?

**Đáp án:** Không. `MITIGATED` và `SUPPORTED` cho giả thuyết, ghi danh sách biến đổi cùng rollback, cần isolate mechanism ở lab/canary và kiểm impact trên affected cohort.

### Bài Q — Hai lỗi cùng lúc

**Đề:** Một nhóm mobile IPv6-only gặp PMTU stall, nhóm client IPv4 khác nhận proxy 503 do overload. Báo một nguyên nhân chung được không?

**Đáp án:** Không nếu signatures/hops khác nhau. Cần hai H/causal chains và cohort/mẫu số riêng, dù cùng incident umbrella; đừng gộp mọi request vào “IPv6 network issue”.

### Bài R — Lỗi gRPC và HTTP 200

**Đề:** Gateway báo HTTP/2 status 200 nhưng RPC `grpc-status=UNAVAILABLE`. Báo success hay failure?

**Đáp án:** Theo gRPC operation đây có thể là lỗi. Báo cả HTTP transport status và gRPC application status, stream ID và deadline, không lấy HTTP 200 làm user success mặc định.

### Bài S — Packet capture không thấy packet

**Đề:** PCAP trên host eth0 không thấy SYN, người trực nói client chưa gửi. Có chứng minh được?

**Đáp án:** Không. Có thể sai namespace/interface, packet qua VPN outer tunnel, NAT đổi tuple, filter sai hoặc capture drops. Cần xác minh điểm quan sát, source tap và client socket capture.

### Bài T — Phiên dài và kiểm chứng sau failover

**Đề:** New WebSocket kết nối được sau khi đổi route, existing WebSocket trước failover mất phiên. Có được đóng incident với tiêu chí “all sessions preserved”?

**Đáp án:** Không. Báo new connection PASS, existing session FAIL; nếu hợp đồng chỉ yêu cầu application reconnect thì ghi app-level recovery riêng với message loss/dedup. Không gọi hai tiêu chí là một.

### Bài U — Evidence register và bí mật

**Đề:** Ai đó đính kèm raw `jcmd VM.system_properties` chứa keystore passwords và full PCAP vào ticket public để bảo vệ root-cause conclusion. Có nên?

**Đáp án:** Không. Redact, lưu raw artifacts theo RBAC/retention, chỉ dẫn evidence ID và các metadata cần thiết (hash, timestamps, source/scope). Không tiết lộ keys, secrets, credentials.

### Bài V — Phản hồi ứng dụng “200” đến sau deadline

**Đề:** Backend log 200 lúc 10:02:06, client timeout lúc 10:02:05. Có thể ghi user success?

**Đáp án:** Không dựa vào backend 200. Cần client final status, trace correlation và clock skew. Backend hoàn thành sau client deadline là khả năng, nhưng chưa tự chứng minh client nhận response.

### Bài W — Giả thuyết theo AZ

**Đề:** Toàn bộ failed requests ở AZ-B, nhưng chỉ AZ-B chạy revision r43. Có thể loại software bug và xác nhận zone networking hỏng?

**Đáp án:** Không. Region/zone và revision là confounders; cần per-revision/per-zone app logs/route/DB dependency/canary. Ghi `SUPPORTED` cho giả thuyết cho đến khi có evidence cô lập.

### Bài X — Thiết kế câu kết luận hoàn chỉnh

**Đề:** Viết lại “Đã sửa mạng, ổn rồi” sau thay certificate chain của .21.

**Đáp án minh họa:** “Tại edge-east→origin .21 với SNI api.example.test, TLS path validation thất bại do server thiếu intermediate I (E-003/E-009). PKI owner áp chain đã duyệt tại 10:08:03Z (C-07). Trong 10:09–10:29Z, cùng target nhận 600 TLS attempts và chỉ một verify failure, so với 74/400 trước sửa; client-facing 502/p99 về baseline (E-006/E-016). Chưa xác minh các edges ngoài scope và chưa hoàn tất root-cause analysis cho certificate packaging pipeline.”

## 14. Checklist hoàn thiện báo cáo

1. Tiêu đề ghi **triệu chứng**, không mặc định root cause khi chưa có evidence?
2. Có incident ID, severity/status, owner, writer/reviewer, timezone và revision?
3. Tóm tắt một đoạn: what/when/who/impact/action/current confidence?
4. Định nghĩa đúng client source, destination FQDN/IP:port, protocol, request method, SNI/Host?
5. Đã vẽ đúng proxy/LB/NAT/mesh hops và TLS/TCP termination boundaries?
6. Có tách user-facing logical requests và upstream attempts trong metrics?
7. Tử số/mẫu số/cửa sổ/observer/sampling của mọi phần trăm đã rõ?
8. Đã ghi no-traffic `0/0=N/A` thay vì “0% lỗi”?
9. Có phân nhóm backend instance/revision, region type/AZ, source IP sau NAT, destination IP và IPv4/IPv6 đúng leg?
10. Có baseline, incident window, mitigation window và stable recovery window?
11. T0 có đúng là first known symptom, không tự gán true start?
12. Timeline có UTC/ISO 8601 và giữ raw timestamps/timezone?
13. Có clock skew/NTP, độ phân giải, ingest lag và thứ tự bất định khi cần?
14. Có mốc detection, triage, experiments, approval, config effective, canary, stable recovery?
15. Mỗi khẳng định đều có **E-ID** và observer/filter/time thích hợp?
16. Có evidence register với nguồn artifact, limitations, access control và retention?
17. Đã phân biệt packet không thấy do drop thật vs sai tap/filter/NAT/ECMP/PCAP loss?
18. Có đối chiếu DNS A/AAAA với actual socket IP, chứ không chỉ `dig` sau sự cố?
19. Có tách FIB route lookup khỏi actual forward/return packet flow?
20. Có kiểm chứng TLS SNI/CA/cert path/hostname mà không disable verification?
21. HTTP 502/503/504 có response source, proxy flags và backend app evidence?
22. Có ghi H-ID với dự đoán, phép thử bác bỏ, threshold, status và scope?
23. `REJECTED_IN_SCOPE` có đúng evidence đủ bao phủ, không suy rộng cả hệ?
24. `NOT_TESTED/INCONCLUSIVE` có owner và phép thử tiếp thay vì bị xóa?
25. Có tách direct mechanism, triggering change, contributing factors và preventive process gaps?
26. Mitigation khác permanent remediation và result của từng giai đoạn rõ?
27. Mọi thay đổi có change ID, approver, exact scope, before/after version, effect và rollback?
28. Có acceptance và abort gates **trước** change?
29. Validation đã test đúng **affected cohort** và regression ở cohorts khác?
30. Có đánh giá new connections và existing-session continuity nếu thay route/HA/NAT/LB?
31. Có tính p95/p99, retries, throughput và business SLO khi thích hợp?
32. Có biết lỗi có thể “hết” vì target bị drain, traffic giảm hoặc sampling lag?
33. Có follow-up action items với owner/done criteria, không tự bịa deadlines?
34. Có redact IP/tokens/keys/PCAP và tuân RBAC/retention?
35. Có người độc lập đọc báo cáo hiểu được **điều đã chứng minh, điều đã bác bỏ và điều chưa biết**?

## Ghi nhớ

**Báo cáo sự cố tốt là một lập luận kỹ thuật có thể kiểm toán, không chỉ bản tường thuật thao tác.** Mỗi claim phải có sự kiện quan sát, nguồn, thời gian, scope và hạn chế; mỗi giả thuyết phải có dự đoán có thể bác bỏ và lý do giữ/loại trong phạm vi được kiểm tra. Timeline phải phân biệt event time, ingest time, clock skew, first known failure và stable recovery. Kết luận khắc phục chỉ có giá trị khi **cùng nhóm đã lỗi** được đo lại với tử số/mẫu số đúng, kết nối/đường về và security policies vẫn phù hợp, không chỉ một `curl` thành công. Khi evidence thiếu, ghi `NOT VERIFIED` và giao owner cụ thể; khi sửa, ghi change, canary, abort và rollback. Mục tiêu cuối cùng là giúp đội xử lý **ra quyết định dựa trên chứng cứ**, giảm tái diễn và không làm phát sinh lỗi mới do thay cấu hình theo phỏng đoán.
