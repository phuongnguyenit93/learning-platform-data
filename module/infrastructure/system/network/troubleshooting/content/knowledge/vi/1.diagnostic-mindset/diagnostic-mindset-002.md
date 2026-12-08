# Phân biệt triệu chứng, nguyên nhân trực tiếp và nguyên nhân gốc

Trong xử lý sự cố mạng, câu nói “mạng bị lỗi” chưa đủ để quyết định phải sửa gì. Một người dùng không mở được ứng dụng có thể vì tên miền phân giải sai, đường đi IP bị chặn, phiên TCP không thiết lập được, bắt tay TLS thất bại hoặc máy chủ HTTP không phục vụ yêu cầu. Ngay cả khi đã xác định được điểm hỏng, việc khôi phục dịch vụ vẫn chưa chắc loại bỏ được nguyên nhân khiến sự cố tái diễn.

Bài học này thuộc chương **Tư duy chẩn đoán** của module **NETWORK_TROUBLESHOOTING**. Mục tiêu là rèn cách đi từ **triệu chứng quan sát được → nguyên nhân trực tiếp gây lỗi → nguyên nhân gốc có thể kiểm chứng**, dùng bằng chứng từ yêu cầu thực tế, DNS, IP, routing, TCP, TLS, HTTP, gói tin và log. Người học sẽ biết đề xuất phép thử để bác bỏ giả thuyết trước khi thay đổi cấu hình.

## 1. Ba khái niệm thường bị nhầm lẫn

Giả sử người dùng báo: “Từ 09:15, ứng dụng đặt hàng đôi lúc trả về HTTP 502”. Đây là **triệu chứng**. Log reverse proxy ghi “connection refused” khi kết nối đến backend là bằng chứng về **nguyên nhân trực tiếp**: proxy không thiết lập được kết nối TCP tới cổng dịch vụ được cấu hình. Điều tra tiếp cho thấy bản phát hành vừa đổi cổng ứng dụng từ 8000 sang 8080 nhưng cấu hình upstream của proxy vẫn dùng 8000; **nguyên nhân gốc** nằm ở sự không đồng bộ cấu hình trong quy trình phát hành.

| Khái niệm | Câu hỏi cần trả lời | Dạng bằng chứng | Đầu ra hữu ích |
| --- | --- | --- | --- |
| **Triệu chứng (symptom)** | Ai hoặc hệ thống nào thấy điều bất thường, lúc nào, ở đâu, ảnh hưởng đến mức nào? | Thông báo lỗi, mã trạng thái, tỷ lệ thất bại, độ trễ, thời điểm, nguồn và đích | Phát biểu có thể đo lại, ví dụ “25% yêu cầu từ mạng A trả 502 trong 10 phút” |
| **Nguyên nhân trực tiếp (immediate/proximate cause)** | Cơ chế kỹ thuật nào ngay tại điểm hỏng khiến thao tác thất bại? | Bản tin DNS, trạng thái kết nối, SYN/RST, lỗi xác thực TLS, log upstream | Giải thích cụ thể “kết nối từ proxy tới backend:8000 bị từ chối vì không có tiến trình lắng nghe” |
| **Nguyên nhân gốc (root cause)** | Vì sao cơ chế hỏng ấy xuất hiện, và sửa điều gì để ngăn lặp lại trong cùng điều kiện? | Lịch sử thay đổi, cấu hình thực tế so với cấu hình mong muốn, log triển khai, bằng chứng tái hiện | Lỗi cấu hình, thiết kế hoặc quy trình được xác minh và có biện pháp phòng ngừa |

Ba cấp độ **không phải ba tên gọi cho cùng một sự kiện**:

- “Không truy cập được https://api.example.internal” chỉ là triệu chứng; chưa chứng minh DNS hay firewall hỏng.
- “SYN gửi đi nhưng không nhận SYN-ACK” là quan sát ở tầng TCP. Muốn khẳng định ACL chặn, cần thêm bằng chứng từ thiết bị chặn, flow log hoặc phép thử đối chứng.
- “Dịch vụ hoạt động trở lại sau khi khởi động lại router” là diễn biến phục hồi; riêng sự trùng thời gian chưa chứng minh router là nguyên nhân gốc.
- “Nhân viên thao tác sai” thường chưa phải kết luận đủ sâu. Cần chỉ ra thao tác nào, tại sao cấu hình sai vẫn được chấp nhận, và cơ chế kiểm soát nào có thể ngăn tái diễn.

