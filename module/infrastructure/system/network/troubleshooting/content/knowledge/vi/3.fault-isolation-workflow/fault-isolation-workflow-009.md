# Xác định điều kiện chuyển nhóm xử lý và thông tin cần bàn giao

## Mục tiêu học tập

Sau bài này, người học có thể:

- Nhận biết khi nào nên **tiếp tục điều tra**, **phối hợp nhóm khác**, **chuyển đầu mối kỹ thuật** hoặc **nâng mức điều phối sự cố**.
- Lựa chọn nhóm tiếp nhận dựa trên **phạm vi ảnh hưởng, điểm lỗi đã được khoanh vùng và bằng chứng**, tránh quy trách nhiệm theo cảm tính.
- Chuẩn bị gói bàn giao gồm nguồn, đích, giao thức/cổng, thời gian, tác động, phép thử, dữ liệu thô, giả thuyết và hành động kế tiếp.
- Dùng mốc thời gian có múi giờ, mã tương quan và điểm đo để nhóm nhận đối chiếu DNS, routing, firewall/NAT, TCP, TLS, HTTP và log ứng dụng.
- Xác nhận người/nhóm đã **nhận trách nhiệm theo dõi** nhằm tránh tình trạng ticket bị đẩy qua lại hoặc không ai theo sát khi sự cố còn diễn ra.

Bài thuộc chương **Quy trình khoanh vùng** trong mô-đun **NETWORK_TROUBLESHOOTING**. Mô-đun hướng đến xử lý sự cố mạng từ việc hiểu triệu chứng và phạm vi ảnh hưởng đến kiểm tra DNS, IP, routing, TCP, TLS và HTTP, dùng đo đạc, phân tích gói và log để tìm nguyên nhân. Khi bài toán vượt phạm vi một nhóm, chất lượng chuyển giao quyết định nhóm tiếp theo có tiếp tục từ chứng cứ sẵn có hay phải điều tra lại từ đầu.

## 1. Phân biệt chuyển nhóm kỹ thuật với nâng cấp xử lý sự cố

Ba hành động dưới đây phục vụ những mục đích khác nhau; trên thực tế có thể xảy ra đồng thời.

| Hành động | Khi dùng | Kết quả cần đạt |
| --- | --- | --- |
| **Nhờ phối hợp (consult)** | Cần quyền xem log firewall, DNS hoặc backend nhưng nhóm hiện tại vẫn điều phối được. | Nhóm liên quan cung cấp dữ liệu/ý kiến, đầu mối hiện tại tiếp tục theo dõi. |
| **Chuyển đầu mối kỹ thuật (transfer)** | Bằng chứng cho thấy nhánh điều tra tiếp theo thuộc hệ thống do nhóm khác vận hành, cần quyền hoặc khả năng can thiệp của họ. | Nhóm nhận xác nhận phạm vi và sở hữu bước kỹ thuật tiếp theo. |
| **Nâng mức điều phối (escalate)** | Ảnh hưởng lớn, nhiều dịch vụ cùng lỗi, có rủi ro mất an toàn, vượt thời gian/khả năng xử lý hoặc thiếu phối hợp. | Kích hoạt đầu mối trực, incident commander/on-call hoặc cơ chế mức độ nghiêm trọng của đơn vị. |

**Chuyển nhóm không đồng nghĩa kết luận nhóm đó gây ra lỗi.** Một nhóm có thể sở hữu điểm đo tiếp theo mà không phải là nguyên nhân gốc. Ví dụ, yêu cầu HTTPS timeout chưa đủ chứng minh firewall chặn; nhóm mạng có thể được mời xác minh đường đi và log NAT, trong khi nhóm ứng dụng vẫn theo dõi mức ảnh hưởng.

Tương tự, nâng mức điều phối là quyết định dựa trên **tác động và khả năng kiểm soát**; không cần chờ xác định đầy đủ nguyên nhân kỹ thuật nếu hệ thống đang gián đoạn nghiêm trọng.

### Thuật ngữ cần nhất quán

- **Nhóm đang xử lý (current owner):** đầu mối chịu trách nhiệm duy trì tiến độ, cập nhật sự cố và tìm nhóm phù hợp.
- **Nhóm nhận (receiving owner):** đầu mối nhận bước điều tra/can thiệp cụ thể sau khi xác nhận.
- **Incident commander / điều phối viên:** vai trò điều hành khi nhiều nhóm cùng xử lý; không nhất thiết là người trực tiếp sửa lỗi.
- **Handoff / bàn giao:** chuyển ngữ cảnh, bằng chứng, việc đang làm và trách nhiệm; khác với việc chỉ chuyển trạng thái ticket.
- **Sev/Priority:** phân loại mức độ theo quy định của tổ chức; không tự gán thời gian phản hồi hoặc cấp độ chuẩn khi đơn vị chưa có chính sách tương ứng.

## 2. Khi nào cần chuyển nhóm hoặc nâng mức điều phối?

Không có một ngưỡng thời gian chung cho mọi doanh nghiệp. Dùng quy định SLA/SLO, lịch trực và quy trình incident của đơn vị; nếu chưa có quy định rõ, quyết định dựa trên **tác động, độ khẩn cấp và khả năng thực hiện bước tiếp theo**.

### 2.1. Các điều kiện hành động

