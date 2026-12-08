# Kiểm tra thứ tự rule, bộ đếm khớp và chính sách mặc định

## Mục tiêu học tập

Trong chương **Firewall và chính sách** của mô-đun **NETWORK_TROUBLESHOOTING**, các sự cố “đã thêm allow rule nhưng vẫn không kết nối được”, “counter của rule là 0”, “đã tắt deny mà request vẫn timeout”, “IPv4 hoạt động nhưng IPv6 thất bại” thường xuất phát từ việc đọc **sai thứ tự xử lý rule**, **sai vị trí quan sát bộ đếm**, hoặc **sai chính sách mặc định**. Việc tìm thấy một rule có tên hợp lý chưa chứng minh gói thật đã đi qua rule đó.

Bài này xây dựng quy trình kiểm tra firewall theo **flow cụ thể, hướng cụ thể và điểm quan sát cụ thể**, nối với chẩn đoán DNS → IP/routing → TCP/UDP → TLS → HTTP. Người học sẽ dùng cấu hình hiệu lực, bộ đếm packet/byte, conntrack, log và packet capture để kiểm chứng trước khi đề nghị thay đổi cấu hình.

Sau bài học, bạn có thể:

1. Mô tả **rule match**, **verdict**, **chain**, **hook**, **priority**, **stateful inspection** và **default policy**.
2. Dựng đường xử lý của gói vào **INPUT**, đi xuyên **FORWARD** hoặc phát từ host **OUTPUT**; xác định tác động của **DNAT/SNAT**.
3. Phân biệt mô hình **first terminal verdict** trong một chain với các trường hợp **nhiều base chains** của nftables, chính sách firewall đám mây và Kubernetes NetworkPolicy.
4. Đọc **packet/byte counters** theo hai thời điểm; giải thích vì sao counter bằng 0, tăng hoặc không tăng vẫn cần kiểm chứng.
5. Phân biệt **DROP**, **REJECT**, **ACCEPT**, **LOG**, **JUMP/RETURN** và **policy khi duyệt hết rule**.
6. Phát hiện **rule bị che khuất (shadowing)**, match sai địa chỉ sau DNAT, sai interface/zone/direction, sai IPv4/IPv6, rule ở namespace hoặc thiết bị không xử lý traffic thật.
7. Sử dụng lệnh **chỉ đọc** trên Linux và công cụ đo gói có giới hạn; diễn giải kết quả Windows/cloud/Kubernetes đúng phạm vi.
8. Viết báo cáo có dẫn chứng theo **đúng 5-tuple, trạng thái kết nối, thời điểm, chain và rule**, không tắt firewall hoặc đổi policy theo phỏng đoán.

> **Nguyên tắc:** một rule xuất hiện trong cấu hình **không đồng nghĩa** rule đó đã được chạy; bộ đếm rule bằng 0 **không đồng nghĩa** không có gói; một ACCEPT **không nhất thiết là quyết định cuối trên mọi lớp firewall**. Trước tiên hãy xác định đường đi và nơi gói thực sự đến.

## 1. Đọc đúng flow: firewall đang xử lý gói nào?

Với TCP/UDP trên IPv4, một flow có thể được mô tả bằng **5-tuple**:

~~~text
(protocol, source IP, source port, destination IP, destination port)

Ví dụ TCP request:
(tcp, 10.10.1.25, 51514, 10.20.0.8, 8443)

Hướng đi:
10.10.1.25:51514  --TCP SYN--> 10.20.0.8:8443

Hướng trả:
10.20.0.8:8443 --TCP SYN-ACK--> 10.10.1.25:51514
~~~

Khi kiểm tra một allow/deny rule, cần ghi:

- Giao thức **TCP, UDP, ICMP, ICMPv6** hay giao thức khác.
- **Source/destination IP:port thực tại thời điểm firewall match**.
- **Ingress/egress interface**, zone, VRF, network namespace, VLAN, tunnel hoặc cloud subnet.
- Hướng **client → server** hay **server → client**; với stateful policy, hướng trả có thể được xử lý dựa trên conntrack.
- Mốc thời gian **UTC** và một gói/attempt cụ thể như TCP SYN hoặc DNS query.
- Rule thuộc **thiết bị nào**, table/chain nào và **family IPv4/IPv6** nào.

Không thể suy rằng “firewall đã cho phép HTTPS” chỉ vì thấy TCP port 443 trong một rule. Gói có thể đang tới **port 8443 sau DNAT**, dùng IPv6, đi qua interface khác hoặc đã bị DROP tại một thiết bị trước đó.

### 1.1. Một yêu cầu có thể đi qua nhiều điểm thực thi chính sách

~~~text
Client
  |
  | Host outbound firewall / VPN policy
  v
Edge firewall / cloud subnet ACL
  |
  | DNAT/SNAT tại gateway, nếu có
  v
Host firewall tại service
  |
  | Container / Kubernetes CNI / eBPF policy
  v
Application listener
  |
  | TLS, HTTP, gRPC, authentication / WAF policy
  v
Response
~~~

Một rule ACCEPT tại firewall biên **không chứng minh** host firewall, security group, CNI policy, WAF hoặc ứng dụng cũng ACCEPT. Các thành phần có **ngữ nghĩa và điểm thực thi khác nhau**: WAF có thể trả HTTP 403; L3/L4 firewall có thể DROP SYN; một reverse proxy có thể trả HTTP 502 sau khi kết nối upstream thất bại.

**Ví dụ dùng địa chỉ tài liệu:** `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` chỉ là dải minh họa; không phải mục tiêu sản xuất có thật.

## 2. Chain, rule, match, verdict và policy

Một firewall theo mô hình chuỗi rule có thể thực hiện:

~~~text
Packet vào một hook/chain
   |
   v
Rule 1: Match?
   | no -> Rule 2
   | yes -> target/verdict hoặc thao tác bổ sung
   |
Rule 2: Match?
   | no -> Rule 3
   | yes -> target/verdict hoặc thao tác bổ sung
   |
...
   |
   v
Hết chain -> policy / RETURN / xử lý ở chain tiếp theo
~~~

Các khái niệm:

| Thuật ngữ | Ý nghĩa | Cần kiểm tra |
| --- | --- | --- |
| **Match** | Điều kiện về địa chỉ, port, protocol, interface, state, mark... | Dữ liệu của **gói thật** có thỏa toàn bộ điều kiện không? |
| **Rule** | Điều kiện và action/verdict tại một vị trí | Vị trí, priority, handle, source configuration |
| **Chain** | Tập rule được duyệt trong một ngữ cảnh | Built-in/base chain hay user-defined chain? |
| **Hook** | Điểm trong network stack nơi xử lý | INPUT, FORWARD, OUTPUT, PREROUTING, POSTROUTING... |
| **Priority** | Thứ tự giữa những hook/base chains khi áp dụng | Rule cùng chain hay nhiều base chains? |
| **ACCEPT** | Cho qua ở phạm vi verdict đang xét | Còn chain/hook/thiết bị khác có thể DROP không? |
| **DROP** | Loại gói, thường không gửi phản hồi trực tiếp | Source của DROP và counter/log? |
| **REJECT** | Từ chối, có thể trả ICMP error/TCP reset theo policy | Có thể trông khác silent timeout |
| **LOG** | Ghi log khi match | LOG thường **không phải** verdict cho qua/loại bỏ |
| **JUMP/RETURN** | Đi tới chain khác rồi quay về theo ngữ nghĩa engine | Có terminal verdict tại chain được gọi không? |
| **Default policy** | Quyết định khi không có rule nào kết thúc xử lý trong phạm vi chain | Chính sách thực sự trên đúng base/built-in chain |

Không phải mọi firewall đều dùng mô hình **duyệt tuần tự và dừng ở rule đầu tiên**. Khi diễn giải, cần biết **engine và kiểu policy**: iptables, nftables, appliance theo zone, cloud security group, network ACL, Kubernetes NetworkPolicy, Windows Defender Firewall, service mesh hay WAF.

## 3. Thứ tự rule trong iptables: terminal verdict và rule bị che khuất

Trong một **iptables chain** theo cách duyệt thông thường, các rule được xét **theo thứ tự**. Khi match một **verdict kết thúc đường duyệt như ACCEPT/DROP/REJECT**, việc xét các rule ở sau **trong chain đó** dừng theo ngữ nghĩa của verdict. Các target không kết thúc như LOG có thể ghi log rồi cho phép tiếp tục; JUMP/RETURN làm đổi luồng duyệt.

### 3.1. Ví dụ rule bị shadow

**Bảng minh họa chính sách INPUT**, không phải lệnh để áp dụng:

