# Cân bằng tải, thử lại và rủi ro gọi lặp RPC

## 1. Bài toán: phân phối RPC và xử lý lỗi mà không tạo side effect trùng

Trong module **NETWORK_PROXY_NGINX**, Nginx có thể làm gateway cho dịch vụ gRPC bằng chỉ thị `grpc_pass`. Khi một dịch vụ có nhiều replica, gateway cần chọn backend phù hợp, xử lý backend không khả dụng và giới hạn việc thử lại. Những quyết định này ảnh hưởng trực tiếp tới độ trễ, khả năng chịu lỗi và tính đúng đắn của nghiệp vụ.

Một request gRPC thường đi qua chuỗi:

```text
gRPC client
    |
    | HTTP/2 stream, RPC method
    v
NGINX gateway
    |
    | chọn một peer trong upstream group
    +--------------------+
    |                    |
    v                    v
backend A             backend B
    |                    |
    +---------+----------+
              |
              v
      database / payment / queue
```

Ba câu hỏi phải được giải quyết cùng nhau:

1. **Cân bằng tải:** chọn backend nào cho mỗi RPC, dựa trên thuật toán và trạng thái upstream nào?
2. **Thử lại (retry):** khi một peer lỗi hoặc quá thời hạn, có nên gửi RPC sang peer khác không, và còn bao nhiêu thời gian?
3. **Gọi lặp (duplicate RPC):** nếu backend đã thực hiện side effect nhưng response bị mất, retry có thể thực hiện nghiệp vụ lần thứ hai hay không?

Điểm quan trọng là **lỗi kết nối không chứng minh nghiệp vụ chưa được thực hiện**. Nginx có thể mất kết nối sau khi backend đã ghi dữ liệu hoặc gửi yêu cầu thanh toán. Nếu retry một RPC không idempotent, hệ thống có thể tạo hai giao dịch cho một ý định của người dùng.

Sau bài học, người học có thể:

- Cấu hình Nginx dùng `grpc_pass` và upstream group để phân phối RPC.
- So sánh round robin, `least_conn`, `ip_hash` và `hash ... consistent`.
- Hiểu ảnh hưởng của HTTP/2 multiplexing, RPC streaming và load balancer lớp TCP.
- Cấu hình `grpc_next_upstream`, số lần thử và cửa sổ retry có giới hạn.
- Phân biệt HTTP status với gRPC status nằm trong response trailers.
- Giải thích vì sao `DEADLINE_EXCEEDED` hoặc mất kết nối có thể để lại kết quả nghiệp vụ chưa rõ.
- Thiết kế idempotency key, deduplication và lưu kết quả để ngăn side effect trùng.
- Kiểm thử cân bằng tải và retry bằng hai backend gRPC trong lab.

## 2. Cân bằng tải gRPC hoạt động ở đâu?

### 2.1. Một RPC là một request HTTP/2

gRPC dùng HTTP/2 để truyền RPC. Một channel của client có thể giữ một kết nối HTTP/2 lâu dài và mở nhiều stream độc lập trên cùng kết nối. Mỗi stream mang một RPC, bao gồm tên method, metadata, message và trạng thái kết thúc.

```text
Một HTTP/2 connection từ client tới Nginx
  |
  +-- stream 1: /lab.ProxyLab/GetBackend
  |
  +-- stream 3: /lab.ProxyLab/Charge
  |
  +-- stream 5: /lab.ProxyLab/Watch
  |
  +-- stream 7: /lab.ProxyLab/GetBackend
```

Nginx nhận từng RPC qua HTTP/2 và dùng `grpc_pass` để chuyển request tới upstream. Việc chọn peer diễn ra ở cấp request/RPC mà Nginx xử lý. Một RPC streaming vẫn là **một RPC** trong suốt vòng đời của stream: các message trong cùng RPC không được phân phối lần lượt sang nhiều backend.

### 2.2. Phân biệt load balancing theo TCP connection và theo RPC

Một load balancer lớp 4 ở trước Nginx thường phân phối **kết nối TCP**. Nếu client giữ một HTTP/2 connection, nhiều RPC stream có thể cùng đi qua kết nối đó và tới cùng một Nginx instance.

```text
Client HTTP/2 connection
    |
    | một TCP connection
    v
L4 load balancer
    |
    +----> Nginx instance 1
              |-- RPC A
              |-- RPC B
              |-- RPC C
```

Khi Nginx làm gRPC reverse proxy, Nginx có thể chọn upstream peer cho từng RPC được chuyển tiếp. Đây là một tầng phân phối khác với L4 LB phía trước.

Cần phân biệt:

- **L4 LB:** thường chọn target khi thiết lập TCP connection.
- **Nginx gRPC proxy:** chọn peer trong upstream group cho request gRPC mà nó xử lý.
- **gRPC client-side load balancing:** client resolver và load balancing policy có thể chọn backend endpoint ngay trong channel, tùy cấu hình client.

Không nên cộng các cơ chế này mà không xác định tầng nào đang thực sự phân phối request. Nếu client đã gọi trực tiếp từng backend qua client-side balancing, Nginx không nằm trên đường RPC đó.

### 2.3. Một RPC streaming gắn với một backend

Với server-streaming hoặc bidirectional streaming, Nginx chọn upstream cho RPC khi bắt đầu chuyển tiếp. RPC tiếp tục sử dụng backend đó cho tới khi stream kết thúc hoặc bị lỗi.

Ví dụ một RPC theo dõi sự kiện kéo dài 20 phút không thể chuyển nửa stream còn lại sang backend B một cách trong suốt như chọn lại peer cho một RPC mới. Nếu backend A bị dừng giữa stream, client thường cần xử lý lỗi và có thể mở RPC mới, kèm cursor/sequence để tiếp tục từ vị trí đã xác nhận.

Điều này ảnh hưởng tới:

- Cân bằng tải khi có nhiều stream sống lâu.
- Drain backend trong lúc deploy.
- Retry đối với stream đã bắt đầu.
- Lưu trạng thái/cursor để reconnect không bỏ sót hoặc phát lại sự kiện.

## 3. Khai báo upstream cho gRPC

### 3.1. Cấu hình cơ bản

Ví dụ Nginx nhận gRPC plaintext ở loopback và chuyển tới hai backend:

```nginx
upstream grpc_pool {
    server 127.0.0.1:50051;
    server 127.0.0.1:50052;
}

server {
    listen 127.0.0.1:15000 http2;
    server_name grpc.lab.test;

    location / {
        grpc_pass grpc://grpc_pool;

        grpc_connect_timeout 2s;
        grpc_send_timeout 10s;
        grpc_read_timeout 30s;
    }
}
```

`grpc_pass grpc://grpc_pool;` sử dụng giao thức gRPC không mã hóa tới upstream. Hai server được khai báo trong một upstream group, nên Nginx có thể phân phối RPC giữa các peer theo thuật toán đã chọn.

Cổng `15000` chỉ bind loopback để phục vụ lab. Trong production, gRPC client thường kết nối qua TLS. Nginx cần HTTP/2 listener và chứng thư server phù hợp; cách bật HTTP/2 phụ thuộc phiên bản Nginx:

```nginx
server {
    listen 443 ssl;
    http2 on;

    server_name grpc.example.com;

    ssl_certificate     /etc/nginx/certs/grpc-fullchain.pem;
    ssl_certificate_key /etc/nginx/private/grpc.key;

    location / {
        grpc_pass grpc://grpc_pool;
    }
}
```

Trong Nginx cũ, HTTP/2 có thể được bật bằng tham số `http2` trên `listen`. Từ Nginx 1.25.1, chỉ thị `http2 on;` là cách khai báo mới; kiểm tra phiên bản và module HTTP/2 của bản cài trước khi áp dụng.

### 3.2. HTTPS tới upstream

Nếu backend gRPC yêu cầu TLS, dùng scheme `grpcs://`:

```nginx
location / {
    grpc_pass grpcs://grpc_pool;

    grpc_ssl_server_name on;
    grpc_ssl_name grpc-backend.internal.example;

    grpc_ssl_trusted_certificate /etc/nginx/trust/backend-ca.pem;
    grpc_ssl_verify on;
}
```

Các chỉ thị `grpc_ssl_*` điều khiển TLS ở hop **Nginx → gRPC upstream**. Nếu backend yêu cầu client certificate (mTLS), có thể cấu hình thêm `grpc_ssl_certificate` và `grpc_ssl_certificate_key`. Đừng nhầm các chỉ thị này với `ssl_certificate` của listener Nginx nhận kết nối từ client.

### 3.3. Đừng dùng proxy_pass cho gRPC

`proxy_pass` dành cho HTTP reverse proxy thông thường. Với gRPC, dùng `grpc_pass` để Nginx xử lý giao thức gRPC/HTTP/2 đúng cách.

Ví dụ không phù hợp:

```nginx
location / {
    proxy_pass http://grpc_pool;
}
```

Cấu hình này không thay thế gRPC proxy. Backend gRPC mong đợi HTTP/2 và framing gRPC; cấu hình HTTP proxy thông thường không tự trở thành gRPC gateway.

## 4. Các thuật toán cân bằng tải

Nginx upstream hỗ trợ nhiều phương pháp chọn peer. Chọn thuật toán theo đặc tính RPC, không chỉ theo số lượng backend.

### 4.1. Round robin (mặc định)

Nếu không chỉ định thuật toán, Nginx phân phối request giữa các peer theo round robin có xét trọng số:

```nginx
upstream grpc_pool {
    server 10.0.0.11:50051;
    server 10.0.0.12:50051;
    server 10.0.0.13:50051;
}
```

Với các peer cùng trọng số và đều khả dụng, các RPC mới được phân phối luân phiên theo cơ chế của Nginx.

Ưu điểm:

- Đơn giản, dễ dự đoán khi tải các RPC tương đương.
- Không cần sticky session.
- Phù hợp khi backend có năng lực gần nhau và request có thời lượng tương đối đồng đều.

Giới hạn:

- Không biết queue nội bộ, CPU, độ trễ DB hoặc số tác vụ đang chờ trong ứng dụng.
- RPC streaming kéo dài có thể làm phân phối tải thực tế lệch so với số RPC mới.
- Request có chi phí rất khác nhau khiến số lượt gọi bằng nhau không đồng nghĩa tải bằng nhau.

Có thể đặt trọng số:

```nginx
upstream grpc_pool {
    server 10.0.0.11:50051 weight=3;
    server 10.0.0.12:50051 weight=1;
}
```

Peer thứ nhất được nhận tỷ lệ request lớn hơn theo trọng số trong điều kiện hoạt động bình thường. Trọng số không phải cam kết chính xác số RPC ở mọi cửa sổ thời gian.

### 4.2. least_conn

`least_conn` chọn peer có ít kết nối đang hoạt động hơn, có xét trọng số:

```nginx
upstream grpc_pool {
    least_conn;

    server 10.0.0.11:50051;
    server 10.0.0.12:50051;
    server 10.0.0.13:50051;
}
```

Phù hợp khi thời lượng request khác nhau và số kết nối đang xử lý có thể phản ánh tương đối mức tải. Với RPC dài, một peer giữ nhiều stream lâu có thể được chọn ít hơn nếu Nginx ghi nhận nhiều kết nối hoạt động.

Tuy nhiên, `least_conn` không đo CPU, độ sâu queue, tốc độ xử lý hay mức bận của database. Một backend có ít kết nối nhưng mỗi RPC tiêu tốn nhiều CPU vẫn có thể quá tải. Đo latency, active RPC, queue depth và tài nguyên ứng dụng để xác nhận thuật toán có phù hợp hay không.

### 4.3. ip_hash

`ip_hash` dùng địa chỉ IP client để tăng tính ổn định peer:

```nginx
upstream grpc_pool {
    ip_hash;

    server 10.0.0.11:50051;
    server 10.0.0.12:50051;
    server 10.0.0.13:50051;
}
```

Các request từ cùng địa chỉ client có xu hướng được gửi tới cùng peer khi membership không thay đổi.

Không nên xem `ip_hash` là định danh người dùng:

- Nhiều người dùng sau cùng NAT/proxy có thể dùng chung IP.
- IP của client có thể thay đổi giữa các mạng.
- Client có thể đi qua CDN nên Nginx nhìn thấy IP của edge nếu không xử lý trusted real IP đúng.
- Sticky routing không thay thế session store dùng chung hoặc replication state.

Với gRPC channel sống lâu, IP hash có thể không mang lại lợi ích đáng kể nếu các RPC đã có affinity do một tầng khác.

### 4.4. hash key và consistent hashing

Có thể dùng một khóa ổn định để chọn peer:

```nginx
upstream grpc_pool {
    hash $request_uri consistent;

    server 10.0.0.11:50051;
    server 10.0.0.12:50051;
    server 10.0.0.13:50051;
}
```

`hash ... consistent` giúp hạn chế lượng key bị remap khi thêm/bớt peer. Tuy nhiên, dùng `$request_uri` cho gRPC thường chỉ phân nhóm theo service/method path; tất cả tenant gọi cùng method có thể bị dồn vào một peer.

Nếu dùng tenant/user key, hãy lấy từ metadata đã xác thực và được chuẩn hóa. Không tin một header tùy ý để chọn backend nhạy cảm, vì client có thể cố tình tạo hotspot hoặc tác động định tuyến.

### 4.5. Chọn thuật toán theo workload

| Đặc tính hệ thống | Cân nhắc | Lý do |
| --- | --- | --- |
| RPC ngắn, chi phí tương tự | Round robin | Phân phối đơn giản |
| RPC có thời lượng rất khác nhau | least_conn | Có thể cân bằng số kết nối đang hoạt động tốt hơn |
| Cần affinity theo IP | ip_hash | Gắn peer theo địa chỉ nguồn, có hạn chế NAT/CDN |
| Cần affinity theo tenant/key | hash ... consistent | Cùng key thường đi tới cùng peer |
| Streaming dài, trạng thái nằm trong process | Thiết kế state/reconnect trước | Không thuật toán nào tự di chuyển stream đang mở |
| Backend có năng lực khác nhau | weight và đo tải | Tỷ lệ chọn peer có thể điều chỉnh theo năng lực |

Không có thuật toán nào thay thế việc thiết kế stateless service, lưu trạng thái dùng chung và theo dõi tải thật.

## 5. Health, peer failure và giới hạn của cân bằng tải

