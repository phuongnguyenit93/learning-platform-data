# Cấu hình DD_SERVICE, DD_ENV, DD_VERSION và địa chỉ Agent

Một ứng dụng Java có thể tạo traces nhưng xuất hiện dưới tên dịch vụ không mong muốn hoặc gửi tới một Agent không tồn tại trong network namespace của nó. Khi đó, dữ liệu khó được nối với logs và metrics, hoặc hoàn toàn không đến nơi cần xem.

Bốn nhóm cấu hình cần được làm rõ là danh tính service, môi trường, phiên bản artefact và địa chỉ bộ thu nhận. **`DD_SERVICE`, `DD_ENV`, `DD_VERSION` được cung cấp cho đúng JVM ứng dụng**, còn địa chỉ Agent phải phản ánh topology mà JVM thực sự dùng.

Bài học sử dụng Datadog Java tracer được nạp bằng Java agent. Những SDK hoặc đường OpenTelemetry khác có cấu hình riêng; không mặc định chúng đọc các biến trong bài theo cùng cách.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Chọn tên service ổn định cùng môi trường và version rõ nghĩa.
- Truyền cấu hình qua biến môi trường hoặc Java system properties.
- Nhận diện giá trị bị ghi đè và biến chỉ nằm ở một shell khác.
- Phân biệt chặng Java→Trace Agent với Agent→Datadog.
- Chọn host, port hoặc Unix domain socket theo mô hình triển khai.
- Đặt cấu hình ở container hoặc pod thực tế, không chỉ ở Agent.
- Xác nhận trace có đúng danh tính cùng đường gửi đầu cuối.

Chuẩn bị một ứng dụng Java/Spring Boot lab đã build, JDK cùng Java tracer tương thích và một Agent được phép nhận APM. Không cần sửa logic nghiệp vụ để học cách cấu hình.

## 2. Hai mặt phẳng cấu hình khác nhau

```mermaid
flowchart LR
    J[JVM ứng dụng với Java tracer] -->|Địa chỉ Agent: TCP hoặc socket phù hợp| A[Trace Agent]
    A -->|Site, API key và đích chuyển tiếp| D[Datadog organization]
    I[Service / env / version của ứng dụng] --> J
    C[Cấu hình Agent] --> A
```

| Thành phần | Cấu hình liên quan trong phạm vi bài |
| --- | --- |
| JVM ứng dụng | `DD_SERVICE`, `DD_ENV`, `DD_VERSION`, địa chỉ tracing tới Agent |
| Agent | APM receiver, phạm vi lắng nghe, site, API key và đường chuyển tiếp |
| Datadog | Quyền sản phẩm, ingestion, retention, query cùng phạm vi người xem |

Đặt `DD_SITE` đúng trên Agent không sửa được việc Java đang gửi tới `localhost` của một container khác. Đặt `DD_SERVICE` trên Agent cũng không tự truyền giá trị đó vào mọi JVM chạy trên node.

Trong mô hình qua Agent, ứng dụng không cần mang API key organization chỉ để gửi tracing cục bộ tới Agent. Key được quản lý ở thành phần thực sự chuyển dữ liệu tới Datadog theo thiết kế.

## 3. DD_SERVICE: danh tính logic của ứng dụng

Ví dụ:

```text
DD_SERVICE=checkout-api
```

Tên nên ổn định qua replica, pod và những phiên bản cùng dịch vụ. Nó giúp người vận hành tìm service, đọc lỗi/độ trễ và nối các tín hiệu có ngữ cảnh phù hợp.

| Lựa chọn | Đánh giá theo thiết kế minh họa |
| --- | --- |
| `checkout-api` | Danh tính dịch vụ rõ và ổn định |
| `checkout-api-pod-7c9d` | Thay đổi theo thực thể chạy, dễ chia vụn service |
| `checkout-api-2.4.0` | Trộn danh tính với version |
| `checkout-request-123` | Trộn dịch vụ với từng request |