| Điều kiện quan sát được | Hành động phù hợp | Lý do |
| --- | --- | --- |
| Lỗi ảnh hưởng nhiều người dùng, toàn vùng mạng hoặc dịch vụ quan trọng; xu hướng tăng nhanh. | Nâng mức điều phối ngay theo quy trình; song song khoanh vùng các lớp. | Giảm thời gian khôi phục và tránh để một người tự xử lý sự cố nhiều miền. |
| Có rủi ro gián đoạn nghiêm trọng, an toàn thông tin hoặc thay đổi production nguy hiểm. | Mời đầu mối trực/on-call và nhóm có thẩm quyền; nếu nghi sự cố bảo mật, dùng kênh security incident. | Cần điều phối phạm vi ảnh hưởng và kiểm soát hành động. |
| Bằng chứng chỉ ra lớp hỏng nhưng cần log/capture/quyền ở hệ thống nhóm khác quản lý. | Nhờ phối hợp hoặc chuyển nhóm sở hữu điểm đo kế tiếp. | Nhóm hiện tại không thể chứng minh/bác bỏ giả thuyết từ vị trí đang có. |
| Kết quả trái nhau giữa các điểm đo, chưa xác định lỗi thuộc tầng nào. | Giữ một đầu mối; tổ chức phiên điều tra chung giữa các nhóm có liên quan. | Chuyển ticket tuần tự dễ mất bối cảnh, lặp phép đo và tạo vòng đùn đẩy. |
| Đã hết thời gian điều tra được quy định hoặc vượt chuyên môn công cụ/quyền truy cập. | Báo đầu mối phụ trách, chuyển chuyên gia thích hợp kèm những gì đã thử. | Tránh để sự cố dừng vì thiếu quyền hoặc quá thời hạn phản hồi. |
| Dấu vết dẫn tới nhà cung cấp Internet, DNS managed, CDN hoặc SaaS bên ngoài. | Mở yêu cầu với nhà cung cấp thông qua nhóm quản lý dịch vụ; giữ đầu mối nội bộ theo dõi. | Nhà cung cấp cần thông số flow, timestamp và kết quả đo từ cả hai phía. |
| Đã khôi phục nhưng chưa có nguyên nhân gốc hoặc còn nguy cơ tái phát. | Bàn giao cho nhóm sở hữu điều tra hậu sự cố theo quy trình. | Phân biệt khôi phục dịch vụ với kết thúc phân tích nguyên nhân. |

**Nguyên tắc ưu tiên:** nếu ảnh hưởng nghiêm trọng, không trì hoãn điều phối chỉ vì chưa xác định chính xác nhóm gây lỗi. Cử một đầu mối chịu trách nhiệm cập nhật; các nhóm kỹ thuật có thể khoanh vùng song song.

### 2.2. Câu hỏi quyết định trước khi chuyển nhóm

Trước khi chuyển một ticket, trả lời lần lượt:

1. **Ai đang bị ảnh hưởng?** Một máy, một subnet/VPN, một cụm pod, một vùng, hay tất cả người dùng? Dịch vụ trọng yếu nào dừng hoạt động?
2. **Lỗi xảy ra ở bước nào đã được chứng minh?** Phân giải tên, chọn route, TCP handshake, TLS handshake/xác thực chứng chỉ, hay sau khi server trả HTTP?
3. **Dữ liệu nào đã có và dữ liệu nào thiếu?** Có IP thực đã kết nối, 5-tuple, log, request ID và thời gian chính xác chưa?
4. **Ai sở hữu điểm đo/hành động kế tiếp?** Ví dụ DNS resolver, VPN gateway, firewall/NAT, load balancer, reverse proxy, ứng dụng hay nhà cung cấp.
5. **Có cần chuyển trách nhiệm hay chỉ cần họ hỗ trợ?** Nếu còn nhiều giả thuyết ngang nhau, phối hợp chung tốt hơn chuyển toàn bộ trách nhiệm.
6. **Nhóm nhận có biết nhiệm vụ cụ thể và đã xác nhận nhận việc chưa?** Nếu chưa, nhóm đang theo dõi vẫn giữ đầu mối cho tới khi có xác nhận hoặc incident commander phân công.

Một câu trả lời như “có vẻ do mạng” không đáp ứng câu hỏi 2 hoặc 4. Mô tả có thể hành động hơn là: “Từ VPN A đến `203.0.113.20:443/TCP`, client lặp SYN mà không thấy SYN-ACK; cần nhóm egress đối chiếu NAT và capture tại gateway trong cùng khoảng thời gian”.

## 3. Định tuyến đầu mối dựa trên bằng chứng theo lớp

Bảng dưới đây gợi ý **nhóm cần phối hợp để lấy bằng chứng kế tiếp**, không phải bản đồ khẳng định lỗi thuộc về nhóm đó.

