# Cluster checks, endpoint checks và phân phối workload thu thập

## 1. Mục tiêu học tập

Một Kubernetes Service có nhiều backend. Gọi địa chỉ Service giúp quan sát đường truy cập chung, nhưng không bảo đảm từng backend đều đã được kiểm tra. Ngược lại, chạy cùng một check tới một database chung trên mọi node có thể tạo tải dư mà không thêm góc nhìn hữu ích.

Cluster checks và endpoint checks giải quyết hai đơn vị quan sát khác nhau. Cluster Agent quản lý cấu hình và phân công; node Agents hoặc Cluster Check Runners thực thi theo loại check, locality và cấu hình được hỗ trợ.

Sau bài này, bạn có thể:

- Chọn cluster check hoặc endpoint check theo mục tiêu cần đo.
- Phân biệt cấu hình template với các check instances sau khi resolve.
- Giải thích điều phối của Cluster Agent và vai trò runner pool.
- Cấu hình một check chung cùng một bộ checks theo endpoints mà không gộp sai kết quả.
- Ước lượng tải thu thập theo cardinality, interval và thời gian thực thi.
- Kiểm chứng discovery, assignment, execution, tags và dữ liệu sau rollout/failover.

Ví dụ cần được đối chiếu theo Agent, Cluster Agent, chart/Operator và integration version. Mục tiêu của bài là kiến trúc cùng cách kiểm chứng; không coi một manifest ngắn là đủ cho mọi topology production.

## 2. Chọn đơn vị cần quan sát trước

Bắt đầu bằng câu hỏi, không bắt đầu bằng tên feature:

| Câu hỏi | Đơn vị quan sát phù hợp |
|---|---|
| Managed database này có thu được metrics không? | Một target database theo phạm vi integration |
| Địa chỉ Service có đáp ứng từ nơi check chạy không? | Đường truy cập Service |
| Mỗi Pod backend có endpoint metrics/health hoạt động không? | Từng endpoint |
| Process trên từng node dùng bao nhiêu tài nguyên? | Nguồn cục bộ theo node/container |
| Người dùng gặp tỷ lệ lỗi bao nhiêu? | Request/nghiệp vụ, cần metrics/APM phù hợp |

Một health check định kỳ không tự bằng tỷ lệ lỗi của mọi request người dùng. Một endpoint metrics scrape cũng không tự tạo distributed traces.

Nếu chưa rõ đơn vị, bạn dễ tạo một check cho mỗi node trong khi chỉ cần một target, hoặc chỉ check Service trong khi cần thấy từng replica.

## 3. Cluster check là gì?

Cluster check dùng cho một cấu hình quan sát tài nguyên dùng chung, chẳng hạn dịch vụ trong cluster hoặc endpoint ngoài cluster. Cluster Agent giữ cấu hình và dispatch tới một Agent thực thi phù hợp, thay vì để mọi node Agent tự chạy cùng bản cấu hình.

