# Giới hạn tốc độ, kích thước và số phiên theo nguồn

## Mục tiêu bài học

Sau bài học, bạn có thể:

- Giải thích vì sao server cần giới hạn request rate, byte rate, kích thước thông điệp và số phiên đồng thời.
- Thiết kế quota theo địa chỉ nguồn, subnet, tài khoản, tenant và loại thao tác.
- Chọn token bucket, sliding window hoặc semaphore cho từng loại giới hạn.
- Phân biệt giới hạn kết nối TCP, phiên ứng dụng và luồng UDP.
- Xử lý đúng rủi ro source IP spoofing, NAT dùng chung và IPv6 privacy address.
- Đặt giới hạn payload TCP/UDP để tránh cạn bộ nhớ, phân mảnh IP và parser abuse.
- Kết hợp rate limit với timeout, backpressure, xác thực và giới hạn toàn hệ thống.
- Theo dõi, kiểm thử và điều chỉnh chính sách mà không vô tình chặn người dùng hợp lệ.

## 1. Vì sao cần giới hạn tài nguyên theo nguồn?

Một server TCP/UDP thường phục vụ nhiều client cùng lúc. Mỗi request, datagram hoặc phiên có thể tiêu tốn CPU, bộ nhớ, socket, file descriptor, băng thông và dung lượng hàng đợi. Nếu một nguồn gửi quá nhanh, gửi payload quá lớn hoặc mở quá nhiều phiên, nó có thể chiếm tài nguyên khiến các client khác bị chậm hoặc không thể kết nối.

Các giới hạn theo nguồn giúp phân bổ tài nguyên công bằng và hạn chế một client gây ảnh hưởng quá mức. Chúng cũng giảm tác động của lỗi client, vòng lặp gửi nhầm, credential bị lộ, bot hoặc một số dạng tấn công từ chối dịch vụ.

Nên xem đây là nhiều lớp giới hạn riêng biệt:

- **Tốc độ request/packet:** số yêu cầu hoặc datagram trong một đơn vị thời gian.
- **Tốc độ byte:** lượng dữ liệu vào/ra trong một đơn vị thời gian.
- **Kích thước thông điệp:** số byte tối đa của một request, frame hoặc datagram.
- **Số phiên đồng thời:** số TCP connection, UDP peer/session hoặc phiên nghiệp vụ đang hoạt động.
- **Tài nguyên toàn hệ thống:** tổng kết nối, tổng queue, worker, bộ nhớ và băng thông của server.

Không một giới hạn đơn lẻ nào thay thế được các giới hạn còn lại. Ví dụ, giới hạn 10 request/giây không ngăn một request duy nhất chứa payload vài gigabyte nếu không có giới hạn kích thước; giới hạn payload 64 KB cũng không ngăn client gửi hàng triệu request nhỏ.

~~~mermaid
flowchart TD
    A[Packet / request từ nguồn] --> B[Kiểm tra kích thước và định dạng]
    B --> C[Rate limit theo nguồn và danh tính]
    C --> D[Kiểm tra quota byte và số phiên]
    D --> E[Giới hạn toàn hệ thống]
    E --> F[Đưa vào queue có giới hạn]
    F --> G[Xử lý ứng dụng]
    B -->|Không hợp lệ hoặc quá lớn| X[Từ chối / drop]
    C -->|Vượt tốc độ| X
    D -->|Vượt quota| X
    E -->|Hết tài nguyên| X
~~~

## 2. Xác định “nguồn” trước khi áp dụng quota

“Theo nguồn” không nhất thiết chỉ có nghĩa là theo source IP. Một dịch vụ có thể dùng nhiều khóa giới hạn tùy giai đoạn xử lý:

