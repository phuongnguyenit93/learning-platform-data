# Đánh giá độ bao phủ theo dịch vụ, vùng và nhóm người dùng

Một hệ thống cảnh báo có thể hoạt động đúng với những metric mà nó nhận được nhưng vẫn bỏ sót một phần quan trọng của dịch vụ. Ví dụ, dashboard checkout có thể hiển thị tỷ lệ lỗi tổng thể bình thường trong khi một vùng triển khai không gửi telemetry, hoặc một nhóm người dùng cụ thể liên tục gặp lỗi nhưng bị che khuất bởi lưu lượng lớn từ nhóm khác. Vì vậy, đánh giá chất lượng dữ liệu cần trả lời không chỉ câu hỏi dữ liệu có hợp lệ hay không, mà còn phải xác định dữ liệu có bao phủ đúng các dịch vụ, vùng và nhóm người dùng cần bảo vệ hay không.

Trong `DEVOPS_ALERTING_STRATEGY`, độ bao phủ là điều kiện để SLI, SLO và cảnh báo phản ánh được sức khỏe dịch vụ trên phạm vi đã cam kết. Một con số tổng hợp chỉ đáng tin khi biết rõ nó được tạo từ những thành phần nào, thành phần nào đang thiếu, dữ liệu có đủ mới và đủ đại diện hay không. Bài học này trình bày cách xác định phạm vi kỳ vọng, đo độ bao phủ theo nhiều chiều, kiểm tra chất lượng telemetry và phát hiện chính những điểm mù trong pipeline giám sát.

## 1. Độ bao phủ có nghĩa gì trong giám sát vận hành

Độ bao phủ (coverage) cho biết phần nào của phạm vi cần giám sát đã có tín hiệu cần thiết và tín hiệu đó đủ chất lượng để sử dụng. Phạm vi này thường gồm ba chiều chính:

- **Dịch vụ:** API, worker, job, thành phần nền tảng hoặc chức năng nghiệp vụ cần được theo dõi.
- **Vùng:** region, zone, cluster hoặc địa điểm triển khai mà dịch vụ đang phục vụ người dùng.
- **Nhóm người dùng:** các phân khúc có ý nghĩa vận hành, chẳng hạn loại khách hàng, gói dịch vụ, loại ứng dụng hoặc nhóm luồng nghiệp vụ.

Ví dụ, một dịch vụ thanh toán được triển khai tại ba vùng và phục vụ hai nhóm khách hàng. Nếu chỉ có metric tổng hợp toàn dịch vụ, đội vận hành có thể biết tỷ lệ lỗi chung nhưng không biết một vùng cụ thể mất kết nối hoặc một nhóm khách hàng gặp lỗi riêng. Độ bao phủ theo chiều giúp tìm ra khoảng trống đó.

Không nên đồng nhất độ bao phủ với số lượng metric đã thu thập. Một dịch vụ có hàng trăm metric hạ tầng nhưng thiếu chỉ số tỷ lệ giao dịch thành công vẫn có thể không được giám sát đúng mục tiêu người dùng. Ngược lại, một dịch vụ nhỏ có ít metric nhưng có đủ SLI cần thiết, dữ liệu mới và đường cảnh báo đã kiểm thử có thể có độ bao phủ tốt.

Để tránh hiểu sai, hãy tách các lớp bao phủ sau:

| Lớp | Câu hỏi | Ví dụ bằng chứng |
| --- | --- | --- |
| Bao phủ phạm vi | Thành phần nào phải được giám sát? | Danh mục service, vùng hoạt động và nhóm người dùng được hỗ trợ |
| Bao phủ instrumentation | Thành phần có phát ra tín hiệu cần thiết không? | Metric SLI và label bắt buộc được tạo tại ứng dụng hoặc probe |
| Bao phủ thu thập | Tín hiệu có tới hệ thống metrics/logs/traces không? | Target được scrape, dữ liệu được ingest và không có khoảng trống bất thường |
| Bao phủ ngữ nghĩa | Dữ liệu có đủ để tính SLI đúng nghĩa không? | Numerator, denominator, đơn vị và label nhất quán |
| Bao phủ cảnh báo | Tín hiệu có rule phù hợp với mục tiêu vận hành không? | Rule có ngưỡng, cửa sổ, mức độ và điều kiện kích hoạt |
| Bao phủ phản ứng | Khi có vấn đề, thông báo có tới đúng người và có hướng xử lý không? | Route, đội trực, runbook và kiểm thử đường truyền |