| Triệu chứng hoặc bằng chứng | Nhóm cần mời trước tiên | Yêu cầu điều tra cụ thể | Kết luận chưa được phép suy ra |
| --- | --- | --- | --- |
| Resolver trả `SERVFAIL`, timeout DNS hoặc kết quả khác giữa resolver nội bộ và đối chứng. | Quản trị DNS/resolver; kèm đội mạng nếu truy vấn không đến được DNS. | Kiểm tra log truy vấn, upstream, forwarding, DNSSEC, cache, trạng thái resolver và thời điểm. | “Bản ghi DNS sai” chỉ từ một lần `SERVFAIL`. |
| `NXDOMAIN` cho tên cần tồn tại. | Chủ vùng DNS, đội ứng dụng quản lý tên miền hoặc nhóm vận hành DNS tùy nguồn dữ liệu. | Xác nhận FQDN đúng, câu trả lời authoritative, zone/delegation, TTL và thay đổi bản ghi. | “DNS public hỏng” khi client có thể đang dùng split-horizon. |
| Máy không có route phù hợp; route sai VRF/interface; không đi được qua gateway đầu tiên. | Đội endpoint/host hoặc đội routing/VPN tương ứng. | So bảng route, source IP, interface, VRF/network namespace, trạng thái tunnel/neighbor. | “Mạng lõi lỗi” trước khi xác định máy đã chọn đúng đường. |
| DNS thành công nhưng SYN lặp lại, chưa thấy SYN-ACK tại nguồn. | Nhóm mạng/egress, firewall/NAT, LB hoặc nhóm đích theo tuyến cụ thể. | Đối chiếu flow ở nhiều điểm đo, ACL, NAT translation, log đích, đường trả về. | “Firewall chặn” chỉ dựa vào timeout ở client. |
| Nhận TCP RST ngay hoặc kết nối bị đóng. | Nhóm sở hữu IP/port, LB/proxy, firewall và dịch vụ lắng nghe tùy điểm phát RST. | Xác định nguồn thực phát RST, socket listener, policy, health/backend. | “Ứng dụng chủ động từ chối” khi middlebox cũng có thể phát RST. |
| TCP kết nối nhưng TLS báo hostname mismatch, chain không tin cậy hoặc hết hạn. | Nhóm sở hữu TLS termination, chứng chỉ, ingress/LB hoặc PKI. | Kiểm tra SNI, cert thực server gửi, SAN, chuỗi CA, thời gian hệ thống và cấu hình TLS. | “Đường mạng bị chặn” khi handshake đã tới tầng TLS. |
| TLS hoàn tất; HTTP trả `502`/`503`/`504`. | Nhóm gateway/LB và ứng dụng/upstream liên quan. | Ghép request ID, upstream address, connect/read timeout, health, log và metric backend. | “Toàn mạng hỏng” chỉ vì mã 5xx. |
| Chỉ một subnet, ISP hoặc VPN lỗi; cùng dịch vụ hoạt động từ nguồn khác. | Đội quản lý mạng nguồn, VPN, egress, DNS split-horizon hoặc policy theo nguồn. | So IP đích thực, resolver, route, NAT/ACL, family IPv4/IPv6, proxy. | “Máy chủ tốt tuyệt đối” vì nguồn đối chứng hoạt động. |
| Endpoint chỉ lỗi một path hoặc thao tác; TCP/TLS ổn. | Nhóm ứng dụng/API, database hoặc backend sau gateway. | Phân tích method/path, dependency, auth, trace/request ID, latency. | “Không có vấn đề mạng nào” nếu một upstream còn có thể timeout. |
| Có cảnh báo tấn công, rò rỉ, lưu lượng bất thường hoặc chặn theo chính sách bảo mật. | Security/SOC theo quy trình sự cố bảo mật; phối hợp network/service owner. | Kiểm tra alert/policy và nhật ký có quyền truy cập phù hợp. | “Gỡ chặn để thử” khi chưa có đánh giá và thẩm quyền. |

**Ví dụ về tính giới hạn của bằng chứng:** `ping` thành công chỉ chứng minh trao đổi ICMP tại thời điểm thử, không chứng minh TCP/443, TLS hoặc ứng dụng tốt. `traceroute` dừng tại một hop không tự chứng minh mất gói tại hop đó: router có thể hạn chế phản hồi TTL-expired. `Test-NetConnection -Port 443` thành công chỉ xác nhận thử thiết lập TCP, chưa xác nhận chứng chỉ hoặc HTTP.

### Khi lớp lỗi chưa rõ

Không ép chọn một nhóm duy nhất. Tạo một phiên làm việc ngắn có **đầu mối điều phối rõ ràng** và người phụ trách các điểm đo:

```text
Client/app -> DNS -> host route/VPN -> firewall/NAT -> VIP/LB
          -> TLS termination -> reverse proxy -> backend/app
```

Ví dụ, đội endpoint xác nhận source IP và route; đội mạng lấy capture ở egress; đội LB xem listener/backend; đội ứng dụng tra request ID. Khi tìm được điểm khác biệt có bằng chứng, mới chuyển trọng tâm kỹ thuật sang nhánh tương ứng. Các nhóm phối hợp có thể tham gia cùng lúc nếu mức độ ảnh hưởng đòi hỏi.

## 4. Gói thông tin tối thiểu để bàn giao được ngay

Một gói bàn giao tốt phải trả lời **đang xảy ra điều gì, tại đâu, lúc nào, đã kiểm tra gì, cần người nhận làm gì**. Đừng chỉ chuyển screenshot lỗi hoặc dòng “please check network”.

### 4.1. Những trường bắt buộc trong bản bàn giao