Một sự cố có thể có **nhiều nguyên nhân gốc hoặc điều kiện góp phần**. “Nguyên nhân gốc” không bắt buộc là một điểm duy nhất, và không phải lúc nào cũng nằm ở lớp mạng thấp nhất.

### Chuỗi nhân quả mẫu

~~~mermaid
flowchart TD
    A["Quy trình triển khai không kiểm tra đồng bộ cổng<br/>(nguyên nhân gốc)"] --> B["Ứng dụng đổi sang cổng 8080; upstream vẫn là 8000<br/>(điều kiện cấu hình gây hỏng)"]
    B --> C["Proxy kết nối TCP tới backend:8000 bị từ chối<br/>(nguyên nhân trực tiếp)"]
    C --> D["Người dùng nhận HTTP 502<br/>(triệu chứng)"]
    E["Log proxy, cấu hình và lịch sử phát hành"] -. "xác minh từng mắt xích" .-> B
~~~

**Tác nhân kích hoạt (trigger)** và **nguyên nhân gốc** cũng khác nhau. Bản phát hành lúc 09:10 có thể là sự kiện kích hoạt; cơ chế phát hành cho phép cấu hình backend/proxy lệch nhau mới là lỗ hổng cần sửa lâu dài. Ngược lại, nếu một thay đổi thủ công được kiểm tra và phê duyệt đúng nhưng thiết bị có lỗi phần mềm chưa biết, kết luận gốc có thể nằm ở lỗi phần mềm đó. Không mặc định mọi sự cố đều do quy trình.

## 2. Mô tả triệu chứng trước khi giải thích nó

Một mô tả tốt cần đủ cụ thể để người khác tái hiện và phân biệt với các lỗi tương tự. Ghi ít nhất:

1. **Thao tác và kết quả kỳ vọng:** truy cập URL nào, giao thức/cổng nào, dự kiến nhận gì (ví dụ HTTP 200 và JSON hợp lệ).
2. **Kết quả thực tế:** tên lỗi chính xác, mã HTTP, timeout bao nhiêu giây, tỷ lệ thất bại, ảnh chụp/log có timestamp.
3. **Phạm vi:** tất cả người dùng hay chỉ mạng/VLAN, chi nhánh, vùng địa lý, pod, trình duyệt, hệ điều hành cụ thể?
4. **Thời gian:** bắt đầu, kéo dài, liên tục hay gián đoạn; múi giờ của log; thay đổi gần thời điểm bắt đầu.
5. **Đối chứng:** cùng đích từ mạng khác, cùng nguồn tới đích khác, tên miền so với IP, yêu cầu thành công so với thất bại.

Ví dụ yếu: “DNS lỗi, phải restart DNS”.

Ví dụ tốt hơn: “Từ 09:15 đến 09:30 (UTC+7), 8/10 lần truy cập https://api.example.internal/health từ máy A trả lỗi phân giải tên; từ máy B ở mạng khác 10/10 lần trả HTTP 200. Máy A dùng resolver 10.0.0.53. Chưa xác định tại resolver, zone hay client cache.”

Phát biểu thứ hai giữ rõ **điều đã thấy** và **điều chưa biết**. Từ đó có thể thiết kế phép thử phù hợp.

## 3. Xác định ranh giới thất bại theo đường đi yêu cầu

Với kết nối HTTPS thông thường, hãy lần theo luồng xử lý từ client đến ứng dụng. Các lớp có thể chồng lấn (proxy, cache, CDN, service mesh), vì vậy đây là bản đồ kiểm tra chứ không phải quy tắc rằng mỗi lỗi chỉ thuộc một tầng.

