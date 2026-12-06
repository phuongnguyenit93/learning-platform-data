# Vận hành WebSocket, SSE và gRPC qua reverse proxy

## 1. Mục tiêu và bối cảnh thực hành

Một Nginx reverse proxy có thể đứng trước nhiều backend và chuyển tiếp các giao thức ứng dụng khác nhau. WebSocket duy trì một kết nối hai chiều sau HTTP Upgrade; Server-Sent Events (SSE) gửi luồng sự kiện một chiều từ server tới client; gRPC dùng HTTP/2, protobuf và trailers để thực hiện RPC.

Ba giao thức này có vòng đời kết nối và cách truyền dữ liệu khác nhau. Cấu hình proxy HTTP thông thường có thể chưa đủ:

- WebSocket cần chuyển tiếp Upgrade và Connection headers, dùng HTTP/1.1 tới upstream và đặt timeout phù hợp với kết nối dài.
- SSE cần chuyển tiếp response theo luồng, tắt response buffering và đảm bảo backend flush từng event.
- gRPC cần HTTP/2 ở phía client và directive grpc_pass để Nginx chuyển RPC tới gRPC backend.

Bài thực hành dựng một lab gồm ba backend độc lập và một Nginx reverse proxy. Bạn sẽ gửi WebSocket echo, nhận SSE events và gọi gRPC unary/server-streaming qua Nginx. Lab dùng HTTP cục bộ cho WebSocket/SSE và TLS + HTTP/2 cho gRPC để thể hiện các yêu cầu protocol rõ ràng.

Bài học thuộc chương **Bài thực hành** của mô-đun **NETWORK_PROXY_NGINX**. Mô-đun thực hành cấu hình Nginx làm web server và reverse proxy với virtual host, location, upstream, cân bằng tải và TLS/HTTPS; nội dung mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước các backend.

### Kết quả cần đạt

Sau khi hoàn thành, bạn có thể:

1. Mô tả đường đi request và giao thức giữa client, Nginx và backend.
2. Cấu hình WebSocket proxy với Upgrade, Connection và HTTP/1.1.
3. Giữ SSE response được gửi từng event bằng cách tắt proxy buffering.
4. Cấu hình TLS/HTTP/2 listener và grpc_pass cho gRPC.
5. Kiểm thử WebSocket, SSE, gRPC unary và server-streaming bằng client phù hợp.
6. Phân biệt lỗi handshake, timeout, buffering, TLS và gRPC status.
7. Đọc access/error log để xác định vấn đề ở Nginx hay upstream.
8. Áp dụng các nguyên tắc bảo mật và vận hành cho kết nối dài.

## 2. Kiến trúc lab

~~~text
                         Client tools
              +--------------+--------------+
              |              |              |
            wscat           curl          grpcurl
              |              |              |
           ws://          http://         https://
              |              |              |
              +--------------+--------------+
                             |
                    Nginx reverse proxy
                    127.0.0.1:18080
                    127.0.0.1:18443
                             |
             +---------------+---------------+
             |               |               |
          /ws/            /events       /demo.Greeter/
             |               |               |
        WebSocket             SSE          gRPC HTTP/2
        backend:9001      backend:9002    backend:9003
~~~

Các tuyến trong lab:

| Client URL | Protocol phía client | Nginx directive | Backend |
| --- | --- | --- | --- |
| ws://127.0.0.1:18080/ws/ | HTTP/1.1 Upgrade rồi WebSocket | proxy_pass | websocket:9001 |
| http://127.0.0.1:18080/events | HTTP streaming | proxy_pass, proxy_buffering off | sse:9002 |
| https://localhost:18443/demo.Greeter/SayHello | TLS + HTTP/2 + gRPC | grpc_pass | grpc:9003 |
| https://localhost:18443/demo.Greeter/WatchEvents | TLS + HTTP/2 + gRPC streaming | grpc_pass | grpc:9003 |

Nginx và ba backend cùng nằm trong một Docker Compose network. Chỉ Nginx publish port ra loopback host; backend ports không publish trực tiếp. Cách này giúp kiểm tra request thực sự đi qua reverse proxy.

## 3. Khác biệt giữa WebSocket, SSE và gRPC

| Đặc điểm | WebSocket | SSE | gRPC |
| --- | --- | --- | --- |
| Hướng truyền | Hai chiều | Server tới client | Unary hoặc streaming hai chiều tùy RPC |
| Transport thường dùng | TCP qua HTTP Upgrade; WebSocket frames sau handshake | HTTP response stream | HTTP/2 |
| Data format | Text hoặc binary frames | UTF-8 text theo event stream format | Protobuf hoặc codec tương ứng |
| Kết nối | Duy trì lâu | Duy trì lâu | Mỗi RPC dùng HTTP/2 stream |
| Nginx proxy | proxy_pass | proxy_pass | grpc_pass |
| Cấu hình nổi bật | Upgrade/Connection, proxy_http_version 1.1 | proxy_buffering off, timeout và flush | HTTP/2, grpc_pass, grpc timeouts |
| Client kiểm thử | wscat, websocat | curl -N, browser EventSource | grpcurl, generated client |

### 3.1. WebSocket handshake

Client bắt đầu bằng HTTP/1.1 request có các headers như:

~~~http
GET /ws/ HTTP/1.1
Host: localhost
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Version: 13
Sec-WebSocket-Key: ...
~~~

Nếu handshake hợp lệ, server trả status 101 Switching Protocols và kết nối chuyển sang WebSocket frames. Từ đó, client và server có thể gửi dữ liệu hai chiều trên cùng kết nối.

