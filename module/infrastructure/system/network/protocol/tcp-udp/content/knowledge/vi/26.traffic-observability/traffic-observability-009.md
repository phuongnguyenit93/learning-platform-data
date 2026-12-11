# Giới hạn của suy luận từ bản chụp một phía

Packet capture là bản ghi những packet mà một điểm quan sát nhìn thấy trong một khoảng thời gian. Nó rất hữu ích để kiểm tra handshake, sequence number, ACK, retransmission, kích thước packet và nhịp truyền. Tuy nhiên, **một bản capture tại một phía không phải là bản ghi đầy đủ của toàn bộ đường đi**. Nó chỉ cho thấy điều gì đã xuất hiện tại điểm bắt đó, theo cách công cụ và phần cứng thu thập dữ liệu.

Nếu client capture thấy SYN được gửi đi nhưng không thấy SYN-ACK quay về, ta biết client-side capture không ghi nhận SYN-ACK trong khoảng quan sát. Ta chưa thể kết luận SYN không đến server, server không trả lời, hay firewall cụ thể nào đã drop packet. Packet có thể mất ở bất kỳ hop nào, response có thể đi đường khác, capture có thể bỏ sót packet hoặc interface được chọn không nhìn thấy chiều về.

Muốn chẩn đoán chắc chắn, cần phân biệt **quan sát trực tiếp**, **suy luận phù hợp với quan sát** và **nguyên nhân đã được xác minh**. Kết hợp capture ở hai đầu hoặc nhiều hop với socket state, log ứng dụng, firewall/NAT counters, interface counters và timestamp đồng bộ sẽ giúp thu hẹp vị trí lỗi.

## 1. Capture chỉ quan sát tại một vantage point

Vantage point là vị trí mà packet được thu thập. Nó có thể là:

- Interface mạng trên máy client.
- Interface mạng trên server.
- Cổng WAN hoặc LAN của router/firewall.
- Switch SPAN/mirror port.
- Network TAP đặt trên một đoạn cáp.
- Virtual switch, container bridge hoặc interface tunnel.

Mỗi vị trí nhìn thấy một phần khác nhau của luồng:

```mermaid
flowchart LR
    C[Client] -->|A: capture client| R[Router / NAT / Firewall]
    R -->|B: capture LAN| S[Server]
    S -->|Response| R
    R -->|Response| C
    A1[Capture A] -.-> C
    B1[Capture B] -.-> S
    R1[Capture WAN/LAN] -.-> R
```

Ví dụ, capture tại client có thể thấy packet trước khi nó rời khỏi NIC hoặc sau khi nó được giao lên network stack, tùy cơ chế capture. Capture tại server chỉ thấy packet đã đến điểm thu trên server; nó không cho biết packet đã đi qua những hop nào trước đó. Capture ở WAN gateway có thể thấy địa chỉ public trước DNAT, trong khi capture ở LAN sau DNAT thấy địa chỉ private đã được dịch.

Do đó, khi đọc capture, luôn hỏi:

1. Capture được lấy ở máy nào và interface nào?
2. Nó nằm trước hay sau NAT, firewall, proxy hoặc tunnel?
3. Nó quan sát chiều inbound, outbound hay cả hai?
4. Packet được bắt ở network stack, virtual switch, NIC hay wire?
5. Khoảng thời gian bắt có bao phủ toàn bộ sự kiện không?

Không có câu trả lời cho các câu hỏi này thì một packet trace rời rạc rất dễ bị diễn giải quá mức.

## 2. Điều một bản capture có thể chứng minh

Nếu capture hợp lệ, không bị mất packet và đúng điểm đo, nó có thể chứng minh packet đã được quan sát tại điểm đó với các trường được giải mã.

Ví dụ:

- Có SYN với source/destination IP và port cụ thể trong capture.
- Có SYN-ACK xuất hiện tại interface đang bắt.
- Một TCP segment có sequence number, ACK number, flags và window field cụ thể.
- Một UDP datagram với source/destination port và length cụ thể được quan sát.
- Hai packet xuất hiện cách nhau một khoảng thời gian theo timestamp của capture.
- Một packet mang payload nhìn thấy được hoặc payload bị cắt theo snap length.

Nhưng capture một phía thường không chứng minh:

- Packet đã đến ứng dụng ở đầu bên kia.
- Ứng dụng đã đọc, parse hoặc xử lý payload.
- Packet không xuất hiện trong capture đồng nghĩa nó không tồn tại trên mạng.
- Một firewall cụ thể đã drop packet.
- Một TCP retransmission chắc chắn do packet trước bị mất trên đường truyền.
- Một datagram UDP không có trong capture chắc chắn bị mất ở mạng.
- Một timestamp tại một host chính là thời điểm packet xuất hiện trên wire.

Sự khác biệt nằm giữa “không thấy tại điểm bắt” và “không xảy ra”. Hai mệnh đề này không tương đương.

## 3. Ví dụ TCP: thấy SYN nhưng không thấy SYN-ACK

Giả sử client chạy:

```bash
curl --connect-timeout 5 https://198.51.100.20:443/
```

Capture tại client ghi nhận:

```text
10.0.0.15:51000 -> 198.51.100.20:443  SYN
10.0.0.15:51000 -> 198.51.100.20:443  SYN retransmission
10.0.0.15:51000 -> 198.51.100.20:443  SYN retransmission
```

Không có SYN-ACK xuất hiện trong cùng capture. Điều quan sát được là client-side capture đã ghi SYN và các lần gửi SYN lại, nhưng không ghi nhận SYN-ACK quay về trong khoảng đó.

Các khả năng vẫn còn mở:

- SYN không rời được host do lỗi local, route hoặc driver sau điểm capture.
- SYN rời client nhưng bị drop trên đường đi.
- SYN đến server nhưng firewall/server không phản hồi.
- Server gửi SYN-ACK nhưng packet bị drop trên đường về.
- Response đi qua interface khác hoặc đường bất đối xứng mà capture không quan sát.
- Capture bỏ sót SYN-ACK do filter, buffer overflow, interface sai hoặc khoảng bắt không phù hợp.

Không thể chỉ từ capture client kết luận “server down” hoặc “firewall chặn port”. Bước tiếp theo là kiểm tra route/socket phía client, capture ở WAN/LAN gateway và capture phía server trong cùng lần thử.

## 4. Ví dụ TCP: thấy SYN-ACK ở một phía nhưng client vẫn timeout

Nếu capture tại server thấy SYN đến và server phát SYN-ACK, điều đó chứng minh server-side capture đã quan sát SYN và SYN-ACK tại điểm đó. Nó chưa chứng minh client đã nhận SYN-ACK.

Nếu client không ghi nhận SYN-ACK, response có thể bị mất sau server capture point, bị NAT/firewall drop, đi sai return route hoặc bị bỏ sót tại client capture. Kiểm tra route hai chiều và capture tại gateway giúp xác định response đi đến đâu.

Nếu client capture thấy SYN-ACK nhưng không thấy ACK cuối, có thể client stack không gửi ACK, packet ACK bị mất sau điểm capture, capture thiếu packet hoặc client process/socket đã bị hủy. Cần đối chiếu socket state và packet ở server để biết server có nhận ACK cuối hay không.

Handshake TCP là:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: SYN
    S->>C: SYN-ACK
    C->>S: ACK
    Note over C,S: Ba bước phải được quan sát ở các điểm phù hợp
