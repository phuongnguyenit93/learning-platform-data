# Phân biệt cloud API integration với Agent trên máy chủ

## 1. Mục tiêu học tập

Một máy chủ cloud có thể xuất hiện trong Datadog nhờ cloud integration dù chưa cài Datadog Agent. Điều đó không có nghĩa đã nhìn thấy mọi process, filesystem hoặc trạng thái bên trong hệ điều hành. Ngược lại, Agent hoạt động trên một VM không tự cung cấp đầy đủ inventory, tags và metrics của mọi dịch vụ cloud trong tài khoản.

Cloud API integration và Agent bổ sung hai góc nhìn. Chọn cách thu cần bắt đầu từ câu hỏi: dữ liệu nào do provider cung cấp, dữ liệu nào cần quan sát trong guest OS hoặc ứng dụng, và mỗi đường có độ trễ cùng quyền gì?

Sau bài này, bạn có thể:

- Mô tả phạm vi cloud account/subscription/project so với host/process.
- Phân biệt nguồn tạo metric với đường API, stream hoặc Agent chuyển dữ liệu.
- Chọn cách thu cho VM, managed service, container và serverless.
- Đọc khác biệt độ phân giải, aggregation và độ trễ mà không kết luận vội dữ liệu sai.
- Liên kết cloud resource identity với host và service tags.
- Kiểm chứng coverage, tránh thu trùng và chẩn đoán riêng từng đường.

Các ví dụ dùng AWS, Azure và Google Cloud để minh họa mô hình. Tập metrics, permissions, cadence và tính năng phải được xác nhận theo từng integration, dịch vụ và cấu hình thực tế.

## 2. Hai đường quan sát

```mermaid
flowchart TD
    RES[VM và dịch vụ cloud] --> PM[Provider monitoring và resource APIs]
    PM --> CI[Cloud integration hoặc đường stream được cấu hình]
    CI --> DD[Datadog]
    OS[Guest OS process container ứng dụng] --> AG[Datadog Agent và integrations được bật]
    AG --> DD
    APP[Application instrumentation] -->|Theo kiến trúc APM| AG
```

Cloud integration dùng cơ chế truy cập dịch vụ monitoring/resource của provider theo quyền đã cấp. Agent chạy trong phạm vi hệ điều hành hoặc môi trường triển khai được hỗ trợ, đọc nguồn cục bộ hay endpoints của integrations.

