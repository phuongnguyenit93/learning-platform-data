# Tổ chức cấu hình theo môi trường và tách thông tin bí mật

Jaeger v2 được cấu hình bằng file YAML theo định dạng OpenTelemetry Collector. Những giá trị thay đổi giữa môi trường như địa chỉ storage, địa chỉ bind, chứng thư TLS và thông tin xác thực cần được tách khỏi cấu trúc pipeline để có thể triển khai cùng một phiên bản Jaeger ở máy cá nhân, môi trường kiểm thử và production.

Một cách tổ chức dễ vận hành là giữ cấu trúc cấu hình trong file YAML, đưa giá trị theo môi trường qua biến môi trường hoặc ConfigMap, và cấp mật khẩu, token cùng khóa riêng qua cơ chế quản lý secret. File cấu hình có thể được lưu trong Git nếu không chứa dữ liệu bí mật; secret phải được quản lý theo quyền truy cập và vòng đời riêng.

## 1. Cấu hình Jaeger v2 được nạp như thế nào

Jaeger v2 sử dụng một file cấu hình YAML tường minh:

~~~bash
jaeger --config /etc/jaeger/config.yaml
~~~

Khi chạy trong container, file này thường được mount từ volume hoặc ConfigMap vào hệ thống file của container. Cấu hình mô tả receiver, processor, connector, exporter và extension; phần service kích hoạt extension và nối các component vào pipeline.

Jaeger v2 không dùng mô hình biến môi trường cấu hình kiểu Jaeger v1. Ví dụ, chỉ đặt các biến legacy như SPAN_STORAGE_TYPE hoặc ES_SERVER_URLS không làm Jaeger v2 tự chuyển sang cấu hình Elasticsearch. Thay vào đó, YAML có thể tham chiếu biến môi trường bằng cú pháp của OpenTelemetry Collector:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: "${env:JAEGER_LISTEN_HOST:-0.0.0.0}:4317"
      http:
        endpoint: "${env:JAEGER_LISTEN_HOST:-0.0.0.0}:4318"
~~~

Biểu thức **${env:JAEGER_LISTEN_HOST:-0.0.0.0}** đọc biến JAEGER_LISTEN_HOST trong môi trường của tiến trình Jaeger. Nếu biến chưa được đặt hoặc rỗng, giá trị mặc định 0.0.0.0 được dùng để nhận kết nối trên các giao diện mạng của container. Trong môi trường thử nghiệm chỉ cần truy cập từ cùng máy, có thể đặt biến thành 127.0.0.1 để bind vào loopback.

Có thể dùng biểu thức **${env:VARIABLE}** khi giá trị phải được cấp từ môi trường. Với tham số không nhạy cảm, có thể dùng dạng có mặc định **${env:VARIABLE:-default}**. Không nên đặt mặc định yếu hoặc công khai cho mật khẩu, token và khóa riêng. Hãy thêm bước kiểm tra bắt buộc ở lớp triển khai hoặc khởi động để thiếu secret làm rollout thất bại sớm; không dựa vào biểu thức nội suy đơn thuần để xác thực rằng giá trị không rỗng.

Jaeger v2 cũng hỗ trợ cờ **--set** để ghi đè một số giá trị cấu hình. Cờ này hữu ích cho các giá trị không nhạy cảm như địa chỉ bind hoặc mức log trong thử nghiệm. Tránh truyền mật khẩu qua đối số dòng lệnh vì đối số tiến trình có thể xuất hiện trong lịch sử shell, danh sách tiến trình hoặc hệ thống giám sát.

## 2. Tách cấu hình chung và giá trị theo môi trường

Không nên đóng gói địa chỉ storage, tên service, cổng, mức log và thông tin xác thực thành một file không thể thay đổi. Hãy phân loại cấu hình:

| Nhóm | Ví dụ | Nơi quản lý phù hợp |
| --- | --- | --- |
| Cấu trúc pipeline | Receiver OTLP, processor batch, storage exporter | File YAML được review và quản lý phiên bản |
| Giá trị theo môi trường | Endpoint Elasticsearch, hostname bind, mức log, đường dẫn chứng thư | Biến môi trường, ConfigMap hoặc file cấu hình riêng |
| Thông tin bí mật | Username/password, token, private key, client certificate | Secret store, Kubernetes Secret hoặc Docker Compose secret |
| Giá trị vận hành | CPU, memory, replica, probe, port Service | Cấu hình triển khai của môi trường |

