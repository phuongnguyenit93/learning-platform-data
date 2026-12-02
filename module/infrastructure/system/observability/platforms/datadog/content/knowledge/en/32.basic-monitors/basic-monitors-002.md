# Chọn metric, service check, logs hoặc APM monitor

Một cảnh báo có ích bắt đầu từ câu hỏi vận hành: điều gì cần được phát hiện, dữ liệu nào phản ánh điều đó và người nhận sẽ làm gì khi cảnh báo xuất hiện? Nếu chọn loại monitor chỉ vì đang mở sẵn một màn hình, bạn có thể tạo ra cảnh báo đúng cú pháp nhưng đo sai vấn đề.

Ví dụ, số dòng log có mức error không mặc nhiên bằng số request thất bại. Một check báo kết nối thành công cũng không bảo đảm toàn bộ luồng thanh toán hoạt động. Bài này giúp chọn giữa bốn hướng phổ biến trong Datadog: metric, service check, logs và APM; đồng thời nhận biết lúc nguồn dữ liệu chưa đủ để tạo một cảnh báo đáng tin cậy.

Các tên dịch vụ, tên metric, tên check và ngưỡng số trong ví dụ đều là giả định phục vụ học tập. Chúng không phải cấu hình mặc định hoặc ngưỡng được khuyến nghị cho mọi hệ thống.

## 1. Phân biệt đối tượng được đo trước khi chọn monitor

Một monitor lấy dữ liệu thuộc phạm vi đã chọn, đánh giá điều kiện rồi tạo trạng thái cảnh báo theo cấu hình. Loại monitor quyết định bạn truy vấn nguồn nào và diễn giải kết quả ra sao. Trong phạm vi bài này:

| Loại monitor | Đối tượng đánh giá chính | Câu hỏi phù hợp |
|---|---|---|
| Metric | Chuỗi giá trị số theo thời gian | Hàng đợi đang dài đến mức nào? |
| Service check | Trạng thái được check gửi lên | Check kết nối đang thất bại liên tiếp hay không? |
| Logs | Các log phù hợp truy vấn trong tập dữ liệu được monitor hỗ trợ | Sự kiện nghiệp vụ thất bại đã xuất hiện bao nhiêu lần? |
| APM Metrics | Chỉ số request, lỗi và độ trễ từ APM | Dịch vụ đang có tỷ lệ lỗi hoặc độ trễ cao không? |
| APM Trace Analytics | Tập span phù hợp điều kiện và đủ điều kiện được đánh giá | Các span có thuộc tính cụ thể đang xuất hiện bất thường không? |

