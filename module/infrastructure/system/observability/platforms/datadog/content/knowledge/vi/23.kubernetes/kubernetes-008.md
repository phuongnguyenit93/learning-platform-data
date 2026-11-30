# Admission Controller và lựa chọn instrumentation tự động

Cài Datadog Agent trên Kubernetes chưa tự bảo đảm mọi ứng dụng có traces. Ứng dụng cần SDK được nạp đúng, một đường gửi tới Trace Agent và cấu hình nhận diện service. Admission Controller có thể tự động bổ sung một phần cấu hình pod, còn cơ chế SDK injection hoặc Single Step Instrumentation quyết định cách thư viện tracing đi vào ứng dụng.

Bài này phân biệt các lựa chọn đó và hướng dẫn rollout có phạm vi rõ trong một namespace lab. Ta đi từ cấu hình mong muốn, pod mới sau admission, SDK hoạt động đến trace thực tế; không coi một label hoặc một init container là bằng chứng APM đã hoàn tất.

## 1. Admission Controller nằm ở đâu trong quá trình tạo pod?

Kubernetes có cơ chế admission webhooks để kiểm tra hoặc sửa request trước khi object được lưu theo quy trình API. Mutating webhook trả về thay đổi cho object; nó không phải tiến trình chạy bên trong từng ứng dụng.

```mermaid
flowchart LR
    D[Deployment tạo pod mới] --> A[Kubernetes API admission]
    A --> W[Datadog mutating webhook]
    W --> P[Pod spec sau mutation]
    P --> K[Scheduler và kubelet]
    K --> R[Ứng dụng khởi động với cấu hình đã nhận]
    R --> T[SDK gửi traces tới Agent]
    T --> B[Datadog APM]
```