Có hai cách tổ chức thường gặp:

- **Một mẫu YAML và các bộ giá trị môi trường:** giữ pipeline giống nhau, thay endpoint, tên backend hoặc đường dẫn chứng thư bằng biến môi trường. Cách này giảm sai khác cấu trúc giữa dev, test và production.
- **Một file YAML riêng cho mỗi môi trường:** phù hợp khi pipeline, sampling, storage hoặc giao thức thực sự khác nhau. Các file vẫn nên dùng chung quy ước tên component và được kiểm tra thay đổi như mã nguồn.

Ví dụ ma trận môi trường:

| Tham số | Development | Test/Staging | Production |
| --- | --- | --- | --- |
| Storage | Memory hoặc Elasticsearch dùng riêng | Storage kiểm thử dùng chung | Cụm storage bền vững, có dự phòng |
| OTLP receiver | Chỉ bind trên loopback nếu chạy local | Bind trong mạng cluster | Bind nội bộ, giới hạn bằng NetworkPolicy |
| Log level | debug khi điều tra | info | info hoặc warn theo chính sách |
| Sampling | Giữ nhiều trace để thử nghiệm | Theo tải kiểm thử | Theo ngân sách telemetry và yêu cầu vận hành |
| TLS | Có thể dùng HTTP trong máy local cô lập | TLS theo cấu hình staging | TLS và xác thực cho các kết nối phù hợp |
| Secret | Giá trị thử nghiệm riêng | Secret của staging | Secret production được quản lý và luân chuyển |

Không dùng chung mật khẩu, token hoặc chứng thư giữa các môi trường. Nếu môi trường staging cần truy cập một dịch vụ bên ngoài, hãy cấp một danh tính riêng có quyền tối thiểu thay vì sao chép credential production.

## 3. Mẫu YAML dùng biến môi trường

Ví dụ dưới đây minh họa Jaeger all-in-one nhận trace qua OTLP, ghi vào Elasticsearch và cung cấp Jaeger Query/UI. Tên backend **primary** được khai báo một lần trong jaeger_storage rồi được tham chiếu bởi query extension và storage exporter.

~~~yaml
service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]

extensions:
  jaeger_query:
    storage:
      traces: primary

  jaeger_storage:
    backends:
      primary:
        elasticsearch:
          server_urls:
            - "${env:ES_ENDPOINT:-http://elasticsearch:9200}"
          auth:
            basic:
              username: "${env:ES_USERNAME}"
              password: "${env:ES_PASSWORD}"

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: "${env:JAEGER_LISTEN_HOST:-0.0.0.0}:4317"
      http:
        endpoint: "${env:JAEGER_LISTEN_HOST:-0.0.0.0}:4318"

processors:
  batch: {}

exporters:
  jaeger_storage_exporter:
    trace_storage: primary
~~~

Trong cấu hình:

- **ES_ENDPOINT** là địa chỉ cụm Elasticsearch. Giá trị mặc định chỉ phù hợp với một mạng thử nghiệm có service tên elasticsearch.
- **ES_USERNAME** và **ES_PASSWORD** là thông tin xác thực được cấp lúc chạy.
- **JAEGER_LISTEN_HOST** quyết định địa chỉ bind cho hai giao thức OTLP.
- **primary** là tên logic của backend; query và exporter cùng tham chiếu đúng tên này.

Đây là mẫu kết nối Elasticsearch bằng xác thực Basic. Cần bổ sung TLS, CA certificate, timeout và các thiết lập backend phù hợp với môi trường thực tế. Không bật tùy chọn bỏ kiểm tra chứng thư trong production để xử lý lỗi TLS; hãy cài đúng CA và hostname mà chứng thư được cấp.

## 4. Phân biệt biến Compose và biến của Jaeger

