# Điều tra latency, retransmission và kết nối thất bại

Một request timeout có thể do phân giải tên, chưa mở được TCP, TLS handshake hoặc server đã nhận request nhưng chưa trả lời kịp. Retransmits tăng có thể làm trải nghiệm xấu đi, nhưng số lần truyền lại riêng lẻ chưa chỉ ra thiết bị gây lỗi. Điều tra hiệu quả cần xác định đúng giai đoạn, cặp endpoint và mức ảnh hưởng trước khi chọn hành động.

Bài này dùng Datadog Cloud Network Monitoring (CNM), logs, APM và phép thử từ client để xây dựng chuỗi bằng chứng. Bạn sẽ thực hành tạo một số tình huống HTTP lab có kiểm soát, đồng thời phân tích một bộ số liệu retransmission tổng hợp. Mục tiêu là phân biệt sự kiện đã quan sát, giả thuyết nguyên nhân và bước kiểm chứng tiếp theo.

## 1. Chốt phạm vi của một lần điều tra

Trước khi mở nhiều chart, ghi lại điều đang được báo:

```text
Triệu chứng: request tới inventory có p95 cao hoặc bị timeout.
Thời gian: bắt đầu, kết thúc và múi giờ.
Client: service/version/pod hoặc host đang bị ảnh hưởng.
Đích logic: hostname, port và protocol.
Đích thực tế: IP/proxy mà client kết nối khi lỗi.
Phạm vi: mọi client hay một zone, mọi endpoint hay một nhóm cụ thể.
Thay đổi gần nhất: deploy, DNS, routing, proxy, policy hoặc capacity.
```

Đừng chỉ ghi “mạng chậm”. Hai client dùng cùng URL có thể tới IP khác nhau, đi qua proxy khác hoặc dùng connection đã được tái sử dụng. Một probe thành công từ laptop cũng không chứng minh workload trong subnet khác có cùng đường đi.

Trong Datadog, bắt đầu với cửa sổ thời gian ngắn bao phủ sự cố, cùng một environment. So sánh với khoảng ổn định có tải tương tự. Sau đó mới mở rộng sang các service hoặc khu vực liên quan.

Một trạng thái thiếu dữ liệu phải được giữ riêng với giá trị 0. Nếu client chưa tạo được connection, có thể chưa có RTT mẫu cho chặng đích. Không diễn giải RTT trống là “latency mạng bằng 0”.

## 2. Phân chia request thành các giai đoạn

Với một lượt HTTPS mới, mô hình đơn giản là:

```mermaid
flowchart LR
    A[Bắt đầu thao tác] --> D[DNS nếu cần]
    D --> C[TCP connect]
    C --> T[TLS handshake]
    T --> S[Gửi request]
    S --> W[Chờ byte đầu]
    W --> B[Nhận response body]
```

Connection reuse, cache, proxy và protocol cụ thể có thể thay đổi các bước. Request trên connection đang mở không cần thực hiện lại toàn bộ connect/TLS. Một thao tác nghiệp vụ có retry còn có thể đi qua chuỗi này nhiều lần.

| Quan sát | Giai đoạn ưu tiên xem | Chưa thể kết luận |
|---|---|---|
| Hostname không phân giải | DNS/resolver | Firewall của application server đang chặn |
| Connect thất bại | Socket đích, route hoặc thành phần trên đường | Code handler có lỗi |
| TLS lỗi | Certificate, tên đích, trust và handshake | TCP chưa từng thành công |
| Connect xong, chưa có byte đầu | Request delivery, proxy hoặc xử lý downstream | Chắc chắn thiếu băng thông |
| Có headers, nhận body chậm | Payload, truyền dữ liệu hoặc hành vi server/client | Toàn bộ thời gian do RTT |
| HTTP 500/503 | Phản hồi lớp ứng dụng hoặc proxy | TCP connection thất bại |