```

Một capture chỉ thấy một hoặc hai bước không đủ để mô tả đầy đủ trạng thái ở cả hai endpoint. Cùng một packet có thể được quan sát ở một điểm nhưng bị mất trước điểm tiếp theo.

## 5. ACK và retransmission cần được diễn giải thận trọng

TCP ACK là xác nhận ở tầng vận chuyển. ACK number thường xác nhận byte tiếp theo mà receiver đang chờ; ACK có thể là cumulative và có thể mang SACK information. ACK không xác nhận ứng dụng đã đọc hoặc xử lý byte.

Khi capture cho thấy duplicate ACK hoặc retransmission:

- Có thể đã xảy ra loss trên đường truyền.
- Có thể packet đến sai thứ tự khiến receiver lặp ACK cho byte còn thiếu.
- ACK có thể bị mất, khiến sender gửi lại dù receiver đã nhận dữ liệu.
- Capture có thể bỏ sót một segment và làm công cụ suy ra gap không chính xác.
- TSO/GSO/GRO/LRO có thể làm packet nhìn thấy ở host khác với segment/frame trên wire.

Wireshark dùng heuristic để gắn nhãn như **TCP Retransmission**, **Fast Retransmission**, **Duplicate ACK** hoặc **Previous segment not captured**. Đây là phân tích dựa trên packet quan sát được, không phải bằng chứng độc lập xác định nguyên nhân vật lý.

### Ví dụ: ACK bị mất khác với data bị mất

Giả sử sender gửi byte sequence 1000–1999. Receiver nhận đủ dữ liệu và gửi ACK 2000, nhưng ACK bị mất trên đường về. Sender không thấy ACK trong thời gian chờ nên có thể retransmit byte 1000–1999. Receiver nhận segment trùng, loại phần byte đã có và gửi ACK lại.

Nếu chỉ capture ở sender, có thể thấy retransmission và không thấy ACK đầu tiên. Điều đó không chứng minh receiver chưa từng nhận data. Capture ở receiver có thể cho thấy data đầu tiên đã đến và ACK đã được phát.

## 6. UDP: không có ACK chuẩn để xác định mất gói

UDP cơ bản không có sequence number, ACK hoặc retransmission ở tầng vận chuyển. Vì vậy, một capture phía sender cho thấy datagram được đưa tới điểm capture không chứng minh receiver đã nhận nó. Một capture phía receiver không thấy datagram cũng chưa đủ để xác định datagram mất ở mạng, bị firewall lọc hay bị capture bỏ sót.

Để đo loss/reordering/duplicate ở ứng dụng UDP, payload nên có:

- Message ID hoặc sequence number.
- Timestamp hoặc deadline nếu cần phân tích độ trễ.
- Session/flow identifier khi có nhiều luồng.
- Cơ chế phản hồi hoặc telemetry ở receiver nếu cần xác nhận giao nhận.

Ví dụ sender phát sequence 100, 101, 102, 103; receiver chỉ ghi nhận 100, 102, 103. Ta có thể nói receiver application/capture không ghi nhận sequence 101 trong phạm vi quan sát. Muốn kết luận datagram 101 bị mất trên mạng, phải loại trừ capture drop, filter, socket overflow, firewall drop và các trường hợp ứng dụng bỏ qua datagram.

Nếu ứng dụng nhận datagram 101 sau 102, đó là reordering. Nếu nhận hai lần cùng sequence 102, đó là duplicate ở phạm vi quan sát của ứng dụng; cần xác định duplicate phát sinh từ retry ứng dụng, network duplication hay cách capture.

## 7. NAT, firewall và proxy làm thay đổi những gì capture nhìn thấy

Một NAT có thể thay đổi source/destination IP và port. Capture trước NAT và sau NAT vì vậy có tuple khác nhau dù packet thuộc cùng một luồng logic.

| Điểm bắt | Tuple có thể nhìn thấy |
|---|---|
| LAN trước SNAT | 10.0.0.15:51000 -> 198.51.100.20:443 |
| WAN sau SNAT | 203.0.113.8:62001 -> 198.51.100.20:443 |
| Server sau DNAT | Có thể thấy public source và private destination tùy NAT rule |
| Sau reverse proxy | Server backend thấy proxy IP/port thay vì client socket gốc |

Khi so sánh capture ở hai phía, không chỉ ghép theo IP/port. Cần xem timestamp, protocol, TCP sequence/ACK, payload length, NAT conntrack state và log mapping. Với proxy TCP termination, kết nối client-to-proxy và proxy-to-server là **hai TCP connection riêng**, sequence number và handshake độc lập.

Firewall có thể drop packet sau khi capture tại interface ingress. Nếu capture thấy packet đi vào router nhưng không thấy ở interface egress, có thể nghi ngờ filtering, routing, NAT hoặc forwarding failure; cần kiểm tra firewall counters/log và route để phân biệt.

Một capture tại server không cho biết firewall upstream đã nhận packet hay chưa. Một capture tại WAN router không chứng minh packet đã được chuyển đến server.

## 8. Encryption che khuất nội dung ứng dụng

TLS mã hóa payload ứng dụng. Capture vẫn có thể cho thấy IP/port, TCP sequence/ACK, kích thước packet, thời điểm, retransmission và một phần metadata handshake, nhưng nội dung HTTP hoặc RPC bên trong thường không đọc được nếu không có khóa giải mã phù hợp.

QUIC chạy trên UDP và mã hóa phần lớn thông tin transport/application sau handshake. Một capture UDP có thể cho biết datagram size, timing, địa chỉ và một số header bits, nhưng không tự tiết lộ stream frame hay message nghiệp vụ.

Khi cần biết ứng dụng đã gửi/nhận message gì, kết hợp:

- Application logs với request/trace ID.
- Metrics về số byte/message đã parse và xử lý.
- TLS/QUIC key log trong môi trường kiểm thử được phép nếu cần giải mã capture.
- Proxy logs hoặc tracing tại điểm TLS termination.
- Server/client instrumentation để ghi nhận trạng thái nghiệp vụ.

Không suy ra “ứng dụng không gửi request” chỉ vì payload trong Wireshark hiển thị encrypted data hoặc không giải mã được.

## 9. Offload khiến host capture khác với wire capture

NIC và kernel có thể thực hiện các tối ưu như:

- **TSO (TCP Segmentation Offload):** host giao buffer lớn cho NIC; NIC chia thành nhiều TCP segment khi phát ra wire.
- **GSO (Generic Segmentation Offload):** kernel trì hoãn phân đoạn packet đến tầng thấp hơn.
- **GRO (Generic Receive Offload):** kernel gộp nhiều packet nhận thành một buffer lớn hơn.
- **LRO (Large Receive Offload):** NIC/driver gộp packet nhận theo cơ chế hỗ trợ.
- **Checksum offload:** NIC tính hoặc kiểm tra checksum thay cho CPU.

Vì vậy, host capture có thể thấy packet lớn hơn MTU, packet gộp hoặc checksum có vẻ sai ở chiều outbound trước khi NIC tính checksum thật. Đây không nhất thiết là lỗi trên wire.

Nếu cần xác minh kích thước frame thực tế, packet segmentation hoặc checksum trên đường truyền, dùng TAP hoặc SPAN ở vị trí thích hợp, hoặc tạm kiểm tra trong môi trường lab với offload được kiểm soát. Không tắt offload tùy tiện trên hệ thống production vì có thể ảnh hưởng CPU và hiệu năng.

## 10. Capture cũng có thể bị mất packet

Không phải mọi packet loss hiển thị trong phân tích đều là network loss. Bản thân quá trình capture có thể bỏ packet:

- Kernel capture buffer/ring buffer không đủ lớn.
- CPU không xử lý kịp packet rate.
- Capture filter loại packet cần xem.
- Snap length quá ngắn làm payload bị truncate.
- NIC/driver drop packet trước khi packet đến capture hook.
- SPAN/mirror port bị oversubscribe khi tổng traffic vượt tốc độ cổng mirror.
- Capture process ghi đĩa chậm hoặc storage đầy.
- Chỉ bắt một interface trong khi traffic đi qua interface khác.

Phân biệt:

- **Network loss:** packet không đến endpoint do mất trên đường truyền hoặc bị thiết bị mạng loại bỏ.
- **Capture loss:** packet có thể đã đi qua điểm mạng nhưng công cụ không ghi lại được.
- **Application/socket drop:** packet đến host nhưng bị firewall, socket buffer, kernel queue hoặc ứng dụng loại bỏ trước khi xử lý.

Khi dùng tcpdump, kiểm tra thống kê packet received by filter, packets captured và packets dropped by kernel ở cuối phiên. Cách đếm cụ thể phụ thuộc OS/libpcap. Nếu capture báo drop, không nên dùng khoảng trống trong trace làm bằng chứng packet bị mất trên mạng.

## 11. Capture filter, display filter và snap length

Capture filter quyết định packet nào được thu vào file. Display filter chỉ quyết định packet nào được hiển thị sau khi đã capture.

Ví dụ capture filter BPF:

```bash
sudo tcpdump -i eth0 -nn -s 0 -w client.pcap 'host 198.51.100.20 and tcp port 443'
```

Filter này chỉ lưu traffic TCP port 443 có một đầu là host chỉ định. Nếu sự cố liên quan DNS, ICMP hoặc traffic UDP khác, file capture sẽ không chứa chúng.

Ví dụ Wireshark display filter:

```text
tcp.stream eq 0
tcp.analysis.retransmission
tcp.analysis.duplicate_ack
udp.port == 5353
icmp || icmpv6
```

Display filter có thể thay đổi để xem packet khác trong cùng file; capture filter đã loại packet thì không thể khôi phục từ file đó.

Snap length (tham số -s) giới hạn số byte được lưu cho mỗi packet. -s 0 thường yêu cầu libpcap lấy toàn bộ packet theo khả năng nền tảng; capture toàn bộ payload có thể tạo file lớn và lưu dữ liệu nhạy cảm. Nếu chỉ cần header, snap length ngắn hơn có thể đủ, nhưng không thể phân tích payload hoặc một số giao thức ứng dụng.

## 12. Timestamp và giới hạn đo latency

Timestamp trong capture là thời điểm packet được ghi nhận theo clock của thiết bị/capture stack. Nó có thể là software timestamp hoặc hardware timestamp; vị trí và độ chính xác khác nhau.

Một capture một phía có thể đo khoảng thời gian giữa các packet được quan sát tại chính điểm đó, chẳng hạn inter-arrival time hoặc thời gian giữa SYN và SYN-ACK nếu cả hai chiều đều đi qua điểm bắt. Nhưng nó không tự đo one-way latency từ client đến server vì không có timestamp ở hai đầu.

Để so sánh timestamp giữa hai máy:

- Đồng bộ clock bằng NTP/PTP phù hợp với độ chính xác cần thiết.
- Ghi rõ sai số clock và loại timestamp (software/hardware).
- Ưu tiên hardware timestamp nếu cần đo chính xác trên wire và thiết bị hỗ trợ.
- Đảm bảo hai capture có cùng mốc thời gian và không bị clock step giữa phiên.

RTT có thể được ước lượng tại một endpoint nếu capture quan sát được packet gửi và phản hồi tương ứng, nhưng cần nhận diện đúng cặp packet. TCP delayed ACK, cumulative ACK, piggybacking và retransmission có thể làm cách ghép đơn giản bị sai.

## 13. Sampling và bộ đếm interface cũng có giới hạn

Một số hệ thống lấy mẫu packet thay vì capture mọi packet để giảm chi phí. Sampling hữu ích cho xu hướng và traffic profile, nhưng có thể bỏ qua burst ngắn, flow nhỏ hoặc packet hiếm. Không dùng sampled trace để khẳng định một packet cụ thể đã hoặc chưa xuất hiện.

Interface counters như RX/TX bytes, packets, errors và drops thường là counter tổng hợp theo interface hoặc queue. Chúng không nhất thiết phân biệt ứng dụng, flow, retransmission hay payload hữu ích. Bộ đếm có thể reset khi interface/device restart và phạm vi tính byte tùy driver.

Khi so sánh counter theo thời gian, lấy delta giữa hai lần đọc và ghi nhận thời điểm, trạng thái interface, reset/reboot và đơn vị. Để quy cho một flow, cần lọc theo 5-tuple hoặc dùng flow telemetry tương ứng.

## 14. Ghép flow giữa nhiều điểm quan sát

Khi có capture ở client, gateway và server, hãy xây dựng timeline và ghép packet theo thông tin phù hợp:

1. Protocol và 5-tuple (source/destination IP, source/destination port, protocol).
2. TCP sequence number, ACK number, flags và payload length.
3. UDP payload ID/sequence number do ứng dụng cung cấp.
4. Timestamp, có tính đến clock offset và sai số.
5. NAT mapping/conntrack entry khi tuple thay đổi.
6. Proxy connection ID hoặc trace/request ID khi proxy kết thúc và tạo TCP connection mới.

Không phải mọi packet ở hai capture đều có tuple giống nhau. NAT đổi tuple; proxy tạo hai connection; tunnel thêm header; load balancer có thể thay đổi đường đi. Nếu ghép chỉ bằng source/destination port, có thể nối nhầm các flow tái sử dụng port theo thời gian.

### Ví dụ timeline hai phía

| Thời điểm | Client capture | Server capture | Nhận định |
|---|---|---|---|
| t0 | SYN đi ra | Không thấy SYN | Packet có thể chưa tới server hoặc server capture không thấy |
| t1 | SYN retransmission | SYN xuất hiện | Có độ trễ hoặc packet đầu không được ghi nhận ở server |
| t2 | Không thấy SYN-ACK | SYN-ACK đi ra | Response rời server capture point nhưng chưa thấy ở client |
| t3 | Không thấy ACK cuối | SYN retransmission | Cần kiểm tra response path và client-side capture |

Bảng này chỉ minh họa cách ghép trace. Chỉ khi capture coverage, timestamps và mapping đã được xác minh mới có thể kết luận packet bị mất giữa hai điểm.

## 15. Quy trình điều tra khi chỉ có một capture

Nếu hiện tại chỉ có capture một phía, hãy làm theo thứ tự:

1. Ghi rõ host, interface, vị trí trước/sau NAT/proxy và hướng capture.
2. Xác minh thời điểm bắt đầu/kết thúc có bao phủ toàn bộ sự cố.
3. Kiểm tra capture filter, snap length, capture drop counters và file completeness.
4. Xác định flow bằng protocol, địa chỉ, port và thời gian.
5. Với TCP, đọc handshake, sequence/ACK, window, FIN/RST và retransmission theo timeline.
6. Với UDP, tìm sequence/message ID hoặc application telemetry; nếu không có, ghi rõ giới hạn phát hiện loss.
7. Đối chiếu socket state và application logs tại chính host capture.
8. Ghi các giả thuyết có thể giải thích trace, phân biệt giả thuyết nào được hỗ trợ và giả thuyết nào chưa kiểm chứng.
9. Đề xuất capture bổ sung ở điểm kế tiếp trên đường đi hoặc tại peer.
10. Không gán nguyên nhân cho firewall, ISP, server hay ứng dụng nếu chưa có bằng chứng tại ranh giới liên quan.

## 16. Quy trình capture đa điểm để xác minh

Khi có thể thu thập thêm dữ liệu, thực hiện một lần thử có kiểm soát:

1. Ghi lại thời điểm bắt đầu, client/server IP, port, protocol và request/trace ID.
2. Bắt đồng thời tại client và server; thêm WAN/LAN gateway nếu nghi NAT/firewall.
3. Dùng capture filter đủ rộng để không loại mất ICMP, TCP control packets hoặc UDP liên quan.
4. Dùng snap length phù hợp với mục tiêu; bảo vệ file capture vì payload có thể chứa dữ liệu nhạy cảm.
5. Ghi thống kê capture drop và interface drop ở mỗi điểm.
6. Đồng bộ clock hoặc ghi rõ clock offset.
7. Tạo một request duy nhất với ID dễ tương quan và ghi timestamp ở ứng dụng hai đầu.
8. So sánh packet tại từng ranh giới: ingress, egress, sau NAT và tại socket endpoint.
9. Đối chiếu firewall logs, conntrack/NAT state, socket queues và application logs.
10. Lặp lại một lần sau khi thay đổi một yếu tố để xác nhận giả thuyết.

Nếu capture tại gateway thấy packet ingress nhưng không có egress, kiểm tra forwarding, ACL/firewall, NAT rule, route và counter drop ở gateway. Nếu gateway egress thấy packet nhưng server không thấy, kiểm tra switch/VLAN, host NIC, host firewall và capture configuration trên server. Nếu server thấy packet nhưng ứng dụng không xử lý, kiểm tra socket bind, receive queue, parser, process và log ứng dụng.

## 17. Công cụ hữu ích

### Linux

Capture:

```bash
sudo tcpdump -i eth0 -nn -s 0 -B 4096 -w trace.pcap 'host 198.51.100.20'
```

Kiểm tra interface và socket:

```bash
ip -s link show dev eth0
ss -ti
ss -u -a -m
```

Tham số -B 4096 yêu cầu buffer capture lớn hơn theo đơn vị KiB trên các phiên bản tcpdump/libpcap hỗ trợ. Nó có thể giảm capture drop nhưng không bảo đảm không mất packet. Hãy kiểm tra thống kê cuối phiên và tài nguyên CPU/disk.

### Windows

Windows có thể dùng Wireshark/Npcap hoặc Packet Monitor (pktmon) để thu thập packet ở các component mạng khác nhau. Cú pháp và khả năng lọc phụ thuộc phiên bản Windows. Khi so sánh với capture Linux, ghi rõ interface/component và vị trí bắt để không coi hai điểm quan sát là tương đương.

### Wireshark

Các display filter thường dùng:

| Filter | Công dụng |
|---|---|
| tcp.stream eq 0 | Theo dõi một TCP stream |
| tcp.flags.syn == 1 | Tìm segment có SYN |
| tcp.analysis.retransmission | Xem retransmission được công cụ suy luận |
| tcp.analysis.duplicate_ack | Xem duplicate ACK được nhận diện |
| tcp.window_size | Xem thông tin window được giải mã |
| udp | Xem datagram UDP |
| icmp || icmpv6 | Xem thông báo ICMP/ICMPv6 |

Các nhãn tcp.analysis.* là heuristic dựa trên trace hiện có. Đọc packet lân cận và xác minh capture drop trước khi xem chúng là bằng chứng loss trên mạng.

## 18. Bảo mật và quyền riêng tư khi thu packet

Packet capture có thể chứa thông tin nhạy cảm:

- Cookie, token hoặc header xác thực nếu traffic không được mã hóa.
- Payload nghiệp vụ, dữ liệu cá nhân hoặc thông tin định danh.
- DNS query, địa chỉ IP nội bộ và topology mạng.
- Metadata TLS/QUIC như endpoint, timing và kích thước traffic.

Chỉ capture ở phạm vi và thời gian cần thiết, giới hạn quyền truy cập file, bảo vệ khi truyền/lưu trữ và đặt retention phù hợp. Nếu chỉ cần chẩn đoán header, cân nhắc snap length ngắn hơn hoặc capture filter chính xác. Không gửi capture chứa dữ liệu nhạy cảm ra ngoài tổ chức khi chưa có phê duyệt.

## 19. Những hiểu lầm thường gặp

**“Không thấy packet trong capture nghĩa là packet không được gửi.”** Không đúng. Packet có thể đi qua interface khác, bị capture filter loại, bị capture drop hoặc nằm ngoài khoảng thời gian bắt.

**“Thấy SYN ở client nghĩa là server đã nhận SYN.”** Không đúng. Capture client chỉ chứng minh packet được quan sát ở điểm client; cần capture phía server hoặc gateway để xác minh packet đã đến.

**“Không thấy SYN-ACK nghĩa là server không phản hồi.”** Không đúng. Response có thể mất trên đường về, đi đường khác hoặc bị capture bỏ sót.

**“Wireshark đánh dấu retransmission nghĩa là mạng chắc chắn làm mất segment trước.”** Không đúng. Có thể do loss, reordering, ACK loss, capture loss hoặc offload artifacts.

**“UDP datagram không có ở capture receiver nghĩa là mạng đã drop.”** Không đúng. Có thể bị lọc, socket overflow, ứng dụng bỏ qua hoặc capture không ghi nhận.

**“Capture tại host luôn giống packet trên dây.”** Không đúng. TSO/GSO/GRO/LRO và checksum offload có thể thay đổi cách packet xuất hiện trong capture host.

**“Một capture có thể đo chính xác one-way latency.”** Không đúng nếu không có timestamp ở hai đầu và đồng bộ clock phù hợp.

**“Capture hai đầu luôn ghép được bằng IP/port.”** Không đúng khi có NAT, proxy, tunnel, load balancer hoặc port reuse; cần thêm sequence, mapping và ID ứng dụng.

## 20. Checklist trước khi kết luận từ packet trace

Trước khi ghi kết luận sự cố:

1. Xác định chính xác vantage point, interface, chiều và vị trí trước/sau middlebox.
2. Xác minh capture filter, snap length, thời gian bắt và packet-drop counters.
3. Phân biệt packet được quan sát với packet được suy luận là đã đến endpoint.
4. Với TCP, kiểm tra handshake, sequence/ACK, retransmission, window và socket state.
5. Với UDP, dùng sequence ID/telemetry để phân biệt loss, duplicate và reordering.
6. Xem xét NAT, firewall, proxy, asymmetric routing và tunnel.
7. Kiểm tra encryption và giới hạn nội dung có thể giải mã.
8. Xem xét TSO/GSO/GRO/LRO, checksum offload và SPAN oversubscription.
9. Kiểm tra timestamp, clock offset và loại timestamp trước khi tính latency.
10. Ghép capture với application logs, interface counters và middlebox state.
11. Nêu rõ mức độ chắc chắn: quan sát trực tiếp, giả thuyết phù hợp hay nguyên nhân đã xác minh.
12. Nếu cần kết luận end-to-end, thu thập capture ở các ranh giới tiếp theo và tại endpoint đối diện.

Một packet capture một phía là bằng chứng hữu ích về những gì điểm quan sát đã ghi nhận, nhưng nó không phải toàn cảnh của kết nối. Diễn giải đúng cần gắn mọi nhận định với vantage point, kiểm tra khả năng capture bị mất hoặc biến đổi, và xác minh đường đi ở các điểm liên quan. Khi không đủ dữ liệu, kết luận chính xác nhất là nêu điều đã quan sát, các giả thuyết còn mở và capture bổ sung cần thiết để phân biệt chúng.
