# Chạy Jaeger và ứng dụng thử nghiệm bằng Docker Compose

Docker Compose giúp dựng một môi trường Jaeger v2 cục bộ với vài lệnh: một container Jaeger nhận trace qua OpenTelemetry Protocol (OTLP), một ứng dụng thử nghiệm tạo span và một mạng Docker riêng để hai dịch vụ liên lạc. Bài thực hành này dùng Jaeger all-in-one với storage trong bộ nhớ và một ứng dụng Python nhỏ có hai endpoint để tạo trace thành công hoặc trace lỗi.

Mục tiêu là kiểm tra trọn đường đi của một trace: ứng dụng tạo span, exporter gửi span qua OTLP, Jaeger nhận và lưu dữ liệu, rồi Jaeger UI truy vấn trace. Môi trường này phù hợp để học, thử instrumentation và kiểm tra kết nối. Dữ liệu trong memory storage sẽ mất khi Jaeger dừng hoặc khởi động lại; production cần backend lưu trữ bền vững và cấu hình vận hành riêng.

## 1. Kiến trúc môi trường thử nghiệm

Compose tạo một network mặc định cho các service. Ứng dụng gọi Jaeger bằng tên service **jaeger** và cổng nội bộ của container. Người dùng truy cập ứng dụng và Jaeger UI qua các cổng được publish trên máy host.

~~~text
Máy phát triển
    |
    | http://localhost:8080/hello
    v
  demo-app container
    |
    | OTLP/HTTP tới http://jaeger:4318/v1/traces
    v
  jaeger container
    |
    +---- memory trace storage
    |
    +---- Jaeger Query / UI
                 |
                 v
        http://localhost:16686
~~~

Các cổng được dùng trong bài:

| Cổng | Giao thức/chức năng | Mục đích |
| --- | --- | --- |
| **4317** | OTLP/gRPC | Endpoint nhận trace qua gRPC |
| **4318** | OTLP/HTTP | Endpoint nhận trace qua HTTP/protobuf |
| **16686** | HTTP | Jaeger Query API và Web UI |
| **8080** | HTTP của ứng dụng demo | Gửi request để tạo trace |

Trong container, địa chỉ **localhost** luôn trỏ về chính container đó. Vì vậy, ứng dụng dùng **http://jaeger:4318/v1/traces** để gửi dữ liệu qua mạng Compose; địa chỉ **http://localhost:4318** chỉ phù hợp khi exporter chạy trực tiếp trên máy host và cổng đã được publish.

## 2. Chuẩn bị thư mục

Cài Docker Desktop hoặc Docker Engine có Docker Compose plugin. Kiểm tra lệnh:

~~~bash
docker --version
docker compose version
~~~

Tạo cấu trúc thư mục cho bài thực hành:

~~~text
jaeger-compose/
├── compose.yaml
└── app/
    ├── Dockerfile
    ├── requirements.txt
    └── app.py
~~~

Mở terminal tại thư mục **jaeger-compose**. Các lệnh Docker Compose tiếp theo cần chạy tại đây để Compose tìm được file **compose.yaml** và build context **./app**.

## 3. Khai báo Jaeger và ứng dụng trong Compose

Tạo file **compose.yaml** ở thư mục gốc:

~~~yaml
services:
  jaeger:
    image: cr.jaegertracing.io/jaegertracing/jaeger:2.23.0
    ports:
      - "127.0.0.1:16686:16686"
      - "127.0.0.1:4317:4317"
      - "127.0.0.1:4318:4318"
    restart: unless-stopped

  demo-app:
    build:
      context: ./app
    environment:
      OTEL_SERVICE_NAME: demo-orders
      OTEL_EXPORTER_OTLP_TRACES_ENDPOINT: http://jaeger:4318/v1/traces
    ports:
      - "127.0.0.1:8080:8080"
    restart: unless-stopped
~~~

Jaeger dùng image chính thức của phiên bản 2.23.0. Cố định tag phiên bản giúp lần chạy sau dùng cùng bản image; khi nâng cấp, hãy đổi tag có chủ đích và kiểm tra cấu hình tương thích. Ba cổng của Jaeger chỉ bind vào loopback **127.0.0.1**, nên các endpoint thử nghiệm không bị publish trên mọi giao diện mạng của máy.

Compose tự tạo network và DNS nội bộ. Service **demo-app** có thể phân giải tên **jaeger** mà không cần khai báo địa chỉ IP. Cấu hình endpoint OTLP/HTTP có đường dẫn **/v1/traces** vì exporter trong ví dụ gửi trực tiếp trace qua giao thức HTTP/protobuf.

