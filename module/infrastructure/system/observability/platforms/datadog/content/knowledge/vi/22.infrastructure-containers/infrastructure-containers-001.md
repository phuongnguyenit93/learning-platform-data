# Host Map, host list và phạm vi dữ liệu của từng host

Khi một dịch vụ chậm, bản đồ hạ tầng có thể giúp tìm nhanh một host nổi bật. Nhưng một ô màu đỏ chỉ mô tả tín hiệu dùng để tô màu; một dòng xuất hiện trong danh sách cũng chưa chứng minh host đó có đủ metrics, logs và traces. Điều tra đúng bắt đầu từ việc nhận diện host, hiểu nguồn dữ liệu và kiểm tra phạm vi của từng tín hiệu.

Bài này dùng một nhóm máy thử chạy `orders-api` để hướng dẫn đi từ Host Map sang host list, mở thông tin một host và xác định điều gì đang được quan sát. Mục tiêu là biết sử dụng các màn hình làm bằng chứng cho vận hành, thay vì suy diễn sức khỏe ứng dụng từ màu sắc hoặc số lượng host.

## 1. Host là đối tượng hạ tầng nào?

Trong bài này, host là máy vật lý hoặc máy ảo cung cấp tài nguyên hệ điều hành. Trong Kubernetes, một worker node thường là host, còn pod và container là các thực thể chạy trên node đó. Một dịch vụ có thể chạy trên nhiều host; một host có thể chạy nhiều dịch vụ.

| Đối tượng | Ví dụ | Câu hỏi tương ứng |
| --- | --- | --- |
| Host | `lab-node-a` | Máy này có áp lực CPU, memory, disk hoặc network không? |
| Container | Một container của `orders-api` | Tiến trình trong giới hạn container dùng tài nguyên ra sao? |
| Pod | Một replica của Deployment | Replica có sẵn sàng, restart hoặc đổi node không? |
| Service ứng dụng | `orders-api` | Request có lỗi hoặc chậm trên toàn dịch vụ không? |
| Cloud resource | Một VM với instance ID cụ thể | Nhà cung cấp đang báo trạng thái và metrics nào? |

Không dùng các tên trên thay thế nhau. Ví dụ node còn nhiều RAM không loại trừ việc một container chạm memory limit. CPU trung bình của node thấp cũng chưa loại trừ một request bị khóa, một dependency chậm hoặc một container bị hạn chế CPU.

Host Map có thể hiển thị nhiều loại thực thể tùy cấu hình hiện hành. Vì vậy, bước đầu tiên luôn là nhìn loại resource đang được chọn. Nếu bản đồ đang vẽ pod thì số ô không phải số máy.

## 2. Host list và Host Map phục vụ hai cách nhìn

Host list thích hợp cho việc đọc từng hàng, so sánh cột, lọc cấu hình và mở chi tiết. Host Map giúp nhận ra phân bố, cụm tài nguyên có chung đặc điểm và những đối tượng khác biệt so với nhóm.

| Nhu cầu | Điểm bắt đầu hợp lý | Việc cần làm tiếp |
| --- | --- | --- |
| Tìm một hostname đã biết | Host list | Mở panel, xác nhận aliases và nguồn dữ liệu |
| So sánh nhiều host theo CPU | Host Map hoặc list có cột metric | Kiểm tra metric, thời gian và nhóm so sánh |
| Tìm host thiếu Agent | Host list với facet nguồn/cấu hình | Phân biệt cloud-only với lỗi Agent |
| Thấy một nhóm ở cùng zone có dấu hiệu khác thường | Host Map nhóm theo zone | Mở vài host, đối chiếu timeline và workload |
| Lập danh sách máy cần bổ sung tag | Host list hoặc view đã lưu | Xác nhận thiếu tag thật, sau đó xác định nguồn quản lý tag |
| Giải thích request chậm | APM kết hợp dữ liệu host | Giữ cùng khoảng thời gian, đúng identity và phạm vi |

Hai màn hình không phải hai hệ thống thu thập độc lập. Chúng là các cách nhìn lên dữ liệu Datadog đã nhận và liên kết. Chuyển sang bản đồ không tạo thêm metric còn thiếu; thêm cột logs không bật thu thập logs trên host.

