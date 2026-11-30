# Điều tra thiếu dữ liệu Kubernetes, cloud và database

Một dashboard có thể đồng thời hiển thị CPU của node, trạng thái tài nguyên cloud và hiệu năng truy vấn database. Khi một phần trống, cần xác định phần đó đến từ đâu. Node Agent đang gửi metrics không chứng minh Cluster Agent thu được trạng thái Deployment; cloud integration thấy một database instance không chứng minh Database Monitoring đã kết nối tới engine của nó.

Điều tra thiếu dữ liệu cần đi từ **dữ liệu mong đợi → nguồn tạo dữ liệu → thành phần thu thập → đường gửi → định danh và truy vấn**. Mỗi bước tìm điểm đầu tiên không có bằng chứng. Nhờ đó, đội vận hành sửa đúng collector, quyền hoặc bộ lọc, thay vì restart toàn bộ Agent hay cấp quyền rộng chỉ để thử.

Bài học dùng Kubernetes, AWS và PostgreSQL làm các ví dụ chính; bổ sung cách áp dụng cho Azure và Google Cloud. Các tên tài nguyên và kết quả tình huống là giả định. Với database engine, cloud provider hoặc chế độ triển khai khác, cần đối chiếu tài liệu setup/troubleshooting tương ứng của Datadog.

## 1. Mô tả chính xác “thiếu dữ liệu”

Trước khi sửa cấu hình, ghi một câu có thể kiểm tra:

> Trong organization đang xem, metric số replicas available của Deployment `checkout-api` ở cluster `shop-prod` không có điểm mới sau 09:20 UTC, dù Kubernetes vẫn báo Deployment tồn tại.

Câu này cụ thể hơn “Datadog không nhận Kubernetes”. Nó cho biết tín hiệu, đối tượng, định danh và mốc cuối có dữ liệu.

| Dạng thiếu dữ liệu | Ví dụ | Hướng điều tra ban đầu |
| --- | --- | --- |
| Mất toàn bộ từ một collector | Không có metrics nào từ một Agent | Tiến trình, cấu hình gửi, site/key và egress |
| Thiếu một họ tín hiệu | Có node CPU, không có state metrics | Collector/check chịu trách nhiệm cho họ đó |
| Thiếu một nhóm tài nguyên | Có dữ liệu vùng cũ, không có vùng mới | Phạm vi collection, discovery và quyền |
| Thiếu trường/tag | Có metric nhưng lọc theo service bị trống | Metadata, tag mapping và schema |
| Chỉ thiếu điểm gần nhất | Cửa sổ cũ có, phút mới chưa có | Cadence, độ trễ nguồn và collector |
| Có số 0 nhưng nghi thiếu | Một phép đo trở về 0 | Nguồn có thật sự gửi 0 hay biểu đồ đang bù dữ liệu? |
| Thiếu chi tiết chuyên sâu | Có RDS CPU, không có query samples | Phân biệt cloud metrics với DBM |

Đừng đổi dữ liệu thiếu thành 0 chỉ để dashboard liên tục. “Không có điểm đo” và “đo được giá trị bằng 0” mang ý nghĩa vận hành khác nhau.

### 1.1. Lập một hồ sơ nguồn ngắn

```text
Tín hiệu hoặc tên metric chính xác:
Tài nguyên cần quan sát:
Site / organization / môi trường:
Collector hoặc cloud integration chịu trách nhiệm:
Khoảng thời gian và múi giờ:
Điểm cuối còn có dữ liệu:
Truy vấn hiện tại, tags và group by:
Bằng chứng nguồn đang có dữ liệu:
Thay đổi gần mốc lỗi:
```

Nếu chưa biết collector chịu trách nhiệm, hoàn tất bước đó trước. Một dashboard có nhiều nhóm dữ liệu không nhất thiết dùng chung pipeline.

## 2. Vẽ đường thu thập cho đúng tín hiệu

```mermaid
flowchart TD
    A[Tín hiệu đang thiếu] --> B{Nguồn chịu trách nhiệm}
    B --> K[Kubernetes]
    K --> K1[Kubelet / runtime / Kubernetes API / ứng dụng]
    K1 --> K2[Node Agent hoặc Cluster Agent / check runner]
    B --> C[Cloud]
    C --> C1[API metrics của provider hoặc luồng forwarding]
    C1 --> C2[Cloud integration / stream / forwarder]
    B --> D[Database]
    D --> D1[Engine và statistics views]
    D1 --> D2[Database integration / DBM trên Agent]
    K2 --> E[Đường gửi tới Datadog]
    C2 --> E
    D2 --> E
    E --> F[Metric, event hoặc dữ liệu chuyên sâu]
    F --> G[Scope, tags, thời gian và quyền xem]
```

Sơ đồ là khung điều tra; điền các thành phần thực tế đang dùng. Với database nằm trong cloud và được ứng dụng Kubernetes gọi, cả ba nhánh có thể cùng liên quan nhưng thu các tín hiệu khác nhau.

### 2.1. Kiểm tra theo bốn điểm dừng

1. **Nguồn có dữ liệu không?** Resource, endpoint hoặc statistics view phải tồn tại và tạo tín hiệu mong đợi.
2. **Collector đọc được không?** Kiểm tra discovery, quyền, network và cấu hình đúng instance.
3. **Dữ liệu được gửi không?** Kiểm tra lỗi gửi, retry và đích Datadog của đường tương ứng.
4. **Người dùng đang hỏi đúng dữ liệu không?** Kiểm tra tên, tags, time range, aggregation và quyền đọc.

Một bước thành công chỉ xác nhận bước đó. Query bằng tài khoản DBA thành công không chứng minh tài khoản giám sát đọc được; lệnh từ laptop thành công không chứng minh check runner trong cluster có cùng đường mạng.

