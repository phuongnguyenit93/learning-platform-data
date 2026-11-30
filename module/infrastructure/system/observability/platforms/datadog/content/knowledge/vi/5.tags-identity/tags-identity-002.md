# Unified Service Tagging với env, service và version

Một yêu cầu có thể tạo ra trace trong ứng dụng, log trong tệp và metrics ở lớp container. Nếu ba nguồn dùng ba tên dịch vụ khác nhau, người điều tra phải đoán cách nối chúng. Unified Service Tagging tạo một bộ danh tính chung để dữ liệu của cùng workload được mô tả nhất quán.

Bộ danh tính này gồm **env**, **service** và **version**. Chúng giúp trả lời ba câu hỏi: workload đang chạy ở môi trường nào, thuộc dịch vụ nào và đang dùng phiên bản nào. Giá trị của bộ tag nằm ở tính nhất quán trên dữ liệu thực tế, không chỉ ở việc một tệp cấu hình đã khai báo đủ ba dòng.

## 1. Ý nghĩa của ba tag

Unified Service Tagging dùng ba reserved tags để hỗ trợ liên kết telemetry và xem dữ liệu theo môi trường, dịch vụ hoặc phiên bản. [Unified Service Tagging](https://docs.datadoghq.com/getting_started/tagging/unified_service_tagging/)

| Tag | Câu hỏi | Ví dụ |
|---|---|---|
| env | Workload chạy trong bối cảnh triển khai nào? | production, staging |
| service | Dịch vụ hoặc thành phần ứng dụng nào tạo tín hiệu? | learning-api, notification-worker |
| version | Bản phát hành nào đang tạo tín hiệu? | 2026.11.29.1, git-a1b2c3d |

Ví dụ một bộ giá trị:

```text
env:production
service:learning-api
version:2026.11.29.1
```

Đó là danh tính của một phiên bản dịch vụ trong một môi trường. Host, pod, container và request ID có thể giúp điều tra chi tiết hơn nhưng không thay ba ý nghĩa trên.

### 1.1. env không phải quyền truy cập

Tag môi trường phục vụ phân loại và truy vấn. Sự tồn tại của env:production không tự tạo một chính sách hạn chế ai được xem dữ liệu.

Nếu cần tách quyền, phải xác định cơ chế kiểm soát thực tế trong organization. Một bộ lọc dashboard đặt sẵn theo môi trường không thay thế phân quyền.

### 1.2. service không phải tên máy

Một dịch vụ có thể chạy trên nhiều host hoặc pod. Host cũng có thể chạy nhiều dịch vụ.

Ví dụ, learning-api vẫn là cùng dịch vụ khi được nhân bản từ hai pod lên sáu pod. Nếu dùng tên pod làm service, lịch sử vận hành sẽ bị chia theo vòng đời tài nguyên.

### 1.3. version không phải mã request

Một phiên bản phục vụ nhiều yêu cầu. Không dùng timestamp từng request, UUID từng tác vụ hoặc ID người dùng làm version.

Giá trị version cần liên hệ được với một bản phát hành hoặc artifact có thể xác định. Hai bản mã khác nhau cần có cách phân biệt phiên bản rõ ràng.

## 2. Vấn đề mà bộ tag giải quyết

Giả sử cùng một ứng dụng được mô tả như sau:

| Tín hiệu | env | service | version |
|---|---|---|---|
| Traces | prod | learning-api | 2.8.0 |
| Logs | production | course-backend | latest |
| Metrics container | production | learning | Không có |

Mỗi nguồn có thể gửi dữ liệu thành công, nhưng khi lọc service:learning-api thì người điều tra không tìm được toàn bộ dữ liệu mong muốn.

Sau khi thống nhất:

| Tín hiệu của workload | env | service | version |
|---|---|---|---|
| Traces ứng dụng | production | learning-api | 2.8.0 |
| Logs ứng dụng | production | learning-api | 2.8.0 |
| Metrics container có ngữ cảnh tương ứng | production | learning-api | 2.8.0 |

Bảng thứ hai là mục tiêu kiểm chứng cho những tín hiệu phù hợp, không phải lời khẳng định mọi metric hạ tầng hoặc mọi span phụ thuộc đều luôn có đủ ba tag.

Một metric CPU của host chạy nhiều ứng dụng cần được hiểu theo phạm vi host. Gắn nó vào một phiên bản ứng dụng duy nhất có thể làm sai ngữ nghĩa.

## 3. Chọn giá trị ổn định và có thể quản trị

### 3.1. Quy ước env

Chọn một tập giá trị thống nhất. Ví dụ, nếu đã dùng production thì không tự tạo thêm prod, Production và live cho cùng một bối cảnh.

Cần phân biệt những thuộc tính có ý nghĩa riêng:

| Thông tin | Tag phù hợp về ý nghĩa |
|---|---|
| Môi trường ứng dụng | env |
| Vùng triển khai | region hoặc quy ước tương ứng |
| Cụm chạy | cluster hoặc thuộc tính nền tảng |
| Nhóm sở hữu | team hoặc quy ước trách nhiệm |

Không nhồi mọi thông tin vào một env rất dài nếu có thể mô tả bằng các thuộc tính độc lập. Truy vấn theo môi trường sẽ khó hơn khi mỗi vùng dùng một tên không có quy tắc.

### 3.2. Quy ước service

Đặt service theo ranh giới mà nhóm muốn vận hành và điều tra.

Ví dụ:

- learning-api tiếp nhận yêu cầu học tập.
- enrollment-worker xử lý đăng ký bất đồng bộ.
- notification-worker gửi thông báo.

Các thành phần có thể dùng chung repository hoặc artifact nhưng vẫn có trách nhiệm vận hành khác nhau. Ngược lại, việc mỗi replica có một tên runtime khác nhau không có nghĩa nên tạo service khác nhau.

Không đưa môi trường vào tên service nếu môi trường đã có tag riêng, trừ khi có lý do thiết kế rõ. Tên learning-api dùng trong production và staging thường thuận tiện cho so sánh hơn hai tên không có quan hệ thống nhất.

### 3.3. Quy ước version

Một số lựa chọn có thể dùng:

| Lựa chọn | Điểm cần bảo đảm |
|---|---|
| Phiên bản phát hành | Không dùng lại cho hai artifact khác nhau ngoài ý muốn |
| Mã build | Truy ngược được pipeline và artifact |
| Git revision | Xác định được mã đã phát hành |
| Dạng kết hợp | Có quy ước ổn định và không tăng theo từng request |

Nhãn latest không phân biệt được các bản mã nối tiếp nếu luôn được dùng lại. Một số hiệu có vẻ chi tiết nhưng không tra được artifact cũng ít giúp điều tra.

Version nên thay theo bản ứng dụng được triển khai, phục vụ việc đối chiếu ảnh hưởng giữa các bản phát hành. [Tags: Set Once, Access Everywhere](https://www.datadoghq.com/blog/unified-service-tagging/)

## 4. Xác định nguồn sự thật cho danh tính

Cùng ba giá trị có thể cần xuất hiện ở nhiều cơ chế cấu hình, nhưng không nên được nhập tay độc lập ở mọi nơi.

Một mô hình đề xuất:

```mermaid
flowchart TB
    RELEASE[Thông tin phát hành và môi trường] --> DEPLOY[Cấu hình triển khai]
    DEPLOY --> SDK[Cấu hình SDK của ứng dụng]
    DEPLOY --> META[Metadata workload hoặc container]
    DEPLOY --> LOGCFG[Cấu hình và ngữ cảnh logs]
    SDK --> TR[Traces]
    META --> CM[Metrics workload]
    LOGCFG --> LG[Logs]
    TR --> DD[Datadog]
    CM --> DD
    LG --> DD
```

Pipeline có thể biết version từ artifact và env từ đích triển khai. Từ đó, cùng một giá trị được đưa vào SDK, metadata và tuyến log theo cơ chế phù hợp.

Đây là cách tổ chức cấu hình, không có nghĩa một biến ở pipeline tự đi qua mọi tuyến nếu chưa có ánh xạ hoặc cơ chế nhận.

## 5. Cấu hình trong ứng dụng và container

### 5.1. Cấu hình SDK Datadog

Với SDK hỗ trợ các biến tương ứng:

```bash
export DD_ENV="staging"
export DD_SERVICE="learning-api"
export DD_VERSION="2026.11.29.1"

# Khởi động ứng dụng đã được instrument theo hướng dẫn ngôn ngữ.
```

Biến phải đến đúng tiến trình ứng dụng. Export trong một terminal không tự sửa môi trường của một dịch vụ đã chạy từ trước.

Cài SDK và khởi tạo instrumentation vẫn là công việc riêng. Ba biến không tự tạo traces nếu ứng dụng chưa có cơ chế ghi nhận.

### 5.2. Ví dụ metadata Docker

Đoạn Compose minh họa:

```yaml
services:
  learning-api:
    image: registry.example/learning-api:2026.11.29.1
    environment:
      DD_ENV: staging
      DD_SERVICE: learning-api
      DD_VERSION: "2026.11.29.1"
    labels:
      com.datadoghq.tags.env: staging
      com.datadoghq.tags.service: learning-api
      com.datadoghq.tags.version: "2026.11.29.1"
```

Trong mô hình đầy đủ, Docker dùng biến cho tracer và labels tương ứng cho metadata. Agent cần khả năng khám phá workload phù hợp. [Unified Service Tagging](https://docs.datadoghq.com/getting_started/tagging/unified_service_tagging/)

Đây chỉ là phần danh tính của workload; image là ví dụ. Nó chưa thiết lập Agent, instrumentation, mạng nhận traces hoặc thu logs.

Đặt tag của ứng dụng lên đúng container ứng dụng. Tag trên container Agent không tự mô tả mọi dịch vụ mà Agent quan sát.

### 5.3. Kubernetes

Các nhãn chuẩn gồm:

```yaml
tags.datadoghq.com/env: staging
tags.datadoghq.com/service: learning-api
tags.datadoghq.com/version: "2026.11.29.1"
```

Với cấu hình Kubernetes đầy đủ, áp dụng nhãn vào workload và pod template, đồng thời cung cấp biến tương ứng cho tracer bằng cơ chế triển khai phù hợp. Kiểm chứng pod thực tế sau triển khai, thay vì chỉ nhìn template nguồn.

Không sửa các nhãn chọn pod tùy ý chỉ để đổi version. Cấu hình định danh quan sát phải được đặt đúng nơi mà không làm sai quan hệ điều khiển workload.

## 6. Logs cần giữ cùng danh tính

Một tracer đã có env, service và version chưa bảo đảm mọi log đã có chúng.

Cần xác định logs được đưa ra theo cách nào:

- Logger có nhận ngữ cảnh từ instrumentation không?
- Tuyến thu tệp có gắn đúng service và tag không?
- Container metadata có được phát hiện đúng không?
- Payload JSON có ghi một service khác không?
- Pipeline có thay đổi hoặc ánh xạ thuộc tính không?

Datadog hỗ trợ tăng khả năng liên kết logs và traces bằng cách đưa trace IDs, span IDs cùng env, service và version vào thuộc tính logs. Dữ liệu phải được phân tích thành thuộc tính phù hợp. [Correlate Logs and Traces](https://docs.datadoghq.com/tracing/other_telemetry/connect_logs_and_traces/)

### 6.1. Hai cấp liên kết khác nhau

| Cấp liên kết | Cần gì? | Có thể làm gì? |
|---|---|---|
| Theo dịch vụ và bản triển khai | env, service, version nhất quán | Tìm logs của cùng dịch vụ và phiên bản |
| Theo một lần xử lý cụ thể | Ngữ cảnh trace và span phù hợp | Tìm logs gắn với một trace hoặc span |

Ba tag không đủ để phân biệt hàng nghìn yêu cầu của cùng phiên bản. Không đặt mã request vào version để bù cho thiếu tương quan.

### 6.2. Không bịa trace ID

Nếu một log không có trace liên quan, đừng tự tạo một trace ID ngẫu nhiên rồi kỳ vọng nó nối với APM.

Ngữ cảnh tương quan phải đến từ quá trình tracing thực sự. Đồng thời, log có trace ID vẫn có thể trỏ tới một trace không còn khả dụng do cách thu hoặc giữ dữ liệu. Logs và traces có chính sách lấy mẫu độc lập. [Correlate Logs and Traces](https://docs.datadoghq.com/tracing/other_telemetry/connect_logs_and_traces/)

## 7. Metrics có phạm vi khác nhau

Cần phân biệt:

| Loại tín hiệu | Cách hiểu danh tính |
|---|---|
| Trace của ứng dụng | Gắn với dịch vụ và phiên bản đang thực thi theo instrumentation |
| Metric ứng dụng | Cần thư viện hoặc tuyến phát giữ ngữ cảnh phù hợp |
| Metric container | Có thể dùng metadata của workload khi tuyến thu hỗ trợ |
| Metric host | Mô tả host, có thể chứa nhiều dịch vụ |
| Metric integration | Cần xem instance và nguồn tài nguyên mà metric đo |

Tags có thể được cấu hình ở Agent hoặc từng integration; phạm vi cấu hình ảnh hưởng dữ liệu nhận tag. [Assigning Tags](https://docs.datadoghq.com/getting_started/tagging/assigning_tags/)

Không gắn service:learning-api toàn cục lên một host chạy thêm worker rồi xem mọi CPU của host là CPU riêng của API.

Tương tự, version của một ứng dụng có thể thay nhiều lần trong khi host không thay. Một tag version ở lớp host không luôn mô tả đúng từng tiến trình.

Đối với custom metrics, xác nhận thư viện và cơ chế phát thực tế có giữ ba giá trị hay không. Không mặc định mọi thư viện đều tự đọc mọi biến DD_ theo cùng một cách.

## 8. Tránh ngữ cảnh mâu thuẫn

### 8.1. Một môi trường có nhiều cách viết

Nếu traces là production và logs là prod, một bộ lọc theo một giá trị sẽ thiếu phần còn lại. Chuẩn hóa tại nguồn cấu hình thay vì yêu cầu mọi truy vấn nhớ hai tên mãi mãi.

### 8.2. Gắn cùng key ở nhiều lớp

Nếu Agent có một env toàn cục nhưng workload lại thuộc env khác, cần kiểm tra dữ liệu thực nhận. Không mặc định giá trị ở lớp sau luôn ghi đè giá trị trước.

Nhiều cơ chế tag có thể bổ sung giá trị. Xung đột cần được loại bỏ ở thiết kế, không xử lý bằng một giả định về thứ tự.

### 8.3. Version ở biến và label khác nhau

Ví dụ:

```text
SDK: version=2.8.0
Container label: version=2.7.9
```

Khi đó, traces và metrics container có thể bị phân loại thành hai bản khác nhau dù phát từ cùng workload.

Cách sửa là đồng bộ từ thông tin phát hành rồi kiểm chứng dữ liệu mới. Chỉnh một widget để gộp cả hai không sửa được danh tính sai tại nguồn.

### 8.4. Một giá trị được gắn nhầm cho toàn bộ phụ thuộc

Ứng dụng gọi cơ sở dữ liệu không có nghĩa cơ sở dữ liệu dùng cùng phiên bản ứng dụng. Khi đọc spans hoặc metrics của phụ thuộc, phải giữ đúng phạm vi mà từng tín hiệu mô tả.

Không yêu cầu mọi thành phần trong trace mang cùng một version chỉ để bảng trông đồng nhất.

## 9. Dùng version để điều tra triển khai

Giả sử production đang chạy song song hai phiên bản của learning-api:

| Phiên bản | Tỷ lệ lưu lượng minh họa | Dấu hiệu |
|---|---|---|
| 2.7.9 | Phần lớn lưu lượng | Hành vi nền trước thay đổi |
| 2.8.0 | Một phần lưu lượng | Có phản ánh độ trễ tăng |

Một truy vấn chỉ theo service và env có thể trộn hai nhóm. Lọc hoặc nhóm theo version giúp thấy khác biệt.

Quy trình điều tra:

1. Xác định môi trường và dịch vụ bị ảnh hưởng.
2. Xem phiên bản nào đang phát dữ liệu trong khoảng đó.
3. So sánh lỗi và độ trễ theo phiên bản.
4. Mở traces và logs của nhóm bất thường.
5. Đối chiếu thay đổi mã, cấu hình và phụ thuộc.
6. Xác nhận giả thuyết trước khi kết luận bản phát hành là nguyên nhân.

Cần so sánh cả loại yêu cầu, lưu lượng và vị trí triển khai. Hai phiên bản có thể phục vụ những nhóm request khác nhau.

Không lấy trung bình các percentile của từng nhóm như thể đó là percentile chung của mọi yêu cầu. Nếu cần đánh giá phân bố toàn bộ, dùng cách tính phù hợp với dữ liệu nguồn.

### Version giúp đặt câu hỏi, không tự chứng minh nguyên nhân

Một lỗi xuất hiện cùng thời điểm version mới là đầu mối. Cần bằng chứng về đường xử lý và điều kiện liên quan để xác nhận nguyên nhân.

Nếu version thiếu hoặc dùng lại nhãn latest, bước khoanh vùng này trở nên khó hơn.

## 10. Kiểm chứng bằng truy vấn và dữ liệu thực

### 10.1. Traces

Trong khu vực tìm traces, chọn thời gian phù hợp và lọc:

```text
env:staging service:learning-api version:2026.11.29.1
```

Mở một kết quả để kiểm tra ngữ cảnh của chính dịch vụ. Không suy ra chỉ từ việc tên giá trị có trong danh sách gợi ý.

Cú pháp tìm traces có quy tắc riêng theo thuộc tính và loại tìm. [Trace Explorer Query Syntax](https://docs.datadoghq.com/tracing/trace_explorer/query_syntax/)

### 10.2. Logs

Tìm logs của cùng phạm vi:

```text
env:staging service:learning-api version:2026.11.29.1
```

Mở một sự kiện mới và xác nhận giá trị sau pipeline. Nếu logs không có version, điều tra tuyến gắn ngữ cảnh thay vì chỉ bỏ điều kiện version rồi kết luận đã thống nhất.

### 10.3. Metrics

Chọn một metric mà tuyến thu được thiết kế để có danh tính workload. Xem các tag thực có, lọc env và service rồi nhóm theo version khi thích hợp.

Không dùng một metric host không có version làm bằng chứng rằng tracer cấu hình sai. Kiểm chứng phải phù hợp loại dữ liệu.

### 10.4. Ma trận kiểm chứng

| Tín hiệu | env | service | version | Bằng chứng mới |
|---|---|---|---|---|
| Trace ứng dụng | Đúng | Đúng | Đúng | Một yêu cầu sau triển khai |
| Log ứng dụng | Đúng | Đúng | Đúng | Một sự kiện sau triển khai |
| Metric workload phù hợp | Đúng | Đúng | Theo thiết kế | Điểm dữ liệu mới |
| Host metric | Theo phạm vi host | Theo thiết kế | Không tự ép theo ứng dụng | Điểm dữ liệu mới |

Mỗi ô phải được xác nhận hoặc giải thích theo thiết kế. Không điền “đúng” chỉ vì tệp nguồn có chứa giá trị mong muốn.

## 11. Thay đổi quy ước và dữ liệu lịch sử

Đổi tag tại nguồn chủ yếu tác động đến dữ liệu được phát theo cấu hình mới. Không mặc định mọi lịch sử sẽ được viết lại.

Nếu đổi tên service, cần xem:

- Dashboard và monitor đang lọc tên cũ.
- Catalog hoặc thông tin sở hữu liên quan.
- Logs và traces của các phiên bản đang chạy.
- Giai đoạn chuyển tiếp có hai tên.
- Tài liệu và công cụ tự động.

Một đổi tên tưởng nhỏ có thể làm đứt cách tìm dữ liệu. Cần kế hoạch chuyển tiếp theo phạm vi được giao, cùng bằng chứng dữ liệu mới đã dùng quy ước mới.

Đồng thời, không dùng cùng một version cho hai nội dung mã khác nhau chỉ để giảm số giá trị. Việc kiểm soát dữ liệu cần giữ được ý nghĩa điều tra.

## 12. Bài tập thiết kế và kiểm chứng

### Bối cảnh

Một API và một worker chạy ở staging và production. Nhóm chuẩn bị phát phiên bản mới, cần so sánh trước và sau triển khai.

### Yêu cầu 1: Lập bảng danh tính

Ghi env, service và version cho từng workload. Giải thích vì sao API và worker dùng cùng hoặc khác service dựa trên trách nhiệm vận hành.

### Yêu cầu 2: Chọn nguồn cấu hình

Chỉ ra nơi pipeline lấy version, nơi xác định env và cách đưa cùng giá trị vào SDK, metadata và logs.

Không mô tả “tự động” mà không nêu thành phần thực hiện ánh xạ.

### Yêu cầu 3: Triển khai trong môi trường thực hành

Áp dụng phần cấu hình phù hợp với nền tảng được giao. Nếu dùng container, phân biệt container ứng dụng và Agent.

### Yêu cầu 4: Phát dữ liệu mới

Tạo một yêu cầu hoặc công việc tổng hợp được phép. Xác minh trace, log và metric phù hợp theo ma trận ở trên.

### Yêu cầu 5: So sánh hai phiên bản

Dùng hai version khác nhau trong dữ liệu thử, lọc hoặc nhóm để phân biệt. Ghi những điều có thể kết luận và những khác biệt về lưu lượng cần cân nhắc.

### Yêu cầu 6: Tìm một lỗi định danh

Chọn một tình huống giả định như service trong logs khác SDK, hoặc env bị gắn ở hai lớp. Mô tả bằng chứng cần lấy và nơi cần sửa.

Không sửa production để tạo lỗi cho bài tập.

## 13. Tự kiểm tra kiến thức

1. env, service và version trả lời ba câu hỏi nào?
2. Vì sao tên pod hoặc mã request không phù hợp thay service hoặc version?
3. Một host chạy nhiều dịch vụ gây vấn đề gì nếu gắn service toàn cục?
4. Vì sao khai báo DD_ENV trong một terminal chưa bảo đảm dịch vụ đã chạy nhận được nó?
5. Metadata container và cấu hình tracer có thể cần cùng giá trị qua hai cơ chế khác nhau như thế nào?
6. Ba tag giúp liên kết theo dịch vụ nhưng còn thiếu gì để nối tới một trace cụ thể?
7. Vì sao cần kiểm chứng dữ liệu sau pipeline?
8. Khi SDK và label có version khác nhau, nên sửa ở đâu?
9. Version mới trùng thời điểm lỗi có đủ chứng minh quan hệ nhân quả không?
10. Đổi tên service cần xem lại những tài nguyên vận hành nào?

Unified Service Tagging tạo một hợp đồng danh tính giữa các nguồn telemetry. Khi hợp đồng được duy trì từ phát hành đến dữ liệu thực, bạn có thể tìm đúng môi trường, dịch vụ và phiên bản mà không phải đoán cách nối từng tín hiệu.