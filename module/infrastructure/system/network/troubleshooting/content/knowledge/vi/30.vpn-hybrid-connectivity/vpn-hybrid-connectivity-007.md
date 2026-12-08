# Đối chiếu thời điểm thương lượng lại khóa với kết nối bị gián đoạn

Một hệ thống đặt hàng ở trung tâm dữ liệu gọi API trong mạng đám mây qua VPN site-to-site. Cứ gần 60 phút, ứng dụng xuất hiện vài kết nối TCP timeout, sau đó tự hồi phục. Trên thiết bị VPN có dòng log `CHILD_SA rekeying` gần thời điểm lỗi, nên nhóm vận hành vội kết luận “VPN tự cắt kết nối mỗi giờ”. Tuy nhiên, việc rekey xuất hiện cùng thời điểm gián đoạn **chỉ là tương quan thời gian**. Cần biết liệu SA mới đã thương lượng và được cài đặt trước khi SA cũ hết hạn, hai phía có SPI mới tương ứng, gói ESP thực đi đến đâu, hay cùng lúc đó có BGP flap, NAT mapping timeout hoặc failover sang tunnel thứ hai.

Tình huống khác: IKEv2 SA mới được thương lượng thành công, gateway log `rekey completed`, nhưng phía cloud tiếp tục tăng bộ đếm gói mã hóa outbound mà on-prem không tăng inbound/decrypt. Vấn đề có thể là selector/route, SPI không còn hợp lệ ở bên nhận, firewall chặn UDP/4500, đường internet chiều về, hoặc bộ đếm được đọc ở gateway không đúng phiên. Trong trường hợp này **không đủ bằng chứng** để gọi “lỗi thuật toán thương lượng khóa” chỉ vì app fail sau rekey.

Bài thuộc chương **VPN và kết nối lai** của module `NETWORK_TROUBLESHOOTING`. Module rèn quy trình đi từ triệu chứng/phạm vi ảnh hưởng qua DNS, IP, routing, TCP, TLS và HTTP, dùng công cụ đo, packet capture và log để khoanh vùng nguyên nhân thay vì thay đổi cấu hình theo phỏng đoán. Bài này tập trung vào **cách đối chiếu dòng thời gian IKE/IPsec rekey với đứt quãng data plane**, không phải hướng dẫn phá mã, trích xuất khóa hoặc đổi policy bảo mật tùy tiện.

> **An toàn và phạm vi:** Các địa chỉ thuộc `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` và các private CIDR trong bài là ví dụ. Logs VPN có thể chứa peer public IP, danh tính certificate, security association (SA) parameters và selector nhạy cảm; một số lệnh kernel dump có thể **hiển thị key material** tùy hệ thống. Chỉ thu các trường cần thiết, kiểm soát RBAC, che danh tính/khóa khi chia sẻ. Không thay proposal, PSK, certificate, lifetime, PFS, DPD, NAT-T, BGP timer, failover preference, không reset tunnel/flush SA hoặc bật debug verbose lâu trên production khi chưa có owner, change plan và rollback. Mọi lệnh đo lưu lượng vẫn tạo tác động cần được cho phép.

---

## 1. Kết quả học tập mong đợi

Sau bài học, bạn có thể:

1. Phân biệt **IKE SA** (kênh điều khiển/khóa) và **CHILD SA/ESP SAs** (dùng bảo vệ traffic) cùng cách rekey riêng.
2. Giải thích **soft lifetime**, **hard lifetime**, expiration theo thời gian/bytes và vai trò của overlap SA cũ/mới.
3. Phân biệt IKEv2 `CREATE_CHILD_SA`, IKE SA rekey và **reauthentication**; không gộp mọi dòng log thành một “Phase 2 restart”.
4. Nhận biết tương đương khái niệm IKEv1 Main/Aggressive Mode và Quick Mode nhưng không áp máy móc thuật ngữ “Phase 1/Phase 2” lên IKEv2.
5. Dùng SPI, inbound/outbound SA installation, packet/byte counters và replay/drop counters để nhận diện khả năng mất đồng bộ.
6. Phân biệt lỗi proposals/PFS/DH/traffic selectors/authentication với lỗi NAT-T, UDP 500/4500, ESP protocol 50, firewall hoặc đường internet.
7. Đồng bộ mốc thời gian logs, tính clock skew/log delay và dựng chuỗi **trước – trong – sau rekey**.
8. Cô lập tình trạng DPD/retransmit, IKE fragmentation/MTU, IKE SA collision, rekey overlap và hard expiry.
9. Phân biệt **rekey → data plane impact** với BGP flap/route failover, tunnel preference, NAT idle timeout, HA switch hoặc app timeout.
10. Kiểm tra VPN Linux/strongSwan, trạng thái kernel XFRM, routes, packet capture có giới hạn và các logs cloud VPN tương ứng theo quyền.
11. Thiết kế các phép thử TCP/TLS/HTTP, ICMP và routing có đối chứng mà không làm thay đổi production crypto policy.
12. Viết báo cáo có chronology, flow 5-tuple, SA/SPIs, selectors, outcome, bằng chứng phản chứng và mức độ chắc chắn.

## 2. Sơ đồ các lớp cần nối lại khi điều tra

```text
Application on-prem: 10.10.4.20:51872
   |
   | HTTPS -> 10.40.8.15:443
   v
On-prem kernel route / policy / local firewall
   |
   v
IPsec gateway A: IKE control + CHILD/ESP SA outbound
   |  Outside public source: 198.51.100.10
   |  UDP/500 or UDP/4500 (IKE/NAT-T) and ESP where applicable
   v
Internet / ISP / NAT / edge firewall
   |
   v
Cloud VPN endpoint B: matching inbound CHILD/ESP SA
   |
   v
Cloud gateway routing / VPC/VNet routes / SG or ACL
   |
   v
Cloud API: 10.40.8.15:443
   |
   +---- TCP reply travels back on independently selected path
```

Hai mặt phẳng phải được quan sát **riêng**:

- **Control plane:** IKE SA negotiation, authentication, proposals, rekey, delete, Dead Peer Detection (DPD), certificate identity và SA install events.
- **Data plane:** encrypted outbound/inbound ESP, decrypt success/drop, route/selector match, TCP SYN/SYN-ACK/RST và ứng dụng.

Một tunnel dashboard báo `UP` có thể chỉ phản ánh trạng thái IKE/DPD hoặc điều kiện health riêng của nhà cung cấp. Nó không chứng minh traffic selector cụ thể và flow TCP của ứng dụng thực sự đi qua ở thời điểm đó.

## 3. Định nghĩa Security Association (SA) cần đọc đúng

Trong IPsec/IKE, một Security Association là tập trạng thái bảo mật liên quan việc bảo vệ traffic. Các loại và ranh giới không giống nhau:

| Thành phần | Chức năng | Điều cần đối chiếu |
|---|---|---|
| **IKE SA** | Bảo vệ trao đổi điều khiển IKE với peer; xác thực/khóa điều khiển | Version, IKE SPIs, state, rekey/reauth time, retries |
| **CHILD SA** (IKEv2) | Thỏa thuận traffic selectors và khóa cho IPsec protected traffic | Local/remote selectors, proposals, child rekey state |
| **ESP SA inbound** | Giải mã/xác thực gói ESP nhận vào; một chiều | Inbound SPI, packet/byte/replay counters |
| **ESP SA outbound** | Mã hóa gói đi tới peer; một chiều | Outbound SPI, encaps counters, lifetime |
| **SPD/IPsec policy** | Quyết định flow nào cần protect/bypass/drop | Selectors/mark/if_id, direction, action |
| **Routing/tunnel interface** | Đưa inner packet tới đúng IPsec processing path | Route lookup, VTI/XFRM interface, next hop |
| **DPD/liveness** | Phát hiện peer không còn phản hồi ở mức IKE | Probe, timeout, action, time |

**Lưu ý:** ESP SAs là **đơn hướng**; một kết nối IPsec hai chiều cần trạng thái tương ứng cho mỗi chiều. Khi rekey, các SPI outbound/inbound mới có thể đồng thời tồn tại cùng old SAs trong khoảng chuyển tiếp. Chỉ thấy một SPI đổi không chứng minh cả hai hướng đã chuyển thành công.

### 3.1. SPI nghĩa là gì?

SPI (*Security Parameters Index*) cùng đích và protocol giúp receiver xác định SA dùng để xử lý gói. Trong ESP, SPI thường hiển thị là số 32-bit (thường biểu diễn hex), có thể khác ở hai chiều. IKEv2 SA có **cặp IKE SPIs** riêng (initiator/responder) và không được nhầm với ESP SPI.

Ví dụ minh họa:

```text
Before Child SA rekey:
  A outbound ESP SPI = 0x0011aa20   (B inbound expects same)
  B outbound ESP SPI = 0x0011bb30   (A inbound expects same)

After Child SA rekey:
  A outbound ESP SPI = 0x0022aa40   (B inbound expects same)
  B outbound ESP SPI = 0x0022bb50   (A inbound expects same)
```

Không lấy text SPI từ một gateway rồi so với **outbound SPI của chính gateway còn lại**; hướng phản chiếu phải được ghép đúng. SPI là identifier, **không** phải secret key và không thể thay thế kiểm tra certificate/crypto negotiation.

## 4. Soft lifetime, hard lifetime và cửa sổ chuyển đổi

Một SA có thể có giới hạn theo thời gian, bytes/packets hoặc cơ chế vendor-specific. Khái niệm tổng quát:

- **Soft limit:** đánh dấu nên thương lượng SA mới **trước** khi SA hiện tại không còn hợp lệ; thường không cắt traffic ngay.
- **Hard limit:** SA hết hiệu lực, nếu không có SA mới usable thì traffic liên quan có thể ngừng hoặc bị drop tùy implementation/policy.
- **Rekey margin/jitter:** hệ thống có thể bắt đầu sớm, dùng randomization để tránh cả hai phía đổi khóa cùng lúc.
- **Reauthentication:** xác thực lại peer có thể yêu cầu quy trình khác rekey, đôi khi có gián đoạn hơn.
- **Lifetime theo byte:** traffic lớn có thể đạt rekey threshold **sớm hơn thời hạn phút/giờ**.
- **Implementation differences:** vendor có thể tính lifetime từ install/activation time khác nhau; xem effective config/logs thực, không suy mốc từ object creation ở control plane.

### 4.1. Một dòng thời gian lý tưởng

```text
T = 00:00     old CHILD SA established and carrying traffic
T = 50:00     soft rekey scheduled (example only)
T = 50:01     CREATE_CHILD_SA negotiated
T = 50:02     new inbound/outbound SAs installed
T = 50:03     traffic begins using new outbound SPI
T = 50:05     old SAs removed after safe overlap
T = 60:00     old hard lifetime would expire if still present
```

