# Giới hạn thu thập theo container và image

Một cluster có thể chứa ứng dụng chính, proxy, helper, job thử nghiệm và chính Datadog Agent. Thu mọi tín hiệu từ mọi container thường tạo nhiều dữ liệu hơn nhu cầu điều tra thực tế. Giới hạn thu thập giúp nhóm chọn đúng nguồn cần theo dõi, giảm dữ liệu ít giá trị và kiểm soát cấu hình khi workload thay đổi.

Bài học tập trung vào bộ lọc container của Datadog Agent: chọn container theo tên, image hoặc namespace; tách chính sách logs và metrics; hiểu include/exclude; rồi kiểm chứng rằng phần dữ liệu cần cho vận hành vẫn còn đầy đủ.

## 1. Bắt đầu từ mục tiêu và đường thu thập

Trước khi viết filter, mô tả kết quả mong muốn bằng ngôn ngữ vận hành.

Ví dụ:

> Giữ metrics của ứng dụng và sidecar để điều tra tài nguyên. Thu logs từ checkout và payment. Bỏ logs debug-helper trong môi trường thử, vì nguồn này tạo nhiều dòng lặp và đã có cách kiểm tra riêng.

Mô tả này rõ hơn “exclude helper”, vì nó phân biệt tín hiệu cần giữ với tín hiệu cần bỏ.

| Nhu cầu | Điểm kiểm soát phù hợp |
|---|---|
| Không thu logs từ một container | Filter logs hoặc annotation tương ứng |
| Không thu metrics/Autodiscovery checks từ nhóm container | Filter metrics theo phạm vi đã xác định |
| Loại một container khỏi phạm vi Autodiscovery | Filter global hoặc annotation phù hợp |
| Giảm số dòng log của ứng dụng | Cấu hình logging hoặc processing đúng đường dữ liệu |
| Giảm traces xuất từ SDK | Sampling hoặc cấu hình tracing riêng |
| Chỉ ẩn một nhóm dữ liệu khi xem | Query/filter ở giao diện, không thay collection |