Khi chạy Jaeger bằng Docker Compose, có hai giai đoạn nội suy khác nhau:

1. **Docker Compose** đọc biến từ shell, file .env mặc định hoặc file được chỉ định qua --env-file để thay thế biểu thức trong compose.yaml.
2. **Jaeger v2** đọc biến môi trường đã được đưa vào container và mở rộng biểu thức **${env:NAME}** trong file YAML của Jaeger.

Hai cú pháp có mục đích khác nhau. Compose thường dùng **${ES_ENDPOINT}**; YAML của Jaeger dùng **${env:ES_ENDPOINT}**. File .env của Compose không tự động trở thành môi trường của container. Muốn Jaeger nhìn thấy một giá trị, Compose phải chuyển giá trị đó qua trường environment hoặc env_file của service.

Ví dụ compose.yaml:

~~~yaml
services:
  jaeger:
    image: jaegertracing/jaeger:2.23.0
    command: ["--config", "/etc/jaeger/config.yaml"]
    environment:
      ES_ENDPOINT: "${ES_ENDPOINT:-http://elasticsearch:9200}"
      ES_USERNAME: "${ES_USERNAME:?ES_USERNAME is required}"
      ES_PASSWORD: "${ES_PASSWORD:?ES_PASSWORD is required}"
      JAEGER_LISTEN_HOST: "0.0.0.0"
    volumes:
      - ./config/jaeger.yaml:/etc/jaeger/config.yaml:ro
    ports:
      - "127.0.0.1:4317:4317"
      - "127.0.0.1:4318:4318"
      - "127.0.0.1:16686:16686"
~~~

Tạo file .env.dev cạnh compose.yaml để cung cấp các giá trị dành riêng cho máy phát triển, sau đó chạy:

~~~bash
docker compose --env-file .env.dev config
docker compose --env-file .env.dev up -d
~~~

Biểu thức **${ES_USERNAME:?ES_USERNAME is required}** và **${ES_PASSWORD:?ES_PASSWORD is required}** khiến Compose dừng nếu biến bắt buộc chưa được cung cấp. Điều này tránh khởi chạy Jaeger với chuỗi rỗng hoặc một mật khẩu mặc định không an toàn.

File .env.dev chỉ nên chứa credential thử nghiệm có phạm vi quyền hạn thấp, phải được loại khỏi Git và giới hạn quyền đọc trên máy phát triển. Không dùng file này làm kho secret production. Lưu ý rằng lệnh **docker compose config** có thể in cấu hình sau nội suy, bao gồm giá trị nhạy cảm; hãy xem output là dữ liệu bí mật, không gửi nguyên văn vào ticket, log build hoặc chat.

## 5. Tách secret khỏi cấu hình bằng Docker Compose

Docker Compose có cơ chế secrets để cấp một file bí mật cho đúng service được khai báo. Secret được mount trong container dưới đường dẫn **/run/secrets/ten_secret**. Ví dụ:

~~~yaml
services:
  jaeger:
    image: jaegertracing/jaeger:2.23.0
    command: ["--config", "/etc/jaeger/config.yaml"]
    volumes:
      - ./config/jaeger.yaml:/etc/jaeger/config.yaml:ro
    secrets:
      - es_password

secrets:
  es_password:
    file: ./secrets/es_password.txt
~~~

Compose chỉ cấp file secret cho service Jaeger; container khác không có quyền đọc secret nếu không được khai báo. Với Linux containers, file sẽ có trong container tại **/run/secrets/es_password**. Đặt file nguồn ngoài vùng được commit vào Git và giới hạn quyền truy cập trên máy host.

Có một điểm cần chú ý khi dùng Jaeger v2: cấu hình storage Elasticsearch trong ví dụ nhận mật khẩu qua trường chuỗi **password**, còn cú pháp **${env:ES_PASSWORD}** đọc biến môi trường. Việc mount Compose secret không tự động tạo biến ES_PASSWORD. Một số image hỗ trợ quy ước biến **_FILE**, nhưng đó không phải hành vi chung của Jaeger v2. Muốn dùng file secret trực tiếp, cần một lớp khởi chạy hoặc secret integration được thiết kế rõ ràng để cấp giá trị cho tiến trình Jaeger; hãy xác minh cách tích hợp đó trong image và backend đang dùng. Không nên giả định chỉ cần khai báo secrets là trường password sẽ tự đọc file.

