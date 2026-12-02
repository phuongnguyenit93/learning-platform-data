# Thu thập Events từ hạ tầng, công cụ CI/CD và ứng dụng

Một biểu đồ cho thấy latency Checkout tăng lúc 14:05. Để điều tra, nhóm trực cần biết quanh thời điểm đó có deployment, thay cấu hình, mở feature flag hay một node gặp vấn đề hay không.

Events cung cấp những dấu mốc có ngữ cảnh để đặt cạnh metrics, logs và APM traces. Thu thập tốt giúp trả lời **điều gì đã xảy ra, trên đối tượng nào, vào lúc nào và từ nguồn nào**. Có một event gần thời điểm lỗi tạo ra đầu mối điều tra, chưa tự chứng minh quan hệ nhân quả.

Bài học thuộc nội dung Catalog và thay đổi trong Datadog, tập trung vào việc đưa Events từ ba nhóm nguồn vào một luồng có thể kiểm tra: hạ tầng, CI/CD và ứng dụng. Phạm vi bao gồm chọn đường thu thập, chuẩn hóa danh tính, gửi sự kiện có ý nghĩa và xác minh kết quả.

Sau bài học, bạn có thể:

- Phân biệt event vận hành với metric và log chi tiết.
- Chọn integration hoặc đường custom phù hợp cho từng nguồn.
- Gắn service, environment, version và thông tin nguồn đúng ngữ cảnh.
- Đọc một payload Events API và một ví dụ DogStatsD.
- Phân biệt build event, deployment record và change event.
- Kiểm tra thời điểm, phạm vi, trạng thái và dữ liệu trùng khi sự kiện vào Datadog.

Mọi tên service, host, pipeline, mã thay đổi và URL trong bài là ví dụ tự xây dựng. Các đoạn cấu hình chỉ minh họa; bài không gửi event hoặc thay cấu hình môi trường thật.

## 1. Xác định sự kiện nào cần thu thập

### 1.1. Event là một dấu mốc có thể giải thích

Ví dụ hữu ích:

```text
Một node chuyển sang tình trạng không sẵn sàng.
Một pipeline hoàn tất build.
Một deployment bắt đầu hoặc hoàn tất.
Cấu hình connection pool thay đổi.
Feature flag được mở cho một nhóm người dùng.
Một tác vụ chuyển sang trạng thái thất bại.
```

Đây là các mốc mà người điều tra có thể đặt cạnh diễn biến chất lượng.

Một event nên có thể trả lời:

> Nếu người trực đọc mục này sau vài giờ, họ có biết điều gì đã đổi và nên mở nguồn nào để kiểm tra tiếp không?

### 1.2. Chọn dữ liệu theo câu hỏi

| Dữ liệu | Câu hỏi điển hình | Ví dụ trong Checkout |
| --- | --- | --- |
| Metric | Đại lượng thay đổi thế nào theo thời gian? | Latency, lượng request, số kết nối |
| Log | Chi tiết một hoạt động hoặc lỗi là gì? | Nội dung timeout và ngữ cảnh xử lý |
| Trace | Thời gian đi qua các bước nào? | Span gọi database chiếm phần lớn request |
| Event | Dấu mốc hoặc chuyển trạng thái nào đã xảy ra? | Cấu hình pool đổi từ 20 sang 40 |

Không cần tạo một event cho mọi request chỉ để có thêm dữ liệu. Logs và traces thường phù hợp hơn cho điều tra chi tiết từng lần thực thi.

### 1.3. Ba nhóm nguồn trong bài

| Nguồn | Dấu mốc muốn có | Đối tượng cần nhận diện |
| --- | --- | --- |
| Hạ tầng | Thay đổi hoặc tình trạng resource | Cluster, node, workload, host |
| CI/CD | Build, deploy, rollback hoặc kết quả pipeline | Run, artifact, service, môi trường |
| Ứng dụng | Cấu hình, feature flag, chuyển trạng thái có ý nghĩa | Tài nguyên thay đổi và service bị tác động |

Một hoạt động có thể tạo nhiều loại dữ liệu. Ví dụ deploy khiến CI kết thúc, workload đổi và version mới bắt đầu gửi APM. Cần hiểu mỗi dấu mốc mô tả phần nào.

## 2. Chọn đường thu thập theo nguồn

### 2.1. Bắt đầu từ integration đã có

