# Giả mạo địa chỉ nguồn và giới hạn tin cậy danh tính

Địa chỉ IP nguồn cho biết packet được khai báo là đến từ đâu trên mạng. Nó hữu ích cho định tuyến, lọc và chẩn đoán, nhưng tự nó không chứng minh ai đã tạo packet. Một thiết bị có thể gửi packet mang địa chỉ nguồn không thuộc về nó nếu mạng không kiểm tra phù hợp. Hiện tượng này gọi là **IP source spoofing**.

UDP đặc biệt cần thận trọng vì không có handshake ở tầng vận chuyển để kiểm tra đường về trước khi ứng dụng xử lý datagram. TCP có three-way handshake, nhờ đó một kết nối thông thường cần hoàn tất trao đổi hai chiều trước khi được xem là established; điều này làm giả mạo mù từ ngoài đường truyền khó hơn, nhưng không biến địa chỉ IP thành danh tính đã xác thực. Cả TCP lẫn UDP đều cần cơ chế xác thực phù hợp nếu ứng dụng phải biết peer là ai.

Sau bài học, bạn có thể:

- Phân biệt địa chỉ nguồn được khai báo với danh tính đã được xác thực.
- Giải thích vì sao UDP dễ bị giả mạo nguồn trong một số mạng.
- Mô tả giới hạn bảo vệ của TCP three-way handshake.
- Giải thích vì sao UDP checksum không chống giả mạo.
- Nhận biết rủi ro reflection/amplification và các biện pháp giảm thiểu.
- Mô tả ingress/egress filtering, BCP 38/84 và uRPF ở mức phòng thủ.
- Thiết kế xác thực ứng dụng bằng MAC, DTLS, TLS hoặc IPsec phù hợp ngữ cảnh.
- Dùng firewall, packet capture, log và telemetry để điều tra dấu hiệu spoofing.

## 1. Địa chỉ IP nguồn nói lên điều gì?

Trong IP header, trường Source Address chứa địa chỉ nguồn mà packet khai báo. Router thường dùng địa chỉ đích để định tuyến; địa chỉ nguồn hỗ trợ phản hồi, lọc chính sách và chẩn đoán. Nhưng header IP không có chữ ký mật mã mặc định chứng minh trường Source Address được ghi bởi chủ sở hữu địa chỉ đó.

Ví dụ, một UDP server nhận datagram có source IP `198.51.100.25`. Server có thể ghi địa chỉ này vào log và gửi phản hồi đến đó. Tuy nhiên, chỉ từ source IP, server không thể kết luận người gửi thật sự kiểm soát host `198.51.100.25`.

Địa chỉ nguồn có thể không đáng tin vì:

- Packet có thể được tạo với source address giả nếu mạng cho phép packet đó đi ra.
- Một host có thể dùng địa chỉ hợp lệ nhưng đã bị chiếm quyền.
- NAT, proxy, VPN hoặc relay có thể làm địa chỉ quan sát được khác địa chỉ của ứng dụng ban đầu.
- Địa chỉ IP thường được cấp động, dùng chung hoặc thay đổi khi thiết bị đổi mạng.
- Một địa chỉ hợp lệ xác định một điểm định tuyến hoặc giao diện mạng, không nhất thiết xác định một người dùng hay thiết bị cụ thể.

Vì vậy, source IP là một thuộc tính của packet và vị trí mạng. Nó có thể là tín hiệu hữu ích trong policy, nhưng không nên là bằng chứng xác thực duy nhất cho thao tác nhạy cảm.

## 2. IP source spoofing là gì?

IP source spoofing xảy ra khi packet được gửi với địa chỉ nguồn không phản ánh địa chỉ thực của nguồn phát. Có thể hình dung packet khai báo một địa chỉ của host khác, một địa chỉ không được định tuyến hoặc một địa chỉ thuộc mạng khác.

Điều kiện để packet giả mạo đi xa thường phụ thuộc vào mạng truy cập, router biên và chính sách lọc. Nhiều nhà mạng và mạng doanh nghiệp áp dụng lọc nguồn để ngăn packet có source address không hợp lệ rời khỏi mạng. Tuy nhiên, mức triển khai không đồng nhất; packet giả mạo vẫn có thể xuất hiện trong một số môi trường.