Theo tài liệu hiện hành, Host List nhận host từ Agent hoặc cloud integrations và mặc định tập trung vào hoạt động trong 15 phút gần đây. Datadog cũng nhắc không dùng danh sách này để ước tính số host tính phí. [Tài liệu Host List](https://docs.datadoghq.com/infrastructure/list/).

## 3. Đặt phạm vi trước khi đếm hoặc so sánh

Trước khi đọc bất kỳ con số nào, xác nhận:

```text
Datadog organization và site đang mở
Loại resource đang hiển thị
Khoảng thời gian hoặc cửa sổ hoạt động của view
Bộ lọc environment, account/project, region, cluster, team
Các tùy chọn ẩn đối tượng thiếu metric hoặc thiếu nhóm
Metric và phép tổng hợp đang dùng
Quyền truy cập của người đang xem
```

Ví dụ nhóm vận hành dự kiến có 12 VM production trong hai cloud account. Một view chỉ lọc một account và một region còn 5 hàng. Kết luận đầu tiên là “view hiện tại có 5 host thỏa bộ lọc”, chưa phải “hệ thống mất 7 máy”.

Nếu cần đánh giá độ phủ, phải có tập kỳ vọng từ nguồn quản lý hạ tầng phù hợp. Datadog cho biết những gì nó nhận được trong phạm vi đang xem; nó không tự chứng minh không còn một VM ngoài phạm vi tích hợp, ngoài quyền truy cập hoặc chưa gửi dữ liệu.

Một ghi chú điều tra tốt có thể là:

```text
Org: sandbox vận hành
Resource: Host
Scope: env:lab + một project thử
Thời gian sự cố: 09:00–09:20, UTC+7
Inventory đang xem: cửa sổ hoạt động hiện tại của trang
Mục tiêu: đối chiếu bốn VM kỳ vọng, không tính billing
```

Đừng gộp thời gian sự cố trong quá khứ và danh sách host hiện đang hoạt động thành một sự thật. Với hạ tầng tự co giãn, tập host ở hai thời điểm có thể khác nhau dù tất cả telemetry đều được thu đúng.

## 4. Đọc Host Map như một truy vấn trực quan

Tài liệu Host Map hiện hành cho phép chọn main resource và secondary resource có quan hệ phân cấp, dùng Fill by để tô màu, Group by để sắp nhóm và Filter để giới hạn tập đối tượng. Size by có thể được dùng khi không cấu hình secondary resource. Các truy vấn được gợi ý hoặc lưu giúp mở lại cách nhìn. [Tài liệu Host Map](https://docs.datadoghq.com/infrastructure/hostmap/).

Một cấu hình học tập dễ giải thích:

```text
Main resource: Host
Scope: nhóm máy lab
Fill by: CPU usage hoặc một metric CPU đã xác định
Group by: environment, sau đó zone hoặc instance type
Secondary resource: chưa chọn trong lượt đầu
```

Sau đó trả lời lần lượt:

1. Mỗi ô đang đại diện cho đối tượng gì?
2. Giá trị nào quyết định màu của ô?
3. Giá trị đó là một điểm gần nhất hay được tổng hợp trên cửa sổ nào?
4. Màu đang dùng thang cố định hay thang thay đổi theo dữ liệu?
5. Đối tượng thiếu giá trị được hiển thị hay bị ẩn?
6. Mở host đó có thấy bằng chứng tương ứng không?

Nếu đổi Fill by sang số error logs, màu mới trả lời câu hỏi về logs đã được thu trong phạm vi truy vấn. Nó không còn là màu CPU. Đọc tiêu đề và cấu hình trước khi giải thích một ảnh chụp gửi trong cuộc điều tra.

Một ô lớn cũng không tự có nghĩa host có nhiều CPU, nhiều tiền hoặc nhiều request. Ý nghĩa của diện tích phụ thuộc Size by. Nếu không ghi metric đang điều khiển kích thước, người nhận ảnh có thể hiểu sai hoàn toàn.

## 5. Màu sắc không phải trạng thái monitor

Một host đỏ trên bản đồ CPU chưa chắc có monitor đang Alert. Monitor có query, ngưỡng, thời gian đánh giá, chính sách missing data và phạm vi riêng. Bản đồ có thể đang dùng một aggregation hoặc thang màu khác.

Ví dụ:

| Quan sát | Kết luận được phép | Điều còn phải kiểm tra |
| --- | --- | --- |
| Một ô màu đậm hơn các ô khác | Giá trị dùng tô màu khác nhóm trong cấu hình hiện tại | Metric, đơn vị, scale và số cụ thể |
| CPU cao trong một cửa sổ | Có mức sử dụng CPU cao theo metric đó | Có phải bình thường cho workload, có saturation hay ảnh hưởng request? |
| Một host không có màu metric | Chưa có giá trị phù hợp cho cách tô màu hiện tại | Thiếu dữ liệu, sai filter, identity hay chức năng chưa bật? |
| Tất cả ô đều xanh | Các giá trị hiển thị nằm trong phần xanh của palette | Có dữ liệu đủ, có lỗi ứng dụng hoặc tín hiệu khác không? |

Với dashboard widget, Datadog cho phép cấu hình palette và giới hạn min/max; có thể có quy tắc màu riêng. Một bản đồ dùng scale tự động khác bản đồ cố định từ 0 đến 100 ngay cả khi dữ liệu giống nhau. [Tài liệu Host Map Widget](https://docs.datadoghq.com/dashboards/widgets/hostmap/).

Khi cần so sánh hai thời điểm, ghi cả scale và aggregation. Hai ảnh có cùng màu nhưng khác giới hạn không chứng minh tải giống nhau. Ngược lại, màu đổi khi scale đổi không chứng minh host vừa xấu đi.

Đừng chỉ gửi ảnh toàn bản đồ với câu “node đỏ”. Hãy kèm hostname, metric, giá trị, cửa sổ thời gian và nhóm so sánh để người khác tiếp tục điều tra được.

## 6. Group by để tạo nhóm có thể so sánh

Group by sắp các đối tượng theo thuộc tính chung; nó không tự làm chúng có cùng năng lực hoặc workload. Một nhóm chứa cả máy 2 vCPU và 32 vCPU có thể gây hiểu nhầm khi chỉ so sánh CPU phần trăm.

Một trình tự nhóm hữu ích:

| Câu hỏi | Nhóm thử dùng | Lưu ý |
| --- | --- | --- |
| Sự cố chỉ ở một môi trường? | `env` | Tag phải có đúng trên thực thể được hiển thị |
| Một zone có khác nhóm còn lại? | Zone rồi instance type | Loại trừ khác biệt loại máy trước khi quy kết zone |
| Một cluster hoặc node pool có vấn đề? | Cluster rồi node pool | Xác nhận tag thực tế, không tự đoán tên khóa |
| Nhóm nào thiếu trách nhiệm vận hành? | Team/owner theo quy ước | Tag trống có thể do chưa được thu hoặc chưa được gắn |

Datadog hỗ trợ dùng tags để lọc và nhóm các màn hình hạ tầng. Chọn key đang có trong dữ liệu của tổ chức, thay vì sao chép một tên tag từ ví dụ rồi chờ nó tự xuất hiện. [Hướng dẫn sử dụng tags](https://docs.datadoghq.com/getting_started/tagging/using_tags/).

Đối với Host Map mới, trình chọn có thể hiển thị trường dạng `tags.<key>`, trong khi các trang khác có facet hoặc cú pháp tương ứng khác. Dùng gợi ý của trang hiện tại để tạo filter, sau đó mở một đối tượng để xác nhận nó thực sự thỏa điều kiện.

Trong lab, nên đổi một chiều nhóm mỗi lần. Nếu đồng thời thay environment, zone, metric và time window, bản đồ mới khó giúp xác định yếu tố nào làm kết quả thay đổi.

## 7. Dùng host list để đọc bằng chứng từng hàng

Sau khi phát hiện một đối tượng khác nhóm, tìm nó trong host list. Đọc hostname và các trường nhận diện trước, rồi mới đọc metric.

Danh sách hiện hành hỗ trợ filter/facet, cột thuộc tính, tags hoặc metrics và saved views. Panel host có thể cho xem aliases, tags, metrics, containers và các phần cấu hình/tín hiệu được bật. Việc xuất hiện phần nào phụ thuộc dữ liệu và khả năng đã cấu hình. [Tài liệu Host List](https://docs.datadoghq.com/infrastructure/list/).

Một bộ cột thực hành nên nhỏ, phục vụ một câu hỏi:

```text
Tên host
Cloud/account hoặc project
Environment
Zone/region
Nguồn telemetry hoặc Agent version nếu có
Một hoặc hai metric liên quan
```

Không cần thêm mọi cột. Một bảng quá rộng dễ làm hostname và phạm vi nằm ngoài màn hình, khiến người xem so sánh nhầm hai đối tượng.

Nếu sort theo một metric, kiểm tra giá trị missing. Không tự coi ô trống là số 0 hoặc để một hàng thiếu dữ liệu biến thành “host ít dùng tài nguyên nhất”. Một máy chưa có metric không nên đứng chung kết luận với một máy có metric bằng 0 được đo thật.

Saved view giúp tái sử dụng filter và cấu hình cột; nó không thay thế tài liệu về tập host kỳ vọng hoặc chính sách thu thập. Tên view nên mô tả câu hỏi, ví dụ “Lab — cloud hosts cần đối chiếu Agent”, thay vì tên mơ hồ như “mọi thứ ổn”.

## 8. Một host có thể xuất hiện nhờ nhiều nguồn

Hai host ở cạnh nhau có thể không có cùng độ phủ telemetry:

| Nguồn quan sát | Có thể cung cấp | Không nên mặc định |
| --- | --- | --- |
| Cloud integration | Metadata và metrics do nền tảng cloud công bố, theo cấu hình tích hợp | Agent đã cài, process/logs ứng dụng đã thu |
| Datadog Agent trên host | Dữ liệu hệ thống và các check/tính năng đã bật | Mọi database, log file và service đều được giám sát |
| OpenTelemetry Collector | Dữ liệu receivers/processors/exporters thực sự tạo và gửi | Chỉ cần nhận traces là đã có host CPU/memory |
| Tích hợp công nghệ cụ thể | Metrics hoặc service checks của công nghệ đó | Dữ liệu có cùng độ trễ, nhãn và phạm vi với metric hệ điều hành |

Ví dụ VM có logo cloud và CPU từ cloud integration nhưng không có thông tin Agent. Đây là bằng chứng VM được quan sát từ cloud; chưa phải lỗi thiếu `system.*` nếu chưa hề yêu cầu Agent hoặc host metrics collection.

Ngược lại, một host có Agent reporting cũng cần kiểm tra các tính năng cụ thể. Agent có thể gửi metrics hệ thống nhưng chưa được bật log collection, process collection hoặc application tracing theo yêu cầu.

Các default checks của Agent cung cấp dữ liệu hệ thống theo nền tảng; thu thập công nghệ khác cần integrations phù hợp. Không lấy “Agent có mặt” làm chứng nhận toàn bộ stack đã được kết nối. [Getting Started with the Agent](https://docs.datadoghq.com/getting_started/agent/).

Khi đối chiếu hai nguồn CPU, đừng gộp chúng chỉ vì cùng hostname. Tên metric, cách tính, độ phân giải, timestamp và nhịp gửi có thể khác. Chọn một nguồn rõ ràng cho mỗi biểu đồ và giải thích lý do so sánh.

## 9. Phạm vi dữ liệu của một host là một ma trận

Thay vì ghi “host đã onboard”, hãy dùng một ma trận độ phủ:

| Tín hiệu | Câu hỏi cần trả lời | Bằng chứng nên có |
| --- | --- | --- |
| Host identity | Dòng này là đúng máy nào? | Hostname, alias, cloud instance ID và vị trí |
| CPU/memory/disk/network | Có số đo của hệ điều hành hoặc nguồn cloud mong đợi? | Metric đúng tên, tag và thời gian |
| Integration metrics | Redis/database/web server có được thu không? | Check đang chạy và metrics của integration |
| Container data | Có nhìn đúng container trên host? | Container identity, thời gian chạy và liên hệ host |
| Process data | Có thấy process theo cấu hình mong đợi? | Process collection và quyền đọc cần thiết |
| Logs | Log nào được gửi, lưu và truy vấn được? | Một bản ghi có nguồn, timestamp và identity đúng |
| APM traces | Request nào được instrument? | Trace/span có service và liên hệ host đúng |
| Agent/Collector health | Bộ thu có hoạt động theo mong đợi? | Heartbeat, check status, diagnostics phù hợp |

Một dòng “logs: có” vẫn chưa đủ sâu nếu yêu cầu là error logs của `orders-api`. Có thể host chỉ gửi system logs. Tương tự, một trace được gắn hostname chưa chắc đủ đại diện mọi endpoint hoặc mọi replica.

Phạm vi hữu ích phải mô tả cả giới hạn: “Có host CPU và memory; có logs của một service; chưa thu application traces”. Cách ghi đó giúp người trực biết tín hiệu nào có thể dùng ngay và tín hiệu nào cần bổ sung.

Không điền “không có lỗi” vào ô chưa có dữ liệu. Dùng “chưa xác nhận”, “chưa cấu hình” hoặc “không áp dụng” với lý do rõ ràng.

## 10. Hostname, aliases và nguy cơ gắn nhầm máy

Một máy có thể được gọi bằng hostname hệ điều hành, cloud instance ID và các aliases. Điều tra cần đối chiếu chúng để biết dữ liệu nào thuộc cùng tài nguyên, thay vì đếm mọi chuỗi tên như những máy riêng.

Hai lỗi khác nhau cần phân biệt:

| Lỗi | Hậu quả có thể thấy |
| --- | --- |
| Một host bị nhận diện thành hai host | Cloud metrics và Agent metrics nằm ở hai nơi, số hàng có vẻ tăng |
| Hai host dùng cùng nhận diện không phù hợp | Dữ liệu của hai máy có thể bị lẫn, khó truy nguyên |

Trong AWS/Kubernetes, Agent dùng thông tin instance để giúp ghép dữ liệu Agent và cloud integration. Nếu không truy cập được metadata cần thiết, có thể xuất hiện host trùng. Hãy chẩn đoán hostname/alias trước khi chỉnh tay tên hàng loạt. [Tài liệu duplicate hosts trên Kubernetes/AWS](https://docs.datadoghq.com/containers/troubleshooting/duplicate_hosts/).

Không giải quyết bằng cách đặt cùng một `DD_HOSTNAME` cho mọi pod Agent. Mục đích là nhận diện đúng mỗi host, không làm số ô nhỏ đi bằng cách gộp những máy khác nhau.

Trong lab, chọn một host và ghi:

```text
Tên hiển thị trong Datadog
Hostname hệ điều hành nếu có quyền xem
Instance ID hoặc ID quản lý hạ tầng
Aliases đang có
Environment, account/project, region/zone
Khoảng thời gian host tồn tại
```

Chỉ khi các thông tin đó khớp mới dùng dòng host làm điểm nối sang logs, container hoặc trace.

## 11. Dữ liệu host khác dữ liệu container và ứng dụng

Một host có thể chịu tải bởi nhiều workload và tác vụ hệ thống. Khi thấy CPU tăng, bước tiếp theo là tìm phần nào tăng cùng thời gian; không tự quy toàn bộ CPU cho service đang bị điều tra.

Ví dụ host `lab-node-a` chạy `orders-api`, một batch job và tác vụ backup. Request chậm lúc 09:12 và host CPU tăng cùng lúc tạo ra một giả thuyết. Cần kiểm tra container/process tương ứng, lịch batch, disk hoặc network và trace của request để đánh giá giả thuyết đó.

```mermaid
flowchart TD
    A[Request chậm trong một khoảng thời gian] --> B[Service và replica liên quan]
    B --> C[Container hoặc process]
    C --> D[Host tại đúng thời điểm]
    D --> E[CPU, memory, disk, network]
    E --> F[Đối chiếu timeline và bằng chứng khác]
```

Liên hệ “container đang nằm trên host” cũng có thời gian hiệu lực. Pod có thể đã được reschedule sau sự cố. Nếu dùng host hiện tại của pod để giải thích dữ liệu cũ, bạn có thể đọc nhầm máy dù mọi tên service đều đúng.

Host khỏe theo CPU/memory không chứng minh dependency khỏe. Một request chờ database qua network có thể chậm trong khi host gần như nhàn. Hạ tầng là một lớp bằng chứng trong chuỗi điều tra, không phải kết luận cuối cho mọi lỗi ứng dụng.

## 12. OpenTelemetry cần host metrics và identity đúng

Nếu nguồn là OpenTelemetry, phân biệt ba thứ:

1. Ứng dụng tạo application metrics/traces.
2. Bộ thu đọc metrics của hệ điều hành.
3. Metadata xác định metrics thuộc host nào.

Một gateway Collector không tự đọc CPU của mọi host gửi trace đến nó. Cần thu dữ liệu host ở nơi có quyền và ngữ cảnh của host đó, rồi giữ identity qua pipeline.

Datadog hướng dẫn dùng host metrics collection cho các trải nghiệm hạ tầng; tương quan với trace cần hostname tương ứng của máy bên dưới. Nếu đã dùng DDOT Collector cùng Agent, tránh thêm một đường thu host metrics trùng mà chưa xác định nhu cầu. [Tài liệu OTel Host Metrics](https://docs.datadoghq.com/opentelemetry/integrations/host_metrics/).

Một lỗi cần cảnh giác là dữ liệu từ nhiều máy bị gắn hostname của gateway. Khi đó một host có thể trông quá tải hoặc có số lượng workload phi lý vì dữ liệu nguồn bị gắn sai.

Với OTel host metadata, cách khai báo và khả năng hiển thị phụ thuộc deployment cùng phiên bản. Đặc biệt ở gateway, không tự dùng thông tin CPU/OS của gateway làm metadata cho host nguồn. [Tài liệu Infrastructure List Host Information](https://docs.datadoghq.com/opentelemetry/mapping/host_metadata/).

Trong bước xác minh, đối chiếu một metric từ host biết trước với hostname trong Datadog. Chứng minh identity đúng trước khi dùng số lượng host hay biểu đồ theo host cho quyết định vận hành.

## 13. Thời gian, độ mới và mất dữ liệu

Cần phân biệt ít nhất ba thời điểm:

| Thời điểm | Ý nghĩa |
| --- | --- |
| Thời gian measurement/event | Khi hệ thống được đo hoặc sự kiện xảy ra |
| Thời gian dữ liệu đến backend | Khi đường thu thập đưa dữ liệu tới Datadog |
| Thời gian người dùng mở view | Khi bạn đang nhìn màn hình |

Một host vừa hiện trong inventory có thể vẫn thiếu một metric ở cửa sổ đang truy vấn. Cloud integration, Agent metrics và logs cũng có thể có độ trễ khác nhau. Vì vậy, hãy đọc timestamp của tín hiệu cụ thể, không chỉ dựa vào việc tên host còn trong danh sách.

Với hạ tầng ngắn hạn, host kết thúc có thể không còn trong view hoạt động hiện tại nhưng historical metrics vẫn có thể được truy vấn theo hostname/tags trong phạm vi lưu giữ áp dụng. Đừng xóa kết luận cũ chỉ vì máy đã rời inventory. [Tài liệu Datadog về infrastructure billing và historical data](https://docs.datadoghq.com/account_management/billing/).

Khi chưa thấy dữ liệu, kiểm tra theo thứ tự:

```text
Đúng org/site và resource type?
Filter có loại host hoặc tag cần tìm?
Đúng khoảng thời gian và timezone?
Host đã tồn tại, đã chạy workload trong khoảng đó?
Nguồn có thật sự thu metric/tín hiệu đó?
Dữ liệu có đang đến trễ hoặc bị mất?
Identity của dữ liệu có khớp host đang mở?
```

Không dùng khoảng thiếu làm số 0 khi tính mức sử dụng trung bình hoặc so sánh độ phủ. “CPU 0%” và “không có điểm CPU” là hai quan sát khác nhau, cần cách xử lý khác nhau trong dashboard/monitor.

## 14. Tách sức khỏe Agent, host và service

Ba lớp này liên quan nhưng không đồng nhất:

| Lớp | Một tín hiệu ví dụ | Điều tín hiệu chưa chứng minh |
| --- | --- | --- |
| Bộ thu | Agent còn reporting | Mọi check đều thành công, logs và traces đủ |
| Hệ điều hành | CPU/memory/disk trong ngưỡng quan tâm | Ứng dụng trả kết quả đúng hoặc dependency khỏe |
| Ứng dụng | Error rate/latency theo request | Host nào gây vấn đề, coverage mọi request đã đủ |

Host monitor của Datadog có thể theo dõi service check `datadog.agent.up` để biết Agent có gửi dữ liệu. Đây là kiểm tra tính liên tục của quan sát; không phải HTTP health check của `orders-api`. [Tài liệu Host Monitor](https://docs.datadoghq.com/monitors/types/host/).

Ví dụ Agent mất mạng tới Datadog trong khi ứng dụng vẫn phục vụ khách hàng. Host có thể mất visibility mà service chưa bị downtime. Trường hợp ngược lại, Agent và CPU bình thường nhưng ứng dụng trả HTTP 500 cũng hoàn toàn có thể xảy ra.

Ngoài ra, Agent infrastructure mode có thể chủ động giới hạn dữ liệu thu thập. Trước khi gọi một ô metric trống là sự cố, đối chiếu chế độ và cấu hình mong đợi. Các mode và phiên bản hỗ trợ phải được kiểm tra theo tài liệu đang áp dụng. [Tài liệu Configure Agent Infrastructure Modes](https://docs.datadoghq.com/agent/configuration/infrastructure-modes/).

Mẫu ghi nhận tốt là: “Agent còn reporting; metric CPU user có dữ liệu tới 09:20; chưa xác nhận logs ứng dụng; service có lỗi theo APM”. Mẫu này cho biết từng bằng chứng, không gom tất cả vào nhãn “host healthy”.

## 15. Lab: đối chiếu bốn host kỳ vọng

Giả sử lab có bốn VM do nhóm kiểm soát. Dữ liệu dưới đây là tình huống giả để luyện suy luận, không phải giá trị mặc định của Datadog:

| Host kỳ vọng | Điều thấy trong Datadog | Kết luận ban đầu |
| --- | --- | --- |
| `lab-node-a` | Agent và cloud data; có CPU user, có logs ứng dụng | Có ít nhất hai nguồn dữ liệu, cần xác nhận identity đã ghép đúng |
| `lab-node-b` | Agent metrics; CPU user nổi bật so với cùng loại máy | Có ứng viên cần điều tra CPU, chưa xác định nguyên nhân |
| `lab-node-c` | Cloud data; chưa có bằng chứng Agent | Xác minh kế hoạch cloud-only hay còn thiếu triển khai Agent |
| `lab-node-d` | Không tìm thấy trong view hiện tại | Kiểm tra filter, thời gian, nguồn tích hợp và vòng đời máy |

Thực hành theo các bước:

1. Mở host list trong org/site lab, bỏ các filter thừa và ghi scope.
2. Tìm từng host kỳ vọng, mở panel để đối chiếu ID và aliases.
3. Thêm ít cột cần thiết để so sánh nguồn cùng một metric.
4. Mở Host Map với main resource là Host và cùng scope.
5. Dùng metric CPU đã xác định để tô màu, nhóm theo loại máy hoặc zone.
6. Chọn `lab-node-b`, ghi con số cụ thể thay vì chỉ ghi màu.
7. Mở metric theo host, xem timeline quanh thời gian được quan tâm.
8. Đối chiếu workload/container/process nếu dữ liệu đó được bật.
9. Lập ma trận độ phủ, ghi phần nào chưa được quan sát.

Trong Metrics Explorer, một query minh họa cho CPU user của host thử là:

```text
avg:system.cpu.user{env:lab,host:lab-node-b} by {host}
```

Chỉ dùng sau khi xác nhận metric và các tag này thực sự có trong dữ liệu của bạn. `system.cpu.user` mô tả phần CPU ở user mode, không tự đại diện mọi trạng thái CPU hoặc mọi loại saturation. Query theo host giúp đối chiếu tín hiệu cụ thể; không thay nó bằng một metric khác mà giữ nguyên kết luận.

Ghi nhận cả aggregation theo thời gian và độ phân giải được hiển thị. Một spike ngắn có thể bị làm mờ trong cửa sổ dài; mức trung bình cao cũng có ý nghĩa khác mức cao ở một điểm.

## 16. Mẫu ghi nhận để người khác tiếp tục điều tra

Một bản ghi gọn nên chứa:

```text
Câu hỏi: Vì sao nhóm host cùng loại có một máy khác biệt?
Scope: org/site, env, account/project, region/zone, resource type
Host: tên hiển thị + ID/alias đã đối chiếu
Thời gian: bắt đầu, kết thúc và timezone
Nguồn: Agent/cloud/OTel, cùng phiên bản hoặc mode cần thiết
Metric: tên, đơn vị, filter, aggregation và độ mới
So sánh: nhóm máy nào, vì sao nhóm đó tương đương
Dữ liệu bổ sung: container/process/logs/traces đã có và còn thiếu
Quan sát: điều trực tiếp thấy trong dữ liệu
Giả thuyết: nguyên nhân cần kiểm chứng
Bước tiếp theo: bằng chứng nào có thể xác nhận hoặc bác bỏ giả thuyết
```

Ví dụ quan sát: “Trong 09:10–09:15 UTC+7, CPU user của `lab-node-b` cao hơn ba host cùng instance type; Agent vẫn gửi dữ liệu. Chưa có process data của cửa sổ đó.”

Ví dụ giả thuyết: “Batch job có thể chiếm CPU trên máy này.” Đây chưa phải kết luận. Bước tiếp theo có thể là đối chiếu lịch job, container metrics hoặc logs vận hành trong cùng cửa sổ.

Cách ghi tách quan sát và giả thuyết giúp tránh một vòng điều tra mà mọi người chỉ lặp lại “node đỏ” rồi thay đổi tài nguyên trước khi biết vấn đề nằm ở đâu.

## 17. Lỗi thường gặp và tiêu chí hoàn thành bài thực hành

| Lỗi thường gặp | Cách làm đúng hơn |
| --- | --- |
| Đếm ô bản đồ để tính số host toàn hệ thống | Xác nhận resource type, scope, thời gian và tập kỳ vọng |
| Host xuất hiện nghĩa Agent đã cài | Kiểm tra nguồn telemetry và bằng chứng Agent |
| Một cột trống là giá trị 0 | Kiểm tra missing data và phạm vi thu thập |
| Ô đỏ nghĩa monitor Alert | Mở metric/monitor và đối chiếu query cùng thời gian |
| CPU thấp nghĩa ứng dụng khỏe | Kiểm tra request, dependency và các tài nguyên khác |
| Cùng hostname là chắc cùng máy | Đối chiếu aliases, instance ID và vòng đời |
| Số host tăng nghĩa có thêm VM | Kiểm tra duplicate identity và filter trước |
| Host metric là metric riêng của service | Đi xuống container/process và đối chiếu workload |
| Có logs của host nghĩa đã có logs của ứng dụng | Kiểm tra source/service và bản ghi cụ thể |
| Host hiện tại của pod giải thích mọi dữ liệu cũ | Xác nhận pod nằm ở host nào tại thời điểm sự cố |
| Agent reporting nghĩa mọi chức năng đã bật | Kiểm tra mode, từng check và từng tín hiệu cần dùng |
| View hiện tại là danh sách tính phí | Dùng báo cáo usage/billing đúng mục đích |

Bài thực hành hoàn thành khi bạn có thể mở đúng một host từ map hoặc list, giải thích vì sao host xuất hiện, xác nhận identity, đọc một metric theo thời gian và mô tả rõ phần telemetry đã có. Bạn cũng cần chỉ ra ít nhất một giới hạn của dữ liệu hiện tại và bước tiếp theo để kiểm chứng một giả thuyết vận hành.

Kết quả hữu ích không phải một ảnh bản đồ có nhiều ô. Đó là khả năng trả lời chính xác: đang nhìn host nào, trong phạm vi nào, được quan sát qua nguồn nào, và bằng chứng hiện có cho phép kết luận đến đâu.