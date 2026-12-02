# Autodiscovery bằng annotations và DatadogInstrumentation khi hỗ trợ

## 1. Mục tiêu học tập

Pods có thể được tạo lại, đổi IP hoặc chuyển sang node khác. Một file cấu hình check ghi cứng IP cũ sẽ nhanh chóng sai. Autodiscovery giúp gắn mẫu cấu hình quan sát với workload/container, rồi giải quyết các giá trị thực tế khi môi trường thay đổi.

Trên Kubernetes, annotations là một cách biểu diễn mẫu cấu hình. Với tổ hợp phiên bản hỗ trợ, `DatadogInstrumentation` cung cấp một custom resource có cấu trúc để quản lý checks và logs theo target. Hai cách cần được chọn cùng với ownership, vòng đời cấu hình và khả năng của cluster.

Sau bài này, bạn có thể:

- Mô tả chuỗi discovery, template resolution, scheduling, execution và delivery.
- Viết annotation v2 tại đúng Pod/container và phân biệt nó với logs annotation.
- Sử dụng host/port template variables mà không nhầm network của Agent với ứng dụng.
- Kiểm tra điều kiện CRD/controller trước khi dùng `DatadogInstrumentation`.
- Viết một CR cho checks/logs theo workload và hiểu khác biệt schema với annotations.
- Điều tra precedence, credentials, network và trường hợp cấu hình hợp lệ nhưng chưa có dữ liệu.

Ví dụ giới hạn ở integration checks và logs. Cùng custom resource có thể có thêm trường cho tính năng khác ở phiên bản mới; không suy mọi chức năng có cùng yêu cầu hoặc cùng vòng đời áp dụng.

## 2. Autodiscovery tự động hóa điều gì?

Autodiscovery không tự biết mọi giao thức của ứng dụng. Nó kết hợp thông tin về đối tượng đang chạy với mẫu cấu hình có điều kiện phù hợp, rồi tạo check configuration cụ thể.

Ví dụ mô hình:

```text
Container tên cache xuất hiện.
Mẫu cấu hình chỉ định integration redisdb.
Biến host được giải quyết thành địa chỉ phù hợp.
Một check instance được lên lịch ở Agent có trách nhiệm.
Check kết nối Redis và thu dữ liệu.
```