Hậu quả có thể gồm:

- Log và công cụ giám sát gán nhầm nguồn traffic.
- Hệ thống phản hồi gửi dữ liệu đến một bên không yêu cầu.
- Firewall rule dựa quá nhiều vào IP có thể bị lợi dụng.
- Dịch vụ UDP có thể bị dùng làm nguồn phản chiếu traffic đến nạn nhân khác.
- Điều tra sự cố trở nên khó khăn nếu nhầm source IP trong packet với danh tính thực.

Không phải mọi packet có địa chỉ nguồn bất thường đều là tấn công. Có thể có lỗi cấu hình, routing bất đối xứng, NAT, tunnel hoặc capture ở vị trí đặc biệt. Cần xác minh topology và điểm quan sát trước khi kết luận.

## 3. Vì sao UDP dễ bị giả mạo nguồn hơn?

UDP là giao thức datagram không kết nối. Sender có thể gửi datagram mà không cần thiết lập trạng thái kết nối với receiver. UDP header có source port và destination port, nhưng không có handshake, sequence number hoặc ACK bắt buộc.

Khi nhận UDP datagram, server thường thấy source IP và source port do packet mang theo. Nếu server gửi phản hồi, nó sử dụng tuple nguồn quan sát được làm địa chỉ đích. Nếu source address bị giả mạo, phản hồi có thể đi đến một host khác.

Các điểm cần nhớ:

- UDP không có cơ chế transport-level handshake để chứng minh sender nhận được phản hồi.
- UDP không có ACK mặc định để xác nhận peer đã nhận datagram.
- Source port không phải credential; giá trị port có thể được chọn bởi sender hoặc NAT.
- UDP checksum kiểm tra lỗi dữ liệu, không xác thực nguồn.
- Ứng dụng phải tự xác thực request nếu phản hồi hoặc hành động có giá trị bảo mật.

Điều này không có nghĩa UDP luôn không an toàn. UDP có thể được bảo vệ bằng DTLS, IPsec hoặc cơ chế xác thực ở tầng ứng dụng. Vấn đề là bản thân UDP không xác minh danh tính sender.

## 4. TCP handshake giúp gì và không giúp gì?

TCP thiết lập kết nối thông thường qua three-way handshake:

1. Client gửi SYN để yêu cầu kết nối.
2. Server phản hồi SYN-ACK.
3. Client gửi ACK để hoàn tất handshake.

Server chỉ xem kết nối là established sau khi quá trình bắt tay hoàn tất. Một nguồn ngoài đường truyền muốn hoàn tất kết nối cần nhận được phản hồi và gửi tiếp thông điệp phù hợp. Điều này tạo một kiểm tra **return-routability** ở mức transport: đường về đến địa chỉ nguồn được khai báo phải hoạt động đủ để hoàn tất bắt tay.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as TCP server
    C->>S: SYN
    S-->>C: SYN-ACK
    C->>S: ACK
    Note over C,S: Kết nối TCP được thiết lập
    C->>S: Application data
    S-->>C: Response