Datadog Admission Controller là thành phần của Cluster Agent, có thể bổ sung cấu hình kết nối SDK/DogStatsD và standard tags vào pod. Đây là `MutatingAdmissionWebhook`, không đồng nghĩa mọi application code đã có instrumentation. [Tài liệu Datadog Admission Controller](https://docs.datadoghq.com/containers/cluster_agent/admission_controller/).

Phân biệt các lớp lỗi:

| Lớp | Ví dụ |
| --- | --- |
| Admission | API server không gọi được webhook hoặc object không khớp scope |
| Mutation | Pod mới không có phần cấu hình mong đợi |
| Startup/injection | SDK image không tải được hoặc injector khởi tạo lỗi |
| Runtime instrumentation | Process chạy nhưng SDK không được nạp đúng |
| Trace transport | SDK không kết nối được Trace Agent |
| Backend/query | Traces gửi sai site/service hoặc chưa chọn đúng thời gian |

Điều tra theo thứ tự giúp tránh sửa endpoint Agent khi pod còn chưa được inject SDK.

## 2. Inject cấu hình không giống inject SDK

Một pod có thể nhận `DD_AGENT_HOST` hoặc `DD_TRACE_AGENT_URL` để biết nơi gửi dữ liệu. Nếu application chưa có SDK tracing, các biến đó không tự tạo spans.

Tương tự, nhận `DD_SERVICE`, `DD_ENV`, `DD_VERSION` giúp đặt metadata. Nó không tự biến một process không được hỗ trợ thành ứng dụng có đầy đủ traces.

| Việc được tự động hóa | Điều nó giải quyết | Điều còn cần |
| --- | --- | --- |
| Agent endpoint injection | Ứng dụng biết đường tới receiver | SDK/client phải tồn tại và gửi đúng protocol |
| Standard tag injection | Nhận diện service/env/version | Giá trị phải phản ánh workload thực tế |
| SDK/library injection | Đưa thư viện và cơ chế nạp vào pod | Runtime/framework tương thích, process nạp thành công |
| SSI workload targeting | Chọn workload và cấu hình instrumentation tập trung | Scope/version/rollout và kiểm chứng dữ liệu |
| Custom instrumentation | Bổ sung span nghiệp vụ theo code | Thiết kế context, attributes và kiểm tra semantics |

Một ví dụ dễ nhầm là thư viện đã nằm trên filesystem nhưng application process không có cơ chế nạp nó. Bằng chứng cần đi xa hơn volume hoặc init container: xem runtime và trace của một request biết trước.

## 3. Chọn cách instrumentation theo quyền sở hữu

| Lựa chọn | Phù hợp khi | Trách nhiệm chính |
| --- | --- | --- |
| SDK cài trong image/code | Nhóm ứng dụng muốn quản lý version cùng release | Build/startup của ứng dụng, endpoint và tags |
| Admission chỉ inject cấu hình | Ứng dụng đã có SDK/client phù hợp | Endpoint/metadata và kiểm tra SDK đang nạp |
| Local SDK Injection | Muốn cấu hình trực tiếp trên một vài pod templates | Label/annotation cùng rollout từng workload |
| SSI với Agent-configured targets | Muốn quản lý selection/version từ cấu hình Datadog | Selectors, SDK policy và rollout tập trung |
| `DatadogInstrumentation` theo workload | Môi trường hỗ trợ CRD và muốn resource gắn với workload | Ownership resource, version/schema và precedence |

Không có lựa chọn loại bỏ nhu cầu kiểm tra compatibility. SDK có thể instrument framework phổ biến, nhưng không tự biết mọi giao dịch nghiệp vụ hoặc mọi thư viện nội bộ.

Một nhóm có thể chọn cách khác nhau cho các service khác nhau. Điều cần tránh là nhiều nguồn cấu hình không rõ ưu tiên cùng kiểm soát một process: SDK đã đóng trong image, Java agent flag thủ công, local annotation và SSI rule đều thay đổi nó mà không có người chịu trách nhiệm.

Trước rollout, lập inventory cho workload thử: runtime/framework version, SDK/tracer hiện hữu, startup command, các biến/flags instrumentation đã có và nguồn quản lý chúng.

## 4. Compatibility là điều kiện đầu vào

Đối chiếu các lớp:

```text
Kubernetes và distribution
Agent, Cluster Agent, Operator hoặc Helm chart
SDK language/runtime/framework
OS, architecture và libc/container base image
Chế độ injection được chọn
Admission/security policies và volume/image constraints
Cơ chế instrumentation đã có trong ứng dụng
```

SSI có compatibility khác nhau theo môi trường và ngôn ngữ. Đọc bảng hỗ trợ hiện hành trước khi chọn workload, đặc biệt với image tối giản, kiến trúc khác hoặc runtime mới. [Tài liệu SSI Compatibility](https://docs.datadoghq.com/tracing/trace_collection/single-step-apm/compatibility/).

Ví dụ trong bài dùng một ứng dụng Java lab tương thích và một triển khai hỗ trợ `targets` cùng `injectionMode`. Các fields mới không có ở mọi Agent/chart/Operator cũ. Pin các version đã chọn và dùng schema đúng version.

Không nâng toàn cluster chỉ để thử một annotation từ tài liệu mới. Trước tiên xác định khả năng hiện tại, chọn phương án phù hợp hoặc kế hoạch nâng cấp có kiểm chứng.

Namespace của ứng dụng lab tách khỏi namespace chạy Datadog. Cơ chế SSI có những namespace được loại trừ theo thiết kế; không đặt app cùng namespace Agent rồi chờ nó được inject giống một workload thông thường.

## 5. Bật Admission Controller ở đúng nguồn quản lý

Với Operator, fragment để merge vào `DatadogAgent` đang dùng:

```yaml
spec:
  features:
    admissionController:
      enabled: true
      mutateUnlabelled: false
```

Với Helm, fragment values tương ứng:

```yaml
clusterAgent:
  enabled: true
  admissionController:
    enabled: true
    mutateUnlabelled: false
```

Giữ các cấu hình credentials, site, cluster, RBAC và features khác của triển khai. Đây không phải manifest/values đầy đủ để ghi đè nguồn đang được quản lý.

`mutateUnlabelled` liên quan phạm vi mutation của Admission Controller. Trong luồng opt-in tương ứng, label `admission.datadoghq.com/enabled: "true"` trên pod cho phép mutation; giá trị false dùng để opt out theo cơ chế được hỗ trợ. Không dùng toggle này như cách thay toàn bộ targeting rules của SSI.

Các đường lựa chọn workload có thể khác nhau theo version và precedence. Cần đọc hiệu lực trên pod thật thay vì cho rằng chỉ một cờ đã bảo đảm không workload nào khác bị tác động.

Sau thay đổi, đọc status Operator/Helm cùng Cluster Agent. Một resource được API chấp nhận chưa chứng minh webhook service có endpoint và API server gọi được nó.

## 6. Kiểm tra đường admission trước khi rollout ứng dụng

Bắt đầu bằng read-only diagnostics:

```bash
kubectl config current-context
kubectl -n datadog get deployment,pod,service
kubectl -n datadog get endpointslices
kubectl get mutatingwebhookconfigurations
```

Xác định đúng webhook của triển khai, không thao tác theo một tên cố định từ ví dụ khác. Kiểm tra cấu hình liên quan:

| Thành phần | Điều cần biết |
| --- | --- |
| Webhook rules/selectors | Request/resource/namespace/object nào được gọi? |
| Service và endpoints | Webhook có backend đang sẵn sàng? |
| TLS/CA | API server có tin certificate của webhook? |
| Network | Control plane có đi được tới service/port cần thiết? |
| Timeout/failure policy | Lỗi webhook tác động việc tạo pod ra sao? |
| Owner | Helm/Operator nào đang tạo và reconcile cấu hình? |

Kubernetes phân biệt policy bỏ qua lỗi gọi webhook và policy từ chối request khi webhook lỗi. Đọc `failurePolicy` cùng timeout thật; không mặc định luôn fail open hoặc luôn chặn rollout. [Tài liệu Dynamic Admission Control](https://kubernetes.io/docs/reference/access-authn-authz/extensible-admission-controllers/).

Bỏ qua lỗi webhook có thể giúp pod được tạo nhưng không có instrumentation mong muốn. Ngược lại, một policy chặn khi lỗi có thể làm rollout ứng dụng bị ảnh hưởng. Cả hai đều cần được phản ánh trong theo dõi và runbook.

Không xóa mọi webhook của cluster để chữa một lỗi inject. Các webhook khác có thể quản lý security, networking hoặc chức năng ứng dụng hoàn toàn độc lập.

## 7. Phương án tập trung: SSI với target hẹp

SSI có thể chọn workload theo namespace/pod selectors và chỉ định SDK theo language/version. Không bật phạm vi toàn cluster trong bài thử đầu chỉ vì cấu hình đó ngắn hơn. [Tài liệu SSI trên Kubernetes](https://docs.datadoghq.com/tracing/trace_collection/single-step-apm/kubernetes/).

Ví dụ fragment Operator, dành cho phiên bản hỗ trợ các fields này:

```yaml
spec:
  features:
    admissionController:
      enabled: true
      mutateUnlabelled: false
    apm:
      enabled: true
      instrumentation:
        enabled: true
        injectionMode: init_container
        targets:
          - name: java-lab-opt-in
            namespaceSelector:
              matchNames:
                - instrumentation-lab
            podSelector:
              matchLabels:
                observability.example.com/apm: enabled
            ddTraceVersions:
              java: default
```

Fragment Helm tương ứng ở vị trí values:

```yaml
datadog:
  apm:
    socketEnabled: true
    instrumentation:
      enabled: true
      injectionMode: init_container
      targets:
        - name: java-lab-opt-in
          namespaceSelector:
            matchNames:
              - instrumentation-lab
          podSelector:
            matchLabels:
              observability.example.com/apm: enabled
          ddTraceVersions:
            java: default

clusterAgent:
  enabled: true
  admissionController:
    enabled: true
    mutateUnlabelled: false
```

Hai selector trong ví dụ cùng giới hạn target: pod phải thuộc namespace lab và có nhãn opt-in do nhóm tự chọn. Nhãn `observability.example.com/apm` là quy ước minh họa, không phải tag Datadog tự tạo.

`default` là lựa chọn SDK mặc định theo hệ thống đang dùng, không phải một pin version bất biến. Khi cần tái lập, thay bằng SDK version được hỗ trợ và đã kiểm chứng; lưu version thực tế trong bản ghi rollout.

Đối chiếu các rules/annotations/remote configuration hiện có trước khi dùng fragment. Một nguồn ưu tiên cao hơn có thể thay kết quả bạn suy từ target riêng lẻ này.

## 8. Local SDK Injection cho lựa chọn theo pod template

Nếu muốn quản lý trực tiếp ở workload thay vì target tập trung, Local SDK Injection dùng pod-level labels và language annotations. Đây là một phương án thay thế, không phải yêu cầu phải thêm bên cạnh SSI target ở trên. [Tài liệu Local SDK Injection](https://docs.datadoghq.com/tracing/guide/local_sdk_injection/).

Fragment cho một Java workload:

```yaml
spec:
  template:
    metadata:
      labels:
        admission.datadoghq.com/enabled: "true"
        tags.datadoghq.com/env: lab
        tags.datadoghq.com/service: orders-api-lab
        tags.datadoghq.com/version: "1.0"
      annotations:
        admission.datadoghq.com/java-lib.version: "<JAVA_LIBRARY_IMAGE_TAG>"
```

Thay placeholder bằng image tag SDK phù hợp trước khi triển khai. Không lấy một tag cũ trong ví dụ làm khuyến nghị version hiện tại; annotation này và `ddTraceVersions` có thể dùng cách biểu diễn version khác nhau theo cơ chế.

Label/annotation phải nằm trong `spec.template.metadata` để đi vào pod do Deployment tạo. Metadata ở đầu Deployment không tự trở thành mọi label/annotation của pod template.

Chọn một nguồn quản lý cho workload thử. Khi chuyển từ local annotation sang SSI target, gỡ cấu hình xung đột theo kế hoạch và tạo pod mới để xác minh. Đừng mặc định hai cách “bổ sung cho chắc” sẽ có cùng thứ tự ưu tiên ở mọi version.

## 9. `DatadogInstrumentation` và rules từ Datadog là lựa chọn theo phiên bản

Các triển khai mới có thêm cách quản lý theo workload bằng `DatadogInstrumentation`, hoặc instrumentation rules qua Datadog/Remote Configuration khi môi trường hỗ trợ. Chúng cần CRD, permissions, Agent/Cluster Agent và Operator/chart versions phù hợp.

Theo tài liệu hiện hành, nhánh SSI qua `DatadogInstrumentation` yêu cầu Agent/Cluster Agent 7.85 trở lên cùng CRD được cài bằng Operator/chart đủ mới. Resource gắn với workload trong cùng namespace; cấu hình ưu tiên có thể khác Agent targets. Không coi mọi cluster đã có `DatadogAgent` là tự có khả năng này.

Cách lựa chọn thực tế:

| Bối cảnh | Cách cân nhắc |
| --- | --- |
| Muốn app team sở hữu cấu hình theo workload | Xem local injection hoặc DDI theo khả năng môi trường |
| Muốn platform team quản lý selectors/version tập trung | Xem Agent-configured targets |
| Muốn quản lý selection từ Datadog | Kiểm tra Remote Configuration, quyền và tình trạng tính năng |
| Cluster cũ chỉ có targeting legacy | Dùng tài liệu version tương ứng hoặc lập kế hoạch nâng cấp |

Nếu rules đã tồn tại, ghi lại default behavior, scope cluster và precedence trước khi thay đổi. “Có target trong YAML” chưa chứng minh target là nguồn cuối đang quyết định.

Bài lab tiếp tục dùng Agent-configured target hẹp ở mục trước để giữ một đường triển khai dễ theo dõi. Không tạo thêm DDI/rule từ một hệ thống khác cho cùng workload trong lần thử này.

## 10. Lab cần một ứng dụng tương thích có hành vi biết trước

Chuẩn bị một image Java lab do nhóm kiểm soát, chưa có tracer/injection khác đang hoạt động và có:

```text
Runtime/framework được SDK hỗ trợ
GET /health để kiểm tra readiness
GET /demo để tạo request thử không mang dữ liệu thật
Cổng HTTP 8080
Startup command bình thường của ứng dụng
Không cần API key Datadog trong application container
```

Bài này không giả định một image registry riêng của tổ chức có sẵn. Thay `REPLACE_WITH_JAVA_APP_IMAGE` bằng image đáp ứng hợp đồng trên và pin tag/digest đã chọn. Nếu ứng dụng có đường dẫn/cổng khác, điều chỉnh probe, Service và lệnh thử cùng nhau.

Manifest minh họa cho nhánh SSI target:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: instrumentation-lab
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api-lab
  namespace: instrumentation-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: orders-api-lab
  template:
    metadata:
      labels:
        app: orders-api-lab
        observability.example.com/apm: enabled
        tags.datadoghq.com/env: lab
        tags.datadoghq.com/service: orders-api-lab
        tags.datadoghq.com/version: "1.0"
    spec:
      containers:
        - name: app
          image: REPLACE_WITH_JAVA_APP_IMAGE
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /health
              port: 8080
            initialDelaySeconds: 10
            periodSeconds: 5
---
apiVersion: v1
kind: Service
metadata:
  name: orders-api-lab
  namespace: instrumentation-lab
spec:
  selector:
    app: orders-api-lab
  ports:
    - port: 8080
      targetPort: 8080
```

Đây là workload lab có một replica; không sao chép cấu hình replica/probe này thành chính sách production. Mục tiêu là chứng minh đúng pod được chọn và đúng request được quan sát.

## 11. Pod đang chạy không tự nạp lại instrumentation mới

Admission/injection thường tác động khi pod mới được tạo. Thay một rule hoặc annotation trong nguồn không đồng nghĩa process đang chạy lập tức đổi SDK đã nạp.

Sau khi hợp nhất cấu hình và thay placeholder, kiểm tra manifest rồi triển khai:

```bash
kubectl apply --dry-run=server -f orders-api-lab.yaml
kubectl apply -f orders-api-lab.yaml
kubectl -n instrumentation-lab rollout status deployment/orders-api-lab
kubectl -n instrumentation-lab get pods -o wide
```

Dry-run của Deployment chủ yếu kiểm tra resource đó; nó không tự khởi động pod con để chứng minh injector/runtime thành công. Cần đọc pod thật do rollout tạo.

Nếu app lab đã chạy trước khi cấu hình injection có hiệu lực, tạo rollout có kiểm soát:

```bash
kubectl -n instrumentation-lab rollout restart deployment/orders-api-lab
kubectl -n instrumentation-lab rollout status deployment/orders-api-lab
```

Chỉ dùng trên workload thử đã xác định. Với service có nhiều replica hoặc state, lập kế hoạch rollout, readiness, capacity và disruption budget phù hợp.

Ghi pod UID, creation time, image ứng dụng và version instrumentation. Hai pod cùng Deployment có thể được tạo ở hai thời điểm khác nhau và mang cấu hình injection khác trong lúc rollout.

## 12. Kiểm tra pod đã được mutation như thế nào

Chọn pod thật và đọc các phần cần thiết:

```bash
kubectl -n instrumentation-lab get pod <APP_POD> \
  -o jsonpath='{.spec.initContainers[*].name}'

kubectl -n instrumentation-lab describe pod <APP_POD>
```

Trong chế độ `init_container` của lab, kiểm tra init containers/images, kết quả khởi tạo, volumes/mounts và cấu hình nạp SDK. Tên cụ thể thay theo version; không dùng một tên cũ duy nhất làm điều kiện kết luận.

Đối chiếu:

| Điều cần chứng minh | Bằng chứng |
| --- | --- |
| Pod khớp target | Namespace và labels trên pod thật |
| Mutation có xảy ra | Phần spec được thêm đúng với cơ chế đã chọn |
| SDK version | Image/runtime version tương ứng cấu hình |
| Init thành công | Không kẹt pull/copy/setup |
| App vẫn khởi động | Readiness, startup logs và response |
| Endpoint/tags | Cấu hình cuối nhìn từ application runtime phù hợp |

Không dump toàn bộ env hoặc nội dung Secret để kiểm tra một vài biến. Đọc có chọn lọc và xử lý output theo phạm vi môi trường.

Các biến đã tồn tại trong ứng dụng có thể có quy tắc ưu tiên riêng. Khi service tag hoặc endpoint khác dự định, tìm nguồn đã đặt giá trị đó trước khi thêm một lớp override nữa.

## 13. Injected SDK, Trace Agent và backend là ba chặng

Một ứng dụng đã nạp SDK cần gửi dữ liệu tới receiver hoạt động. Kubernetes APM có thể dùng Unix Domain Socket, TCP hoặc một Service theo cấu hình hỗ trợ; socket path/port/mount phải nhất quán giữa app và Agent. [Tài liệu Kubernetes APM Trace Collection](https://docs.datadoghq.com/containers/kubernetes/apm/).

Ba chặng cần kiểm tra:

```text
Application process nạp SDK
→ SDK gửi trace qua endpoint thực tế
→ Agent nhận và forward tới Datadog site đúng
```

Với UDS, có biến URL nhưng thiếu mount/socket không làm kết nối thành công. Với TCP, `localhost` trong application container thường là chính container đó. Với Service, DNS/Service endpoints và đường mạng phải tương ứng thiết kế.

Kiểm tra Node Agent trên node liên quan:

```bash
kubectl -n datadog exec <NODE_AGENT_POD> -c agent -- agent status
```

Đọc phần APM/Trace Agent cùng lỗi submission. Cluster Agent quản lý admission không tự thay Node Agent/receiver nhận mọi trace trong kiến trúc bạn đang dùng.

Không đặt API key vào mọi pod ứng dụng để chữa lỗi app không kết nối Agent. Trong luồng Agent thông thường, Agent giữ credential gửi backend; app cần SDK cùng endpoint phù hợp.

## 14. Tạo request và tìm trace đúng phạm vi

Mở port-forward cho Service lab trong một terminal:

```bash
kubectl -n instrumentation-lab port-forward service/orders-api-lab 18080:8080
```

Từ terminal khác, tạo vài request thử đã biết:

```bash
curl -fsS http://127.0.0.1:18080/demo
```

Ghi thời gian và response. Không dùng endpoint làm thay đổi dữ liệu thật để thử tracing; `/demo` của hợp đồng lab phải là thao tác có phạm vi thử rõ.

Trong Datadog, chọn đúng organization/site, khoảng thời gian mới và tìm:

```text
env:lab
service:orders-api-lab
version:1.0 nếu version được truyền như dự định
```

Kiểm tra một trace cụ thể:

| Thành phần | Câu hỏi |
| --- | --- |
| Service/resource | Có phải request thử và service vừa rollout? |
| Timestamp | Có nằm sau creation/startup của pod được inject? |
| SDK/runtime metadata | Có tương ứng version đã chọn? |
| Kubernetes identity | Có liên hệ với workload/pod/cluster đúng? |
| Span tree | Có những thao tác được framework hỗ trợ, không duplicate bất thường? |
| Error/status | Phản ánh response/exception được quan sát? |

Có thể có sampling và thời gian ingest. Không khẳng định mọi lần curl đều phải thành một trace được giữ và tìm thấy. Nếu không có, đi qua từng chặng; không tăng sampling toàn tổ chức để bỏ qua lỗi SDK chưa nạp hoặc endpoint sai.

## 15. So sánh injection modes trước khi chọn

Các triển khai hỗ trợ có thể dùng init containers hoặc CSI-based injection; chế độ auto lựa chọn theo khả năng/version. Chúng khác về cách đưa injector/library vào pod, không thay đổi nhu cầu chứng minh SDK hoạt động.

| Cách đưa SDK vào pod | Cần đánh giá |
| --- | --- |
| Init container | Image pull, startup/copy time, volumes và tài nguyên khởi tạo |
| CSI driver | Driver đã cài và hoạt động trên node, hỗ trợ môi trường và mount |
| Auto | Lựa chọn thực tế có thể thay khi nâng version hoặc khả năng cluster |
| SDK trong image | Image/build size, version coupling và startup command do app quản lý |

Lab đã chọn `init_container` để dễ quan sát đường khởi tạo. Nếu chuyển sang CSI, thêm requirements và cách kiểm tra driver theo hướng dẫn trước; không chỉ đổi một chuỗi trong values rồi suy rằng mọi node đã hỗ trợ.

Với auto mode, ghi mode được dùng thực tế vào bản ghi rollout. Một lần nâng Agent làm khác phần pod spec có thể là thay đổi cơ chế lựa chọn, không nhất thiết lỗi webhook.

Không tự gỡ volume hoặc init container được tạo để “làm pod gọn hơn”. Thay đổi ở nguồn cấu hình và kiểm tra toàn bộ startup/trace path.

## 16. Đánh giá tác động lên ứng dụng và chi phí

Instrumentation chạy cùng runtime ứng dụng nên cần quan sát tác động, kể cả khi không sửa code. So sánh trên workload thử hoặc canary có traffic đại diện phù hợp.

Các mặt cần đo:

```text
Thời gian pod khởi động và đạt Ready
Image pull/init time
CPU/memory của application sau instrumentation
Latency/error của request thử hoặc workload canary
Số spans/trace volume theo phạm vi đã chọn
Chất lượng service/env/version và resource naming
Lỗi SDK hoặc tương tác với thư viện khác
```

Không dùng một phép so sánh trước/sau khi đồng thời đổi app version, resource limits, SDK version và traffic rồi quy mọi khác biệt cho injection. Giữ bản ghi các thay đổi để giải thích được kết quả.

Tự động instrumentation không tự đặt sampling, retention hoặc mọi tính năng SDK đúng với ngân sách. Trước khi mở rộng, chọn lượng dữ liệu cần cho điều tra, tránh cardinality cao và kiểm tra sản phẩm nào đang được bật bởi cấu hình SDK hiện hữu.

Một trace đầy đủ cũng có thể thiếu span nghiệp vụ quan trọng. Khi cần custom spans, phối hợp app team theo convention của SDK/context đang dùng, tránh thêm một tracer khác chỉ vì chưa thấy thao tác nội bộ trên UI.

## 17. Tránh nhiều tracer và nhiều nguồn cấu hình xung đột

Các tình huống cần kiểm kê:

| Tình huống | Rủi ro cần xem |
| --- | --- |
| Image đã có Datadog SDK rồi thêm injection | Runtime version/entrypoint có thể khác dự định |
| JVM có nhiều `-javaagent` | Tương tác instrumentation, startup và span semantics |
| OTel auto-instrumentation và Datadog injection cùng process | Ai tạo spans, ai export và context có bị chồng? |
| Local annotation cùng SSI/DDI/rule | Precedence và nguồn quản lý khó giải thích |
| Env/tag do app tự đặt khác giá trị platform | Query/correlation sai scope |

Không mặc định mọi xung đột đều dẫn tới duplicate, hoặc mọi hệ thống tự xử lý được. Cần xác minh cơ chế nạp và version thực tế của runtime.

Chọn một nguồn chịu trách nhiệm SDK/version cho từng workload. Giữ các overrides có lý do và lưu trong manifest/values do nhóm quản lý. Khi gặp một service có hai version tracer ngoài dự định, điều tra trước khi mở rộng rollout.

Nếu cần migration giữa OTel và Datadog hoặc đổi cách injection, thiết kế đường dữ liệu và propagation riêng. Gắn thêm labels không thay thế kế hoạch migration instrumentation.

## 18. Quay lại cấu hình cũ theo đúng nguồn

Rollback gồm ít nhất hai phần: nguồn quyết định mutation cho pod mới và pods đang chạy với SDK đã nạp.

Ví dụ với lab dùng SSI target:

```text
Dừng mở rộng rollout
Khôi phục target/SDK version/config trước đó trong nguồn quản lý
Xác nhận Cluster Agent nhận cấu hình mới
Rollout lại đúng workload lab khi cần thay runtime instrumentation
Kiểm tra readiness, app response và trace behavior
```

Tắt instrumentation rule không gỡ SDK khỏi một process đã chạy. Xóa opt-in label trên Deployment ở sai vị trí cũng không thay metadata pod template.

Nếu dùng local injection, gỡ/điều chỉnh annotations và labels trong template theo ý định, rồi tạo pod mới để kiểm tra. Nếu dùng DDI/rules, áp thay đổi ở đúng nguồn cùng precedence; đừng giữ một annotation ưu tiên cao rồi chờ rule thấp hơn thắng.

Một rollout undo chỉ khôi phục pod template của Deployment theo history; nếu policy tập trung vẫn inject lại pod mới, nó có thể không đưa instrumentation về trạng thái cũ. Đó là lý do cần lưu cả application revision lẫn platform instrumentation configuration.

Không xóa webhook toàn cluster để rollback một service. Nếu lab đã dùng một cấu hình chung, khôi phục có kiểm soát và xác nhận workload khác không bị thay đổi ngoài ý định.

## 19. Chẩn đoán theo triệu chứng

| Triệu chứng | Kiểm tra trước |
| --- | --- |
| Pod không được mutation | Scope/labels/namespace, API rules, config version và webhook reachability |
| Deployment có label nhưng pod không có | Label có nằm trong `spec.template.metadata`? |
| Có endpoint env nhưng không có SDK | Chỉ bật config injection hay đã chọn library/SSI? |
| Có SDK files nhưng không có trace | Runtime loading, framework support, request và endpoint |
| Pod kẹt init | Image pull, permissions, volumes và injector logs |
| Pod startup chậm sau rollout | Image/init/runtime overhead và readiness policy |
| Có trace nhưng sai service/env | Env có sẵn, labels, overrides và precedence |
| Đổi target nhưng pod cũ không đổi | Pod lifecycle và runtime đã nạp từ trước |
| Tắt một rule vẫn bị inject | Nguồn ưu tiên khác, annotations, DDI hoặc policy còn tồn tại |
| Rollout fail khi webhook lỗi | Failure policy, service endpoints, TLS và network |
| Workload ngoài lab bị inject | Target/default behavior và nguồn cấu hình hiện hữu |
| Span tree có dấu hiệu duplicate | Tracer đã cài, nhiều startup hooks và các exporters |

Ghi component/version, pod UID, thời gian tạo, source config và lỗi liên quan đã loại secret. Đối chiếu pod thật thay vì chỉ chụp một đoạn values.

Một kiểm tra âm cũng hữu ích: một workload lab không mang opt-in label không nên được target ở ví dụ này. Nếu nó vẫn được instrument, điều tra nguồn chọn khác trước khi tiếp tục rollout. Đây là kiểm tra phạm vi, không chỉ kiểm tra một service có trace.

## 20. Tiêu chí hoàn thành bài thực hành

Bài thử hoàn thành khi bạn có thể chứng minh:

- Đã chọn một cách quản lý instrumentation phù hợp versions và quyền sở hữu.
- Webhook có đường hoạt động, scope và failure behavior được hiểu.
- Pod mới của workload opt-in nhận đúng cấu hình/SDK theo cách đã chọn.
- Ứng dụng vẫn Ready và trả request thử.
- Có trace mới đúng service/env/version cùng workload lab.
- Workload ngoài scope không bị instrument qua target này.
- Có bản ghi SDK version, startup behavior và cách quay lại cấu hình cũ.

Sau bài, dừng port-forward và dọn đúng Deployment/Service lab nếu không dùng tiếp. Chỉ xóa namespace khi chắc chắn nó dành riêng cho thử nghiệm và không có tài nguyên khác cần giữ. Khôi phục những thay đổi tạm trong cấu hình Datadog theo nguồn quản lý.

Điều quan trọng cần giải thích là chuỗi bằng chứng: cấu hình chọn workload nào, admission thay pod ra sao, runtime nạp SDK nào và trace đã đi tới đâu. Khi tách được bốn phần đó, bạn có thể dùng instrumentation tự động mà vẫn kiểm soát được phạm vi và chẩn đoán lỗi rollout.