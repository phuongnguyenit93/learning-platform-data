# Thu thập phiên bản, cấu hình và dữ liệu mẫu để tái hiện kết quả

Một kết quả quan sát chỉ hữu ích khi người khác có thể dựng lại môi trường và kiểm tra cùng hiện tượng. Khi thử nghiệm Jaeger v2 trên máy cá nhân, cần lưu lại phiên bản Jaeger, image digest, cấu hình thực tế, công cụ phát trace, tham số chạy và bằng chứng truy vấn. Nếu chỉ ghi “chạy Jaeger bằng Docker rồi gửi vài trace”, lần thử tiếp theo có thể dùng image khác, receiver bind vào địa chỉ khác hoặc dữ liệu khác, dẫn đến kết quả không thể so sánh.

Bài này xây dựng quy trình local có thể lặp lại cho Jaeger v2: khởi chạy all-in-one bằng Docker, gửi trace mẫu qua OTLP, xác minh dữ liệu trong Jaeger UI/API và đóng gói thông tin phiên bản cùng bằng chứng. Môi trường all-in-one dùng memory storage nên phù hợp cho học tập, kiểm thử nhanh và tái hiện lỗi trong thời gian ngắn. Dữ liệu trace sẽ mất khi tiến trình dừng hoặc khởi động lại; cần dùng storage bền vững nếu bài thử nghiệm yêu cầu giữ dữ liệu qua nhiều phiên.

## 1. Xác định phạm vi và điều kiện tái hiện

Trước khi chạy, hãy mô tả câu hỏi cần kiểm tra. Ví dụ:

- Jaeger v2 có nhận trace OTLP/gRPC từ một ứng dụng local không?
- Resource attribute service.name có xuất hiện đúng trong danh sách service không?
- Trace có đủ span, thuộc tính, status và quan hệ cha-con như mong đợi không?
- Thay đổi receiver endpoint hoặc cấu hình batch có làm thay đổi kết quả ingest không?
- Một lỗi export xuất hiện ở collector hay ở ứng dụng?

Mỗi lần thử nên có một mục tiêu chính, một bộ dữ liệu đầu vào và một tiêu chí PASS/FAIL rõ ràng. Không thay nhiều yếu tố cùng lúc nếu mục tiêu là tìm nguyên nhân. Ví dụ, khi kiểm tra lỗi kết nối OTLP, giữ nguyên image và generator, chỉ thay endpoint hoặc giao thức.

Một bộ tái hiện tối thiểu cần lưu:

| Nhóm thông tin | Nội dung cần ghi |
|---|---|
| Máy chạy thử | Hệ điều hành, kiến trúc CPU, Docker Engine/Desktop và Go nếu dùng telemetrygen |
| Jaeger | Release tag, registry, image digest, command/args và role |
| Cấu hình | File YAML đầy đủ hoặc xác nhận dùng embedded all-in-one config, các cờ --set và SHA-256 |
| Dữ liệu đầu vào | Công cụ tạo trace, phiên bản, số trace, tốc độ, service name và attributes |
| Kết nối | OTLP protocol, endpoint, port, TLS/authentication và network path |
| Kết quả | Thời điểm chạy, trace ID, service/operation, số span, trạng thái và ảnh/log/API response |
| Giới hạn | Sampling, memory storage, retention, giới hạn tài nguyên và các điều kiện có thể làm sai khác kết quả |

Phân biệt hai mục tiêu. **Tái hiện cùng kịch bản** nghĩa là dùng cùng phiên bản, cấu hình và tham số để tạo dữ liệu có hình dạng tương tự. **Tái hiện đúng cùng trace** còn đòi hỏi giữ nguyên trace ID, span ID, timestamp, thuộc tính và thứ tự dữ liệu; một bộ sinh ngẫu nhiên thông thường không tạo ra các ID giống nhau ở mỗi lần chạy.

## 2. Pin phiên bản và thu thập thông tin máy

Không dùng tag latest trong một bài kiểm thử cần so sánh lâu dài. Tag có thể trỏ tới image mới ở lần pull sau. Chọn release cụ thể, ví dụ 2.23.0, rồi ghi lại cả digest của image đã tải. Nếu dùng release khác, thay tag trong toàn bộ lệnh và lưu đúng giá trị thực tế.