Có thể có quy ước khác trong tổ chức, nhưng phải hiểu cách truy vấn cùng những phụ thuộc. Không đổi tên chỉ để giống một ví dụ trong bài nếu hệ đã có hợp đồng tên được sử dụng.

### Service không phải route

Một API có thể có nhiều resource như `GET /products` và `POST /orders`. Không cần đổi service theo từng endpoint. Resource cùng operation có vai trò phân biệt công việc trong service.

### Service của ứng dụng khác mọi dependency span

Một số integration có cách đặt tên hoặc mapping riêng cho phụ thuộc. Khi đặt service cho JVM, kiểm tra span server cùng những spans liên quan theo cơ chế tracer, không mặc định mọi node trong trace đều trở thành cùng một service.

Nếu cần service mapping, đó là cấu hình khác cần được thiết kế cùng danh tính phụ thuộc. Không dùng mapping để che lỗi nhiều tên chưa được khoanh vùng.

## 4. DD_ENV: môi trường của dữ liệu ứng dụng

Ví dụ:

```text
DD_ENV=staging
```

Chọn tập giá trị chuẩn, chẳng hạn `lab`, `staging`, `production` theo quy ước. `prod` và `production` là hai chuỗi khác nhau; chúng không tự được hợp nhất vì cùng ý nghĩa với con người.

Một service có thể giữ cùng tên qua nhiều môi trường:

```text
service:checkout-api env:staging
service:checkout-api env:production
```

Khi điều tra, luôn giữ môi trường đúng. Lỗi thử ở staging có thể làm sai đánh giá production nếu query bỏ env.

### Env không chọn organization

`DD_ENV=production` không chuyển dữ liệu sang một organization hoặc site production. Đích phụ thuộc Agent cùng thông tin xác thực và cấu hình của đường gửi.

Cũng không dùng env như lời khẳng định quyền truy cập bắt buộc. Quyền dữ liệu cần được quản trị bằng những cơ chế sản phẩm phù hợp.

## 5. DD_VERSION: phiên bản artefact đang chạy

Ví dụ:

```text
DD_VERSION=2.4.0
```

Version cần truy ngược được tới artefact, commit hoặc bản phát hành theo quy ước tổ chức. Không nên thay theo từng request hoặc dùng thời điểm hiện tại của mỗi lần gọi.

Những dạng có thể được chọn theo hợp đồng nội bộ:

```text
2.4.0
git-a1b2c3d
release-2026-11-29-01
```

Không có một dạng duy nhất bắt buộc cho mọi dự án. Điều quan trọng là giá trị ổn định, được cung cấp từ nguồn triển khai và có ý nghĩa rõ.

### Version của đúng service

Checkout bản 2.4.0 gọi payment bản 7.1.0 thì hai service có version riêng. Context tracing nối quan hệ request, không yêu cầu sao chép version checkout thành version payment.

### Version khác replica hoặc rollout instance

Nhiều pod có thể chạy cùng một artefact. Nếu cần theo dõi đợt rollout riêng, dùng metadata phù hợp và không nhầm nó với danh tính mã.

Một image tag bị ghi đè bằng nội dung khác có thể không đủ nhận diện artefact. Giữ digest hoặc bản ghi build theo nhu cầu tái hiện, rồi cấp version tương ứng vào dữ liệu ứng dụng.

## 6. Bộ ba giúp kết nối tín hiệu nhưng không tự tạo mọi liên kết

`env`, `service`, `version` là nền tảng của unified service tagging trong Datadog. Khi được áp dụng nhất quán, chúng giúp so sánh rollout và chuyển giữa các nguồn dữ liệu cùng phạm vi.

Tuy nhiên:

- Tracer phải nhận cấu hình ở JVM.
- Logs phải có metadata hoặc pipeline phù hợp.
- Metrics cần tag theo cơ chế nguồn và enrichment được hỗ trợ.
- Container hoặc pod labels cần được cung cấp đúng nơi.

Đặt ba biến trong một JVM không tự cấu hình mọi nguồn logs hay custom metrics trên host.

