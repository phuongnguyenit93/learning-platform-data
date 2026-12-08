# Ánh xạ cổng, mạng container và phân biệt localhost giữa các tiến trình

Khi chạy Jaeger v2 trên máy phát triển, một lỗi thường gặp là ứng dụng đã gửi trace nhưng Jaeger không nhận được, hoặc giao diện Jaeger mở được trên máy chủ nhưng ứng dụng trong container không kết nối được. Nhiều trường hợp không xuất phát từ Jaeger mà từ cách Docker ánh xạ cổng và cách mỗi tiến trình nhìn thấy mạng của chính nó.

Để thiết lập môi trường cục bộ ổn định, cần xác định tiến trình nào đang chạy trên host, tiến trình nào nằm trong container, cổng nào thực sự được service lắng nghe và địa chỉ nào có thể định tuyến đến service đó. Jaeger v2 tiếp nhận trace qua OpenTelemetry/OTLP và cung cấp giao diện truy vấn; vì vậy, ta thường cần kết nối riêng cho OTLP gRPC, OTLP HTTP và Jaeger UI. Các cổng dưới đây là giá trị phổ biến, nhưng phải khớp với cấu hình Jaeger v2 đang chạy.

## 1. Cổng lắng nghe và ánh xạ cổng

Một tiến trình mở một cổng bên trong môi trường mạng của nó để nhận kết nối. Khi tiến trình chạy trực tiếp trên host, cổng đó thuộc network stack của host. Khi tiến trình chạy trong container, cổng thuộc network namespace của container.

Docker có thể công bố cổng container ra host bằng tùy chọn `-p` hoặc trường `ports` trong Compose. Cú pháp cơ bản:

```text
HOST_IP:HOST_PORT:CONTAINER_PORT
```

Ví dụ:

```text
127.0.0.1:4318:4318
```

Nghĩa là Docker lắng nghe cổng `4318` trên địa chỉ loopback của host và chuyển kết nối đến cổng `4318` trong container. Cổng host và cổng container có thể khác nhau:

```text
127.0.0.1:14318:4318
```

Trong trường hợp này, ứng dụng chạy trên host kết nối đến `127.0.0.1:14318`; Docker chuyển lưu lượng đến cổng `4318` của container. Ứng dụng ở container khác trên cùng Docker network thường kết nối trực tiếp đến tên service và cổng container `4318`, không dùng cổng host `14318`.

`EXPOSE` trong Dockerfile chỉ mô tả cổng mà image dự kiến sử dụng; nó không tự công bố cổng ra host. Muốn truy cập từ host, cần publish bằng `-p` hoặc `ports`. Ngược lại, một cổng không được publish vẫn có thể truy cập bởi container khác cùng network nếu service đang lắng nghe trên giao diện mạng phù hợp.

## 2. Những cổng thường dùng khi chạy Jaeger v2

Một môi trường Jaeger thường có ba cổng được quan tâm nhất:

| Cổng mặc định phổ biến | Giao thức | Mục đích | Client thường kết nối từ đâu |
|---|---|---|---|
| `4317` | OTLP over gRPC | Nhận trace qua gRPC | OpenTelemetry SDK hoặc Collector |
| `4318` | OTLP over HTTP | Nhận trace qua HTTP/protobuf | OpenTelemetry SDK hoặc Collector |
| `16686` | HTTP | Jaeger Query/UI | Trình duyệt trên máy phát triển |

Các cổng này chỉ có tác dụng nếu cấu hình Jaeger v2 thực sự bật receiver hoặc query endpoint tương ứng và bind trên địa chỉ có thể truy cập. Nếu receiver chỉ bind vào `127.0.0.1` bên trong container, kết nối đi từ container khác qua Docker network có thể không đến được. Với dịch vụ cần nhận kết nối từ container khác, receiver thường phải bind vào giao diện container phù hợp, thường là `0.0.0.0`, đồng thời network và firewall phải cho phép lưu lượng.

