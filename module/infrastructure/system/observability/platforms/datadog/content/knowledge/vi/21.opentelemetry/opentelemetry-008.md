# Ánh xạ resource attributes sang host, service và tags

## 1. Mục tiêu học tập

Một trace đã tới Datadog nhưng xuất hiện dưới sai service vẫn khó dùng để điều tra. Một metric mang hostname của gateway Collector thay vì máy chạy ứng dụng có thể làm tương quan với hạ tầng sai. Một cấu hình đưa mọi resource attribute thành metric tag lại có thể tạo quá nhiều chuỗi dữ liệu.

Ánh xạ resource attributes là bước chuyển từ định danh trong OpenTelemetry sang cách Datadog nhận diện workload và tài nguyên. Mục tiêu là dữ liệu vừa đúng nghĩa, vừa đủ để lọc, tổng hợp và kết nối các tín hiệu.

Sau bài này, bạn có thể:

- Phân biệt resource attributes, thuộc tính của span/log/metric và instrumentation scope.
- Xây dựng hợp đồng cho service, env, version, host và các tags tùy chỉnh.
- Chọn nguồn metadata phù hợp với ứng dụng, node-level Collector và gateway.
- Nhận ra việc ghi đè sai, tên thuộc tính cũ/mới hoặc nhiều nguồn cấu hình mâu thuẫn.
- Kiểm chứng mapping trên traces, metrics và logs bằng dữ liệu nhận thực tế.
- Kiểm soát cardinality cùng dữ liệu nhạy cảm khi đưa attributes thành tags.

Quy tắc mapping phụ thuộc đường gửi, phiên bản Agent/Collector exporter và semantic conventions đang dùng. Những ví dụ cấu hình trong bài có phạm vi lab rõ; cần kiểm tra schema cùng hành vi của đúng binary trước khi triển khai rộng.

## 2. Resource mô tả thực thể tạo telemetry

