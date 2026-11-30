# Thu thập container metrics và metadata

## 1. Mục tiêu học tập

Một container đang dùng nhiều CPU chỉ trở thành thông tin vận hành hữu ích khi biết nó thuộc service nào, version nào, chạy trên node nào và có giới hạn tài nguyên ra sao. Metrics cho biết mức dùng; metadata giúp gắn số đo đó với workload và vòng đời thực tế.

Hai phần có thể hỏng độc lập. Agent có thể nhìn thấy tên container nhưng không đọc được số đo cgroup. Ngược lại, CPU metrics có thể tới Datadog nhưng thiếu service tag, làm việc đối chiếu với traces khó khăn.

Sau bài này, bạn có thể:

- Mô tả nguồn container metrics, metadata và cách Agent kết hợp chúng.
- Chọn topology thu thập phù hợp với Docker, containerd, Kubernetes hoặc môi trường được quản lý.
- Kiểm tra runtime socket, host views, cgroup và quyền truy cập cần thiết.
- Cấu hình service/env/version cùng mapping labels thành tags có phạm vi rõ.
- Phân biệt container usage, limit, lifecycle và dữ liệu ứng dụng.
- Kiểm chứng bằng hai workload, thay đổi tải nhỏ và một lần restart có kế hoạch.

Ví dụ cài đặt tập trung vào Linux Docker Engine để dễ xác định phạm vi. Windows, rootless runtimes, Docker Desktop, Kubernetes và serverless cần hướng dẫn tương thích riêng. Không áp dụng cùng mount, socket hoặc quyền cho mọi nền tảng.

## 2. Hai dòng dữ liệu gặp nhau ở container identity

```mermaid
flowchart LR
    A[Runtime và thông tin vòng đời] --> M[Metadata: ID image labels trạng thái]
    B[Kernel cgroup và nguồn tài nguyên] --> R[Metrics: CPU memory I/O network]
    M --> C[Agent nhận diện container]
    R --> C
    C --> D[Thêm tags và gửi dữ liệu]
    D --> E[Datadog: lọc workload và điều tra]
```

Sơ đồ là mô hình khái niệm. Nguồn thật có thể gồm runtime API, cgroup, kubelet hoặc thành phần nền tảng khác theo integration.

Container ID là một khóa nhận diện quan trọng cho lần tồn tại cụ thể. Nhưng service name nên ổn định qua nhiều container thay thế nhau. Dùng hai lớp này cùng nhau giúp vừa xem tổng thể service, vừa điều tra một instance bất thường.

Không dùng tên container của Agent làm hostname cho mọi dữ liệu ứng dụng. Agent là thành phần thu; workload là thực thể được quan sát. Chúng có thể chia sẻ host nhưng không phải cùng container hoặc cùng service.

## 3. Metrics, metadata và lifecycle khác nhau

| Loại dữ liệu | Ví dụ | Vai trò |
|---|---|---|
| Usage metrics | CPU, memory, read/write, network | Mức dùng tài nguyên |
| Limits/cấu hình | CPU quota, memory limit | Mẫu số và điều kiện giới hạn |
| Metadata định danh | Container ID, image, pod/node, service | Liên kết số đo với thực thể |
| Labels/tags | Env, team, version, workload | Lọc, group-by, ownership |
| Lifecycle | Start, stop, restart, exit, OOM nếu có | Giải thích việc xuất hiện, mất dữ liệu hoặc reset |
| Application telemetry | Request latency, errors, traces, logs | Tác động và hành vi bên trong ứng dụng |

Có metadata không tự chứng minh đã thu đủ usage. Có container usage không tự tạo HTTP traces hoặc application logs. Mỗi nguồn cần cấu hình và kiểm chứng riêng.

Một image tag cũng không phải lúc nào là version artifact đáng tin cậy: `latest` có thể trỏ tới nội dung thay đổi. Service version nên được quản lý theo bản phần mềm thực sự chạy.

## 4. Chọn nơi đặt thành phần thu thập