| Nhóm dữ liệu | Nội dung cần ghi | Ví dụ |
| --- | --- | --- |
| **Mã và tình trạng sự cố** | Incident/ticket ID; người đang theo dõi; mức độ ảnh hưởng theo chính sách; thời điểm phát hiện. | `INC-20261208-027`; đang điều tra; 09:41 UTC+07. |
| **Tác động thực tế** | Số người/khách hàng, site/subnet/vùng chịu ảnh hưởng, tần suất, liên tục hay ngắt quãng, thay đổi gần nhất nếu biết. | 18/20 lần fail từ VPN A; nguồn văn phòng thử cùng thời điểm thành công. |
| **Nguồn** | Host/app/pod, source IP, giao diện, subnet/VLAN, VPN/proxy, vùng và nơi chạy phép thử. | `vpn-client-07`, `10.20.8.17`, VPN A, egress NAT chưa xác minh. |
| **Đích** | FQDN/URL, IP đã phân giải và IP **thực sự được kết nối**, port, IP family, VIP/LB/backend nếu có bằng chứng. | `api.example.com` → `203.0.113.20:443` trong lần lỗi. |
| **Giao thức và flow** | TCP/UDP/ICMP; port nguồn và đích nếu quan sát được; hướng, 5-tuple tại điểm đo trước/sau NAT. | `10.20.8.17:51842 -> 203.0.113.20:443 TCP` tại máy khách. |
| **Mốc thời gian** | Bắt đầu/kết thúc và mỗi lần tái hiện, có ngày, múi giờ/UTC offset, độ lệch đồng hồ nếu biết. | `2026-12-08T09:42:17+07:00` = `02:42:17Z`. |
| **Triệu chứng kỹ thuật** | Kết quả mong đợi so với thực tế, thông báo lỗi nguyên văn đã lọc bí mật; bước DNS/TCP/TLS/HTTP bị lỗi. | TCP connect timeout sau 3 giây; không có HTTP status. |
| **Thử nghiệm và bằng chứng** | Lệnh/công cụ, version nếu cần, tham số, kết quả thành công/thất bại, đối chứng, log/capture và điểm đo. | Capture tại client thấy SYN lặp, chưa thấy SYN-ACK; log gateway chưa có. |
| **Giả thuyết và mức tin cậy** | Phát hiện đã chứng minh; giả thuyết hiện tại; điều gì còn chưa loại trừ. | Có dấu hiệu lỗi trên đường tới IP đích; chưa xác định hop. |
| **Hành động kế tiếp** | Nhóm được yêu cầu, việc cụ thể, phạm vi/hạn xử lý theo quy trình, người phụ trách và cách cập nhật. | Đội egress tra NAT mapping và capture gateway cho đúng 5-tuple/timestamp. |
| **Thay đổi và rollback** | Đã chỉnh gì, lúc nào, ai duyệt, trạng thái hiện tại, có rollback/mitigation chưa. | Chưa thay cấu hình; không có rollback. |

Tên `api.example.com` và địa chỉ `203.0.113.0/24` trong ví dụ là dữ liệu dành cho tài liệu; dùng tên/địa chỉ thực tại môi trường có quyền truy cập khi áp dụng.

### 4.2. Ghi chính xác sự thật, giả thuyết và khoảng trống

Tách ba loại phát biểu để nhóm nhận không nhầm điều đã đo với điều suy đoán:

- **Đã quan sát:** “Client gửi 3 SYN trong capture từ `09:42:17` đến `09:42:20+07:00`; không thấy SYN-ACK ở điểm capture này”.
- **Suy luận/giả thuyết:** “Có thể mất gói trên chiều đi/chiều về, ACL, NAT hoặc đích không phản hồi”.
- **Chưa xác minh:** “Chưa có capture tại egress và firewall; chưa biết IP/cổng sau NAT”.

Việc **không thấy gói tại một điểm đo** không xác định gói đã biến mất ở đâu. Khi bàn giao, luôn gắn bằng chứng với interface, network namespace, thời gian capture, bộ lọc và hướng quan sát.

### 4.3. Đính kèm bằng chứng có thể dùng lại

Một bộ bằng chứng thường gồm:

1. **Lệnh và đầu ra ngắn**: `dig`/`Resolve-DnsName`, `ip route get`/`Test-NetConnection`, `curl`; ghi thời điểm chạy, máy chạy, tham số và mã thoát.
2. **Log/correlation ID**: request ID, trace ID, mã lỗi, log firewall/NAT, proxy/LB và backend trong cùng cửa sổ thời gian.
3. **Packet capture có giới hạn**: filter theo host/port/protocol, số gói hoặc thời gian thu, tên interface; nếu đưa file PCAP, áp dụng quy định phân quyền lưu trữ.
4. **So sánh đối chứng**: lần thành công và thất bại từ cùng nguồn hoặc từ nguồn tương đương; ghi rõ khác biệt giữa điều kiện thử.
5. **Timeline và thay đổi gần nhất**: deploy, cập nhật DNS, chính sách VPN/ACL, sự cố upstream; chỉ coi là liên quan khi có bằng chứng thời gian/ảnh hưởng.

Không đính kèm token, cookie, mật khẩu, header xác thực, dữ liệu người dùng hoặc payload không cần thiết. `curl -v` và PCAP có thể chứa thông tin nhạy cảm; lọc/redact trước khi chia sẻ, lưu file theo phạm vi truy cập phù hợp. Khi trao đổi với nhà cung cấp, chỉ cung cấp phần cần thiết và được phép.

