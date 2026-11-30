# Thiết kế dashboard theo câu hỏi vận hành và đối tượng sử dụng

Một dashboard hữu ích giúp người xem đưa ra quyết định. Nó cho biết hệ thống đang có vấn đề gì, ảnh hưởng tới đâu và nên mở bằng chứng nào tiếp theo. Số lượng biểu đồ hoặc mức độ đầy của màn hình không tự tạo ra giá trị đó.

Trong Datadog, dashboard có thể kết hợp metrics, logs, traces, trạng thái monitor, SLO và những nguồn phù hợp khác. Thiết kế cần bắt đầu từ người sử dụng và câu hỏi vận hành, sau đó mới chọn dữ liệu, phép tổng hợp và widget.

Bài học dùng dịch vụ Checkout của một cửa hàng demo. Tên metric, vùng, dữ liệu, ngưỡng và bố cục là ví dụ học tập; cần đối chiếu với hợp đồng telemetry của hệ thống khi áp dụng.

## 1. Viết quyết định mà dashboard phải hỗ trợ

Trước khi thêm widget, hoàn thành câu:

```text
Người xem __________ cần biết __________
để quyết định __________ trong khoảng thời gian __________.
```

Ví dụ:

```text
Người trực Checkout cần biết request có đang thất bại hoặc chậm,
vùng nào bị ảnh hưởng và điều gì vừa thay đổi,
để chọn hướng điều tra trong vài phút đầu của sự cố.
```

Câu này cụ thể hơn “dashboard cho Checkout”. Nó giúp chọn ưu tiên và loại bỏ biểu đồ không phục vụ công việc.

Một widget nên trả lời ít nhất một câu hỏi có thể nêu thành lời:

- Người dùng có đang gặp lỗi không?
- Độ trễ tăng từ thời điểm nào?
- Chỉ một vùng hay toàn bộ dịch vụ bị ảnh hưởng?
- Có deployment hoặc thay đổi cấu hình gần thời điểm đó không?
- Dependency nào đóng góp nhiều thời gian?
- Có đủ năng lực để phục vụ tải hiện tại không?
- Sau can thiệp, triệu chứng đã phục hồi chưa?

Nếu không giải thích được một widget giúp trả lời câu nào hoặc dẫn tới hành động nào, nên xem lại việc đưa nó vào màn hình chính.

## 2. Chọn đối tượng sử dụng chính

Một hệ thống có nhiều người xem nhưng họ không cần cùng một mức chi tiết.

| Người sử dụng | Quyết định cần hỗ trợ | Thời gian thường xem | Mức chi tiết phù hợp |
| --- | --- | --- | --- |
| Người trực dịch vụ | Có sự cố, phạm vi nào, điều tra ở đâu? | Hiện tại và trước/sau sự cố | Triệu chứng, vùng, dependency, liên kết trace/log |
| Owner dịch vụ | Thay đổi có làm dịch vụ tốt hoặc xấu đi? | Giờ, ngày, các lần triển khai | Phân bố latency, lỗi, phiên bản, tải |
| Đội nền tảng | Có thiếu năng lực hoặc lỗi hạ tầng chung? | Phút đến tuần | Cluster, node, tài nguyên, queue |
| Người quản lý độ tin cậy | Mục tiêu phục vụ và rủi ro đang thay đổi thế nào? | Tuần, tháng | SLO, error budget, xu hướng và tác động |
| Người quản lý chi phí | Chi phí đến từ workload nào? | Ngày, kỳ sử dụng | Usage, đơn vị công việc, phân bổ theo owner |

Bảng là gợi ý về nhu cầu, không quy định rằng một chức danh chỉ được xem một loại dữ liệu.

### 2.1. Tách màn hình khi câu hỏi và nhịp sử dụng khác nhau

Người trực cần nhìn một spike trong 15 phút. Người quản lý xu hướng cần so sánh nhiều tuần. Đặt tất cả lên cùng một trang mặc định có thể làm cả hai khó dùng.

Có thể tổ chức:

```text
Checkout Operations
  -> tình trạng hiện tại và đường điều tra

Checkout Release Review
  -> so sánh trước/sau triển khai

Checkout Reliability
  -> SLO, error budget và xu hướng dài hơn

Platform Capacity
  -> tài nguyên và giới hạn năng lực
```

Các dashboard liên kết với nhau, dùng cùng định nghĩa metric khi phù hợp. Không cần nhân bản mọi widget trên mọi trang.

Nếu dùng tab trong một dashboard, đặt tên theo công việc hoặc câu hỏi. Tab chỉ giúp tổ chức; nó không sửa một định nghĩa số liệu chưa rõ.

### 2.2. Xác định điều người xem đã biết

Một chuyên gia database hiểu lock wait; người trực toàn nền tảng có thể cần một mô tả ngắn và link runbook. Một mã lỗi nội bộ quen thuộc với tác giả có thể không có ý nghĩa với đội khác.

Dùng tên dễ hiểu, đơn vị rõ và ghi chú ngắn về điều cần làm khi bất thường. Không biến dashboard thành tài liệu dài, nhưng giữ đủ ngữ cảnh để người không tạo nó vẫn sử dụng được.

## 3. Tạo bản mô tả trước khi chọn widget

Một bản thiết kế ngắn cho bài mẫu:

```yaml
title: Checkout Operations
primary_audience: Người trực Checkout
purpose: Phát hiện tác động và thu hẹp hướng điều tra
owner: team-commerce
default_scope:
  env: prod
  service: checkout
  region: all
default_timeframe: 30 phút gần nhất
primary_questions:
  - Có request lỗi hoặc chậm không?
  - Vùng hoặc endpoint nào bị ảnh hưởng?
  - Triệu chứng bắt đầu khi nào?
  - Có thay đổi hoặc dependency liên quan không?
next_actions:
  - Mở trace cùng phạm vi và thời gian
  - Mở log lỗi liên quan
  - Mở runbook của đội
```