### 2.2. Loại trừ lỗi truy vấn bằng cách thu hẹp có chủ đích

Mở đúng metric hoặc tập dữ liệu, bỏ lần lượt những filter chưa được xác nhận có trên nguồn. Khi thấy điểm dữ liệu, xem tags thực sự rồi thêm lại từng filter.

Giữ giới hạn cần thiết để không trộn nhiều tài nguyên cùng tên. Ví dụ Deployment `checkout-api` có thể tồn tại trong cả staging và production; chỉ lọc theo tên Deployment sẽ chưa đủ để kết luận cluster production đã hồi phục.

Đối chiếu tên resource và ID ổn định thay vì chỉ tên hiển thị. Nếu một failover hoặc rollout tạo identity mới, dữ liệu có thể vẫn được gửi nhưng nằm ở một series khác.

## 3. Kubernetes: phân biệt node metrics, state metrics, events và ứng dụng

| Tín hiệu | Nguồn cần kiểm tra | Điều chưa được chứng minh khi node CPU vẫn có |
| --- | --- | --- |
| CPU/memory của node hoặc container | Node Agent, runtime, Kubelet và check tương ứng | Cluster state đã được thu |
| Replicas, điều kiện tài nguyên Kubernetes | State collection và Kubernetes API | Mọi collector cấp cluster có quyền |
| Kubernetes events | Cơ chế thu events và leader/RBAC tương ứng | Events đang được watch |
| Metrics ứng dụng | Endpoint ứng dụng, Autodiscovery/check | Integration ứng dụng đã được cấu hình |
| Logs container | Đường logs, lựa chọn container và metadata | Logs collection đã được bật và nguồn được chọn |
| HPA external metrics | Đường External Metrics Provider nếu sử dụng | Mọi metrics hiển thị được đều cấp được cho HPA |