## 5. Quy trình bàn giao rõ trách nhiệm

### Bước 1 — Đặt mức ưu tiên theo tác động

Ghi số người/luồng nghiệp vụ bị ảnh hưởng, thời điểm bắt đầu, dịch vụ quan trọng, nguy cơ tăng tải và workaround hiện có. Tuân theo quy định ưu tiên của tổ chức; nếu có rủi ro nghiêm trọng hoặc tiến triển nhanh, kích hoạt kênh trực/điều phối ngay dù nguyên nhân chưa rõ.

### Bước 2 — Khoanh vùng đủ để chỉ định phép đo tiếp theo

Dùng chứng cứ hiện có để mô tả tầng bị lỗi và giới hạn:

- DNS: tên được hỏi, resolver, loại record, response, thời gian.
- Routing/IP: IP nguồn và đích, interface/route, segment/VPN, điểm thử.
- TCP/UDP: flow theo điểm capture, SYN/SYN-ACK/RST hoặc datagram, firewall/NAT nếu có.
- TLS: TCP đã thành công chưa, SNI/hostname, chứng chỉ/cảnh báo, server terminator.
- HTTP: status, method/path, request ID, upstream/backend và độ trễ.

Nếu bằng chứng chưa đủ xác định lớp, gắn nhãn “chưa khoanh vùng” và chỉ định thu thêm dữ liệu thay vì gắn nguyên nhân.

### Bước 3 — Chọn nhóm nhận cùng yêu cầu hành động cụ thể

Viết yêu cầu như một tác vụ đo đạc có đầu ra:

> Đề nghị đội egress kiểm tra flow TCP từ `10.20.8.17:51842` tới `203.0.113.20:443` trong khoảng `2026-12-08T02:42:17Z`–`02:42:25Z`; cung cấp NAT translation, quyết định ACL và capture trước/sau gateway nếu có. Client thấy SYN lặp nhưng chưa thấy SYN-ACK.

Đề nghị “kiểm tra mạng” thiếu mục tiêu và dễ dẫn đến trao đổi vòng vo. Nếu cần hai nhóm, xác định rõ mỗi nhóm phải trả lời câu hỏi nào và ai tổng hợp.

### Bước 4 — Gửi bằng chứng, chuyển trạng thái và yêu cầu xác nhận

Bản giao nên nằm trên ticket/incident channel thống nhất, liên kết log/trace theo quyền truy cập và có người nhận cụ thể. Người gửi cần:

- Xác nhận **nhóm/người nhận đã nhận**, có khả năng truy cập dữ liệu và hiểu hành động tiếp theo.
- Ghi **thời điểm bàn giao**, trạng thái sản phẩm và mốc cập nhật tiếp theo theo quy định.
- Chỉ chuyển primary owner khi nhóm nhận đồng ý hoặc điều phối viên phân công. Nếu chưa ai nhận, giữ đầu mối đang theo dõi và nâng cấp xử lý theo quy trình; không bỏ ticket ở trạng thái không người chịu trách nhiệm.
- Với sự cố khẩn cấp, dùng kênh trực/bridge cùng ticket để các nhóm vừa hành động vừa cập nhật một nguồn sự thật.

Nếu có hai vùng trách nhiệm giao nhau, có thể giữ incident owner ở nhóm trực ban trong khi chuyển từng tác vụ kỹ thuật. Điều này giảm việc ticket bị chuyển qua lại mà không ai cập nhật người dùng.

### Bước 5 — Theo dõi, nhận kết quả, khép vòng

Nhóm nhận phản hồi bằng dữ liệu đo cùng timestamp, điểm quan sát và câu trả lời cho nhiệm vụ đã nhận. Đầu mối tổng hợp:

1. Phép đo mới hỗ trợ/bác bỏ giả thuyết nào?
2. Mức ảnh hưởng và trạng thái dịch vụ hiện tại đã thay đổi chưa?
3. Có cần nhóm khác hỗ trợ hoặc nâng mức điều phối không?
4. Đã cập nhật ticket/timeline và thông báo theo quy trình chưa?
5. Nếu có mitigation, đã đo lại từ **góc nhìn người dùng** và có kế hoạch xử lý gốc chưa?

**Chỉ đóng sự cố** theo tiêu chí vận hành đã thống nhất: quan sát thực tế xác nhận dịch vụ phục hồi, người phụ trách chấp thuận và các việc cần theo dõi còn lại được chuyển giao. Không coi việc “đã chuyển ticket” hoặc “thay rule xong” là xác nhận lỗi đã hết.

## 6. Lệnh hỗ trợ tạo gói bàn giao (Linux và Windows)

Các lệnh sau dùng cho **quan sát và thử nghiệm có phạm vi**, thay bằng đích thực được phép kiểm tra. Chúng không tự xác định chủ sở hữu lỗi.

### 6.1. Linux: thời gian, DNS, route, TCP/TLS/HTTP

```bash
date --iso-8601=seconds
ip -br addr
getent ahosts api.example.com
dig +time=2 +tries=1 api.example.com A
dig +time=2 +tries=1 api.example.com AAAA
ip route get 203.0.113.20
```