Các headers Upgrade và Connection là hop-by-hop headers. Reverse proxy phải thiết lập lại chúng khi chuyển request tới upstream; không nên giả định chúng tự được chuyển tiếp như header thông thường.

### 3.2. SSE event stream

SSE dùng HTTP response có Content-Type text/event-stream. Mỗi event có thể có dạng:

~~~text
id: 17
event: update
data: {"state":"ready"}

~~~

Một dòng trống kết thúc event. Dòng bắt đầu bằng dấu hai chấm là comment và có thể dùng làm heartbeat. Client browser thường tiêu thụ SSE bằng EventSource; curl có thể hiển thị stream để kiểm tra thủ công.

SSE là luồng một chiều từ server tới client. Nếu ứng dụng cần client gửi dữ liệu ngược lại, dùng một HTTP endpoint riêng hoặc giao thức hai chiều như WebSocket/gRPC streaming.

### 3.3. gRPC và HTTP/2

gRPC ánh xạ RPC method thành HTTP/2 stream. Request path thường có dạng:

~~~text
/package.Service/Method
~~~

Payload thường là protobuf framing; response có thể kết thúc bằng grpc-status trong HTTP/2 trailers. Vì vậy, HTTP status 200 không đồng nghĩa RPC thành công: cần đọc gRPC status và message bằng grpcurl hoặc client gRPC.

Nginx dùng grpc_pass để chuyển tiếp request tới upstream gRPC. Directive proxy_pass dành cho HTTP proxy thông thường không thay thế grpc_pass cho gRPC service.

## 4. Chuẩn bị môi trường

Cần có:

- Docker Engine và Docker Compose plugin.
- OpenSSL để tạo certificate lab.
- wscat hoặc websocat để kiểm tra WebSocket.
- curl để kiểm tra SSE.
- grpcurl để kiểm tra gRPC.

Nếu chưa có wscat và đang dùng Node.js, cài bằng npm install -g wscat. grpcurl có binary phát hành sẵn hoặc có thể cài bằng Go theo hướng dẫn chính thức được liên kết ở cuối bài. Không cần cài Python trên host vì các backend Python chạy trong container.

Kiểm tra công cụ:

~~~bash
docker --version
docker compose version
openssl version
curl --version
python3 --version
~~~

Kiểm tra grpcurl và wscat nếu đã cài:

~~~bash
grpcurl -version
wscat --help
~~~

Trên Windows PowerShell 5.1, lệnh curl có thể là alias; dùng curl.exe để gọi binary curl. Các lệnh mkdir/cat trong bài dùng shell kiểu POSIX, có thể chạy trong WSL hoặc Git Bash. Khi tạo file bằng editor, lưu UTF-8 không BOM. Windows PowerShell 5.1, Set-Content -Encoding utf8 ghi BOM; nếu dùng here-string, chọn encoding không BOM qua .NET hoặc dùng PowerShell 7.

## 5. Tạo cấu trúc thư mục

Từ thư mục làm việc mới:

~~~bash
mkdir -p nginx-stream-lab/app/proto nginx-stream-lab/certs
cd nginx-stream-lab
~~~

Cấu trúc cuối cùng:

~~~text
nginx-stream-lab/
├── compose.yaml
├── nginx.conf
├── certs/
│   ├── lab.crt
│   └── lab.key
└── app/
    ├── Dockerfile
    ├── requirements.txt
    ├── ws_server.py
    ├── sse_server.py
    ├── grpc_server.py
    └── proto/
        └── greeter.proto
~~~

Các file trong lab chỉ phục vụ học tập, không chứa dữ liệu hoặc credential production.

## 6. Tạo các backend

### 6.1. Dockerfile dùng chung

Tạo app/Dockerfile:

~~~dockerfile
FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

COPY . /app

ENV PYTHONUNBUFFERED=1
~~~

### 6.2. Khai báo dependencies

Tạo app/requirements.txt:

~~~text
websockets==14.2
grpcio==1.68.1
grpcio-tools==1.68.1
~~~

Compose sẽ build cùng image cho ba backend. Việc pin version giúp lab tái lập kết quả giữa các lần chạy; khi cập nhật dependency, cần kiểm tra tương thích giữa grpcio và grpcio-tools.

### 6.3. WebSocket echo server

Tạo app/ws_server.py:

~~~python
import asyncio
from websockets.asyncio.server import serve


async def echo(websocket):
    async for message in websocket:
        await websocket.send(f"echo: {message}")


async def main():
    async with serve(echo, "0.0.0.0", 9001):
        print("WebSocket server listening on :9001", flush=True)
        await asyncio.Future()


asyncio.run(main())
~~~

Server nhận từng WebSocket message rồi gửi lại nội dung có tiền tố echo. Thư viện websockets gửi ping định kỳ theo cấu hình mặc định để phát hiện kết nối chết; ping/pong cũng giúp duy trì hoạt động trên các proxy có timeout inactivity.

### 6.4. SSE server

Tạo app/sse_server.py:

~~~python
from http.server import BaseHTTPRequestHandler, HTTPServer
import time


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def do_GET(self):
        if self.path != "/events":
            self.send_error(404)
            return

        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("X-Accel-Buffering", "no")
        self.send_header("Transfer-Encoding", "chunked")
        self.end_headers()

        try:
            for number in range(1, 11):
                event = f"id: {number}\ndata: event-{number}\n\n".encode()
                chunk = f"{len(event):X}\r\n".encode() + event + b"\r\n"
                self.wfile.write(chunk)
                self.wfile.flush()
                time.sleep(1)

            self.wfile.write(b"0\r\n\r\n")
            self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError):
            print("SSE client disconnected", flush=True)

    def log_message(self, fmt, *args):
        print("sse:", fmt % args, flush=True)