```

Tuy nhiên, handshake không phải xác thực mật mã:

- Nó không chứng minh người dùng là ai.
- Nó không chứng minh host đã được cấp quyền truy cập dịch vụ.
- Nó không bảo vệ nội dung ứng dụng khỏi người có khả năng quan sát hoặc can thiệp trên đường truyền.
- Một bên nằm trên đường truyền hoặc một host đã bị kiểm soát vẫn có thể tương tác với kết nối.
- Một kết nối TCP hợp lệ vẫn có thể đến từ máy bị chiếm quyền hoặc bot.

Do đó, TCP handshake giúp kiểm tra khả năng trao đổi hai chiều và quản lý trạng thái transport. Ứng dụng vẫn cần TLS hoặc cơ chế xác thực khác để xác minh peer và bảo vệ dữ liệu.

## 5. UDP checksum không xác thực source IP

UDP checksum tính trên UDP header, payload và pseudo-header IP. Pseudo-header bao gồm địa chỉ nguồn/đích, protocol và độ dài. Điều này giúp phát hiện một số lỗi dữ liệu hoặc thay đổi ngoài ý muốn trong quá trình truyền.

Nhưng checksum không dùng khóa bí mật. Một sender có thể tạo packet với source IP đã chọn và tính checksum phù hợp với packet đó. Vì vậy:

- Checksum hợp lệ không chứng minh source IP thuộc về sender.
- Checksum hợp lệ không chứng minh payload chưa bị sửa có chủ đích.
- Checksum không chống replay.
- Checksum không xác nhận peer đã nhận hoặc xử lý datagram.

Checksum là cơ chế phát hiện lỗi, không phải cơ chế xác thực. Nếu cần chống giả mạo, phải dùng bằng chứng mật mã gắn với một khóa hoặc credential mà bên gửi hợp lệ sở hữu.

## 6. Reflection và amplification

Một dịch vụ có thể trở thành nguồn **reflection** khi nhận request từ một nguồn giả mạo rồi gửi response đến địa chỉ nguồn được khai báo. Nếu response lớn hơn request, tỷ lệ byte phản hồi so với byte yêu cầu được gọi là amplification factor.

Rủi ro xuất hiện khi dịch vụ:

- Nhận UDP request mà không xác minh khả năng nhận phản hồi của requester.
- Trả response lớn cho request nhỏ.
- Phản hồi cho các truy vấn có thể tạo nhiều dữ liệu bổ sung.
- Cho phép truy cập công khai vào chức năng vốn chỉ dành cho mạng nội bộ.
- Không có rate limit hoặc giới hạn tổng response.

Reflection có thể làm traffic phản hồi hướng đến một host không hề gửi request. Amplification làm tăng lượng traffic mà dịch vụ phản hồi phát ra so với lượng request nhận vào. Đây là lý do các dịch vụ UDP công khai cần thiết kế response cẩn thận.

Biện pháp phòng thủ ở phía dịch vụ:

- Chỉ cung cấp chức năng cần thiết cho mạng công khai; giới hạn truy vấn quản trị/nội bộ.
- Giữ response nhỏ khi requester chưa được xác minh.
- Dùng cookie hoặc challenge có tính xác thực trước khi gửi response lớn.
- Rate limit theo client, subnet, credential và tổng lưu lượng.
- Áp dụng quota cho response bytes và số request đồng thời.
- Không phản hồi các packet sai định dạng hoặc có source address không hợp lệ.
- Theo dõi response/request ratio và traffic bất thường.

Cookie/challenge cần được thiết kế bằng primitive mật mã phù hợp, có thời hạn và ràng buộc với request/địa chỉ cần thiết. Không tự tạo token ngẫu nhiên yếu hoặc dùng checksum làm bằng chứng xác thực.

## 7. Ingress filtering và egress filtering

Lọc source address ở biên mạng là một trong những biện pháp quan trọng để giảm spoofing.

- **Ingress filtering:** tại điểm packet đi vào miền mạng được bảo vệ (thường là giao diện hướng khách hàng của ISP/doanh nghiệp), kiểm tra source prefix có được phép xuất hiện từ giao diện đó hay không.
- **Egress filtering:** tại điểm packet rời miền mạng được quản lý, kiểm tra source address có thuộc các prefix mà miền mạng được phép phát ra hay không.

BCP 38 khuyến nghị lọc packet có source address không hợp lệ ở biên mạng để giảm khả năng một mạng phát tán packet giả mạo. BCP 84 mở rộng hướng dẫn về lọc trong môi trường đa kết nối và định tuyến phức tạp.

Ví dụ, một mạng doanh nghiệp sở hữu prefix `203.0.113.0/24`. Router biên có thể áp dụng policy để packet đi ra từ mạng đó chỉ được mang source address thuộc prefix được cấp hoặc các prefix hợp lệ khác đã khai báo. Packet có source thuộc dải không liên quan sẽ bị loại bỏ.

Lọc nguồn cần dựa trên topology và quyền sở hữu prefix thật. Nếu policy quá chặt, nó có thể loại nhầm traffic hợp lệ trong môi trường multihoming hoặc asymmetric routing. Cần triển khai có kiểm thử và theo dõi counter drop.

## 8. uRPF và giới hạn của kiểm tra đường về

Unicast Reverse Path Forwarding (uRPF) là kỹ thuật router kiểm tra tính hợp lý của source address bằng cách tham chiếu bảng định tuyến. Tùy chế độ, router có thể yêu cầu đường tốt nhất quay về source đi qua chính interface nhận packet hoặc chỉ yêu cầu có route hợp lệ đến source.

Các chế độ khái quát:

- **Strict mode:** đường reverse route tốt nhất đến source phải khớp interface nhận packet. Phù hợp hơn với topology đối xứng.
- **Loose mode:** chỉ cần có route đến source trong bảng định tuyến; ít nghiêm ngặt hơn và có thể phù hợp một số mạng bất đối xứng.
- **Feasible-path variants:** một số nền tảng hỗ trợ kiểm tra nhiều đường khả thi để giảm false positive trong routing phức tạp.

uRPF có thể giảm packet giả mạo nhưng không phải phép xác thực người gửi. Một source IP hợp lệ vẫn có thể được dùng bởi host bị chiếm quyền. Strict uRPF cũng có thể gây false positive nếu đường đi bất đối xứng hoặc router không có đầy đủ route.

Chọn mode phải dựa trên routing design, multihoming, traffic engineering và khả năng quan sát. Theo dõi counter và thử nghiệm trước khi áp dụng rộng.

## 9. Firewall stateful không thay thế xác thực ứng dụng

Firewall stateful có thể theo dõi tuple nguồn/đích, protocol và trạng thái lưu lượng. Với TCP, firewall có thể theo dõi handshake và trạng thái kết nối. Với UDP, firewall thường tạo trạng thái tạm thời khi thấy datagram outbound hoặc traffic phù hợp.

Stateful filtering giúp giới hạn packet không thuộc luồng được cho phép, nhưng không chứng minh danh tính người dùng. Một packet có tuple phù hợp vẫn có thể đến từ ứng dụng không đáng tin, thiết bị bị chiếm quyền hoặc một peer được phép ở cấp mạng nhưng không được phép thực hiện thao tác cụ thể.

Các nguyên tắc:

- Dùng firewall để giảm bề mặt phơi bày và giới hạn nguồn/đích cần thiết.
- Không coi IP allowlist là cơ chế xác thực duy nhất cho API nhạy cảm.
- Xác thực session và quyền ở tầng ứng dụng.
- Giới hạn tốc độ và kích thước response cho cả TCP lẫn UDP.
- Ghi log theo connection/request ID đã xác thực thay vì chỉ theo source IP.

## 10. Xác thực ứng dụng bằng MAC hoặc chữ ký

Nếu hai ứng dụng chia sẻ khóa bí mật, có thể dùng Message Authentication Code (MAC), ví dụ HMAC, để xác minh payload được tạo bởi bên có khóa và chưa bị sửa kể từ khi MAC được tạo.

Một thông điệp có thể chứa:

```text
version | key-id | session-id | sequence | payload | authentication-tag
```

MAC phải bao phủ các trường quan trọng, bao gồm session ID, sequence number và payload. Nếu chỉ MAC payload mà bỏ qua metadata, attacker có thể thay đổi context của message mà tag vẫn còn hợp lệ theo phần được bảo vệ.

Với hệ thống dùng public/private key, chữ ký số có thể xác minh thông điệp đến từ chủ thể sở hữu private key. Chữ ký số thường có chi phí tính toán và kích thước lớn hơn MAC, nhưng không cần chia sẻ cùng một secret giữa mọi bên.

Không tự thiết kế thuật toán MAC, hash hoặc chữ ký. Dùng thư viện mật mã được duy trì, định dạng chuẩn và quy trình quản lý khóa rõ ràng.

## 11. Chống replay bằng sequence number, nonce và thời hạn

Một message có MAC hợp lệ vẫn có thể bị gửi lại nếu ứng dụng không kiểm tra freshness. Replay xảy ra khi một thông điệp hợp lệ trước đó được phát lại trong một ngữ cảnh mà nó không còn nên được chấp nhận.

Các cơ chế thường dùng:

- **Sequence number:** receiver nhớ số đã nhận gần nhất hoặc một cửa sổ số hợp lệ; từ chối message cũ/trùng.
- **Nonce:** giá trị dùng một lần hoặc khó đoán được gắn với challenge/response.
- **Timestamp và expiry:** giới hạn khoảng thời gian message có hiệu lực, kèm kiểm tra clock và cửa sổ cho phép.
- **Session ID:** gắn message với phiên đã xác thực để tránh phát lại qua phiên khác.
- **Idempotency key:** giúp thao tác có thể retry mà không thực hiện tác động nghiệp vụ nhiều lần.

Sequence number cần xử lý wrap-around và trạng thái restart. Timestamp cần cân nhắc lệch đồng hồ. Nonce cần được tạo đủ ngẫu nhiên và kiểm tra tính duy nhất trong phạm vi phù hợp. Những giá trị này phải được bảo vệ bằng MAC/chữ ký hoặc transport bảo mật; nếu không, attacker có thể sửa chúng.

## 12. Bảo vệ bằng TLS, DTLS và IPsec

Chọn cơ chế bảo vệ dựa trên transport và yêu cầu hệ thống:

| Cơ chế | Phạm vi | Đặc điểm |
|---|---|---|
| TLS | Kênh byte stream, thường chạy trên TCP | Mã hóa, integrity và xác thực server; có thể xác thực client bằng certificate |
| DTLS | Kênh datagram, phù hợp UDP | Cung cấp bảo vệ tương tự TLS cho datagram, có xử lý mất/lặp/sai thứ tự theo thiết kế DTLS |
| IPsec ESP | Lớp IP | Bảo vệ packet theo policy, có thể mã hóa và xác thực traffic giữa host/gateway |
| MAC ở tầng ứng dụng | Một message hoặc nhóm trường được ký | Xác thực và integrity theo khóa; ứng dụng tự quản lý framing/replay |
| Chữ ký số | Message hoặc artifact | Xác minh bằng public key, hữu ích khi các bên không chia sẻ secret |

TLS không tự động xác thực client nếu chỉ bật server authentication. Nếu ứng dụng cần xác minh danh tính client, phải dùng client certificate hoặc một cơ chế xác thực ứng dụng phù hợp.

DTLS không làm UDP trở thành TCP. Datagram vẫn có thể mất hoặc đến sai thứ tự ở tầng mạng; DTLS cung cấp bảo mật và các cơ chế protocol cần thiết nhưng ứng dụng vẫn phải thiết kế semantics delivery phù hợp.

## 13. NAT, proxy và giới hạn của IP allowlist

Trong mạng có NAT, server thường thấy địa chỉ public của NAT thay vì địa chỉ riêng của host nội bộ. Nhiều người dùng có thể dùng chung một public IP. Vì vậy, allowlist một địa chỉ IP có thể cho phép cả một nhóm thiết bị, không phải một người dùng cụ thể.

Proxy, VPN và relay cũng làm thay đổi điểm mà server quan sát được. Source IP có thể xác định gateway hoặc proxy, trong khi danh tính người dùng phải được chuyển qua cơ chế xác thực riêng.

Không nên:

- Coi một public IP là định danh người dùng duy nhất.
- Tin `X-Forwarded-For` hoặc header tương tự nếu request không đến từ proxy tin cậy đã cấu hình.
- Cho phép thao tác quản trị chỉ vì packet đến từ subnet nội bộ.
- Dùng source port làm credential.
- Lưu source IP như bằng chứng không thể chối bỏ về người thực hiện hành động.

Có thể dùng IP/subnet như một lớp policy bổ sung, kết hợp với mTLS, token có chữ ký, identity provider hoặc cơ chế xác thực workload.

## 14. Ví dụ xác minh HMAC cho UDP message

Ví dụ dưới đây minh họa nguyên tắc xác thực message bằng HMAC-SHA-256. Hai bên cần chia sẻ secret qua một kênh quản lý khóa an toàn. Mẫu này không phải giao thức hoàn chỉnh; production cần định nghĩa key rotation, session binding, replay window, giới hạn kích thước và cách quản lý secret.

```python
import hashlib
import hmac
import struct