Datadog Docker Agent chỉ rõ các allowlist/blocklist container của Autodiscovery không tác động đến traces và DogStatsD. Vì vậy, loại container ở đây không có nghĩa chặn mọi telemetry mà ứng dụng có thể gửi. [Docker Agent: ignore containers](https://docs.datadoghq.com/containers/docker/#ignore-containers).

### Vẽ đường đi trước khi chọn filter

```mermaid
flowchart LR
    C[Container và workload] --> A[Agent discovery]
    A --> M[Metrics và integration checks]
    A --> L[Log collection]
    C --> T[SDK tracing hoặc OTLP]
    C --> S[DogStatsD hoặc đường gửi khác]
    M --> D[Datadog]
    L --> D
    T --> D
    S --> D
```

Filter đặt ở nhánh Agent discovery không tự áp dụng cho hai nhánh xuất trực tiếp từ SDK hoặc client. Nếu logs vẫn xuất hiện sau khi exclude, cần tìm xem còn log router hoặc exporter khác hay không.

## 2. Phân biệt container name, pod name và image reference

Ba định danh thường dùng có ý nghĩa khác nhau:

| Định danh | Ví dụ | Phạm vi phù hợp |
|---|---|---|
| Container name | `debug-helper` | Vai trò container trong pod hoặc runtime |
| Pod name | `checkout-7c9d8b6f5d-x4p7q` | Một instance pod |
| Image reference | `registry.example.com/tools/debug-helper:v3` | Phần mềm được đóng gói |
| Namespace | `sandbox` | Nhóm workload Kubernetes |

Filter regex `name:` áp dụng cho tên container, không phải tên pod. Filter `image:` đối chiếu image reference, có thể gồm registry, tag hoặc digest. [Container discovery patterns](https://docs.datadoghq.com/containers/guide/container-discovery-management/).

Ví dụ pod checkout có ba container:

```text
Pod: checkout-7c9d8b6f5d-x4p7q
Namespace: payments
Containers:
  app          -> registry.example.com/apps/checkout:2026.11
  proxy        -> registry.example.com/platform/proxy:v2
  debug-helper -> registry.example.com/tools/debug-helper:v3
```

Nếu dùng `name:^checkout$`, filter không tự khớp container `app` chỉ vì pod hoặc service có tên checkout.

Nếu dùng image ngắn `debug-helper` không có ranh giới rõ, có thể khớp các image khác chứa cùng chuỗi. Cần viết pattern theo dữ liệu Agent quan sát được.

### Không dựa vào cách người viết manifest rút gọn image

Một manifest có thể dùng tên image rút gọn, nhưng metadata runtime hoặc Agent có thể chứa registry/path đầy đủ. Khi kiểm chứng, lấy giá trị thực tế thay vì chỉ xem chuỗi trong source manifest.

Nếu chuyển registry hoặc đổi từ tag sang digest, cần đưa biến thể đó vào tập thử của filter. Một chính sách đúng với image hôm nay có thể không còn khớp sau khi pipeline phát hành đổi định dạng.

## 3. Chọn đúng nhóm filter

Datadog có ba nhóm include/exclude regex:

| Nhóm | Include | Exclude |
|---|---|---|
| Global | `DD_CONTAINER_INCLUDE` | `DD_CONTAINER_EXCLUDE` |
| Metrics | `DD_CONTAINER_INCLUDE_METRICS` | `DD_CONTAINER_EXCLUDE_METRICS` |
| Logs | `DD_CONTAINER_INCLUDE_LOGS` | `DD_CONTAINER_EXCLUDE_LOGS` |

Các biến này dùng danh sách pattern được phân tách bằng dấu cách. Mỗi pattern có prefix được hỗ trợ như `name:`, `image:` hoặc `kube_namespace:`. [Container filters của Docker Agent](https://docs.datadoghq.com/containers/docker/#ignore-containers).

Đây không phải ngôn ngữ query của Log Explorer hay Metrics Explorer. Không chép nguyên truy vấn `service:checkout env:production` vào biến container filter rồi mong Agent diễn giải như tags tìm kiếm.

### Chọn phạm vi hẹp nhất đáp ứng mục tiêu

Nếu chỉ muốn bỏ logs của sidecar, bắt đầu bằng nhóm logs. Dùng global exclusion có thể làm mất cả dữ liệu metrics và integration checks đang cần cho điều tra.

Ngược lại, nếu mục tiêu là loại khỏi Autodiscovery, chỉ exclude logs sẽ không đạt mục tiêu đó.

Một bảng quyết định minh họa:

| Workload | Metrics | Logs | Lý do |
|---|---|---|---|
| checkout app | Giữ | Giữ | Điều tra lỗi và độ trễ |
| payment app | Giữ | Giữ | Theo dõi luồng thanh toán |
| proxy | Giữ | Chọn lọc | Cần tài nguyên và lỗi proxy |
| debug-helper thử nghiệm | Giữ hoặc bỏ theo yêu cầu | Bỏ trong phạm vi thử | Tránh dòng lặp |
| database | Giữ integration phù hợp | Theo chính sách riêng | Không bỏ nhầm dữ liệu quan trọng |

Không lấy bảng này làm chính sách mặc định cho mọi cluster. Mỗi nhóm cần quyết định theo câu hỏi vận hành và nguồn thay thế.

## 4. Viết regex với ranh giới có chủ đích

Ví dụ pattern loại logs theo đúng tên container:

```text
DD_CONTAINER_EXCLUDE_LOGS=name:^debug-helper$
```

Ví dụ theo repository image, chấp nhận tag hoặc digest:

```text
DD_CONTAINER_EXCLUDE_LOGS=image:^registry[.]example[.]com/tools/debug-helper(:|@|$)
```

Pattern thứ hai minh họa ba ý:

- `^` neo đầu chuỗi.
- `[.]` biểu diễn dấu chấm literal trong registry.
- `(:|@|$)` tạo ranh giới sau tên repository.

Nó nhằm tránh khớp `debug-helper-extra` chỉ vì tên bắt đầu giống nhau. Các giá trị registry trong bài là ví dụ, cần thay bằng dữ liệu thật.

### Tập kiểm tra pattern

| Image quan sát được | Kỳ vọng với pattern trên |
|---|---|
| `registry.example.com/tools/debug-helper:v3` | Khớp |
| `registry.example.com/tools/debug-helper@sha256:abc123` | Khớp tiền tố repository và digest |
| `registry.example.com/tools/debug-helper` | Khớp tên repository |
| `registry.example.com/tools/debug-helper-extra:v3` | Không khớp |
| `other.example.com/tools/debug-helper:v3` | Không khớp |
| `registry.example.com/apps/checkout:v3` | Không khớp |

Digest rút gọn trong bảng chỉ minh họa chuỗi kiểm thử; không phải digest image hợp lệ để triển khai.

Regex dùng trong Agent có xử lý tương thích riêng cho image filters ở một số dạng. Khi cần kiểm chứng kết quả chính xác, dùng phiên bản Agent thực tế, không chỉ một trang regex tester có thể dùng engine khác. [Mã nguồn regex filter của Datadog Agent](https://github.com/DataDog/datadog-agent/blob/main/comp/core/workloadfilter/legacy/filter.go).

### Tránh nhầm regex với glob

`debug-helper*` trong regex không có nghĩa “mọi chuỗi bắt đầu bằng debug-helper” theo cách shell glob thường được hiểu. Nếu muốn một prefix, viết pattern regex tương ứng và kiểm tra các tên gần giống.

Cũng không đặt `.*` trần làm một filter hoàn chỉnh. Pattern cần prefix như `image:.*` hoặc `name:.*`.

## 5. Nhiều pattern là nhiều khả năng khớp

Một lỗi phổ biến là viết:

```text
DD_CONTAINER_EXCLUDE_LOGS=name:^debug-helper$ kube_namespace:^sandbox$
```

rồi hiểu là “chỉ bỏ debug-helper trong sandbox”.

Trong bộ lọc regex, các pattern được xét như các khả năng khớp độc lập. Cấu hình trên có thể loại logs của mọi debug-helper và logs của mọi container thuộc sandbox. Nó không biểu diễn phép giao giữa hai điều kiện. Có thể xác nhận hành vi này trong phần đánh giá include/exclude của Agent. [Datadog Agent legacy filter](https://github.com/DataDog/datadog-agent/blob/main/comp/core/workloadfilter/legacy/filter.go).

| Container | Namespace | Kỳ vọng nếu mục tiêu là giao | Kết quả của hai pattern độc lập |
|---|---|---|---|
| debug-helper | sandbox | Bỏ logs | Bỏ logs |
| app | sandbox | Giữ logs | Bỏ logs |
| debug-helper | production | Giữ logs | Bỏ logs |
| app | production | Giữ logs | Giữ logs |

Nếu cần điều kiện AND giữa tên, image và namespace, dùng cơ chế biểu thức phù hợp với Agent đang chạy hoặc annotation áp dụng đúng workload.

Đừng viết chữ `AND` vào danh sách pattern rồi giả định Agent sẽ hiểu giống query trong giao diện.

## 6. Hiểu include/exclude theo từng nhóm

Trong cùng nhóm regex, include có thể tạo ngoại lệ cho exclude. Nhưng global và các nhóm chọn lọc logs/metrics không được dùng như một lớp phủ cho phép mở lại tùy ý. Pod exclusion annotations có ưu tiên cao hơn. [Inclusion and exclusion behavior](https://docs.datadoghq.com/containers/guide/container-discovery-management/#inclusion-and-exclusion-behavior).

Để tránh suy luận theo tên “allowlist”, cần kiểm tra cả trường hợp không khớp rule. Chỉ khai báo include không có nghĩa mọi container khác sẽ tự bị loại.

### Ma trận minh họa cho nhóm logs

Giả sử log collection đã được bật, có nguồn log hợp lệ và không có rule khác:

| Include logs | Exclude logs | Container thử | Kết quả filter |
|---|---|---|---|
| Không có | Không có | app bất kỳ | Không bị loại bởi nhóm này |
| checkout | Không có | payment | Không tự bị loại |
| checkout | Tất cả | checkout | Được giữ bởi ngoại lệ include |
| checkout | Tất cả | payment | Bị loại |
| checkout | checkout | checkout | Include cùng nhóm có ưu tiên |
| Không có | helper | helper | Bị loại |

Bảng chỉ mô tả quyết định filter. “Không bị loại” chưa chứng minh có log, vì còn phụ thuộc Agent logs enabled, discovery và quyền đọc nguồn.

### Không mở lại global exclusion bằng include logs

Ví dụ không đạt mục tiêu “bỏ metrics nhưng giữ logs”:

```text
DD_CONTAINER_EXCLUDE=image:^registry[.]example[.]com/tools/debug-helper(:|@|$)
DD_CONTAINER_INCLUDE_LOGS=image:^registry[.]example[.]com/tools/debug-helper(:|@|$)
```

Container đã bị loại global thì include logs riêng không phải cách khôi phục.

Nếu chỉ cần bỏ metrics, dùng exclude metrics tương ứng và để đường logs được cấu hình theo nhu cầu. Nếu cần chỉ giữ một tập logs, tạo cặp include/exclude trong chính nhóm logs.

### Annotation không phải một ngoại lệ include

Khi một pod hoặc container có annotation exclusion phù hợp đặt `"true"`, rule include rộng ở Agent không bảo đảm sẽ giữ lại nó. Vì vậy, lúc dữ liệu mất, phải kiểm tra annotation cùng cấu hình Agent.

Không tạo thêm include rộng chỉ để “thắng” một exclusion chưa rõ nguồn. Cách đó có thể mở thu thập nhiều workload ngoài dự kiến mà vẫn không sửa đúng nguyên nhân.

## 7. Ví dụ Helm: bỏ logs của một image, giữ metrics

Mục tiêu: tiếp tục quan sát tài nguyên của debug-helper nhưng bỏ logs do Agent thu từ image đó.

Trong values của chart Datadog, phần minh họa:

```yaml
datadog:
  containerExcludeLogs: 'image:^registry[.]example[.]com/tools/debug-helper(:|@|$)'
```

Đây là phần cần hợp nhất vào cấu hình hiện có. Nó không bật logs cho workload khác, không định nghĩa API key và không thay toàn bộ values.

Các keys `containerExcludeLogs`, `containerIncludeLogs` và các biến thể metrics/global thuộc cấu hình chart. Đối chiếu values của phiên bản chart đang dùng. [Datadog Helm chart values](https://github.com/DataDog/helm-charts/blob/main/charts/datadog/values.yaml).

Kết quả cần kiểm chứng:

| Kiểm tra | Kỳ vọng |
|---|---|
| Log marker mới từ helper | Không được Agent xuất theo đường đã loại |
| Metrics của helper | Còn theo cấu hình metrics hiện tại |
| Logs của app cạnh helper | Tiếp tục cập nhật |
| Agent | Hoạt động bình thường |
| Đường gửi khác của helper | Đánh giá riêng nếu có |

Đừng chỉ tìm thấy log cũ rồi kết luận filter không hoạt động. Chọn marker phát sinh sau thời điểm cấu hình có hiệu lực.

## 8. Ví dụ chỉ thu logs của nhóm image đã chọn

Mục tiêu: Agent thu logs container từ checkout và payment; các container khác không nằm trong tập logs mặc định.

```yaml
datadog:
  logs:
    enabled: true
    containerCollectAll: true
  containerExcludeLogs: 'image:.*'
  containerIncludeLogs: >-
    image:^registry[.]example[.]com/apps/checkout(:|@|$)
    image:^registry[.]example[.]com/apps/payment(:|@|$)
```

YAML folded string `>-` tạo một chuỗi với các pattern cách nhau bằng dấu cách. Hai pattern là hai image được cho phép, không phải hai điều kiện phải cùng đúng.

Chính sách này chỉ mô tả logs. Metrics không bị loại bởi cặp filter logs, nhưng vẫn chịu mọi cấu hình metrics/global khác đang tồn tại.

Kubernetes log collection cần được bật. Khi collect-all tắt, workload cần cấu hình logs tường minh bằng cơ chế được hỗ trợ; include không tự tạo toàn bộ cấu hình nguồn log. [Kubernetes log discovery](https://docs.datadoghq.com/containers/kubernetes/log/#log-discovery).

### Điều kiện có thể làm ứng dụng vẫn thiếu logs

- Global exclusion cũ còn tồn tại.
- Pod có annotation logs exclusion.
- Image thực tế khác pattern, chẳng hạn đổi registry.
- Agent chưa nhận cấu hình mới trên node của workload.
- Container không ghi ra nguồn Agent đang đọc.
- Quyền hoặc đường dẫn log chưa đúng.

Đây là các phần của đường thu thập cần kiểm tra, không phải lý do tăng thêm include tùy ý.

## 9. Ví dụ Operator: đặt filter trên node Agent

Khi dùng Datadog Operator, một cách cấu hình biến môi trường là đặt ở override của node Agent:

```yaml
spec:
  override:
    nodeAgent:
      env:
        - name: DD_CONTAINER_EXCLUDE_LOGS
          value: 'name:^debug-helper$'
```

Đoạn này phải được hợp nhất vào tài nguyên `DatadogAgent` hiện có. Nếu danh sách `env` đã có các giá trị khác, giữ và hợp nhất đúng cơ chế quản lý cấu hình, tránh thay mất credentials hoặc các setting không liên quan.

Nguồn cấu hình chuẩn là manifest/values do nhóm quản lý. Sửa tạm biến trong một container đang chạy không tạo chính sách bền vững cho lần rollout kế tiếp.

Sau khi áp dụng qua quy trình triển khai của môi trường, kiểm tra Agent hiệu lực trên các node liên quan. Không kết luận toàn cluster đã đổi chỉ từ một Pod Agent canary.

Nếu dùng Docker hoặc ECS, đặt các biến trên đúng container Agent theo cách nền tảng hỗ trợ. Đặt `DD_CONTAINER_EXCLUDE_LOGS` vào application container không có nghĩa Agent trên host sẽ đọc được nó.

## 10. Loại logs của một container trong pod bằng annotation

Khi chỉ một workload cần ngoại lệ, annotation có thể thể hiện phạm vi gần ứng dụng hơn.

Ví dụ một Deployment có container `app` và `debug-helper`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout
spec:
  template:
    metadata:
      annotations:
        ad.datadoghq.com/debug-helper.logs_exclude: "true"
    spec:
      containers:
        - name: app
          image: registry.example.com/apps/checkout:v1
        - name: debug-helper
          image: registry.example.com/tools/debug-helper:v3
```

Manifest chỉ minh họa các phần liên quan, chưa đầy đủ để triển khai một Deployment.

Điểm quan trọng:

- Annotation nằm trong pod template của Deployment.
- `debug-helper` trong key phải đúng tên container.
- `logs_exclude` giới hạn vào logs.
- Giá trị annotation là chuỗi `"true"`.

Pod exclusion annotations được tài liệu Datadog mô tả cho Agent 7.45 trở lên. Nếu dùng `ad.datadoghq.com/logs_exclude` không kèm container name, phạm vi là logs của cả pod. [Pod exclude configuration](https://docs.datadoghq.com/containers/guide/container-discovery-management/#pod-exclude-configuration).

Không đặt annotation chỉ ở metadata ngoài cùng của Deployment rồi mặc định Pod có annotation đó. Kiểm tra Pod được tạo thực tế.

### Annotation logs không phải cấu hình bật logs

Một annotation exclusion quyết định bỏ dữ liệu. Cấu hình `ad.datadoghq.com/app.logs` hoặc cơ chế khai báo logs khác quyết định nguồn và cách thu. Hai việc khác nhau.

Tài liệu log collection nêu exclusions có thể ưu tiên hơn cấu hình logs tường minh, kể cả Autodiscovery hoặc DatadogInstrumentation. Vì vậy thêm log config mới không tự vượt một exclusion đang có. [Kubernetes log filtering](https://docs.datadoghq.com/containers/kubernetes/log/#filtering).

## 11. Khi cần điều kiện AND: CEL trên Agent phù hợp

Từ Agent 7.73, Datadog hỗ trợ `cel_workload_exclude` để biểu diễn điều kiện loại trừ. Các rule có thể dùng container name, image reference và pod metadata được hỗ trợ. Pod labels cần Agent 7.85 trở lên. [Advanced CEL exclusion](https://docs.datadoghq.com/containers/guide/container-discovery-management/#advanced-cel-exclusion).

Ví dụ chỉ bỏ logs của debug-helper trong namespace sandbox:

```yaml
cel_workload_exclude:
  - products: [logs]
    rules:
      containers:
        - container.name == "debug-helper" && container.pod.namespace == "sandbox"
```

Đây là cấu hình dạng `datadog.yaml`. Không chép nguyên key này vào values chart hoặc Operator schema nếu chúng yêu cầu một vị trí khác.

| Container | Namespace | Kết quả riêng của rule CEL |
|---|---|---|
| debug-helper | sandbox | Loại logs |
| app | sandbox | Không khớp rule này |
| debug-helper | production | Không khớp rule này |
| app | production | Không khớp rule này |

Với nhiều điều kiện cần giao, đặt `&&` trong cùng một biểu thức. Nhiều rule độc lập có thể mở rộng tập bị loại theo OR, nên việc tách dòng không chỉ là định dạng.

### Kiểm tra cấu trúc trước rollout

Tài liệu hiện hành cung cấp lệnh:

```text
agent workloadfilter verify-cel < cel-rules.yaml
```

Đầu vào là danh sách rule bundles đúng định dạng lệnh yêu cầu. Ví dụ nội dung `cel-rules.yaml` để xác minh là:

```yaml
- products: [logs]
  rules:
    containers:
      - container.name == "debug-helper" && container.pod.namespace == "sandbox"
```

Kiểm tra lệnh có trong Agent đang dùng. Cấu hình CEL sai cấu trúc hoặc cú pháp có thể làm Agent thoát với lỗi; vì vậy cần kiểm tra trước triển khai rộng và xác nhận Agent tiếp tục hoạt động sau đổi cấu hình.

Các ví dụ include/exclude regex ở phần trước không mô tả đầy đủ mọi tương tác khi đồng thời có CEL. Chọn cơ chế phù hợp, ghi lại các rule còn hiệu lực và kiểm thử kết quả của tổ hợp thật; tránh xếp nhiều cơ chế chỉ để bù một điều kiện chưa hiểu.

## 12. Exclude metrics có thể ảnh hưởng integration checks

Một container có thể được Agent dùng làm đối tượng cho Autodiscovery integration. Khi hạn chế metrics discovery, cần kiểm tra cả check phục vụ phần mềm đó.

Ví dụ image Redis tạo nhiều dữ liệu, nhóm định exclude metrics của image. Trước khi áp dụng, cần biết dashboard cache và monitor đang dựa vào:

- Container resource metrics.
- Redis integration checks qua Autodiscovery.
- Metrics do ứng dụng gửi.
- Cloud integration hoặc collector khác.

Nếu dữ liệu quan trọng đến từ check bị bỏ lịch chạy, giảm thu thập đã tạo khoảng trống vận hành. Đặt chính sách theo nguồn thực tế, không chỉ theo tên image.

### Khi chỉ muốn giảm một loại metric

Bỏ cả container là một biện pháp khá rộng. Nếu mục tiêu chỉ là giảm một tập phép đo quá nhiều dimensions hoặc một check quá chi tiết, xem cấu hình tại integration hoặc nguồn metric tương ứng.

Tương tự, nếu chỉ cần bỏ dòng health-check lặp, việc loại toàn bộ logs container có thể bỏ cả lỗi ứng dụng. Chọn điểm kiểm soát đáp ứng đúng yêu cầu.

## 13. Vì sao container count có thể không giảm

Một số metric đếm containers/pods tổng thể không bị ảnh hưởng bởi các filter này, chẳng hạn nhóm `kubernetes.containers.running` và `docker.containers.running`. Không dùng riêng số đếm tổng để kết luận filter đã thành công hay thất bại. [Container counts và filtering](https://docs.datadoghq.com/containers/docker/#ignore-containers).

Ví dụ:

```text
Trước:
10 containers đang chạy
Agent thu logs từ 10 containers theo cấu hình hiện tại

Sau:
10 containers vẫn đang chạy
Agent chỉ thu logs từ 3 containers được chọn
```

Hai con số đo hai điều khác nhau: tồn tại của tài nguyên và phạm vi thu thập một tín hiệu.

Cũng không suy hóa đơn giảm theo đúng tỷ lệ container bị filter. Cách tính từng sản phẩm, metrics, logs và nguồn khác cần được đánh giá bằng usage thực tế của tài khoản.

Các Kubernetes/OpenShift pause containers có xử lý mặc định riêng của Agent. Giữ hành vi mặc định nếu không có nhu cầu quan sát đã xác định; không mở rộng chỉ để làm số container trong các màn hình giống nhau.

## 14. Kiểm chứng trước và sau bằng dữ liệu mới

### Lập bảng kỳ vọng

Tạo tập container mẫu bao gồm trường hợp được giữ, bị loại và tên gần giống:

| Mẫu | Kỳ vọng metrics | Kỳ vọng logs |
|---|---|---|
| checkout app | Giữ | Giữ |
| payment app | Giữ | Giữ |
| debug-helper đúng phạm vi | Theo quyết định | Bỏ |
| debug-helper ngoài phạm vi | Giữ nếu đã định | Giữ |
| debug-helper-extra | Giữ | Giữ |
| app có exclusion annotation | Theo annotation và cấu hình | Theo annotation và cấu hình |

Nếu dùng chính sách toàn cluster theo image, dòng “ngoài phạm vi” cần được định nghĩa lại đúng ý nghĩa. Không đánh giá rule bằng một mục tiêu khác với mục tiêu đã viết.

### Ghi nhận mốc ban đầu

Ghi cấu hình, Agent/chart/operator versions, node, container identity và thời điểm. Xác nhận logs/metrics đang đến trước khi thử loại.

Một container vốn không có logs không phải mẫu tốt để chứng minh log exclusion hoạt động.

### Tạo marker không nhạy cảm

Cho container thử ghi một thông điệp nhận diện có mã đợt thử hữu hạn, ví dụ:

```text
collection_filter_trial stage=after workload=debug-helper
```

Chỉ dùng dữ liệu giả, không chứa secret. Chọn cửa sổ thời gian sau thời điểm filter có hiệu lực và xét độ trễ pipeline.

### Kiểm tra cả dữ liệu giữ và dữ liệu bỏ

- Mẫu bị loại không còn tạo dữ liệu mới theo nhánh đã chọn.
- Mẫu được giữ vẫn cập nhật.
- Metrics/logs khác không biến mất ngoài dự kiến.
- Agent và các check quan trọng vẫn hoạt động.
- Traces hoặc DogStatsD được đánh giá độc lập nếu còn dùng.
- Dữ liệu lịch sử được phân biệt với dữ liệu phát sinh sau đổi cấu hình.

Filter ở thu thập không xóa dữ liệu đã được gửi và lưu trước đó. Query quá rộng về thời gian có thể làm bạn tưởng logs mới vẫn đến.

## 15. Chẩn đoán khi filter không cho kết quả mong muốn

| Hiện tượng | Cần kiểm tra |
|---|---|
| Không loại được image | Full image reference, regex và registry thực tế |
| Loại cả namespace ngoài ý muốn | Các pattern độc lập bị hiểu nhầm là AND |
| Include không khôi phục logs | Global exclusion, annotation, CEL còn hiệu lực |
| Không thấy logs dù include khớp | Logs enabled, nguồn log và cấu hình discovery |
| Chỉ một số node có hành vi mới | Rollout Agent và cấu hình hiệu lực trên từng node |
| Container count không đổi | Metric count có chịu filter không |
| Traces vẫn đến | Đường tracing không thuộc filter Autodiscovery |
| Agent lỗi startup sau CEL | Cấu trúc, cú pháp và phiên bản hỗ trợ |
| Logs trùng dù đã lọc | Có nhiều đường thu cùng nguồn |
| Metrics quan trọng mất | Exclusion metrics/global ảnh hưởng integration |

Các bước kiểm tra trạng thái Agent và log collection được mô tả trong tài liệu troubleshooting. [Container troubleshooting](https://docs.datadoghq.com/containers/troubleshooting/).

Có thể dùng các lệnh thông tin phù hợp với môi trường để xem Agent status và cấu hình check. Ví dụ trong Agent container, các lệnh `agent status` và `agent configcheck` giúp kiểm tra trạng thái và cấu hình integrations; dùng đúng binary theo bản cài. [Agent commands](https://docs.datadoghq.com/agent/configuration/agent-commands/).

Không dùng “không thấy log” làm bằng chứng duy nhất nếu Agent cũng đang mất kết nối. Cần chứng minh mẫu được giữ vẫn gửi thành công trong cùng khoảng.

Khi kiểm tra environment hoặc configuration output, tránh đưa API keys, headers và credentials vào biên bản chia sẻ.

## 16. Rollout và rollback chính sách thu thập

Một chính sách collection có thể làm mất tín hiệu phục vụ cảnh báo. Vì vậy triển khai như một thay đổi vận hành có phạm vi và bằng chứng.

### Trước rollout

- Xác định owner của Agent và của workload.
- Thống nhất mục tiêu theo từng tín hiệu.
- Lưu cấu hình hiện tại trong hệ thống quản lý cấu hình.
- Kiểm tra monitor/dashboard phụ thuộc dữ liệu sắp bỏ.
- Chuẩn bị tập mẫu và kỳ vọng.
- Kiểm tra cú pháp theo Agent/chart/operator versions.

### Canary

Áp dụng ở phạm vi nhỏ có thể quan sát. Xác nhận pattern khớp đúng và dữ liệu được giữ vẫn hoạt động.

Đối với rule theo image, thử cả tag mới và digest nếu pipeline phát hành có thể dùng chúng. Đối với annotation, kiểm tra Pod thật có đúng container name và annotation.

### Mở rộng

Theo dõi ingestion, lỗi Agent, dữ liệu giữ lại và cảnh báo trong khoảng đủ để thấy chu kỳ workload. Một cron job chạy mỗi ngày có thể chưa được kiểm chứng trong thử nghiệm vài phút.

### Rollback

Khôi phục cấu hình trước tại đúng nguồn quản lý và xác nhận dữ liệu mới quay lại. Đừng chỉ sửa một Pod Agent tạm thời rồi bỏ qua chart hoặc Operator sẽ áp lại cấu hình cũ.

Rollback không tạo lại dữ liệu chưa từng được thu trong khoảng bị loại. Ghi lại mốc thời gian để người điều tra sau hiểu khoảng trống.

## 17. Đo hiệu quả mà vẫn giữ khả năng điều tra

Ví dụ nhóm bỏ logs lặp của helper trong sandbox và giữ logs lỗi ứng dụng.

Số liệu nên so:

| Chỉ số | Ý nghĩa |
|---|---|
| Log volume theo nguồn | Dữ liệu mục tiêu có giảm không |
| Log error coverage | Vẫn tìm được lỗi cần điều tra không |
| Metrics và check health | Có mất giám sát ngoài dự kiến không |
| Agent CPU/memory | Footprint thay đổi thế nào |
| Số workload được giữ | Chính sách có bao phủ đúng tập cần theo dõi không |
| Usage theo sản phẩm | Đầu vào đánh giá chi phí thực tế |

Giữ khoảng thời gian và tải tương đối tương đương. Tổng log volume giảm có thể do lưu lượng ứng dụng giảm, không phải do filter.

Mỗi chính sách nên có owner, lý do, phạm vi, ngày xem lại và cách kiểm chứng. Image dùng cho debug hôm nay có thể trở thành thành phần production cần logs vào tháng sau.

Không tạo allowlist phụ thuộc một tag release cố định nếu mục tiêu là theo dõi mọi bản phát hành của ứng dụng. Ngược lại, nếu chỉ cho một bản cụ thể phục vụ thử nghiệm, phải ghi rõ thời hạn và điều kiện thay đổi.

## 18. Case study: helper biến mất cùng metrics sau khi giảm logs

Một nhóm muốn giảm logs lặp của debug-helper. Họ dùng `DD_CONTAINER_EXCLUDE` theo image. Log volume giảm, nhưng dashboard tài nguyên helper và một check liên quan cũng không còn dữ liệu mới.

### Nguyên nhân cần nhận diện

Mục tiêu chỉ là logs, nhưng cấu hình dùng global exclusion. Đây là sai lệch phạm vi trước khi cần nghĩ đến lỗi network hoặc quyền Agent.

### Phương án điều chỉnh

1. Ghi lại dữ liệu nào đã mất và monitor nào bị ảnh hưởng.
2. Thay global exclusion bằng filter logs phù hợp.
3. Kiểm tra annotation hoặc rule khác không tiếp tục loại metrics.
4. Thử bằng logs marker mới và metrics cập nhật.
5. Mở rộng theo kế hoạch rollout của nhóm.

### Bằng chứng hoàn thành

- Logs helper không còn được thu theo đường đã chọn.
- Metrics cần thiết của helper tiếp tục cập nhật.
- App chính vẫn có logs và metrics.
- Các check quan trọng hoạt động.
- Cấu hình có owner và được quản lý tại nguồn chuẩn.

Nếu traces helper vẫn xuất hiện, đó chưa phải lỗi của filter logs. Cần quyết định riêng liệu tracing có thuộc phạm vi thay đổi hay không.

## 19. Bài tập thiết kế chính sách

Bạn quản lý một namespace `payments` và một namespace `sandbox`. Mỗi pod ứng dụng có container `app`, `proxy` và đôi khi `debug-helper`.

Yêu cầu:

- Giữ metrics của app và proxy.
- Giữ logs app trong cả hai namespace.
- Bỏ logs debug-helper chỉ trong sandbox.
- Không làm mất logs debug-helper trong payments.
- Không thay đổi tracing.
- Thử cả image có tag và image được định danh bằng digest.

Hãy tạo:

1. Bảng mục tiêu theo container, namespace và tín hiệu.
2. Cấu hình bằng annotation hoặc biểu thức AND được phiên bản Agent hỗ trợ.
3. Tập mẫu khớp, không khớp và tên gần giống.
4. Bảng kết quả có xét global rules và annotation đang tồn tại.
5. Kịch bản kiểm chứng logs mới cùng metrics được giữ.
6. Kế hoạch rollback và owner của chính sách.

Giải thích vì sao chuỗi `name:^debug-helper$ kube_namespace:^sandbox$` không đáp ứng yêu cầu giao hai điều kiện.

Kết quả tốt là một chính sách có phạm vi rõ, cấu hình đúng lớp, tập kiểm chứng đủ phân biệt giữ/bỏ và bằng chứng rằng dữ liệu phục vụ điều tra vẫn còn. Giảm lượng thu thập chỉ có giá trị khi nhóm vẫn trả lời được những câu hỏi vận hành cần thiết.