### 5.1. max_fails và fail_timeout

Nginx có thể theo dõi lỗi kết nối thụ động bằng các tham số peer:

```nginx
upstream grpc_pool {
    server 10.0.0.11:50051 max_fails=2 fail_timeout=10s;
    server 10.0.0.12:50051 max_fails=2 fail_timeout=10s;
}
```

Trong khoảng `fail_timeout`, nếu số lần giao tiếp không thành công đạt `max_fails`, Nginx tạm xem peer là không khả dụng theo cơ chế passive health check.

Cần hiểu các giới hạn:

- Đây là quan sát từ các lần request đi qua Nginx, không phải kiểm tra sức khỏe chủ động toàn diện.
- Một backend có thể vẫn nhận TCP nhưng ứng dụng gRPC bị deadlock hoặc trả lỗi nghiệp vụ.
- Một nhóm chỉ có một server có hành vi đặc biệt: các tham số này có thể không được áp dụng như khi có nhiều peer.
- Các loại lỗi được tính là unsuccessful attempt phụ thuộc điều kiện retry và phiên bản/module.

### 5.2. Active health check

Nginx Open Source upstream thường dựa vào passive health checking trong cấu hình phổ thông. Active health check tích hợp của NGINX Plus có tính năng riêng và cần cấu hình theo tài liệu phiên bản.

Ở cấp ứng dụng gRPC, có thể triển khai gRPC Health Checking Protocol để báo trạng thái service. Cần phân biệt health check của ứng dụng với việc Nginx có thực sự gọi health RPC đó hay không; không giả định khai báo upstream tự động thực hiện gRPC health RPC.

### 5.3. Readiness, draining và deploy

Khi deploy backend:

1. Đánh dấu instance không còn nhận RPC mới (readiness false hoặc loại khỏi discovery/LB).
2. Chờ các RPC ngắn đang xử lý kết thúc.
3. Với stream dài, thông báo client reconnect hoặc dùng cơ chế drain phù hợp.
4. Cho backend một khoảng termination grace để kết thúc có kiểm soát.
5. Chỉ đóng process sau khi đã hết thời gian drain theo chính sách.

Một RPC streaming đang mở không thể chuyển sang peer khác chỉ vì upstream membership thay đổi. Client cần hỗ trợ reconnect và resume theo cursor/sequence nếu nghiệp vụ yêu cầu.

## 6. Retry ở Nginx: điều kiện và giới hạn

### 6.1. grpc_next_upstream

Chỉ thị `grpc_next_upstream` xác định các trường hợp giao tiếp upstream được xem là thất bại và có thể chuyển sang peer kế tiếp:

```nginx
location / {
    grpc_pass grpc://grpc_pool;

    grpc_next_upstream error timeout;
    grpc_next_upstream_tries 2;
    grpc_next_upstream_timeout 3s;
}
```

Các tham số quan trọng:

- `error`: lỗi khi thiết lập/giao tiếp với upstream.
- `timeout`: timeout trong quá trình giao tiếp.
- `grpc_next_upstream_tries 2`: giới hạn số lần thử theo cấu hình.
- `grpc_next_upstream_timeout 3s`: giới hạn khoảng thời gian cho phép chuyển sang peer tiếp theo.

Mặc định của `grpc_next_upstream` là `error timeout`. Giá trị `grpc_next_upstream_tries 0` và `grpc_next_upstream_timeout 0` có ý nghĩa không đặt giới hạn tương ứng; hãy đặt giới hạn tường minh để tránh retry ngoài dự kiến.

Các điều kiện HTTP status như `http_502`, `http_503`, `http_504` có thể được cấu hình khi phù hợp với phiên bản/module. Chúng nói về HTTP response status, không đồng nghĩa với mọi gRPC application status.

### 6.2. Nginx không tự hiểu mọi gRPC status code

Một response gRPC thường dùng HTTP status 200 và đặt kết quả RPC trong trailers, ví dụ:

```text
:status: 200
content-type: application/grpc
grpc-status: 14
grpc-message: backend temporarily unavailable
```

`grpc-status: 14` là `UNAVAILABLE`. Đây là trạng thái ở giao thức gRPC, khác với HTTP 503.

Nginx `grpc_next_upstream` chủ yếu quyết định retry theo lỗi giao tiếp, timeout và các điều kiện HTTP được hỗ trợ. Không giả định nó tự động đọc mọi `grpc-status` trailer để retry `UNAVAILABLE`, `RESOURCE_EXHAUSTED` hoặc status nghiệp vụ khác.

Nếu cần retry theo gRPC status, thường phải thiết kế ở gRPC client/service config hoặc một tầng proxy hỗ trợ chính sách đó. Không biến mọi status thành retryable: `INVALID_ARGUMENT`, `PERMISSION_DENIED` hoặc `FAILED_PRECONDITION` thường không được giải quyết bằng cách gọi lại cùng request.

### 6.3. Không retry sau khi response đã bắt đầu gửi tới client

Khi Nginx đã gửi response header hoặc dữ liệu tới client, chuyển cùng RPC sang backend khác không thể thay thế response đã bắt đầu. Một RPC streaming đã phát một số message càng không thể được replay trong suốt mà không có quy tắc resume.

Vì vậy, retry chủ yếu hữu ích khi lỗi xảy ra đủ sớm để Nginx có thể thử peer khác mà client chưa nhận response. Hành vi chính xác phụ thuộc loại lỗi, thời điểm request đã gửi và phiên bản Nginx.

### 6.4. Cẩn trọng với non_idempotent

gRPC method được truyền bằng HTTP POST. Nginx không thể suy ra từ tên protobuf method rằng RPC có idempotent hay không.

Một số cấu hình upstream có tùy chọn `non_idempotent` cho phép retry request không idempotent sau khi đã gửi tới upstream. Không bật tùy chọn này một cách đại trà cho gRPC. Nếu backend đã thực hiện side effect nhưng response bị mất, retry có thể tạo tác động lần hai.

Chỉ xem xét retry sau khi gửi request nếu ứng dụng đã có idempotency/deduplication thực sự và nhóm vận hành hiểu rõ semantics của từng method.

## 7. Retry ở gRPC client

gRPC client có thể cấu hình retry policy thông qua service config, nếu thư viện/ngôn ngữ hỗ trợ. Một policy thường có các thuộc tính:

- `maxAttempts`: số lần thử tối đa, tính cả lần đầu.
- `initialBackoff` và `maxBackoff`: khoảng chờ đầu và trần backoff.
- `backoffMultiplier`: hệ số tăng khoảng chờ.
- `retryableStatusCodes`: các gRPC status được phép thử lại.
- Retry throttling hoặc server pushback tùy implementation.

Ví dụ JSON minh họa một policy:

```json
{
  "methodConfig": [
    {
      "name": [
        {
          "service": "lab.ProxyLab",
          "method": "GetBackend"
        }
      ],
      "retryPolicy": {
        "maxAttempts": 3,
        "initialBackoff": "0.2s",
        "maxBackoff": "2s",
        "backoffMultiplier": 2,
        "retryableStatusCodes": [
          "UNAVAILABLE"
        ]
      }
    }
  ]
}
```

Đây là cấu hình minh họa; cách cung cấp service config, giới hạn attempts và khả năng bật retry phụ thuộc thư viện gRPC. Không giả định mọi client tự động sử dụng policy này.