Khi rekey thành công theo thiết kế, việc chuyển SA có thể **không gián đoạn ứng dụng**. Nếu TCP outage bắt đầu tại `T=50:03`, cần xem ai chuyển sang SPI mới, phía còn lại đã cài inbound state chưa, có gói bị drop hay không. Nếu outage xảy ra sau 10 phút và trong khoảng đó route/BGP đã mất, chưa đủ nói rekey trực tiếp gây outage.

### 4.2. Đừng nhầm lifetime cấu hình với timestamp chính xác

Gateway A cấu hình 3600 giây, B cấu hình 3600 giây không bảo đảm hai bên bắt đầu soft rekey đúng cùng giây. Mỗi vendor tính margin, jitter và byte-lifetime riêng. Khi làm timeline, lấy **log thực** thời điểm initiate/ACK/install/delete/hard expire, không suy từ “cứ 60 phút là rekey”.

## 5. IKEv2: các thao tác khác nhau xuất hiện trên log

Ở IKEv2, tên exchanges thường gặp:

| Sự kiện | Ý nghĩa điển hình | Sai lầm cần tránh |
|---|---|---|
| `IKE_SA_INIT` | Thiết lập thông số IKE ban đầu, DH và nonces | Nhầm với mỗi lần CHILD SA rekey |
| `IKE_AUTH` | Xác thực IKE SA/establish initial CHILD SA theo flow | Coi certificate auth là mọi lần rekey |
| `CREATE_CHILD_SA` | Tạo/rekey CHILD SA hoặc rekey IKE SA theo message fields | Mọi CREATE_CHILD_SA đều là Phase 2 outage |
| `INFORMATIONAL` | Liveness, delete, notifications… theo messages | Mọi DELETE đều là tunnel bị reset sai |
| `DELETE old SA` | Dọn SA cũ sau rekey hoặc teardown | Gọi delete là root cause mà không xem SA mới |
| Retransmission | Peer chưa nhận phản hồi/kết quả theo timeout | Chắc đường internet down không cần capture |

**IKEv2 IKE SA rekey** cũng dùng `CREATE_CHILD_SA` với ngữ cảnh/notify riêng; không chỉ nhìn tên exchange để biết IKE SA hay CHILD SA nào được đổi. Với vendor logs, dựa trên SA IDs, peer addresses, SPIs và message-level semantics.

### 5.1. CHILD SA rekey không đồng nghĩa restart TCP sessions

IPsec layer có thể thay khóa cho các gói ESP mới trong khi inner TCP socket giữ nguyên. Nếu old/new SA coexist đúng, TCP không cần 3-way handshake lại. Khi người dùng thấy “mọi TCP reconnect sau 60 phút”, phải tìm bằng chứng gói ESP/TCP bị mất, gateway flush routing/conntrack, peer authentication hoặc control-plane event khác.

### 5.2. IKE SA rekey khác CHILD SA rekey

- IKE SA rekey thay khóa cho **kênh điều khiển**.
- CHILD SA rekey thay khóa cho **dữ liệu ESP**.
- Kênh IKE và các CHILD SAs có vòng đời tương quan nhưng không nhất thiết trùng.
- Một sự kiện IKE SA rekey hoàn tất không tự chứng minh CHILD SA mới đã được cài hoặc data plane chuyển đúng.
- Với giao diện provider chỉ có chữ “tunnel rekey”, cần mở logs/hierarchy để biết thực sự là SA nào.

## 6. IKEv1: Main/Aggressive Mode và Quick Mode

Trong IKEv1, người vận hành hay gọi:

- **Phase 1:** đàm phán ISAKMP/IKE SA (Main Mode hoặc Aggressive Mode).
- **Phase 2:** Quick Mode tạo/đổi IPsec SAs và selectors/proposals.

Log `Quick Mode negotiation failed` gần lúc traffic fail có thể chỉ ra Phase 2 rekey issue, nhưng vẫn phải xác minh Phase 1 SA, selectors, proposals, NAT-T và peer compatibility. Không chuyển nguyên thuật ngữ IKEv1 vào IKEv2 vì IKEv2 exchanges/state khác.

### 6.1. Khác version/implementation còn quan trọng

Vendor có thể nói “Phase 2” cho cả IKEv2 CHILD SA trong dashboard. Khi gặp câu “Phase 2 timeout”, phải hỏi IKE version, actual peer log, negotiation message/notify và child SA ID; không suy từ giao diện tổng quan.

## 7. PFS, DH groups, proposals và traffic selectors

CHILD SA rekey có thể đàm phán thuật toán/khóa theo cấu hình policy:

| Tham số | Cần đối chiếu | Triệu chứng khi không phù hợp |
|---|---|---|
| ESP encryption/integrity | Thuật toán và key length được chấp nhận hai phía | `NO_PROPOSAL_CHOSEN` hoặc vendor equivalent |
| PFS/DH group | Yêu cầu/nhóm Diffie–Hellman cho rekey | Rekey fail dù initial SA từng lên |
| Traffic selectors | Local/remote CIDR/protocol/port selectors | `TS_UNACCEPTABLE` hoặc CHILD SA cho flow khác |
| IKE version/proposals | IKE control crypto/prf/dh | IKE SA rekey/reauth fail |
| Authentication/certificate | Peer ID, PSK/cert, validity/trust | IKE_AUTH/reauth fail, identity mismatch |
| Rekey overlap/safety window | SA mới cài trước khi SA cũ xóa | Brief packet blackhole |
| Soft/hard lifetime | Margin, jitter, byte thresholds | Hard expiry trước khi replacement ready |

**Không đề xuất hạ cipher, bỏ PFS hoặc chuyển sang auth yếu** để chữa một khoảng gián đoạn; cần xác định chính xác mismatch từ logs bên phát và bên nhận, sau đó theo policy bảo mật được phê duyệt.

### 7.1. “Initial tunnel UP” không chứng minh rekey profile tương thích

Một số thiết lập/vender có hành vi khác giữa initial negotiation và rekey, ví dụ yêu cầu DH exchange khác, rekey-specific proposal, selector narrowing hoặc bug/interop. Vì thế một VPN lên thành công ban đầu rồi lỗi **chỉ vào chu kỳ SA** là dữ kiện gợi ý cần kiểm tra profile rekey, không phải kết luận sẵn.

## 8. Rekey collision: hai peers cùng bắt đầu đổi khóa

Nếu cả A và B đều chủ động rekey cùng lúc, có thể tồn tại:

```text
A -> B: CREATE_CHILD_SA #1 (proposal newA)
B -> A: CREATE_CHILD_SA #2 (proposal newB) simultaneously
A/B: choose/install/delete SAs according to IKEv2 rules
```

Các implementation tương thích chuẩn có cơ chế xử lý simultaneous rekey; **simultaneous rekey không mặc nhiên là lỗi**. Tuy nhiên bug, policy mismatch, retry/packet loss, HA state hoặc delete sequencing có thể khiến giai đoạn chuyển đổi xấu đi.

Bằng chứng cần:

1. Log cả hai gateway cùng clock chuẩn.
2. Message IDs/exchange, child SA IDs, inbound/outbound new SPIs.
3. SA install time, delete time, ESP packet counters.
4. Thời điểm TCP loss trước/sau collision.
5. Phiên bản firmware/implementation và các thông báo lỗi cụ thể.

Không điều chỉnh soft-lifetime ngẫu nhiên chỉ để làm lệch hai peer; cần chủ VPN xác nhận interoperability và kế hoạch.

## 9. Rekey khác reauthentication và tunnel teardown

**Rekey:** thay key material cho SA bằng cơ chế rekey hỗ trợ. **Reauthentication:** xác thực lại peer, thường tạo một phiên IKE mới theo quy trình của implementation; IKEv2 không có một exchange “reauth” thay thế mọi auth, nên có thể đòi tạo IKE SA mới.

Những event dễ nhầm:

- Renewal/rekey thành công và dọn old SA: có thể không gián đoạn.
- IKE SA reauthentication gây xóa rồi tạo lại CHILD SA trong cấu hình nào đó: có thể có gap.
- Certificate/PSK/peer ID thay đổi làm reauth fail: lỗi authentication, không phải mỗi ESP SA rekey.
- DPD timeout xóa tunnel sau mất liveness: có thể diễn ra gần soft rekey nhưng là nguyên nhân/chuỗi khác.
- Manual restart/HA failover/administrative delete: không tự gọi “rekey” dù logs có negotiation mới sau đó.

### 9.1. Một thông báo DELETE chưa chỉ ra packet mất

Một gateway có thể gửi DELETE old SA sau khi replacement SA đã được sử dụng tốt. Cần so đúng SA ID và SPI, xem new SA counters tăng và application throughput; chỉ DELETE trên logs không đủ chứng minh gián đoạn.

## 10. ESP SPI đổi như thế nào trên data plane?

Giả sử hai phía đã có old/new CHILD SA:

```text
Time        A outbound SPI      B inbound SPI installed     Traffic
10:00:00    old 0x11110001      old 0x11110001             PASS
10:49:58    old 0x11110001      old + new                  PASS
10:50:01    new 0x22220002      old + new 0x22220002       PASS
10:50:03    new 0x22220002      new 0x22220002             PASS
10:50:05    old SA deleted      old cleanup done           PASS
```

Đây là lý tưởng hóa, chỉ minh họa một chiều A→B. Chiều B→A có SPI của B outbound và A inbound độc lập.

Nếu xảy ra:

```text
10:50:01 A begins encrypting with new SPI 0x22220002
10:50:01 B has no inbound SA matching 0x22220002
10:50:02 B log: invalid/unknown SPI or inbound decrypt drop
10:50:02 A application TCP retransmits begin
10:50:04 B installs inbound new SA; traffic resumes
```

Chuỗi đó **ủng hộ giả thuyết chuyển SA làm mất data plane**, nếu timestamps và packet/counter bằng chứng đáng tin. Nhưng “unknown SPI” cũng có thể đến từ delayed/stale packet, HA peer khác, NAT/path misdirection hoặc malicious/unexpected traffic; cần khớp **peer, outer IP, inner traffic, time**.

## 11. Replay window, sequence numbers và drop không phải lỗi auth

ESP sử dụng sequence numbers và có thể dùng cơ chế anti-replay theo SA. Khi rekey, SA mới có counters/sequence tracking riêng. Nếu B báo `replay check failed` hay `sequence out of window` đúng thời điểm throughput cao, có thể liên quan reorder, path asymmetry, HA non-synced state, packet duplication hoặc lifetime/rekey issue.

**Không tự tắt anti-replay** để cải thiện tình trạng: đây là security control. Điều tra per-SA counters, packet ordering/capture, load balancing/HA và vendor guidance, rồi đưa chủ security đánh giá.

### 11.1. Kiểm tra cùng tên counter ở hai vendor

- “Encrypt packets” ở A không nhất thiết = “decrypt packets” ở B theo từng giây vì sampling, drops, keepalive, inner/outer traffic và log intervals.
- “Replay dropped” có thể gồm các gói stale sau rekey hoặc do reorder ngoài cửa sổ.
- “Invalid SPI” có thể là peer gửi SPI không còn inbound state, không mặc định crypto mismatch.
- Một số counters reset lúc rekey, nên lấy **deltas** theo SA/SPIs, không so tổng tích lũy cũ với new SA vừa tạo.