Không nên mặc định mọi image hoặc cấu hình Jaeger v2 đều mở sẵn cả ba cổng. Kiểm tra file cấu hình, log khởi động và danh sách cổng đang lắng nghe của đúng phiên bản. Nếu thay đổi cổng bên trong Jaeger, phải cập nhật đồng thời ánh xạ Docker và endpoint của client.

## 3. `localhost` phụ thuộc vào vị trí tiến trình

`localhost` hoặc `127.0.0.1` luôn chỉ về loopback của network namespace mà tiến trình đang chạy. Giá trị này không có nghĩa là “máy tính của người dùng” trong mọi ngữ cảnh.

<table>
  <tr>
    <th>Vị trí ứng dụng</th>
    <th>Địa chỉ thường dùng để gọi Jaeger</th>
    <th>Lý do</th>
  </tr>
  <tr>
    <td>Ứng dụng chạy trực tiếp trên host</td>
    <td><code>http://127.0.0.1:4318</code> hoặc <code>http://127.0.0.1:14318</code></td>
    <td>Dùng cổng host đã publish; ví dụ thứ hai nếu host port được ánh xạ từ 14318 sang container port 4318</td>
  </tr>
  <tr>
    <td>Ứng dụng trong container cùng Docker network</td>
    <td><code>http://jaeger:4318</code></td>
    <td>Dùng DNS service name và cổng container; <code>localhost</code> chỉ trỏ về chính container ứng dụng</td>
  </tr>
  <tr>
    <td>Trình duyệt trên host</td>
    <td><code>http://127.0.0.1:16686</code></td>
    <td>Dùng cổng UI được publish trên host</td>
  </tr>
  <tr>
    <td>Container cần gọi một service chạy trên host</td>
    <td><code>host.docker.internal</code> trên các môi trường Docker hỗ trợ</td>
    <td>Đây là tên đặc biệt để container truy cập host; trên Linux có thể cần cấu hình host-gateway</td>
  </tr>
</table>

Ví dụ có hai container `app` và `jaeger` trên cùng một Docker network:

```text
app container                  jaeger container
localhost:4318  ────────────>  chính app container
jaeger:4318     ────────────>  receiver OTLP HTTP của Jaeger
```

Nếu ứng dụng trong container đặt `OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4318`, SDK sẽ tìm receiver trong chính container ứng dụng. Kết nối chỉ thành công nếu ứng dụng cũng có một receiver tại địa chỉ đó. Để gọi Jaeger container, dùng tên service, ví dụ `http://jaeger:4318`.

## 4. Chạy Jaeger v2 và publish cổng cho host

Ví dụ sau minh họa cách publish các cổng phổ biến chỉ trên loopback của host. Thay `<v2-tag>` bằng tag Jaeger v2 đã chọn và cung cấp file cấu hình phù hợp với bản dựng đang sử dụng:

```powershell
docker run --rm --name jaeger-v2 `
  -p 127.0.0.1:16686:16686 `
  -p 127.0.0.1:4317:4317 `
  -p 127.0.0.1:4318:4318 `
  -v "${PWD}/jaeger-v2.yaml:/etc/jaeger/config.yaml:ro" `
  jaegertracing/jaeger:<v2-tag> `
  --config=/etc/jaeger/config.yaml
```

Đây là ví dụ ánh xạ cổng và gắn file cấu hình. Cần xác nhận cú pháp lệnh, đường dẫn cấu hình và component được đóng gói theo tag image thực tế. Cấu hình Jaeger v2 phải bật OTLP receiver và Query/UI trên đúng cổng được publish. Nếu bản dựng sử dụng entrypoint hoặc cách nạp config khác, điều chỉnh phần command theo tài liệu của tag đó.

Bind host port vào `127.0.0.1` phù hợp với môi trường phát triển chỉ cần truy cập từ máy hiện tại. Nếu bỏ host IP, Docker thường publish trên mọi giao diện host; khi đó máy khác có thể truy cập nếu firewall và mạng cho phép. Chỉ mở ra giao diện mạng rộng hơn khi có chủ đích và đã cấu hình xác thực, TLS cùng quy tắc truy cập phù hợp.