| Thứ tự | Match | Action | Nhận xét |
| ---: | --- | --- | --- |
| 1 | `ctstate=ESTABLISHED,RELATED` | ACCEPT | Cho các gói thuộc flow đã được theo dõi phù hợp |
| 2 | `src=10.10.1.0/24, tcp dport=22` | ACCEPT | Bao gồm cả `10.10.1.55` |
| 3 | `src=10.10.1.55, tcp dport=22` | DROP | Có thể **không bao giờ thấy SYN mới** phù hợp vì đã ACCEPT ở rule 2 |
| 4 | `tcp dport=22` | LOG | Ghi log nếu gói tới được vị trí này |
| Policy | Không match verdict nào trước | DROP | Chỉ áp dụng khi duyệt hết chain phù hợp |

Giả sử SYN mới từ `10.10.1.55:52000` tới `10.20.0.8:22` vào đúng INPUT chain:

1. Rule 1 không match vì flow mới chưa thuộc ESTABLISHED/RELATED.
2. Rule 2 match subnet `10.10.1.0/24` và port 22, ACCEPT.
3. Rule 3 DROP **không được xét đến**.
4. Rule 4 LOG và default DROP cũng **không được xét đến** cho gói này.

Khi tìm rule bị che khuất, hãy so **điều kiện match thực** chứ không chỉ so hai địa chỉ IP. Một rule sớm có thể giới hạn interface, ctstate, mark, IPv4 family hoặc protocol làm thay đổi kết luận.

### 3.2. Vì sao LOG không chặn gói?

Một rule LOG thường ghi thông tin rồi cho gói tiếp tục xét rule sau. Ví dụ:

~~~text
Rule 1: tcp dport=443 LOG prefix="fw-observe"
Rule 2: src=10.10.1.25 tcp dport=443 ACCEPT
Rule 3: tcp dport=443 DROP
Policy: DROP
~~~

Gói từ `10.10.1.25` đến 443 có thể **tăng counter rule 1** và **tăng counter rule 2**. Gói từ địa chỉ khác đến 443 có thể **tăng counter rule 1** và **rule 3**. Vì thế, **tổng packet counters của nhiều rule có thể lớn hơn số packet vật lý**, không thể lấy tổng mọi rule counters làm tổng traffic duy nhất.

### 3.3. JUMP và RETURN ảnh hưởng thứ tự thực

~~~text
INPUT rule 1 -> JUMP to WEB_RULES
    WEB_RULES rule 1 -> match trusted client -> ACCEPT
    WEB_RULES rule 2 -> LOG
    WEB_RULES end -> RETURN
INPUT rule 2 -> deny source 10.10.1.55 -> DROP
INPUT policy -> DROP
~~~

Nếu WEB_RULES đã ACCEPT thì rule sau trong INPUT không được duyệt cho gói đó. Nếu WEB_RULES RETURN, gói quay về vị trí sau lệnh JUMP ở INPUT và có thể bị DROP. **User-defined chain** trong iptables không có base policy theo cùng cách built-in chain; cần hiểu điều kiện RETURN về chain gọi.

**Không dùng việc nhìn thấy một rule cuối để suy verdict.** Trace cần đi qua **toàn bộ nhánh control flow**, bao gồm chain phụ, RETURN và built-in policy.

## 4. Nftables: thứ tự trong chain, priority giữa base chains và giới hạn của ACCEPT

Trong **nftables**, rule cũng được duyệt theo chain với các expression/verdict, nhưng có thể có **nhiều base chains gắn vào cùng một netfilter hook với priority khác nhau**. Một **ACCEPT ở một base chain** không nhất thiết ngăn một base chain khác ở hook đó hoặc hook tiếp theo **DROP** gói. Ngược lại, DROP là verdict chặn gói ngay trong đường xử lý đã đánh giá.

Ví dụ **mô tả logic**, không dùng để áp lên host:

~~~text
Base chain A: hook forward, priority -10, policy accept
  Rule A1: ip saddr 10.10.1.25 counter accept

Base chain B: hook forward, priority 0, policy drop
  Rule B1: ip daddr 10.20.0.8 tcp dport 8443 counter drop

Flow:
10.10.1.25 -> 10.20.0.8:8443

A1 có thể ACCEPT ở A và tăng counter A1.
Khi gói tới B, B1 vẫn có thể DROP.
~~~

**Điểm mấu chốt:** “counter allow rule tăng” **không bảo đảm end-to-end allow** trong nftables khi còn chain/hook có quyền DROP. Luôn đọc **table, family, chain, hook, priority, policy và các chains liên quan**.

### 4.1. Priority và chain cùng priority

Priority thấp hơn về số (ví dụ `-10`) thường được đánh giá trước priority cao hơn (ví dụ `0`) trong cùng hook theo quy tắc nftables. Nếu có **nhiều base chains cùng hook và cùng priority**, đừng dựa vào một thứ tự giữa chúng như một bảo đảm thiết kế ổn định; cần xem tài liệu/thiết kế và không viết rule phụ thuộc vào ordering mơ hồ.

### 4.2. Policy base chain và rule counter

Cấu hình giả định của một chain:

~~~nft
# CHỈ MINH HỌA CÚ PHÁP; KHÔNG CHẠY ĐỂ SỬA FIREWALL.
table inet firewall_demo {
  chain input {
    type filter hook input priority filter; policy drop;
    ct state established,related counter accept
    iifname "lo" counter accept
    ip saddr 10.10.1.0/24 tcp dport 22 counter accept
    counter log prefix "fw-demo-unmatched "
    # Hết chain: policy drop
  }
}
~~~

Trong ví dụ:

- Policy là **DROP** khi duyệt hết chain mà chưa có verdict kết thúc xử lý.
- Rule `counter log` cuối ghi nhận packet không match các allow rule trước; nó **không tự ACCEPT**.
- Một TCP SYN mới tới port không được phép có thể được đếm ở rule log cuối, rồi gặp policy DROP.
- Gói return thuộc ESTABLISHED/RELATED có thể ACCEPT sớm ở rule 1, nên không tăng counter log cuối.
- Chỉ số của policy không phải lúc nào cũng hiển thị như một **rule counter**; nếu cần đo unmatched traffic, phải xem cơ chế counter/log thực của engine.

**Nftables chỉ tăng counter khi có statement counter tương ứng hoặc telemetry thích hợp.** Không mặc định mọi rule nft đều có packet/byte counter hiển thị. Không thêm counter hoặc bật trace trên production nếu đó là thay đổi cấu hình chưa được phê duyệt.

### 4.3. Table family cũng quan trọng

Một rule trong `table ip` chỉ áp dụng cho IPv4; `table ip6` áp dụng IPv6; `table inet` có thể xử lý cả IPv4 và IPv6 trong ngữ cảnh phù hợp. Với một rule `ip saddr` trong family `inet`, điều kiện đó là IPv4; lưu lượng IPv6 cần điều kiện phù hợp như `ip6 saddr`.

Nếu hostname có cả A và AAAA, client có thể dùng IPv6 ngay cả khi bạn đang đọc **chỉ bảng IPv4**. Ghi IP thực của connection và family trước khi nhìn counter.

## 5. Chính sách mặc định: khi rule không đưa ra verdict kết thúc

**Default policy** là hành vi của một base/built-in chain khi đường duyệt kết thúc mà chưa có verdict phù hợp theo quy tắc engine. Với iptables filter built-in chains thường là **INPUT**, **FORWARD**, **OUTPUT**; nftables đặt policy trên từng base chain.

### 5.1. Suy luận với policy DROP

~~~text
INPUT policy DROP
  1. ctstate ESTABLISHED,RELATED -> ACCEPT
  2. lo -> ACCEPT
  3. src 10.10.1.0/24, tcp dport 22 -> ACCEPT

Gói: TCP SYN từ 10.20.0.25:50100 tới host:443
Không match 1, 2, 3.
=> Kết thúc INPUT chain -> policy DROP.
~~~

Không cần có rule cụ thể viết `tcp dport 443 DROP` để gói bị chặn: **policy mặc định có thể là nguyên nhân**. Nhưng khi chẩn đoán phải xác nhận gói **đã tới đúng chain**, không bị DROP trước đó hay được ACCEPT trong một chain/phạm vi khác.

### 5.2. INPUT, FORWARD, OUTPUT không hoán đổi

| Gói | Đường đi trên host firewall Linux thông thường | Chain filter cần đọc |
| --- | --- | --- |
| Từ client tới dịch vụ chạy **ngay trên gateway** | Ingress → local delivery | **INPUT** |
| Từ client đi **qua gateway** đến backend | Ingress → route → egress | **FORWARD** |
| Do chính gateway phát ra tới upstream | Local process → egress | **OUTPUT** |
| Reply tới socket của chính gateway | Ingress → local delivery | **INPUT**, thường stateful |
| Reply đi xuyên gateway giữa hai máy | Forwarding giữa interfaces | **FORWARD**, thường stateful |