## 12. DPD và keepalive: nguyên nhân hay hậu quả?

DPD (*Dead Peer Detection*) hoặc IKEv2 liveness checks nhằm phát hiện peer không phản hồi. NAT-T keepalive có thể duy trì NAT mapping. Các mốc này liên hệ nhưng không phải cùng sự kiện:

```text
10:50:00  rekey starts
10:50:02  IKE packets retransmitted
10:50:06  liveness probe unanswered
10:50:18  peer declared dead / SA deleted
10:50:20  fresh IKE SA negotiated
10:50:25  traffic resumes
```

Chưa đủ kết luận `rekey gây DPD timeout`: cùng khoảng có thể ISP drop UDP/4500, NAT mapping hết hạn, device CPU spike, failover NAT public IP hoặc peer restart. Cần capture outer packets hai phía, firewall/NAT logs và event timeline để quyết định việc gì đến trước.

### 12.1. Tránh nhầm DPD với traffic health

IKE liveness có thể còn trả lời nhưng ESP data plane fail do selector/route/ACL. Ngược lại, IKE probe trễ do CPU hoặc path packet loss nhưng ứng dụng có thể vẫn trao đổi qua CHILD SA đang có. Không suy “DPD OK = VPN data OK” hay “DPD fail = app chắc down ngay” nếu không đo flow.

## 13. NAT Traversal, UDP/500, UDP/4500 và ESP

Trong IPsec NAT-T, ESP thường được bọc trong UDP/4500 khi NAT được phát hiện và negotiation hỗ trợ. IKE có thể khởi đầu UDP/500 rồi dùng UDP/4500. Không phải mọi đường IPsec đều dùng UDP/4500: một số dùng native ESP (IP protocol 50) trên đường không NAT; implementations có thể cố định NAT-T tùy cấu hình.

| Loại lưu lượng | Đặc điểm | Điều cần phân biệt |
|---|---|---|
| IKE ban đầu | Thường UDP/500 | Có phản hồi từ đúng peer? |
| IKE/NAT-T | Thường UDP/4500 | Mapping/port translation, SPI/message timing |
| ESP native | IP protocol **50** | Không phải TCP/UDP port 50 |
| ESP-in-UDP | UDP/4500 encapsulation | Outer UDP counters gồm control/data |
| NAT keepalive | Gói rất nhỏ theo implementation | Không chứng minh application bytes đang qua |
| Inner TCP/ICMP | Chạy **bên trong** IPsec | Không thấy trực tiếp trên Internet capture khi mã hóa |

Nếu NAT/firewall chỉ cho UDP/500 nhưng chặn UDP/4500, IKE negotiation có thể bắt đầu rồi fail khi chuyển port. Nếu peer public IP/port thay do CGNAT/ISP failover, receiver có thể không nhận data plane đúng. Phải xem outer 5-tuple, NAT mapping timeout, stateful rules và time.

**Tránh sửa firewall để mở toàn bộ Internet vào VPN gateway.** Nếu bị chặn, chủ network/security cần tạo rule theo exact peer addresses, UDP/500/4500 và protocol 50 khi kiến trúc thật cần, với logging/rollback đúng chính sách.

## 14. Capture IKE/ESP tại interface ngoài: thấy được gì?

Packet capture ở interface WAN của VPN gateway thường cho biết **gói đã rời/đến đâu**, IP:port ngoài, IKE exchange type, timestamp và đôi khi ESP SPI/sequence; không thể xem plaintext HTTP hoặc key material từ ESP. Sau khởi tạo, nhiều payload IKEv2 đã mã hóa nên không thể suy PFS proposal cụ thể chỉ từ capture thụ động.

```bash
# Mẫu trên gateway Linux được phép giám sát.
# Thay ens5 và public peer IP theo hệ thống thật.
sudo tcpdump -ni ens5 -tttt -s 160 -c 100 \
  'host 203.0.113.20 and (udp port 500 or udp port 4500 or ip proto 50)'
```

Cần hiểu:

- `ip proto 50` là ESP **IP protocol 50**, không phải TCP/UDP port 50. Biểu thức minh họa trên giả định IPv4 outer path.
- NAT-T đóng gói ESP trong **UDP/4500**; capture chỉ native ESP sẽ bỏ sót data.
- UDP/4500 còn mang IKE và keepalive; số bytes tăng không tự chứng minh có application data.
- Một capture thiếu packets có thể do filter, NIC, hardware offload, cloud mirroring/sampling hoặc thời gian đo.
- Trên cloud managed gateway không có quyền capture trực tiếp, dùng tunnel metrics/logs phù hợp từ provider và captures ở host/on-prem.
- Có SPI trong capture không chứng minh receiver đã decrypt; phải đối chiếu **inbound SA/SPI và counters** phía nhận.

Để kiểm chứng outage 2 giây, phải đo flow app có chủ đích **cùng lúc** với capture/counters. Không lưu full packet payload hoặc peer identifiers khi chưa có phê duyệt.

## 15. Dựng cùng một trục thời gian giữa hai gateway

Một chronology hữu ích có ít nhất bốn cột: thời gian UTC, A control/data, B control/data và app. Ví dụ:

```text
UTC             Gateway A             Gateway B             Application
03:49:55.000Z   Old SA healthy        Old SA healthy        HTTPS 200
03:49:58.100Z   Rekey initiated       Request received      HTTPS 200
03:49:59.000Z   New outbound SPI      New inbound ready     HTTPS 200
03:50:00.000Z   Old SA delete         Cleanup old SA        HTTPS 200
03:50:11.000Z   ESP still moving      ESP still moving     HTTPS timeout
```

Trong ví dụ này, app timeout **11 giây sau rekey**, nên phải điều tra BGP/route, DNS, proxy/app và các event trung gian; một mốc gần nhau không đủ chứng minh rekey làm data plane mất.

### 15.1. Những mốc không được bỏ qua

1. App request start, actual destination IP, TCP SYN/retransmits, response hoặc timeout.
2. Old IKE/CHILD SA ID, SPIs, install, soft/hard lifetime và byte counters.
3. Rekey start, retries/notify, proposal accepted/rejected, completion.
4. New inbound/outbound SAs installed time và SPIs mỗi hướng.
5. Thời điểm outbound SPI đổi, inbound decrypt counters bắt đầu tăng.
6. Old SA deletion/hard expiry.
7. BGP peer down/up, route table/next hop và tunnel failover thay đổi.
8. DPD/retransmit, NAT mapping, firewall/ISP/HA events.
9. Đồng hồ/log timezone, NTP offset và log ingestion delay.

### 15.2. Clock skew và ingestion delay

```text
A device timestamp: 2026-12-08 10:49:58 +07:00
B device timestamp: 2026-12-08 03:50:01 Z
B clock offset:      +3 s vs true UTC (measured)
Cloud ingestion:     event occurred 03:49:58Z, arrived 03:50:20Z
```

Phải chuyển timestamps về cùng UTC, **không thay event_time bằng ingestion_time**. Nếu B clock nhanh 3 giây và log có độ phân giải giây, hai sự kiện “cùng phút” chưa đủ xác lập thứ tự. Ghép thêm SA IDs, message IDs, packet seq và counter deltas. Không tự chỉnh đồng hồ gateway khi điều tra production.

## 16. Xây chuỗi nhân quả, không chỉ tìm hai log gần nhau

Giả thuyết rekey gây outage có thể được kiểm nghiệm bằng đường dẫn:

```text
Rekey requested
    |
    v
Proposal/peer response failed or lost
    |
    v
Old SA reaches hard expiry; no replacement inbound/outbound usable
    |
    v
ESP encrypt/decrypt counters stop or unknown SPI drops appear
    |
    v
Inner TCP SYN/ACK lost and retransmits begin
    |
    v
BGP/route or application health deteriorates
```

Cần đo từng mắt xích. Nếu old SA vẫn chuyển traffic xuyên suốt rekey, hoặc BGP route thay đổi **trước** IKE retransmits, causal interpretation có thể khác. Chia phát biểu thành: **quan sát** (“A gửi CREATE_CHILD_SA”), **giả thuyết** (“B không ACK”) và **kết luận được kiểm chứng** (“new SPI không tồn tại inbound B và packet drops cùng window”).

## 17. strongSwan: thu tình trạng SAs bằng lệnh chỉ đọc

Trên Linux dùng strongSwan/charon và được phép dùng VICI:

```bash
# Tên tool/service phụ thuộc phiên bản và cách cài.
sudo swanctl --list-sas
sudo swanctl --list-conns

# Chỉ minh họa khi service thật tên strongswan:
sudo journalctl -u strongswan --since '2026-12-08 10:40:00' \
  --until '2026-12-08 11:00:00' --no-pager
```

Một số installations dùng tên service khác như charon-systemd hoặc strongswan-starter; `Unit not found` là giới hạn chọn service, không chứng minh VPN không chạy. `Permission denied` có thể do socket/RBAC. Không chạy `swanctl --initiate`, `--terminate`, `--rekey` hay restart daemon trong vòng kiểm tra read-only.

| Trường quan sát | Câu hỏi |
|---|---|
| IKE SA ID, peer endpoint/identity | Đúng tunnel và peer active? |
| CHILD SA ID và state | SA nào mang inner flow? |
| Inbound/outbound SPI | Đã ghép chiều A outbound/B inbound chưa? |
| Selectors/algorithms | Flow/thỏa thuận có phù hợp policy? |
| Install/rekey/expiry | New SA sẵn sàng trước old hard expiry? |
| Byte/packet counters | Dữ liệu có đi qua SA mới ở thời gian app lỗi? |
| Retries/notify | Negotiation fail hay chỉ là scheduled rekey? |

**Bảo mật:** Đừng đẩy toàn bộ output CLI, CA/cert metadata hoặc peer IDs công khai. Chỉ giữ thông tin kiểm chứng đã được lọc và redacted.

## 18. Linux XFRM: state, policy và route không là một

Linux IPsec có thể dùng kernel XFRM, SPD policy, VTI/XFRM interface và routing. Các lệnh quan sát:

```bash
# Số lượng state; không in keying material
sudo ip xfrm state count

# XFRM policies/traffic selectors có thể nhạy cảm
sudo ip xfrm policy

# Route lookup là một lớp, chưa chứng minh XFRM SPD match
ip route get 10.40.8.15 from 10.10.4.20

# Interface inventory/counters, nếu có xfrm0/vti0
ip -d link show
ip -s link show
```

**CẢNH BÁO:** Lệnh `ip xfrm state` hoặc `ip -s xfrm state` có thể **hiển thị khóa thuật toán/secret key material** theo implementation/privilege. Không dump hoặc chia sẻ output nguyên vẹn. Khi cần per-SPI state, chủ thiết bị phải trích xuất/che thông tin ngay tại nguồn theo runbook bảo mật.