HEADER = struct.Struct("!IQ")  # session_id (32 bit), sequence (64 bit)
TAG_SIZE = hashlib.sha256().digest_size
MAX_PAYLOAD = 1200


def make_message(secret: bytes, session_id: int, sequence: int,
                 payload: bytes) -> bytes:
    if len(payload) > MAX_PAYLOAD:
        raise ValueError("payload too large")

    authenticated = HEADER.pack(session_id, sequence) + payload
    tag = hmac.new(secret, authenticated, hashlib.sha256).digest()
    return authenticated + tag


def verify_message(secret: bytes, packet: bytes):
    if not HEADER.size + TAG_SIZE <= len(packet) <= HEADER.size + MAX_PAYLOAD + TAG_SIZE:
        return None

    authenticated = packet[:-TAG_SIZE]
    received_tag = packet[-TAG_SIZE:]
    expected_tag = hmac.new(
        secret, authenticated, hashlib.sha256
    ).digest()

    if not hmac.compare_digest(received_tag, expected_tag):
        return None

    session_id, sequence = HEADER.unpack_from(authenticated)
    payload = authenticated[HEADER.size:]
    if len(payload) > MAX_PAYLOAD:
        return None

    return session_id, sequence, payload
```

Sau khi MAC hợp lệ, receiver vẫn phải kiểm tra session ID có đang hoạt động và sequence number có mới hay không. Nếu không có replay window, attacker có thể ghi lại một packet hợp lệ và gửi lại. Mẫu trên cũng không mã hóa payload; HMAC cung cấp integrity/authentication, không cung cấp confidentiality.

Không dùng một secret cố định nhúng trong mọi client. Nếu một thiết bị bị chiếm quyền, secret dùng chung toàn fleet có thể bị lộ. Dùng khóa riêng theo thiết bị/phiên, lưu trữ an toàn, rotation và thu hồi khóa.

## 15. Phòng chống reflection ở dịch vụ UDP

Một UDP service công khai nên xem request chưa xác thực là input có rủi ro. Các biện pháp:

1. **Giảm response trước xác minh:** trả lời ngắn hoặc không trả lời cho request không hợp lệ.
2. **Challenge/cookie:** yêu cầu client chứng minh khả năng nhận response trước khi gửi dữ liệu lớn.
3. **Rate limit:** giới hạn request theo nguồn, subnet, credential và toàn hệ thống.
4. **Response budget:** theo dõi tổng byte response so với byte request và đặt ngưỡng.
5. **Không mở recursion hoặc chức năng nội bộ công khai ngoài chủ đích:** giới hạn dịch vụ theo vai trò.
6. **Input validation:** giới hạn kích thước, loại truy vấn, số record và chi phí xử lý.
7. **Telemetry:** cảnh báo khi response ratio, packet rate hoặc nguồn bất thường tăng đột ngột.
8. **Egress filtering:** ngăn mạng của tổ chức phát packet với source address không thuộc prefix được phép.

Rate limit chỉ theo source IP có thể bị ảnh hưởng bởi NAT/shared IP và spoofing. Kết hợp nhiều tín hiệu như credential, token, session, subnet và tổng budget; tránh khóa nhầm toàn bộ người dùng sau một NAT.

## 16. Điều tra dấu hiệu source spoofing

Một packet có source IP lạ không đủ để kết luận spoofing. Hãy kiểm tra:

- Source prefix có thuộc mạng kết nối trực tiếp hoặc peer được phép không?
- Packet xuất hiện ở interface nào và chiều nào?
- Router có route hợp lệ đến source qua interface nhận không?
- Có NAT, VPN, tunnel, proxy hoặc asymmetric routing trong topology không?
- Có nhiều packet mang source không thuộc prefix của interface không?
- Firewall/uRPF/ACL counter có tăng cùng thời điểm không?
- Ứng dụng có xác thực message độc lập với source IP không?

Một quy trình điều tra an toàn:

1. Lưu timestamp, interface, tuple nguồn/đích, protocol và kích thước packet.
2. So sánh capture ở host, router biên và firewall nếu được phép.
3. Kiểm tra route và prefix được cấp cho từng interface.
4. Đối chiếu NAT/conntrack để xác định translation hợp lệ.
5. Kiểm tra ingress/egress filtering và uRPF counter.
6. Kiểm tra log xác thực ứng dụng, MAC/TLS/DTLS failure và replay counter.
7. Đánh giá xem packet chỉ có source lạ hay đã gây response/reflection bất thường.
8. Chặn hoặc rate limit theo policy đã xác minh; ghi lại thay đổi và theo dõi false positive.

## 17. Công cụ quan sát

### 17.1. tcpdump

Trên Linux, có thể bắt header và một phần payload để điều tra nguồn/đích:

```bash
sudo tcpdump -nn -i any 'udp port 9000 or tcp port 9000' -s 128 -w source-audit.pcap
```

`-s 128` giới hạn số byte capture của mỗi packet trong ví dụ để giảm lưu payload. Chọn snap length phù hợp mục tiêu điều tra và chính sách dữ liệu; nếu cần phân tích đầy đủ một protocol header ở tầng ứng dụng, có thể cần giá trị lớn hơn. Capture có thể chứa thông tin nhạy cảm, nên bảo vệ file và thời gian lưu.

### 17.2. Wireshark

Một số display filter hữu ích:

```text
ip.src == 198.51.100.25
udp.port == 9000
tcp.port == 9000
ip.src == 0.0.0.0
```

Các filter này giúp tìm packet theo địa chỉ hoặc cổng. Chúng không tự xác định packet là spoofed. Cần đối chiếu địa chỉ với topology, routing, NAT và log xác thực.

### 17.3. Firewall và router counters

Kiểm tra:

- Packet bị loại bởi ingress/egress ACL.
- uRPF failure counter.
- Conntrack invalid/drop counter.
- UDP request/response byte ratio.
- SYN backlog hoặc connection attempt bất thường ở TCP service.
- Rate-limit và authentication failure counter.

Tên lệnh và counter phụ thuộc nhà cung cấp router/firewall. Dùng tài liệu của thiết bị và ghi nhận counter trước/sau một khoảng thời gian thay vì chỉ nhìn giá trị tổng tích lũy.

## 18. Thiết kế policy theo lớp

Một hệ thống phòng thủ tốt dùng nhiều lớp với trách nhiệm riêng:

| Lớp | Cơ chế | Mục tiêu | Giới hạn |
|---|---|---|---|
| Access network | Ingress/egress filtering, BCP 38/84 | Giảm packet có source prefix không hợp lệ | Không xác thực người dùng hoặc host bị chiếm quyền |
| Router | uRPF, ACL | Kiểm tra tính hợp lý của source route và policy | Asymmetric routing có thể gây false positive |
| Firewall | Stateful filtering, rate limit | Giảm traffic ngoài luồng/chính sách | Tuple hợp lệ không phải danh tính mật mã |
| Transport | TCP handshake, UDP checksum | Quản lý kết nối hoặc phát hiện lỗi truyền | Không xác thực ứng dụng |
| Security protocol | TLS, DTLS, IPsec | Bảo vệ kênh và xác thực peer theo cấu hình | Cần quản lý certificate/key và policy |
| Application | HMAC, signature, nonce, authorization | Xác thực message, chống sửa/replay và kiểm tra quyền | Cần thiết kế protocol và quản lý khóa đúng |

Không một lớp đơn lẻ giải quyết mọi vấn đề. Filtering giảm nguồn packet không hợp lệ; firewall giảm bề mặt; cryptographic authentication xác minh peer/message; authorization quyết định peer được phép làm gì.

## 19. Checklist cho UDP service công khai

1. Chỉ bind và expose interface/cổng cần thiết.
2. Kiểm tra độ dài và cấu trúc datagram trước khi parse sâu.
3. Không dùng source IP hoặc source port làm bằng chứng xác thực duy nhất.
4. Dùng DTLS, IPsec hoặc MAC/signature phù hợp nếu message cần xác thực.
5. Bảo vệ session ID, sequence number và nonce bằng cơ chế mật mã.
6. Đặt rate limit theo nhiều chiều và giới hạn response budget.
7. Tránh response lớn trước khi xác minh requester hoặc return-routability.
8. Hạn chế recursion/chức năng quản trị không dành cho public clients.
9. Bật monitoring cho packet rate, response ratio, auth failure và replay.
10. Kiểm tra ingress/egress filtering ở biên mạng và uRPF phù hợp topology.
11. Kiểm thử NAT/shared IP để tránh rate-limit gây ảnh hưởng nhầm nhiều người dùng.
12. Có quy trình rotate/revoke khóa và xử lý thiết bị bị mất quyền kiểm soát.

## 20. Những nhầm lẫn thường gặp

- **“Source IP cho biết chính xác ai gửi packet.”** Nó chỉ là địa chỉ được khai báo trong header và có thể bị giả mạo hoặc đại diện cho NAT/proxy.
- **“UDP checksum ngăn spoofing.”** Checksum không có khóa bí mật; sender có thể tính checksum hợp lệ cho packet được tạo.
- **“TCP handshake xác thực client.”** Handshake kiểm tra khả năng trao đổi hai chiều và thiết lập transport state, không xác minh danh tính mật mã.
- **“TCP không thể bị giả mạo.”** Handshake làm blind off-path spoofing khó hơn, nhưng không loại bỏ host bị chiếm quyền, on-path attacker hoặc các dạng tấn công khác.
- **“Firewall stateful chứng minh peer đáng tin.”** Firewall theo dõi luồng và policy; nó không thay thế authentication/authorization.
- **“IP allowlist là đủ cho API quản trị.”** IP có thể dùng chung, thay đổi hoặc được giả mạo trong một số môi trường; cần xác thực độc lập.
- **“uRPF luôn an toàn ở strict mode.”** Strict mode có thể loại nhầm traffic khi routing bất đối xứng.
- **“HMAC hợp lệ nghĩa message không thể bị replay.”** Cần sequence number, nonce, timestamp hoặc replay window được xác thực.
- **“Keepalive hoặc ACK chứng minh danh tính.”** Chúng chỉ thể hiện một dạng liveness/receipt; cần credential mật mã để xác thực peer.
- **“Packet source lạ chắc chắn là spoofing.”** NAT, VPN, proxy, routing bất đối xứng và lỗi cấu hình cũng có thể tạo quan sát bất thường.

## 21. Ghi nhớ

Địa chỉ IP nguồn là thông tin định tuyến và policy, không phải danh tính đã xác thực. UDP không có handshake và có thể nhận datagram mang source address giả nếu mạng cho phép; UDP checksum chỉ phát hiện một số lỗi, không xác minh người gửi. TCP three-way handshake tạo kiểm tra return-routability cho kết nối thông thường, nhưng không phải xác thực mật mã và không chứng minh client được cấp quyền.

Giảm spoofing ở cấp mạng bằng ingress/egress filtering theo BCP 38/84, ACL và uRPF phù hợp topology. Bảo vệ dịch vụ UDP khỏi reflection bằng response budget, challenge/cookie, rate limit và giới hạn chức năng công khai. Ở cấp ứng dụng, dùng TLS/DTLS, IPsec, HMAC hoặc chữ ký số; bảo vệ sequence/nonce để chống replay và kiểm tra authorization riêng. Khi điều tra, đối chiếu packet capture ở nhiều điểm với routing, NAT, firewall counters và kết quả xác thực thay vì kết luận từ source IP đơn lẻ.