Một rule ACCEPT trong INPUT **không cứu** gói được chuyển tiếp qua FORWARD. Một rule FORWARD ACCEPT **không mở port listener của chính gateway**. Nếu dịch vụ chạy container/namespace, path có thể phức tạp hơn tùy bridge, CNI, DNAT và offload; phải xem data path thực.

### 5.3. Policy ACCEPT cũng không bảo đảm ứng dụng chạy

Gói được ACCEPT ở một host chain nhưng server vẫn có thể:

- Không có process đang **LISTEN** trên đúng IP:port; TCP có thể trả RST.
- Bị DROP ở **cloud security group/ACL**, firewall trung gian hoặc CNI.
- Bị **routing/asymmetric return path** sai.
- Bị TLS certificate/ALPN/mTLS từ chối sau TCP connect.
- Nhận HTTP 401/403/429/503 do ứng dụng, API gateway hoặc WAF.

**Kết luận đúng mức:** “Chain X cho gói đi qua theo counter/capture” khác “Service đã xử lý request thành công”.

## 6. Stateful firewall: ESTABLISHED/RELATED có thể làm rule mới không được xét

Firewall stateful thường dùng **conntrack** để ghép gói với flow đang tồn tại. Nhiều cấu hình chấp nhận `ct state established,related` gần đầu chain nhằm cho phép chiều trả và traffic của các phiên đã xác lập.

### 6.1. Một phiên cũ không giống một phiên mới

~~~text
INPUT:
  1. ctstate ESTABLISHED,RELATED -> ACCEPT
  2. src 10.10.1.25 tcp dport 8443 -> DROP
  3. tcp dport 8443 -> ACCEPT
Policy: DROP
~~~

Nếu một TCP connection từ `10.10.1.25` **đã ESTABLISHED và được conntrack nhận diện**, các gói sau có thể được ACCEPT ở rule 1 **trước khi** rule 2 được xét. Khi client mở **một TCP connection mới**, SYN có thể match rule 2 và bị DROP.

Vì vậy, sau khi thay rule, nếu “phiên cũ vẫn chạy nhưng kết nối mới lỗi”, đây có thể là hành vi có căn cứ từ stateful rules, không chứng minh rule 2 không hoạt động.

### 6.2. INVALID, RELATED và UNTRACKED

| State/khái niệm | Ý nghĩa khái quát | Điều cần thận trọng |
| --- | --- | --- |
| NEW | Flow mới hoặc conntrack nhận thấy traffic bắt đầu phiên theo protocol | Không đảm bảo TCP handshake đã hoàn tất |
| ESTABLISHED | Conntrack đã thấy trạng thái giao tiếp theo logic của nó | Không chứng minh TLS/HTTP thành công |
| RELATED | Gói được liên kết với phiên khác, như một số ICMP error trong ngữ cảnh phù hợp | Cần biết helper/connection context |
| INVALID | Không ghép được hoặc không hợp lệ theo conntrack | Không phải mọi INVALID đều chứng minh tấn công |
| UNTRACKED | Traffic cố ý không theo dõi hoặc nằm ngoài cơ chế tracking áp dụng | Không áp dụng giả định ESTABLISHED/RELATED |

Nếu rule dùng `ctstate` hoặc `ct state`, phải ghi liệu flow thật đang ở trạng thái nào **trên thiết bị đó**. NAT mapping, timeout, asymmetric routing, offload và conntrack zones có thể khiến state không giống suy nghĩ của người điều tra.

### 6.3. Đừng xóa state để ép rule mới ngay

Việc flush conntrack hoặc firewall state table có thể làm gián đoạn số lượng lớn kết nối đang hoạt động. Không dùng `conntrack -F`, xóa sessions hay restart firewall như một “phép đo” ban đầu. Để kiểm tra rule mới, ưu tiên **một kết nối kiểm thử mới được phép**, có kiểm soát và gắn timestamp; nếu bắt buộc thay state phải có owner/đánh giá tác động/rollback.

## 7. DNAT/SNAT làm điều kiện match đổi theo hook

Một lỗi thường gặp là viết rule với địa chỉ/cổng **trước NAT**, trong khi chain đang kiểm tra giá trị **sau NAT**.

### 7.1. Ví dụ DNAT VIP:443 → backend:8443

Giả sử:

~~~text
Client:    198.51.100.77:53000
Public VIP 203.0.113.10:443
DNAT ->   10.20.0.8:8443
Gateway:  Linux router G
~~~

Trong đường forwarded traffic Linux/netfilter phổ biến:

~~~text
WAN ingress:
  src=198.51.100.77:53000 -> dst=203.0.113.10:443

PREROUTING DNAT:
  dst thay thành 10.20.0.8:8443

Routing decision:
  route tới backend 10.20.0.8

Filter FORWARD:
  src=198.51.100.77:53000 -> dst=10.20.0.8:8443

LAN egress:
  src=198.51.100.77:53000 -> dst=10.20.0.8:8443
~~~

Nếu filter FORWARD chỉ cho phép `dst=203.0.113.10:443` bằng điều kiện match **destination hiện tại**, rule có thể **không match** vì gói đã DNAT sang `10.20.0.8:8443`. Điều này không có nghĩa NAT không thành công.

### 7.2. Original destination có thể được tra cứu riêng

Một số engine hỗ trợ match **original destination trong conntrack** ở chain sau DNAT, nhưng cần dùng đúng cú pháp và hiểu độ phức tạp/chi phí của tính năng. Không mặc định một rule bình thường `ip daddr VIP` đang match original destination sau khi DNAT.

### 7.3. SNAT thường áp gần egress

Với forwarded IPv4 traffic theo netfilter phổ biến, SNAT/MASQUERADE thường ở **POSTROUTING** sau routing/filter FORWARD, nên một filter FORWARD ở bước trước SNAT có thể còn nhìn **source private**; capture WAN egress thấy source public. Tùy bridge, tunnel, XDP/TC, NAT offload hay proxy L7, các điểm quan sát có thể khác.

**Không tự suy điểm hook từ tên interface.** Hãy kết hợp route, NAT/conntrack mapping, chain path và capture trước/sau NAT khi có quyền.

### 7.4. Reply path cũng phải qua đúng stateful device

Một rule cho hướng đi có thể match và counter tăng, nhưng SYN-ACK từ backend **đi đường khác**, thiếu conntrack state trên return firewall. Client vẫn timeout. Kiểm tra **route chiều về, NAT reverse mapping, state sync HA, cloud ACL chiều ngược** trước khi kết luận allow rule vô hiệu.

## 8. Bộ đếm khớp: packet, byte và khoảng thời gian

Counter thường có ít nhất **số packet** và **số byte** đã match một rule hoặc một bộ đếm riêng. Con số này **không nhất thiết là số request ứng dụng**:

- Một TCP request có thể sử dụng nhiều packets; handshake, ACK, retransmission, keepalive cũng là packets.
- Một UDP datagram có thể bị IP fragmentation; cách đếm tùy hook, điểm quan sát và implementation.
- Một rule LOG rồi tiếp tục duyệt có thể đếm cùng packet với rule ACCEPT/DROP sau đó.
- Hai rule ở các chain/hook khác nhau có thể cùng đếm **một packet**.
- Counter thường tích lũy từ khi rule được tạo/reset/reload, **không phải chỉ từ lúc sự cố bắt đầu**.

### 8.1. Dùng delta, không dùng giá trị tuyệt đối

Lấy hai snapshot cùng một rule và cùng khoảng đo:

~~~text
T1 = 02:10:00 UTC
Rule A packets = 14,000
Rule A bytes   = 9,800,000

T2 = 02:10:30 UTC
Rule A packets = 14,120
Rule A bytes   = 9,914,000

Delta 30 giây:
packets = 120
bytes   = 114,000
rate ≈ 4 packets/s
~~~

**Điều chứng minh được:** counter của rule A tăng 120 packets trong cửa sổ 30 giây. **Không chứng minh:** toàn bộ 120 packets thuộc **một client** nếu rule match một subnet lớn; chúng đã được backend nhận; hay packet loss bằng 0.

Nếu quy tắc vừa bị reload, counter reset, overflow hoặc bảng/chain được tái tạo trong khoảng đo, phép trừ có thể vô nghĩa. Ghi hash/version/config change nếu có.

### 8.2. Counter bằng 0: các giả thuyết cạnh tranh