Ví dụ tải Jaeger v2:

~~~bash
docker pull cr.jaegertracing.io/jaegertracing/jaeger:2.23.0
~~~

Ghi lại phiên bản công cụ và image:

~~~bash
docker version
docker image inspect cr.jaegertracing.io/jaegertracing/jaeger:2.23.0 \
  --format '{{json .RepoDigests}}'
~~~

Nếu dùng Docker Compose, ghi thêm docker compose version. Nếu dùng telemetrygen, ghi go version và phiên bản module đã cài. Trên Windows PowerShell có thể dùng:

~~~powershell
docker version
docker image inspect cr.jaegertracing.io/jaegertracing/jaeger:2.23.0 --format '{{json .RepoDigests}}'
go version
~~~

Image tag mô tả release được chọn; digest xác định chính xác image content đã tải. Lưu cả hai để người khác biết ý định triển khai và kiểm chứng image thực tế. Cũng nên ghi ngày giờ UTC, tên máy hoặc runner theo quy ước của nhóm, kiến trúc CPU và phiên bản hệ điều hành. Không đưa token, mật khẩu hoặc biến môi trường bí mật vào manifest bằng chứng.

## 3. Khởi chạy Jaeger v2 all-in-one

All-in-one phù hợp để xác minh đường đi cơ bản. Một tiến trình kết hợp chức năng collector và query, đồng thời dùng storage trong bộ nhớ. UI mặc định có thể truy cập tại http://localhost:16686; OTLP/gRPC nhận trên 4317, OTLP/HTTP nhận trên 4318.

Khởi chạy container ở chế độ nền và pin image release:

~~~bash
docker run -d --name jaeger \
  -p 16686:16686 \
  -p 4317:4317 \
  -p 4318:4318 \
  cr.jaegertracing.io/jaegertracing/jaeger:2.23.0 \
  --set=receivers.otlp.protocols.grpc.endpoint=0.0.0.0:4317 \
  --set=receivers.otlp.protocols.http.endpoint=0.0.0.0:4318
~~~

Hai cờ --set đặt receiver lắng nghe trên mọi interface bên trong container để cổng được publish có thể nhận kết nối từ host. Đây là điểm cần kiểm tra khi ứng dụng gửi được tới localhost trên cùng máy nhưng container vẫn báo không có dữ liệu. Nếu dùng release có embedded config đã bind đúng interface, vẫn nên ghi lại cấu hình hiệu lực và command đã chạy.

Trên PowerShell, có thể chạy cùng lệnh trên một dòng:

~~~powershell
docker run -d --name jaeger -p 16686:16686 -p 4317:4317 -p 4318:4318 cr.jaegertracing.io/jaegertracing/jaeger:2.23.0 --set=receivers.otlp.protocols.grpc.endpoint=0.0.0.0:4317 --set=receivers.otlp.protocols.http.endpoint=0.0.0.0:4318
~~~

Kiểm tra container và log khởi động:

~~~bash
docker ps --filter name=jaeger
docker logs --timestamps jaeger
docker inspect jaeger --format '{{.Config.Image}} {{json .Config.Cmd}}'
~~~

Truy cập http://localhost:16686. Nếu UI không mở, kiểm tra container có đang chạy, cổng host có bị tiến trình khác chiếm và query HTTP endpoint có bind đúng interface hay không. Không kết luận Jaeger hỏng chỉ vì trình duyệt không kết nối được; có thể collector đang hoạt động nhưng query endpoint chưa được publish hoặc cấu hình mạng sai.

## 4. Khi cần kiểm soát cấu hình, lưu file YAML riêng

Embedded all-in-one config thuận tiện cho thử nghiệm đầu tiên. Khi cần thay receiver, processor hoặc storage, hãy lưu cấu hình thành file để có thể so sánh và hash. Jaeger v2 dùng YAML theo định dạng OpenTelemetry Collector; cấu hình mô tả receiver, processor, exporter và extension được bật trong service.

Ví dụ cấu hình local với OTLP receiver và memory storage:

~~~yaml
extensions:
  jaeger_storage:
    backends:
      local:
        memory:
          max_traces: 100000
  jaeger_query:
    storage:
      traces: local
    http:
      endpoint: 0.0.0.0:16686

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch:

exporters:
  jaeger_storage_exporter:
    trace_storage: local

service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]
~~~

Lưu thành jaeger-local.yaml. Backend memory chỉ giữ trace trong bộ nhớ của tiến trình và có giới hạn số trace; dữ liệu không bền vững qua lần restart. Cấu hình này dành cho local test. Khi đổi sang backend khác, cần dùng schema của đúng storage component và kiểm tra yêu cầu index, credentials, TLS, retention, dung lượng và quyền truy cập.

Chạy với file cấu hình:

~~~bash
docker run -d --name jaeger \
  -p 16686:16686 \
  -p 4317:4317 \
  -p 4318:4318 \
  -v "$PWD/jaeger-local.yaml:/etc/jaeger/config.yaml:ro" \
  cr.jaegertracing.io/jaegertracing/jaeger:2.23.0 \
  --config /etc/jaeger/config.yaml
~~~

Trên PowerShell, dùng bind mount với đường dẫn đầy đủ:

~~~powershell
docker run -d --name jaeger -p 16686:16686 -p 4317:4317 -p 4318:4318 --mount "type=bind,source=$((Get-Location).Path)\jaeger-local.yaml,target=/etc/jaeger/config.yaml,readonly" cr.jaegertracing.io/jaegertracing/jaeger:2.23.0 --config /etc/jaeger/config.yaml
~~~

Kiểm tra log để xác nhận file được nạp, component tồn tại và pipeline khởi động thành công. Một component có trong YAML nhưng không được đóng gói trong image có thể khiến tiến trình từ chối cấu hình. Nếu đổi YAML, lưu hash mới và ghi rõ thay đổi nào đã được thực hiện trước khi chạy lại.

Tạo SHA-256 cho file cấu hình:

~~~bash
sha256sum jaeger-local.yaml
~~~

Trên Windows PowerShell:

~~~powershell
Get-FileHash .\jaeger-local.yaml -Algorithm SHA256
~~~

## 5. Tạo dữ liệu trace mẫu bằng telemetrygen

telemetrygen là công cụ tạo telemetry mẫu thuộc OpenTelemetry Collector Contrib. Nó có thể phát một số lượng trace xác định hoặc chạy trong một khoảng thời gian với tốc độ đặt trước. Pin phiên bản công cụ để giảm sai khác giữa các lần thử.

Cài một phiên bản cụ thể:

~~~bash
go install github.com/open-telemetry/opentelemetry-collector-contrib/cmd/telemetrygen@v0.149.0
~~~

Xác nhận lệnh có trong PATH:

~~~bash
telemetrygen traces --help
~~~

Gửi năm trace tới Jaeger qua OTLP/gRPC:

~~~bash
telemetrygen traces \
  --otlp-endpoint localhost:4317 \
  --otlp-insecure \
  --traces 5 \
  --service checkout-demo \
  --otlp-attributes 'deployment.environment.name="local"' \
  --telemetry-attributes 'http.request.method="GET"' \
  --telemetry-attributes 'http.response.status_code=200'
~~~

Các thuộc tính resource như service.name và deployment.environment.name mô tả nguồn phát telemetry. Các thuộc tính http.request.method và http.response.status_code gắn với span. Có thể thay service name hoặc thêm thuộc tính để kiểm tra cách Jaeger hiển thị và lọc dữ liệu. Giữ nguyên tham số giữa các lần chạy nếu muốn so sánh cùng một workload.

Nếu muốn thử OTLP/HTTP, dùng chế độ HTTP của telemetrygen và endpoint localhost:4318; kiểm tra telemetrygen traces --help của đúng phiên bản để xác nhận cờ HTTP và đường dẫn OTLP. Không gửi giao thức HTTP tới cổng gRPC hoặc ngược lại.