Một ô dữ liệu chỉ nên được xem là bao phủ đầy đủ khi đáp ứng các điều kiện đã định nghĩa cho lớp đang đánh giá. Có metric nhưng không có owner hoặc không có route có thể được tính là đã instrument và collect, nhưng chưa phải bao phủ vận hành hoàn chỉnh.

## 2. Xác định phạm vi kỳ vọng trước khi tính tỷ lệ

Muốn tính coverage chính xác, cần biết mẫu số: những gì đáng lẽ phải được giám sát. Không thể dùng chính dữ liệu đã thu thập làm danh sách đầy đủ, vì thành phần mất telemetry sẽ biến mất khỏi cả tử số lẫn mẫu số và khiến tỷ lệ trông tốt giả tạo.

Hãy lấy phạm vi kỳ vọng từ một danh mục có thẩm quyền, chẳng hạn service catalog, cấu hình triển khai hoặc danh mục sản phẩm được đội sở hữu xác nhận. Mỗi bản ghi cần tối thiểu có:

- Mã dịch vụ ổn định và tên hiển thị; tránh dùng tên pod hoặc hostname thay cho danh tính service.
- Đội sở hữu, mức độ quan trọng và hành trình người dùng liên quan.
- Các vùng/cluster đang hoạt động hoặc được cam kết phục vụ.
- Những nhóm người dùng hoặc luồng nghiệp vụ cần tách riêng khi đo SLI.
- Các SLI bắt buộc và tín hiệu thành phần cần có để tính chúng.
- Môi trường áp dụng, trạng thái vòng đời và thời điểm bắt đầu/kết thúc hiệu lực.

Không phải mọi tổ hợp dịch vụ × vùng × nhóm người dùng đều hợp lệ. Một dịch vụ có thể chưa triển khai tại một vùng, hoặc một nhóm người dùng không sử dụng chức năng đó. Hãy tạo danh sách các tổ hợp **được kỳ vọng** thay vì lấy tích Descartes của tất cả giá trị label. Các tổ hợp không áp dụng phải được ghi rõ là `not_applicable`, không tính là thiếu dữ liệu.

Ví dụ, nếu checkout chỉ hoạt động ở hai vùng và phục vụ hai nhóm khách hàng, phạm vi có thể gồm bốn ô service-region-cohort. Nếu một worker nội bộ chỉ chạy ở một vùng và không có phân khúc người dùng trực tiếp, phạm vi của worker cần được định nghĩa theo mục tiêu xử lý của nó, không ép gắn nhãn cohort như API hướng người dùng.

Danh mục kỳ vọng cần có chủ sở hữu và quy trình cập nhật. Khi một vùng được mở mới, một service bị ngừng hoặc sản phẩm bổ sung phân khúc mới, mẫu số phải thay đổi có kiểm soát. Nên lưu thời điểm hiệu lực để báo cáo lịch sử không bị tính lại bằng phạm vi hiện tại.

## 3. Thiết kế các chiều service, region và cohort

### Service

Service là chiều gốc để định tuyến trách nhiệm và liên kết tín hiệu với SLO. Dùng một label ổn định như `service` hoặc `service_name`, có quy ước thống nhất giữa ứng dụng, exporter, dashboard và alert. Không tạo service mới cho mỗi pod, container hoặc phiên bản triển khai; các thông tin đó nên nằm ở label riêng nếu cần chẩn đoán.

Với mỗi service, xác định tập SLI bắt buộc theo chức năng. Ví dụ API giao dịch có thể cần tỷ lệ yêu cầu thành công, độ trễ và thông lượng; worker có thể cần tuổi công việc cũ nhất, tỷ lệ hoàn thành và thời gian xử lý; pipeline dữ liệu có thể cần độ mới và số bản ghi xử lý. Không dùng một bộ metric chung cho mọi loại service nếu chúng không phản ánh cùng một kết quả người dùng.

### Region và vị trí triển khai