### 7.1. Một số gRPC status và cách suy nghĩ về retry

| gRPC status | Ý nghĩa khái quát | Hướng xử lý |
| --- | --- | --- |
| `UNAVAILABLE` | Dịch vụ tạm thời không khả dụng | Có thể retry với backoff nếu method an toàn và còn deadline |
| `DEADLINE_EXCEEDED` | RPC vượt deadline | Kết quả side effect có thể chưa rõ; tra idempotency/status trước khi gọi lại |
| `CANCELLED` | RPC bị hủy | Xác định bên hủy và trạng thái nghiệp vụ trước khi retry |
| `RESOURCE_EXHAUSTED` | Hết quota/tài nguyên | Giảm tải, tuân retry-after/pushback nếu có; không retry dồn dập |
| `ABORTED` | Thao tác bị hủy do xung đột | Có thể retry ở cấp transaction/workflow |
| `FAILED_PRECONDITION` | Trạng thái hệ thống chưa đáp ứng điều kiện | Sửa trạng thái trước, không retry mù |
| `INVALID_ARGUMENT` | Dữ liệu đầu vào không hợp lệ | Không retry cùng payload |
| `PERMISSION_DENIED` | Không đủ quyền | Không retry để hy vọng quyền tự xuất hiện |
| `UNAUTHENTICATED` | Thiếu hoặc sai thông tin xác thực | Làm mới credential theo policy, không retry vô hạn |
| `INTERNAL` | Lỗi nội bộ | Cần phân loại; không phải mọi INTERNAL đều retry an toàn |

`UNAVAILABLE` thường là ứng viên retry cho thao tác có thể lặp an toàn. Tuy nhiên, client không thể chỉ dựa vào status để kết luận server chưa thực hiện side effect.

### 7.2. Deadline tổng phải bao trùm mọi attempts

Giả sử client có deadline 5 giây, retry policy cho phép ba attempts và backoff 200ms rồi 400ms. Ba attempts không được mỗi lần tự nhận thêm 5 giây; chúng phải dùng chung deadline tổng còn lại.

```text
Deadline tổng: 5s
|---------------------------------------|
 attempt 1 | backoff | attempt 2 | attempt 3
    1.2s      0.2s      1.5s       phần còn lại
```

Khi deadline gần hết, client nên ngừng retry thay vì bắt đầu một attempt chắc chắn không thể hoàn thành. Nên truyền deadline/cancellation context tới server và dependency.

### 7.3. Retry amplification

Giả sử:

- Client có tối đa 3 attempts.
- Nginx có thể thử tối đa 2 peers.
- Ứng dụng gọi một dependency với tối đa 3 attempts.

Trong trường hợp xấu, số lượt gọi dependency có thể tăng theo tích của các tầng retry: 3 × 2 × 3 = 18 lượt cho một ý định ban đầu. Đây là ví dụ minh họa khi các retry lồng nhau và đều thực hiện đủ lượt, không phải số lượt chắc chắn của mọi request.

Giảm amplification bằng cách:

- Chọn một tầng làm chủ retry chính cho mỗi loại lỗi.
- Giới hạn attempts và tổng retry budget.
- Dùng exponential backoff kèm jitter.
- Tôn trọng server pushback hoặc retry-after khi implementation hỗ trợ.
- Không retry lỗi validation, authorization hoặc precondition.
- Theo dõi attempts riêng biệt và tổng số RPC thực tế.

## 8. Rủi ro gọi lặp: response mất sau khi side effect đã xảy ra

### 8.1. Kịch bản nguy hiểm

Một client gọi RPC thanh toán:

```text
Client              Nginx              Backend A          Payment DB
  |                   |                    |                  |
  |--- Charge(id=7) ->|                    |                  |
  |                   |--- RPC ----------->|                  |
  |                   |                    |--- commit ------>|
  |                   |                    |<-- committed ----|
  |                   |       X response bị mất               |
  |<---- timeout -----|                    |                  |
  |                   |                    |                  |
  |--- retry Charge(id=7) ---------------->| Backend B        |
  |                   |                    |--- commit lần 2 ->|
```

Client thấy timeout và không biết giao dịch đã commit hay chưa. Nếu gọi lại bằng request mới, backend có thể thực hiện side effect lần hai.

Các tình huống có thể tạo kết quả mơ hồ:

- Backend commit DB rồi process bị dừng trước khi gửi response.
- Mạng bị reset sau khi server xử lý xong.
- Client deadline hết khi server vẫn đang hoàn tất transaction.
- Nginx mất kết nối upstream nhưng backend không nhận được tín hiệu hủy kịp thời.
- Retry xảy ra ở client, Nginx hoặc một gateway khác.

### 8.2. At-most-once, at-least-once và idempotency

- **At-most-once:** cố gắng không thực hiện hơn một lần, nhưng có thể không thực hiện lần nào nếu request thất lạc.
- **At-least-once:** retry tới khi có kết quả hoặc hết giới hạn; thao tác có thể được nhận nhiều lần.
- **Idempotent operation:** thực hiện cùng một ý định nhiều lần vẫn cho cùng trạng thái nghiệp vụ như thực hiện một lần.
- **Deduplication:** nhận diện request lặp và trả lại kết quả đã lưu thay vì chạy side effect lần nữa.

Không thể tạo “exactly once” chỉ bằng cách đặt retry ở Nginx. Tính đúng đắn phải được đảm bảo ở tầng nghiệp vụ và lưu trữ.

### 8.3. Idempotency key

Với RPC tạo đơn hàng hoặc thanh toán, protobuf request có thể chứa một key duy nhất cho **ý định nghiệp vụ**:

```protobuf
message ChargeRequest {
  string idempotency_key = 1;
  string account_id = 2;
  int64 amount_minor_units = 3;
  string currency = 4;
}
```

Client tạo key một lần cho thao tác và giữ nguyên key đó qua các attempts. Không tạo key mới mỗi lần retry, vì như vậy backend sẽ coi mỗi lần là ý định khác nhau.

Key cần được ràng buộc với danh tính gọi, tên method và dữ liệu nghiệp vụ phù hợp. Nếu cùng key nhưng payload khác nhau, server nên từ chối hoặc báo conflict thay vì trả kết quả của request không liên quan.

### 8.4. Deduplication phải nguyên tử với side effect

Một thiết kế ở mức transaction có thể là:

```text
BEGIN TRANSACTION
  |
  +-- INSERT idempotency record
  |      (principal, method, key, payload_hash)
  |      với UNIQUE constraint
  |
  +-- Nếu key đã tồn tại:
  |      kiểm tra payload_hash
  |      trả lại response đã lưu
  |
  +-- Nếu key mới:
         thực hiện thay đổi nghiệp vụ
         lưu response/result
         COMMIT
```

Ví dụ pseudo-code:

```text
handleCharge(request, principal):
    key = (principal.id, "Charge", request.idempotency_key)
    digest = hash(canonicalize(request))

    begin transaction

    record = insert idempotency(key, digest)
             on conflict do nothing

    if record already existed:
        existing = load idempotency(key)
        if existing.payload_hash != digest:
            rollback
            return ALREADY_EXISTS
        if existing.state == COMPLETED:
            commit
            return existing.saved_response
        handle in-progress record according to policy

    result = apply_charge_in_same_transaction(request)
    save completed state and result
    commit
    return result
```

