# Phân biệt cổng không lắng nghe với gói bị firewall chặn

## Mục tiêu học tập

Bài thuộc chương **Thực hành tổng hợp** của mô-đun **NETWORK_TROUBLESHOOTING**. Mô-đun rèn quy trình chẩn đoán lỗi mạng từ xác định triệu chứng, phạm vi ảnh hưởng đến kiểm tra DNS, IP, routing, TCP, TLS và HTTP; thực hành sử dụng công cụ đo đạc, phân tích gói tin và log để khoanh vùng nguyên nhân **thay vì thay đổi cấu hình theo phỏng đoán**.

Khi ứng dụng không kết nối được đến `host:port`, hai lời giải thích phổ biến là:

1. **Không có tiến trình lắng nghe** trên đúng địa chỉ, cổng, giao thức và network namespace.
2. **Gói bị firewall hoặc chính sách mạng chặn** trước khi kết nối hoàn tất.

Hai trường hợp có thể cho kết quả khác nhau trên TCP, nhưng chúng **không được đồng nhất máy móc** với `Connection refused` và `Connection timed out`. Firewall có thể chủ động gửi TCP RST (REJECT), một router/NAT/LB có thể tạo RST thay backend, một host có listener vẫn không phản hồi vì SYN backlog/return path, và một process lắng nghe `127.0.0.1` không có nghĩa nó lắng nghe địa chỉ Pod/VM.

Sau bài này, người học có thể:

- Giải thích TCP `SYN → SYN/ACK → ACK`, `RST`, retransmission và sự khác nhau giữa **connect refused**, **connect timeout**, **network unreachable** và **HTTP/TLS failure**.
- Đọc và đối chiếu **client test, server listening sockets, packet captures hai đầu, route/ARP/ND, firewall counters và flow logs** để xác định gói dừng ở đâu.
- Nhận diện listener **đúng bind address, IP family, transport protocol, port, PID và namespace**, thay vì chỉ tìm process name.
- Phân biệt hành vi **firewall DROP, REJECT với TCP reset, REJECT với ICMP** và chính sách stateful/stateless trên host, router, cloud, container hoặc Kubernetes.
- Sử dụng có kiểm soát `ss`, `nc`, `curl`, `tcpdump`, `tshark`, `nft`/`iptables`, `ip route` và PowerShell để thu chứng cứ, không vô hiệu firewall.
- Phân tích những ngoại lệ như NAT port-forward sai, return-path drop, IPv6 AAAA lỗi, Docker published port, Kubernetes Service/EndpointSlice/NetworkPolicy, LB/ingress và service mesh.
- Tự xây một **lab Linux network namespaces cô lập** với ba trạng thái: không listener, DROP và REJECT, rồi kiểm bằng PCAP và log; luôn có lệnh dọn dẹp.
- Đưa ra kết luận theo mức **Observed / Inferred / Confirmed**, chỉ đề xuất biện pháp có scope, quyền phê duyệt và kiểm thử bảo mật phù hợp.
- Thực hiện runbook 16 bước, giải các tình huống có phản chứng và bài tập với đáp án.

> **Thông điệp:** Lệnh client trả về một lỗi chỉ mô tả **kết quả mà client quan sát được**. Để nói “server không lắng nghe” hay “firewall chặn”, cần chứng minh **đúng endpoint, đúng đường đi và đúng điểm tạo phản hồi hoặc điểm làm rơi gói**.

## 1. Tình huống mở đầu: cùng một cổng TCP, ba kết quả

Giả sử `api.example.test` resolve đến `198.51.100.20` và client muốn mở TCP tới port `8443`:

```text
Thử A:
  client -> SYN 198.51.100.20:8443
  server -> RST,ACK
  client -> "Connection refused"

Thử B:
  client -> SYN 198.51.100.20:8443
  ... SYN retransmissions, no reply visible at client
  client -> "Connection timed out"

Thử C:
  client -> SYN 198.51.100.20:8443
  firewall -> RST,ACK (active TCP reject)
  client -> "Connection refused"
```

**A và C trông giống nhau ở client**, nhưng A có thể do kernel server không có TCP listener, C có thể do firewall REJECT. Ở B, gói có thể bị DROP tại host/router, nhưng cũng có thể do sai route, missing neighbor, mất return path, backend chết, LB lỗi hoặc PCAP đặt sai điểm.

**Mục tiêu điều tra:** Trong một flow đã xác định, trả lời được ba câu hỏi: (1) SYN có rời client không? (2) SYN có đến interface/network namespace của đúng server không? (3) ai tạo RST/ICMP hoặc ở hop nào gói bị drop?

## 2. Mô hình TCP và trạng thái cổng

### 2.1. “Cổng mở” là điều kiện cụ thể

Một TCP listener là socket được bind/listen trên tổ hợp **network namespace + local IP/interface binding + port + protocol/IP family**. Ví dụ:

- `127.0.0.1:8443`: chỉ loopback IPv4 trong namespace tương ứng.
- `0.0.0.0:8443`: wildcard IPv4, chịu ràng buộc routing/firewall/namespace.
- `[::1]:8443`: loopback IPv6.
- `[::]:8443`: IPv6 wildcard; có chấp nhận IPv4-mapped addresses không còn phụ thuộc `IPV6_V6ONLY`/hệ điều hành.
- `10.20.1.15:8443`: chỉ địa chỉ đó khi socket đã bind hợp lệ.

Không nhìn thấy listener bằng `ss` ở **host namespace** chưa chứng minh không có listener trong container/Pod namespace, hoặc socket đã được chuyển qua file descriptor từ systemd socket activation.

### 2.2. TCP three-way handshake

```mermaid
sequenceDiagram
  participant C as TCP client
  participant S as TCP server (listener)
  C->>S: SYN seq=x
  S-->>C: SYN, ACK seq=y ack=x+1
  C->>S: ACK ack=y+1
  Note over C,S: TCP established theo trạng thái hai phía
  C->>S: TLS ClientHello hoặc HTTP request sau đó
```

Khi một TCP connection được thiết lập, điều này xác nhận **vận chuyển tới socket listener** ở chặng đang xét, chưa chứng minh TLS trust hợp lệ hay application route phục vụ HTTP/gRPC.

### 2.3. Không có listener: TCP thường trả RST

Trên nhiều TCP stacks, nếu host nhận SYN đến địa chỉ/cổng của chính mình mà **không có socket TCP listening phù hợp** và không có firewall policy chặn trước, kernel có thể trả `RST,ACK`. Client thường nhận `ECONNREFUSED`, hiển thị `Connection refused`. Tuy nhiên:

- Nhiều systems/firewalls có thể DROP trước khi kernel quyết định no-listener.
- Một LB/NAT/proxy có thể active-reset mà request chưa đến backend.
- Một listening socket có thể reject/close vì policy, overload, shutdown hoặc reset trong các giai đoạn khác.
- Vài security devices có thể synthesize RST với source IP giả backend.

**Vì vậy:** RST là bằng chứng *một thành phần từ chối/reset kết nối*, **không tự chứng minh** process không listen.

### 2.4. RST khi connect khác RST sau kết nối

| Thời điểm | Ví dụ | Điều cần kiểm |
|---|---|---|
| RST ngay sau SYN, chưa có SYN/ACK | Connect refused hoặc active reject | Server listener, firewall REJECT, LB/NAT |
| RST sau SYN/SYN-ACK/ACK | Connection reset khi đã established | Application close, proxy idle reset, TLS/HTTP failure, policy |
| RST trong lúc truyền response | Midstream abort | Sender identity, seq/ACK, app/proxy logs |
| RST sau idle lâu | Expired keepalive/conntrack/LB idle | Connection pool lifetime, NAT state, stale socket |

Không gom các lỗi này vào chung nguyên nhân “port closed”.

### 2.5. Không phản hồi: timeout không đồng nghĩa firewall

Client phát SYN một hoặc nhiều lần, không thấy SYN/ACK/RST/ICMP thích hợp, đến hạn thì trả connect timeout. Các nguyên nhân có thể là:

- Firewall DROP trên client OUTPUT, transit/router FORWARD, host INPUT hoặc eBPF/CNI.
- Route sai/blackhole, mất ARP/IPv6 ND, incorrect tunnel/VPN, unreachable subnet.
- SYN đến backend nhưng SYN/ACK không quay lại do asymmetric route, NACL, stateful conntrack.
- Backend không hoạt động hoặc interface unreachable.
- LB blackhole/missing target, SNAT exhaustion hoặc wrong destination after NAT.
- Capture bị filter sai/đặt nhầm namespace; thực tế có response.
- SYN backlog/resource exhaustion hoặc middlebox policy không tạo response theo kỳ vọng.

Không lấy `timeout=2s` từ `nc` làm phép đo chính xác thời gian SYN retransmission của OS. Tool-level timeout có thể cắt sớm quá trình TCP connect.

## 3. DROP và REJECT: firewall có thể tạo cả timeout lẫn refused

### 3.1. DROP: không phát trả lời theo rule

```text
Client                        Firewall                  Server
  SYN ------------------------> [DROP]
  SYN retransmit -------------> [DROP]
  ... hết connect timeout
```

Nếu DROP ở router trước server, server capture không thấy SYN. Nếu DROP ở host INPUT chain, **host capture ingress có thể vẫn thấy SYN** vì packet capture xảy ra trước hoặc tại các hook khác rule filtering. Muốn kết luận phải biết capture point và Linux netfilter/eBPF ordering.

### 3.2. REJECT: chủ động gửi lỗi

```text
Client                        Firewall                  Server
  SYN ------------------------> [REJECT tcp-reset]
  RST,ACK <-------------------- [firewall-generated]
  client: Connection refused
```

Một firewall cũng có thể REJECT bằng ICMP administratively prohibited/port unreachable theo policy, khiến client nhận thông báo khác nhau (network/host unreachable, permission denied hoặc connect error tùy stack). **Không suy firewall kiểu gì chỉ từ error string**.

### 3.3. Stateful vs stateless

- Stateful firewall dùng connection tracking có thể cho phép reply traffic theo state `ESTABLISHED/RELATED`, nhưng vẫn có thể drop SYN hoặc invalid flows.
- Stateless ACL thường cần explicit rules **cả hai chiều**, bao gồm ephemeral response ports.
- Host-level INPUT, OUTPUT và router FORWARD chain áp trên các đường khác nhau.
- Cloud security controls có semantics khác nhau: Security Group, NACL, NSG, VPC firewall, Kubernetes NetworkPolicy, WAF và service mesh authorization không thể xem là một thứ.

Một `ACCEPT` trong flow log thường có nghĩa **policy tại điểm đo cho phép flow theo semantics của nguồn**, không chứng minh TCP handshake hay HTTP đã hoàn thành.

### 3.4. Tại sao scan chỉ đưa ra phân loại quan sát

Các công cụ scan có thể dùng các nhãn như `open`, `closed`, `filtered`, `open|filtered` theo packet patterns. Đây là **đánh giá ở một điểm đo và một thời điểm**, không phải danh sách chắc chắn process/service/firewall rules. Một source có thể bị rate limit, SYN cookies, IPS, reverse path filtering hoặc DDoS mitigation tạo phản ứng khác.

## 4. Sơ đồ điều tra theo điểm quan sát

```mermaid
flowchart LR
  A["Client process<br/>curl/nc + logs"] --> B["Client kernel<br/>SYN, route, OUTPUT"]
  B --> C["Network path<br/>ACL/LB/NAT/router/VPN"]
  C --> D["Server ingress<br/>PCAP before filtering?"]
  D --> E["Host firewall/CNI<br/>INPUT/eBPF"]
  E --> F["TCP listener<br/>IP:port/netns/PID"]
  F --> G["TLS / HTTP / gRPC handler"]
  B -. "Capture A" .-> L["Correlate time<br/>tuple + sequence"]
  D -. "Capture B" .-> L
  F -. "ss / process logs" .-> L
  C -. "flow/policy logs" .-> L
```

Các **điểm đầu và cuối** phải đủ gần trong cùng incident window; việc capture phía server sau khi lỗi đã chấm dứt không phản bác việc SYN trước đó bị firewall chặn. Trước khi ghép PCAP, chuẩn hóa UTC/clock offset và xác minh NAT/Proxy đã đổi tuple hay chưa.

## 5. Preflight an toàn trước khi thử kết nối

### 5.1. Ghi rõ mục tiêu kiểm tra

Ví dụ bài thực hành sử dụng các địa chỉ tài liệu:

```text
Hostname                : api.example.test
Resolved A               : 198.51.100.20
Resolved AAAA            : 2001:db8::20
Expected TCP port        : 8443
Client location          : VM-a / subnet-client / zone-a
Server location          : VM-b / subnet-backend / zone-b
Test protocol            : HTTPS/TCP (không phải UDP)
Expected app endpoint    : GET /healthz (read-only)
UTC time window          : 2026-12-08T02:10:00Z..02:12:00Z
Request / trace ID       : req-lab-03 (nếu tầng HTTP đã vào)
Firewall change authority: KHÔNG có cho điều tra đọc
```

Địa chỉ `198.51.100.0/24` và `2001:db8::/32` là dải tài liệu, không phải endpoints production thực. Chỉ thử hostname/IP và số lượt được chủ sở hữu phê duyệt; không quét dải cổng hoặc gửi traffic vượt giới hạn hệ thống.

### 5.2. Các câu hỏi cần chốt

1. Đã xác minh **DNS A/AAAA và IP thực** cho client có lỗi?
2. Có proxy, VPN, LB, service mesh, NAT hoặc port forwarding không?
3. Cổng `8443` có phải **TCP**, không phải UDP/QUIC?
4. Test từ **đúng client network, namespace, identity và IP family**?
5. Đang điều tra lần lỗi hiện tại hay log của thời điểm trước deploy?
6. Có quyền xem process/listener, firewall và packet metadata không?
7. Có dữ liệu nhạy cảm trong URL/log/capture cần redaction không?
8. Những health checks/probes nào có thể tạo kết quả khác traffic thật?

### 5.3. Nguyên tắc một thay đổi ở mỗi phép thử