Region cho biết nơi yêu cầu được phục vụ hoặc nơi thành phần đang chạy. Cần phân biệt `request_region` với `deployment_region` nếu một yêu cầu có thể được định tuyến sang vùng khác. Nếu gộp hai khái niệm này vào một label, đội vận hành có thể xác định sai vùng gây lỗi.

Chọn cấp độ vùng phù hợp với khả năng hành động. Nếu đội trực có thể chuyển traffic ở cấp region, cần coverage ở cấp region. Nếu lỗi có thể cô lập tại zone hoặc cluster, cân nhắc thu thập chiều đó cho mục đích chẩn đoán. Tránh thêm quá nhiều chiều địa lý nếu không có quyết định vận hành nào phụ thuộc vào chúng.

### Nhóm người dùng

Nhóm người dùng (cohort hoặc segment) nên phản ánh khác biệt có ý nghĩa đối với trải nghiệm, hợp đồng dịch vụ hoặc cách xử lý. Ví dụ: khách hàng trả phí và miễn phí, ứng dụng web và mobile, giao dịch nội địa và quốc tế, hoặc luồng người dùng cá nhân và doanh nghiệp.

Nhóm cần có danh mục giá trị hữu hạn, định nghĩa rõ và ổn định theo thời gian. Không dùng user ID, email, số điện thoại, địa chỉ IP hay mã định danh cá nhân làm label metric. Các giá trị có cardinality cao làm tăng chi phí lưu trữ và truy vấn, đồng thời tạo rủi ro lộ dữ liệu. Nếu cần điều tra một khách hàng cụ thể, hãy dùng hệ thống logs hoặc trace có kiểm soát truy cập và chính sách lưu trữ phù hợp.

Không phải mọi dịch vụ cần cohort. Chỉ tách nhóm khi sự khác biệt có thể làm thay đổi đánh giá SLI, mức độ ảnh hưởng, ngưỡng hoặc hành động vận hành. Nếu nhóm quá nhỏ, dữ liệu có thể không đủ để tính tỷ lệ đáng tin; hãy hiển thị trạng thái thiếu lưu lượng thay vì kết luận nhóm đó đang khỏe.

## 4. Đo độ bao phủ theo từng chiều

Trước khi tính, hãy định nghĩa một tín hiệu là **hợp lệ để tính coverage** khi nó đáp ứng tối thiểu các điều kiện: đúng service và label, có mặt trong cửa sổ kiểm tra, đủ mới, có các thành phần cần thiết để tính SLI và vượt qua các kiểm tra chất lượng đã thống nhất. Nếu yêu cầu còn bao gồm cảnh báo, ô đó phải có rule, route, owner và runbook tương ứng.

Có thể sử dụng các tỷ lệ sau:

**Bao phủ SLI theo dịch vụ**

\[
C_{service}=\frac{\text{số service có đủ SLI bắt buộc và dữ liệu hợp lệ}}{\text{tổng số service thuộc phạm vi}}\times100\%
\]

**Bao phủ theo service-region**

\[
C_{region}=\frac{\text{số ô service-region kỳ vọng có tín hiệu hợp lệ}}{\text{tổng số ô service-region kỳ vọng}}\times100\%
\]

**Bao phủ theo service-region-cohort**

\[
C_{cohort}=\frac{\text{số ô service-region-cohort kỳ vọng có dữ liệu SLI hợp lệ}}{\text{tổng số ô service-region-cohort kỳ vọng}}\times100\%
\]

Các công thức trên đo coverage dữ liệu SLI. Nếu muốn đo bao phủ vận hành, thay điều kiện ở tử số bằng yêu cầu đầy đủ hơn: dữ liệu hợp lệ, rule hoạt động, route đúng, owner được xác định, runbook sẵn sàng và đường truyền đã được kiểm thử.

Ví dụ, danh mục có 10 service trong phạm vi. Tám service có đủ SLI hợp lệ, do đó coverage theo service là 80%. Với các service đó có 20 ô service-region được kỳ vọng, 18 ô có dữ liệu mới và hợp lệ, coverage theo region là 90%. Nếu 30 ô service-region-cohort được kỳ vọng nhưng chỉ 24 ô đủ dữ liệu, coverage theo cohort là 80%. Ba tỷ lệ khác nhau vì chúng trả lời ba câu hỏi khác nhau; không nên gộp thành một con số duy nhất mà không nêu mẫu số.

