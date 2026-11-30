# Quan sát ECS Fargate, Azure Functions và Cloud Run theo hỗ trợ

ECS Fargate, Azure Functions và Cloud Run đều giảm công việc quản lý máy chủ. Tuy nhiên, chúng không có cùng mô hình thực thi, khả năng truy cập hệ thống hay cách cài thành phần quan sát. Một cấu hình Agent dùng được trên máy ảo không thể được sao chép nguyên vẹn sang mọi môi trường serverless.

Trong Datadog, cần phân biệt dữ liệu do cloud integration cung cấp với dữ liệu bên trong ứng dụng. Bạn có thể thấy số request và CPU mà chưa có traces; có logs qua cloud nhưng chưa liên kết được với request; hoặc đã instrument một runtime nhưng chưa hỗ trợ một tính năng bổ sung.

Bài học thuộc phần **Cloud và serverless** của chương trình học Datadog. Mục tiêu là chọn đường quan sát phù hợp với cấu hình thực tế, kiểm chứng dữ liệu nhận được và dùng metrics, logs, traces cùng ngữ cảnh triển khai để điều tra lỗi hoặc độ trễ.

Các ví dụ về hỗ trợ được đối chiếu với tài liệu chính thức tại mốc **29/11/2026**. Trước khi triển khai, hãy kiểm tra lại đúng trang của nền tảng, runtime, phiên bản và Datadog site đang sử dụng.

## 1. Kết quả cần đạt

Sau bài học, bạn có thể:

- Phân biệt task của ECS Fargate, Function App của Azure và service/revision của Cloud Run.
- Tách cloud metrics, container metrics, logs và traces thành các đường dữ liệu có thể nghiệm thu riêng.
- Chọn phương án triển khai Datadog phù hợp với hỗ trợ của nền tảng.
- Tránh áp dụng nhầm hướng dẫn EC2, Kubernetes hoặc máy ảo vào một workload serverless.
- Kiểm tra dữ liệu sau rollout, khi có nhiều phiên bản, khi scale và khi workload ít hoạt động.
- Ghi lại giới hạn quan sát thay vì mặc định mọi tính năng Datadog đều có trên mọi môi trường.

Không cần dựng cả ba nền tảng. Bạn có thể thực hành một nền tảng đang có, sau đó dùng bảng quyết định để đánh giá hai nền tảng còn lại.

## 2. “Có hỗ trợ” phải gắn với một cấu hình cụ thể

Câu “Datadog hỗ trợ Cloud Run” chưa đủ để chọn cách cài. Cần trả lời thêm:

| Thành phần cần xác nhận | Ví dụ câu hỏi |
|---|---|
| Workload | Cloud Run service, job hay function? |
| Runtime | Java, Node.js, Python hay .NET? Phiên bản nào? |
| Môi trường thực thi | OS, kiến trúc CPU, thế hệ thực thi hoặc hosting plan nào? |
| Phương án cài | Agent sidecar, in-container, extension hay compatibility layer? |
| Tín hiệu | Cloud metrics, enhanced metrics, logs, traces hay profiling? |
| Phạm vi phát hành | Tính năng đã khả dụng thông thường hay đang Preview? |
| Phiên bản thành phần | Agent, SDK, image hoặc extension nào đã được kiểm chứng? |
| Datadog site | Tính năng và phương án đó có ở site đích không? |

Một ngôn ngữ được hỗ trợ tracing chưa có nghĩa mọi phiên bản runtime, mọi thư viện hoặc mọi kiểu hosting đều được hỗ trợ. Tương tự, hỗ trợ traces không tự kéo theo hỗ trợ profiling hay một tính năng security.

Trong bản thiết kế, ghi thành một phát biểu có thể kiểm tra:

> Dịch vụ checkout-api chạy Java trên ECS Fargate Linux; đợt triển khai này chọn container metrics, traces và logs qua các đường đã xác định. Các tính năng bổ sung được đánh giá riêng.

Phát biểu này hữu ích hơn việc ghi “bật toàn bộ observability”.

## 3. Hiểu đúng đơn vị vận hành

| Nền tảng | Đơn vị cần nhận diện | Đơn vị thay đổi hoặc thay thế thường gặp | Điểm cần giữ khi điều tra |
|---|---|---|---|
| ECS Fargate | Cluster, ECS service, task và container | Revision task definition, task mới | Task ARN, container và phiên bản ứng dụng |
| Azure Functions | Subscription, Function App và function | Bản triển khai hoặc instance thực thi mới | Function App/resource ID, function và môi trường |
| Cloud Run | Project, service và revision | Revision mới, instance mới | Service, revision và phiên bản ứng dụng |

Không dùng một instance tồn tại ngắn làm đối tượng duy nhất cho dashboard dài hạn. Khi instance thay đổi, bạn vẫn cần xem được hành vi của dịch vụ qua các lần triển khai.

Ngược lại, khi điều tra một lỗi cụ thể, nhóm theo service thôi có thể che mất sự khác biệt giữa task hoặc revision. Cần có khả năng đi từ cấp dịch vụ xuống đơn vị thực thi liên quan.

Ví dụ:

```text
Tổng quan:
  checkout-api / production / phiên bản 2026.11.29

Điều tra:
  task hoặc revision nào xử lý request bị lỗi?
  container hoặc function nào tạo log?
  lỗi xuất hiện trước hay sau rollout?
```