| Khóa giới hạn | Khi hữu ích | Hạn chế |
|---|---|---|
| Source IP | Bảo vệ endpoint trước khi xác thực; dễ áp dụng ở edge | Nhiều người dùng có thể chung NAT; địa chỉ có thể thay đổi hoặc bị giả mạo với UDP. |
| Prefix/subnet | Giới hạn một vùng nguồn hoặc giảm việc đổi IP liên tục | Có thể ảnh hưởng nhiều khách hàng hợp lệ trong cùng mạng. |
| Tài khoản/API key | Quota theo khách hàng đã xác thực | Không bảo vệ được giai đoạn trước xác thực; key bị chia sẻ hoặc lộ có thể bị lạm dụng. |
| Tenant/project | Phân bổ tài nguyên theo khách hàng tổ chức | Cần xác định tenant đáng tin cậy sau khi xác thực. |
| Session/connection ID | Giới hạn thao tác trong một phiên | Không ngăn được việc tạo rất nhiều phiên mới. |
| Endpoint/operation | Giới hạn thao tác tốn CPU hoặc tài nguyên khác nhau | Cần đo chi phí và tránh tạo quá nhiều bucket. |

Thực tế thường kết hợp nhiều khóa: IP để giảm tải trước xác thực, tài khoản hoặc tenant để áp quota nghiệp vụ, và quota toàn hệ thống để bảo vệ server khi tổng tải tăng cao.

### Những lưu ý về địa chỉ IP

- Nhiều thiết bị sau một NAT có thể dùng chung một public source IP. Quota quá thấp theo IP có thể chặn nhầm cả văn phòng, trường học hoặc mạng di động.
- Client IPv6 có thể dùng privacy address và đổi địa chỉ theo thời gian. Giới hạn theo một địa chỉ đơn lẻ có thể bị vượt bằng cách thay địa chỉ; giới hạn subnet như `/64` có thể hữu ích nhưng cũng có thể gom nhiều người dùng hợp lệ.
- Source IP trong UDP có thể bị giả mạo nếu attacker có đường gửi packet với địa chỉ nguồn giả. Không coi source IP là danh tính đã xác thực.
- Source port thường là cổng tạm thời do hệ điều hành chọn; không dùng source port làm định danh ổn định của người dùng.
- Nếu server đứng sau reverse proxy, chỉ tin `X-Forwarded-For` hoặc header tương tự khi request đến từ proxy tin cậy và proxy đã xóa/ghi đè header do client cung cấp. Nếu không, client có thể tự khai báo IP khác để né quota.

Không có một khóa nguồn phù hợp cho mọi dịch vụ. Hãy xác định ranh giới tin cậy, NAT, proxy, IPv6 và mô hình tài khoản trước khi quyết định quota.

## 3. Giới hạn tốc độ: request rate, packet rate và byte rate

Ba giới hạn thường được đo riêng:

- **Request rate:** số request hợp lệ hoặc số thao tác trong một giây/phút.
- **Packet rate:** số packet/datagram được xử lý trong một giây; hữu ích để kiểm soát chi phí xử lý packet.
- **Byte rate:** số byte nhận hoặc gửi trong một giây; hữu ích để kiểm soát băng thông và memory copy.

Hai client cùng gửi 100 request/giây có thể tiêu tốn tài nguyên rất khác nhau. Một request tra cứu cache có thể rẻ, trong khi request tạo báo cáo hoặc truy vấn cơ sở dữ liệu lớn có thể tốn CPU và I/O nhiều hơn. Vì vậy, quota có thể gắn trọng số theo endpoint hoặc loại thao tác.

Ví dụ chính sách minh họa:

| Giới hạn | Khóa | Ví dụ giá trị thử nghiệm |
|---|---|---:|
| Request rate | Tài khoản | 60 request/phút |
| Request burst | Tài khoản | Tối đa 10 request tức thời |
| Byte ingress | Source IP | 2 MiB/giây |
| Kích thước request | Endpoint | 256 KiB |
| TCP connection đồng thời | Source IP | 20 connection |
| Phiên ứng dụng đồng thời | Tenant | 100 session |
| Tổng worker đang chạy | Toàn server | Theo năng lực máy và benchmark |

Các con số chỉ minh họa cách biểu diễn chính sách, không phải giá trị khuyến nghị cho production. Cần đo workload, số người dùng hợp lệ, NAT concentration và giới hạn hạ tầng trước khi đặt ngưỡng.

## 4. Token bucket và các thuật toán rate limit

### Token bucket

Token bucket cho phép một nguồn gửi theo tốc độ trung bình đã định, đồng thời cho phép burst có giới hạn. Bucket chứa token; token được thêm lại theo thời gian với refill rate và không vượt quá capacity. Một request tiêu thụ số token tương ứng với chi phí của request đó.