HTTPServer(("0.0.0.0", 9002), Handler).serve_forever()
~~~

Server gửi 10 event, mỗi event cách nhau một giây. Body được chia thành HTTP/1.1 chunks và flush sau từng event để có thể quan sát streaming. Header X-Accel-Buffering: no cũng báo cho Nginx không buffer response; cấu hình location vẫn đặt proxy_buffering off một cách tường minh.

Đây là server minh họa đơn giản, xử lý tuần tự một request tại một thời điểm. Ứng dụng production cần server có concurrency phù hợp, heartbeat, reconnect semantics và quản lý subscriber.

### 6.5. Định nghĩa gRPC service

Tạo app/proto/greeter.proto:

~~~protobuf
syntax = "proto3";

package demo;

service Greeter {
  rpc SayHello (HelloRequest) returns (HelloReply);
  rpc WatchEvents (WatchRequest) returns (stream Event);
}

message HelloRequest {
  string name = 1;
}

message HelloReply {
  string message = 1;
}

message WatchRequest {
  int32 count = 1;
}

message Event {
  int32 sequence = 1;
  string message = 2;
}
~~~

Service có một unary RPC SayHello và một server-streaming RPC WatchEvents. Package name và service/method name sẽ được dùng trong request path của gRPC.

### 6.6. Ghi gRPC server

Tạo app/grpc_server.py:

~~~python
from concurrent import futures
import time
import grpc

import greeter_pb2
import greeter_pb2_grpc


class Greeter(greeter_pb2_grpc.GreeterServicer):
    def SayHello(self, request, context):
        name = request.name or "learner"
        return greeter_pb2.HelloReply(message=f"Hello, {name}!")

    def WatchEvents(self, request, context):
        count = max(0, min(request.count, 10))
        for number in range(1, count + 1):
            if not context.is_active():
                return
            yield greeter_pb2.Event(
                sequence=number,
                message=f"event-{number}"
            )
            time.sleep(1)


server = grpc.server(futures.ThreadPoolExecutor(max_workers=8))
greeter_pb2_grpc.add_GreeterServicer_to_server(Greeter(), server)
server.add_insecure_port("0.0.0.0:9003")
server.start()

print("gRPC server listening on :9003", flush=True)
server.wait_for_termination()
~~~

Backend lắng nghe plaintext HTTP/2 bên trong Docker network. TLS được kết thúc tại Nginx ở phía client; Nginx dùng grpc_pass grpc:// để proxy HTTP/2 tới backend. Trong production, có thể dùng TLS/mTLS giữa proxy và backend khi yêu cầu bảo mật nội bộ quy định.

## 7. Cấu hình Nginx reverse proxy

### 7.1. Tạo nginx.conf

Tạo file nginx.conf tại thư mục gốc lab:

~~~nginx
worker_processes auto;
pid /var/run/nginx.pid;
error_log /dev/stderr info;

events {
    worker_connections 1024;
}

http {
    map $http_upgrade $connection_upgrade {
        default upgrade;
        ''      close;
    }

    upstream websocket_backend {
        server websocket:9001;
    }

    upstream sse_backend {
        server sse:9002;
    }

    upstream grpc_backend {
        server grpc:9003;
    }

    log_format protocol_lab
        '$remote_addr [$time_local] "$request" $status '
        'upstream=$upstream_addr upstream_status=$upstream_status '
        'request_time=$request_time '
        'upstream_time=$upstream_response_time';

    access_log /dev/stdout protocol_lab;

    server {
        listen 8080;
        server_name localhost;

        location /ws/ {
            proxy_pass http://websocket_backend;
            proxy_http_version 1.1;

            proxy_set_header Host $host;
            proxy_set_header Upgrade $http_upgrade;
            proxy_set_header Connection $connection_upgrade;

            proxy_read_timeout 1h;
            proxy_send_timeout 1h;
        }

        location = /events {
            proxy_pass http://sse_backend;
            proxy_http_version 1.1;

            proxy_set_header Host $host;
            proxy_set_header Connection "";

            proxy_buffering off;
            proxy_cache off;
            gzip off;

            proxy_read_timeout 75s;
        }

        location / {
            return 404;
        }
    }

    server {
        listen 8443 ssl;
        http2 on;
        server_name localhost;

        ssl_certificate /etc/nginx/certs/lab.crt;
        ssl_certificate_key /etc/nginx/certs/lab.key;
        ssl_protocols TLSv1.2 TLSv1.3;

        location /demo.Greeter/ {
            grpc_pass grpc://grpc_backend;
            grpc_set_header Host $host;

            grpc_read_timeout 1h;
            grpc_send_timeout 1h;
        }

        location / {
            return 404;
        }
    }
}
~~~

Các phần quan trọng:

- map tạo giá trị Connection phù hợp: Upgrade khi client gửi Upgrade header, close khi không có.
- WebSocket dùng proxy_http_version 1.1 và chuyển tiếp Upgrade/Connection.
- SSE dùng proxy_buffering off để Nginx chuyển event ngay khi nhận từ upstream. proxy_cache off tránh cache stream; gzip off giúp lab dễ quan sát việc flush.
- gRPC dùng listener TLS có HTTP/2 và grpc_pass tới upstream gRPC.
- Access log ghi upstream address/status và thời gian request để hỗ trợ chẩn đoán.

