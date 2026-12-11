# Thiết kế heartbeat, reconnect và khôi phục phiên

Một kết nối TCP có thể biến mất mà ứng dụng chưa nhận ra ngay. Cáp có thể bị rút, Wi-Fi có thể chuyển mạng, NAT hoặc firewall có thể xóa trạng thái idle, tiến trình peer có thể treo, hoặc thiết bị di động có thể ngủ. Ở phía ứng dụng, socket vẫn có thể tồn tại trong một khoảng thời gian dù đường truyền đã không còn dùng được. Với UDP, transport không có khái niệm kết nối hay trạng thái phiên; ứng dụng phải tự định nghĩa cách xác nhận peer còn hoạt động và cách gắn các datagram vào một phiên logic.

Heartbeat giúp phát hiện peer không phản hồi theo một chính sách thời gian. Reconnect tạo một transport path mới sau khi kết nối cũ không còn dùng được. Session recovery khôi phục ngữ cảnh ứng dụng sau khi transport thay đổi: danh tính, subscription, offset, request đang chờ và trạng thái nghiệp vụ. Ba việc này liên quan nhưng không thể thay thế cho nhau. Heartbeat không đảm bảo request đã được xử lý; reconnect không tự phục hồi phiên; session ID không phải bằng chứng xác thực.

Bài học thuộc module **NETWORK_PROTOCOL_TCP_UDP**, chương **Thiết kế và vận hành**. Nội dung hướng dẫn thiết kế state machine, timer, retry và phục hồi phiên cho dịch vụ TCP/UDP, đồng thời tránh reconnect storm, duplicate operation và false positive khi mạng chỉ tạm thời chậm.

## Mục tiêu

Sau bài học, bạn có thể:

- Phân biệt TCP connection, UDP endpoint và application session.
- Giải thích vì sao một socket có thể còn mở trong khi peer đã mất.
- Chọn heartbeat ở tầng ứng dụng thay vì dựa hoàn toàn vào TCP keepalive.
- Thiết kế timeout, missed-heartbeat threshold và deadline theo latency thực tế.
- Dùng exponential backoff, jitter và retry budget để reconnect an toàn.
- Phục hồi session bằng token, version, offset và trạng thái có thể tái dựng.
- Tránh xử lý request hai lần khi response hoặc ACK bị mất.
- Phân biệt liveness, readiness và health của nghiệp vụ.
- Kiểm thử disconnect, network partition, NAT expiry, server restart và reconnect storm.

## 1. Ba khái niệm cần tách biệt

### Transport connection

TCP connection là trạng thái vận chuyển giữa hai endpoint, được xác định bởi địa chỉ/port hai phía và trạng thái TCP. TCP cung cấp byte stream có thứ tự, ACK, retransmission, flow control và congestion control. Khi connection bị đóng hoặc reset, socket đó không thể tiếp tục như một TCP connection cũ.

UDP không thiết lập transport connection bằng handshake. Một UDP socket có thể bind vào local port và gửi/nhận datagram. API connect() trên UDP chỉ đặt peer mặc định và lọc traffic theo semantics của hệ điều hành; nó không tạo TCP-like session.

### Application session

Application session là ngữ cảnh logic do ứng dụng định nghĩa. Nó có thể chứa:

- Danh tính đã xác thực của user, thiết bị hoặc service.
- Quyền và tenant.
- Subscription hoặc channel đã đăng ký.
- Sequence number, offset hoặc cursor đã xử lý.
- Request đang chờ và kết quả đã commit.
- Negotiated protocol version và capability.
- Trạng thái cần khôi phục sau khi transport đổi.

Một application session có thể tồn tại lâu hơn một TCP connection. Sau reconnect, client có thể xác thực lại và tiếp tục session logic nếu server còn lưu trạng thái hoặc client có thể dựng lại trạng thái.

### Heartbeat

Heartbeat là một thông điệp định kỳ hoặc theo nhu cầu để kiểm tra khả năng trao đổi giữa hai peer ở một tầng cụ thể.

Một heartbeat thành công có thể xác nhận rằng peer đã nhận và trả lời thông điệp heartbeat. Nó không nhất thiết xác nhận:

- Mọi request nghiệp vụ trước đó đã được xử lý.
- Database hoặc downstream đang khỏe.
- Kết nối có đủ băng thông cho workload.
- Mọi stream hoặc channel đều còn hoạt động.
- Peer có thể thực hiện một thao tác cụ thể.

Hãy định nghĩa heartbeat xác nhận điều gì. Heartbeat ở tầng TCP, tầng ứng dụng và health check nghiệp vụ có phạm vi khác nhau.

## 2. Vì sao cần heartbeat?

TCP phát hiện một số lỗi đường truyền thông qua retransmission, timeout và reset. Tuy nhiên, một kết nối idle có thể không gửi dữ liệu trong thời gian dài. Nếu không có traffic, ứng dụng có thể chưa biết peer đã mất hoặc thiết bị trung gian đã xóa mapping.

Một số trường hợp:

- Laptop chuyển từ Wi-Fi sang mạng di động.
- Thiết bị ngủ rồi thức dậy với địa chỉ IP mới.
- NAT hết hạn mapping UDP hoặc TCP idle.
- Firewall đóng connection idle theo policy.
- Server process treo nhưng kernel vẫn giữ socket.
- Peer bị tắt đột ngột mà không gửi FIN/RST.
- Đường mạng bị partition: hai bên không thể trao đổi nhưng cả hai process vẫn chạy.
- UDP datagram bị drop trong một khoảng thời gian.