Thông báo từ thư viện chỉ có ích khi đọc cùng giai đoạn. Ví dụ `deadline exceeded` có thể là ngân sách tổng đã hết sau khi chờ connection pool, nhiều lần retry hoặc xử lý server. Tìm điểm deadline bắt đầu và phạm vi nó bao phủ.

Nếu ứng dụng có pool, thời gian chờ lấy connection có thể xảy ra trước database/HTTP client span tùy instrumentation. Cần xem tín hiệu pool hoặc span bao thao tác, không yêu cầu dữ liệu TCP giải thích phần thời gian chưa hề đi ra socket.

## 3. Latency ở CNM và latency ứng dụng không phải cùng phép đo

TCP RTT mô tả vòng gửi–ACK ở transport. CNM dùng smoothed RTT cho chỉ số TCP latency; đọc định nghĩa và phía đo của metric trong phiên bản đang dùng. [CNM TCP metrics](https://docs.datadoghq.com/network_monitoring/cloud_network_monitoring/network_analytics/#tcp).

Một server có thể nhận và ACK request rồi chờ database 700 ms trước khi trả HTTP response. RTT của connection vẫn thấp, trong khi thời gian người dùng chờ cao.

Ví dụ tổng hợp:

```text
TCP RTT trước/sau:            2 ms / 3 ms
HTTP thời gian tới byte đầu: 40 ms / 740 ms
Server dependency span:      8 ms / 690 ms
```

Bằng chứng này phù hợp với giả thuyết thời gian tăng nằm trong xử lý downstream. Nó chưa chứng minh database luôn là nguyên nhân cho mọi request; cần kiểm tra trace và khoảng thời gian đang điều tra.

Nếu RTT tăng từ 3 lên 80 ms cùng với retransmits và latency request, transport trở thành hướng điều tra mạnh hơn. Vẫn phải thu hẹp theo host, zone, protocol và endpoint: một trung bình service có thể trộn đường ổn với đường lỗi.

Không lấy thời gian request trừ RTT rồi đặt tên phần còn lại là “CPU server”. Phần đó có thể gồm chờ queue, nhiều lượt trao đổi, dependency, payload hoặc xử lý ở client/proxy. Phép trừ chỉ có ý nghĩa khi ranh giới đo đã được chứng minh phù hợp.

## 4. Hiểu retransmission trước khi đọc chart

TCP truyền lại dữ liệu khi cơ chế transport xác định cần khôi phục phần chưa được xác nhận. Điều tra cần phân biệt đường dữ liệu đi, đường ACK về và các điều kiện gây cách diễn giải sai về thời điểm nhận.

Một cơ chế là retransmission timeout (RTO). TCP tính timer dựa trên ước lượng RTT và độ biến thiên; khi hết timer có hành vi truyền lại và backoff. Không coi mọi kết nối có cùng một thời gian RTO cố định. [RFC 6298: TCP retransmission timer](https://www.rfc-editor.org/rfc/rfc6298.html).

TCP còn có cơ chế fast retransmit/fast recovery liên quan phản hồi ACK và điều khiển congestion. Vì vậy không phải lần truyền lại nào cũng phải chờ một RTO đầy đủ. [RFC 5681: TCP congestion control](https://www.rfc-editor.org/rfc/rfc5681.html).

Về mặt vận hành, retransmits cao có thể đi cùng loss, congestion, điều kiện host hoặc các hiện tượng khác cần kiểm chứng. Nó không tự định vị router, firewall hay service làm mất packet. Không gán trách nhiệm phía server chỉ vì metric đang được lọc theo tên server.

### Đặt retransmits cạnh lưu lượng

Hai cửa sổ giả định có cùng nguồn đo và cùng cách đếm:

| Cửa sổ | Packets sent | Retransmits | Tỷ số retransmits/packets sent |
|---|---:|---:|---:|
| A | 100.000 | 100 | 0,1% |
| B | 1.000.000 | 1.000 | 0,1% |

Số retransmits tăng mười lần trong B nhưng traffic cũng tăng mười lần. Trước khi báo sự cố, cần xem latency và lỗi ứng dụng có đổi không. Tỷ số minh họa này không được gọi là tỷ lệ packet loss chính xác: tử số và mẫu số phải theo định nghĩa thực tế, có thể gồm các cách tính transmission khác nhau.

Khi mẫu số rất nhỏ, một vài retransmits có thể làm tỷ số dao động lớn. Khi traffic rất lớn, tỷ số thấp vẫn có thể ảnh hưởng nhiều request. Xem cả số tuyệt đối, tỷ lệ phù hợp, mức traffic và tác động người dùng.

Retransmission ở TCP cũng khác retry của ứng dụng. Một HTTP request có thể vẫn chỉ được gửi một lần ở lớp ứng dụng dù TCP truyền lại dữ liệu. Ngược lại, client retry tạo thêm requests/connections và có thể khuếch đại tải lên dependency.

## 5. Phân biệt các dạng kết nối thất bại

| Dạng dấu hiệu | Cách hiểu ban đầu | Probe cần thêm |
|---|---|---|
| Refusal | Kết nối bị từ chối thay vì hoàn tất bình thường | Listener, IP/port và thành phần trung gian |
| Connect timeout | Chưa hoàn tất giai đoạn kết nối trong ngân sách | Đường đi, policy, tình trạng host và tải |
| Reset | Connection bị kết thúc đột ngột bằng cơ chế reset | Phía phát tín hiệu, proxy timeout và logs |
| Host/network unreachable | Có tín hiệu không tới được host/network | Route, gateway và nơi phát lỗi |
| TLS failure | Không hoàn tất/xác minh được lớp TLS | Tên/certificate/trust/protocol |
| Timeout chờ response | Ứng dụng chưa nhận đủ phản hồi đúng hạn | Server đã nhận request chưa, xử lý và dependency |

Đây là bảng định hướng, không phải ánh xạ một lỗi tới duy nhất một nguyên nhân. Một refusal có thể liên quan listener không tồn tại, nhưng cũng có thành phần trên đường chủ động từ chối. Một timeout không cho biết ngay packet bị bỏ ở đâu.

Kiểm tra proxy và load balancer: client kết nối proxy thành công nhưng proxy không tới backend là hai chặng khác nhau. HTTP 502/504 từ gateway có thể là tín hiệu upstream của gateway, không phải thất bại TCP client–gateway.

Tăng timeout có thể thay đổi biểu hiện mà chưa cải thiện hệ thống. Trước khi làm vậy, xác định ngân sách latency, concurrency đang chờ và khả năng retry/side effects. Với một thao tác chưa rõ kết quả như ghi dữ liệu, timeout ở client không chứng minh server chưa thực hiện thao tác.

## 6. Quy trình thu hẹp trong Datadog

Bắt đầu với service bị ảnh hưởng rồi chuyển từ góc nhìn tổng hợp tới endpoint cụ thể. Ví dụ truy vấn CNM khi đã có tags tương ứng:

```text
client_env:prod client_service:orders-api server_service:inventory-api
```

Dùng facet thực tế của môi trường để group theo host/pod, availability zone, IP hoặc port. Không bắt buộc mọi endpoint phải có service tag mới bắt đầu điều tra; nhóm chưa phân giải có thể giữ dependency đang gặp lỗi.

Thực hiện các bước sau:

1. Chọn cửa sổ sự cố và baseline so sánh.
2. Xác nhận client, server, protocol, port và đích có proxy/NAT hay không.
3. Đặt RTT, retransmits, connection failures và traffic cạnh nhau theo cùng scope.
4. Tách theo zone hoặc host để tìm nhóm tập trung bất thường.
5. Mở chi tiết dependency, đối chiếu processes, host metrics, logs và traces đã có.
6. Ghi giả thuyết, bằng chứng phản bác và một probe tiếp theo.

CNM tổng hợp connections theo các tags đã chọn; một hàng không phải một request cụ thể. Cách phân tích service rồi hạ xuống host/zone giúp tìm phạm vi cần kiểm chứng. [Detecting Application Availability using Network Insights](https://docs.datadoghq.com/network_monitoring/cloud_network_monitoring/guide/detecting_application_availability/).

Nếu chỉ một zone lỗi, so sánh client ở zone đó tới cùng một server với client zone khác. Nếu một server lỗi cho mọi client, so server đó với backend khác có cùng vai trò. Nếu mọi dependency của một client cùng xấu, kiểm tra cả host/network phía client.

Datadog khuyến khích đọc network data cùng tài nguyên process, traces và logs để tránh đoán nguyên nhân từ một chỉ số. [Detecting a Network Outage](https://docs.datadoghq.com/network_monitoring/cloud_network_monitoring/guide/detecting_a_network_outage/).

Một CPU chart toàn cluster thấp không loại trừ pod bị throttling hoặc một process nghẽn. Một trung bình service bình thường cũng có thể che một backend lỗi. Luôn giữ độ chi tiết đủ để kiểm tra nhóm đang báo sự cố.

## 7. Đo từ client bằng một probe có giới hạn

Chạy probe từ cùng workload hoặc môi trường có đường mạng tương đương, tới một endpoint GET lab hoặc health endpoint được phép kiểm tra. Không bật retry trong lượt đo đầu để giữ nguyên một lần thử.

Ví dụ shell Linux cho một HTTPS endpoint lab:

```sh
curl --connect-timeout 2 --max-time 5 --silent --show-error --output /dev/null --write-out 'remote=%{remote_ip}:%{remote_port} code=%{http_code} new=%{num_connects} dns=%{time_namelookup} connect=%{time_connect} tls=%{time_appconnect} first_byte=%{time_starttransfer} total=%{time_total}\n' 'https://<LAB_HOSTNAME>/<LAB_GET_PATH>'
```

Với PowerShell, có thể dùng `curl.exe` và thay `/dev/null` bằng `NUL`. Không đặt token hoặc credentials trong URL đo mẫu. Nếu cần authentication cho endpoint thật, dùng cơ chế cấp credentials phù hợp và loại bỏ chúng khỏi output chia sẻ.

Các thời gian curl là mốc tính từ lúc bắt đầu. Trên một lượt mới, không redirect và không có proxy phức tạp, có thể dùng chênh lệch mốc để định hướng giai đoạn; không cộng tất cả mốc với nhau. `time_starttransfer` bao gồm phần chuẩn bị và thời gian chờ server tạo phản hồi. [curl write-out timing](https://curl.se/docs/manpage.html#-w).

Ví dụ giả định, đơn vị giây:

```text
dns=0.010 connect=0.030 tls=0.070 first_byte=0.770 total=0.790
```

Bằng chứng này cho thấy byte đầu xuất hiện muộn hơn mốc TLS khoảng 0,7 giây. Nó định hướng xem request delivery, proxy và xử lý server; không tự gán toàn bộ khoảng đó cho CPU hoặc database.

Với connection reuse, các bước connect/TLS có thể không được thực hiện mới. Với proxy, `remote_ip` có thể là proxy thay vì origin. Ghi kết quả thực tế trước khi so thời gian với một flow trong Datadog.

### Đọc cả exit result và HTTP status

Một transfer có thể nhận HTTP 503 nhưng curl vẫn hoàn tất truyền thông bình thường nếu không dùng chế độ coi HTTP errors là lỗi. Ngược lại, `http_code=000` không phải một mã HTTP do server trả; đọc lỗi và exit result để biết chưa nhận được response HTTP như mong đợi.

Các mã như không resolve được host, không connect được, timeout hoặc lỗi xác minh certificate là các nhóm khác nhau. Dùng mô tả lỗi của tool cùng thời gian và endpoint, không chỉ giữ một số chung. [libcurl error codes](https://curl.se/libcurl/c/libcurl-errors.html).

Không dùng `--insecure` như cách sửa mặc định cho TLS failure. Kiểm tra hostname, CA, certificate, thời gian hệ thống và bên kết thúc TLS; thành công sau khi bỏ xác minh chỉ cho thấy bạn đã bỏ một bước kiểm tra.

## 8. Lab phân biệt server chậm, HTTP lỗi và client timeout

Chuẩn bị Node.js và một môi trường lab. Khi muốn xem luồng giữa hai máy trong CNM, dùng client/server lab đã có coverage phù hợp, cho phép riêng nguồn lab tới port 18080. Nếu dùng loopback, ghi rõ phạm vi chỉ là đường local.

Server sau chỉ tạo response tổng hợp:

```javascript
// network-investigation-lab.js
const http = require('node:http');

const routes = {
  '/ok': { delay: 0, status: 200 },
  '/slow': { delay: 400, status: 200 },
  '/error': { delay: 0, status: 503 },
};

const server = http.createServer((req, res) => {
  const path = new URL(req.url, 'http://lab.invalid').pathname;
  const selected = routes[path] || { delay: 0, status: 404 };
  const startedAt = Date.now();

  console.log(JSON.stringify({
    stage: 'request_received',
    path,
    peer: req.socket.remoteAddress,
    peer_port: req.socket.remotePort,
  }));

  res.on('close', () => {
    console.log(JSON.stringify({
      stage: 'response_closed',
      path,
      finished: res.writableFinished,
      elapsed_ms: Date.now() - startedAt,
    }));
  });

  setTimeout(() => {
    if (res.destroyed) return;
    const body = JSON.stringify({ status: selected.status });
    res.writeHead(selected.status, {
      'Content-Type': 'application/json',
      'Content-Length': Buffer.byteLength(body),
    });
    res.end(body);
  }, selected.delay);
});

server.listen(18080, process.env.LAB_BIND_IP || '127.0.0.1');
```

Nếu client khác máy, cấp `LAB_BIND_IP` là private interface server trong môi trường lab. Không public endpoint thử lỗi. Đây là HTTP không có TLS để tách bài kiểm tra transport và phản hồi; không suy ra kết quả này đã kiểm chứng certificate của endpoint HTTPS khác.

Đo với cùng lệnh curl nhưng đổi URL thành `http://<LAB_SERVER>:18080/ok`, `/slow` và `/error`. Trước mỗi lượt, ghi thời gian và chỉ tạo lượng request nhỏ.

| Lượt | Cấu hình probe | Kỳ vọng cần kiểm chứng |
|---|---|---|
| `/ok` | Total timeout 2 giây | Connect và response hoàn tất |
| `/slow` | Total timeout 2 giây | Byte đầu muộn hơn; RTT không bắt buộc tăng tương ứng |
| `/error` | Total timeout 2 giây | HTTP 503 có thể về nhanh trên connection hoạt động |
| `/slow` | `--max-time 0.1`, connect timeout vẫn có giới hạn | Client hết ngân sách trước phản hồi; server có thể đã nhận request |

Ở lượt timeout ngắn, đối chiếu `request_received` và trạng thái response trong server log. Không mong CNM TCP timeout nhất thiết tăng giống số timeout ứng dụng: deadline client có thể hết trước timeout của OS. Server cũng có thể hủy công việc khi nhận biết connection đóng; kết quả phụ thuộc hành vi ứng dụng.

Để thử kết nối không có listener, dừng đúng server lab rồi gọi lại chính IP/port vừa dùng, trong lúc không có process khác nhận port đó. Bạn có thể thấy refusal hoặc biểu hiện khác tùy policy và đường mạng. Không gọi nhiều port hoặc tắt firewall dùng chung để ép ra một kết quả.

Không cần chèn loss vào mạng thật để học retransmission. Phần tiếp theo dùng bộ số liệu tổng hợp; nếu tổ chức có môi trường fault injection riêng, việc chèn lỗi cần có phạm vi, baseline và kế hoạch khôi phục riêng.

## 9. Phân tích một tình huống retransmits tăng

Giả sử một dependency có dữ liệu giả định sau trong cửa sổ tương đương:

| Nhóm client → server | RTT baseline → sự cố | Retransmits | Traffic | Request p95 |
|---|---|---|---|---|
| Zone A → Zone C | 3 → 45 ms | Tăng mạnh so với traffic | Gần baseline | 80 → 600 ms |
| Zone B → Zone C | 4 → 5 ms | Gần baseline | Gần baseline | 90 → 95 ms |
| Zone A → dependency khác | 3 → 4 ms | Gần baseline | Gần baseline | Gần baseline |

Dữ liệu thu hẹp vấn đề vào một nhóm quan hệ A → C. Nó làm giả thuyết “toàn bộ server Zone C đều hỏng” yếu đi, vì client B vẫn tương đối ổn. Tuy nhiên, có thể hai nhóm tới backend IP khác nhau; phải kiểm tra trước khi kết luận route giữa zone là nguyên nhân.

Probe tiếp theo có ích:

1. Tách theo server IP để xem A và B có cùng backend không.
2. So từng client host, phiên bản và đường proxy.
3. Kiểm tra host metrics và lỗi liên quan trên các đầu cụ thể.
4. Nếu có Network Path, đối chiếu đường từ nguồn tương ứng tới cùng đích/port trong thời gian lỗi.
5. Ghi thay đổi routing hoặc hạ tầng phù hợp mốc thời gian, rồi kiểm chứng sau điều chỉnh.

Một thao tác khắc phục nên có tiêu chí: nhóm A → C giảm lỗi/latency về baseline, traffic vẫn hoàn tất và những nhóm khác không xấu đi. Chỉ thấy retransmits giảm sau khi traffic giảm về 0 không chứng minh hệ thống phục hồi.

## 10. Dùng Network Path và DNS đúng phạm vi

Network Path cung cấp phép thăm dò từ một nguồn tới đích để quan sát đường đi và latency. Giữ cùng source, destination, protocol và port với hướng điều tra nếu khả năng công cụ cho phép. Phép thử từ một Agent khác khu vực có thể không đi cùng đường với workload đang lỗi. [Network Path](https://docs.datadoghq.com/network_monitoring/network_path/).

So sánh route trước/sau và end-to-end reachability trong cửa sổ phù hợp. Một hop không trả lời không đủ để xác nhận nó đang bỏ traffic ứng dụng. Kiểm tra các hop sau, đích cuối và tín hiệu của ứng dụng trước khi chọn vị trí lỗi.

Traceroute có các biến thể ICMP, UDP và TCP; chính sách mạng có thể xử lý chúng khác nhau. Một phép ICMP thất bại không tương đương bằng chứng TCP tới port ứng dụng thất bại. [Network Path traceroute variants](https://docs.datadoghq.com/network_monitoring/network_path/guide/traceroute_variants/).

Nếu có bất thường tại một hop, coi đó là đầu mối để đối chiếu thiết bị, interface hoặc nhà cung cấp phù hợp. Không cộng latency của từng hop như các đoạn thời gian độc lập nếu cách đo không hỗ trợ phép tính đó. Không lấy mức phản hồi probe của một hop làm tỷ lệ mất packet của request nghiệp vụ.

Với lỗi trước TCP, mở hướng DNS: resolver nào nhận query, tên nào lỗi và có thay đổi record/cache không? DNS Monitoring có dữ liệu client–resolver, response time và error types để thu hẹp. [DNS Monitoring](https://docs.datadoghq.com/network_monitoring/dns/).

Nếu hostname có nhiều địa chỉ, ghi IP thực sự được client chọn ở từng lần. Khi thử một IP riêng, giữ Host/SNI và cơ chế xác minh phù hợp nếu là HTTPS; gọi IP thô có thể tạo lỗi certificate khác với lỗi ban đầu.

## 11. Kết hợp traces, logs và socket evidence

Một chuỗi bằng chứng thực dụng có ba lớp:

| Lớp | Bằng chứng | Mục đích |
|---|---|---|
| Ứng dụng | Trace, request outcome và timeout stage | Xác định ảnh hưởng thực sự |
| Endpoint | Listener, connection lifecycle, process/host metrics | Tìm giới hạn ở hai đầu |
| Đường mạng | RTT, retransmits, path và policy evidence | Kiểm chứng giả thuyết transport/route |

Nếu có APM, xem request bị ảnh hưởng và client span của dependency. Kiểm tra retries, thời gian pool, endpoint và lỗi cụ thể. Không dùng một trace ổn để phủ nhận sự cố của một nhóm traffic khác, cũng không dùng trace được sample như số đếm toàn bộ requests.

Ở server, tìm request tương ứng hoặc marker lab. “Không có log” có thể do logger/collector chưa ghi được, nên cần kiểm tra logging trước khi kết luận request chưa tới server. Với lỗi trước HTTP, access log có thể không ghi được connection attempt; cần listener và dữ liệu transport phù hợp.

Trong lab Node.js, `writableFinished` mô tả trạng thái stream response phía server, không chứng minh người gọi đã xử lý thành công nội dung. Đọc nó cùng kết quả client và thời điểm đóng connection. [Node.js HTTP response API](https://nodejs.org/api/http.html#responsewritablefinished).

Nếu cần packet capture để phân tích handshake, ACK hoặc reset, giới hạn vào cặp endpoint/port và thời gian cụ thể trong môi trường được phép. Capture có thể chứa metadata hoặc payload; xác định cách bảo vệ, lưu giữ và chia sẻ trước khi thu. Không cần capture toàn mạng để giải thích một bài lab HTTP tổng hợp.

Khi traffic mã hóa, packet evidence vẫn có thể mô tả transport nhưng không tự cho biết kết quả nghiệp vụ. Dùng context ứng dụng để nối hai lớp thay vì coi khả năng nhìn packet là đã nhìn toàn bộ request.

## 12. Chọn hành động khắc phục từ bằng chứng

| Giả thuyết đã được kiểm chứng | Hướng xử lý có thể phù hợp | Tiêu chí xác nhận |
|---|---|---|
| Endpoint sai hoặc listener không nhận port | Sửa discovery, bind hoặc cấu hình target | Đúng endpoint, connection và request hoàn tất |
| Client tạo connection không cần thiết | Sửa lifecycle/pool/keep-alive theo giao thức | Churn giảm, request vẫn đúng và latency cải thiện |
| Server nghẽn xử lý | Sửa bottleneck hoặc capacity đã đo | Queue/duration và lỗi giảm trong tải tương đương |
| Policy/route sai | Sửa rule hoặc route trong phạm vi xác định | Cùng nguồn/đích hoạt động, không mở rộng ngoài yêu cầu |
| Lỗi TLS trust/hostname | Sửa certificate/CA/endpoint | Xác minh TLS đạt mà không bỏ bước kiểm tra |
| Một đường mạng có bất thường | Phối hợp đội/network provider với dữ kiện cụ thể | Path và trải nghiệm end-to-end được cải thiện |

Thay một biến mỗi lần khi điều kiện vận hành cho phép, ghi thời điểm và theo dõi nhóm đối chứng. Nếu phải giảm traffic để phục hồi tạm thời, phân biệt kết quả giảm tải với việc đã sửa nguyên nhân.

Retry cần ngân sách và giới hạn phù hợp. Retry dồn dập có thể tăng connection churn và tải lên dependency đang yếu. Với thao tác có side effects, kiểm tra idempotency và kết quả chưa xác định trước khi cho client gửi lại.

Không coi “restart thì hết” là giải thích đầy đủ. Nó có thể xóa một trạng thái lỗi tạm thời nhưng chưa xác định được lỗi ở pool, resource, DNS cache hay thành phần khác. Giữ lại bằng chứng trước/sau đủ để tiếp tục điều tra mà không kéo dài sự cố.

## 13. Từ điều tra tới cảnh báo có ích

Chỉ tạo monitor sau khi đã hiểu metric, scope và baseline của dependency. CNM monitor cho phép chọn query, nhóm client/server và metric để cảnh báo. [Cloud Networking Monitor](https://docs.datadoghq.com/monitors/types/cloud_network_monitoring/).

Thiết kế cảnh báo theo các câu hỏi:

- Client/server nào và environment nào cần theo dõi?
- Đơn vị là count, rate hay latency tổng hợp?
- Cửa sổ và lượng traffic tối thiểu có đủ ý nghĩa không?
- Có cần một chỉ báo lỗi/latency ứng dụng để đánh giá ưu tiên không?
- Missing data được xử lý ra sao khi workload ngừng chạy hoặc Agent mất coverage?
- Người nhận sẽ kiểm tra chặng nào đầu tiên?

Không sao chép một ngưỡng RTT cho mọi dependency: traffic cùng host, cùng zone và xuyên vùng có baseline khác nhau. Không cảnh báo mỗi retransmit đơn lẻ nếu nó không tạo tín hiệu vận hành có ích.

Nội dung cảnh báo nên có hai đầu, port/protocol nếu thích hợp, thời gian, baseline và link tới view đã scope. Đính kèm hướng kiểm tra listener/pool/server/path phù hợp, tránh ghi một kết luận nguyên nhân chưa được xác nhận vào tiêu đề alert.

Giữ dashboard gọn theo dependency quan trọng. Group theo host/pod khi điều tra, theo service/zone khi tổng hợp; tránh tạo tag metric riêng cho từng local ephemeral port hoặc request ID nếu không có nhu cầu và kiểm soát volume rõ ràng.

## 14. Bàn giao kết quả điều tra

Một báo cáo có thể tách bốn phần: tác động, sự kiện, giả thuyết và điều đã kiểm chứng sau thay đổi. Dùng mẫu sau cho lab hoặc sự cố thực tế:

```text
Tác động: ai bị lỗi/chậm và mức độ:
Khoảng thời gian / timezone:
Client service / version / host hoặc pod:
Đích logic và endpoint thực tế:
Protocol / port / proxy hoặc NAT:
Giai đoạn lỗi: DNS / connect / TLS / response / chưa rõ:
RTT, retransmits và traffic: đơn vị, scope, baseline:
Kết quả probe và timeout budget:
Bằng chứng phía server:
Trace/log/path liên quan:
Những dữ kiện phản bác giả thuyết ban đầu:
Nguyên nhân đã xác nhận hoặc giả thuyết còn lại:
Thay đổi đã thực hiện và thời điểm:
Tiêu chí phục hồi đã đạt:
Khoảng coverage hoặc dữ liệu còn thiếu:
Công việc tiếp theo và người sở hữu:
```

Với bài lab, hoàn tất ít nhất ba so sánh: server delay với RTT, HTTP 503 với connect failure, client deadline với TCP timeout. Với retransmission, giải thích vì sao cần cả traffic và nhóm đối chứng trong bộ dữ liệu tổng hợp, rồi đề xuất probe giúp chọn giữa giả thuyết backend khác nhau và đường mạng khác nhau.

Kết thúc bằng việc dừng đúng server lab, khôi phục cấu hình thử và giữ bằng chứng tổng hợp không chứa secrets. Bạn đạt mục tiêu khi một thông báo “timeout” hoặc một chart retransmits tăng dẫn tới một bước kiểm chứng cụ thể, thay vì một thay đổi mạng rộng không có cơ sở. Latency, transport recovery và kết quả ứng dụng lúc đó được đọc cùng nhau nhưng vẫn giữ đúng ý nghĩa riêng.