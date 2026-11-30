# RUM, Synthetics, database và network monitors theo nguồn dữ liệu

Một trang thanh toán chậm có thể xuất hiện trong nhiều nguồn dữ liệu: RUM ghi nhận người dùng phải chờ, Synthetics phát hiện một hành trình kiểm tra thất bại, database có truy vấn đang chờ và network ghi nhận kết nối bất thường. Các tín hiệu cùng liên quan tới trải nghiệm, nhưng mỗi nguồn quan sát một tập dữ liệu và một đoạn của hệ thống.

Chọn monitor theo nguồn dữ liệu giúp đặt đúng câu hỏi, xác định đúng phạm vi và tránh dùng một kết quả để kết luận vượt quá bằng chứng. Điều quan trọng không chỉ là chọn tên monitor trên giao diện, mà còn biết dữ liệu nào được đánh giá, cách đếm hoặc đo, nhịp cập nhật và trường hợp không có dữ liệu.

Bài học hướng dẫn lựa chọn và phối hợp monitor từ RUM, Synthetic Monitoring, Database Monitoring và các nguồn network trong Datadog. Các cấu hình và ngưỡng minh họa cần được điều chỉnh bằng dữ liệu thực tế; bài không tạo monitor hoặc gửi thông báo trên tài khoản của bạn.

Sau bài học, bạn có thể:

- Chọn nguồn dữ liệu theo câu hỏi vận hành.
- Phân biệt RUM metrics và retained events.
- Đọc Synthetic monitor theo assertion, lịch chạy, retry và location.
- Phân biệt database metrics với DBM Query Samples và Explain Plans.
- Chọn đúng loại network monitor cho kết nối, lưu lượng, đường đi hoặc thiết bị.
- Thiết kế scope, group, mẫu số và chính sách thiếu dữ liệu theo từng nguồn.
- Kết nối cảnh báo thành đường điều tra mà không coi tương quan là nguyên nhân.

## 1. Bắt đầu từ câu hỏi và vị trí quan sát

| Câu hỏi | Nguồn phù hợp để bắt đầu | Bằng chứng chính |
| --- | --- | --- |
| Người dùng thực đang gặp lỗi hoặc chậm ở đâu? | RUM | Session, view, action, resource, error hoặc metric tổng hợp tương ứng |
| Một hành trình hoặc endpoint có chạy được từ vị trí kiểm tra không? | Synthetics | Kết quả test, assertion, step, location và thời điểm chạy |
| Database hoặc query có chờ, chạy lâu hoặc thay đổi plan không? | Database metrics và DBM | Metric database, Query Samples, Explain Plans |
| Kết nối giữa hai thành phần có dấu hiệu bất thường không? | Cloud Network Monitoring | Dữ liệu kết nối và chỉ số client/server |
| Đường từ nguồn tới đích có RTT, loss hoặc jitter tăng không? | Network Path | Probe và dữ liệu đường đi |
| Một router, switch hoặc interface có vấn đề không? | Network Device Monitoring và metric liên quan | Trạng thái, lỗi, lưu lượng hoặc dữ liệu thiết bị |

Một tín hiệu có thể hỗ trợ nhiều câu hỏi, nhưng không nên yêu cầu nó chứng minh mọi tầng.

Ví dụ, HTTP test trả status đúng chưa chứng minh tất cả người dùng ở mọi quốc gia đều hoàn thành thanh toán. Database CPU bình thường chưa chứng minh không có một nhóm query bị khóa. RUM không có lỗi mới chưa chứng minh SDK còn gửi dữ liệu.

### 1.1. Chủ động và quan sát hoạt động thực

RUM và các nguồn database/network thường quan sát hoạt động được thu thập từ hệ thống thực tế. Synthetics tạo hoạt động kiểm tra theo kịch bản và vị trí đã chọn.

Hai cách bổ sung cho nhau:

- Có người dùng nhưng test chưa phủ đúng hành trình: RUM có thể thấy vấn đề mà test bỏ qua.
- Chưa có người dùng vào ban đêm: test chủ động vẫn có thể phát hiện đường vào hỏng.
- Chỉ một vùng hoặc trình duyệt bị ảnh hưởng: cần scope tương ứng để thấy.
- Thành phần nội bộ có dấu hiệu xấu: cần đối chiếu tác động thay vì suy từ trạng thái riêng.

### 1.2. Một nguồn có thể dẫn tới nhiều kiểu monitor

“Monitor theo nguồn” không có nghĩa mỗi sản phẩm chỉ dùng đúng một loại alert.