Để đi từ một log tới trace của đúng request, còn cần context/ID tương thích và dữ liệu trace thực sự được giữ. Cùng service/env chỉ giới hạn tập, không nhận diện duy nhất lần xử lý.

## 7. Cấu hình bằng biến môi trường trong PowerShell

Tại thư mục có ứng dụng lab cùng Java tracer đã chọn:

```powershell
$env:DD_SERVICE = 'checkout-api'
$env:DD_ENV = 'lab'
$env:DD_VERSION = '2.4.0-lab'
$env:DD_AGENT_HOST = '127.0.0.1'
$env:DD_TRACE_AGENT_PORT = '8126'

java '-javaagent:./dd-java-agent.jar' -jar './app.jar'
```

`app.jar` và `dd-java-agent.jar` là tên artefact mẫu; dùng đúng đường dẫn của lab. Cấu hình giả định Trace Agent thực sự có thể nhận tại loopback TCP 8126 từ JVM này.

### Phạm vi của biến

Các giá trị thuộc phiên shell hiện tại cùng những tiến trình được tạo nhận môi trường từ đó. Chúng không tự thay môi trường của:

```text
Một JVM đã chạy trước đó.
Một Windows service khởi động qua service manager.
Một run configuration trong IDE chưa nhận môi trường đó.
Một container đã được tạo riêng.
Một pod trên cluster.
```

Đặt biến rồi gọi HTTP vào một service cũ không phải kiểm tra cấu hình mới. Cần khởi động hoặc cập nhật đúng workload theo cơ chế triển khai.

### Tránh áp rộng ngoài dự kiến

Nếu đặt DD_SERVICE toàn máy, nhiều ứng dụng Java khởi động sau có thể nhận cùng tên ngoài ý định. Ưu tiên phạm vi tiến trình, service hoặc workload theo thiết kế.

Khi kết thúc lab, đóng phiên hoặc dọn những biến thử theo cách quản lý môi trường của bạn trước khi khởi động ứng dụng khác.

## 8. Cấu hình bằng Java system properties

Một hình dạng tương ứng cho Java tracer:

```text
java -Ddd.service=checkout-api -Ddd.env=lab -Ddd.version=2.4.0-lab -Ddd.agent.host=127.0.0.1 -Ddd.trace.agent.port=8126 -javaagent:/opt/observability/dd-java-agent.jar -jar /app/app.jar
```

Đây là một dòng lệnh minh họa. Đường dẫn theo hệ điều hành và môi trường thực tế; hãy quote toàn bộ tùy chọn khi shell cần bảo vệ khoảng trắng.

Các tùy chọn JVM phải xuất hiện trước `-jar` cùng artefact. Những đối số đặt sau tên JAR có thể được chuyển tới ứng dụng thay vì trở thành system properties của JVM.

### Ưu tiên cấu hình cần được hiểu

Với những cấu hình Java tracer hỗ trợ, Java system properties có thể có ưu tiên hơn biến môi trường tương ứng. Vì vậy, nếu môi trường ghi `DD_SERVICE=checkout-api` nhưng lệnh JVM có `-Ddd.service=legacy-api`, cần kiểm tra giá trị có hiệu lực chứ không chỉ env.

Ngoài ra có thể có nguồn cấu hình khác hoặc khả năng quản lý từ xa cho những lựa chọn được hỗ trợ. Thứ tự cùng khả năng cập nhật phải theo phiên bản tracer và tùy chọn cụ thể.

Một nguyên tắc vận hành đơn giản là quản lý mỗi giá trị từ nguồn rõ ràng và tránh những bản sao mâu thuẫn.

## 9. Spring application.yml không thay cấu hình tracer lúc JVM khởi động

Một ứng dụng có thể có:

```yaml
spring:
  application:
    name: checkout-api
```

Thuộc tính Spring này có mục đích trong ứng dụng. Không mặc định mọi phiên bản tracer sẽ dùng nó như DD_SERVICE hoặc rằng mọi key `dd.*` đặt trong `application.yml` tự trở thành Java system property.