Một phép test `curl --resolve` cố ý bỏ qua DNS trong request thử; kết quả giúp so **đường tới VIP đã biết**, không chứng minh DNS production. Một test từ bastion bypass WAF khác đường khách hàng, không chứng minh client path khỏe. Không kết luận mọi cohorts từ một successful connect.

## 6. Client-side tests: đọc kết quả mà không suy quá mức

### 6.1. Linux/macOS: TCP connect test

```bash
# Chỉ tới host:port đã được owner cho phép.
nc -vz -w 2 198.51.100.20 8443

# Khi không có nc, curl tới HTTPS endpoint thật:
curl -v --connect-timeout 2 --max-time 5 \
  --noproxy '*' https://api.example.test:8443/healthz
```

`nc` có các biến thể OpenBSD/netcat-traditional/Nmap ncat nên flag/exit code/messages khác; `-w 2` có thể giới hạn thời gian ứng dụng, không phải OS TCP retry schedule. `nc -z` không gửi HTTP, chỉ kiểm TCP connect. `curl` cố gắng TLS và HTTP nếu TCP connect thành công; một lỗi chứng chỉ **khác** connect refused.

### 6.2. Ép IP nhưng giữ HTTP Host và TLS SNI

```bash
curl -v --connect-timeout 2 --max-time 5 --noproxy '*' \
  --resolve api.example.test:8443:198.51.100.20 \
  https://api.example.test:8443/healthz
```

`--resolve` làm curl dùng IP chỉ định cho hostname/port đó và vẫn giữ URL hostname cho SNI/Host; đây là phép thử chẩn đoán **có ý thức bypass DNS**. Không dùng `curl https://198.51.100.20 -H 'Host: api.example.test'` như tương đương tuyệt đối vì SNI/cert identity có thể khác.

### 6.3. Phân biệt các kết quả thường gặp

| Client thấy | Tầng đã đi đến | Bước tiếp theo |
|---|---|---|
| `Connection refused` ngay khi connect | TCP connect bị từ chối/reset, có thể RST | Capture SYN/RST hai phía; ss listener; REJECT rules |
| `Connection timed out` | Không thấy connect completion trước deadline | SYN/SYN-ACK/ICMP ở client/server, forward/return policy |
| `No route to host / Network unreachable` | Có thể local route/neighbor hoặc ICMP error | `ip route get`, neighbor table, ICMP/routing |
| `SSL certificate problem` | TCP thường đã nối tới TLS endpoint | SNI, cert chain, trust, hostname; không sửa firewall bừa |
| HTTP `404`/`403`/`503` | Có HTTP response từ một thành phần | L7 route/WAF/proxy/app logs, source status |
| gRPC `UNAVAILABLE` | Một RPC báo lỗi theo gRPC | gRPC status/trailers, stream/proxy/backend logs |

**Refused không chứng minh không listener; timeout không chứng minh firewall chặn.** Đây là hai tình huống cần điều tra, không phải bản án root cause.

### 6.4. Kiểm DNS và IP family

```bash
dig +short A api.example.test
dig +short AAAA api.example.test

# Chỉ khi cả hai đường có endpoint và phép thử được phép.
curl -4 -v --connect-timeout 2 --max-time 5 \
  --noproxy '*' https://api.example.test:8443/healthz
curl -6 -v --connect-timeout 2 --max-time 5 \
  --noproxy '*' https://api.example.test:8443/healthz
```

Nếu IPv4 refused còn IPv6 timeout, có thể là hai đích khác nhau với chính sách và listener khác. Không tổng quát từ IPv4 sang IPv6; không tắt IPv6 trên production chỉ vì một phép test thất bại.

## 7. Server-side: xác định listener đúng IP, port và namespace

### 7.1. `ss`: trạng thái socket thực ở Linux

```bash
# Read-only: chạy đúng VM/container/namespace nhận lưu lượng.
ss -lnt
ss -lntp
ss -lnt '( sport = :8443 )'
ss -lnpt '( sport = :8443 )'

# Nếu cần kiểm một kết nối đã được thiết lập:
ss -tn '( sport = :8443 or dport = :8443 )'
```

`-l` = listening, `-n` = không resolve tên, `-t` = TCP, `-p` = process/PID (có thể thiếu nếu không có permission). `ss` hiển thị trạng thái **ở namespace nơi chạy lệnh**; host có thể không thấy listener trong Pod hoặc container network namespace. `ss` không tự đo firewall allow/deny.

Ví dụ output minh họa:

```text
State  Recv-Q Send-Q Local Address:Port Peer Address:Port Process
LISTEN 0      128    127.0.0.1:8443      0.0.0.0:*     users:(("java",pid=1412,fd=91))
```

Trong ví dụ này JVM chỉ listen loopback IPv4; client từ máy khác tới `10.20.0.8:8443` có thể nhận RST/no listener (nếu không có proxy/NAT/firewall chặn trước). **Sửa bind address hoặc service publishing** mới là hướng phù hợp, không tự mở SG toàn subnet. Nhưng cần xác nhận server có nhiều IP/namespace, systemd socket activation hoặc sidecar đang listen chặng khác.

### 7.2. Hiểu wildcard address

```text
0.0.0.0:8443      TCP IPv4 wildcard listener trong netns
127.0.0.1:8443    TCP IPv4 loopback only
10.20.0.8:8443    TCP IPv4 bound tới address cụ thể
[::]:8443         TCP IPv6 wildcard; IPv4-mapped tùy IPV6_V6ONLY
[::1]:8443        TCP IPv6 loopback only
```

Trạng thái `LISTEN` phải được đối chiếu **với local destination IP sau DNAT**. Nếu packet tới `10.20.0.8:8443` nhưng server listen `127.0.0.1:8443`, ứng dụng không nhận kết nối trực tiếp. Tuy nhiên L7 proxy có thể kết nối tới loopback từ cùng namespace rồi đáp ứng client, nên phải biết topology.

### 7.3. Process có chạy không đồng nghĩa port đang listen

```bash
# Read-only, nhưng process command line có thể chứa secrets.
ps -ef | grep '[j]ava'
ss -lntp
```

Process Java chạy có thể chưa bind port do config, đang shutdown, chỉ dùng Unix domain socket, hoặc exception `Address already in use`. Một port có listener chưa chắc đúng service: PID/process name/cgroup/container identity cần xác minh; có thể proxy giữ port đó.

### 7.4. Port đã được bind nhưng sai protocol

`ss -lntu` liệt kê TCP/UDP listeners trên Linux; một UDP socket port 8443 **không phục vụ TCP SYN**. Kiểm application protocol trong configs và tests: DNS UDP/53 khác DNS TCP/53; HTTP/3 dùng UDP/443, HTTPS thông thường TCP/443.

### 7.5. Systemd socket activation và proxy

Một `.socket` unit có thể listen thay ứng dụng, sau đó chuyển file descriptor khi có kết nối; nhìn PID listener chưa đủ kết luận service request handler đã sẵn sàng. Một reverse proxy có thể listen `0.0.0.0:8443` trong khi Java app listen `127.0.0.1:8080`. Phải phân biệt **frontend port** và **upstream port**.

### 7.6. Nếu không thấy listener trong snapshot

Một snapshot `ss` lúc 02:12 không chứng minh port đã không listen lúc lỗi 02:10; process có thể restart. Dùng deployment/restart logs, systemd/app startup events, LB health transitions và packet data **cùng time window**. Không restart app chỉ để “xem có listen lại không” trước khi giữ bằng chứng.

## 8. Packet capture: xác định ai phát RST và SYN đi tới đâu

### 8.1. Một lần test, hai điểm bắt gói

Tại client VM/container và backend VM/container, nếu có quyền:

```bash
# Client: đặt IP/port thật theo actual endpoint.
tcpdump -ni eth0 -p -s 128 -c 60 \
  'host 198.51.100.20 and tcp port 8443'

# Server: dùng source/destination tuple đúng ở phía backend
# (khác client tuple nếu có NAT/proxy/LB).
tcpdump -ni eth0 -p -s 128 -c 60 \
  'tcp port 8443'
```

`tcpdump` cần quyền capture và có thể chứa metadata nhạy cảm. `-c 60` giới hạn số packet, **không giới hạn thời gian nếu không có packet**; dừng thủ công sau phép thử. `-s 128` vẫn có thể chứa IP, TLS SNI hoặc payload bytes, không coi là đã ẩn mọi dữ liệu. Đặt đúng interface/netns và kiểm packet drops.

### 8.2. Chuỗi SYN/RST điển hình khi không listener

```text
02:10:04.100000 IP 10.10.1.15.51234 > 10.20.1.25.8443: Flags [S], seq 100
02:10:04.101200 IP 10.20.1.25.8443 > 10.10.1.15.51234: Flags [R.], ack 101
```

Mẫu phù hợp **no listening socket hoặc active TCP reject**. Nếu server capture trên đúng ingress thấy SYN và đúng kernel gửi RST, `ss` tại cùng time chỉ rõ không listener, firewall counters không có REJECT phù hợp, có thể nâng độ tin nguyên nhân no listener. Nếu RST không thấy ở server capture nhưng xuất hiện ở client, nghi middlebox/LB/firewall inject RST trên đường.

### 8.3. Chuỗi SYN retransmit khi không có phản hồi

```text
02:10:04.100000 Client -> Server SYN seq=100
02:10:05.120000 Client -> Server SYN seq=100 (retransmit)
02:10:07.160000 Client -> Server SYN seq=100 (retransmit)
... timeout ứng dụng (mô phỏng)
```

Khoảng retransmit ở ví dụ chỉ để minh họa, phụ thuộc TCP implementation, kernel policy và tool timeout. Nếu server capture thấy SYN nhưng **không thấy SYN/ACK hoặc RST rời server**, nghi host INPUT filtering, rp_filter, local networking hoặc endpoint state. Nếu server **không thấy SYN**, nghi upstream filtering/route/NAT, nhưng phải xác minh capture coverage.

### 8.4. Chuỗi TCP thành công nhưng HTTP/TLS lỗi

```text
Client -> Server SYN
Server -> Client SYN,ACK
Client -> Server ACK
Client -> Server TLS ClientHello
Server -> Client TLS Alert hoặc handshake packets
```

Nếu đã có SYN/SYN-ACK/ACK, **không kết luận port không listen tại thời điểm đó**. TLS cert mismatch, SNI, ALPN hoặc mTLS xảy ra sau TCP connect; HTTP 403/404/503 cũng xảy ra sau transport. Đừng sửa INPUT firewall để chữa cert SAN mismatch nếu TCP listener đã nhận.

### 8.5. Tìm RST bằng tshark

```bash
tshark -r /secure/incident/client.pcap \
  -Y 'tcp.flags.reset == 1 or tcp.flags.syn == 1' \
  -T fields -e frame.time_epoch -e ip.src -e tcp.srcport \
  -e ip.dst -e tcp.dstport -e tcp.flags -e tcp.stream

tshark -r /secure/incident/client.pcap -q -z conv,tcp
```

`-Y` là **display filter**, khác capture filter BPF trong `tcpdump`. Với IPv6, fields IP là `ipv6.src`/`ipv6.dst`. `tcp.stream` chỉ là index trong một file PCAP, **không** phải connection ID xuyên các captures.

### 8.6. Nhận diện RST của firewall: điều gì có thể và không thể

Một RST có source IP backend không chắc do kernel backend: một middlebox có thể inject RST với địa chỉ đó. IP TTL, TCP option, IP ID, window size, MAC source trên cùng broadcast segment có thể là **dấu hiệu tương quan**, nhưng có NAT/overlay/synthetic packets; không phải chữ ký định danh tuyệt đối. Cần server-side capture, firewall `REJECT` counters/logs và path mapping.

### 8.7. Giới hạn quan sát trên máy chủ

PCAP tại interface host thường ghi packet trước một số netfilter hooks; một SYN vào host dù bị INPUT DROP có thể **vẫn thấy trong tcpdump**, trong khi application không thấy. Ngược lại XDP/TC/eBPF hoặc hardware offload có thể drop **trước** khi capture ở điểm đặt. Mô tả chính xác “packet được thấy tại điểm X” thay vì “packet chắc đã tới socket”.

## 9. Bảng chứng cứ so sánh ba trạng thái cốt lõi

| Quan sát đồng thời | Không listener, không chặn | Firewall DROP | Firewall REJECT bằng TCP reset |
|---|---|---|---|
| Client TCP connect | Thường `ECONNREFUSED` | Thường timeout | Thường `ECONNREFUSED` |
| Client PCAP | SYN rồi RST,ACK | SYN retries, không response | SYN rồi RST,ACK |
| Server ingress PCAP nếu filtering tại host | SYN vào và RST ra | Có thể thấy SYN vào, không thấy reply | Có thể thấy SYN và RST do firewall |
| `ss -lnt` | Không listener phù hợp | Có hoặc không listener; chưa quyết định | Có hoặc không listener |
| Firewall counter | Không có rule DROP/REJECT match (nếu quan sát đủ) | Counter/log DROP match flow | Counter/log REJECT match flow |
| Server application logs | Thường không có HTTP request | Thường không có HTTP request | Thường không có HTTP request |
| Hướng xử lý | Kiểm process/bind/port/namespace | Tìm đúng policy/hook/return path | Kiểm policy reject và mục tiêu an ninh |

**Điểm quan trọng:** bảng mô tả **trường hợp cấu hình đơn giản ở đúng host**. Nếu firewall DROP ở router trước server, server không thấy SYN. Nếu reverse proxy/NAT tạo RST, server không có cơ hội phản hồi. Nếu firewall REJECT bằng ICMP, client có thể không nhận `Connection refused`. Không chọn root cause từ một ô duy nhất.

## 10. Thu hẹp điểm đầu tiên thất bại bằng hai capture và log

### 10.1. Ma trận client/server SYN

| Client thấy | Server ingress thấy | Server reply thấy | Hướng điều tra |
|---|---|---|---|
| Không có SYN rời client | Không SYN | Không | Client app/connect call, OUTPUT, route/neighbor, capture point |
| SYN rời client | Không SYN | Không | Transit DROP, route, NAT/LB selection, server ingress interface/capture coverage |
| SYN rời client | SYN vào | Không | Host firewall INPUT/XDP, rp_filter, local transport/namespace state |
| SYN rời client | SYN vào | RST rời server | Listener mismatch hoặc host REJECT; kiểm `ss`/rule counters |
| SYN rời client | SYN vào | SYN/ACK rời server | Return path bị chặn nếu client không nhận; kiểm ACL/NAT/conntrack |
| SYN rời client | SYN vào | SYN/ACK tới client | TCP handshake bình thường; chuyển sang TLS/HTTP nếu vẫn lỗi |