Directive http2 on có từ Nginx 1.25.1. Lab dùng image Nginx 1.27 để hỗ trợ cú pháp này. Với bản Nginx cũ hơn, cú pháp thường dùng là listen 8443 ssl http2; hãy kiểm tra tài liệu đúng phiên bản và cảnh báo deprecation trước khi áp dụng.

### 7.2. Vì sao timeout khác nhau?

WebSocket giữ kết nối lâu. proxy_read_timeout là khoảng thời gian tối đa giữa hai lần đọc liên tiếp từ upstream, không phải tổng thời lượng phiên. Nếu ứng dụng không gửi dữ liệu/ping trong thời gian dài hơn timeout, Nginx có thể đóng kết nối.

SSE cũng là response dài. Backend nên gửi heartbeat comment định kỳ, ví dụ:

~~~text
: keepalive

~~~

Khoảng cách heartbeat cần ngắn hơn proxy_read_timeout và mọi idle timeout ở load balancer/CDN phía trước. SSE lab gửi event mỗi giây nên không chạm timeout.

gRPC streaming có thể kéo dài. grpc_read_timeout và grpc_send_timeout cũng kiểm soát khoảng thời gian giữa các lần đọc/ghi, không phải giới hạn tổng thời gian RPC. Client có thể đặt deadline riêng cho từng RPC.

## 8. Tạo TLS certificate cho gRPC listener

Lab dùng certificate tự ký cho hostname localhost. Tạo thư mục certs và chạy:

~~~bash
mkdir -p certs

openssl req -x509 -newkey rsa:2048 -nodes \
  -keyout certs/lab.key \
  -out certs/lab.crt \
  -days 2 \
  -subj "/CN=localhost" \
  -addext "subjectAltName=DNS:localhost,IP:127.0.0.1"
~~~

Certificate có Subject Alternative Name cho localhost và 127.0.0.1. Các lệnh grpcurl dùng địa chỉ IPv4 loopback vì Compose chỉ publish trên 127.0.0.1; tùy chọn -insecure bỏ xác minh CA trong lab tự ký. Khi kiểm tra certificate đầy đủ, có thể tin cậy lab.crt và dùng hostname/IP khớp SAN.

Nếu OpenSSL không hỗ trợ -addext, dùng cấu hình SAN qua file extension theo tài liệu phiên bản OpenSSL đang cài. Không bỏ SAN rồi kỳ vọng client xác minh hostname chỉ dựa vào Common Name.

Bảo vệ lab.key. Không commit private key hoặc dùng certificate tự ký này cho production. Production nên dùng certificate từ CA tin cậy, tự động gia hạn và quản lý quyền truy cập private key.

## 9. Tạo Docker Compose

Tạo compose.yaml ở thư mục gốc:

~~~yaml
services:
  websocket:
    build: ./app
    command: ["python", "/app/ws_server.py"]
    expose:
      - "9001"

  sse:
    build: ./app
    command: ["python", "/app/sse_server.py"]
    expose:
      - "9002"

  grpc:
    build: ./app
    command:
      - sh
      - -c
      - >-
        mkdir -p /tmp/generated &&
        python -m grpc_tools.protoc
        -I/app/proto
        --python_out=/tmp/generated
        --grpc_python_out=/tmp/generated
        /app/proto/greeter.proto &&
        PYTHONPATH=/tmp/generated python /app/grpc_server.py
    expose:
      - "9003"

  nginx:
    image: nginx:1.27-alpine
    ports:
      - "127.0.0.1:18080:8080"
      - "127.0.0.1:18443:8443"
    volumes:
      - "./nginx.conf:/etc/nginx/nginx.conf:ro"
      - "./certs:/etc/nginx/certs:ro"
    depends_on:
      - websocket
      - sse
      - grpc
~~~

Compose build cùng Dockerfile cho ba backend. Service grpc tạo Python stubs từ greeter.proto trong /tmp/generated rồi chạy server. Nginx truy cập backend bằng tên service trên mạng Compose; backend không cần publish port ra host.

depends_on chỉ điều khiển thứ tự khởi chạy container, không bảo đảm ứng dụng đã sẵn sàng nhận kết nối. Nếu test ngay sau khi up và gặp 502 hoặc UNAVAILABLE, xem log backend và thử lại khi server đã báo listening.

## 10. Khởi động và xác minh cấu hình

Tại thư mục nginx-stream-lab:

~~~bash
docker compose config
docker compose build
docker compose up -d
docker compose ps
docker compose exec nginx nginx -t
~~~

Kiểm tra log:

~~~bash
docker compose logs --tail=100 websocket sse grpc nginx
~~~

Mong đợi:

- WebSocket server listening on :9001.
- SSE server bắt đầu lắng nghe trên :9002.
- gRPC server listening on :9003.
- Nginx báo configuration file syntax is ok và test is successful.

Nếu Nginx không khởi động, xem lỗi mount certificate, tên upstream, cú pháp http2 hoặc file nginx.conf. Nếu backend không khởi động, kiểm tra pip dependencies và quá trình generate gRPC stubs.

## 11. Kiểm thử WebSocket qua Nginx

### 11.1. Kết nối bằng wscat

Trong terminal mới, chạy:

~~~bash
wscat -c ws://127.0.0.1:18080/ws/
~~~

Nếu handshake thành công, client hiển thị trạng thái connected. Nhập:

~~~text
hello nginx
~~~

Mong đợi nhận lại:

~~~text
< echo: hello nginx
~~~

Gửi thêm vài message để xác nhận kết nối hai chiều. Thoát bằng Ctrl+C hoặc lệnh quit của client.

Nếu dùng websocat:

~~~bash
websocat ws://127.0.0.1:18080/ws/
~~~

Gõ một dòng và quan sát response echo.

### 11.2. Xác nhận handshake

Handshake thành công có response status 101 Switching Protocols. Dùng verbose output của wscat/websocat hoặc browser developer tools để xem request/response headers.

Kiểm tra các headers quan trọng:

- Request có Upgrade: websocket.
- Request có Connection: Upgrade.
- Response có status 101.
- Sec-WebSocket-Accept được server trả về hợp lệ.

Nếu Nginx trả 400, 404 hoặc 502, xem log Nginx và backend. Một HTTP 200 thông thường không phải WebSocket handshake thành công.

### 11.3. Kiểm tra timeout và ping/pong

Giữ kết nối mở lâu hơn một phút. WebSocket server dùng ping/pong mặc định của thư viện để giữ kết nối có hoạt động. Nếu client hoặc proxy vẫn đóng kết nối, kiểm tra proxy_read_timeout, proxy_send_timeout, ping interval/timeout của ứng dụng, idle timeout của load balancer/CDN và firewall/NAT connection tracking.

Không đặt timeout vô hạn theo phản xạ. Chọn timeout theo heartbeat, yêu cầu session và giới hạn tài nguyên.

## 12. Kiểm thử SSE qua Nginx

### 12.1. Nhận event stream bằng curl

Chạy:

~~~bash
curl -i -N --max-time 15 http://127.0.0.1:18080/events
~~~

Tùy chọn -N tắt buffering output ở phía curl để event hiện ra ngay khi nhận. Mong đợi response có:

~~~http
HTTP/1.1 200 OK
Content-Type: text/event-stream; charset=utf-8
Cache-Control: no-cache
~~~

Sau đó các event lần lượt xuất hiện, ví dụ:

~~~text
id: 1
data: event-1

id: 2
data: event-2

id: 3
data: event-3

~~~

Lab gửi 10 event cách nhau khoảng một giây rồi đóng response. Không cần thêm -L vì endpoint không redirect.

### 12.2. Phân biệt streaming và response bị buffer

Quan sát thời gian hiển thị. Nếu 10 event chỉ xuất hiện cùng lúc sau khoảng 10 giây, có thể một lớp đang buffer response. Kiểm tra Nginx location có proxy_buffering off, backend flush sau từng event, backend trả Content-Type text/event-stream, response không bị cache, gzip/compression hoặc CDN có buffering và client có tắt output buffering bằng curl -N.

Nginx có thể buffer ở các location khác nhau; hãy xác nhận request thực sự đi qua location = /events. Header X-Accel-Buffering: no từ upstream có thể yêu cầu Nginx tắt buffering, nhưng cấu hình explicit ở location làm behavior dễ kiểm soát hơn.

### 12.3. Heartbeat và reconnect

SSE client browser tự quản lý reconnect khi kết nối đóng, có thể dùng trường retry để gợi ý thời gian chờ. Backend production nên phát heartbeat comment để giữ kết nối qua các idle timeout và hỗ trợ event ID để client có thể gửi Last-Event-ID khi reconnect.

Nginx proxy_read_timeout được tính theo khoảng thời gian không nhận dữ liệu từ upstream. Nếu backend im lặng lâu hơn timeout, Nginx có thể đóng response. Đặt heartbeat interval ngắn hơn timeout ở mọi lớp proxy trên đường đi.

## 13. Kiểm thử gRPC qua TLS và HTTP/2

### 13.1. Xác nhận TLS ALPN thương lượng HTTP/2

Chạy:

~~~bash
openssl s_client \
  -connect 127.0.0.1:18443 \
  -servername localhost \
  -alpn h2
~~~

Trong output, tìm negotiated ALPN protocol là h2. Nếu không có ALPN h2, kiểm tra listener, phiên bản Nginx, TLS configuration và client OpenSSL.

### 13.2. Gọi unary RPC

Từ thư mục gốc nginx-stream-lab:

~~~bash
grpcurl -insecure \
  -proto app/proto/greeter.proto \
  -d '{"name":"Nginx"}' \
  127.0.0.1:18443 \
  demo.Greeter/SayHello
~~~

Mong đợi JSON response:

~~~json
{
  "message": "Hello, Nginx!"
}
~~~

grpcurl đọc file proto để biết service schema, gửi RPC qua TLS/HTTP2 và hiển thị protobuf response dưới dạng JSON. Tùy chọn -insecure chỉ bỏ xác minh certificate trong lab tự ký; nó vẫn sử dụng TLS. Không dùng tùy chọn này trong production.

### 13.3. Gọi server-streaming RPC

~~~bash
grpcurl -insecure \
  -proto app/proto/greeter.proto \
  -d '{"count":3}' \
  127.0.0.1:18443 \
  demo.Greeter/WatchEvents
~~~

Mong đợi ba message response lần lượt có sequence 1, 2, 3 và message event-1, event-2, event-3. Mỗi message được nhận cách nhau khoảng một giây.

Đây là server-streaming RPC: client gửi một request rồi nhận nhiều response messages trên cùng RPC stream. Với bidirectional streaming, cả client và server đều có thể gửi nhiều message; cần định nghĩa RPC stream hai chiều trong proto và kiểm thử bằng client hỗ trợ tương ứng.