- **Refill rate:** tốc độ phục hồi quota, ví dụ 5 token/giây.
- **Capacity:** số token tối đa, ví dụ 20 token.
- **Cost:** số token cần cho mỗi request; request tốn CPU có thể có cost lớn hơn.

Với refill 5 token/giây và capacity 20, một client đã chờ đủ lâu có thể dùng tối đa 20 token ngay, sau đó duy trì trung bình khoảng 5 token/giây. Token bucket phù hợp khi muốn kiểm soát cả tốc độ dài hạn lẫn burst.

~~~mermaid
flowchart LR
    A[Đồng hồ] -->|Refill rate| B[(Token bucket)]
    B --> C{Đủ token cho request?}
    C -->|Có| D[Trừ token và cho qua]
    C -->|Không| E[Từ chối / trì hoãn]
    D --> F[Ứng dụng xử lý]
~~~

### So sánh các cách giới hạn

| Thuật toán | Ưu điểm | Hạn chế |
|---|---|---|
| Fixed window | Dễ triển khai và dễ giải thích | Có thể tạo burst ở ranh giới hai cửa sổ liên tiếp. |
| Sliding log | Đếm chính xác request trong cửa sổ thời gian | Lưu nhiều timestamp; tốn bộ nhớ khi có nhiều nguồn. |
| Sliding window counter | Xấp xỉ cửa sổ trượt với bộ nhớ thấp hơn | Kết quả là ước lượng, tùy cách nội suy. |
| Token bucket | Kiểm soát tốc độ trung bình và burst | Cần đồng hồ đơn điệu và cập nhật bucket an toàn khi nhiều worker cùng truy cập. |
| Leaky bucket | Làm đều tốc độ đầu ra, giảm burst | Có thể tăng latency hoặc cần queue; queue phải có giới hạn. |

Không dùng `sleep()` trong request handler như một cơ chế rate limit chung. Cách đó giữ worker/socket trong lúc chờ và có thể làm cạn thread pool. Thường nên từ chối sớm, xếp hàng trong queue có giới hạn hoặc điều tiết tại một tầng chuyên trách.

### Pseudocode token bucket

~~~text
allow(key, cost, now):
    bucket = state_for(key)
    elapsed = max(0, now - bucket.last_update)
    bucket.tokens = min(capacity, bucket.tokens + elapsed * refill_rate)
    bucket.last_update = now

    if bucket.tokens < cost:
        return DENY

    bucket.tokens -= cost
    return ALLOW
~~~

Pseudocode bỏ qua đồng bộ, lưu trữ phân tán và cleanup. Trong server nhiều thread, thao tác đọc/cập nhật bucket phải atomic hoặc được bảo vệ bằng cơ chế đồng bộ phù hợp. Với nhiều instance, quota toàn cụm cần một nơi chia sẻ state hoặc thuật toán phân bổ quota theo instance; nếu mỗi instance có bucket độc lập, tổng quota có thể tăng theo số instance.

## 5. Giới hạn kích thước TCP message

TCP là byte stream, không có ranh giới message. Nếu giao thức ứng dụng dùng length-prefix, server phải kiểm tra độ dài trước khi cấp phát bộ nhớ hoặc chờ payload.

Ví dụ header 4 byte chứa độ dài payload:

~~~text
+----------------------+--------------------------+
| Length (4 bytes)     | Payload (Length bytes)   |
+----------------------+--------------------------+
~~~

Quy tắc xử lý an toàn:

1. Đọc đủ header theo framing đã định nghĩa.
2. Kiểm tra length không âm và không vượt `MAX_MESSAGE_SIZE`.
3. Kiểm tra phép tính tổng header + payload không overflow kiểu số được dùng.
4. Chỉ cấp phát buffer trong giới hạn đã cho phép.
5. Đặt read deadline hoặc giới hạn tốc độ để client không gửi header rồi giữ server chờ payload vô hạn.
6. Nếu frame sai hoặc vượt giới hạn, đóng kết nối hoặc trả lỗi theo giao thức; không cố parse phần byte tiếp theo như một frame mới.

Ví dụ Java:

~~~java
static final int MAX_MESSAGE_SIZE = 256 * 1024;