Lưu thời điểm chạy và IP thực để nhóm nhận có thể lặp phép thử. `ip route get` cho biết route/source address dự kiến theo kernel, **không** khẳng định gói đã qua firewall hoặc IP sau NAT.

```bash
date --iso-8601=seconds
curl -sS -o /dev/null --connect-timeout 3 --max-time 10 \
  -w 'remote_ip=%{remote_ip} local_ip=%{local_ip} local_port=%{local_port} http_code=%{http_code} connect_s=%{time_connect} tls_total_s=%{time_appconnect} total_s=%{time_total}\n' \
  https://api.example.com/health
```

Lưu **mã thoát và thông báo lỗi** cùng các trường thống kê. `time_connect` tính đến khi TCP connect hoàn tất; `time_appconnect` là thời gian tích lũy tới khi TLS hoàn tất, không phải chỉ riêng độ dài TLS handshake. `http_code=000` trong lỗi kết nối **không phải** mã HTTP do server trả về. Nếu `curl` đi qua proxy, `remote_ip` có thể là IP proxy; cần ghi và đối chiếu cấu hình proxy/NO_PROXY trước khi diễn giải kết quả.

Để xem socket hoặc bắt gói với filter giới hạn:

```bash
sudo ss -tnp
sudo tcpdump -i any -nn -tttt -c 40 'host 203.0.113.20 and tcp port 443'
```

`tcpdump -tttt` hiển thị thời gian theo timezone của host chạy lệnh; ghi rõ timezone và đồng bộ đồng hồ. Không xuất payload hay dữ liệu xác thực nếu chỉ cần IP/TCP flags và timestamp. Một số interface hoặc cơ chế offload có thể khiến packet capture tại host khác biểu hiện trên dây; ghi điểm thu và đối chiếu thiết bị trung gian khi cần.

### 6.2. Windows PowerShell: DNS và TCP

```powershell
Get-Date -Format o
Get-NetIPAddress
Resolve-DnsName api.example.com -Type A
Resolve-DnsName api.example.com -Type AAAA
Test-NetConnection api.example.com -Port 443 -InformationLevel Detailed
```

Kết quả TCP test không xác nhận TLS/HTTP. Nếu DNS trả nhiều địa chỉ, ghi **đích thực** của phép thử; đừng coi tất cả IP hoạt động giống nhau. Để kiểm tra đường tới IP trên Windows, có thể dùng `tracert 203.0.113.20` trong phạm vi được cho phép, nhưng hop không phản hồi ICMP không đủ chứng minh nơi mất gói ứng dụng.

Khi cần log TLS hoặc HTTP chi tiết, ưu tiên dữ liệu từ client, reverse proxy/LB, và backend với cùng request ID hơn là chỉ dựa vào mã lỗi của trình duyệt.

## 7. Mẫu bàn giao incident có thể dùng trực tiếp

Mẫu sau phù hợp để điền vào ticket hoặc sổ trực. Những trường chưa có bằng chứng phải ghi **“chưa xác minh”**, không tự đoán. Đây là **ví dụ giả định**, dùng dải IP tài liệu, không phản ánh sự cố thực tế.

```yaml
incident_id: INC-20261208-027
title: "TCP connect timeout tới API từ VPN A"
state: "investigating"
priority: "đánh giá theo chính sách trực của tổ chức"
reported_at: "2026-12-08T09:41:00+07:00"
current_owner: "nhóm trực hệ thống"
impact:
  users: "Nhóm người dùng VPN A, số lượng đang xác minh"
  symptom: "HTTPS timeout gián đoạn"
  reproducibility: "6/10 phép thử thất bại từ VPN A; nguồn văn phòng thông"
  business_effect: "Không gửi được một số yêu cầu API"
expected_result: "GET /health trả HTTP 200 trong 2 giây"
observed_result: "TCP connect timeout sau 3 giây; không có HTTP response"
source:
  host: "vpn-client-07"
  ip_before_nat: "10.20.8.17"
  source_port_at_capture: 51842
  vpn_or_segment: "VPN A"
  proxy: "chưa xác minh"
  egress_nat_ip: "chưa xác minh"
destination:
  fqdn: "api.example.com"
  resolved_ip_at_reproduction: "203.0.113.20"
  connected_ip: "203.0.113.20"
  ip_family: "IPv4"
  transport: "TCP"
  destination_port: 443
time_window:
  first_observed: "2026-12-08T09:41:00+07:00"
  reproduced_from: "2026-12-08T09:42:17+07:00"
  reproduced_to: "2026-12-08T09:42:25+07:00"
  client_clock_sync: "chưa xác minh"
observations:
  - "DNS A trả 203.0.113.20 trong lần thử"
  - "Client gửi nhiều SYN; tại client không thấy SYN-ACK"
  - "Nguồn văn phòng gọi thành công trong cửa sổ đối chứng"
hypotheses:
  supported: "Có sự khác biệt theo nguồn hoặc đường kết nối TCP"
  unverified:
    - "Không biết điểm mất gói hoặc vấn đề chiều trả về"
    - "Chưa đối chiếu ACL, NAT translation, listener ở đích"
evidence:
  - "Đầu ra dig và curl (đã lọc dữ liệu nhạy cảm)"
  - "PCAP lọc đúng TCP/443 tại client; lưu trong kho incident"
  - "Thời gian và địa chỉ flow theo từng lần thử"
changes_made: "Chưa thay đổi cấu hình"
requested_team: "nhóm egress/firewall"
requested_action: >-
  Đối chiếu flow 10.20.8.17:51842 -> 203.0.113.20:443 TCP trong
  khoảng 2026-12-08T02:42:17Z đến 02:42:25Z; xác minh NAT mapping,
  policy và gói tại gateway. Trả lại timestamp, điểm quan sát,
  quyết định policy và dấu vết SYN/SYN-ACK.
handoff_owner: "nhóm trực hệ thống, chờ nhóm egress xác nhận"
next_update: "theo lịch trực/incident bridge"
acceptance_status: "pending"
```