Nếu dùng biến môi trường để cấp secret trong môi trường phát triển, hiểu rằng giá trị vẫn tồn tại trong môi trường tiến trình và có thể bị lộ qua công cụ chẩn đoán hoặc log. Trong production, ưu tiên secret manager hoặc cơ chế triển khai có kiểm soát quyền truy cập, vòng đời và luân chuyển credential.

## 6. Cấp cấu hình và secret trong Kubernetes

Trong Kubernetes, ConfigMap phù hợp với file cấu hình không nhạy cảm; Secret dành cho mật khẩu, token và khóa. Một Pod có thể mount ConfigMap thành file YAML và lấy giá trị credential từ Secret thông qua **secretKeyRef**.

Ví dụ phần cấu hình container trong Deployment:

~~~yaml
spec:
  containers:
    - name: jaeger
      image: jaegertracing/jaeger:2.23.0
      args:
        - --config
        - /etc/jaeger/config.yaml
      env:
        - name: ES_ENDPOINT
          value: "https://elasticsearch.monitoring.svc:9200"
        - name: ES_USERNAME
          valueFrom:
            secretKeyRef:
              name: jaeger-storage-auth
              key: username
        - name: ES_PASSWORD
          valueFrom:
            secretKeyRef:
              name: jaeger-storage-auth
              key: password
      volumeMounts:
        - name: jaeger-config
          mountPath: /etc/jaeger
          readOnly: true
  volumes:
    - name: jaeger-config
      configMap:
        name: jaeger-config
~~~

Đây là phần trích của Pod template, giả định ConfigMap **jaeger-config** chứa file **config.yaml** và Secret **jaeger-storage-auth** đã được tạo trong cùng namespace. File YAML trong ConfigMap dùng **${env:ES_USERNAME}** và **${env:ES_PASSWORD}** như ví dụ trước. Secret được nạp vào môi trường của container để Jaeger mở rộng các biểu thức đó khi khởi động.

Nếu Elasticsearch yêu cầu TLS, mount CA certificate hoặc client certificate vào một volume chỉ đọc. Đường dẫn trong cấu hình Jaeger phải trùng với mountPath thực tế. Certificate công khai của CA có thể được quản lý bằng ConfigMap theo chính sách tổ chức; private key và client certificate cần được bảo vệ như secret.

Ví dụ trên chỉ minh họa cách nối ConfigMap và Secret. Trong manifest thực tế, cần khai báo Deployment, Service, readiness/liveness probe, tài nguyên và chính sách mạng phù hợp. Không đặt password thật trong file manifest được commit vào repository. Lệnh tạo Secret có thể nhận dữ liệu từ file an toàn hoặc hệ thống triển khai bí mật; không ghi nội dung secret vào lịch sử lệnh hoặc log pipeline.

## 7. Bảo vệ Kubernetes Secret

Secret của Kubernetes là đối tượng chứa dữ liệu nhạy cảm, nhưng giá trị mặc định được mã hóa Base64 trong manifest không đồng nghĩa với mã hóa bảo mật. Cần áp dụng thêm các biện pháp:

- Bật encryption at rest cho dữ liệu Secret trong etcd.
- Giới hạn RBAC: chỉ workload và người vận hành thực sự cần mới được đọc Secret.
- Không cấp quyền list hoặc watch Secret rộng rãi vì các quyền này có thể cho phép đọc nhiều secret trong namespace.
- Tách namespace hoặc danh tính cho các hệ thống và môi trường có mức độ tin cậy khác nhau.
- Chỉ mount secret vào container cần sử dụng; dùng volume chỉ đọc và giới hạn quyền file khi có thể.
- Không in biến môi trường, file secret, cấu hình đã nội suy hoặc thông tin xác thực ra log.
- Dùng credential riêng cho collector/query và quyền truy cập storage tối thiểu cần thiết.

