# Sử dụng Watchdog để phát hiện điểm khác thường

Một hệ thống có nhiều service, version, pod và nhóm người dùng thường có những lát cắt lỗi mà đồ thị tổng không làm nổi bật. Người điều tra có thể biết service đang chậm nhưng chưa biết nên so sánh theo version, region hay dependency. Watchdog giúp gợi ý tín hiệu và phạm vi đáng kiểm tra trong dữ liệu quan sát mà Datadog đã nhận.

Datadog mô tả Watchdog là bộ máy phân tích tự động cung cấp alerts, insights và phân tích nguyên nhân dựa trên dữ liệu nền tảng. Các khả năng có sẵn trong sản phẩm; chúng vẫn cần dữ liệu của hệ thống được thu thập phù hợp để phân tích. [Tổng quan Watchdog](https://docs.datadoghq.com/watchdog/).

Bài học tập trung vào cách dùng kết quả Watchdog để chọn bước điều tra tiếp, kiểm chứng bằng traces, logs hoặc metrics và ghi rõ giới hạn. Ví dụ dùng service `checkout-api` trong môi trường `prod`; mọi tên version, tỷ lệ và thời điểm đều là minh họa tự xây.

## 1. Hiểu “khác thường” trước khi diễn giải “có lỗi”

Khác thường là một quan sát so với một tham chiếu. Tham chiếu có thể là hành vi của chính hệ thống trong lịch sử hoặc những nhóm dữ liệu khác trong phạm vi hiện tại. Nó không đồng nghĩa với vi phạm hợp đồng nghiệp vụ.

| Tình huống minh họa | Điều có thể khác thường | Câu hỏi vận hành còn cần trả lời |
| --- | --- | --- |
| Request rate tăng vào giờ vốn ít người dùng | Lệch khỏi lịch sử | Chiến dịch hợp lệ hay lưu lượng không mong muốn? |
| Một version chứa tỷ trọng lỗi cao | Lệch so với nhóm dữ liệu còn lại | Do mã mới, cách phân phối traffic hay đặc điểm request? |
| Latency luôn cao nhưng ổn định nhiều tuần | Có thể không thay đổi đáng kể | Vẫn có vi phạm SLO hoặc làm người dùng bỏ cuộc không? |
| Một endpoint rất ít traffic có một lỗi | Tỷ lệ nhìn lớn nhưng mẫu nhỏ | Lỗi có quan trọng theo nghiệp vụ dù chưa có tín hiệu tự động không? |

Ví dụ một chiến dịch có chủ đích làm traffic tăng gấp ba. Việc tăng đáng chú ý nhưng chưa chứng minh sự cố. Ngược lại, latency ổn định ở mức người dùng không chấp nhận vẫn cần xử lý dù không có biến động mới.

Vì vậy, dùng Watchdog để bổ sung khả năng phát hiện và khám phá. Những điều kiện nghiệp vụ bắt buộc như giao dịch không hoàn tất, SLO bị vi phạm hoặc endpoint trọng yếu không phản hồi vẫn cần nguồn đánh giá phù hợp.

## 2. Phân biệt Alerts, Insights, outlier và RCA

Trong cách đọc Watchdog, cần biết mình đang mở loại kết quả nào:

| Thành phần | Vai trò trong điều tra |
| --- | --- |
| Watchdog Alert | Đưa ra một bất thường được phát hiện để xem thời gian, phạm vi và dữ liệu liên quan |
| Watchdog Insights | Hiện gợi ý theo ngữ cảnh của trang hoặc query đang xem |
| Anomaly | Bất thường đã được tính trước và phù hợp ngữ cảnh tìm kiếm |
| Outlier | Tag/giá trị nổi bật trong tập dữ liệu và thời gian đang chọn |
| Watchdog RCA | Phân tích liên hệ giữa biến đổi, biểu hiện suy giảm và tác động khi có dữ liệu phù hợp |
| Watchdog Explains | Hỗ trợ tìm các chiều dữ liệu đóng góp vào một vùng biến động trên timeseries |

Datadog phân biệt anomaly đã được phát hiện với outlier tính động từ query và time frame hiện tại. Insight vì thế phải được đọc cùng phạm vi tìm kiếm, không phải như kết luận cố định cho toàn organization. [Watchdog Insights](https://docs.datadoghq.com/watchdog/insights/).

Một alert trên latency và một outlier theo version có thể cùng nói về một khoảng thời gian, nhưng trả lời câu hỏi khác nhau. Alert gợi ý “hành vi đã lệch”; outlier gợi ý “nhóm nào có liên hệ nổi bật trong tập đang xét”. Để nói version gây ra lỗi, cần thêm bằng chứng về request, thay đổi và nhóm so sánh.

### Không nhầm với monitor do người dùng định nghĩa

Watchdog monitor chọn các Watchdog events phù hợp để thông báo. Anomaly monitor là một monitor trên metric/query với cấu hình phát hiện do người dùng chọn. Hai cách này không phải cùng một bản cấu hình được hiển thị ở hai nơi. [Watchdog Monitor](https://docs.datadoghq.com/monitors/types/watchdog/), [Anomaly Monitor](https://docs.datadoghq.com/monitors/types/anomaly/).

Bài học này chủ yếu đọc và kiểm chứng kết quả. Không cần tạo monitor mới hoặc chỉnh độ nhạy của một monitor khác để thử làm xuất hiện một insight.

## 3. Kiểm tra dữ liệu và phạm vi trước khi chờ phát hiện

Để Watchdog giúp được cuộc điều tra, trước hết cần có dữ liệu thực tế trong sản phẩm liên quan: APM cho service, logs đã nhận và xử lý, RUM cho trải nghiệm người dùng hoặc nguồn hạ tầng thích hợp.

| Cần xác nhận | Vì sao quan trọng |
| --- | --- |
| Đúng organization và Datadog site | Tránh tìm insight ở nơi không nhận dữ liệu của hệ thống |
| Dữ liệu gốc đã có | Không có insight không thể thay cho kiểm tra ingestion |
| Service/env/version nhất quán | Gắn tín hiệu về đúng đối tượng và bản triển khai |
| Lịch sử và khối lượng đủ | Baseline và so sánh cần tập dữ liệu phù hợp |
| Khoảng thời gian đúng | Insight có thể liên quan một cửa sổ khác triệu chứng |
| Quyền và filter hiện tại | Người xem có thể đang chỉ nhìn một phần dữ liệu |

Đối với Watchdog Alerts, tài liệu hiện hành nêu yêu cầu lịch sử khác nhau: log anomalies cần tối thiểu 24 giờ; metric anomalies cần tối thiểu hai tuần. Các endpoint ít được dùng cũng có thể được loại để giảm nhiễu. Không áp dụng một con số chờ chung cho mọi tính năng Watchdog. [Phạm vi và lịch sử của Watchdog Alerts](https://docs.datadoghq.com/watchdog/alerts/).

Nếu service mới được instrument sáng nay, không nên coi thiếu alert vào buổi chiều là bằng chứng hệ thống bình thường. Cũng không tạo traffic lỗi ở production để ép baseline hoặc thử phát hiện. Có thể dùng một anomaly lịch sử hoặc một môi trường thực hành đã có dữ liệu để học thao tác đọc.

Các tag không nhất quán cũng làm phạm vi khó hiểu. Ví dụ cùng ứng dụng nhưng logs ghi `checkout` còn traces ghi `checkout-api`; cần biết hai tên có đang chỉ cùng service không trước khi nối kết quả. Watchdog không thay cho việc xác định đúng danh tính nguồn dữ liệu.

## 4. Bắt đầu từ một Watchdog Alert có liên quan

Mở Watchdog Alert Explorer, chọn thời gian rồi lọc theo các facet phù hợp như environment, service hoặc loại alert. Thanh tìm kiếm của explorer dùng để tìm theo tiêu đề; không mặc định sao chép cú pháp log query vào mọi ô tìm kiếm. [Watchdog Alert Explorer](https://docs.datadoghq.com/watchdog/alerts/).

Với phản ánh checkout chậm lúc 14:10 UTC+07:00:

1. Chuẩn hóa khoảng thời gian và múi giờ, thêm phần trước/sau sự cố.
2. Chọn env `prod` và service hoặc phạm vi nghiệp vụ liên quan.
3. Tìm alert về latency, error hoặc dữ liệu khác phù hợp triệu chứng.
4. Mở chi tiết và ghi loại bất thường, thời gian, tags cùng graph.
5. Xem dữ liệu nền trước khi quyết định insight đó liên quan phản ánh người dùng.

Một alert card cung cấp status, timeline, message, graph và tags; có thể có impact hoặc dữ liệu điều tra bổ sung. Khi có **Expected Bounds**, dùng phần đó để xem giá trị quan sát lệch vùng dự kiến ra sao. [Đọc Watchdog Alert details](https://docs.datadoghq.com/watchdog/alerts/).

### Những câu hỏi cần hỏi khi đọc graph

- Biến động bắt đầu trước hay sau triệu chứng được phản ánh?
- Đang đo latency, tỷ lệ lỗi hay số lượng request?
- Đơn vị, resource và nhóm dữ liệu có khớp đường nghiệp vụ cần điều tra không?
- Biến động kéo dài, lặp lại hay chỉ là một điểm ngắn?
- Có traffic đủ để diễn giải tỷ lệ hay đang nhìn một nhóm rất nhỏ?

Status của anomaly là trạng thái phát hiện, không phải trạng thái incident hoặc kết quả kiểm thử nghiệp vụ. Một alert đã resolved chưa tự chứng minh mọi người dùng đã phục hồi; cần kiểm tra tín hiệu tác động thực tế. Tương tự, expired không phải một xác nhận đã sửa nguyên nhân.

Nếu alert không đúng phạm vi, quay lại filter hoặc nguồn triệu chứng. Đừng cố nối một anomaly ở service khác chỉ vì nó xuất hiện gần cùng thời điểm.

## 5. Dùng Insights để tìm lát cắt cần kiểm tra

Watchdog Insights xuất hiện theo ngữ cảnh ở các trang như Logs Explorer, APM Service/Resource Page, RUM Explorer và những sản phẩm hỗ trợ khác. Mở phần insights của trang đang điều tra, đọc query và thời gian trước khi chọn một card. [Khám phá Watchdog Insights](https://docs.datadoghq.com/watchdog/insights/).

Với ví dụ, có thể bắt đầu từ Service Page của `checkout-api`, sau đó mở một insight liên quan version. Ghi lại filter ban đầu trước khi đi sâu:

```text
Phạm vi gốc:
  env: prod
  service: checkout-api
  resource: luồng đặt hàng đang kiểm tra
  thời gian: cửa sổ sự cố

Gợi ý cần xác minh:
  version checkout-2 có tỷ trọng lỗi nổi bật
```

Đây là ghi chép phạm vi, không phải cú pháp chung cho mọi Watchdog explorer. Tên resource và version phải lấy từ dữ liệu thực tế.

### 5.1. Khi filter theo insight, tập so sánh đã thay đổi

Tính năng **Filter on Insight** thu hẹp trang vào phạm vi của insight. Outlier có thể biến mất sau thao tác đó vì nhóm vừa chọn trở thành baseline của tập mới. Đây không tự chứng minh vấn đề đã được giải quyết. [Filter on Insight query](https://docs.datadoghq.com/watchdog/insights/).

Ví dụ ban đầu đang so sánh checkout-1 và checkout-2. Khi filter chỉ còn checkout-2, câu hỏi “checkout-2 có khác phần còn lại không?” không còn cùng tập tham chiếu. Muốn so sánh lại hai version, quay về scope gốc hoặc loại bỏ filter đã thêm.

Khi chia sẻ kết quả, cần giữ cả query gốc, tag được gợi ý và query sau khi filter. Nếu chỉ gửi ảnh tập đã thu hẹp, người khác có thể không hiểu insight ban đầu so với nhóm nào.

### 5.2. Đọc tỷ trọng lỗi cùng tỷ trọng dữ liệu

Một tag xuất hiện ở phần lớn lỗi chưa đủ chứng minh nhóm đó có rủi ro cao hơn. Cần so với tỷ trọng của nó trong tập dữ liệu đang xét.

Giả sử một tập mẫu đã được kiểm tra gồm entry spans của cùng endpoint trong cùng cửa sổ, mỗi entry tương ứng một request trong tập mẫu:

| Version | Entry spans | Có lỗi | Tỷ lệ lỗi trong nhóm |
| --- | --- | --- | --- |
| checkout-1 | 1.000 | 20 | 2% |
| checkout-2 | 200 | 60 | 30% |
| Tổng | 1.200 | 80 | 6,67% |

Trong dữ liệu minh họa này, checkout-2 chiếm khoảng 16,7% entries nhưng chứa 75% entries lỗi. Đây là một lát cắt đáng ưu tiên kiểm tra. Nó chưa cho biết mã mới là nguyên nhân: version đó có thể chỉ xử lý một loại đơn hàng hoặc được chạy tại một region khác.

Đối chiếu với tình huống khác:

| Version | Entry spans | Có lỗi | Tỷ lệ lỗi |
| --- | --- | --- | --- |
| checkout-1 | 250 | 20 | 8% |
| checkout-2 | 750 | 60 | 8% |

Ở bảng thứ hai, checkout-2 cũng chứa 75% lỗi nhưng đồng thời chiếm 75% entries. Chỉ tỷ trọng lỗi 75% không nói rằng nhóm này tệ hơn.

Các con số thuộc tập mẫu đã chọn, không tự đại diện cho toàn bộ traffic production. Không thay số spans lỗi bằng số người dùng lỗi; retry và nhiều request trong cùng một session làm hai đơn vị này khác nhau.

### 5.3. Đọc outlier về latency

Khi insight gợi ý một tag liên quan latency cao, kiểm tra distribution, số mẫu và operation của hai nhóm. Một nhóm có nhiều request nặng hơn có thể chậm hơn dù hạ tầng giống nhau.

Ví dụ checkout-2 có percentile cao hơn checkout-1. Cần xác định đang so cùng endpoint và cùng loại request, không phải trộn một resource xuất báo cáo với resource đọc cache. Cũng không cộng hoặc lấy trung bình các percentile của nhiều nhóm để suy ra percentile tổng.

Nếu query chỉ giữ các request chậm hoặc lỗi, tập tham chiếu có thể đã bị thu hẹp từ trước. Ghi rõ mình đang tìm “nhóm nào nổi bật trong các request chậm” hay “nhóm nào chậm hơn các request còn lại”. Hai câu hỏi có ý nghĩa khác nhau.

## 6. Đối chiếu gợi ý với dữ liệu gốc

Mỗi insight nên dẫn tới ít nhất một phép kiểm tra cụ thể. Đừng dừng ở ảnh card có tag nổi bật.

```mermaid
flowchart LR
    A["Alert hoặc Insight"] --> B["Ghi scope và giả thuyết"]
    B --> C["Mở trace / log / metric phù hợp"]
    C --> D["So nhóm nổi bật với nhóm còn lại"]
    D --> E["Giữ, sửa hoặc bác bỏ giả thuyết"]
```

| Gợi ý đang đọc | Phép kiểm tra tiếp theo |
| --- | --- |
| Version nổi bật trong lỗi | Mở lỗi mẫu, đối chiếu endpoint, bản triển khai và nhóm version khác |
| Một zone có latency cao | So cùng operation theo zone, rồi xem instance và dependency liên quan |
| Log pattern mới | Mở log cụ thể, đọc event/exception và tìm cùng request |
| Một nhóm browser nổi bật trong RUM errors | Kiểm tra web version, hành trình, resource hoặc script liên quan |
| Một metric có biến động | Kiểm tra đơn vị, aggregation, traffic và các nhóm đóng góp |

Với `checkout-api`, chọn một trace lỗi trong nhóm checkout-2 và một trace thành công có điều kiện gần tương đương. Xem lỗi xuất hiện ở bước nào và có thật khác đường gọi hay không. Sau đó mở logs theo context để kiểm tra điều kiện, deadline hoặc retry đã được ghi.

Một log error mẫu giúp hiểu loại lỗi, còn graph giúp biết diễn biến theo thời gian. Một span chậm giúp biết đường gọi, còn metrics giúp kiểm tra phạm vi tổng thể. Cần giữ ý nghĩa riêng của mỗi nguồn; ba dữ liệu cùng thời điểm chưa tự trở thành một chuỗi nguyên nhân.

### Đặt giả thuyết có thể kiểm tra

Thay vì viết “version checkout-2 bị lỗi”, có thể viết:

```text
Giả thuyết:
  Một nhánh xử lý trong checkout-2 làm tăng lỗi ở operation đặt hàng.

Bằng chứng hiện tại:
  Nhóm này nổi bật trong tập entries lỗi ở cửa sổ đã chọn.

Phép kiểm tra:
  So cùng resource và loại request giữa hai version.
  Mở error mẫu và trace để xác định nhánh xử lý khác biệt.

Điều có thể bác bỏ:
  Lỗi cũng tăng tương tự ở version cũ khi cùng loại request/region.
```

Cách ghi này làm rõ bước tiếp theo và tránh dùng thuật ngữ của công cụ như một kết luận nghiệp vụ đã được chứng minh.

## 7. Đọc Faulty Deployment Detection và RCA đúng vai trò

### 7.1. Gợi ý bản triển khai có vấn đề

Faulty Deployment Detection so sánh bản mã mới với các bản trước để tìm loại lỗi mới hoặc error rate tăng. Khi phát hiện, Datadog hiển thị thông tin ở service/resource và chi tiết như endpoint, loại lỗi hoặc HTTP status khi có dữ liệu. [Automatic Faulty Deployment Detection](https://docs.datadoghq.com/watchdog/faulty_deployment_detection/).

Nếu insight chỉ ra checkout-2, xác nhận version tag phản ánh đúng artifact đang chạy. Kiểm tra thời điểm rollout, phần traffic được chuyển sang bản mới và những thay đổi xảy ra đồng thời như config, dependency hoặc route.

Có thể ưu tiên điều tra bản mới nhờ gợi ý này, nhưng quyết định rollback cần dựa vào tác động, bằng chứng và quy trình phát hành của nhóm. Không dùng một banner làm lý do duy nhất để thay đổi hệ thống chưa biết phạm vi.

Việc một deployment có lỗi nhưng không được gắn faulty cũng có thể liên quan lỗi đã tồn tại, mẫu ít/thoáng qua, thiếu lịch sử hoặc mức tăng không đủ khác biệt. Vì vậy, không có banner không phải giấy xác nhận bản phát hành an toàn. [Các trường hợp deployment không bị flag](https://docs.datadoghq.com/watchdog/faulty_deployment_detection/).

### 7.2. Phân biệt Root Cause, Critical Failure và Impact

Watchdog RCA cần APM và dùng dữ liệu như trace metrics, deployments, traces, tín hiệu hạ tầng và log anomalies. Giao diện phân biệt Root Cause, Critical Failure và Impact; critical failure mô tả biểu hiện tăng latency hoặc error rate, còn impact là các phần bị ảnh hưởng tiếp theo. [Watchdog RCA](https://docs.datadoghq.com/watchdog/rca/).

Một ví dụ cách đọc, không phải kết quả mà mọi hệ thống sẽ tự có:

```text
Biến đổi cần kiểm tra: triển khai version mới của inventory-api
  → Biểu hiện trực tiếp: error rate ở operation giữ hàng tăng
    → Tác động phía trên: checkout-api trả lỗi khi đặt hàng
```

Giữ nguyên các lớp khi viết báo cáo. “Checkout chậm” là một biểu hiện hoặc tác động, chưa giải thích biến đổi nào làm nó chậm. Một dependency có tên trong phần impact cũng chưa mặc nhiên là nơi cần sửa trước.

RCA có phạm vi nguyên nhân mà sản phẩm hỗ trợ và phụ thuộc instrumentation. Hướng dẫn Datadog nêu các nhóm như thay đổi version, traffic tăng, lỗi EC2 instance và hết disk; nếu nguyên nhân ngoài phạm vi hoặc thiếu dữ liệu, có thể không hiện Root Cause. [Root Cause Not Showing](https://docs.datadoghq.com/watchdog/faq/root-cause-not-showing/).

Nếu RCA không đưa ra nguyên nhân, tiếp tục điều tra từ critical failure và dữ liệu gốc. Không điền một nguyên nhân vào báo cáo chỉ để ba ô trên sơ đồ có đủ nội dung.

### 7.3. Kiểm tra tác động đến người dùng

Watchdog Impact Analysis dùng dữ liệu RUM khi đánh giá tác động của APM anomaly và có thể hiển thị view paths cùng số người dùng ước tính bị ảnh hưởng. Cần dữ liệu APM/RUM phù hợp để có phần này. [Watchdog Impact Analysis](https://docs.datadoghq.com/watchdog/impact_analysis/).

Dùng kết quả đó để ưu tiên luồng quan trọng và mở mẫu hành trình liên quan. Số ước tính trong phạm vi dữ liệu quan sát được không tự trở thành số người dùng toàn bộ sản phẩm. Nếu phần impact chưa có, vẫn cần kiểm tra triệu chứng người dùng bằng dữ liệu hiện có; không suy ra không ai bị ảnh hưởng.

## 8. Dùng Watchdog Explains trên timeseries

Watchdog Explains hỗ trợ phát hiện vùng bất thường trên timeseries metrics và tìm các nhóm tag đóng góp vào biến động. Theo hướng dẫn hiện hành, tính năng áp dụng cho Timeseries widgets dùng Metrics data với aggregation avg, sum, min hoặc max; không mặc định suy rộng sang mọi loại widget và phép tính. [Watchdog Explains](https://docs.datadoghq.com/dashboards/graph_insights/watchdog_explains/).

Khi có vùng được đánh dấu, chọn **Investigate Anomaly** để mở phần điều tra. Các nhóm tag được gợi ý có thể được tách riêng hoặc loại khỏi đồ thị để xem đóng góp của chúng. [Điều tra theo chiều dữ liệu](https://docs.datadoghq.com/dashboards/graph_insights/watchdog_explains/).

Luồng sử dụng cho ví dụ:

1. Mở timeseries liên quan triệu chứng, kiểm tra query và aggregation.
2. Xác nhận vùng biến động khớp khoảng sự cố.
3. Mở phần điều tra và ghi những tag được nêu.
4. Xem đồ thị của nhóm được gợi ý và đồ thị phần còn lại.
5. Đối chiếu với traffic, version hoặc nguồn thực thi tương ứng.

Giả sử loại nhóm `availability_zone:zone-b` khỏi graph thì phần lớn spike không còn. Kết quả này cho thấy nhóm đó đóng góp lớn vào tín hiệu đang đo; nó chưa cho biết vì sao zone-b khác. Có thể nhóm đó có lưu lượng lớn hơn, nhiều instance hơn hoặc chứa một version khác.

### Kiểm tra aggregation trước khi đọc đóng góp

| Phép tổng hợp trong ví dụ | Cách đặt câu hỏi |
| --- | --- |
| Sum | Nhóm nào đóng góp nhiều vào tổng? Có liên quan quy mô nhóm không? |
| Average | Trung bình được tính trên những series nào và có trọng số theo request không? |
| Max | Một instance cực đoan có đang chi phối đường biểu diễn không? |
| Min | Có nhóm nào chạm mức thấp nhất, có phải nhóm cần quan tâm theo nghiệp vụ không? |

Một graph average của nhiều series không nhất thiết là latency trung bình theo từng request. Khi thay số lượng instance, graph còn có thể đổi do cách tổng hợp. Cần đọc metric và query thật trước khi diễn giải phần “loại nhóm này thì spike giảm”.

Đối với một spike trong giờ có hoạt động định kỳ, so sánh lịch sử tương ứng có thể giúp phân biệt nhịp bình thường với biến động mới. Không chọn riêng một đoạn yên ắng làm tham chiếu chỉ để mọi giờ cao điểm đều trông bất thường.

## 9. Khi không có insight hoặc kết quả có vẻ không phù hợp

Không có Watchdog alert không có nghĩa hệ thống không có vấn đề. Một insight có thật cũng có thể chưa liên quan tới câu hỏi nghiệp vụ đang điều tra. Cần kiểm tra đầu vào, phạm vi và giới hạn khả năng phát hiện.

| Hiện tượng | Kiểm tra trước | Hướng tiếp tục |
| --- | --- | --- |
| Service mới chưa có alert | Dữ liệu có tới không, lịch sử thuộc tính năng nào | Xem metrics/traces hiện tại và monitor điều kiện quan trọng |
| Endpoint ít traffic có lỗi nhưng không bị flag | Số request, ý nghĩa nghiệp vụ, phạm vi coverage | Điều tra request mẫu và đánh giá tác động trực tiếp |
| Insight biến mất sau filter | Query có vừa chọn riêng tag nổi bật không | Quay lại scope gốc để so sánh |
| Outlier khác nhau khi đổi thời gian | Tập dữ liệu và nhóm tham chiếu đã thay đổi thế nào | So sánh cùng cửa sổ và ghi rõ query |
| Graph có spike nhưng không có Watchdog Explains | Widget, loại dữ liệu, aggregation và dữ liệu nền | Điều tra graph theo query gốc |
| Không có Root Cause | Loại nguyên nhân và instrumentation có được bao phủ không | Tiếp tục từ critical failure, trace và log |
| Có alert nhưng không thấy user impact | Dữ liệu RUM và đường nghiệp vụ được quan sát | Kiểm tra tác động riêng; không suy ra không có người bị ảnh hưởng |
| Faulty deployment không xuất hiện | Lịch sử, lỗi ở bản cũ, số lượng và mức tăng | So sánh version trực tiếp và đọc lỗi mẫu |

### 9.1. Phân biệt thiếu tín hiệu với thiếu dữ liệu

Nếu service không có traces trong cả giờ, điều cần kiểm tra đầu tiên có thể là đường thu thập hoặc filter, không phải chất lượng detector. Tương tự, nếu một version không được tag đúng, không thể yêu cầu công cụ phân tích version như mong đợi.

Giữ hai ghi nhận khác nhau:

```text
Đã có dữ liệu nhưng không thấy một Watchdog insight phù hợp.
```

và:

```text
Chưa xác nhận dữ liệu của service/phiên bản đã có trong phạm vi tìm kiếm.
```

Câu thứ hai là khoảng trống quan sát; câu thứ nhất là kết quả kiểm tra trong giới hạn của tính năng. Cả hai đều cần bước tiếp theo, nhưng không phải cùng một loại vấn đề.

### 9.2. Đừng xem tương quan là phép thử nguyên nhân

Hai tag có thể đi cùng nhau: version mới chỉ ở zone-b, hoặc browser mới chỉ dùng một web version cụ thể. Khi đó insight có thể làm nổi bật cả hai. Không cần chọn một tag làm “thủ phạm” chỉ vì nó đứng đầu danh sách.

Hãy tìm nhóm có thể so sánh: version cũ và mới trong cùng zone, hoặc cùng version qua nhiều zone nếu dữ liệu cho phép. Nếu không có nhóm như vậy, ghi rõ chưa tách được các yếu tố. Việc mở thêm trace, profile hoặc log phục vụ để kiểm tra cơ chế, không phải chỉ thêm ảnh biểu đồ cùng chiều.

### 9.3. Diễn giải false positive và false negative theo mục tiêu

Một biến động thật có thể không phải sự cố, chẳng hạn traffic của chiến dịch hợp lệ. Một sự cố thật có thể không tạo biến động đủ rõ trong dữ liệu tổng hợp, chẳng hạn một luồng nhỏ nhưng rất quan trọng bị lỗi.

Thay vì chỉ hỏi “Watchdog đúng hay sai?”, hãy hỏi:

- Dữ liệu có thực sự thay đổi như kết quả nêu không?
- Thay đổi đó có ngoài dự kiến vận hành không?
- Nó có tác động đến người dùng hoặc SLO cần xử lý không?
- Khả năng phát hiện hiện tại có bao phủ đơn vị nghiệp vụ này không?

Bốn câu hỏi giúp nhóm phân biệt vấn đề dữ liệu, mô hình phát hiện và độ ưu tiên nghiệp vụ.

## 10. Đưa kết quả vào vận hành có chủ đích

Phát hiện và gửi thông báo là hai phần khác nhau. Có thể xem Watchdog trong quá trình điều tra mà chưa thiết lập đường paging. Nếu nhóm cần nhận thông báo tự động, chọn phạm vi Watchdog monitor theo environment, category, team và tags có trên Watchdog event. Giao diện có phần preview các event khớp phạm vi. [Thiết lập Watchdog Monitor](https://docs.datadoghq.com/monitors/types/watchdog/).

Trước khi bật thông báo cho một phạm vi mới, nhóm nên có câu trả lời:

| Quyết định | Nội dung cần xác định |
| --- | --- |
| Phạm vi | Service/env hoặc nhóm mà đội thực sự phụ trách |
| Tín hiệu | Loại Watchdog event nào phù hợp mục tiêu nhận biết |
| Người xử lý | Owner và kênh nhận theo quy trình của tổ chức |
| Phản ứng | Xem impact, mở dữ liệu mẫu và xác định bước kiểm tra đầu tiên |
| Giảm trùng | Liên hệ với monitor đã có để tránh nhiều thông báo cho cùng biểu hiện |
| Rà soát | Tín hiệu có giúp phát hiện hoặc khoanh vùng nhanh hơn không? |

Không xem Watchdog là lý do bỏ các monitor nghiệp vụ đã có mục tiêu rõ. Một monitor ngưỡng hoặc SLO vẫn giúp biểu đạt điều hệ thống phải đáp ứng, còn kết quả Watchdog bổ sung những biến động và lát cắt khó dự đoán trước.

Khi một insight không liên quan sự cố đang xét, có thể ghi lại kết quả kiểm tra và tiếp tục. Không cần thay đổi dữ liệu, tăng logging toàn hệ thống hoặc chỉnh monitor khác để làm công cụ cho ra một kết luận thuận lợi.

## 11. Bài thực hành: kiểm chứng một insight lịch sử

Chọn một service thực hành hoặc một sự cố lịch sử mà bạn có quyền xem, đã có dữ liệu và ít nhất một Watchdog result phù hợp. Không yêu cầu tạo một lỗi mới hoặc bảo đảm một biến động nhân tạo nhất định sẽ luôn được detector phát hiện.

### Chuẩn bị

- Một khoảng thời gian có triệu chứng hoặc biến động đã biết.
- Một scope gốc gồm service, env và resource liên quan.
- Một nhóm so sánh có ý nghĩa nếu có dữ liệu, như version hoặc zone.
- Quyền mở dữ liệu gốc mà insight dựa vào.

### Thực hiện

| Bước | Thao tác | Kết quả cần ghi |
| --- | --- | --- |
| 1 | Tìm alert hoặc insight đúng cửa sổ | Loại kết quả và phạm vi |
| 2 | Đọc graph và thông tin chi tiết | Điều đang được phát hiện, đơn vị và thời gian |
| 3 | Chọn tag nổi bật | Nhóm này so với tập nào |
| 4 | Filter vào nhóm | Query đã thay đổi ra sao, insight còn hiện hay không |
| 5 | Quay về scope gốc | So nhóm nổi bật với phần còn lại |
| 6 | Mở dữ liệu mẫu | Trace, log hoặc metric hỗ trợ/bác bỏ giả thuyết |
| 7 | Kiểm tra impact và thay đổi liên quan | Điều có thể ưu tiên và điều chưa xác nhận |
| 8 | Viết kết luận | Bằng chứng, giả thuyết và bước tiếp theo |

Thực hiện thêm hai phép thử cách đọc:

1. Đổi cửa sổ thời gian rồi ghi vì sao outlier thay đổi hoặc không còn. Không gọi đó là phục hồi nếu thời gian mới đơn giản không chứa sự cố.
2. Chọn riêng version đã bị gợi ý, quan sát tập tham chiếu bị thay đổi, sau đó khôi phục scope ban đầu để so sánh.

Nếu không có Watchdog result sẵn trong môi trường học, có thể thực hành đọc trên dữ liệu hoặc card minh họa đã được cung cấp, đồng thời ghi rõ chưa xác minh hành vi detector trên hệ thống thật. Không tự tạo alert giả như bằng chứng tính năng đã hoạt động.

## 12. Ghi nhận kết quả để người khác tiếp tục

Một ghi chép mẫu có thể dùng cấu trúc:

```text
Điểm bắt đầu:
  Watchdog gợi ý checkout-2 nổi bật trong lỗi của checkout-api/prod.

Phạm vi:
  Cửa sổ sự cố, resource đặt hàng và query gốc đã ghi rõ.

Đã kiểm tra:
  Tỷ trọng entries và entries lỗi của hai version trong cùng tập mẫu.
  Một trace lỗi và log liên quan trong nhóm checkout-2.

Nhận định:
  Ưu tiên kiểm tra nhánh xử lý của bản mới.
  Chưa tách được version khỏi khác biệt region trong phân phối traffic.

Bước tiếp theo:
  So cùng operation trong cùng region, đối chiếu cấu hình và lỗi mẫu.

Bằng chứng thực tế cần giữ:
  Link alert/insight, query trước-sau filter, thời gian và dữ liệu mẫu.
```

Không điền tỷ lệ hoặc ID vào báo cáo nếu chưa có trong dữ liệu thật. Nếu một link phụ thuộc dữ liệu có thời hạn lưu giữ, giữ thêm mô tả scope và phát hiện đủ rõ để đọc lại lập luận sau này.

Sử dụng Watchdog hiệu quả là biến một gợi ý tự động thành một câu hỏi điều tra tốt, chọn đúng lát cắt và kiểm tra bằng chứng phù hợp. Kết quả có thể là xác nhận một nhóm có vấn đề, bác bỏ liên hệ ban đầu hoặc ghi rõ dữ liệu còn thiếu; cả ba đều giúp cuộc điều tra tiến lên khi được trình bày chính xác.