Đây là thuật toán khái niệm; triển khai cần xử lý concurrent insert, trạng thái IN_PROGRESS, transaction isolation, crash recovery và retention. Unique constraint/transaction phải được dùng đúng cách để hai backend cùng nhận một key không thể đồng thời tạo side effect.

Nếu side effect nằm ngoài database (ví dụ gọi payment provider), cần truyền idempotency key tới provider hoặc dùng transactional outbox/workflow có trạng thái bền vững. Chỉ ghi key vào cache rồi thực hiện side effect ở hệ thống khác có thể tạo khoảng hở crash giữa hai bước.

### 8.5. Request ID không phải idempotency key

Request ID dùng để nối log và trace một lần gọi. Idempotency key đại diện cho **một ý định nghiệp vụ xuyên nhiều lần gọi**.

Nếu mỗi retry tạo request ID mới nhưng giữ idempotency key, hệ thống vẫn có thể trace từng attempt và deduplicate đúng nghiệp vụ. Ngược lại, dùng request ID mới làm key cho mỗi retry sẽ không ngăn duplicate.

## 9. Streaming RPC và retry

gRPC hỗ trợ bốn kiểu RPC:

| Kiểu | Hành vi | Khả năng retry |
| --- | --- | --- |
| Unary | Một request, một response | Dễ xác định hơn nếu method idempotent và chưa nhận response |
| Server streaming | Một request, nhiều response messages | Khó retry sau khi đã nhận message đầu tiên |
| Client streaming | Nhiều request messages, một response | Cần replay được dữ liệu client và bảo đảm side effect |
| Bidirectional streaming | Nhiều messages hai chiều | Phức tạp nhất; cần sequence, resume và dedup |

Retry của gRPC client thường có giới hạn khi RPC đã được “committed”, ví dụ response headers đã được nhận. Đối với stream đã phát message, replay có thể tạo dữ liệu trùng hoặc mất đoạn nếu không có cursor/sequence.

Một chiến lược reconnect cho stream sự kiện:

1. Mỗi event có sequence ID tăng dần.
2. Client lưu sequence cuối cùng đã xử lý bền vững.
3. Khi stream lỗi, client mở RPC mới và gửi `last_seen_sequence`.
4. Server tiếp tục từ event tiếp theo theo semantics đã định.
5. Client deduplicate event nếu nhận lại sequence cũ.

Đừng giả định mở lại stream tự động tiếp tục từ vị trí cũ; giao thức ứng dụng phải định nghĩa rõ.

## 10. Một cấu hình Nginx gRPC có giới hạn retry

Ví dụ:

```nginx
upstream grpc_pool {
    least_conn;

    server 127.0.0.1:50051 max_fails=2 fail_timeout=10s;
    server 127.0.0.1:50052 max_fails=2 fail_timeout=10s;
}

server {
    listen 127.0.0.1:15000 http2;
    server_name grpc.lab.test;

    location / {
        grpc_pass grpc://grpc_pool;

        grpc_connect_timeout 2s;
        grpc_send_timeout 10s;
        grpc_read_timeout 30s;

        grpc_next_upstream error timeout;
        grpc_next_upstream_tries 2;
        grpc_next_upstream_timeout 3s;
    }
}
```

Các quyết định trong cấu hình:

- `least_conn` chọn peer theo số kết nối đang hoạt động mà Nginx theo dõi.
- `max_fails` và `fail_timeout` cung cấp passive health tracking.
- `grpc_connect_timeout` giới hạn thời gian thiết lập upstream connection.
- `grpc_send_timeout` và `grpc_read_timeout` là giới hạn khoảng chờ giữa các lần ghi/đọc tương ứng, không phải deadline tổng RPC.
- `grpc_next_upstream error timeout` chỉ cho phép retry với các điều kiện giao tiếp đã chọn.
- `grpc_next_upstream_tries 2` và `grpc_next_upstream_timeout 3s` giới hạn số lần thử/cửa sổ chuyển peer.

Không thêm `non_idempotent` chỉ để tăng tỷ lệ retry. Với RPC có side effect, hãy thiết kế idempotency trước rồi mới quyết định chính sách retry phù hợp.

Nếu upstream là TLS, thay `grpc://` bằng `grpcs://` và cấu hình `grpc_ssl_*` để xác minh server. Nếu backend yêu cầu mTLS, cấu hình client certificate riêng cho Nginx.

### 10.1. HTTP/2 listener theo phiên bản

Với Nginx mới có chỉ thị `http2 on;`:

```nginx
server {
    listen 443 ssl;
    http2 on;
    server_name grpc.example.com;

    ssl_certificate     /etc/nginx/certs/grpc-fullchain.pem;
    ssl_certificate_key /etc/nginx/private/grpc.key;

    location / {
        grpc_pass grpc://grpc_pool;
    }
}
```

Với phiên bản cũ, có thể cần:

```nginx
listen 443 ssl http2;
```

Kiểm tra `nginx -v`, `nginx -V` và `nginx -t` trước khi triển khai. Nginx cần được build với module HTTP/2 và gRPC tương ứng.

## 11. Lab: cân bằng tải hai gRPC backend qua Nginx

Lab dùng Node.js, Nginx, gRPC JavaScript và grpcurl. Mục tiêu là quan sát backend nào nhận RPC, sau đó gọi một method có side effect hai lần với cùng request ID để thấy vì sao retry cần idempotency.

### 11.1. Sơ đồ và cổng lab

```text
grpcurl
   |
   | h2c / HTTP2
   v
NGINX 127.0.0.1:15000
   |
   | grpc_pass
   +----------------------+
   |                      |
   v                      v
Node backend A         Node backend B
127.0.0.1:50051        127.0.0.1:50052
```

Tất cả listener chỉ bind loopback. Không mở các cổng lab ra mạng ngoài.

Yêu cầu:

- Node.js bản LTS.
- Nginx có HTTP/2 và gRPC module.
- grpcurl.
- npm có thể tải hai package lab `@grpc/grpc-js` và `@grpc/proto-loader`.

### 11.2. Tạo proto file

Tạo thư mục riêng và file `lab.proto`:

```protobuf
syntax = "proto3";

package lab;

service ProxyLab {
  rpc GetBackend(Empty) returns (BackendInfo);
  rpc Charge(ChargeRequest) returns (ChargeReply);
}

message Empty {}

message BackendInfo {
  string backend = 1;
  uint32 pid = 2;
}

message ChargeRequest {
  string request_id = 1;
  int64 amount_minor_units = 2;
}

message ChargeReply {
  string backend = 1;
  string request_id = 2;
  uint32 total_charges = 3;
}
```

Method `Charge` mô phỏng side effect bằng bộ đếm trong process. Nó **cố ý chưa có idempotency** để người học quan sát tác động của gọi lặp.

### 11.3. Cài package

Trong thư mục lab:

```bash
npm init -y
npm install @grpc/grpc-js @grpc/proto-loader
```

### 11.4. Tạo server.js