Sau khi khởi động, kiểm tra container và cổng đã publish:

```powershell
docker ps --filter name=jaeger-v2
docker logs jaeger-v2
docker port jaeger-v2
```

Trình duyệt trên host có thể mở `http://127.0.0.1:16686` nếu Query/UI đang lắng nghe và cổng đã được publish. Ứng dụng chạy trực tiếp trên host có thể gửi OTLP đến `127.0.0.1:4317` hoặc `127.0.0.1:4318` tùy protocol.

## 5. Kết nối ứng dụng chạy trên host

Nếu ứng dụng chạy trực tiếp trên máy phát triển và Jaeger chạy trong container, cấu hình exporter trỏ đến cổng host đã publish. Ví dụ với OTLP HTTP:

```powershell
$env:OTEL_SERVICE_NAME = "checkout-api"
$env:OTEL_EXPORTER_OTLP_PROTOCOL = "http/protobuf"
$env:OTEL_EXPORTER_OTLP_ENDPOINT = "http://127.0.0.1:4318"
```

Với OTLP gRPC, endpoint thường là `http://127.0.0.1:4317` và protocol phải được đặt tương ứng với SDK đang dùng. Cách đặt biến môi trường phụ thuộc ngôn ngữ và SDK; một số SDK có biến riêng cho traces hoặc yêu cầu khai báo exporter trong mã nguồn.

Đối với OTLP HTTP, SDK thường tự thêm đường dẫn `/v1/traces` khi dùng biến endpoint gốc `OTEL_EXPORTER_OTLP_ENDPOINT`. Nếu dùng biến endpoint riêng cho traces như `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT`, cần đọc quy tắc của SDK để biết có phải cung cấp đầy đủ đường dẫn hay không. Tránh tự nối `/v1/traces` hai lần.

## 6. Kết nối ứng dụng chạy trong Docker Compose

Khi ứng dụng và Jaeger cùng nằm trong một Compose project, Compose tạo network cho các service. Các container có thể phân giải tên service qua DNS nội bộ. Ứng dụng nên gọi `jaeger:4318`, còn người dùng mở UI qua cổng host đã publish.

Ví dụ khung `compose.yaml`:

```yaml
services:
  jaeger:
    image: jaegertracing/jaeger:${JAEGER_VERSION}
    command: ["--config=/etc/jaeger/config.yaml"]
    volumes:
      - ./jaeger-v2.yaml:/etc/jaeger/config.yaml:ro
    ports:
      - "127.0.0.1:16686:16686"
      - "127.0.0.1:4317:4317"
      - "127.0.0.1:4318:4318"

  app:
    build: .
    environment:
      OTEL_SERVICE_NAME: checkout-api
      OTEL_EXPORTER_OTLP_PROTOCOL: http/protobuf
      OTEL_EXPORTER_OTLP_ENDPOINT: http://jaeger:4318
    depends_on:
      - jaeger
```

Đây là khung minh họa; cần cung cấp biến `JAEGER_VERSION`, file `jaeger-v2.yaml` hợp lệ và cấu hình ứng dụng có instrumentation. Trong Compose, `app` kết nối tới hostname `jaeger` trên cổng container `4318`. Cổng publish `4318` trên host chủ yếu dành cho tiến trình chạy ngoài Compose.

`depends_on` điều khiển thứ tự khởi tạo container, nhưng không tự bảo đảm Jaeger đã sẵn sàng nhận OTLP. Ứng dụng nên có retry với backoff khi exporter chưa kết nối được, hoặc Compose có thể sử dụng healthcheck và điều kiện phụ thuộc phù hợp nếu service hỗ trợ healthcheck đó.

Nếu app và Jaeger nằm ở hai Compose project khác nhau, tên service không tự động phân giải giữa hai project. Cần kết nối chúng vào một Docker network dùng chung hoặc công bố cổng host và cấu hình endpoint theo địa chỉ có thể truy cập từ container.

## 7. Chọn đúng địa chỉ theo luồng kết nối

Hãy xác định nguồn và đích của kết nối trước khi chọn endpoint:

