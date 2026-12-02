# Luồng mạng, kết nối và quan hệ client-server

Một service gửi ít byte nhưng tạo nhiều kết nối mới có thể gặp vấn đề khác với service tải một file lớn trên một kết nối ổn định. Một request chậm cũng có thể do xử lý ứng dụng dù TCP round-trip time vẫn thấp. Muốn đọc dữ liệu mạng trong Datadog, trước hết cần biết mỗi hàng, mỗi đường nối và mỗi chỉ số đang đại diện cho đơn vị nào.

Bài này giải thích packet, kết nối, request và luồng tổng hợp; cách nhận diện client–server; và cách dùng các khái niệm đó để điều tra dependency. Lab dùng HTTP giữa hai máy riêng để quan sát địa chỉ, port, connection reuse và thời gian chờ do ứng dụng tạo ra.

## 1. Bốn đơn vị cần phân biệt

| Đơn vị | Ý nghĩa trong bài | Ví dụ |
|---|---|---|
| Packet | Một đơn vị dữ liệu truyền ở lớp mạng | Gói mang một phần dữ liệu hoặc thông tin điều khiển |
| Kết nối TCP | Phiên truyền byte giữa hai endpoint | Client `10.20.1.10:51042` tới server `10.20.2.20:8080` |
| Request ứng dụng | Một thao tác theo giao thức ứng dụng | `GET /lab` hoặc một câu SQL |
| Flow/luồng tổng hợp | Nhóm dữ liệu trao đổi theo khóa và cửa sổ quan sát | Traffic từ nhóm client service tới nhóm server service |