Agent theo dõi môi trường động, matching và giải quyết template theo khả năng nguồn. Khi container thay đổi, cấu hình tương ứng được quản lý theo vòng đời đó. [Basic Agent Autodiscovery](https://docs.datadoghq.com/getting_started/containers/autodiscovery/).

Integration vẫn cần code có sẵn, endpoint hợp lệ và quyền truy cập mục tiêu. Một annotation không tự cài package bên thứ ba, mở firewall hoặc làm ứng dụng tạo metrics endpoint.

## 3. Năm bước cần có bằng chứng

```mermaid
flowchart LR
    A[Workload và config source] --> B[Discovery hoặc target validation]
    B --> C[Giải quyết template và metadata]
    C --> D[Scheduling hoặc dispatch tới executor]
    D --> E[Integration hoặc log collection thực thi]
    E --> F[Dữ liệu tới Datadog]
```

Các trạng thái khác nhau:

| Bằng chứng | Nó xác nhận | Chưa xác nhận |
|---|---|---|
| Object Kubernetes tồn tại | API nhận manifest | Agent đã đọc hoặc áp dụng |
| Target hợp lệ | Trỏ được workload/container theo cơ chế | Target network truy cập được |
| Config đã resolve | Template tạo cấu hình cụ thể | Check đã chạy thành công |
| Check đang chạy | Executor đã nhận công việc | Metrics/logs đã tới backend |
| Dữ liệu nhận được | Pipeline có output | Tags, đơn vị và coverage đã đúng toàn bộ |

Tách các bước giúp tránh sửa JSON khi lỗi thật là password, hoặc đổi credentials khi Agent chưa nhận cấu hình.

## 4. Chọn annotations hay custom resource

| Tiêu chí | Pod annotations | DatadogInstrumentation cho checks/logs |
|---|---|---|
| Nơi cấu hình | Metadata của Pod hoặc Pod template | Resource riêng trỏ tới target |
| Cách biểu diễn | JSON nằm trong giá trị annotation | Spec YAML có cấu trúc theo CRD |
| Ownership | Thường đi cùng manifest ứng dụng | Có thể quản lý cấu hình quan sát tách biệt |
| Thay đổi template ứng dụng | Có nếu sửa Pod template | Không cần sửa workload chỉ để cập nhật config checks/logs theo cơ chế hỗ trợ |
| Điều kiện nền | Agent/provider và syntax phù hợp | Agent/Cluster Agent, CRD, controller, RBAC cùng version phù hợp |
| Kiểm chứng | Pod annotation → Agent config → execution | CR status → Agent config → execution |

Không chọn CR chỉ vì tên mới hơn. Nếu cluster chưa có hỗ trợ hoặc quy trình ownership chưa rõ, annotations có thể là cách phù hợp trong phạm vi đã xác nhận.

Ngược lại, nếu việc nhúng JSON làm quản lý checks/logs khó theo dõi và hạ tầng đã hỗ trợ CR, resource riêng có thể giúp review và validation rõ hơn. Dù chọn cách nào, vẫn cần một nguồn cấu hình chủ đạo cho cùng mục tiêu.

## 5. Điều kiện trước khi cấu hình

Ghi lại:

```text
Kubernetes / Agent / Cluster Agent versions.
Helm chart hoặc Operator và schema đang dùng.
Integration có trong image executor không.
Tên workload, namespace và container thật.
Endpoint, port và cách xác thực mục tiêu.
Cách Agent nhận metadata và configs.
Logs có được bật nếu cấu hình logs không.
```

Một số integrations cần filesystem hoặc process data đặc thù, nên không phải cứ có container là mọi check đều phù hợp Autodiscovery. Community integration có thể cần image Agent bổ sung code.

Kiểm tra tài liệu setup của integration trước: một số endpoint phải bật, tài khoản cần quyền đọc hoặc certificate phải được cấp. Autodiscovery giải quyết cấu hình động, không thay các điều kiện đó.

Bắt đầu bằng một workload lab và dữ liệu giả. Không cần bật thu toàn cluster để chứng minh một cấu hình nhỏ hoạt động.

## 6. Annotations v2: key trỏ tới container name

Annotation v2 dùng cấu trúc:

```text
ad.datadoghq.com/<CONTAINER_NAME>.checks
```

`<CONTAINER_NAME>` phải khớp `spec.containers[].name`, không phải tên Deployment, Pod, image hay service logic. Trong nội dung JSON, tên integration lại là tên check, ví dụ `redisdb`.

Ví dụ fragment Pod template của Deployment có container tên `cache`:

```yaml
spec:
  template:
    metadata:
      annotations:
        ad.datadoghq.com/cache.checks: |
          {
            "redisdb": {
              "init_config": {},
              "instances": [
                {
                  "host": "%%host%%",
                  "port": 6379,
                  "tags": ["env:lab", "service:cache-lab"]
                }
              ]
            }
          }
    spec:
      containers:
        - name: cache
          image: <REDIS_LAB_IMAGE>
          ports:
            - name: redis
              containerPort: 6379
```

Thay image placeholder và ghép vào workload lab đầy đủ. Ví dụ không cấu hình authentication, chỉ dùng cho mục tiêu lab đã được giới hạn; môi trường thật cần cấu hình truy cập phù hợp.

AD annotations v2 được hỗ trợ từ Agent 7.36 theo tài liệu integration. Với bản cũ, dùng phương án tương thích đã xác nhận. [Kubernetes and Integrations](https://docs.datadoghq.com/containers/kubernetes/integrations/).

## 7. Pod trực tiếp khác Pod template

Nếu workload là `kind: Pod`, annotation đặt tại `metadata.annotations` của Pod. Nếu Pods được tạo bởi Deployment hoặc workload có template, cấu hình cần tới metadata của Pods được tạo, chẳng hạn `spec.template.metadata.annotations`.

Annotation chỉ ở `metadata.annotations` của Deployment không tự đồng nghĩa Pod có annotation đó. Mở object Pod thực tế để kiểm tra, thay vì chỉ nhìn manifest parent.

Thay đổi `spec.template` của Deployment có thể tạo rollout theo hành vi Kubernetes. Lập kế hoạch thay đổi qua nguồn quản lý ứng dụng và quan sát Pods mới/cũ trong cửa sổ đó.

Nếu sửa annotation trên một Pod do controller quản lý, thay đổi có thể mất khi Pod được thay thế. Không dùng một sửa tạm ở Pod làm nguồn cấu hình lâu dài mà không cập nhật template hoặc phương án quản lý phù hợp.

## 8. Có hai lớp cú pháp

YAML của Kubernetes chứa một giá trị annotation là chuỗi JSON. Cả hai lớp phải hợp lệ.

Các lỗi thường gặp:

- JSON có dấu phẩy cuối hoặc dùng nháy đơn như object literal.
- Thụt lề YAML làm annotation rơi sai cấp.
- Giá trị bị templating của Helm thay đổi trước khi tới Kubernetes.
- Integration name sai hoặc `instances` không đúng cấu trúc.
- Container name trong key khác tên thật.

Kubernetes có thể chấp nhận một chuỗi annotation mà không biết JSON bên trong có hợp lệ với Agent hay không. Thành công ở API không đủ thay thế kiểm tra cấu hình Agent.

Với v1, cấu trúc nhiều annotation gồm các arrays cần đối chiếu theo schema của phiên bản đó. Không trộn một phần v1 và một phần v2 cho cùng config rồi kỳ vọng Agent tự ghép đúng ý định.

Review giá trị sau render và trên Pod thực tế. File template trong Git chưa chứng minh đó là giá trị cuối Agent nhìn thấy.

## 9. Template variables: host và port của ai?

| Biến | Ý nghĩa cần kiểm tra |
|---|---|
| `%%host%%` | IP của container/target theo ngữ cảnh Autodiscovery |
| `%%port%%` | Lựa chọn port theo quy tắc nguồn, không tự là metrics port |
| `%%port_<NAME>%%` | Port có tên tương ứng khi nền tảng hỗ trợ |
| `%%kube_namespace%%` | Namespace theo metadata Kubernetes |
| `%%kube_pod_name%%` | Tên Pod theo nguồn |

Datadog mô tả `%%port%%` là port cao nhất trong danh sách được sắp theo số; nếu ứng dụng mở nhiều cổng, kết quả có thể khác cổng cần thu. Dùng named port hoặc giá trị rõ khi phù hợp và kiểm tra resolved config. [Autodiscovery Template Variables](https://docs.datadoghq.com/containers/guide/template_variables/).

`localhost` trong check thường được hiểu từ nơi check chạy. Nếu Agent ở Pod khác, localhost không tự trỏ tới ứng dụng. Template host không phải cơ chế scan tìm mọi service, cũng không bảo đảm NetworkPolicy cho phép truy cập.

Với một Pod nhiều containers chia sẻ network, vẫn cần chọn container identity và cổng đúng cho cấu hình/metadata mong muốn.

## 10. Logs annotation là một đường riêng

Ví dụ fragment tại cùng Pod metadata:

```yaml
annotations:
  ad.datadoghq.com/cache.logs: |
    [
      {
        "source": "redis",
        "service": "cache-lab"
      }
    ]
```

Key `.logs` khác `.checks`; nội dung là danh sách log configurations. Nó không tự làm metrics integration chạy. Logs Agent cùng nguồn đọc logs cần được bật và có quyền phù hợp. [Kubernetes Log Collection](https://docs.datadoghq.com/containers/kubernetes/log/).

Nếu dùng file logs, cấu hình path phải được Agent truy cập qua nguồn/mount phù hợp, không chỉ là path trong filesystem riêng của ứng dụng. Nếu dùng stdout/stderr, xác định đường thu runtime/node đang được cấu hình.

Service trong logs nên khớp hợp đồng service/env/version. Có annotation source đúng chưa đủ tạo trace correlation nếu ứng dụng chưa có trace context và pipeline chưa giữ identifiers.

## 11. Khi nào DatadogInstrumentation có sẵn?

Với checks/logs, hướng dẫn Datadog yêu cầu Agent và Cluster Agent 7.82+ cùng CRD được cài bằng Operator 1.29+ hoặc Helm chart 3.236.0+. Controller mặc định bật ở Operator 1.30+ hoặc chart 3.241.0+; các tổ hợp sớm hơn trong phạm vi hỗ trợ cần cấu hình bật tương ứng. [Configure Autodiscovery with DatadogInstrumentation CRD](https://docs.datadoghq.com/containers/guide/configure-autodiscovery-with-the-datadoginstrumentation-crd/).

Đây là điều kiện theo tài liệu của tính năng, không thay việc kiểm tra release thực tế. Có CRD chưa chứng minh controller đang chạy; controller có nhưng Agent cũ có thể chưa thực thi đúng luồng.

Các lệnh đọc có thể bắt đầu bằng:

```sh
kubectl get crd datadoginstrumentations.datadoghq.com
kubectl explain datadoginstrumentation.spec
```

Không tự tạo một CRD gần giống chỉ để API nhận manifest. Dùng CRD/controller tương thích từ nguồn triển khai được quản lý và xác nhận RBAC cùng Agent configuration.

## 12. Ví dụ CR tương đương cho workload

Giả sử Deployment `cache-lab` và container `cache` tồn tại trong namespace `lab-observability`. Phương án CR cho cùng mục tiêu checks/logs có thể là:

```yaml
apiVersion: datadoghq.com/v1alpha1
kind: DatadogInstrumentation
metadata:
  name: cache-lab-observation
  namespace: lab-observability
spec:
  targetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: cache-lab
  config:
    checks:
      - integration: redisdb
        containerName: cache
        initConfig: {}
        checkTagCardinality: low
        instances:
          - host: "%%host%%"
            port: 6379
            tags:
              - env:lab
              - service:cache-lab
    logs:
      - containerName: cache
        source: redis
        service: cache-lab
```

Đây là phương án thay cho annotations của cùng mục tiêu trong bài lab, không phải yêu cầu bật đồng thời cả hai. Các fields typed của CR và payload integration cần theo schema đã cài; xem [DatadogInstrumentation API types](https://pkg.go.dev/github.com/DataDog/datadog-operator/api/datadoghq/v1alpha1).

Tên CR, tên workload target và tên container là ba giá trị khác nhau. Đặt chúng giống nhau vì tiện không làm mất yêu cầu phải trỏ đúng từng lớp.

## 13. Đọc schema theo đúng lớp

| Trong annotations | Trong CR checks/logs | Vai trò |
|---|---|---|
| Container name ở annotation key | `containerName` | Chọn container thuộc target workload |
| Tên integration là key JSON | `integration` | Chọn code check |
| `init_config` | `initConfig` | Cấu hình khởi tạo theo lớp tương ứng |
| `instances` | `instances` | Payload các instances của integration |
| Annotation `.logs` | `config.logs` | Cấu hình thu logs |

Đừng đổi mọi key snake_case bên trong `instances` sang camelCase theo thói quen. `instances` còn là payload riêng của integration; schema CR bao ngoài không tự đổi tên mọi field mà integration đọc.

Ngược lại, copy nguyên JSON annotation thành một chuỗi đặt dưới `spec.config` cũng không tạo đúng CR. Chuyển cấu trúc theo schema và kiểm tra server-side validation phù hợp với quy trình lab.

Nếu dùng loại target khác, kiểm tra nó được hỗ trợ ở version đó. Không tự thêm một custom controller kind vào `targetRef` rồi mong hệ thống suy Pod templates của nó giống Deployment.

## 14. Target scope và Service targets

CR checks/logs trỏ tới target trong cùng namespace theo hướng dẫn tính năng. Cần đúng API version, kind và name. Những yêu cầu đó giúp phân biệt hai workload cùng tên ở namespace khác nhau.

Target một Kubernetes Service có semantics khác target workload: nó có thể cấu hình endpoint checks cho các endpoints của Service theo hỗ trợ tương ứng. Không thêm `containerName` như với workload target khi schema Service target không dùng field đó.

Cần hiểu đơn vị:

```text
Workload/container target: cấu hình theo các container phù hợp.
Service endpoint target: quan sát từng endpoint theo cơ chế endpoint checks.
Cluster check tới địa chỉ chung: một mục tiêu logic khác.
```

Không mặc định Service target chỉ gọi một ClusterIP chung. Cũng không suy mọi Service có Pod-backed endpoints; trường hợp không có Pod association cần được kiểm tra theo cơ chế chuyển đổi/phân công.

Chọn loại target theo câu hỏi cần đo và xác nhận executor thật, không chỉ theo địa chỉ dễ tìm nhất.

## 15. Cùng tên instrumentation nhưng khác vòng đời APM

Bài này dùng `DatadogInstrumentation` để cấu hình checks/logs. Ở các tổ hợp mới, CR còn có thể cấu hình APM Single Step Instrumentation qua phần riêng.

Tính năng APM có yêu cầu và thời điểm áp dụng khác: hướng dẫn hiện hành nêu cấu hình cho Pod được tạo, nên workload đang tồn tại cần restart phù hợp để nhận thay đổi. Không dùng kết luận “cập nhật checks/logs không cần rollout ứng dụng” cho mọi trường APM. [Single Step APM Instrumentation on Kubernetes](https://docs.datadoghq.com/tracing/trace_collection/single-step-apm/kubernetes/).

Tương tự, Autodiscovery chạy một Redis integration không tự tạo distributed traces cho mọi ứng dụng gọi Redis. Traces cần instrumentation ở ứng dụng theo runtime và đường gửi tương ứng.

Tên resource không quyết định loại dữ liệu đã có. Hãy kiểm tra phần spec được dùng và kết quả thật của từng chức năng.

## 16. Precedence và nguồn cấu hình trùng

Theo hướng dẫn Autodiscovery hiện hành, Pod annotations có ưu tiên cao hơn `DatadogInstrumentation`; CR có ưu tiên cao hơn cấu hình tĩnh/auto-configuration trong phạm vi cơ chế đó. Cấu hình annotations đang áp dụng không bị CR tự ghi đè chỉ vì CR mới hơn.

Vì vậy, khi thử CR mà kết quả vẫn theo giá trị cũ, kiểm tra các annotations còn trên Pods và template. Kiểm tra cả auto-configuration hoặc mounted configs phù hợp.

Một kế hoạch chuyển đổi nên ghi:

```text
Nguồn hiện tại và target.
Cấu hình mong muốn ở CR.
Annotations nào còn có ưu tiên.
Thời điểm bỏ nguồn cũ và tác động rollout nếu sửa template.
Bằng chứng nguồn mới đã được sử dụng.
Cách quay lại theo nguồn quản lý.
```

Không tạo nhiều CR cạnh tranh cùng target để chia ownership tùy ý. Kiểm tra validation/quy tắc một resource cho target theo phiên bản đang dùng. Nếu cần nhiều checks, tổ chức trong cấu trúc được hỗ trợ thay vì tạo xung đột.

## 17. Credentials và template environment

Không ghi password/token thật vào annotations hoặc CR vì chúng là Kubernetes objects có thể được nhiều vai trò đọc. Dùng cơ chế secret được integration và cách triển khai hỗ trợ.

Một điểm quan trọng: biến `%%env_<ENV_VAR>%%` được định nghĩa theo environment mà Agent process nhìn thấy. Đặt password chỉ trong application container không tự chứng minh check chạy ở Agent/runner có giá trị đó.

Trước khi dùng secret, xác định:

- Component nào resolve hoặc dùng credential?
- Check chạy ở node Agent hay runner?
- Secret/certificate có tới đúng executor không?
- Template/log output có che dữ liệu khi chẩn đoán không?
- Thay secret có cần reload/restart theo cơ chế đó không?

Không thêm mọi application environment vào Agent để giải quyết một credential. Cấp đúng dữ liệu cần thiết và kiểm chứng quyền query của integration trên target.

## 18. Network và filesystem vẫn là điều kiện riêng

Một resolved host/port hợp lệ không bảo đảm kết nối thành công. Cần route, NetworkPolicy, listener, TLS và authentication theo integration.

Nếu integration cần file hoặc executable cục bộ, executor phải nhìn thấy nguồn đó với quyền phù hợp. CR hoặc annotation chỉ mô tả cấu hình, không tự mount application filesystem vào Agent.

Với file logs, cũng cần xác nhận rotation và symlink. Một path đọc được ở lần đầu có thể không còn cùng object sau khi ứng dụng tạo file mới.

Một lỗi “connection refused” khác “permission denied” và khác “invalid configuration”. Phân loại trước khi sửa. Đừng đổi template host thành localhost chỉ vì localhost chạy được từ shell trong application Pod; check có thể đang chạy từ nơi khác.

## 19. Kiểm chứng annotations và CR theo từng bước

Dùng namespace/Pod/container thật thay placeholders:

```sh
kubectl -n <WORKLOAD_NS> get pod <APP_POD> -o yaml

kubectl -n <WORKLOAD_NS> describe datadoginstrumentation <CR_NAME>

kubectl -n <AGENT_NS> exec <NODE_AGENT_POD> -c <AGENT_CONTAINER> -- agent configcheck

kubectl -n <AGENT_NS> exec <NODE_AGENT_POD> -c <AGENT_CONTAINER> -- agent status
```

Chỉ dùng lệnh CR khi môi trường đã có CRD và resource đó. Output có thể chứa metadata hoặc cấu hình nhạy cảm, nên chỉ lưu phần cần thiết đã xử lý phù hợp.

CR status cho biết việc chấp nhận cấu hình theo controller. Tiếp tục tìm check tại executor, source/provider, host/port đã resolve, số lần chạy và lỗi. Sau đó mới xem metrics/logs cùng tags ở backend.

Một provider/source của cấu hình CR có thể giúp chứng minh Agent đang dùng resource mong muốn; không chỉ suy từ việc tên integration giống nhau. Chú ý source mới sau chuyển đổi và khoảng dữ liệu tới trễ.

## 20. Ví dụ mở rộng với OpenMetrics

Nếu ứng dụng lab có endpoint `/metrics`, container khai báo named port `metrics` và integration hỗ trợ cấu hình tương ứng, phần instance có thể chọn phạm vi nhỏ:

```yaml
openmetrics_endpoint: "http://%%host%%:%%port_metrics%%/metrics"
namespace: lab.checkout
metrics:
  - lab_queue_depth: queue.depth
```

Đây là payload instance cho OpenMetrics, cần đặt vào cấu trúc annotation/CR phù hợp và metric nguồn phải thật sự tồn tại. Nó không tự làm ứng dụng export metrics.

Cấu hình chọn metric và namespace cần theo semantics integration. Đừng bắt đầu bằng regex lấy mọi metric nếu chỉ cần một gauge để kiểm chứng; labels của endpoint có thể tạo nhiều dimensions và dữ liệu. [Kubernetes Prometheus and OpenMetrics Collection](https://docs.datadoghq.com/containers/kubernetes/prometheus/).

Đừng nhầm metrics namespace prefix với Kubernetes namespace. Một bên đặt tên nhóm metric; bên kia là phạm vi resource Kubernetes.

## 21. Bảng chẩn đoán

| Hiện tượng | Hướng kiểm tra |
|---|---|
| Pod có annotation nhưng không có config | Đúng cấp metadata, container name, JSON và discovery/provider |
| Integration không được tìm thấy | Tên check, package trong image executor và version |
| Host/port sai | Template variables, named ports và resolved config |
| Logs có nhưng metrics không | `.logs` và `.checks` là cấu hình/pipeline khác nhau |
| API không nhận CR | CRD, API version, schema và quyền thao tác |
| CR có nhưng không reconcile | Controller, Agent/Cluster Agent version, RBAC và config enable |
| CR target không hợp lệ | Namespace, kind/apiVersion/name và target support |
| CR đã accepted nhưng check lỗi | Executor, credentials, network, file access và integration config |
| Sửa CR nhưng config không đổi | Annotations ưu tiên, nguồn trùng và dữ liệu/config chưa cập nhật |
| Chỉ một số replicas có dữ liệu | Pods cũ/mới, node coverage, filters và locality |
| Mất sau reschedule | Source config gắn Pod tạm, template thiếu hoặc metadata chậm |
| Quá nhiều series/logs | Scope metrics, labels/tags, auto-config và nguồn thu trùng |

Bảng là hướng kiểm tra, không phải kết luận chắc chắn. Tìm bước đầu tiên sai trong chuỗi discovery → resolve → execute → delivery.

## 22. Bài thực hành và mẫu ghi nhận

Dùng một workload lab có container `cache` và endpoint đã biết. Chọn một phương án ở mỗi pha, tránh để annotations ưu tiên che kết quả CR mà không nhận ra.

1. Với annotations, đặt config tại Pod template và kiểm tra Pod thật nhận đúng giá trị.
2. Xác nhận template resolve, integration chạy và có dữ liệu đúng tags.
3. Thử thay container name trong một bản lab riêng để nhận ra lỗi matching, rồi sửa lại.
4. Nếu tổ hợp hỗ trợ CR, xác nhận CRD/controller/versions trước.
5. Chuyển sang resource CR theo kế hoạch, xử lý annotations cũ và quan sát nguồn config thực tế.
6. Thay một giá trị không nhạy cảm của check trong CR, xác nhận config và dữ liệu mới; ghi rõ có hay không thay vòng đời Pods.
7. Thử reschedule/rollout có kiểm soát để xem identity và template tiếp nối.
8. Gỡ phần cấu hình lab không còn dùng qua nguồn quản lý; xem có nguồn mặc định xuất hiện trở lại không.

Mẫu ghi nhận:

```text
Mục tiêu integration/logs:
Workload namespace / kind / name:
Container name và image:
Agent / Cluster Agent / chart hoặc Operator versions:

Phương án annotations hay CR:
CRD/controller/target support nếu dùng:
Nguồn cấu hình và precedence:
Template variables cùng giá trị đã resolve:
Code integration và executor:
Credentials/network/filesystem cần thiết:

Bằng chứng:
Object/Pod metadata thật:
Controller accepted nếu có:
Agent config source:
Check execution hoặc log tailing:
Dữ liệu backend và tags:
Tài nguyên/cardinality:
Rollout/reschedule và giới hạn:
Cách cập nhật hoặc gỡ config:
```

Đừng đánh dấu đạt chỉ vì manifest đã apply. Bằng chứng cần đi đến nguồn thực thi và dữ liệu cuối.

## 23. Câu hỏi tự kiểm tra

1. Autodiscovery tự động hóa phần nào và không tự mở điều kiện truy cập nào?
2. Container name trong annotation key khác integration name trong JSON thế nào?
3. Deployment metadata và Pod template metadata khác nhau ra sao với Autodiscovery?
4. Vì sao API Kubernetes nhận annotation chưa chứng minh JSON đó hợp lệ với Agent?
5. `%%host%%` khác localhost từ góc nhìn executor thế nào?
6. Vì sao `%%port%%` có thể không phải cổng metrics bạn muốn?
7. `.logs` có tự tạo integration metrics hoặc traces không?
8. Có CRD có đủ chứng minh DatadogInstrumentation controller đang hoạt động không?
9. `initConfig` của CR và `init_config` trong annotation cần được chuyển ra sao?
10. Khi annotations cùng áp dụng, CR mới có tự ghi đè mọi cấu hình cũ không?
11. Environment placeholder được nhìn từ Agent khác application environment thế nào?
12. Cập nhật checks/logs không cần sửa workload có đồng nghĩa mọi thay đổi APM cũng không cần Pod mới không?

Hãy chọn nguồn cấu hình phù hợp với khả năng cluster, rồi kiểm chứng target, template, executor và dữ liệu theo từng bước. Autodiscovery có giá trị khi cấu hình quan sát đi theo đúng workload trong môi trường động, đồng thời vẫn giữ rõ ownership, quyền truy cập và giới hạn thu thập.