| Giả thuyết | Phép kiểm tra ít tác động |
| --- | --- |
| Gói **chưa tới thiết bị** | Capture ingress, log/số liệu upstream hop, route |
| Traffic đi **interface/zone khác** | Xác định route/policy routing/VRF, ingress metadata |
| Đang xem **rule IPv4 nhưng flow IPv6** | Ghi remote IP thực, A/AAAA, family của rule |
| Rule ở **INPUT thay vì FORWARD**, hoặc ngược lại | Xác định local delivery và forwarding path |
| Rule bị rule **ACCEPT/DROP phía trước che khuất** | Xem thứ tự, ct state, counters của rule sớm |
| Gói match địa chỉ/port **sau NAT**, không phải trước NAT | Đọc DNAT/SNAT mapping và hook |
| Rule chỉ match **NEW**, nhưng flow đang ESTABLISHED | Mở test connection mới an toàn, xem conntrack |
| Rule ở **namespace/zone/table không dùng** | Xác định dataplane và cấu hình hiệu lực |
| Counter không được cấu hình, bị reset hoặc đọc nhầm rule | Xem counter statement, rule handle/version |
| **Hardware/software flow offload** bỏ qua một số đường xử lý sau flow setup | Xem offload counters/telemetry theo hệ thống |
| Lệnh chụp sai thời điểm/thiếu traffic đang cần | Gắn UTC, request ID, giới hạn một phép thử |
| Packet capture mất gói hoặc filter quá hẹp | Capture stats, điều kiện filter, điểm bắt khác |

**Không nhìn rule 0 packets rồi nói “không có ai truy cập”.** Đó chỉ là kết quả của **một bộ đếm trong một phạm vi**.

### 8.3. Counter tăng: điều gì vẫn chưa biết?

Một counter ACCEPT tăng có thể chỉ ra packet đã match **tại rule đó** nhưng vẫn chưa biết:

- Nó thuộc flow đang điều tra hay flow khác.
- Nó bị drop ở base chain khác, host firewall hoặc cloud ACL không.
- Route tới backend có hợp lệ không.
- TCP listener có mở không.
- TLS certificate/ALPN có hợp lệ không.
- HTTP/gRPC application có trả response đúng không.

Một counter DROP tăng cũng chỉ ra **rule match/drop một số packet**, chưa chắc các packet đó liên quan lỗi người dùng. Nên đối chiếu đúng **source/destination, time, protocol và counter delta**.

## 9. Log rule, rate limit và quan sát khi không có log

Firewall logs giúp ghép packet với rule hoặc action, nhưng thường bị giới hạn tần suất, sampling hoặc tắt vì chi phí.

### 9.1. Vì sao không có log chưa chứng minh ACCEPT?

- Rule có thể không có LOG target/expression.
- Firewall có thể log **một phần** traffic, có rate limiting hoặc sampling.
- Log thuộc **chain/device khác**, shipper có độ trễ hoặc lỗi thu thập.
- DROP xảy ra ở rule khác trước rule log.
- Policy default DROP không được cấu hình log riêng.
- Hardware/fast path có thể không đi qua cùng logging path.
- Packet chưa đến device hoặc match sai family/namespace.

**Không bật log cho mọi packet trên gateway đang tải cao**: có thể tăng CPU/disk/volume và lộ IP/ports/metadata. Nếu cần, chỉ bật logging có phạm vi, thời gian, sampling/rate limit và quyền phê duyệt.

### 9.2. DROP và REJECT có biểu hiện khác

- **DROP** thường im lặng; client TCP SYN có thể retransmit và cuối cùng timeout.
- **REJECT** có thể gửi TCP RST hoặc ICMP error phù hợp rule/implementation, khiến client nhận lỗi nhanh hơn.
- **TCP RST** cũng có thể do ứng dụng không LISTEN, middlebox hoặc TCP stack tạo; không tự kết luận do firewall REJECT.
- **ICMP administratively prohibited** có thể từ firewall/router; phải xác định source thực và chain/device.

Một status HTTP **403** thường là phản hồi ứng dụng/proxy/WAF sau khi đường HTTP hoạt động; không phải bằng chứng mặc định rằng firewall L3/L4 đang dùng REJECT. Một HTTP **504** từ gateway cũng không tự chỉ ra rule DROP nào.

## 10. Các mô hình chính sách khác: không áp máy móc “rule đầu tiên match”

### 10.1. Cloud security groups kiểu stateful additive

Một số nhà cung cấp cloud có security group **stateful** với các rule cho phép được **tổng hợp** trên resource. Không nhất thiết có **thứ tự allow/deny tuyến tính** như một iptables chain. Một flow có thể được phép bởi **bất kỳ allow rule phù hợp** trong tập chính sách áp dụng, còn return traffic được stateful mechanism xử lý theo policy.

**Phải xác minh theo nhà cung cấp và loại sản phẩm**: security group, virtual firewall và service firewall không chắc có cùng luật. Không mặc định “rule số 10 sẽ bị rule số 2 shadow” khi mô hình là union of allows.

### 10.2. Cloud network ACL kiểu ordered/stateless

Nhiều network ACL cấp subnet có **rule number/priority, first match và default deny**; có thể là **stateless**, nghĩa là cần policy phù hợp cả chiều đi và chiều về. Nếu outbound SYN được cho phép nhưng **return SYN-ACK tới ephemeral destination port** bị ACL chiều ngược DROP, TCP handshake vẫn thất bại.

**Đừng nhầm** security group stateful với network ACL stateless. Cần xem tài liệu hiệu lực của cloud cụ thể, thứ tự rule, chiều inbound/outbound, protocol, ephemeral port range và association đúng subnet.

### 10.3. Kubernetes NetworkPolicy

Trong Kubernetes, **NetworkPolicy chuẩn** áp trên Pods theo namespace và labels. Các policies chọn cùng Pod được **kết hợp theo tính cộng dồn của allow rules** cho direction được isolation áp dụng; đây **không phải một dãy first-match allow/deny** theo thứ tự tên object.

Điểm cần xem:

- Pod **nào thực sự được policy chọn** theo selectors/namespace labels.
- Direction **Ingress** hoặc **Egress** nào đang bị isolation.
- Các NetworkPolicy khác cũng chọn Pod và **mở rộng tập traffic được cho phép** ra sao.
- CNI/dataplane có **thực thi NetworkPolicy** và các tính năng mở rộng riêng không.
- Service IP, Pod IP, DNS egress, kube-proxy/NAT và traffic source thực tế trong điểm match.
- Nếu traffic phải được cho phép qua cả egress của source Pod và ingress của destination Pod, cần kiểm tra **cả hai đầu** theo điều kiện isolation.

Không dùng thứ tự YAML hay thứ tự tạo NetworkPolicy để suy “rule allow cuối cùng thắng”. Một số CNI có policy mở rộng với deny/priority; phải đọc **ngữ nghĩa sản phẩm đó**, không trộn với NetworkPolicy chuẩn.

### 10.4. Windows Defender Firewall và appliance theo zone

Windows Firewall áp rule theo **profiles (Domain/Private/Public), direction, program/service, address, port và action**, có những quy tắc precedence riêng; không áp nguyên logic thứ tự iptables. Firewall appliance có thể dùng **zones, security policy sequence, pre/post rules, implicit deny, session tables và fast path**. Cần xem **effective policy**, rule hit counters và log của đúng product/version.

**Mẫu số chung giữa các nền tảng:** xác định **flow → điểm thực thi → chính sách có hiệu lực → action được ghi nhận → kết quả thực trên wire/ứng dụng**.

## 11. Đọc rule và counter trên Linux mà không sửa cấu hình

Các lệnh sau là **read-only**. Quyền root thường cần để đọc rules/counters. Không dùng công cụ chỉnh sửa, flush/reset counter hoặc thay policy ở production trong giai đoạn quan sát.

### 11.1. Kiểm tra IP, route và interface trước

~~~bash
date -u '+UTC %Y-%m-%dT%H:%M:%SZ'

# Giao diện và địa chỉ hiện tại.
ip -br address

# Đường host này sẽ chọn tới server minh họa.
ip route get 10.20.0.8

# Nếu cần kiểm tra chiều về, chạy trên host đích được phép:
# ip route get <CLIENT_IP>

# Packet/error counters của interface liên quan.
ip -s link show dev eth0
~~~

Các lệnh này quan sát **host/namespace hiện tại**. Với VRF, policy routing, containers hay overlay, `ip route get` ở default namespace có thể khác đường gói thật. Ghi source address, ingress interface, fwmark/VRF nếu có cơ chế ảnh hưởng routing.

### 11.2. iptables: đọc order, policy, packet/byte counters

~~~bash
# Đọc filter INPUT chain, số rule, packet/byte counters chính xác.
sudo iptables -t filter -L INPUT -n -v -x --line-numbers

# Forwarding qua router/gateway.
sudo iptables -t filter -L FORWARD -n -v -x --line-numbers