Ngoài tỷ lệ tổng, luôn trình bày danh sách ô thiếu, trạng thái và mức độ quan trọng. Coverage 98% vẫn có thể không chấp nhận được nếu 2% còn thiếu chính là vùng production quan trọng nhất. Có thể tính thêm coverage có trọng số theo criticality hoặc tác động người dùng, nhưng cần báo cáo đồng thời tỷ lệ không trọng số và các ngoại lệ nghiêm trọng. Trọng số cao của service lớn không được phép che khuất một vùng nhỏ nhưng có cam kết SLO riêng.

## 5. Phân biệt dữ liệu đầy đủ với dữ liệu đủ để kết luận

Một ô có metric hiện diện chưa chắc đã đủ dữ liệu để đánh giá SLI. Hãy phân biệt các trạng thái sau:

| Trạng thái | Ý nghĩa | Cách diễn giải |
| --- | --- | --- |
| `covered` | Tín hiệu cần thiết có mặt, mới, hợp lệ và đủ điều kiện sử dụng | Có thể tính SLI và áp dụng rule đã định nghĩa |
| `insufficient_traffic` | Telemetry vẫn tới nhưng số mẫu quá ít hoặc không có yêu cầu trong cửa sổ | Không kết luận tỷ lệ lỗi bằng 0; dùng probe hoặc trạng thái không đủ mẫu |
| `stale` | Dữ liệu tồn tại nhưng thời điểm cập nhật vượt giới hạn | Không dùng dữ liệu cũ để khẳng định dịch vụ đang khỏe |
| `missing` | Không có tín hiệu kỳ vọng trong cửa sổ | Kiểm tra instrumentation, discovery, scrape và ingest |
| `invalid` | Dữ liệu có mặt nhưng sai schema, label, đơn vị hoặc giá trị | Cách ly hoặc loại khỏi phép tính theo chính sách; điều tra nguồn phát |
| `not_applicable` | Tổ hợp không thuộc phạm vi kỳ vọng | Không đưa vào mẫu số coverage |

Đặc biệt, **giá trị 0 khác với không có dữ liệu**. Tỷ lệ lỗi bằng 0 có thể là kết quả hợp lệ khi có yêu cầu và tất cả đều thành công. Nếu không có yêu cầu, không có series hoặc exporter ngừng gửi dữ liệu, hệ thống không có bằng chứng để kết luận tỷ lệ lỗi bằng 0. Việc thay mọi giá trị thiếu bằng 0 có thể làm dashboard xanh trong lúc pipeline giám sát đang hỏng.

Với cohort có lưu lượng thấp, hãy báo cáo riêng tình trạng telemetry và khả năng đánh giá SLI. Một ô có thể được instrument và thu thập tốt nhưng chưa đủ mẫu để tính tỷ lệ. Probe tổng hợp có thể xác nhận hành trình cơ bản ở vùng đó, nhưng không thay thế hoàn toàn dữ liệu trải nghiệm thực của nhóm người dùng.

## 6. Kiểm tra các chiều chất lượng dữ liệu

Coverage cần được đánh giá cùng các chiều chất lượng. Một metric có thể hiện diện nhưng vẫn sai hoặc gây hiểu nhầm.

### Tính đầy đủ (completeness)

Kiểm tra các metric bắt buộc và label quan trọng có được gửi đầy đủ không. Ví dụ mỗi mẫu SLI cần có `service`, `region`, `outcome` và cohort nếu dịch vụ yêu cầu phân tích theo nhóm. Theo dõi tỷ lệ mẫu thiếu label, số target không được scrape và các ô kỳ vọng không có series.

### Tính hợp lệ (validity)

Kiểm tra giá trị label thuộc danh mục cho phép, đơn vị đúng và dữ liệu tuân thủ schema. `region="ap-southeast-1"` và `region="ap_southeast_1"` không nên cùng tồn tại như hai vùng khác nhau nếu chúng đại diện một địa điểm. Tỷ lệ phải nằm trong miền hợp lý; timestamp không được nằm quá xa trong tương lai hoặc quá cũ so với giới hạn.

### Tính mới (freshness)