Generator thường tạo trace ID, span ID và timestamp mới mỗi lần chạy. Vì vậy, số trace, service name và thuộc tính có thể tái lập, nhưng ID cụ thể không giống nhau. Nếu cần kiểm tra đúng cùng một trace, phải lưu fixture OTLP hoặc dùng ứng dụng thử nghiệm có dữ liệu và ID được kiểm soát; ghi lại trace ID mới của từng lần chạy để đối chiếu.

## 6. Dùng ứng dụng demo cho trace nhiều dịch vụ

Telemetrygen hữu ích để kiểm tra receiver và hiển thị service. Khi cần quan sát quan hệ giữa nhiều dịch vụ, độ trễ qua các bước hoặc dependency graph, dùng ứng dụng demo có instrumentation sẵn sẽ tạo dữ liệu gần với luồng thực tế hơn.

Jaeger cung cấp ứng dụng HotROD gồm nhiều microservice và ví dụ OpenTelemetry. Có thể chạy theo hướng dẫn của repository Jaeger:

~~~bash
git clone https://github.com/jaegertracing/jaeger.git
cd jaeger/examples/hotrod
docker compose up
~~~

Môi trường demo có thể thay đổi theo nhánh repository. Với một kết quả cần tái lập về lâu dài, hãy checkout tag hoặc commit tương ứng với release đã chọn, lưu commit SHA, file Compose và image digest của các service. Không dùng một nhánh đang phát triển làm căn cứ so sánh giữa các tháng nếu chưa ghi lại commit.

HotROD phù hợp để khám phá service dependency, timeline request, lỗi và vị trí phát sinh latency. Hãy ghi lại thao tác đã thực hiện trong ứng dụng, ví dụ chọn hành trình hoặc tạo request, thời điểm chạy và trace ID tương ứng. Một thao tác UI giống nhau có thể sinh ID và timestamp mới ở mỗi lần chạy.

## 7. Xác minh dữ liệu đã được ingest và truy vấn

Sau khi generator kết thúc, mở Jaeger UI tại http://localhost:16686:

1. Chọn service checkout-demo trong danh sách service.
2. Tìm trace trong khoảng thời gian vừa chạy.
3. Mở trace và kiểm tra trace ID, số span, operation, thời lượng và thuộc tính.
4. Đối chiếu resource attributes với service name và environment đã gửi.
5. Ghi lại trace ID cùng kết quả mong đợi vào hồ sơ chạy thử.

Có thể kiểm tra danh sách service bằng Query API:

~~~bash
curl -fsS http://localhost:16686/api/services
~~~

Trên Windows PowerShell, dùng curl.exe để gọi chương trình curl:

~~~powershell
curl.exe -fsS http://localhost:16686/api/services
~~~

Kết quả cần có service đã phát trace. API trả về danh sách service, không chứng minh mọi span đều đầy đủ; vẫn cần mở trace và kiểm tra chi tiết. Nếu service không xuất hiện, kiểm tra log generator, endpoint OTLP, receiver bind address, container logs và sampler trước khi thay đổi storage.

Một lượt kiểm tra PASS có thể định nghĩa như sau:

| Điều kiện | Kết quả mong đợi |
|---|---|
| Jaeger process | Container running và log không có lỗi cấu hình nghiêm trọng |
| OTLP endpoint | Generator gửi thành công, không có lỗi kết nối hoặc export |
| Service discovery | checkout-demo xuất hiện trong UI/API |
| Trace lookup | Tìm thấy trace trong khoảng thời gian thử nghiệm |
| Span inspection | Có span và các thuộc tính đã cấu hình |
| Evidence | Có trace ID, thời điểm, command, image digest và config hash |

## 8. Đóng gói bằng chứng của một lần chạy

Mỗi lần chạy nên có một thư mục riêng, dùng ID không trùng lặp, chẳng hạn run-20261208-153000. Không ghi đè kết quả lần trước. Một cấu trúc gợi ý:

~~~text
evidence/
└── run-20261208-153000/
    ├── manifest.yaml
    ├── jaeger-local.yaml
    ├── jaeger-config.sha256
    ├── commands.txt
    ├── jaeger-image.txt
    ├── jaeger.log
    ├── telemetrygen.log
    ├── trace-ids.txt
    ├── services-response.json
    └── observations.md
~~~

manifest.yaml có thể lưu thông tin theo cấu trúc:

~~~yaml
run:
  id: run-20261208-153000
  started_at_utc: "2026-12-08T08:30:00Z"
  purpose: "Verify OTLP ingestion into local Jaeger v2"

host:
  os: "Windows 11"
  architecture: "amd64"
  docker_engine: "record exact version"

jaeger:
  image: "cr.jaegertracing.io/jaegertracing/jaeger:2.23.0"
  digest: "record RepoDigest"
  role: "all-in-one"
  storage: "memory"
  ui: "http://localhost:16686"
  otlp_grpc: "localhost:4317"
  otlp_http: "localhost:4318"
  config_sha256: "record hash or embedded-default"

generator:
  name: "telemetrygen"
  version: "v0.149.0"
  protocol: "otlp-grpc"
  service: "checkout-demo"
  traces: 5
  attributes:
    deployment.environment.name: "local"
    http.request.method: "GET"
    http.response.status_code: 200

result:
  status: "PASS or FAIL"
  trace_ids:
    - "record trace ID from Jaeger UI"
  notes: "record observed span count and differences"
~~~

Các giá trị trong ví dụ chỉ là dữ liệu mẫu. Hãy thay bằng thông tin thu được từ máy chạy thật; không để nguyên chuỗi record trong hồ sơ đã phát hành. Nếu dùng embedded config, ghi rõ embedded-default cùng toàn bộ --set override thay vì tạo một file cấu hình giả.

Lưu các bằng chứng sau:

- Image tag và digest; command/args thực tế của container.
- Docker version, OS/architecture và phiên bản telemetrygen.
- YAML được mount hoặc thông tin embedded config cùng các override.
- Hash SHA-256 của file cấu hình.
- Log khởi động Jaeger và log phát trace.
- Trace ID, service name, số span, thuộc tính và kết quả truy vấn.
- Ảnh giao diện nếu cần minh họa; ghi thời điểm và trace ID tương ứng.

Trước khi chia sẻ hồ sơ, rà soát log và manifest để loại bỏ token, mật khẩu, endpoint riêng tư hoặc dữ liệu nghiệp vụ. Không đưa secret vào repository cùng file cấu hình thử nghiệm.

## 9. Phân biệt cấu hình hiệu lực với cấu hình dự định

Một file YAML trên máy không nhất thiết là file tiến trình đang đọc. Container có thể mount nhầm đường dẫn, dùng image cũ hoặc chạy command khác. Để xác minh cấu hình hiệu lực, đối chiếu ba nguồn:

1. **File trên host:** nội dung YAML, đường dẫn và hash.
2. **Container runtime:** image, digest, command, args, mount và port mapping.
3. **Log khởi động:** file cấu hình đã nạp, component được khởi tạo và endpoint đang lắng nghe.

Ví dụ thu thập thông tin runtime:

~~~bash
docker inspect jaeger --format '{{.Config.Image}}'
docker inspect jaeger --format '{{json .Config.Cmd}}'
docker inspect jaeger --format '{{json .Mounts}}'
docker port jaeger
docker logs --timestamps jaeger
~~~

Nếu dùng Docker Compose, lưu cả file Compose và kết quả docker compose config sau khi đã resolve biến môi trường. Cẩn thận vì cấu hình đã resolve có thể chứa giá trị nhạy cảm; chỉ lưu bản đã làm sạch. Nếu dùng biến môi trường trong YAML, ghi tên biến và nguồn cấp giá trị, nhưng không ghi secret nguyên văn.

## 10. Chẩn đoán khi không tái hiện được kết quả