Các câu trong bảng chỉ đúng khi **đúng cùng flow/attempt và thời gian**. Nếu client dùng egress NAT thì source IP/port tại server có thể khác; không ghép chỉ bằng timestamp.

### 10.2. Ba điểm đo giúp phân biệt firewall phía trước và phía sau

```text
Capture A: client after transport send
Capture B: router/firewall ingress (nếu được cấp quyền)
Capture C: backend ingress

A thấy SYN, B thấy SYN, C không:
  nghi firewall B/path B->C, kiểm policy/route/NAT.

A thấy SYN, B không thấy:
  nghi A->B path hoặc capture metadata sai.

C thấy SYN, C không thấy RST/SYN-ACK:
  nghi host filtering hoặc local stack behavior.

C thấy SYN/ACK rời, A không thấy:
  nghi return path hoặc stateful middlebox.
```

Một thiết bị managed cloud/LB có thể không cho packet capture tại B; dùng VPC/VNet Flow Logs, LB access/connection logs, firewall logs và metrics tương ứng, ghi rõ giới hạn.

### 10.3. Capture timestamps và NAT mapping

Nếu `A` và `C` ở hai hosts có clock offset, không trừ timestamp để kết luận packet di chuyển ngược thời gian. Dùng UTC, time-source metadata/uncertainty và TCP sequence/flags với NAT tuples. Một flow có thể đổi 5-tuple ở L4 SNAT hoặc bị L7 proxy terminate rồi mở **socket mới với sequence numbers khác**; cần proxy connection/request IDs khi nối hai legs.

### 10.4. Khi chỉ được xem một phía

Với client-only PCAP RST, kết luận đúng nhất là **“Kết nối bị từ chối bằng reset tại hoặc trên đường đến endpoint”**. Từ đó yêu cầu read-only `ss` của backend và firewall logs để phân biệt no-listener với REJECT. Đừng gửi báo cáo “đã xác nhận backend không listen” nếu chưa có bằng chứng backend.

## 11. Linux firewall: đọc policy đúng hook, không vô hiệu bảo vệ

### 11.1. nftables read-only

```bash
# Chỉ đọc trạng thái hiện tại; quyền có thể cần root.
sudo nft list ruleset
sudo nft -a list ruleset

# Đọc counters trong rules nếu có:
sudo nft list tables
```

`nft list ruleset` phản ánh **rules tại thời điểm đọc**, không chứng minh rule đó được áp dụng trong incident 30 phút trước nếu deployment thay đổi. Dùng rule IDs/handles, config revision, change events và logs ở cùng timestamp để suy nguyên nhân.

### 11.2. iptables, backend mode và firewalld/ufw

```bash
# Chỉ đọc, nếu host thực dùng iptables-style compatibility.
sudo iptables -S
sudo iptables -vnL INPUT --line-numbers
sudo iptables -vnL OUTPUT --line-numbers
sudo iptables -vnL FORWARD --line-numbers
sudo ip6tables -S

# Chỉ đọc, nếu service firewalld được cài và quản lý:
sudo firewall-cmd --state
sudo firewall-cmd --list-all

# Chỉ đọc, nếu ufw quản lý firewall:
sudo ufw status verbose
```

Linux có thể dùng `iptables-nft`, `iptables-legacy`, nftables native, firewalld, ufw, eBPF/XDP/TC hoặc các lớp chồng nhau. Một output `iptables -S` rỗng **không chứng minh không có firewall**. `firewall-cmd --list-all` chỉ zone được chọn; kiểm zone/interface binding và effective rules phù hợp.

### 11.3. INPUT, OUTPUT và FORWARD

- `INPUT`: traffic routed tới local socket của host/netns (theo datapath iptables/nft).
- `OUTPUT`: traffic được phát từ local process.
- `FORWARD`: traffic được router/bridge chuyển qua host mà không nhắm local socket ở lớp IP.
- `PREROUTING`/`POSTROUTING` có thể áp DNAT/SNAT, ảnh hưởng địa chỉ/cổng trước/ sau filter.
- eBPF hooks và cloud/virtual network policy có thể hoạt động ngoài chuỗi netfilter đơn giản.

Không sửa INPUT policy trên backend nếu packet thực bị router FORWARD DROP ở giữa. Không kết luận `FORWARD` không liên quan chỉ vì client và server cùng trên một node—container networking thường đi qua bridge/routing.

### 11.4. Firewall counters: chứng cứ đúng phạm vi

Nếu một rule `drop tcp dport 8443 ip saddr 10.10.1.15` tăng counter sau mỗi synthetic probe trong lab, đó là **bằng chứng tương quan mạnh**. Nhưng counter aggregate có thể tăng do traffic khác, bị reset khi reload hoặc ghi đè bởi earlier matching rule. Đối chiếu source/dest/port/chain/priority và time window.

### 11.5. Không sử dụng “tắt firewall rồi thử” làm bước mặc định

Những thao tác như `systemctl stop firewalld`, `ufw disable`, `iptables -F`, `nft flush ruleset`, disable cloud SG/NetworkPolicy hoặc mở `0.0.0.0/0` là **thay đổi trạng thái** có blast radius và tạo security gap. Trong production, chỉ lập đề xuất thay đổi **một rule hẹp** sau khi có authority, rollback và negative test.

## 12. Routing, next hop và return path: firewall không phải lời giải duy nhất

### 12.1. Khi SYN chưa rời được client

```bash
# Read-only ở đúng client namespace.
ip -br address
ip route show
ip rule show
ip route get 198.51.100.20
ip neigh show

# Nếu client dùng IPv6:
ip -6 route show
ip -6 route get 2001:db8::20
ip -6 neigh show
```

`ip route get` cho kết quả route lookup theo context/parameters được cung cấp; application có thể dùng policy marks, VRFs, source IP, namespace hoặc tunnel khác. Kết quả hiện tại không chứng minh route của một packet trong quá khứ. Nếu chưa resolve neighbor next hop, không có frame tới firewall downstream; firewall rule ở backend không phải chỗ ưu tiên sửa.

### 12.2. Một ICMP unreachable không nhất thiết do server

```text
Client SYN ---> Router R (route missing)
Client <---- ICMP destination unreachable (Router R)
```

Một tool có thể hiển thị `No route to host` dù client có default route, vì ICMP unreachable phát từ hop giữa. Cần xác định **source IP của ICMP** và route/time; không mặc định lỗi route nằm trên máy client.

### 12.3. Server nhận SYN nhưng client timeout: kiểm đường về

```text
A:10.10.1.15:51234 -> B:10.20.1.25:8443 SYN
B:10.20.1.25:8443 -> A:10.10.1.15:51234 SYN,ACK
                          ^
                  Return path có thể đổi
```

Backend có listener và gửi SYN/ACK, nhưng SYN/ACK qua một stateless ACL/route asymmetric path có thể bị drop. Trên client chỉ thấy SYN retransmission giống firewall inbound DROP, nhưng **điểm lỗi khác**.

**Phép kiểm:** PCAP hai phía và effective routes cho reply address/VRF, NAT state, asymmetric path, stateful firewall session logs. Không mở backend port 8443 lần nữa khi packet đã tới và reply đã rời.

### 12.4. Linux reverse path filtering (`rp_filter`)

Một server multihomed có thể drop packet nhận trên interface A nếu reverse-path route tới source không khớp policy của kernel ở mode strict. Đọc (không đổi) cấu hình nếu có quyền:

```bash
sysctl net.ipv4.conf.all.rp_filter
sysctl net.ipv4.conf.default.rp_filter
sysctl net.ipv4.conf.eth0.rp_filter
ip route get 10.10.1.15
```

Giá trị và hiệu lực có thể phụ thuộc interface config, namespace, kernel behavior và routing policy. Không đặt `rp_filter=0` trên production làm test; cần network owner xác nhận topology/security implications.

### 12.5. Khi client và server cùng L2

ARP incomplete, duplicate IP, switch port/VLAN hoặc virtual NIC policy có thể làm SYN không tới đích. Ping có thể không hoạt động do ICMP filtering dù TCP vẫn tốt. Kiểm `ip neigh`/ARP và capture ARP/ND có chọn lọc; không chạy broadcast ARP flood hoặc xóa cache toàn host để “refresh”.

## 13. NAT, port forwarding và conntrack: tuple ở mỗi hop khác nhau

### 13.1. Một flow có thể có ba địa chỉ đích

```text
Client C       : 10.10.1.15:51234 -> 198.51.100.80:8443
Public DNAT    : 10.10.1.15:51234 -> 10.20.1.25:8080
Backend socket : 10.20.1.25:8080
```

Nếu operator kiểm `ss -lnt '( sport = :8443 )'` tại backend và không thấy listener, **đó chưa phải bằng chứng backend không listen đúng cổng**: DNAT có thể chuyển 8443 → 8080. Cần biết actual backend destination **sau DNAT**, và phân biệt L7 reverse proxy (tạo kết nối mới) với L4 translation.

### 13.2. Source cũng có thể đổi

```text
Before SNAT: C 10.10.1.15:51234 -> B 10.20.1.25:8080
After SNAT : G 10.30.1.5:60022  -> B 10.20.1.25:8080
```

Backend firewall rule chỉ allow `10.10.1.15` có thể **không match** source thực `10.30.1.5` nếu SNAT xảy ra. Ngược lại, source IP preservation tùy load balancer/product/mode, không áp một mặc định cho mọi cloud.

### 13.3. Port mapping hiện tại không chứng minh mapping lúc incident

Connection tracking có lifetime/expiry, ephemeral ports reuse. Một `conntrack` snapshot lúc 10:00 không chứng minh flow dùng cùng tuple lúc 09:10. Khi có quyền và lệnh cài đặt sẵn:

```bash
# READ-ONLY nhưng có thể trả nhiều dữ liệu nhạy cảm/khối lượng lớn:
sudo conntrack -L -p tcp --dport 8080
sudo conntrack -S
```

Không chạy `conntrack -F`/`-D` để chẩn đoán; có thể phá toàn bộ established connections. Nếu host không dùng netfilter conntrack (eBPF datapath/managed NAT), số liệu này không đầy đủ.

### 13.4. SNAT exhaustion có thể giống backend DROP

Nếu egress NAT không cấp được source port, client thấy connect timeout hoặc failure, backend không thấy SYN. Nhưng backend security rule không phải thủ phạm. Kiểm NAT port allocation failures, new connection rate, per-destination limits, chosen egress path và cloud NAT logs đúng thời gian. Đừng tăng retries để “vượt qua firewall” khi NAT đã cạn.

### 13.5. Kết luận phù hợp khi thiếu NAT telemetry

Nếu client thấy SYN tới VIP và backend không thấy SYN nhưng không có NAT/LB access/flow logs, chỉ xác định được **gói chưa được quan sát tại backend**. Cần thêm điểm đo/tracing; không tự gán cloud security group là nguyên nhân.

## 14. Docker/container networking: host listener khác container listener

### 14.1. Published port và container port là hai đối tượng

```text
Client -> Docker host 198.51.100.20:8443
             |
       published port / DNAT / docker-proxy
             |
      container 172.18.0.3:8080
             |
      application socket 0.0.0.0:8080 (inside container netns)
```

Nếu container app chỉ listen `127.0.0.1:8080` **bên trong container**, port publication thông thường tới container IP có thể không tới được loopback listener. Nếu app listen `0.0.0.0:8080` trong container nhưng host port `8443` chưa publish, client tới host:8443 có thể refused/timeout tùy host firewall.

### 14.2. Read-only inventory

```bash
# Chỉ xem containers được cấp quyền; Docker API quyền có thể cao.
docker ps
docker port example-app
docker inspect --format '{{json .NetworkSettings.Ports}}' example-app
docker exec example-app ss -lnt
```

`docker exec` là thao tác thực thi lệnh **trong container**, dù `ss` read-only; cần quyền, có thể không có `ss` trong image tối giản và không nên cài package/debug container lên production mà chưa duyệt. Nếu Docker API/socket cho phép thực thi có quyền cao, bảo vệ thông tin và credentials.

### 14.3. Ba phép đối chiếu không được bỏ qua

1. Có listener ở **container IP:8080** hay chỉ loopback?
2. Docker đang publish host `8443` tới đúng container `8080/tcp` hay chỉ `8080/udp`?
3. Host firewall/NAT/DOCKER-USER (hoặc nft backend), forwarding, bridge và cloud firewall có cho source client vào không?

Không tự tắt Docker isolation/network policy để test. Một `curl localhost:8443` trên Docker host thành công **không chứng minh** remote client path, vì local routing/hairpin và firewall hooks có thể khác.

### 14.4. Host networking và rootless Docker

Trong `--network host`, app listener có thể thuộc host netns; rootless Docker/Podman dùng user-space networking và forwarding khác bridge rootful. Không áp nguyên mô hình iptables DNAT vào mọi container runtime. Đọc mode thực và kiểm socket namespace.

## 15. Kubernetes: Service IP, EndpointSlice và NetworkPolicy

### 15.1. Một request Pod→Service có nhiều bước

```text
Client Pod
  -> Service DNS (checkout.shop.svc.cluster.local)
  -> ClusterIP:8443
  -> Service translation (kube-proxy/eBPF)
  -> EndpointSlice backend Pod IP:8080
  -> CNI policies (egress/ingress)
  -> application listener inside Pod netns
```

Có thể `ClusterIP:8443` không có process `ss -lnt` nào bind trong node host, vì Service VIP được thực hiện bằng dataplane translation chứ không phải local TCP application listener. Do đó **“ss không thấy ClusterIP port → no listener” là sai**.

### 15.2. Read-only kubectl