Kiểm tra khoảng thời gian từ lần cập nhật cuối cùng, độ trễ ingest và khoảng trống giữa các mẫu. Một series vẫn có thể xuất hiện trên dashboard nhờ giá trị cuối cùng được giữ lại, dù nguồn phát đã ngừng hoạt động. Hãy xác định ngưỡng freshness theo chu kỳ scrape, đặc tính traffic và mục tiêu phát hiện của service.

### Tính nhất quán (consistency)

Các thành phần dùng để tính SLI phải có cùng phạm vi label và cùng cách đếm. Ví dụ số yêu cầu thành công và tổng yêu cầu cần được nhóm theo cùng `service`, `region` và `cohort`; không được lấy numerator theo region nhưng denominator toàn cầu. Số yêu cầu thành công không thể lớn hơn tổng số yêu cầu hợp lệ trong cùng cửa sổ và định nghĩa.

### Tính duy nhất và kiểm soát cardinality

Kiểm tra target hoặc dữ liệu bị nhân đôi khiến cùng một giao dịch được đếm hai lần. Theo dõi số lượng series theo service và label. Label biến động liên tục như request ID, session ID hoặc user ID có thể làm cardinality tăng đột biến, tăng chi phí và khiến truy vấn chậm.

### Tính chính xác và khả năng đại diện

So sánh telemetry ứng dụng với probe tổng hợp, log giao dịch hoặc nguồn kiểm chứng độc lập khi có thể. Nếu chỉ một phần client gửi metric, dữ liệu có thể không đại diện cho toàn bộ người dùng. Hãy so sánh phân bố traffic giữa các cohort và phát hiện trường hợp một nhóm bị mất dữ liệu trong khi tổng lưu lượng vẫn bình thường.

## 7. Xây dựng ma trận coverage và báo cáo khoảng trống

Một ma trận giúp đội vận hành thấy rõ dịch vụ nào được theo dõi tại từng vùng và cohort nào. Ví dụ minh họa:

| Service | Region | Cohort | Trạng thái telemetry | SLI hợp lệ | Alert và owner |
| --- | --- | --- | --- | --- | --- |
| checkout | ap-southeast-1 | standard | covered | Có | Có |
| checkout | ap-southeast-1 | enterprise | covered | Có | Có |
| checkout | ap-northeast-1 | standard | covered | Có | Có |
| checkout | ap-northeast-1 | enterprise | missing | Không | Không |
| identity | ap-southeast-1 | web | stale | Không | Có, cần điều tra |
| identity | ap-northeast-1 | web | covered | Có | Có |

Trong ví dụ này, ô checkout tại `ap-northeast-1` cho nhóm enterprise là khoảng trống rõ ràng. Tỷ lệ lỗi tổng checkout vẫn có thể bình thường vì nhóm standard chiếm phần lớn traffic. Ô identity ở `ap-southeast-1` có rule nhưng dữ liệu stale; có rule không làm dữ liệu trở nên đáng tin.

Mỗi khoảng trống nên có thông tin để hành động:

- Ô nào bị thiếu và thuộc service, region, cohort nào?
- SLI hoặc label nào chưa có, hoặc dữ liệu sai ở đâu?
- Mức độ quan trọng và số người dùng/traffic có thể bị ảnh hưởng?
- Nguyên nhân nằm ở instrumentation, discovery, scrape, ingest, truy vấn hay cấu hình danh mục?
- Ai chịu trách nhiệm và khi nào cần khắc phục?
- Có biện pháp tạm thời nào như probe độc lập hoặc kiểm tra thủ công được chấp nhận không?

Không chỉ báo cáo tỷ lệ tổng. Dashboard coverage nên cho phép lọc theo service owner, criticality, region, cohort, môi trường và trạng thái dữ liệu. Cần hiển thị cả mẫu số, thời điểm cập nhật và danh sách ô `missing`, `stale`, `invalid` hoặc `insufficient_traffic`.

## 8. Phát hiện telemetry bị thiếu bằng cảnh báo cho chính hệ thống giám sát

Một hệ thống cảnh báo đáng tin phải tự phát hiện khi dữ liệu mà nó phụ thuộc bị thiếu. Đây là giám sát hệ thống giám sát (monitoring the monitoring system). Nếu không có lớp này, sự cố exporter hoặc pipeline ingest có thể khiến mọi rule nghiệp vụ im lặng.

