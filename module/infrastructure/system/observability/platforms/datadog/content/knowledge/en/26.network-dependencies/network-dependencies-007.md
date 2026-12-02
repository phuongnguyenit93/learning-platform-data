# Network map và lần theo phụ thuộc chưa được instrument

Một ứng dụng đã có APM vẫn có thể gọi tới dịch vụ legacy, endpoint đối tác hoặc database chưa có tracing. Khi request chậm ở ranh giới đó, Network Map giúp tìm xem bên gọi đang kết nối tới đâu và quan hệ ấy có tín hiệu mạng gì. Giá trị của bản đồ nằm ở việc mở rộng chuỗi bằng chứng, không phải biến mọi đường nối thành một distributed trace đầy đủ.

Bài này hướng dẫn dùng Datadog Cloud Network Monitoring (CNM) để nhận diện dependency, xử lý node chưa phân giải và chọn bước quan sát tiếp theo. Lab tạo HTTP traffic tới một server không cài SDK trong code, rồi kiểm chứng phần nhìn được từ client và phần chưa thể biết ở bên trong server.

## 1. “Chưa instrument” có thể chỉ nhiều khoảng trống khác nhau

Trước khi tìm dependency, xác định bạn đang thiếu lớp nào:

| Trạng thái | Có thể còn nhìn được | Chưa tự có |
|---|---|---|
| Server chưa có APM SDK nhưng host có CNM | Kết nối và thông tin mạng theo coverage | Spans chi tiết trong handler |
| Server không có Agent, client có CNM | Traffic tại phía client tới endpoint | Nội bộ host/server và chặng đi tiếp của nó |
| Endpoint là managed service | Ngữ cảnh từ client, cloud integration hoặc resolution được hỗ trợ | Khả năng cài Agent vào phần hạ tầng nhà cung cấp |
| Hai bên có tracing nhưng thiếu propagation | Traces riêng ở mỗi bên | Quan hệ parent-child xuyên chặng |
| IP có traffic nhưng thiếu tag | Dữ liệu kết nối gốc | Tên service và owner đáng tin cậy |
| Có metadata khai báo nhưng chưa có traffic | Chủ đích kiến trúc được ghi nhận | Bằng chứng dependency đã hoạt động trong cửa sổ |

Không gộp mọi trường hợp vào “không có monitoring”. Một server chưa có SDK vẫn có thể được quan sát bằng những tín hiệu khác; một service có tên đẹp trên bản đồ vẫn có thể thiếu dữ liệu xử lý ứng dụng.