```bash
# Ví dụ namespace và service đã được owner xác nhận.
kubectl -n shop get svc checkout -o wide
kubectl -n shop describe svc checkout
kubectl -n shop get endpointslices \
  -l kubernetes.io/service-name=checkout -o wide
kubectl -n shop get pods -l app=checkout -o wide
kubectl -n shop get networkpolicy
kubectl -n shop describe networkpolicy
```

Lệnh `kubectl describe networkpolicy` trong một số phiên bản yêu cầu resource name hoặc `--all`/`--all-namespaces` tùy CLI; nếu lỗi usage, dùng `kubectl -n shop get networkpolicy -o yaml` theo quyền. Kết quả YAML có selectors/service annotations/IPs: chỉ chia sẻ phần cần, không dump secrets/tokens.

### 15.3. Service có endpoints khác Pod có listener

Một Pod Ready không đảm bảo application listen trên `containerPort` được cấu hình; trường `containerPort` là metadata, không tự mở socket. Một Service `targetPort` sai có thể chuyển vào **port không listener** và nhận RST hoặc bị proxy reset. Một Pod không nằm trong EndpointSlice có thể do selector/readiness, nhưng không nhất thiết firewall đang chặn.

**Quy trình:** `Service.port` → `targetPort` → EndpointSlice addresses/ports → target Pod IP/netns → `ss -lnt` → policy → packet path.

### 15.4. NetworkPolicy: deny theo Pod selectors, namespace và hướng

Kubernetes NetworkPolicy là cấu hình mức Kubernetes, **khả năng enforcement phụ thuộc CNI/plugin**. Với một Pod bị egress isolation, connect có thể timeout dù backend listen. Với target Pod ingress isolation, client có thể thấy timeout và server host capture có thể vẫn nhìn traffic trước CNI drop.

- Đối chiếu namespace selectors, Pod labels, protocol/port, ingress và egress.
- Kiểm effective policies và CNI flow logs/drops, không chỉ YAML một rule.
- Nếu có mesh, authz/mTLS có thể reject ở L7 dù NetworkPolicy allow.
- Không xóa mọi NetworkPolicy để làm `nc` thành công; dùng synthetic test dưới quyền security owner, scope đúng source/destination.

### 15.5. Pod DNS/Service routing khác direct Pod IP

`curl` vào Pod IP có thể thành công nhưng vào Service ClusterIP fail do kube-proxy/eBPF, EndpointSlice hoặc trafficPolicy; ngược lại direct Pod IP fail nhưng Service route được qua backend khác. Cần **test đúng đường user đi qua**, không thay direct test cho end-to-end evidence.

### 15.6. Sidecar/mesh làm lớp kết nối tăng

Istio/Envoy/Linkerd/ambient mesh có thể intercept traffic; application listener `127.0.0.1:8080` sau sidecar không tương đương trực tiếp remote TCP listener, và Envoy có upstream connection riêng. `curl` tới Service có thể nhận Envoy-generated 503 dù TCP frontend established. Trước khi sửa NetworkPolicy, kiểm proxy route/upstream reset reason, mTLS identity và xDS state.

## 16. Load balancer/reverse proxy: RST có thể không từ backend

### 16.1. L4 và L7 khác nhau

- L4 LB/passthrough/forwarding có thể chọn backend theo flow, có hoặc không SNAT/source preservation tùy product.
- L7 proxy **chấm dứt** frontend TCP/TLS và tạo upstream TCP/TLS khác; một client SYN/ACK từ LB chứng minh LB listener, không chứng minh Java backend listen.
- WAF/HTTP ingress có thể trả 403/404/503 sau khi TCP/TLS hoàn tất, không phải firewall packet DROP.

### 16.2. Khi client connect frontend thành công nhưng service lỗi

```text
Client --TCP OK--> L7 Gateway --TCP refused--> Backend
                    |
                    +--> HTTP 502/503 to Client
```

Client không thấy `Connection refused`; thay vào đó có HTTP response từ gateway. Trong gateway log có thể có upstream `connect() failed (111: Connection refused)`. **Hai logs mô tả hai chặng khác nhau**; không báo “client port 443 không listener”.

### 16.3. LB health là một phép thử có cấu hình

Healthy TCP check có thể xanh dù HTTPS hostname mismatch; HTTP `/ready` có thể 200 khi API thất bại. Unhealthy có thể do health probe source bị firewall chặn hoặc path/Host mismatch. Xác minh **actual listener/rule/target group** của request đang lỗi trước khi chỉnh threshold/port.

### 16.4. Fail-open, draining và connection reuse

Một số LB có fail-open/fallback khi không còn healthy targets, tùy sản phẩm; không nói “0 healthy = chắc không forward”. Rút target không luôn cắt mọi existing keepalive/HTTP/2/gRPC streams; draining có thể kéo dài. Các observed outcomes khác nhau trong window không chứng minh config propagation thất bại nếu không nhìn connection lifecycle.

### 16.5. Client RST ở public VIP không nói backend port gì

LB có thể chủ động reset vì listener disabled, connection limit, WAF/policy hoặc backend unavailable tùy implementation. So LB frontend TCP metrics/logs với backend connection logs/target health; không áp `ss -lnt` trên VM backend cho port public 443 khi upstream thực dùng 8080.

## 17. Cloud firewall: SG, NACL, NSG và VPC firewall

### 17.1. Kiến trúc áp policy

| Nền tảng | Ví dụ công cụ/policy | Cần kiểm |
|---|---|---|
| AWS | Security Groups, Network ACLs, VPC routes, NAT, ELB target health | Effective ENI/SG, NACL inbound/outbound/ephemeral ports, target source |
| Azure | NSG, UDR, Azure Firewall, Standard LB/App Gateway | Subnet/NIC effective rules, health probe source, return path |
| Google Cloud | VPC firewall policies/rules, routes, LB backend services | Target tags/service accounts, network tiers, health-check ranges |
| Kubernetes trên cloud | NetworkPolicy/CNI + cloud VPC policy | Đường Pod↔Pod, Node, Gateway và source after SNAT |

Không suy mọi policy đều đặt trên VM OS. Cloud SG/NACL deny có thể diễn ra trước khi backend host có cơ hội capture SYN; ngược lại kernel host firewall DROP xảy ra sau khi virtual NIC đã thấy traffic.

### 17.2. AWS: SG stateful vs NACL stateless

Một EC2 instance có SG allow inbound TCP/8443 nhưng subnet NACL egress không cho SYN/ACK trả về ephemeral port có thể dẫn đến client timeout dù server đã nhận SYN. Kiểm NACL đúng **direction, source/destination CIDR, protocol, port**; không chỉ đọc một inbound rule.

### 17.3. Azure: effective NSG rules và routing

NSG stateful theo flow semantics, nhưng UDR/NVA/Azure Firewall có thể chặn return path; VM local `ss` có listener nhưng client timeout. `Test-NetConnection` trên Windows VM chỉ cho biết path từ Windows VM, không tái tạo source/gateway identity của external client.

### 17.4. Google Cloud: health checker source và backend firewall

Health checker có source ranges/protocol/port theo LB type. Một backend có thể phục vụ direct SSH tunnel test nhưng bị LB health marked unhealthy vì source khác. Không mở toàn VPC; xác định health check ranges/tags và backend data traffic source theo đúng product.

### 17.5. Flow log ACCEPT/REJECT là gì?

Flow logs có thể sample/aggregate, ghi action tại policy hoặc flow collection point, không có đầy đủ TCP flags/timestamp per packet. `ACCEPT` không chứng minh SYN/ACK hay HTTP OK; `REJECT` cần ghép rule/tuple/timestamps và point. Không suy “cloud log không có flow” là firewall chắc không thấy packet nếu logging disabled/sampled hoặc chọn sai interface.

## 18. Windows: Test-NetConnection, listener và Defender Firewall

### 18.1. Client kiểm TCP connect

```powershell
# PowerShell trên client được phép thử đúng endpoint.
Test-NetConnection -ComputerName api.example.test -Port 8443 -InformationLevel Detailed

# Nếu phải tách IP family, kiểm A/AAAA và IP đích riêng.
Resolve-DnsName api.example.test -Type A
Resolve-DnsName api.example.test -Type AAAA
```

`TcpTestSucceeded: False` chỉ xác định kết nối thử không thành công; bản thân nó **không phân biệt** port closed với firewall DROP, routing hoặc proxy path lỗi. Ping/ICMP tests có thể bị chặn độc lập TCP.

### 18.2. Server kiểm listener và owning process

```powershell
# Read-only trên Windows server đích.
Get-NetTCPConnection -State Listen |
  Where-Object { $_.LocalPort -eq 8443 } |
  Select-Object LocalAddress,LocalPort,State,OwningProcess

# Lọc riêng port trên mọi trạng thái để đối chiếu.
Get-NetTCPConnection -LocalPort 8443 -ErrorAction SilentlyContinue

# Chỉ khi có đúng PID trong output:
Get-Process -Id 1234
```

Port 8443 có thể listen `127.0.0.1` hoặc `::1` chứ không phải IP của adapter. `Get-NetTCPConnection` không chứng minh firewall cho phép remote source hay LB path. PID có thể reuse sau restart; ghép timestamp/process start/service identity.

### 18.3. Kiểm firewall hiệu lực với quyền thích hợp

```powershell
# Đọc trạng thái các profiles, không disable.
Get-NetFirewallProfile |
  Select-Object Name,Enabled,DefaultInboundAction,DefaultOutboundAction

Get-NetFirewallRule -Enabled True -Direction Inbound |
  Select-Object -First 50 Name,DisplayName,Action,Profile

# Nếu rule cụ thể được xác định:
Get-NetFirewallRule -Name 'RULE_NAME' |
  Get-NetFirewallPortFilter

Get-NetFirewallRule -Name 'RULE_NAME' |
  Get-NetFirewallAddressFilter
```

Một rule Windows Defender Firewall cần xét **profile/domain/private/public, LocalAddress/RemoteAddress, protocol, port, interface, service/application constraints và precedence**, kể cả GPO/MDM quản lý. `Get-NetFirewallRule` + filter output không tự chứng minh rule match đúng flow; dùng event/WFP tracing đã được owner bật sẵn hoặc policy evaluation tool phù hợp.

### 18.4. Windows Event Logs và packet traces

Windows Filtering Platform logs, firewall logging, ETW/netsh trace hoặc packet capture có thể hỗ trợ định vị, nhưng bắt gói và thay audit settings có quyền/overhead và lưu thông tin nhạy cảm. Không kích hoạt trace system-wide hoặc thay firewall policy chỉ để có một phép thử. Nếu cần, operator có thẩm quyền thu **scoped trace trong maintenance window** và chia sẻ output đã được redaction.

### 18.5. Windows Firewall và remote observations

Windows Firewall và các thiết bị phía trước có thể chặn theo policy khác Linux nftables; không mặc định một profile luôn phát RST hay DROP. Khi có `Test-NetConnection False` và listener tồn tại, cần flow/capture/event logs để biết packet đến NIC/stack hay bị chặn ở transit.

## 19. IPv4/IPv6: cùng tên nhưng hai listener/policy khác nhau

### 19.1. `::` không luôn tương đương `0.0.0.0`

Ứng dụng listen `[::]:8443` có thể chấp nhận IPv4-mapped connections hoặc chỉ IPv6 tùy `IPV6_V6ONLY` và runtime. Ngược lại listen `0.0.0.0:8443` không phục vụ IPv6. Cần đọc effective binding bằng `ss -lnt` và thử trực tiếp từ đúng client IPv4/IPv6.

### 19.2. TCP reset/timeout trên IPv6

IPv6 không dùng ARP; dùng Neighbor Discovery/ICMPv6. Một TCP SYN tới `2001:db8::20` thiếu Neighbor Advertisement/route sẽ timeout hoặc unreachable ngay cả khi IPv4 tới `198.51.100.20` thành công. Chặn ICMPv6 Packet Too Big có thể làm TLS/large requests treo sau TCP handshake, không phải port closed.

```bash
ip -6 address show
ip -6 route get 2001:db8::20
ip -6 neigh show

# Test đúng IPv6 endpoint/port được phép:
curl -6 -v --connect-timeout 2 --max-time 5 \
  --noproxy '*' https://api.example.test:8443/healthz
```

### 19.3. Happy Eyeballs và fallback

Nhiều clients thử IPv6/IPv4 theo chiến lược Happy Eyeballs với thời gian staggered. User-visible success có thể che IPv6 path broken; `curl -4`/`curl -6` là tests khác nhau so với hành vi default. Khi điều tra, ghi **IP family thực của attempt** trong app/socket logs; không quy packet IPv6 lỗi cho một connection TCP IPv4 thành công.

## 20. UDP không có TCP SYN và TCP RST

### 20.1. Khác biệt căn bản

TCP `connect()` có handshake. UDP `sendto()` có thể gửi datagram không cần remote listener; không có SYN/SYN-ACK. Nếu UDP packet đến host mà không có process nhận, kernel thường có thể gửi **ICMP Port Unreachable** (nếu firewall cho phép và không bị rate limit). Firewall DROP khiến sender không nhận gì, nhưng **vắng ICMP không chứng minh** remote UDP port filtered vì ICMP có thể bị chặn/rate-limit và application không có phản hồi.

### 20.2. `nc -u -z` không tương đương TCP connect scan

Với UDP, `nc -u -z` hoặc tương tự chỉ gửi một hay vài probes theo implementation. Không thấy error/response không đủ kết luận “port open”. Cần application-level protocol exchange như DNS query/response, QUIC handshake, server-side socket/logs và packet capture, biết ICMP policy.

### 20.3. Khi phải kiểm UDP

- Định danh protocol: DNS UDP/53, NTP UDP/123, QUIC/HTTP3 UDP/443, custom UDP service.
- Gửi đúng **một ứng dụng probe hợp lệ** tới endpoint được phép; không phát random payload với kỳ vọng mọi server trả reply.
- So UDP datagram/ICMP response ở hai phía và đúng namespace.
- Đọc `ss -lnu` trên server, cloud/host firewall UDP rules và counters.
- Phân biệt UDP ICMP unreachable với TCP RST; không áp bảng TCP ở phần 9 trực tiếp cho UDP.

## 21. Lab cô lập: mục tiêu, tiền đề và quy tắc an toàn

### 21.1. Mô hình thực hành