- Với **route-based VPN**, inner route có thể đi vào XFRM/VTI interface; phải so route, interface, XFRM SA/policy và mark/if_id nếu dùng.
- Với **policy-based VPN**, route bình thường vẫn có thể qua kernel; SPD/traffic selectors mới chọn packet cần bảo vệ. `ip route get` PASS không tự chứng minh packet đã encrypt.
- Cloud managed side và on-prem side có thể dùng khác chế độ; cần đối chiếu effective selectors và route domain.

## 19. Ghép outer VPN với inner TCP packet

```bash
# Ngoài: IKE/ESP cho peer; chỉ bắt 80 packets.
sudo tcpdump -ni ens5 -tttt -s 160 -c 80 \
  'host 203.0.113.20 and (udp port 500 or udp port 4500 or ip proto 50)'

# Bên trong: chỉ khi thật có interface xfrm0 và quyền hợp lệ.
sudo tcpdump -ni xfrm0 -tttt -s 160 -c 80 \
  'host 10.40.8.15 and tcp port 443'
```

Đây là mẫu; một số policy-based tunnel **không có `xfrm0`**, và nơi capture thấy inner flow phụ thuộc netns/hardware offload. Hãy ghi interface/path thực, BPF filter, packet drop count và clock source.

Một phép thử có đối chứng trả lời: client có phát inner SYN? Route/SPD match? A encrypted outbound tăng? Outer ESP/UDP4500 có rời A/tới B? B inbound decrypt tăng? Inner SYN tới backend? B có gửi SYN-ACK và encrypt reply? A decrypt reply? Chỉ sau TCP established mới kiểm tra TLS/HTTP.

## 20. Đọc counters theo delta của đúng SA/SPI

```text
Before rekey:
  A old SPI encrypted=500000 packets
  B old SPI decrypted=499998 packets

After rekey:
  A new SPI encrypted=9100 packets
  B matching inbound SPI decrypted=0 packets
```

Mô hình gợi ý mất data plane ở B hoặc đường tới B, **không chứng minh ngay** B không nhận outer packets. Cần B capture/unknown-SPI/replay errors và xác minh đúng peer/HA node.

Bẫy counters:

- Counter reset về 0 trên SA mới, không được so chéo số tổng old/new.
- Dashboard aggregate nhiều tunnels/SA, che một hướng lỗi.
- Encrypted packets có thể là BGP/keepalive thay vì HTTPS.
- UDP4500 bytes gồm IKE và encaps overhead, không phải toàn app bytes.
- Offload, metric sampling, log aggregation có thể che gap vài giây.
- TCP retransmission xuất hiện sau packet loss, không nhất thiết đúng giây gói bị drop.

Luôn ghi **delta theo cùng SPI, chiều và time window**, không diễn giải đồ thị rate giảm thoáng qua thành hard expiry nếu không có events/packets hỗ trợ.

## 21. IKE notify/rekey failure: phải biết SA và message

Một số notifications/logs đáng chú ý:

| Log/notify | Hướng điều tra | Không thể suy ngay |
|---|---|---|
| `NO_PROPOSAL_CHOSEN` | ESP/IKE algorithms, PFS/DH, proposals | Peer internet đã down |
| `INVALID_KE_PAYLOAD` | DH group/exchange behavior | Cần hạ security level |
| `TS_UNACCEPTABLE` | Local/remote selectors, CIDR/port | Tất cả traffic đều không có route |
| `AUTHENTICATION_FAILED` | Peer identity/PSK/cert/trust, reauthentication | Đó luôn là CHILD SA rekey |
| `CHILD_SA_NOT_FOUND` | SA state race, rekey/delete sequencing | Mọi traffic đã bị mất |
| `TEMPORARY_FAILURE` | Peer contention/resource/retry policy | Cloud subnet route sai |
| Retransmission/timeout | Packet loss, NAT, peer CPU, firewall | Lỗi cryptographic proposal |
| Invalid SPI/replay drop | Inbound ESP state, HA, ordering | Chắc do anti-replay bật |
| Peer deleted SA | Rekey cleanup hay teardown | Delete luôn là root cause |

Cần ghép message ID, IKE/CHILD SA IDs, peer public endpoints, SPIs, timestamp và vendor-specific log semantics. Một lỗi CHILD SA trong một tunnel không tự giải thích 503 ở service đi qua tunnel khác.

## 22. Reauthentication và certificate expiry ở chu kỳ dài

Một tunnel có thể chạy hàng giờ nhờ SA cũ, nhưng khi bắt buộc **xác thực lại** thì certificate hết hạn, CA chain thay, peer identity không khớp hoặc secret/cert rotation chưa đồng bộ.

```text
Old IKE+CHILD SA: alive and serving app
New IKE authentication: fails (certificate/peer ID)
Old SA: later deleted or expires
ESP: no usable replacement
App: begins timeout after old SA no longer valid
```

Phải xác minh đây là **reauthentication** hay **CHILD SA rekey**. Đọc validity window/certificate identity, log IKE_AUTH, old SA lifetime và lúc cắt data plane. Không đổi PSK/cert hoặc bỏ verification chỉ vì có dòng “rekey failed”.

## 23. IKE fragmentation, MTU và message retransmit

Một số trao đổi IKE (cert chain lớn, many proposals/selectors) có kích thước vượt MTU path; IKEv2 fragmentation và IP fragmentation behavior phụ thuộc endpoint/vendor. Một firewall/ISP có thể drop UDP fragments/ICMP PTB. Quan sát:

- IKE message ID retransmitted nhiều lần ở một kích thước tương tự.
- Outer UDP/500/4500 packet sizes, fragmentation flags và response path.
- Khả năng IKE fragmentation negotiation, packet reassembly.
- NAT device session logs và vendor rate limits.
- IKE completion khi response nhỏ nhưng fail khi certificate/proposal lớn.
- PMTUD/ICMPv4 Fragmentation Needed hoặc IPv6 Packet Too Big, nếu có.

**Không** thay DH/cipher để giảm packet, tắt fragmentation, chỉnh MTU hoặc mở firewall rộng khi chưa có size-dependent evidence. Cũng đừng đánh đồng PMTU black hole của **inner TCP data** với lỗi IKE control plane; chúng có thể xảy ra độc lập.

## 24. Cloud managed VPN: nguồn log nào tương ứng?

Một đầu VPN có thể là AWS Site-to-Site VPN, Azure VPN Gateway hoặc Google Cloud VPN/HA VPN mà không hỗ trợ shell/capture trong gateway.

| Môi trường | Dữ liệu nên đối chiếu | Lưu ý |
|---|---|---|
| AWS Site-to-Site VPN | Tunnel states/logs nếu bật, tunnel data in/out, IKE/Phase events, route/TGW/BGP state, CloudWatch metrics | Một connection thường có nhiều tunnels và metric aggregation |
| Azure VPN Gateway | Connection/tunnel diagnostic logs, IKE events, metrics, BGP peer/routes, gateway SKU/revision | Log categories và API thay theo dịch vụ |
| GCP Cloud VPN/HA VPN | VPN tunnel state/logs, Cloud Router BGP status/learned routes, byte metrics, VPC routes/firewall | BGP UP không chứng minh decrypt của app flow |
| On-prem firewall/route | IKE/CHILD SA logs, NAT/DPD, per-SPI ESP counters, HA/failover, ACL drops | Không được xuất private keys |
| Linux strongSwan | `swanctl --list-sas`, charon journal, XFRM policy/route, bounded capture | Service name và privilege khác nhau |
| Monitoring systems | Application SLO, per-tunnel loss, route changes, alerts, logging delay | Aggregation che outage vài giây |

Trước khi đọc, xác nhận đúng **cloud account/project/subscription, region, VPN connection ID, tunnel endpoint IP và time window**. Nếu logs chưa được bật khi incident xảy ra, ghi `not available`, không tuyên bố không có rekey lỗi. Việc bật diagnostics lâu/packet mirroring có thể tốn phí hoặc chứa dữ liệu nhạy cảm và cần owner.

## 25. BGP flap và route withdrawal gần rekey

Với route-based VPN/hybrid, BGP keepalives có thể chạy **trong** IPsec tunnel. Khi CHILD SA không decrypt, BGP mất keepalive rồi hold timer hết, peer down và routes bị withdrawn; outage có thể kéo dài hơn gap IPsec.

Hướng nhân quả ngược cũng có thể:

- BGP/route policy đổi trước, làm traffic app đi tunnel khác.
- HA/ISP failover làm outer path thay, dẫn tới cả BGP và IKE retries.
- CPU/resource pressure làm router chậm cả IKE và BGP.
- Rekey thành công, old/new ESP counters healthy nhưng route bị withdrawn vì BGP lỗi độc lập.
- BGP session vẫn Established nhưng một prefix application đã bị filter/next hop sai.

### 25.1. Phép thử hai giả thuyết

```text
H1: rekey failure -> ESP stops -> BGP down -> routes disappear
Predictions:
  CHILD SA failure/hard expiry before ESP decrypt stops
  ESP packet loss before BGP hold timer expiry
  App traffic/route missing after the ESP loss

H2: route/BGP change -> app outage; rekey incidental
Predictions:
  BGP/route transition before app failure
  ESP SAs carry other traffic successfully through rekey
  App destination route now selects a different tunnel/next hop
```

Ghi BGP state, last-up/down, accepted/advertised prefixes, effective route cùng timestamp. `BGP Established` đơn lẻ không chứng minh target prefix hoạt động.

## 26. Hai tunnel HA/ECMP: chọn đúng nơi đo

Nhiều VPN connections có **tunnel 1 và tunnel 2**, mỗi đường sở hữu IKE SAs, CHILD SAs, SPIs, peer public IPs, counters và lifetimes riêng:

- Tunnel 2 rekey lỗi nhưng app dùng tunnel 1: không nhất thiết ảnh hưởng app.
- Tunnel 1 rekey fail, route chuyển sang tunnel 2: app có thể chỉ thấy mất vài packets.
- Return direction đi tunnel khác do ECMP/asymmetry; một stateful hop có thể drop.
- Failover active/standby và stale inbound SA state có thể tạo unknown SPI.
- Tổng VPN bytes cloud tăng vì tunnel 2, trong khi tunnel 1 decrypt bằng 0.
- App DNS/proxy chọn endpoint ở routing domain khác, không dùng đường đang xem logs.

Vì thế mỗi event phải ghi **tunnel ID, outside peer IP:port, inside/tunnel interface, BGP neighbor, route preference, SA IDs/SPIs** và flow IP:port. Không dùng global dashboard thay per-tunnel evidence.

## 27. CHILD SA selectors và route/SPD sau rekey

Một CHILD SA `installed` có thể **không protect flow app**:

```text
App flow:            10.10.4.20 -> 10.40.8.15:443
Expected selectors:  local 10.10.0.0/16, remote 10.40.0.0/16
Actual new CHILD SA: local 10.10.0.0/16, remote 10.41.0.0/16
```