Heartbeat có thể giúp phát hiện sự cố trong một giới hạn thời gian đã chọn. Tuy nhiên, không có timeout nào phân biệt tuyệt đối peer đã chết với mạng đang rất chậm. Đây là failure detection dựa trên giả định thời gian, không phải bằng chứng tuyệt đối về trạng thái process.

### Liveness, readiness và health

| Khái niệm | Câu hỏi | Ví dụ |
|---|---|---|
| Liveness | Process còn đáp ứng cơ bản không? | Event loop còn xử lý heartbeat |
| Readiness | Service có thể nhận workload mới không? | Dependency cần thiết đã sẵn sàng |
| Health | Chức năng nghiệp vụ có hoạt động đúng không? | Có thể đọc/ghi dữ liệu cần thiết |
| Session liveness | Peer/session còn trao đổi được không? | Heartbeat có session ID hợp lệ được ACK |

Không dùng một heartbeat duy nhất để đại diện cho mọi loại health. Nếu heartbeat handler chạy trên một thread riêng trong khi worker nghiệp vụ đã bị deadlock, heartbeat có thể trả lời thành công dù service không xử lý request thật.

## 3. TCP keepalive và application heartbeat

TCP có tùy chọn keepalive ở tầng transport. Khi được bật, hệ điều hành có thể gửi probe sau một khoảng idle để kiểm tra peer hoặc đường truyền còn phản hồi hay không.

TCP keepalive hữu ích để phát hiện một số kết nối half-open, nhưng có giới hạn:

- Thường bị tắt mặc định hoặc có timer mặc định dài.
- Timer và số probe phụ thuộc hệ điều hành.
- Có thể không phù hợp với deadline phát hiện lỗi của ứng dụng.
- Chỉ kiểm tra TCP peer/path ở mức transport, không xác nhận nghiệp vụ.
- Một peer process có thể không xử lý request nhưng kernel vẫn ACK TCP traffic.
- Keepalive không tự phục hồi application session.

Application heartbeat là message do protocol ứng dụng định nghĩa. Nó có thể mang session ID, nonce, sequence và trạng thái xử lý. Server có thể trả heartbeat response sau khi event loop hoặc một thành phần quan trọng đã xử lý message.

### Khi nào dùng loại nào?

| Cơ chế | Phù hợp khi | Giới hạn |
|---|---|---|
| TCP keepalive | Phát hiện một số kết nối TCP idle/half-open | Timer hệ điều hành; không kiểm tra nghiệp vụ |
| Application heartbeat trên TCP | Cần deadline và trạng thái peer theo protocol | Tạo thêm traffic và cần quản lý timer |
| Heartbeat datagram trên UDP | Cần theo dõi endpoint/session logic qua datagram | Datagram có thể mất, reorder hoặc bị spoof |
| Health check từ load balancer | Kiểm tra service có nhận traffic mới không | Có thể khác với trạng thái của từng client session |

Có thể kết hợp TCP keepalive với application heartbeat, nhưng phải hiểu hai timer độc lập và tránh tạo nhiều lớp probe quá dày.

## 4. Thiết kế heartbeat message

Một heartbeat nên nhỏ, có cấu trúc rõ ràng và chi phí xử lý thấp. Trường thường dùng:

- Protocol version.
- Message type: PING hoặc PONG.
- Session ID hoặc connection ID.
- Sequence number tăng dần.
- Nonce hoặc challenge để ghép response với request.
- Timestamp do sender tạo nếu cần đo elapsed time.
- Trạng thái tối thiểu như last committed offset hoặc capability.
- Authentication tag nếu protocol yêu cầu chống giả mạo/sửa đổi.

Ví dụ minh họa:

~~~text
PING {
  version: 1,
  session_id: "session-7f2a",
  sequence: 1042,
  nonce: "random-challenge"
}

PONG {
  version: 1,
  session_id: "session-7f2a",
  sequence: 1042,
  nonce: "random-challenge",
  server_state: "ready"
}
~~~

Không dùng session ID dễ đoán như bằng chứng xác thực. Nếu heartbeat có thể được gửi từ mạng không tin cậy, cần xác thực message bằng TLS, DTLS, QUIC hoặc cơ chế chuẩn phù hợp. UDP source IP/port không chứng minh danh tính peer.

### Ghép response với heartbeat đang chờ

Client nên lưu sequence hoặc nonce của heartbeat đang chờ. Chỉ response khớp mới cập nhật trạng thái heartbeat tương ứng.

Nếu nhận PONG cũ hoặc trùng:

- Không tính nó là response cho heartbeat mới.
- Không kéo dài session vô hạn chỉ vì packet replay.
- Ghi nhận duplicate/reordered nếu có ích cho vận hành.
- Kiểm tra authentication và replay window khi protocol cần chống giả mạo.

Với TCP stream, message framing phải rõ ràng vì TCP không bảo toàn ranh giới từng lần send. Với UDP, mỗi datagram là một message nhưng vẫn cần kiểm tra length, version và authentication.