| Chặng kiểm tra | Ví dụ triệu chứng hoặc phép đo | Nguyên nhân trực tiếp *có thể có* | Điều chưa được phép kết luận |
| --- | --- | --- | --- |
| DNS | Truy vấn trả NXDOMAIN, SERVFAIL, timeout hoặc địa chỉ không mong đợi | Không có bản ghi phù hợp; resolver không trả lời; dữ liệu trả về không còn trỏ tới dịch vụ | Chưa biết sai ở client cache, resolver, authoritative zone hay quy trình cập nhật |
| Địa chỉ IP và route | Không có route phù hợp; gói đi sai giao diện; TTL exceeded | Kernel chọn next hop sai hoặc không có đường đi | Một lần traceroute thiếu hop không chứng minh hop đó chặn lưu lượng |
| TCP | Kết nối timeout, bị RST hoặc bị từ chối | SYN không được đáp ứng; bên đích gửi RST; không có tiến trình nghe tại cổng | Không mặc định là firewall khi SYN thất bại; còn khả năng sai đích, NAT, máy đích quá tải |
| TLS | Bắt tay TLS thất bại; lỗi chứng chỉ | Không kiểm chứng được chuỗi tin cậy, tên máy hoặc thời hạn chứng chỉ; không thống nhất được phiên bản/cipher | HTTP chưa chắc đã được gửi; không quy lỗi cho API handler |
| HTTP / ứng dụng | 502, 503, 504, 500 hoặc phản hồi chậm | Proxy không kết nối được upstream, không có backend khỏe, upstream phản hồi quá chậm hoặc ứng dụng lỗi | Mã trạng thái chỉ gợi ý điểm sinh lỗi; cần log và request ID để xác định |

**Quy tắc làm việc:** tìm **ranh giới đầu tiên mà kết quả khác kỳ vọng**, sau đó kiểm tra một bước trước và một bước sau ranh giới đó. Chẳng hạn, nếu phân giải tên đúng và TCP hoàn tất nhưng TLS thất bại vì chứng chỉ hết hạn, việc sửa route không nhắm vào cơ chế đã quan sát.

### Bộ lệnh khảo sát nhanh

Các tên miền, địa chỉ IP bên dưới chỉ là ví dụ trong mạng giả định; thay bằng đích được phép kiểm tra. Chạy phép thử từ **chính nguồn bị ảnh hưởng** và ghi timestamp. Trên Windows PowerShell dùng curl.exe để tránh nhầm với bí danh của Windows PowerShell cũ.

**DNS và đường đi (Linux):**

~~~bash
date -Is
dig @10.0.0.53 api.example.internal A +time=2 +tries=1
ip route get 10.20.0.50
~~~

**DNS và TCP (Windows PowerShell):**

~~~powershell
Get-Date -Format o
Resolve-DnsName api.example.internal -Server 10.0.0.53 -Type A
Test-NetConnection 10.20.0.50 -Port 443 -InformationLevel Detailed
~~~

**Kiểm tra HTTP/TLS và so sánh với IP đã biết (máy có curl):**

~~~bash
curl -v --max-time 10 https://api.example.internal/health
curl -v --max-time 10 --resolve api.example.internal:443:10.20.0.50 \
  https://api.example.internal/health
~~~

Tùy chọn --resolve dùng IP chỉ định cho hostname/cổng của yêu cầu trực tiếp, trong khi vẫn giữ hostname để gửi Host và SNI; nó giúp kiểm tra giả thuyết sai khác ở DNS. **Nó không chứng minh nguyên nhân gốc chỉ bằng một lần thành công**: cần chắc hai lệnh đi cùng đường qua hoặc không qua proxy, cùng ứng dụng đích và cùng phiên bản dịch vụ. Đặc biệt với HTTP proxy, nơi proxy có thể tự phân giải tên, phải xác nhận ai thực hiện DNS.

**Chứng chỉ TLS (máy có OpenSSL):**

~~~bash
openssl s_client -connect api.example.internal:443 \
  -servername api.example.internal -showcerts </dev/null
~~~

Kiểm tra mã verify, hostname, chuỗi CA và thời hạn; so sánh đồng hồ máy khách/máy chủ trước khi kết luận chứng chỉ sai. Không biến việc bỏ kiểm chứng chứng chỉ thành “cách sửa” cho production.