int length = input.readInt();
if (length < 0 || length > MAX_MESSAGE_SIZE) {
    throw new IOException("Message length outside allowed range");
}

byte[] payload = new byte[length];
input.readFully(payload);
~~~

`readInt()`/`readFully()` có thể block; socket cần read timeout hoặc deadline ở tầng ứng dụng. Trong NIO, parser phải xử lý partial header và partial payload qua nhiều lần read mà không cấp phát vượt giới hạn. Giới hạn kích thước không thay thế timeout: một client vẫn có thể gửi một frame hợp lệ rất chậm để giữ connection và buffer.

### Giới hạn theo endpoint

Không phải mọi request đều cần cùng kích thước. Ví dụ, endpoint đăng nhập có thể chỉ chấp nhận vài KiB, endpoint upload có thể cho phép file lớn hơn nhưng cần quota riêng, còn endpoint telemetry chỉ chấp nhận một message nhỏ. Đặt giới hạn theo loại nội dung và quyền của tenant, đồng thời có tổng quota upload theo tài khoản hoặc ngày.

## 6. Giới hạn kích thước UDP datagram

UDP giữ ranh giới datagram. Một lần nhận cung cấp tối đa một datagram; nếu buffer nhận nhỏ hơn datagram, phần dữ liệu dư có thể bị cắt bỏ và không được đọc tiếp ở lần `recvfrom()` sau.

Không nên dùng kích thước tối đa lý thuyết của UDP làm kích thước mặc định. Datagrams lớn có thể bị phân mảnh IP; nếu một fragment bị mất, toàn bộ datagram không thể được tái lắp đầy đủ. Trên đường đi Internet, MTU và tunnel overhead thay đổi; ứng dụng thường nên giữ datagram nhỏ hoặc dùng cơ chế path MTU phù hợp.

Các nguyên tắc:

- Đặt `MAX_DATAGRAM_SIZE` theo giao thức và MTU dự kiến.
- Kiểm tra length ở tầng ứng dụng sau khi nhận; không tin trường length do sender khai báo.
- Cấp buffer nhận đủ lớn cho giới hạn datagram đã định, nhưng không cấp phát hàng loạt buffer khổng lồ cho mọi socket.
- Nếu datagram vượt giới hạn, drop hoặc trả lỗi theo giao thức; không giả định phần dư sẽ đến trong datagram tiếp theo.
- Nếu cần truyền dữ liệu lớn, chia thành các message ứng dụng có sequence number, giới hạn reassembly buffer và timeout; cân nhắc dùng TCP/QUIC nếu phù hợp hơn.

Ví dụ Python nhận UDP với buffer có giới hạn:

~~~python
import socket

MAX_DATAGRAM_SIZE = 1200
sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.bind(("0.0.0.0", 9000))

while True:
    payload, peer = sock.recvfrom(MAX_DATAGRAM_SIZE)
    if len(payload) > MAX_DATAGRAM_SIZE:
        # Với recvfrom buffer cố định, datagram lớn hơn có thể đã bị cắt;
        # API cụ thể có thể cần recvmsg() để kiểm tra cờ MSG_TRUNC.
        continue
    process_datagram(peer, payload)
~~~

Ví dụ cho thấy kích thước buffer có giới hạn, nhưng `len(payload)` một mình không phải cách portable để phát hiện datagram đã bị cắt. Trên Unix-like, `recvmsg()` có thể cung cấp cờ `MSG_TRUNC`; trên nền tảng khác cần kiểm tra API tương ứng. Tốt nhất là giao thức đặt giới hạn datagram nhỏ hơn hoặc bằng buffer nhận và có cơ chế phát hiện/tránh truncation.

## 7. Giới hạn số kết nối TCP và số phiên ứng dụng

TCP connection và phiên ứng dụng là hai loại tài nguyên khác nhau:

- **TCP connection:** trạng thái transport được xác định bởi hai endpoint và giao thức.
- **Application session:** trạng thái đăng nhập, subscription, transaction hoặc phiên nghiệp vụ; có thể tồn tại trên một connection hoặc qua nhiều connection.

Một client có thể mở nhiều TCP connection trên cùng một IP. Một TCP connection cũng có thể mang nhiều request hoặc nhiều application session tùy giao thức. Vì vậy, nên giới hạn riêng:

1. Số kết nối đang handshake hoặc chờ accept.
2. Số TCP connection đã thiết lập theo source IP/subnet hoặc tenant.
3. Số phiên đã xác thực theo user/tenant.
4. Số request đang xử lý đồng thời.
5. Số stream/subscription hoặc tác vụ dài hạn trên mỗi phiên.

Nếu chỉ giới hạn số connection, một client có thể tạo nhiều request đồng thời trên một connection multiplexed. Nếu chỉ giới hạn application session, attacker vẫn có thể tiêu thụ tài nguyên bằng nhiều kết nối chưa xác thực. Cần kiểm soát cả hai giai đoạn.

### Giới hạn trước và sau xác thực

- **Trước xác thực:** áp dụng giới hạn kết nối mới, handshake, kích thước header, tốc độ request ban đầu và thời gian hoàn tất đăng nhập.
- **Sau xác thực:** áp dụng quota theo account/tenant, số session, request đồng thời, subscription, upload và chi phí thao tác.
- **Toàn hệ thống:** đặt hard cap cho file descriptor, worker, memory, queue và tổng session để server còn khả năng phục hồi.

Không tạo state ứng dụng lớn trước khi xác minh request cần thiết. Với UDP, tránh tạo session lâu dài chỉ dựa trên một datagram chưa được xác thực; dùng cookie/token stateless hoặc xác thực trước khi cấp tài nguyên đáng kể nếu thiết kế giao thức cho phép.

## 8. Giới hạn phiên UDP

UDP không có connection handshake. Nếu ứng dụng cần khái niệm session, nó phải tự định nghĩa session ID, thời gian sống, xác thực và cách dọn state.

Một thiết kế UDP an toàn nên:

- Giới hạn số session theo source IP và danh tính đã xác thực khi có.
- Có idle timeout cho session và giới hạn tổng số session.
- Giới hạn số byte và số datagram trước khi xác thực.
- Không cấp buffer lớn hoặc thực hiện công việc tốn CPU chỉ vì nhận một packet.
- Xác thực token/cookie trước khi tạo state dài hạn.
- Xử lý sequence number, replay và datagram trùng theo yêu cầu ứng dụng.
- Giới hạn kích thước bảng session và tốc độ tạo session mới.

Source IP UDP có thể bị giả mạo. Nếu server gửi response lớn đến địa chỉ nguồn chưa được xác minh, attacker có thể lợi dụng server làm nguồn khuếch đại traffic đến nạn nhân. Các giao thức UDP có thể dùng cookie challenge nhỏ, token ràng buộc endpoint hoặc cơ chế xác thực để kiểm tra khả năng nhận traffic trước khi gửi response lớn. Không gửi phản hồi lớn hơn nhiều so với request chưa xác thực.

## 9. TCP SYN flood và giới hạn kết nối mới

TCP handshake tạo ra một giai đoạn trước khi connection được thiết lập đầy đủ. Kẻ tấn công có thể gửi lượng lớn SYN để làm tăng tài nguyên dành cho các kết nối chưa hoàn tất hoặc làm đầy backlog. Đây là một dạng SYN flood.

Các lớp phòng vệ có thể gồm:

- Giới hạn tốc độ kết nối mới theo nguồn và toàn hệ thống.
- Backlog phù hợp và giám sát số kết nối đang chờ.
- SYN cookies hoặc cơ chế bảo vệ SYN của hệ điều hành/thiết bị khi phù hợp.
- Firewall, load balancer hoặc DDoS protection ở biên mạng.
- Giới hạn số connection đã accept và số session ứng dụng sau handshake.
- Timeout hợp lý cho handshake và xác thực.

SYN cookies là kỹ thuật giảm lượng state phải giữ cho một số kết nối chưa hoàn tất; nó không thay thế rate limiting, capacity planning hoặc bảo vệ DDoS upstream. Một cuộc tấn công phân tán từ nhiều IP có thể vượt qua quota per-IP, vì vậy cần giới hạn toàn cục và bảo vệ tại edge.

## 10. Kết hợp giới hạn theo nguồn và giới hạn toàn cục

Rate limit per-source giúp ngăn một nguồn chiếm tài nguyên, nhưng không đủ trước nhiều nguồn phối hợp. Server cần ít nhất hai lớp:

- **Per-source/per-identity limit:** kiểm soát hành vi của một client, subnet, user hoặc tenant.
- **Global limit:** bảo vệ tổng năng lực server, ví dụ tổng request đang chạy, tổng queue bytes, tổng connection và băng thông.

~~~mermaid
flowchart TD
    A[Request đến] --> B[Per-IP / subnet limit]
    B --> C[Per-account / tenant quota]
    C --> D[Per-operation cost limit]
    D --> E[Global concurrency / memory / bandwidth cap]
    E --> F[Chấp nhận xử lý]
    B -->|Vượt| X[Từ chối]
    C -->|Vượt| X
    D -->|Vượt| X
    E -->|Vượt| X
~~~

Nếu nhiều server instance cùng phục vụ một tenant, quota cần được phân bổ nhất quán. Có thể dùng centralized rate limiter, quota lease theo instance hoặc chia ngân sách tổng thành phần nhỏ. Nếu mỗi instance độc lập cấp toàn bộ quota, tổng tốc độ thực tế có thể bằng quota nhân số instance.

Khi rate limiter phụ thuộc một kho dữ liệu trung tâm, kho đó cũng có thể trở thành bottleneck. Thiết kế cần cân bằng độ chính xác, latency, tính sẵn sàng và khả năng hoạt động khi rate-limit service tạm thời lỗi. Quyết định fail-open hay fail-closed phụ thuộc rủi ro: endpoint thanh toán hoặc xác thực có thể cần chính sách nghiêm hơn endpoint đọc công khai.

## 11. Trả lỗi, drop hay trì hoãn?

Phản ứng khi vượt quota phụ thuộc giao thức:

| Giao thức/ngữ cảnh | Hành vi thường dùng | Lưu ý |
|---|---|---|
| HTTP trên TCP | Trả `429 Too Many Requests`, có thể kèm `Retry-After` | Không gửi response nếu request chưa được parse an toàn; giới hạn response body. |
| Giao thức TCP riêng | Trả mã lỗi nhỏ, đóng session hoặc áp dụng backpressure | Hai đầu phải thống nhất framing và semantics retry. |
| UDP request/response | Drop hoặc trả lỗi datagram nhỏ | Tránh response lớn đến source chưa xác minh để không khuếch đại traffic. |
| Queue nội bộ | Từ chối enqueue hoặc trì hoãn trong queue có giới hạn | Queue không giới hạn chỉ chuyển vấn đề sang bộ nhớ. |

Không nên gửi ICMP error hoặc response lớn cho mọi packet bị rate limit. Điều này có thể tạo thêm tải hoặc bị lợi dụng để phản xạ/khuếch đại. Với UDP không có kết nối, drop im lặng đôi khi là lựa chọn phù hợp; ứng dụng cần timeout/backoff và không retransmit vô hạn.

Với TCP, đóng kết nối khi vi phạm policy có thể giải phóng tài nguyên nhanh, nhưng server nên tránh tạo response phức tạp cho client đang bị giới hạn. Với HTTP, response 429 hữu ích sau khi request đã được parse và xác định client/quota phù hợp.

## 12. Ví dụ thiết kế chính sách

Giả sử dịch vụ nhận TCP request và UDP telemetry:

| Tầng | TCP API | UDP telemetry |
|---|---|---|
| Edge | Giới hạn SYN/new connection rate và tổng connection | Giới hạn packet rate, byte rate và datagram size |
| Trước xác thực | Giới hạn login attempts, header size và thời gian gửi request | Giới hạn datagram chưa xác thực; cookie challenge nếu cần tạo session |
| Sau xác thực | Quota request/user, concurrent request và session | Quota datagram/tenant, session count và byte rate |
| Parser | Giới hạn frame length, số frame chờ và read deadline | Giới hạn payload, format và reassembly state |
| Server | Worker pool, queue bytes và global concurrency | Receive queue, processing queue và tổng bandwidth |
| Phục hồi | Backoff/reconnect; retry chỉ khi an toàn | Sequence number, drop policy, feedback và backoff |

Chính sách cần được kiểm thử với cả client bình thường, client chậm, client gửi burst, nguồn dùng NAT chung và traffic phân tán từ nhiều địa chỉ.