CNM tổng hợp dữ liệu kết nối ở mức IP, port, process thành quan hệ giữa các thực thể như service hoặc container. Đó là nguồn dữ liệu khác với tracing do SDK tạo trong ứng dụng. [Cloud Network Monitoring](https://docs.datadoghq.com/network_monitoring/cloud_network_monitoring/).

Đặt câu hỏi theo khả năng chứng minh: “client orders-api đã trao đổi với endpoint nào trong khoảng sự cố?” là câu hỏi mạng phù hợp. “Handler legacy đang chậm ở dòng code nào?” cần một lớp quan sát sâu hơn.

## 2. Đọc bản đồ như một view có điều kiện

Một Network Map cần được hiểu cùng bốn lựa chọn:

```text
Nguồn dữ liệu và coverage
+ cửa sổ thời gian
+ bộ lọc
+ cách group node và chọn metric cho edge
```

Node có thể đại diện một service, host, pod hoặc một nhóm giá trị theo tags. Edge tổng hợp quan hệ và metric trong scope được chọn. Đổi grouping không làm hệ thống thay topology vật lý; nó thay mức chi tiết của câu hỏi.

Datadog Network Map cho phép chọn tags làm nodes, metric làm edges và lọc traffic, kể cả unresolved traffic. Bản đồ lớn còn có thể được nhóm thành clusters để đọc dễ hơn. [Network Map](https://docs.datadoghq.com/network_monitoring/cloud_network_monitoring/network_map/).

Ví dụ: map theo service có một node `orders-api` gọi `legacy`. Khi chuyển sang host, có thể thấy ba host client gọi hai endpoint server. Cả hai view có thể đúng, nhưng view service chưa cho biết backend nào đang gặp lỗi.

Không diễn giải độ dày hoặc màu của edge trước khi xem metric đang chọn. Throughput lớn, RTT cao và nhiều retransmits là những đại lượng khác nhau. Một edge nổi bật theo byte không tự là dependency gây phần lớn request latency.

Map thể hiện quan hệ client–server theo dữ liệu kết nối. Response của cùng một connection không đòi hỏi một dependency ngược chiều riêng. Hãy xác định ai mở kết nối và tránh nhầm hướng gửi byte với vai trò trên connection.

### Bản đồ vắng một đường không chứng minh đường đó không tồn tại

Các nguyên nhân cần loại trừ gồm:

- Chưa có traffic trong cửa sổ, chẳng hạn batch chỉ chạy ban đêm.
- Workload hoặc platform nằm ngoài coverage collector.
- Filter, traffic display hoặc nhóm đang ẩn endpoint.
- Metadata không có ở mức group hiện tại.
- Một proxy hoặc NAT thay đổi endpoint mà điểm quan sát nhìn thấy.
- Dữ liệu thu/gửi đang có lỗi hoặc chưa tới backend.

Ghi phạm vi quan sát trước khi dùng map để quyết định gỡ một dependency hoặc thay đổi network policy.

## 3. Lập ma trận coverage cho đường đi dự kiến

Giả sử luồng logic là:

```mermaid
flowchart LR
    A[orders-api] --> P[Proxy nội bộ]
    P --> B[Legacy billing]
    B --> D[(Database managed)]
```

Nếu chỉ có Agent/CNM tại host A, bằng chứng trực tiếp có thể dừng ở A → P. URL nghiệp vụ nói đến billing không có nghĩa client đang mở TCP trực tiếp tới B. Bản đồ không tự nhìn xuyên proxy để khám phá B → database.

Một ma trận đơn giản:

| Thành phần | CNM/Agent | APM hoặc tín hiệu ứng dụng | Điều cần đối chiếu |
|---|---|---|---|
| orders-api | Có | Có SDK và client spans | Endpoint thực tế và request bị ảnh hưởng |
| Proxy | Tùy triển khai | Access logs hoặc metrics | Upstream target của đúng request/cửa sổ |
| Legacy billing | Chưa có SDK; coverage cần kiểm tra | Logs cục bộ nếu có | Owner, listener, outbound dependencies |
| Database managed | Không cài Agent vào server | DBM/cloud integration nếu đã có | Instance, engine và workload liên quan |

Mỗi mũi tên cần một nguồn bằng chứng. Có cấu hình proxy trỏ B là bằng chứng về cấu hình; có traffic P → B là bằng chứng về hoạt động; có request/trace liên hệ là bằng chứng mạnh hơn cho một lần thực thi.

Giữ các loại bằng chứng này riêng. Sự gần nhau về thời gian của hai edge A → B và B → C chưa đủ chứng minh cùng một request đi xuyên cả hai.

## 4. Bắt đầu từ service đã biết, rồi mở dần scope

Trong Network Map, chọn environment và cửa sổ cần điều tra. Bắt đầu theo service, tập trung node client đã biết và các kết nối liên quan; dùng Inspect hoặc thao tác tương ứng của giao diện để thu hẹp vùng cần đọc.

Một truy vấn minh họa trong CNM khi tags đã tồn tại:

```text
client_env:prod client_service:orders-api
```

Chưa biết tên server thì đừng thêm `server_service:<tên đoán>` ngay từ đầu. Bạn có thể vô tình loại bỏ endpoint cần tìm. Khi đã có bằng chứng, mới lọc đích cụ thể.

Tiến trình điều tra có thể đi qua các view:

| Mức xem | Mục tiêu |
|---|---|
| Service → service | Liệt kê các quan hệ tổng thể của ứng dụng |
| Host/pod → host/IP | Xác định những nguồn và đích cụ thể |
| Service → domain | Đối chiếu endpoint ngoài hoặc managed khi có dữ liệu |
| Chi tiết flow trong Analytics | Protocol, port, thời gian và metric của quan hệ |
| Logs/processes/traces liên quan | Xác nhận ứng dụng nào tạo traffic và tác động ra sao |

Các tags client/server cho phép lọc theo hai đầu và các mức hạ tầng như host, pod, environment hoặc region. Dùng facet và giá trị thật để tránh viết query theo tag không có dữ liệu. [CNM tags reference](https://docs.datadoghq.com/network_monitoring/cloud_network_monitoring/tags_reference/).

Nếu map gom nhiều nodes, mở cluster phù hợp hoặc hạ scope để đọc. Một thay đổi grouping chỉ là thao tác phân tích, không cần sửa service tags hàng loạt để bản đồ trông đơn giản hơn.

## 5. Lần từ endpoint chưa có tên tới danh tính có thể kiểm chứng

`N/A` hoặc unresolved thường nói về thiếu metadata ở cách group đang dùng. Nó không tự mô tả một server lỗi hoặc một traffic đáng ngờ. [Network Analytics: unresolved traffic](https://docs.datadoghq.com/network_monitoring/cloud_network_monitoring/network_analytics/#unresolved-traffic).

Ghi tối thiểu:

```text
Client service / host / process:
Server IP và port quan sát được:
Protocol:
Khoảng thời gian có traffic:
Domain hoặc tài nguyên cloud liên quan nếu có:
Điểm quan sát và bộ lọc đang dùng:
```

Sau đó kiểm tra những nguồn được phép truy cập trong môi trường vận hành: cấu hình endpoint của ứng dụng, service discovery, inventory cloud/cluster, proxy target và owner của workload. Không dùng một port như bằng chứng duy nhất: 5432 gợi ý PostgreSQL phổ biến, nhưng cần xác nhận process hoặc tài nguyên thực tế.

IP có thể được tái sử dụng sau rollout. Đối chiếu inventory tại thời điểm có traffic, không chỉ đối chiếu trạng thái hiện tại. Hostname có thể trỏ nhiều địa chỉ; một IP có thể phục vụ nhiều tên hoặc khách hàng.

Phân loại tiến độ nhận diện:

| Mức nhận diện | Ví dụ kết luận đúng phạm vi |
|---|---|
| Chưa xác định | Client gọi IP X, TCP port Y trong cửa sổ T |
| Có giả thuyết | Cấu hình hiện tại gợi ý X là proxy billing |
| Đã đối chiếu tài nguyên | Inventory và target logs cùng xác nhận instance B |
| Đã có owner | Đội phụ trách B xác nhận vai trò và điểm quan sát |
| Có quan sát ứng dụng | Có health metrics/logs/traces phù hợp câu hỏi |

Đổi nhãn một endpoint theo phỏng đoán không làm tăng mức bằng chứng. Chỉ cập nhật danh tính/ownership khi có cơ sở và giữ thông tin còn chưa chắc chắn trong bản ghi điều tra.

## 6. Domain, managed services và proxy cần đối chiếu riêng

CNM hỗ trợ nhận diện nhiều managed cloud endpoints và có khả năng bổ sung metadata từ cloud resources trong cấu hình phù hợp. Với endpoint không cài được Agent, domain hoặc danh tính managed service có thể giúp thu hẹp. Những khả năng này có phạm vi hỗ trợ và không biến mọi IP thành service được định danh chính xác. [CNM cloud service autodetection](https://docs.datadoghq.com/network_monitoring/cloud_network_monitoring/network_analytics/#cloud-service-autodetection).

Ví dụ, client mở TLS tới một IP của API đối tác. Bạn có thể biết domain được cấu hình, IP thực tế và chất lượng kết nối phía client. Bạn chưa có bằng chứng về database hoặc các service nội bộ mà đối tác dùng.

DNS cung cấp một phần ngữ cảnh tên–địa chỉ. Khi điều tra, ghi resolver, câu hỏi DNS và thời điểm tương ứng nếu có. Cached DNS hoặc nhiều địa chỉ cho cùng tên có thể làm việc đối chiếu phức tạp hơn. [DNS Monitoring](https://docs.datadoghq.com/network_monitoring/dns/).

Không dùng reverse lookup hoặc certificate name làm kết luận owner duy nhất. Shared hosting, CDN và load balancer có thể phục vụ nhiều workload. Dùng cấu hình ứng dụng cùng inventory và tài nguyên đích để xác nhận.

### Proxy và NAT làm thay đổi endpoint nhìn thấy

Một reverse proxy kết thúc connection của client rồi gọi backend tạo ít nhất hai chặng transport riêng. Client CNM có thể chỉ thấy proxy. Muốn lần tiếp tới backend, dùng coverage/proxy logs/configuration phù hợp thay vì vẽ thêm một edge chưa có bằng chứng.

NAT có thể đổi địa chỉ/port giữa hai điểm quan sát. Khi client và server logs không cùng thấy một IP nguồn, kiểm tra topology trước khi kết luận là hai request khác nhau. Header `X-Forwarded-For` là ngữ cảnh lớp ứng dụng; nó không thay địa chỉ socket mà kernel nhìn thấy.

Giữ hai sơ đồ nếu cần: luồng logic của nghiệp vụ và những chặng kết nối đã quan sát được. Đánh dấu chỗ nào còn dựa trên cấu hình hoặc giả thuyết để người nhận không nhầm thành end-to-end tracing đã được xác minh.

## 7. Chuẩn bị lab tìm dependency không có SDK ở server

Lab dùng hai máy/workload riêng:

```mermaid
flowchart LR
    C[Client lab có CNM] -->|HTTP TCP 18090| L[Server legacy lab không cài SDK]
    C --> D[Datadog nhận dữ liệu CNM]
```

Ở giai đoạn đầu, chỉ cần client có CNM hoạt động. Server là tài nguyên lab do bạn quản lý, để có thể kiểm tra log cục bộ và danh tính thật sau khi phát hiện. Không giả định server không có SDK sẽ luôn thành node `N/A`: cloud metadata hoặc cơ chế khác vẫn có thể nhận diện nó.

Chuẩn bị:

1. Client chạy được curl và có Agent/CNM đúng platform.
2. Server có Node.js để chạy HTTP endpoint tổng hợp.
3. Chọn private interface và cho phép riêng nguồn lab tới TCP 18090.
4. Ghi environment, host/IP, Region hoặc namespace nếu có.
5. Xác nhận không có cơ chế tự động instrument server làm thay đổi mục tiêu thử, hoặc ghi rõ cơ chế đó nếu đã có.

CNM cần thành phần và quyền thu thập phù hợp với OS/container; Agent thu metrics cơ bản được không tự chứng minh CNM đã bật. Dùng hướng dẫn setup đúng môi trường và kiểm chứng dữ liệu mới. [CNM setup](https://docs.datadoghq.com/network_monitoring/cloud_network_monitoring/setup/).

Đặt tags ổn định cho client, ví dụ `env:lab`, `service:map-client`. Trên server, trước hết giữ lại thông tin nhận diện ngoài băng để đối soát. Không gán bừa mọi IP chưa rõ thành cùng một `legacy-service` chỉ để map hết unresolved.

## 8. Tạo server và traffic tổng hợp

Server sau dùng module `http` dựng sẵn, không gọi Datadog SDK trong code:

```javascript
// legacy-map-lab.js
const http = require('node:http');

const bindAddress = process.env.LAB_BIND_IP || '127.0.0.1';

const server = http.createServer((req, res) => {
  const path = new URL(req.url, 'http://lab.invalid').pathname;
  const body = JSON.stringify({ ok: true, component: 'legacy-map-lab' });

  console.log(JSON.stringify({
    stage: 'legacy_request_received',
    path,
    lab_run: req.headers['x-lab-run'] || 'none',
    peer_address: req.socket.remoteAddress,
    peer_port: req.socket.remotePort,
    local_address: req.socket.localAddress,
    local_port: req.socket.localPort,
  }));

  res.writeHead(200, {
    'Content-Type': 'application/json',
    'Content-Length': Buffer.byteLength(body),
  });
  res.end(body);
});

server.listen(18090, bindAddress, () => {
  console.log(JSON.stringify({
    stage: 'legacy_listener_ready',
    address: bindAddress,
    port: 18090,
  }));
});
```

Đặt `LAB_BIND_IP` là private IP/interface server để client khác máy tới được. Mặc định loopback chỉ phù hợp nguồn local tương ứng. Giữ endpoint trong mạng lab và chỉ dùng header marker tổng hợp. Node.js cung cấp socket endpoint và request/response APIs cho việc kiểm chứng này. [Node.js HTTP API](https://nodejs.org/api/http.html).

Ví dụ client PowerShell dùng một run ID tổng hợp và 20 requests có giới hạn:

```powershell
$labUrl = 'http://<LEGACY_PRIVATE_IP>:18090/probe'
$labRunId = [guid]::NewGuid().ToString()

foreach ($probeIndex in 1..20) {
    curl.exe --http1.1 --connect-timeout 2 --max-time 5 `
        --silent --show-error --output NUL `
        --header "X-Lab-Run: $labRunId" `
        --write-out "probe=$probeIndex remote=%{remote_ip}:%{remote_port} code=%{http_code} total=%{time_total}\n" `
        $labUrl
    $labExitCode = $LASTEXITCODE
    if ($labExitCode -ne 0) { break }
    Start-Sleep -Milliseconds 200
}
```

Thay placeholder bằng một đích lab được chọn trước; không mở rộng thành scan IP/port. Nếu proxy môi trường được sử dụng, `remote_ip` có thể là proxy. Ghi nó vào kết quả và chọn đường kết nối phù hợp mục tiêu lab thay vì giả định URL luôn là socket đích.

Các trường write-out giúp ghi endpoint thực tế và thời gian lượt gọi. Chúng là dữ liệu phía client, cần đối chiếu với server log hoặc nguồn khác để xác nhận phần bên kia. [curl write-out](https://curl.se/docs/manpage.html#-w).

Code server không cài SDK nên bản thân đoạn code không tạo server spans. Một run marker xuất hiện ở client/server logs cũng không tự trở thành trace context. Đây là dấu kiểm chứng request tổng hợp giữa các nguồn log.

## 9. Từ map tới endpoint lab rồi xác nhận danh tính

Sau khi chạy thử, chọn cửa sổ có traffic trong Network Map. Lọc client lab và bắt đầu group theo service. Hiện unresolved traffic nếu cấu hình đang ẩn nó; sau đó chuyển host/IP khi cần để tìm đúng đích.

Đừng thêm server service filter từ đầu. Mục tiêu của lượt thử là đi từ client đã biết tới endpoint, kể cả khi service metadata của server còn thiếu.

Ghi lần lượt:

| Bước | Bằng chứng tối thiểu |
|---|---|
| Tìm client | Host/process hoặc tags đúng nguồn lab |
| Tìm cạnh đi ra | Endpoint IP/port/protocol và thời gian phù hợp |
| Đối chiếu curl | Remote endpoint khớp hoặc có proxy/NAT giải thích được |
| Đối chiếu server | Listener và log có run marker, path tổng hợp |
| Xác nhận owner | Đây là server lab đã chuẩn bị, không chỉ một IP trùng tên |
| Ghi giới hạn | Chưa có server SDK span hoặc dữ liệu nội bộ cần thêm |

Nếu node đã có tên do metadata, hãy kiểm chứng tên đó với inventory. Nếu chưa có tên, endpoint và log vẫn giúp xác định tài nguyên. Cả hai kết quả đều phục vụ bài học; không cần cố tình phá tags để tạo node vô danh.

Sau đó mở quan hệ tương ứng trong Network Analytics để xem chi tiết flow. Chọn protocol/port và cặp host/IP đúng thay vì chỉ nhìn edge service tổng hợp. Một edge có thể chứa traffic khác ngoài 20 requests vừa tạo.

Nếu lượt thử ngắn chưa có flow, kiểm tra collector, time window và bộ lọc trước. Không có dữ liệu chưa đủ để khẳng định server không nhận request, vì bạn đã có thể có positive control từ curl và server log.

## 10. Dùng metric để đặt giả thuyết, giữ đúng giới hạn

Khi tìm được dependency, xem cùng traffic và tín hiệu TCP trong scope đó. Ví dụ:

| Quan sát | Hướng kiểm chứng | Điều chưa được chứng minh |
|---|---|---|
| Throughput cao | Payload/batch/tần suất hoặc retry | Nhiều request nghiệp vụ thành công |
| TCP RTT cao hơn baseline | Cặp host/zone/path và điều kiện endpoint | Handler nội bộ chậm ở bước nào |
| Retransmits tăng | Lưu lượng và điều kiện transport | Thiết bị nào chắc chắn làm mất packet |
| Nhiều connections mới | Pool/keep-alive/vòng đời client | Mỗi connection bằng một request |
| Có traffic nhưng client timeout | Server log, proxy và ngân sách deadline | Server chưa thực hiện công việc |

Một TCP connection hoạt động không chứng minh HTTP luôn trả 200. Server lab log và curl có thể xác nhận kết quả thử, nhưng CNM connection metadata riêng lẻ không thay outcome ứng dụng.

Nếu tìm thấy outbound dependency chưa biết có tải lớn, ghi nó thành hướng điều tra ưu tiên và liên hệ với workload thực tế. Tránh quy lỗi chỉ vì edge lớn nhất trên map. Request chậm có thể phụ thuộc một lời gọi nhỏ nhưng đồng bộ; một edge lớn khác có thể là backup không nằm trên critical path.

## 11. Khi bằng chứng dừng ở một ranh giới

Giả sử đã xác nhận A gọi legacy B, nhưng nghi B còn gọi C. Nếu chưa có coverage tại B và chưa có log/configuration phù hợp, không thể dùng flow A → B để tự suy ra B → C.

Chọn nguồn bổ sung theo câu hỏi:

| Câu hỏi tiếp theo | Tín hiệu nên tìm |
|---|---|
| B mở connection tới endpoint nào? | CNM ở môi trường B được hỗ trợ hoặc telemetry mạng phù hợp |
| Proxy chuyển tiếp tới backend nào? | Target configuration, access logs và connection data của proxy |
| B xử lý request trong bao lâu? | Service health metrics, logs có timing hoặc tracing |
| Chặng nào trong handler B gây chậm? | SDK tracing, profiling hoặc instrumentation phù hợp |
| Database C đang chịu workload gì? | DBM/database metrics, cloud integration và query evidence |
| Ai chịu trách nhiệm B/C? | Inventory, metadata ownership và xác nhận của đội phụ trách |

Khi bổ sung Agent trên B theo phạm vi được phép, kiểm chứng một outbound flow mới của B bằng workload đã biết. Có thêm coverage không làm mọi edge trước đó tự liên hệ thành một request end-to-end.

### Universal Service Monitoring bổ sung dữ liệu lớp ứng dụng

Datadog USM có thể cung cấp service health metrics cho workload không cài SDK trong code thông qua Agent được cấu hình phù hợp. Nó có yêu cầu về platform, deployment, protocol và cách mã hóa; kiểm tra hỗ trợ hiện hành trước khi chọn. [Universal Service Monitoring](https://docs.datadoghq.com/universal_service_monitoring/).

USM và CNM là các khả năng cần kiểm tra riêng. Bật CNM không chứng minh USM đã thu được HTTP outcome. Dữ liệu service health qua USM cũng không đồng nghĩa đã có các spans tùy chỉnh thể hiện từng bước nghiệp vụ như khi ứng dụng được instrument sâu.

Khi đặt danh tính cho USM, các biến như `DD_SERVICE`, `DD_ENV` cần được cấp theo cách phát hiện được, thường trước khi process khởi động. Không mặc định giá trị chỉ được đặt bên trong code runtime sẽ được Agent bên ngoài process đọc giống SDK. [USM setup and service naming](https://docs.datadoghq.com/universal_service_monitoring/setup/#how-usm-detects-service-names).

### APM có thể suy ra dependency từ bên gọi đã instrument

Nếu client có APM SDK, outbound spans có thể giúp Datadog suy ra database, queue hoặc API bên ngoài dù đích chưa trực tiếp instrument. Danh tính và metric này đến từ thông tin outbound đã thu, không phải bằng chứng có server spans ở đích. [Inferred services](https://docs.datadoghq.com/tracing/services/inferred_services/).

Đây là nguồn tốt để đối chiếu với Network Map: client span nói endpoint/operation gì, CNM nhìn connection nào, inventory xác nhận tài nguyên nào? Nếu không khớp, xem proxy, alias, peer attributes và thời gian trước khi đổi service name để ép hai hình ảnh giống nhau.

## 12. Ưu tiên bổ sung quan sát theo tác động

Không cần instrument mọi node vừa phát hiện cùng lúc. Ưu tiên dependency quan trọng với trải nghiệm hoặc đang tạo nhiều bất định khi điều tra.

Có thể xếp ưu tiên bằng các câu hỏi:

- Có nằm trên đường xử lý đồng bộ của request quan trọng không?
- Nếu dependency hỏng, tác động có lan rộng không?
- Hiện có biết owner và endpoint chính xác không?
- Logs/metrics hiện có đã đủ phân biệt lỗi mạng với lỗi xử lý chưa?
- Có lựa chọn Agent/USM/SDK hoặc integration được hỗ trợ không?
- Chi phí triển khai, lượng telemetry và tác động tài nguyên là gì?

Ví dụ lựa chọn:

| Khoảng trống | Bước đầu phù hợp | Điều cần kiểm chứng sau thay đổi |
|---|---|---|
| Legacy host chưa có tài nguyên/network data | Agent và CNM trong môi trường hỗ trợ | Đúng process/endpoint, dữ liệu mới và overhead |
| HTTP service chưa có health metrics | USM nếu tổ hợp được hỗ trợ | Đúng service identity và HTTP outcomes |
| Cần timing từng bước nghiệp vụ | APM SDK/instrumentation có mục tiêu | Spans đủ ý nghĩa và propagation qua chặng |
| Managed database | DBM/cloud integration phù hợp | Đúng instance và workload, không nhầm replica |
| API đối tác không có quyền instrument | Client spans, logs, metrics và đối soát nhà cung cấp | Phạm vi phía client và ID đối soát cần thiết |

Một node có owner rõ nhưng ít dữ liệu xử lý khác với node không có owner. Bổ sung ownership có thể là hành động đầu tiên để mở đường xử lý, nhưng metadata alone không tạo metric hoặc trace.

Giữ tags có tập giá trị ổn định như service, environment, team, region. Không dùng request ID, full URL có query nhạy cảm hoặc ephemeral local port làm danh tính service. Group chi tiết chỉ khi điều tra để tránh bản đồ quá phân mảnh.

Về chi phí, lấy volume và vị trí network như dữ kiện sàng lọc cho traffic cross-zone/egress. Để ước lượng tiền cần thêm định nghĩa nguồn đo, ranh giới tính phí và dữ liệu billing; edge lớn trên CNM không tự là hóa đơn chính xác.

## 13. Một tình huống điều tra có nhiều loại bằng chứng

Giả sử `checkout-api` chậm sau rollout. APM thấy client call tới `billing.internal`, nhưng không có server trace. Network Map có edge tới một node chưa có service tag.

Điều tra theo chuỗi:

1. Giữ thời gian, version, client host và endpoint thực tế của request.
2. Mở node chưa rõ ở mức IP/port; xác nhận traffic trùng scope client.
3. Đối chiếu `billing.internal` với inventory tại thời điểm rollout.
4. Phát hiện IP đó thuộc proxy nội bộ, không phải process billing.
5. Dùng proxy target/logs để xác nhận backend legacy B.
6. Kiểm tra coverage tại B; nếu chưa có, ghi đây là khoảng trống.
7. Đối chiếu request outcomes và timing trước khi quy nguyên nhân cho mạng hoặc B.

Bảng kết quả có thể là:

| Quan hệ | Trạng thái bằng chứng | Giới hạn |
|---|---|---|
| Checkout → proxy | Có flow và client call phù hợp | Chưa có server trace |
| Proxy → legacy B | Có target config và log upstream | Chỉ những request/log đã đối chiếu |
| Legacy B → database C | Được nêu trong thiết kế | Chưa có bằng chứng hoạt động trong cửa sổ |

Không nâng dòng cuối thành “đã xác nhận” chỉ vì database nằm cạnh B trên sơ đồ kiến trúc. Nếu B thật sự gọi C qua một job bất đồng bộ, cần quan sát job và thời gian tương ứng, không dùng trace đồng bộ của checkout để giả định mối liên hệ.

Giả sử CNM RTT checkout–proxy ổn, trong khi proxy log cho thấy upstream response time tăng. Điều đó định hướng điều tra chặng tiếp theo. Nó chưa xác định B chậm do database hay queue; cần thêm bằng chứng tại B hoặc dependency của B.

## 14. Những cách đọc bản đồ dễ gây sai kết luận

| Cách đọc | Vì sao chưa đủ | Cách kiểm chứng tốt hơn |
|---|---|---|
| Không có edge nên không có dependency | Filter, cửa sổ hoặc coverage có thể thiếu | Positive control và inventory theo thời gian |
| N/A là server chết | Có thể chỉ thiếu tag | Xem IP/port và traffic gốc |
| Port 443 là API cụ thể X | Nhiều dịch vụ dùng chung port | Hostname, process, target và tài nguyên |
| Edge dày nhất là nguyên nhân request chậm | Metric có thể đang là throughput | Scope request, trace và metric đúng mục tiêu |
| Gắn tag là đã instrument | Metadata không tạo execution telemetry | Kiểm tra nguồn metrics/spans thực tế |
| Hai edges cùng giờ là một giao dịch | Traffic tổng hợp không xác định nhân quả từng request | Context, marker hoặc dữ liệu tương quan phù hợp |
| Server chưa có SDK nên hoàn toàn không thấy gì | Có thể có CNM, USM, logs hoặc inference | Lập ma trận coverage theo lớp |
| Có tên managed service nên thấy nội bộ nhà cung cấp | Danh tính endpoint khác observability bên trong | Xác định ranh giới dữ liệu được cấp |

Network Map là một công cụ khám phá và điều tra. Những điều bạn thêm từ cấu hình, catalog hoặc thiết kế vẫn hữu ích, nhưng phải được phân biệt với quan hệ đã quan sát trong traffic thực tế.

## 15. Bài thực hành và bản ghi dependency

Hoàn thành lab bằng một bản ghi gồm cả kết quả đạt và khoảng chưa nhìn được:

```text
Môi trường và cửa sổ thời gian:
Client service / host / process:
CNM Agent version và platform:
Map query / grouping / edge metric:
Endpoint đích: IP, port, protocol:
Tên hiện trên map và nguồn metadata nếu biết:
Domain/managed resource/proxy liên quan:
Bằng chứng traffic phía client:
Bằng chứng server log/target/inventory:
Owner đã xác nhận:
Trạng thái SDK / CNM / USM / logs / integration:
Chặng nhìn được và chặng chưa có bằng chứng:
Tác động tới request hoặc vận hành:
Tín hiệu bổ sung ưu tiên:
Probe xác nhận sau thay đổi:
```

Thực hiện các so sánh:

1. Xem theo service rồi theo host/IP; giải thích vì sao số nodes/edges khác nhau.
2. Hiện unresolved traffic và xác định endpoint lab bằng dữ liệu gốc.
3. Đối chiếu run marker với server log, đồng thời nói rõ đây chưa phải trace propagation.
4. Ghi kế hoạch tìm outbound dependencies của server nếu sau này cần, chỉ ra coverage hoặc nguồn dữ liệu phải bổ sung.
5. Chọn một nhu cầu sâu hơn và giải thích dùng logs, USM, APM SDK hoặc integration nào để đáp ứng.

Sau lab, dừng đúng server thử nghiệm, khôi phục cấu hình tạm thời và gỡ nguồn/network rule lab không còn dùng theo phạm vi sở hữu. Giữ bằng chứng tổng hợp và template bản ghi để áp dụng cho dependency thật.

Bạn đạt mục tiêu khi đi từ một node chưa rõ tới endpoint và owner có bằng chứng, đồng thời nói được phần nào đã quan sát và phần nào còn là giả thuyết. Từ đó, việc bổ sung instrumentation có một mục đích cụ thể: lấp đúng khoảng trống đang cản trở điều tra lỗi, độ trễ hoặc quản lý tài nguyên.