Khi phải kiểm tra gói tin, ví dụ trên Linux với quyền phù hợp:

~~~bash
sudo tcpdump -i any -nn \
  'host 10.20.0.50 and tcp port 443'
~~~

Gói SYN lặp lại không thấy SYN-ACK tại **máy nguồn** chỉ xác nhận client không thấy phản hồi. Để chỉ ra gói bị chặn ở đâu, cần thêm packet capture tại đích hoặc các điểm trung gian, ACL counters và flow log. Tránh thu thập payload, token hay dữ liệu cá nhân không cần thiết.

## 4. Từ quan sát đến giả thuyết nhân quả

### Bước 1 — Lập dòng thời gian và phạm vi ảnh hưởng

Đồng bộ múi giờ; đối chiếu log client, resolver, proxy, firewall, ứng dụng và bản phát hành. Xác định hành vi tốt gần nhất, hành vi lỗi đầu tiên và những thay đổi liên quan (route, DNS, certificate, triển khai, chính sách). **Gần nhau về thời gian không đồng nghĩa quan hệ nguyên nhân**; lịch sử thay đổi chỉ giúp ưu tiên giả thuyết.

### Bước 2 — Tách điều đã đo khỏi điều đang suy đoán

Ghi thành hai cột:

| Quan sát có bằng chứng | Giả thuyết cần kiểm tra |
| --- | --- |
| Resolver R1 trả 10.20.0.15; resolver R2 trả 10.20.0.50 tại cùng thời điểm | Bản ghi/cached answer ở một nơi đã cũ |
| Kết nối trực tiếp tới 10.20.0.50:443 hoàn tất và nhận HTTP 200 | Backend mới đang phục vụ đúng yêu cầu |
| Log proxy báo connect() failed khi tới 10.20.0.15:443 | Proxy còn dùng IP cũ hoặc lưu lượng đi sai đường |

Việc “hai resolver trả hai IP” chưa đủ để kết luận cái nào sai: có thể DNS dùng load balancing, split-horizon hoặc trả lời theo vị trí. Cần đối chiếu thiết kế mong muốn, authoritative answer, thời gian TTL và địa chỉ backend thực tế.

### Bước 3 — Đặt các giả thuyết cạnh tranh và dự đoán kết quả

Một giả thuyết tốt phải tạo ra **dự đoán có thể bị bác bỏ**.

| Giả thuyết | Phép thử phân biệt | Dự đoán nếu đúng |
| --- | --- | --- |
| DNS trỏ tới IP đã ngừng phục vụ | So sánh câu trả lời DNS và kiểm tra TLS/HTTP tới IP mới bằng --resolve | Tên miền thường hỏng; kết nối tới IP mới thành công trong cùng bối cảnh |
| Chặn TCP do policy mạng | Kiểm tra SYN tại hai đầu, flow log hoặc ACL counter | SYN từ nguồn không tới đích hoặc bị drop tại policy được chỉ ra |
| Chứng chỉ TLS hết hạn | Xem chuỗi chứng chỉ, thời hạn và giờ hệ thống | TCP kết nối được nhưng xác minh TLS thất bại có thông báo phù hợp |
| Backend ứng dụng không khỏe | So sánh health check, log và kết nối tới từng backend | Một số backend lỗi trong khi backend khác phục vụ cùng yêu cầu |

Thử thay **một yếu tố tại một thời điểm**: cùng máy nguồn và đường đi, đổi tên miền thành IP; hoặc cùng đích, đổi mạng nguồn. Nếu đổi đồng thời DNS, VPN, proxy và firewall, kết quả thành công sẽ khó quy nguyên nhân cho một biến.

### Bước 4 — Xác nhận nguyên nhân trực tiếp

Hỏi: “Cơ chế hỏng cụ thể là gì và bản ghi nào nhìn thấy nó?” Ưu tiên bằng chứng từ nhiều điểm quan sát:

- **DNS:** phản hồi, mã RCODE, TTL, máy chủ trả lời, bản ghi authoritative.
- **IP/routing:** bảng route, địa chỉ nguồn được chọn, next hop, NAT/session table, kiểm tra hai chiều.
- **TCP:** SYN/SYN-ACK/ACK, RST, retransmission, socket listening, firewall log.
- **TLS:** SNI, hostname, chứng chỉ được phục vụ, lỗi verify, giao thức được đàm phán.
- **HTTP:** request ID, status từ gateway so với upstream, access/error log, thời gian chờ và health check.

Không suy diễn quá mức. Chẳng hạn, HTTP 504 ở gateway cho biết gateway chờ upstream quá lâu theo cấu hình của nó; chỉ từ mã 504 chưa thể kết luận mạng rớt gói hay ứng dụng bị deadlock.

### Bước 5 — Truy ngược tới nguyên nhân gốc

Dùng “Vì sao?” như công cụ nối **mắt xích có bằng chứng**, không như trò hỏi cố định năm lần:

1. Vì sao người dùng nhận 502? Proxy không kết nối được upstream.
2. Vì sao không kết nối được? Proxy gọi cổng 8000 nhưng tiến trình chỉ nghe 8080.
3. Vì sao cấu hình cổng bị lệch? Bản triển khai đổi cổng ứng dụng nhưng không cập nhật upstream.
4. Vì sao quy trình cho phép lệch? Hai giá trị được nhập độc lập và không có bước kiểm tra kết nối đầu-cuối trong pipeline.

Điểm thứ 4 là ứng viên **nguyên nhân gốc mang tính hệ thống**; cần kiểm tra tệp cấu hình, lịch sử pipeline và thực tế vận hành trước khi xác nhận. Với một sự cố khác, lỗi firmware, phần cứng hoặc phụ thuộc bên ngoài có thể là nguyên nhân gốc phù hợp hơn.

### Bước 6 — Tách xử lý tức thời khỏi biện pháp ngừa tái diễn

**Khôi phục (mitigation)** nhằm giảm thời gian gián đoạn: rollback bản phát hành, chuyển traffic sang backend khỏe hoặc cập nhật cấu hình đúng sau khi kiểm tra. **Khắc phục nguyên nhân (corrective action)** giải quyết điều đã gây lỗi, chẳng hạn đồng bộ nguồn cấu hình cổng và thêm bài kiểm tra từ proxy tới backend trước khi chuyển traffic. **Phòng ngừa/dò phát hiện (preventive/detective controls)** gồm cảnh báo khi tỷ lệ 502 tăng, so sánh cấu hình triển khai và theo dõi certificate expiry.

Một bản sửa cần hai lần xác minh: **triệu chứng đã biến mất** trên phạm vi từng bị ảnh hưởng và **chuỗi nhân quả đã được cắt** trong điều kiện tương tự. Chỉ ping thành công không đủ chứng minh luồng HTTPS hoạt động.

## 5. Tình huống thực hành A — Truy cập lỗi sau khi chuyển máy chủ

**Bối cảnh giả định:** Hệ thống nội bộ chuyển API từ 10.20.0.15 sang 10.20.0.50. Từ 09:15, máy tại chi nhánh A không mở được https://api.example.internal/health; tại trung tâm dữ liệu vẫn truy cập được.

**Dữ liệu điều tra minh họa:**

~~~text
09:16  Chi nhánh A: dig @10.0.0.53 api.example.internal A
       api.example.internal.  240  IN A  10.20.0.15
09:17  Kiểm tra trực tiếp 10.20.0.15:443: Connection refused
09:18  curl --resolve api.example.internal:443:10.20.0.50 ...
       HTTP/1.1 200 OK
09:20  Quản trị zone xác nhận authoritative A record vẫn là 10.20.0.15
09:23  Nhật ký triển khai: hoàn tất chuyển backend, không có bước cập nhật DNS
~~~

**Phân loại kết luận:**