Kubernetes hỗ trợ cung cấp Secret dưới dạng biến môi trường hoặc volume. Khi dùng biến môi trường, giá trị đã nạp vào container không tự thay đổi trong tiến trình đang chạy sau khi Secret được cập nhật; thường cần tạo lại Pod để tiến trình nhận giá trị mới. Secret volume có thể được cập nhật theo cơ chế đồng bộ của kubelet, nhưng ứng dụng vẫn phải hỗ trợ đọc lại file. Jaeger không nên được giả định tự động nạp lại toàn bộ YAML hoặc mọi credential khi file thay đổi; hãy thực hiện rollout có kiểm soát sau khi xoay vòng secret.

## 8. Quản lý TLS và đường dẫn file

Thông tin bí mật không chỉ gồm username và password. Chứng thư client, private key, CA certificate, token xác thực receiver và thông tin xác thực giữa các thành phần cũng cần được quản lý.

Với backend hỗ trợ TLS, cấu hình Jaeger có thể tham chiếu file CA đã mount vào container:

~~~yaml
jaeger_storage:
  backends:
    primary:
      elasticsearch:
        server_urls:
          - "https://elasticsearch.monitoring.svc:9200"
        tls:
          ca_file: /etc/jaeger/certs/ca.crt
~~~

Nếu kết nối yêu cầu mutual TLS, cấu hình thêm client certificate và private key theo các trường TLS mà component storage hỗ trợ. Mount private key từ secret volume với quyền chỉ đọc và giới hạn container được phép truy cập. Không nhúng nội dung PEM vào YAML hoặc image.

Phân biệt đường dẫn trong container với đường dẫn trên máy host. Ví dụ, nếu file trên host nằm ở **./certs/ca.crt** và được mount vào **/etc/jaeger/certs/ca.crt**, Jaeger chỉ nhìn thấy đường dẫn bên trong container. Trong Kubernetes, đường dẫn phụ thuộc mountPath của Secret volume. Sai đường dẫn hoặc thiếu file thường làm component storage lỗi khi khởi tạo hoặc khi mở kết nối TLS.

## 9. Kiểm tra cấu hình và luân chuyển secret

Một quy trình triển khai nên có các bước:

1. Kiểm tra file YAML và tên component, backend được tham chiếu bởi query cùng exporter.
2. Kiểm tra các biến bắt buộc đã được cấp trong đúng container hoặc Pod.
3. Kiểm tra ConfigMap, Secret và volume mount có đúng namespace, tên key và đường dẫn không.
4. Chạy cấu hình trong môi trường test với cùng phiên bản Jaeger và backend tương ứng.
5. Kiểm tra log khởi động, receiver OTLP, exporter storage và API query; không in giá trị secret.
6. Sau khi thay đổi cấu hình hoặc credential, rollout tiến trình Jaeger và xác nhận kết nối lại thành công.

Các lệnh vận hành tham khảo:

~~~bash
docker compose config
docker compose logs --tail=100 jaeger
kubectl get configmap jaeger-config
kubectl get secret jaeger-storage-auth
kubectl rollout restart deployment/jaeger
kubectl rollout status deployment/jaeger
~~~

Không dùng **kubectl get secret -o yaml** hoặc lệnh tương tự để chia sẻ output có dữ liệu secret. Chỉ kiểm tra sự tồn tại và metadata khi cần; không giải mã rồi dán nội dung vào ticket. Với **docker compose config**, nhớ rằng kết quả nội suy có thể chứa password nếu biến được đưa vào Compose.

Khi xoay vòng mật khẩu Elasticsearch:

- Tạo credential mới với quyền tối thiểu và cập nhật secret store.
- Cấp giá trị mới cho Jaeger qua môi trường triển khai.
- Rollout các Pod hoặc container Jaeger để tiến trình đọc giá trị mới.
- Kiểm tra log kết nối và thử gửi trace mới, sau đó xác nhận query đọc được trace.
- Thu hồi credential cũ sau khi các tiến trình đã chuyển đổi.

Đối với chứng thư TLS, theo dõi cả ngày hết hạn và chuỗi CA. Thay file certificate nhưng không restart hoặc reload tiến trình có thể khiến kết nối tiếp tục sử dụng chứng thư cũ. Lập lịch xoay vòng và kiểm tra lại TLS sau mỗi lần thay đổi.