Không thêm **depends_on** để giả định rằng Jaeger đã sẵn sàng nhận telemetry ngay khi container bắt đầu chạy. Compose có thể khởi động service trước khi tiến trình bên trong hoàn tất khởi tạo. Trong bài thực hành, khởi động Jaeger trước, đợi UI phản hồi rồi mới khởi động ứng dụng.

## 4. Tạo ứng dụng Python phát trace

Trong thư mục **app**, tạo file **requirements.txt**:

~~~text
opentelemetry-api>=1.27,<2.0
opentelemetry-sdk>=1.27,<2.0
opentelemetry-exporter-otlp-proto-http>=1.27,<2.0
~~~

Các package gồm API tạo span, SDK quản lý vòng đời span và exporter OTLP/HTTP để gửi trace tới Jaeger. Giới hạn major version dưới 2 giúp ví dụ tiếp tục dùng API 1.x; với dự án thực tế, nên khóa phiên bản dependency bằng lock file để các lần build tái lập được.

Tạo file **Dockerfile**:

~~~dockerfile
FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py .

EXPOSE 8080
CMD ["python", "app.py"]
~~~

Tạo file **app.py**:

~~~python
import os
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.http.trace_exporter import (
    OTLPSpanExporter,
)
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.trace import Status, StatusCode


service_name = os.getenv("OTEL_SERVICE_NAME", "demo-orders")
otlp_endpoint = os.getenv(
    "OTEL_EXPORTER_OTLP_TRACES_ENDPOINT",
    "http://localhost:4318/v1/traces",
)

provider = TracerProvider(
    resource=Resource.create({"service.name": service_name})
)
provider.add_span_processor(
    SimpleSpanProcessor(OTLPSpanExporter(endpoint=otlp_endpoint))
)
trace.set_tracer_provider(provider)
tracer = trace.get_tracer("demo.orders")


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        path = self.path.split("?", 1)[0]
        status_code = 200
        response_body = b"hello from demo-orders\n"

        with tracer.start_as_current_span(f"GET {path}") as span:
            span.set_attribute("http.request.method", "GET")
            span.set_attribute("url.path", path)

            with tracer.start_as_current_span("inventory.lookup") as child:
                child.set_attribute("inventory.sku", "SKU-001")
                time.sleep(0.05)

            if path == "/error":
                try:
                    raise RuntimeError("simulated inventory failure")
                except RuntimeError as exc:
                    span.record_exception(exc)
                    span.set_attribute("error.type", type(exc).__name__)
                    span.set_status(
                        Status(StatusCode.ERROR, "simulated failure")
                    )
                status_code = 500
                response_body = b"simulated failure\n"
            elif path != "/hello":
                status_code = 404
                response_body = b"not found\n"

            span.set_attribute("http.response.status_code", status_code)

        self.send_response(status_code)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.end_headers()
        self.wfile.write(response_body)