Datadog phân biệt integrations dựa trên Agent, cơ chế authentication/crawler và thư viện ứng dụng. [Introduction to Integrations](https://docs.datadoghq.com/getting_started/integrations/).

Sơ đồ chưa bao gồm mọi đường logs hoặc serverless. Không nên hiểu cloud integration là một tunnel tự động đọc mọi file trong VM, hoặc Agent là một bản sao toàn bộ cloud control plane.

## 3. Bảng so sánh phạm vi

| Tiêu chí | Cloud API integration | Agent trên máy chủ |
|---|---|---|
| Nơi truy cập chính | API/resource monitoring của provider theo cấu hình | Guest OS cùng nguồn integrations được cấp |
| Phạm vi quản lý | Account, subscription, project, region, resource types | Các hosts hoặc workload được triển khai Agent |
| Dữ liệu điển hình | Provider metrics, resource metadata/tags và dữ liệu dịch vụ được hỗ trợ | System metrics, integrations, logs/process/APM theo features |
| Điều kiện chính | Cloud identity, permissions, scopes, namespace/service selection | Agent/runtime support, quyền cục bộ, config và đường gửi |
| Managed resources | Có thể quan sát qua provider nếu dịch vụ hỗ trợ | Không tự cài vào OS provider quản lý |
| Hệ thống ngoài cloud | Không phải phạm vi cloud account integration đó | Có thể chạy trên host được hỗ trợ ngoài cloud |
| Độ phân giải/độ trễ | Phụ thuộc nguồn provider cùng cơ chế thu | Phụ thuộc collector/check/export và backend |
| Vận hành | Quản lý integration, credential/role và phạm vi thu | Cài, nâng, cấu hình và theo dõi Agent trên fleet |

Bảng nói về mô hình chính, không khẳng định mọi integration chỉ có một cơ chế. Một thiết lập có thể kết hợp polling, streaming, forwarder hoặc tự động triển khai instrumentation.

Quan trọng là vẽ đúng đường nào đã được bật thay vì chỉ ghi “đã kết nối cloud”.

## 4. Provider view khác guest view

VM vừa là một resource cloud, vừa chạy một guest OS. Provider có thể biết resource ID, instance type, trạng thái cấp phát và những metrics nền tảng được cung cấp. Guest OS có bảng process, memory subsystem, mounts và trạng thái ứng dụng.

Ví dụ câu hỏi:

```text
Provider: VM thuộc account/region/type nào?
Guest: process nào đang dùng CPU?
Provider: storage volume có metric latency/IOPS nào?
Guest: filesystem mount nào sắp hết inode?
Ứng dụng: request nào chậm và dependency nào liên quan?
```

Không tự suy một lớp có đầy đủ dữ liệu của lớp kia. Metrics cloud về volume không tự tương đương filesystem free bytes trong VM. CPU VM không tự cho biết method Java nào tiêu thụ CPU.

Cần thêm APM hoặc profiling theo runtime để đi sâu vào code; Agent được cài cũng chưa có nghĩa các tính năng đó đã được cấu hình.

## 5. Ví dụ memory của EC2

Các metrics EC2 tiêu chuẩn không tự là bộ metrics đầy đủ của guest memory/filesystem. Muốn có số đo OS bổ sung, phải có nguồn tạo dữ liệu phù hợp trong guest hoặc cơ chế được dịch vụ hỗ trợ.

AWS có hướng dẫn riêng để gửi memory/disk metrics từ EC2 bằng CloudWatch Agent. Điều này minh họa rằng memory có thể tới CloudWatch nhờ một thành phần bên trong máy, chứ không phải chỉ vì VM đã có metrics EC2 mặc định. [Send memory metrics from EC2 to CloudWatch](https://repost.aws/knowledge-center/cloudwatch-memory-metrics-ec2).

Với Datadog Agent, system checks có thể cung cấp góc nhìn CPU, memory, filesystem và I/O theo OS/configuration. Tài liệu AWS integration của Datadog mô tả việc thêm Agent để quan sát sâu hơn EC2. [Getting Started with AWS](https://docs.datadoghq.com/getting_started/integrations/aws/).

Không kết luận cloud API vĩnh viễn không có memory. Nếu tổ chức đã đẩy custom guest metrics lên dịch vụ monitoring, cloud integration có thể nhận chúng khi đường thu và namespace tương ứng được hỗ trợ/bật.

## 6. Nguồn tạo khác đường vận chuyển

Hai pipeline sau có thể đều đi qua cloud monitoring nhưng khác nguồn ban đầu:

```text
Provider tạo metric nền tảng
    → dịch vụ monitoring cloud
    → Datadog cloud integration

Agent hoặc ứng dụng tạo metric trong guest
    → dịch vụ monitoring cloud
    → đường thu được cấu hình tới Datadog
```

Pipeline thứ hai không trở thành “không có Agent trong hệ thống” chỉ vì bước cuối dùng API. Khi điều tra thiếu dữ liệu, cần tìm cả producer trong guest lẫn đường cloud phía sau.

Đặt tên nguồn rõ trong hợp đồng:

```text
Metric producer:
Namespace/provider service:
Đường export:
Điểm nhận Datadog:
Unit và aggregation:
Tags/resource identity:
```

Cũng phân biệt Datadog Agent với agent của provider hoặc SDK ứng dụng. Chúng có thể cùng chạy nhưng không có cùng trách nhiệm, config hoặc tập dữ liệu.

## 7. Polling và streaming trong cloud integration

Cloud metrics có thể được lấy bằng polling APIs hoặc chuyển theo cơ chế stream được provider/integration hỗ trợ. Chọn streaming không tự biến mọi metric thành số đo OS tức thời.

Ba thời gian cần tách:

- Khoảng dữ liệu được đo/tổng hợp ở provider.
- Khi provider làm metric sẵn sàng.
- Khi đường thu nhận và hiển thị dữ liệu trong Datadog.

Một metric tổng hợp theo phút vẫn là phép tổng hợp theo phút dù vận chuyển nhanh hơn. Một metric được xuất thưa không tạo thêm độ chi tiết chỉ bằng tăng tần suất query.

Với AWS, Datadog mô tả API polling và CloudWatch Metric Streams cùng độ trễ/điều kiện khác nhau; dịch vụ nguồn còn có cadence riêng. [AWS Integration Troubleshooting](https://docs.datadoghq.com/integrations/guide/aws-integration-troubleshooting/).

Agent cũng có collection interval, queue và network delay. Không dùng từ “real-time” để hứa dữ liệu không bao giờ trễ hoặc mất trong mọi điều kiện.

## 8. Độ phân giải khác độ trễ

Giả sử CPU ở 100% trong 6 giây, rồi 0% trong 54 giây. Average trên cả phút theo mô hình đơn giản là:

```text
(6 × 100 + 54 × 0) / 60 = 10%
```

Một biểu đồ gần workload có thể thấy spike, còn một biểu đồ average một phút chỉ thấy 10%. Cả hai có thể đúng với cửa sổ của mình.

Maximum, Average, Sum và các statistics khác của provider cũng không hoán đổi được. Sum bytes trong một period khác bytes/giây; phải chia đúng thời gian nếu semantics yêu cầu và chưa được integration làm sẵn.

AWS mô tả basic/detailed monitoring EC2 với các periods khác nhau. Đây là ví dụ cụ thể cho việc cadence nguồn cần được hiểu trước khi so. [Monitor EC2 using CloudWatch](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/using-cloudwatch.html).

Khi đặt alert, chọn source có độ mới và độ chi tiết đáp ứng mục tiêu. Cửa sổ alert ngắn hơn nhiều so với độ trễ nguồn có thể tạo kết quả khó giải thích.

## 9. CPU cloud và CPU Agent không nên cộng

Ví dụ hai nhóm metric:

```text
aws.ec2.cpuutilization
system.cpu.user, system.cpu.system và các trạng thái OS liên quan
```

Chúng có thể cùng liên quan một VM nhưng khác cách đo, states, normalization, periods và aggregation. Không cộng cloud CPU với guest CPU để tính “CPU tổng”, vì có thể đang đo cùng tài nguyên qua hai góc nhìn.

Trước khi đối chiếu:

1. Chọn đúng VM/instance và time range.
2. Đồng nhất unit/mẫu số trong phạm vi có thể.
3. Xác định statistic/rollup của mỗi nguồn.
4. Xem metadata, delay và periods.
5. So xu hướng hoặc các cửa sổ tương đương, ghi phần khác biệt còn lại.

Một chênh lệch tức thời không tự là lỗi. Ngược lại, nếu resource identity sai và hai đồ thị thuộc hai VM, mọi phân tích công thức sau đó đều không có giá trị.

Chọn nguồn chính cho từng monitor/dashboard mục tiêu, dùng nguồn còn lại để bổ sung hoặc đối chiếu có chủ đích.

## 10. Quyền cloud và quyền trong máy

| Lớp quyền | Cho phép điều gì | Không tự cho phép |
|---|---|---|
| Cloud integration role/identity | Đọc dữ liệu cloud theo actions và scopes đã cấp | Đọc mọi file/process trong guest |
| Agent OS/runtime permissions | Đọc nguồn cục bộ và endpoints được cấp | Xem mọi cloud service trong account |
| Datadog API key | Gửi dữ liệu tới tổ chức/site theo đường dùng key | Truy cập cloud monitoring nếu chưa có cloud identity |
| Integration credentials | Query database/API ứng dụng theo cấu hình | Mọi thao tác quản trị resource |

Không dùng quyền admin tài khoản cloud làm điều kiện mặc định cho việc thu metrics. Cần policy/role theo integration và các features thực sự bật, gồm scopes account/subscription/project, regions và services.

Cũng không sao chép cloud credentials vào tất cả VMs chỉ để Agent gửi system metrics. Xác định component nào cần gọi cloud API và component nào chỉ cần đường gửi telemetry.

Quản lý credential lifecycle, rotation và người sở hữu. Một đường vẫn hoạt động không chứng minh đường còn lại có token hoặc role hợp lệ.

## 11. Tự động cài instrumentation là chức năng riêng

Một workflow cloud integration có thể cung cấp lựa chọn triển khai instrumentation lên các resources đủ điều kiện. Khi đó, phần tự động hóa có thể cần quyền khác phần chỉ đọc metrics.

Phân biệt ba trạng thái:

```text
Account integration đã được kết nối.
Quyền hoặc automation cài instrumentation đã được bật.
Agent/SDK thực sự được cài, chạy và gửi dữ liệu trên target.
```

Không coi việc kết nối integration tự chứng minh mọi VM đã có Agent. Cũng không khẳng định cloud integration tuyệt đối không thể hỗ trợ cài Agent; cần đọc phần feature cụ thể đã chọn.

Khi review cấu hình, tách quyền đọc monitoring/resource khỏi quyền quản lý cài đặt nếu workflow có chúng. Xác nhận tác động trên tài nguyên thực tế trước khi dùng trạng thái “đã cài” trong báo cáo coverage.

## 12. Azure và Google Cloud cũng cần kiểm tra theo nguồn

Mô hình tương tự áp dụng cho Azure và Google Cloud nhưng không dùng nguyên IAM, resource scopes hoặc tên metrics AWS cho chúng.

| Nền tảng | Phạm vi cần xác nhận |
|---|---|
| AWS | Accounts, regions, dịch vụ/namespaces, role cùng đường polling/stream |
| Azure | Tenant/subscriptions/resource scopes, identity/roles và dịch vụ được tích hợp |
| Google Cloud | Projects/resources, identity/permissions và nguồn monitoring được bật |

Datadog mô tả thêm Agent để có góc nhìn sâu hơn vào VMs ở cả [Azure](https://docs.datadoghq.com/getting_started/integrations/azure/) và [Google Cloud](https://docs.datadoghq.com/getting_started/integrations/google_cloud/).

Không có một checklist permission hay một thời gian trễ cố định dùng cho mọi provider. Cùng tên khái niệm CPU/memory vẫn cần kiểm tra metric definition và nguồn tạo.

Với multi-cloud, thống nhất service/env/team ở tầng tổ chức, đồng thời giữ resource IDs và các tags nền tảng cần thiết để không mất khả năng điều tra.

## 13. Cloud resource identity và host aliases

Một VM có thể có tên hiển thị, hostname OS, instance ID, account/project/subscription và region/zone. Các giá trị đó không có cùng độ duy nhất hoặc vòng đời.

Hợp đồng identity cần chỉ rõ:

```text
Provider và phạm vi tài khoản:
Resource ID:
Region/zone nếu áp dụng:
OS hostname hoặc host identity Agent:
Aliases/metadata dùng để liên kết:
Service/env/version ứng dụng:
```

Tên hiển thị như `web-01` có thể trùng giữa hai tài khoản hoặc môi trường. Không dùng nó làm khóa duy nhất cho mọi dữ liệu nếu chưa có ranh giới khác.

Datadog có cơ chế nhận diện/đối chiếu tài nguyên theo từng cloud integration và Agent metadata. Kiểm chứng kết quả một VM cụ thể, không chỉ nhìn hai dòng có tên gần giống.

Đừng đặt cùng `DD_HOSTNAME` cho mọi replica để ép dữ liệu gộp. Host identity mô tả thực thể hạ tầng; service identity mô tả ứng dụng logic có thể chạy trên nhiều hosts.

## 14. Tags tới từ những đâu?

Có thể có nhiều nguồn:

- Provider resource tags/labels.
- Tags cấu hình trên Agent.
- Deployment hoặc container metadata.
- Tracer/SDK resource attributes.
- Pipeline processors và quy tắc mapping.

Một cloud tag mới có thể cần thời gian được lấy và gắn vào dữ liệu. Không dùng việc tag chưa xuất hiện ngay làm bằng chứng Agent đã hỏng hoặc VM không thuộc account.

Cần kiểm tra chuẩn hóa key/value và nguồn ưu tiên hoặc hợp nhất theo integration. Nếu cloud đặt `env=prod` còn tracer đặt `env=production`, hai nguồn chưa nhất quán chỉ vì chúng cùng nói về một môi trường.

Gắn tags có tập giá trị phù hợp để lọc account/project, region, service, env và team. Không đưa user/request IDs vào mọi host/cloud metric dimension.

Cloud resource tags và application version cũng không tự là cùng ý nghĩa. Một VM có thể chạy nhiều services hoặc nhiều releases theo mô hình triển khai.

## 15. Logs, traces và profiling là các điều kiện riêng

Cloud metrics integration không tự kéo mọi log group, storage logs hoặc file ứng dụng vào cùng pipeline. Có thể cần routing, forwarder, stream, subscription hoặc Agent log configuration riêng theo nguồn.

Agent đã cài cũng không tự instrument toàn bộ code. APM cần SDK/tracer hoặc cơ chế instrumentation phù hợp, context propagation và đường export.

Một provider có trace service hoặc integration traces không đồng nghĩa dữ liệu đủ sâu cho mọi request/runtime. Sampling, semantics và khả năng liên kết cần được kiểm chứng.

Profiling hoặc gỡ lỗi động còn có điều kiện runtime/capability riêng. Không đánh dấu các tính năng đó đã đạt chỉ từ một VM có CPU metrics.

Lập ma trận cho workload:

| Mục tiêu | Nguồn tạo | Đường gửi | Trạng thái kiểm chứng |
|---|---|---|---|
| Provider resource metrics | Dịch vụ cloud | Integration/stream | Chưa biết/đã kiểm chứng |
| Guest system metrics | Agent hoặc nguồn guest khác | Pipeline tương ứng | Chưa biết/đã kiểm chứng |
| Logs | Nguồn cụ thể | Đường logs | Chưa biết/đã kiểm chứng |
| APM | Application instrumentation | Traces pipeline | Chưa biết/đã kiểm chứng |
| Profiling | Runtime profiler | Đường hỗ trợ | Chưa biết/đã kiểm chứng |

## 16. Managed database và dịch vụ được quản lý

Với managed database, bạn thường không có quyền cài một host Agent tùy ý vào OS provider quản lý. Cloud integration có thể cung cấp metrics nền tảng/dịch vụ được hỗ trợ.

Nếu cần góc nhìn sâu hơn, một Agent hoặc thành phần thu bên ngoài có thể chạy integration kết nối tới database theo tính năng và quyền được hỗ trợ. Nơi chạy check khác server database.

Ví dụ:

```text
Cloud API: resource configuration và provider metrics.
Database integration: số liệu query/server được database cho phép đọc.
APM client spans: thời gian ứng dụng chờ lời gọi database.
```

Ba nguồn có ranh giới khác nhau. Client span 500 ms không tự nghĩa database dùng CPU 500 ms; có thể còn pool wait, network hoặc công việc khác tùy instrumentation.

Không gắn hostname của VM chạy check như thể đó là database server. Giữ target identity và scope rõ khi tổng hợp metrics.

## 17. Container và serverless

Container trên VM còn có host, runtime và cgroup. Cloud API có thể cho biết tài nguyên nền tảng, nhưng cần đường container/node/managed-platform phù hợp để quan sát usage theo workload.

Với serverless, không mặc định có một host do bạn quản lý để cài Agent theo cách VM. Chọn SDK, extension, forwarder, sidecar hoặc integration nền tảng theo môi trường được hỗ trợ.

Các câu hỏi cần tách:

```text
Provider có số lần gọi, lỗi, throttling hoặc duration nào?
Runtime instrumentation có request/dependency/context nào?
Logs đi qua đường nào?
Có cold start hoặc vòng đời environment cần xem không?
Có chỗ nào dữ liệu bị sampling hoặc tổng hợp không?
```

Một số nền tảng hoặc chế độ mới có mô hình compute riêng, nên luôn xác nhận khả năng host access thay vì dùng một quy tắc chung cho mọi sản phẩm có chữ serverless.

Không tự tạo host giả để làm function metrics giống VM metrics. Định danh theo function/service/version/resource phù hợp với mô hình thực tế.

## 18. Khi dùng cả cloud integration và Agent

Một kiến trúc phối hợp thường có giá trị:

- Cloud integration cho inventory, provider tags và managed service metrics cần thiết.
- Agent trên hosts được quản lý để có guest/system/integration dữ liệu.
- Instrumentation ứng dụng cho APM, logs correlation và profiling khi cần.
- Đường serverless/container đặc thù cho workload không dùng mô hình host thông thường.

Cần kiểm soát thu trùng và query trùng. Hai metric khác namespace có thể cùng phản ánh CPU một VM; không cộng chúng. Cùng một log được forward qua cloud rồi lại tail bằng Agent có thể tạo bản ghi lặp nếu không có thiết kế rõ.

Cũng không nên tắt toàn bộ cloud integration chỉ vì đã có Agent: bạn có thể mất managed resource hoặc metadata cần thiết. Chọn scopes và nguồn chính theo use case, không theo khẩu hiệu một công cụ thay mọi thứ.

Khi đổi đường, kiểm tra dashboards/monitors đang dùng nguồn nào và semantics có giữ nguyên không.

## 19. Kiểm chứng coverage bằng một inventory nhỏ

Chuẩn bị danh sách resources lab hoặc một phạm vi đã quản lý rõ:

```text
VM A: cloud integration, chưa có Datadog Agent.
VM B: cloud integration và Datadog Agent.
Managed service C: cloud integration phù hợp.
Application trên VM B: có hoặc chưa có APM, ghi rõ.
```

Đối chiếu:

| Bằng chứng | Cần trả lời |
|---|---|
| Cloud inventory | Đúng account/project/subscription và region không? |
| Provider metrics | Resource nào có dữ liệu, metric nào, timestamp nào? |
| Agent coverage | Host nào thực sự có Agent đang gửi? |
| Guest data | Có memory/filesystem/process theo features không? |
| Identity | VM cloud và host Agent có liên kết đúng không? |
| App data | Logs/traces có cấu hình riêng và tags đúng không? |

Không dùng một icon hoặc dashboard có sẵn làm bằng chứng duy nhất. Kiểm tra nguồn metric cùng một resource cụ thể và thời gian dữ liệu.

Một VM có cloud metrics nhưng thiếu Agent có thể đúng thiết kế ở pha đầu, nhưng phải được ghi là coverage đó, không gọi là quan sát đầy đủ guest.

## 20. Tình huống: VM có trong Datadog nhưng không có memory

Đội vận hành thấy EC2 resource cùng cloud CPU nên nghĩ Agent đã được cài. Khi tìm RAM hoặc filesystem, không có metric mong muốn.

Hướng kiểm tra:

1. Nguồn hiện có là cloud integration hay Agent?
2. Metric memory cần tìm có producer nào được bật không?
3. Nếu dùng guest metrics qua cloud, namespace/permissions/filters có phù hợp không?
4. Nếu dùng Datadog Agent, process/check có chạy và gửi đúng site không?
5. Host/resource identity và query scope có trùng nhau không?

Không mở thêm IAM toàn quyền để sửa việc chưa có producer guest. Không cài thêm một Agent thứ hai nếu Agent đã có nhưng query đang lọc sai host.

Kết luận cần nêu điều kiện thiếu: nguồn tạo, đường gửi, quyền hoặc query. “Cloud integration hỏng” là quá rộng nếu provider CPU vẫn hoạt động đúng phạm vi.

## 21. Tình huống: hai biểu đồ CPU khác nhau

Cloud CPU có đỉnh thấp và trễ hơn guest CPU. Ban đầu đội cho rằng một nguồn tính sai.

Đối chiếu có thể cho thấy cloud metric đang ở Average một period dài, trong khi Agent thể hiện cửa sổ ngắn hơn; hai đồ thị còn dùng query rollup khác nhau.

Cách kiểm chứng:

```text
Cùng resource ID/host và thời gian.
Cùng định nghĩa hoặc ghi rõ khác biệt states.
Cùng đơn vị và cách chuẩn hóa.
Cùng aggregation/cửa sổ trong phạm vi nguồn cho phép.
Đọc độ trễ provider và pipeline.
```

Nếu sau đồng nhất vẫn còn khác biệt, xem metric definition và source cụ thể. Đừng đặt một hệ số cố định để làm hai đường trùng nhau trong một ảnh chụp.

Chọn source phù hợp cho alert latency ngắn và source phù hợp cho theo dõi provider/capacity. Hai mục tiêu có thể cần hai biểu đồ với nhãn rõ.

## 22. Chẩn đoán, chi phí và phép thực hành

| Hiện tượng | Lớp cần kiểm tra |
|---|---|
| Không thấy một region/service | Integration scopes, service selection, permissions và resource existence |
| Có resources nhưng thiếu metric | Provider publish, metric namespace/filter và quyền monitoring |
| Cloud data còn nhưng guest data mất | Agent lifecycle, check, egress và host identity |
| Agent data có nhưng cloud metadata thiếu | Cloud role/credential, crawl/tag delay và resource mapping |
| Logs không tới dù metrics có | Pipeline logs riêng, selection và quyền nguồn |
| Tăng delay trên nhiều resources | Provider cadence/API quota, stream/polling và export health |
| Host bị tách hoặc gộp nhầm | Resource aliases/IDs, hostname override và scope tài khoản |
| Dữ liệu lặp sau thêm đường thu | Producer/exporter/forwarder trùng và query tổng hợp |

Chi phí có thể xuất hiện ở cả provider và Datadog: API calls, streaming, egress, custom metrics hoặc dữ liệu logs/traces tùy cách dùng. Không suy giảm số Agents là tổng chi phí luôn giảm, hoặc bật streaming không có chi phí vận hành. Đối chiếu lượng dùng cùng cơ chế tính đang áp dụng; không dùng một giá cố định cho mọi tổ chức. [AWS Integration and CloudWatch FAQ](https://docs.datadoghq.com/integrations/guide/aws-integration-and-cloudwatch-faq/).

Bài thực hành nhỏ:

1. Chọn một VM/resource lab và liệt kê dữ liệu có sẵn từ cloud integration.
2. Ghi source, unit, cadence, tags và khoảng trễ quan sát được.
3. Nếu được quản lý theo mục tiêu lab, thêm Agent qua quy trình nền tảng rồi kiểm tra guest metrics mới.
4. Tạo một hoạt động có giới hạn để so phạm vi và aggregation, không cần đẩy tài nguyên tới cạn.
5. Kiểm tra identity cloud/host và logs/APM nếu chúng thuộc phạm vi đã cấu hình.
6. Ghi dữ liệu nào còn thiếu và cần producer/đường khác.

Mẫu kết quả:

```text
Provider / account-project-subscription / region:
Resource ID và host identity:
Cloud integration method, scopes và permissions:
Provider metric/unit/period/statistic:
Agent version/features và metric nguồn:
Logs/APM/profiling có cấu hình riêng không:
Độ mới và khoảng truy vấn:
Tags cùng mapping đã xác nhận:
Nguồn chính cho từng dashboard/alert:
Dữ liệu trùng/thiếu và giới hạn:
Lượng dùng cùng chi phí cần theo dõi:
```

## 23. Câu hỏi tự kiểm tra

1. Một VM xuất hiện nhờ cloud integration có chứng minh Datadog Agent đã chạy không?
2. Provider view và guest view trả lời hai nhóm câu hỏi nào?
3. Metric memory đi qua cloud API có nhất thiết không có producer trong guest không?
4. Polling/streaming thay đổi gì và không tự thay đổi gì về độ phân giải nguồn?
5. Vì sao CPU spike 6 giây có thể thành Average thấp trong cửa sổ một phút?
6. Cloud integration role có tự cho phép đọc mọi file/process trong VM không?
7. Agent API key có thay cloud identity dùng để đọc provider metrics không?
8. Tự động cài instrumentation qua một cloud workflow khác việc chỉ bật metric integration thế nào?
9. Managed database và VM chạy remote check có phải cùng host identity không?
10. Vì sao cloud integration cùng Agent không nên bị cộng CPU thành một tổng?
11. Logs/traces/profiling có được chứng minh chỉ bằng system CPU metric không?
12. Những bằng chứng nào giúp xác nhận cloud resource và Agent host đã liên kết đúng?

Hãy chọn nguồn theo câu hỏi, giữ rõ producer cùng đường vận chuyển và kiểm chứng identity trên từng resource. Cloud integration cung cấp bối cảnh cùng dữ liệu provider, Agent bổ sung góc nhìn guest khi môi trường hỗ trợ, còn instrumentation ứng dụng giúp giải thích hành vi bên trong request.