Java agent được nạp theo lifecycle JVM; Spring đọc cấu hình ứng dụng theo lifecycle framework. Hai cơ chế có thể tương tác qua những khả năng hỗ trợ, nhưng không phải một namespace duy nhất.

Để có kết quả rõ, cung cấp service/env/version bằng cơ chế Java tracer được hỗ trợ và kiểm tra giá trị cuối. Nếu dựa vào một fallback tự động, ghi rõ điều kiện và phiên bản đã xác nhận.

### Spring profiles khác DD_ENV

`spring.profiles.active=staging` có thể chọn cấu hình Spring. Nó không tự chứng minh tracing đã có `env:staging`.

Nếu muốn hai giá trị đồng bộ, phát chúng từ cùng nguồn triển khai theo quy ước và kiểm tra riêng cả hai. Không coi tên profile là một cơ chế định tuyến Datadog.

## 10. JAVA_TOOL_OPTIONS cần phạm vi có chủ đích

Một môi trường có thể dùng `JAVA_TOOL_OPTIONS` để bổ sung tùy chọn JVM theo cơ chế Java. Cách này có thể được dùng bởi một nền tảng triển khai hoặc công cụ tự đưa agent vào tiến trình.

Cần kiểm tra:

- Những JVM nào kế thừa biến đó?
- Có Java agent đã được thêm sẵn không?
- Lệnh ứng dụng có tiếp tục thêm cùng agent lần nữa không?
- Có system properties cũ ghi đè bộ ba mong muốn không?
- Output khởi động có làm lộ những giá trị không cần thiết không?

Không ghi đè toàn bộ JAVA_TOOL_OPTIONS của môi trường dùng chung để thêm một tracer lab. Nó có thể chứa những tùy chọn cần thiết khác.

Nếu nền tảng đã có cơ chế inject tracer, xác nhận cấu hình có hiệu lực trước khi thêm thủ công để tránh instrumentation trùng.

## 11. Địa chỉ Agent bằng TCP

Một cặp cấu hình thường dùng trong Java tracer:

```text
DD_AGENT_HOST=127.0.0.1
DD_TRACE_AGENT_PORT=8126
```

Đây là địa chỉ nhìn từ JVM. Port 8126 là giá trị thường gặp của đầu vào APM, không phải bảo đảm mọi Agent đang lắng nghe tại đó.

### Không nhầm các đầu vào

| Địa chỉ hoặc giá trị | Vai trò |
| --- | --- |
| Host/port APM receiver | JVM gửi dữ liệu tracing tới Agent |
| Port DogStatsD, thường là UDP 8125 trong những triển khai tương ứng | Đầu vào custom metrics theo giao thức khác |
| `DD_SITE` của Agent | Chọn site Datadog cho đường chuyển tiếp theo cấu hình |
| URL giao diện Datadog | Người dùng mở ứng dụng web |

Không đặt URL giao diện vào `DD_AGENT_HOST`. Không gửi tracing tới cổng DogStatsD chỉ vì cùng thuộc Agent.

`DD_AGENT_HOST` có thể còn được những client hoặc tính năng khác sử dụng theo cấu hình của chúng. Trong bài, cần kiểm chứng rõ đầu vào tracing với port hoặc URL tương ứng.

## 12. Dùng DD_TRACE_AGENT_URL khi cần URL đích rõ ràng

Java tracer có khả năng cấu hình URL Agent cho những đường được hỗ trợ, ví dụ TCP:

```text
DD_TRACE_AGENT_URL=http://127.0.0.1:8126
```

URL đích có thể có ưu tiên hơn cặp host/port tương ứng theo cấu hình Java tracer. Nếu một URL cũ vẫn còn, đổi DD_AGENT_HOST chưa chắc đổi nơi JVM thực sự gửi.