```javascript
const grpc = require("@grpc/grpc-js");
const protoLoader = require("@grpc/proto-loader");

const packageDefinition = protoLoader.loadSync("./lab.proto", {
  keepCase: true,
  longs: String,
  defaults: true,
  oneofs: true
});

const lab = grpc.loadPackageDefinition(packageDefinition).lab;

const name = process.env.BACKEND_NAME || "backend";
const port = Number(process.env.PORT || 50051);
let totalCharges = 0;

const server = new grpc.Server();

server.addService(lab.ProxyLab.service, {
  GetBackend(call, callback) {
    callback(null, {
      backend: name,
      pid: process.pid
    });
  },

  Charge(call, callback) {
    totalCharges += 1;

    console.log(JSON.stringify({
      event: "CHARGE_EXECUTED",
      backend: name,
      request_id: call.request.request_id,
      amount_minor_units: call.request.amount_minor_units,
      total_charges: totalCharges
    }));

    callback(null, {
      backend: name,
      request_id: call.request.request_id,
      total_charges: totalCharges
    });
  }
});

server.bindAsync(
  "127.0.0.1:" + port,
  grpc.ServerCredentials.createInsecure(),
  (error) => {
    if (error) {
      console.error(error);
      process.exit(1);
    }

    console.log(name + " listening on 127.0.0.1:" + port);
    server.start();
  }
);
```

### 11.5. Chạy hai backend

Mở terminal thứ nhất:

```bash
BACKEND_NAME=backend-A PORT=50051 node server.js
```

Mở terminal thứ hai trong cùng thư mục:

```bash
BACKEND_NAME=backend-B PORT=50052 node server.js
```

Trên Windows PowerShell, cú pháp gán biến môi trường khác Bash; có thể dùng:

```powershell
$env:BACKEND_NAME="backend-A"; $env:PORT="50051"; node server.js
```

Mở terminal khác cho backend B với tên và port tương ứng. Không chạy hai server cùng một port.

### 11.6. Cấu hình Nginx

Tạo file được include trong ngữ cảnh `http`:

```nginx
upstream grpc_lab_pool {
    least_conn;

    server 127.0.0.1:50051;
    server 127.0.0.1:50052;
}

server {
    listen 127.0.0.1:15000 http2;
    server_name grpc.lab.test;

    location / {
        grpc_pass grpc://grpc_lab_pool;

        grpc_connect_timeout 2s;
        grpc_send_timeout 10s;
        grpc_read_timeout 15s;

        grpc_next_upstream error timeout;
        grpc_next_upstream_tries 2;
        grpc_next_upstream_timeout 3s;
    }
}
```

Nếu phiên bản Nginx yêu cầu `http2 on;`, dùng dạng khai báo phù hợp ở mục 10.1. Cấu hình file không cần thêm một khối `http` nếu nó đã được include trong khối đó.

Kiểm tra và reload:

```bash
sudo nginx -t
sudo systemctl reload nginx
sudo ss -lntp
```

### 11.7. Kiểm tra từng backend trực tiếp

```bash
grpcurl -plaintext -import-path . -proto lab.proto \
  127.0.0.1:50051 lab.ProxyLab/GetBackend

grpcurl -plaintext -import-path . -proto lab.proto \
  127.0.0.1:50052 lab.ProxyLab/GetBackend
```

Kỳ vọng lần lượt trả `backend-A` và `backend-B`. Điều này xác nhận hai backend đã chạy trước khi kiểm thử Nginx.

### 11.8. Gọi qua Nginx nhiều lần

```bash
grpcurl -plaintext -import-path . -proto lab.proto \
  127.0.0.1:15000 lab.ProxyLab/GetBackend

grpcurl -plaintext -import-path . -proto lab.proto \
  127.0.0.1:15000 lab.ProxyLab/GetBackend

grpcurl -plaintext -import-path . -proto lab.proto \
  127.0.0.1:15000 lab.ProxyLab/GetBackend
```

Quan sát trường `backend`. Kết quả có thể luân phiên hoặc phân phối theo tình trạng kết nối/thuật toán. `least_conn` không cam kết chuỗi kết quả A-B-A trong mọi thời điểm; hãy gửi đủ request và đọc log hai server.

Nếu mọi request luôn vào một backend, kiểm tra:

- Nginx có nạp đúng upstream group không.
- Cả hai backend có đang lắng nghe không.
- Nginx có giữ kết nối hoặc peer nào bị đánh dấu lỗi không.
- Request có thực sự đi qua đúng Nginx listener không.

### 11.9. Quan sát side effect khi gọi lặp

Gọi một lần:

```bash
grpcurl -plaintext -import-path . -proto lab.proto \
  -d '{"request_id":"order-42","amount_minor_units":"12500"}' \
  127.0.0.1:15000 lab.ProxyLab/Charge
```

Sau đó gửi lại **cùng request_id** và cùng payload:

```bash
grpcurl -plaintext -import-path . -proto lab.proto \
  -d '{"request_id":"order-42","amount_minor_units":"12500"}' \
  127.0.0.1:15000 lab.ProxyLab/Charge
```

Ở lab hiện tại, backend tăng bộ đếm mỗi lần nhận RPC. Nếu hai request được gửi tới hai backend khác nhau, mỗi process có bộ đếm riêng. Quan sát log để thấy **một request ID không tự động ngăn side effect trùng**.

Đây là hai lần gọi chủ động để minh họa, không phải Nginx tự retry. Hãy phân biệt thử lại thủ công của client với retry tự động do proxy/client runtime thực hiện.

### 11.10. Thử backend không khả dụng

Dừng backend B rồi tiếp tục gọi `GetBackend` qua Nginx. Quan sát Nginx có thể tiếp tục dùng peer còn lại và ghi nhận lỗi peer trong error log. Khởi động lại backend B và theo dõi khi peer được xem là khả dụng trở lại theo cơ chế passive failure.

Kết quả phụ thuộc thời điểm request, số lỗi, `max_fails`/`fail_timeout` và cách upstream xử lý peer. Lab không chứng minh được mọi trường hợp retry sau khi backend đã commit nghiệp vụ; phần đó cần kiểm thử riêng ở tầng ứng dụng.

## 12. Thiết kế idempotency cho RPC có side effect

### 12.1. Xác định method nào có thể lặp

| Ví dụ method | Tác động | Retry |
| --- | --- | --- |
| `GetAccount` | Đọc trạng thái | Thường an toàn nếu không có side effect |
| `ListOrders` | Đọc danh sách | Thường an toàn, nhưng dữ liệu có thể thay đổi giữa attempts |
| `CreateOrder` | Tạo đơn hàng | Cần idempotency key/deduplication |
| `ChargeCard` | Gọi thanh toán | Cần idempotency xuyên tới payment provider |
| `SendEmail` | Gửi thông báo | Có thể gửi trùng; cần dedupe/outbox |
| `ReserveInventory` | Giữ tồn kho | Cần transaction/idempotency |
| `WatchEvents` | Stream dài | Reconnect bằng cursor/sequence, không replay mù |

Tính idempotent phụ thuộc semantics nghiệp vụ, không phụ thuộc method có tên `Get` hay `Create`. Một method đọc cũng có thể ghi audit/consume offset; phải hiểu side effect thật.

### 12.2. Phạm vi của idempotency key

Một key tốt cần:

- Được tạo một lần cho một ý định nghiệp vụ.
- Được giữ nguyên qua mọi retry của ý định đó.
- Có phạm vi theo principal/tenant và RPC method.
- Được ràng buộc với hash payload đã chuẩn hóa.
- Có TTL/retention đủ dài so với cửa sổ retry và thời gian client có thể gửi lại.
- Lưu trạng thái và kết quả để retry nhận được cùng kết quả.

Nếu key đã tồn tại nhưng payload khác, server nên trả conflict/status phù hợp. Không được trả lại kết quả của một request khác chỉ vì key trùng.

### 12.3. Xử lý request đang chạy

Hai attempt cùng key có thể đến hai backend gần như đồng thời. Backend cần cơ chế atomic claim:

1. Tạo record với unique key.
2. Một attempt thắng quyền xử lý; attempt còn lại đọc trạng thái IN_PROGRESS.
3. Attempt sau có thể chờ, trả status retryable hoặc trả kết quả đã lưu khi hoàn tất.
4. Nếu worker chết, lease/recovery policy quyết định cách tiếp tục mà không nhân side effect.
5. Kết quả được commit cùng trạng thái nghiệp vụ hoặc có outbox/transaction tương ứng.

Không dùng bộ nhớ process-local làm deduplication nếu nhiều replica. Cả backend A và B phải nhìn thấy cùng một store/unique constraint.

### 12.4. Side effect ngoài database

Nếu server gọi payment provider, email provider hoặc hệ thống khác, một DB transaction cục bộ không thể tự atomically commit cả hai hệ thống.

Các lựa chọn:

- Truyền idempotency key tới provider nếu provider hỗ trợ.
- Ghi outbox trong transaction rồi worker gửi theo cơ chế retry idempotent.
- Dùng workflow/state machine có trạng thái và reconciliation.
- Ghi nhận kết quả provider để tra cứu sau timeout thay vì gửi lệnh mới ngay lập tức.

Không hứa “exactly once” chỉ vì RPC client có retry policy.

## 13. Deadline, cancellation và retry budget

### 13.1. Một deadline chung cho toàn bộ RPC

Nếu client đặt deadline 4 giây, mọi attempt và backoff phải nằm trong 4 giây đó. Mỗi lần thử không được tự cấp thêm 4 giây mới.

Nên dành một phần ngân sách cho:

- DNS/connect/TLS.
- Attempt đầu tiên.
- Backoff.
- Attempt tiếp theo.
- Trả kết quả cho caller.

Nếu deadline còn quá ít để một attempt có cơ hội thành công, ngừng retry. Server cũng cần kiểm tra deadline còn lại trước khi bắt đầu dependency đắt tiền.

### 13.2. Cancellation không hoàn tác side effect

Khi client hủy RPC, server nhận cancellation nếu framework và transport truyền được tín hiệu. Nhưng cancellation không phải rollback:

- DB transaction có thể đã commit.
- Message đã được publish có thể không thu hồi được.
- Payment provider có thể đã chấp nhận lệnh.
- Worker có thể đã bắt đầu tác vụ nền.

Server cần kiểm tra cancellation giữa các bước và định nghĩa rõ điểm commit. Với side effect đã commit, lần gọi sau phải tra idempotency record hoặc trạng thái nghiệp vụ.

### 13.3. Chỉ retry lỗi phù hợp

Một policy retry nên xác định:

- Status nào có thể retry.
- Số attempts tối đa.
- Deadline tổng và backoff.
- Có jitter hay không.
- Method có idempotent không.
- Server có trả pushback/retry delay không.
- Khi nào dừng retry để tránh overload.

Không retry vô hạn `UNAVAILABLE` trong lúc hệ thống đang quá tải. Retry làm tăng lượng request đúng lúc backend có ít năng lực nhất.

## 14. Streaming RPC và graceful shutdown

### 14.1. Không chuyển stream đang mở sang peer mới

Với server-streaming và bidirectional streaming, nếu backend bị loại khỏi upstream group, những stream đang chạy vẫn gắn với kết nối đã thiết lập cho tới khi kết thúc hoặc lỗi. Thay đổi upstream group chủ yếu ảnh hưởng request mới.

Client nên hỗ trợ:

- Reconnect với backoff/jitter.
- Cursor hoặc sequence number.
- Deduplicate event đã xử lý.
- Deadline và cancellation rõ ràng.
- Xử lý trường hợp stream kết thúc không sạch.

### 14.2. Drain backend khi deploy

Quy trình gợi ý:

1. Đánh dấu instance không nhận RPC mới.
2. Đợi discovery/load balancer cập nhật.
3. Gửi tín hiệu drain/GOAWAY nếu stack hỗ trợ.
4. Chờ RPC ngắn hoàn tất.
5. Cho stream dài kết thúc theo grace period hoặc yêu cầu reconnect.
6. Đóng server sau khi hết thời gian cho phép.
7. Theo dõi lỗi reconnect và RPC bị mất.

Nginx reload graceful không có nghĩa mọi gRPC stream sẽ tự di chuyển sang worker/backend mới. Nên kiểm thử hành vi shutdown thực tế của phiên bản Nginx, client library và backend server.

## 15. Logging và quan sát retry

Cần phân biệt một logical RPC với nhiều attempts. Các trường nên có:

- Trace ID và request ID của logical call.
- Idempotency key (được che/mã hóa nếu nhạy cảm).
- Tên service/method.
- Backend/peer được chọn.
- Attempt number và retry reason.
- gRPC status, HTTP status và thời gian.
- Deadline còn lại khi attempt bắt đầu.
- Kết quả side effect hoặc trạng thái idempotency.

Ví dụ log cấu trúc:

```json
{
  "trace_id": "trace-abc",
  "rpc_method": "lab.ProxyLab/Charge",
  "attempt": 2,
  "upstream": "backend-B",
  "grpc_status": "UNAVAILABLE",
  "elapsed_ms": 1200,
  "deadline_remaining_ms": 1800,
  "idempotency_key": "key-opaque"
}
```

Đây là schema minh họa. Không ghi access token, private metadata, payment details hoặc payload nhạy cảm vào log. Idempotency key có thể là dữ liệu cần bảo vệ; log nên dùng mã tham chiếu đã che hoặc hash theo policy.

### 15.1. Phân biệt HTTP status và gRPC status

- HTTP 200 cùng `grpc-status: 0` thường biểu thị RPC thành công.
- HTTP 200 cùng `grpc-status: 14` có thể biểu thị gRPC `UNAVAILABLE`.
- HTTP 502/504 từ Nginx có thể phản ánh lỗi proxy/upstream trước khi có gRPC response hợp lệ.
- Không kết luận RPC thành công chỉ từ HTTP status 200; phải đọc gRPC trailers/status.

### 15.2. Các chỉ số nên theo dõi

| Metric | Dùng để phát hiện |
| --- | --- |
| RPC requests theo service/method | Lưu lượng và thay đổi traffic |
| RPC latency p50/p95/p99 | Độ trễ và tail latency |
| gRPC status distribution | Lỗi ứng dụng và lỗi tạm thời |
| Attempts per logical RPC | Retry amplification |
| Upstream peer distribution | Mất cân bằng hoặc peer lỗi |
| Active RPC/stream count | Backend bị giữ bởi stream dài |
| Deadline exceeded/cancelled | Deadline quá ngắn hoặc downstream chậm |
| Duplicate idempotency hits | Client/proxy retry và request lặp |
| In-progress idempotency records | Tác vụ treo hoặc recovery chậm |
| Backend queue/CPU/DB saturation | Năng lực thật của service |