| Môi trường | Điểm thiết kế cần xác định |
|---|---|
| Docker Engine trên host | Agent có nhìn đúng runtime và tài nguyên host không? |
| containerd hoặc runtime khác | Integration cùng endpoint/runtime namespace có phù hợp không? |
| Kubernetes | Thu usage theo node và lấy metadata/state của cluster theo kiến trúc hỗ trợ |
| Docker Desktop | Linux VM hoặc lớp ảo hóa nào thực sự chạy containers? |
| Rootless runtime | Socket, quyền và cgroup visibility khác gì rootful? |
| Môi trường không quản lý host | Dùng cơ chế nền tảng/sidecar/task integration được hỗ trợ, coverage nào còn thiếu? |

Đừng cài một Agent vào từng application container theo thói quen để đo lại cùng host. Chọn topology có quyền sở hữu và phạm vi rõ.

Trong Kubernetes, thành phần cấp cluster và thành phần cấp node có vai trò khác nhau. Nhìn thấy metadata Deployment không tự có nghĩa đã có usage của mọi container. Thu resource state như replica hoặc cấu hình limit cũng khác đo mức sử dụng thực tế.

Một mô hình sidecar có thể phù hợp ở nền tảng nhất định, nhưng không tự nhìn được mọi sibling container nếu không có cơ chế được nền tảng hỗ trợ.

## 5. Điều kiện truy cập runtime và kernel

Trước khi khởi động, ghi:

```text
OS, runtime và version:
Cgroup v1 hay v2 nếu liên quan:
Agent version và kiểu cài:
Runtime socket/endpoint thật:
Host proc/cgroup views cần đọc:
Namespace của Agent:
Quyền và chính sách môi trường:
Đường gửi tới đúng Datadog site:
```