Với policy-based tunnel, selectors rất quan trọng; với route-based tunnel một số môi trường dùng selectors rộng và route/XFRM interface quyết định. Cần xác minh ở cả bốn lớp:

1. Route lookup cho inner source/destination.
2. SPD/XFRM policy/mark/if_id, tunnel interface hoặc firewall rule.
3. CHILD SA actual selectors, installation, SPI/counter.
4. Peer inbound SA + cloud subnet/firewall route sau decrypt và return route.

Nếu error là `TS_UNACCEPTABLE` hoặc selector narrowing bất ngờ, cần log negotiation và approved policy của hai phía; không mở selectors thành `0.0.0.0/0` để “cho qua tất cả”.

## 28. Ảnh hưởng của TCP retries và application timeout

Một mất gói ESP 1–2 giây có thể không xuất hiện ngay trên dashboard HTTP nếu TCP retransmit và proxy retry che; ngược lại, một connect timeout 3 giây dễ bị ảnh hưởng. Các clocks cần tách:

| Clock/timer | Chức năng | Ý nghĩa khi so timeline |
|---|---|---|
| IKE rekey soft timer | Bắt đầu thương lượng mới | Không tự ngắt traffic |
| IKE/CHILD hard lifetime | Giới hạn hiệu lực SA | Nếu chưa có replacement có thể drop |
| IKE retransmission timeout | Chờ peer trả lời negotiation | Có thể tăng trước hard expiry |
| DPD/liveness timer | Phát hiện peer không trả lời | Không đồng nhất với TCP app health |
| BGP keepalive/hold | Duy trì route adjacency | Route withdrawal có độ trễ |
| TCP RTO/retransmission | Phục hồi segment mất | App lỗi có thể đến sau network loss |
| HTTP connect/read timeout | Giới hạn request | 503/504 có thể do proxy trả |
| NAT mapping idle timer | Giữ mapping outer UDP/session | Hết hạn có thể làm IKE/ESP path mất |

Tại một thời điểm, app timeout có thể là **hậu quả chậm** của mất ESP vài giây trước. Thứ tự sự kiện phải tính khoảng uncertainty của clock và timers.

## 29. Ma trận khoanh vùng triệu chứng và bằng chứng

| Quan sát | Giả thuyết khả dĩ | Phép thử phản chứng |
|---|---|---|
| Mỗi giờ app mất 3–5 giây, SA hard expiry cùng lúc | Rekey không kịp trước hard lifetime | Có new inbound/outbound SA ready trước expiry không? |
| CREATE_CHILD_SA hoàn tất và new SPI decrypt tăng | Rekey khỏe, lỗi ở tầng khác | Route/BGP/TCP/proxy trong window |
| A encrypt new SPI, B unknown SPI | Inbound SA mismatch/race/HA | B SA install timestamp, outer capture và tunnel identity |
| Both peers simultaneous rekey | Collision/interop issue | Message IDs, negotiated SAs và data counters có bị gián đoạn? |
| IKE retransmit, UDP4500 không đến B | NAT/firewall/ISP/path loss | Capture outer hai phía, mapping logs |
| Tunnel UP, BGP down | Data plane/route/BGP policy | Per-tunnel ESP counters, received BGP keepalives |
| Only one subnet/flow fails | SPD selector/route/ACL | Compare SA selectors, route for inner IP |
| Only large HTTPS payload stalls | MTU/fragmentation/proxy | PMTU, MSS, retransmits, app logs |
| AUTHENTICATION_FAILED tại lần refresh | Reauth/cert trust/peer ID | Cert validity, IKE_AUTH sequence |
| Invalid SPI chỉ sau HA switchover | SA state sync/peer mapping | Active peer, inbound SPI, HA logs |
| DPD timeout sau app error | DPD là hậu quả shared packet loss | Actual packet loss trước DPD |
| Rekey log mỗi giờ nhưng outage ngẫu nhiên | Correlation chưa đủ | Multiple cycles with controls and no failures |
| Tunnel 2 rekey fail, app trên tunnel 1 khỏe | Không liên quan flow | Selected route/tunnel per request |
| TCP established, TLS cert fail | VPN có thể khỏe, lỗi identity | SNI/SAN/CA, backend IP và TLS logs |

Một ma trận chỉ giúp chọn phép đo tiếp; không được biến nó thành kết luận root cause khi thiếu các log/capture ở ranh giới tương ứng.

## 30. Những bằng chứng dễ gây kết luận sai

- “Tunnel UP” nhưng chỉ thể hiện IKE/liveness, chưa chứng minh app selector/route/ESP.
- “Rekey success” nhưng chỉ là IKE SA success, CHILD SA không được cài.
- “SPI đổi” nhưng outbound của A chưa có inbound tương ứng ở B.
- “ESP bytes tăng” nhưng là tunnel khác hoặc BGP/keepalive, không phải flow HTTP.
- “Ping fail” nhưng ICMP bị chặn và TCP/443 vẫn hoạt động.
- “TCP/443 PASS” nhưng TLS/SNI và HTTP Host sai do proxy/LB.
- “Không thấy packet trong capture” do interface/filter/time window/offload khác.
- “Cloud log không có rekey error” vì chưa bật log hoặc bị sampling.
- “Soft lifetime 3600s nên rekey đúng phút thứ 60” bỏ qua jitter/byte threshold.
- “Cùng phút” nhưng gateway clock lệch và log đến muộn.
- “Đổi SA gây BGP down” dù BGP flap/route switch đã xảy ra trước.
- “Unknown SPI = peer dùng key sai” nhưng có thể là stale packet/HA/path anomaly.

Bài học: luôn ghi **phép đo nào xác nhận**, **phép đo nào bác bỏ** và **độ phân giải thời gian**, tránh câu “cứ rekey là mất mạng” khi chưa đủ dữ liệu qua nhiều chu kỳ.

## 31. Kiểm tra bảo mật và độ an toàn của phép thử

Một incident VPN có thể tác động toàn bộ kết nối on-prem↔cloud. Chia quyền:

| Phép đo | Mức tác động thông thường | Điều kiện |
|---|---|---|
| Xem trạng thái IKE/CHILD SA hiện có | Read-only; metadata có thể nhạy cảm | RBAC/scope, redaction |
| Xem SA SPIs/lifetime/counters qua thiết bị | Read-only, một số output lộ key material | Chỉ trích xuất fields an toàn |
| Xem Cloud VPN/TGW/BGP logs | Read-only nhưng có phí/retention | Đúng tunnel/time/account |
| `tcpdump -c 80 -s 160` | Thu traffic có giới hạn, có thể chứa metadata | Security approval nếu cần |
| `curl --connect-timeout` health endpoint | Sinh request thật | Endpoint được phép và rate thấp |
| Bật debug IKE level cao | Có thể làm tăng CPU/logs và lộ thông tin | Chỉ change window và owner |
| Force rekey/DPD reset/restart | **Thay trạng thái live SA** | Không thực hiện trong read-only workflow |
| Đổi crypto/PFS/lifetime/selectors | **Rủi ro bảo mật và downtime** | Owner, change plan, rollback |
| Disable anti-replay, allow-all firewall | **Giảm bảo mật** | Không dùng làm quick fix |

Một phép thử làm reset cả VPN không còn là “thu thập bằng chứng”. Nếu cần tái hiện rekey nhân tạo, dùng lab/staging tương đương hoặc owner lập kế hoạch riêng; trong lesson này chỉ hướng dẫn quan sát.

## 32. Phép thử ứng dụng có đối chứng

Trong một nguồn on-prem được phép và biết đích cloud:

```bash
# TCP probe không thay được kiểm tra TLS/HTTP
nc -vz -w 5 10.40.8.15 443

# HTTPS dùng hostname để kiểm chứng SNI/cert, timeout giới hạn
curl --verbose --connect-timeout 5 --max-time 15 \
  'https://api.private.example/health'

# Nếu DNS đang chọn IP khác và được phép kiểm tra endpoint cụ thể:
curl --resolve 'api.private.example:443:10.40.8.15' \
  --verbose --connect-timeout 5 --max-time 15 \
  'https://api.private.example/health'
```

Những phép thử vẫn gửi traffic thật và phải phù hợp security controls; không tự bypass proxy/gateway hoặc dùng `curl -k`. Nếu app dùng HTTP forward proxy, client-side `--resolve` có thể không ép origin IP do proxy thực hiện resolution riêng. Ghi request ID, actual socket IP, TCP connect time, TLS result, HTTP status và selected tunnel.

### 32.1. Test từ nguồn đối chứng

- Cùng app→cùng đích nhưng trước/sau rekey cùng một tunnel.
- Hai nguồn khác nhau chung VPN nhưng selectors/route khác nhau.
- Cùng nguồn và đích, tunnel primary/standby (chỉ khi route selection đã cho phép, không ép failover).
- So một HTTPS flow với BGP keepalive trên cùng child SA để phân biệt app-only vs tunnel-wide loss.
- So nhiều chu kỳ rekey có và không có outage, kể cả thời điểm tải cao/thấp.

Một lần fail trong 10 lần rekey không chứng minh rekey luôn là nguyên nhân; cần xác suất, thời gian chính xác và một cơ chế packet loss phù hợp.

## 33. Khi nào nên xem DNS, routing, NAT và firewall trước IKE?

Nếu client dùng hostname:

1. DNS có trả đúng private IP/tunnel path hay public IP/proxy không?
2. Route/SPD của source chọn đúng tunnel không?
3. Traffic selector bao gồm inner source/dest và return path không?
4. Cloud SG/NACL và on-prem firewall cho đúng source sau NAT không?
5. IKE outer peer addresses/ports có bị NAT/ISP đổi trong window không?
6. Có BGP route withdrawal hoặc active tunnel switchover không?
7. Tại thời điểm app timeout, SA rekey đang thực sự fail hay chỉ đang chạy thành công?

Nếu TCP established rồi nhận HTTP 403 từ app, chưa có cơ sở chẩn đoán VPN packet loss. Nếu DNS NXDOMAIN trước TCP, IKE SA log không thể giải thích việc resolver không trả tên trừ khi resolver path cũng nằm trong tunnel lỗi và có evidence.

**Phân biệt hai lớp bảo mật:** IPsec ESP bảo vệ lưu lượng đi qua VPN tunnel, còn **mTLS ở tầng ứng dụng** xác thực chứng thư máy khách/máy chủ trong phiên TLS riêng. Một lỗi `client certificate rejected`, SNI hoặc CA ở mTLS sau khi TCP qua VPN đã thành công không đồng nghĩa IKE/CHILD SA rekey thất bại; phải đọc TLS handshake/proxy logs theo đúng request và giữ nguyên yêu cầu xác minh chứng thư.

## 34. Cách kết luận về “tương quan không phải nhân quả”

Một lập luận nhân quả tốt có ba loại bằng chứng:

1. **Temporal precedence:** rekey problem bắt đầu **trước** packet/application loss, sau điều chỉnh clock offsets và delays.
2. **Mechanistic link:** SA/ESP SPIs/counters/rekey failure giải thích **vì sao packet bị drop**, không chỉ timestamp giống nhau.
3. **Comparative evidence:** chu kỳ rekey khỏe không mất packet, hoặc tunnel/subnet không rekey không bị ảnh hưởng; không có route/ISP/HA event thay thế tốt hơn.

Một kết luận thận trọng khi thiếu log B:

> “Rekey CHILD SA ở gateway A có retransmits trùng khoảng ứng dụng TCP timeout. Chưa có log/counters ở peer B để xác nhận inbound SPI mới và điểm mất ESP; vì vậy mới có tương quan, chưa đủ kết luận rekey là root cause. Cần owner thu B SA install/ESP counters và outer packet path vào chu kỳ được phép kế tiếp.”

Không dùng những phép thử thay đổi security policy để thay cho thu thập evidence còn thiếu.

## 35. Quy trình khoanh vùng sự cố theo 16 bước

1. **Chốt một flow lỗi:** source/dest inner IP:port, protocol, app/request ID và timestamp.
2. **Xác minh topo:** IKE version, VPN peer public endpoints, NAT, policy-based/route-based, cloud/on-prem and tunnel count.
3. **Chọn đúng tunnel:** source route, BGP neighbor, primary/secondary/ECMP và tunnel IDs.
4. **Chuẩn hóa thời gian:** UTC, NTP offsets, timestamp precision và cloud ingestion delay.
5. **Ghi baseline SA:** IKE/CHILD SA IDs, old SPIs, selectors, byte/time lifetimes.
6. **Ghi events rekey:** initiate, CREATE_CHILD_SA/Quick Mode, retries, notify, success/fail.
7. **Ghi new SA:** inbound/outbound SPI install và thời điểm old SA delete/hard expiry.
8. **Theo dõi counter deltas:** encrypt A vs decrypt B và ngược lại, đúng SPI/tunnel.
9. **Xem outer packets:** UDP500/4500/ESP và source/dest public IP/port, NAT mapping.
10. **Tách inner flow:** source TCP SYN, destination receive/reply và app logs.
11. **Kiểm tra route/SPD:** traffic selectors, route-based interfaces, NAT và return route.
12. **Kiểm tra DPD/HA:** liveness, peer reboot, failover, old/new state sync.
13. **Kiểm tra BGP:** session hold/reset và exact accepted/selected prefixes trước/sau rekey.
14. **Đối chiếu firewall/MTU:** UDP/IP protocol allow, NAT-T, anti-replay, size-dependent drops.
15. **Viết giả thuyết có phản chứng:** tách soft rekey từ hard expiry, temporal coincidence và alternative causes.
16. **Bàn giao change owner:** nếu cần chỉnh policy/rekey lifetime/crypto, có approval, rollback và hậu kiểm nhiều chu kỳ cùng app health/security.

Không ép thiết bị rekey để “xem có tái hiện không” trong read-only diagnosis, vì nó có thể làm gián đoạn dữ liệu và đổi evidence trước khi xác minh.

## 36. Mẫu bảng chứng cứ theo hai tunnel

```text
Request:
  10.10.4.20:51872 -> api.private.example -> 10.40.8.15:443
  2026-12-08T03:50:02Z app TCP timeout
Tunnel 1:
  outer peer 198.51.100.10 -> 203.0.113.20
  IKE version IKEv2; IKE SA id; CHILD SA id
  old outbound/inbound ESP SPI and counters
  new outbound/inbound ESP SPI and install times
  rekey start/completion/retries/notify
  old SA deletion and effective hard expiry
  A encrypted delta, B matching decrypted delta
Tunnel 2:
  distinct outer endpoints, SA ids, BGP neighbor, status
  confirm application flow did or did not use tunnel 2
Time:
  UTC source offset and cloud event-time vs ingestion-time
Route/security:
  source route/SPD, return route, selectors, SG/NACL/NAT/DPD
Data plane:
  A/B outer ESP and inner TCP evidence
Alternative events:
  BGP flap, HA, ISP packet loss, firewall/NAT session expiration
Assessment:
  observation, hypothesis, falsifier, remaining uncertainty
```

Biểu mẫu này giúp tránh trộn sai IKE SA, CHILD SAs, tunnel 1/2, hoặc nhầm “encrypted bytes tăng” thành “đúng packet của app đã được decrypt tại đích”.

## 37. Phân loại mức độ chắc chắn khi báo cáo

| Mức | Đủ để phát biểu | Ví dụ |
|---|---|---|
| **Quan sát đơn** | Có mốc log hoặc counter riêng lẻ | `A began CHILD SA rekey 03:50Z` |
| **Tương quan thời gian** | App fail gần rekey, timing tương thích | Chưa có peer B SPI/decrypt evidence |
| **Giả thuyết mạnh** | Multiple independent probes phù hợp cùng cơ chế | A new SPI tăng, B inbound unknown SPI, TCP loss trùng |
| **Nguyên nhân được xác minh** | Timeline + packet/drop chain + loại alternative + hậu kiểm | Fix được duyệt xử lý đúng SA transition qua nhiều cycles |
| **Chưa kiểm chứng** | Lỗ hổng logs/quyền/time resolution | Không có log B hoặc packet traces |

Đừng gọi “root cause confirmed” nếu thiếu quan sát **tại chặng packet bị mất** hoặc có một route/BGP/failover event khác giải thích hợp lý hơn.

## 38. Nguyên tắc khắc phục an toàn sau khi đã có bằng chứng

Những hướng hành động phải được **owner** đánh giá sau điều tra, không phải lệnh làm ngay:

- **Proposal/PFS mismatch:** đồng bộ approved crypto profile giữa peers; không hạ encryption/disable PFS để cho tunnel lên tạm.
- **Hard expiry trước new SA:** kiểm tra rekey margin, retransmission/fragmentation/peer load, vendor interop; thay lifetime theo change plan.
- **Simultaneous rekey interop bug:** firmware/vendor support, jitter settings, rekey owner strategy theo design; không randomize bừa.
- **Unknown SPI do HA:** sửa SA replication/active-standby sync và peer routing theo vendor; không tắt anti-replay.
- **NAT-T outer path drop:** firewall/NAT exact peer/port policy, mapping/keepalive timers theo owner; tránh allow-all.
- **Selectors/route mismatch:** fix approved CIDRs/routes and child SA policy; kiểm tra least privilege.
- **DPD/BGP timers:** đặt theo mạng/chất lượng path và SLA, không tăng timeout để chỉ “che” mất kết nối thật.
- **Ike auth/certificate:** kiểm tra trust chain, peer identity, validity, planned rotation; không bỏ certificate verification.
- **PMTU/fragmentation:** đo MSS/MTU/ICMP PTB, rồi điều chỉnh có scope/test, không sửa mọi tunnels.
- **App-only failures:** sau khi ESP/TCP ổn định, bàn giao TLS/HTTP/proxy/app owner.

Hậu kiểm phải đo **cả hai chiều, cả hai tunnels nếu HA, vài chu kỳ SA** và security constraints; một `ping` PASS ngay sau fix không đủ.

## 39. Checklist dữ liệu trước khi giải bài tập tình huống

Trước mỗi case:

- Chốt **IKE version** và thật sự rekey **IKE SA hay CHILD SA**.
- Xác định outer peer public IP:port, NAT-T/native ESP, active/standby tunnel.
- Chuẩn hóa event times và clock skew; giữ log event time.
- Ghi SPIs của outbound A và inbound B **đúng chiều**.
- Xem old/new overlap và thời điểm hard expiry.
- Đo decrypt drops/invalid SPI/counters song song với inner TCP.
- Xem BGP/route/NAT/firewall/HA/DPD alternative events cùng window.
- Không thay bảo mật để “tái hiện” nếu thiếu change authority.
- Dùng cách viết **quan sát → giả thuyết → phép thử bác bỏ → kết luận có giới hạn**.

Các ca tiếp theo dùng tên/địa chỉ giả định và không yêu cầu quyền đọc ngoài hệ thống được giao.

## 40. Ca thực hành A — Rekey thành công, nhưng HTTP timeout sau đó

**Dữ liệu:** 03:49:58Z gateway A bắt đầu CHILD SA rekey; 03:50:00Z hai peers cài inbound/outbound SPIs mới. New ESP decrypt counters tăng liên tục, app HTTPS timeout lúc 03:50:11Z; BGP route đổi next hop tại 03:50:10Z.

**Nhận định:** Rekey đang có bằng chứng hoạt động tốt. Sự cố gần rekey về thời gian nhưng **route change** là alternative trực tiếp hơn.

**Phép thử:** Ghép app destination prefix và effective route trước/sau 03:50:10Z, tunnel được chọn, inner TCP/proxy logs. Không sửa crypto lifetime vì một timeout gần sự kiện.

## 41. Ca thực hành B — Hard expiry trước khi SA mới usable

**Dữ liệu:**

```text
03:49:55 Old CHILD SA soft rekey begins
03:49:56 CREATE_CHILD_SA retransmit #1
03:50:00 CREATE_CHILD_SA retransmit #2
03:50:04 Old SA hard expiration
03:50:04 A ESP encrypted delta -> 0; app TCP retransmits
03:50:09 New SA installed; app traffic resumes
```

**Giả thuyết mạnh:** Negotiation không hoàn tất kịp hard lifetime, tạo gap. Nhưng cần xác minh B nhận/reject IKE messages hay outer path drop, và B inbound SA/ESP counters cùng window. **Không tự tăng hard lifetime** để giấu nguyên nhân.

## 42. Ca thực hành C — A đổi outbound SPI trước khi B có inbound SPI

**Dữ liệu:** A chuyển sang SPI `0x1122aa44` lúc 03:50:01Z; B ghi unknown SPI/drop cho cùng outer peer tại 03:50:01–03:50:04Z; A TCP SYN retransmits, B inbound SA mới có mặt từ 03:50:05Z.

**Kết luận có điều kiện:** Dữ liệu hỗ trợ SA installation gap/data-plane mismatch tại rekey. Cần xác nhận B là **đúng HA peer/tunnel**, packet count/outer IP phù hợp và clock skew đã hiệu chỉnh. Không coi một unknown SPI packet lẻ là outage toàn tunnel.

## 43. Ca thực hành D — Hai peer simultaneous rekey nhưng không mất gói

**Dữ liệu:** A và B cùng gửi CREATE_CHILD_SA ở một thời điểm. Logs cho thấy hai exchanges, final inbound/outbound SAs thống nhất, old/new overlap và HTTP 200 liên tục.

**Phân tích:** Simultaneous rekey có thể được giao thức/implementation xử lý; **không phải lỗi chỉ vì xảy ra hai đề xuất**. Ghi SA IDs và packet counters để chứng minh data plane không có gap. Không chỉnh rekey timer nếu hệ thống hoạt động đúng.

## 44. Ca thực hành E — PFS/DH mismatch chỉ lộ ra khi CHILD SA rekey