## 4. Ba lớp dữ liệu cần thiết kế riêng

### 4.1. Dữ liệu từ nền tảng cloud

Cloud integration lấy metrics và thông tin tài nguyên mà dịch vụ cloud công bố. Đây là lớp đầu tiên để kiểm tra lưu lượng, trạng thái và tài nguyên theo khả năng của từng dịch vụ.

Kết nối cloud chưa tự chứng minh đã có span bên trong ứng dụng hoặc đã có mọi logs.

### 4.2. Dữ liệu bên trong workload

Agent, Serverless Agent, extension hoặc compatibility layer cùng SDK có thể bổ sung dữ liệu theo phương án được hỗ trợ.

Sơ đồ khái niệm:

```mermaid
flowchart LR
    C[Cloud APIs] --> I[Cloud integration]
    I --> M[Metrics và thông tin tài nguyên]

    A[Ứng dụng có instrumentation] --> R[Thành phần nhận phù hợp nền tảng]
    R --> T[Traces và telemetry ứng dụng]

    A --> L[Nguồn logs]
    L --> F[Đường logs được chọn]
    F --> D[Datadog Log Management]

    M --> O[Điều tra theo dịch vụ và lần triển khai]
    T --> O
    D --> O
```

Tên và vị trí của “thành phần nhận” khác nhau giữa ba nền tảng. Đừng biến sơ đồ khái niệm thành yêu cầu phải chạy một Agent đầy đủ trên mọi nền tảng.

### 4.3. Dữ liệu của một request hoặc tác vụ

Muốn điều tra một request, cần instrumentation tạo span và truyền context qua các điểm được hỗ trợ. Một bộ đếm request trong cloud không thay thế trace.

Với workload bất đồng bộ, cần kiểm tra context qua queue hoặc event trigger. Hai spans có cùng thời gian gần nhau chưa chứng minh chúng thuộc cùng một tác vụ.

## 5. ECS Fargate: quan sát theo task

### 5.1. Mô hình triển khai Agent