### 13.4. HTTP status và gRPC status

Không đánh giá RPC chỉ bằng HTTP status. Một số lỗi gRPC được biểu diễn trong grpc-status và grpc-message trailers, trong khi HTTP status có thể vẫn là 200. Dùng grpcurl để xem mã RPC như OK, INVALID_ARGUMENT, UNAVAILABLE hoặc DEADLINE_EXCEEDED.

Nếu grpcurl báo Unavailable, kiểm tra Nginx có kết nối được backend và backend có lắng nghe đúng port không. Nếu báo DeadlineExceeded, xem client deadline, grpc_read_timeout, backend processing và network latency.

## 14. Quan sát log và xác định lỗi ở lớp nào

### 14.1. Đọc log theo service

~~~bash
docker compose logs --tail=200 nginx
docker compose logs --tail=100 websocket
docker compose logs --tail=100 sse
docker compose logs --tail=100 grpc
~~~

Access log của Nginx có status, upstream address, upstream status, request_time và upstream_response_time. Với kết nối dài, log thường chỉ được ghi khi request/connection kết thúc; đừng kết luận log bị mất khi WebSocket/SSE vẫn đang mở.

### 14.2. Kiểm tra cấu hình đã nạp

~~~bash
docker compose exec nginx nginx -T
docker compose exec nginx nginx -t
~~~

Tìm các directive proxy_http_version, proxy_set_header Upgrade, proxy_set_header Connection, proxy_buffering, proxy_read_timeout, grpc_pass, grpc_read_timeout và http2.

Nếu file trên host đã thay đổi nhưng container chưa mount đúng hoặc chưa reload, Nginx vẫn có thể dùng cấu hình cũ. Sau khi sửa, kiểm tra syntax rồi reload:

~~~bash
docker compose exec nginx nginx -t
docker compose exec nginx nginx -s reload
~~~

## 15. Yêu cầu khi vận hành production

### 15.1. TLS và trust boundary

Lab dùng ws:// và http:// trên loopback để đơn giản hóa việc quan sát handshake/streaming. Production cần dùng WSS và HTTPS để bảo vệ dữ liệu, cookie, token và metadata trên đường truyền. Với gRPC, dùng TLS ở listener công khai; cân nhắc mTLS giữa Nginx và backend nếu yêu cầu xác thực hai chiều.

Không dùng certificate tự ký của lab trong môi trường thật. Quản lý private key, gia hạn certificate và cấu hình TLS protocol/cipher theo policy của tổ chức.

Nếu WebSocket/SSE chạy qua TLS, đặt các location tương ứng trong HTTPS server block và dùng URL wss:// hoặc https:// ở client. WebSocket handshake HTTP/1.1 vẫn cần Upgrade/Connection headers ở upstream.

### 15.2. Authentication, authorization và Origin

- Xác thực client trước khi chấp nhận WebSocket upgrade.
- Kiểm tra Origin theo allowlist khi ứng dụng chạy trong browser; Origin không thay thế authentication.
- Không đặt bearer token trong query string nếu có lựa chọn header/cookie an toàn hơn vì URL có thể xuất hiện trong log.
- Kiểm tra quyền cho từng channel/topic và từng gRPC method.
- Với SSE, bảo vệ stream riêng tư khỏi cache dùng chung và kiểm soát quyền truy cập khi reconnect.

### 15.3. Kiểm soát tài nguyên

Kết nối dài có thể giữ worker, socket và backend resources trong thời gian dài. Cần:

- Giới hạn số connection đồng thời theo user/IP/tenant khi phù hợp.
- Đặt timeout inactivity và heartbeat nhất quán giữa client, Nginx, load balancer và backend.
- Giới hạn kích thước message/frame ở ứng dụng.
- Áp dụng rate limit cho handshake và các HTTP control endpoints.
- Đặt deadline cho gRPC RPC và giới hạn stream duration theo nghiệp vụ.
- Có backpressure, queue limit và policy khi subscriber/backend chậm.

Rate limit HTTP request không tự giới hạn số message WebSocket sau khi handshake đã hoàn tất. Việc kiểm soát frame/message rate cần được thực hiện trong ứng dụng hoặc gateway có hỗ trợ.

### 15.4. Logging và observability

Không ghi payload nhạy cảm, cookie, authorization token hoặc toàn bộ gRPC metadata vào access log. Nên ghi request ID, route, status, upstream, duration, close reason nếu ứng dụng cung cấp và số lượng message/bytes ở metric phù hợp.

Với kết nối dài, log request thường xuất hiện khi stream/session đóng. Kết hợp metrics đang hoạt động để theo dõi:

- Active WebSocket connections và thời lượng session.
- SSE subscribers, reconnects, events sent và disconnects.
- gRPC calls theo method, status, latency và stream duration.
- Upstream connection errors, timeout và Nginx 5xx.
- Memory, file descriptors và worker_connections.

### 15.5. Các lớp proxy trung gian

Nếu Nginx đứng sau CDN hoặc load balancer, xác minh lớp đó hỗ trợ WebSocket, streaming response và HTTP/2/gRPC. Kiểm tra idle timeout, response buffering, maximum connection duration, TLS termination và forwarded headers tại từng hop.

Một cấu hình đúng ở Nginx vẫn có thể bị phá vỡ bởi CDN buffer SSE, load balancer đóng WebSocket sớm hoặc gateway không hỗ trợ HTTP/2 gRPC.

## 16. Bài tập mở rộng