Tài liệu Container Troubleshooting hướng dẫn kiểm tra endpoint, Autodiscovery và đường kết nối từ Agent; lỗi Kubelet có thể liên quan TLS. [Tài liệu Container Troubleshooting](https://docs.datadoghq.com/containers/troubleshooting/).

### 3.1. Xác định cluster, node và Agent pod bị ảnh hưởng

Các lệnh sau là ví dụ đọc trạng thái. Thay namespace và tên tài nguyên theo triển khai thật:

```shell
kubectl config current-context
kubectl get nodes
kubectl get pods -n <APP_NAMESPACE> -o wide
kubectl get daemonsets -n <DD_NAMESPACE>
kubectl get pods -n <DD_NAMESPACE> -o wide
```

So node có workload thiếu dữ liệu với nơi Node Agent đang chạy. Kiểm tra pod Pending, restart, scheduling hoặc một nhóm node mới chưa được phủ bởi cấu hình Agent. Nếu chỉ một node pool bị ảnh hưởng, ghi các điểm khác biệt của pool đó trước khi sửa toàn cluster.

Không giả định mọi workload đều có Node Agent chạy cùng cách. Managed/serverless modes có thể dùng phương thức thu khác; chọn tài liệu khớp môi trường.

### 3.2. Đọc status và lỗi của đúng thành phần

```shell
kubectl exec -n <DD_NAMESPACE> <NODE_AGENT_POD> -c <AGENT_CONTAINER> -- agent status
kubectl exec -n <DD_NAMESPACE> <CLUSTER_AGENT_POD> -c <CLUSTER_AGENT_CONTAINER> -- agent status
kubectl logs -n <DD_NAMESPACE> <NODE_AGENT_POD> -c <AGENT_CONTAINER> --since=30m
```

Lệnh là ví dụ dùng tên container đã xác định. Đối chiếu trạng thái check, lần chạy gần nhất, lỗi collector và lỗi gửi. Tài liệu Datadog dùng status của Node Agent và Cluster Agent để chẩn đoán kết nối giữa chúng. [Tài liệu Cluster Agent Troubleshooting](https://docs.datadoghq.com/containers/troubleshooting/cluster-agent/).

Các logs/config outputs có thể chứa thông tin nội bộ; lấy phần liên quan đã che bí mật khi chia sẻ. Một dòng “[OK]” không đại diện cho mọi check khác trong cùng Agent.

### 3.3. Thiếu state metrics: kiểm tra đúng cơ chế đang dùng

Kubernetes State Metrics Core nằm trong Cluster Agent và không yêu cầu triển khai một `kube-state-metrics` riêng như legacy check. Khi migration, tên metric/tag có thể khác; tài liệu nêu `cluster_name` chuyển sang `kube_cluster_name`, `namespace` sang `kube_namespace`. [Tài liệu Kubernetes State Core](https://docs.datadoghq.com/integrations/kubernetes_state_core/).

Do đó, đừng cài thêm một exporter chỉ vì không thấy metric mà chưa biết Core check đã bật chưa. Trước tiên xác định triển khai đang dùng legacy hay Core, cấu hình có hiệu lực và các errors của check đó.

Một metric ví dụ là `kubernetes_state.deployment.replicas_available`; tài liệu ghi các tags như `kube_deployment` và `kube_namespace`. [Danh mục dữ liệu Kubernetes State Core](https://docs.datadoghq.com/integrations/kubernetes_state_core/#data-collected).

Truy vấn minh họa khi metric này có trong tài khoản:

```text
sum:kubernetes_state.deployment.replicas_available{kube_namespace:payments} by {kube_deployment}
```

Thêm cluster filter bằng tag đã xác nhận trên series thực tế để chọn đúng cluster. Nếu truy vấn rộng có dữ liệu nhưng dashboard dùng `namespace:payments` bị trống sau migration, có thể vấn đề nằm ở tag query thay vì collection.

### 3.4. Kiểm tra RBAC bằng đúng ServiceAccount

Ghi ServiceAccount của collector, lỗi API verb/resource và phạm vi namespace/cluster. Một lệnh `kubectl get pods` bằng tài khoản quản trị cá nhân không kiểm chứng quyền của Agent.

Khi người điều tra có quyền impersonation, có thể kiểm tra thao tác cụ thể:

```shell
kubectl auth can-i list pods -n <APP_NAMESPACE> --as=system:serviceaccount:<DD_NAMESPACE>:<SERVICE_ACCOUNT>
kubectl auth can-i watch events -n <APP_NAMESPACE> --as=system:serviceaccount:<DD_NAMESPACE>:<SERVICE_ACCOUNT>
```

`kubectl auth can-i` kiểm tra một action; dùng `--as` cần quyền impersonation phù hợp. [Tài liệu kubectl auth can-i](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_can-i/).

Nếu bị từ chối impersonation, đó chưa phải bằng chứng ServiceAccount thiếu quyền đọc resource. Cần người có quyền thích hợp kiểm tra hoặc dùng đường xác minh được tổ chức cho phép.

Sửa Role/ClusterRole và binding theo yêu cầu đúng collector. Không cấp `cluster-admin` như một biện pháp thử chung; nó làm thay đổi quá nhiều điều kiện để biết quyền nào thực sự thiếu.

### 3.5. Thiếu cluster checks hoặc integration ứng dụng

Một cấu hình xuất hiện ở Cluster Agent chưa chứng minh nó đã được dispatch và chạy trên runner. Tài liệu Datadog hướng dẫn dùng `configcheck` ở Cluster Agent, `clusterchecks` để xem nơi được phân công, rồi status trên Agent nhận check. [Tài liệu Cluster and Endpoint Checks](https://docs.datadoghq.com/containers/troubleshooting/cluster-and-endpoint-checks/).

Ví dụ đọc trạng thái phân phối:

```shell
kubectl exec -n <DD_NAMESPACE> <CLUSTER_AGENT_POD> -c <CLUSTER_AGENT_CONTAINER> -- agent clusterchecks
```

Theo instance và runner thực tế được báo, kiểm tra endpoint ứng dụng từ chính nơi check chạy. Nếu runner không tới được Service hoặc endpoint, test từ một pod ứng dụng khác chưa loại trừ lỗi network policy.

Với events, kiểm tra riêng leader election và quyền watch events theo cơ chế triển khai. [Tài liệu Cluster Agent Troubleshooting](https://docs.datadoghq.com/containers/troubleshooting/cluster-agent/). Không suy events hoạt động chỉ từ replicas metrics.

### 3.6. Hiểu giới hạn nguồn managed control plane

Một số control-plane checks yêu cầu truy cập components mà managed Kubernetes không cho phép người dùng truy cập theo cùng cách. Datadog nêu ví dụ AKS/GKE trong hướng dẫn troubleshooting. [Tài liệu Container Troubleshooting](https://docs.datadoghq.com/containers/troubleshooting/).

Với metrics control plane đang thiếu, xác nhận provider có cung cấp đường telemetry tương ứng không. Nếu nguồn không expose tín hiệu, tăng quyền trong Agent không tự tạo được nó. Ghi rõ tín hiệu thay thế nào được provider hỗ trợ và phần quan sát nào vẫn còn giới hạn.

## 4. Cloud: xác nhận account, phạm vi collection và dữ liệu nguồn

Cloud metrics có thể được Datadog thu qua API của provider, metric streams hoặc các đường forwarding riêng. Agent trên VM cung cấp góc nhìn khác với cloud integration. Nếu `system.*` còn nhưng một nhóm cloud metrics mất, kiểm tra đường cloud integration thay vì chỉ restart Agent trong VM.

### 4.1. Kiểm tra nguồn trước khi sửa integration

Chọn một resource ID và một metric cụ thể. Trong công cụ metrics của provider, xác nhận có datapoints ở đúng thời gian, region/location và dimensions.

Ghi lại:

```text
Provider và account/project/subscription:
Resource ID:
Region/location:
Metric namespace và metric name tại nguồn:
Dimensions:
Period, statistic/aggregation và timezone:
Điểm cuối có dữ liệu tại nguồn:
Phương thức Datadog collection:
Tên metric và tags tương ứng trong Datadog:
```

Nếu nguồn cũng không có điểm mới, cần xem điều kiện tạo metric, trạng thái tài nguyên hoặc cấu hình service. Nếu nguồn có nhưng Datadog không có, mới đi tiếp vào scope, permissions và collector.

Một tài nguyên nằm trong inventory không chứng minh mọi performance metrics của nó đã được thu. Inventory và metrics có thể được lấy qua những API hoặc quyền khác nhau.

### 4.2. AWS: kiểm tra region, service và IAM theo từng lớp

Datadog AWS integration có thiết lập chọn regions và dịch vụ cần thu. [Tài liệu Amazon Web Services Integration](https://docs.datadoghq.com/integrations/amazon_web_services/).

Với một metric đang thiếu, kiểm tra theo thứ tự:

1. AWS account đã liên kết có đúng account của resource không?
2. Region của resource có trong phạm vi thu không?
3. Namespace/service và các filters liên quan có cho phép nguồn đó không?
4. CloudWatch có điểm dữ liệu thật cho metric/dimensions đang xét không?
5. Role hoặc cơ chế xác thực của integration có lỗi không?
6. Permissions có đáp ứng thao tác service cụ thể không?
7. Có giới hạn ở cấp tổ chức hoặc permissions boundary ngăn action dù role policy trông đúng không?

Hướng dẫn AWS Troubleshooting nêu cần kiểm tra IAM, region, dữ liệu CloudWatch và các giới hạn SCP/permissions boundary. `sts:AssumeRole` còn liên quan trust relationship của role. [Tài liệu AWS Integration Troubleshooting](https://docs.datadoghq.com/integrations/guide/aws-integration-troubleshooting/).

Phân biệt **trust policy** cho phép danh tính đảm nhận role với **permissions policy** cho phép role gọi API sau đó. Sửa một phần không nhất thiết sửa được phần còn lại. Đọc action, resource và lỗi cụ thể để đề xuất thay đổi có phạm vi.

Không gỡ toàn bộ bộ lọc hoặc thay role bằng quyền quản trị để kiểm tra một metric. Những thay đổi đó có thể kéo thêm nhiều dữ liệu và làm mất khả năng xác định điều kiện thật sự cần thiết.

### 4.3. Phân biệt độ trễ bình thường với mất dữ liệu

Tài liệu AWS hiện nêu polling thường khoảng 10 phút, Metric Streams khoảng 2–3 phút; đây là mức điển hình và phụ thuộc nguồn/cấu hình. Metric Streams cần thiết lập riêng. [Tài liệu AWS Integration and CloudWatch FAQ](https://docs.datadoghq.com/integrations/guide/aws-integration-and-cloudwatch-faq/).

Dùng các mốc đo được thay vì chỉ nhìn mép phải của dashboard:

| Mốc | Ý nghĩa |
| --- | --- |
| `T_source` | Timestamp datapoint mới nhất tại provider |
| `T_datadog` | Timestamp mới nhất của cùng nguồn trong Datadog |
| `T_now` | Thời điểm điều tra |
| Chênh lệch nguồn–Datadog | Khoảng mới tại nguồn chưa xuất hiện ở đích |
| Độ cũ tại nguồn | Provider có đang tạo dữ liệu mới không |

Nếu provider chỉ xuất bản metric theo lịch dài hơn, chờ vài phút không làm nó có point mới. Nếu Datadog chậm hơn baseline từng có ở chính integration đó, ghi lỗi permission/throttling hoặc sự thay đổi phạm vi account để điều tra.

Sau một lần enable mới, không mặc định lịch sử trước enable sẽ được nhập lại. Xác nhận hành vi của integration và chọn mốc kiểm tra sau thời điểm cấu hình có hiệu lực.

### 4.4. So hai biểu đồ phải giữ cùng phép đo

Trước khi kết luận dữ liệu sai hoặc thiếu, so cùng resource, region, dimensions, period và statistic. Datadog có thể biểu diễn rate hoặc aggregation khác cách đang chọn tại provider; tài liệu AWS có hướng dẫn đối chiếu time/space aggregation. [Tài liệu đối chiếu CloudWatch với Datadog](https://docs.datadoghq.com/integrations/guide/aws-integration-troubleshooting/#data-discrepancies).

Một tổng theo phút khác giá trị trên giây không phải tự nó là mất dữ liệu. Một biểu đồ cộng nhiều dimensions cũng có thể khác biểu đồ chỉ chọn một dimension. Giữ phép so sánh ở một resource và một timestamp trước rồi mới mở rộng.

### 4.5. Azure: kiểm tra đúng subscription và đường metrics/logs

Azure integration sử dụng danh tính có quyền trên subscriptions trong scope; log forwarding có đường cấu hình riêng với metric collection. [Tài liệu Azure Integration](https://docs.datadoghq.com/integrations/azure/).

Khi thiếu dữ liệu, xác nhận tenant/subscription, resource ID, danh tính integration và phạm vi quyền. Nếu dùng credential hoặc federation, kiểm tra trạng thái cơ chế đang triển khai; không chẩn đoán chỉ theo một mô hình cũ được dùng trong tài khoản khác.

Hướng dẫn Azure khuyến nghị đối chiếu dimensions, resource group/name, subscription và biểu đồ Azure Monitor. [Tài liệu Azure Advanced Configuration](https://docs.datadoghq.com/integrations/guide/azure-advanced-configuration/#azure-integration-troubleshooting).

Nếu metric đã có nhưng logs chưa có, kiểm tra đường export/forwarding logs thay vì coi metric integration đã bật là đủ. Với guest metrics hoặc tính năng cần cấu hình thêm ở nguồn, đọc yêu cầu của đúng loại resource.

### 4.6. Google Cloud: kiểm tra project discovery và collection filters

Xác định project chứa resource và danh tính integration đọc project đó. Một service account thuộc project A không tự chứng minh mọi project cần theo dõi đã được đưa vào phạm vi.

Datadog Google Cloud integration có filters theo namespaces, metric, regions/locations và một số loại tài nguyên. Metric inclusion/exclusion có thể khiến chỉ một nhóm dữ liệu biến mất. [Tài liệu Google Cloud Metric Collection](https://docs.datadoghq.com/integrations/google_cloud_platform/#metric-collection).

Đối chiếu tên metric thật trong Datadog. Với cumulative metrics, integration có thể cung cấp thêm biến thể `.delta`; `project_id` là chiều định danh quan trọng. [Tài liệu Google Cloud Data Collected](https://docs.datadoghq.com/integrations/google_cloud_platform/#data-collected).

Không lấy truy vấn từ một provider thay tên tiền tố rồi mặc định các tags và kiểu metric giống nhau. Xem catalog và series thực nhận trước khi dùng dashboard chung cho nhiều cloud.

## 5. Database: tách cloud metrics, integration cơ bản và DBM

Một database có nhiều đường quan sát:

| Loại dữ liệu | Nguồn điển hình cần xác minh |
| --- | --- |
| CPU/storage của managed database | Cloud provider và cloud integration |
| Connections, trạng thái engine hoặc các metrics integration | Agent kết nối engine và check database |
| Query performance metrics | Statistics và cấu hình DBM phù hợp engine |
| Query samples, explain plans | Khả năng DBM, quyền và điều kiện thu riêng |
| Database logs | File, cloud logs hoặc đường forwarding khác |
| Spans ứng dụng gọi database | Tracer/APM của ứng dụng |

Datadog DBM thu các metrics của integration cùng dữ liệu hiệu năng queries; tài liệu liệt kê họ `postgresql.queries.*` cho Postgres. [Tài liệu Database Monitoring Data Collected](https://docs.datadoghq.com/database_monitoring/data_collected/).

Nếu có RDS CPU nhưng không có query samples, không kết luận lỗi cloud integration. Nếu APM có span SQL nhưng DBM không có dữ liệu, hai đường đó vẫn cần được kiểm tra độc lập.

### 5.1. Xác định engine, instance và Agent thực sự kết nối

Ghi engine/version, endpoint, port, database name, user giám sát, TLS mode và Agent/check runner. Sau failover, xác nhận endpoint trỏ tới đâu và danh tính tài nguyên đang xuất hiện trong Datadog.

Với DBM, kiểm tra cấu hình có bật khả năng cần dùng. Đoạn sau minh họa phần của một Postgres instance; nó không phải cấu hình đầy đủ:

```yaml
instances:
  - dbm: true
    host: <DATABASE_HOST>
    port: 5432
    username: <MONITORING_USER>
```

Authentication, TLS và các tham số còn lại lấy từ setup đúng môi trường. Datadog DBM cho Postgres thu trực tiếp bằng tài khoản đọc và có hướng dẫn riêng về topology kết nối. [Tài liệu Self-Hosted Postgres Setup](https://docs.datadoghq.com/database_monitoring/setup_postgres/selfhosted/).

Đừng sao chép nguyên đường kết nối qua pooler của ứng dụng sang DBM mà chưa kiểm tra yêu cầu. Đối với self-hosted Postgres, hướng dẫn yêu cầu nhắm đúng host, tránh load balancing giữa nhiều hosts làm phép chênh lệch statistics không còn cùng nguồn. [Tài liệu Postgres Setup: Proxies and Poolers](https://docs.datadoghq.com/database_monitoring/setup_postgres/selfhosted/#before-you-begin).

### 5.2. Đọc trạng thái check và cấu hình đã nạp

Trên Host Agent Linux, bắt đầu bằng:

```shell
sudo datadog-agent status
```

Với check được chạy trong container, dùng status ở đúng Agent/check runner. Tìm check engine, instance ID, nguồn cấu hình, lần chạy gần nhất và lỗi. Hướng dẫn Postgres Troubleshooting phân biệt Config Errors, metrics cơ bản, DBM Query Metrics và DBM Query Samples trong output. [Tài liệu Postgres DBM Troubleshooting](https://docs.datadoghq.com/database_monitoring/setup_postgres/troubleshooting/).

Nếu check chưa được nạp hoặc không có instance hợp lệ, sửa discovery/configuration trước. Nếu check được nạp nhưng lỗi kết nối, kiểm tra network/TLS/authentication từ runner đó. Nếu check có metrics cơ bản nhưng DBM counters không có dữ liệu, chuyển sang điều kiện DBM và nguồn statistics.

Không chạy lặp check debug tốc độ cao chỉ để ép dữ liệu xuất hiện. Một check có thể thực thi truy vấn trên database; dùng tùy chọn chẩn đoán phù hợp và theo dõi tác động trong phạm vi được phép.

### 5.3. Xác nhận database identity bằng đúng user giám sát

Trong phiên SQL đã được thiết lập qua cơ chế bảo mật của đội, ví dụ Postgres có thể đọc:

```sql
SELECT current_database(), current_user, inet_server_addr(), inet_server_port();
SHOW server_version;
```

Kết quả xác định database, user và server của phiên đó; nó không tự xác nhận Agent sử dụng cùng connection settings. So với cấu hình có hiệu lực của instance.

Nếu DBA chạy bằng tài khoản khác và truy vấn được mọi view, vẫn cần kiểm tra user giám sát. Phân biệt quyền connect, quyền xem statistics, quyền truy cập schema và các chức năng riêng của engine.

### 5.4. Postgres: kiểm tra pg_stat_statements theo hai tầng

Đối với Postgres, `pg_stat_statements` phải được nạp qua `shared_preload_libraries`; các views/functions của extension được kích hoạt theo database. Thêm/bỏ module trong preload cần restart server. [Tài liệu PostgreSQL pg_stat_statements](https://www.postgresql.org/docs/current/pgstatstatements.html).

Các kiểm tra chỉ đọc để lấy bằng chứng:

```sql
SHOW shared_preload_libraries;
SHOW search_path;

SELECT e.extname, e.extversion, n.nspname AS extension_schema
FROM pg_extension AS e
JOIN pg_namespace AS n ON n.oid = e.extnamespace
WHERE e.extname = 'pg_stat_statements';
```

Đọc kết quả trong đúng database mà Agent kết nối. Có tên module ở preload chưa chứng minh extension/view đã có trong database đó; có extension cũng chưa chứng minh monitoring user có quyền/schema visibility phù hợp.

Datadog hướng dẫn kiểm tra nơi extension được tạo và `search_path` khi không tìm được statistics. [Tài liệu Postgres DBM Troubleshooting](https://docs.datadoghq.com/database_monitoring/setup_postgres/troubleshooting/#pg-stat-statements-not-created).

Không reset statistics để “làm mới” dữ liệu trong lúc điều tra thiếu. Việc đó thay đổi baseline và chưa chữa được quyền hoặc cấu hình. Nếu cần cài extension, đổi preload hay restart database, chuẩn bị thay đổi theo quy trình DBA; các câu SELECT/SHOW ở trên chỉ thu bằng chứng.

### 5.5. Thiếu một query khác với thiếu toàn bộ query metrics

Nếu DBM có dữ liệu từ nhiều queries nhưng thiếu một query cụ thể, kiểm tra nó có chạy trên đúng instance/database và trong cửa sổ đang xem không. Query metrics, samples và explain plans là các loại dữ liệu khác nhau; không kỳ vọng mọi lần thực thi đều có một mẫu riêng.

DBM nhóm các truy vấn tương tự thành normalized queries bằng cách obfuscate tham số. [Tài liệu DBM Normalized Queries](https://docs.datadoghq.com/database_monitoring/data_collected/#normalized-queries). Vì vậy, tìm theo literal giá trị của một request không phải cách chắc chắn để xác định query bị thiếu.

Với explain plans, cần đọc điều kiện hỗ trợ riêng của engine, loại query và cấu hình. Nếu query metric đã có mà một plan chưa có, giữ kết luận ở lớp plan; không gọi toàn bộ DBM mất dữ liệu.

### 5.6. Kiểm tra đường gửi DBM riêng với metrics Agent

DBM có endpoints như `dbm-metrics-intake.<SITE>` và `dbquery-intake.<SITE>`. Hướng dẫn Datadog yêu cầu chẩn đoán từ nơi Agent đang chạy. [Tài liệu Database Monitoring Troubleshooting](https://docs.datadoghq.com/database_monitoring/troubleshooting/).

Nếu host metrics gửi thành công nhưng DBM gửi lỗi, đối chiếu egress/proxy/TLS cho chính endpoints đó theo site. Không coi mở một hostname của metrics là đã cho phép mọi sản phẩm.

Ghi riêng hai kết quả: Agent đọc được statistics trong database và Agent chuyển được dữ liệu DBM tới Datadog. Khi cả hai đạt nhưng UI trống, kiểm tra database/host identity, filters, time range và quyền xem tập dữ liệu tương ứng.

## 6. Tìm nguyên nhân chung khi nhiều nguồn cùng thiếu

Nếu Kubernetes state metrics, cloud metrics và DBM cùng trống, kiểm tra điểm dùng chung trước khi sửa từng nguồn. Có thể đó là site/org đang xem, bộ lọc môi trường, quyền truy cập hoặc một thay đổi mạng chung. Tuy nhiên, việc xảy ra gần nhau chưa đủ chứng minh cùng nguyên nhân.

| Phạm vi ảnh hưởng | Giả thuyết có thể kiểm tra | Bằng chứng phân biệt |
| --- | --- | --- |
| Chỉ một dashboard | Filter/template variable/query hoặc quyền tài nguyên | Truy vấn trực tiếp cùng nguồn có điểm mới |
| Nhiều Agent cùng subnet | Proxy/egress/DNS chung hoặc cấu hình rollout | Lỗi gửi cùng thời điểm từ chính Agent bị ảnh hưởng |
| Chỉ một cloud account | Credential, scope hoặc policy của account | Provider có dữ liệu; integration account đó báo lỗi |
| Chỉ một node pool | Deployment coverage hoặc collector/node khác biệt | Agent placement, status và endpoint trên các node |
| Chỉ query samples | Điều kiện collection chuyên sâu | Metrics cơ bản và DBM query metrics vẫn có |
| Chỉ tài nguyên mới | Discovery/filter hoặc phạm vi quyền | Resource mới chưa vào scope nhưng resource cũ vẫn có |

### 6.1. Tách xác thực nguồn với xác thực Datadog

Một đường database có hai phía: Agent dùng monitoring user để đọc engine, rồi dùng cơ chế gửi phù hợp để chuyển telemetry về Datadog. Kubernetes/cloud cũng có danh tính để đọc nguồn riêng.

API key Datadog hợp lệ không cấp quyền Kubernetes API, AWS IAM hay SQL views. Ngược lại, đọc được nguồn không chứng minh đích Datadog đã nhận dữ liệu. Hồ sơ nên có kết quả cho từng phía thay vì chỉ một ô “credentials OK”.

### 6.2. Phân biệt lỗi quyền xem với lỗi collection

Nếu người A nhìn thấy dữ liệu cùng scope mà người B không thấy, kiểm tra quyền và tài nguyên giao diện mà hai người sử dụng. Nếu cả hai đều không thấy, vẫn chưa loại trừ lỗi scope chung; thử một query đã xác nhận trước đó với cùng mốc thời gian.

Khi có thể, dùng đúng danh tính người trực và automation sẽ vận hành. Thành công bằng tài khoản quản trị không thay thế bước này.

### 6.3. Không mở rộng thu thập toàn bộ để tìm một điểm thiếu

Bỏ mọi filter cloud, bật logs cho mọi container hoặc cấp quyền rộng có thể tạo volume ngoài kế hoạch. Thay đổi rộng cũng làm khó xác định điểm nào đã sửa được lỗi.

Chọn một resource đại diện và một thay đổi có bằng chứng. Nếu cần mở rộng phạm vi, ghi mục đích, thời hạn, owner và cách kiểm tra usage. Giảm điểm mù quan sát cần đi cùng việc hiểu dữ liệu mới sẽ đi qua đâu và ai chịu trách nhiệm.

## 7. Ba tình huống điều tra từ dấu hiệu tới kết luận

Những tình huống này là giả định. Kết quả được nêu để luyện phương pháp; chúng không xác nhận trạng thái của một cluster, cloud account hoặc database thật.

### 7.1. Kubernetes có node CPU nhưng dashboard replicas trống

**Hiện tượng:** sau thay đổi cơ chế state collection, CPU của nodes vẫn có. Widget replicas theo namespace Payments trống.

**Điều tra:** Cluster Agent có check tương ứng chạy và dữ liệu metric rộng vẫn có điểm mới. Khi xem tags trên series, thấy `kube_namespace:payments`, trong khi widget cũ lọc `namespace:payments`. Thêm cluster tag thật cho thấy đúng Deployment production vẫn được báo.

**Kết luận:** trong tình huống này collection vẫn hoạt động; query dùng tag cũ. Node CPU không được dùng làm bằng chứng state collection, mà status check và series thực nhận mới xác nhận được điều đó.

**Xử lý:** cập nhật filter của widget và các tài nguyên liên quan thuộc phạm vi migration. Kiểm tra kết quả với số replicas Kubernetes tại cùng mốc, ghi lại những metric/tag còn cần đối chiếu.

**Xác nhận:** widget có điểm mới trong đúng cluster/namespace; một query không liên quan không bị thay đổi. Không cài thêm exporter chỉ vì widget ban đầu trống.

### 7.2. AWS có tài nguyên vùng mới nhưng không có metrics

**Hiện tượng:** integration vẫn nhận dữ liệu vùng cũ. Một database instance mới ở region khác đã tồn tại trong AWS nhưng metric mong đợi chưa xuất hiện trong Datadog.

**Điều tra:** CloudWatch có datapoints đúng metric/dimensions của resource mới. Account đúng, không có lỗi xác thực được ghi nhận; cấu hình integration chưa đưa region mới vào phạm vi thu.

**Kết luận:** dữ liệu được tạo ở nguồn nhưng region nằm ngoài scope collection. Chưa có lý do restart Agent hoặc đổi database monitoring user cho metric cloud đang xét.

**Xử lý:** bổ sung region theo phạm vi đã được chấp thuận, ghi mốc hiệu lực và chờ chu kỳ collection phù hợp. Kiểm tra thêm namespace/filter để không vô tình kéo dữ liệu ngoài dự kiến.

**Xác nhận:** metric mới có đúng resource ID/region; vùng cũ vẫn cập nhật. Ghi rõ mốc dữ liệu đầu tiên và phần lịch sử chưa được xác minh.

### 7.3. Database có cloud CPU và connections nhưng DBM query metrics trống

**Hiện tượng:** dashboard cloud của database có CPU, integration cơ bản có connections, nhưng người trực không thấy query performance.

**Điều tra:** Agent chạy đúng Postgres instance và kết nối được. Cấu hình DBM được xác nhận; trong database mà monitoring user đang dùng, kiểm tra extension/schema cho thấy statistics view cần thiết chưa có ở nơi Agent tìm. Cloud metrics vẫn đi qua integration khác nên không kiểm chứng được điều kiện này.

**Kết luận:** vấn đề nằm ở điều kiện database cho DBM, không nằm ở cloud CPU collection.

**Xử lý:** đội DBA hoàn tất phần setup còn thiếu theo engine/version và phạm vi database. Nếu cần đổi tham số phải restart, chuẩn bị thay đổi đó riêng; không restart database ngay từ dấu hiệu dashboard trống.

**Xác nhận:** statistics cần thiết đọc được bằng monitoring user; status cho thấy DBM collection có dữ liệu; query metrics mới xuất hiện đúng instance. Query samples và plans tiếp tục được kiểm tra bằng tiêu chí riêng, không mặc định đạt cùng lúc.

## 8. Xác nhận khôi phục bằng bằng chứng đầu cuối

Một thay đổi hoàn tất cần có ba nhóm bằng chứng:

| Nhóm | Điều cần chứng minh |
| --- | --- |
| Nguồn | Resource hoặc statistics thực sự tạo tín hiệu cần quan sát |
| Thu thập và gửi | Collector đúng đã đọc được, không còn lỗi đang xét và chuyển dữ liệu theo đường dự kiến |
| Sử dụng | Người trực truy vấn được dữ liệu mới với đúng identity, scope và cửa sổ |

### 8.1. Dùng dữ liệu mới sau mốc sửa

Ghi thời điểm cấu hình có hiệu lực. Sau đó tìm datapoint/event mới từ resource đại diện, không lấy dữ liệu cũ còn nằm trong time range làm bằng chứng đã hồi phục.

Với cloud, tính đến cadence và độ trễ của đường collection. Với Kubernetes, so trạng thái tài nguyên cùng mốc; một rollout thay replicas trong lúc kiểm tra có thể làm hai màn hình khác nhau. Với database, chọn workload thử hoặc workload thật đã được phép và có đủ điều kiện tạo loại dữ liệu đang xét.

Không tạo tải lớn hoặc query phá hoại chỉ để ép có một mẫu DBM. Nếu cần phép thử chuyên biệt, thiết kế nhỏ, có mục đích và phù hợp môi trường thử.

### 8.2. So identity và phạm vi trước khi so giá trị

Giữ cùng cluster, namespace, account/project/subscription, resource ID, database instance và môi trường. Một tài nguyên cũ đã bị thay thế có thể còn dữ liệu lịch sử trong cùng tên hiển thị.

Khi so giá trị, kiểm tra đơn vị và aggregation. “Có điểm mới nhưng số không trùng” là câu hỏi tiếp theo, khác với “không có dữ liệu”. Thu hẹp về một series hoặc một resource để tìm sự khác biệt.

### 8.3. Theo dõi qua chu kỳ có thể làm lỗi tái diễn

Một instance vừa chạy lại thành công có thể tiếp tục lỗi khi token đổi, check chuyển runner, node pool scale hoặc database failover. Chọn cửa sổ quan sát phù hợp với tác nhân đã gây lỗi và ghi giới hạn của phép thử.

Nếu lỗi xuất hiện khi cluster lớn lên hoặc khi collector quá tải, theo dõi thời gian chạy check, lỗi timeout và tài nguyên collector. Không kéo dài timeout liên tiếp mà bỏ qua lượng công việc và khả năng xử lý.

Nếu sửa quyền/filter ở một resource đại diện, xác nhận những tài nguyên cần có còn lại bằng phương pháp cùng loại. Không suy thành công trên một resource là bằng chứng mọi account hoặc database trong hệ thống đã đủ quyền.

### 8.4. Ghi riêng phần chưa khôi phục được

Một khoảng lịch sử có thể vẫn thiếu dù collection mới đã ổn định. Ghi rõ dữ liệu từ mốc nào đã xuất hiện, nguồn nào còn chậm và tín hiệu nào chưa được kiểm chứng. Không làm đầy biểu đồ bằng số 0 để che khoảng thiếu.

Nếu có kế hoạch nhập lại dữ liệu, phải xác nhận sản phẩm và đường nhập hỗ trợ cách đó; không mặc định collector sẽ tự backfill toàn bộ lịch sử sau khi được bật lại.

## 9. Bàn giao hồ sơ điều tra có thể tái hiện

Mẫu ghi nhận:

```text
Câu hỏi thiếu dữ liệu:
Tín hiệu/metric cụ thể:
Site / organization / môi trường:
Cluster hoặc cloud account/project/subscription hoặc DB instance:
Resource ID và tags thực tế:
Collector/integration và phiên bản:
Phương thức discovery/collection:
Danh tính đọc nguồn và phạm vi quyền, không ghi secret:
Time range, timezone, cadence và datapoint cuối:
Bằng chứng nguồn có dữ liệu:
Status/check/permission/connection errors liên quan:
Query và kết quả khi bỏ từng filter:
Giả thuyết đã loại trừ:
Nguyên nhân đã xác nhận:
Thay đổi và mốc có hiệu lực:
Bằng chứng dữ liệu mới sau sửa:
Phạm vi và khoảng lịch sử còn thiếu:
Owner cùng bước tiếp theo:
```

Khi cần hỗ trợ từ đội nền tảng, cloud hoặc DBA, gửi phần thuộc lớp họ chịu trách nhiệm cùng thông tin nối sang lớp kế tiếp. Ví dụ gửi action/resource bị từ chối cho đội IAM; gửi database và schema của statistics view cho DBA; gửi node/Agent/check instance cho đội Kubernetes.

Tránh hồ sơ chỉ ghi “dashboard không có dữ liệu” hoặc “đã restart”. Mỗi hành động cần có kết quả và kết luận hẹp để người nhận biết bước nào đã được chứng minh.

## 10. Bài thực hành

### 10.1. Phân biệt đường thu cho từng yêu cầu

Điền collector, nguồn và phép thử đầu tiên cho các tình huống:

| Yêu cầu | Nguồn cần kiểm tra đầu tiên |
| --- | --- |
| Deployment replicas available | State collection và Kubernetes API |
| Pod ứng dụng không có metrics HTTP riêng | Endpoint ứng dụng và check/Autodiscovery |
| CPU của managed database tại provider | Provider metric và cloud integration |
| Query performance PostgreSQL | Database statistics và DBM Agent |
| Log lỗi database | Đường log collection/forwarding đã thiết kế |
| SQL span trong request chậm | Tracer/APM của ứng dụng |

Sau mỗi dòng, ghi một tín hiệu khác không đủ để chứng minh yêu cầu đó đã hoạt động. Ví dụ connections metric không tự chứng minh explain plans đã có.

### 10.2. Lập kế hoạch điều tra một trường hợp

Chọn một nguồn trong môi trường học. Nếu chưa có quyền truy cập, dùng một trong các tình huống giả định ở mục 7 và ghi rõ chưa kiểm chứng thực tế.

1. Viết câu mô tả tín hiệu thiếu có resource và mốc thời gian.
2. Vẽ đường collection thực tế của tín hiệu đó.
3. Xác nhận dữ liệu có ở nguồn hoặc ghi điều cần người sở hữu nguồn cung cấp.
4. Chọn status/check hoặc integration page phù hợp để kiểm tra collector.
5. Ghi danh tính và scope quyền cần xác minh.
6. Thử query dựa trên tên metric/tags thực có, tách khỏi widget đang lỗi.
7. Đề xuất một thay đổi nhỏ dựa trên bằng chứng.
8. Nêu tiêu chí kiểm tra dữ liệu mới và khoảng cần quan sát sau sửa.

Không cần tạo role quản trị, bật mọi namespace hay restart database để hoàn thành bài. Đầu ra là một chuỗi câu hỏi có thể thực hiện và một kết luận đúng với bằng chứng đang có.

### 10.3. Tiêu chí đạt

Một kết quả tốt chỉ ra được dữ liệu thiếu ở nguồn, tại collector, trên đường gửi hay trong truy vấn; phân biệt được các loại telemetry trong cùng dashboard; và xác nhận sau sửa bằng dữ liệu mới của đúng resource. Những điều chưa biết vẫn được ghi rõ cùng owner cần xác minh, giúp vòng điều tra tiếp theo bắt đầu từ bằng chứng thay vì lặp lại các thao tác thử chung.