Tạo hai Linux network namespaces trên **máy lab do người học sở hữu hoặc đã được cấp quyền**:

```text
lab-client (10.200.7.1/30)
    |
    | isolated veth pair (no external default route)
    |
lab-server (10.200.7.2/30)
    |
    +-- TCP 18080: ban đầu NO LISTENER
    +-- TCP 18080: Python HTTP server LISTEN
    +-- vẫn LISTEN nhưng nftables DROP
    +-- vẫn LISTEN nhưng nftables REJECT tcp-reset
```

`10.200.7.1` và `10.200.7.2` là private addresses tồn tại **trong namespace lab**. Không có kết nối mặc định ra Internet; không dùng port 18080 của production. Tình huống giúp kiểm ba kết quả bằng dữ liệu độc lập: trạng thái socket, TCP packets và rule firewall.

### 21.2. Điều kiện bắt buộc

- Linux lab VM/host có `iproute2/ip netns`, `ss`, `curl`, `tcpdump`, `nft` và `python3`; các công cụ phải được cài **trước** trong môi trường được phép.
- Quyền `CAP_NET_ADMIN`/root để tạo namespace/veth và rules, quyền capture (thường `CAP_NET_RAW` hoặc tương ứng) trong lab.
- Không chạy trên production host/chung namespace của app. Network namespace objects và nft table chỉ dành cho bài lab.
- Dùng **hai/ba terminal**: một chạy HTTP server, một chạy client probe, một capture. Ngắt process bằng Ctrl+C trước khi dọn.
- Tên `lab-client` và `lab-server` **phải chưa tồn tại**. Nếu đã có, xác minh chủ sở hữu; không xóa namespace của người khác.
- Nhiều managed containers/rootless systems không cấp `CAP_NET_ADMIN`; nếu lỗi permission, **dừng**, không cố bypass giới hạn.
- Địa chỉ/port/protocol chỉ dùng trong lab. Khi mang kỹ thuật sang production, **chỉ thực hiện read-only checks**, thay đổi firewall cần owner/change approval.

### 21.3. Kiểm trạng thái ban đầu

```bash
# Read-only: nếu đã có lab-client hoặc lab-server, dừng.
sudo ip netns list
```

Không chạy `ip netns del` để “dọn” một namespace chưa xác định quyền sở hữu.

## 22. Lab bước 1: tạo veth và quan sát cổng không listen

### 22.1. Tạo hai namespace và veth (lab only)

```bash
sudo ip netns add lab-client
sudo ip netns add lab-server

# Interface name không vượt Linux IFNAMSIZ (15 ký tự hiển thị).
sudo ip link add veth-lab-client type veth \
  peer name veth-lab-server

sudo ip link set veth-lab-client netns lab-client
sudo ip link set veth-lab-server netns lab-server

sudo ip -n lab-client addr add 10.200.7.1/30 dev veth-lab-client
sudo ip -n lab-server addr add 10.200.7.2/30 dev veth-lab-server

sudo ip -n lab-client link set lo up
sudo ip -n lab-server link set lo up
sudo ip -n lab-client link set veth-lab-client up
sudo ip -n lab-server link set veth-lab-server up
```

Nếu lệnh giữa chừng thất bại, dừng và kiểm lại objects đã tạo; không tạo bridge/route external để giải quyết lỗi lab. `ip -n` yêu cầu iproute2 hỗ trợ namespace targeting.

### 22.2. Xác minh IP và socket

```bash
sudo ip -n lab-client addr show
sudo ip -n lab-server addr show

# ICMP test ở lab; không dùng ping như bằng chứng TCP.
sudo ip netns exec lab-client ping -c 2 -W 1 10.200.7.2

# Chưa khởi chạy Python HTTP server:
sudo ip netns exec lab-server ss -lnt \
  '( sport = :18080 )'
```

`ss` sẽ không có dòng `LISTEN` tương ứng port 18080 **trong namespace lab-server ở lúc đó**. Kết quả này hỗ trợ giả thuyết no listener, nhưng cần packet probe để xem TCP stack xử lý SYN thế nào.

### 22.3. Bắt gói và thử no-listener

**Terminal S**: bắt tại server netns và giữ chạy trong lúc thực hiện test:

```bash
sudo ip netns exec lab-server tcpdump \
  -ni veth-lab-server -p -s 128 -c 20 \
  'host 10.200.7.1 and tcp port 18080'
```

**Terminal C**:

```bash
sudo ip netns exec lab-client curl \
  -v --noproxy '*' --connect-timeout 2 --max-time 4 \
  http://10.200.7.2:18080/
```

**Dự kiến:** Client nhận `Connection refused`/connect failure nhanh. Server capture thấy `SYN` vào và `RST,ACK` ra; server `ss` không có listener. Có thể ghi cặp seq/ACK, source/destination tuple, timestamps.

**Phản chứng:** Nếu capture không có SYN nhưng client trả refused, kiểm thực tế client có tới đúng IP/port và capture đã chạy trên đúng interface/netns chưa, trước khi nói kernel server trả reset.

## 23. Lab bước 2–4: LISTEN, DROP và REJECT

### 23.1. Bước 2 — Khởi động TCP/HTTP listener

**Terminal HTTP** (để process chạy đến khi Ctrl+C):

```bash
# Chỉ lab-server netns; Python HTTP server không phục vụ Internet ngoài lab.
sudo ip netns exec lab-server python3 -m http.server \
  18080 --bind 10.200.7.2
```

**Terminal C**:

```bash
sudo ip netns exec lab-server ss -lnt \
  '( sport = :18080 )'

sudo ip netns exec lab-client curl \
  -v --noproxy '*' --connect-timeout 2 --max-time 4 \
  http://10.200.7.2:18080/
```

**Dự kiến:** Listener tồn tại, client hoàn thành TCP `SYN→SYN/ACK→ACK` rồi nhận một HTTP response (thường `200` cho `/`, tùy working directory/permissions). Nếu Python server không khởi động, phải sửa môi trường lab trước khi tiếp tục; không làm thử DROP trên một app chưa listen vì sẽ mất biến đối chứng.

### 23.2. Bước 3 — Đặt firewall DROP nhưng giữ listener

Trong **lab-server namespace**, tạo một nft table/chain dành riêng cho bài thực hành:

```bash
sudo ip netns exec lab-server nft add table inet lab_filter

sudo ip netns exec lab-server nft \
  'add chain inet lab_filter input { type filter hook input priority 0; policy accept; }'

sudo ip netns exec lab-server nft add rule inet lab_filter input \
  ip saddr 10.200.7.1 tcp dport 18080 drop

sudo ip netns exec lab-server nft -a list chain inet lab_filter input
```

Đây **không phải lệnh read-only**, chỉ chạy trên lab đã cấp quyền. Rule match source lab-client và TCP destination port 18080 tại host INPUT chain, nên các test **kết nối mới** từ lab-client sẽ bị drop. Không áp vào host firewall production.

**Terminal C**:

```bash
sudo ip netns exec lab-client curl \
  -v --noproxy '*' --connect-timeout 2 --max-time 4 \
  http://10.200.7.2:18080/
```

**Dự kiến:** `curl` connect timeout; client PCAP thấy SYN retries và không có SYN/ACK/RST. Server ingress `tcpdump` **có thể vẫn thấy SYN** trước netfilter DROP; `ss` vẫn thấy **LISTEN**.

**Counters:** Rule `drop` không có `counter` expression sẽ không tự ghi per-rule packet counts. Nếu muốn đếm trong lab, tạo rule từ đầu với `counter drop` hoặc dùng observability khác; không khẳng định số counter chắc tăng khi rule chưa cấu hình counter.

### 23.3. Bước 4 — Thay DROP bằng REJECT tcp-reset

Chỉ flush **lab chain đã tạo trong lab namespace**, không làm gì với host firewall:

```bash
sudo ip netns exec lab-server nft flush chain inet lab_filter input

sudo ip netns exec lab-server nft add rule inet lab_filter input \
  ip saddr 10.200.7.1 tcp dport 18080 reject with tcp reset

sudo ip netns exec lab-server nft -a list chain inet lab_filter input
```

**Terminal C**:

```bash
sudo ip netns exec lab-client curl \
  -v --noproxy '*' --connect-timeout 2 --max-time 4 \
  http://10.200.7.2:18080/
```

**Dự kiến:** Client nhận `Connection refused` hoặc TCP reset, trong khi server `ss` **vẫn báo LISTEN**. Kết quả chứng minh `ECONNREFUSED` không chỉ xuất hiện khi không có ứng dụng nghe cổng.

**Giới hạn:** Một số phiên bản `nft`/kernel không hỗ trợ cú pháp hoặc behavior của `reject with tcp reset` trong family/chain cụ thể. Nếu nhận syntax/error, dừng và tham khảo documentation của đúng lab OS; không điều chỉnh firewall production để làm demo chạy được.

### 23.4. Bảng kiểm kết quả ba trạng thái

| Trạng thái | `ss` ở server | Client | Packet pattern | Kết luận trong lab |
|---|---|---|---|---|
| A: Không Python HTTP, không rule | No listener | Refused | SYN→RST | TCP stack từ chối vì không listener |
| B: Python HTTP, không rule | LISTEN | Connected/HTTP response | SYN→SYN/ACK→ACK | Server đang phục vụ qua TCP |
| C: Python HTTP + DROP | LISTEN | Timeout | SYN retries, không reply | INPUT firewall drop trước socket |
| D: Python HTTP + REJECT | LISTEN | Refused | SYN→RST | Firewall active reject dù listener tồn tại |

A và D **có thể có cùng error string ở client**. Chỉ nhờ `ss` và nft rule/capture state trong lab mới phân biệt được.

### 23.5. Một phép kiểm phản chứng

Nếu server `LISTEN` và lab DROP rule đã thêm nhưng client vẫn được HTTP 200, hãy kiểm source IP match, rule nằm **đúng namespace**, kernel/nft hook, client có thật gửi **connection mới** hay đang dùng keepalive socket cũ và firewall rule evaluation order. Không vội thêm “DROP all” vì một rule hẹp không match.

## 24. Lab cleanup, kiểm chứng và chuyển bài học sang production

### 24.1. Dừng process và xóa đúng objects do lab tạo

1. Nhấn **Ctrl+C** ở terminal Python HTTP server và mọi terminal tcpdump đang chạy.
2. Chỉ sau khi xác nhận `lab-client`/`lab-server` là **hai namespace do chính lab hiện tại tạo**, dọn riêng table và namespaces:

```bash
# Không chạy các lệnh này trên namespace của người khác.
sudo ip netns exec lab-server nft delete table inet lab_filter

sudo ip netns del lab-client
sudo ip netns del lab-server

# Xác nhận chỉ các namespace lab đã biến mất:
sudo ip netns list
```

Khi namespace bị xóa cùng veth endpoints, kernel sẽ dọn interfaces/rules thuộc namespace. Nếu `nft delete table` trả “not found” do bài dừng sớm, xác minh trạng thái rồi tiếp tục dọn đúng resources; không chạy `nft flush ruleset` toàn host. Nếu một process còn giữ network namespace, cleanup cần kiểm process đang chạy trước; không kill toàn bộ Python processes bằng `pkill -f python`.

### 24.2. Tự kiểm tra sau lab

- Có phân biệt được **RST ở client** với **RST do server kernel hoặc firewall** không?
- Vì sao host `ss LISTEN` vẫn đi cùng client timeout khi DROP?
- Vì sao `ss no listener` vẫn chưa chứng minh refused nếu route/backend không nhận SYN?
- Nếu server thấy SYN/ACK rời nhưng client timeout, điều tra chặng nào?
- Nếu public port 8443 DNAT đến backend port 8080, cần `ss` ở cổng nào?
- Vì sao một `GET` trả 200 qua curl không chứng minh authentication/TLS của application thật nếu demo chỉ dùng HTTP lab?

### 24.3. Không copy lệnh thay đổi từ lab sang production

Lab dùng `ip netns add`, `nft add rule`, `nft flush chain` để tạo tình huống **cố ý** trong môi trường isolated. Trên production, ưu tiên `ss`, `ip route get`, `nft list ruleset`, cloud flow/access logs và packet capture có giới hạn. Mọi chính sách firewall/routing cần được thay bởi đúng owner, có ticket, before-state, narrow scope, rollback và positive/negative validation.

## 25. Runbook 16 bước cho incident “không kết nối được port”

### Bước 1 — Mô tả triệu chứng theo một flow

Ghi hostname, IP A/AAAA thực, source host/namespace, destination port, TCP hay UDP, thời điểm UTC, application error/exit status và request ID nếu đã có HTTP request. Không dùng “cổng mở không?” mà thiếu nguồn client và protocol.

### Bước 2 — Kiểm scope

Tất cả clients hay chỉ một subnet/ISP/VPN/availability zone? IPv4 hay IPv6? Chỉ endpoint `/v2` hay toàn host? Một server target hay toàn LB? Xác định negative control (client/target đang hoạt động).

### Bước 3 — Xác nhận DNS và effective endpoint

So hostname resolution từ client lỗi với A/AAAA, proxy settings, DNS cache, LB VIP, NAT mapping và actual chosen target. Ghi endpoint trước/sau DNAT. Không test backend port public một cách máy móc.

### Bước 4 — Chạy một phép connect có giới hạn

Dùng `nc` hoặc `curl` với connect timeout nhỏ và đúng network/identity. Ghi refused/timeout/unreachable/TLS/HTTP, duration, source IP và số lần thử. Không quét hàng nghìn ports.

### Bước 5 — Đọc route/neighbor từ client

`ip route get`/`ip -6 route get`, source address selection, ARP/ND state, VPN/VRF và local host OUTPUT policy. Nếu chưa có SYN ra interface, chưa đổi backend firewall.

### Bước 6 — Kiểm socket listener đúng nơi

Trên server thật hoặc container netns, dùng `ss -lntp`/Windows `Get-NetTCPConnection`; so bind IP, port sau DNAT, transport, family, process identity và time window. Host listener != Pod listener.

### Bước 7 — Bắt gói phía client được phép

Tìm SYN, RST, SYN/ACK, ICMP, retransmissions, đúng source/dest tuple; ghi interface/netns/capture time/drop count và packet sequence. Nếu client nhận RST, không tự gọi no listener.