**Cách đọc mẫu:** `acceptance_status: pending` nghĩa là nhóm được đề nghị chưa xác nhận nhận việc; đầu mối `current_owner` vẫn phải theo dõi. Các trường “chưa xác minh” chỉ ra chỗ phải thu dữ liệu tiếp. Không chuyển quyền sở hữu chỉ vì đã gắn tên nhóm trong ticket.

Nếu nguyên nhân sau đó chuyển về DNS, TLS hoặc backend, **không cần tạo incident mới** chỉ để đổi nhóm kỹ thuật. Ghi mốc phát hiện mới, bằng chứng mới và lịch sử owner/việc đã giao để giữ một dòng thời gian liên tục.

## 8. Ví dụ quyết định chuyển nhóm và mẫu thông điệp ngắn

### Tình huống A — Lỗi DNS từ một mạng

**Quan sát:** Nhân viên trong VPN A tra `portal.example.com` qua resolver nội bộ nhận `SERVFAIL` liên tục trong 5 phút; nguồn trong văn phòng dùng resolver khác trả A bình thường. Chưa có dữ liệu phân biệt lỗi upstream, policy truy vấn hay mạng VPN không tới được resolver.

**Bàn giao phù hợp:** mời đội DNS/resolver kiểm tra truy vấn, cấu hình forwarding, cache và response code theo thời gian; đội VPN/network đối chiếu gói tới resolver nếu log resolver không thấy yêu cầu. Giữ một incident owner. Chưa kết luận “bản ghi DNS sai” vì `SERVFAIL` không tương đương `NXDOMAIN`.

### Tình huống B — TCP thông, TLS sai hostname

**Quan sát:** TCP/443 thiết lập từ nhiều nguồn; TLS client báo `hostname mismatch`, certificate được trả không khớp tên trong URL. Có timestamp, SNI và certificate chain của phiên bị lỗi.

**Bàn giao phù hợp:** nhóm sở hữu TLS termination/ingress và quản trị chứng chỉ đối chiếu listener, mapping SNI, cert và thay đổi gần đây. Đội mạng vẫn có thể hỗ trợ nếu cần xác minh thiết bị trung gian; không nên mở firewall khi TCP handshake đã thông và bằng chứng lỗi nằm ở xác thực tên TLS.

### Tình huống C — HTTP 503 cho nhiều người dùng

**Quan sát:** HTTP request đến LB, TLS hoàn tất; gateway trả `503` tăng vọt trên nhiều path, có request ID và backend health chuyển trạng thái unhealthy. Ảnh hưởng trực tiếp dịch vụ quan trọng.

**Bàn giao phù hợp:** **nâng mức điều phối theo chính sách ngay**, đồng thời giao nhóm LB/ingress và ứng dụng kiểm tra upstream health, log backend, dependency và thay đổi gần thời điểm bắt đầu. Bảo toàn request ID/timeline; không chờ kết luận root cause mới mở bridge.

### Thông điệp bàn giao ngắn để dùng trong ticket/bridge

> **INC-20261208-027 | Đề nghị đội egress hỗ trợ** — Từ `vpn-client-07 (10.20.8.17)`, truy cập `api.example.com (203.0.113.20:443/TCP)` trong `09:42:17–09:42:25 UTC+07` bị TCP connect timeout. Capture phía client thấy SYN lặp, không thấy SYN-ACK; nguồn văn phòng thành công trong phép thử đối chứng. Chưa có bằng chứng về NAT/ACL hoặc điểm mất gói. Nhờ đối chiếu flow, NAT translation, policy và capture tại gateway; phản hồi kèm timestamp/điểm đo. Log và PCAP đã đính kèm trong ticket theo quyền truy cập. Nhóm trực vẫn theo dõi incident cho tới khi xác nhận chuyển trách nhiệm.

Thông điệp chỉ nêu **quan sát, phạm vi, việc cần làm và trách nhiệm**; tránh khẳng định lỗi do firewall khi dữ liệu chưa đủ.

## 9. Những lỗi bàn giao thường gặp