Ví dụ Prometheus sau minh họa cách phát hiện một series kỳ vọng của checkout không xuất hiện trong 10 phút. Đây là một ô service-region-cohort cụ thể; trong thực tế cần tạo rule hoặc kiểm tra tương đương cho từng tổ hợp được kỳ vọng trong danh mục:

```yaml
groups:
  - name: telemetry-coverage
    rules:
      - alert: CheckoutCohortTelemetryMissing
        expr: |
          absent_over_time(
            checkout_requests_total{
              region="ap-southeast-1",
              cohort="enterprise"
            }[10m]
          )
        for: 2m
        labels:
          service: checkout
          severity: warning
        annotations:
          summary: "Thiếu telemetry checkout cho cohort enterprise"
          description: "Không có series kỳ vọng tại ap-southeast-1 trong cửa sổ 10 phút."
```

`absent_over_time` trả về một kết quả khi không có series phù hợp trong cửa sổ đã chọn. Selector ở ví dụ phải khớp với metric thực tế và tổ hợp label kỳ vọng. Nếu dùng selector quá rộng, chỉ cần một cohort còn gửi dữ liệu là rule có thể không phát hiện cohort khác bị mất. Vì vậy, cần kiểm tra từng ô kỳ vọng hoặc so sánh danh mục expected với tập series observed.

Có thể bổ sung rule kiểm tra target scrape:

```yaml
- alert: CheckoutExporterScrapeFailing
  expr: up{job="checkout-exporter", region="ap-southeast-1"} == 0
  for: 2m
  labels:
    service: checkout
    severity: warning
```

`up == 0` phát hiện target đã được phát hiện nhưng scrape thất bại. Nếu target biến mất hoàn toàn khỏi service discovery, series `up` cũng có thể biến mất; cần một kiểm tra riêng cho target hoặc tập target kỳ vọng để phát hiện trường hợp đó. Cũng cần giám sát độ trễ ingest, dung lượng hàng đợi, lỗi ghi dữ liệu và tình trạng chính Alertmanager/receiver.

Không nên tự động biến missing thành zero để tránh cảnh báo. Khi thiếu dữ liệu, hệ thống nên phát tín hiệu chất lượng dữ liệu riêng, giữ trạng thái SLI là không xác định và định tuyến tới đội sở hữu pipeline hoặc service theo nguyên nhân. Nếu thiếu telemetry đồng thời có thể che giấu sự cố người dùng, mức độ cảnh báo cần phản ánh rủi ro đó.

## 9. Bảo đảm SLI không che khuất vùng hoặc nhóm bị ảnh hưởng

Một SLI tổng hợp có thể che khuất sự cố cục bộ. Ví dụ, nếu 99% traffic đi qua region A với tỷ lệ thành công 99,99% và 1% traffic đi qua region B với tỷ lệ thành công 80%, tỷ lệ tổng có thể vẫn trông tương đối tốt. Người dùng ở region B lại chịu ảnh hưởng nghiêm trọng.

Vì vậy, với service quan trọng, nên đánh giá cả:

- SLI tổng thể để phản ánh trải nghiệm chung và SLO toàn dịch vụ.
- SLI theo region để phát hiện lỗi định tuyến, hạ tầng hoặc dependency cục bộ.
- SLI theo cohort khi có khác biệt về sản phẩm, hợp đồng hoặc luồng xử lý.
- Số mẫu hoặc lưu lượng theo từng ô để biết tỷ lệ có đủ ý nghĩa hay không.
- Coverage và freshness của dữ liệu để xác nhận rằng các phân tích theo chiều đang dựa trên dữ liệu đầy đủ.

Không nhất thiết page cho mọi cohort nhỏ. Hãy xác định trước nhóm nào có SLO riêng, nhóm nào cần ngưỡng riêng và nhóm nào chỉ cần hiển thị trong dashboard. Nếu một cohort không đủ mẫu, có thể dùng probe tổng hợp hoặc gộp vào một nhóm lớn hơn theo quy tắc được phê duyệt. Việc gộp phải giữ được mục tiêu vận hành và không che khuất nhóm có cam kết riêng.