### Bước 8 — Bắt gói phía server/đọc flow logs

Xác minh SYN có tới đúng backend IP/namespace không, server có gửi SYN/ACK/RST không. Nếu không có quyền capture managed LB, dùng proxy, cloud flow/firewall logs và request IDs.

### Bước 9 — Kiểm RST phát từ đâu

So client/server captures, firewall REJECT policy/counters, proxy reset flags, LB frontend/upstream telemetry. Không nhận diện kernel source từ IP source field duy nhất nếu có middlebox.

### Bước 10 — Kiểm forward vs return path

Nếu server thấy SYN/ACK rời mà client không thấy, ưu tiên return route, stateless NACL, NAT/conntrack hoặc asymmetric stateful firewall. Nếu server thấy SYN nhưng không phản hồi, kiểm INPUT/XDP/CNI/filter stack.

### Bước 11 — Kiểm policy hiệu lực đúng hook

Host INPUT/OUTPUT/FORWARD, nft/iptables/ufw/firewalld, K8s NetworkPolicy/CNI, cloud SG/NACL/NSG/VPC firewall, WAF và service mesh. Xác nhận rule match đúng flow/time/priority. Không tắt firewall để thử.

### Bước 12 — Kiểm connection layer và application layer

Nếu TCP đã established, chuyển sang TLS SNI/cert/ALPN/mTLS, HTTP Host/path/status, gRPC trailers, backend health và application logs. Không gọi HTTP 503 là “port closed”.

### Bước 13 — Viết hai giả thuyết cạnh tranh

Ví dụ “backend không listen” dự đoán SYN tới host và kernel RST, `ss` no listener. “firewall active REJECT” dự đoán SYN tới policy và RST do firewall, listener vẫn có thể tồn tại. Tìm phép thử phân biệt thay vì chỉ lặp `nc`.

### Bước 14 — Ghi kết luận theo mức chắc chắn

**Observed:** “Client SYN→RST; server `ss` có LISTEN; nft REJECT rule match.” **Inferred:** “Firewall có khả năng tạo RST.” **Confirmed:** khi matched rule/counter/time hoặc policy logs, capture point và controlled lab/canary loại được phương án khác.

### Bước 15 — Đề xuất sửa theo owner và guardrails

Nếu không listener, app/service owner kiểm bind/port/deployment. Nếu DROP/REJECT do policy, network/security owner sửa **rule hẹp** theo intended allow/deny. Nếu route/NAT/LB, sửa đúng chặng và kiểm capacity/return state. Có rollback và không bypass security.

### Bước 16 — Xác minh sau thay đổi

Đo **TCP handshake + TLS/HTTP/gRPC business outcome** từ đúng client cohort, SLO latency/error, selected backend và security negative tests. Sau đó theo dõi idle timeout, conntrack state, DNS TTL, LB draining và các zones liên quan; không đóng root-cause incident chỉ vì một `nc` báo connected.

## 26. Mười hai ca chẩn đoán với bằng chứng phản chứng

### Tình huống A — Server process chạy, nhưng chỉ bind loopback

**Triệu chứng:** Java process vẫn running; `nc` từ laptop đến `10.20.1.25:8080` trả refused. Trên VM, `curl http://127.0.0.1:8080` thành công.

**Bằng chứng:** `ss -lntp` hiển thị `127.0.0.1:8080 LISTEN`, không có `10.20.1.25:8080`; packet SYN đến NIC và kernel trả RST khi host firewall không có REJECT match.

**Giả thuyết:** Listener chỉ bind loopback IPv4; remote destination không khớp local listening socket.

**Phản chứng:** Nếu có reverse proxy chính thức listen `10.20.1.25:443` và forward tới loopback 8080, test laptop trực tiếp port 8080 là **đường ngoài contract**, chưa có incident ở user path.

**Hướng xử lý:** App/proxy owner xác định intended bind; thay bind/port hoặc expose qua proxy theo security policy, không cho phép public access tới internal port để chữa một test sai.

### Tình huống B — Firewall REJECT tạo refused dù server listen

**Triệu chứng:** Server `ss -lntp` cho thấy `0.0.0.0:8443 LISTEN`, nhưng client nhận `Connection refused` ngay.

**Bằng chứng:** nft `reject with tcp reset` match source client và port 8443; firewall counters/trace logs match đúng flow/time, client nhận SYN→RST. Server app logs chưa có request.

**Giả thuyết:** Active firewall reject trước listener, không phải thiếu process.

**Phản chứng:** Nếu rule chỉ áp source subnet khác hoặc không có counter/log match, phải kiểm LB RST, listener lifecycle hoặc wrong destination IP.

**Hướng xử lý:** Security owner xác nhận policy intended. Nếu client được phép, đề xuất allow hẹp và positive/negative tests; nếu client không được phép, refused có thể là **hành vi đúng** chứ không phải lỗi.

### Tình huống C — Backend không listen nhưng client timeout do DROP trước đó

**Triệu chứng:** `ss` backend xác nhận port 8080 không listen; client chỉ thấy SYN retries và timeout, không có RST.

**Bằng chứng:** Cloud firewall DROP trên subnet trước khi SYN tới VM; backend PCAP không thấy SYN, flow log ghi REJECT/DROP cùng tuple.

**Giả thuyết:** Có **hai vấn đề cùng lúc**: transit policy drop và backend chưa listen; client chỉ quan sát hiện tượng DROP, nên không dùng timeout để chứng minh “server không listen”.

**Phản chứng:** Nếu backend thật có listener trong một container netns và NAT trỏ cổng khác, `ss` ở host đã kiểm sai endpoint; cần map destination trước.

**Hướng xử lý:** Xác minh intended policy và app deployment cùng owner; sửa từng lớp đúng scope, không mở firewall trước khi backend/identity sẵn sàng.

### Tình huống D — Server nhận SYN/ACK đã gửi, nhưng client connect timeout

**Triệu chứng:** Client TCP connect timeout. Backend capture có SYN vào, SYN/ACK rời, `ss` cho thấy LISTEN.

**Bằng chứng:** Stateless NACL/chặng return path deny `backend:8443 → client:ephemeral-port`; asymmetric route qua firewall không giữ connection state.

**Giả thuyết:** **Return path** lỗi, không phải forward firewall DROP hay port closed.

**Phản chứng:** Nếu server SYN/ACK thực chưa rời interface on-wire do XDP/queue/offload, host capture có thể gây hiểu nhầm; cần thêm điểm đo và quality.

**Hướng xử lý:** Network owner kiểm effective route/NACL outbound/conntrack và sửa tối thiểu, không tăng TCP timeout hoặc tắt SG inbound.

### Tình huống E — L4 DNAT public 443 thành backend 8443

**Triệu chứng:** Client `nc` tới `lb.example.test:443` báo connected. Trên backend `ss -lntp '( sport = :443 )'` không thấy dòng nào. Operator định báo backend không listen 443.

**Bằng chứng:** LB listener 443 forward tới `10.20.1.25:8443`; backend `ss` có `0.0.0.0:8443`, LB target health nhận TCP handshake.

**Giả thuyết:** Operator kiểm **sai cổng ở sai chặng**; port 443 là frontend contract, 8443 là backend port.

**Phản chứng:** Nếu LB upstream target group thực forward port 443 và server không listen, đó mới là misconfiguration; phải đọc selected upstream từ LB.

**Hướng xử lý:** Document frontend→backend mapping; kiểm TCP/TLS/HTTP ở cả hai legs, không expose backend 443 do suy đoán.

### Tình huống F — Docker container listen loopback, host port đã publish

**Triệu chứng:** Docker host hiển thị `0.0.0.0:18080->8080/tcp`, nhưng remote client nối host:18080 bị reset/502.

**Bằng chứng:** Container app chỉ listen `127.0.0.1:8080` bên trong container netns; port publication chuyển tới container IP `172.18.0.3:8080`. Host forwarding có thể tới đúng Pod/container IP nhưng không có matching listener ở địa chỉ đó.

**Giả thuyết:** Bind address trong container không phù hợp với published port, không phải host network đang chặn.

**Phản chứng:** Nếu container `ss` cho thấy `0.0.0.0:8080 LISTEN`, xem Docker DNAT, host FORWARD policy, rootless networking hoặc source firewall thay vì bind loopback.

**Hướng xử lý:** App/container owner sửa listen address theo intended exposure, giữ host firewall restrict, không chạy container privileged chỉ để bypass.

### Tình huống G — Kubernetes Service có endpoint nhưng NetworkPolicy chặn

**Triệu chứng:** Client Pod gọi `checkout.shop.svc.cluster.local:8443` liên tục timeout; direct call từ Pod trong namespace backend lại thành công.

**Bằng chứng:** Service `8443 → targetPort 8080`, EndpointSlice trỏ đúng Pod IP, backend `ss` có `0.0.0.0:8080 LISTEN`. NetworkPolicy/CNI egress trên namespace client deny Pod-selector backend; CNI drop logs match Pod identity/port và flow time.

**Giả thuyết:** Service và listener đúng nhưng client egress policy chặn trước khi kết nối tới Pod.

**Phản chứng:** Nếu CNI cho flow đi, packet tới backend và backend trả RST, kiểm listener IP family/port, Pod lifecycle và targetPort; nếu client resolve DNS sai, policy Pod→Pod không phải giả thuyết đầu tiên.

**Hướng xử lý:** Security/K8s owner thêm rule hẹp cho đúng namespace/selector/port hoặc sửa wrong selector sau approval. Kiểm client được phép thành công và Pod/namespace không được phép **vẫn bị deny**.

### Tình huống H — Cloud Security Group cho inbound nhưng NACL chặn đường về

**Triệu chứng:** EC2 backend `ss` listen TCP/8443, SG ingress allow đúng source, client vẫn connect timeout. Server capture cho thấy SYN vào/SYN-ACK ra.

**Bằng chứng:** NACL subnet egress hoặc route return path deny theo actual reply tuple; VPC Flow Logs có REJECT tương ứng trong window. Một instance khác ở subnet khác hoạt động bình thường.

**Giả thuyết:** Stateless ACL/return path, không phải thiếu listener hay SG ingress allow.

**Phản chứng:** Nếu client nhận SYN/ACK đầy đủ nhưng TLS handshake fail, return path TCP hoạt động ít nhất tại handshake đó; xem TLS/mTLS/cert.

**Hướng xử lý:** Network/security owner kiểm effective NACL + route đúng chiều, không mở all ports; xác minh TCP + HTTPS + negative clients sau fix.

### Tình huống I — IPv4 refused nhưng IPv6 timeout

**Triệu chứng:** `curl -4` tới `api.example.test:8443` báo refused; `curl -6` timeout. User-visible request default có lúc thành công nhờ fallback.

**Bằng chứng:** A record trỏ IPv4 VM không có listener; AAAA record trỏ IPv6 VIP có firewall/ND/route DROP; captures cho thấy IPv4 SYN→RST, IPv6 SYN retries không đáp.

**Giả thuyết:** Hai sự cố trên **hai IP families**, không một firewall rule chung.

**Phản chứng:** Nếu `curl -6` resolve sang hostname khác qua proxy hoặc request không dùng cùng URL/Host, so family tests chưa phải đối chứng hợp lệ.

**Hướng xử lý:** Chẩn đoán riêng listener IPv4 và IPv6 path; không tắt IPv6 trên toàn fleet. Đo cả A/AAAA resolution, actual selected addresses và client fallback impact.

### Tình huống J — L7 proxy nhận client TCP rồi trả HTTP 503

**Triệu chứng:** Mobile client HTTPS connect thành công và nhận `503`, nhưng Java backend `ss` không listen `8080`.

**Bằng chứng:** Ingress LB listener TCP/443/TLS OK; upstream log selected target `10.30.1.8:8080` connect refused, backend snapshot không có matching listener. Client không nhận TCP RST từ backend; nó nhận **HTTP response do proxy tạo**.

**Giả thuyết:** Cổng backend 8080 không listen/đúng app chưa ready, dẫn đến proxy upstream failure; client frontend port 443 vẫn mở.

**Phản chứng:** Nếu backend log cho thấy request đã được xử lý và trả 503, không gọi đó là upstream connect refused; cần status source và trace ID.

**Hướng xử lý:** App/deploy owner khôi phục listener/target registration readiness; kiểm proxy-selected backend, không chỉnh public client firewall/TLS vì frontend handshake đã thành công.

### Tình huống K — TCP connect thành công, TLS hostname mismatch

**Triệu chứng:** `nc -vz` báo succeeded nhưng `curl https://...` trả certificate verification failure. Operator muốn mở firewall thêm ports để giải quyết.

**Bằng chứng:** TCP `SYN→SYN/ACK→ACK` đầy đủ; TLS ClientHello/SNI tới endpoint, peer certificate SAN không chứa hostname URL hoặc trust chain sai. Java `SSLHandshakeException` ở đúng leg.

**Giả thuyết:** TLS endpoint identity/trust issue sau TCP connect, không phải port closed hay firewall DROP tại initial SYN.

**Phản chứng:** Nếu TLS không bắt đầu vì client TCP timeout trong request thật, `nc` tới IP khác/proxy khác không kiểm chứng cùng path; map effective endpoint trước.

**Hướng xử lý:** PKI/proxy/app owner chỉnh cert binding/SNI/CA cho đúng hostname; **không** dùng `curl -k` hay trust-all như xác minh TLS thành công.

### Tình huống L — UDP DNS không trả lời, nhầm thành “TCP/53 closed”

**Triệu chứng:** DNS client query UDP/53 timeout, operator dùng `nc -vz resolver 53` và nhận refused rồi kết luận DNS service đã down.

**Bằng chứng:** `nc -z` mặc định kiểm **TCP**, còn resolver dự kiến chỉ phục vụ UDP/53 trong lab giả định; `ss -lnu` trên server có UDP listener và capture DNS query/response. Một firewall policy có thể chỉ cho phép một transport.

**Giả thuyết:** Phép thử sai transport; TCP refused không chứng minh UDP/53 không phục vụ.