## 13. Quan sát và điều chỉnh quota

Rate limit chỉ hữu ích nếu server có thể quan sát tác động. Theo dõi tối thiểu:

- Request/packet/byte rate theo endpoint và theo khóa quota.
- Số lần bị giới hạn, số lần bị drop và lý do từ chối.
- Số TCP connection mới, connection đang mở và session ứng dụng.
- Kích thước payload/frame theo percentile và số request vượt giới hạn.
- Queue depth, queued bytes, worker saturation và file descriptor usage.
- Tỷ lệ lỗi, latency p50/p95/p99 và tỷ lệ retry.
- Phân bố quota hit theo IP, subnet, tenant và account để phát hiện NAT grouping hoặc false positive.

Không log mọi packet hoặc toàn bộ payload khi bị rate limit; điều đó có thể tạo thêm tải, lưu dữ liệu nhạy cảm và khiến log trở thành mục tiêu DoS. Dùng counter, histogram, sampling và log sự kiện có giới hạn.

Khi thay đổi quota:

1. Đo baseline của traffic hợp lệ.
2. Xác định ngân sách CPU, memory, network và worker.
3. Đặt ngưỡng cảnh báo trước hard limit.
4. Rollout ở chế độ quan sát hoặc một nhóm nhỏ nếu hệ thống hỗ trợ.
5. Theo dõi false positive, latency và tỷ lệ request bị từ chối.
6. Điều chỉnh theo tenant/endpoint khi có bằng chứng về workload khác nhau.
7. Giữ global cap để bảo vệ hệ thống ngay cả khi per-source key bị thay đổi hoặc phân tán.

## 14. Những nhầm lẫn thường gặp

- **“Giới hạn theo IP là đủ.”** NAT, IPv6 privacy address và phân tán nhiều nguồn khiến per-IP limit vừa có thể chặn nhầm vừa có thể bị né.
- **“UDP source IP luôn đáng tin.”** Source IP UDP có thể bị giả mạo; không dùng nó làm danh tính xác thực.
- **“Giới hạn request/giây ngăn được payload lớn.”** Cần giới hạn riêng kích thước request và byte rate.
- **“Giới hạn kích thước message ngăn được Slowloris.”** Client vẫn có thể gửi frame hợp lệ rất chậm; cần read deadline, minimum data rate hoặc timeout phù hợp.
- **“Giới hạn connection cũng giới hạn request đồng thời.”** Một connection có thể multiplex nhiều request/stream; cần quota concurrency ở tầng ứng dụng.
- **“Token bucket tự bảo vệ toàn cụm.”** Bucket cục bộ trên từng instance có thể nhân quota theo số instance; cần phân bổ hoặc chia sẻ state.
- **“Queue lớn giúp không mất request.”** Queue không giới hạn có thể làm cạn bộ nhớ và tăng latency; phải có hard limit và backpressure.
- **“Trả lỗi UDP cho mọi packet bị drop là tốt.”** Response có thể bị spoof hoặc khuếch đại; drop có thể an toàn hơn trước nguồn chưa xác thực.
- **“SYN cookies giải quyết mọi kiểu DDoS.”** Chúng giúp một số trường hợp SYN flood, nhưng không thay thế giới hạn toàn cục và bảo vệ upstream.

## Ghi nhớ

Hãy giới hạn riêng request rate, packet rate, byte rate, kích thước message, số kết nối và số phiên ứng dụng. Chọn khóa quota phù hợp: IP/subnet bảo vệ trước xác thực, còn account/tenant phù hợp cho quota nghiệp vụ sau xác thực; lưu ý NAT dùng chung, IPv6 privacy address và source IP UDP có thể bị giả mạo. Dùng token bucket để kiểm soát tốc độ trung bình và burst, giới hạn frame TCP trước khi cấp phát, giữ UDP datagram nhỏ và tránh phân mảnh. Kiểm soát cả kết nối chưa xác thực lẫn session đã xác thực, đồng thời đặt global cap và queue có giới hạn. Khi vượt quota, chọn reject, drop hoặc backpressure theo giao thức; tránh tạo response khuếch đại. Theo dõi quota hit, latency, queue, memory và false positive để hiệu chỉnh chính sách.