Trước khi sửa, kiểm tra cả system property URL, env URL cùng những nguồn có hiệu lực. Không để nhiều lựa chọn mâu thuẫn mà dựa vào việc người đọc nhớ thứ tự.

### URL riêng không đồng nghĩa trực tiếp tới Datadog API

Trong mô hình này, URL trỏ tới Trace Agent hoặc bộ thu nhận được hỗ trợ, không phải tùy tiện thay thành API intake cloud rồi đưa API key vào JVM.

Nếu cần một kiến trúc khác, theo hợp đồng của kiến trúc đó. Không chuyển mô hình thu thập bằng một lần thay hostname mà bỏ qua protocol, xác thực và khả năng xử lý.

### TLS hoặc proxy theo thiết kế

Một đường qua proxy hoặc receiver có TLS cần cấu hình tương thích được hỗ trợ. Không bỏ xác minh đích để làm lỗi kết nối biến mất.

Không đưa credential vào URL nếu cơ chế không yêu cầu hoặc không quản lý phù hợp; URL có thể xuất hiện trong log và thông tin cấu hình.

## 13. Unix domain socket là một lựa chọn theo nền tảng

Trên những môi trường cùng phiên bản hỗ trợ, một ví dụ URL socket:

```text
DD_TRACE_AGENT_URL=unix:///var/run/datadog/apm.socket
```

Cần có đủ:

- Agent được cấu hình tạo và nhận qua socket đó.
- JVM nhìn thấy đúng socket qua filesystem hoặc mount.
- Quyền truy cập phù hợp.
- Runtime và tracer hỗ trợ cơ chế đó.
- Vòng đời socket cùng container/pod được quản lý đúng.

Không chỉ tạo một file cùng tên rồi coi đó là socket hoạt động. Không đưa một path chỉ có trong container Agent vào JVM khác nếu chưa được chia sẻ.

### Socket không thay mọi yêu cầu khác

Nó thay đường kết nối cục bộ theo mô hình phù hợp, nhưng không sửa API key của Agent, site, retention hoặc missing instrumentation.

Nếu Agent restart và socket được tạo lại, kiểm tra ứng dụng còn kết nối được theo cơ chế hỗ trợ. Không dùng một lần kiểm tra file tồn tại làm bằng chứng gửi traces thành công.

## 14. Host, container và pod: localhost có nghĩa khác nhau

| Topology | Địa chỉ cần xem xét | Điều kiện phải có |
| --- | --- | --- |
| Java và Agent cùng network namespace trên host | Loopback cùng port receiver | Agent lắng nghe và JVM truy cập được |
| Java trên host, Agent trong container | Port publish trên host theo cấu hình | Protocol cùng phạm vi publish đúng |
| Java và Agent ở hai container cùng mạng | Tên service Agent cùng port trong mạng đó | DNS, listener và network policy phù hợp |
| Java cùng pod với Agent sidecar | Loopback có thể phù hợp do chia sẻ network namespace | Receiver sidecar được bật đúng |
| Agent theo node | Cơ chế node receiver, socket hoặc đường được triển khai hỗ trợ | Pod tìm đúng Agent và chính sách mạng cho phép |

`localhost` trong container riêng thường trỏ về chính network namespace của container đó, không tự tới container Agent khác.

Tên `agent` trong Compose cũng chỉ có nghĩa khi đúng mạng có service tương ứng. Không dùng nó như hostname chung của mọi cluster.

### Không mở rộng listener để đoán sửa

Nếu Agent cần nhận từ workload khác, cấu hình phạm vi lắng nghe và mạng theo kiến trúc. Một lựa chọn như nhận non-local APM cần được đánh giá ở đúng Agent.

Không publish receiver công khai chỉ để thử một địa chỉ. Giữ phạm vi kết nối cần thiết và xác thực những lớp liên quan theo thiết kế.

## 15. Ví dụ cấu hình container ứng dụng

Fragment Compose minh họa, giả định image đã chứa app cùng Java tracer ở các đường nêu:

```yaml
services:
  app:
    image: '<app-image-da-duoc-build-va-phe-duyet>'
    command:
      - java
      - -javaagent:/opt/observability/dd-java-agent.jar
      - -jar
      - /app/app.jar
    environment:
      DD_SERVICE: checkout-api
      DD_ENV: lab
      DD_VERSION: "2.4.0-lab"
      DD_AGENT_HOST: agent
      DD_TRACE_AGENT_PORT: "8126"
```

Đây chưa phải Compose hoàn chỉnh. Service Agent phải tồn tại trên mạng phù hợp, APM receiver cần nhận kết nối và đường chuyển tiếp phải được cấu hình.

Không truyền API key Datadog cho app trong mô hình qua Agent này. Secret thuộc Agent được cấp riêng theo cơ chế triển khai.

### Cập nhật env cần workload nhận lại

Sửa file Compose không tự đổi môi trường container đang chạy. Cần cập nhật hoặc tạo lại workload theo quy trình, rồi xác nhận cấu hình mới.

Một thao tác restart container cũ có thể vẫn dùng môi trường đã gắn lúc container được tạo. Đừng chỉ nhìn file đã sửa để đánh dấu hoàn tất.

## 16. Ví dụ Kubernetes từ labels tới JVM

Fragment pod template minh họa cách thống nhất bộ ba:

```yaml
spec:
  template:
    metadata:
      labels:
        tags.datadoghq.com/service: checkout-api
        tags.datadoghq.com/env: staging
        tags.datadoghq.com/version: "2.4.0"
    spec:
      containers:
        - name: app
          env:
            - name: DD_SERVICE
              valueFrom:
                fieldRef:
                  fieldPath: metadata.labels['tags.datadoghq.com/service']
            - name: DD_ENV
              valueFrom:
                fieldRef:
                  fieldPath: metadata.labels['tags.datadoghq.com/env']
            - name: DD_VERSION
              valueFrom:
                fieldRef:
                  fieldPath: metadata.labels['tags.datadoghq.com/version']
```

Fragment chưa gồm image, cách nạp tracer hoặc địa chỉ Agent. Những phần đó cần theo mô hình node/sidecar/socket đã chọn.

Đặt labels ở pod template giúp những pod mới nhận metadata. Chỉ đặt labels trên metadata cấp ngoài Deployment không tự tạo cùng labels trên mọi pod.

### Cơ chế tự inject có thể đã làm một phần

Nếu dùng admission hoặc công cụ triển khai để đưa tracer và biến vào workload, kiểm tra pod thực tế sau mutation. Không thêm thủ công cùng giá trị nếu nó gây xung đột mà chưa có mục đích.

Địa chỉ lấy từ node IP chỉ có ích khi Agent thật sự có receiver reachable theo topology. Một field IP không tự mở cổng hoặc tạo quyền mạng.

Biến môi trường của tiến trình không tự cập nhật chỉ vì label hoặc Secret đổi. Xác nhận cách rollout và nhận cấu hình của workload.

## 17. Kiểm tra cấu hình không làm lộ secret

Trong một shell lab, chỉ xem những trường cần thiết:

```powershell
[pscustomobject]@{
    Service = $env:DD_SERVICE
    Environment = $env:DD_ENV
    Version = $env:DD_VERSION
    AgentHost = $env:DD_AGENT_HOST
    TraceAgentPort = $env:DD_TRACE_AGENT_PORT
    TraceAgentUrlProvided = -not [string]::IsNullOrWhiteSpace($env:DD_TRACE_AGENT_URL)
}
```

Kết quả chỉ là môi trường shell này, chưa là cấu hình có hiệu lực của một JVM khác. System properties hoặc những nguồn khác có thể còn ưu tiên.

Đọc thông tin khởi tạo tracer, command/run configuration được phép và trạng thái workload để đối chiếu. Không dump toàn bộ env hoặc JVM properties nếu có khả năng chứa credential ứng dụng.

### Bộ ba không nên mang secret