**Phản chứng:** Nếu DNS UDP query thật cũng không tới server, phải kiểm UDP firewall/route, not only port semantics; nếu TCP DNS cần thiết (large responses/zone transfers tùy policy), TCP support có thể là yêu cầu riêng.

**Hướng xử lý:** Xác định contract DNS UDP/TCP, test bằng `dig`/actual DNS messages và `tcpdump udp port 53` dưới quyền. Không bật TCP/53 bừa bãi hoặc dùng TCP reset để kết luận UDP firewall.

## 27. Bốn bài thực hành suy luận từ PCAP và policy

### 27.1. Bài A — Ba khách hàng, một backend TCP/8443

**Dữ liệu giả định**:

```text
Client A -> Backend: SYN
Backend -> Client A: RST,ACK
Backend ss: no listener on destination IP:8443
Host firewall: no matching REJECT rule
----------------------------------------------------------------
Client B -> Backend: SYN
Backend ingress capture: SYN observed
Backend ss: 0.0.0.0:8443 LISTEN
Host nft INPUT: rule ip saddr B tcp dport 8443 drop
----------------------------------------------------------------
Client C -> Backend: SYN
Client C <- RST,ACK
Backend ingress capture: no SYN for C in same window
Transit firewall: REJECT tcp-reset for C -> Backend:8443
```

**Câu hỏi:** A, B, C có cùng root cause không?

**Lời giải:** Không. A phù hợp **no listener**, B phù hợp **host DROP** dù listener tồn tại, C phù hợp **transit active REJECT**. Cùng thông báo refused ở A/C không có nghĩa cùng nguồn RST. Kết luận A cần đúng capture point/IP family/namespace/time; C cần match transit policy/logs để tránh nhầm LB-generated RST.

**Kiểm phản chứng:** Nếu server TCP port 8443 thực do container listen ở namespace khác và DNAT port chuyển đổi, A bị đo sai local endpoint. Nếu B firewall rule có source khác B, cần kiểm policy match thực.

### 27.2. Bài B — Bốn điểm đo tìm first failing boundary

```text
Client capture:   SYN leaves 10.1.1.5:50110 -> 10.2.2.8:9443
Firewall ingress: same SYN observed
Firewall egress:  no SYN observed
Backend capture:  no SYN observed
Firewall logs:    DROP rule tcp dport 9443 from client subnet matched
Backend ss:       10.2.2.8:9443 LISTEN
```

**Câu hỏi:** Sửa app bind port hay firewall?

**Lời giải:** Listener hiện tồn tại; packet chưa qua firewall, có rule match. **First failing boundary** là firewall/forward path trên dữ liệu giả định. Đề xuất Security/network owner rà policy và least-privilege allow nếu đây là authorized flow, có change record/negative test. Không tăng HTTP timeout hay mở cổng public khác.

**Giới hạn:** Capture points và timestamps phải được xác nhận cùng packet/flow; nếu firewall egress capture drop packets hoặc NIC offload, “no SYN observed” chưa phải chứng cứ tuyệt đối.

### 27.3. Bài C — Reverse path bị chặn

```text
Client 10.1.1.5:52200 sends SYN -> 10.2.2.8:8443
Backend sees SYN; emits SYN,ACK.
Client sees no SYN,ACK; retransmits SYN.
NACL entry denies reply towards 10.1.1.5:52200.
Backend ss: LISTEN.
```

**Câu hỏi:** Lỗi đi hay về?

**Lời giải:** Lỗi **return path** theo dữ liệu giả định; server đã phản hồi. Thay bind address hoặc thêm host INPUT accept không xử lý SYN/ACK bị drop trên return path. Cần rule stateless outbound, return route, NAT/conntrack và path symmetry. Sau sửa, xác minh client nhận SYN/ACK, phát ACK rồi hoàn tất TLS/HTTP và unauthorized flows vẫn bị chặn.

### 27.4. Bài D — Không đủ bằng chứng để chọn nguyên nhân

```text
Observed from client only:
  3 SYNs to 198.51.100.20:443, no response.
No server-side capture.
No LB/firewall flow logs.
Unknown DNS cache, NAT mapping and target selection.
```

**Câu hỏi:** Có thể kết luận firewall DROP không?

**Lời giải:** **Không.** Đây mới là connect timeout/không có response tại client. Candidate causes gồm routing, neighbor, firewall, NAT, LB, server down, return path và capture limitations. Next discriminator: xác định actual endpoint/LB route, lấy server-side capture hoặc firewall flow logs và kiểm listener đúng scope. Không tạo thay đổi chỉ dựa vào 3 SYN.

## 28. Biên bản điều tra và bàn giao cho Application/Network/Security

### 28.1. Mẫu báo cáo một flow — tình huống firewall DROP

Nội dung sau **chỉ là số liệu giả định** để luyện cách ghi kết luận. Không coi nó là kết quả đã đo trong production.

```text
INCIDENT ID           : HANDS-ON-NET-DEMO-003
Module                : NETWORK_TROUBLESHOOTING / Thực hành tổng hợp
Window UTC            : 2026-12-08T02:10:00Z..02:14:00Z
Client source         : 10.10.1.15:51234 / VM-client / zone-a
Destination DNS       : api.example.test
Resolved VIP          : 198.51.100.80 / A record
Selected backend      : 10.20.1.25:8443 / VM-server / zone-b
Transport             : TCP/8443
Proxy/LB/NAT mapping  : VIP:8443 -> backend:8443 (confirmed by LB logs)
Client error          : connect timeout after configured 2s
Client PCAP           : SYN 3 attempts in capture window; no response
Server ingress PCAP   : same SYN reaches backend eth0
Server egress PCAP    : no SYN,ACK or RST emitted for matched flow
Server socket state   : 0.0.0.0:8443 LISTEN, process=api
Host policy           : nft input DROP matched client 10.10.1.15 TCP/8443
Rule identifier       : input-rule-17 (minh họa)
Firewall counters     : per-rule match observed in controlled lab window
Time synchronization  : clocks aligned within +/-20ms (minh họa)
Capture quality       : interfaces/filters verified; drops=0 (minh họa)
Observed              : SYN ingress + listener + matching DROP rule
Inferred              : Host input firewall prevents completion
Alternative checked   : no upstream RST, NAT mapping/route verified
Unknown               : other client cohorts, long-term rule history
Current user impact   : Client cohort A cannot TCP connect to this route
Mitigation proposal   : Security owner review narrow allow for authorized flow
Non-goals             : No all-sources/all-ports, no firewall disable
Change authority      : approval required; investigator read-only
Pre-change snapshot   : policy version, rule handle, effective endpoint
Positive verification : TCP handshake, TLS verify, HTTP health + business route
Negative verification : unauthorized source continues to be blocked
Rollback trigger      : security negative test fails or new cohort impacted
Post-change metrics   : connect success, 5xx, p95, errors by region/target
Evidence handling     : sanitized logs/PCAP, ACL, retention policy
```

### 28.2. Mẫu báo cáo khi vẫn chưa phân biệt được no-listener và REJECT

```text
Observed:
  Client SYN -> RST,ACK in 2ms at captured interface.
Missing:
  Server-side listener state from incident window.
  Server-side packet capture.
  Firewall REJECT counters/logs.
  Load balancer reset/connection telemetry.
Conclusion:
  TCP connect refused/reset was observed at the client.
  Exact RST origin and whether backend listener existed remain UNKNOWN.
Next discriminator:
  Compare server ss + ingress/egress PCAP and effective firewall rule
  at the same UTC window; verify NAT/LB target mapping.
Do NOT claim:
  "Backend port was definitely not listening."
```

### 28.3. Phân cấp phát biểu

| Mức | Ví dụ đúng | Ví dụ nâng quá mức |
|---|---|---|
| **Observed** | “Client SYN→RST; `ss` snapshot server 8443 không có listener.” | “Firewall không liên quan.” |
| **Inferred** | “No listener có thể giải thích RST nếu SYN tới host và không có REJECT.” | “Đã biết chính xác RST do kernel server.” |
| **Confirmed** | “SYN vào server; process port 8443 không LISTEN ở cùng thời điểm; server emits RST; firewall rule logs không match và path đã xác minh.” | “Mọi refused của hệ thống đều là no-listener.” |

### 28.4. Checklist quality trước khi công bố root cause

```text
[ ] Source and destination both identify actual client/target
[ ] DNS A/AAAA, proxy/VPN, LB selected target and NAT tuples mapped
[ ] TCP vs UDP protocol and exact public/backend ports distinguished
[ ] Client connect error, timeout and timing recorded without guessing
[ ] Server listener IP/port/family/netns/process at incident window checked
[ ] Client SYN/RST/ICMP events captured on confirmed interface
[ ] Server ingress/egress evidence or equivalent provider logs obtained
[ ] Firewall rule stage: INPUT/OUTPUT/FORWARD/eBPF/cloud identified
[ ] DROP vs REJECT action and rule identity/time match verified
[ ] Return route/conntrack/stateless ACL checked when SYN,ACK missing
[ ] Packet capture quality, offload and clock offsets assessed
[ ] Existing HTTP2/keepalive connections not conflated with new connect
[ ] Alternative hypotheses and falsifying observations documented
[ ] No production firewall disable, bulk port scan or conntrack flush
[ ] Security owner/approval/narrow change/rollback recorded
[ ] Positive TCP/TLS/HTTP and negative unauthorized tests planned
[ ] User-visible SLO and affected cohort measured after mitigation
[ ] Sanitized evidence and retention/access controls applied
```

### 28.5. Thông điệp vận hành ngắn và đủ căn cứ

```text
Trong UTC window 02:10-02:14, nhóm client A gặp connect timeout
đến backend 10.20.1.25:8443. Chúng tôi xác minh SYN tới interface
backend và socket có LISTEN, nhưng không có SYN,ACK/RST reply;
rule nft INPUT có action DROP khớp flow và counters/logs đồng thời.
Không có bằng chứng "backend không listen" ở window này.
Đề xuất security owner xem rule allow hẹp theo authorized source.
Chưa thay cấu hình. Phép xác minh sau change cần TCP handshake,
TLS/HTTP trên affected route và kiểm negative unauthorized source.
```

Thông điệp trên chỉ đúng nếu **tất cả dữ liệu mô phỏng đã thật sự được đo** ở môi trường cụ thể. Khi thiếu một thành phần, chuyển xuống mức Inferred/Unknown.

## 29. Những sai lầm cần tránh

- **“Refused = chắc chắn không có listener.”** Firewall `REJECT tcp-reset`, L4/L7 proxy hoặc LB cũng có thể reset.
- **“Timeout = chắc chắn firewall DROP.”** Route, neighbor, return path, NAT/LB, backend down và capture gaps đều có thể tạo timeout.
- **“Có RST source IP server = kernel server gửi.”** Middlebox có thể synthesize IP source/sequence.
- **“Không có RST = firewall drop.”** Capture sai interface, filter hoặc SYN chưa rời client.
- **“Có RST sau 60 giây = port closed khi connect.”** Có thể idle reset sau ESTABLISHED.
- **“Một ICMP unreachable là firewall reject của server.”** Có thể phát từ router trung gian.
- **“Server ss no listener trên host = container không listen.”** Network namespaces khác nhau.
- **“Server LISTEN 127.0.0.1:8443 = remote VIP 8443 mở.”** Loopback bind không phục vụ remote IP trực tiếp.
- **“Server [::]:8443 luôn nhận IPv4.”** Phụ thuộc IPv6-only setting/runtime.
- **“Port UDP đang listen nghĩa TCP cũng listen.”** Hai transports độc lập.
- **“nc -u -z thành công nghĩa UDP port chắc open.”** UDP không có SYN handshake, không nhận ICMP không là proof.
- **“curl -k 200 nghĩa HTTPS path khỏe.”** Tắt kiểm chứng cert không phải TLS validation.
- **“nc connected nghĩa HTTP nghiệp vụ hoàn tất.”** Mới chứng minh TCP connect tới endpoint.
- **“ping thành công nghĩa firewall TCP/8443 cho phép.”** ICMP policy khác TCP.
- **“Ping fail nghĩa server down.”** ICMP có thể bị chặn/rate limited.
- **“Cùng hostname nghĩa cùng IP client sử dụng.”** A/AAAA/split DNS/caches/CDN.
- **“curl --resolve thành công nghĩa public DNS đúng.”** Phép thử đã bypass DNS.
- **“IPv4 listener OK nghĩa IPv6 listener OK.”** Family/source policy khác.
- **“ip route get chỉ ra đúng path của mọi process.”** Marks/VRF/netns/source selection có thể khác.
- **“Chỉ kiểm forward rule đủ, không cần return.”** Stateless ACL/conntrack/asymmetric path thường ảnh hưởng reply.
- **“Security Group allow đủ chứng minh NACL cho phép.”** Cloud controls áp ở các lớp riêng.
- **“Đọc iptables rỗng nghĩa không có firewall.”** nft native/eBPF/cloud policies có thể còn.
- **“nft DROP rule tồn tại nghĩa mọi packet đều bị DROP.”** Chain priority, match, time và counter phải xác minh.
- **“Rule counters không tăng nghĩa flow không đi qua.”** Rule có thể thiếu counter expression/logging disabled hoặc match khác.
- **“Server tcpdump thấy SYN nghĩa app đã nhận.”** Capture có thể trước INPUT/XDP/CNI filtering.
- **“Không thấy SYN trong server tcpdump là 100% packet chưa tới VM.”** Capture drops, interface, timestamp, offload hoặc wrong netns.
- **“tcp.stream=7 ở hai files là một socket.”** Stream index cục bộ mỗi capture.
- **“TCP ACK = HTTP 200 và database commit.”** TCP ACK chỉ xác nhận bytes đã nhận.
- **“TLS/HTTP 403/404/503 = port closed.”** HTTP response nghĩa có một protocol endpoint đã trả lời.
- **“LB listener 443 = backend có listener 443.”** Upstream port thường khác.
- **“Client TCP tới LB thành công = backend TCP connect thành công.”** L7 proxy có upstream leg khác.
- **“Cloud flow log ACCEPT = TCP handshake hoàn tất.”** Flow logging có scope/sampling khác, không thay PCAP.
- **“Pod Ready = Service/NetworkPolicy/Envoy chắc không lỗi.”** Các lớp độc lập.
- **“ClusterIP không thấy trong ss = Service port closed.”** Service có dataplane translation, không phải local process.
- **“Publish Docker port = app bind đúng container IP.”** Có thể chỉ bind loopback.
- **“Có port-forward DNAT nhưng backend không listen public port = lỗi.”** Backend có thể listen targetPort khác.
- **“Mở 0.0.0.0/0 để thử cho nhanh.”** Tạo security bypass có blast radius.
- **“Disable firewall để phân biệt DROP.”** Mất security guardrails và phá hiện trường; lab namespace mới là nơi thử.
- **“Flush conntrack để xóa timeout.”** Có thể phá mọi kết nối đang hoạt động.
- **“Restart ứng dụng là phép đo read-only.”** Thay process/socket state làm mất chứng cứ.
- **“Không có quyền capture thì không thể điều tra.”** `ss`, LB/flow logs, counters và policy inventory còn.
- **“Một lần success đủ đánh dấu fix.”** Cần affected cohort, user outcome và negative security tests.
- **“Gửi raw PCAP có TLS data là không nhạy cảm.”** Metadata, SNI, client IP và plaintext legs vẫn có nguy cơ.
- **“Cứ tăng connect timeout để chứng minh firewall.”** Timeout dài hơn không chỉ ra điểm drop.
- **“Không thấy HTTP request_id nghĩa SYN chưa tới.”** TCP/TLS có thể fail trước HTTP handler và request ID chưa được tạo.