Đây là tài liệu thiết kế, không phải schema để import trực tiếp qua Datadog API.

Bổ sung các điều kiện về dữ liệu:

| Thành phần | Quyết định cần ghi |
| --- | --- |
| Request | Đếm request HTTP, giao dịch hay người dùng? |
| Failure | Status nào hoặc kết quả nghiệp vụ nào được xem là lỗi? |
| Latency | Đo tại client, gateway, service hay toàn journey? |
| Scope | Môi trường, service, region, endpoint nào? |
| Thời gian | Cửa sổ mặc định, timezone, độ trễ dữ liệu |
| Nguồn | Metric nào, APM stats hay indexed spans/logs? |
| Thiếu dữ liệu | Hiện unknown/no data hay có trường hợp hợp lệ bằng zero? |
| Điều tra tiếp | Link đi đâu và cần giữ những bộ lọc nào? |

Nếu chưa biết “failure” có nghĩa gì, thêm một query `status:error` chưa giải quyết được phần thiết kế.

## 4. Sắp xếp từ tác động tới bằng chứng

Một cấu trúc cho người trực:

```text
1. Phạm vi đang xem và tình trạng dữ liệu
2. Người dùng/request có bị ảnh hưởng?
3. Ảnh hưởng tập trung ở đâu?
4. Triệu chứng thay đổi theo thời gian ra sao?
5. Có thay đổi hoặc dependency liên quan?
6. Tài nguyên nào có thể giải thích triệu chứng?
7. Mở bằng chứng và runbook ở đâu?
```

Không cần bắt đầu bằng CPU chỉ vì đây là metric sẵn có. CPU cao có thể đi cùng tải hợp lệ; lỗi nghiệp vụ có thể xảy ra khi CPU bình thường.