| Cấp độ | Phát biểu dựa trên dữ liệu |
| --- | --- |
| Triệu chứng | Máy tại chi nhánh A thất bại khi truy cập API theo hostname từ 09:15 |
| Nguyên nhân trực tiếp | Resolver cấp IP 10.20.0.15, nơi cổng 443 đã từ chối kết nối; yêu cầu không đến backend mới |
| Nguyên nhân gốc | Bản triển khai chuyển backend nhưng thiếu bước cập nhật bản ghi authoritative; DNS vẫn trỏ tới IP không còn phục vụ |
| Xử lý trước mắt | Cập nhật bản ghi đúng theo quy trình và xác nhận TTL/cache, hoặc rollback/điều hướng tạm thời được phê duyệt |
| Chống tái diễn | Biến cập nhật DNS thành bước có kiểm tra trong quy trình chuyển dịch vụ; kiểm tra endpoint theo hostname từ nhiều vị trí |

**Phản chứng quan trọng:** nếu authoritative record **đã là 10.20.0.50** mà chỉ resolver tại chi nhánh A còn 10.20.0.15 trong thời hạn TTL, kết luận “quy trình không cập nhật DNS” sẽ sai. Khi đó cần điều tra cache/TTL, resolver forwarding, split-horizon và đường đồng bộ zone. Cũng không được coi việc --resolve thành công là bằng chứng loại trừ mọi sự cố ngẫu nhiên phía backend.

## 6. Tình huống thực hành B — HTTP 502 sau khi đổi cổng ứng dụng

**Bối cảnh giả định:** 09:10 triển khai bản mới. Tất cả khách hàng đi qua reverse proxy N1 bắt đầu nhận 502; các dịch vụ khác cùng mạng vẫn bình thường.

**Dữ liệu điều tra minh họa:**

~~~text
09:12  Client -> N1: TLS OK; GET /orders -> HTTP 502
09:13  N1 error log: connect() failed (111: Connection refused)
       while connecting to upstream 10.20.0.50:8000
09:14  Backend: socket LISTEN tại 10.20.0.50:8080; không LISTEN cổng 8000
09:15  Từ N1: kết nối TCP tới 8080 thành công, tới 8000 bị từ chối
09:17  Cấu hình N1 vẫn trỏ 8000; bản phát hành đổi APP_PORT sang 8080
~~~

Ở đây **502 là triệu chứng HTTP**, **proxy không nối được tới backend:8000 là nguyên nhân trực tiếp**. “Mạng có lỗi” là nhãn quá rộng; DNS, kết nối client–proxy và TLS phía client đều đã hoàn tất. **Sự lệch cổng giữa ứng dụng và proxy** là điều kiện gây hỏng, còn việc quy trình triển khai cho phép hai đầu thay đổi không đồng bộ là **nguyên nhân gốc có thể sửa lâu dài**, nếu xác minh cấu hình và pipeline khớp dữ liệu đã nêu.

Phục hồi có thể bằng rollback hoặc cập nhật upstream về đúng cổng với kiểm tra trước/sau. Chốt sự cố cần bổ sung kiểm tra cấu hình upstream và smoke test đi từ client qua proxy tới endpoint thật. Nếu backend báo “LISTEN 8080” nhưng request vẫn không thành công, phải tiếp tục kiểm tra giao thức, health và quyền truy cập; một socket mở chưa chứng minh HTTP hoạt động.

## 7. Tình huống thực hành C — Lỗi TLS khi TCP vẫn thông

**Bối cảnh giả định:** Từ 00:01, khách hàng thấy “certificate expired”. DNS trả IP đúng, kết nối TCP tới 443 thành công; log ứng dụng không ghi nhận yêu cầu mới vì bắt tay TLS dừng trước HTTP.

Giả sử kiểm tra chứng chỉ thực tế cho thấy thời điểm Not After đã qua, đồng hồ máy khách đúng, và pipeline gia hạn tự động ghi lỗi quyền khi cập nhật secret chứng chỉ. Khi đó:

- **Triệu chứng:** trình duyệt hoặc client từ chối kết nối HTTPS.
- **Nguyên nhân trực tiếp:** chứng chỉ máy chủ phục vụ đã hết hạn nên kiểm chứng TLS không thành công.
- **Nguyên nhân gốc:** tác vụ gia hạn không cập nhật được chứng chỉ vì quyền ghi secret bị thu hồi trong thay đổi trước đó; thiếu cảnh báo hết hạn là điều kiện góp phần làm lỗi kéo dài.