Hai dòng cuối là hai hướng trong APM monitor, không phải hai tên gọi thay thế cho cùng một tập dữ liệu. Danh sách monitor của Datadog cũng còn các loại khác; bốn nhóm ở đây không bao phủ mọi nhu cầu quan sát. [Các loại monitor của Datadog](https://docs.datadoghq.com/monitors/types/)

Có thể viết yêu cầu cảnh báo bằng một câu có cấu trúc:

```text
Khi [đại lượng hoặc trạng thái] của [đối tượng] trong [phạm vi]
vi phạm [điều kiện] trong [cửa sổ hoặc số lần kiểm tra],
[người hoặc nhóm phụ trách] cần [hành động ban đầu].
```

Ví dụ:

```text
Khi độ sâu hàng đợi payment của production trung bình trong 5 phút
vượt 500 tác vụ, nhóm xử lý thanh toán kiểm tra tốc độ consumer,
độ trễ xử lý và lỗi phụ thuộc.
```

Câu này gợi ý một metric monitor vì đối tượng cần đánh giá là một đại lượng liên tục. Nếu yêu cầu đổi thành “ba lần kiểm tra liên tiếp đều không thể kết nối”, nguồn phù hợp hơn là trạng thái của service check đã có. Nếu yêu cầu là “có sự kiện capture_failed”, trước hết cần tìm nguồn ghi nhận sự kiện đó một cách rõ ràng.

## 2. Một quy trình chọn loại monitor

Dùng quy trình dưới đây như cách suy luận, không coi đó là thứ tự ưu tiên bắt buộc. Một hệ thống có thể dùng nhiều monitor cho các câu hỏi khác nhau.

```mermaid
flowchart TD
    A[Viết điều cần phát hiện] --> B{Dữ liệu trực tiếp là gì?}
    B -->|Giá trị số theo thời gian| C[Metric monitor]
    B -->|Trạng thái từ một check| D[Service check monitor]
    B -->|Sự kiện trong log| E[Logs monitor]
    B -->|Hành vi request trong APM| F{Cần đo điều gì?}
    F -->|Lưu lượng, lỗi, độ trễ| G[APM Metrics]
    F -->|Span có thuộc tính cụ thể| H[Trace Analytics]
    C --> I[Kiểm tra phạm vi và độ bao phủ]
    D --> I
    E --> I
    G --> I
    H --> I
    I --> J{Nguồn có đủ tin cậy?}
    J -->|Có| K[Chọn nhóm, cửa sổ và điều kiện]
    J -->|Chưa| L[Sửa hoặc bổ sung thu thập dữ liệu]
```

Trước khi cấu hình, xác định bốn điểm:

1. **Đơn vị quan sát:** một giá trị hàng đợi, một lần check, một log, một request hay một span?
2. **Phạm vi:** môi trường, dịch vụ, queue, host, region hoặc resource nào?
3. **Độ bao phủ:** nguồn có thấy mọi đối tượng cần bảo vệ không, hay chỉ một phần?
4. **Hành động:** cảnh báo này giúp người trực quyết định việc gì?

Nếu chưa biết đơn vị quan sát, rất dễ đặt ngưỡng sai. “Hơn 20 lỗi” có thể là 20 dòng stack trace của một request, 20 request bị lỗi hoặc 20 kết nối thất bại. Ba trường hợp đó có thể cần ba cách đo và ba hành động khác nhau.

## 3. Chọn metric monitor khi cần đánh giá một đại lượng số

Metric monitor phù hợp với các chuỗi số như lượng công việc còn chờ, mức sử dụng tài nguyên, số lần xử lý, tốc độ hoặc một phép tính từ metrics. Với cảnh báo ngưỡng, truy vấn được tổng hợp trong cửa sổ đánh giá rồi so với ngưỡng đã đặt. [Metric monitor](https://docs.datadoghq.com/monitors/types/metric/)

Những câu hỏi thường dẫn đến lựa chọn này:

- Queue có tích tụ công việc lâu hơn khả năng xử lý không?
- Một vùng lưu trữ có mức sử dụng cao đến mức cần can thiệp không?
- Số tác vụ xử lý thành công có giảm dưới mức cần thiết không?
- Giá trị đo được của một phụ thuộc có vượt giới hạn vận hành không?

### 3.1. Ví dụ độ sâu hàng đợi

Giả sử ứng dụng đã gửi gauge `learning.checkout.queue_depth`, đơn vị là số tác vụ, có tag `env` và `queue`. Mỗi queue có một nguồn đo có thẩm quyền; tên metric này do ví dụ tự đặt và sẽ không tự xuất hiện trong tài khoản.

Truy vấn minh họa:

```text
avg(last_5m):max:learning.checkout.queue_depth{env:prod} by {queue} > 500
```

Cách đọc:

- Chỉ lấy series có `env:prod`.
- Giữ kết quả riêng theo giá trị tag `queue`.
- `max:` là phép gộp các series cùng queue tại mỗi thời điểm.
- `avg(last_5m)` là phép tổng hợp theo thời gian trong 5 phút.
- So sánh kết quả với 500 tác vụ.

Nếu chỉ một nguồn đo đúng gửi dữ liệu cho mỗi queue thì việc gộp `max` không làm cộng dồn nhiều bản sao của cùng một số đo. Tuy vậy, nó cũng không tự sửa dữ liệu sai. Nếu hai collector báo hai giá trị khác nhau do đọc hai tập công việc khác nhau, cần xác định chúng đang đo cùng một queue hay hai phần riêng trước khi chọn phép tổng hợp.

Ví dụ đơn giản hóa có năm giá trị bằng khoảng cách thời gian như nhau:

```text
200, 300, 900, 300, 300
Trung bình = 400
Giá trị lớn nhất = 900
```

Với ngưỡng 500, điều kiện theo trung bình và theo giá trị lớn nhất cho kết quả khác nhau. Đây là phép tính minh họa; số điểm thật phụ thuộc tần suất gửi, rollup và cấu hình truy vấn. Không mô tả `avg(last_5m)` là “mọi điểm đều vượt ngưỡng trong 5 phút”.

### 3.2. Kiểm tra ý nghĩa trước khi chọn ngưỡng

Độ sâu 500 có nghiêm trọng hay không phụ thuộc tốc độ consumer và thời hạn xử lý. Với hệ thống xử lý hàng nghìn tác vụ mỗi giây, 500 có thể bình thường. Với tác vụ phải chờ nhiều phút, con số nhỏ hơn vẫn có thể gây ảnh hưởng.

Vì vậy, ghi lại lý do chọn metric:

```text
Mục tiêu: phát hiện backlog có khả năng kéo dài thời gian hoàn tất đơn.
Metric: gauge độ sâu queue, đơn vị tác vụ.
Phạm vi: production, từng queue có tên ổn định.
Lý do không chọn log count: một tác vụ có thể tạo nhiều log; log không
phải nguồn có thẩm quyền cho số tác vụ đang nằm trong queue.
Tín hiệu điều tra bổ sung: tuổi tác vụ cũ nhất, tốc độ consumer, lỗi xử lý.
```

Metric monitor có thể đánh giá metrics từ hạ tầng, integration, ứng dụng hoặc một nguồn đã chuyển đổi sang metric. Không nên phân loại chỉ theo tên “CPU” hay “ứng dụng”; điều quyết định là dữ liệu bạn đang truy vấn có phải metric và phép tính có đúng mục tiêu hay không.

## 4. Chọn service check monitor khi cần đánh giá trạng thái check

Service check biểu diễn kết quả của một phép kiểm tra. Check có thể do integration cung cấp hoặc được gửi theo cách tùy chỉnh; cần có check đang báo dữ liệu trước khi monitor có thể theo dõi nó. [Service checks](https://docs.datadoghq.com/extend/service_checks/)

Phân biệt ba việc:

- **Thực thi check:** một thành phần thử kết nối hoặc kiểm tra điều kiện rồi gửi kết quả.
- **Dữ liệu service check:** trạng thái cùng tag và thông tin liên quan được gửi tới Datadog.
- **Monitor:** đánh giá chuỗi trạng thái hoặc mức độ thất bại của nhóm check theo cấu hình.

Tạo monitor không tự cài một chương trình kiểm tra nghiệp vụ vào ứng dụng. Nếu chưa có dữ liệu check, cần thiết kế và triển khai phần thu thập phù hợp trước.

### 4.1. Ví dụ kiểm tra phụ thuộc

Giả sử môi trường thực hành có check tùy chỉnh `learning.checkout.dependency`, xác minh ứng dụng có thể kết nối tới một phụ thuộc. Check gửi trạng thái như `OK`, `WARN`, `CRITICAL` hoặc `UNKNOWN`, cùng tag nhận diện nguồn và đối tượng được kiểm tra.

Một yêu cầu minh họa:

```text
Phạm vi: env=prod, service=checkout-api.
Đối tượng check: phân biệt rõ nguồn kiểm tra và dependency.
Cảnh báo: sau 3 trạng thái CRITICAL liên tiếp cho cùng nhóm check.
Khôi phục: sau 2 trạng thái OK liên tiếp cho cùng nhóm check.
UNKNOWN: quyết định cách thông báo riêng; không diễn giải là OK.
```

Check Alert của Datadog có thể dùng số lần `CRITICAL` liên tiếp và số lần `OK` liên tiếp; Cluster Alert đánh giá tỷ lệ check ở một trạng thái trong nhóm. Chọn cách nào tùy việc cần phản ứng với từng đối tượng hay sự suy giảm của cả tập check. [Service Check Monitor](https://docs.datadoghq.com/monitors/types/service_check/)
### 4.2. Số lần check không phải độ dài cửa sổ metric

Nếu check chạy đều mỗi 30 giây, ba kết quả thất bại liên tiếp liên quan tới nhịp kiểm tra đó; không nên gọi cấu hình này là “lỗi liên tục trong ba phút”. Thời điểm phát hiện còn phụ thuộc lần chạy đầu tiên sau khi lỗi xảy ra, thời gian hoàn tất check, gửi dữ liệu và đánh giá monitor.

Cũng cần giữ đúng nhóm check. Nếu trộn kết quả từ nhiều host, trạng thái `OK` của host A có thể không trả lời câu hỏi host B đã phục hồi hay chưa. Trong ví dụ phụ thuộc, cần phân biệt nguồn quan sát và mục tiêu được kiểm tra, chẳng hạn `host` cùng tag `dependency`, nếu dữ liệu thực tế có các tag đó.

Một check kết nối thất bại cho biết phép thử thất bại từ vị trí quan sát đã cấu hình. Nguyên nhân có thể là phụ thuộc, mạng, DNS, thông tin xác thực hoặc chính nguồn chạy check. Cảnh báo không tự xác định được thành phần gây lỗi.

Một check `OK` cũng chỉ xác nhận điều kiện mà check đã kiểm tra. Nếu phép thử chỉ mở kết nối TCP, nó chưa xác minh thao tác ghi dữ liệu, luồng đăng nhập hoặc thanh toán. Muốn kiểm tra luồng từ bên ngoài, có thể cần một loại kiểm thử chủ động phù hợp, thay vì mở rộng ý nghĩa của một service check đơn giản.

Cuối cùng, không gửi thêm trạng thái và gửi `UNKNOWN` là hai tình huống khác nhau. Thiết kế cách xử lý thiếu dữ liệu cần tính đến khả năng nguồn chạy check đã ngừng hoạt động. Việc không nhận được `CRITICAL` chưa đủ để kết luận đối tượng khỏe.

## 5. Chọn logs monitor khi điều cần phát hiện được ghi rõ trong log

Logs monitor phù hợp khi ứng dụng hoặc hệ thống đã ghi lại sự kiện với trường đủ rõ để tìm và đếm: một loại giao dịch thất bại, một mã lỗi cụ thể hoặc số lượng đối tượng phân biệt xuất hiện trong log. Ngoài đếm log, Datadog còn hỗ trợ đánh giá số giá trị phân biệt của thuộc tính hoặc phép tổng hợp trên trường số. [Log Monitor](https://docs.datadoghq.com/monitors/types/log/)

### 5.1. Ví dụ sự kiện thất bại nghiệp vụ

Giả sử một sự kiện có cấu trúc như sau:

```json
{
  "service": "checkout-api",
  "env": "prod",
  "status": "error",
  "event": {
    "name": "payment_capture_failed"
  },
  "payment": {
    "provider": "provider-a"
  },
  "message": "Capture attempt failed"
}
```

Đây là schema minh họa. Hãy xác minh parser và pipeline thực tế đã giữ các trường này đúng tên và kiểu. Một chuỗi JSON nằm nguyên trong `message` chưa chắc đã trở thành các thuộc tính có thể truy vấn như mong đợi.

Truy vấn tìm kiếm minh họa, với điều kiện các tag và thuộc tính đã được xử lý đúng:

```text
env:prod service:checkout-api @event.name:payment_capture_failed
```

Yêu cầu có thể là:

```text
Đếm log phù hợp truy vấn trong 5 phút.
Phân nhóm theo payment.provider nếu trường đó đã có và số giá trị hữu hạn.
Cảnh báo khi số log vượt 10 trong một nhóm.
Người nhận kiểm tra lỗi provider, request bị ảnh hưởng và cơ chế retry.
```

Điều kiện trên đo **số log sự kiện**, chưa chắc là số giao dịch thất bại cuối cùng. Nếu một giao dịch retry ba lần và mỗi lần ghi một log, cùng một giao dịch có thể đóng góp ba bản ghi. Nếu cần số giao dịch phân biệt, cần ID phù hợp và cách đếm tương ứng; nếu cần kết quả cuối, nên dùng sự kiện thể hiện kết quả cuối thay vì sự kiện của từng lần thử.

Không dùng `status:error` đơn lẻ để suy ra ý nghĩa nghiệp vụ. Một số lỗi được xử lý và retry thành công; một số thất bại nghiệp vụ có thể được ghi ở mức khác. Chọn trường sự kiện hoặc mã kết quả được thống nhất với ứng dụng sẽ giúp yêu cầu rõ hơn.

### 5.2. Kiểm tra dữ liệu thật sự được monitor đánh giá

Theo tài liệu hiện tại, logs monitor chỉ đánh giá indexed logs thuộc Standard Tier; Flex Tier không được hỗ trợ. Do đó, thấy log trong một chế độ tìm kiếm không đủ để khẳng định monitor sẽ dùng được cùng tập dữ liệu. [Nguồn dữ liệu của Log Monitor](https://docs.datadoghq.com/monitors/types/log/#define-the-search-query)

Đối với log quan trọng cho cảnh báo, cần biết:

- Log có bị loại ở ứng dụng, Agent, pipeline hoặc điểm lọc trước ingest không?
- Log có vào đúng index và tier mà monitor hỗ trợ không?
- Exclusion filter hoặc sampling có làm thay đổi số lượng được giữ không?
- Quota indexing có thể làm ngừng thêm dữ liệu trong lúc sự cố không?
- Trường để lọc và phân nhóm có tồn tại nhất quán không?

Exclusion filters và quota của index có thể làm log không được indexed dù vẫn có mặt ở những đường xử lý khác. Vì vậy, ngưỡng đếm indexed logs cần được đánh giá cùng chính sách lưu trữ. [Indexes và exclusion filters](https://docs.datadoghq.com/logs/log_configuration/indexes/)

Ví dụ, khi thay chính sách từ giữ toàn bộ log sự kiện sang chỉ giữ một phần, cùng một ngưỡng đếm có thể không còn cùng ý nghĩa. Không tự động nhân số log quan sát với nghịch đảo tỷ lệ sampling để coi đó là số thật nếu chưa chứng minh cơ chế lấy mẫu, tính ổn định và phạm vi của phép ước lượng.

### 5.3. Khi nên chuyển tín hiệu log sang metric

Nếu yêu cầu là theo dõi một chỉ số tổng hợp lâu dài và không cần truy vấn nội dung bản ghi ở bước đánh giá, có thể cân nhắc tạo metric từ log rồi dùng metric monitor. Datadog có khả năng tạo log-based metrics từ luồng ingest; các metrics này được tính như custom metrics. [Tạo metrics từ ingested logs](https://docs.datadoghq.com/logs/log_configuration/logs_to_metrics/)

Ví dụ, tạo metric đếm sự kiện `payment_capture_failed` với các chiều hữu hạn như `env` và `payment.provider`. Sau đó giữ một tập log thích hợp để điều tra chi tiết khi metric báo động.

Đây là một thay đổi thiết kế dữ liệu, không chỉ thay tên monitor. Cần kiểm tra rằng metric mới có điểm dữ liệu thật, có đúng các tag cần dùng và không đếm trùng. Không dùng request ID, session ID hoặc giá trị liên tục không giới hạn làm chiều metric chỉ để phục vụ thông báo; số tổ hợp giá trị có thể tăng rất lớn.

Metric sinh từ log không khôi phục được sự kiện chưa từng được gửi tới điểm tạo metric. Nếu ứng dụng không ghi sự kiện hoặc nguồn thu thập đã bỏ nó từ trước, việc đổi loại monitor không giải quyết được lỗ hổng đó.

## 6. Chọn APM monitor khi câu hỏi gắn với hành vi request hoặc span

APM monitor có hai hướng cần phân biệt: APM Metrics cho lưu lượng, lỗi và độ trễ; Trace Analytics cho truy vấn dữ liệu span được indexed và đủ điều kiện đánh giá. [APM Monitor](https://docs.datadoghq.com/monitors/types/apm/)

### 6.1. APM Metrics cho sức khỏe dịch vụ hoặc resource

Một yêu cầu điển hình:

```text
Dịch vụ: checkout-api
Môi trường: prod
Resource: thao tác checkout có tên ổn định trong APM
Đại lượng: Error rate
Điều kiện minh họa: lớn hơn 5% trong cửa sổ 5 phút
Mục đích: phát hiện suy giảm thành công của request trong phạm vi đó
```

Một yêu cầu khác có thể đánh giá p99 latency. Chọn phân vị theo điều cần bảo vệ và kiểm tra đơn vị đang hiển thị, thay vì lấy trung bình độ trễ để kết luận về những request chậm nhất. Mọi con số ở đây là ví dụ; ngưỡng thật cần gắn với đặc điểm tải và mục tiêu vận hành.

Trước khi dùng APM Metrics, kiểm tra:

1. Đúng môi trường, dịch vụ, operation và resource cần theo dõi.
2. Instrumentation có bao phủ nhóm request cần bảo vệ không.
3. Trạng thái lỗi trong APM có cùng ý nghĩa với lỗi cần phát hiện không.
4. Lưu lượng đủ để đại lượng hoặc tỷ lệ được diễn giải có ích không.
5. Hệ thống có những endpoint hoặc luồng quan trọng chưa được instrument không.

Ví dụ, ứng dụng trả HTTP thành công nhưng payload chứa một mã từ chối nghiệp vụ. Tùy cách instrumentation và quy ước đánh dấu lỗi, sự kiện đó có thể không trở thành lỗi APM. Khi đó, một monitor tỷ lệ lỗi APM chưa chắc đo đúng yêu cầu “thanh toán bị từ chối”. Cần chọn tín hiệu nghiệp vụ phù hợp hoặc chuẩn hóa cách ghi nhận trước.

Với lưu lượng thấp, một lỗi trên hai request tương đương 50%; một lỗi trên hai nghìn request là 0,05%. Cả hai cùng có một lỗi nhưng ảnh hưởng và mức độ tin cậy của tỷ lệ khác nhau. Hãy xem cả số request và tỷ lệ, rồi quyết định chính sách theo mức quan trọng của luồng; không áp một ngưỡng tỷ lệ duy nhất một cách máy móc.

### 6.2. Không đồng nhất trace metrics với các trace đang xem được

Tài liệu Datadog phân biệt trace metrics với trace được giữ để tìm kiếm. Với cơ chế Datadog thông thường, ingestion sampling không làm trace metrics chỉ còn phản ánh số trace được giữ. Tuy nhiên, sampling từ trước điểm tạo metrics, chẳng hạn ở OpenTelemetry SDK, có thể làm metrics dựa trên dữ liệu đã lấy mẫu. [Trace Metrics và sampling](https://docs.datadoghq.com/tracing/metrics/metrics_namespace/)

Vì vậy, không đếm những trace đang hiển thị trong Explorer rồi coi đó là cùng tập với request metrics. Cũng không khẳng định mọi APM monitor luôn bao phủ mọi request của toàn hệ thống chỉ vì tài liệu nói trace metrics có thể được tính trước ingestion sampling. Phạm vi instrumentation và đường đi dữ liệu vẫn phải được xác minh.

Các tag tùy ý trên span cũng không tự động có mặt trong trace metrics. Nếu cần lọc theo một thuộc tính riêng như `payment.provider`, hãy xác định nó có sẵn trong nguồn metrics hay chỉ có trên span trước khi chọn hướng monitor. [Các tag của trace metrics](https://docs.datadoghq.com/tracing/metrics/metrics_namespace/)

### 6.3. Trace Analytics cho điều kiện trên span cụ thể

Giả sử bạn cần phát hiện các span gọi provider có thuộc tính `payment.provider=provider-a` và mã lỗi riêng. Dữ liệu đó có thể phù hợp với Trace Analytics nếu được instrument, gắn thuộc tính đúng và được giữ theo chính sách cần thiết.

Một thiết kế minh họa:

```text
Mục tiêu: phát hiện sự gia tăng span gọi provider có kết quả timeout.
Phạm vi: env=prod, service=checkout-api và đúng operation gọi provider.
Điều kiện lọc: provider và mã kết quả theo schema span thực tế.
Đơn vị đếm: span phù hợp, không mặc nhiên là request checkout phân biệt.
Dữ liệu cần có: các span thỏa điều kiện được giữ theo cơ chế đủ điều kiện.
```

Theo tài liệu hiện tại, Trace Analytics monitors đánh giá spans được giữ bởi custom retention filters, không dùng intelligent retention filter. Spans chỉ được indexed gián tiếp do cùng trace với span phù hợp trong trace-level retention filter cũng không được đánh giá. [Điều kiện retention của Trace Analytics monitor](https://docs.datadoghq.com/monitors/types/apm/#define-the-search-query)

Đây là lý do không nên sao chép một truy vấn có kết quả trong Explorer rồi mặc định monitor sẽ thấy mọi kết quả đó. Kiểm tra trực tiếp tập dữ liệu đủ điều kiện của monitor và chính sách retention liên quan.

Một request có thể tạo nhiều span gọi phụ thuộc do retry hoặc gọi song song. Nếu mục tiêu là tỷ lệ request checkout thất bại, dùng count của các span phụ thuộc để thay thế có thể làm sai tử số lẫn mẫu số. Khi mục tiêu là sức khỏe tổng thể dịch vụ, ưu tiên xem APM Metrics có trả lời đúng câu hỏi trước; khi cần điều kiện span riêng, thiết kế Trace Analytics với ý nghĩa và độ bao phủ được ghi rõ.
## 7. Bảng lựa chọn theo tình huống

Không có một loại monitor tốt nhất cho mọi tín hiệu. Bảng dưới trình bày quyết định trong từng điều kiện cụ thể; nếu dữ liệu thực tế khác, lựa chọn cũng có thể thay đổi.

| Nhu cầu | Lựa chọn ban đầu | Điều phải xác minh |
|---|---|---|
| Độ sâu queue tăng | Metric monitor | Metric thực sự đo công việc đang chờ, đơn vị và nguồn gửi đúng |
| Check tùy chỉnh kết nối thất bại liên tiếp | Service check monitor | Đã có check, nhóm đúng đối tượng, nhịp gửi và trạng thái rõ |
| Một mã lỗi nghiệp vụ xuất hiện trong log | Logs monitor | Schema ổn định, dữ liệu được indexed ở tier hỗ trợ, hiểu retry |
| Tỷ lệ lỗi request của dịch vụ tăng | APM Metrics | Đúng service/resource, lỗi được đánh dấu đúng, đủ phạm vi instrumentation |
| Độ trễ request tăng | APM Metrics hoặc metric độ trễ phù hợp | Chọn đúng nguồn, phân vị, đơn vị và cửa sổ |
| Span gọi phụ thuộc mang thuộc tính riêng có lỗi | Trace Analytics | Có thuộc tính và retention đủ điều kiện, biết đang đếm span |
| Cần chỉ số tổng hợp từ log nhưng không muốn phụ thuộc số log được indexed | Metric từ log rồi metric monitor | Điểm tạo metric thấy được sự kiện, tag hữu hạn, kiểm tra dữ liệu và chi phí |
| Không thấy log hoặc trace trong một thời gian | Chưa đủ thông tin để chọn | Phân biệt hết tải, mất telemetry, sai truy vấn, sampling và chính sách lưu |

Hai lựa chọn có thể trả lời hai tầng câu hỏi khác nhau. Chẳng hạn, APM Metrics báo người dùng đang gặp nhiều request lỗi; service check cho biết một phép kiểm tra kết nối đang thất bại; logs cung cấp mã lỗi để điều tra. Chúng bổ trợ nhau khi có mục đích riêng.

Không cần tạo ba cảnh báo cùng gửi thông báo khẩn cấp chỉ vì có đủ ba nguồn. Nếu tất cả cùng phản ánh một sự cố và không giúp quyết định hành động khác nhau, người trực sẽ nhận nhiều thông báo cho cùng một việc. Quyết định tín hiệu nào cần đánh thức người trực và tín hiệu nào phục vụ điều tra nên dựa vào ảnh hưởng và khả năng hành động.

## 8. Chọn đúng loại vẫn cần chọn đúng phạm vi và cách nhóm

Sau khi chọn loại monitor, việc cấu hình phạm vi có thể thay đổi ý nghĩa toàn bộ cảnh báo.

### 8.1. Phạm vi dữ liệu và nhóm cảnh báo là hai quyết định

`env:prod` là điều kiện chọn dữ liệu. `group by queue` là cách chia kết quả để đánh giá. Monitor tags dùng để tổ chức và tìm monitor không mặc nhiên bổ sung điều kiện lọc cho truy vấn dữ liệu.

Ví dụ, một monitor được gắn tag quản lý `env:prod` nhưng truy vấn không lọc production vẫn có thể đánh giá cả dữ liệu staging nếu nguồn truy vấn chứa chúng. Luôn đọc chính truy vấn hoặc các trường chọn phạm vi của monitor.

Với checkout, bạn có thể muốn một kết quả toàn dịch vụ hoặc một kết quả cho từng region. Hai câu hỏi khác nhau:

```text
Toàn dịch vụ: tỷ lệ lỗi của checkout-api/prod có vượt ngưỡng không?
Theo region: region nào của checkout-api/prod vượt ngưỡng?
```

Gộp toàn dịch vụ có thể làm một region ít lưu lượng nhưng lỗi nặng bị che bởi region lớn đang khỏe. Tách quá chi tiết có thể tạo nhiều nhóm ít dữ liệu và khó xử lý. Chọn nhóm mà người nhận có thể xác định và can thiệp, chẳng hạn queue, region hoặc một resource ổn định.

### 8.2. Không dùng ID biến đổi nhanh làm nhóm cảnh báo mặc định

Request ID, trace ID hoặc session ID hữu ích khi điều tra một bản ghi. Chúng thường không phải nhóm cảnh báo tốt cho vận hành liên tục vì mỗi giá trị có thể chỉ tồn tại ngắn và tạo số lượng nhóm rất lớn.

Với nguồn dựa trên log hoặc span, còn phải kiểm tra giới hạn nhóm của loại monitor. Một bảng kết quả chỉ hiện các nhóm hàng đầu không chứng minh mọi nhóm có thể có đều đã được theo dõi. Nếu cần bảo vệ một tập đối tượng xác định, dùng tag ổn định, phạm vi rõ và kiểm tra những đối tượng ít dữ liệu.

Không diễn giải tên “simple alert” thành bảo đảm rằng mọi dữ liệu đã được cộng thành đúng một đại lượng theo ý muốn. Hãy đọc phần mô tả chiến lược grouping trong giao diện của loại monitor đang cấu hình và xem kết quả preview. Lựa chọn nhóm truy vấn và lựa chọn nhóm thông báo cần khớp với mục tiêu.

## 9. Cửa sổ, thiếu dữ liệu và độ trễ thu thập

Một monitor cần ghi rõ cả điều kiện phát hiện và điều kiện để tin vào dữ liệu đánh giá.

| Yếu tố | Câu hỏi cần trả lời |
|---|---|
| Cửa sổ đánh giá | Quan sát trong khoảng nào là đủ để phát hiện sự cố có ý nghĩa? |
| Phép tổng hợp | Quan tâm mức trung bình, một đỉnh, tổng số lần hay tỷ lệ? |
| Tần suất và độ trễ gửi | Dữ liệu tới Datadog nhanh và đều đến mức nào? |
| Thiếu dữ liệu | Không có điểm là bình thường, chưa biết hay một sự cố riêng? |
| Khôi phục | Điều kiện nào chứng tỏ hiện tượng đã giảm hoặc check đã phục hồi? |
| Nhóm mới | Đối tượng vừa xuất hiện có đủ dữ liệu để đánh giá chưa? |

### 9.1. Không có dữ liệu không đồng nghĩa với không có lỗi

Nếu một service check ngừng gửi, monitor chưa có thêm bằng chứng rằng đối tượng đã khỏe. Nếu không có log lỗi, có thể ứng dụng hết lỗi, nhưng cũng có thể pipeline không gửi log. Nếu không có span phù hợp, có thể không có request, sai bộ lọc hoặc dữ liệu không được giữ theo chính sách cần thiết.

Các loại monitor và các phép tổng hợp có thể xử lý thiếu dữ liệu khác nhau. Đọc lựa chọn missing data trong cấu hình thật, rồi kiểm thử trường hợp nguồn ngừng gửi. Không áp một quy tắc “rỗng luôn bằng 0” cho cả metric, check, logs và APM. [Cấu hình monitor và điều kiện nâng cao](https://docs.datadoghq.com/monitors/configuration/)

Nếu mục tiêu là phát hiện mất telemetry, xác định riêng nguồn nào được kỳ vọng gửi theo lịch nào. Một ứng dụng không có request lúc nửa đêm không có nghĩa là đường thu thập bị hỏng. Ngược lại, một heartbeat theo lịch có thể giúp phân biệt nguồn còn hoạt động với nguồn đã im lặng, nếu được thiết kế và giám sát đúng.

### 9.2. Cửa sổ dài và ngắn có đánh đổi

Cửa sổ ngắn phản ứng sớm hơn với thay đổi nhưng có thể nhạy với dao động hoặc các nhóm ít dữ liệu. Cửa sổ dài làm kết quả ổn định hơn trong một số trường hợp, đồng thời có thể trì hoãn phát hiện và khôi phục.

Không tăng cửa sổ chỉ để làm hết cảnh báo nếu hiện tượng thật đang ảnh hưởng người dùng. Trước hết xem lại định nghĩa lỗi, dữ liệu trùng, phạm vi, phép tổng hợp và mức độ quan trọng của sự cố. Một ngưỡng sai hoặc nguồn đo sai không được sửa chỉ bằng cách đợi lâu hơn.

Với dữ liệu đến trễ, cần xem liệu cửa sổ đánh giá đã có đủ dữ liệu hay chưa. Evaluation delay, khi được loại monitor hỗ trợ, là một công cụ cấu hình; nó không làm bản ghi mất vĩnh viễn tự xuất hiện trở lại. Kiểm tra đường thu thập trước khi dùng delay để che một lỗ hổng dữ liệu.

## 10. Ví dụ tổng hợp: bảo vệ dịch vụ checkout

Giả sử checkout có API, queue xử lý thanh toán và một phụ thuộc dữ liệu. Nhóm đang cân nhắc bốn monitor sau:

| Câu hỏi | Nguồn chọn | Vai trò |
|---|---|---|
| Request checkout đang lỗi nhiều hơn mức chấp nhận? | APM Metrics | Phát hiện suy giảm ở request được instrument |
| Công việc thanh toán đang tích tụ? | Metric queue depth và dữ liệu liên quan | Phát hiện backlog |
| Có sự kiện capture_failed với mã cần xử lý? | Logs monitor trên log sự kiện có cấu trúc | Phát hiện tình huống nghiệp vụ cụ thể |
| Check kết nối từ ứng dụng tới phụ thuộc thất bại liên tiếp? | Service check | Xác minh điều kiện kết nối từ nguồn quan sát |

Trong một sự cố giả định, cả bốn tín hiệu có thể cùng thay đổi. Điều đó chưa chứng minh phụ thuộc là nguyên nhân gốc. Có thể lỗi mạng, thông tin xác thực hết hiệu lực, cấu hình ứng dụng hoặc lỗi provider đã làm công việc retry nhiều hơn.

Quy trình phản ứng có thể là:

1. Xác nhận môi trường, dịch vụ và thời gian cảnh báo.
2. Xem ảnh hưởng request cùng lưu lượng để hiểu quy mô.
3. Mở queue metrics để đánh giá công việc đang tồn đọng.
4. Xem trạng thái check từ từng nguồn quan sát.
5. Đọc log hoặc trace đại diện để tìm cơ chế phù hợp với các tín hiệu.
6. Ghi kết luận theo bằng chứng và thực hiện hành động trong quy trình vận hành.

Mỗi monitor nên có mô tả đủ để bước tiếp theo rõ ràng. Ví dụ:

```text
Tên: [prod] Checkout payment queue backlog

Điều được đo: độ sâu queue theo từng queue, đơn vị tác vụ.
Mục tiêu: phát hiện công việc tồn đọng có khả năng kéo dài thời gian xử lý.
Khi nhận cảnh báo:
- Xác nhận queue và cửa sổ đang vi phạm.
- So sánh tốc độ đưa vào, tốc độ xử lý và tuổi công việc cũ nhất.
- Kiểm tra lỗi consumer và phụ thuộc trong cùng thời gian.
Giới hạn: metric này không trực tiếp đo tỷ lệ request lỗi của API.
Liên kết: dashboard và runbook thật của nhóm, khi đã có.
```

Đây là mẫu nội dung mô tả, không phải payload API. Chỉ thêm người nhận hoặc kênh thật khi đã thống nhất việc định tuyến cảnh báo; một tài liệu học không cần chứa địa chỉ hay thông tin nhạy cảm.

## 11. Thực hành chọn loại monitor trước khi bật thông báo

Bài thực hành dùng dữ liệu đã có trong môi trường học hoặc một tập dữ liệu mô phỏng. Không cần làm hỏng dịch vụ hay thay đổi production để chứng minh đã hiểu cách chọn monitor.

### Bước 1: Viết bốn yêu cầu

Chọn một dịch vụ và viết một yêu cầu cho mỗi loại nguồn:

```text
Metric: đại lượng nào đang vượt hoặc xuống dưới mức cần chú ý?
Service check: trạng thái nào cần liên tiếp xuất hiện để hành động?
Logs: sự kiện nào được ghi rõ và cần đếm hoặc tổng hợp?
APM: cần theo dõi sức khỏe request hay một tập span có thuộc tính riêng?
```

Nếu hệ thống không có một loại nguồn, ghi `chưa có dữ liệu` cùng điều cần bổ sung. Không tạo một tên metric hoặc check rồi coi như nguồn đã tồn tại.

### Bước 2: Mở nguồn và chứng minh ý nghĩa

Với mỗi yêu cầu, tìm một cửa sổ có dữ liệu và ghi:

- Tên nguồn, đơn vị quan sát và đơn vị giá trị.
- Bộ lọc, nhóm và khoảng thời gian.
- Một ví dụ quan sát phù hợp với câu hỏi.
- Một giới hạn khiến kết luận có thể chưa đúng cho toàn hệ thống.

Ví dụ, với logs, chỉ ra được một request tạo nhiều dòng log hoặc xác nhận ứng dụng chỉ tạo đúng một sự kiện cuối cho mỗi giao dịch. Với APM, chỉ ra đang dùng request metrics hay các span được retained, thay vì chỉ ghi chung “dữ liệu APM”.

### Bước 3: Dựng cấu hình để xem trước

Trong khu vực tạo monitor của Datadog, chọn loại phù hợp và nhập phạm vi, phép tính, cửa sổ cùng ngưỡng minh họa. Dùng preview nếu được hỗ trợ để kiểm tra dữ liệu nguồn và trạng thái mà cấu hình hiện tại sẽ tạo ra. Evaluated Data Preview hỗ trợ các loại như Metric, Logs và APM; không giả định mọi loại check có cùng màn hình preview. [Preview khi cấu hình monitor](https://docs.datadoghq.com/monitors/configuration/#preview-graphs)

Đối với service check, đối chiếu dữ liệu trạng thái và nhóm có sẵn, rồi kiểm tra cách đếm thất bại/khôi phục. Nếu muốn thực sự lưu và kiểm thử thông báo, dùng monitor thử nghiệm cùng kênh đã được thống nhất cho môi trường học.

### Bước 4: Kiểm tra ba tình huống

| Tình huống | Điều cần kiểm tra |
|---|---|
| Dữ liệu bình thường | Kết quả không báo vi phạm ngoài ý muốn |
| Dữ liệu thể hiện hiện tượng mục tiêu | Đúng đối tượng và nhóm bị phát hiện |
| Nguồn không gửi hoặc không có bản ghi phù hợp | Hành vi thiếu dữ liệu được hiểu và phù hợp mục tiêu |

Có thể dùng lịch sử đã có hoặc dữ liệu mô phỏng để lập luận về các tình huống. Không coi một thông báo thử nghiệm gửi thành công là bằng chứng rằng truy vấn đang đo đúng sự cố.

### Bước 5: Ghi quyết định lựa chọn

```text
Yêu cầu cảnh báo:
Loại monitor đã chọn:
Dữ liệu thực sự được đánh giá:
Vì sao loại này trả lời đúng câu hỏi:
Một lựa chọn khác và lý do chưa dùng:
Phạm vi và cách nhóm:
Đơn vị, phép tổng hợp, cửa sổ và ngưỡng:
Hành vi thiếu dữ liệu:
Giới hạn sampling/indexing/instrumentation:
Người nhận và hành động đầu tiên, nếu đã thống nhất:
Kết quả kiểm tra:
```

Bạn đã đạt mục tiêu bài học khi giải thích được vì sao mỗi monitor đo đúng điều cần phát hiện, nó có thể bỏ sót điều gì và người nhận sẽ làm gì tiếp theo. Metric phù hợp với đại lượng số; service check phù hợp với trạng thái phép thử; logs phù hợp với sự kiện được ghi có cấu trúc; APM phù hợp với hành vi request hoặc span theo đúng nguồn được chọn. Giá trị của lựa chọn nằm ở mối liên hệ rõ ràng giữa câu hỏi, dữ liệu và hành động.