# Rules dạng cú pháp và thứ tự thực.
sudo iptables -t filter -S INPUT
sudo iptables -t filter -S FORWARD

# Chỉ đọc NAT table để hiểu địa chỉ/port sau DNAT/SNAT.
sudo iptables -t nat -S

# IPv6 dùng công cụ/family riêng nếu môi trường có ip6tables.
sudo ip6tables -t filter -L INPUT -n -v -x --line-numbers
~~~

Giải thích:

- `-n` tránh DNS/service name resolution khi in kết quả, giúp nhìn IP/port rõ ràng.
- `-v` hiển thị thống kê/điều kiện bổ sung, `-x` in số nguyên chính xác không rút gọn.
- `--line-numbers` giúp xác định thứ tự trong chain tại **thời điểm đọc**; nếu rules thay đổi, số thứ tự có thể đổi.
- Header dạng `Chain INPUT (policy DROP 17 packets, 1020 bytes)` là thông tin chính sách/counter của built-in chain theo implementation, **không phải** một rule ACCEPT/DROP có thể suy ra mọi dropped traffic trên host.
- `iptables -S` cho hình dạng match/target hữu ích khi output `-L` rút gọn chi tiết.
- `iptables` có thể là backend legacy hoặc giao diện tương thích nftables; đọc dataplane/config thực trước khi kết luận.

**Không chạy** `iptables -Z` (zero counters), `-F` (flush), `-P` (đổi policy), `-A/-I/-D` (thêm/xóa rule), hoặc `iptables-save` ra tệp mới trong bài này. Nếu một lệnh đọc thiếu quyền, không nâng quyền trái chính sách.

### 11.3. nftables: xem base chain, hook, priority, handle

~~~bash
# Cần biết tên table/chain thật; chỉ minh họa dạng tên.
sudo nft -a list chain inet filter input
sudo nft -a list chain inet filter forward

# Nếu phải xem toàn bộ cấu hình và được phép, lệnh này
# có thể tạo output lớn và chứa dữ liệu nhạy cảm:
# sudo nft -a list ruleset
~~~

`-a` in **handle** để nhận diện rule ổn định hơn số dòng trong một snapshot. Điều quan trọng là kiểm tra **table family, chain type, hook, priority, policy, expression và counter**.

Nếu hệ thống không có `inet filter input` hoặc `inet filter forward`, lệnh sẽ báo không tìm thấy: đó có thể chỉ là **tên table/chain khác**, không phải bằng chứng firewall trống. Không tạo table mới chỉ để thực hiện phép kiểm tra.

### 11.4. Đọc conntrack theo flow nếu có

~~~bash
# Có thể cần conntrack-tools và quyền đọc trên đúng gateway.
sudo conntrack -L -p tcp --orig-src 10.10.1.25 --orig-dst 10.20.0.8
~~~

Cú pháp/filter có thể khác theo phiên bản. Xem **original/reply tuples, TCP state, timeout và NAT mapping**; kết quả là state của **thiết bị/namespace** đang đọc, không phải toàn mạng. Việc không thấy entry có thể do sai namespace/zone, offload, timeout, filter sai hoặc flow chưa tới.

**Không xóa conntrack** để thử xem counters tăng hay không. Một flow ESTABLISHED có thể được ACCEPT theo rule đầu, nên khi muốn xem deny rule dành cho NEW cần một **kết nối mới an toàn được phép**, không phá phiên người dùng.

## 12. Windows: xem profile và rule hiệu lực theo hướng

Trên Windows, không nên suy thứ tự iptables vào Windows Defender Firewall. Đọc **profile đang dùng, direction và rule/action**:

~~~powershell
[DateTime]::UtcNow.ToString("yyyy-MM-ddTHH:mm:ss.fffZ")

# Profiles Domain/Private/Public và default actions.
Get-NetFirewallProfile |
  Select-Object Name, Enabled, DefaultInboundAction, DefaultOutboundAction

# Interface đang thuộc profile nào.
Get-NetConnectionProfile |
  Select-Object InterfaceAlias, NetworkCategory, IPv4Connectivity, IPv6Connectivity

# Lọc quy tắc inbound đang bật; output có thể nhiều.
Get-NetFirewallRule -PolicyStore ActiveStore -Direction Inbound -Enabled True |
  Select-Object DisplayName, Action, Profile, Direction

# TCP listener: có process thật nghe port cần kiểm tra không?
Get-NetTCPConnection -State Listen |
  Select-Object LocalAddress, LocalPort, OwningProcess
~~~

Đây là thông tin tại **máy Windows đang chạy**. Cần ghép rule với **port/address/application/service filters**, không chỉ `DisplayName`. Có thể đọc các filter tương ứng với rule đã biết bằng cmdlet `Get-NetFirewallPortFilter`, `Get-NetFirewallAddressFilter`, `Get-NetFirewallApplicationFilter` theo quyền và chính sách. Không tắt profile firewall để “chứng minh” kết nối có thể đi được.

**Chú ý:** Windows có rule precedence và policy sources khác nhau (local, Group Policy, MDM...). Cần dùng **effective policy** thay vì file cấu hình rời rạc; việc rule allow hiện trong danh sách chưa chứng minh flow không bị block bởi chính sách hiệu lực khác.

## 13. Packet capture hai phía giúp định vị nơi DROP

Nếu counters/log chưa giải thích được, dùng capture ngắn tại **đúng chặng**, nếu được phép.

Ví dụ điều tra TCP kết nối từ client `10.10.1.25` tới backend `10.20.0.8:8443`:

~~~bash
# Giới hạn tối đa 15 giây hoặc 150 packets, snaplen 128 bytes.
# Thay interface/IP/port bằng giá trị đã xác minh trong hệ thống.
sudo timeout 15 tcpdump -ni eth0 -c 150 -s 128 \
  'tcp and host 10.10.1.25 and host 10.20.0.8'
~~~

Nếu firewall là router:

- Capture **ingress** xem gói có tới thiết bị không.
- Capture **egress** xem gói đã được forward ra interface không.
- Đối chiếu **conntrack, rule counter delta, firewall log và route** cùng khoảng.
- Nếu DNAT/SNAT đổi địa chỉ/cổng, dùng filter phù hợp **tại mỗi phía**, không dùng 5-tuple trước NAT để lọc sai phía sau.
- Nếu capture ingress thấy SYN còn egress không thấy, **không ngay lập tức kết luận firewall DROP**; còn routing failure, policy khác, queue, capture loss hoặc offload.

### 13.1. Ma trận đọc kết quả

| Ingress capture | Counter DROP/REJECT rule phù hợp | Egress capture | Diễn giải ban đầu |
| --- | --- | --- | --- |
| Có SYN | Tăng đúng cửa sổ, đúng tuple | Không thấy SYN | Ủng hộ rule/policy drop tại thiết bị nếu dữ liệu đầy đủ |
| Không thấy SYN | Không tăng | Không thấy SYN | Có thể packet chưa đến hoặc capture/filter sai |
| Có SYN | ACCEPT counter tăng | Có SYN egress | Chặng này có bằng chứng forward; kiểm tra hop sau/return path |
| Có SYN | ACCEPT counter tăng | Không thấy egress | Còn chain/hook khác, routing, offload hoặc capture sai |
| Có SYN | Không tìm thấy counter liên quan | Không thấy egress | Cần xác định dataplane, hook, policy và counter instrumentation |
| Có SYN | Không thấy DROP | Có SYN-ACK về ingress nhưng không ra LAN | Nghi return direction/state/policy hoặc NAT reverse path |

Một pcap đơn lẻ không đủ xác định router nào làm mất gói. Hai capture cần đồng hồ **UTC**, ghi interface, chiều, VLAN/NAT point, số gói công cụ báo dropped và filter đã dùng. Với TLS/HTTP2, pcap không giải mã có thể chỉ thấy TCP/TLS records, không đọc được HTTP request/stream data; đừng suy từ đó firewall không cho phép ứng dụng.

### 13.2. SYN không có SYN-ACK chưa đủ chứng minh firewall

Nếu client lặp TCP SYN rồi timeout, khả năng cạnh tranh gồm:

- Firewall DROP trên đường đi.
- Server không có route trả lời hoặc gói phản hồi bị firewall chiều về DROP.
- Listener down/backlog overload, host TCP stack không phản hồi kịp.
- Routing/NAT/VRF/overlay sai.
- Packet capture sai interface hoặc bị drop.
- Một thiết bị trung gian reset/blackhole traffic.

Để phân biệt, xem **điểm cuối cùng thấy SYN**, nơi server có nhận hay không, server phát SYN-ACK chưa, return path qua thiết bị nào, và rule/policy hai chiều. **Không thay allow rule theo cảm giác** khi chưa biết gói bị ngăn tại hop nào.