**Dữ liệu:** Initial tunnel lên và traffic chạy. Ở vòng rekey, gateway A log `NO_PROPOSAL_CHOSEN` hoặc nhóm DH/PFS không khớp, new CHILD SA không cài; old SA sau đó hard-expired.

**Phép thử:** Đọc effective approved proposals và PFS/DH groups hai phía, notify/SA IDs, IKE version, old/new lifetime. Cần phân biệt policy mismatch với outer packet loss. **Không tắt PFS hoặc hạ cipher** làm thử production.

## 45. Ca thực hành F — Selectors đổi, IKE/CHILD SA vẫn báo installed

**Dữ liệu:** After rekey, CHILD SA remote selector là `10.41.0.0/16` thay vì service target `10.40.8.15`. SA status READY, BGP hoặc UDP keepalive có thể vẫn tăng counters.

**Phân tích:** CHILD SA tồn tại **không bảo đảm bảo vệ flow ứng dụng**. Đối chiếu exact selectors, SPD/XFRM policy và route của source/destination, rồi xem packet có được encrypt hay đi đường khác.

## 46. Ca thực hành G — NAT-T mapping hết hạn trùng với rekey

**Dữ liệu:** Trước rekey, outer peer A được NAT `198.51.100.10:4500` tới B. Sau một khoảng idle, NAT thay source port; A retransmit CREATE_CHILD_SA, B trả lời mapping cũ trong log/capture.

**Giả thuyết:** NAT state/UDP4500 mapping ảnh hưởng IKE hoặc ESP path; rekey chỉ làm biểu hiện dễ thấy. Thu NAT/firewall session events, captures cả hai phía và keepalive schedule; không mở all UDP ports để thử.

## 47. Ca thực hành H — DPD timeout bắt đầu trước vòng rekey

**Dữ liệu:** 03:49:40Z gateway B mất outer IKE responses, 03:49:50Z DPD retry, 03:49:55Z BGP down, 03:50:00Z A rekey thất bại.

**Phân tích:** Packet path đã có dấu hiệu lỗi **trước** rekey. Giả thuyết outage ISP/NAT/HA làm cả DPD và rekey fail phù hợp hơn kết luận “rekey gây DPD”. Cần outer capture/counters trước 03:49:40Z.

## 48. Ca thực hành I — Tunnel 2 rekey lỗi, app vẫn dùng tunnel 1

**Dữ liệu:** Cloud dashboard tổng báo “rekey failed”. Kiểm tra chi tiết thấy tunnel 2 (standby) bị NO_PROPOSAL_CHOSEN; route tới app đang chọn tunnel 1, tunnel 1 encrypt/decrypt và HTTPS 200 liên tục.

**Phân tích:** Sự cố rekey có thật trên **tunnel 2**, nhưng chưa có bằng chứng nó gây outage ứng dụng ở tunnel 1. Report đúng scope, đồng thời cần lên kế hoạch sửa tunnel standby để giữ khả năng HA.

## 49. Ca thực hành J — BGP mất route sau khi ESP ngừng decrypt

**Dữ liệu:** B new inbound decrypt ngừng lúc 03:50:02Z; BGP keepalive của tunnel được ghi missing từ 03:50:03Z; BGP hold timer hết lúc 03:50:20Z và route tới API bị withdrawn.

**Phân tích:** Chuỗi ủng hộ ESP loss → BGP down → route outage, nhưng cần xác nhận peer A new outbound SPI và đúng child selector trước đó, không chỉ BGP timestamp. Nếu BGP session đã reset vì admin action trước 03:50:02Z, nguyên nhân có thể đảo ngược.

## 50. Ca thực hành K — HA switchover mang theo old SA state

**Dữ liệu:** Active VPN gateway A1 failover sang A2 lúc 03:49:59Z, gần soft rekey. A2 gửi SPI mới, cloud peer ghi `unknown SPI`; HA logs ghi SA state synchronization chưa hoàn tất.

**Giả thuyết:** HA replication/active peer transition tạo data-plane gap. Rekey là một trong các event gần đó, không mặc định là root cause. So HA device IDs, peer IP, inbound state, timestamps và active/standby counters.

## 51. Ca thực hành L — Anti-replay drop tăng khi traffic đi nhiều đường

**Dữ liệu:** New CHILD SA installed đúng, crypto proposals đều accepted; B báo replay-window drops khi high-throughput traffic bị reorder qua nhiều paths.

**Phân tích:** Có thể do reorder/ECMP/HA/out-of-window packets, không đơn giản là key mismatch. Xem sequence/counter deltas, session path, ESP SPI và capture ordering. **Không tắt anti-replay** để đạt PASS.

## 52. Ca thực hành M — Reauthentication hết hạn certificate

**Dữ liệu:** Tunnel chạy ổn nhiều giờ. Lần xác thực IKE mới báo certificate expired/peer ID mismatch; CHILD SA cũ vẫn hoạt động một thời gian rồi hết hạn, app bắt đầu timeout.

**Phân tích:** Sự cố **reauthentication/trust** khác CHILD SA soft rekey. Đọc validity window, PKI rotation, IKE_AUTH và old SA removal timeline; chuyển chủ PKI/VPN xử lý theo bảo mật, không bỏ kiểm tra certificate.

## 53. Ca thực hành N — Packet IKE lớn bị mất do fragmentation

**Dữ liệu:** Khi trao đổi certificate/proposal lớn, IKE UDP4500 packets fragments bị firewall/ISP drop, CREATE_CHILD_SA hoặc reauth retransmit. App traffic nhỏ ban đầu vẫn chạy; tới hard expiry mới mất.

**Phép thử:** Outer packet sizes, IP fragments/ICMP PTB, IKE fragmentation support, capture hai phía, counters/time. Không giảm MTU/đổi crypto hoặc tắt inspection khi chưa có evidence size-dependent.

## 54. Ca thực hành O — TLS fail sau rekey nhưng TCP qua VPN vẫn khỏe

**Dữ liệu:** New SA inbound/outbound đã cài và decrypt counters tăng, TCP three-way handshake tới đúng API thành công; sau đó `curl` báo certificate hostname mismatch.

**Phân tích:** Có thể DNS/private endpoint/LB virtual host/SNI sai, không phải ESP packet loss. Giữ hostname trong phép thử, đọc certificate SAN và proxy/app logs. Không dùng `curl --insecure` để “sửa mạng”.

## 55. Ca thực hành P — Chỉ request lớn stall trong khoảng đổi khóa

**Dữ liệu:** Health GET nhỏ liên tục HTTP 200, upload 20 MiB stall khi tunnel chuyển ESP SA và ISP path có MTU thấp; capture thấy TCP retransmits, ICMP PTB không tới sender.

**Giả thuyết cạnh tranh:** PMTU black hole/UDP encaps overhead, inspection/NAT buffer, app proxy body limit hoặc resource pressure lúc rekey. So MSS, packet sizes, fragment/PTB, ESP counters và app logs. Không quy mọi traffic lớn fail cho rekey crypto mismatch nếu small traffic vẫn qua được.

## 56. Bài tập tự luyện có đáp án

### Bài 1 — IKE SA khác CHILD SA thế nào?

**Đáp án:** IKE SA bảo vệ trao đổi điều khiển IKE; CHILD SA được thương lượng để bảo vệ traffic IPsec. IKE SA rekey và CHILD SA rekey có các mốc/lifetime khác nhau; một bên thành công không bảo đảm bên kia dùng được cho application flow.

### Bài 2 — Soft lifetime có tự cắt TCP sessions?

**Đáp án:** Không mặc định. Soft lifetime thường kích hoạt thương lượng SA mới trước hard expiry; nếu overlap và install đúng, TCP sockets có thể tiếp tục. Cần SPI/counters/packets để chứng minh outage.

### Bài 3 — Hard lifetime và khoảng mất traffic liên quan thế nào?

**Đáp án:** Nếu old SA hết hiệu lực trước khi new SA usable, traffic phù hợp có thể bị drop; nhưng phải xác minh SA expiry, new install, ESP packet loss và application retransmits cùng window, không chỉ xem cấu hình 3600 giây.

### Bài 4 — IKEv2 CREATE_CHILD_SA luôn là rekey dữ liệu?

**Đáp án:** Không. Exchange này có thể tạo/rekey CHILD SA hoặc rekey IKE SA theo message/notify context. Phải xác định SA IDs, SPIs và log semantics.

### Bài 5 — IKEv1 Quick Mode tương ứng khái niệm nào?

**Đáp án:** Thường là thương lượng Phase 2/IPsec SAs trong IKEv1. Không áp cứng thuật ngữ Phase 1/2 vào tất cả IKEv2 logs.

### Bài 6 — Tại sao SPI inbound A không nhất thiết giống outbound A?

**Đáp án:** ESP SAs là đơn hướng. Phải ghép **A outbound SPI ↔ B inbound SPI** và **B outbound ↔ A inbound**, không so hai hướng trên cùng gateway.

### Bài 7 — Hai peers cùng rekey có mặc định là lỗi?

**Đáp án:** Không. Giao thức/implementation có cách xử lý simultaneous rekey. Chỉ gọi lỗi nếu xuất hiện mismatch/failed installation/deletion gap cùng data loss thực, được chứng minh bằng logs và counters.

### Bài 8 — NO_PROPOSAL_CHOSEN thường dẫn tới hướng điều tra nào?

**Đáp án:** IKE/ESP proposals, thuật toán, key length, PFS/DH group theo SA/exchange, cùng cấu hình approved hai peer. Không tắt PFS hoặc hạ cipher để thử.

### Bài 9 — TS_UNACCEPTABLE khác mất TCP route thế nào?

**Đáp án:** Nó gợi ý traffic selector negotiation không được chấp nhận. Route có thể vẫn tồn tại, nhưng CHILD SA không bao gồm flow; cần selectors/SPD và route cùng lúc.

### Bài 10 — “CHILD SA installed” đã đủ để kết luận API đi qua VPN?

**Đáp án:** Chưa. Cần exact selectors, inner route/SPD/mark, cloud firewall, active tunnel, encrypted/decrypted packet deltas của flow và reply.

### Bài 11 — Vì sao UDP/500 PASS mà VPN vẫn fail?

**Đáp án:** Peer có thể chuyển IKE/NAT-T/ESP sang UDP/4500 hoặc dùng native ESP protocol 50; firewall/NAT có thể chặn đường data hoặc subsequent negotiation. Kiểm tra đường thực, không mở cả Internet.

### Bài 12 — ESP protocol 50 là TCP/UDP port 50?

**Đáp án:** Không. ESP native dùng IP protocol number 50; NAT-T ESP được bọc trong UDP/4500 khi áp dụng. BPF phải đúng kiểu traffic và outer IP family.

### Bài 13 — ESP encrypt tăng ở A, B decrypt không tăng: kết luận gì?

**Đáp án:** Chỉ biết có bất tương ứng cần khoanh vùng. Có thể outer path drop, wrong peer/HA, inbound SPI unknown, anti-replay hoặc counter đọc sai SA. Cần B outer capture và state/counters đúng SPI.