| Nguồn | Đích | Địa chỉ nên thử | Lưu ý |
|---|---|---|---|
| Browser trên host | Jaeger UI trong container | `http://127.0.0.1:16686` | Cần publish UI port |
| App trên host | OTLP HTTP trong container | `http://127.0.0.1:4318` | Dùng host port đã publish |
| App trên host | OTLP gRPC trong container | `127.0.0.1:4317` | Chọn gRPC exporter/protocol |
| App container | Jaeger container cùng network | `jaeger:4318` hoặc `jaeger:4317` | Dùng service DNS và container port |
| Jaeger container | Backend chạy trên host | `host.docker.internal:<port>` | Backend phải bind giao diện có thể truy cập từ Docker |
| Container trong Kubernetes | Jaeger Service cùng cluster | `<service>.<namespace>.svc:<port>` | Dùng Service DNS; không dùng localhost của Pod khác |

Với Kubernetes port-forward, người vận hành có thể mở một cổng local đến Service hoặc Pod, ví dụ:

```bash
kubectl port-forward service/jaeger 16686:16686
```

Sau đó trình duyệt trên máy chạy lệnh có thể truy cập `http://127.0.0.1:16686`. Lệnh này chỉ tạo đường hầm phục vụ phiên làm việc; nó không thay đổi địa chỉ mà Pod khác trong cluster dùng để gọi Jaeger. Tên Service và cổng đích phải khớp tài nguyên triển khai.

## 8. Kiểm tra kết nối theo từng lớp

Khi không gửi được trace, đừng bắt đầu bằng việc thay đổi ngẫu nhiên endpoint. Kiểm tra theo thứ tự từ tiến trình đến mạng và receiver:

1. **Xác nhận tiến trình đang chạy.** Kiểm tra container, log khởi động và trạng thái thoát. Nếu container dừng, ánh xạ cổng không thể giúp kết nối.
2. **Xác nhận service đang lắng nghe.** Đối chiếu cấu hình Jaeger v2 với cổng và giao thức thực tế; log khởi động thường cho biết receiver hoặc query endpoint có lỗi cấu hình hay không.
3. **Xác nhận ánh xạ.** Dùng `docker port` hoặc `docker ps` để xem host port được chuyển đến container port nào.
4. **Xác nhận đúng network namespace.** Từ host dùng host IP/port; từ container cùng network dùng service DNS/container port; từ container đến host dùng host gateway phù hợp.
5. **Xác nhận protocol.** OTLP gRPC phải đến receiver gRPC; OTLP HTTP phải đến receiver HTTP. Cổng mở không có nghĩa protocol đúng.
6. **Kiểm tra firewall và bind address.** Service phải bind giao diện có thể nhận kết nối từ nguồn; host firewall và Docker network không được chặn lưu lượng.
7. **Kiểm tra đường đi của dữ liệu.** Xem log exporter ở ứng dụng, receiver ở Jaeger, processor và storage. Kết nối thành công không bảo đảm trace đã được ghi và truy vấn được.

Các lệnh kiểm tra hữu ích trên Windows PowerShell:

```powershell
docker ps --filter name=jaeger-v2
docker port jaeger-v2
docker logs --tail 100 jaeger-v2
Test-NetConnection 127.0.0.1 -Port 4318
Test-NetConnection 127.0.0.1 -Port 16686
```

`Test-NetConnection` chỉ xác nhận khả năng thiết lập kết nối TCP đến host port. Nó không xác minh payload OTLP, không kiểm tra Jaeger có chấp nhận đúng protocol và không chứng minh trace đã vào storage.