## 14. Đọc bộ đếm theo ba mức: interface, rule, ứng dụng

Ba số đo có đơn vị/phạm vi khác nhau:

| Mức | Ví dụ dữ liệu | Có thể nói | Không thể nói |
| --- | --- | --- | --- |
| Interface | RX/TX packets, drops/errors | Lưu lượng/lỗi ở NIC hoặc interface | Rule firewall nào đã drop |
| Firewall rule | Rule packets/bytes | Số packets match rule trong phạm vi counter | Ứng dụng nhận được request |
| Transport/conntrack | TCP state, SYN/retrans/timeout | Tình trạng flow theo điểm đo | TLS/HTTP thành công |
| Application | HTTP status, gRPC code, access log | Handler/gateway đã xử lý tới mức nào | Gói đi qua mọi hop theo một đường cụ thể |

Nếu interface RX tăng nhưng rule counter không tăng, có thể gói **không thuộc loại match**, không tới hook, đã được xử lý trước, hoặc dataplane bị offload. Nếu rule ACCEPT tăng nhưng server không log request, còn có **route, host firewall, TLS hoặc application** cần xem.

### 14.1. Hướng trả của TCP và firewall state

TCP SYN client→server và SYN-ACK server→client **khác source/destination**. Một policy egress stateless có thể cho outbound 443 nhưng chặn inbound tới **ephemeral client port** nếu không có rule reply. Với stateful policy, chiều trả có thể được ACCEPT theo conntrack ESTABLISHED. Ghi rõ hệ thống đang kiểm tra là **stateful hay stateless**.

### 14.2. ICMP và Path MTU Discovery

Một số ICMP error phục vụ routing/PMTU, đặc biệt **ICMPv6 Packet Too Big** cho IPv6. Chặn toàn bộ ICMP/ICMPv6 theo policy cảm tính có thể khiến kết nối TCP có handshake thành công nhưng dữ liệu lớn bị kẹt. Nếu có dấu hiệu **gói nhỏ được, gói lớn lỗi**, kiểm tra MTU, fragmentation, ICMP error và firewall policy đúng loại; không suy rằng “chỉ mở TCP/443 là đủ cho mọi traffic liên quan”.

## 15. Quy trình kiểm tra thứ tự rule, counter và default policy

### Bước 1 — Ghi triệu chứng và một flow cụ thể

Ghi **client/server IP:port, protocol, thời gian UTC, lỗi nguyên văn, DNS result, interface/VLAN/VRF, NAT/proxy topology**. Chọn một request đã được phép kiểm tra, hạn chế retry.

### Bước 2 — Xác định đúng thiết bị và dataplane

Tìm nơi traffic **thực sự đi qua**: host firewall, router, cloud ACL/security group, Kubernetes CNI, service mesh hay appliance. Nếu luồng không qua thiết bị đang kiểm tra, mọi nhận xét về rule của thiết bị đó đều vô nghĩa.

### Bước 3 — Chọn chain/hook và chính sách có hiệu lực

- Local server: INPUT/host ingress.
- Forwarded traffic: FORWARD/hook của router.
- Gateway local-origin request: OUTPUT.
- NAT: xác định thời điểm DNAT/SNAT và match pre/post translation.
- Cloud/Kubernetes: đọc **effective policy model**, direction và resource association.
- IPv6: xem rules/family tương ứng.

Ghi policy default thật: ACCEPT hay DROP, implicit deny hay allow-only, và nơi đặt policy.

### Bước 4 — Đọc toàn bộ nhánh rule từ trên xuống

Đừng chỉ tìm chuỗi `dport=443`. Kiểm tra:

1. Rule/chain trước có terminal ACCEPT/DROP/REJECT không?
2. Có JUMP/RETURN, nft base chain priority hay layer policy khác?
3. Gói thật có đúng address/port/protocol/interface/ct state không?
4. Có rule rộng che khuất rule hẹp?
5. Default policy nào áp dụng nếu không match verdict?

### Bước 5 — Đọc counter hai lần, không reset

Ghi **snapshot T1, T2, delta**, tên rule/handle và cấu hình. Nếu có traffic khác cùng match rule, delta chỉ là **tổng ở rule**, cần bổ sung log/filter/capture. Không dùng counter bằng 0 hoặc một snapshot lẻ để bác bỏ hết các giả thuyết.

### Bước 6 — Đối chiếu packet path và return path

Khi cần, capture giới hạn ingress/egress cùng cửa sổ. Nếu forward SYN có nhưng SYN-ACK không về, kiểm tra route, NAT/conntrack và policy chiều về. Nếu SYN đến server nhưng service trả RST, kiểm tra listener/application trước khi gọi firewall DROP.

### Bước 7 — Phân biệt mạng với tầng trên

Nếu TCP thành công nhưng TLS verify/ALPN/mTLS lỗi, tiếp tục điều tra TLS. Nếu HTTP response là 403/429/503, đọc WAF/proxy/backend/application log; không tự thêm allow TCP/443 vì request đã có thể tới tầng HTTP.

### Bước 8 — Ghi giả thuyết, phép bác bỏ và cách thay đổi có kiểm soát

Ví dụ: “IPv4 allow rule không giúp vì ứng dụng dùng IPv6.” Phép thử: ghi AAAA/remote IPv6, IPv6 filter policy và IPv6 trace. Nếu app thực đã dùng IPv4 và IPv6 path không hoạt động, giả thuyết không được ủng hộ.

**Không dùng** disable firewall, flush rules, reset counters, xóa conntrack hoặc đặt default ACCEPT trên production như phép thử. Nếu phải thay đổi, cần owner/phê duyệt, baseline, phạm vi canary, giám sát impact và rollback.

## 16. Mười tình huống chẩn đoán có lời giải

### Tình huống A — Rule deny đặt sau allow subnet rộng

**Dữ liệu:**

~~~text
INPUT policy DROP
1. src=10.10.1.0/24 tcp dport=22 ACCEPT
2. src=10.10.1.55 tcp dport=22 DROP
3. tcp dport=22 LOG

Test SYN: 10.10.1.55:53000 -> server:22
Rule 1 counter tăng.
Rule 2 counter không tăng.
~~~

**Giải thích:** rule 1 rộng hơn đã ACCEPT SYN trước rule 2 trong cùng iptables chain. **Hướng kiểm chứng:** đối chiếu exact match/order/state và ingress capture; nếu cần thay đổi policy, sử dụng change review để sắp xếp thứ tự đúng, không tự sửa trực tiếp trên hệ thống đang phục vụ SSH.

### Tình huống B — Default DROP, nhưng không có rule DROP port 8443

Firewall host INPUT có allow cho SSH, established và loopback, **default policy DROP**. Kết nối mới từ client tới TCP/8443 timeout, không có explicit DROP rule cho 8443.

**Diễn giải:** nếu packet tới đúng INPUT chain mà không match any allow, **policy DROP** có thể chặn. Cần xác minh ingress, conntrack state, chain path và policy hiệu lực; không kết luận từ một danh sách rule lược bỏ policy header.

### Tình huống C — DNAT hoạt động, FORWARD match sai VIP

Gateway DNAT `203.0.113.10:443` sang `10.20.0.8:8443`. Rule FORWARD ACCEPT chỉ match `ip daddr 203.0.113.10 tcp dport 443`. FORWARD DROP counter khác tăng.

**Giải thích:** trong forwarded path thông thường, FORWARD thấy destination đã DNAT, nên rule match VIP public không phù hợp. Kiểm tra NAT mapping, exact hook và capture egress trước khi đề xuất sửa rule match hoặc dùng original-destination matching.

### Tình huống D — ACCEPT counter tăng nhưng vẫn không vào được service

Nftables base chain A ở forward priority `-10` có ACCEPT và counter tăng; base chain B ở priority `0` có DROP rule match cùng traffic.

**Giải thích:** ACCEPT tại A không chặn việc B tiếp tục đánh giá theo ngữ nghĩa nftables. **Bằng chứng cần thu:** các base chains cùng hook/priority, B DROP counter và egress capture. Không gọi rule A “bị lỗi” chỉ vì nó ACCEPT nhưng lưu lượng không đến server.

### Tình huống E — IPv4 rule đúng nhưng client dùng IPv6

Hostname trả A và AAAA. Firewall IPv4 có rule ACCEPT TCP/443, counter không tăng; client chọn IPv6 và thất bại. Host IPv6 INPUT policy DROP, chưa có allow tương ứng.

**Giải thích:** sai **family** khi điều tra. Đo remote IP thực từ client và IPv6 counters/policy. Không vô hiệu hóa IPv6 toàn hệ thống để kiểm tra vội; cần xử lý dual-stack policy theo thiết kế.

### Tình huống F — Kết nối cũ được, kết nối mới bị deny