## 5. Chọn interval và timeout

Heartbeat interval là khoảng thời gian giữa các lần gửi probe. Timeout là thời gian chờ response. Miss threshold là số lần timeout liên tiếp trước khi chuyển trạng thái peer sang nghi ngờ hoặc mất kết nối.

Ví dụ cấu hình minh họa:

- Heartbeat interval: 15 giây.
- Response timeout: 5 giây.
- Miss threshold: 3 lần.
- Reconnect backoff: bắt đầu 1 giây, tăng dần và có giới hạn.

Các giá trị này không phải mặc định phổ quát. Ứng dụng tương tác thời gian thực có thể cần phát hiện nhanh hơn; thiết bị di động hoặc mạng vệ tinh có thể cần khoảng chờ dài hơn.

### Chọn theo latency thực tế

Đo RTT ở điều kiện bình thường và khi tải cao. Timeout cần lớn hơn độ trễ bình thường ở percentile phù hợp cộng với khoảng dự phòng cho scheduling, jitter và xử lý peer.

Không chọn timeout chỉ dựa trên RTT trung bình. Một hệ thống có p99 RTT cao hơn nhiều p50 có thể tạo false positive nếu timeout quá sát median.

### Miss threshold và false positive

Một heartbeat bị mất không nhất thiết có nghĩa peer đã chết. Có thể datagram bị drop, response bị trễ hoặc event loop đang bận.

Dùng nhiều lần miss liên tiếp giúp giảm false positive, nhưng làm tăng thời gian phát hiện lỗi. Hãy cân bằng:

- Thời gian phát hiện tối đa mong muốn.
- Tỷ lệ packet loss và jitter của mạng.
- Chi phí heartbeat.
- Hậu quả khi ngắt nhầm một session còn sống.
- Khả năng reconnect và khôi phục trạng thái.

### Timer có jitter

Nếu hàng nghìn client gửi heartbeat đúng mỗi 15 giây, chúng có thể đồng bộ và tạo burst. Thêm jitter ngẫu nhiên vào interval để phân tán tải.

Ví dụ: interval danh nghĩa 15 giây, mỗi lần chọn một khoảng nhỏ quanh giá trị đó theo policy đã định. Không dùng jitter để vượt qua deadline tối đa của session.

## 6. State machine cho heartbeat và connection

Không nên điều khiển reconnect bằng một biến boolean đơn giản như connected=true/false. Dùng state machine rõ ràng giúp xử lý race giữa timeout, response, close và reconnect.

Các trạng thái gợi ý:

| State | Ý nghĩa | Hành động chính |
|---|---|---|
| CONNECTING | Đang thiết lập transport | Chờ connect/handshake deadline |
| AUTHENTICATING | Đang xác thực peer | Chờ authentication result |
| ACTIVE | Transport và session hoạt động | Xử lý request, heartbeat |
| SUSPECT | Heartbeat quá hạn nhưng chưa kết luận mất | Giảm workload hoặc probe lại |
| DISCONNECTED | Transport không còn dùng được | Ngừng gửi trên socket cũ |
| RECONNECTING | Đang thử kết nối mới | Backoff, jitter, retry budget |
| RECOVERING | Transport mới đã có, đang phục hồi session | Authenticate, resume, reconcile |
| CLOSED | Session đã kết thúc có chủ đích | Không reconnect tự động |

~~~text
CONNECTING
    |
    v
AUTHENTICATING
    |
    v
ACTIVE <----------------------+
    |                         |
    | heartbeat timeout       | valid PONG / traffic
    v                         |
SUSPECT ----------------------+
    |
    | threshold exceeded / transport error
    v
DISCONNECTED
    |
    v
RECONNECTING
    |
    | connect + authenticate
    v
RECOVERING
    |
    | session resume succeeds
    v
ACTIVE

CLOSED: kết thúc có chủ đích, không tự reconnect
~~~

### Quy tắc chuyển trạng thái

- Chỉ một thành phần quản lý connection lifecycle được quyền quyết định reconnect.
- Mỗi connection có generation/epoch để bỏ qua callback cũ.
- Khi socket cũ đã đóng, mọi send trên socket đó phải dừng.
- PONG đến muộn từ connection cũ không được kích hoạt session cũ.
- Một reconnect mới phải có deadline riêng.
- Session resume thất bại cần có đường fallback: tạo session mới, yêu cầu đăng nhập lại hoặc báo lỗi rõ ràng.
- Close chủ động phải phân biệt với lỗi mạng để tránh reconnect ngoài ý muốn.

## 7. Phát hiện half-open và network partition

Half-open connection là tình huống một phía vẫn nghĩ kết nối tồn tại trong khi phía kia hoặc đường truyền không còn hoạt động. Ví dụ server bị tắt nguồn mà client chưa nhận được FIN/RST; client vẫn giữ socket cho đến khi có traffic hoặc timer phát hiện lỗi.

Network partition xảy ra khi hai vùng mạng không thể trao đổi, dù process ở cả hai phía vẫn chạy. Một timeout không thể cho biết chắc chắn peer chết hay chỉ bị chia cắt khỏi mạng.

### Chính sách khi peer ở trạng thái SUSPECT

Tùy ứng dụng, có thể:

- Tạm dừng gửi request không idempotent.
- Tiếp tục nhận dữ liệu đã đến.
- Đặt request mới vào bounded queue trong thời gian ngắn.
- Không xác nhận hoàn tất thao tác chưa commit.
- Gửi một probe bổ sung nếu deadline cho phép.
- Hiển thị trạng thái degraded cho người dùng.

Không giữ queue vô hạn trong lúc mất kết nối. Giới hạn cả số message, byte và thời gian chờ; khi vượt ngưỡng phải từ chối, drop theo policy hoặc ghi durable queue.

### Tránh false failure

Nếu service chậm vì CPU overload, heartbeat cũng có thể bị trễ. Reconnect tất cả client trong lúc server quá tải có thể làm tình hình nặng hơn.

Heartbeat handler nên phản ánh thành phần mà ứng dụng muốn kiểm tra. Nếu event loop chính bị kẹt, heartbeat nên có khả năng phát hiện điều đó; nếu probe chạy độc lập, hãy báo rõ nó chỉ kiểm tra process/transport cơ bản.

## 8. Reconnect với exponential backoff và jitter

Reconnect ngay lập tức trong vòng lặp có thể tạo hàng nghìn connect attempt mỗi giây. Khi server vừa khởi động lại, mọi client cùng reconnect có thể tạo reconnect storm, làm server tiếp tục quá tải.

Exponential backoff tăng thời gian chờ sau mỗi lần thất bại. Jitter thêm độ ngẫu nhiên để các client không đồng bộ.

Một policy minh họa:

\[
d_n = \min(d_{\max}, d_0 \times 2^n)
\]

Sau đó áp dụng jitter:

\[
wait_n \sim U(\alpha d_n,\ d_n)
\]

Trong đó d0 là thời gian chờ ban đầu, dmax là giới hạn, n là số lần thất bại liên tiếp và alpha là hệ số giới hạn dưới được chọn theo policy.

Ví dụ:

| Lần thử | Backoff trước jitter |
|---:|---:|
| 1 | 1 giây |
| 2 | 2 giây |
| 3 | 4 giây |
| 4 | 8 giây |
| 5 | 16 giây |
| 6 trở đi | Tối đa 30 giây |

Các giá trị chỉ mang tính minh họa. Chọn d0, dmax và jitter theo SLA, tải server và loại client.

### Retry budget

Đặt giới hạn cho số lần thử hoặc tổng thời gian reconnect. Khi vượt budget:

- Chuyển sang trạng thái cần can thiệp hoặc chờ chu kỳ dài hơn.
- Báo lỗi cho caller.
- Không tiếp tục retry dày vô hạn.
- Giữ trạng thái session ở nơi an toàn nếu có thể.
- Cho phép người dùng hoặc supervisor kích hoạt lại theo policy.

Nếu service có nhiều tầng retry (client, SDK, proxy, service mesh), tổng số attempt có thể nhân lên. Cần thống nhất retry owner và ngân sách trên toàn request path.

### Reset backoff khi nào?

Không reset backoff chỉ vì TCP connect thành công. Nếu server accept connection nhưng authentication hoặc session resume thất bại liên tục, client vẫn có thể tạo tải lớn.

Chỉ reset backoff sau khi session đã đạt trạng thái ACTIVE ổn định hoặc theo policy có định nghĩa rõ. Có thể dùng thời gian ổn định tối thiểu trước khi reset.

## 9. Reconnect TCP: transport mới, state cũ không tự quay lại

Khi TCP connection bị mất, client phải tạo socket mới và thực hiện handshake mới. Sequence number, congestion state và socket buffer của connection cũ không được tiếp tục như connection mới.

Quy trình thường gồm:

1. Phát hiện connection cũ không còn dùng được.
2. Ngừng ghi và hủy các timer/callback gắn với generation cũ.
3. Tạo socket mới.
4. Kết nối đến endpoint phù hợp.
5. Thực hiện TLS handshake nếu dùng TLS.
6. Xác thực lại identity hoặc refresh credential theo policy.
7. Gửi session resume request.
8. Server xác minh session, quyền và resume position.
9. Hai bên reconcile request đang chờ và trạng thái đã commit.
10. Chỉ chuyển ACTIVE khi điều kiện phục hồi đã đạt.

### TCP keepalive không phải reconnect

Keepalive chỉ giúp phát hiện một số peer/path không phản hồi. Ứng dụng vẫn cần đóng connection cũ, tạo socket mới và phục hồi application session.

### DNS và endpoint thay đổi

Sau reconnect, DNS có thể trả địa chỉ khác hoặc service có thể chuyển sang node khác. Session state phải có thể được truy xuất từ node mới hoặc có cơ chế định tuyến đến đúng owner. Không giả định reconnect luôn quay lại cùng IP.

## 10. Reconnect UDP: session là logic ứng dụng

UDP không có TCP connection để reconnect. Ứng dụng thường cần:

- Tiếp tục gửi datagram đến endpoint đã biết hoặc endpoint mới.
- Xác thực lại peer khi cần.
- Tạo hoặc làm mới session token.
- Xác định datagram nào thuộc phiên cũ.
- Phát hiện duplicate, reorder và replay.
- Khôi phục subscription hoặc trạng thái logic.

