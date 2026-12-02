# Autodiscovery và cấu hình theo container hoặc workload

Trong môi trường container, IP và nơi chạy có thể thay đổi mỗi khi triển khai hoặc thay thế workload. Một cấu hình integration ghi cứng địa chỉ của một container sẽ nhanh chóng trở nên sai. Autodiscovery giải quyết việc gắn cấu hình thu thập với đối tượng động thay vì buộc người vận hành cập nhật từng địa chỉ.

Bài học trình bày cơ chế tìm đối tượng, ghép template và tạo cấu hình thực thi. Ví dụ chính dùng một HTTP Check gắn với container ứng dụng trong Kubernetes, sau đó đối chiếu cách triển khai với Docker.

## 1. Autodiscovery làm công việc gì?

Autodiscovery cho phép khai báo template của Agent checks và chỉ định container mà template áp dụng. Khi nhận những thay đổi của container, Agent có thể tạo hoặc cập nhật cấu hình check bằng cách thay biến template bằng giá trị của đối tượng thực tế. [Basic Agent Autodiscovery](https://docs.datadoghq.com/getting_started/containers/autodiscovery/)

Mô hình:

```mermaid
flowchart LR
    EVENT[Container hoặc workload xuất hiện] --> DISC[Agent nhận diện đối tượng]
    TEMPLATE[Template và quy tắc ghép] --> MATCH[Ghép template]
    DISC --> MATCH
    MATCH --> RESOLVE[Thay biến theo đối tượng]
    RESOLVE --> CHECK[Check chạy với cấu hình đã phân giải]
    CHECK --> DD[Telemetry đến Datadog]
```

Autodiscovery không tự hiểu toàn bộ ứng dụng chỉ vì thấy container. Nó cần một cấu hình phù hợp, thành phần check cần thiết và khả năng tiếp cận nguồn.

### 1.1. Những gì cơ chế này giúp duy trì

- Cấu hình đi cùng một workload hoặc quy tắc nhận diện.
- Địa chỉ được phân giải theo đối tượng hiện tại.
- Khi đối tượng thay đổi, cấu hình không phụ thuộc vào một IP cũ.
- Nhiều replica có thể được theo dõi theo mô hình đã thiết kế.

### 1.2. Những gì vẫn cần làm riêng

- Cài hoặc bảo đảm check có trong Agent.
- Cấp quyền đọc metadata cần thiết.
- Thiết lập mạng từ Agent đến nguồn.
- Quản lý thông tin xác thực.
- Bật tuyến thu logs nếu dùng.
- Instrument ứng dụng nếu cần APM traces.
- Kiểm chứng dữ liệu cuối cùng trong Datadog.

Autodiscovery của integration không đồng nghĩa ứng dụng đã tự được gắn thư viện tracing.

## 2. Bốn thành phần của một template

| Thành phần | Câu hỏi |
|---|---|
| Đối tượng áp dụng | Container hoặc workload nào cần quan sát? |
| Tên check | Logic thu thập nào cần chạy? |
| Instance configuration | Nguồn, cổng, thông tin truy cập và tùy chọn là gì? |
| Biến template | Giá trị nào cần được lấy từ đối tượng tại thời điểm phát hiện? |

Ví dụ khái niệm:

```text
Đối tượng: container learning-api
Check: http_check
Nguồn: http://<IP_CUA_CONTAINER>:8080/health
Ngữ cảnh: staging, learning-api
```

Tên container ở metadata là đầu mối ghép cấu hình. Tên check lại là integration được thực thi. Hai tên không cần giống nhau.

Nếu đổi container name mà không cập nhật khóa cấu hình tương ứng, template có thể không còn gắn vào đối tượng mong đợi.

## 3. Chọn nơi quản lý cấu hình

Có thể gắn template trực tiếp với metadata workload hoặc cung cấp qua một nguồn quản lý tập trung, tùy nền tảng.

| Cách quản lý | Điểm thuận lợi | Điều cần kiểm soát |
|---|---|---|
| Pod annotations | Cấu hình gần workload | Đúng vị trí, đúng container name, vòng đời triển khai |
| Docker labels | Cấu hình đi cùng container | Label nằm trên đúng đối tượng |
| Tệp template được cung cấp cho Agent | Có thể quản lý tập trung | Quy tắc ghép và cách cập nhật vào Agent |
| Cơ chế workload chuyên biệt được nền tảng hỗ trợ | Có thể tách cấu hình quan sát khỏi pod spec | Điều kiện cài và phiên bản hỗ trợ |
| Nguồn cấu hình khác được hỗ trợ | Phù hợp mô hình tổ chức | Quyền, ưu tiên nguồn và vòng đời |

Kubernetes hỗ trợ nhiều phương thức, gồm annotations, tệp hoặc ConfigMap và các cơ chế khác theo môi trường. Không phải mọi integration đều tương thích Autodiscovery; cần đọc yêu cầu riêng của integration. [Kubernetes and Integrations](https://docs.datadoghq.com/containers/kubernetes/integrations/)

Không dùng đồng thời nhiều nguồn cho cùng mục tiêu mà chưa biết chúng tương tác ra sao. Tồn tại một template đúng chưa chứng minh đó là template có hiệu lực.

## 4. Các biến template cần hiểu

Một số biến hữu ích:

| Biến | Ý nghĩa |
|---|---|
| %%host%% | IP mạng của container theo cơ chế phân giải |
| %%host_<NETWORK_NAME>%% | Chọn mạng cụ thể khi được hỗ trợ |
| %%port_<NAME>%% | Cổng theo tên khi nền tảng cung cấp |
| %%kube_namespace%% | Namespace Kubernetes |
| %%kube_pod_name%% | Tên Pod Kubernetes |
| %%env_<ENV_VAR>%% | Biến môi trường nhìn thấy từ tiến trình Agent |

Khả năng hỗ trợ khác nhau theo nền tảng. Đặc biệt, %%env_<ENV_VAR>%% không nên được hiểu mặc định là đọc mọi biến bí mật trong container ứng dụng. [Autodiscovery Template Variables](https://docs.datadoghq.com/containers/guide/template_variables/)

### 4.1. localhost khác %%host%%

Nếu Agent và ứng dụng ở hai container hoặc hai không gian mạng khác nhau, localhost của Agent không mặc định là ứng dụng.

Ví dụ:

```text
http://127.0.0.1:8080/health
```

có thể trỏ vào chính container Agent.

Trong template:

```text
http://%%host%%:8080/health
```

địa chỉ được lấy theo đối tượng ghép. Sau khi phân giải vẫn phải kiểm tra Agent thực sự tiếp cận được địa chỉ đó.

### 4.2. Không chọn cổng bằng phỏng đoán

Một container có thể khai báo nhiều cổng cho HTTP, metrics và quản trị. Một biến lấy cổng mặc định chưa chắc chọn đúng mục tiêu.

Trong ví dụ, dùng 8080 vì đó là hợp đồng của health endpoint. Nếu dùng biến cổng, xác nhận quy tắc chọn và giá trị sau phân giải.

### 4.3. Biến template không phải kho bí mật

Tham chiếu biến chỉ là một cơ chế lấy giá trị theo quy tắc. Nó không tự cung cấp lưu trữ, phân quyền, thay khóa hoặc bảo vệ đầu ra.

Đối với bí mật, chọn cơ chế được hỗ trợ và phù hợp tổ chức. Kiểm tra output cấu hình trước khi chia sẻ.

## 5. Ví dụ Kubernetes với annotations v2

### 5.1. Bối cảnh

Deployment hiện có một container tên learning-api, cung cấp endpoint:

```text
http://<POD_IP>:8080/health
```

Agent trong cluster có thể nhận diện Pod và truy cập endpoint theo chính sách mạng. HTTP Check có trong bản Agent được dùng.

Ví dụ dưới dùng annotations v2, được tài liệu mô tả cho Agent 7.36 trở lên. Với Pod do Deployment tạo, annotation đặt tại spec.template.metadata. [Kubernetes and Integrations](https://docs.datadoghq.com/containers/kubernetes/integrations/)

### 5.2. Phần cấu hình ghép vào Deployment hiện có

```yaml
spec:
  template:
    metadata:
      labels:
        tags.datadoghq.com/env: staging
        tags.datadoghq.com/service: learning-api
        tags.datadoghq.com/version: "2026.11.29.1"
      annotations:
        ad.datadoghq.com/learning-api.checks: |
          {
            "http_check": {
              "init_config": {},
              "instances": [
                {
                  "name": "learning-api-health",
                  "url": "http://%%host%%:8080/health",
                  "timeout": 3,
                  "http_response_status_code": 200,
                  "collect_response_time": true,
                  "tags": ["probe:learning-api-ad"]
                }
              ]
            }
          }
```

Đây là đoạn cấu hình để ghép, không phải manifest Deployment đầy đủ. Nó không khai báo image, selector, container spec hoặc cài Agent.

Khóa learning-api.checks phải khớp tên thực trong spec.containers[].name. Các lựa chọn của http_check cần phù hợp integration đang cài. [HTTP Check Configuration Example](https://github.com/DataDog/integrations-core/blob/master/http_check/datadog_checks/http_check/data/conf.yaml.example)

### 5.3. Vai trò của từng phần

- Labels mô tả danh tính workload.
- Annotation chọn container và cung cấp template check.
- http_check là tên integration.
- instances mô tả nguồn cần kiểm tra.
- %%host%% được thay theo container đã ghép.
- probe là tag riêng để truy vấn ví dụ này.

Labels không tự cài thư viện APM. Annotation checks cũng không tự bật mọi nguồn logs.

### 5.4. Workload nhiều container

Một Pod có thể chứa ứng dụng và sidecar. Cần xác định template thuộc container nào, cổng nào và ngữ cảnh nào.

Không lấy tên Deployment thay container name trong khóa annotation chỉ vì hai tên thường giống nhau trong một ví dụ đơn giản.

Khi các container cần danh tính khác nhau, dùng cách gắn metadata theo container mà nền tảng và cấu hình Datadog hỗ trợ.

## 6. Đối chiếu với Docker

Trong Docker, cấu hình có thể đặt dưới label com.datadoghq.ad.checks cho Agent hỗ trợ định dạng tương ứng. Docker Compose đặt labels trên service container cần quan sát. [Docker and Integrations](https://docs.datadoghq.com/containers/docker/integrations/)

Ví dụ phần khai báo container:

```yaml
services:
  learning-api:
    image: registry.example/learning-api:2026.11.29.1
    labels:
      com.datadoghq.ad.checks: |
        {
          "http_check": {
            "init_config": {},
            "instances": [
              {
                "name": "learning-api-health",
                "url": "http://%%host%%:8080/health",
                "tags": ["env:staging", "probe:learning-api-ad"]
              }
            ]
          }
        }
```

Image chỉ là ví dụ; đoạn này chưa cung cấp Agent hoặc toàn bộ mạng và danh tính dịch vụ.

Cấu hình phải được gắn vào container ứng dụng. Đặt cùng label lên container Agent không tự làm nó mô tả container learning-api.

Sau khi triển khai, đọc labels thực trên container và cấu hình đã phân giải trong Agent. Đừng chỉ xem tệp Compose ở máy phát triển.

## 7. Logs và checks là hai cấu hình cần phân biệt

Trong Kubernetes, cấu hình log cho container có thể dùng annotation riêng theo dạng:

```yaml
ad.datadoghq.com/learning-api.logs: |
  [{"source":"learning-platform","service":"learning-api"}]
```

Đây là phần metadata minh họa cho tuyến logs, không phải bổ sung bắt buộc cho HTTP Check.

Cần xác định trước:

- Agent đã được bật thu container logs chưa?
- Nguồn là stdout/stderr hay một tệp?
- Container và nguồn nào được chọn?
- Có cấu hình loại trừ không?
- Service và source cuối cùng là gì?

Một annotation logs không tự giúp Agent đọc mọi tệp bên trong container nếu chưa có cơ chế truy cập tệp tương ứng.

Tương tự, kiểm tra http_check thành công không chứng minh dòng log ứng dụng đã được gửi.

## 8. Kiểm chứng tại workload và Agent

### 8.1. Workload thực nhận metadata chưa?

Kiểm tra Pod hoặc container đang chạy:

1. Tên container có khớp khóa template không?
2. Labels và annotations có thực sự tồn tại không?
3. JSON trong annotation có hợp lệ không?
4. Có đang xem Pod cũ chưa nhận rollout không?
5. Cổng và endpoint có phù hợp bản ứng dụng đó không?

Với Deployment, sửa pod template có thể kéo theo thay đổi workload theo cơ chế triển khai. Hãy ghi mốc để đối chiếu dữ liệu mới.

### 8.2. Chọn đúng Agent

Nếu Agent chạy theo node, cần xác định Agent nào đang quan sát Pod liên quan. Một Agent ở node khác có thể không có cùng cấu hình instance.

Lệnh minh họa để đọc trạng thái và cấu hình trong container Agent:

```text
kubectl exec -n <AGENT_NAMESPACE> <AGENT_POD> -c <AGENT_CONTAINER> -- agent status

kubectl exec -n <AGENT_NAMESPACE> <AGENT_POD> -c <AGENT_CONTAINER> -- agent configcheck
```

Thay các placeholder theo môi trường. Không sao chép tên Pod từ một lần triển khai cũ.

Status và configcheck giúp đối chiếu hoạt động cùng cấu hình đã được nạp, phân giải. [Agent Commands](https://docs.datadoghq.com/agent/configuration/agent-commands/)

### 8.3. Kiểm tra kết quả phân giải

Với instance ví dụ, xác nhận:

| Mục | Kỳ vọng |
|---|---|
| Check | http_check |
| Container nguồn | Đúng learning-api đang điều tra |
| URL | Đã có địa chỉ thực, không còn biến chưa phân giải ngoài dự định |
| Cổng | Đúng 8080 theo thiết kế |
| Tags | Đúng môi trường và probe |
| Trạng thái thực thi | Không còn lỗi chặn cấu hình hoặc kết nối |
| Số instance | Phù hợp số đối tượng và mô hình thu |

Không chỉ tìm thấy chữ http_check rồi kết luận mọi replica đã được quan sát.

### 8.4. Chạy check thủ công khi cần

Có thể dùng lệnh check có mục tiêu theo phạm vi được giao. Nhớ rằng một check có thể có nhiều instance và lần thử có thể tạo yêu cầu mạng đến các nguồn đó.

Sau lần thử, vẫn xác nhận Agent theo lịch hoạt động và dữ liệu mới đến Datadog.

## 9. Kiểm chứng dữ liệu ở Datadog

Chọn đúng site, organization và thời gian sau triển khai.

Với HTTP Check, có thể truy vấn thời gian phản hồi:

```text
avg:network.http.response_time{env:staging,probe:learning-api-ad}
```

Metric này có đơn vị giây và được tạo theo cấu hình HTTP Check. [HTTP Check](https://docs.datadoghq.com/integrations/http_check/)

Sau đó:

1. Đối chiếu tag và nguồn thực.
2. Kiểm tra điểm dữ liệu mới.
3. Xác định những replica hoặc vị trí đo có đóng góp.
4. Kiểm tra service check phù hợp nếu mục tiêu là trạng thái endpoint.
5. Xác nhận không có nguồn ngoài dự định cùng dùng probe.

Không tự ép số đường biểu đồ bằng số replica nếu truy vấn đang tổng hợp nhiều instance thành một đường. Cần xem cách nhóm cùng các tag thật có trên dữ liệu.

## 10. Các lỗi thường gặp

| Dấu hiệu | Nguyên nhân cần kiểm tra |
|---|---|
| Không có instance được tạo | Agent không nhận metadata, template không ghép hoặc JSON sai |
| Chỉ một số Pod có check | Khác labels, container name, rollout hoặc Agent quan sát |
| Template còn địa chỉ cũ | Cấu hình tĩnh khác đang có hiệu lực hoặc nguồn cập nhật chưa đúng |
| Có instance nhưng kết nối lỗi | IP sau phân giải, cổng, chính sách mạng, trạng thái ứng dụng |
| localhost trỏ sai | Không gian mạng của Agent khác ứng dụng |
| Không lấy được biến môi trường | Đang giả định biến thuộc container ứng dụng thay vì ngữ cảnh Agent |
| Một nguồn có nhiều check ngoài dự định | Template trùng, default configuration hoặc nhiều cơ chế cùng áp dụng |
| Có metrics nhưng không có logs | Tuyến logs chưa bật hoặc chưa có nguồn phù hợp |
| Logs có service khác | Metadata, payload hoặc cấu hình log mâu thuẫn |
| Container biến mất nhưng dashboard vẫn có đường cũ | Phạm vi lịch sử và cách hiển thị dữ liệu |

Mỗi lỗi cần một lớp kiểm chứng. Không restart toàn cluster để xử lý một annotation sai container name.

## 11. Cấu hình mặc định và nhiều nguồn template

Một số integrations có auto-configuration cho công nghệ phổ biến. Nếu đồng thời có template riêng, cần hiểu quy tắc áp dụng của cách triển khai.

Trước khi bổ sung, ghi:

- Template mặc định nào đang tồn tại?
- Template riêng ghép theo đối tượng nào?
- Có cấu hình qua tệp hoặc nguồn tập trung không?
- Có cơ chế loại trừ nào áp dụng không?
- Cấu hình cuối cùng có bao nhiêu instance?

Không mặc định annotation luôn thay thế mọi nguồn khác theo cùng một quy tắc. Kiểm tra tài liệu về ưu tiên của đúng cơ chế và xác nhận bằng cấu hình đã phân giải.

Khi chuyển từ tệp tĩnh sang metadata workload, cần kế hoạch kết thúc nguồn cũ để tránh đo trùng ngoài dự định.

## 12. Chọn granularity của việc kiểm tra

### 12.1. Theo từng container hoặc Pod

Phù hợp khi cần biết replica cụ thể có đáp ứng không. Địa chỉ được lấy theo đối tượng phát hiện.

### 12.2. Theo Service hoặc endpoint ổn định

Phù hợp khi câu hỏi là đường truy cập qua một địa chỉ chung có hoạt động không. Kết quả không nhất thiết đại diện riêng cho mọi backend.

### 12.3. Theo tài nguyên dùng chung

Cơ sở dữ liệu hoặc dịch vụ dùng chung có thể cần cách lập lịch kiểm tra khác để tránh mỗi node đều thực hiện cùng một phép đo ngoài dự định.

Autodiscovery giúp chọn cấu hình theo đối tượng, nhưng bạn vẫn phải quyết định một phép đo nên chạy bao nhiêu lần và ở đâu.

| Mục tiêu | Điều phải giữ rõ |
|---|---|
| Sức khỏe từng replica | Danh tính từng đối tượng và độ bao phủ |
| Khả năng truy cập từ một vị trí | Vị trí collector và đường mạng |
| Trạng thái dịch vụ chung | Endpoint được đo và giới hạn suy luận |
| Thu metrics nguồn dùng chung | Số collector, quyền và cách tổng hợp |

## 13. Bảo trì cùng vòng đời workload

Khi đổi container name, cổng, endpoint hoặc danh tính dịch vụ, cập nhật phần cấu hình quan sát liên quan.

Quy trình đề xuất:

1. Kiểm tra template ở nguồn trước triển khai.
2. Kiểm tra metadata thực sau triển khai.
3. Kiểm tra cấu hình Agent đã phân giải.
4. Kiểm tra dữ liệu mới cùng ngữ cảnh.
5. Kiểm tra nguồn cũ không còn chạy ngoài ý muốn.

Không chỉ kiểm tra tệp YAML hợp lệ. YAML có thể hợp lệ nhưng annotation đặt sai vị trí hoặc container name không khớp.

Tương tự, JSON hợp lệ không chứng minh endpoint có thể truy cập và thông tin xác thực có quyền phù hợp.

## 14. Bài tập thực hành

### Bối cảnh

Một workload thực hành có container learning-api và health endpoint ở cổng 8080. Bạn được giao cấu hình integration qua metadata.

### Yêu cầu

1. Ghi tên workload, container và phiên bản Agent.
2. Chọn phương thức cấu hình được môi trường hỗ trợ.
3. Khai báo template có biến host và tag probe riêng.
4. Triển khai trong phạm vi được giao.
5. Xác nhận metadata trên đối tượng đang chạy.
6. Chọn đúng Agent và xem cấu hình phân giải.
7. Xác nhận dữ liệu mới ở Datadog.
8. Nếu được phép tạo replica mới, kiểm tra replica đó nhận cấu hình theo thiết kế.
9. Kiểm tra không có nguồn tĩnh trùng ngoài dự định.
10. Ghi trách nhiệm duy trì template khi workload thay đổi.

Không cần triển khai toàn bộ các nền tảng Docker và Kubernetes để hoàn thành bài; chọn môi trường được cấp.

Báo cáo nên ghi template nguồn, đối tượng ghép, URL sau phân giải, số instance, dữ liệu mới và giới hạn quan sát. Loại bỏ thông tin nhạy cảm trước khi chia sẻ output.

## 15. Tự kiểm tra kiến thức

1. Autodiscovery khác một cấu hình ghi cứng IP ở điểm nào?
2. Tên container và tên check có hai vai trò nào?
3. Với Deployment, annotation dành cho Pod đặt ở đâu?
4. Vì sao localhost có thể sai khi Agent ở container khác?
5. Biến env trong template cần được hiểu theo ngữ cảnh nào?
6. Labels Unified Service Tagging có tự cài instrumentation APM không?
7. Cấu hình checks và logs khác nhau ở trách nhiệm nào?
8. Tại sao phải chọn đúng Agent khi kiểm chứng một Pod?
9. Vì sao truy vấn tổng hợp có một đường chưa chứng minh chỉ có một instance?
10. Khi chuyển từ cấu hình tĩnh sang Autodiscovery, cần xử lý nguồn cũ ra sao?

Autodiscovery giúp cấu hình thu thập đi cùng đối tượng động. Độ tin cậy của cơ chế này được chứng minh bằng chuỗi đối chiếu: metadata đúng, template ghép đúng, biến phân giải đúng, check thực thi và telemetry mới xuất hiện ở đích.