Rule 1 chấp nhận ESTABLISHED/RELATED, rule 2 DROP source `10.10.1.25` với TCP dport 8443. TCP connection cũ tiếp tục trao đổi data, test SYN mới bị DROP.

**Giải thích:** flow cũ được rule stateful ưu tiên, còn SYN NEW tới rule deny. Hãy thử một connection mới được phép, đọc conntrack và rule order; không flush state để “cho dễ thấy” khi chưa phê duyệt.

### Tình huống G — Security group allow nhưng subnet ACL chặn return

Cloud resource có security group stateful cho inbound TCP/443. Subnet ACL kiểu stateless cho gói tới 443 nhưng chặn **return traffic tới ephemeral port** của client.

**Diễn giải:** rule allow security group không bảo đảm ACL hai chiều cho phép; phải xem **rule number/priority, inbound/outbound, subnet association, ephemeral port và flow logs**. Không đổi security group rộng hơn vì nguyên nhân có thể ở ACL chiều về.

### Tình huống H — Kubernetes Pod được chọn bởi nhiều NetworkPolicy

Pod được chọn bởi NetworkPolicy A cho ingress TCP/8080 từ namespace X, NetworkPolicy B cho ingress từ namespace Y. Một kỹ thuật viên nói B “được tạo sau nên ghi đè A”.

**Giải thích:** với NetworkPolicy chuẩn, các allow rules chọn Pod có hiệu lực **cộng dồn** cho direction được policy isolation áp dụng. Không có mô hình last-rule-wins theo thứ tự tạo. Đọc labels, namespaces, policyTypes, CNI enforcement và hai chiều egress/ingress; nếu dùng extension deny/priority, đọc ngữ nghĩa sản phẩm cụ thể.

### Tình huống I — Rule counter bằng 0 vì traffic đi namespace khác

Quản trị viên đọc iptables trên host default namespace, thấy zero packets ở rule ingress của service. Ứng dụng chạy trong container/network namespace hoặc dataplane eBPF/hardware offload.

**Diễn giải:** có thể đang đọc **sai dataplane**; chưa có chứng cứ traffic không tới host. Xem interface/VETH/CNI path, namespace/zone, host networking, offload telemetry và capture ingress phù hợp. Không thêm rule trùng trong default namespace theo phỏng đoán.

### Tình huống J — Firewall không DROP nhưng cURL thấy HTTP 403

Client TCP/TLS kết nối thành công, HTTP request tới API gateway; gateway trả HTTP 403 với request ID và WAF/access policy log. Firewall TCP/443 ACCEPT counter tăng.

**Giải thích:** lỗi đang được **xử lý ở lớp HTTP/WAF/application policy**, không phải bằng chứng L3/L4 firewall chặn SYN. Điều tra rule WAF, authentication/authorization, client identity và reverse proxy route; không mở thêm port như cách sửa.

## 17. Các sai lầm suy luận thường gặp

### 17.1. “Dòng rule có ACCEPT nghĩa đã được áp dụng”

Không đúng. Rule có thể bị che bởi terminal verdict trước đó, ở chain không đi qua, sai family/zone hoặc bị bỏ qua do offload/flow state. Cần trace path và counter theo đúng thời điểm.

### 17.2. “Counter bằng 0 nghĩa không có traffic”

Không đúng. Gói có thể không tới rule vì match/đường đi/sai dataplane, hoặc counter chưa được cấu hình. Kết luận chỉ giới hạn ở **rule/counter đã quan sát**.

### 17.3. “Counter tăng nghĩa không có drop ở đâu nữa”

Không đúng. ACCEPT ở một vị trí có thể bị chain/hook/device khác DROP; TCP/TLS/HTTP vẫn có thể lỗi. Đọc egress capture và kết quả end-to-end.

### 17.4. “Chỉ rule đầu tiên match của mọi firewall đều quyết định”

Không đúng. Mô hình khác nhau giữa iptables, nftables nhiều base chains, security group additive, ACL ordered và Kubernetes NetworkPolicy cộng dồn. Phải xác định engine.

### 17.5. “Policy DROP là rule cuối cùng luôn có counter riêng”

Không luôn đúng. Cách hiển thị policy counters khác giữa iptables và nftables; nftables có thể cần explicit counter statement để đo unmatched traffic. Không tự tìm một rule không tồn tại.

### 17.6. “LOG là hành động chặn”

Không đúng theo LOG target thông thường. LOG thường tiếp tục đánh giá; muốn biết verdict thực phải xem những rule/chains sau và default policy.

### 17.7. “Không có firewall log thì kết nối được phép”

Không đúng. Logs có thể bị tắt/rate-limit, DROP ở hook khác, default policy hoặc thiết bị khác. Cần packet capture/counters/effective config.

### 17.8. “Mọi DNS failure là UDP/53 bị chặn”

Không chắc. Có thể là DNS SERVFAIL, NXDOMAIN, resolver timeout, routing, TCP fallback, DoT/DoH hoặc policy khác. Ghi đúng protocol/port và response trước.

### 17.9. “Mở TCP/443 là giải quyết mọi lỗi HTTPS”

Không đúng. TLS handshake, certificate verification, SNI/ALPN, HTTP status, upstream routing và ứng dụng có thể thất bại sau TCP connect.

### 17.10. “Tắt firewall để kiểm tra là bước ít tác động”

Không đúng. Disable/firewall flush/default ACCEPT có thể mở rộng bề mặt tấn công và phá sessions. Hãy ưu tiên **lệnh đọc, counter delta, log, capture hẹp và phép thử có quyền**.

## 18. Mẫu biên bản điều tra firewall rule/counter/policy

~~~text
Incident ID / người thu:
Thời gian UTC, cửa sổ sự cố và timezone của log:
Ứng dụng/URL/RPC, lỗi gốc và phạm vi ảnh hưởng:
Client IP:port / Server IP:port / protocol / IPv4 hay IPv6:
DNS result, remote IP được client dùng thực:
Thiết bị firewall/zone/namespace/VRF/interface đang đo:
Path client -> gateway -> proxy -> backend:
Host-local INPUT, forwarded FORWARD hay OUTPUT?
NAT trước/sau: original và translated tuple:
Platform: iptables/nftables/cloud ACL/SG/K8s/Windows/appliance:
Effective table/chain/hook/priority/default policy:
Rule order / chain jumps / return / policy:
Candidate allow/deny rule ID, handle và full match:
Conntrack state, original/reply tuple, timeout (nếu có):
Counter T1 packet/byte, timestamp:
Counter T2 packet/byte, timestamp:
Counter delta và traffic cùng match trong cửa sổ:
LOG event, action, rate limiting/sampling status:
Ingress capture point/filter/capture drop:
Egress capture point/filter/capture drop:
TCP SYN/SYN-ACK/ACK/RST/ICMP Error (nếu liên quan):
IPv4/IPv6, local listener, routing và return path:
TLS handshake/HTTP response/gRPC status (nếu có):
Cloud subnet/SG policy hoặc CNI policy liên quan:
Quan sát E1/E2/E3, nguồn và timestamp:
Giả thuyết H1/H2; điều ủng hộ, phản bác và chưa biết:
Phép thử phân biệt ít tác động, owner và giới hạn:
Thay đổi (nếu được phép), baseline, canary, rollback:
Kết quả trước/sau và kết luận đúng phạm vi:
~~~

**Ví dụ kết luận kiểm chứng được:**

> Trong cửa sổ 02:10–02:12 UTC, client `198.51.100.77:53000` gửi SYN tới VIP `203.0.113.10:443`. Gateway G ghi DNAT đến `10.20.0.8:8443`. Capture trên WAN ingress thấy SYN; counter của rule FORWARD cho phép `dst=203.0.113.10:443` không tăng, trong khi rule DROP cho `dst=10.20.0.8:8443` tăng đúng cửa sổ. Dữ kiện ủng hộ việc filter FORWARD kiểm tra destination sau DNAT và rule ACCEPT đang match sai đích. Cần xác nhận hook, route và egress capture trước thay đổi policy. **Chưa có bằng chứng lỗi TLS hay backend.**

Kết luận này **không tuyên bố** rằng mọi flow HTTPS đều bị chặn; chỉ nói về một flow và điểm đo cụ thể.

## 19. Bài tập tự đánh giá có đáp án

### Bài 1 — Rule nào quyết định?

Trong một iptables INPUT chain:

~~~text
1. src=10.0.0.0/8 tcp dport=22 ACCEPT
2. src=10.1.2.3 tcp dport=22 DROP
Policy DROP
~~~

TCP SYN mới từ `10.1.2.3` tới 22 sẽ gặp verdict nào?