Nếu client đổi IP/port do roaming hoặc NAT mapping thay đổi, server có thể nhìn thấy endpoint mới. Không tự động tin endpoint mới chỉ vì nó gửi cùng session ID. Cần chứng minh quyền sở hữu session bằng token/challenge được xác thực.

### UDP session timeout

Server thường đặt idle timeout cho session. Timeout cần tính đến heartbeat interval, jitter, packet loss và NAT behavior. Nếu timeout quá ngắn, session hợp lệ trên mạng di động có thể bị xóa; nếu quá dài, server giữ state cho client đã mất.

Dùng session lease hoặc expiry rõ ràng, có refresh có xác thực. Giới hạn số session và bộ nhớ để tránh state exhaustion.

## 11. Thiết kế session recovery

Reconnect chỉ tạo transport mới. Recovery phải xác định client có thể tiếp tục từ đâu và dữ liệu nào cần gửi lại.

### Session token

Một resume token nên:

- Có entropy đủ lớn hoặc được bảo vệ bằng cơ chế mật mã chuẩn.
- Gắn với identity và quyền cụ thể.
- Có expiry và cơ chế revoke/rotate.
- Không chứa secret dạng rõ nếu có thể tránh.
- Được truyền qua kênh đã xác thực/bảo mật.
- Không thể dùng để nâng quyền hoặc truy cập tenant khác.

Token là credential. Không ghi token vào log hoặc URL công khai; bảo vệ khi lưu ở client.

### Session ID và epoch

Session ID nhận diện phiên logic; epoch/generation phân biệt các lần kết nối hoặc lần phục hồi.

Ví dụ:

~~~text
session_id = S-83F1
epoch = 12
connection_id = C-901
last_committed_sequence = 450
~~~

Khi reconnect, server có thể cấp epoch mới. Message đến từ epoch cũ cần bị từ chối hoặc xử lý theo quy tắc rõ ràng để tránh hai connection cùng điều khiển một session.

### Resume request

Một resume request có thể gồm:

- Session ID.
- Resume token.
- Client protocol version.
- Epoch/generation hiện tại.
- Last committed sequence hoặc offset.
- Các capability cần khôi phục.
- Nonce để chống replay.

Server xác minh token, quyền, expiry, trạng thái session và khả năng tiếp tục. Sau đó trả resume accepted hoặc yêu cầu full resynchronization.

### Resume response

Response có thể chỉ rõ:

- Epoch mới.
- Server committed offset.
- Client cần gửi lại từ sequence nào.
- Các subscription đã được khôi phục.
- Những request đang ở trạng thái unknown.
- Có cần tải snapshot mới hay không.

Không chỉ trả một cờ success nếu hai bên chưa thống nhất vị trí dữ liệu.

## 12. Exactly-once không tự có từ reconnect

Giả sử client gửi lệnh chuyển tiền hoặc tạo đơn hàng. Server thực hiện thao tác nhưng response bị mất trước khi đến client. Client reconnect và gửi lại. Nếu server không nhận diện duplicate, thao tác có thể được thực hiện hai lần.

TCP bảo đảm thứ tự byte trong một connection, nhưng không bảo đảm một operation nghiệp vụ chỉ chạy một lần qua nhiều connection. UDP càng không cung cấp bảo đảm đó.

### Dùng request ID và idempotency key

Mỗi operation có side effect nên mang ID duy nhất hoặc idempotency key:

~~~text
REQUEST {
  session_id: "S-83F1",
  request_id: "R-10028",
  operation: "create-order",
  payload: ...
}
~~~

Server lưu kết quả theo identity và request ID. Khi nhận lại cùng ID:

- Nếu đã commit, trả kết quả đã lưu.
- Nếu đang xử lý, trả trạng thái đang xử lý hoặc đồng bộ với worker.
- Nếu chưa từng thấy, thực hiện theo transaction.
- Nếu cùng ID nhưng payload khác, từ chối như conflict.

Lưu idempotency record và business effect cần được phối hợp transactionally hoặc bằng cơ chế durable tương đương. Nếu ghi record và side effect tách rời, crash ở giữa vẫn có thể gây duplicate hoặc mất kết quả.

### Các mức delivery semantics

| Semantics | Ý nghĩa |
|---|---|
| At-most-once | Không xử lý lặp, nhưng có thể mất thao tác |
| At-least-once | Retry cho đến khi xác nhận, có thể duplicate |
| Effectively-once | Retry kết hợp dedup/idempotency để hiệu ứng nghiệp vụ chỉ xảy ra một lần trong phạm vi thiết kế |
| Exactly-once | Yêu cầu rất mạnh, cần xác định phạm vi và transaction; không được suy ra từ TCP/UDP |

Trong hệ phân tán, hãy định nghĩa exactly-once ở ranh giới nghiệp vụ cụ thể và chứng minh bằng transaction, deduplication và recovery logic. Đừng dùng thuật ngữ này chỉ vì transport có ACK.

## 13. Khôi phục subscription, stream và offset

Với ứng dụng stream hoặc telemetry, session có thể chứa cursor/offset đã xử lý. Sau reconnect, client cần biết tiếp tục từ đâu.

Một quy trình phổ biến:

1. Client lưu last committed offset bền vững.
2. Khi reconnect, client gửi offset cùng resume token.
3. Server kiểm tra offset có còn nằm trong retention window.
4. Nếu hợp lệ, server phát tiếp từ offset kế tiếp.
5. Client deduplicate các message có thể đã nhận trước khi disconnect.
6. Client commit offset sau khi xử lý bền vững.
7. Nếu offset quá cũ, server yêu cầu snapshot/resync.

Không cập nhật offset chỉ khi nhận byte hoặc datagram. Cập nhật tại mốc ứng dụng đã xử lý và lưu trạng thái theo semantics của workload.

### Snapshot và delta

Nếu session state nhỏ, có thể gửi lại toàn bộ state khi resume. Nếu state lớn, dùng snapshot và delta:

- Snapshot xác định trạng thái tại version N.
- Delta chứa thay đổi sau N.
- Client áp dụng delta theo thứ tự và kiểm tra version.
- Nếu thiếu delta hoặc version không khớp, tải snapshot mới.

Cần versioning để phát hiện state divergence, không chỉ dựa vào thời gian kết nối.

## 14. Heartbeat và reconnect trên UDP

UDP datagram có thể mất hoặc đến trễ. Một heartbeat request không có response có thể do:

- Request bị mất trên đường đi.
- Response bị mất.
- Server quá tải.
- NAT mapping hết hạn.
- Client đổi endpoint.
- Server không còn session.
- Firewall chặn chiều inbound hoặc outbound.

### Challenge-response

Với UDP qua mạng không tin cậy, server có thể dùng challenge nhỏ để xác minh endpoint có thể nhận phản hồi. Tuy nhiên, challenge không thay thế authentication. Session resume cần token hoặc proof được xác thực.

### Chống replay và endpoint spoofing

- Dùng nonce hoặc sequence number được bảo vệ bằng MAC/AEAD.
- Có replay window và expiry.
- Không tin session ID đơn thuần.
- Không cấp state lớn trước khi xác minh.
- Giới hạn response trước xác minh để giảm amplification.
- Ràng buộc session với identity, không chỉ IP/port.

### NAT keepalive

Một số ứng dụng gửi datagram định kỳ để giữ mapping NAT. Interval phải được chọn theo môi trường NAT thực tế và policy của mạng. Gửi quá dày gây tốn pin/băng thông; gửi quá thưa có thể để mapping hết hạn.

NAT keepalive chỉ cố duy trì mapping. Nó không chứng minh peer đang xử lý request hoặc session còn hợp lệ.

## 15. Tránh reconnect storm và thundering herd

Sau một lần server restart hoặc network outage, nhiều client có thể reconnect cùng lúc. Nếu tất cả dùng cùng backoff cố định, server nhận burst mới ngay sau khi khởi động.

Biện pháp:

- Exponential backoff có jitter.
- Retry budget theo client và toàn hệ thống.
- Giới hạn concurrent handshake và session recovery.
- Admission control và load shedding.
- Phân tán reconnect theo shard/tenant.
- Cache hoặc tối ưu bước authentication có kiểm soát.
- Health/readiness gate trước khi client gửi workload lớn.
- Server trả retry-after hoặc overload signal khi protocol hỗ trợ.
- Không reset backoff quá sớm.

Nếu server vừa khởi động nhưng database chưa sẵn sàng, readiness phải phản ánh điều đó. Accept TCP không đồng nghĩa ứng dụng đã sẵn sàng phục hồi session.

## 16. Quản lý queue trong thời gian mất kết nối

Khi peer offline, ứng dụng có thể muốn xếp request chờ reconnect. Queue cần giới hạn:

- Số message.
- Tổng byte.
- Tuổi tối đa của message.
- Số operation có side effect.
- Deadline nghiệp vụ.
- Số lần retry.
- Mức ưu tiên và policy drop.

Không phải dữ liệu nào cũng nên queue. Ví dụ telemetry mới có thể thay thế sample cũ; lệnh điều khiển có thể hết hạn; giao dịch tài chính cần durable workflow riêng.

### Phân loại message

| Loại dữ liệu | Hành vi khi disconnect |
|---|---|
| Presence/heartbeat | Bỏ các message cũ, chỉ giữ trạng thái mới nhất |
| Telemetry snapshot | Có thể gộp hoặc bỏ sample cũ theo policy |
| Event cần audit | Durable queue và sequence/offset |
| Command có side effect | Request ID, expiry, idempotency và trạng thái kết quả |
| UI update tạm thời | Có thể resync từ snapshot mới |
| Subscription state | Khôi phục bằng version hoặc đăng ký lại |

Khi reconnect, không phát toàn bộ queue không giới hạn. Dùng rate limit và ưu tiên theo deadline.

## 17. Bảo mật của heartbeat và session recovery

Heartbeat và resume endpoint có thể bị lợi dụng để tiêu tốn CPU/bộ nhớ hoặc chiếm session.

Kiểm soát cần có:

- Xác thực message và session token.
- Authorization cho từng action sau reconnect.
- Expiry, rotation và revocation token.
- Nonce/sequence chống replay.
- Rate limit heartbeat và resume request.
- Giới hạn số session/identity và số recovery đồng thời.
- Response nhỏ trước khi xác thực.
- Log có correlation ID nhưng không chứa token.
- Không cho epoch cũ điều khiển session mới.
- TLS cho TCP; DTLS hoặc QUIC khi phù hợp với UDP-based transport.