TCP cung cấp byte stream có thứ tự và cơ chế truyền lại; ranh giới packet không phải ranh giới request. Một request có thể trải qua nhiều packet, và một kết nối có thể mang nhiều request. [TCP specification, RFC 9293](https://www.rfc-editor.org/rfc/rfc9293.html).

Trong một hệ thống HTTP dùng connection reuse, 100 request không nhất thiết tạo 100 TCP connections. Với HTTP/2, nhiều trao đổi còn có thể đồng thời dùng cùng kết nối. [HTTP/2, RFC 9113](https://www.rfc-editor.org/rfc/rfc9113.html).

Ngược lại, một thao tác nghiệp vụ có retry, redirect hoặc gọi nhiều dependency có thể tạo nhiều request và nhiều kết nối. Không dùng số TCP connections thay trực tiếp cho request rate, cũng không dùng số packet thay cho số giao dịch thành công.

Từ “flow” không có cùng khóa trong mọi sản phẩm. Trước khi diễn giải, xem dữ liệu đến từ Agent trên host, thiết bị xuất NetFlow hay một công cụ khác; kiểm tra protocol, endpoint, hướng, cửa sổ tổng hợp và những tag đang dùng.

## 2. Đọc endpoint và chiều truyền trên một kết nối

Xét một client chủ động gọi server:

```text
TCP
Client: 10.20.1.10:51042
Server: 10.20.2.20:8080
```

Địa chỉ và port của hai phía phân biệt các socket. Trong bối cảnh định danh một lượt trao đổi mạng, người vận hành thường ghi thêm protocol để tạo bộ thông tin gồm source IP, source port, destination IP, destination port và protocol.

```text
Request data:  10.20.1.10:51042 -> 10.20.2.20:8080
Response data: 10.20.2.20:8080  -> 10.20.1.10:51042
```

Phản hồi đi ngược chiều byte, nhưng server không biến thành bên khởi tạo một kết nối mới chỉ vì nó gửi response. Client/server là vai trò trên kết nối; source/destination trong một packet phụ thuộc packet đang xem.

Với ví dụ này, `51042` là port được client dùng cho lượt kết nối; `8080` là port mà server phục vụ. Port nhỏ hơn không phải bằng chứng chắc chắn về vai trò. Một chương trình có thể chọn port khác thường; proxy và cơ chế chuyển tiếp còn làm thay đổi những gì từng điểm quan sát nhìn thấy.

Datadog Network Analytics xác định client là bên mở kết nối và server là bên đáp ứng. Vì vậy, một hàng client A → server B không cần có hàng B → A tương đương chỉ để biểu diễn response của cùng kết nối. [Network Analytics: traffic direction](https://docs.datadoghq.com/network_monitoring/cloud_network_monitoring/network_analytics/#understanding-client-and-server-roles-in-relation-to-traffic-direction).

Ví dụ: A gọi B 1.000 lần và nhận nhiều dữ liệu trả về. Nếu B không chủ động mở kết nối tới A, thiếu dependency B-client → A-server không chứng minh response bị mất.

## 3. Vai trò gắn với từng chặng, không gắn cố định với một máy

Một API có thể vừa là server của người dùng vừa là client của database:

```mermaid
flowchart LR
    U[Người dùng: client] -->|Kết nối 1| A[API: server ở chặng 1]
    A -->|Kết nối 2| D[(Database: server ở chặng 2)]
```

Ở kết nối 2, process API giữ vai trò client. Nếu API còn gọi DNS, cache và một dịch vụ thanh toán, nó có thêm các quan hệ riêng với các endpoint đó.

| Chặng | Bên khởi tạo | Bên đáp ứng | Câu hỏi vận hành |
|---|---|---|---|
| Trình duyệt → API | Trình duyệt | API hoặc gateway | Người dùng tới được điểm vào không? |
| API → database | API | Database endpoint | Kết nối, wait hoặc query có bất thường không? |
| API → resolver | API/OS resolver | DNS resolver | Tên đích có được phân giải không? |
| Worker → dịch vụ ngoài | Worker | API bên ngoài | Phần nào của dependency nằm trong khả năng quan sát? |

Vì thế, câu “máy A là server nên chỉ có traffic vào” thường quá đơn giản. Hãy viết quan hệ bằng từng chặng và loại thao tác trước khi lọc dữ liệu.

### UDP cần cách đọc phù hợp

UDP cung cấp datagrams, không có vòng đời kết nối TCP và bảo đảm delivery giống TCP. Công cụ có thể gom các datagrams theo endpoint và thời gian để biểu diễn luồng, nhưng không nên đọc đó là một TCP session với handshake hoặc retransmit của TCP. [UDP, RFC 768](https://www.rfc-editor.org/rfc/rfc768.html).

Với DNS, xác định client gửi query và resolver trả lời. Nếu phân giải thất bại trước khi gọi HTTP, có thể chưa tồn tại kết nối TCP nào tới server HTTP đích. Thiếu flow tới API trong trường hợp này không tự chứng minh firewall API chặn kết nối.

## 4. Từ kết nối thô tới dependency trong Datadog

Cloud Network Monitoring (CNM) tổng hợp dữ liệu ở mức IP, port và process thành quan hệ giữa các thực thể có ý nghĩa như service, container hoặc availability zone. Nhờ đó, bạn có thể điều tra theo danh tính ứng dụng thay vì ghi nhớ từng IP. [Cloud Network Monitoring](https://docs.datadoghq.com/network_monitoring/cloud_network_monitoring/).

Một hàng minh họa:

```text
client_service = orders-api
server_service = inventory-api
Khoảng quan sát = cửa sổ thời gian đã chọn
Các chỉ số = volume, throughput và tín hiệu TCP có sẵn
```

Hàng này có thể gom traffic từ nhiều process, pod hoặc kết nối. Nó không phải một trace và không tự tương ứng với request người dùng đang báo lỗi.

Thay cách group sẽ thay câu hỏi:

| Group phía client | Group phía server | Câu hỏi |
|---|---|---|
| Service | Service | Ứng dụng nào phụ thuộc ứng dụng nào? |
| Host | Host | Cặp máy nào có dấu hiệu bất thường? |
| Pod | Pod | Vấn đề có tập trung ở một workload cụ thể không? |
| Availability zone | Availability zone | Traffic hoặc latency có khác giữa các zone không? |
| Service | Domain | Ứng dụng đang gọi endpoint ngoài nào? |

CNM có các tag phía `client_*` và `server_*` để lọc/group theo hai đầu. Dùng các facet đang hiện có để chọn đúng tên tag và xem coverage của dữ liệu. [CNM tags reference](https://docs.datadoghq.com/network_monitoring/cloud_network_monitoring/tags_reference/).

Nếu group theo service nhưng endpoint không có service metadata, nó có thể nằm ở nhóm chưa phân giải. Đừng xóa mọi traffic không có tên ngay từ đầu: bạn có thể đang bỏ chính dependency cần điều tra.

Network Map giúp nhìn topology và thu hẹp một vùng quan hệ. Đường nối trên bản đồ phản ánh dữ liệu và cách group trong scope đang xem; nó không phải bản thiết kế toàn bộ hệ thống hay sơ đồ định tuyến từng router. [Network Map](https://docs.datadoghq.com/network_monitoring/cloud_network_monitoring/network_map/).

## 5. Ba góc quan sát không thay thế nhau

| Nguồn tín hiệu | Mục tiêu chính trong bài | Khi cần dùng thêm nguồn khác |
|---|---|---|
| CNM connection data | Quan hệ endpoint và hành vi mạng nhìn từ nơi có coverage | Cần nội dung giao dịch hoặc nguyên nhân trong code |
| APM traces | Đường đi và timing của các thao tác được instrument | Cần xem transport của nhiều traffic không có trace |
| Logs | Lỗi và sự kiện do thành phần phát ra | Cần tổng hợp xu hướng hoặc kiểm chứng endpoint thực tế |
| NetFlow từ thiết bị | Lưu lượng qua thiết bị/interface được xuất dữ liệu | Cần quy về process/ứng dụng cụ thể |
| Network Path | Đường đi và phép đo từ nguồn tới đích | Cần chứng minh một request nghiệp vụ cụ thể thành công |

NetFlow Monitoring nhận dữ liệu flow từ thiết bị như router hoặc firewall; nguồn và cách tổng hợp khác với CNM trên host. Không cộng tùy ý số byte của hai nguồn thành một tổng lưu lượng nếu chưa xác định trùng lặp. [NetFlow Monitoring](https://docs.datadoghq.com/network_monitoring/netflow/).

Network Path dùng các phép thăm dò ở mức host để thể hiện route tới đích. Đây là bằng chứng bổ sung cho vấn đề đường đi, không thay câu trả lời của ứng dụng đối với một request cụ thể. [Network Path](https://docs.datadoghq.com/network_monitoring/network_path/).

Khi có TLS, metadata kết nối vẫn có thể hữu ích, nhưng không suy ra chỉ từ số byte và TCP metrics rằng HTTP trả 200, database đã commit hoặc payload nghiệp vụ đúng. Những câu hỏi đó cần tín hiệu ở lớp tương ứng.

## 6. Proxy, load balancer và NAT làm đổi điểm nhìn

Không phải mọi đường gọi logic đều là một kết nối TCP duy nhất. Xét một reverse proxy kết thúc kết nối phía ngoài rồi mở kết nối tới backend:

```mermaid
flowchart LR
    C[Client A] -->|TCP chặng 1| P[Reverse proxy]
    P -->|TCP chặng 2| S[Backend B]
```

Proxy là server ở chặng 1 và client ở chặng 2. Hai chặng có thể khác port, TLS, connection pool và thời gian sống. Một lỗi trên backend không nhất thiết tạo cùng dấu hiệu TCP ở kết nối client–proxy.

Đây là ví dụ proxy kết thúc kết nối. Không suy ra mọi load balancer đều hoạt động giống sơ đồ này; cần biết cơ chế forwarding, termination và địa chỉ nào được giữ hoặc thay.

NAT có thể dịch địa chỉ/port giữa các điểm quan sát. Client nhìn local endpoint riêng, còn dịch vụ ngoài có thể nhìn địa chỉ NAT. Muốn đối chiếu, ghi cả nơi quan sát và topology dự kiến; không kết luận hai bản ghi không liên quan chỉ vì IP nguồn khác nhau.

Ví dụ tổng hợp:

```text
Phía workload: 10.20.1.10:51042 -> endpoint ngoài:443
Phía ngoài:    địa chỉ NAT:62011 -> endpoint ngoài:443
```

Tên service và metadata hỗ trợ nối ngữ cảnh, nhưng tag không tự chứng minh mọi bước đã được ánh xạ chính xác. Nếu server chỉ nhìn thấy proxy IP, cần thêm access logs hoặc tracing để biết nguồn request logic. Không dùng một header ứng dụng như `X-Forwarded-For` làm bằng chứng địa chỉ socket mà kernel quan sát.

Với service mesh, có thể còn thêm proxy cục bộ hoặc đường loopback. Hãy vẽ chặng ứng dụng–proxy và proxy–đích trước khi cộng byte, so RTT hoặc quy trách nhiệm cho một service.

## 7. Đọc chỉ số theo đơn vị và khoảng thời gian

Dữ liệu mạng cần được xem cùng workload và baseline. Giữ nguyên hai đầu, protocol, cửa sổ thời gian và cách group khi so sánh.

| Tín hiệu | Câu hỏi gợi ra | Kiểm chứng tiếp |
|---|---|---|
| Volume gửi/nhận | Bên nào đang truyền nhiều dữ liệu? | Kích thước response, batch, retry hoặc tải file |
| Throughput | Tốc độ truyền thay đổi ra sao? | So với khả năng link và mức tải trước đó |
| Kết nối mới/đóng | Client có đang tạo connection thường xuyên? | Pool, keep-alive, deploy và timeout |
| TCP RTT | Vòng gửi–ACK nhìn từ transport thay đổi thế nào? | Cặp endpoint, zone, route và điều kiện host |
| Retransmits | Có nhiều dữ liệu phải truyền lại hơn không? | Quy mô traffic, congestion và các nguồn lỗi phù hợp |
| Refusals/resets/timeouts | Lỗi ở giai đoạn hoặc phía nào? | Listener, proxy, policy, logs và thời điểm |

CNM biểu diễn TCP latency bằng smoothed RTT; các metric và coverage có giới hạn theo phiên bản/nền tảng. Kiểm tra định nghĩa cột, đơn vị và phía đo trong môi trường thực tế trước khi đặt ngưỡng. [Network Analytics TCP metrics](https://docs.datadoghq.com/network_monitoring/cloud_network_monitoring/network_analytics/#tcp).

### Volume không đồng nghĩa request count

Giả sử trong một cửa sổ, client gửi 2 MiB và nhận 40 MiB. Điều đó phù hợp với một ứng dụng gửi yêu cầu nhỏ nhưng nhận response lớn; không cần có chiều byte cân bằng.

Nếu 40 MiB được truyền trong 20 giây, tốc độ trung bình minh họa là 2 MiB/s. Khi đổi sang bit/s, còn phải đổi đơn vị byte sang bit và xác định dùng tiền tố nhị phân hay thập phân. Giữ đơn vị thống nhất với chart đang đọc.

Cũng không dùng volume của một dependency như hóa đơn cloud hoàn chỉnh. Cần thêm nguồn đo, billing boundary, vị trí tính phí và mức trùng lặp trước khi ước lượng chi phí cross-zone hoặc egress.

### RTT không phải thời gian xử lý request

Một server có thể ACK dữ liệu TCP sớm rồi mất 400 ms xử lý nghiệp vụ mới gửi HTTP response. Vì vậy RTT thấp và request latency cao không mâu thuẫn.

Ngược lại, RTT tăng đúng lúc request chậm là dấu hiệu cần điều tra, chưa đủ để chỉ ra router hoặc máy cụ thể gây lỗi. Chỉ số tổng hợp có thể đang trộn nhiều endpoint hoặc route. Thu hẹp scope rồi dùng logs, traces và host metrics để kiểm chứng.

### Retransmits cần đặt cạnh quy mô traffic

So hai đợt có tổng traffic khác nhau, số retransmits tuyệt đối có thể tăng cùng lượng trao đổi. Muốn tính tỷ lệ, phải xác định mẫu số đúng với metric đang dùng; không lấy requests làm mẫu số rồi gọi là tỷ lệ packet loss.

Một lần retransmit cũng không tự mô tả lỗi ở phía nào. Tránh chọn hành động như đổi firewall hoặc tăng server capacity chỉ từ một chart. Giữ giả thuyết cùng bằng chứng bổ sung cần có.

## 8. Chuẩn bị coverage cho lab

Dùng hai máy lab hoặc hai workload đã được phép quan sát:

```text
Client host: chạy curl, có Agent/CNM phù hợp.
Server host: chạy HTTP server lab, có Agent/CNM phù hợp.
Đường kết nối: private IP server, TCP 8080, chỉ cho nguồn lab dự kiến.
Dữ liệu: một response tổng hợp nhỏ, không có credentials.
```

Gắn danh tính dễ phân biệt, chẳng hạn client `service:flow-client`, server `service:flow-server`, cùng `env:lab`. Tag phải được cấu hình qua cơ chế mà Agent và môi trường hỗ trợ; tên file script hoặc URL không tự trở thành service tag.

CNM cần platform và thành phần thu thập được hỗ trợ. Linux dùng eBPF; Windows dùng network driver, và hỗ trợ không giống mọi loại container. Đối chiếu hướng dẫn setup cho đúng OS, kernel, Agent và cách triển khai. [Cloud Network Monitoring setup](https://docs.datadoghq.com/network_monitoring/cloud_network_monitoring/setup/).

Với một Agent host được hỗ trợ, cấu hình bật mạng có thể có phần sau trong `system-probe.yaml`:

```yaml
network_config:
  enabled: true
```

Đây là một phần cấu hình, không thay toàn bộ bước cài đặt hoặc yêu cầu quyền của platform. Áp dụng qua cách triển khai của lab, xác nhận trạng thái Agent/system-probe và dữ liệu mới trước khi chạy thử. Không suy ra Agent thu host CPU được thì CNM chắc chắn đã hoạt động.

Nếu chỉ có một máy, có thể học bằng socket local, nhưng kết quả đó không đại diện đường giữa hai host. `localhost` trong container còn phụ thuộc network namespace. Trong bài này, hai host giúp giữ rõ điểm quan sát và endpoint.

## 9. HTTP server lab có delay ở ứng dụng

Ví dụ Node.js dùng module dựng sẵn `http`. Server chỉ phục vụ response cố định; query parameter được giới hạn để thử delay, không thực thi thao tác nghiệp vụ thật.

```javascript
// flow-server.js
const http = require('node:http');

const bindAddress = process.env.LAB_BIND_IP || '127.0.0.1';

const server = http.createServer((req, res) => {
  const url = new URL(req.url, 'http://lab.invalid');
  const requested = Number(url.searchParams.get('delay_ms') || 0);
  const delayMs = Number.isFinite(requested)
    ? Math.min(1000, Math.max(0, requested))
    : 0;

  const peer = {
    remote_address: req.socket.remoteAddress,
    remote_port: req.socket.remotePort,
    local_address: req.socket.localAddress,
    local_port: req.socket.localPort,
  };

  setTimeout(() => {
    const body = JSON.stringify({ ok: true, delay_ms: delayMs });
    res.writeHead(200, {
      'Content-Type': 'application/json',
      'Content-Length': Buffer.byteLength(body),
    });
    res.end(body);
    console.log(JSON.stringify({
      stage: 'lab_response_sent',
      delay_ms: delayMs,
      ...peer,
    }));
  }, delayMs);
});

server.keepAliveTimeout = 10000;
server.listen(8080, bindAddress, () => {
  console.log(JSON.stringify({
    stage: 'lab_server_listening',
    address: bindAddress,
    port: 8080,
  }));
});
```

Chạy bằng Node.js phù hợp môi trường. Đặt `LAB_BIND_IP` thành địa chỉ private interface của máy server để client lab khác máy tới được; mặc định loopback chỉ dùng từ môi trường local tương ứng. Dùng network policy chỉ cho phạm vi lab, không mở endpoint thử delay ra Internet.

Log ghi endpoint mà socket server nhìn thấy. Nó không khẳng định đó là IP người dùng ban đầu nếu có proxy/NAT. Module HTTP cung cấp request/socket cùng cơ chế response cần cho ví dụ này. [Node.js HTTP API](https://nodejs.org/api/http.html).

## 10. Gọi một request và ghi lại endpoint thực tế

Trên client lab, thay `<SERVER_PRIVATE_IP>` rồi gọi endpoint. Ví dụ shell Linux:

```sh
curl --http1.1 --connect-timeout 2 --max-time 5 --silent --show-error --output /dev/null --write-out 'local=%{local_ip}:%{local_port} remote=%{remote_ip}:%{remote_port} code=%{http_code} new=%{num_connects} connect=%{time_connect} first_byte=%{time_starttransfer} total=%{time_total}\n' 'http://<SERVER_PRIVATE_IP>:8080/lab?delay_ms=0'
```

Trên PowerShell có thể dùng `curl.exe` và thay `/dev/null` bằng `NUL`. Giữ placeholder IP trong URL cho tới khi có đích lab cụ thể; không gọi dải địa chỉ hoặc scan các port ngoài bài thực hành.

Các giá trị curl cho biết local/remote endpoint, số kết nối mới và các mốc thời gian của lượt transfer. `time_connect` và `time_starttransfer` là thời gian tính từ lúc bắt đầu, không phải hai khoảng độc lập để cộng lại. [curl write-out reference](https://curl.se/docs/manpage.html#-w).

Lưu thời điểm, URL lab, exit result và output đo; đối chiếu local client endpoint với remote endpoint trong server log. Nếu có khác biệt địa chỉ, kiểm tra topology trước khi cho rằng log sai.

Chạy thêm lượt `delay_ms=400`. So sánh thời gian đến byte đầu và total với lượt không delay. Bạn đang cố ý làm ứng dụng chờ, không chèn độ trễ vào mạng. Nếu CNM RTT vẫn gần baseline nhưng request lâu hơn khoảng 400 ms, đó là kết quả hợp lý cần được giải thích đúng lớp.

Với endpoint đang dùng proxy môi trường, remote endpoint curl có thể là proxy. Ghi điều này vào kết quả; nếu mục tiêu lab là đường trực tiếp, dùng cấu hình không qua proxy đã được chọn cho môi trường thử và xác minh lại endpoint thay vì tự coi URL là socket đích.

## 11. So sánh connection reuse với kết nối mới

Thực hiện hai request tuần tự trong cùng process curl để client có cơ hội dùng lại connection. Ví dụ shell Linux:

```sh
curl --http1.1 --silent --show-error --connect-timeout 2 --max-time 5 --write-out 'local_port=%{local_port} new=%{num_connects} code=%{http_code}\n' --output /dev/null 'http://<SERVER_PRIVATE_IP>:8080/lab?delay_ms=0' --output /dev/null 'http://<SERVER_PRIVATE_IP>:8080/lab?delay_ms=0'
```

Trong điều kiện reuse được thực hiện, lượt sau có thể cho `new=0` và cùng local port. Server log vẫn có hai request. Nếu server, proxy hoặc client đóng connection, kết quả có thể khác; dùng output để kiểm chứng thay vì coi reuse luôn được bảo đảm.

Sau đó gọi lệnh một request ở phần trước bằng hai process curl riêng. Hai process không chia sẻ cùng connection pool, nên kết quả sẽ khác với hai transfer tuần tự trong một process có reuse. Không cần tạo hàng nghìn request để thấy khái niệm này.

So sánh bằng đơn vị rõ ràng:

| Bằng chứng | Điều có thể xác nhận |
|---|---|
| Hai server log entries | Server đã nhận hai HTTP requests trong lab |
| Curl ghi số kết nối mới theo transfer | Client có mở thêm connection cho lượt đó không |
| Endpoint giữ nguyên qua hai request | Phù hợp giả thuyết dùng cùng socket, cần xem cùng thời gian |
| CNM connections/volume trong cửa sổ | Bức tranh tổng hợp của traffic được thu |

Đừng kỳ vọng số request và số connections trong CNM bằng nhau. Giữ scope riêng cho traffic lab để không trộn kết nối của Agent, SSH, DNS hoặc những ứng dụng khác.

### Kiểm tra socket hiện tại nếu cần

Trên Windows client, có thể xem các TCP connections tới port lab:

```powershell
Get-NetTCPConnection -RemotePort 8080 |
    Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, State, OwningProcess
```

Trên Windows server, lọc `-LocalPort 8080` để xem phía socket server. Đây là ảnh chụp trạng thái hiện tại, có thể bỏ lỡ kết nối rất ngắn; không dùng nó làm bản ghi lịch sử đầy đủ. [Microsoft Get-NetTCPConnection](https://learn.microsoft.com/en-us/powershell/module/nettcpip/get-nettcpconnection).

Nếu xem trạng thái `Established` ở OS, bạn đang đếm socket ở một thời điểm. Một chart có đơn vị connections/second mô tả tốc độ sự kiện theo cửa sổ. Hai số đó không thể so trực tiếp mà không xét cách đo.

## 12. Đối chiếu trong Datadog theo nhiều mức chi tiết

Vào Network Analytics, chọn thời gian bao phủ lượt thử và bắt đầu từ môi trường lab. Nếu đã có tags phù hợp, một truy vấn minh họa là:

```text
client_env:lab client_service:flow-client server_service:flow-server
```

Group client và server theo service để xem quan hệ tổng thể. Sau đó chuyển sang host hoặc IP để xác nhận đúng cặp máy. Dùng facet port/protocol có trong dữ liệu thực tế để thu hẹp tới HTTP lab.

Nếu chưa có service mapping, dùng IP/host để tìm bằng chứng gốc trước. Việc tên service chưa hiện không có nghĩa traffic chưa tồn tại; nó có thể là vấn đề metadata. Đồng thời, không gán tag thủ công cho một IP động mà bỏ qua thời điểm IP được tái sử dụng.

Thực hiện theo thứ tự:

1. Xác định cặp endpoint đã quan sát bằng curl và server log.
2. Tìm traffic của cặp đó ở đúng cửa sổ và protocol.
3. Kiểm tra byte gửi/nhận và các tín hiệu TCP hiện có.
4. So lượt bình thường với lượt server chủ động delay.
5. So lượt có reuse với lượt dùng process client riêng.
6. Ghi những metric không có đủ dữ liệu thay vì coi giá trị thiếu là 0.

Trong dữ liệu lab ít traffic, các chỉ số có thể rất nhỏ và một phần tín hiệu chưa xuất hiện. Nếu không thấy flow, trước hết kiểm tra thời gian gửi, scope, CNM status và nơi Agent quan sát; không cần tăng tải mạnh chỉ để làm một đường trên bản đồ đậm hơn.

Network Analytics có thể hỗ trợ điều hướng sang logs, processes hoặc traces liên quan khi những tín hiệu đó đã được thu. Trace không được tạo chỉ từ việc bật CNM. Nếu muốn phân tích thao tác HTTP bên trong request, instrument ứng dụng và kiểm chứng APM riêng.

### Dùng DNS để phân tách một failure sớm

Lab ban đầu dùng IP để giữ bài thử đơn giản. Khi chuyển sang hostname, bổ sung câu hỏi: hostname đã được phân giải thành IP nào, bởi resolver nào và trong thời gian nào?

DNS Monitoring giúp điều tra quan hệ client–DNS server và các tín hiệu phân giải. Đó là một dependency riêng với quan hệ HTTP tới application server. [DNS Monitoring](https://docs.datadoghq.com/network_monitoring/dns/).

Một hostname được phân giải từ cache có thể không tạo DNS request mới trong cửa sổ lab. Một request HTTP tái sử dụng connection có thể không thực hiện lại bước connect. Khi so timing, ghi rõ những gì đã được thực hiện mới, thay vì mặc định mỗi request đều có đầy đủ DNS, TCP và TLS handshake.

## 13. Chẩn đoán bằng giả thuyết có thể kiểm chứng

| Dấu hiệu | Giả thuyết có thể xem xét | Bằng chứng cần thêm |
|---|---|---|
| Connect bị từ chối nhanh | Không có listener hoặc thành phần trung gian từ chối | Listener đích, route/proxy và log cùng thời điểm |
| Connect timeout | Đường đi, policy, host hoặc điều kiện tải | Endpoint thực tế, probe từ nguồn và tín hiệu phía đích |
| Connect ổn, byte đầu chậm | Xử lý/queue ở server hoặc dependency phía sau | Server logs/traces và tài nguyên |
| Request chậm, RTT tăng cùng lúc | Một phần delay có liên quan transport | Scope hẹp theo host/zone, retransmits và path evidence |
| Nhiều connections mới, request rate tương đối ổn | Pool/keep-alive hoặc vòng đời client thay đổi | Config/version client, logs và thời gian connection |
| Nhóm service có N/A | Thiếu metadata hoặc endpoint ngoài coverage | IP/port gốc, nơi chạy Agent và danh tính tài nguyên |
| Volume tăng, connection count gần như cũ | Payload lớn hơn hoặc truyền nhiều trên connection có sẵn | Kích thước response và loại tác vụ |
| Một server IP biến mất sau rollout | Endpoint/pod đã thay hoặc traffic đổi nguồn | Inventory theo thời gian và trạng thái workload mới |

Không coi `timeout` là tên của một nguyên nhân duy nhất. Timeout connect, timeout đọc response và deadline tổng của ứng dụng giới hạn các giai đoạn khác nhau. Đọc lỗi của client cùng các mốc thời gian trước khi xác định chặng tiếp theo.

Không có traffic trong CNM cũng chưa chứng minh không có lần gọi. Nó có thể xảy ra trước khi kết nối, ngoài điểm quan sát, do filter hoặc collector chưa thu. Kết hợp positive control của lab với log từ client/server để thu hẹp.

Khi chỉ thấy traffic ở một phía, ghi rõ phía nào có Agent và loại metric có sẵn. Không so byte từ hai điểm quan sát như thể chúng chắc chắn được tính cùng lớp, cùng cửa sổ và cùng cơ chế loại trùng.

Với downstream nằm ngoài quyền quản lý, bạn vẫn có bằng chứng phía client và một phần metadata. Dừng kết luận ở ranh giới đã quan sát; cần đối soát với nhà cung cấp hoặc telemetry bên kia để giải thích nội bộ server.

## 14. Bài thực hành và mẫu bàn giao

Hoàn thành các lượt thử sau bằng lượng request nhỏ, có thời điểm riêng:

| Lượt | Thay đổi | Kết quả cần giải thích |
|---|---|---|
| A | Một HTTP request trực tiếp | Vai trò client/server và endpoint hai phía |
| B | Server delay 400 ms | Thời gian ứng dụng có thể tăng mà TCP RTT không tăng tương đương |
| C | Hai transfer cùng process có reuse | Hai requests không nhất thiết tạo hai kết nối mới |
| D | Hai process client riêng | Khác vòng đời connection pool so với lượt C |
| E, tùy chọn | Gọi qua proxy lab đã có | Chặng TCP và địa chỉ quan sát được thay đổi thế nào |
| F, tùy chọn | Gọi bằng hostname | Dependency DNS và hostname/IP được sử dụng |

Không chèn lỗi firewall, packet loss hoặc thay routing trên tài nguyên dùng chung để hoàn thành bài. Nếu chưa có proxy lab, vẽ topology và mô tả bằng chứng dự định kiểm tra cho lượt E.

Mẫu ghi kết quả:

```text
Thời điểm / environment:
Nguồn client / process:
URL logic và remote endpoint thực tế:
Server listener / endpoint nhìn trong log:
Protocol và port:
Điểm quan sát có Agent/CNM:
Tag client và server đang dùng:
Số requests đã tạo:
Kết nối mới / reuse đã kiểm chứng:
Volume / throughput / RTT: đơn vị và scope:
Thời gian connect / byte đầu / total phía client:
Proxy, NAT, mesh hoặc DNS liên quan:
Dữ kiện phù hợp / khác với topology dự kiến:
Giả thuyết và probe tiếp theo:
Giới hạn coverage:
```

Sau lab, dừng đúng process server thử nghiệm, khôi phục cấu hình quan sát tạm thời nếu có và gỡ network rule lab khi không còn dùng theo phạm vi sở hữu. Giữ lại kết quả tổng hợp, tránh đưa credentials hoặc nội dung payload thật vào bản bàn giao.

Bạn đạt mục tiêu khi có thể đọc một đường A → B và nói rõ đó là vai trò kết nối nào, có bao nhiêu request được kiểm chứng, những chỉ số mô tả transport hay ứng dụng và điểm quan sát còn thiếu ở đâu. Từ nền tảng đó, bản đồ dependency trong Datadog trở thành công cụ đặt giả thuyết và kiểm chứng lỗi, thay vì chỉ là sơ đồ các máy đang trao đổi dữ liệu.