Service, env và version là metadata được dùng rộng để tìm kiếm cùng chia sẻ. Không đặt token, email người dùng hoặc thông tin cá nhân vào chúng.

Địa chỉ Agent cũng cần được chia sẻ theo phạm vi phù hợp; nếu endpoint có dữ liệu nhạy cảm trong chuỗi, che trước khi đưa vào báo cáo.

## 18. Kiểm chứng bằng request mới

Một quy trình:

1. Ghi artefact, version và tiến trình đang được thử.
2. Xác nhận tracer đã nạp cùng bộ cấu hình có hiệu lực.
3. Xác nhận Agent receiver theo đúng topology.
4. Tạo một ít request lab có timestamp rõ.
5. Kiểm tra lỗi kết nối hoặc export liên quan.
6. Kiểm tra Agent nhận cùng chuyển tiếp APM.
7. Tìm trace ở đúng organization, site và khoảng thời gian.
8. Đọc service, env, version trên span ứng dụng cần xác nhận.
9. Đối chiếu resource cùng operation để không chọn nhầm một span phụ thuộc.

Một query scope minh họa:

```text
service:checkout-api env:lab version:2.4.0-lab
```

Sử dụng những filter tương ứng mà công cụ tìm kiếm hỗ trợ. Nếu chưa thấy, giảm những điều kiện đang nghi sai theo từng bước rồi đọc giá trị thật trên span.

Không tăng sampling toàn production để thử một cấu hình lab. Xác định chính sách thu thập phù hợp phạm vi thử cùng những giới hạn có thể ảnh hưởng việc nhìn thấy request.

### HTTP thành công chưa là telemetry thành công

Request có thể trả 200 khi tracer không nạp hoặc không nối được Agent. Xác nhận dữ liệu cuối, không chỉ chức năng HTTP.

Ngược lại, nếu Agent đã nhận nhưng indexed search không có, kiểm tra live/ingestion/retention và quyền trước khi sửa một hostname vốn đã đúng.

## 19. Những lỗi cấu hình thường gặp

| Hiện tượng | Hướng kiểm tra |
| --- | --- |
| Service vẫn là tên cũ | System property, env thật của JVM, cấu hình inject hoặc tiến trình chưa nhận thay đổi |
| Env đúng ở Agent nhưng sai ở Java | Hai tiến trình nhận cấu hình riêng |
| Version không đổi sau rollout | Nguồn build/deploy, pod thực tế và giá trị còn bị ghi đè |
| Đổi host nhưng JVM vẫn gửi nơi cũ | URL Agent riêng hoặc system property có ưu tiên |
| Java container gửi tới loopback nhưng Agent ở container khác | Network namespace, tên service và receiver reachable |
| Socket path tồn tại nhưng không gửi được | Loại socket, mount, quyền, cấu hình Agent cùng hỗ trợ runtime |
| APM lỗi khi trỏ cổng 8125 | Nhầm đầu vào DogStatsD với tracing |
| Có tracer nhưng không trace | Instrumentation, request thật, sampling, export và query |
| Cây trace có service/phiên bản lẫn | Cấu hình phạm vi quá rộng hoặc danh tính nguồn bị gán sai |
| Spring profile đúng nhưng env APM không đúng | Hai cơ chế chưa được đồng bộ theo thiết kế |

Không đổi API key để sửa localhost sai trong container. Không đổi tên service để làm một endpoint kết nối được.

## 20. Thay đổi bộ ba cần kiểm tra downstream

Đổi service có thể chia dữ liệu cũ và mới thành hai danh tính. Đổi env có thể làm dashboard production không còn nhận dữ liệu mới. Version sai làm so rollout không có cơ sở.

Kiểm kê:

- Query cùng saved view.
- Dashboard và monitor.
- Logs/metrics có cùng ngữ cảnh.
- Bản ghi triển khai.
- Service mapping hoặc quy tắc sampling theo tên.
- Những tài liệu điều tra dựa vào tên cũ.

Ghi mốc và phạm vi rollout. Dữ liệu lịch sử không tự đổi tag theo cấu hình mới.