Khắc phục bằng gia hạn/triển khai đúng chứng chỉ và chuỗi trung gian, kiểm tra hostname cùng thời gian hệ thống, rồi xác minh bằng client chuẩn. Để ngăn tái diễn, kiểm thử quyền của tác vụ xoay chứng chỉ và đặt cảnh báo trước hạn. Nếu kiểm tra cho thấy chứng chỉ **chưa hết hạn**, cần khảo sát đồng hồ client, chuỗi CA, tên máy/SNI hoặc thiết bị proxy thay vì gán lỗi theo thông báo chung.

## 8. Những sai lầm thường gặp khi viết báo cáo sự cố

| Cách viết dễ gây ngộ nhận | Cách viết có giá trị chẩn đoán hơn |
| --- | --- |
| “Nguyên nhân: Internet chậm” | “Yêu cầu TCP tới đích X mất 8 giây mới timeout; chưa rõ gói rớt ở chặng nào” |
| “Ping không được nên server chết” | “ICMP Echo không có phản hồi; cần đo TCP/TLS/HTTP vì ICMP có thể bị lọc” |
| “Lỗi DNS do sau flush cache thì hết” | “Sau khi flush cache, tên phân giải sang IP mới; cần kiểm tra nguồn bản ghi cũ và chính sách TTL/cache” |
| “Restart N1 đã sửa gốc” | “Restart N1 khôi phục phục vụ; chưa chứng minh vì sao N1 rơi vào trạng thái lỗi” |
| “502 chắc do ứng dụng” | “Proxy trả 502; cần đối chiếu upstream address, connect error, timeout và log ứng dụng” |
| “Firewall là thủ phạm vì không thấy SYN-ACK” | “Không thấy SYN-ACK tại client; cần capture tại đích và đối chiếu rule/log trước khi quy cho firewall” |

Đặc biệt cần lưu ý:

- **Tương quan không đủ để kết luận nhân quả:** CPU cao, packet loss và tăng lỗi có thể cùng xảy ra vì một nguyên nhân thứ ba.
- **Không lấy công cụ làm chẩn đoán:** traceroute, ping, nslookup, tcpdump chỉ cung cấp các góc nhìn khác nhau; một kết quả đơn lẻ hiếm khi đủ xác nhận nguyên nhân gốc.
- **Không thay đổi cấu hình theo phỏng đoán:** mỗi thay đổi làm biến đổi hiện trạng và có thể xóa chứng cứ. Trước khi sửa, lưu cấu hình, log và phép đo cần thiết, đánh giá phương án rollback.
- **Không xem mất lỗi là đã điều tra xong:** lỗi gián đoạn cần đo đủ cửa sổ thời gian và tải thực tế, kiểm tra tất cả nhóm người dùng từng bị ảnh hưởng.
- **Không chỉ đổ lỗi cá nhân:** phân tích điều kiện kỹ thuật, quyền hạn, thiết kế và kiểm tra làm cho lỗi xảy ra hoặc lọt qua.

## 9. Mẫu ghi nhận sự cố để sử dụng trong thực tế

Sao chép và điền mẫu sau vào ticket hoặc báo cáo. Nếu chưa đủ bằng chứng, ghi **chưa xác định** cùng phép thử tiếp theo; không điền nguyên nhân gốc chỉ để hoàn thành biểu mẫu.

~~~text
Mã sự cố / thời gian và múi giờ:
Nguồn -> đích, tên miền/IP, giao thức/cổng:
Triệu chứng đo được (tỷ lệ, thông báo lỗi, phạm vi, bắt đầu/kết thúc):
Kết quả kỳ vọng và phép thử tái hiện:
Ranh giới thất bại đầu tiên (DNS / IP-route / TCP / TLS / HTTP / khác):
Bằng chứng (lệnh, timestamp, request ID, log/capture, vị trí đo):
Giả thuyết cạnh tranh và cách bác bỏ:
Nguyên nhân trực tiếp (mức tin cậy, bằng chứng):
Chuỗi nhân quả dẫn đến nguyên nhân gốc:
Nguyên nhân gốc đã xác minh / còn mở:
Khôi phục tức thời (thay đổi nào, ai thực hiện, cách rollback):
Xác minh sau khắc phục (từ nguồn bị ảnh hưởng, trong bao lâu):
Hành động chống tái diễn (người phụ trách, tiêu chí hoàn tất):
~~~