## 9. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Cách khắc phục |
|---|---|---|
| Trình duyệt không mở được Jaeger UI | Chưa publish cổng UI, Query không lắng nghe hoặc host port bị chiếm | Kiểm tra cấu hình Query, `docker port`, log và cổng host |
| App trên host không gửi được OTLP | Endpoint trỏ nhầm container port hoặc protocol sai | Dùng host port đã publish và chọn đúng OTLP HTTP/gRPC |
| App container gọi `localhost:4318` thất bại | Localhost trỏ về app container | Dùng service name như `jaeger:4318` trên network chung |
| Jaeger container gọi backend trên host không được | Dùng `localhost` trong container | Dùng `host.docker.internal` hoặc host-gateway phù hợp |
| TCP kết nối được nhưng không có trace | Receiver không bật, sai protocol/path, sampling hoặc exporter lỗi | Kiểm tra receiver, OTLP protocol, SDK log và pipeline |
| Host port không publish được | Port đã được tiến trình khác sử dụng hoặc bind IP không hợp lệ | Chọn host port khác và kiểm tra tiến trình đang lắng nghe |
| Container khác không truy cập được dù host truy cập được | Receiver chỉ bind loopback trong container hoặc container không cùng network | Bind receiver lên giao diện container phù hợp và nối network |
| Trace xuất hiện trễ | Queue, retry, batch hoặc storage đang chậm | Kiểm tra log, queue, processor, exporter và storage latency |

## 10. An toàn khi mở cổng cục bộ

Môi trường local vẫn có thể vô tình mở endpoint ra mạng LAN hoặc Internet nếu publish trên mọi giao diện host. Nên bind vào `127.0.0.1` khi chỉ cần truy cập từ máy phát triển. Chỉ publish receiver OTLP cho những client cần gửi dữ liệu; chỉ publish UI cho người cần truy cập.

Không nên đưa Jaeger UI hoặc OTLP receiver ra mạng công cộng mà không có lớp bảo vệ. Khi cần truy cập từ máy khác, cần xem xét TLS, authentication, firewall, network policy và giới hạn nguồn truy cập. Trace có thể chứa URL, attributes, exception và thông tin vận hành nhạy cảm; cần quản lý quyền truy cập và dữ liệu được thu thập.

## 11. Thực hành tốt

- Viết rõ bảng endpoint cho từng môi trường: nguồn kết nối, hostname, host port, container port và protocol.
- Dùng tên service của Docker Compose cho giao tiếp container-to-container; tránh hard-code IP container.
- Chỉ dùng `localhost` khi client và server thực sự nằm trong cùng network namespace hoặc khi host port đã được publish và client chạy trên host.
- Giữ host port và container port giống nhau nếu không có lý do đổi; nếu đổi, ghi rõ endpoint host và endpoint nội bộ.
- Đồng bộ OTLP protocol, endpoint, TLS và receiver config giữa ứng dụng với Jaeger v2.
- Kiểm tra cổng đang lắng nghe và log khởi động trước khi thay đổi firewall hoặc network.
- Dùng retry/backoff cho ứng dụng khởi động trước Jaeger; không coi `depends_on` đơn thuần là readiness check.
- Bind cổng local vào loopback khi không cần chia sẻ ra mạng khác; chỉ mở các cổng cần thiết.
- Dùng một tag Jaeger v2 cụ thể và file cấu hình tương ứng; không dựa vào giả định mọi image đều bật cùng cổng mặc định.
- Kiểm tra toàn bộ luồng từ OTLP receiver đến storage và Jaeger UI; TCP connect thành công chỉ là một bước trong xác minh.

## 12. Tóm tắt

Ánh xạ cổng nối một cổng trên host với cổng mà service lắng nghe trong container. Địa chỉ `localhost` luôn trỏ về network namespace của tiến trình gọi, vì vậy app trên host thường dùng cổng host đã publish, còn app trong container cùng Docker network dùng service DNS và container port. Jaeger thường dùng OTLP gRPC `4317`, OTLP HTTP `4318` và UI `16686`, nhưng cấu hình thực tế mới là nguồn xác định cổng đang hoạt động.

Khi thiết lập Jaeger v2 cục bộ, hãy xác định vị trí từng tiến trình, publish đúng cổng, chọn đúng protocol và kiểm tra bind address, Docker network, firewall cùng trạng thái receiver. Phân biệt rõ host port với container port và `localhost` của host với `localhost` của container sẽ giúp tránh phần lớn lỗi kết nối khi gửi trace và mở Jaeger UI.