Với phương án Agent của ECS Fargate, Agent chạy như container bổ sung trong cùng task definition với ứng dụng. Agent lấy dữ liệu từ task metadata endpoint; endpoint này có phạm vi trong task. Cấu hình Agent dùng `ECS_FARGATE=true`. [Amazon ECS on AWS Fargate](https://docs.datadoghq.com/integrations/ecs_fargate/).

```text
ECS task
├── application container
│   ├── xử lý request
│   └── SDK tạo traces nếu được cài
├── Datadog Agent container
│   ├── lấy container metrics từ metadata của task
│   └── nhận telemetry theo cấu hình
└── log router nếu chọn một phương án cần nó
```

Một Agent trong task A không được xem là đã quan sát mọi task khác của service. Khi service scale, các task mới phải được tạo từ cấu hình có thành phần quan sát tương ứng.

Đừng lấy hướng dẫn Agent daemon trên EC2 rồi áp dụng nguyên trạng vào Fargate. Đơn vị triển khai trong bài này là task và những container cùng task.

### 5.2. Ví dụ phần cấu hình Agent

Đoạn JSON sau chỉ minh họa một phần của container definition, chưa phải task definition đủ để triển khai:

```json
{
  "name": "datadog-agent",
  "environment": [
    { "name": "ECS_FARGATE", "value": "true" },
    { "name": "DD_APM_ENABLED", "value": "true" },
    { "name": "DD_SITE", "value": "<DATADOG_SITE>" }
  ]
}
```

Bạn còn phải chọn image/version phù hợp, cung cấp API key bằng cơ chế secret của môi trường, bố trí CPU/memory và hoàn thiện các thành phần task theo hướng dẫn chính thức.

Việc bật `DD_APM_ENABLED` chỉ chuẩn bị khả năng nhận traces. Ứng dụng vẫn cần SDK và khởi tạo instrumentation đúng runtime.

Với đường APM cùng task được hướng dẫn cho Fargate, tài liệu khuyến nghị không đặt `DD_AGENT_HOST`; mặc định localhost phù hợp với mô hình đó. Không sao chép cơ chế tìm IP EC2 từ một hướng dẫn dành cho ECS trên EC2. [Thu traces trên ECS Fargate](https://docs.datadoghq.com/integrations/ecs_fargate/#trace-collection).

### 5.3. Logs cần một đường riêng

Một lựa chọn là FireLens cùng Fluent Bit làm log router; lựa chọn khác là đưa logs qua CloudWatch Logs rồi chuyển tiếp vào Datadog.

FireLens được AWS hỗ trợ cho Linux trên Fargate; Windows containers không hỗ trợ FireLens. Vì vậy, ví dụ log router cho Fargate Linux không phải cấu hình dùng chung cho mọi OS. [FireLens trong Amazon ECS](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/using_firelens.html).

Trong bài thử, lập bảng:

| Container | Nguồn logs | Đường đi được chọn | Chủ sở hữu |
|---|---|---|---|
| Ứng dụng | stdout/stderr hoặc nguồn đã thiết kế | FireLens hoặc đường CloudWatch | Đội ứng dụng và platform |
| Agent | Logs vận hành của Agent | Theo cấu hình dùng để chẩn đoán | Platform |
| Log router | Logs lỗi chuyển tiếp | Nơi được giữ để điều tra pipeline | Platform |

Không mặc định Agent lấy được logs chỉ vì container metrics đã xuất hiện. Kiểm chứng một log biết trước từ ứng dụng qua đúng đường đã chọn.

Nếu đồng thời có hai tuyến chuyển cùng tập logs, ghi rõ mục đích và điều kiện phân chia. Nếu không, cùng một sự kiện có thể xuất hiện nhiều lần.

### 5.4. Giới hạn và ngân sách tài nguyên

Ngân sách task phải chứa cả ứng dụng lẫn thành phần quan sát. Khi xem mức dùng bộ nhớ, cần phân biệt:

- Bộ nhớ ứng dụng.
- Bộ nhớ Agent hoặc log router.
- Giới hạn container.
- Giới hạn chung của task theo cấu hình.

Không dùng tổng mức sử dụng task để kết luận toàn bộ phần tăng là heap ứng dụng.

Các khả năng như Live Processes hoặc quan sát mạng phải được đánh giá theo Agent, OS và cấu hình riêng. Không kết luận Fargate không thể có mọi dữ liệu tiến trình, nhưng cũng không giả định có đầy đủ quyền của host. Datadog có hướng dẫn mạng riêng cho ECS Fargate với yêu cầu phiên bản và cấu hình tương ứng. [Cloud Network Monitoring Setup](https://docs.datadoghq.com/network_monitoring/cloud_network_monitoring/setup/).

Một giới hạn khác: ECS Fargate không thuộc môi trường được hỗ trợ bởi Single Step Instrumentation trong bảng tương thích hiện hành. Điều đó không có nghĩa APM trên Fargate không được hỗ trợ; bạn phải chọn phương án instrumentation phù hợp. [Single Step Instrumentation Compatibility](https://docs.datadoghq.com/tracing/trace_collection/single-step-apm/compatibility/).

### 5.5. Nghiệm thu Fargate

Một bài thử có thể thực hiện theo trình tự:

1. Xác nhận task thực tế đang dùng revision task definition mới.
2. Xác nhận các container quan sát đã khởi động và không liên tục thoát.
3. Tìm container metrics của đúng task.
4. Gửi request có mã nhận diện.
5. Tìm trace và log của request theo phạm vi đã chọn.
6. Kiểm tra task mới tạo sau rollout cũng có dữ liệu.
7. Kiểm tra CPU/memory của các thành phần bổ sung.

Nếu chỉ kiểm tra task cũ còn chạy, bạn có thể bỏ sót lỗi ở revision vừa triển khai.

## 6. Azure Functions: chọn phương án theo runtime, OS và plan

### 6.1. Không đồng nhất Function App với máy ảo

Function App là nơi quản lý và triển khai các function. Việc bạn có quyền cấu hình Function App không có nghĩa có thể cài một host Agent như trên máy chủ tự quản.

Bắt đầu bằng bản kê:

```text
Subscription:
Resource group:
Function App:
Runtime và phiên bản:
OS:
Hosting plan:
Mô hình worker nếu có:
Trigger được dùng:
Phương án instrumentation:
Phiên bản SDK hoặc thành phần bổ sung:
```

Trigger là thông tin quan trọng. Một HTTP function, queue-triggered function và timer function có cách tạo hoạt động kiểm chứng khác nhau.

### 6.2. Đường cài đặt hiện hành

Tài liệu Azure Functions của Datadog liệt kê .NET, Node.js, Python, Java; Windows/Linux và các plan Dedicated, Premium, Consumption, Flex Consumption. Cần chọn tổ hợp thực tế được nền tảng và hướng dẫn runtime hỗ trợ, không suy ra mọi tổ hợp đều hợp lệ.

Phương án được khuyến nghị là .NET APM Extension cho .NET Windows trên Dedicated/App Service hoặc Premium; các cấu hình khác theo hướng dẫn Serverless Compatibility Layer cùng SDK. Hướng dẫn còn nêu `DD_AZURE_RESOURCE_GROUP` cho Flex Consumption và không đặt `DD_AGENT_HOST`, `DD_TRACE_AGENT_URL` trong phương án serverless này. [Install Serverless Monitoring for Azure Functions](https://docs.datadoghq.com/serverless/azure_functions/).

Bảng quyết định của nhóm có thể là:

| Cấu hình đã xác nhận | Việc cần làm |
|---|---|
| .NET Windows, Dedicated hoặc Premium | Đọc nhánh extension dành cho cấu hình đó |
| Node.js, Python hoặc Java | Đọc đúng nhánh compatibility layer và SDK |
| .NET với cấu hình khác | Kiểm tra nhánh cài đặt phù hợp mô hình ứng dụng |
| Flex Consumption | Xác nhận các tham số riêng cho plan |
| Runtime/phiên bản chưa được xác nhận | Giữ trạng thái “chưa chứng minh hỗ trợ” cho tính năng đó |

Không dùng tên plan gần giống nhau để thay thế bằng chứng. Ghi đúng tên và ID môi trường trong hồ sơ triển khai.

### 6.3. Phân biệt metrics của integration và telemetry ứng dụng

Azure Functions integration cung cấp những metrics được liệt kê cho dịch vụ, ví dụ `azure.functions.function_execution_count` và `azure.functions.requests`. Chúng có ý nghĩa khác nhau; không mặc định số HTTP requests phải bằng số lần function thực thi ở mọi loại trigger. [Azure Functions integration](https://docs.datadoghq.com/integrations/azure-functions/).

Bạn cần hai nhóm bằng chứng:

- Dữ liệu nền tảng: tìm đúng Function App và metric có tại nguồn.
- Dữ liệu ứng dụng: tìm trace của invocation kiểm chứng sau khi instrumentation được triển khai.

Nếu metrics có nhưng traces không có, các giả thuyết có thể là SDK chưa được load, startup chưa đúng, ứng dụng chưa được gọi, egress gặp lỗi hoặc dữ liệu bị tìm sai phạm vi. Chưa nên kết luận cloud integration hỏng.

### 6.4. Kiểm tra thời điểm khởi tạo

Instrumentation thường phải được khởi tạo trước phần ứng dụng mà nó cần theo dõi. Cấu hình startup, worker và package có thể khác theo runtime.

Trong biên bản kiểm tra, ghi:

1. Thành phần instrumentation được đưa vào artifact triển khai bằng cách nào.
2. Nó được khởi tạo ở đâu trong startup.
3. Phiên bản đã được chọn.
4. Các cấu hình site và service được lấy từ đâu.
5. Function App đã nhận bản triển khai mới chưa.

Không chỉ kiểm tra source code có tên package. Một dependency có trong repository nhưng không có trong artifact thực tế chưa chứng minh instrumentation đang chạy.

Với .NET, cũng không xem mọi function đều dùng cùng mô hình startup. Hướng dẫn cho worker hoặc mô hình thực thi khác cần được đối chiếu trước khi sao chép đoạn khởi tạo.

### 6.5. Logs và invocation bất đồng bộ

Chọn đường logs phù hợp với môi trường Azure đang sử dụng và kiểm tra riêng. Việc cài một thành phần phục vụ tracing không tự chứng minh mọi nguồn logs của Function App đã được chuyển đến Datadog.

Với queue trigger, bài kiểm tra nên có:

- Một message thử có mã nhận diện không nhạy cảm.
- Bằng chứng message được nhận bởi function.
- Log của lần xử lý.
- Trace hoặc span theo phạm vi được instrumentation hỗ trợ.
- Kết quả xử lý và thông tin retry nếu có.

Nếu một message được xử lý lại, số invocation có thể lớn hơn số message nghiệp vụ duy nhất. Không gọi mọi chênh lệch như vậy là thu thập trùng; cần xem cơ chế retry và ngữ nghĩa đang đếm.

## 7. Cloud Run: phân biệt service, job và function

### 7.1. Chọn đúng loại workload trước

Datadog có các hướng dẫn riêng cho Cloud Run containers, jobs và functions. Serverless Monitoring cho Cloud Run Jobs đang ở Preview tại mốc tra cứu; không xem đó là mức hỗ trợ giống mọi Cloud Run service. [Google Cloud Run trong Datadog](https://docs.datadoghq.com/serverless/google_cloud_run/), [Cloud Run Jobs](https://docs.datadoghq.com/serverless/google_cloud_run/jobs/).

Bài thực hành chính ở đây chọn một **Cloud Run service chạy container**. Nếu môi trường của bạn là job hoặc function, dùng đúng nhánh tài liệu và ghi riêng các yêu cầu còn phải kiểm chứng.

Sự khác biệt có ý nghĩa vận hành:

| Workload | Mẫu hoạt động cần kiểm tra |
|---|---|
| Service HTTP | Request, response, concurrency và revision nhận traffic |
| Job | Execution, task, kết quả hoàn tất và retry |
| Function | Trigger, invocation và dependency của function |

Một job chạy thành công không cần xuất hiện như một service HTTP nhận request đều đặn. Health check hoặc monitor phải dựa trên mẫu hoạt động của workload.

### 7.2. Hai phương án instrumentation cho container

Cloud Run containers có hai hướng thủ công được mô tả:

- **In-container:** thành phần Datadog bao quanh tiến trình ứng dụng trong cùng container.
- **Sidecar:** thành phần Datadog chạy trong container riêng cùng service.

In-container có đường stdout/stderr trực tiếp; sidecar có thêm yêu cầu cho đường logs và tài nguyên riêng. Chọn theo cấu trúc workload, yêu cầu tách biệt và mức overhead có thể chấp nhận. [Choosing an Instrumentation Method for Containers](https://docs.datadoghq.com/serverless/google_cloud_run/containers/).

Hai phương án không chỉ khác nhau ở vị trí image. Chúng còn ảnh hưởng startup, việc đọc logs, cách cấp tài nguyên và cách kiểm tra khi một thành phần khởi động lỗi.

Không cài đồng thời cả hai phương án cho cùng ứng dụng chỉ để “chắc chắn có dữ liệu”. Hãy chọn một kiến trúc, kiểm chứng rồi mở rộng khi có lý do cụ thể.

### 7.3. Ví dụ Java với in-container

Giả sử image đã có ứng dụng Java tại `/app/app.jar` và Datadog Java agent tại `/app/dd-java-agent.jar`. Một đoạn Dockerfile minh họa cách bao quanh tiến trình là:

```dockerfile
COPY --from=datadog/serverless-init:<PINNED_TAG>      /datadog-init /app/datadog-init

ENV JAVA_TOOL_OPTIONS="-javaagent:/app/dd-java-agent.jar"

ENTRYPOINT ["/app/datadog-init"]
CMD ["java", "-jar", "/app/app.jar"]
```

Đây là đoạn ghép vào Dockerfile đã hoàn thiện. Cần thay `<PINNED_TAG>`, chuẩn bị artifact và chọn base image, quyền file cùng cấu hình runtime phù hợp.

Điểm cốt lõi là `serverless-init` chạy ở mức bao quanh lệnh ứng dụng; Java agent vẫn phải được load. Với đường logs in-container, hướng dẫn dùng `DD_LOGS_ENABLED=true` để đọc stdout/stderr. [Java Cloud Run In-Container Instrumentation](https://docs.datadoghq.com/serverless/google_cloud_run/containers/in_container/java/).

Không ghi API key vào Dockerfile hoặc image. Cung cấp credential qua cơ chế runtime/secret phù hợp và xác nhận site đích.

Nếu ứng dụng đã có entrypoint riêng, xem xét toàn bộ chuỗi lệnh trước khi sửa. Một thay đổi bỏ qua script startup có thể làm ứng dụng không còn nhận đúng tham số hoặc xử lý vòng đời như trước.

### 7.4. Ví dụ Java với sidecar

Với sidecar, ứng dụng vẫn cần instrumentation. Đường logs trực tiếp dùng volume dùng chung và file mà logging library ghi vào; sidecar đọc đường đó qua `DD_SERVERLESS_LOG_PATH`. Cần thống nhất các giá trị service/env/version và cấu hình theo đúng container. [Java Cloud Run Sidecar Instrumentation](https://docs.datadoghq.com/serverless/google_cloud_run/containers/sidecar/java/).

Sơ đồ:

```text
Cloud Run instance
├── application container
│   ├── Datadog Java agent
│   ├── xử lý HTTP request
│   └── ghi log JSON vào /shared-volume/logs/app.log
└── serverless-init sidecar
    ├── nhận telemetry theo cấu hình
    └── đọc log từ volume dùng chung
```

Kiểm tra từng phần:

| Điểm | Bằng chứng mong đợi |
|---|---|
| Volume | Cả hai container mount đúng volume tại đường đã chọn |
| Ứng dụng | Logging library thực sự ghi file |
| Sidecar | Đường đọc khớp file hoặc mẫu file |
| Startup | Thành phần quan sát đủ sẵn sàng theo cấu hình triển khai |
| Cổng ứng dụng | Vẫn khớp cấu hình service |
| Egress | Dữ liệu đến đúng site với credential hợp lệ |

Chỉ mount volume không làm stdout tự trở thành file logs. Một log xuất hiện trong console của ứng dụng chưa chứng minh sidecar đang đọc được nó.

Cũng không mặc định lỗi chưa được logging library ghi lại sẽ tự có trong file dùng chung. Đường xử lý exception và stderr phải được kiểm tra theo thiết kế logs.

### 7.5. Revision và phân phối traffic

Khi có revision mới, ghi lại:

- Revision nào có instrumentation mới.
- Revision nào đang nhận traffic.
- Tỷ lệ traffic hoặc điều kiện request được dùng trong phép thử.
- Phiên bản ứng dụng được gắn trên telemetry.
- Thời gian rollout và cửa sổ kiểm tra.

Nếu request thử vẫn đến revision cũ, kết quả không phản ánh cấu hình mới. Nếu dashboard nhóm cả revision cũ và mới, mức trung bình có thể che đi lỗi chỉ xảy ra trên một revision.

Không dùng nhãn `version` tùy ý khác nhau giữa ứng dụng và thành phần quan sát. Giá trị version phải liên hệ được với artifact hoặc lần phát hành mà đội vận hành đang đánh giá.

## 8. Bảng so sánh để chọn đường quan sát

| Nội dung | ECS Fargate | Azure Functions | Cloud Run container service |
|---|---|---|---|
| Đơn vị triển khai cần kiểm tra | Task definition và task thực tế | Function App và artifact/runtime thực tế | Service và revision thực tế |
| Điểm bắt đầu với dữ liệu cloud | AWS integration theo phạm vi | Azure integration theo phạm vi | Google Cloud integration theo phạm vi |
| Một phương án dữ liệu bên trong workload | Agent container cùng task và SDK | Extension hoặc compatibility layer cùng SDK theo cấu hình | In-container hoặc sidecar và instrumentation |
| Logs cần kiểm chứng | Log driver/router hoặc tuyến cloud đã chọn | Tuyến logs phù hợp môi trường | Tuyến cloud hoặc direct logs theo phương án đã chọn |
| Rủi ro khi scale/rollout | Task mới thiếu cấu hình quan sát | Artifact hoặc instance mới không load đúng instrumentation | Revision mới hoặc sidecar không khớp cấu hình |
| Đối tượng giữ để điều tra | Task ARN/container/version | Resource ID/function/version | Service/revision/version |
| Tính năng bổ sung | Xác nhận riêng theo Agent, OS và phiên bản | Xác nhận riêng theo runtime, OS, plan | Xác nhận riêng theo workload và runtime |

Bảng là công cụ lựa chọn, không phải bảng cam kết mọi tính năng. Trước triển khai, chuyển từng ô được chọn thành cấu hình cụ thể và bằng chứng hỗ trợ.

## 9. Thống nhất danh tính nhưng giữ định danh nguồn

Một ứng dụng có thể được triển khai trên nhiều nền tảng, nhưng mỗi đơn vị triển khai vẫn cần tên dịch vụ có ý nghĩa.

Ví dụ:

```text
DD_ENV=staging
DD_SERVICE=checkout-api
DD_VERSION=2026.11.29.1
```

Đây là các giá trị minh họa. Thống nhất cách đặt tên giữa ứng dụng, thành phần quan sát và các labels/tags cloud phù hợp.

Đồng thời giữ định danh nguồn:

- ECS task ARN và thông tin service/container.
- Azure resource ID và Function App/function.
- Google Cloud project, Cloud Run service và revision.

Không thay toàn bộ định danh nguồn bằng một tag `service:checkout`. Khi cần tìm một lần thực thi lỗi, bạn vẫn phải biết task, function hoặc revision nào liên quan.

Một bảng ánh xạ giúp tránh nhầm:

| Ý nghĩa | Giá trị chung của tổ chức | Định danh nguồn vẫn giữ |
|---|---|---|
| Môi trường | staging hoặc production | Account/subscription/project thực |
| Đơn vị ứng dụng | checkout-api | ECS service, Function App hoặc Cloud Run service |
| Lần phát hành | 2026.11.29.1 | Task revision, artifact hoặc Cloud Run revision |
| Chủ sở hữu | payments | Thông tin đội quản lý triển khai |

Đừng suy luận việc tag đã có trên metric cloud sẽ tự làm span và log có cùng giá trị. Kiểm tra từng tín hiệu sau rollout.

## 10. Kiểm chứng bằng một luồng hoạt động biết trước

### 10.1. Chuẩn bị phép thử

Chọn môi trường thực hành và một endpoint hoặc trigger không tạo tác động nghiệp vụ ngoài dự kiến.

Ghi:

```text
Mã phép thử:
Nền tảng:
Tài nguyên:
Phiên bản triển khai:
Thời gian bắt đầu:
Loại trigger:
Kết quả mong đợi:
Cloud metric được chọn:
Log kiểm chứng:
Trace hoặc span mong đợi:
```

Một mã như `serverlessprobe20261129a` có thể xuất hiện trong log của request thử. Không dùng credential hay nội dung người dùng làm mã kiểm chứng.

### 10.2. Kiểm tra từng đường riêng

| Đường | Câu hỏi nghiệm thu |
|---|---|
| Cloud metrics | Có điểm dữ liệu của đúng tài nguyên trong cửa sổ phù hợp không? |
| Container/enhanced metrics | Có loại dữ liệu được chọn từ thành phần đã triển khai không? |
| Traces | Có trace của hoạt động thử với service/env/version đúng không? |
| Logs | Có log kiểm chứng từ đúng nguồn và lần triển khai không? |
| Liên kết | Có thể đi từ log hoặc trace về cùng hoạt động và tài nguyên không? |
| Sức khỏe thành phần quan sát | Agent/extension/sidecar có lỗi hoặc thiếu tài nguyên không? |

Cloud metrics có độ trễ và chu kỳ công bố riêng. Không yêu cầu mọi đường xuất hiện đồng thời hoặc có cùng số điểm.

### 10.3. Không chỉ thử một request ấm

Một request sau khi instance đã ổn định chỉ kiểm tra được một phần hành vi. Trong phạm vi môi trường cho phép, cân nhắc các kịch bản:

- Hoạt động đầu tiên sau triển khai.
- Hoạt động khi instance đã ổn định.
- Tạo thêm task hoặc instance.
- Chuyển traffic sang phiên bản mới.
- Một hoạt động lỗi đã được kiểm soát.
- Tác vụ bất đồng bộ có retry.
- Workload ít hoạt động hoặc có khoảng không có request.

Không bắt buộc gây scale về zero hoặc phá workload production để tạo mẫu. Chọn cách thử phù hợp với môi trường và ghi rõ kịch bản nào chưa kiểm chứng.

### 10.4. Phân biệt số đo của các lớp

Thời gian phản hồi mà người gọi thấy có thể bao gồm các phần ngoài thời gian handler hoặc span ứng dụng. Các nguồn cũng có thể tổng hợp khác nhau.

Nếu số latency không khớp, kiểm tra:

1. Cùng request hoặc cùng tập request chưa?
2. Cùng cửa sổ thời gian và timezone chưa?
3. Cùng đơn vị và loại thống kê chưa?
4. Metric của nền tảng đang đo đoạn nào?
5. Trace có những span nào và còn phần chưa được instrument không?
6. Có sampling hoặc bộ lọc làm thay đổi tập dữ liệu không?

Không lấy chênh lệch giữa hai biểu đồ làm bằng chứng instrumentation sai trước khi hiểu ý nghĩa của chúng.

## 11. Điều tra cold start, concurrency và tài nguyên

### 11.1. Cold start là một giả thuyết cần bằng chứng

Khi request đầu tiên chậm, có nhiều khả năng:

- Khởi tạo runtime hoặc ứng dụng.
- Load dependency.
- Thiết lập kết nối đầu tiên.
- Thành phần quan sát chưa sẵn sàng.
- Dependency bên ngoài chậm.
- Request đến một phiên bản hoặc instance khác.

So sánh request đầu tiên và request sau đó trên cùng phạm vi có thể giúp đặt giả thuyết. Tuy nhiên, không gọi mọi request đầu tiên chậm là cold start nếu chưa có tín hiệu hoặc bằng chứng phù hợp.

Nếu nền tảng hoặc phương án được chọn cung cấp dữ liệu khởi tạo, hãy dùng đúng metric/span được tài liệu mô tả. Không tự đặt một tên metric rồi giả định Datadog luôn có nó.

### 11.2. Concurrency thay đổi cách đọc CPU và latency

Một instance có thể xử lý nhiều hoạt động, tùy nền tảng và cấu hình. CPU tăng cùng latency không tự chứng minh cần tăng CPU; có thể do concurrency, queue nội bộ hoặc dependency.

Trong bài thử, ghi thêm:

| Thông tin | Mục đích |
|---|---|
| Lưu lượng hoặc số tác vụ | Biết tải thực tế |
| Concurrency hoặc cấu hình tương ứng | Hiểu mức hoạt động đồng thời |
| Số task/instance | Phân biệt thiếu năng lực với scale đang diễn ra |
| Lỗi và retry | Phát hiện tải phát sinh do xử lý lại |
| CPU/memory của thành phần quan sát | Phân biệt overhead với tài nguyên ứng dụng |

Không cộng lặp một giới hạn task trên mọi container rồi coi đó là tổng năng lực hệ thống.

### 11.3. Thời gian sống ngắn ảnh hưởng việc gửi telemetry

Workload có thể kết thúc hoặc bị thay thế trước khi bạn xem trang điều tra. Vì vậy, cần kiểm tra việc gửi dữ liệu trong những lần thực thi ngắn và khi dừng theo vòng đời bình thường.

Không giả định buffer sẽ luôn kịp flush khi tiến trình bị kết thúc đột ngột. Chọn thành phần hỗ trợ đúng môi trường và kiểm chứng trong những kịch bản mà workload thực tế gặp.

Một vòng lặp chạy nền tự viết để gửi telemetry cũng cần phù hợp với mô hình cấp CPU và vòng đời của nền tảng. Đừng suy ra “process chưa thoát” có nghĩa mọi tác vụ nền luôn được chạy như trên máy ảo.

## 12. Kiểm soát overhead và chi phí

Mỗi thành phần bổ sung có thể dùng CPU, memory, network hoặc làm tăng thời gian khởi tạo. Chi phí không chỉ nằm ở Datadog mà còn ở tài nguyên cloud chạy Agent, sidecar, logs pipeline và lượng dữ liệu được tạo.

So sánh trước và sau trên tải tương đương:

| Nhóm | Điều cần đo |
|---|---|
| Ứng dụng | Latency, lỗi, throughput và tài nguyên |
| Khởi tạo | Thời gian sẵn sàng và request đầu tiên |
| Quan sát | Lỗi gửi, mất dữ liệu, lượng logs/traces |
| Scale | Số task/instance và hành vi khi có thành phần bổ sung |
| Chi phí | Sử dụng cloud và Datadog theo dữ liệu thực tế |

Không cấp sidecar một giá trị CPU/memory từ ví dụ rồi coi đó là cấu hình tối ưu cho mọi workload. Giá trị quá thấp có thể tạo thiếu dữ liệu hoặc ảnh hưởng vận hành; giá trị quá cao tạo phần tài nguyên không cần thiết.

Tương tự, đừng bật debug logs lâu dài trên mọi task hoặc instance chỉ để kiểm tra một lỗi startup. Gắn thời gian thử, phạm vi và điều kiện trở về cấu hình vận hành thông thường.

Đối với tracing, thống nhất một phương án instrumentation chính trong mỗi tiến trình. Nếu ứng dụng đã có SDK khác, đánh giá cách chuyển đổi hoặc tích hợp được hỗ trợ trước khi thêm một SDK thứ hai.

## 13. Chẩn đoán khi dữ liệu không xuất hiện

| Hiện tượng | Kiểm tra đầu tiên |
|---|---|
| Có cloud metrics nhưng không có traces | Instrumentation có trong artifact và đã load chưa? |
| Có traces nhưng không có logs | Đường logs, log driver, file hoặc forwarder có hoạt động không? |
| Chỉ task cũ có dữ liệu | Revision task definition mới có thành phần quan sát không? |
| Function App chạy nhưng không có span | Phương án có đúng runtime/OS/plan và startup thực tế không? |
| Cloud Run sidecar có logs riêng nhưng thiếu logs ứng dụng | Ứng dụng có ghi đúng file trên volume dùng chung không? |
| Có dữ liệu của revision khác | Traffic thử đang đến revision nào? |
| Service bị tách thành nhiều tên | Giá trị service/env/version có nhất quán không? |
| Dữ liệu mất khi workload rất ngắn | Kiểm tra vòng đời, startup, gửi dữ liệu và lỗi kết thúc |
| Tài nguyên tăng sau thêm Agent/sidecar | Phân biệt giới hạn và sử dụng của ứng dụng với thành phần bổ sung |
| Cùng request có dữ liệu lặp | Kiểm tra nhiều SDK, nhiều đường logs hoặc gửi lại |

Thứ tự xử lý nên là:

1. Xác định đúng workload và lần triển khai đang chạy.
2. Kiểm tra bằng chứng hỗ trợ của cấu hình.
3. Kiểm tra thành phần được cài và trạng thái startup.
4. Xác nhận đã có hoạt động nguồn.
5. Kiểm tra đường dữ liệu và site đích.
6. Kiểm tra bộ lọc truy vấn, thời gian và tag.
7. Đối chiếu với một mẫu kiểm chứng cụ thể.

Đừng mở thêm một phương án thu khác ngay khi đường đầu chưa được chẩn đoán. Điều đó có thể tạo dữ liệu trùng mà vẫn không làm rõ nguyên nhân.

## 14. Tình huống tổng hợp: cùng một ứng dụng, ba cách triển khai

Giả sử đội payments có ba thành phần:

- API chạy trên ECS Fargate.
- Function Azure xử lý thông báo.
- Cloud Run service tạo báo cáo theo request.

Nhóm muốn phát hiện lỗi và điều tra các tương tác giữa chúng.

### 14.1. Chọn phạm vi quan sát

| Thành phần | Quyết định ban đầu |
|---|---|
| API Fargate | Agent cùng task, SDK ứng dụng và một đường logs được chọn |
| Azure Function | Xác nhận runtime/OS/plan rồi chọn extension hoặc compatibility layer |
| Cloud Run service | Chọn in-container hoặc sidecar; kiểm tra revision nhận traffic |
| Cả ba | Cloud integration, service/env/version và định danh nguồn phù hợp |

Không dùng chung một task definition, một extension hay một Dockerfile như thể ba nền tảng có cùng mô hình.

### 14.2. Thực hiện một luồng kiểm chứng

Nhóm gửi một request thử và kiểm tra dữ liệu tại từng thành phần:

1. Request vào API có trace và log.
2. Hoạt động được gửi sang bước bất đồng bộ có thông tin nhận diện phù hợp.
3. Azure Function có bằng chứng xử lý cùng hoạt động.
4. Request đến Cloud Run được xác định đúng revision.
5. Các dependency span được xem theo phạm vi đã instrument.

Nếu trace bị đứt ở bước bất đồng bộ, cần kiểm tra propagation, trigger và hỗ trợ thư viện. Việc ba service cùng xuất hiện trong Datadog chưa chứng minh chúng đã nối thành một trace.

### 14.3. Tìm nguyên nhân sau một rollout

Sau khi rollout Cloud Run, latency tăng nhưng API Fargate không tăng CPU.

Nhóm kiểm tra revision và phát hiện chỉ một revision mới có lỗi dependency. Logs của revision đó giúp xác định cấu hình sai; traces thể hiện phần thời gian dành cho dependency.

Kết luận được xây dựng từ định danh phiên bản và bằng chứng ứng dụng, không chỉ từ một biểu đồ tổng hợp cho cả ba nền tảng.

## 15. Bài thực hành và tiêu chí hoàn thành

### Nhiệm vụ

Chọn một nền tảng và hoàn thành hồ sơ sau:

```text
Nền tảng và loại workload:
Định danh tài nguyên:
Runtime/OS/plan hoặc execution configuration:
Datadog site:
Phương án instrumentation:
Phiên bản Agent/SDK/image/extension:
Đường metrics:
Đường logs:
Đường traces:
Service/env/version:
Tính năng đang Preview hoặc chưa xác nhận:
Kịch bản kiểm chứng:
Kết quả và giới hạn:
Chủ sở hữu:
```

Thực hiện:

1. Xác định một câu hỏi vận hành.
2. Đối chiếu hỗ trợ theo cấu hình thực tế.
3. Chọn một phương án instrumentation chính.
4. Chuẩn bị credential, egress và tài nguyên phù hợp.
5. Triển khai trong phạm vi thực hành được phép.
6. Kiểm tra workload thực tế đã nhận cấu hình mới.
7. Tạo một hoạt động có mã nhận diện.
8. Đối chiếu metrics, logs và traces theo từng đường.
9. Kiểm tra một kịch bản rollout hoặc scale phù hợp.
10. Ghi overhead, tín hiệu chưa có và bước tiếp theo.

Nếu chưa có môi trường, hoàn thành hồ sơ thiết kế và đánh dấu các kết quả “chưa kiểm chứng”. Không ghi “đã hỗ trợ trong hệ thống” chỉ vì đã tìm thấy tên nền tảng trong tài liệu.

### Tiêu chí hoàn thành

Bài thực hành đạt yêu cầu khi:

- Loại workload, runtime và cấu hình hosting được ghi rõ.
- Phương án cài đặt có tài liệu hỗ trợ đúng phạm vi.
- Có bằng chứng cấu hình đã vào task, Function App hoặc revision thực tế.
- Từng tín hiệu được kiểm chứng độc lập.
- Có thể gắn dữ liệu với đúng phiên bản và đơn vị thực thi.
- Không nhầm cloud metrics với instrumentation ứng dụng.
- Đã xem xét rollout, vòng đời ngắn và tài nguyên của thành phần quan sát.
- Giới hạn, Preview và phần chưa kiểm chứng được ghi trung thực.

Kết quả là một thiết kế quan sát có thể vận hành trên nền tảng đã chọn: dữ liệu đủ để điều tra, nguồn rõ ràng và mức hỗ trợ được xác nhận theo cấu hình thực tế.