Nên gắn mỗi kết luận với **nguồn bằng chứng, thời điểm và mức tin cậy**. Ví dụ, “Khả năng cao: DNS cũ vì --resolve tới IP mới thành công” khác với “Đã xác nhận: zone authoritative giữ IP cũ do bước update bị bỏ khỏi pipeline”. Phân biệt này giúp người tiếp nhận biết phần nào là kết quả đã kiểm chứng, phần nào còn phải điều tra.

## 10. Tự luyện phân loại và thiết kế phép thử

**Bài 1.** Người dùng thấy timeout khi truy cập https://portal.example.internal. DNS trả đúng IP. Capture tại client thấy ba SYN retransmission, không có SYN-ACK. Một đồng nghiệp kết luận “firewall chặn, nguyên nhân gốc là rule sai”.

Hãy chỉ ra bằng chứng đã có và hai phép thử cần làm trước khi xác nhận kết luận.

**Gợi ý đáp án:** triệu chứng là request timeout; đã quan sát TCP handshake không hoàn tất từ phía client. Chưa biết gói SYN có tới đích không. Có thể capture ở server và xem trạng thái listener, sau đó đối chiếu ACL/flow log/NAT tại điểm đi qua (hoặc thử từ nguồn đối chứng có đường đi được xác nhận). Nếu SYN đến server nhưng server không trả, giả thuyết firewall trên đường đi cần xem lại; nếu thiết bị mạng có log drop đúng phiên và thời gian, giả thuyết chặn trở nên mạnh hơn.

**Bài 2.** Trình duyệt báo không an toàn sau đợt gia hạn chứng chỉ. TCP 443 thông, nhưng chứng chỉ server trình bày có tên máy khác với URL. Đội vận hành nhận thấy thiết bị cân bằng tải vừa đổi cấu hình SNI.

Xác định ba cấp độ và phép thử phân biệt.

**Gợi ý đáp án:** triệu chứng là client từ chối HTTPS; nguyên nhân trực tiếp là xác minh hostname của chứng chỉ TLS thất bại; ứng viên nguyên nhân gốc là cấu hình lựa chọn chứng chỉ theo SNI trên load balancer không đúng sau thay đổi. Dùng openssl s_client với -servername đúng hostname, kiểm tra certificate subject/SAN và cấu hình listener; so sánh trước/sau thay đổi. Không kết luận root cause nếu chưa xác nhận đúng listener và cấu hình thực tế.

**Bài 3.** Một API trả 504 trong giờ cao điểm, nhưng DNS, TCP và TLS đều thành công; reverse proxy log thời gian chờ upstream 30 giây. Backend báo truy vấn cơ sở dữ liệu mất 45 giây.

**Gợi ý đáp án:** 504 là triệu chứng; proxy hết hạn chờ trong khi upstream chưa trả lời là cơ chế trực tiếp. Truy vấn mất 45 giây là một mắt xích phía ứng dụng, nhưng nguyên nhân gốc còn mở: có thể truy vấn không có chỉ mục, lock, thiếu tài nguyên hoặc tải bất thường. Cần so sánh execution plan, wait metrics và thay đổi gần đây. Tăng timeout từ 30 lên 60 giây có thể giảm 504 nhưng chưa giải quyết nguyên nhân của độ trễ.

## Ghi nhớ khi xử lý sự cố thật

**Triệu chứng** cho biết *điều gì đang xảy ra*; **nguyên nhân trực tiếp** giải thích *cơ chế nào khiến thao tác thất bại tại điểm quan sát*; **nguyên nhân gốc** trả lời *vì sao cơ chế ấy hình thành và cần thay đổi điều gì để ngăn tái diễn*. Một kết luận đáng tin cậy phải có chuỗi bằng chứng nối ba cấp độ, có phép thử bác bỏ được giả thuyết cạnh tranh và được xác minh sau khi khắc phục. Tư duy này hiệu quả hơn việc thử sửa DNS, route, firewall hoặc restart dịch vụ theo cảm tính.