Datadog thu các events mà Agent và integration đã cấu hình cung cấp. Custom events có thể đi qua API, Custom Agent Check, DogStatsD hoặc Events Email API. [Send Events to Datadog](https://docs.datadoghq.com/events/ingest/).

Sơ đồ lựa chọn:

```mermaid
flowchart TD
    A[Nguồn phát sinh sự kiện] --> B{Có đường integration phù hợp?}
    B -->|Có| C[Kiểm tra event types và cấu hình thu]
    B -->|Chưa có| D[Thiết kế đường custom]
    D --> E[API hoặc cơ chế được hỗ trợ]
    C --> F[Đối chiếu ngữ cảnh và thời gian]
    E --> F
    F --> G[Xác minh trong Events Explorer]
```

Có integration không đồng nghĩa mọi sự kiện của công cụ đều đã được thu. Cần xem dữ liệu thực nhận và lựa chọn event types.

### 2.2. Bảng chọn phương án

| Tình huống | Phương án cần xem xét | Bằng chứng cần có |
| --- | --- | --- |
| Kubernetes đã cài Datadog | Event collection của integration/Cluster Agent | Event nguồn và event trong Datadog khớp |
| Jenkins đã dùng plugin Datadog | Các event plugin hỗ trợ | Run và trạng thái được nhận đúng |
| Nguồn AWS có EventBridge | Rule và API Destination phù hợp | Payload sau biến đổi cùng kết quả gửi |
| Ứng dụng có thay cấu hình | Events API hoặc đường custom đã chọn | Thời điểm, tài nguyên và service bị tác động |
| Ứng dụng đã có DogStatsD | Event client qua đường Agent | Event vào đúng tổ chức và phạm vi |
| Agent kiểm tra trạng thái cục bộ | Custom Agent Check | Check chạy và có dấu mốc thực sự cần ghi |

Đây là bảng quyết định cho bài thực hành. Không cần bật mọi đường để cùng gửi một loại sự kiện.

### 2.3. Phân công nguồn chịu trách nhiệm

Ví dụ:

```text
Kubernetes:
  nguồn chính cho tình trạng node và pod.

CI/CD:
  nguồn chính cho run, artifact và kết quả triển khai.

Ứng dụng:
  nguồn chính cho thay đổi cấu hình nghiệp vụ.

Telemetry runtime:
  nguồn kiểm tra phiên bản và tác động sau triển khai.
```

Nếu hai nguồn cùng gửi “deployment completed”, hãy xác định chúng bổ sung nhau hay chỉ tạo bản sao. Quyết định này giúp thiết kế correlation và điều tra dữ liệu trùng.

## 3. Chuẩn bị ngữ cảnh chung cho sự kiện

### 3.1. Service, environment và version giúp nối dữ liệu

Datadog khuyến nghị các tag như env, service, version, host và team để lọc và nối events với ngữ cảnh vận hành. [Best Practices For Tagging Events](https://docs.datadoghq.com/events/guides/recommended_event_tags/).

Ví dụ quy ước của bài:

```text
service:checkout-api
env:prod
version:2027.02.03
team:checkout-platform
region:ap-southeast-1
event_origin:release-pipeline
```

`region` và `event_origin` ở đây là quy ước tự xây dựng để phục vụ truy vấn. Cần kiểm tra các giá trị thực tế được ghi nhận, không mặc định integration nào cũng tự thêm chúng.

### 3.2. Dùng danh tính service đã được thống nhất

Nếu APM dùng `checkout-api` mà pipeline gửi `checkout-backend`, người trực có thể không tìm thấy dấu mốc khi lọc theo service đang lỗi.

Bảng đối chiếu:

| Nơi | Giá trị dự kiến trong ví dụ |
| --- | --- |
| APM service | checkout-api |
| Events service tag | checkout-api |
| Catalog service identity | checkout-api |
| Pipeline deployment service | checkout-api |

Tên hiển thị “Checkout API” có thể dễ đọc hơn nhưng không thay cho danh tính kỹ thuật.

Với tài nguyên chung chưa xác định được service bị tác động, giữ resource identity đúng và mô tả phạm vi đã biết. Đừng gán ngẫu nhiên một service để mọi event xuất hiện dưới cùng một bộ lọc.

### 3.3. Tách người phát và đối tượng bị tác động

Một pipeline là bên tạo dấu mốc; service Checkout là đối tượng triển khai.

Ví dụ hồ sơ nội bộ:

```text
Producer:
  release-pipeline.

Affected service:
  checkout-api.

Environment:
  prod.

Run:
  release-042.

Artifact:
  phiên bản hoặc digest đã được triển khai.

Outcome:
  thành công, thất bại hoặc trạng thái chưa xác định.
```

Nếu đặt service bằng tên công cụ CI, người trực lọc theo ứng dụng sẽ khó thấy dấu mốc liên quan. Cần thống nhất cách biểu diễn cả nguồn và đối tượng.

### 3.4. Thời điểm xảy ra và thời điểm nhận có thể khác

Giả sử:

```text
14:00:
  cấu hình đổi ở ứng dụng.

14:03:
  bộ gửi mới chuyển được event.

14:04:
  người trực mở Events Explorer.
```

Muốn đặt mốc cạnh latency, cần biết event đang mang thời điểm xảy ra hay thời điểm gửi/nhận.

Ghi thời gian nguồn bằng UTC hoặc ISO 8601 có múi giờ rõ ràng. Không chuyển một chuỗi “14:00” thiếu múi giờ thành thời điểm tuyệt đối bằng suy đoán.

### 3.5. Phân biệt trạng thái công việc và mức tác động

```text
Build success:
  bước build đã hoàn tất theo công cụ.

Deployment success:
  tiêu chí hoàn tất triển khai đã đạt.

Service healthy:
  dữ liệu runtime đáp ứng điều kiện chất lượng.
```

Ba kết luận không đồng nhất. Một build thành công chưa chứng minh ứng dụng đã được triển khai hoặc người dùng không gặp lỗi.

Trong message, nên mô tả điều đã được xác nhận, chẳng hạn “rollout hoàn tất theo deployment controller”, thay vì khẳng định toàn bộ dịch vụ khỏe khi chưa có kiểm tra.

## 4. Thu thập Events từ Kubernetes

### 4.1. Kiểm tra đường Cluster Agent

Datadog hướng dẫn dùng Cluster Agent cho Kubernetes event collection. Với Helm, cần đối chiếu các lựa chọn thu events và quyền Cluster Agent. [Further Configure the Datadog Agent on Kubernetes](https://docs.datadoghq.com/containers/kubernetes/configuration/#enable-kubernetes-event-collection).

Phần cấu hình minh họa:

```yaml
datadog:
  collectEvents: true
clusterAgent:
  enabled: true
  rbac:
    create: true
```

Đây là fragment để đối chiếu với chart đang dùng, không phải một cấu hình cài đặt đầy đủ. Nếu tổ chức quản lý bằng Datadog Operator, dùng cấu trúc Operator tương ứng thay vì trộn hai cách khai báo.

### 4.2. Bật thu thập chưa quyết định mọi event type

Operator có lựa chọn danh sách loại sự kiện được thu, cùng cấu hình unbundle và cách collection. [Configure the Datadog Operator](https://docs.datadoghq.com/containers/datadog_operator/configuration/).

Khi thiếu một event mong muốn:

```text
Event có tồn tại trong Kubernetes không?
Nó thuộc kind/reason nào?
Bộ thu có quyền và đang hoạt động không?
Có lựa chọn lọc loại event không?
Có đang xem đúng cluster và khoảng thời gian không?
```

Không dùng một ảnh chụp “Cluster Agent running” làm bằng chứng rằng mọi event nguồn đã đến đủ.

### 4.3. Bài kiểm tra đọc dữ liệu nguồn

Trong môi trường thực hành, có thể đối chiếu events sẵn có bằng lệnh chỉ đọc:

```bash
kubectl get events -n <NAMESPACE> --sort-by=.metadata.creationTimestamp
```

Lấy một event cụ thể, ghi resource, reason và thời gian nguồn. Sau đó tìm nó trong Datadog bằng resource và khoảng thời gian tương ứng.

Đừng gây lỗi lịch trình hoặc phá pod production chỉ để tạo dữ liệu thử. Dùng một diễn biến đã có hoặc môi trường thử nghiệm được phép.

### 4.4. Không nhầm Kubernetes Events với audit logs

Một dấu mốc tình trạng pod và một bản ghi yêu cầu thay đổi tài nguyên là hai nguồn khác nhau.

Trong Change Tracking, một số loại như Kubernetes scale events có yêu cầu audit logging; backend deployment còn có thể được nhận diện từ APM version. [Tracked Change Types](https://docs.datadoghq.com/change_tracking/change_types/).

Do đó, muốn biết “ai thay replicas” có thể cần nguồn khác việc chỉ xem pod báo Unhealthy. Hãy chọn nguồn theo câu hỏi cần trả lời.

## 5. Thu thập dấu mốc từ cloud

### 5.1. Giữ nguyên ý nghĩa của event nguồn

Ví dụ hoạt động cloud cần theo dõi:

```text
Thay cấu hình một resource.
Đổi quy mô một nhóm instance.
Tài nguyên gặp tình trạng bất thường.
Một thao tác triển khai dịch vụ được hoàn tất.
```

Không mặc định mọi thông báo cloud là một lỗi. Xác định resource, hành động, kết quả và mức tác động trước khi chuẩn hóa.

### 5.2. EventBridge API Destinations

Datadog có hướng dẫn gửi events từ EventBridge bằng API Destination, kèm input transformer để chuyển payload sang dạng Events API chấp nhận. Destination của events khác log intake. [Sending Events and Logs with Amazon EventBridge API Destinations](https://docs.datadoghq.com/logs/guide/sending-events-and-logs-to-datadog-with-amazon-eventbridge-api-destinations/).

Mô hình:

```text
AWS event source
  → EventBridge rule
  → input transformer
  → Datadog event intake
  → Events Explorer
```

Bộ lọc rule nên thể hiện loại dấu mốc đã quyết định thu. Không chuyển toàn bộ bus sang một thông điệp chung rồi làm mất resource và loại thay đổi.

### 5.3. Kiểm tra ở từng chặng

Với một event được phép thử:

1. Xác nhận event gốc.
2. Xem rule nào khớp.
3. Kiểm tra payload sau biến đổi.
4. Xem kết quả gửi hoặc lỗi.
5. Tìm sự kiện trong Datadog.
6. Đối chiếu thời gian, resource và tags.

Nếu dùng dead-letter queue theo thiết kế của nguồn, xem đó là một nơi điều tra lỗi chuyển tiếp. Không mặc định một event đã vào bus đồng nghĩa nó đã xuất hiện trong Explorer.

## 6. Thu thập Events từ CI/CD

### 6.1. Bắt đầu bằng vòng đời công việc đã biết

Một pipeline có thể có các bước:

```text
Checkout source
  → build
  → test
  → tạo artifact
  → triển khai
  → kiểm tra sau triển khai
```

Nhóm cần quyết định dấu mốc nào có giá trị khi điều tra:

| Dấu mốc | Điều đã được xác nhận |
| --- | --- |
| Build started | Công việc build bắt đầu |
| Build completed | Build có kết quả, cần xem success/failure |
| Deployment started | Một lần triển khai được bắt đầu |
| Deployment completed | Hoàn tất theo tiêu chí đã định nghĩa |
| Rollback completed | Đã thực hiện quay về trạng thái/phiên bản theo quy trình |
| Post-deploy validation failed | Kiểm tra sau triển khai chưa đạt |

Không tạo cùng một “release succeeded” cho mọi bước.

### 6.2. Ví dụ Jenkins integration

Plugin Jenkins của Datadog gửi metrics, events và service checks; có thể chuyển qua Agent hoặc HTTP. Các events có BuildStarted, BuildCompleted và những nhóm khác. Logs và CI Visibility là các lựa chọn cấu hình riêng. [Jenkins integration](https://docs.datadoghq.com/integrations/jenkins/).

Trước khi dùng dữ liệu:

```text
Xác nhận đúng Jenkins instance.
Chọn đúng Datadog site.
Xem đường gửi.
Kiểm tra job nào được include/exclude.
Đối chiếu một run đã hoàn tất.
Xem tags và kết quả thật trong event.
```

Một job bị loại ở cấu hình sẽ không tự có dấu mốc chỉ vì plugin đã cài.

### 6.3. Build event không tự là deployment record

Giả sử pipeline build hoàn tất nhưng bước deploy bị bỏ qua vì điều kiện branch. Nếu gửi “deployment completed” khi build kết thúc, timeline sẽ nói sai điều đã xảy ra.

Quy tắc tự xây dựng cho bài:

```text
Chỉ ghi dấu mốc triển khai sau khi:
  biết service và môi trường đích;
  có một lần triển khai thực sự;
  biết artifact hoặc version;
  xác nhận kết quả theo bước triển khai.
```

Nếu pipeline thất bại giữa chừng, cần phản ánh failure hoặc trạng thái chưa hoàn tất. Không để một nhánh chỉ gửi success tạo ra lịch sử thiên lệch.

### 6.4. Đường deployment chuyên biệt

DORA Metrics hỗ trợ deployment data source từ APM Deployment Tracking hoặc DORA API/CLI. Với API/CLI, cần thông tin service và thời gian bắt đầu/kết thúc; Git metadata bổ sung khả năng phân tích thay đổi. [Set up DORA Metrics](https://docs.datadoghq.com/delivery_performance/dora_metrics/setup/).

Một bản ghi chung trong Events Explorer không tự trở thành dữ liệu DORA hoàn chỉnh.

Tương tự, muốn theo dõi deployment runtime qua APM, cần naming và version phù hợp nguồn đó. Hãy chọn đường thu theo sản phẩm và câu hỏi muốn dùng dữ liệu, thay vì xem mọi endpoint có chữ “event” là thay thế được nhau.

## 7. Gửi thay đổi cấu hình hoặc feature flag từ ứng dụng

### 7.1. Chọn sự kiện có giá trị điều tra

Ví dụ:

```text
Connection pool:
  giới hạn từ 20 sang 40.

Feature flag:
  mở cho một nhóm người dùng.

Routing:
  chuyển một phần traffic sang backend khác.

Job:
  một lần đồng bộ dữ liệu chuyển sang trạng thái thất bại.
```

Không cần gửi cả giá trị cấu hình chứa thông tin không phục vụ điều tra. Một mô tả ngắn cùng liên kết đến nơi xem thay đổi thường rõ hơn một payload khổng lồ.

### 7.2. Events API v2 hiện hành

Endpoint gửi v2 dùng `event-management-intake.<DD_SITE>/api/v2/events`, hỗ trợ category `change` và `alert`. Với change, `changed_resource.type` nhận `configuration` hoặc `feature_flag`. Timestamp dùng ISO 8601 và giới hạn độ cũ 18 giờ. [Post an event](https://docs.datadoghq.com/api/latest/events/post-an-event/).

Không tự thêm `deployment` vào enum trên. Với deployment, chọn đường chuyên biệt hoặc cơ chế ghi dấu mốc phù hợp đã thiết kế.

### 7.3. Payload minh họa cho cấu hình connection pool

```json
{
  "data": {
    "type": "event",
    "attributes": {
      "category": "change",
      "integration_id": "custom-events",
      "title": "Checkout connection pool updated",
      "message": "CHG-DEMO-091: pool limit changed after approval.",
      "tags": [
        "service:checkout-api",
        "env:staging",
        "team:checkout-platform",
        "event_origin:config-controller"
      ],
      "attributes": {
        "author": {
          "name": "config-controller",
          "type": "automation"
        },
        "changed_resource": {
          "name": "checkout-db-pool",
          "type": "configuration"
        },
        "impacted_resources": [
          {
            "name": "checkout-api",
            "type": "service"
          }
        ],
        "prev_value": {
          "max_connections": 20
        },
        "new_value": {
          "max_connections": 40
        },
        "change_metadata": {
          "change_id": "CHG-DEMO-091",
          "run_url": "https://ci.example.com/runs/091"
        }
      }
    }
  }
}
```

Cấu trúc được đối chiếu theo [Events API v2](https://docs.datadoghq.com/api/latest/events/post-an-event/). Ví dụ bỏ timestamp để dùng thời điểm nhận; dữ liệu chuyển trễ cần thời điểm xảy ra đúng.

Tên tài nguyên, service và nội dung trong payload đều do bài học đặt ra. Trong thực tế, `impacted_resources` cần phản ánh service thật chịu tác động, không chỉ công cụ đã gửi.

### 7.4. Lệnh HTTP minh họa

Giả sử payload được chuẩn bị trong file của bài thực hành:

```bash
curl --fail-with-body --request POST \
  "https://event-management-intake.${DD_SITE}/api/v2/events" \
  --header "Content-Type: application/json" \
  --header "DD-API-KEY: ${DD_API_KEY}" \
  --header "DD-APPLICATION-KEY: ${DD_APP_KEY}" \
  --data-binary @event.json
```

Các biến phải được cấp từ cấu hình phù hợp của môi trường gửi. Không ghi credential vào event.

Đây là ví dụ để đọc, không phải thao tác đã chạy. Hãy dùng site của tổ chức thực hành; một phản hồi HTTP thành công vẫn cần được đối chiếu với sự kiện đã tìm thấy.

### 7.5. Không trộn schema của các đường gửi

DogStatsD và Custom Agent Check có các tên trường riêng, không cùng cấu trúc JSON v2 ở trên. Khi chuyển từ một ví dụ cũ hoặc thư viện khác, giữ đúng contract của đường đang dùng.

Một bộ gửi nên có tài liệu ngắn:

```text
Đường gửi:
  Events API v2.

Loại:
  change cho thay đổi cấu hình đã xác định.

Nguồn:
  config-controller.

Thời gian:
  thời điểm xảy ra hoặc thời điểm nhận đã chọn rõ.

Kiểm tra:
  schema hợp lệ và event xuất hiện đúng phạm vi.
```

Tránh biến một field không hiểu thành tag chỉ để request đi qua validation.

## 8. Gửi sự kiện ứng dụng qua DogStatsD hoặc Custom Agent Check

### 8.1. Khi DogStatsD phù hợp

Nếu ứng dụng đã có đường DogStatsD đến Agent, có thể dùng event client để phát dấu mốc. DogStatsD events dùng alert types như error, warning, success, info; priority là normal hoặc low. [Events with DogStatsD](https://docs.datadoghq.com/events/guides/dogstatsd/).

Ví dụ dưới đây là Java fragment, giả sử client đã được cấu hình:

```java
Event event = Event.builder()
    .withTitle("Reconciliation job failed")
    .withText("Run reconcile-042 failed. See the job runbook.")
    .withAlertType(Event.AlertType.ERROR)
    .withTags(
        "service:reconciliation-worker",
        "env:staging",
        "team:finance-platform",
        "event_origin:application"
    )
    .build();

statsd.recordEvent(event);
```

Các kiểu `Event` và client thuộc thư viện DogStatsD tương ứng. Hãy dùng setup và vòng đời client phù hợp SDK, không coi fragment là chương trình đầy đủ.

### 8.2. Gửi theo chuyển trạng thái có ý nghĩa

Một worker kiểm tra trạng thái mỗi vài giây. Nếu nó gửi cùng event “job failed” sau mọi lần kiểm tra, một lỗi duy nhất có thể tạo hàng trăm bản ghi.

Giả mã thiết kế:

```text
khi nhận kết quả của một job run:
    so sánh với trạng thái đã biết của run đó
    nếu có chuyển trạng thái cần ghi:
        tạo event với run identity và kết quả
        chuyển cho bộ gửi đã chọn
    giữ log chi tiết ở đường logs
```

Đây là lựa chọn thiết kế của ví dụ, không phải bảo đảm mọi thư viện tự deduplicate.

### 8.3. Custom Agent Check cho nguồn cục bộ

Custom Agent Check có thể gửi event bằng `self.event` với dictionary theo schema check; Agent status giúp xem check đã chạy và số event tạo ra. [Events with a Custom Agent Check](https://docs.datadoghq.com/events/guides/agent/).

Phù hợp khi một check đã có trách nhiệm đọc trạng thái cục bộ và cần ghi một thay đổi đáng chú ý.

Cần phân biệt:

```text
Check chạy:
  tiến trình thu thập được thực thi.

Check tạo event:
  có dấu mốc được phát ra.

Event xuất hiện trong Datadog:
  đường gửi và intake đã được đối chiếu.

Event hữu ích:
  ngữ cảnh đúng và người đọc dùng được.
```

Không phải cứ check có trạng thái OK là nội dung event đã đúng với hệ thống.

### 8.4. Ứng dụng không nên phụ thuộc cứng vào việc gửi thành công

Một đề xuất thiết kế cho hệ thống cần độ bền:

```text
Thao tác nghiệp vụ:
  ghi kết quả và định danh thay đổi.

Bộ gửi:
  đọc dấu mốc đã ghi để chuyển tiếp.

Khi gửi lỗi:
  lưu tình trạng và thử lại theo chính sách có giới hạn.

Quan sát đường gửi:
  theo dõi thất bại và độ trễ.
```

Cách thực hiện tùy kiến trúc. Không mặc định một lời gọi client là cam kết lưu bền ở đầu nhận.

Với một sự kiện chỉ phục vụ ngữ cảnh, nhóm có thể chấp nhận mất một phần theo chính sách. Với dấu mốc quan trọng cho kiểm toán nội bộ hoặc phân tích phát hành, yêu cầu độ bền có thể khác.

## 9. Chuẩn hóa events từ nhiều nguồn

### 9.1. Xây một contract tối thiểu

Đề xuất cho bài thực hành:

| Thành phần | Cần xác định |
| --- | --- |
| Producer | Integration hoặc bộ gửi nào tạo dữ liệu? |
| Event meaning | Dấu mốc mô tả hành động/trạng thái gì? |
| Resource | Đối tượng kỹ thuật liên quan là gì? |
| Service/environment | Phạm vi ứng dụng nào chịu tác động? |
| Occurred at | Sự kiện xảy ra lúc nào? |
| Outcome | Điều gì đã được xác nhận? |
| Reference | Run, change hoặc tài liệu gốc ở đâu? |
| Correlation identity | Các bản ghi liên quan thuộc hoạt động nào? |

Đây là contract cho con người và bên phát. Nó chưa khẳng định mọi API có cùng trường tương ứng.

### 9.2. Gắn nhãn cùng ý nghĩa

Ví dụ quy ước:

```text
env:staging
env:prod

service:checkout-api

event_origin:kubernetes
event_origin:release-pipeline
event_origin:application
```

Các giá trị cần được thống nhất. Nếu cùng một môi trường bị ghi cả `production`, `prd` và `prod`, người điều tra dễ bỏ sót dữ liệu.

Tuy nhiên, không sửa tên của nguồn một cách mù quáng. Cần biết các query và hệ thống đang dùng quy ước nào trước khi đổi.

### 9.3. Dùng Event Management Pipelines khi cần làm giàu

Event pipelines có thể chuẩn hóa tags, parse và bổ sung ngữ cảnh. Filter của pipeline được xét trước các processors của chính pipeline đó. [Pipelines and Processors](https://docs.datadoghq.com/events/pipelines_and_processors/).

Ví dụ thiết kế:

```text
Input:
  nguồn legacy ghi environment=production.

Normalization:
  ánh xạ theo quy ước đã thống nhất.

Output:
  env:prod và giữ nguồn gốc cần thiết để điều tra.
```

Nếu field chỉ được tạo trong processor phía sau, đừng dùng nó làm điều kiện chọn chính pipeline ở bước trước.

Một lần sửa pipeline có thể tác động nhiều sự kiện. Chuẩn bị mẫu đầu vào và kết quả mong muốn cho nguồn mục tiêu lẫn nguồn đối chứng.

### 9.4. Chọn mức chi tiết phục vụ điều tra

Thông tin cần lọc thường xuyên như service, environment và loại nguồn nên có hình thức nhất quán.

Một định danh run riêng hoặc URL dài có thể nằm ở thuộc tính cấu trúc phù hợp. Không nhất thiết đưa mọi chuỗi riêng biệt thành tag dùng để nhóm thống kê.

Mẫu số lượng tags nhỏ và rõ thường dễ kiểm tra hơn một payload chứa hàng loạt biến môi trường CI không ai sử dụng.

## 10. Thiết kế retry và correlation mà không xóa mất dấu mốc

### 10.1. Hai hiện tượng trùng cần phân biệt

```text
Trùng vận chuyển:
  cùng một bản ghi nguồn được gửi lại sau timeout.

Nhiều dấu mốc:
  started, failed, retried và completed
  thuộc cùng một run hoặc change.
```

Cùng một `run_id` chưa có nghĩa mọi bản ghi là bản sao. Chúng có thể mô tả các chuyển trạng thái khác nhau.

### 10.2. Ghi định danh nguồn riêng với ý nghĩa nhóm

Ví dụ kế hoạch nội bộ:

```text
Operation:
  release-042.

Transition:
  deployment-completed.

Source record:
  release-042/deployment-completed/attempt-1.

Related references:
  commit, artifact và deployment run.
```

Bên gửi cần biết trường nào dùng nhận diện cùng bản ghi, trường nào dùng nhóm các dấu mốc liên quan. Đừng thay một timestamp mới vào mọi retry rồi xem đó là một sự kiện mới.

### 10.3. Không coi aggregation_key là cam kết gửi đúng một lần

Một aggregation hoặc correlation key cần được thiết kế theo cơ chế đang dùng. Hãy kiểm tra kết quả ở Explorer và lớp alert tương ứng thay vì mặc định key ngăn mọi bản ghi trùng ở mọi sản phẩm.

Các tình huống thử nên có:

- Gửi lại cùng bản ghi nguồn.
- Hai chuyển trạng thái của cùng run.
- Hai run khác nhau của cùng service.
- Hai resource khác nhau cùng loại lỗi.
- Recovery sau một failure.

Một key chỉ dùng tên service có thể gộp những hoạt động khác nhau mà người trực cần phân biệt. Ngược lại, một key ngẫu nhiên cho từng retry có thể làm mất mối liên hệ mong muốn.

### 10.4. Retry có giới hạn và có bằng chứng

Đề xuất xử lý cho một bộ gửi:

| Kết quả | Bước cần cân nhắc |
| --- | --- |
| Payload sai | Sửa contract hoặc dữ liệu; không gửi lại vô hạn cùng lỗi |
| Credential/site sai | Sửa cấu hình nguồn gửi |
| Rate limit hoặc lỗi tạm thời | Thử lại với backoff theo chính sách |
| Timeout chưa rõ đã nhận chưa | Giữ định danh nguồn và xem khả năng trùng |
| Quá thời gian nhận cho timestamp cũ | Ghi nhận tình trạng, chọn quy trình xử lý phù hợp |

Không thay thời điểm xảy ra bằng “bây giờ” chỉ để một bản ghi cũ vượt qua kiểm tra thời gian. Điều đó làm timeline điều tra sai.

## 11. Xác minh sự kiện trong Events Explorer

### 11.1. Bắt đầu bằng phạm vi nhỏ

Event search hỗ trợ `key:value`, toán tử Boolean và `@` cho thuộc tính. [Events Explorer Search Syntax](https://docs.datadoghq.com/events/explorer/searching/).

Ví dụ với tags tự đặt trong payload:

```text
service:checkout-api env:staging
```

Thu hẹp theo nguồn quy ước:

```text
service:checkout-api env:staging event_origin:config-controller
```

Với nguồn integration, lấy giá trị source hoặc thuộc tính thực trong event trước khi viết bộ lọc. Đừng giả định tên job, kind hoặc reason đã được lưu dưới một path giống logs.

### 11.2. Xem chi tiết, không chỉ đếm kết quả

Một event tìm được cần được đọc:

```text
Title:
  có mô tả đúng dấu mốc không?

Time:
  khớp thời điểm nguồn hay có độ trễ?

Service/environment:
  đúng đối tượng và phạm vi?

Resource/outcome:
  có đủ thông tin để phân biệt với sự kiện khác?

Reference:
  mở được run hoặc change gốc?

Producer:
  biết đường nào đã gửi?
```

“Có một kết quả” chỉ chứng minh có dữ liệu khớp bộ lọc đang dùng. Cần đối chiếu nội dung với nguồn.

### 11.3. Bảng kiểm tra từ đầu đến cuối

| Chặng | Bằng chứng thực hành |
| --- | --- |
| Nguồn phát | Run/resource/change đã tồn tại |
| Payload | Nội dung và thời gian đúng contract |
| Chuyển tiếp | Kết quả gửi hoặc log/metric của bộ gửi |
| Intake và xử lý | Không có lỗi schema hoặc biến đổi ngoài dự kiến |
| Explorer | Tìm được đúng sự kiện |
| Điều tra | Từ event đi được đến nguồn và telemetry liên quan |

Nếu thiếu một chặng, ghi rõ phần chưa xác minh. Không gộp “HTTP thành công” với “event đã có đầy đủ ngữ cảnh”.

### 11.4. Đặt event cạnh biểu đồ và giữ giới hạn suy luận

Events có thể dùng trong dashboard và overlays để xem dấu mốc cùng diễn biến dữ liệu. [Using Events](https://docs.datadoghq.com/events/guides/usage/).

Ví dụ timeline:

```text
14:00  Deployment bắt đầu.
14:03  Rollout hoàn tất.
14:05  Latency tăng.
14:07  Logs xuất hiện timeout database.
14:10  Điều chỉnh cấu hình được áp dụng.
14:13  Latency giảm.
```

Chuỗi này gợi ý các hướng kiểm tra. Để kết luận nguyên nhân, còn cần dữ liệu về phạm vi traffic, version, dependency và hành vi sau thay đổi.

Một event do người dùng gửi có thể mô tả nhận định. Cần phân biệt lời mô tả với kết quả đã được nguồn xác nhận.

## 12. Điều tra khi dữ liệu không như kỳ vọng

### 12.1. Không tìm thấy event

Đối chiếu theo thứ tự:

```text
Đúng Datadog site và tổ chức?
Khoảng tìm kiếm bao phủ thời điểm xảy ra?
Nguồn có thật sự tạo event?
Payload có hợp contract của đường gửi?
Bộ gửi có kết quả hoặc lỗi gì?
Có filter integration/pipeline nào liên quan?
Tags thực tế có giống query đang dùng?
```

Bỏ dần bộ lọc không chắc chắn để xác định event đang nằm ở đâu. Không tạo một nguồn gửi thứ hai trước khi biết nguyên nhân đường đầu chưa hoạt động.

### 12.2. Có event nhưng sai service

Xem service được đặt ở đâu:

- Cấu hình integration.
- Payload của pipeline hoặc ứng dụng.
- Mapping từ resource đến service.
- Processor chuẩn hóa.
- Quy tắc naming hoặc remapping đang liên quan.

Nếu một pipeline triển khai nhiều service, không gán cố định mọi event cho service đầu tiên trong danh sách.

### 12.3. Event xuất hiện sai thời điểm

Kiểm tra:

```text
Timestamp nguồn và múi giờ.
Đơn vị seconds/milliseconds nếu đường gửi dùng epoch.
Thời điểm xảy ra so với thời điểm gửi.
Độ trễ của hàng đợi hoặc bộ gửi.
Quy tắc remap thời gian nếu có.
```

Với payload v2 trong bài dùng thời điểm nhận, một bộ gửi bị giữ lại nhiều phút sẽ không tự tạo đúng mốc xảy ra. Cần quyết định timestamp theo mục tiêu.

### 12.4. Số event tăng đột biến

Những giả thuyết:

- Check phát cùng trạng thái liên tục.
- CI chạy retry và gửi lại dấu mốc.
- Integration và bộ gửi custom cùng báo một hoạt động.
- Rule nguồn được mở rộng ngoài dự kiến.
- Một sự cố thật tạo nhiều resource transitions.
- Correlation key hoặc nhãn nguồn không còn phân biệt đúng.

Xem nguồn, số run/resource và thời gian trước khi giảm thu. Dữ liệu tăng có thể phản ánh hành vi thật cần điều tra.

### 12.5. Dấu mốc CI/CD có nhưng deployment không hiện ở sản phẩm mong muốn

Xác nhận bạn đã gửi đúng loại dữ liệu cho nơi muốn sử dụng. Một event ứng dụng chung không tự có toàn bộ semantics của deployment trong DORA hoặc runtime deployment tracking.

Đọc schema và phần setup của sản phẩm đích, giữ một bản ghi ánh xạ nguồn để tránh gửi cùng một JSON đến nhiều endpoint khác nhau.

## 13. Kiểm soát khối lượng theo giá trị sử dụng

### 13.1. Thu dấu mốc, giữ chi tiết ở nguồn phù hợp

Đề xuất cho Checkout:

```text
Events:
  deployment, thay cấu hình, feature flag,
  chuyển trạng thái công việc quan trọng.

Logs:
  chi tiết thực thi và lỗi từng bước.

Metrics:
  lượng hoạt động và mức ảnh hưởng.

Traces:
  đường xử lý và dependency.
```

Cách chia này giúp event stream có các mốc dễ đọc mà vẫn có đường tới bằng chứng chi tiết.

### 13.2. Theo dõi đường gửi như một thành phần vận hành

Một bộ gửi quan trọng cần có owner và những câu hỏi kiểm tra:

- Khi nào gửi thành công lần cuối?
- Có lỗi gửi lặp lại không?
- Độ trễ từ nguồn tới nơi nhận là bao nhiêu?
- Có hàng đợi hoặc bản ghi chờ quá lâu không?
- Credential và endpoint do ai quản lý?
- Ai sửa contract khi công cụ nguồn thay đổi?

Chỉ kiểm tra số event nguồn phát chưa đủ nếu đường chuyển tiếp có thể bị lỗi.

### 13.3. Tránh mọi event đều trở thành thông báo

Thu thập giúp giữ ngữ cảnh. Quyết định cảnh báo cần điều kiện và người xử lý riêng.

Event monitors có thể cảnh báo trên các event phù hợp query; chúng không cảnh báo trên monitor events để tránh vòng lặp. [Event Monitor](https://docs.datadoghq.com/monitors/types/event/).

Một cấu hình thay đổi hợp lệ có thể chỉ cần lưu timeline. Một lỗi triển khai production có thể cần người trực. Đừng đặt cùng mức khẩn cấp cho mọi dấu mốc.

## 14. Bài thực hành ba nguồn

### 14.1. Chuẩn bị phạm vi

Dùng môi trường thử nghiệm:

```text
Service: checkout-api
Environment: staging

Nguồn A:
  một Kubernetes event sẵn có.

Nguồn B:
  một CI run đã biết kết quả.

Nguồn C:
  thay đổi cấu hình connection pool giả định.
```

Không cần triển khai thật hoặc gây lỗi nếu bài chỉ yêu cầu thiết kế. Có thể dùng dữ liệu lịch sử và payload minh họa.

### 14.2. Viết bảng ánh xạ

| Nguồn | Thời điểm nguồn | Resource/run | Service | Điều đã xác nhận | Đường gửi |
| --- | --- | --- | --- | --- | --- |
| Kubernetes | Lấy từ event | Resource cụ thể | Xác định nếu có | Reason và tình trạng | Integration |
| CI/CD | Mốc run/deploy | Run ID | checkout-api nếu đúng | Build/deploy riêng | Plugin hoặc đường chuyên biệt |
| Ứng dụng | Mốc cấu hình đổi | checkout-db-pool | checkout-api | Giá trị trước/sau | Events API |

Với mỗi dòng, ghi trường còn thiếu. Không dùng placeholder trong kết quả xác minh rồi coi là đã nối dữ liệu thành công.

### 14.3. Chuẩn bị tiêu chí chấp nhận

```text
Nguồn:
  tạo đúng dấu mốc.

Nội dung:
  mô tả đúng hành động và kết quả.

Danh tính:
  service, environment và resource khớp.

Thời gian:
  biết mốc xảy ra và độ trễ nếu có.

Truy vấn:
  tìm được bằng bộ lọc đã thiết kế.

Điều tra:
  mở được nguồn gốc và dữ liệu liên quan.

Trùng lặp:
  hiểu sự khác nhau giữa retry và các chuyển trạng thái.
```

### 14.4. Thử các tình huống đối chứng

Trước khi mở rộng, xem:

1. Event staging không bị hiểu là production.
2. Build thành công nhưng không deploy không tạo dấu mốc deploy giả.
3. Hai run khác nhau không bị gộp thành một hoạt động.
4. Retry cùng bản ghi được xử lý theo chính sách.
5. Event tới trễ vẫn có thời gian được diễn giải đúng.
6. Một nguồn tạm gián đoạn có bằng chứng điều tra đường gửi.

Không cần tự động hóa mọi trường hợp ngay. Cần biết kết quả mong muốn và owner khi xảy ra sai lệch.

### 14.5. Mẫu bàn giao

```text
Nguồn event và owner.
Loại dấu mốc được thu.
Resource/service/environment.
Đường thu và phiên bản contract.
Quy tắc timestamp.
Định danh nguồn và cách correlation.
Query kiểm tra trong Explorer.
Liên kết tới run hoặc tài liệu gốc.
Kết quả đối chiếu đã thực hiện.
Giới hạn và công việc còn lại.
```

## 15. Các nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu phù hợp |
| --- | --- |
| Cài Agent là có mọi event cần dùng | Kiểm tra integration và loại event thực sự thu |
| Mọi event là một lỗi | Nhiều event chỉ ghi thay đổi hoặc kết quả bình thường |
| Event thay thế logs/traces | Nó cung cấp mốc và đường dẫn đến chi tiết |
| Build success nghĩa là deployment thành công | Cần xác nhận bước triển khai thật |
| Event chung tự điền đủ DORA metrics | Cần nguồn deployment được sản phẩm hỗ trợ |
| Tag service bằng tên công cụ CI luôn đúng | Phân biệt producer và service bị tác động |
| Tên Catalog tự sửa tags của event | Kiểm tra naming và payload/normalization |
| Mọi schema event dùng cùng field | API, DogStatsD và Agent Check có contract riêng |
| aggregation key bảo đảm không bao giờ trùng | Cần thiết kế và kiểm tra cơ chế correlation cụ thể |
| HTTP thành công là hoàn tất kiểm tra | Cần tìm và đọc event thật ở đầu nhận |
| Không thấy event nghĩa là không có thay đổi | Có thể có lỗi nguồn, chuyển tiếp hoặc query |
| Event trước latency tăng chứng minh nguyên nhân | Cần thêm bằng chứng theo phạm vi và diễn biến |
| Gửi thật nhiều dấu mốc luôn hữu ích | Chọn dữ liệu phục vụ câu hỏi điều tra |

Một luồng Events có giá trị nối được **nguồn phát → danh tính và thời gian đúng → nội dung có ý nghĩa → kết quả có thể truy vấn**. Khi các mốc hạ tầng, CI/CD và ứng dụng giữ cùng ngữ cảnh với metrics, logs và traces, nhóm vận hành có cơ sở rõ hơn để điều tra lỗi và đánh giá tác động của thay đổi.