RUM có thể dùng metric tổng hợp hoặc event còn được giữ. Database có metric từ integration và dữ liệu DBM. Network có Agent checks, CNM, Network Path và metric thiết bị. Danh mục monitor Datadog phân biệt những loại này theo dữ liệu và điều kiện. [Monitor Types](https://docs.datadoghq.com/monitors/create/types/)

## 2. Một hợp đồng dữ liệu chung cho mọi monitor

Trước khi chọn threshold, điền các thông tin sau:

| Thành phần | Câu hỏi cần trả lời |
| --- | --- |
| Đối tượng | Application, hành trình test, database instance, cặp client/server hay thiết bị nào? |
| Nguồn | Metric, event được giữ, query snapshot, kết quả test hay probe? |
| Đơn vị | Số sự kiện, số đối tượng duy nhất, giây, byte/s, tỷ lệ hay trạng thái? |
| Scope | Những app, env, version, host, region hoặc endpoint nào được chọn? |
| Phép tính | Count, unique count, percentile, average, ratio hoặc điều kiện test? |
| Nhóm | Đơn vị nào có thể sở hữu và xử lý độc lập? |
| Thời gian | Cửa sổ, nhịp dữ liệu, delay hoặc lịch test nào? |
| Dữ liệu thiếu | Không hoạt động, không có mẫu hay mất đường thu thập? |
| Hành động | Người nhận cần làm gì đầu tiên? |
| Bằng chứng tiếp theo | Explorer, test result, query sample hoặc network view nào? |

Không cần tạo cùng một cấu hình năm phút và cùng một chính sách NO DATA cho mọi hàng. Mỗi nguồn có vòng đời và cách tạo dữ liệu khác nhau.

## 3. RUM monitor: từ trải nghiệm đã thu thập

### 3.1. RUM quan sát gì?

RUM giúp quan sát hoạt động và trải nghiệm web/mobile của người dùng trong phạm vi SDK và cấu hình thu thập. Tùy event, bạn có thể quan tâm số lỗi, view chậm, tương tác, resource hoặc phiên bản ứng dụng.

Monitor nên nêu rõ tập người dùng hoặc hoạt động đang đại diện:

```text
Ứng dụng: storefront web
Môi trường: prod
Trang hoặc view: checkout
Cohort: một nhóm version hoặc browser khi cần điều tra
Câu hỏi: tỷ lệ view có lỗi hoặc chỉ số trải nghiệm có vượt mức đã chọn không?
```

Không dùng số view để gọi là số người dùng, hoặc số error event để gọi là số session thất bại, nếu chưa có phép đếm và định nghĩa tương ứng.

### 3.2. Chọn metrics hay retained events

Datadog hiện cho phép chọn full traffic metrics hoặc retained events theo mô hình RUM đang dùng. Với RUM without Limits, metric được tính trước retention filters trên dữ liệu đã ingest; retained events phục vụ các thuộc tính và ngữ cảnh sự kiện chi tiết. [Alerting With RUM Data](https://docs.datadoghq.com/real_user_monitoring/guide/alerting-with-rum/#choosing-between-monitoring-metrics-and-events)

| Chọn nguồn | Phù hợp khi | Điều cần kiểm tra |
| --- | --- | --- |
| Metrics | Theo dõi xu hướng, availability, lỗi hoặc hiệu năng trên tập ingest | Dimension và metric có sẵn, cách tính, thời điểm cập nhật |
| Retained events | Cần điều kiện trên thuộc tính hoặc nhóm sự kiện cụ thể | Retention filters có giữ đủ dữ liệu cần cảnh báo không? |

“100% dữ liệu ingest” không có nghĩa tự phục hồi những session chưa được SDK gửi. Client sampling vẫn ảnh hưởng tập dữ liệu đầu vào. [Best Practices for RUM Sampling](https://docs.datadoghq.com/real_user_monitoring/guide/best-practices-for-rum-sampling/)

Cần ghi nguồn của monitor để người điều tra hiểu vì sao số tổng hợp và số event mở được có thể khác nhau.

### 3.3. Count, unique count và measure

RUM monitor hỗ trợ đếm event, đếm giá trị duy nhất của facet hoặc tổng hợp measure bằng các phép như average và percentile. Có thể thêm query và công thức tùy nguồn, cấu hình. [Real User Monitoring Monitor](https://docs.datadoghq.com/monitors/types/real_user_monitoring/#define-the-search-query)

Ba câu hỏi khác nhau:

| Câu hỏi | Đại lượng cần tìm |
| --- | --- |
| Có bao nhiêu lỗi được ghi nhận? | Count error events |
| Có bao nhiêu session bị ảnh hưởng? | Đếm session theo điều kiện hoặc unique session phù hợp |
| Các view có thời gian tải như thế nào? | Measure trên view, phép tổng hợp và đơn vị rõ |

Chỉ đổi tên notification không làm phép count biến thành tỷ lệ người dùng bị ảnh hưởng.

### 3.4. Thiết kế tỷ lệ theo cùng một đơn vị

Ví dụ trong một tập dữ liệu minh họa:

```text
20 view
6 view có ít nhất một lỗi
Tổng cộng 30 error events
```

Các phép tính:

- 6/20 = 30% view có lỗi.
- 30/20 = 1,5 lỗi trên mỗi view.
- 30/20 × 100 = 150 không phải tỷ lệ phần trăm view bị lỗi.

Nếu mục tiêu là tỷ lệ view có lỗi, tử số cần đếm view đáp ứng điều kiện, không đếm mọi error event. Nếu mục tiêu là số lỗi trung bình mỗi view, hãy đặt tên đúng đại lượng.

Hai query phải cùng app, môi trường, cohort và cách xử lý thời gian.

### 3.5. Chú ý vòng đời session và view

Một số RUM metrics được tính khi session hoặc view bắt đầu được nhận diện; một số khác khi đối tượng trở nên inactive. Chia hai metric khác thời điểm vòng đời trên cửa sổ ngắn có thể tạo tỷ lệ không như mong đợi. [RUM Metrics — When Metrics Are Computed](https://docs.datadoghq.com/real_user_monitoring/rum_without_limits/metrics/#when-metrics-are-computed)

Trước khi cảnh báo trên tỷ lệ, kiểm tra định nghĩa của từng metric và tập đối tượng trong mẫu số. Đừng tự coi mọi metric có chữ session đều cùng tập session trong từng phút.

### 3.6. Bản thiết kế RUM monitor minh họa

```text
Mục tiêu: phát hiện view checkout có lỗi tăng.
Nguồn: metrics phù hợp hoặc retained view events đã được kiểm tra.
Scope: application storefront, prod, view checkout.
Tử số: số view có ít nhất một lỗi theo định nghĩa của nhóm.
Mẫu số: số view trong cùng tập và cách xử lý vòng đời.
Window: chọn theo lưu lượng đủ để tỷ lệ có ý nghĩa.
Nhóm: version hoặc browser ổn định, chỉ khi có hành động tương ứng.
Điều kiện: tỷ lệ vượt mức được đối chứng bằng lịch sử.
Dữ liệu thiếu: phân biệt ít người dùng với SDK/pipeline mất tín hiệu.
Đọc tiếp: RUM Explorer, view/session liên quan, errors và backend trace nếu có.
```

Đây là đặc tả thiết kế, không phải payload API.

### 3.7. RUM không có dữ liệu

Một trang ít người truy cập ban đêm có thể không tạo event. Một sự cố khiến trang không tải SDK cũng có thể làm RUM giảm mạnh. Vì vậy, một monitor count giảm cần hiểu cả nhịp người dùng và khả năng thu thập.

Với điều kiện below trong monitor event được group, không nên mặc định một nhóm biến mất luôn được đánh giá như zero độc lập. Kiểm tra quy tắc no-data/below của đúng loại RUM monitor và thử scope cần bảo vệ.

Synthetics có thể bổ sung quan sát khi không có người dùng thực, nhưng cần đi đúng đường truy cập quan trọng.

## 4. Synthetic monitor: từ kết quả test chủ động

### 4.1. Monitor gắn với test

Khi tạo Synthetic test, Datadog tự tạo monitor liên quan. Điều kiện được quản lý trong cấu hình test; việc tạo Synthetic monitor diễn ra từ phần Synthetic Monitoring. [Synthetic Monitors](https://docs.datadoghq.com/monitors/types/synthetic_monitoring/)

Vì vậy, trước khi nghĩ về cảnh báo, cần định nghĩa test đo điều gì:

| Loại kiểm tra | Ví dụ điều kiện cần xác nhận |
| --- | --- |
| API HTTP | Status, nội dung và thời gian đáp ứng của một endpoint |
| Browser | Hoàn thành hành trình và assertion tại các bước |
| DNS/TCP/SSL hoặc subtype khác | Điều kiện kỹ thuật theo loại test |
| Private location | Kiểm tra từ mạng có khả năng truy cập mục tiêu nội bộ |

Một test chỉ kiểm tra trang đầu không chứng minh toàn bộ luồng đặt hàng. Một endpoint trả status thành công nhưng nội dung nghiệp vụ sai cần assertion phù hợp mới bị phát hiện.

### 4.2. Kết quả một lần chạy và trạng thái monitor

Synthetics áp dụng lịch chạy, fast retries, location và điều kiện theo thời gian để xác định trạng thái. Timer minimum duration bắt đầu sau lần fast retry cuối cùng thất bại. [Understanding Synthetic Monitor Alerting](https://docs.datadoghq.com/synthetics/guide/how-synthetics-monitors-trigger-alerts/)

Không mặc định mọi dòng Fail trong test results đều tạo một alert riêng. Cũng không mặc định một lần Pass ở một location làm mọi điều kiện cảnh báo được phục hồi.

### 4.3. Chọn location theo phạm vi cần bảo vệ

Một test từ mạng nội bộ có thể truy cập API qua đường khác người dùng bên ngoài. Một public location có thể gặp vấn đề DNS hoặc routing chỉ ở khu vực đó.

Thiết kế cần trả lời:

- Đường truy cập nào đại diện cho khách hàng hoặc dịch vụ phụ thuộc?
- Một location lỗi đã đủ cần hành động chưa?
- Có cần nhiều location cùng lỗi để phản ứng?
- Nếu chỉ một region còn lỗi, việc monitor recovery có phù hợp mục tiêu không?

Nếu yêu cầu mọi location cùng lỗi mới alert, bạn đang chấp nhận khả năng một sự cố cục bộ chưa tạo alert chung. Đây là quyết định phạm vi tác động, không chỉ là cách giảm nhiễu.

### 4.4. Ví dụ thiết kế Synthetic monitor

```text
Mục tiêu: kiểm tra người dùng có vào và xem được trang checkout.
Test: browser journey với tài khoản dữ liệu thử phù hợp.
Assertions: trang đúng, bước quan trọng hoàn thành, không chỉ mở URL.
Locations: các vùng đại diện cho đường truy cập cần bảo vệ.
Lịch chạy: đủ để phát hiện trong thời gian đội yêu cầu.
Fast retries: xử lý lỗi thoáng qua theo thiết kế.
Minimum duration: chọn cùng lịch chạy và retry.
Location rule: phản ánh sự cố cục bộ hay diện rộng cần cảnh báo.
Đọc tiếp: failed step, screenshot, waterfall, response và trace liên quan.
```

Chọn dữ liệu thử và kịch bản không tạo thao tác ngoài mục đích kiểm tra. Khi cần test giao dịch có tác dụng thật, thiết kế phải nêu rõ phạm vi và quyền đã được tổ chức chấp thuận.

### 4.5. CI/CD không đồng nhất với alert chạy lịch

Kết quả CI/CD-triggered Synthetic runs không được đánh giá cho Synthetic monitor alert như scheduled runs. Một lần chạy tay trên test đang active có thể ảnh hưởng trạng thái theo quy tắc riêng. [Synthetic Monitor — Run Types](https://docs.datadoghq.com/synthetics/guide/how-synthetics-monitors-trigger-alerts/#test-runs-that-generate-alerts)

Không dùng kết quả quality gate trong pipeline để suy monitor chạy lịch đã phục hồi. Kiểm tra đúng run type, môi trường và cấu hình.

### 4.6. Khi không có kết quả test

Không có kết quả có thể do test pause, lịch chưa chạy hoặc private location không thực hiện kịp. Cần kiểm tra cả hệ thống kiểm tra, không chỉ ứng dụng mục tiêu.

Nếu private worker mất kết nối hoặc quá tải, dữ liệu test thiếu không tự chứng minh API đã ngừng hoạt động. Một đường kiểm tra độc lập có thể giúp phân biệt.

Tách ba tình huống:

| Tình huống | Điều cần xem |
| --- | --- |
| Test chạy và assertion thất bại | Bằng chứng của lần chạy và mục tiêu |
| Test chưa chạy hoặc không có kết quả | Lịch, trạng thái test, location/worker và ingestion |
| Test chạy đường khác người dùng | Thiết kế đường vào, xác thực, DNS, proxy và dữ liệu thử |

## 5. Database monitor: chọn đúng lớp dữ liệu

### 5.1. Database metrics và DBM event không phải một nguồn duy nhất

| Lớp dữ liệu | Ví dụ câu hỏi |
| --- | --- |
| Metric từ integration/Agent | Connections, cache, replication lag hoặc tài nguyên có vượt mức không? |
| DBM Query Metrics | Query nào đóng góp thời gian, số lần chạy hoặc tải theo dữ liệu có sẵn? |
| DBM Query Samples | Query nào được quan sát đang chạy, chờ hoặc chạy lâu? |
| DBM Explain Plans | Plan có đặc tính hoặc cost thay đổi đáng chú ý không? |

Nếu muốn cảnh báo trên một metric database đã thu thập, chọn metric monitor và metric đúng định nghĩa. Nếu muốn cảnh báo từ Query Samples hoặc Explain Plans, DBM monitor có bộ chọn và query theo dữ liệu đó.

DBM monitor hỗ trợ Query Samples và Explain Plans, cùng các điểm bắt đầu như Waiting Queries hoặc Long Running Queries. [Database Monitoring Monitor](https://docs.datadoghq.com/monitors/types/database_monitoring/)

Không suy rằng có dashboard CPU của database là đã bật và thu thập đủ DBM query data.

### 5.2. Query sample là snapshot

Query Samples thể hiện các query đang chạy hoặc vừa hoàn thành tại thời điểm được quan sát; chúng không nhất thiết đại diện mọi lần thực thi. [Exploring Query Samples](https://docs.datadoghq.com/database_monitoring/query_samples/)

Một query chạy lâu có thể có nhiều cơ hội xuất hiện trong các snapshot hơn một query rất ngắn. Vì vậy, số mẫu không tự là số execution.

Cần biết monitor đang tính:

- Số event mẫu.
- Số giá trị duy nhất của một facet.
- Một measure trên tập mẫu.
- Một metric đã được thu thập riêng.

Đặt tên alert theo đại lượng thật của editor. Tránh gọi “1.000 query lỗi” khi query thực tế chỉ đếm mẫu hoặc unique statement.

### 5.3. Chọn instance và query scope

Một service có thể dùng nhiều database, proxy hoặc cluster. Database tag service không luôn trùng tên API.

Scope nên xác định rõ:

- Engine và môi trường.
- Instance hoặc cluster cần quan sát.
- Database/schema/user nếu có ý nghĩa.
- Query family hoặc statement được chuẩn hóa nếu phù hợp.
- Loại trạng thái chờ hoặc thời gian cần quan tâm.

Không gộp mọi database của tổ chức rồi dùng một threshold cho các workload rất khác nhau.

### 5.4. Ví dụ monitor truy vấn chờ

```text
Mục tiêu: phát hiện nhóm truy vấn chờ tăng bất thường trên database checkout.
Nguồn: DBM Query Samples.
Điểm bắt đầu: preset Waiting Queries trong giao diện.
Scope: prod và instance/cluster đã xác nhận phục vụ checkout.
Phép đo: đọc đúng count/unique count hoặc measure mà preset đang dùng.
Nhóm: instance hoặc database user khi nhóm đó có chủ sở hữu.
Window: theo nhịp thu thập và thời gian cần phản ứng.
Threshold: đối chứng với bình thường và giai đoạn có tác động.
Đọc tiếp: query samples, trạng thái chờ, blocker và tài nguyên database.
```

Không lấy số ví dụ trong một tài liệu làm threshold chung. Mức chờ bình thường phụ thuộc workload, pool và số kết nối.

### 5.5. Query chạy lâu cần ngữ cảnh

Một query batch chạy vài phút có thể được phép. Một query trên đường thanh toán chạy vài giây có thể đã gây tác động.

Thiết kế monitor nên gắn với loại workload thay vì chỉ chọn “duration > N” trên mọi query. Kiểm tra mẫu có đủ để phát hiện nhóm cần quan tâm và dữ liệu tương quan có mở được khi cảnh báo không.

Đơn vị duration trên nguồn và threshold cần được xác nhận trong giao diện. Không suy từ đơn vị của APM hoặc RUM sang DBM.

### 5.6. Explain plan cost không phải thời gian hoặc tiền

Plan cost là đại lượng không có đơn vị dùng để so sánh kế hoạch trong ngữ cảnh database. Nó không phải số ms và không phải chi phí hóa đơn. [Query Samples — Explain Plan Cost](https://docs.datadoghq.com/database_monitoring/query_samples/#explain-plan-cost)

Một cost lớn hơn có thể là lý do điều tra, nhưng chưa đủ chứng minh query thực chạy chậm hơn theo cùng tỷ lệ. Cần đối chiếu duration, số hàng, dữ liệu, cấu hình và plan phù hợp.

Nếu cảnh báo trên plan cost, đặt tên theo sự thay đổi plan hoặc cost đang quan sát, rồi dẫn người nhận tới việc so sánh có ngữ cảnh.

### 5.7. Không thấy sample không có nghĩa database rảnh

Có thể query không nằm trong tập mẫu, bộ thu bị gián đoạn hoặc scope không khớp. Cần đối chiếu metric database, activity và sức khỏe thu thập.

Một monitor event dưới 1 hoặc chính sách missing data cần được kiểm tra với nhóm mong muốn. Không mặc định monitor group by sẽ tự tạo một nhóm zero cho mọi database có trong inventory.

## 6. Network monitor: tên gần nhau nhưng điểm nhìn khác nhau

Network là một nhóm nguồn dữ liệu. Chọn sai loại có thể dẫn đến một phép đo không trả lời câu hỏi ban đầu.

| Nguồn hoặc loại monitor | Quan sát chính | Câu hỏi điển hình |
| --- | --- | --- |
| Agent TCP/HTTP checks | Trạng thái kiểm tra endpoint từ Agent | Endpoint có phản hồi theo điều kiện check không? |
| Cloud Network Monitoring | Kết nối và traffic giữa client/server | Cặp dịch vụ có retransmits, timeout hoặc lưu lượng khác thường không? |
| Network Path | Kết quả probe và đường từ nguồn tới đích | RTT, packet loss hoặc jitter trên đường kiểm tra có tăng không? |
| Network Device Monitoring metrics | Thiết bị và interface | Interface, router hoặc switch có lỗi hay sử dụng cao không? |
| NetFlow | Flow records từ thiết bị hỗ trợ | Nguồn/đích nào tạo lưu lượng và có vượt mức cần quan tâm không? |

Danh mục Network Monitoring của Datadog phân biệt CNM, Network Device Monitoring, NetFlow và Network Path. [Network Monitoring](https://docs.datadoghq.com/network_monitoring/)

Không coi mọi chỉ số có chữ latency là cùng một loại thời gian.

### 6.1. Agent network checks

Network monitor có thể dựa trên TCP hoặc HTTP check do Agent thực hiện, với điều kiện số lần fail/pass liên tiếp hoặc tỷ lệ check theo nhóm. [Network Monitor](https://docs.datadoghq.com/monitors/types/network/)

Điểm nhìn là nơi Agent thực hiện check. Nếu check TCP tới database thành công, điều đó cho biết khả năng kết nối theo phép kiểm tra đó; chưa chứng minh một SQL query hoàn thành nhanh hay ứng dụng dùng đúng credential.

Bản thiết kế cần ghi:

```text
Nguồn thực hiện check:
Endpoint và protocol:
Điều kiện thành công:
Nhịp chạy:
Số trạng thái fail/pass cần thiết:
Nhóm và scope:
Hành động khi không có kết quả check:
```

Nếu cần hành trình browser hoặc assertions API phức tạp từ nhiều vùng, xem Synthetics thay vì giả định Agent check và Synthetic test có cùng khả năng.

### 6.2. Cloud Network Monitoring

CNM monitor dùng query theo Network Analytics, chọn nhóm client/server, metric, cách xử lý traffic N/A và giới hạn kết quả. Các monitor có thể quan tâm throughput, retransmits, DNS failures hoặc chỉ số kết nối. [Cloud Networking Monitor](https://docs.datadoghq.com/monitors/types/cloud_network_monitoring/)

Ví dụ bộ lọc minh họa khi dữ liệu có các tag tương ứng:

```text
client_service:checkout-api server_service:orders-db
```

Đây là kiểu filter cho Network Analytics/CNM, không phải metric query đặt trong dấu ngoặc nhọn. Thay tên bằng các giá trị thật mà facet hiển thị và xác nhận đúng hai đầu kết nối.

Bản thiết kế minh họa:

```text
Mục tiêu: phát hiện chất lượng kết nối checkout-api → orders-db thay đổi.
Nguồn: CNM.
Client scope: workload thực hiện kết nối tới database.
Server scope: endpoint database/proxy đã xác định.
Metric: chọn chỉ số phù hợp từ editor.
Nhóm: region hoặc client/server ổn định có trách nhiệm xử lý.
Window: theo nhịp nguồn và tác động cần phát hiện.
Coverage: kiểm tra Agent/system-probe và traffic được quan sát.
Đọc tiếp: Network Analytics, connection details, host và traces liên quan.
```

### 6.3. Retransmits không phải số request HTTP lỗi

TCP retransmission phản ánh hoạt động truyền lại ở tầng TCP. Nó có thể là manh mối về kết nối, nhưng một lần truyền lại không tương đương một request HTTP thất bại.

Tương tự:

- Bytes không phải số giao dịch.
- TCP timeout không phải mọi loại timeout trong ứng dụng.
- RTT không phải toàn bộ thời gian thực thi database.
- Lưu lượng thấp có thể do ít request, đường hỏng hoặc nguồn quan sát thiếu.

Network Analytics cung cấp định nghĩa riêng cho throughput, volume, TCP và các chỉ số kết nối. Cần đọc đúng measure được chọn. [Network Analytics — Metric Definitions](https://docs.datadoghq.com/network_monitoring/cloud_network_monitoring/network_analytics/)

Nếu tính percent retransmits, tử số và mẫu số phải cùng phạm vi, hướng và cửa sổ; không gọi tỷ lệ đó là tỷ lệ người dùng lỗi hoặc packet loss đo bằng một loại probe khác.

### 6.4. N/A và giới hạn nhóm có thể tạo điểm mù

Một phần traffic không có tag service hoặc dimension đang chọn. Việc ẩn N/A làm biểu đồ gọn hơn, nhưng có thể loại phần traffic mà bạn chưa phân loại được.

Khi thiết kế monitor:

1. Xem lượng traffic có và không có tag.
2. Xác nhận query vẫn bao phủ dependency cần bảo vệ.
3. Xem giới hạn kết quả và quy tắc top groups.
4. Tách scope quan trọng nếu cần bảo đảm một cặp endpoint cụ thể được đánh giá.

Giới hạn nhóm là một phần phạm vi thực tế của monitor. Không mặc định mọi flow trong hạ tầng đều được đưa vào một query chỉ vì đã dùng group by.

### 6.5. Network Path monitor

Network Path monitor có thể dựa trên Test Runs hoặc Hops. Test Runs biểu diễn kết quả đường đi tổng thể; Hops cung cấp chi tiết từng hop. Các measure gồm end-to-end RTT, packet loss và jitter. [Network Path Monitor](https://docs.datadoghq.com/monitors/types/network_path/)

Đối với cảnh báo tác động đường đi, bắt đầu bằng nguồn-đích và kết quả end-to-end rõ ràng thường dễ hành động hơn cảnh báo mọi hop.

Đối với điều tra, hop-level giúp tìm vùng khác biệt. Kết quả probe vẫn cần được đọc theo giao thức và vị trí thực hiện, rồi đối chiếu với hoạt động ứng dụng. Một tín hiệu từ một đường kiểm tra không đại diện mọi tuyến người dùng.

### 6.6. Thiết bị và interface

Nếu câu hỏi là interface có down, errors hoặc sử dụng băng thông cao, dữ liệu từ NDM/integration metric thiết bị có thể phù hợp hơn một CNM query service-to-service.

Scope nên xác định thiết bị và interface ổn định. Kiểm tra tốc độ cổng, chiều inbound/outbound, đơn vị và trạng thái admin/operational theo dữ liệu đang thu thập.

Một interface chủ động shutdown theo kế hoạch khác interface đang được kỳ vọng hoạt động nhưng mất liên kết. Threshold hoặc trạng thái cần đi cùng vòng đời và cấu hình thiết bị.

### 6.7. Không có network data không phải không có vấn đề

Một kết nối không xuất hiện có thể do:

- Không phát sinh traffic.
- Query không chọn đúng client/server.
- Tag chưa phân giải.
- Agent hoặc nguồn thu thập không bao phủ đường đó.
- Thiết bị hoặc probe không gửi dữ liệu.
- Hệ thống đã chuyển sang endpoint khác.

Đừng đổi thiếu dữ liệu thành throughput zero rồi coi đó là bằng chứng chắc chắn mạng bị ngắt. Cũng đừng coi không có retransmits là kết nối khỏe nếu nguồn không còn được quan sát.

## 7. Những điều kiện không nên sao chép giữa các nguồn

### 7.1. Cùng năm phút nhưng không cùng ý nghĩa

| Nguồn | “Năm phút” có thể liên quan tới |
| --- | --- |
| RUM | Event hoặc metric của trải nghiệm người dùng, có vòng đời và độ trễ |
| Synthetics | Lịch chạy, fast retries và thời gian điều kiện location phải đúng |
| DBM | Snapshot hoặc query data theo nhịp thu thập |
| CNM/Network Path | Traffic/probe và cách tổng hợp trong cửa sổ |

Một lỗi bắt đầu cùng lúc có thể được các nguồn phát hiện ở các thời điểm khác nhau. Điều đó không tự là mâu thuẫn.

Khi ghép timeline, ghi thời điểm sự kiện, thời điểm dữ liệu đến và cửa sổ đánh giá nếu cần.

### 7.2. Count khác count

| Count | Không tự tương đương |
| --- | --- |
| RUM error count | Số người dùng hoặc session bị lỗi |
| Synthetic failed runs | Thời gian monitor ALERT |
| DBM query sample count | Tổng query executions |
| TCP retransmits | Số giao dịch thất bại |
| Network Path events | Số request ứng dụng |

Tên metric hoặc label “count” chưa đủ để hiểu đơn vị. Đặt tên monitor theo đối tượng được đếm.

### 7.3. Percentile cần đúng tập dữ liệu

P75 RUM page performance, p95 request duration trong APM và một percentile trên query samples không cùng tập quan sát.

Không so các con số chỉ vì đều có đơn vị thời gian. Cần biết điểm bắt đầu, kết thúc, tập mẫu và sampling của mỗi phép đo.

Ví dụ, một người dùng chờ trang bao gồm frontend render và nhiều request; một TCP RTT chỉ phản ánh một phần đường kết nối. Database query duration lại nằm ở một đoạn khác.

### 7.4. No data theo nhóm không phải inventory kỳ vọng

RUM, DBM và các nguồn event thường cần nhìn thấy nhóm trong dữ liệu để đánh giá nhóm đó. Nếu muốn bảo vệ từng app, database hoặc endpoint kỳ vọng, phải kiểm tra monitor có nhận diện và xử lý nhóm biến mất đúng yêu cầu không.

Một inventory cho biết tài nguyên phải tồn tại có thể cần đối chiếu riêng với dữ liệu đang báo cáo. Không suy nhóm biến mất là đã được kiểm tra bằng zero.

## 8. Phối hợp nguồn thành một đường điều tra

```mermaid
flowchart TD
    A["RUM: người dùng gặp lỗi hoặc chậm"] --> C["Khoanh vùng app, version, hành trình"]
    B["Synthetics: hành trình kiểm tra fail"] --> C
    C --> D["APM và logs: request, span và lỗi cụ thể"]
    D --> E["Database: query, chờ, plan và tài nguyên"]
    D --> F["Network: client/server, đường đi, thiết bị"]
    E --> G["Xác nhận giả thuyết và tác động"]
    F --> G
```

Sơ đồ là trình tự điều tra do nhóm thiết kế. Không yêu cầu mọi sự cố phải xuất hiện đủ ở mọi ô.

### 8.1. Dùng nguồn tác động và nguồn chẩn đoán đúng vai trò

RUM có thể phản ánh trải nghiệm người dùng. Synthetics cho biết hành trình kiểm tra đang chạy được không. Database và network giúp kiểm tra giả thuyết ở tầng phụ thuộc.

Một monitor chẩn đoán không nhất thiết cần paging cùng mức với monitor tác động. Nhưng nếu tín hiệu đó cảnh báo sớm một tình trạng đã biết cần phản ứng, nó vẫn có thể có quy trình riêng.

Thiết kế theo hành động và trách nhiệm, thay vì gửi mọi cảnh báo tới cùng một kênh.

### 8.2. Không bắt mọi nguồn cùng xấu mới thừa nhận tác động

Ví dụ, JavaScript regression có thể làm RUM lỗi và browser test fail, trong khi database và network bình thường. Nếu chỉ cảnh báo khi cả bốn nguồn cùng xấu, sự cố này có thể bị bỏ qua.

Một database lock cũng có thể làm request chậm trong khi TCP RTT không tăng đáng kể. Network monitor OK không bác bỏ bằng chứng chờ ở database.

Các điều kiện kết hợp chỉ nên phản ánh quan hệ mà nhóm thật sự muốn yêu cầu, không dùng để làm cảnh báo ít đi mà chưa đánh giá khả năng bỏ sót.

### 8.3. Giữ ngữ cảnh khi chuyển nguồn

Một bản điều tra nên giữ hoặc ánh xạ:

| Ngữ cảnh | Ví dụ |
| --- | --- |
| App hoặc hành trình | Storefront checkout |
| Môi trường | Prod |
| Version | Bản frontend hoặc service liên quan |
| Backend service | checkout-api |
| Database | Instance/cluster và database thực |
| Network | Client, server/proxy, region và port phù hợp |
| Thời gian | Mốc tuyệt đối và cửa sổ quan sát |

Không tự dùng cùng tag service cho mọi nguồn. Tên ứng dụng frontend, API và database có thể khác nhau. Mapping phải dựa trên kiến trúc và dữ liệu thật.

## 9. Tình huống xuyên suốt: checkout chậm

### 9.1. Tín hiệu ban đầu

Nhóm có bốn thiết kế quan sát:

| Nguồn | Mục tiêu |
| --- | --- |
| RUM | Phát hiện trải nghiệm checkout của người dùng xấu đi |
| Browser Synthetic | Kiểm tra hành trình checkout từ các location đã chọn |
| Database | Phát hiện dấu hiệu query chờ hoặc chạy lâu trên database phụ thuộc |
| Network | Quan sát cặp checkout-api tới endpoint database/proxy |

Một buổi sáng, RUM cho thấy cohort người dùng trên một version mới có view chậm tăng. Browser test cũng chậm ở một bước gửi yêu cầu xác nhận đơn.

### 9.2. Xác định phạm vi tác động

Người trực kiểm tra:

- Tất cả browser hay một nhóm?
- Một region hay nhiều region?
- RUM có đủ lưu lượng và sampling ổn định không?
- Synthetic test đang chạy version và đường vào nào?
- Assertion fail do thời gian, nội dung hay không tìm thấy phần tử?

Không kết luận “database chậm” chỉ vì bước gửi đơn mất nhiều thời gian.

### 9.3. Từ request tới database

Trace của request phù hợp cho thấy nhiều thời gian trong một thao tác database. DBM có mẫu query chờ tăng trên instance liên quan.

Người trực xác nhận:

- Instance đúng với dependency trong trace.
- Cùng khoảng thời gian.
- Query family liên quan.
- Trạng thái chờ và blocker theo dữ liệu có sẵn.
- Metric database có còn được thu thập đều không?

Những bằng chứng này giúp tăng độ tin cậy của giả thuyết chờ database. Số sample không được dùng trực tiếp như số request người dùng bị ảnh hưởng.

### 9.4. Đối chiếu network

CNM không cho thấy tăng rõ về retransmits hoặc chỉ số kết nối trên phạm vi đã kiểm tra. Điều này hỗ trợ việc tiếp tục điều tra trong database, nhưng cần xác nhận coverage và query đúng.

Không viết “network chắc chắn không có lỗi” chỉ từ một query không có giá trị xấu. Ghi cụ thể: “Không quan sát thấy thay đổi đáng kể ở các chỉ số và cặp endpoint đã kiểm tra”.

### 9.5. Kiểm tra sau hành động

Sau khi nguyên nhân được xử lý theo quy trình:

- DBM chờ giảm.
- Trace tương ứng ngắn hơn.
- Browser test hoàn thành trong điều kiện đã chọn.
- RUM có dữ liệu mới cho thấy cohort bị ảnh hưởng cải thiện.
- Network tiếp tục được quan sát.
- Các monitor phục hồi theo quy tắc riêng.

Không yêu cầu mọi monitor phải đổi trạng thái cùng giây. Cửa sổ, vòng đời dữ liệu và lịch chạy khác nhau tạo độ lệch hợp lý.

### 9.6. Một nhánh kết quả khác

Nếu DBM và network bình thường, browser test báo không tìm thấy nút trên version mới và RUM có lỗi JavaScript tương ứng, cần chuyển giả thuyết về frontend.

Nguồn dữ liệu được dùng để phân biệt giả thuyết. Việc đã tạo một database monitor không khiến database trở thành nguyên nhân ưu tiên trong mọi sự cố.

## 10. Chọn mức nhóm và tránh cảnh báo không có chủ sở hữu

### 10.1. Nhóm theo nơi có thể hành động

| Nguồn | Nhóm có thể hữu ích |
| --- | --- |
| RUM | App, version hoặc cohort có đủ dữ liệu |
| Synthetics | Test và location theo thiết kế tác động |
| Database | Instance, cluster, database user hoặc query family phù hợp |
| CNM | Cặp service, region hoặc workload |
| Network Path | Nguồn-đích hoặc nhóm probe |
| NDM | Thiết bị-interface |

Một group by có ích khi kết quả của nhóm dẫn tới người nhận hoặc hành động khác. Group theo định danh quá ngắn hạn có thể tạo nhiều nhóm khó có baseline và khó bàn giao.

### 10.2. Kiểm tra giới hạn nhóm và top values

Các nguồn có thể có giới hạn số nhóm hoặc số kết quả. Khi có nhiều dimension, phạm vi thực tế cần được xác nhận trong editor và preview.

Nếu một endpoint quan trọng có lưu lượng thấp, nó có thể không nổi lên trong một query tổng hợp lớn. Tách scope cần bảo vệ thay vì chỉ tăng số dimension.

### 10.3. Tách notification grouping và phép tính

Một query có thể cần chi tiết để chẩn đoán, trong khi thông báo được gộp ở mức có thể hành động. Kiểm tra cả hai lựa chọn để tránh số tin quá lớn hoặc mất nhóm quan trọng.

Đội nhận cảnh báo phải biết nơi mở danh sách nhóm và bằng chứng của nhóm cụ thể.

## 11. Chi phí dữ liệu và độ tin cậy cảnh báo

### 11.1. Retention và sampling có thể thay đổi tập điều tra

Với nguồn event được giữ, quyết định retention có thể ảnh hưởng khả năng query và mở bằng chứng chi tiết. Với RUM metrics tính trước retention, tập tổng hợp có thể rộng hơn tập event còn xem được.

Đừng coi việc không mở được một event tương ứng là bằng chứng metric tổng hợp sai. Cần biết đường dữ liệu của nguồn.

### 11.2. Nhịp test ảnh hưởng cả độ nhạy và lượng chạy

Synthetic test chạy dày hơn có thể rút ngắn thời gian phát hiện theo lịch, đồng thời tạo thêm execution. Retry và nhiều location cũng làm tăng số lần thực hiện.

Chọn theo hành trình quan trọng và thời gian phản ứng cần có. Không nhân số location chỉ để tất cả cảnh báo “chắc hơn” khi chúng không đại diện thêm một rủi ro cần bảo vệ.

### 11.3. Thu thập chi tiết cần mục đích

DBM samples, network flows, RUM events và traces giúp chẩn đoán, nhưng không phải mọi chiều dữ liệu đều cần group hoặc giữ ở cùng mức.

Ưu tiên:

- Tín hiệu tác động đủ rộng để biết khi nào cần phản ứng.
- Bằng chứng chi tiết đủ để điều tra các tình huống quan trọng.
- Tag ổn định để nối ngữ cảnh.
- Theo dõi đường thu thập để biết khi nào đang có điểm mù.

Không bổ sung mọi ID thành dimension chỉ vì muốn truy vấn được từng đối tượng ở mọi monitor. Cân nhắc giá trị, giới hạn nhóm và chi phí thu thập.

## 12. Thông báo và runbook theo nguồn

Một mẫu chung:

```text
Nguồn và monitor:
Phạm vi/nhóm:
Điều kiện đạt:
Giá trị và đơn vị:
Thời gian quan sát:
Tình trạng dữ liệu:
Ảnh hưởng cần xác nhận:
Bằng chứng mở tiếp:
Chủ sở hữu:
```

Bổ sung riêng:

| Nguồn | Ngữ cảnh cần có |
| --- | --- |
| RUM | App, view/cohort, version, metrics hay retained events |
| Synthetics | Test, failed step/assertion, locations và run type |
| DBM | Instance, nguồn samples/plan, query family hoặc trạng thái chờ |
| CNM | Client, server, measure và hướng traffic |
| Network Path | Source, destination, loại dữ liệu Test Runs/Hops |
| NDM | Device, interface, trạng thái hoặc metric liên quan |

Runbook nên dẫn người nhận từ bằng chứng đã có tới bước kiểm tra đầu tiên. Tránh một thông báo chung “dịch vụ lỗi” cho cả RUM tỷ lệ lỗi tăng và Synthetic location không gửi kết quả.

Thông báo thử chỉ kiểm tra đường gửi và nội dung theo phạm vi thử. Logic dữ liệu cần được xác minh riêng bằng query, preview hoặc lần chạy được kiểm soát.

## 13. Quy trình triển khai một nhóm monitor đa nguồn

1. Chọn một hành trình quan trọng.
2. Vẽ các thành phần và nguồn đã thu thập.
3. Chọn tín hiệu tác động từ RUM hoặc Synthetics phù hợp.
4. Chọn monitor database/network có hành động riêng và giá trị chẩn đoán.
5. Xác nhận scope và mapping giữa các nguồn.
6. Ghi định nghĩa count, measure, ratio và thời gian.
7. Kiểm tra dữ liệu thiếu và nhóm chưa xuất hiện.
8. So preview với giai đoạn bình thường và có tác động đã biết.
9. Kiểm tra thông báo tới đích được phép.
10. Theo dõi chất lượng sau triển khai và cập nhật chủ sở hữu.

Không cần tạo mọi monitor cùng lúc. Hoàn thiện một đường tác động → bằng chứng có thể điều tra thường có giá trị hơn một danh sách dài các alert không được nối ngữ cảnh.

## 14. Các lỗi thường gặp

| Sai lầm | Hệ quả | Cách sửa |
| --- | --- | --- |
| RUM error events chia view rồi gọi là phần trăm view lỗi | Tỷ lệ sai ý nghĩa, có thể trên 100% | Chọn cùng đơn vị cho tử số và mẫu số |
| RUM metrics và retained events được coi cùng tập | Khó giải thích số và thiếu bằng chứng | Ghi nguồn, sampling và retention |
| Một Synthetic Fail được coi là alert ngay | Bỏ qua retry, duration và location | Đọc toàn bộ test alerting rules |
| CI test pass được coi monitor chạy lịch đã OK | So sai loại execution | Kiểm tra run type và trạng thái monitor |
| DBM sample count được gọi tổng query executions | Đánh giá sai mức tải hoặc tác động | Xác nhận phép đo và dữ liệu snapshot |
| Explain plan cost được coi là ms | Threshold và kết luận sai | Đọc cost theo ngữ cảnh plan |
| TCP RTT được coi độ trễ toàn request | Khoanh vùng sai tầng | Đối chiếu traces và định nghĩa measure |
| Retransmits được gọi packet loss người dùng | Suy quá dữ liệu | Giữ đúng đơn vị tầng TCP |
| Ẩn N/A mà không xem coverage | Mất phần traffic chưa có tag | Kiểm tra tag và phần dữ liệu bị loại |
| Group by mọi ID có sẵn | Nhiều nhóm khó xử lý hoặc nằm ngoài giới hạn | Chọn đơn vị hành động ổn định |
| Không có dữ liệu được coi là thành công | Bỏ sót mất quan sát | Thiết kế chính sách theo từng nguồn |
| Chỉ báo khi cả bốn nguồn cùng xấu | Bỏ sót sự cố chỉ hiện ở một số tầng | Kết hợp điều kiện theo yêu cầu thật |
| Các monitor không đổi cùng lúc bị coi lỗi | Bỏ qua nhịp dữ liệu khác nhau | Ghép timeline theo cửa sổ và vòng đời |

## 15. Bài thực hành

### Phần A: Chọn nguồn đúng câu hỏi

Với mỗi câu hỏi, chọn nguồn bắt đầu và giải thích giới hạn:

1. Người dùng mobile trên version mới có trải nghiệm lỗi tăng.
2. Trang đăng nhập phải truy cập được khi không có người dùng thật.
3. Một database có nhiều truy vấn chờ hơn bình thường.
4. Kết nối từ service API tới proxy database có retransmits tăng.
5. Interface trên switch có lỗi vận hành.
6. Probe từ một vùng tới endpoint có packet loss tăng.

Không chỉ ghi tên sản phẩm; ghi đối tượng, measure và bằng chứng mở tiếp.

### Phần B: Kiểm tra định nghĩa tỷ lệ RUM

Có 50 view, 8 view có lỗi và 24 error events.

1. Tỷ lệ view có lỗi là bao nhiêu?
2. Số lỗi trung bình mỗi view là bao nhiêu?
3. Vì sao hai đại lượng cần tên monitor khác nhau?
4. Nếu retention chỉ giữ một phần session, cần kiểm tra gì trước khi dùng retained events?

Kết quả minh họa: 8/50 = 16% view có lỗi; 24/50 = 0,48 lỗi mỗi view. Tập dữ liệu thực cần được xác nhận theo nguồn và vòng đời.

### Phần C: Thiết kế Synthetic alerting rules

Một test có hai location. Nhóm muốn phát hiện sự cố cục bộ ở một location quan trọng nhưng giảm lỗi thoáng qua.

Viết:

- Hành trình và assertions.
- Test frequency.
- Fast retries.
- Minimum duration.
- Location rule.
- Cách phân biệt test fail và location không có kết quả.
- Bằng chứng cần mở khi nhận alert.

Giải thích vì sao yêu cầu “cả hai location phải fail” có thể không đáp ứng mục tiêu cục bộ.

### Phần D: Đọc DBM data

Chọn một query sample trong môi trường học và ghi:

- Instance/database.
- Trạng thái và duration theo đơn vị hiển thị.
- Đây có phải tổng mọi execution không?
- Có Query Metrics tương ứng không?
- Explain plan cost có ý nghĩa gì?
- Nếu tạo monitor, bạn sẽ đếm event, giá trị duy nhất hay measure nào?

Không dùng một sample đơn lẻ để kết luận toàn bộ database chậm.

### Phần E: Chọn network monitor

So sánh ba thiết kế:

```text
A. Agent kiểm tra TCP endpoint.
B. CNM quan sát traffic client-service → server-service.
C. Network Path đo kết quả probe source → destination.
```

Ghi điểm đặt nguồn quan sát, dữ liệu đầu ra, điều gì mỗi thiết kế xác nhận được và điều gì chưa xác nhận được.

### Phần F: Bàn giao sự cố đa nguồn

Dựng một timeline giả định có:

- RUM lỗi tăng.
- Browser Synthetic fail một step.
- DBM query chờ tăng.
- CNM không thấy thay đổi rõ trong phạm vi quan sát.

Viết kết luận tách ba phần: đã quan sát, giả thuyết và chưa xác minh. Không kết luận network chắc chắn tốt hoặc database chắc chắn là nguyên nhân chỉ từ danh sách trạng thái.

## 16. Câu hỏi tự kiểm tra

1. Vì sao chọn monitor cần bắt đầu từ nguồn và vị trí quan sát?
2. RUM metrics trước retention khác retained events ở đâu?
3. “100% ingested traffic” có bao gồm session SDK không gửi không?
4. Vì sao số error events không đồng nghĩa số session bị ảnh hưởng?
5. Những cấu hình nào quyết định một Synthetic failure thành alert?
6. Query Samples khác tổng số query executions thế nào?
7. Explain plan cost có phải thời gian hoặc chi phí hóa đơn không?
8. Agent network check, CNM và Network Path quan sát khác nhau ra sao?
9. Vì sao TCP RTT không đại diện toàn bộ thời gian một request?
10. Khi group biến mất, vì sao cần kiểm tra chính sách no-data/below?
11. Điều gì cần giữ khi chuyển từ RUM sang DBM hoặc network?
12. Vì sao không nên yêu cầu mọi nguồn cùng xấu trước khi phản ứng?

Một bộ monitor theo nguồn dữ liệu có giá trị khi mỗi điều kiện có đại lượng rõ, phạm vi đúng và hành động cụ thể. Việc nối các nguồn giúp kiểm tra giả thuyết và hiểu tác động, còn độ tin cậy của kết luận phụ thuộc vào những gì từng nguồn thực sự đã quan sát.