if __name__ == "__main__":
    server = HTTPServer(("0.0.0.0", 8080), Handler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        provider.shutdown()
~~~

Ứng dụng tạo một span gốc cho request HTTP và một span con **inventory.lookup**. Resource gắn **service.name=demo-orders** để Jaeger nhóm trace theo đúng tên dịch vụ. Endpoint **/hello** tạo một request thành công; endpoint **/error** ghi exception event, thuộc tính **error.type** và status **ERROR** để có dữ liệu lỗi phục vụ bài phân tích.

Ví dụ dùng **SimpleSpanProcessor** để xuất span ngay khi kết thúc, giúp quan sát nhanh trong môi trường học tập. Export đồng bộ có thể làm tăng độ trễ request và không thích hợp cho tải production; hệ thống thực tế thường dùng **BatchSpanProcessor** để gom span và gửi theo lô.

## 5. Khởi động theo đúng thứ tự

Trước tiên, tải image và chạy riêng Jaeger:

~~~bash
docker compose pull jaeger
docker compose up -d jaeger
docker compose ps
~~~

Đợi Jaeger khởi động hoàn tất rồi mở **http://localhost:16686**. Nếu UI chưa truy cập được, xem log:

~~~bash
docker compose logs --tail=100 jaeger
~~~

Khi Jaeger sẵn sàng, build và chạy ứng dụng:

~~~bash
docker compose build demo-app
docker compose up -d demo-app
docker compose ps
~~~

Compose tạo image từ **app/Dockerfile**, cài dependency và khởi chạy HTTP server trên cổng 8080 bên trong container. Cổng này được publish tại **http://localhost:8080** trên máy host.

## 6. Tạo trace và kiểm tra trong Jaeger UI

Gửi một request thành công và một request lỗi:

~~~bash
curl.exe http://localhost:8080/hello
curl.exe -i http://localhost:8080/error
~~~

Request đầu trả về nội dung chào. Request thứ hai trả mã HTTP 500 và tạo span có status **ERROR** cùng exception event. Exporter gửi trace qua OTLP/HTTP tới Jaeger. Trên Windows PowerShell, dùng **curl.exe** để gọi chương trình curl thực thay vì alias **curl** của PowerShell.

Trong Jaeger UI:

1. Mở **http://localhost:16686**.
2. Chọn service **demo-orders** trong danh sách Service.
3. Chọn khoảng thời gian gần nhất rồi bấm tìm trace.
4. Mở trace vừa tạo và quan sát span gốc cùng span con **inventory.lookup**.
5. Mở span của request **/error** để xem status, attributes và event **exception**.
6. So sánh trace của **/hello** với **/error** để nhận ra khác biệt giữa thao tác thành công và thao tác thất bại.

Nếu không thấy trace ngay lập tức, xác nhận request đã tới ứng dụng, kiểm tra log exporter và chắc chắn đang chọn đúng service cùng khoảng thời gian. Với ví dụ dùng SimpleSpanProcessor, exporter gửi ngay khi span kết thúc; vẫn cần chờ thời gian xử lý và truy vấn rất ngắn trước khi tìm lại.

## 7. Quan sát log và vòng đời container

Xem log của cả hai service:

~~~bash
docker compose logs --tail=100 jaeger demo-app
~~~

Theo dõi log liên tục trong lúc gửi request:

~~~bash
docker compose logs -f jaeger demo-app
~~~

Kiểm tra trạng thái container và cổng đã publish:

~~~bash
docker compose ps
docker compose port jaeger 4318
docker compose port jaeger 16686
~~~

Một số lệnh quản lý thường dùng:

| Lệnh | Tác dụng |
| --- | --- |
| **docker compose stop** | Dừng các container nhưng giữ container và cấu hình để khởi động lại |
| **docker compose start** | Khởi động lại các container đã dừng |
| **docker compose restart jaeger** | Khởi động lại riêng Jaeger |
| **docker compose build --no-cache demo-app** | Build lại ứng dụng mà không dùng cache |
| **docker compose down** | Dừng và xóa container cùng network do Compose tạo |
| **docker compose down --rmi local** | Dọn container, network và image local do Compose build |

Jaeger mặc định trong bài dùng memory storage. Khi tiến trình Jaeger dừng hoặc khởi động lại, các trace đã lưu trong bộ nhớ bị mất. **docker compose down** rồi **up** sẽ tạo tiến trình mới và không khôi phục các trace cũ. Việc giữ container hoặc image cũng không làm dữ liệu memory trở nên bền vững.

## 8. Chẩn đoán các lỗi thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra và xử lý |
| --- | --- | --- |
| UI không mở được ở cổng 16686 | Jaeger chưa chạy, tiến trình chưa sẵn sàng hoặc cổng host bị chiếm | Xem **docker compose ps**, log Jaeger và cổng đã publish |
| Ứng dụng không gửi được trace | Sai endpoint OTLP, dùng sai protocol hoặc Jaeger chưa sẵn sàng | Kiểm tra endpoint có dạng **http://jaeger:4318/v1/traces** và log hai service |
| DNS **jaeger** không phân giải | Hai container không cùng network Compose hoặc service được đặt tên khác | Kiểm tra **docker compose config** và cấu hình network |
| Dùng **localhost:4318** trong ứng dụng container | **localhost** trỏ vào chính container ứng dụng | Dùng tên service **jaeger** và cổng container 4318 |
| Jaeger nhận request nhưng UI không thấy trace | Chọn sai service/time range hoặc exporter gửi lỗi | Xác nhận **service.name**, thời điểm request và log Jaeger |
| Trace chỉ có span gốc | Mã ứng dụng không tạo span con hoặc không có context hiện hành | Kiểm tra đoạn **start_as_current_span** và thứ tự tạo span |
| Không thấy exception event | Nhánh lỗi chưa gọi **record_exception** hoặc đang xem nhầm span | Gọi endpoint **/error**, mở span request và kiểm tra phần Events |
| Trace mất sau khi restart Jaeger | Memory storage không bền vững | Đây là hành vi mặc định; dùng backend storage ngoài nếu cần giữ dữ liệu |
| Build ứng dụng thất bại | Dependency không tải được hoặc lỗi Docker build context | Xem log build, kiểm tra tên file và chạy lại **docker compose build demo-app** |

Có thể kiểm tra cấu hình Compose đã được hợp nhất trước khi chạy:

~~~bash
docker compose config
~~~

Lệnh này giúp phát hiện lỗi YAML, biến môi trường hoặc đường dẫn build context. Nếu endpoint OTLP sai, hãy phân biệt cổng host và cổng container: ứng dụng bên trong network Compose dùng **jaeger:4318**; máy host dùng **localhost:4318** vì Compose publish cổng đó.

## 9. Mở rộng bài thực hành

Sau khi trace cơ bản xuất hiện trong UI, có thể thử các thay đổi sau:

- Đổi **OTEL_SERVICE_NAME** thành tên dịch vụ khác rồi gửi request mới. Quan sát cách Jaeger phân nhóm trace theo Resource.
- Thêm một span con như **payment.authorize** hoặc **database.query** để thể hiện thêm một bước xử lý.
- Gắn attributes như mã loại sản phẩm, tên phụ thuộc hoặc thời lượng retry. Không đưa token, mật khẩu hay dữ liệu cá nhân vào trace.
- Tạo nhiều request liên tiếp rồi tìm trace theo service và khoảng thời gian.
- Thử đổi exporter sang OTLP/gRPC, dùng endpoint **jaeger:4317** và exporter gRPC tương ứng. Đảm bảo ứng dụng và Jaeger cùng dùng một protocol.
- Tạo file cấu hình Jaeger v2 riêng và mount vào container để thử thay đổi receiver, processor hoặc storage. Khi chạy cấu hình tùy chỉnh, dùng tham số **--config** theo tài liệu của phiên bản image.

Đối với môi trường dùng chung hoặc production, cần bổ sung xác thực, TLS, giới hạn truy cập UI/API, storage bền vững, giới hạn tài nguyên, giám sát collector và chính sách retention. Không publish cổng OTLP ra mạng rộng nếu không có kiểm soát truy cập phù hợp. Cũng cần dùng BatchSpanProcessor, sampling và giới hạn thuộc tính để kiểm soát chi phí telemetry.

## 10. Bài thực hành hoàn chỉnh

Thực hiện lần lượt và lưu lại bằng chứng từ terminal cùng Jaeger UI:

1. Tạo ba file ứng dụng và một file Compose theo hướng dẫn.
2. Khởi chạy Jaeger, xác nhận UI hoạt động rồi khởi chạy ứng dụng demo.
3. Gửi ít nhất ba request **/hello** và một request **/error**.
4. Tìm service **demo-orders**, mở một trace thành công và một trace lỗi.
5. Xác định span gốc, span con, Resource attribute **service.name**, event **exception**, **error.type** và status **ERROR**.
6. Khởi động lại Jaeger, gửi request mới và quan sát dữ liệu cũ cùng dữ liệu mới trong memory storage.
7. Tắt ứng dụng, xem log của Jaeger, rồi dừng toàn bộ môi trường bằng **docker compose down**.

Người học hoàn thành khi giải thích được đường đi OTLP từ ứng dụng tới Jaeger, phân biệt địa chỉ mạng host với DNS service trong Compose, tìm được trace và exception event trên UI, đồng thời giải thích được vì sao memory storage làm dữ liệu biến mất sau khi tiến trình khởi động lại.

## 11. Tài liệu tham khảo

- [Jaeger v2.23 – Getting Started](https://www.jaegertracing.io/docs/2.23/getting-started/): chạy Jaeger cục bộ, gửi trace và mở UI.
- [Jaeger v2.23 – Deployment](https://www.jaegertracing.io/docs/2.23/deployment/): image, cấu hình và các kiểu triển khai Jaeger.
- [Jaeger v2.23 – Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/): cấu hình YAML và các thành phần pipeline.
- [OpenTelemetry – OTLP Exporter Configuration](https://opentelemetry.io/docs/specs/otel/protocol/exporter/): endpoint, protocol và cách xuất telemetry qua OTLP.
- [OpenTelemetry Python – Instrumentation](https://opentelemetry.io/docs/languages/python/instrumentation/): tạo tracer, span, attributes và events trong ứng dụng Python.
- [Docker Compose – Getting Started](https://docs.docker.com/compose/gettingstarted/): khai báo service, build image, network và vòng đời Compose.