Khi xây truy vấn SLI, numerator và denominator cần dùng cùng bộ label. Ví dụ minh họa:

```promql
sum by (service, region, cohort) (
  rate(checkout_requests_total{outcome="success"}[5m])
)
/
sum by (service, region, cohort) (
  rate(checkout_requests_total[5m])
)
```

Truy vấn này tính tỷ lệ thành công theo từng service, region và cohort nếu metric được instrument với các label đó và `outcome="success"` đại diện đúng định nghĩa yêu cầu thành công. Cần xử lý riêng trường hợp không có traffic hoặc mẫu quá ít; không diễn giải kết quả không xác định thành 0% hay 100%. Với truy vấn thực tế, hãy xác nhận cách đếm retry, request bị loại trừ và lỗi nghiệp vụ theo định nghĩa SLI.

## 10. Kiểm thử coverage trước khi đưa vào vận hành

Kiểm thử cần chứng minh cả dữ liệu có mặt lẫn dữ liệu bị mất đều được nhận biết. Có thể triển khai theo các bước:

1. **Đối chiếu danh mục:** lấy danh sách service, region và cohort kỳ vọng; xác nhận owner và trạng thái áp dụng của từng tổ hợp.
2. **Kiểm tra instrumentation:** phát một giao dịch kiểm thử hoặc synthetic probe qua từng vùng và luồng cần bảo vệ; xác nhận metric có đúng label.
3. **Kiểm tra thu thập:** xác nhận target discovery, scrape, ingest và timestamp; kiểm tra khoảng trống trong cửa sổ quan sát.
4. **Kiểm tra ngữ nghĩa:** đối chiếu numerator, denominator, đơn vị, outcome và cách phân nhóm; xác nhận truy vấn SLI không trộn phạm vi.
5. **Kiểm thử trường hợp thiếu:** chủ động tắt exporter hoặc loại một series thử nghiệm để xác nhận rule missing telemetry kích hoạt.
6. **Kiểm thử trường hợp ít traffic:** tạo tình huống không có mẫu hoặc ít mẫu để xác nhận hệ thống báo `insufficient_traffic`, không kết luận dịch vụ hoàn toàn khỏe.
7. **Kiểm tra cảnh báo đầu cuối:** xác nhận rule coverage được định tuyến tới đội có thể sửa instrumentation hoặc pipeline; thông báo có dashboard và runbook.
8. **Kiểm tra khôi phục:** khôi phục dữ liệu và xác nhận trạng thái trở lại bình thường, alert resolved được ghi nhận và coverage dashboard cập nhật.

Nên dùng synthetic traffic hoặc test account được kiểm soát để kiểm tra cohort. Không cần tạo dữ liệu cá nhân thật hoặc đưa định danh người dùng vào metric label. Kiểm thử cần chạy ở từng vùng được cam kết và lặp lại sau khi thay đổi schema, exporter, service discovery hoặc pipeline telemetry.

## 11. Theo dõi xu hướng và xử lý khoảng trống

Coverage là một chỉ số vận hành cần được theo dõi liên tục, không phải một lần kiểm tra trước khi phát hành. Các chỉ số hữu ích gồm:

- Tỷ lệ service có đủ SLI bắt buộc và tỷ lệ service có owner.
- Tỷ lệ ô service-region và service-region-cohort có dữ liệu hợp lệ.
- Tỷ lệ ô có dữ liệu mới, tỷ lệ thiếu series và tỷ lệ mẫu thiếu label.
- Tỷ lệ ô có alert rule, route, runbook và kiểm thử thành công.
- Số lượng series và cardinality theo service/label; mức tăng bất thường theo thời gian.
- Độ trễ ingest, lỗi scrape, số target biến mất và khoảng thời gian telemetry bị gián đoạn.
- Tỷ lệ traffic hoặc người dùng nằm trong các ô đã được bao phủ, báo cáo riêng với coverage theo số ô.

Phân tích cả thay đổi theo thời gian. Một service có thể đạt 100% coverage hôm nay nhưng tụt xuống 80% sau khi mở region mới hoặc thêm cohort mới. Cần liên kết thay đổi danh mục với cảnh báo coverage để khoảng trống mới được phát hiện trước khi ảnh hưởng kéo dài.