Không coi source IP là identity. Client di động hoặc NAT có thể đổi endpoint hợp lệ; ngược lại, source IP quen thuộc không chứng minh client được phép tiếp tục session.

## 18. Ví dụ thiết kế: client TCP reconnect

Một client API giữ kết nối TCP lâu dài. Server có thể restart trong lúc client đang idle.

Quy trình:

1. Client gửi application heartbeat mỗi khoảng đã cấu hình.
2. Client lưu thời điểm gửi, sequence và nonce.
3. Nếu PONG không đến trước timeout, chuyển ACTIVE sang SUSPECT.
4. Sau ngưỡng miss hoặc socket error, chuyển DISCONNECTED.
5. Dừng gửi trên socket cũ và tăng connection generation.
6. Chờ backoff có jitter.
7. Tạo TCP socket mới và thực hiện TLS/authentication.
8. Gửi resume request với session token, epoch và last committed request ID.
9. Server xác minh session và trả committed state.
10. Client reconcile request unknown bằng idempotency key.
11. Chỉ chuyển ACTIVE khi session recovery hoàn tất.
12. Reset backoff sau khi hoạt động ổn định theo policy.

~~~text
Client                         Server
  |                               |
  |---- TCP + TLS connect ------->|
  |---- authenticate ------------>|
  |<--- session established ------|
  |                               |
  |---- PING seq=10 ------------->|
  |<--- PONG seq=10 ---------------|
  |                               |
  |       network interruption   |
  |                               |
  |---- PING seq=11 ----X         |
  |       timeout                 |
  |       SUSPECT                 |
  |       DISCONNECTED            |
  |       backoff + jitter        |
  |                               |
  |---- new TCP + TLS ----------->|
  |---- RESUME token, offset ---->|
  |<--- RESUME accepted, epoch ---|
  |---- reconcile pending IDs --->|
  |<--- results ------------------|
  |       ACTIVE                  |
~~~

Heartbeat chỉ phát hiện mất phản hồi; resume protocol mới khôi phục trạng thái logic.

## 19. Ví dụ thiết kế: thiết bị UDP roaming

Một thiết bị gửi telemetry UDP qua Wi-Fi. Khi chuyển access point, source IP/port có thể thay đổi và NAT mapping cũ không còn dùng được.

Thiết kế có thể:

1. Mỗi datagram có device identity reference, session ID, sequence và authentication tag.
2. Server theo dõi last-seen time và session lease.
3. Client gửi heartbeat có nonce theo interval kèm jitter.
4. Nếu không nhận ACK trong threshold, client chuyển sang SUSPECT.
5. Client gửi resume challenge qua endpoint mới.
6. Server xác minh token và challenge, kiểm tra expiry và replay.
7. Server cập nhật endpoint sau khi xác thực thành công.
8. Server trả last accepted sequence hoặc yêu cầu snapshot.
9. Client gửi tiếp từ sequence/offset được thống nhất.
10. Duplicate datagram được deduplicate; dữ liệu quá cũ bị loại theo policy.

Không cập nhật endpoint chỉ dựa vào một datagram có session ID. Kẻ giả mạo có thể cố chiếm phiên hoặc làm server gửi response đến nạn nhân.

## 20. Quan sát và vận hành

Theo dõi các metric:

| Metric | Ý nghĩa |
|---|---|
| heartbeat_sent_total | Số heartbeat đã gửi |
| heartbeat_timeout_total | Số heartbeat hết hạn |
| heartbeat_rtt | RTT của heartbeat response |
| peer_suspect_sessions | Session đang ở trạng thái nghi ngờ |
| reconnect_attempts_total | Tổng lần reconnect |
| reconnect_success_total | Reconnect thành công |
| reconnect_duration | Thời gian từ disconnect đến ACTIVE |
| resume_success/failure | Kết quả phục hồi session |
| duplicate_request_total | Request bị deduplicate |
| session_expired_total | Session hết hạn |
| recovery_queue_depth | Số/byte request chờ xử lý |
| recovery_overload_total | Recovery bị từ chối do quá tải |

Dùng histogram cho RTT và reconnect duration; phân tích p50/p95/p99. Tránh label metric có session ID hoặc IP tùy ý vì cardinality có thể tăng không giới hạn. Dùng structured logs với correlation ID và sampling phù hợp.

### Log nên có

- Session ID đã được che hoặc mã hóa theo policy.
- Connection generation/epoch.
- State transition và nguyên nhân.
- Heartbeat sequence và elapsed time.
- Reconnect attempt và backoff.
- Resume offset/version.
- Số request pending/committed/unknown.
- Kết quả authentication/authorization.
- Error code và transport endpoint ở mức cần thiết.

Không ghi resume token, secret hoặc payload nhạy cảm.

## 21. Kiểm thử failure mode

Thiết kế test có kiểm soát để xác nhận state machine:

1. Đóng TCP graceful bằng FIN.
2. Reset TCP bằng RST.
3. Drop packet trong một khoảng thời gian.
4. Tạo network partition một chiều và hai chiều.
5. Làm server process treo nhưng kernel vẫn sống.
6. Restart server trong lúc client idle.
7. Hết hạn NAT mapping hoặc firewall idle state.
8. Đổi IP/port của client.
9. Làm mất PONG nhưng giữ PING.
10. Làm mất ACK sau khi server đã commit request.
11. Gửi PONG trễ từ connection generation cũ.
12. Tạo nhiều client reconnect đồng thời.
13. Làm database chưa ready sau khi listener đã mở.
14. Làm resume token hết hạn hoặc bị revoke.
15. Gửi duplicate/reordered UDP heartbeat và request.