Hướng dẫn dashboard của Datadog cũng nhấn mạnh phần tổng quan ưu tiên, nhóm widget có liên quan và tiêu đề/legend dễ đọc. Đây là cơ sở để bố trí thông tin, không phải yêu cầu mọi dashboard phải giống một template. [Datadog dashboard design guidelines](https://datadoghq.dev/integrations-core/guidelines/dashboards/).

### Bố cục học tập

```text
┌────────────────────────────────────────────────────────────┐
│ Checkout Operations | env=prod | service=checkout | 30m     │
│ Owner, phạm vi, định nghĩa lỗi ngắn, runbook                │
├──────────────────┬──────────────────┬──────────────────────┤
│ Request volume   │ Failure rate     │ Latency p95          │
│ + xu hướng ngắn  │ + số lỗi/tổng    │ + đơn vị             │
├────────────────────────────────────────────────────────────┤
│ Request / failure / latency theo cùng khoảng thời gian     │
├─────────────────────────────┬──────────────────────────────┤
│ Bảng region/endpoint        │ Deployment và thay đổi       │
│ volume, lỗi, tỷ lệ, latency  │ trong phạm vi liên quan      │
├─────────────────────────────┬──────────────────────────────┤
│ Dependency latency/errors   │ Capacity và saturation       │
├────────────────────────────────────────────────────────────┤
│ Link: traces | logs | service detail | runbook | notebook   │
└────────────────────────────────────────────────────────────┘
```

Đây là wireframe để thảo luận. Không phải mọi hệ thống cần đúng số ô hoặc cùng kích thước. Nếu dashboard phải xem từ xa trên TV, cần ít chữ và ít series hơn màn hình điều tra trên laptop.

## 5. Chuyển câu hỏi thành hợp đồng widget

Mỗi widget cần được hiểu như một phép đo có ngữ cảnh.

| Câu hỏi | Widget gợi ý | Dữ liệu cần đúng | Hành động tiếp theo |
| --- | --- | --- | --- |
| Có tải thực tế không? | Query Value và timeseries | Request count/rate của đúng service | Kiểm tra traffic drop hoặc nguồn dữ liệu |
| Có lỗi không? | Failure rate cùng số lỗi | Tử số/mẫu số cùng scope | Phân tách theo vùng/endpoint |
| Có chậm không? | Timeseries latency distribution | Phạm vi latency và percentile | Mở trace chậm/dependency |
| Ảnh hưởng tập trung ở đâu? | Table theo region/endpoint | Cùng group key, volume đủ ngữ cảnh | Chọn nhóm cần điều tra |
| Có gì vừa thay đổi? | Event overlay hoặc event list | Đúng service/env/time | So sánh deployment/config |
| Có thiếu năng lực không? | Resource/queue widgets | Tài nguyên thực sự phục vụ workload | Xem saturation, scaling, dependency |
| Dữ liệu có mới không? | Freshness/coverage khi có nguồn | Tín hiệu thu thập đáng tin cậy | Điều tra telemetry trước khi kết luận |

Datadog cung cấp nhiều widget và nguồn dữ liệu; chọn dạng thể hiện theo câu hỏi. Có thể bắt đầu từ preset rồi chỉnh theo mục đích, thay vì coi mọi widget có sẵn đều phải giữ. [Dashboard widgets](https://docs.datadoghq.com/dashboards/widgets/).

### 5.1. Hợp đồng một widget cụ thể

```text
Tên: Checkout failure rate — selected window
Câu hỏi: Có bao nhiêu request trong phạm vi bị xem là thất bại?
Tử số: Số request kết thúc với failure theo hợp đồng ứng dụng
Mẫu số: Tổng request hợp lệ trong cùng cửa sổ
Group: theo region khi cần phân tách
Đơn vị: %
Thời gian: cửa sổ được ghi trên widget/dashboard
Thiếu mẫu số: không đủ dữ liệu, không tự coi là 100% thành công
Điều tra: mở nhóm request lỗi của cùng region/time
```

Tên metric nội bộ chưa đủ làm tiêu đề. Người xem cần biết con số đại diện cho điều gì.

## 6. Chọn biểu đồ theo thao tác đọc

### 6.1. Query Value cho một số tổng hợp

Query Value có thể hiển thị giá trị cuối hoặc giá trị tổng hợp trên cửa sổ, chẳng hạn avg, sum, max hoặc last theo cấu hình. Nó không mặc định luôn là “ngay lúc này”. [Query Value Widget](https://docs.datadoghq.com/dashboards/widgets/query_value/).

Ví dụ cùng một chuỗi latency có thể tạo ra:

```text
Last: giá trị ở thời điểm cuối có dữ liệu
Avg: trung bình các điểm theo cấu hình
Max: đỉnh trong cửa sổ
Percentile: phân vị theo nguồn/chế độ được hỗ trợ
```

Đặt tiêu đề phản ánh phép đọc:

- “Checkout requests — tổng trong 30 phút”.
- “Checkout latency p95 — cửa sổ đang chọn”.
- “Queue depth — giá trị cuối”.
- “Queue depth — đỉnh trong 1 giờ”.

Không dùng cùng một tiêu đề “Queue” cho cả last và max rồi mong người xem tự phân biệt.

### 6.2. Timeseries cho diễn biến

Timeseries giúp nhìn thời điểm bắt đầu, xu hướng, đợt tăng ngắn và phục hồi. Datadog có rollup theo thời gian; điểm cuối chưa đủ dữ liệu có thể được hiển thị là partial data. [Timeseries Widget](https://docs.datadoghq.com/dashboards/widgets/timeseries/).

Khi mở rộng từ 15 phút sang 7 ngày, mức chi tiết có thể đổi. Một spike ngắn có thể bị làm mờ bởi tổng hợp. Không diễn giải “không thấy spike ở biểu đồ tuần” là “không từng có spike”.

Giữ trục thời gian của các biểu đồ cần so sánh thẳng hàng. Nếu một widget dùng khung giờ khác, ghi rõ để tránh nhìn nhầm tương quan.

### 6.3. Table để so sánh nhiều nhóm

Table phù hợp khi cần đặt volume, lỗi, tỷ lệ và latency cạnh nhau theo region, endpoint hoặc version.

Trong Datadog, các cột có thể được query độc lập rồi ghép theo group; giới hạn kết quả khác nhau có thể tạo N/A. Cần kiểm tra group key, limit và cột dùng để sắp xếp. [Table Widget](https://docs.datadoghq.com/dashboards/widgets/table/).

Một ô N/A không tự có nghĩa bằng zero. Có thể nhóm đó thiếu dữ liệu ở một query hoặc không nằm trong tập kết quả được lấy.

### 6.4. Top List và heatmap có mục đích riêng

Top List giúp tìm những nhóm đứng đầu theo một đại lượng đã chọn. Nó không chứng minh các nhóm ngoài top đều khỏe.

Heatmap hữu ích khi muốn thấy phân bố và các cụm độ trễ. Một con số p95 có thể che việc phân bố đổi thành hai nhóm rất khác nhau.

Không dùng nhiều series trên một biểu đồ chỉ vì query có thể trả về. Nếu người xem phải dò hàng chục màu, có thể cần table, top N hoặc phân tách dashboard.

## 7. Định nghĩa số liệu trước khi viết query

Giả sử ứng dụng demo phát ba custom metrics:

```text
shop.checkout.requests    COUNT         request hoàn tất
shop.checkout.failures    COUNT         request thuộc nhóm failure
shop.checkout.duration   DISTRIBUTION  duration theo giây
```

Đây là tên metric do ví dụ tự đặt. Chúng không phải tên metric Datadog tích hợp sẵn.

Tag được thiết kế:

```text
env
service
region
endpoint
version
```

`endpoint` dùng route đã chuẩn hóa, chẳng hạn `/checkout/:id`, thay vì đường dẫn chứa ID của từng đơn. Định danh từng request nên ở trace/log phù hợp.

### 7.1. COUNT và RATE phải được đọc đúng

Ví dụ query cho throughput:

```text
sum:shop.checkout.requests{$env,$service}.as_rate()
```

Ví dụ query số lượng theo khoảng tổng hợp:

```text
sum:shop.checkout.requests{$env,$service}.as_count()
```

Các modifier `as_count()` và `as_rate()` liên quan cách biểu diễn count/rate theo thời gian; dùng theo metric type và cách gửi dữ liệu thực tế. [Metric Type Modifiers](https://docs.datadoghq.com/metrics/custom_metrics/type_modifiers/).

Trong Query Value hiển thị tổng request của toàn cửa sổ, còn phải chọn đúng phép tổng hợp thời gian. Một điểm count của một bucket không tự là tổng 30 phút.

### 7.2. Tỷ lệ lỗi cần cùng tập request

Định nghĩa mong muốn:

```text
Failure rate trong cửa sổ
    = 100 × tổng failure requests trong cửa sổ
            / tổng requests trong cùng cửa sổ
```

Tử số và mẫu số cần cùng môi trường, service, region, thời gian và quy tắc loại trừ. Nếu tử số chỉ prod nhưng mẫu số gồm staging, tỷ lệ sẽ bị làm thấp sai.

Cũng cần thống nhất request bị từ chối hợp lệ, lỗi xác thực, timeout hoặc hủy request có thuộc “failure” đang bảo vệ hay không. Không để định nghĩa thay đổi âm thầm giữa dashboard và SLO.

### 7.3. Không lấy trung bình đơn giản của các tỷ lệ

Ví dụ trong cùng cửa sổ:

| Region | Tổng requests | Failures | Failure rate |
| --- | --- | --- | --- |
| region-a | 10.000 | 50 | 0,5% |
| region-b | 100 | 20 | 20% |

Tỷ lệ toàn hệ thống:

```text
100 × (50 + 20) / (10.000 + 100)
    ≈ 0,693%
```

Trung bình đơn giản của `0,5%` và `20%` là `10,25%`, không phải tỷ lệ toàn hệ thống.

Đồng thời, con số toàn hệ thống khoảng `0,693%` có thể che việc region-b đang lỗi 20%. Vì vậy cần cả tổng quan lẫn phân tách.

Table nên có volume và số lỗi cạnh tỷ lệ. Một nhóm 1/1 lỗi và một nhóm 2.000/10.000 lỗi có cùng nhu cầu xem xét khác nhau tùy tác động, không nên ưu tiên chỉ bằng một con số phần trăm.

### 7.4. Phân vị cần nguồn dữ liệu phù hợp

Không lấy trung bình p95 của các Pod để gọi là p95 toàn service. Muốn phân vị toàn tập, cần cách thu thập/tổng hợp giữ được phân bố phù hợp.

Datadog distribution metric hỗ trợ tính percentile trên dữ liệu phân bố khi cấu hình query tương ứng được bật. [Distributions](https://docs.datadoghq.com/metrics/distributions/).

Với metric duration của ví dụ, một query minh họa:

```text
p95:shop.checkout.duration{$env,$service}
```

Đảm bảo metric thực sự là distribution và có hỗ trợ percentile cần dùng. Không đổi một gauge trung bình thành p95 chỉ bằng cách đổi chữ trên tiêu đề.

## 8. Giữ ngữ nghĩa thời gian nhất quán

Một dashboard có ít nhất bốn lớp thời gian cần hiểu:

| Lớp | Câu hỏi |
| --- | --- |
| Khoảng xem | Đang xem 30 phút, 24 giờ hay một khoảng cố định? |
| Bucket/rollup | Mỗi điểm biểu diễn khoảng bao lâu? |
| Tổng hợp widget | Con số lớn là last, sum, avg, max hay percentile? |
| Độ mới dữ liệu | Dữ liệu mới nhất thực sự tới khi nào? |

Bản thân tốc độ refresh giao diện không chứng minh dữ liệu bên dưới mới ở cùng nhịp. Datadog thay refresh rate theo timeframe và kiểu chia sẻ. [Dashboard refresh rate](https://docs.datadoghq.com/dashboards/#refresh-rate).

### 8.1. Global time và thời gian riêng của widget

Ví dụ dashboard vận hành dùng 30 phút gần nhất, trong khi widget SLO cố định 30 ngày. Điều đó có thể hữu ích nếu ghi rõ:

```text
SLO availability — 30 ngày
Request failure rate — cửa sổ dashboard
```

Không để hai widget trông như cùng thời gian rồi so trực tiếp chúng.

Khi điều tra một sự cố, chọn khoảng cố định bao trùm trước, trong và sau sự cố. Nếu vẫn để “last 30 minutes” trong lúc viết báo cáo, nội dung biểu đồ sẽ tiếp tục trượt theo thời gian.

### 8.2. Timezone và mốc thay đổi

Ghi rõ timezone khi phối hợp nhiều đội hoặc lưu bằng chứng:

```text
09:20 UTC+7: bắt đầu tăng lỗi
09:16 UTC+7: deployment candidate
09:28 UTC+7: can thiệp
```

Các mốc trên là dữ liệu giả định. Việc deployment xảy ra trước lỗi tạo một giả thuyết cần điều tra, chưa tự chứng minh nguyên nhân.

Nếu dùng so sánh cùng giờ hôm trước hoặc tuần trước, xem tính tương đồng của traffic, ngày làm việc và khung thời gian. Một ngày nghỉ có thể không phải đường cơ sở phù hợp.

### 8.3. Trạng thái hiện tại khác lịch sử cửa sổ

Một Query Value `last` có thể đã bình thường sau khi phục hồi, trong khi failure rate tổng 30 phút vẫn cao. Hai số không mâu thuẫn nếu có tên và thời gian rõ.

Ngược lại, một số trung bình 24 giờ tốt có thể che một sự cố đang diễn ra trong vài phút gần nhất. Chọn default time theo quyết định của người sử dụng.

## 9. Template variables phải áp dụng đúng widget và đúng nguồn

Datadog template variables cho phép lọc hoặc nhóm widget động, đặt giá trị mặc định và lưu saved view. Khi thêm biến, chọn các widget được áp dụng. [Template Variables](https://docs.datadoghq.com/dashboards/template_variables/).

Bộ biến tối thiểu cho bài mẫu:

```text
env      -> mặc định prod
service  -> mặc định checkout
region   -> mặc định tất cả vùng cần quan sát
```

Không thêm mọi tag vào header. Mỗi biến cần phục vụ một thao tác thường dùng hoặc thu hẹp phạm vi quan trọng.

### 9.1. Đổi bộ lọc chưa chắc mọi widget đã đổi

Một dashboard có thể chứa:

- Metric dùng tag `service`.
- Logs dùng cùng tên service.
- Events được gắn tag chưa đầy đủ.
- Metric cluster không có tag service.
- Widget dùng timeframe hoặc query cố định.

Khi đổi `service`, phải biết widget nào đổi và widget nào giữ ngữ cảnh chung. Nếu tài nguyên cluster là nền chung của nhiều dịch vụ, có thể giữ widget đó nhưng ghi rõ phạm vi.

Không ép một filter không có trong nguồn rồi để widget trống mà không giải thích. Cũng không để một widget vẫn xem toàn bộ production trong khi tiêu đề khiến người xem tưởng nó chỉ còn Checkout.

### 9.2. Biến và giá trị biến

Trong query metric, biến như `$env` có thể áp dụng tag đã chọn. Khi cần riêng phần value cho một trường khác, dùng cú pháp phù hợp như `$env.value` theo nguồn và chức năng.

Với nhiều nguồn, kiểm tra bằng preview và một tập dữ liệu đã biết. Đừng suy rằng cùng tên biến sẽ tự chuyển mọi schema và tag của mọi sản phẩm.

### 9.3. Wildcard là phạm vi thật

Giá trị `*` thường mở rộng phạm vi xem. Nếu người trực quên đang xem mọi service hoặc mọi môi trường, có thể đọc một con số tổng không liên quan tới incident.

Mô tả ở đầu dashboard nên thể hiện phạm vi đang chọn. Saved view có thể giúp mở nhanh một góc nhìn thường dùng, nhưng vẫn cần kiểm tra filter khi chuyển sang điều tra khác.

Template variable là công cụ truy vấn, không phải ranh giới bảo mật. Không dùng dropdown chỉ có vài giá trị như bằng chứng rằng người xem không truy cập được dữ liệu khác.

## 10. Kết hợp metrics, logs, traces và thay đổi

### 10.1. Mỗi nguồn cung cấp một loại bằng chứng

| Nguồn | Giá trị chính cho dashboard vận hành |
| --- | --- |
| Metrics | Xu hướng và phép tổng hợp theo định nghĩa đã thiết kế |
| APM | Request, dependency và cấu trúc thực thi |
| Logs | Chi tiết sự kiện, lỗi và ngữ cảnh |
| RUM | Trải nghiệm phía người dùng thật theo phạm vi thu thập |
| Synthetic | Hành trình kiểm tra từ vị trí và cấu hình xác định |
| SLO | Mục tiêu phục vụ cùng ngân sách lỗi theo định nghĩa |
| Events | Deployment, cấu hình, thay đổi hạ tầng hoặc mốc vận hành |

Không bắt mọi nguồn phải trả cùng một count. Nếu log bị lọc hoặc indexed traces chỉ giữ một tập request, số bản ghi nhìn thấy có thể khác metric request toàn tập.

Trước khi ghép một tỷ lệ từ hai nguồn, kiểm tra chúng có cùng đơn vị, phạm vi, sampling, retention và định nghĩa hay không. Có thể đặt hai nguồn cạnh nhau để điều tra, nhưng phép chia cần một quan hệ dữ liệu hợp lệ.

### 10.2. Overlay giúp đặt giả thuyết

Timeseries có thể dùng event overlay để đặt mốc thay đổi cạnh tín hiệu vận hành. [Timeseries event overlay](https://docs.datadoghq.com/dashboards/widgets/timeseries/#event-overlay).

Ví dụ lỗi tăng sau deployment v42:

```text
Quan sát:
  failure rate tăng sau mốc deployment.

Giả thuyết:
  v42 hoặc thay đổi đi kèm có thể liên quan.

Cần thêm:
  phân tách version, region, endpoint;
  trace/log lỗi;
  thay đổi dependency;
  diễn biến sau can thiệp.
```

Không đổi tiêu đề biểu đồ thành “Deployment gây lỗi” chỉ từ vị trí hai mốc.

### 10.3. Logs trên dashboard cần vừa đủ

Một log stream lỗi có thể hỗ trợ nhìn nhanh dấu hiệu. Tuy nhiên, một vùng log lớn không có filter hoặc grouping có thể cuốn trôi thông tin quan trọng và chiếm màn hình.

Dùng dashboard để thấy mẫu lỗi hoặc một số trường cần thiết, sau đó mở Log Explorer để phân tích sâu hơn. Không cần sao chép mọi chi tiết điều tra lên màn hình tổng quan.

## 11. Thiết kế đường đi từ widget tới hành động

Một dashboard vận hành nên có đường điều tra:

```mermaid
flowchart TD
    O["Tổng quan Checkout"]
    G["Region/endpoint bị ảnh hưởng"]
    T["Trace và dependency liên quan"]
    L["Log lỗi trong cùng phạm vi"]
    I["Hạ tầng phục vụ workload"]
    R["Runbook và owner"]
    N["Notebook lưu điều tra"]

    O --> G
    G --> T
    G --> L
    T --> I
    O --> R
    T --> N
    L --> N
```

Datadog context links nối widget tới các trang liên quan và có thể mang filter, nhóm được chọn và thời gian theo kiểu widget. [Context Links](https://docs.datadoghq.com/dashboards/guide/context-links/).

Khi kiểm tra link, xác nhận:

- Đúng môi trường và service.
- Đúng region/endpoint được chọn.
- Đúng khoảng thời gian cần điều tra.
- Không mất một filter quan trọng.
- Người sử dụng thực tế có quyền mở đích.
- Có dữ liệu tại đích hoặc biết giới hạn retention/sampling.

Đối với timeseries, link từ một điểm có thể chỉ tập trung vào bucket thời gian đó. Nếu cần thêm bối cảnh trước/sau, mở rộng cửa sổ có chủ đích.

Không dùng một URL trang chủ chung thay cho mọi link. Người trực không nên phải gõ lại toàn bộ scope sau mỗi lần chuyển màn hình.

### Ghi chú hành động ngắn

Một note cạnh bảng vùng có thể là:

```text
Ưu tiên nhóm có số failure đáng kể hoặc tác động quan trọng.
Chọn region/endpoint rồi mở traces và logs cùng thời gian.
Nếu không có dữ liệu mới, kiểm tra telemetry trước khi kết luận đã phục hồi.
```

Note hướng dẫn cách đọc và bước tiếp theo, không thay thế runbook đầy đủ.

## 12. Phân biệt dashboard, monitor và Notebook

### 12.1. Dashboard để nhìn và điều tra

Dashboard giúp khám phá dữ liệu, đổi scope và quan sát mối quan hệ. Màu đỏ của một widget theo conditional formatting chưa tự tạo một thông báo trực vận hành.

### 12.2. Monitor để đánh giá và thông báo theo quy tắc

Monitor có cửa sổ, grouping, điều kiện No Data, thời gian đánh giá và chính sách thông báo riêng. Không mặc định một đường biểu đồ vượt màu sẽ tương đương monitor đang Alert.

Nếu dashboard và monitor dùng cùng một khái niệm, giữ định nghĩa nhất quán và ghi rõ khác biệt thời gian hoặc phép tổng hợp. Khi hai nơi có kết quả khác, kiểm tra query và phạm vi trước khi kết luận một bên sai.

### 12.3. Notebook để giữ lập luận và bằng chứng

Datadog Notebook kết hợp nội dung văn bản với đồ thị, phù hợp điều tra, runbook và postmortem. Có thể dùng thời gian chung hoặc thời gian cục bộ cho graph. [Notebooks](https://docs.datadoghq.com/notebooks/).

Ví dụ khi incident xảy ra:

```text
Dashboard:
  phát hiện region-b có lỗi.

Notebook:
  ghi mốc sự cố, scope, giả thuyết,
  graph với thời gian cố định,
  link trace/log và kết quả can thiệp.
```

Một dashboard live thay đổi theo thời gian không tự lưu đầy đủ câu chuyện điều tra. Nếu cần bằng chứng cho postmortem, giữ mốc thời gian, query, filter và kết luận có thể kiểm tra lại.

Notebook cũng không tự bảo đảm nội dung graph bất biến mãi mãi. Retention và dữ liệu nguồn vẫn ảnh hưởng việc mở lại; cần chuẩn bị bằng chứng theo quy trình của đội.

## 13. Thiết kế màu sắc, trục và tiêu đề để tránh hiểu sai

### 13.1. Màu phải có ý nghĩa ổn định

Nếu đỏ biểu thị tình trạng cần chú ý, không dùng đỏ ngẫu nhiên cho một service bình thường ở biểu đồ khác mà không có legend.

Không chỉ dựa vào màu. Hiển thị tên, giá trị, đơn vị và trạng thái hoặc ngưỡng khi cần. Người xem có thể dùng màn hình khác, chế độ sáng/tối hoặc gặp khó khăn khi phân biệt màu.

Một biểu đồ nhiều service có thể dùng màu nhất quán theo nhóm. Conditional formatting lại dùng màu theo trạng thái. Hai mục đích nên được hiểu rõ.

### 13.2. Ngưỡng cần gắn với đại lượng đang hiển thị

Ngưỡng của failure rate không tự là ngưỡng của số failure. Ngưỡng trên giá trị raw cũng có thể khác con số đã autoformat.

Ví dụ metric latency lưu theo giây:

```text
Raw value: 0,5 giây
Hiển thị:  500 ms
```

Quy tắc conditional formatting cần theo đơn vị mà tính năng yêu cầu; Datadog Query Value dùng raw value cho quy tắc này. [Query Value visual formatting rules](https://docs.datadoghq.com/dashboards/widgets/query_value/#visual-formatting-rules).

Nếu nhập `500` khi raw unit là giây, widget có thể tô màu sai nghiêm trọng.

### 13.3. Trục không được tạo tương quan giả

Đặt CPU phần trăm và latency mili giây trên cùng trục có thể khó hiểu. Dùng panel riêng hoặc trục/đơn vị được ghi rõ.

Autoscale cũng có thể làm một thay đổi nhỏ trông rất lớn khi trục Y bị cắt hẹp. Với so sánh nhiều panel, xem chúng có dùng cùng thang hay không.

Không cần cố định mọi trục từ zero trong mọi tình huống. Quan trọng là người đọc hiểu thang đo và không dùng khác biệt hình ảnh làm bằng chứng định lượng sai.

### 13.4. Tiêu đề nên chứa phép đọc

Ví dụ tốt hơn tên metric thô:

```text
Checkout requests — req/s
Checkout failures — số trong cửa sổ
Checkout failure rate — % request
Checkout latency p95 — ms
Payment dependency latency — p95
Queue depth — last value
```

Nếu một widget cố định 30 ngày hoặc chỉ xem một vùng, đưa thông tin đó vào tên hoặc mô tả. Không buộc người xem phải mở editor mới biết con số nói gì.

## 14. Đọc zero, No Data và dữ liệu cũ khác nhau

| Trạng thái | Có thể có nghĩa | Không nên tự kết luận |
| --- | --- | --- |
| Zero đo được | Có nguồn báo cáo giá trị bằng không | Hệ thống khỏe trong mọi chiều |
| No Data | Không có dữ liệu trong phạm vi/query | Không có request lỗi |
| N/A trong bảng | Query/cột không có nhóm tương ứng | Giá trị của nhóm bằng zero |
| Điểm cuối cũ | Nguồn ngừng gửi hoặc dữ liệu đến chậm | Trạng thái hiện tại giống điểm cũ |
| Partial bucket | Khoảng tổng hợp chưa hoàn tất | Traffic vừa giảm theo đúng phần nhìn thấy |

Ví dụ request volume biến mất và failure rate không có điểm mới. Không nên ghi “0% failure — healthy”. Có thể ứng dụng không nhận traffic, telemetry bị mất hoặc scope sai.

Một nguồn failure count chỉ phát khi có lỗi có hành vi khác nguồn phát zero đều đặn khi không có lỗi. Hãy hiểu hợp đồng emit dữ liệu trước khi điền zero vào khoảng trống.

Nếu áp dụng interpolation hoặc default zero, ghi lý do và kiểm chứng hậu quả. Việc biến mọi khoảng trống thành zero có thể làm dashboard đẹp hơn nhưng mất tín hiệu thu thập bị gián đoạn.

Có thể thêm thông tin freshness/coverage nếu hệ thống có nguồn phù hợp. Đừng tạo một nhãn “data fresh” cố định không dựa trên phép đo.

## 15. Kiểm chứng thiết kế bằng tình huống vận hành

Kiểm tra dashboard theo công việc người xem phải làm, không chỉ theo việc widget có render.

### Tình huống A: Lỗi chỉ ở một region

Dữ liệu mẫu có region-b failure rate 20%, vùng khác thấp hơn.

Cần xác nhận người trực:

1. Thấy dấu hiệu tác động từ trang đầu.
2. Tìm được region-b.
3. Thấy số request/số lỗi cạnh tỷ lệ.
4. Mở trace/log đúng region và thời gian.
5. Không bị một số trung bình toàn hệ thống che mất phạm vi nhỏ.

### Tình huống B: Vừa phục hồi sau sự cố

Last value đã bình thường nhưng cửa sổ 30 phút còn lỗi.

Cần xác nhận người xem phân biệt hiện tại và lịch sử, mở được biểu đồ diễn biến và không coi hai số là mâu thuẫn.

### Tình huống C: Không còn dữ liệu

Chọn một scope không có dữ liệu hoặc dùng môi trường học tập đã ngừng phát metric.

Cần xác nhận dashboard hiển thị thiếu dữ liệu có thể nhận biết, không tự tô xanh mọi ô.

### Tình huống D: Một widget bỏ sót filter

Đổi từ prod sang staging.

Cần kiểm tra từng nhóm widget, đặc biệt events, logs và metric tài nguyên chung. Nếu một panel giữ toàn cluster, nó phải thể hiện đúng phạm vi.

### Tình huống E: Người khác dùng dashboard

Nhờ một người không tạo dashboard thực hiện một nhiệm vụ:

```text
Xác định region có vấn đề trong khoảng 09:15–09:30,
nêu bằng chứng và mở một request lỗi liên quan.
```

Quan sát chỗ họ phải hỏi lại, hiểu sai đơn vị hoặc mất filter. Đó là dữ liệu để sửa thiết kế.

Không đặt một ngưỡng thời gian sử dụng tùy ý rồi coi nó là tiêu chuẩn chung. Mục tiêu là giảm thao tác và tăng khả năng ra quyết định đúng trong bối cảnh của đội.

## 16. Quản lý quyền và vòng đời dashboard

### 16.1. Owner và nguồn định nghĩa

Ghi owner, mục đích, phạm vi và nơi báo lỗi định nghĩa. Khi service đổi tên, schema tag thay đổi hoặc metric được thay thế, dashboard cần được cập nhật.

Giữ một nguồn định nghĩa cho khái niệm quan trọng như failure rate. Nếu mỗi dashboard dùng một cách tính khác nhau mà không có lý do, người sử dụng sẽ mất niềm tin.

### 16.2. Quyền sửa khác quyền xem

Datadog có cấu hình quyền trên dashboard; giới hạn quyền sửa không tự đồng nghĩa đã chặn mọi người xem nội dung. Cần kiểm tra quyền xem dashboard, quyền dữ liệu và khả năng mở các link đích theo môi trường tổ chức. [Dashboard permissions](https://docs.datadoghq.com/dashboards/configure/#permissions).

Template variables không thay thế kiểm soát truy cập. Một dashboard chỉ hiện service của một đội do default filter không phải bằng chứng dữ liệu đội khác đã được bảo vệ.

### 16.3. Chia sẻ ngoài tổ chức là quyết định riêng

Datadog có các hình thức chia sẻ dashboard/graph ra ngoài. Khi cần dùng, chọn cách chia sẻ phù hợp dữ liệu và quyền được cấp. [Dashboard sharing](https://docs.datadoghq.com/dashboards/sharing/).

Đối với bài học này, công việc là thiết kế dashboard; không có yêu cầu tạo link public, gửi báo cáo hoặc publish dashboard.

Khi áp dụng, tránh đưa raw log, tên khách hàng, request ID hoặc dữ liệu nội bộ nhạy cảm vào màn hình dành cho đối tượng không cần chúng. Có thể tạo góc nhìn tổng hợp phù hợp thay vì chia sẻ nguyên trang điều tra.

### 16.4. Giữ dashboard còn dùng được

Một lịch review theo nhu cầu của đội nên kiểm tra:

- Query và metric còn tồn tại.
- Default scope còn phù hợp.
- Owner/runbook còn đúng.
- Link mở được và giữ ngữ cảnh.
- Số liệu có được đối chiếu với định nghĩa hiện hành.
- Widget còn phục vụ câu hỏi nào.
- Các bản clone có bị lệch định nghĩa.
- Một thay đổi dashboard có ảnh hưởng người sử dụng khác không.

Datadog có version history trong cấu hình dashboard; dùng cơ chế quản lý thay đổi phù hợp với cách tổ chức vận hành. [Dashboard configuration](https://docs.datadoghq.com/dashboards/configure/).

Không giữ một widget lỗi vĩnh viễn chỉ vì nó từng được template tạo ra. Ghi rõ dữ liệu chưa có hoặc loại bỏ khi nó không còn phục vụ mục tiêu.

## 17. Mẫu thiết kế Checkout Operations hoàn chỉnh

| Vị trí | Nội dung | Câu hỏi trả lời | Giới hạn cần ghi |
| --- | --- | --- | --- |
| Header | Owner, env/service/region, timeframe, runbook | Đang xem gì và ai chịu trách nhiệm? | Scope hiện tại |
| Tổng quan 1 | Request volume/rate | Có tải và tải đổi thế nào? | Request không đồng nghĩa user |
| Tổng quan 2 | Failure count/rate | Có request thất bại không? | Định nghĩa failure và mẫu số |
| Tổng quan 3 | Latency p95 | Trải nghiệm request có chậm không? | Điểm đo và nguồn phân bố |
| Diễn biến | Timeseries cùng thời gian | Bắt đầu, đỉnh và phục hồi khi nào? | Rollup/partial data |
| Phân tách | Table region/endpoint | Nhóm nào bị ảnh hưởng? | Volume và giới hạn top/query |
| Thay đổi | Events/deployment | Có gì vừa thay đổi? | Correlation chưa là nguyên nhân |
| Dependency | Latency/errors của payment/inventory | Có phần phụ thuộc liên quan không? | Phạm vi gọi và sampling |
| Capacity | Queue, CPU/memory hoặc tín hiệu liên quan | Có dấu hiệu saturation không? | Tài nguyên chung hay riêng |
| Điều tra | Traces/logs/notebook/runbook links | Làm gì tiếp? | Quyền và retention |

Nếu một ô không có dữ liệu, không tự chế một metric thay thế chỉ để đủ bố cục. Ghi nhận khoảng trống telemetry và quyết định bổ sung theo giá trị vận hành.

Các widget trên có thể bắt đầu bằng ít panel rồi mở rộng sau khi người sử dụng kiểm chứng. Một dashboard nhỏ trả lời rõ vài câu hỏi có thể được dùng thường xuyên hơn một trang lớn khó đọc.

## 18. Bài thực hành từ câu hỏi tới bản thiết kế

### Bước 1: Chọn người sử dụng chính

Chọn người trực, owner dịch vụ hoặc người xem xu hướng. Viết quyết định và khoảng thời gian cần hỗ trợ.

Sản phẩm cần có: một câu mô tả mục đích đủ cụ thể để loại bỏ widget không liên quan.

### Bước 2: Viết các câu hỏi theo thứ tự

Với người trực, bắt đầu từ tác động, phạm vi, thời điểm và hướng điều tra. Với người xem xu hướng, bắt đầu từ mục tiêu phục vụ và thay đổi qua thời gian.

Sản phẩm cần có: danh sách ưu tiên, không phải danh sách metric sẵn có.

### Bước 3: Lập hợp đồng widget

Với mỗi câu hỏi, ghi nguồn, query scope, đơn vị, phép tổng hợp, thời gian, cách đọc thiếu dữ liệu và hành động tiếp theo.

Chọn ít nhất một tỷ lệ và kiểm tra tử số/mẫu số bằng dữ liệu mẫu có thể tính tay.

### Bước 4: Chọn bố cục và bộ lọc

Vẽ wireframe; đặt default scope/time. Nêu rõ widget nào dùng thời gian hoặc phạm vi riêng.

Sản phẩm cần có: bản thiết kế mà người khác hiểu được dù chưa mở editor Datadog.

### Bước 5: Áp dụng vào Datadog trong môi trường học tập

Tạo dashboard hoặc clone preset phù hợp, chọn nguồn và widget theo thiết kế. Đối chiếu metadata metric và query trong editor.

Quy trình tạo dashboard bắt đầu từ tên và lựa chọn layout trong Datadog. [Dashboards: get started](https://docs.datadoghq.com/dashboards/#get-started).

Không coi việc clone thành công là thiết kế đã hoàn tất. Điều chỉnh để trả lời đúng câu hỏi của người sử dụng.

### Bước 6: Kiểm tra ba trạng thái dữ liệu

Dùng dữ liệu bình thường, dữ liệu bất thường và không có dữ liệu. Đổi template variable và timeframe để tìm widget hiểu sai scope hoặc phép tổng hợp.

Kiểm tra một drilldown thực sự giữ đúng ngữ cảnh.

### Bước 7: Thử với người dùng dashboard

Giao một tình huống cụ thể. Ghi chỗ họ mất thời gian hoặc đưa ra kết luận sai. Sửa tiêu đề, cấu trúc và link dựa trên quan sát.

### Câu hỏi tự kiểm tra

- Một dashboard cần hỗ trợ quyết định nào trước khi chọn widget?
- Vì sao người trực và người xem xu hướng có thể cần các dashboard khác nhau?
- Query Value đang hiển thị last hay tổng hợp toàn cửa sổ?
- Vì sao trung bình tỷ lệ lỗi giữa các region có thể sai?
- Vì sao không lấy trung bình p95 của các Pod làm p95 service?
- Widget nào giữ phạm vi riêng khi đổi service hoặc env?
- Một metric không có dữ liệu có được đổi thành zero trong trường hợp này không?
- Con số tổng tốt có thể che lỗi của một nhóm nhỏ như thế nào?
- Một event deployment gần spike cho biết điều gì và chưa cho biết điều gì?
- Link từ dashboard có giữ đúng time/filter khi mở trace và log không?
- Khi nào nên chuyển phần điều tra sang Notebook?
- Màu đỏ trên dashboard có tự tạo cảnh báo trực vận hành không?
- Bộ lọc template có phải cơ chế bảo vệ quyền truy cập không?
- Ai chịu trách nhiệm khi metric hoặc định nghĩa của dashboard thay đổi?

Một dashboard vận hành có giá trị khi người xem hiểu đúng phạm vi, nhận ra tác động và đi tiếp được tới bằng chứng. Thiết kế theo câu hỏi và đối tượng sử dụng giúp metrics, logs, traces và thay đổi hệ thống trở thành một luồng ra quyết định có thể kiểm tra.