## 10. Các lỗi cấu hình thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Jaeger bỏ qua biến môi trường kiểu Jaeger v1 | Đang dùng tên biến legacy thay cho file YAML | Chuyển cấu hình sang YAML và dùng nội suy ${env:NAME} |
| Giá trị trong .env không xuất hiện trong container | File .env chỉ phục vụ nội suy Compose, chưa được chuyển qua environment/env_file | Khai báo rõ biến trong service hoặc dùng env_file phù hợp |
| Jaeger không kết nối được Elasticsearch | Biến endpoint sai, thiếu credential hoặc DNS không phân giải | Kiểm tra ES_ENDPOINT, quyền truy cập, DNS và log exporter/storage |
| Lỗi xác thực sau khi triển khai | Secret thiếu key, sai namespace hoặc giá trị chưa được nạp vào tiến trình | Kiểm tra secretKeyRef, tên key và rollout Pod |
| Lỗi TLS hoặc không tin cậy chứng thư | CA path sai, thiếu mount hoặc hostname không khớp certificate | Kiểm tra ca_file, volumeMount và SAN của certificate |
| Secret mới chưa có hiệu lực | Container vẫn giữ môi trường cũ hoặc tiến trình chưa đọc lại file | Rollout Jaeger sau khi cập nhật secret |
| Credential xuất hiện trong log hoặc output | Đã in cấu hình sau nội suy, environment hoặc secret | Xóa output nhạy cảm theo quy trình, giới hạn log access và thay credential nếu bị lộ |
| Query không thấy trace sau khi đổi môi trường | Collector ghi và query đọc hai backend khác nhau | Xác nhận tên backend và endpoint storage nhất quán |

## 11. Bài thực hành

Tạo một file YAML cho Jaeger v2 với OTLP receiver, batch processor, Elasticsearch storage exporter và query extension. Đưa endpoint Elasticsearch cùng địa chỉ bind vào biến môi trường; dùng biến bắt buộc cho username và password. Chạy thử trong Docker Compose bằng một bộ giá trị riêng cho development, sau đó đổi endpoint và credential sang bộ staging mà không sửa cấu trúc pipeline.

Tiếp theo, mount file YAML qua ConfigMap trong Kubernetes và cấp username/password qua Secret. Xác nhận Jaeger khởi động, nhận trace OTLP và truy vấn được trace trong UI. Thay password bằng một credential mới, rollout Deployment và xác nhận exporter kết nối lại. Cuối cùng, kiểm tra repository và log để chắc chắn không có giá trị secret thật bị ghi vào.

Kết quả mong đợi là người học phân biệt được file cấu hình Jaeger với biến môi trường của tiến trình, biết cách tổ chức giá trị theo môi trường, cấp secret cho Compose/Kubernetes, bảo vệ chứng thư TLS và thực hiện luân chuyển credential mà không làm mất kiểm soát cấu hình.

## 12. Tài liệu tham khảo

- [Jaeger v2.23 – Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/): file YAML, nội suy biến môi trường và cấu hình storage/query extension.
- [Jaeger v2.23 – Deployment](https://www.jaegertracing.io/docs/2.23/deployment/): nạp file cấu hình, chạy container và vận hành Jaeger.
- [OpenTelemetry Collector – Configuration](https://opentelemetry.io/docs/collector/configuration/): cấu trúc pipeline, environment variable expansion và config providers.
- [Docker Compose – Environment variables](https://docs.docker.com/compose/how-tos/environment-variables/): nội suy, env_file và thứ tự ưu tiên biến môi trường.
- [Docker Compose – Secrets](https://docs.docker.com/compose/how-tos/use-secrets/): cấp secret theo từng service và mount file trong container.
- [Kubernetes – Secrets](https://kubernetes.io/docs/concepts/configuration/secret/): sử dụng Secret qua volume hoặc biến môi trường và bảo vệ dữ liệu.
- [Kubernetes – Good practices for Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/): encryption at rest, RBAC và giới hạn quyền truy cập.