1. **Thay đổi WebSocket path:** chuyển route public từ /ws/ sang /socket/ và xác nhận backend vẫn nhận đúng request path. Kiểm tra behavior khi proxy_pass có và không có URI suffix.
2. **Thử nghiệm heartbeat:** thay đổi ping interval của WebSocket backend và proxy_read_timeout. Ghi lại thời điểm kết nối bị đóng khi không có traffic.
3. **SSE heartbeat:** thêm comment heartbeat mỗi 10 giây và tăng proxy_read_timeout. Dùng curl -N để xác nhận comment xuất hiện đều.
4. **SSE reconnect:** thêm event ID và hỗ trợ Last-Event-ID ở backend; ngắt client rồi kết nối lại để xác nhận event tiếp tục theo cursor.
5. **gRPC deadline:** gọi WatchEvents với deadline ngắn hơn thời gian stream. Quan sát DEADLINE_EXCEEDED và backend xử lý cancellation.
6. **gRPC error mapping:** thêm một RPC trả INVALID_ARGUMENT khi request không hợp lệ. Dùng grpcurl đọc gRPC status và đối chiếu HTTP status trong Nginx log.
7. **TLS validation:** import lab.crt vào trust store thử nghiệm hoặc dùng tùy chọn CA tương ứng của grpcurl để xác minh certificate mà không bỏ kiểm tra.
8. **Access control:** thêm xác thực cho WebSocket handshake và gRPC metadata; xác nhận request thiếu credential bị từ chối trước khi xử lý dữ liệu.
9. **Capacity test:** mở nhiều WebSocket clients trong lab có kiểm soát, quan sát active connections, FD và memory; không dùng bài test này trên endpoint production.
10. **Observability:** bổ sung request ID và metric theo protocol, sau đó tạo dashboard cho active sessions, error rate và latency.

## 17. Dọn dẹp lab

Dừng các container:

~~~bash
docker compose down
~~~

Nếu cần xóa image do lab build, xem danh sách trước và chỉ xóa image lab đã xác định. Không dùng lệnh xóa volume diện rộng. Xóa certificate tự ký khi không còn cần:

~~~bash
rm -f certs/lab.key certs/lab.crt
~~~

Lệnh trên chỉ xóa key/certificate trong thư mục lab. Giữ lại source code nếu muốn dùng làm bài thực hành tiếp theo.

## 18. Checklist hoàn thành

### WebSocket

1. Client nhận handshake 101.
2. Nginx chuyển tiếp Upgrade và Connection.
3. Upstream dùng HTTP/1.1.
4. Message client gửi được echo lại.
5. Timeout và ping/pong phù hợp với idle timeout của các lớp proxy.

### SSE

6. Response có Content-Type text/event-stream.
7. Event đến từng nhịp, không bị dồn thành một response cuối.
8. proxy_buffering và cache được tắt cho route stream.
9. Backend flush event và có heartbeat khi cần.
10. Client reconnect được theo event ID nếu ứng dụng yêu cầu.

### gRPC

11. TLS listener thương lượng ALPN h2.
12. Nginx dùng grpc_pass tới backend HTTP/2.
13. Unary RPC trả response đúng.
14. Server-streaming RPC trả đủ các message.
15. Kiểm tra grpc-status/trailers và deadline, không chỉ HTTP status.

### Vận hành

16. Access/error logs giúp xác định upstream và thời gian.
17. Secret, cookie và payload nhạy cảm không bị ghi vào log.
18. Authentication/authorization được kiểm tra cho từng protocol.
19. Timeout, connection limits và backend capacity được đặt theo workload.
20. Docker Compose lab đã được dừng sau khi thực hành.

## 19. Câu hỏi tự kiểm tra

**Câu 1.** WebSocket handshake thành công trả HTTP status nào?

**Câu 2.** Vì sao Nginx cần proxy_http_version 1.1 cho WebSocket upstream?

**Câu 3.** Upgrade và Connection là loại header nào trong HTTP proxy?

**Câu 4.** map $http_upgrade $connection_upgrade giải quyết việc gì?

**Câu 5.** proxy_read_timeout cho WebSocket đo tổng thời lượng kết nối hay khoảng im lặng giữa các lần đọc?

**Câu 6.** SSE dùng Content-Type nào?

**Câu 7.** Vì sao cần proxy_buffering off cho SSE?

**Câu 8.** curl -N có tác dụng gì khi kiểm tra SSE?

**Câu 9.** SSE heartbeat comment có thể giúp điều gì?

**Câu 10.** SSE khác WebSocket ở hướng truyền dữ liệu như thế nào?

**Câu 11.** gRPC thường chạy trên protocol HTTP nào?

**Câu 12.** Directive Nginx nào chuyển RPC tới gRPC upstream?

**Câu 13.** grpc_pass grpc:// và grpc_pass grpcs:// khác nhau về điều gì?

**Câu 14.** ALPN h2 xác nhận điều gì trong TLS handshake?

**Câu 15.** Vì sao HTTP status 200 chưa chắc gRPC RPC thành công?

**Câu 16.** grpc-status và grpc-message thường được truyền ở đâu?

**Câu 17.** grpcurl cần file proto để làm gì trong lab này?

**Câu 18.** Unary RPC khác server-streaming RPC như thế nào?

**Câu 19.** Vì sao client deadline và grpc_read_timeout là hai cấu hình khác nhau?

**Câu 20.** Vì sao access log cho WebSocket có thể chỉ xuất hiện sau khi socket đóng?