Trên Linux, cgroups cung cấp thông tin liên quan tới nhóm tiến trình và tài nguyên; layout giữa v1/v2 khác nhau. Runtime metrics không chỉ đến từ tên container. [Docker Runtime Metrics](https://docs.docker.com/engine/containers/runmetrics/).

Nếu Agent chỉ nhìn filesystem riêng của nó, một đường `/proc` hoặc cgroup trong container có thể không đại diện toàn host. Nếu socket trỏ nhầm daemon, danh sách container có thể không phải workload bạn đang điều tra.

Không sửa bằng cách cấp mọi quyền hoặc bật privileged cho mọi môi trường. Xác định nguồn nào đang bị thiếu, rồi dùng cách triển khai được hỗ trợ với phạm vi cần thiết.

## 6. Ví dụ khởi động Agent cho lab Linux Docker

Ví dụ shell sau giả định `DD_SITE`, `DD_API_KEY` và `DD_AGENT_IMAGE` đã được cấp cho môi trường chạy. `DD_AGENT_IMAGE` cần là image Datadog Agent chính thức với version tương thích đã chọn. Không ghi key thật vào bài lệnh hoặc source.

```sh
docker run --detach \
  --name dd-agent-lab \
  --env DD_SITE \
  --env DD_API_KEY \
  --pid=host \
  --cgroupns=host \
  --mount type=bind,source=/proc,target=/host/proc,readonly \
  --mount type=bind,source=/sys/fs/cgroup,target=/host/sys/fs/cgroup,readonly \
  --mount type=bind,source=/var/run/docker.sock,target=/var/run/docker.sock,readonly \
  "$DD_AGENT_IMAGE"
```

Các lớp host PID/cgroup view và mounts trong ví dụ phục vụ mô hình Agent container trên Linux Docker Engine. Đối chiếu bản cài chuẩn cho nền tảng tại [Datadog Docker Agent](https://docs.datadoghq.com/containers/docker/) trước khi sử dụng. Đây chưa phải cấu hình bật mọi logs, APM hoặc integration ứng dụng.

Bind mount socket ở chế độ read-only không biến Docker API thành API chỉ đọc. Quyền truy cập runtime socket cần được quản lý theo cơ chế môi trường; khi dùng proxy hoặc đường thay thế, phải giữ đủ thao tác thu thập cần thiết. [Docker socket access](https://docs.datadoghq.com/security/default_rules/j9z-sms-f3m/).

Trong lab, tên Agent phải chưa bị chiếm. Nếu đã có Agent quản lý host, kiểm tra cách mở rộng cấu hình hiện tại thay vì chạy thêm một bộ thu trùng.

## 7. Kiểm tra Agent thấy đúng container

Sau khi thành phần thu chạy, cần bằng chứng theo thứ tự:

1. Agent kết nối được runtime mong muốn.
2. Danh sách container có workload cần xem.
3. Container identity gắn được với số đo tài nguyên.
4. Metadata/tags đúng với workload.
5. Dữ liệu được gửi và truy vấn trong Datadog.

Dùng trạng thái Agent, check/integration tương ứng và thông tin chẩn đoán được hỗ trợ. Không chỉ dựa vào một health check tổng quát.

Một số lệnh đọc cho lab Docker, khi được phép thao tác trên daemon đó:

```sh
docker ps --no-trunc
docker stats --no-stream <CONTAINER_ID>
docker exec dd-agent-lab agent status
```

Đây là điểm bắt đầu đối chiếu, không phải kiểm chứng đầy đủ. `docker stats` và Datadog có thể khác cửa sổ, công thức memory hoặc chuẩn hóa CPU. Không yêu cầu hai giá trị tức thời giống tuyệt đối trước khi hiểu semantics.

Tránh xuất toàn bộ `docker inspect` rồi chia sẻ không lọc; environment và metadata có thể chứa dữ liệu không cần cho điều tra. Chọn các trường identity/labels cần kiểm tra.

## 8. Tên metric và đơn vị

Các namespace có thể gồm `container.*`, `docker.*` hoặc `containerd.*` theo nguồn. Đừng đổi tên trong query rồi coi đơn vị giữ nguyên.

Ví dụ từ dữ liệu container integration:

| Metric | Đơn vị/ý nghĩa cần xác nhận |
|---|---|
| `container.cpu.usage` | Mức dùng CPU, nanocore |
| `container.cpu.limit` | CPU limit, nanocore |
| `container.memory.usage` | Tổng memory usage theo nguồn, bytes |
| `container.memory.limit` | Memory limit, bytes |
| `container.memory.rss` | RSS theo nguồn, bytes |
| `container.uptime` | Thời gian từ lúc container khởi động, seconds |

Danh sách đầy đủ cùng điều kiện platform/cấu hình nằm tại [Container data collected](https://docs.datadoghq.com/containers/docker/data_collected/).

Một số số đo bổ sung cần cấu hình riêng hoặc chỉ có ở runtime/OS cụ thể. Không có metric có thể là thiếu visibility, không có hoạt động hoặc không được hỗ trợ; cần phân biệt các trường hợp đó.

## 9. Ghép usage với limit đúng container

Nếu usage CPU là 1,2 core còn limit tương đương 2 core:

```text
Usage/limit = 1,2 / 2 = 60%
```

Cả numerator và denominator phải cùng container, thời gian và đơn vị. Đừng chia usage của một container cho CPU toàn host rồi gọi là phần limit còn lại.

Tương tự với memory, chọn usage phù hợp với câu hỏi và hiểu cgroup/runtime đang tính những thành phần nào. RSS, working set, cache và total usage không phải các đại lượng độc lập để cộng tùy ý.

Nếu không đặt limit hữu hạn hoặc nguồn không cung cấp limit đáng tin cậy, một tỷ lệ usage/limit có thể không có ý nghĩa. Hiển thị rõ trạng thái đó thay vì mặc định zero hoặc một giá trị rất lớn là headroom thật.

Request trong Kubernetes không tự là limit. Dữ liệu state về request/limit giúp hiểu cấu hình, còn usage cần nguồn đo runtime/node phù hợp.

## 10. Thiết kế identity trước khi thêm tags

Một hợp đồng ví dụ:

```text
Service: checkout-api
Env: staging
Version: checkout-42
Team: commerce
Container ID: identity của một lần chạy
Image: artifact được triển khai
Host/node: nơi container thực sự chạy
```

Service ổn định qua restart, còn container ID thay đổi khi thực thể được tạo lại. Version phải khớp artifact, không dùng container ID làm version.

Image name hữu ích để lọc thành phần, nhưng một image có thể phục vụ nhiều vai trò. Container name có thể chứa replica suffix hoặc tên do orchestrator tạo. Không dùng nó thay service logic nếu mục tiêu là tổng hợp nhiều replica.

Host tag và container tag cũng khác phạm vi. Một host chạy nhiều service không nên bị gắn một `service` toàn cục rồi khiến mọi container mang cùng service không đúng.

## 11. Unified service tagging trong Docker

Với ứng dụng dùng các cơ chế tương ứng, labels chuẩn và cấu hình tracer có thể lấy cùng service/env/version. Ví dụ đoạn application service trong Compose:

```yaml
services:
  checkout:
    image: registry.example.test/checkout:checkout-42
    labels:
      com.datadoghq.tags.env: staging
      com.datadoghq.tags.service: checkout-api
      com.datadoghq.tags.version: checkout-42
      com.example.team: commerce
    environment:
      DD_ENV: staging
      DD_SERVICE: checkout-api
      DD_VERSION: checkout-42
```

Đây là fragment minh họa identity, chưa phải Compose chạy hoàn chỉnh; image là địa chỉ ví dụ. Labels phục vụ metadata Agent có thể đọc, còn biến ứng dụng phục vụ thành phần trong process có hỗ trợ chúng. Chúng không tự nạp tracer hoặc bật logs.

Datadog hướng dẫn phối hợp nhãn container với cấu hình `env`, `service`, `version` để thống nhất telemetry. [Unified Service Tagging](https://docs.datadoghq.com/getting_started/tagging/unified_service_tagging/).

Lấy các giá trị từ một nguồn triển khai đáng tin cậy để tránh label version mới nhưng tracer vẫn version cũ. Kiểm chứng dữ liệu thực tế, không chỉ manifest.

## 12. Trích labels tùy chỉnh thành tags

Ví dụ label `com.example.team=commerce` không nên được coi là đã có tag `team:commerce` chỉ vì nó xuất hiện trong runtime.

Có thể khai báo mapping trong cấu hình Agent theo cơ chế hỗ trợ:

```yaml
container_labels_as_tags:
  com.example.team: team
```

Hoặc cung cấp giá trị biến môi trường tương ứng cho Agent, ví dụ fragment cấu hình container Agent:

```yaml
environment:
  DD_CONTAINER_LABELS_AS_TAGS: '{"com.example.team":"team"}'
```

Mapping cho biết key nguồn và tag key đích; nó không đặt giá trị team cho application container. Ứng dụng hoặc hệ thống triển khai vẫn cần gắn label nguồn. [Docker Tag Extraction](https://docs.datadoghq.com/containers/docker/tag/).

Không đặt biến mapping chỉ trong application container rồi kỳ vọng Agent tự nhận cấu hình đó. Phân biệt cấu hình bộ thu với metadata của đối tượng được thu.

Dùng danh sách label có mục đích. Trích toàn bộ labels hoặc environment có thể đưa nhiều giá trị biến thiên và dữ liệu không cần thiết vào telemetry.

## 13. Kubernetes: workload label và Pod template

Trong Kubernetes, cần đặt metadata ở đúng resource. Label của Deployment không tự bảo đảm dữ liệu của Pod con nhận mọi label theo cách bạn mong muốn.

Ví dụ rút gọn về vị trí labels:

```yaml
metadata:
  labels:
    tags.datadoghq.com/env: staging
    tags.datadoghq.com/service: checkout-api
    tags.datadoghq.com/version: checkout-42
spec:
  template:
    metadata:
      labels:
        tags.datadoghq.com/env: staging
        tags.datadoghq.com/service: checkout-api
        tags.datadoghq.com/version: checkout-42
        example.com/team: commerce
```

Đây là fragment trong workload có Pod template, không phải manifest hoàn chỉnh. Cần cấu hình ứng dụng/tracer cùng nguồn giá trị phù hợp hoặc cơ chế injection được hỗ trợ; có labels không tự bảo đảm tracer đã được nạp.

Tag extraction cho Pods, namespaces hoặc resources khác có schema, version và phạm vi riêng. Chỉ cấu hình extraction ở Deployment không nên được hiểu là tất cả Pod metrics/logs đã có tag đó. [Kubernetes Tag Extraction](https://docs.datadoghq.com/containers/kubernetes/tag/).

Với Pod nhiều container, xác định tag cấp Pod hay cấp container. Một sidecar không nhất thiết thuộc cùng service logic với ứng dụng chính.

## 14. Metadata ở nhiều cấp và giá trị mâu thuẫn

Có thể cùng tồn tại:

```text
Global Agent tags.
Host/cloud tags.
Namespace hoặc Pod metadata.
Container labels/environment.
Tracer hoặc application configuration.
```

Nếu một lớp đặt `env=production` và lớp khác đặt `env=staging`, đừng mặc định một giá trị sẽ luôn ghi đè sạch giá trị kia. Tùy cơ chế, có thể xuất hiện nhiều giá trị hoặc sự không nhất quán giữa signals.

Với mỗi key quan trọng, xác định:

- Nguồn chịu trách nhiệm.
- Giá trị áp dụng cho host hay workload.
- Có được đặt ở cấp cao hơn không.
- Cách xử lý khi thiếu hoặc mâu thuẫn.
- Bằng chứng kiểm tra ở dữ liệu nhận.

Không sửa bằng cách gắn thêm `service` ở mọi nơi. Cách đó có thể khiến một container có nhiều service tags và làm query khó giải thích.

## 15. Cardinality: inventory khác metric dimensions

Một giao diện inventory có thể hiển thị container ID và tên Pod, nhưng không có nghĩa mọi metric mặc định đều được chia theo mọi identity đó.

Các mức cardinality và tag được đưa vào có thể khác giữa check metrics, dữ liệu orchestrator và các nguồn khác. Cần chọn theo câu hỏi: xem tổng service, phân biệt workload hay drill down một instance.

Ví dụ mô hình tiềm năng:

```text
10 service × 3 env × 2 version = 60 tổ hợp
Nếu mỗi tổ hợp có 20 container: có thể thêm 1.200 nhóm instance
```

Đây là minh họa, không phải số series hay hóa đơn thực tế. Nhiều metrics và tag combinations khác còn ảnh hưởng kết quả.

Đừng đưa request ID, user ID, timestamp hoặc toàn bộ environment thành tags cho mọi container metric. Những giá trị đó hiếm khi cần cho tổng hợp tài nguyên và có thể chứa dữ liệu nhạy cảm.

Một tag có ích để drill down không bắt buộc phải có trên mọi phép đo. Ghi rõ metric nào có dimensions cần dùng trước khi viết dashboard hoặc cảnh báo.

## 16. Lifecycle và container ngắn hạn

Container có thể sống rất ngắn. Nếu chu kỳ thu dài hơn vòng đời hoặc workload burst, metrics định kỳ có thể không thấy được đỉnh sử dụng hoặc thậm chí không có chuỗi ổn định.

Metadata và sự kiện lifecycle giúp giải thích điều đó, nhưng không nên mặc định mọi runtime đều cung cấp cùng sự kiện và thời gian lưu. Kiểm tra khả năng thực tế của đường thu.

Sau restart hoặc tạo lại:

- Container ID có thể đổi.
- Uptime bắt đầu lại.
- Counter nguồn có thể reset.
- Tên logic hoặc service vẫn giữ.
- Version có thể đổi hoặc không tùy bản triển khai.

Không coi chuỗi cũ ngừng gửi là usage bằng zero. Cũng không tự coi container biến mất là sự cố nếu workload vừa hoàn tất hợp lệ. Alerts/no-data cần hiểu vòng đời ứng dụng.

Với jobs ngắn, có thể cần metrics nghiệp vụ, trạng thái job hoặc logs/traces được thiết kế riêng để xác nhận kết quả, bên cạnh container usage.

## 17. Filters và phạm vi thu thập

Bộ thu có thể có quy tắc include/exclude theo container, image hoặc nguồn khác. Các filter cho metrics, logs, inventory hoặc Autodiscovery không phải lúc nào cũng cùng phạm vi.

Nếu thiếu một container, hỏi:

```text
Runtime có liệt kê nó không?
Agent có nhận diện đúng identity không?
Nó có bị loại theo filter toàn cục hoặc filter signal không?
Integration/check có áp dụng không?
Nó còn sống đủ lâu trong cửa sổ đang xem không?
Query có lọc nhầm service/env/version không?
```

Không mở thu toàn bộ logs hoặc tăng cardinality chỉ để sửa một lỗi thiếu CPU metric. Chọn lớp đúng trước.

Sau thay đổi filter, kiểm chứng cả container cần thu và container dự kiến vẫn bị loại. Nếu chỉ nhìn một case dương, bạn có thể mở rộng phạm vi dữ liệu ngoài ý định.

## 18. Liên kết với logs và traces

Container metrics giúp xác định tài nguyên, nhưng APM và logs cần đường thu riêng:

- Tracer/instrumentation phải được nạp để tạo spans.
- Ứng dụng phải gửi tới endpoint phù hợp với topology.
- Logs phải có collector/parser cùng cấu hình cần thiết.
- Service/env/version cần khớp giữa các nguồn.
- Correlation theo trace/span ID cần đúng context và mapping.

Tên container hoặc cùng host không đủ để nối một log với một request cụ thể. Ngược lại, same service/env/version giúp lọc nhóm workload nhưng chưa chứng minh mọi CPU container thuộc trace đang mở.

Đặt API key ở thành phần được thiết kế để gửi tới Datadog. Việc ứng dụng gửi traces hoặc metrics tới Agent không tự yêu cầu sao chép key vào tất cả application containers.

Nếu dùng OpenTelemetry, kiểm tra resource attributes cùng cách ánh xạ. Labels của container không tự thay thế mọi resource configuration trong ứng dụng hoặc mọi đường export khác.

## 19. Bài kiểm chứng bằng hai container

Chuẩn bị hai workload giả với giới hạn tải nhỏ:

```text
A: checkout-api / staging / checkout-42 / team commerce
B: payment-api  / staging / payment-18  / team payments
```

Cùng host nhưng khác service/version/team giúp phát hiện việc gán tags quá rộng.

Kiểm chứng theo bước:

1. Runtime liệt kê đúng hai container và identity.
2. Agent nhận diện được cả hai.
3. Có CPU/memory metrics đúng container hoặc nhóm được thiết kế.
4. Labels/tags A không bị gán sang B.
5. Cả hai tương quan đúng host/node thay vì host logic của Agent container.
6. Tạo chút công việc có giới hạn ở A; xác nhận đúng tập metric phản ánh thay đổi.
7. Restart hoặc tạo lại A theo kế hoạch lab, quan sát identity/uptime/counter cùng service ổn định.
8. Kiểm tra query và lifecycle không gộp nhầm hai lần tồn tại hoặc coi missing thành zero.

Không cần đẩy CPU, memory hay I/O tới giới hạn để đạt mục tiêu. Bài này kiểm tra cơ chế thu và identity; thử nghiệm saturation là mục tiêu khác cần thiết kế riêng.

## 20. Đối chiếu số đo mà không yêu cầu khớp tuyệt đối

Một điểm `docker stats` và một điểm Datadog có thể khác vì:

- Thời điểm lấy mẫu và cửa sổ rate.
- Đơn vị CPU theo core, phần trăm hoặc nanocore.
- Cách trừ cache hoặc định nghĩa memory working set.
- Cgroup/runtime version.
- Process/container được chọn không cùng identity.
- Query đang average hoặc sum nhiều replica.

Đầu tiên đưa về cùng phạm vi, cùng đơn vị và khoảng thời gian phù hợp. Sau đó xem xu hướng và số liệu đại diện thay vì đòi một ảnh chụp tức thời giống từng byte.

Ví dụ, 1.000.000.000 nanocore tương đương một core về đơn vị. Nhưng để gọi đó là bao nhiêu phần trăm limit, còn cần limit đúng container. Một biểu đồ `docker.cpu.*` dạng phần trăm không nên được chia trực tiếp cho `container.cpu.limit` dạng nanocore.

Nếu vẫn lệch sau khi đã đồng nhất, kiểm tra semantics integration và dữ liệu nguồn. Đừng sửa số liệu bằng hệ số tùy ý chỉ để hai màn hình trùng nhau.

## 21. Bảng chẩn đoán thường gặp

| Hiện tượng | Hướng kiểm tra đầu tiên |
|---|---|
| Không thấy container nào | Runtime endpoint, socket, quyền và runtime thật |
| Có inventory nhưng thiếu usage | Cgroup/proc visibility, namespace và integration hỗ trợ |
| Chỉ thấy tài nguyên của Agent | Host mounts, namespace và phạm vi process đang đọc |
| Container có nhưng thiếu service | Labels/UST, tag extraction và nguồn định danh |
| Custom label có trong runtime nhưng không có tag | Mapping Agent, tag key và cardinality của nguồn |
| Metrics có nhưng logs/traces không | Pipeline riêng, instrumentation và endpoint |
| Tất cả container cùng service không đúng | Global tags hoặc cấu hình ghi đè quá rộng |
| Host association sai | Host detection, topology và metadata nền tảng |
| Sau restart biểu đồ mất/nhảy | Lifecycle, identity mới, counter reset và query |
| Chỉ một node thiếu | Agent/runtime/configuration hoặc quyền không đồng nhất |
| Containerd không hiện qua socket Docker | Dùng đúng integration và endpoint runtime |
| Jobs ngắn ít dữ liệu | Chu kỳ thu, lifecycle và nguồn kết quả job |

Tìm bước cuối đã có bằng chứng rồi đi tiếp. Một Agent gửi được dữ liệu tự nó không chứng minh đã nhìn đủ containers hoặc gắn đúng metadata.

## 22. Mẫu ghi nhận thu thập

```text
Môi trường:
OS / runtime / cgroup:
Agent version và kiểu cài:
Topology cùng nguồn cấu hình:
Runtime endpoint / host views / namespace:

Workload:
Container identity và image:
Host/node:
Service / env / version:
Nguồn labels/environment:
Custom label → tag mapping:
Filters và cardinality:

Bằng chứng:
Runtime inventory:
Agent nhận diện:
CPU/memory metrics cùng đơn vị:
Limit và ratio có ý nghĩa không:
Metadata/tags nhận thực tế:
Kiểm tra hai workload:
Restart/lifecycle/counter reset:
Logs/traces nếu thuộc phạm vi:

Vận hành:
CPU/bộ nhớ của Agent:
Lượng dữ liệu và dimensions:
Quyền/secret được quản lý ở đâu:
Metric hoặc nền tảng chưa được hỗ trợ:
Việc còn cần xử lý:
```

Mẫu này tách khả năng đọc số đo khỏi chất lượng metadata, tránh kết luận hoàn tất chỉ vì đã thấy tên container.

## 23. Câu hỏi tự kiểm tra

1. Runtime metadata và cgroup metrics đóng hai vai trò nào?
2. Vì sao có tên container trong inventory chưa chứng minh đã có usage metrics?
3. Agent container nhìn `/proc` riêng có luôn đại diện host không?
4. Docker socket, containerd endpoint và rootless runtime có thể dùng cùng cấu hình mà không kiểm tra không?
5. Read-only bind mount socket có biến mọi Docker API call thành chỉ đọc không?
6. Service name, version và container ID cần thay đổi thế nào qua restart/deploy?
7. Labels chuẩn và biến tracer ứng dụng bổ sung nhau ra sao?
8. Mapping label thành tag nên đặt ở Agent hay chỉ trong application container?
9. Label của Deployment có tự bảo đảm Pod metrics nhận mọi tag không?
10. Vì sao container ID trong inventory chưa chắc là dimension trên mọi metric?
11. Hai container khác service giúp phát hiện lỗi tagging nào?
12. Khi `docker stats` và Datadog khác nhau, cần đồng nhất những yếu tố nào trước?

Hãy xác nhận đủ hai phần: số đo tới từ đúng container và metadata mô tả đúng workload đó. Khi identity, đơn vị, limits cùng lifecycle rõ ràng, container metrics mới có thể kết nối với logs và traces để giải thích tác động lên ứng dụng.