Cơ chế này hướng tới ownership của từng check instance và có thể phân công lại khi executor không còn tham gia. Xem [Cluster Checks](https://docs.datadoghq.com/containers/cluster_agent/clusterchecks/).

“Một check instance” không đồng nghĩa một service chỉ được có đúng một phép đo. Một integration có thể có nhiều instances cho các mục tiêu hoặc cấu hình khác nhau. Điều cần tránh là các bản thực thi dư của cùng mục tiêu, ngoài thiết kế.

Một cluster check tới Service URL vẫn có thể được load-balance tới một backend ở mỗi lần gọi. Nó quan sát đường Service từ executor, không tự đọc mọi backend cùng lúc.

## 4. Endpoint check là gì?

Endpoint checks tạo các instances theo từng endpoint của một Kubernetes Service. Với endpoint được Pod backing theo cơ chế thông thường, check được giao cho node Agent trên cùng node với Pod, giúp dùng metadata/tagging phù hợp. [Endpoint Checks with Autodiscovery](https://docs.datadoghq.com/containers/cluster_agent/endpointschecks/).

Ví dụ:

```text
Service health-lab
    Endpoint A: Pod A trên node-a
    Endpoint B: Pod B trên node-b
    Endpoint C: Pod C trên node-b
```

Một cấu hình endpoint check có thể tạo ba instances tương ứng, trong phạm vi endpoints được discovery và policy hiện tại chọn. Node-b chạy hai instances là hợp lý vì có hai backends tại đó; đó không tự là phân phối sai.

Số instances có thể đổi theo scale, rollout, readiness, vòng đời và nguồn discovery được hỗ trợ. Không coi số replicas trong Deployment là bằng số endpoint checks đang chạy ở mọi thời điểm.

## 5. Cluster Agent điều phối gì?

```mermaid
flowchart TD
    CFG[Config files annotations hoặc CR được hỗ trợ] --> DCA[Cluster Agent]
    API[Metadata Service và endpoints] --> DCA
    DCA --> C[Cluster check instances]
    DCA --> E[Endpoint check instances]
    C --> POOL[Node Agent hoặc runner pool theo cấu hình]
    E --> LOCAL[Node Agents theo Pod locality]
    POOL --> TARGET[Target chung hoặc bên ngoài]
    LOCAL --> POD[Từng endpoint Pod]
    POOL --> DD[Datadog]
    LOCAL --> DD
```

Đây là đường logic. Cluster Agent dispatch cấu hình check, không lập lịch application Pods như Kubernetes scheduler. Nó cũng không mặc định proxy mọi kết quả telemetry qua chính nó.

Tách năm bước:

```text
Nguồn cấu hình được đọc.
Mục tiêu và template được giải quyết.
Instance được phân công.
Executor chạy integration.
Dữ liệu được gửi và truy vấn.
```

Một bước đúng không bảo đảm các bước sau. Assignment có thể đúng nhưng target không truy cập được; backend query có thể sai scope dù check đã có dữ liệu.

## 6. Cluster Check Runners là pool tùy chọn

Cluster Check Runners là một nhóm Agent được cấu hình tập trung chạy dispatched cluster checks. Chúng giúp tách tải các integrations dùng chung khỏi nhiệm vụ node-local.

Theo mô hình thông thường, endpoint checks Pod-backed vẫn dùng node Agents theo locality. Runners không tự thay thế việc thu CPU, memory, logs hoặc metrics cục bộ ở mọi node. [Cluster Check Runners](https://docs.datadoghq.com/containers/guide/clustercheckrunners/).

Khi dùng runners, xác nhận:

- Cluster Agent nhận biết đúng pool thực thi.
- Runners có integration code và dependencies.
- Target network, credentials và certificates dùng được từ runners.
- Scheduling, tài nguyên và ràng buộc phân bố phù hợp.
- Không còn một nguồn cấu hình khác chạy cùng mục tiêu ngoài ý định.

Không bật runners chỉ để chữa mọi lỗi check. Một password sai hoặc endpoint không listen vẫn sai dù có nhiều executor hơn.

## 7. Locality và các trường hợp đặc biệt

Quy tắc Pod-backed endpoint cùng node giúp gắn dữ liệu với đúng Pod/container. Nó không phải quy tắc áp dụng máy móc cho mọi địa chỉ trong Service.

Các trường hợp cần kiểm tra riêng:

```text
Endpoint không có Pod backing.
Static Pods hoặc control-plane endpoints.
Target ngoài cluster được biểu diễn qua Service.
Workload trên nền tảng không có node Agent thông thường.
Endpoint chưa sẵn sàng hoặc đang kết thúc.
```

Một số trường hợp được chuyển thành cluster check hoặc dùng hướng dẫn resolve/dispatch riêng. Không tự điền một Pod identity giả để làm mọi endpoint có cùng tags.

Nếu không có node Agent tại node cần locality, runner pool không mặc định bù toàn bộ cơ chế đó. Kiểm tra coverage và phương án hỗ trợ của môi trường.

## 8. Ví dụ cluster check cho một URL chung

Nội dung check configuration lab:

```yaml
cluster_check: true
init_config: {}
instances:
  - name: shared-lab-health
    url: https://status.lab.example/health
    timeout: 2
    tags:
      - env:lab
      - observation_scope:shared-target
```

URL là placeholder cho target lab của bạn. Đây là nội dung integration `http_check`, không phải Kubernetes manifest apply trực tiếp.

Đưa cấu hình vào nguồn Cluster Agent theo cách triển khai, chẳng hạn `clusterAgent.confd` trong chart có schema phù hợp. Cấu hình dưới phần node Agent có thể được phát tới từng node, tạo ownership khác.

Không gán hostname runner như thể URL chung thuộc host đó. Nếu cần service, team hoặc target tags, đặt theo ý nghĩa đối tượng được đo và kiểm tra resolved tags.

Với check database hoặc dịch vụ cần xác thực, bổ sung cấu hình theo integration cùng cơ chế secret hỗ trợ; không đưa credentials thật vào ví dụ public.

## 9. Ví dụ Service có hai góc nhìn

Giả sử Pods lab có label `app:health-lab`, phục vụ `/health` trên cổng 8080. Service dùng cổng 80 chuyển tới cổng 8080 của backend.

Fragment Service dùng AD annotations v2 trên môi trường hỗ trợ:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: health-lab
  namespace: lab-observability
  annotations:
    ad.datadoghq.com/service.checks: |
      {
        "http_check": {
          "init_config": {},
          "instances": [
            {
              "name": "lab-service-path",
              "url": "http://%%host%%:80/health",
              "timeout": 2,
              "tags": ["observation_scope:service"]
            }
          ]
        }
      }
    ad.datadoghq.com/endpoints.checks: |
      {
        "http_check": {
          "init_config": {},
          "instances": [
            {
              "name": "lab-endpoint-path",
              "url": "http://%%host%%:8080/health",
              "timeout": 2,
              "tags": ["observation_scope:endpoint"]
            }
          ]
        }
      }
spec:
  selector:
    app: health-lab
  ports:
    - name: http
      port: 80
      targetPort: 8080
```

Hai annotation keys có mục tiêu khác: `service` dùng địa chỉ Service theo cơ chế tương ứng, `endpoints` dùng địa chỉ từng endpoint. Cổng cũng khác trong ví dụ, nên không sao chép URL này sang URL kia mà bỏ qua targetPort.

Đây là thiết kế hai phép quan sát có chủ đích. Tách instance name và tag scope để không tổng hợp nhầm như các lần thử của cùng một đơn vị.

## 10. Điều hai góc nhìn chứng minh được

| Quan sát | Giải thích có thể phù hợp | Bằng chứng cần thêm |
|---|---|---|
| Service check OK, một endpoint lỗi | Đường chung còn hoạt động nhưng backend cụ thể có vấn đề | Traffic routing, readiness, Pod logs và endpoint checks khác |
| Service check lỗi, endpoints OK | Vấn đề đường Service, routing hoặc khả năng truy cập từ executor | DNS/Service/NetworkPolicy và nơi check chạy |
| Mọi endpoint lỗi | Ứng dụng, cấu hình chung hoặc đường truy cập đang gặp vấn đề | Pod health, listener, credentials và network |
| Chỉ một node có endpoint checks lỗi | Điều kiện node hoặc Agent/locality khác | Coverage, node network và executor status |

Một Service check OK không bảo đảm mọi request người dùng thành công. Nó là một lần quan sát từ một vị trí với một request được cấu hình. Tần suất nhỏ có thể không gặp backend lỗi nếu routing hoặc điều kiện khác.

Endpoint checks bổ sung độ phân giải theo backend; chúng cũng không tự thay một phép đo end-to-end hoặc các request nghiệp vụ thực tế.

## 11. DatadogInstrumentation cho Service khi hỗ trợ

Một tổ hợp có `DatadogInstrumentation` phù hợp có thể dùng Service target để cấu hình endpoint checks. Phương án này không cần nhúng cùng cấu hình vào Service annotations, nhưng phải có CRD/controller cùng phiên bản hỗ trợ.

Ví dụ:

```yaml
apiVersion: datadoghq.com/v1alpha1
kind: DatadogInstrumentation
metadata:
  name: health-lab-endpoints
  namespace: lab-observability
spec:
  targetRef:
    apiVersion: v1
    kind: Service
    name: health-lab
  config:
    checks:
      - integration: http_check
        initConfig: {}
        instances:
          - name: lab-endpoint-path
            url: "http://%%host%%:8080/health"
            timeout: 2
            tags:
              - observation_scope:endpoint
```

Service target không dùng `containerName` như workload target. Chọn phương án CR thay phần endpoint annotation khi thực hành, không để nguồn annotations ưu tiên che kết quả rồi kết luận CR không chạy.

Điều kiện target, namespace, phiên bản và precedence được mô tả tại [DatadogInstrumentation CRD](https://docs.datadoghq.com/containers/guide/configure-autodiscovery-with-the-datadoginstrumentation-crd/).

## 12. Cấu hình dispatch và nơi nhận

Để có luồng hoàn chỉnh, Cluster Agent cần nhận/discover loại config, bật chức năng dispatch và giao tiếp được với executors. Agents nhận việc cần provider phù hợp với loại checks.

Fragment Helm minh họa:

```yaml
datadog:
  clusterName: lab-cluster
  clusterChecks:
    enabled: true

clusterAgent:
  enabled: true

clusterChecksRunner:
  enabled: true
  replicas: 2
```

Ví dụ chỉ thể hiện vai trò; credentials, network, resources, scheduling và phiên bản chart phải được cấu hình riêng. Không coi cả hai runner Pods Running là bằng chứng đã có check assignment.

Với cài thủ công, config providers/listeners và endpoint/cluster check capabilities cần theo đúng hướng dẫn. Đừng sao chép một biến provider ghi đè làm mất các providers đang dùng khác.

Chọn một nguồn quản lý cùng bộ resources. Cài thêm một bản Helm bên cạnh Operator đang sở hữu Agents có thể tạo hai bộ thu mà không giải quyết vấn đề dispatch.

## 13. Mỗi instance cần một hồ sơ ownership

Với mỗi check, ghi:

```text
Nguồn config và integration.
Target logic hoặc endpoint cụ thể.
Instance identity sau khi resolve.
Loại cluster hay endpoint.
Executor đang được giao.
Lý do locality hoặc pool eligibility.
Tags và chu kỳ thu.
```

Một template có hai instances và mười endpoints có thể tạo nhiều công việc hơn con số “một config file”. Hai Services trỏ cùng Pods cũng có thể cùng dẫn tới việc thu một endpoint nhiều lần nếu cấu hình cả hai.

Không đánh đồng số file, số Services, số Pods và số check instances. Dùng resolved config cùng assignment thực tế để kiểm kê.

Nếu ownership thay đổi, đối chiếu theo instance/target và thời gian. Tên Pod executor mới không có nghĩa target service đã chuyển host.

## 14. Credentials, code và network thuộc executor

Cluster Agent giữ hoặc phát cấu hình không tự có nghĩa mọi secret/file sẽ xuất hiện ở nơi chạy check. Runner hoặc node Agent thực thi cần code integration, dependencies và dữ liệu truy cập phù hợp.

| Điều kiện | Câu hỏi |
|---|---|
| Code | Integration/custom package có trên mọi executor hợp lệ không? |
| Credential | Password/token có tới process dùng nó không? |
| Certificate/file | Path có tồn tại và đọc được từ executor không? |
| Network | DNS, route, port, TLS và policy có cho phép không? |
| Target permissions | Tài khoản check có quyền đọc đúng dữ liệu không? |

Một custom check phụ thuộc file chỉ trên node-a không tự phù hợp để dispatch tùy ý sang node-b. Nếu locality là yêu cầu thật, thiết kế loại check và phạm vi executor theo khả năng hỗ trợ.

Không dùng quyền Cluster Agent đọc Kubernetes API để suy ra runner có quyền database. Đó là hai lớp truy cập khác nhau.

## 15. Tags: target khác host chạy check

Cluster checks biểu diễn tài nguyên dùng chung nên không mặc định gắn hostname executor hoặc thừa kế mọi host tags của nó. Nếu database bên ngoài được check từ node-b, database không trở thành một phần tài nguyên node-b.

Endpoint checks Pod-backed có context cùng metadata tương ứng theo đường thu. Xác nhận các tags như cluster, namespace, service và endpoint identity trên dữ liệu thật trước khi dùng group-by.

Đặt custom tags theo mục đích:

```text
observation_scope:service hoặc endpoint.
target_role:shared-cache nếu có ý nghĩa.
team hoặc env theo hợp đồng quản lý.
```

Không đưa endpoint IP ngắn hạn vào mọi metric tùy chỉnh theo thói quen. Nó có ích cho drill-down nhưng có cardinality/lifecycle khác workload identity.

Một tag version của runner không nên được dùng như version của target. Version target phải có nguồn metadata phù hợp hoặc được ghi nhận là chưa biết.

## 16. Sizing theo công việc thay vì chỉ số check

Hai check có thể khác nhau rất lớn về elapsed time, CPU và số sample tạo ra. Một check chờ network 2 giây không tương đương một check parse payload lớn dùng CPU 2 giây.

Mô hình chiếm chỗ minh họa:

```text
200 instances
mỗi lần chạy trung bình 0,6 giây elapsed
chu kỳ mong muốn khoảng 15 giây

200 × 0,6 / 15 = 8 slot thực thi tương đương trong mô hình lý tưởng
```

Con số 8 không phải 8 CPU core. Nó biểu diễn áp lực theo thời gian chiếm chỗ, chưa gồm phân phối không đều, burst, timeout hoặc cơ chế scheduler thực tế.

Theo dõi:

- Duration và lỗi/timeout từng integration instance.
- Số công việc được giao và có chạy đúng nhịp không.
- CPU, memory, GC nếu liên quan của executors.
- Metric samples, payload và lượng gửi.
- Độ trễ dữ liệu ở backend.

Tăng số Pod runners không làm một instance tự chia nhỏ. Số worker/check runners nội bộ trong Agent cũng khác số Cluster Check Runner Pods.

## 17. Chi phí tăng theo endpoints và metric dimensions

Giả sử 60 endpoints, mỗi lần thu tạo 500 điểm theo mô hình đơn giản, chu kỳ 15 giây:

```text
60 × 500 / 15 = 2.000 điểm/giây danh nghĩa
```

Đây chỉ là ước lượng tải pipeline theo giả định mỗi series phát một điểm mỗi chu kỳ. Histogram, mapping, retries, filtering và độ dài lần chạy có thể thay đổi số thực tế. Nó không phải dự đoán hóa đơn.

Nếu scale tới 120 endpoints mà giữ mọi thứ khác, tải danh nghĩa tăng gấp đôi. Nếu thêm label có nhiều giá trị, số series mỗi endpoint cũng có thể tăng.

Vì vậy cần chọn metrics/dimensions có mục tiêu, interval phù hợp và tránh cấu hình wildcard không kiểm kê. Giảm interval để thấy sự cố nhanh hơn cũng tăng số lần kết nối và công việc tại target.

Đừng tối ưu Collector/Agent một phía mà quên database hoặc endpoint có thể bị chính monitoring query làm tăng tải.

## 18. Cân bằng và advanced dispatching

Số check bằng nhau không nhất thiết tải bằng nhau. Một executor có vài check chậm hoặc nhiều samples có thể nặng hơn executor có hàng chục check nhẹ.

Cluster Agent có cơ chế dispatch nâng cao theo khả năng/version, dùng thông tin như execution time và sample volume để hỗ trợ phân phối. Cần xác nhận tính năng, trạng thái thu stats và cấu hình mặc định của bản cài, không bật thêm flags từ một ví dụ cũ mà chưa đối chiếu.

Các ràng buộc vẫn còn:

- Endpoint locality không tự bị bỏ qua để cân bằng mọi công việc.
- Mỗi instance có thể không chia nhỏ được.
- Network hoặc target latency có thể là bottleneck ngoài runner.
- Scheduling/anti-affinity của runner pool cần được giữ theo kiến trúc hỗ trợ.

Đánh giá cân bằng bằng cả tải, độ trễ check và chất lượng dữ liệu, không chỉ ảnh bảng có cùng số check trên mỗi Pod.

## 19. Failover không phải giao dịch exactly-once

Khi executor không còn báo trạng thái, Cluster Agent có thể phân công lại theo cơ chế dispatch. Tuy vậy, không nên coi đây là giao dịch exactly-once của mọi lần thu trong mọi network partition hoặc thời điểm chuyển giao.

Trong kiểm chứng, quan sát:

```text
Thời điểm executor cũ ngừng hoạt động.
Khi assignment chuyển.
Khi executor mới chạy thành công.
Khoảng dữ liệu thiếu hoặc chồng lấn nếu có.
Thay đổi target tags/instance identity.
```

Một khoảng gap không nên bị thay bằng zero rồi diễn giải target khỏe hoặc không có hoạt động. Một lần overlap cũng cần được phân biệt với cấu hình trùng tồn tại lâu dài.

Nếu check có thao tác tác động hệ thống, cần hiểu điều kiện chạy lại; monitoring integrations thông thường nên được cấu hình theo mục tiêu quan sát. Đừng dùng dispatch monitoring như một bộ điều phối công việc nghiệp vụ yêu cầu giao dịch chặt chẽ.

## 20. Kiểm chứng discovery, dispatch và execution

Các lệnh đọc minh họa:

```sh
kubectl -n lab-observability get service health-lab -o yaml

kubectl -n lab-observability get endpointslices \
  -l kubernetes.io/service-name=health-lab -o wide

kubectl -n <AGENT_NS> exec <CLUSTER_AGENT_POD> -- agent configcheck

kubectl -n <AGENT_NS> exec <CLUSTER_AGENT_POD> -- agent clusterchecks

kubectl -n <AGENT_NS> exec <EXECUTOR_POD> -c <AGENT_CONTAINER> -- agent status
```

Resource/API dùng trong discovery thực tế cần theo implementation; EndpointSlice inspection giúp kiểm tra backing endpoints của cluster hiện tại, không tự chứng minh provider đã nhận cùng dữ liệu.

Tìm source config, instance ID, resolved URL/host, executor và kết quả lần chạy. Cuối cùng kiểm tra dữ liệu trong Datadog bằng cluster/target/scope tags cùng time range đúng. [Troubleshooting Cluster and Endpoint Checks](https://docs.datadoghq.com/containers/troubleshooting/cluster-and-endpoint-checks/).

Output config có thể có thông tin target hoặc credentials; chỉ lưu/chia sẻ phần phù hợp. Không coi status Pod Running là thay thế cho status check instance.

## 21. Bảng chẩn đoán

| Hiện tượng | Kiểm tra đầu tiên |
|---|---|
| Không thấy cấu hình ở Cluster Agent | Config source, annotations/CR, provider và parsing |
| Config có nhưng không dispatch | Pool executors, token/network, loại target và capabilities |
| Endpoint checks thiếu một số backend | Endpoints thực tế, readiness/policy, Pod association và node coverage |
| Assignment có nhưng execution lỗi | Code integration, secret, network, certificate và target permissions |
| Runner nhẹ nhưng node Agent nặng | Công việc endpoint/locality hoặc tasks khác không thuộc runner pool |
| Check count tăng sau scale ứng dụng | Có thể đúng do endpoints tăng; đối chiếu đơn vị thiết kế |
| Tải target tăng theo số node | Cấu hình static bị phát mọi node hoặc nguồn checks trùng |
| Metrics thiếu host tags | Với cluster check có thể đúng semantics; kiểm tra target tags |
| Đổi runner làm query mất dữ liệu | Query có gắn nhầm hostname executor hoặc instance metadata không |
| Độ trễ dữ liệu tăng | Duration, backlog, sample volume, export errors và backend query |
| Chuyển sang CR nhưng vẫn dùng config cũ | Annotations ưu tiên và các nguồn cấu hình khác |
| Service OK nhưng backend lỗi | Hai scope quan sát khác; xem từng endpoint và traffic thực tế |

Chọn lớp đầu tiên chưa có bằng chứng. Không scale runner để sửa JSON, và không đổi labels để sửa một lỗi TLS.

## 22. Bài thực hành phân phối có kiểm soát

Dùng Service lab có vài backends cùng dữ liệu giả, không cần tải lớn:

1. Ghi cluster/Agent versions, node coverage và nguồn cấu hình.
2. Tạo một phép quan sát Service cùng một phép quan sát endpoints như ví dụ, dùng scope tags phân biệt.
3. Đối chiếu Service ports/targetPorts và endpoints thật.
4. Tìm một cluster-check instance cùng các endpoint instances sau resolve.
5. Xác nhận executor của từng loại, đặc biệt locality của Pods thông thường.
6. Nếu dùng runners, xác nhận cluster checks thực sự chạy ở pool theo kế hoạch; endpoint behavior không bị suy từ tên pool.
7. Scale hoặc rollout workload lab có kế hoạch, quan sát số endpoints/checks và lifecycle thay đổi.
8. Nếu thử failover, dùng phạm vi lab, ghi thời gian chuyển giao và chất lượng dữ liệu.
9. Loại nguồn cấu hình lab không còn cần và xác nhận không còn checks dư.

Mẫu ghi nhận:

```text
Câu hỏi quan sát và đơn vị:
Cluster / namespace / target:
Agent / Cluster Agent / chart hoặc Operator versions:

Config source:
Loại cluster / endpoint / local:
Service ports và backend ports:
Template và instances sau resolve:
Executor/pool/locality:
Code/secrets/network tại executor:
Tags và interval:

Kết quả:
Config discovered:
Assignments:
Execution duration/errors/samples:
Dữ liệu backend và query:
Tải target/executor:
Scale/rollout/failover và gap/overlap:
Nguồn trùng đã kiểm tra:
Giới hạn còn lại:
```

Mẫu giữ rõ phân phối cấu hình và phân phối workload thu thập, thay vì chỉ đếm Pods Agent.

## 23. Câu hỏi tự kiểm tra

1. Cluster check tới Service URL khác endpoint checks như thế nào?
2. Một Service check OK có chứng minh mọi backend khỏe không?
3. Vì sao số replicas mong muốn chưa chắc bằng số endpoint checks đang chạy?
4. Cluster Agent dispatch check có phải Kubernetes scheduling application Pods không?
5. Runner pool thay thế những nhiệm vụ nào và không tự thay thế nhiệm vụ node-local nào?
6. Vì sao check được giao cho runner vẫn có thể thiếu secret dù Cluster Agent có secret đó?
7. Cổng Service và targetPort khác nhau ảnh hưởng URL check ra sao?
8. Khi Service target dùng DatadogInstrumentation, `containerName` có cùng vai trò như workload target không?
9. Một template có nhiều instances được nhân theo endpoints làm tải tăng thế nào?
10. Elapsed time tổng chia interval có thể dùng làm số CPU core chính xác không?
11. Vì sao cluster-check metrics không nên dùng host runner như host target?
12. Những bằng chứng nào giúp phân biệt failover gap với một cấu hình thu trùng lâu dài?

Hãy chọn đúng đơn vị target, giữ ownership của check rõ và kiểm chứng nơi thực thi sau khi cấu hình được resolve. Khi cluster checks, endpoint checks và runner pool được dùng đúng phạm vi, bạn có thể mở rộng thu thập Kubernetes mà vẫn hiểu tải tạo ra, metadata đi kèm và giới hạn của từng phép quan sát.