## 20. Bảng chẩn đoán nhanh

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| WebSocket trả 404 | Sai location/path hoặc request tới virtual host khác | Kiểm tra URL /ws/, Host và nginx -T |
| WebSocket trả 400/426 | Upgrade handshake thiếu/sai headers hoặc backend không nhận Upgrade | Xem Upgrade, Connection và proxy_http_version |
| WebSocket trả 502 | Nginx không kết nối được websocket backend | docker compose logs websocket nginx; kiểm tra port 9001 |
| WebSocket đóng sau khoảng 60 giây | Idle timeout mặc định hoặc lớp proxy khác | Kiểm tra proxy_read_timeout, heartbeat và LB timeout |
| SSE trả 404 | URL không khớp /events hoặc backend route sai | Kiểm tra exact location và upstream path |
| SSE events xuất hiện thành một đợt | Nginx/CDN/client/backend đang buffer | proxy_buffering off, flush, curl -N, gzip/cache |
| SSE đóng khi không có event | Khoảng heartbeat dài hơn proxy_read_timeout | Gửi comment heartbeat và kiểm tra idle timeout |
| SSE trả 502 | Backend chưa sẵn sàng hoặc sai upstream port | Kiểm tra sse logs và upstream address |
| gRPC trả HTTP 404 | Sai gRPC service path hoặc request không vào gRPC location | Kiểm tra package/service/method path |
| grpcurl báo Unavailable | Nginx không tới backend, sai protocol hoặc backend chưa sẵn sàng | grpc_pass, upstream port, backend log |
| grpcurl báo Unimplemented | Method không tồn tại hoặc service đăng ký sai | Kiểm tra proto và generated server code |
| grpcurl báo DeadlineExceeded | Client deadline hoặc timeout giữa các lần đọc/ghi | Kiểm tra deadline, grpc_read_timeout và backend |
| TLS handshake thất bại | Certificate/key sai, SAN không khớp hoặc listener TLS lỗi | nginx error log, openssl s_client, cert path |
| ALPN không thương lượng h2 | HTTP/2 không bật hoặc client/server TLS config không phù hợp | Kiểm tra http2 on, Nginx version và OpenSSL |
| Nginx unknown directive http2 | Image Nginx quá cũ cho cú pháp http2 on | Dùng phiên bản hỗ trợ hoặc cú pháp cũ tương ứng |
| gRPC HTTP status 200 nhưng RPC lỗi | grpc-status trailer báo lỗi ứng dụng | Dùng grpcurl và đọc gRPC status/message |

### Đáp án tham khảo

1. 101 Switching Protocols.
2. WebSocket handshake tới upstream dùng HTTP/1.1 Upgrade.
3. Đây là hop-by-hop headers, Nginx phải chuyển tiếp tường minh.
4. Tạo Connection: Upgrade khi request có Upgrade header, và close khi không có.
5. Khoảng thời gian giữa các lần đọc liên tiếp từ upstream.
6. text/event-stream.
7. Để event được chuyển tiếp khi nhận, không chờ đầy buffer.
8. Tắt buffering output của curl để hiển thị dữ liệu streaming ngay.
9. Giữ kết nối qua idle timeout và giúp phát hiện kết nối còn sống.
10. SSE server-to-client một chiều; WebSocket hỗ trợ hai chiều.
11. HTTP/2.
12. grpc_pass.
13. grpc:// dùng HTTP/2 plaintext tới upstream; grpcs:// dùng TLS tới upstream.
14. TLS đã thương lượng application protocol h2.
15. gRPC status có thể báo lỗi trong trailers dù HTTP status là 200.
16. Trong HTTP/2 trailers.
17. Để grpcurl biết schema và encode/decode protobuf message.
18. Unary có một request và một response; server-streaming có một request và nhiều response.
19. Client deadline giới hạn thời gian RPC theo phía client; grpc_read_timeout giới hạn khoảng không có dữ liệu giữa các lần đọc từ upstream ở proxy.
20. Access log thường ghi khi request/connection kết thúc, nên kết nối dài chỉ xuất hiện sau khi đóng.

## 21. Tài liệu tham khảo

- [Nginx WebSocket proxying](https://nginx.org/en/docs/http/websocket.html) — Upgrade, Connection và tunnel.
- [Nginx Proxy Module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html) — proxy buffering, HTTP version và timeout.
- [Nginx ngx_http_v2_module](https://nginx.org/en/docs/http/ngx_http_v2_module.html) — HTTP/2 listener.
- [Nginx gRPC Module](https://nginx.org/en/docs/http/ngx_http_grpc_module.html) — grpc_pass, headers và gRPC timeout.
- [WHATWG Server-Sent Events](https://html.spec.whatwg.org/multipage/server-sent-events.html) — event stream format, reconnect và Last-Event-ID.
- [MDN Server-Sent Events](https://developer.mozilla.org/en-US/docs/Web/API/Server-sent_events) — EventSource API và cách sử dụng SSE.
- [WebSocket Protocol, RFC 6455](https://www.rfc-editor.org/rfc/rfc6455) — handshake và WebSocket frames.
- [gRPC over HTTP/2 protocol](https://github.com/grpc/grpc/blob/master/doc/PROTOCOL-HTTP2.md) — HTTP/2 mapping, messages và trailers.
- [grpcurl](https://github.com/fullstorydev/grpcurl) — công cụ gọi và kiểm thử gRPC.
- [Docker Compose documentation](https://docs.docker.com/compose/) — build, network và lifecycle của lab.