### Bài 14 — Một invalid SPI sau rekey có chứng minh mọi packets bị drop?

**Đáp án:** Không. Có thể là delayed old packet, HA state, unrelated source hoặc vài gói lẻ. Cần lượng drop theo SPI/time và tác động tới inner flow, tránh kết luận từ một log.

### Bài 15 — DPD OK có chứng minh ESP data plane khỏe?

**Đáp án:** Không. DPD/liveness kiểm tra IKE peer; CHILD SA selector, decrypt/replay hoặc route ứng dụng có thể lỗi khi IKE vẫn sống.

### Bài 16 — Reauth và rekey giống nhau không?

**Đáp án:** Không. Rekey thay khóa SA; reauthentication xác thực lại peer, có thể phải tạo IKE SA mới. Certificate expiry/peer ID mismatch có thể chỉ lộ khi reauth, cần xem IKE_AUTH và validity window.

### Bài 17 — Cùng phút rekey và HTTP timeout có chứng minh nhân quả?

**Đáp án:** Không. Phải chuẩn hóa UTC/clock offset/log precision, xác định thứ tự và chứng minh ESP loss/route changes liên quan. Logs có ingestion delay có thể gây đảo thứ tự giả.

### Bài 18 — Tại sao cần data theo hai gateway?

**Đáp án:** A log “sent/installed SA” không chứng minh B nhận request, installed inbound SPI hay decrypt packet. Ghép outer packets, message IDs và SA counters hai bên để tìm ranh giới mất gói.

### Bài 19 — BGP down sau ESP loss có thể là gì?

**Đáp án:** BGP keepalives chạy qua tunnel có thể mất, sau hold timer route bị withdrawn. Nhưng cũng cần loại trừ BGP admin reset/route change xảy ra trước rekey. Ghép timestamps và selected prefixes.

### Bài 20 — VPN hai tunnels, tunnel 2 rekey fail có chứng minh app outage?

**Đáp án:** Không. App có thể đang đi tunnel 1. Phải tra source effective route/ECMP, tunnel IDs, peer IPs và counters per tunnel.

### Bài 21 — Khi nào anti-replay drops liên quan rekey?

**Đáp án:** Khi các counters/sequence/paths chỉ ra packets new/old SPI bị loại trong overlap/HA/reorder window. Nhưng anti-replay là bảo vệ; không tắt nó để thử.

### Bài 22 — Traffic nhỏ PASS nhưng upload lớn stall, nên sửa lifetime?

**Đáp án:** Chưa. Nghi PMTU/MSS/ICMP PTB, fragmentation, tunnel overhead, NAT/firewall buffer hoặc proxy app limits. Đo packet sizes/retransmits trước khi chỉnh VPN crypto policy.

### Bài 23 — Vì sao không dùng ip -s xfrm state nguyên văn trong báo cáo?

**Đáp án:** Tùy môi trường, output có thể chứa **keying material**. Chỉ owner thực hiện truy xuất có kiểm soát, lọc SPI/counters/lifetime và che thông tin nhạy cảm ngay tại nguồn.

### Bài 24 — Để phân biệt NAT mapping loss với crypto mismatch, đo gì?

**Đáp án:** So UDP500/4500 outer 5-tuple và port translation, NAT/session logs, captures hai phía, IKE retransmits và peer notify. Nếu packet không tới B, không thể quy ngay lỗi proposal/PFS.

### Bài 25 — Đủ điều kiện nói rekey làm gián đoạn ứng dụng khi nào?

**Đáp án:** Có chronology chuẩn hóa: rekey failure/SA installation mismatch **xảy ra trước** traffic loss; old SA hard expiry hoặc new inbound SPI missing; ESP encrypt/decrypt/drop counters và inner TCP retransmits phù hợp; app request timing cùng tunnel/selector; alternative BGP/HA/ISP/NAT/route được loại trừ hợp lý. Sau thay đổi có phê duyệt, xác minh qua nhiều chu kỳ và kiểm tra security regression.

## 57. Mẫu báo cáo chẩn đoán gián đoạn đúng thời điểm rekey

```text
Incident: periodic HTTPS timeout over on-prem <-> cloud VPN
Window:
  2026-12-08T03:40:00Z to 2026-12-08T04:05:00Z
Source application:
  10.10.4.20:51872 -> api.private.example -> 10.40.8.15:443/TCP
  Request ID, DNS resolver/IP and actual socket endpoint recorded
Topology:
  Policy-based or route-based? Linux strongSwan + cloud VPN (illustrative)
  IKEv2; NAT-T UDP/4500 or native ESP path verified
  Tunnel 1 peer endpoint and tunnel 2 alternate path documented
Time alignment:
  A clock offset +/- ... ms, B clock offset, log event_time vs ingestion_time
IKE/CHILD baseline:
  Old IKE SA ID, CHILD SA ID, local/remote traffic selectors
  Old outbound A SPI, matching B inbound SPI, and opposite direction
  Soft trigger time/bytes and effective hard lifetime
Rekey:
  Initiated at T1; message ID, retransmits/notify if present
  New inbound/outbound SPIs installed at T2 and T3
  Old SA delete/hard expiry at T4
Data plane:
  A encrypted delta by SPI, B decrypted delta by matching inbound SPI
  B invalid-SPI/replay/drop counters and outer capture observations
  Inner TCP SYN/SYN-ACK/RST/retransmit timeline
Liveness/routing:
  DPD and BGP peer/accepted prefixes, route-selected tunnel
  NAT mapping/ISP/firewall/HA events during same interval
Application outcome:
  TCP, TLS verification, HTTP status and timeouts
Assessment:
  What was observed vs hypothesized, causal chain and falsification
Unverified:
  Explicit missing peer logs/counters, clock/metric sampling gaps
Safety:
  No forced rekey, SA flush, cipher downgrade or firewall bypass
Owner:
  Network/VPN/cloud/security/application on-call
Post-change plan:
  Approved change/rollback, both-direction ESP and HTTPS verification
  Multiple rekey cycles and fallback tunnel / route security checks
```

Đây là **mẫu giả định**. Không điền “SA installed” hoặc “peer decrypt verified” nếu chưa đọc evidence thực. Một nhận định root cause phải chỉ ra **điểm packet mất** và các nguyên nhân thay thế chưa bị loại trừ.

### 57.1. Ví dụ kết luận đủ thận trọng

> “Trong ba chu kỳ quan sát, ứng dụng mất TCP connectivity gần khoảng CHILD SA rekey. Ở chu kỳ thứ ba, A chuyển outbound sang ESP SPI mới lúc 03:50:01Z nhưng B ghi invalid SPI/decrypt drop cùng tunnel và thời điểm, trong khi B inbound SA chỉ xuất hiện 03:50:05Z. Bằng chứng ủng hộ rekey SA installation gap gây mất packets tạm thời. Chưa xác minh đầy đủ ảnh hưởng BGP/HA hoặc ISP tại hai chu kỳ đầu; cần chủ VPN so logs và xác thực hậu thay đổi trước khi đóng root cause.”

Báo cáo cần minh bạch mức độ kiểm chứng thay vì viết “VPN cứ rekey là tự ngắt”.

## 58. Checklist trước khi đóng incident

- [ ] Xác định đúng source/destination inner IP:port, VPN peer/tunnel ID, protocol và request time.
- [ ] Phân biệt IKEv1 vs IKEv2 và IKE SA vs CHILD/ESP SA rekey.
- [ ] Không nhầm reauthentication, DPD timeout, manual teardown hoặc HA failover với rekey thông thường.
- [ ] Ghi old/new IKE and CHILD IDs và ESP SPI **theo hai hướng A outbound/B inbound**.
- [ ] So soft/hard lifetime, time/byte threshold, jitter và thời điểm SA installed/deleted.
- [ ] Không gọi DELETE old SA là outage nếu new SA decrypt vẫn tăng.
- [ ] Chuẩn hóa UTC, NTP clock offset, time precision và ingestion delays.
- [ ] Xác minh packet application thật đi đúng tunnel, selector và route/spoke.
- [ ] Xem NAT-T UDP/500/4500 và native ESP protocol 50 đúng theo outer path.
- [ ] Nếu dùng NAT/CGNAT, đối chiếu mapping/outer IP:port trước/sau failure.
- [ ] Nếu CHILD rekey fail, đọc PFS/DH, approved proposals và exact notify.
- [ ] Xem IKE_AUTH/certificate/peer identity nếu là reauthentication failure.
- [ ] Kiểm tra traffic selectors, SPD/XFRM policy và route-based/VTI/XFRM path.
- [ ] Ghi per-SPI encrypt/decrypt/drop/replay **delta** cả hai peer.
- [ ] Không chia sẻ kernel XFRM state dump/key material hoặc nhạy cảm trong tickets.
- [ ] Bounded captures có filter đúng NIC/NAT/UDP4500, kiểm tra capture loss.
- [ ] Ghép inner TCP SYN/SYN-ACK/RST với outer ESP và timestamp.
- [ ] Ghi rõ DPD, BGP peer/route withdrawal, failover, ISP/firewall/HA events.
- [ ] Nếu có hai tunnels, không gộp data tunnel 1/2 và nhầm route selection.
- [ ] Không lấy metric sampled theo phút để khẳng định outage vài giây.
- [ ] Nếu chỉ gói lớn fail, điều tra MTU/MSS/PMTUD/fragmentation và app limits.
- [ ] Tách DNS, TCP, TLS/SNI/certificate, HTTP status và application timeout.
- [ ] Phát biểu observation, competing hypothesis, test bác bỏ và uncertainty riêng.
- [ ] Không force rekey, reset DPD/SA, restart tunnel, nới firewall hay hạ crypto vô phép.
- [ ] Owner phê duyệt change/rollback và hậu kiểm **nhiều chu kỳ rekey**, cả hai hướng.
- [ ] Sau khắc phục, kiểm tra VPN security policy, route failover và app-level SLO.

**Kết luận:** Một log thương lượng lại khóa xuất hiện gần thời điểm kết nối gián đoạn chỉ là **dấu hiệu cần điều tra**, không phải chứng cứ tự động về nguyên nhân. Phải tách IKE SA và CHILD/ESP SA, ghi soft/hard lifetime, ghép SPIs và counters mã hóa/giải mã theo **đúng chiều ở hai gateway**, chuẩn hóa timestamps, rồi đối chiếu data-plane packet loss với TCP retransmits và application errors. DPD, NAT-T, BGP, HA, selectors, firewall, MTU và TLS/HTTP có thể là nguyên nhân riêng hoặc đồng thời. Chỉ khi chuỗi **rekey event → SA installation/expiration anomaly → ESP data drop → application interruption** được quan sát và các giả thuyết thay thế được kiểm tra phù hợp, người vận hành mới nên đề xuất thay đổi có phê duyệt. Đây là cách troubleshooting kết nối VPN lai theo bằng chứng của module `NETWORK_TROUBLESHOOTING`.