## 30. Bài tập tự đánh giá có đáp án

### Bài tập 1 — TCP không listener

Client SYN tới đúng IP:8443, server ingress capture thấy SYN và kernel gửi RST, `ss` không có listener ở địa chỉ/cổng đó; không có firewall REJECT match. Kết luận ưu tiên?

**Đáp án:** **No matching TCP listener** tại server theo bằng chứng đã nêu. Cần ghi đúng namespace, IP family, thời điểm và source of reset; không áp dụng cho mọi other IPs/ports.

### Bài tập 2 — DROP có listener

Server `ss -lntp` hiển thị LISTEN `0.0.0.0:8443`. Client SYN retries; server PCAP thấy SYN vào, không phát reply; nft INPUT rule `drop` match cùng source/port/time. Có đủ ưu tiên firewall?

**Đáp án:** Có bằng chứng mạnh cho **host firewall DROP trước socket**. Sau khi owner thay rule hẹp, cần đo TCP/TLS/HTTP và unauthorized negative test; không xóa mọi rules.

### Bài tập 3 — REJECT gây refused

Server listener có thật nhưng nft `reject with tcp reset` match packet. Client báo refused. Có mâu thuẫn?

**Đáp án:** Không. Firewall tạo TCP RST dù listener tồn tại. Client error string không phân biệt được no-listener và active reject.

### Bài tập 4 — RST source IP

Client PCAP thấy RST source IP đúng backend. Có chắc kernel backend gửi không?

**Đáp án:** Không. Transit firewall/LB có thể synthesize RST. Cần backend ingress/egress capture, proxy/firewall logs, flow mapping và rule counters.

### Bài tập 5 — RST sau handshake

Client có SYN/SYN-ACK/ACK và truyền TLS bytes, sau đó mới nhận RST. Có phải port chưa mở không?

**Đáp án:** Không cho cùng connection đã established. Điều tra TLS/proxy/app reset/idle policies, TCP sequence/timing; port đã nhận TCP connect tại thời điểm handshake.

### Bài tập 6 — Connect timeout

`nc -vz -w 2` báo timed out. Có thể xác định rule firewall đang DROP không?

**Đáp án:** Không. Tool timeout chỉ cho biết connect chưa hoàn tất trong window. Cần client/server packet evidence, route/neighbor, NAT/LB, return path và policy logs.

### Bài tập 7 — Server nhận SYN/ACK đã gửi

Backend capture thấy SYN vào và SYN/ACK rời, client không thấy SYN/ACK. Ưu tiên kiểm gì?

**Đáp án:** Return route, stateless ACL, NAT/conntrack và asymmetric firewall state; không chỉ app listener hay backend INPUT allow.

### Bài tập 8 — Bind loopback

Process listen `127.0.0.1:8080`, test từ remote tới `10.20.1.25:8080` refused. Có nên mở SG inbound 8080 trước?

**Đáp án:** Không. Nếu intended client phải đi trực tiếp, app bind/forwarding không khớp; cần owner xác minh security architecture. Mở SG không biến loopback listener thành remote listener.

### Bài tập 9 — IPv6 bind

`ss` chỉ có `0.0.0.0:8443 LISTEN`. Có đủ chứng minh IPv6 `[2001:db8::20]:8443` phục vụ không?

**Đáp án:** Không. Đó là IPv4 wildcard; cần IPv6 listener/mapping, IPv6 routing/ND/firewall riêng.

### Bài tập 10 — UDP port 53

`nc -vz resolver 53` trả refused, nhưng `dig @resolver example.test` qua UDP được trả lời. Có trái ngược không?

**Đáp án:** Không. `nc -z` mặc định dùng TCP; DNS UDP và TCP có sockets/policies khác nhau. Không dùng TCP refusal để kết luận UDP DNS fail.

### Bài tập 11 — TCP ACK có nghĩa gì?

Client thấy TCP ACK cho bytes HTTP request. Có chứng minh backend database đã commit không?

**Đáp án:** Không. TCP ACK xác nhận bytes TCP tới receive state theo protocol, không chứng minh HTTP handler/transaction hoàn tất.

### Bài tập 12 — NAT chuyển port

Public endpoint `198.51.100.80:443` DNAT sang `10.20.1.25:8080`. Backend `ss` không có 443 nhưng có 8080 LISTEN. Cổng backend đúng là gì?

**Đáp án:** **8080** theo mapping. Frontend contract 443 và backend listener 8080 là bình thường. Cần đọc LB/NAT effective config, không mở 443 ở backend theo phỏng đoán.

### Bài tập 13 — Docker bind

Docker publish host:18080→container:8080, nhưng container app chỉ listen `127.0.0.1:8080`. Vì sao remote có thể lỗi?

**Đáp án:** DNAT/proxy tới **container IP:8080**, không phải loopback trong container; socket không khớp address. Cần app owner bind đúng container interface hoặc dùng intended proxy architecture.

### Bài tập 14 — Kubernetes Service

Kubernetes Service `ClusterIP:8443` không xuất hiện trong host `ss -lnt`. Có đủ nói Service không mở cổng không?

**Đáp án:** Không. Service được dataplane translation; kiểm `Service.port/targetPort`, EndpointSlice, Pod listener, CNI policy và source client.

### Bài tập 15 — NetworkPolicy

Pod B LISTEN TCP/8080 và cùng-namespace client connect được, khác-namespace Pod A timeout. Nên kiểm gì?

**Đáp án:** NetworkPolicy ingress/egress và CNI effective enforcement/selectors, DNS/service routing, source identity; không thay listener vì một cohort được phép đã kết nối.

### Bài tập 16 — L7 proxy 502

Client kết nối TCP/443 thành công nhưng nhận HTTP 502; gateway logs “upstream connect refused” tới backend:8080. Port nào thực bị từ chối?

**Đáp án:** **Backend upstream TCP/8080** ở leg gateway→backend. Client frontend TCP/443 vẫn hoạt động. Phải điều tra selected target/socket/bind/REJECT ở backend leg.

### Bài tập 17 — Cloud SG và NACL

AWS SG inbound đã allow 8443. Stateless subnet NACL outbound deny response toward client ephemeral port. Client có thể timeout không?

**Đáp án:** Có. SG stateful không thay quy tắc NACL stateless. Kiểm hai chiều và effective network path theo client/server tuples.

### Bài tập 18 — Flow log ACCEPT

Cloud flow log ghi ACCEPT với SYN flow. Có đủ chứng minh server process listen và HTTP 200 không?

**Đáp án:** Không. Flow log thể hiện network filtering/telemetry tại scope, chưa chứng minh TCP SYN/ACK, TLS hoặc HTTP/application outcome.

### Bài tập 19 — Capture quality

Server-side tcpdump không thấy SYN, nhưng bạn bắt ở interface không phải route ingress thực và có packet drops. Có thể kết luận firewall transit DROP không?

**Đáp án:** Không. Phải xác minh capture point/netns, NAT/overlay, BPF filter, clock và drop count. Absence chỉ có giá trị khi coverage đủ.

### Bài tập 20 — Rule counter

nft INPUT có `ip saddr A tcp dport 8443 drop` nhưng rule không có `counter` expression. `nft list` không hiển thị counter tăng. Có chứng minh rule không match?

**Đáp án:** Không. Rule không tự đếm nếu chưa cấu hình counter; cần check effective action hoặc authorized scoped telemetry trong lab. Không gán absence của metric thành không match.

### Bài tập 21 — Chỉ thấy SYN phía client

Client PCAP thấy SYN retransmit ba lần, không thấy response. Server không có capture và không biết NAT/LB selection. Kết luận mức nào?

**Đáp án:** **Observed: connect không hoàn thành ở client**; nguyên nhân **Unknown**. Bước phân biệt tiếp là actual backend selection/tuple, server-side capture/flow logs và listener/policy status.

### Bài tập 22 — Lab cleanup

Sau khi chạy nft DROP/REJECT trong namespace `lab-server`, một kỹ sư đề xuất `sudo nft flush ruleset` trên host để dọn bài. Có đúng không?

**Đáp án:** Không. Đây là lệnh thay đổi toàn firewall host, nguy hiểm. Chỉ dọn `inet lab_filter` **bên trong lab-server**, dừng process lab, xóa đúng hai namespaces do chính bài lab tạo.

### Bài tập 23 — Positive và negative verification

Network owner thêm narrow allow cho authorized service A→B TCP/8443. Client A kết nối và HTTPS 200; client không được phép C cũng connect được. Có đạt recovery không?

**Đáp án:** **Không.** Negative security test fail chứng minh mở rộng quyền quá mức. Dừng/rollback theo plan, sửa scope đúng CIDR/identity/port và kiểm lại cả user success lẫn unauthorized deny.

### Bài tập 24 — Gỡ lỗi chưa được chứng minh

Một lập trình viên tăng connect timeout từ 2s lên 30s và restart server; requests chuyển từ timeout thành success. Có chứng minh firewall DROP là root cause không?

**Đáp án:** Không. Restart có thể tạo listener mới, refresh NAT/LB targets, reset connection pools hoặc thay routes; timeout dài hơn cũng che transient issues. Cần before/after evidence, một biến mỗi lần, time windows, listener/capture/firewall logs và alternate hypothesis.

## 31. Tổng kết bằng cây quyết định chẩn đoán

```mermaid
flowchart TD
  A["Client không connect được host:port"] --> B["Xác minh IP A/AAAA, TCP/UDP,<br/>namespace, proxy, NAT/LB"]
  B --> C{"Client TCP SYN có rời đúng interface?"}
  C -->|Không| D["Route/neighbor/OUTPUT,<br/>client app và capture point"]
  C -->|Có| E{"Client nhận gì?"}
  E -->|RST| F["Server ingress/egress PCAP<br/>ss listener và REJECT logs"]
  E -->|Không reply| G["Server ingress capture<br/>forward vs return path"]
  E -->|SYN/ACK| H["TCP connected:<br/>đi tới TLS/HTTP/gRPC"]
  F --> I{"Có listener đúng IP:port/netns?"}
  I -->|Không| J["No listener là ứng viên;<br/>định danh chính xác nguồn RST"]
  I -->|Có| K["Firewall REJECT, LB/proxy reset,<br/>process/stack behavior"]
  G --> L{"Server có thấy SYN?"}
  L -->|Không| M["Transit route/firewall/NAT/LB<br/>hoặc capture thiếu"]
  L -->|Có| N{"Server có phát SYN/ACK hoặc RST?"}
  N -->|Không| O["INPUT/eBPF/CNI filtering,<br/>stack/namespace state"]
  N -->|Có| P["Return path, conntrack/NACL<br/>hoặc active reset"]
  D --> Q["Thu bằng chứng và kiểm phản chứng"]
  J --> Q
  K --> Q
  M --> Q
  O --> Q
  P --> Q
  H --> Q
  Q --> R["Observed / Inferred / Confirmed<br/>đề xuất fix hẹp theo owner"]
  R --> S["Positive TCP/TLS/HTTP test<br/>+ negative security verification"]
```

**Sáu điều cần nhớ:**

1. **Cổng không lắng nghe** thường dẫn đến TCP reset khi SYN tới đúng host mà không bị filter trước; nhưng `Connection refused` cũng có thể do firewall REJECT, LB hoặc proxy.
2. **Firewall DROP** thường khiến client không nhận phản hồi và connect timeout; nhưng timeout còn có thể do route, neighbor, NAT, return path, overload hoặc sai capture point.
3. **Trạng thái `LISTEN` phải kiểm ở đúng IP, port, giao thức, IP family và network namespace.** Host port, container port, Kubernetes Service port và backend targetPort không luôn giống nhau.
4. **Ghép client/server PCAP, route, firewall rules và socket metadata** theo đúng flow/UTC time. Một RST source IP và một `ss` snapshot riêng lẻ không đủ kết luận mọi sự cố.
5. **Đừng lẫn TCP connect với TLS/HTTP business success.** SYN/ACK thành công chưa chứng minh SNI/cert, API authorization hoặc gRPC status đạt.
6. **Lab được phép tạo DROP/REJECT; production không được tắt bảo vệ để đoán.** Chỉ đề xuất narrow changes có chủ sở hữu, rollback, positive flow tests và negative security tests.

**Kết luận:** Để **phân biệt cổng không lắng nghe với gói bị firewall chặn**, hãy dùng chuỗi **client symptom → xác minh destination/transport → kiểm listener đúng namespace → PCAP SYN/RST/SYN-ACK hai đầu → đối chiếu policy và forward/return path → xác nhận nguồn reset hoặc điểm drop bằng bằng chứng độc lập**. Chỉ chọn biện pháp khắc phục khi đã khoanh vùng được đúng lớp và có phép thử bác bỏ; **không thay cấu hình mạng hoặc tắt firewall theo phỏng đoán**.