| Cách làm thiếu hiệu quả | Cách cải thiện |
| --- | --- |
| Chuyển nhóm vì thấy từ khóa “network” trong báo lỗi. | Ghi bằng chứng thuộc bước DNS/routing/TCP/TLS/HTTP và yêu cầu đo tiếp tại điểm do nhóm kia quản lý. |
| Gửi “Ping không được, nhờ check server”. | Ghi nguồn, đích, ICMP loại nào, thời điểm, kết quả TCP/443 hoặc HTTP thực tế; ping thất bại có thể do chính sách ICMP. |
| Chỉ đính kèm screenshot mà không có timestamp/múi giờ. | Ghi ISO 8601 có UTC offset, hệ thống phát log và ID của yêu cầu. |
| Không phân biệt IP DNS trả với IP socket kết nối. | Đưa cả FQDN, record A/AAAA, resolver và remote IP thực của phiên bị lỗi. |
| Không ghi nơi bắt gói, NAT/proxy. | Ghi interface, filter, hướng, trước/sau NAT và mapping nếu có, tránh so 5-tuple từ hai phía như một flow nguyên vẹn. |
| Đánh dấu “đã chuyển” khi nhóm nhận chưa xác nhận. | Giữ current owner, xin acknowledgment và báo điều phối nếu bị chậm hoặc tranh chấp trách nhiệm. |
| Thay DNS, restart service hoặc mở firewall trước khi thu bằng chứng. | Giữ baseline; thử một giả thuyết mỗi lần, ghi thay đổi, thời gian, kết quả và rollback. |
| Chia sẻ PCAP hoặc `curl -v` nguyên bản lên kênh rộng. | Redact thông tin nhạy cảm, giới hạn scope, chia sẻ trong kho có phân quyền. |
| Đóng incident sau khi một phép thử từ laptop thành công. | Kiểm tra lại trải nghiệm của nhóm nguồn bị ảnh hưởng, xu hướng lỗi và thỏa tiêu chí phục hồi theo quy trình. |

## 10. Bài tập thực hành: quyết định người nhận và nội dung bàn giao

**Bối cảnh:** Lúc `2026-12-08T14:03:00+07:00`, 60% request tới một API thanh toán trả `HTTP 504` từ reverse proxy. TLS hoàn tất và có request ID, gateway log cho thấy upstream response timeout. Đội ứng dụng chưa thấy request ID trong log của một số pod; đội mạng chưa được mời. Một kỹ sư nói “504 chắc chắn do firewall, gửi ticket network”.

**Yêu cầu:**

1. Có cần nâng mức điều phối ngay không? Dựa trên yếu tố nào thay vì chỉ dựa vào mã 504?
2. Nhóm nào nên phối hợp trước và mỗi nhóm cần kiểm tra một câu hỏi gì?
3. Những thông tin tối thiểu nào phải có trong bản bàn giao để phân biệt timeout do mạng, proxy hay ứng dụng?
4. Từ việc pod không có request ID, có thể kết luận gói bị firewall chặn không? Bằng chứng tiếp theo là gì?
5. Viết một câu yêu cầu hành động cụ thể kèm cửa sổ thời gian và điểm đo.

**Đáp án định hướng:**

- Với API thanh toán và tỉ lệ lỗi 60%, tác động nghiệp vụ có thể nghiêm trọng: đối chiếu chính sách severity/on-call và kích hoạt điều phối sớm, không chờ xác định chính xác nguyên nhân.
- Mời nhóm reverse proxy/ingress xác minh upstream được chọn, thời gian connect/read, trạng thái connection pool/retry và request ID; nhóm ứng dụng kiểm tra handler, dependency và pod log; mời nhóm mạng nếu có dấu vết connect timeout, RST, retransmission hoặc khác biệt theo tuyến cần xác minh.
- Bàn giao nguồn, FQDN, IP:port thực, protocol, path/method, timestamp có offset, tỉ lệ lỗi và mẫu thành công/thất bại, request ID, proxy upstream address, các timeout đã đặt, thay đổi gần đây và điểm quan sát.
- Pod thiếu request ID có nhiều khả năng: request chưa tới pod, proxy retry sang backend khác, pod log mất/mẫu không đủ, timeout ở connect hoặc có lỗi trước middleware ghi log. Cần ghép log proxy–LB–pod cùng ID/timestamp và capture ở hai phía để phân biệt; **chưa thể quy trách nhiệm cho firewall**.
- Ví dụ câu giao việc: “Trong `2026-12-08T07:03:00Z`–`07:08:00Z`, đề nghị đội ingress xuất bản ghi upstream target và connect/read timeout ứng với request ID lỗi, còn đội ứng dụng đối chiếu pod và dependency theo các ID đó; nhóm trực tổng hợp và cập nhật bridge”.

**Tiêu chí hoàn thành:** người nhận có thể bắt đầu phép đo cụ thể mà không phải hỏi lại “nguồn nào, đích nào, khi nào, lỗi gì, đã thử gì?”, đồng thời incident vẫn có một người chịu trách nhiệm điều phối cho tới khi dịch vụ phục hồi và các công việc còn lại được ghi nhận.

## Ghi nhớ khi trực sự cố

Bàn giao tốt là một **bước có kiểm soát trong quy trình khoanh vùng**. Đo đủ để xác định **điểm cần kiểm tra kế tiếp**, chọn đúng người có khả năng quan sát hoặc hành động tại điểm đó, rồi giao bằng chứng cùng nhiệm vụ và mốc cập nhật. Khi mức ảnh hưởng cao, nâng điều phối ngay; khi còn nhiều giả thuyết, giữ một đầu mối và phối hợp thay vì chuyền ticket vòng quanh. Mọi quyết định phải dựa trên triệu chứng, phạm vi và dữ liệu đã đo, không dựa trên suy đoán từ tên công nghệ.