| Triệu chứng | Kiểm tra trước | Cách xác minh |
|---|---|---|
| Container không khởi động | Image tag, command, YAML và component có trong build | docker logs jaeger; kiểm tra lỗi parse hoặc component không tồn tại |
| UI không mở | Port mapping, cổng host, query endpoint và container state | docker ps, docker port jaeger, log query extension |
| Generator báo connection refused | OTLP receiver, bind address, cổng và protocol | So endpoint generator với port mapping và log receiver |
| Generator gửi thành công nhưng không thấy service | Sampling, exporter, resource service.name và thời gian truy vấn | Kiểm tra log generator, /api/services và trace time range |
| Service có nhưng trace không đủ span | Sampling, batch, processor/filter và lỗi export | Mở trace, kiểm tra số span và log collector |
| Trace biến mất sau restart | Memory storage đã bị tạo lại | Xác nhận loại storage; dùng backend bền vững nếu cần giữ dữ liệu |
| Kết quả khác giữa hai máy | Image digest, config hash, generator version, clock và tham số chạy | So sánh manifest của hai lần chạy |
| Host gửi được nhưng container khác không gửi được | Địa chỉ mạng và DNS giữa container | Dùng service name trong cùng Docker network; kiểm tra network và port |

Khi so sánh thời gian giữa các span, đồng bộ đồng hồ host và container. Clock skew có thể làm thứ tự hiển thị hoặc duration khó hiểu. Đồng thời, chọn cùng time range trong Jaeger UI; dữ liệu có thể được ingest thành công nhưng nằm ngoài khoảng thời gian tìm kiếm.

Nếu trace không xuất hiện, lần theo đường đi từ đầu tới cuối: ứng dụng tạo span, SDK export OTLP, receiver nhận request, processor không drop, exporter ghi storage, query đọc được storage. Không xóa container hoặc thay cấu hình trước khi lưu log và manifest của lần chạy lỗi.

## 11. Dọn dẹp và chạy lại có kiểm soát

Sau khi đã lưu evidence:

~~~bash
docker stop jaeger
docker rm jaeger
~~~

Với memory storage, dừng tiến trình đồng nghĩa dữ liệu thử nghiệm trong bộ nhớ không còn. Để chạy lại, dùng cùng image digest, cấu hình và tham số generator; tạo run ID mới và lưu trace ID mới. Nếu thay đổi một yếu tố, ghi rõ biến độc lập được thay đổi để người đọc hiểu vì sao kết quả khác.

Không dùng docker system prune như bước dọn dẹp mặc định cho một bài lab; lệnh này có thể xóa image hoặc volume không thuộc lần thử hiện tại. Dừng và xóa đúng container Jaeger là đủ cho ví dụ trên.

## 12. Checklist hoàn tất một lần thử nghiệm

Trước khi đánh dấu một kết quả là tái hiện được, xác nhận:

- Đã pin Jaeger release tag và lưu image digest.
- Đã ghi OS, kiến trúc máy, Docker Engine và phiên bản generator.
- Đã lưu YAML thực tế hoặc ghi rõ embedded config và các cờ override.
- Đã lưu hash cấu hình và command/args của container.
- Đã xác nhận container running, receiver lắng nghe đúng interface và query UI truy cập được.
- Đã pin phiên bản telemetrygen, protocol, endpoint, số trace và attributes.
- Đã kiểm tra service, trace ID, span và thuộc tính trong Jaeger.
- Đã lưu log khởi động, log generator, response API và observations.
- Đã ghi rõ memory storage, sampling, time range và các giới hạn của lần thử.
- Đã loại bỏ secret khỏi hồ sơ trước khi chia sẻ.

Kết quả local chỉ có thể so sánh đáng tin cậy khi phiên bản, cấu hình, dữ liệu đầu vào và điều kiện chạy đều được ghi lại. Jaeger v2 all-in-one cung cấp đường thử nhanh từ OTLP tới UI; telemetrygen tạo tải mẫu có thể lặp lại về số lượng và thuộc tính; manifest cùng log và trace ID giúp người khác xác minh kết quả. Với kiểm thử cần dữ liệu bền vững hoặc trace giống hệt từng ID, hãy bổ sung backend lưu trữ phù hợp hoặc fixture OTLP có kiểm soát.

## Tài liệu tham khảo

- [Jaeger v2.23 — Getting Started](https://www.jaegertracing.io/docs/2.23/getting-started/)
- [Jaeger — Configuration](https://www.jaegertracing.io/docs/2.dev/deployment/configuration/)
- [OpenTelemetry Collector Contrib — telemetrygen](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/cmd/telemetrygen)
- [Jaeger — HotROD demo](https://github.com/jaegertracing/jaeger/tree/main/examples/hotrod)