Nginx access log có thể ghi upstream address/status/time tùy cấu hình và phiên bản. Log phía gRPC application vẫn cần thiết để quan sát gRPC status trong trailers và nghiệp vụ đã commit hay chưa.

## 16. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| `502 Bad Gateway` | Backend không nghe, protocol/TLS sai hoặc kết nối bị reset | `ss -lntp`, error log, `grpc_pass` |
| `504 Gateway Timeout` | Upstream không phản hồi trong khoảng timeout | `grpc_read_timeout`, backend latency và deadline |
| HTTP 200 nhưng RPC lỗi | gRPC status khác 0 trong trailers | grpcurl verbose, client status, app log |
| Tất cả RPC vào một peer | Một peer còn hoạt động, thuật toán/sticky key hoặc test quá ít | Upstream config, peer status, log backend |
| Retry không xảy ra | Lỗi xảy ra sau khi response bắt đầu, không thuộc điều kiện retry hoặc đã hết budget | `grpc_next_upstream`, tries, timeout và error log |
| RPC Charge bị tính hai lần | Retry sau side effect, thiếu idempotency | Audit DB/provider, idempotency store |
| Stream bị ngắt khi deploy | Backend bị shutdown khi stream còn mở | Drain, grace period, client reconnect |
| Backend quá tải dù có nhiều replica | Retry amplification, key hotspot hoặc phân phối không phản ánh tải | Attempts, peer distribution, queue depth |
| Client báo DEADLINE_EXCEEDED nhưng DB đã ghi | Server commit sau khi client deadline hết | Tra trạng thái bằng idempotency key |
| Gọi lại cùng key vẫn tạo hai kết quả | Deduplication process-local hoặc không atomic | Shared store, unique constraint, transaction |

### 16.1. Quy trình chẩn đoán

1. Xác định logical RPC, service/method và trace ID.
2. Xem client deadline, số attempts và status cuối.
3. Xem Nginx upstream peer, retry reason, HTTP status và timing.
4. Kiểm tra backend log để biết request đã tới handler chưa.
5. Tra idempotency record hoặc trạng thái nghiệp vụ trước khi gọi lại RPC có side effect.
6. Kiểm tra peer health, queue, CPU, DB và stream count.
7. Nếu lỗi khi deploy, kiểm tra readiness, drain và reconnect behavior.

Khi client thấy timeout, **không lập tức gửi lại lệnh thanh toán/tạo đơn bằng key mới**. Trước tiên tra trạng thái theo key cũ hoặc gọi RPC kiểm tra trạng thái nghiệp vụ.

## 17. Bài tập thực hành

### Bài 1 — So sánh thuật toán

Dùng lab hai backend và thử lần lượt round robin, `least_conn`, `ip_hash` và `hash ... consistent`. Ghi backend nhận từng RPC, thay đổi số peer và giải thích tác động tới phân phối.

### Bài 2 — Mô phỏng peer lỗi

Dừng backend B, tiếp tục gọi RPC qua Nginx, quan sát error log và phân phối request. Khởi động lại backend và theo dõi khi peer trở lại pool.

### Bài 3 — Gọi lặp Charge

Gọi `Charge` hai lần với cùng `request_id` và quan sát bộ đếm ở hai backend. Giải thích vì sao request ID không tự deduplicate side effect.

### Bài 4 — Thiết kế idempotency

Mở rộng proto thêm `idempotency_key`. Thiết kế shared store với unique key theo principal/method/key, payload hash, trạng thái IN_PROGRESS/COMPLETED và response đã lưu. Đảm bảo hai backend nhận đồng thời cùng key chỉ tạo một side effect.

### Bài 5 — Thử lỗi sau commit

Mô phỏng backend ghi dữ liệu xong nhưng đóng kết nối trước khi trả response. Cho client nhận UNAVAILABLE hoặc DEADLINE_EXCEEDED. Tra trạng thái theo idempotency key và chứng minh lần retry trả kết quả cũ thay vì thực hiện side effect lần nữa.

### Bài 6 — Phân biệt HTTP và gRPC status

Dùng một backend trả HTTP 200 nhưng gRPC status `UNAVAILABLE`. So sánh với backend không nghe cổng khiến Nginx trả 502. Giải thích vì sao hai trường hợp cần xử lý khác nhau và Nginx retry không tự hiểu mọi gRPC trailers.

### Bài 7 — Retry budget

Cho client tối đa 3 attempts, Nginx tối đa 2 peer attempts và app tối đa 3 lần gọi dependency. Tính số lần gọi tối đa theo giả định tất cả retry lồng nhau. Thiết kế lại để chỉ một tầng sở hữu retry cho từng lỗi.

### Bài 8 — Streaming và deploy

Tạo server-streaming RPC kéo dài, dừng backend trong lúc stream đang chạy và quan sát client. Thiết kế cursor/sequence, reconnect và deduplication để tiếp tục mà không mất hoặc xử lý lặp event.

### Tiêu chí nghiệm thu

- Cấu hình được HTTP/2 listener và `grpc_pass` tới upstream group.
- Giải thích được round robin, `least_conn`, `ip_hash` và consistent hash.
- Phân biệt L4 connection balancing với lựa chọn peer cho từng RPC.
- Hiểu retry ở Nginx và retry ở gRPC client là hai tầng khác nhau.
- Phân biệt HTTP status với gRPC status trong trailers.
- Không giả định mọi `UNAVAILABLE` hoặc `DEADLINE_EXCEEDED` đều có thể retry an toàn.
- Thiết kế idempotency key và deduplication dùng chung giữa các replica.
- Giải thích stream đang mở không tự chuyển backend và cần drain/reconnect.
- Đọc được log/metric để tìm retry amplification và duplicate side effect.

## 18. Tài liệu tham khảo chính thức

- [NGINX gRPC Module](https://nginx.org/en/docs/http/ngx_http_grpc_module.html): `grpc_pass`, timeout, retry và TLS tới upstream.
- [NGINX Upstream Module](https://nginx.org/en/docs/http/ngx_http_upstream_module.html): round robin, `least_conn`, `ip_hash`, hash, peer failure.
- [gRPC Core Concepts](https://grpc.io/docs/what-is-grpc/core-concepts/): unary, streaming, deadline, cancellation và status.
- [gRPC Retry](https://grpc.io/docs/guides/retry/): retry policy, attempts, backoff và commitment.
- [gRPC Deadlines](https://grpc.io/docs/guides/deadlines/): deadline propagation và giới hạn thời gian RPC.
- [gRPC Health Checking](https://grpc.io/docs/guides/health-checking/): health checking protocol cho service.
- [gRPC Protocol](https://github.com/grpc/grpc/blob/master/doc/PROTOCOL-HTTP2.md): mapping gRPC lên HTTP/2 và trailers.
- [grpcurl](https://github.com/fullstorydev/grpcurl): công cụ gọi và kiểm tra dịch vụ gRPC.
- [Node gRPC JavaScript](https://github.com/grpc/grpc-node): thư viện `@grpc/grpc-js`.