Khi xử lý một ô thiếu, hãy xác định đúng lớp bị lỗi. Nếu metric chưa được phát ra, sửa instrumentation. Nếu target không được phát hiện, kiểm tra service discovery. Nếu scrape thất bại, kiểm tra endpoint, quyền truy cập và network. Nếu dữ liệu đã ingest nhưng label sai, sửa schema hoặc relabeling. Nếu dữ liệu tốt nhưng không có rule/route, bổ sung cấu hình và kiểm thử. Tránh xử lý bằng cách hạ mẫu số hoặc loại bỏ ô khỏi danh mục chỉ để tăng tỷ lệ báo cáo; chỉ đánh dấu `not_applicable` khi phạm vi nghiệp vụ thực sự thay đổi và được owner xác nhận.

## 12. Ví dụ tổng hợp: tìm điểm mù theo vùng và cohort

Giả sử checkout hoạt động tại hai vùng và phục vụ hai cohort `standard` và `enterprise`. Danh mục xác nhận cả bốn tổ hợp đều nằm trong phạm vi. Dashboard tổng thể cho thấy availability đạt SLO, nhưng báo cáo coverage chỉ ra `enterprise` tại `ap-northeast-1` không có series trong 10 phút.

Đội vận hành kiểm tra lần lượt:

1. Danh mục cho thấy tổ hợp này vẫn đang hoạt động, do đó không thể loại khỏi mẫu số.
2. Probe tổng hợp tại region vẫn thành công, vì vậy region không bị mất hoàn toàn.
3. Metric ứng dụng có dữ liệu cho cohort `standard` nhưng không có `enterprise`; đây là khoảng trống theo cohort.
4. Kiểm tra instrumentation phát hiện nhánh xử lý enterprise không gắn label `cohort` sau một thay đổi gần đây. Một truy vấn tổng hợp bỏ qua cohort vẫn trả kết quả, khiến dashboard chung không báo lỗi.
5. Đội sửa instrumentation, kiểm tra lại cả hai cohort và thêm rule so sánh các ô kỳ vọng với dữ liệu quan sát được.
6. Kiểm thử bằng synthetic request xác nhận metric xuất hiện đúng region/cohort, SLI được tính với cùng denominator và cảnh báo missing telemetry hoạt động khi series bị loại bỏ.

Sau khi sửa, coverage theo service vẫn là 100%, nhưng điều quan trọng là coverage theo service-region-cohort cũng trở lại 100% với dữ liệu hợp lệ. Báo cáo lưu lại khoảng thời gian thiếu dữ liệu để đội vận hành biết SLI tổng hợp trong giai đoạn đó không thể đại diện đầy đủ cho mọi nhóm người dùng.

## 13. Nguyên tắc cần ghi nhớ

- Xác định mẫu số từ danh mục service, region và cohort được kỳ vọng; không suy ra phạm vi chỉ từ series đang tồn tại.
- Đo riêng coverage theo service, region, cohort và bao phủ vận hành; luôn công bố mẫu số và các ô còn thiếu.
- Chỉ tạo tổ hợp chiều có ý nghĩa, có danh mục giá trị ổn định và có thể dẫn tới quyết định vận hành.
- Phân biệt `zero`, `missing`, `stale`, `invalid`, `insufficient_traffic` và `not_applicable`.
- Kiểm tra completeness, validity, freshness, consistency, uniqueness, accuracy và tính đại diện trước khi dùng dữ liệu để tính SLI.
- Giám sát chính pipeline telemetry bằng kiểm tra scrape, series missing, ingest lag và các target kỳ vọng biến mất.
- Không để số liệu tổng thể hoặc trọng số traffic che khuất vùng hay cohort quan trọng đang thiếu dữ liệu.
- Kiểm thử từng ô kỳ vọng, bao gồm cả trường hợp dữ liệu bị mất, ít traffic và trạng thái phục hồi.
- Không đưa định danh cá nhân hoặc label cardinality cao vào metrics; dùng cohort hữu hạn, có định nghĩa và được quản trị.
- Xử lý khoảng trống tại đúng lớp gây lỗi và chỉ thay đổi phạm vi khi owner xác nhận thay đổi nghiệp vụ.