**Đáp án:** trong giả định cùng chain và không có rule khác, rule 1 match và **ACCEPT** trước, rule 2 DROP không được xét. Đây là ví dụ rule hẹp bị rule rộng phía trước che.

### Bài 2 — Default policy có thể DROP mà không có explicit deny không?

INPUT chain policy DROP chỉ allow ESTABLISHED và SSH từ admin subnet. TCP SYN mới tới 8443 không match rule nào. Kết quả?

**Đáp án:** nếu gói đi tới cuối chain đó, **policy DROP** áp dụng; không cần explicit `dport 8443 DROP`. Phải xác minh đúng chain/hook và packet thật sự đi qua nó.

### Bài 3 — Counter A tăng và counter B tăng trên cùng flow

Rule A LOG trước rule B ACCEPT đều match một SYN. Điều này có mâu thuẫn không?

**Đáp án:** không. LOG có thể là action không kết thúc; cùng packet được đếm ở cả A và B. Không cộng các rule counters để suy số packet duy nhất.

### Bài 4 — ACCEPT trong nftables có bảo đảm egress không?

Base chain A ở forward priority -10 ACCEPT và counter tăng; chain B priority 0 DROP. Gói có thể bị chặn không?

**Đáp án:** có. ACCEPT ở A không ngăn chain B ở hook tiếp theo phù hợp tiếp tục xử lý và DROP. Cần xem toàn bộ chains/hook/priority liên quan và egress capture.

### Bài 5 — Counter bằng 0 của rule SSH nghĩa gì?

Một deny rule SSH có counter 0 trong lúc có client kết nối được. Hãy nêu ít nhất ba giải thích.

**Đáp án:** có rule ACCEPT phía trước che, traffic đi IPv6 trong khi rule IPv4, đang xem sai interface/chain/namespace, connection cũ được ESTABLISHED ACCEPT, filter sai port sau NAT, counter bị reset/không gắn vào rule hoặc flow offload. Cần đối chiếu exact match, thời gian và đường thật.

### Bài 6 — INPUT hay FORWARD?

Một Linux router DNAT public VIP:443 tới backend private:8443. Filter nào thường được dùng cho forwarded packet sau routing?

**Đáp án:** **FORWARD** trong netfilter forwarded path thông thường; không phải INPUT của router, trừ khi dịch vụ thực chạy trên router hoặc có path local/bridge đặc biệt.

### Bài 7 — Match destination nào sau DNAT?

WAN SYN tới `203.0.113.10:443`, DNAT thành `10.20.0.8:8443`. Ở filter FORWARD thông thường, rule cần xem destination hiện tại nào?

**Đáp án:** `10.20.0.8:8443`. Nếu muốn match original VIP cần cơ chế match original destination có hỗ trợ, không dùng điều kiện destination thường một cách máy móc.

### Bài 8 — Kết nối cũ vẫn chạy sau khi thêm deny rule

Có allow ESTABLISHED/RELATED đầu chain, deny rule ở sau chặn source cho kết nối mới. Vì sao connection cũ vẫn có traffic?

**Đáp án:** các packet của flow cũ có thể match ESTABLISHED và ACCEPT trước deny. Test kết nối mới có kiểm soát; không flush state table trên production.

### Bài 9 — Security group và ACL có cùng thứ tự không?

Một security group kiểu stateful additive có allow HTTPS, nhưng subnet ACL stateless deny return traffic ephemeral. Có thể xảy ra timeout không?

**Đáp án:** có. Security group allow không tự vượt qua subnet ACL; ACL chiều về có thể chặn SYN-ACK. Cần đọc hai policy theo **mô hình khác nhau**, không áp first-match của ACL vào security group.

### Bài 10 — Kubernetes NetworkPolicy có last-wins không?

Hai NetworkPolicy chuẩn cùng chọn một Pod và lần lượt allow ingress từ namespace A, B. Policy tạo sau có ghi đè policy cũ không?

**Đáp án:** không. Với NetworkPolicy chuẩn, tập allow cho hướng bị isolation là **hợp của các rule chọn Pod**. Đọc selectors, namespaces, policyTypes và CNI; policy extensions có thể có ngữ nghĩa riêng.

### Bài 11 — IPv4 đã mở, sao HTTPS vẫn timeout?

Hostname có AAAA và A; client chọn IPv6, nhưng kỹ thuật viên chỉ đọc iptables IPv4 INPUT rule allow 443. Cần làm gì?

**Đáp án:** xác định remote IPv6 thật, xem IPv6 policy/family, route và capture tương ứng. Không kết luận IPv4 allow rule đã mở đường IPv6.

### Bài 12 — HTTP 403 có phải firewall network DROP?

Client nhận TLS hợp lệ và HTTP 403 với request ID tại gateway. Firewall L3/L4 ACCEPT TCP/443. Lớp nào ưu tiên điều tra?

**Đáp án:** HTTP/WAF/auth/application policy; TCP/TLS đã tiến tới tầng HTTP trong phép đo. Không mở thêm firewall port theo phỏng đoán.

### Bài 13 — Đọc delta counter

Một rule hiển thị 8.200 packets lúc 10:00:00 và 8.290 packets lúc 10:00:30, không có reload/reset. Delta và tốc độ trung bình là bao nhiêu?

**Đáp án:** **90 packets trong 30 giây**, trung bình **3 packets/s**. Không tự gọi đây là 90 requests hoặc 90 packets của một flow nếu match rule rộng.

### Bài 14 — SYN ở ingress không thấy egress

Gateway capture ingress thấy SYN, egress không thấy, nhưng chưa đọc FORWARD counters và route. Có thể lập tức kết luận firewall DROP?

**Đáp án:** không. Còn routing/NAT, policy khác, interface sai, offload, capture loss. Cần counter delta ở rule nghi vấn và capture đúng chiều/đường, so timestamp.

## 20. Checklist chẩn đoán thứ tự rule và policy

- [ ] Đã ghi đúng **5-tuple, direction, IPv4/IPv6, thời gian UTC** của flow thật.
- [ ] Đã xác định đúng firewall/dataplane, interface, zone, namespace, VRF và proxy/NAT hop.
- [ ] Biết luồng là **INPUT, FORWARD hay OUTPUT** trên host Linux liên quan.
- [ ] Đã phân biệt điều kiện match **trước/sau DNAT/SNAT** tại hook đang kiểm tra.
- [ ] Đã đọc **thứ tự rule, JUMP/RETURN, terminal và nonterminal actions**.
- [ ] Đã tìm rule rộng che khuất rule hẹp; xác minh conntrack state NEW/ESTABLISHED.
- [ ] Với nftables, đã xem **base chain hook/priority/policy** và chains khác có quyền DROP.
- [ ] Với cloud/Kubernetes/Windows, đã dùng **mô hình policy hiệu lực của sản phẩm**, không áp máy móc first-match.
- [ ] Đã ghi **default policy** hoặc implicit deny của đúng đối tượng và direction.
- [ ] Đã đọc counters ở **hai thời điểm** và kiểm tra reset/reload, không chỉ ảnh chụp một lần.
- [ ] Không coi rule counter 0 là bằng chứng không có traffic hoặc counter ACCEPT tăng là end-to-end success.
- [ ] Đã xét LOG rate limiting, counter thiếu, offload và khả năng sai namespace/family.
- [ ] Đã kiểm tra ingress/egress capture, return route, NAT reverse mapping và firewall chiều về khi cần.
- [ ] Đã phân biệt TCP DROP/REJECT/RST với TLS alert, HTTP 403/503 và gRPC status.
- [ ] Đã đối chiếu socket listener, proxy log/backend log trước khi gán lỗi cho firewall.
- [ ] Không flush rules, đổi default ACCEPT, disable firewall, reset counters hoặc xóa conntrack để thử nhanh.
- [ ] Nếu cần đổi rule, đã có owner, baseline, phạm vi canary, audit trail, điều kiện rollback.
- [ ] Kết luận giới hạn theo **flow/hop/thời gian**, nêu bằng chứng, giả thuyết bị bác bỏ và bước tiếp theo.

**Kết luận bài học:** để kiểm tra **thứ tự rule, bộ đếm khớp và chính sách mặc định**, phải bắt đầu từ flow thực tế rồi theo đường xử lý qua **chain/hook và các lớp policy**. Trong iptables, một verdict trước có thể che rule sau; trong nftables, ACCEPT ở một base chain có thể vẫn bị DROP ở chain khác; trong cloud/Kubernetes, quy tắc kết hợp policy có thể hoàn toàn không dựa trên thứ tự tuyến tính. **Counter delta, log đúng chiều, NAT/conntrack state và capture hai phía** giúp biến một nhận định “firewall chặn” thành kết luận có bằng chứng, tránh mở port hoặc tắt firewall theo phỏng đoán.