Đo thời gian phát hiện, thời gian reconnect, tỷ lệ false positive, duplicate operation, queue growth và mức tải server. Mỗi test cần có điều kiện dừng và giới hạn tải.

## 22. Những nhầm lẫn thường gặp

- **“TCP connection còn ESTABLISHED nghĩa peer process còn khỏe.”** Sai. Kernel có thể giữ state dù process peer treo hoặc đường truyền bị partition.
- **“TCP keepalive thay thế application heartbeat.”** Sai. Keepalive không xác nhận nghiệp vụ và timer có thể quá dài.
- **“Heartbeat PONG nghĩa mọi request đã commit.”** Sai. PONG chỉ xác nhận heartbeat theo semantics đã định nghĩa.
- **“Reconnect là tiếp tục socket cũ.”** Sai. TCP reconnect tạo connection mới với state transport mới.
- **“UDP connect() là handshake.”** Sai. Nó đặt peer mặc định, không tạo connection handshake.
- **“Client đổi IP thì phải tin session ID cũ.”** Sai. Phải xác thực resume và endpoint migration.
- **“Retry vô hạn đảm bảo cuối cùng sẽ thành công.”** Sai. Nó có thể gây reconnect storm và quá tải.
- **“Backoff cố định là đủ.”** Sai. Nhiều client có thể đồng bộ retry; cần jitter.
- **“Reset backoff ngay sau TCP connect.”** Có thể sai. Authentication hoặc recovery vẫn có thể thất bại và tạo tải.
- **“Một timeout chứng minh peer đã chết.”** Sai. Peer có thể chậm hoặc mạng đang partition.
- **“Gửi lại request sau reconnect luôn an toàn.”** Sai. Server có thể đã commit request trước khi response mất; cần idempotency/deduplication.
- **“Giữ mọi request trong memory khi offline.”** Sai. Queue không giới hạn gây cạn bộ nhớ và xử lý dữ liệu hết hạn.
- **“Session ID là credential.”** Sai. Session cần token/proof được xác thực và quyền phù hợp.
- **“Heartbeat interval càng ngắn càng tốt.”** Sai. Nó tăng traffic, pin, CPU và nguy cơ false positive.

## 23. Tự kiểm tra

**Câu 1:** TCP keepalive và application heartbeat khác nhau thế nào?

**Trả lời:** TCP keepalive là probe ở tầng transport để phát hiện một số peer/path không phản hồi; application heartbeat là message theo protocol, có thể kiểm tra session hoặc trạng thái ứng dụng. Cả hai đều không tự xác nhận mọi thao tác nghiệp vụ đã commit.

**Câu 2:** Vì sao heartbeat timeout không chứng minh peer đã chết?

**Trả lời:** Packet hoặc response có thể bị mất/trễ, event loop có thể bị scheduling chậm hoặc đường mạng có thể partition. Timeout là quyết định theo policy và thời gian, không phải bằng chứng tuyệt đối.

**Câu 3:** Vì sao reconnect TCP cần session recovery riêng?

**Trả lời:** TCP connection mới có sequence/state transport mới. Subscription, identity, request đã commit và offset là trạng thái ứng dụng, phải được xác minh và khôi phục qua protocol riêng.

**Câu 4:** Vì sao exponential backoff cần jitter?

**Trả lời:** Jitter phân tán thời điểm retry của nhiều client, tránh chúng đồng bộ tạo reconnect storm sau outage hoặc server restart.

**Câu 5:** Làm sao tránh xử lý một request hai lần sau reconnect?

**Trả lời:** Dùng request ID/idempotency key, lưu kết quả xử lý bền vững và deduplicate retry. Client cần phân biệt request chưa gửi, đang xử lý, đã commit nhưng mất response và chưa biết kết quả.

**Câu 6:** Với UDP, có thể cập nhật endpoint session chỉ dựa vào source IP/port mới không?

**Trả lời:** Không. IP/port có thể đổi do NAT hoặc roaming và cũng có thể bị giả mạo. Cần challenge hoặc proof được xác thực gắn với session identity, có expiry và replay protection.

## Ghi nhớ

Heartbeat phát hiện peer không phản hồi theo một timeout policy; reconnect tạo transport mới; session recovery khôi phục ngữ cảnh ứng dụng. TCP keepalive không thay thế application heartbeat, và UDP không có transport connection để reconnect theo nghĩa TCP. Dùng state machine rõ ràng, timer dựa trên latency thực tế, missed-heartbeat threshold, exponential backoff có jitter và retry budget. Khi phục hồi, xác thực lại identity/token, dùng epoch và offset, reconcile request đang chờ, deduplicate bằng idempotency key và giới hạn queue. Không coi timeout là bằng chứng peer đã chết, PONG là xác nhận nghiệp vụ, hay reconnect là bảo đảm request chỉ được xử lý một lần. Đo liveness, recovery duration, false positive và reconnect load trong các failure test có kiểm soát.