Nếu tăng nhiều tên service hoặc đưa ID động vào version, cần đánh giá danh mục dữ liệu cùng những metrics được tạo. Không suy chi phí chính xác từ một tag, nhưng cũng không coi metadata miễn ảnh hưởng chỉ vì nó nằm trên trace.

## 21. Mẫu hợp đồng cấu hình JVM

```text
Ứng dụng / môi trường / owner:
JDK, Java tracer và artefact:
Cách nạp tracer:

Service chuẩn:
Env chuẩn:
Version và nguồn build/deploy:
Nguồn cấu hình: env / system properties / cơ chế khác
Những nơi có thể ghi đè:
Cách tiến trình nhận cập nhật:

Topology JVM → Agent:
Host/port hoặc URL/socket có hiệu lực:
Receiver Agent và phạm vi lắng nghe:
Quyền mạng hoặc filesystem cần thiết:
Agent → site/organization, ghi bằng tham chiếu không bí mật:

Request lab và khoảng UTC:
Trace cùng bộ ba đã xác nhận:
Lỗi hoặc giới hạn còn tồn tại:
Downstream phụ thuộc:
Mốc thay đổi và người phụ trách:
```

Mẫu không chứa API key hoặc mật khẩu. Nó giúp người khác tìm đúng tiến trình cùng đường dữ liệu thay vì suy từ một file cấu hình.

## 22. Bài tập thực hành tư duy

Một app container có `DD_SERVICE=checkout-api`, nhưng lệnh JVM có `-Ddd.service=legacy-api`. Agent ở container khác cùng mạng. Ứng dụng dùng `DD_AGENT_HOST=127.0.0.1` trong khi `DD_TRACE_AGENT_URL` còn trỏ một địa chỉ cũ. Người vận hành sửa `spring.application.name` và restart container cũ, rồi kết luận Datadog không nhận service mới.

Hãy trả lời:

1. Những nguồn cấu hình nào có thể quyết định service cuối?
2. Vì sao sửa Spring property chưa đủ để xác nhận cấu hình tracer?
3. URL Agent cũ có thể ảnh hưởng cặp host/port thế nào?
4. Loopback trong app container có đang trỏ đúng Agent không?
5. Cần thay đổi nguồn deployment và nhận cấu hình vào workload ra sao?
6. Vì sao đặt DD_ENV trên Agent không tự cấu hình env của JVM?
7. Bạn sẽ kiểm trace mới với những scope cùng field nào?
8. Dashboard, sampling rule hoặc logs nào có thể còn phụ thuộc tên cũ?

Bài làm đạt yêu cầu khi phân biệt tiến trình, ưu tiên cấu hình và topology, không chỉ sửa những tên nhìn giống nhau.

## 23. Tự kiểm tra

1. DD_SERVICE, DD_ENV và DD_VERSION trả lời ba câu hỏi định danh nào?
2. Vì sao không đưa pod ID hoặc request ID vào service name?
3. Version của caller có được gán cho mọi downstream trong trace không?
4. Env, Spring profile và site khác nhau ở mục đích nào?
5. System properties và biến môi trường có thể tạo xung đột ra sao?
6. JAVA_TOOL_OPTIONS cần được quản lý ở phạm vi nào để tránh nạp trùng hoặc đổi nhiều JVM ngoài ý định?
7. DD_TRACE_AGENT_URL khác host/port ở cách chọn đích và ưu tiên cần kiểm tra thế nào?
8. Khi nào loopback, service name hoặc Unix socket là lựa chọn phù hợp?
9. Những bằng chứng nào xác nhận danh tính đúng cùng trace đi hết đường tới Datadog?

Hãy trả lời bằng một JVM cụ thể, cấu hình có hiệu lực và một trace mới. Bộ ba định danh cùng địa chỉ Agent chỉ có giá trị khi đúng tiến trình nhận chúng và dữ liệu thực tế phản ánh đúng môi trường triển khai.