OpenTelemetry dùng resource để mô tả thực thể tạo ra telemetry, chẳng hạn một ứng dụng cùng process, container hoặc host liên quan. Resource được gắn với dữ liệu do provider tương ứng tạo; nó khác thuộc tính của từng hoạt động. Xem định nghĩa tại [OpenTelemetry Resources](https://opentelemetry.io/docs/concepts/resources/).

Ví dụ mô hình dữ liệu rút gọn:

```text
Resource:
    service.name = checkout-api
    service.version = checkout-42
    deployment.environment.name = staging
    host.name = node-a.lab.example

Span:
    name = POST /orders
    attributes:
        http.request.method = POST
        http.route = /orders
```

`checkout-api` là ứng dụng tạo span. `POST /orders` là hoạt động đang thực hiện. Nếu một request gọi payment, client span vẫn được tạo trong workload checkout; nó không làm toàn bộ resource biến thành resource của payment server.

Resource không phải nơi thuận tiện để cất mọi dữ liệu request. User ID, order ID hoặc payload thay đổi theo từng hoạt động thường không mô tả ổn định thực thể tạo telemetry.

## 3. Ba lớp thuộc tính cần tách

| Lớp | Mô tả | Ví dụ câu hỏi |
|---|---|---|
| Resource | Thực thể tạo dữ liệu | Service, version, host hoặc container nào? |
| Instrumentation scope | Thư viện hoặc phạm vi instrumentation tạo dữ liệu | Instrumentation nào đã ghi span/metric/log? |
| Thuộc tính signal | Hoạt động, log record hoặc metric data point cụ thể | Route, trạng thái hoặc dimension của phép đo là gì? |

Một thuộc tính tên `service.name` nằm trong span attributes không tự tương đương resource `service.name`. Một processor sửa thuộc tính record cũng không tự sửa resource của nó nếu cơ chế đó không làm việc ở resource context.

Khi xem payload hoặc debug output, đọc đúng cấp chứa key. Đừng chỉ tìm chuỗi `service.name` rồi kết luận service identity đã đúng.

Tương tự, tên metric và tên instrumentation scope có thể giống tên ứng dụng nhưng không thay thế service name. Mỗi lớp có vai trò riêng trong việc định danh và phân tích.

## 4. Mapping là một chuỗi, không chỉ đổi dấu chấm thành dấu gạch

```mermaid
flowchart LR
    A[Metadata của ứng dụng và nền tảng] --> B[Resource tại nguồn]
    B --> C[Enrichment hoặc biến đổi ở Collector]
    C --> D[Agent exporter hoặc intake theo đường gửi]
    D --> E[Host service env version và tags trong Datadog]
    E --> F[Lọc tổng hợp và tương quan các tín hiệu]
```

Một số resource attributes có ý nghĩa đặc biệt và được ánh xạ sang quy ước Datadog. Một số khác có thể được giữ dưới dạng metadata nhưng không tự trở thành dimension metric hoặc host tag. Hành vi còn tùy signal và cấu hình.

Vì vậy, không dùng quy tắc tự đặt như “mọi dấu chấm đều đổi thành gạch dưới” để dự đoán tất cả key đích. Cần biết key nào là semantic mapping, key nào là custom attribute và ở đâu bạn mong sử dụng nó.

Một bảng hợp đồng nên có:

```text
Ý nghĩa nghiệp vụ/kỹ thuật:
Key nguồn và cấp dữ liệu:
Nguồn đặt giá trị:
Processor có thể sửa:
Đường gửi và version:
Trường/tag đích mong muốn:
Bằng chứng đã kiểm tra:
```

## 5. Service, env và version

Datadog dùng ba tags `service`, `env`, `version` để hỗ trợ kết nối telemetry. Với đường OpenTelemetry, mapping chuẩn gồm:

| Resource attribute | Quy ước Datadog |
|---|---|
| `service.name` | `service` |
| `deployment.environment.name` | `env` |
| `service.version` | `version` |

Datadog ghi nhận `deployment.environment.name` được hỗ trợ từ Agent 7.58.0 và Collector exporter 0.110.0 cho các đường tương ứng; tên cũ `deployment.environment` được dùng với phiên bản cũ hơn theo hướng dẫn. Cần đối chiếu tổ hợp đang chạy khi chuyển tên thuộc tính. [Correlate OpenTelemetry Data](https://docs.datadoghq.com/opentelemetry/correlate/).

Không đặt cả hai tên môi trường với giá trị khác nhau để mong một phía sẽ thắng. Chọn chính sách tương thích, xác định nguồn cấu hình và kiểm tra output.

Service nên là tên ứng dụng logic ổn định. Version nên khớp artifact phần mềm; instance hoặc pod có định danh riêng. Env nên theo quy ước thống nhất, tránh để `prod` và `production` cùng chỉ một môi trường mà không có kế hoạch chuẩn hóa.

## 6. Service namespace không tự giải quyết mọi va chạm tên

Hai đội có thể cùng đặt `service.name=api`. Dù resource có `service.namespace`, bạn không nên tự giả định mọi đường ingestion sẽ ghép namespace và name thành service theo cùng một cách.

Quyết định cần có trong hợp đồng:

```text
Các service name có duy nhất trong phạm vi cần vận hành không?
Namespace được giữ và dùng để lọc như thế nào?
Nếu cần tên service đầy đủ, nguồn nào tạo ra tên đó?
Dashboard, ownership và alert có dùng cùng quy ước không?
```

Ví dụ, tổ chức có thể chọn tên logic đủ phân biệt ngay từ ứng dụng. Điều quan trọng là quy ước có chủ sở hữu và được kiểm chứng trên dữ liệu nhận.

Đừng đổi service theo từng endpoint, customer hoặc pod để xử lý va chạm. Cách đó làm service identity biến thiên theo hoạt động hoặc tài nguyên ngắn hạn, gây khó tổng hợp và tương quan.

## 7. Host identity khác service identity

Một host có thể chạy nhiều service. Một service cũng có thể chạy trên nhiều host, container hoặc môi trường không có mô hình host truyền thống.

| Định danh | Ý nghĩa trong ví dụ |
|---|---|
| Service | checkout-api |
| Version | checkout-42 |
| Instance của ứng dụng | một process hoặc instance cụ thể |
| Container/pod | đơn vị triển khai nếu có |
| Host/node | máy hoặc node thực sự liên quan đến workload |
| Collector gateway | process trung gian nhận dữ liệu của nhiều workload |

Không dùng tên pod làm hostname theo thói quen. Pod là tài nguyên ngắn hạn khác node. Cũng không dùng `service.instance.id` thay cho host nếu không có semantics rõ ràng.

Datadog có quy tắc phân giải hostname từ các resource attributes theo nền tảng và đường gửi; không đơn giản luôn lấy `host.name` bất kể thuộc tính cloud hoặc Kubernetes khác. Fallback cũng khác giữa các đường ingestion. Xem [Mapping OpenTelemetry Semantic Conventions to Hostnames](https://docs.datadoghq.com/opentelemetry/mapping/hostname/).

Không phát minh hostname như `localhost` để tránh trường trống. Khi host không áp dụng hoặc metadata còn thiếu, ghi rõ điều kiện và chọn cách định danh theo nền tảng được hỗ trợ.

## 8. Cạm bẫy gateway: metadata của ai?

Giả sử hai máy ứng dụng gửi qua một gateway:

```text
node-a chạy checkout-api → gateway-g
node-b chạy payment-api  → gateway-g
```

Kết quả mong muốn là dữ liệu checkout vẫn nhận diện đúng node-a, còn payment đúng node-b khi host identity phù hợp. Gateway-g là nơi xử lý telemetry, không phải vì thế trở thành host của mọi request.

Nếu bật detector hệ thống ở gateway rồi ghi đè resource host, bạn có thể làm cả hai workload mang metadata gateway. Một số fallback hostname cũng có thể quy về máy chạy exporter nếu không có dữ liệu nguồn phù hợp. Đây là lý do phải bảo toàn host-identifying attributes từ nguồn hoặc enrichment gần workload, rồi kiểm tra đường phân giải thực tế.

Resource detection tại một gateway không tự thu thông tin hệ thống của các máy từ xa. Tài liệu Datadog phân biệt rõ việc thu host metadata trên máy cần quan sát với gateway. [Infrastructure List Host Information](https://docs.datadoghq.com/opentelemetry/mapping/host_metadata/).

Cách sửa không phải đặt một hostname chung mới cho tất cả payload. Cần khôi phục quan hệ giữa resource và thực thể đã tạo dữ liệu.

## 9. Chọn nguồn metadata theo trách nhiệm

| Nguồn | Phù hợp với | Điều cần tránh |
|---|---|---|
| Ứng dụng/SDK | Service name, artifact version và metadata ứng dụng đã biết | Nhét trạng thái từng request vào resource |
| Hệ thống triển khai | Env, version, vùng triển khai và nhãn workload đáng tin cậy | Tag version không khớp artifact |
| Collector gần workload | Enrichment host/cloud theo topology được hỗ trợ | Phát hiện sai thực thể vì chạy ở vị trí khác |
| Kubernetes enrichment | Pod/node/workload metadata khi association đúng | Gán pod dựa vào thông tin không đủ hoặc không đáng tin |
| Gateway | Chuẩn hóa có phạm vi, bảo toàn metadata nguồn | Ghi đè mọi service/host bằng giá trị gateway |

Mỗi key nên có nguồn chịu trách nhiệm. Nếu ứng dụng, deployment và gateway đều sửa `service.version`, phải biết thứ tự và mục tiêu. Càng nhiều nguồn cùng đặt một key, việc giải thích output càng khó.

Một detector cũng cần cấu hình đúng môi trường và quyền cần thiết. Có processor trong danh sách component không chứng minh nó tìm được metadata đúng cho mỗi resource.

## 10. Khai báo ở nguồn: ví dụ cho lab

Với SDK hỗ trợ các biến môi trường tương ứng, một cấu hình minh họa là:

```text
OTEL_SERVICE_NAME=checkout-api
OTEL_RESOURCE_ATTRIBUTES=service.version=checkout-42,deployment.environment.name=staging,team=commerce
```

Mục tiêu là process ứng dụng tạo resource với các giá trị dự kiến. Ví dụ không tự bật instrumentation, exporter hay Collector. Cần kiểm tra provider và signal thực sự sử dụng cấu hình đó.

Không hard-code host của mọi replica trong cùng một image. Metadata tài nguyên nên phản ánh đúng instance/nền tảng khi cần. Giá trị `team=commerce` trong ví dụ là custom resource attribute; việc nó trở thành tag truy vấn ở từng signal cần kiểm chứng riêng.

Nếu dùng cả biến `DD_*`, `OTEL_*`, tham số khởi động và cấu hình code, đọc thứ tự ưu tiên của implementation thật. Không áp dụng quy tắc của một SDK hoặc tracer cho tất cả runtime khác.

Khi kiểm tra cấu hình, chỉ ghi các trường định danh cần thiết. Không dump toàn bộ environment vì có thể chứa secret.

## 11. Sửa resource trong Collector với phạm vi rõ

Ví dụ sau là đoạn cấu hình cho một pipeline lab chỉ nhận dữ liệu checkout. Nó cố ý đặt các giá trị cố định; không áp dụng nguyên trạng cho gateway dùng chung nhiều ứng dụng.

```yaml
processors:
  resource/checkout_lab:
    attributes:
      - key: service.name
        value: checkout-api
        action: upsert
      - key: deployment.environment.name
        value: staging
        action: upsert
      - key: service.version
        value: checkout-42
        action: upsert
      - key: team
        value: commerce
        action: insert
```

`upsert` thể hiện ý định đặt hoặc ghi đè giá trị; `insert` thể hiện ý định chỉ thêm khi key chưa có, theo semantics của resource processor được sử dụng. Xác nhận component và schema của version binary trước khi dùng.

Processor cần được tham chiếu trong pipeline mong muốn. Chỉ khai báo trong `processors` chưa làm nó chạy. Nếu cùng yêu cầu áp dụng cho traces, metrics và logs, kiểm tra từng pipeline thay vì chỉ sửa traces.

Với gateway nhiều service, hãy giữ identity từ nguồn hoặc thiết kế điều kiện/định tuyến có phạm vi rõ bằng component được hỗ trợ. Không đặt một giá trị service cố định trong pipeline chung chỉ vì một service đang thiếu metadata.

## 12. Thứ tự processors và chính sách ghi đè

Một pipeline có thể trải qua:

```text
Resource nguồn
    → enrichment
    → chuẩn hóa theo chính sách
    → lọc/redaction cần thiết
    → export/mapping
```

Đây là một cách tổ chức tư duy, không phải thứ tự bắt buộc cho mọi cấu hình. Thứ tự thực tế cần theo semantics của từng processor và loại dữ liệu.

Một phép `upsert` sau detector có thể ghi đè giá trị detector vừa đặt. Một quy tắc chuẩn hóa sau enrichment có thể đổi tên hoặc xóa key mà exporter cần. Ngược lại, enrichment sau chuẩn hóa có thể đưa lại giá trị mà bạn muốn loại bỏ.

Ghi rõ cho mỗi key quan trọng:

```text
Nếu nguồn đã có thì giữ hay thay?
Nếu thiếu thì lấy từ đâu?
Nếu có hai giá trị mâu thuẫn thì xử lý thế nào?
Nếu không xác định được thì có để thiếu thay vì đặt sai không?
```

Đặt mặc định chỉ để không còn trường trống có thể che lỗi cấu hình. Một service `unknown` cần được phát hiện và xử lý tại nguồn, không chỉ thay tất cả bằng tên của gateway.

## 13. Những mapping nền tảng thường cần xem

Một số ánh xạ được Datadog công bố gồm:

| Resource attribute OpenTelemetry | Tag theo quy ước Datadog |
|---|---|
| `cloud.provider` | `cloud_provider` |
| `cloud.region` | `region` |
| `cloud.availability_zone` | `zone` |
| `container.id` | `container_id` |
| `container.image.name` | `image_name` |
| `k8s.cluster.name` | `kube_cluster_name` |
| `k8s.namespace.name` | `kube_namespace` |
| `k8s.pod.name` | `pod_name` |

Danh sách này chỉ là một phần của bảng semantic mapping. Key nguồn, đường ingestion và version vẫn phải được kiểm tra; không suy ra mọi key custom đều có phép đổi tên tương tự. [OpenTelemetry Semantic Conventions and Datadog Conventions](https://docs.datadoghq.com/opentelemetry/mapping/semantic_mapping/).

Có tag đúng tên chưa đủ chứng minh giá trị đúng thực thể. `region` của gateway có thể khác region của ứng dụng nhận từ xa. Cũng cần phân biệt cloud zone, cluster, namespace, pod và host/node trong khi điều tra.

## 14. Ba loại tag dễ bị gộp nhầm

| Loại | Ý nghĩa cần phân biệt |
|---|---|
| Tag hoặc trường trên telemetry | Thuộc tính giúp lọc record/span hoặc series theo semantics từng signal |
| Dimension của metric | Tham gia tách các chuỗi dữ liệu và phép tổng hợp |
| Host tag/host metadata | Thông tin gắn với thực thể host và cơ chế tương quan hạ tầng |

Một resource attribute xuất hiện trong trace không tự chứng minh nó đã thành metric dimension hoặc host tag. Các đường thu và cách indexing/tổng hợp khác nhau cần kiểm chứng riêng.

Datadog có cơ chế riêng cho custom host tags, bao gồm resource attributes có prefix `datadog.host.tag.` trong các đường được hướng dẫn, với điều kiện cấu hình theo exporter. Không nên đặt prefix này cho mọi custom tag chỉ để dễ tìm. [Hostname and Tagging](https://docs.datadoghq.com/opentelemetry/config/hostname_tagging/).

Trước khi thêm key, xác định câu hỏi: cần lọc một trace, tổng hợp metric theo đội hay gắn nhãn toàn host? Chọn đúng lớp giúp tránh dữ liệu thừa và mối quan hệ sai.

## 15. Custom resource attributes và metric tags

Với metrics, không nên giả định mọi resource attribute tự trở thành tag. Datadog mô tả lựa chọn `resource_attributes_as_tags` cho các đường được hỗ trợ để đưa thêm resource attributes vào metric tags. Bật rộng có thể làm cardinality tăng đáng kể; cần kiểm tra output trong Metrics Explorer. [Metrics attribute mapping](https://docs.datadoghq.com/opentelemetry/mapping/semantic_mapping/#metrics-attribute-mapping).

Một đoạn exporter minh họa cho đường có schema phù hợp:

```yaml
exporters:
  datadog:
    metrics:
      resource_attributes_as_tags: true
```

Đây không phải cấu hình exporter hoàn chỉnh và không phải khuyến nghị bật cho mọi nguồn. Nó bổ sung phạm vi tags cho metrics, không tự biến mọi resource attribute thành host tag hay thay đổi ý nghĩa mọi signal khác.

Trước khi chọn, kiểm kê resource của nguồn: có process ID, instance ID, đường dẫn, giá trị bí mật hoặc dữ liệu biến thiên liên tục không? Nếu chỉ cần `team`, hãy cân nhắc chính sách dữ liệu và cách mapping có chọn lọc được đường triển khai hỗ trợ, thay vì thu rộng rồi mới phát hiện chi phí.

## 16. Cardinality phải được tính theo tập giá trị

Giả sử một metric có các chiều độc lập về mặt khả năng:

```text
8 service × 3 env × 2 version × 2 team = 96 tổ hợp tiềm năng
```

Thêm 20 instance mỗi tổ hợp có thể tăng không gian tiềm năng lên:

```text
96 × 20 = 1.920 tổ hợp
```

Đây là mô hình minh họa, không phải số series thực tế hoặc dự đoán hóa đơn. Trong hệ thống thật, nhiều tổ hợp không tồn tại, các chiều có tương quan và việc tính sử dụng còn theo sản phẩm.

Nếu thêm request ID có hàng nghìn giá trị mới liên tục, số chuỗi có thể tăng mạnh mà không giúp biểu đồ tổng hợp. Resource còn được gắn rộng với nhiều phép đo của cùng provider, nên một key được thêm ở đó có thể có ảnh hưởng lớn.

Ưu tiên giá trị có tập hữu hạn, ý nghĩa ổn định và nhu cầu tổng hợp rõ. Instance ID vẫn có ích trong điều tra tài nguyên, nhưng không vì thế mọi metric đều phải được chia theo nó.

Không gán secret, email, token hoặc body vào resource/tag. Dữ liệu ngắn không đồng nghĩa an toàn hoặc cardinality thấp.

## 17. Kiểm chứng theo từng signal

Một hợp đồng định danh mong muốn có thể là:

```text
Service: checkout-api
Env: staging
Version: checkout-42
Host: node-a.lab.example theo mô hình host của lab
Team: commerce, tại những nơi đã thiết kế để dùng
```

Kiểm tra riêng:

| Signal hoặc vùng xem | Bằng chứng cần tìm |
|---|---|
| Trace/span ứng dụng | Service, env, version và host association đúng phạm vi |
| Metric ứng dụng | Tags thực tế, số series, đơn vị và khả năng group-by |
| Log record | Các trường định danh và parser/mapping giữ đúng giá trị |
| Host/hạ tầng | Workload tương quan đúng host, không dồn về gateway |
| Profile nếu thu bằng đường khác | Định danh khớp ứng dụng theo khả năng nguồn đó |

Không phải mọi dữ liệu đi qua cùng pipeline. Logs stdout có thể do Agent thu riêng, còn traces qua Collector. Trong trường hợp này, cần hợp đồng chung và bằng chứng trên cả hai đường.

Cùng service/env/version cũng chưa đủ tạo log-trace correlation. Trace/span IDs và context tại nguồn cần được đưa vào cùng ánh xạ theo cơ chế hỗ trợ.

## 18. Dùng hai workload để phát hiện ghi đè sai

Một lab chỉ có một service có thể làm cấu hình ghi đè toàn bộ trông đúng. Thêm hai nguồn với giá trị phân biệt được:

```text
A: checkout-api / staging / checkout-42 / node-a
B: payment-api  / staging / payment-18  / node-b
```

Sau gateway, kỳ vọng A và B giữ khác nhau về service, version và host phù hợp. Cả hai có thể cùng team hoặc cluster nếu đó là sự thật của lab.

Kiểm tra cả trace, metric và log. Nếu chỉ traces giữ đúng còn metrics bị đổi service, xem pipeline và mapping metrics riêng. Nếu cả hai host đều thành gateway-g, kiểm tra detector, fallback và processor ghi đè.

Thêm một case nguồn thiếu service hoặc host để hiểu hành vi fallback. Đừng cố tạo hostname sai trong production chỉ để thử; dùng dữ liệu giả cùng môi trường cô lập.

Case thiếu metadata cần có kết quả được ghi nhận, không nhất thiết phải tự điền một giá trị giả để làm mọi hàng đẹp hơn.

## 19. Tình huống: mọi service biến thành gateway

Một đội thêm resource processor để sửa tên service còn thiếu. Processor dùng `upsert service.name=otel-gateway` trong pipeline chung. Sau đó nhiều ứng dụng xuất hiện dưới cùng service.

Nguyên nhân là mục tiêu sửa một nhóm thiếu metadata đã trở thành phép ghi đè mọi resource. Collector đang vận chuyển dữ liệu, nhưng tên Collector không phải service ứng dụng tạo dữ liệu đó.

Hướng xử lý:

1. Xác định nguồn cấu hình đã thay key.
2. So resource trước và sau processor bằng dữ liệu lab hoặc chẩn đoán được phép.
3. Bỏ quy tắc ghi đè rộng, sửa metadata tại nguồn hoặc dùng phạm vi điều kiện phù hợp.
4. Kiểm chứng lại với ít nhất hai service.
5. Xem dữ liệu mới và ghi rõ giới hạn của dữ liệu lịch sử đã bị đặt sai.

Sửa cấu hình hôm nay không tự làm lịch sử đổi lại đúng tên. Các dashboard hoặc alert từng dựa vào tên sai cũng cần được đánh giá trong phạm vi thay đổi vận hành phù hợp.

## 20. Tình huống: traces có env nhưng metrics thiếu

Một ứng dụng có traces lọc được theo staging nhưng metrics không có env mong muốn. Không nên kết luận semantic convention đã hỏng trên toàn hệ thống.

Kiểm tra lần lượt:

- Provider traces và metrics có dùng cùng resource không?
- Metrics có thực sự đi qua cùng Collector và processor không?
- Agent/exporter version ở hai đường có tương thích key môi trường không?
- Key nguồn có ở resource hay chỉ là span attribute?
- Mapping/tags metrics có bị giới hạn hoặc biến đổi không?
- Query có đang chọn đúng metric và nguồn dữ liệu không?

Nếu logs lại thu qua đường riêng, kiểm tra nó riêng. Việc thấy một signal đúng chỉ là bằng chứng cho signal và phạm vi đó.

Sửa theo lớp đầu tiên sai. Đừng thêm cùng key ở mọi cấp dữ liệu để mong một cấp được nhận, vì có thể tạo các giá trị mâu thuẫn hoặc làm triage khó hơn.

## 21. Nâng cấp semantic convention và phiên bản

Một thay đổi tên attribute có thể làm cùng ý nghĩa được biểu diễn khác nhau giữa các nhóm ứng dụng. Cần kế hoạch chuyển đổi:

```text
Nguồn nào đang tạo key cũ và key mới?
Receiver/exporter nào hỗ trợ từng key?
Có thời gian cùng tồn tại không?
Nếu cả hai xuất hiện, giá trị có nhất quán không?
Bộ lọc, dashboard và alert đang dùng trường đích nào?
Bằng chứng nào xác nhận mapping sau nâng cấp?
```

Không đổi tên key nguồn bằng tìm-thay rộng mà chưa hiểu cấp dữ liệu và đường xử lý. Một key trong log body không tự có cùng semantics với resource attribute.

Ghim version trong bản ghi triển khai và kiểm chứng khi nâng. Tài liệu của nhánh mới nhất có thể khác binary đang chạy. Nếu tạm dùng quy tắc chuyển đổi, ghi rõ phạm vi và điều kiện gỡ sau khi các nguồn đã thống nhất.

Một đợt chuyển đổi tốt giữ được khả năng so sánh trước/sau hoặc ghi rõ khoảng không thể đối chiếu trực tiếp.

## 22. Mẫu hợp đồng mapping và phép kiểm chứng

```text
Service / env và nhóm workload:
Runtime/SDK:
Collector distribution / processors / version:
Agent hoặc exporter/intake và version:
Topology nguồn → node collector → gateway → Datadog:

Mỗi key:
Ý nghĩa:
Cấp nguồn: resource hay signal attribute:
Key và kiểu dữ liệu:
Nguồn chịu trách nhiệm:
Chính sách nếu thiếu/mâu thuẫn:
Processor có thể sửa và thứ tự:
Trường/tag/host identity đích:
Signal áp dụng:
Cardinality và dữ liệu nhạy cảm:

Bằng chứng:
Resource của hai nguồn khác nhau:
Kết quả traces:
Kết quả metrics/tags/group-by:
Kết quả logs:
Kết quả host association:
Case thiếu metadata và fallback:
Giới hạn chưa xác nhận:
```

Mẫu giúp cả đội ứng dụng và hạ tầng biết một giá trị đến từ đâu, ai được sửa và nó phục vụ câu hỏi nào. Nó cũng làm rõ các key custom chưa tự trở thành tags ở mọi nơi.

## 23. Câu hỏi tự kiểm tra

1. Resource attribute khác span attribute và instrumentation scope ở đâu?
2. Vì sao đặt `service.name` trong span attributes chưa đủ xác nhận service identity?
3. Ba resource attributes nào thường dùng cho service/env/version và cần kiểm tra gì khi đổi key môi trường?
4. Host, pod, container và service instance có phải cùng một thực thể không?
5. Vì sao detector chạy ở gateway có thể gán sai host của ứng dụng?
6. Có `service.namespace` có đủ bảo đảm tên service đích được ghép như bạn muốn không?
7. `insert` và `upsert` thể hiện hai chính sách xử lý key thế nào?
8. Khai báo resource processor có tự làm nó chạy trên mọi pipeline không?
9. Một custom resource attribute xuất hiện trong trace có bảo đảm thành metric tag hoặc host tag không?
10. Vì sao bật toàn bộ resource attributes thành metric tags cần kiểm kê cardinality?
11. Lab có hai service giúp phát hiện lỗi gì mà lab chỉ có một service có thể bỏ qua?
12. Sửa mapping ở hiện tại có tự sửa mọi dữ liệu lịch sử đã gửi sai không?

Hãy xác định đúng thực thể tạo dữ liệu, giữ nguồn metadata có trách nhiệm và kiểm chứng trường đích trên từng signal. Mapping hữu ích khi host trỏ đúng tài nguyên, service phản ánh đúng ứng dụng, tags phục vụ câu hỏi rõ và không làm mất tính ổn định của dữ liệu quan sát.
