# Change Tracking và đối chiếu thay đổi với tín hiệu bất thường

Một biểu đồ bắt đầu tăng ngay sau lần triển khai mới là điểm khởi đầu tốt để điều tra. Nó chưa đủ để kết luận bản triển khai gây sự cố. Trong cùng khoảng thời gian có thể xuất hiện thay đổi cấu hình, tăng lưu lượng, bật feature flag hoặc vấn đề ở một dịch vụ phụ thuộc.

Change Tracking giúp đặt thay đổi của service và dependency vào cùng ngữ cảnh quan sát. Giá trị của nó nằm ở việc rút ngắn danh sách giả thuyết cần kiểm tra. [Tài liệu Change Tracking](https://docs.datadoghq.com/change_tracking/).

Bài học này trình bày cách nối timeline thay đổi với metrics, logs và APM traces trong Datadog; cách chọn phạm vi so sánh; và cách ghi nhận kết luận phù hợp với bằng chứng. Tình huống xuyên suốt là một hệ thống thanh toán có hai phiên bản chạy đồng thời, một feature flag và một cơ sở dữ liệu dùng chung.

## 1. Xác định câu hỏi điều tra trước khi mở timeline

Câu hỏi “Có thay đổi gì gần đây?” thường trả về quá nhiều kết quả. Hãy bắt đầu bằng một phát biểu có phạm vi rõ:

> Từ khoảng 14:03 UTC, tỷ lệ lỗi của yêu cầu tạo đơn hàng trên checkout-api ở production tăng. Cần xác định nhóm yêu cầu chịu ảnh hưởng và những thay đổi có thể giải thích cơ chế lỗi.

Phát biểu này chứa đối tượng, triệu chứng và khoảng thời gian. Người điều tra có thể kiểm chứng từng phần thay vì duyệt mọi thay đổi của tổ chức.

Một hồ sơ điều tra tối thiểu nên có:

| Thành phần | Ví dụ | Mục đích |
| --- | --- | --- |
| Service | `checkout-api` | Xác định luồng xử lý chính |
| Môi trường | `prod` | Tránh trộn với thử nghiệm |
| Khu vực | `region-a` | Phân biệt phạm vi ảnh hưởng |
| Endpoint hoặc thao tác | `POST /orders` | Giữ nguyên loại công việc khi so sánh |
| Triệu chứng | Tăng lỗi timeout và p95 | Xác định tín hiệu cần giải thích |
| Thời gian ban đầu | 13:45–14:30 UTC | Có dữ liệu trước và sau biến động |
| Người chịu trách nhiệm | Team Commerce | Xác định đầu mối điều tra tiếp |

Các giá trị trên là dữ liệu giả định của bài học. Tên thuộc tính khu vực, endpoint hay feature flag thực tế phải lấy từ telemetry đang có; không mặc định mọi tổ chức đều dùng cùng một schema.

Khi triệu chứng chưa rõ, hãy mô tả điều đã quan sát được. “Monitor chuyển ALERT” chính xác hơn “dịch vụ chết”, nếu bằng chứng duy nhất hiện có là trạng thái monitor.

## 2. Phân biệt thay đổi, dấu hiệu và hậu quả

Không phải mọi dấu mốc trên timeline đều đại diện cho một hành động chủ động. Phân biệt vai trò của chúng giúp tránh suy luận ngược.

| Loại dấu mốc | Ví dụ | Cách sử dụng trong điều tra |
| --- | --- | --- |
| Hành động thay đổi hệ thống | Triển khai mã, chỉnh timeout, đổi flag | Đặt giả thuyết về cơ chế tác động |
| Thay đổi điều kiện vận hành | Lưu lượng tăng, phân bố khách hàng đổi | Kiểm tra tải và cơ cấu công việc |
| Quan sát bất thường | Cảnh báo phân tích tự động | Dùng làm tín hiệu hỗ trợ |
| Hậu quả có thể phát sinh | Pod crash, retry tăng, queue dài | Xác định chuỗi diễn biến |

Một pod khởi động lại có thể gây gián đoạn. Nó cũng có thể là hậu quả của thiếu bộ nhớ sau khi lưu lượng tăng. Chỉ sắp xếp các điểm theo thời gian chưa giải quyết được hướng tác động.

Tương tự, một feature flag đổi lúc 14:02 có thể mở đường thực thi mới; nhưng lỗi lúc 14:04 vẫn có thể xuất phát từ dependency bị quá tải. Giả thuyết hữu ích cần nối được hành động với một cơ chế:

```text
Bật luồng tính ưu đãi mới
→ mỗi yêu cầu tạo đơn phát thêm truy vấn khóa bản ghi
→ thời gian chờ khóa tăng
→ span cơ sở dữ liệu kéo dài
→ yêu cầu vượt timeout
```

Mỗi mũi tên là một việc cần tìm bằng chứng. Timeline gợi ý chỗ bắt đầu; telemetry giúp kiểm tra chuỗi đó.

## 3. Hiểu độ bao phủ của nguồn thay đổi

Trước khi diễn giải “không thấy thay đổi”, cần biết hệ thống đang thu thập những loại nào.

Một số nguồn Datadog sử dụng gồm:

| Loại thay đổi | Nguồn hoặc điều kiện tiêu biểu |
| --- | --- |
| Backend deployment | APM và tag `version` |
| Feature flag | Nguồn flag được hỗ trợ hoặc custom event |
| Kubernetes manifest | Thu thập qua Agent |
| Database schema | Database Monitoring cho hệ quản trị được hỗ trợ |
| Traffic spike | APM |
| Thay đổi tự định nghĩa | Events API |

Điều kiện cụ thể khác nhau theo loại thay đổi và integration. Đối chiếu nguồn đang dùng với [Tracked Change Types](https://docs.datadoghq.com/change_tracking/change_types/).

Từ đó, lập một ghi chú ngắn cho ca điều tra:

```text
Đã có:
- APM của checkout-api, nhận diện được hai version.
- Sự kiện rollout của feature flag.
- Telemetry database cho cơ sở dữ liệu orders.
Chưa xác nhận:
- Thay đổi cấu hình do công cụ nội bộ thực hiện.
- Thay đổi ở dependency của bên thứ ba.
```

Ghi chú này giới hạn ý nghĩa của kết quả tìm kiếm. “Không có deployment được ghi nhận trong cửa sổ” khác với “hệ thống không thay đổi”. Câu thứ hai đòi hỏi độ bao phủ mà nhiều hệ thống chưa có.

Nếu vừa thiết lập nguồn thu thập sau khi sự cố xảy ra, không suy luận rằng dữ liệu lịch sử đã tự xuất hiện đầy đủ. Hãy xác nhận thời điểm nguồn bắt đầu hoạt động và phạm vi dữ liệu thực sự tìm được.

## 4. Ghép đúng danh tính trước khi ghép thời gian

Một thay đổi chỉ hữu ích khi liên kết được với đối tượng đang bất thường. Tên gần giống nhau chưa bảo đảm đó là cùng một service.

Trong ví dụ này, thống nhất ngữ cảnh điều tra:

```text
service = checkout-api
env = prod
region = region-a
version = v41 hoặc v42
operation = tạo đơn hàng
dependency = orders-db
```

Các giá trị phải có cùng ý nghĩa trên dữ liệu đang đối chiếu. Nếu pipeline phát event với `service:checkout` còn APM dùng `service:checkout-api`, người trực có thể phải tìm hai tên khác nhau mới thấy toàn bộ câu chuyện.

Một số sai lệch thường làm kết quả khó hiểu:

- Sự kiện triển khai không có môi trường, nên bản staging xuất hiện trong tìm kiếm rộng.
- Version thể hiện tên nhánh có thể thay đổi, trong khi nhiều artifact khác nhau cùng dùng tên đó.
- Service đổi tên nhưng dashboard vẫn lọc theo tên cũ.
- Thay đổi hạ tầng chỉ gắn tên cluster, chưa xác định workload chịu tác động.
- Team tag tồn tại nhưng không còn phản ánh chủ sở hữu hiện tại.

Cách xử lý trong ca điều tra là ghi rõ ánh xạ và nguồn bằng chứng. Ví dụ: “Event dùng tên checkout; pipeline xác nhận artifact này thuộc checkout-api/prod”. Sau ca điều tra, chủ sở hữu nguồn dữ liệu có thể sửa chuẩn định danh. Không nên âm thầm coi hai tên là một vì chúng có vẻ tương đồng.

Catalog có ích ở đây như điểm tập hợp ngữ cảnh sở hữu và quan hệ. Tuy nhiên, tên team trong catalog không chứng minh team đó thực hiện mọi thay đổi; thông tin người thực hiện phải lấy từ nguồn thay đổi tương ứng.

## 5. Mở Change Tracking từ điểm có triệu chứng

### 5.1. Bắt đầu từ monitor

Trên monitor status page, chọn đúng group đang điều tra rồi xem timeline; bấm một dấu mốc để mở chi tiết. Service cần được liên kết qua query, group hoặc service tag của monitor. [Cách dùng trên monitor](https://docs.datadoghq.com/change_tracking/).

Đừng dùng trạng thái tổng hợp của nhiều khu vực để diễn giải một thay đổi chỉ xảy ra ở một khu vực. Trước khi đọc timeline, ghi lại group đã chọn, query và time range.

Các biểu đồ trên trang trạng thái có vai trò khác nhau: Evaluated Data thể hiện kết quả đánh giá theo cấu hình monitor; Source Data thể hiện dữ liệu của truy vấn nền; Transitions thể hiện chuyển trạng thái theo group. Khả năng hiển thị phụ thuộc loại monitor và phiên bản trang trạng thái. [Status Graphs](https://docs.datadoghq.com/monitors/status/graphs/).

Trong thực hành, điều đó dẫn đến ba câu hỏi riêng:

1. Dữ liệu bắt đầu biến động lúc nào?
2. Cấu hình đánh giá chuyển biến động đó thành trạng thái cảnh báo như thế nào?
3. Thông báo được gửi lúc nào?

Nếu lỗi tăng từ 14:03 nhưng monitor cảnh báo lúc 14:06, hãy dùng 14:03 để tìm điểm bắt đầu triệu chứng. Mốc 14:06 vẫn quan trọng khi đánh giá tốc độ phát hiện.

### 5.2. Bắt đầu từ service

Ở service page, xem Recent Changes trong phần tổng quan. Hai góc nhìn Changes by Service và Changes by Service + Dependencies giúp mở rộng phạm vi từ service sang dependency. [Cách dùng trên service page](https://docs.datadoghq.com/change_tracking/).

Với checkout-api, trước tiên xem thay đổi của chính nó; sau đó mở phạm vi dependency khi trace cho thấy thời gian chờ ở orders-db hoặc một API khác. Cách mở rộng này giữ cuộc điều tra có hướng, thay vì xem mọi dấu mốc như những nghi phạm có trọng lượng ngang nhau.

### 5.3. Bắt đầu từ dashboard

Dashboard có ít nhất một timeseries widget có thể bật Show Overlays để xem timeline và lớp phủ thay đổi trên các widget được hỗ trợ. [Change Tracking trên dashboard](https://docs.datadoghq.com/change_tracking/).

Đối với dashboard điều tra, hãy đặt cạnh nhau lượng yêu cầu, tỷ lệ lỗi và độ trễ trong cùng phạm vi. Một đường tỷ lệ lỗi đứng riêng dễ gây hiểu nhầm nếu lượng yêu cầu gần bằng không.

## 6. Tách các loại thời gian đang nhìn thấy

Một thay đổi có thể mang nhiều mốc thời gian hợp lệ:

| Mốc thời gian | Câu hỏi được trả lời | Ví dụ |
| --- | --- | --- |
| Bắt đầu thao tác | Người hoặc hệ thống bắt đầu làm gì? | Pipeline bắt đầu 14:00 |
| Có hiệu lực | Hệ thống bắt đầu chạy hành vi mới khi nào? | Pod mới nhận traffic từ 14:01 |
| Được quan sát | Telemetry đầu tiên ghi nhận khi nào? | Trace v42 đầu tiên lúc 14:01:12 |
| Được phát hiện qua thu thập | Bộ thu phát hiện khác biệt khi nào? | Schema khác ở lần thu 14:07 |
| Được tiếp nhận | Nền tảng nhận dữ liệu khi nào? | Event đến muộn vì hàng đợi |
| Chuyển trạng thái monitor | Điều kiện đánh giá được thỏa khi nào? | ALERT lúc 14:06 |

Không thay thế các mốc này cho nhau.

Trong Deployment Tracking, thời gian first seen và last seen của version dựa trên trace quan sát được. Chúng không mặc nhiên là thời điểm pipeline bắt đầu hay hoàn tất triển khai. [Deployment Tracking](https://docs.datadoghq.com/tracing/services/deployment_tracking/).

Vì vậy, nếu v42 được triển khai nhưng chưa nhận yêu cầu, trace đầu tiên có thể xuất hiện sau. Ngược lại, một version cũ còn xử lý tác vụ dài cũng có thể tiếp tục xuất hiện sau khi rollout gần hoàn tất.

Với schema collection, Datadog có cấu hình thu thập định kỳ cho các hệ quản trị được hỗ trợ. Từ cơ chế đó có thể suy ra: mốc phát hiện khác biệt qua lần thu không đủ để khẳng định thời điểm câu DDL thực thi. Muốn biết chính xác hơn, cần đối chiếu nhật ký migration hoặc nguồn audit phù hợp. [Schema Explorer](https://docs.datadoghq.com/database_monitoring/schema_explorer/).

Khi thời điểm chưa chắc chắn, dùng khoảng:

```text
Schema đã khác giữa hai lần quan sát 13:57 và 14:07.
Chưa có bằng chứng xác định chính xác thời điểm có hiệu lực.
```

Cách ghi này giữ nguyên mức độ chắc chắn của dữ liệu, hữu ích hơn việc tự gán toàn bộ thay đổi vào 14:07.

## 7. Giữ đồng nhất thời gian khi chuyển giữa các trang

Một quy trình điều tra có thể đi qua monitor, service, trace và log. Mỗi lần chuyển trang là một cơ hội vô tình đổi phạm vi.

Trước khi ghi nhận bằng chứng, kiểm tra:

- Múi giờ đang dùng.
- Khoảng thời gian cố định.
- Service và môi trường.
- Khu vực hoặc group.
- Bộ lọc version, endpoint, loại lỗi.
- Khoảng dữ liệu trước và sau thay đổi.

Ưu tiên ghi một khoảng cố định như `2026-11-29 13:45–14:30 UTC` cho hồ sơ. Khoảng tương đối “last 15 minutes” sẽ dịch chuyển trong lúc điều tra và có thể không tái tạo được kết quả sau đó.

Nếu hệ thống dùng giờ Việt Nam, có thể ghi song song giờ địa phương và UTC trong ghi chú. Chọn một chuẩn làm trục chính cho toàn bộ timeline; tránh để bảng chứa cả hai loại giờ mà không có nhãn.

Độ rộng cửa sổ phải phù hợp với cơ chế. Đổi timeout có thể tác động ngay khi cấu hình được nạp. Bộ nhớ tăng do cache có thể cần thời gian tích lũy. Một migration có thể chỉ gây ảnh hưởng khi tác vụ nền chạm đến bảng liên quan.

Bởi vậy, hãy bắt đầu với cửa sổ vừa đủ có baseline rồi mở rộng có lý do. Việc mở rộng cần trả lời câu hỏi cụ thể, chẳng hạn “có dấu hiệu lock contention trước deployment hay không?”.

## 8. Tình huống: nhiều thay đổi gần cùng một cảnh báo

Giả sử hệ thống có các thành phần sau:

```mermaid
flowchart LR
    Client[Khách hàng] --> Checkout[checkout-api]
    Checkout --> Orders[(orders-db)]
    Checkout --> Payment[payment-api]
    Flag[Flag new-order-flow] -. Chọn đường xử lý .-> Checkout
    Pipeline[Pipeline triển khai] -. Version .-> Checkout
```

Các mốc thu được trong cùng một buổi:

| Thời gian UTC | Quan sát | Điều biết được lúc này |
| --- | --- | --- |
| 14:00 | Pipeline bắt đầu rollout v42 | Có hoạt động triển khai |
| 14:01 | Trace đầu tiên của v42 | Version mới đã xử lý ít nhất một yêu cầu được quan sát |
| 14:02 | Rollout flag new-order-flow được tăng | Phạm vi áp dụng flag đã thay đổi |
| 14:03 | Lỗi tạo đơn và p95 bắt đầu tăng | Triệu chứng đã xuất hiện trong dữ liệu |
| 14:06 | Monitor chuyển ALERT | Cấu hình đánh giá đã phát hiện vấn đề |
| 14:07 | Nguồn schema ghi nhận khác biệt | Có thay đổi giữa các lần quan sát schema |

Bảng này cố ý chứa các mốc có độ chính xác khác nhau. Chưa có cơ sở để chọn v42 chỉ vì nó là version mới, hoặc chọn schema chỉ vì nó gần cảnh báo hơn.

Tại thời điểm ban đầu, có ít nhất bốn giả thuyết hợp lý:

1. V42 gây lỗi trong mã tạo đơn.
2. Flag đưa nhiều yêu cầu vào một đường xử lý có vấn đề.
3. Thay đổi database làm tăng thời gian chờ.
4. Lưu lượng hoặc cơ cấu yêu cầu đổi, gây quá tải cho tài nguyên dùng chung.

Danh sách ngắn này giúp tổ chức bước tiếp theo. Không cần phát biểu cả bốn đều có xác suất như nhau; chỉ cần chỉ rõ bằng chứng nào sẽ làm từng giả thuyết mạnh lên hoặc yếu đi.

## 9. Chọn nhóm so sánh có khả năng phân biệt giả thuyết

So sánh toàn hệ thống trước và sau 14:00 cho biết có biến động, nhưng khó tách deployment khỏi flag vì cả hai cùng xảy ra.

Trong ví dụ, có thể phân nhóm theo hai chiều:

- Version cũ và mới.
- Đường xử lý có và không áp dụng flag.

Giả sử telemetry ứng dụng đã ghi nhận được trạng thái flag thực sự của từng yêu cầu. Trong cùng một cửa sổ, cùng endpoint, môi trường và khu vực, ta có dữ liệu minh họa sau:

| Version | Flag thực sự được áp dụng | Yêu cầu | Yêu cầu lỗi | Tỷ lệ lỗi |
| --- | --- | ---: | ---: | ---: |
| v41 | Tắt | 8.000 | 8 | 0,100% |
| v41 | Bật | 2.000 | 100 | 5,000% |
| v42 | Tắt | 1.600 | 2 | 0,125% |
| v42 | Bật | 400 | 20 | 5,000% |

Các số liệu do bài học giả định để minh họa phương pháp, không phải kết quả đo của Datadog.

Trong mỗi version, nhóm bật flag có tỷ lệ lỗi cao hơn nhóm tắt. Ngược lại, cùng trạng thái flag thì hai version có tỷ lệ khá gần nhau trong mẫu này. Điều đó làm giả thuyết liên quan đến đường xử lý của flag đáng ưu tiên hơn giả thuyết “chỉ v42 gây lỗi”.

Tuy nhiên, chưa thể kết luận flag là nguyên nhân gốc. Flag có thể được bật cho một loại khách hàng vốn tạo yêu cầu phức tạp hơn. Đường xử lý đó cũng có thể chỉ bộc lộ một vấn đề database đã tồn tại.

Điểm quan trọng là nhóm so sánh phải có khả năng phân biệt các giải thích cạnh tranh. Bảng chỉ chia theo version sẽ không đạt mục đích này nếu cơ cấu flag giữa các version khác nhau.

## 10. Diễn giải đúng số lượng, tỷ lệ và độ trễ

### 10.1. Luôn đi kèm mẫu số

Công thức tỷ lệ lỗi:

```text
Tỷ lệ lỗi = Số yêu cầu lỗi / Tổng yêu cầu × 100%
```

Version v41 có 108 lỗi, v42 có 22 lỗi trong bảng. Dùng tổng lỗi để nói v41 kém hơn sẽ bỏ qua việc v41 nhận nhiều yêu cầu hơn.

Nếu gộp các hàng:

```text
v41: 108 / 10.000 = 1,08%
v42:  22 /  2.000 = 1,10%
```

Sự khác biệt nhỏ này chưa phải bằng chứng thuyết phục rằng version mới tệ hơn. Với nhóm nhỏ hơn, kết quả cũng dễ biến động hơn khi chỉ thêm vài yêu cầu lỗi.

Khi tổng hợp nhiều nhóm, tính lại từ tổng tử số và tổng mẫu số. Không lấy trung bình đơn giản các tỷ lệ khi số yêu cầu của các nhóm khác nhau.

### 10.2. Kiểm tra cơ cấu yêu cầu

Hai nhóm cùng endpoint vẫn có thể khác nhau về:

- Kích thước giỏ hàng.
- Loại khách hàng hoặc tenant.
- Phương thức thanh toán.
- Cache hit hoặc miss.
- Số lần retry.
- Khu vực dữ liệu được truy cập.

Không nhất thiết thêm tất cả các chiều thành tag metric. Trước hết dùng những thuộc tính quan sát đã có và phù hợp với câu hỏi; bổ sung instrumentation có chọn lọc khi phát hiện khoảng trống.

Tỷ lệ rollout được cấu hình cũng không bảo đảm đúng tỷ lệ request thực tế. Ví dụ, chọn theo người dùng có thể tạo số yêu cầu rất khác nhau giữa nhóm vì mỗi người dùng có mức hoạt động khác nhau. Hãy đo số request thực sự thuộc nhóm.

### 10.3. Dùng độ trễ cùng phân bố công việc

Nếu p95 tăng sau deployment, kiểm tra lượng yêu cầu và cơ cấu công việc trước khi quy cho mã mới. Nhóm mới có thể nhận nhiều thao tác nặng hơn.

Không cộng hoặc lấy trung bình các p95 để tạo p95 tổng thể. Khi cần so sánh phân vị cho một phạm vi, tính từ nguồn phân bố phù hợp của chính phạm vi đó.

Một bảng so sánh hữu ích có thể ghi riêng số yêu cầu, tỷ lệ lỗi, p50, p95 và loại tác vụ cho từng cohort. Những cột này giúp người đọc biết “chậm hơn” đang nói về nhóm nào.

## 11. Dùng Deployment Tracking để kiểm tra giả thuyết về version

Khi có `version`, trang service có thể trình bày requests, errors và error rate theo version. Deployment comparison hỗ trợ đối chiếu hai version, gồm khác biệt về lỗi và endpoint. Chỉ báo loại lỗi mới phản ánh lỗi chưa được thấy ở version trước; nó không chứng minh version mới đã tạo ra lỗi đó. [Deployment Tracking](https://docs.datadoghq.com/tracing/services/deployment_tracking/).

Áp dụng vào tình huống:

1. Chọn hai version thực sự cùng xử lý endpoint đang có vấn đề.
2. Giữ cùng khoảng thời gian để giảm tác động của thay đổi tải theo giờ.
3. So sánh tỷ lệ lỗi cùng số request.
4. Mở rộng theo khu vực hoặc nhóm flag nếu dữ liệu cho phép.
5. Xem trace đại diện để tìm khác biệt đường thực thi.

Nếu v42 chỉ nhận traffic sau 14:01, không so sánh số lỗi của nó trong 30 phút với v41 chạy đủ cả 30 phút mà bỏ qua thời gian hoạt động.

Nếu một loại lỗi chưa xuất hiện ở v41 trong mẫu, cách ghi phù hợp là “chưa quan sát thấy lỗi này ở v41 trong phạm vi đang xét”. Để nói v41 không thể gặp lỗi cần thêm bằng chứng về mã, đường xử lý hoặc điều kiện tái hiện.

Tương tự, sau bản sửa, không thấy lỗi trong vài trace đầu tiên chưa chứng minh đã hết lỗi. Cần đủ lưu lượng đại diện và đủ thời gian quan sát cho cơ chế đang kiểm tra.

## 12. Nối giả thuyết với APM traces và logs

Sau bảng cohort, cần tìm bằng chứng về cơ chế. Trong ví dụ, chọn một số yêu cầu lỗi của từng version thuộc nhóm bật flag, rồi đối chiếu với yêu cầu thành công phù hợp.

Một chuỗi quan sát giả định:

```text
Yêu cầu lỗi:
- Endpoint tạo đơn.
- Flag new-order-flow được áp dụng.
- Span truy vấn orders kéo dài.
- Phần lớn thời gian chờ nằm ở thao tác khóa bản ghi.
- Ứng dụng kết thúc bằng timeout.

Yêu cầu thành công để đối chiếu:
- Cùng endpoint và khoảng thời gian.
- Flag không được áp dụng.
- Không đi qua truy vấn khóa bổ sung.
- Thời gian database thấp hơn rõ rệt.
```

Những thông tin này hỗ trợ giả thuyết rằng đường xử lý mới tạo điều kiện cho lock contention. Chúng vẫn cần được đối chiếu với dữ liệu database và cách chọn mẫu.

Với log, sử dụng các định danh thực sự tồn tại trên bản ghi để nối về request hoặc trace. Không coi việc cùng timestamp đến mức giây là liên kết duy nhất giữa hai bản ghi.

Tách rõ hai cấp bằng chứng:

| Bằng chứng | Có thể hỗ trợ | Chưa đủ để khẳng định |
| --- | --- | --- |
| Một trace timeout ở database | Request cụ thể chờ database | Mọi request đều có cùng nguyên nhân |
| Nhiều trace lỗi cùng đường xử lý | Mẫu lỗi lặp lại trong phạm vi quan sát | Tỷ lệ lỗi của toàn bộ traffic |
| Log có request hoặc trace ID trùng | Liên hệ các bản ghi của cùng tác vụ | Hai tác vụ khác nhau có cùng nguyên nhân |
| Log xuất hiện sau thay đổi | Trình tự quan sát | Quan hệ nhân quả |

Nếu dữ liệu trace chỉ đại diện cho một phần yêu cầu, không dùng số trace tìm thấy thay cho tổng số request của service mà chưa hiểu cơ chế lấy mẫu và phạm vi truy vấn.

Trong ghi chú điều tra, ghi rõ nguồn cho từng số liệu: request metric, log count, trace được lưu hay counter nghiệp vụ. Chúng có thể đếm các đơn vị khác nhau.

## 13. Mở rộng sang dependency theo đường thực thi

Một service có thể biểu hiện lỗi dù chính nó không có thay đổi gần đây. Nguyên nhân cần điều tra có thể nằm ở thành phần nó gọi đến.

Với checkout-api:

- Nếu trace chậm chủ yếu ở orders-db, ưu tiên kiểm tra database và đường truy vấn.
- Nếu lỗi tập trung ở payment-api, kiểm tra phản hồi và thay đổi của dịch vụ thanh toán.
- Nếu thời gian chờ nằm trước khi tạo span xử lý, xem lại hàng đợi hoặc giới hạn tài nguyên của ứng dụng.
- Nếu mọi dependency đều bình thường nhưng thời gian CPU tăng, giả thuyết về mã thực thi cần được xem xét thêm.

Không phải mọi dependency xuất hiện trong catalog hoặc sơ đồ đều liên quan trực tiếp đến một ca lỗi. Hãy ưu tiên dependency trên đường request bị ảnh hưởng.

Ngược lại, thiếu một cạnh quan hệ không chứng minh dependency không tồn tại. Một số đường gọi có thể chưa được instrument hoặc chỉ chạy ở tác vụ hiếm. Khi trace không có đủ thông tin, ghi rõ khoảng trống và dùng kiến thức hệ thống đã được xác nhận để bổ sung giả thuyết.

Với tài nguyên dùng chung, cần giữ ý thức về chiều tác động:

```text
Tăng retry của checkout-api
→ tăng tải orders-db
→ làm chậm một service khác
```

Service khác bị chậm cùng lúc không tự động trở thành nguyên nhân của checkout-api. Đối chiếu thời điểm bắt đầu, loại tải và đường gọi giúp phân biệt tác nhân ban đầu với ảnh hưởng lan truyền.

## 14. Đọc thay đổi cấu hình và snapshot với đúng giới hạn

Một config diff có thể rất hữu ích: timeout đổi từ 2 giây thành 500 mili giây giải thích vì sao một thao tác vốn chậm nhưng thành công lại bắt đầu bị cắt sớm.

Tuy vậy, cần xác định ứng dụng đã nạp cấu hình đó hay chưa. Giá trị được lưu ở control plane và giá trị tiến trình đang sử dụng có thể khác nhau trong giai đoạn rollout.

Với Resource Changes, Datadog mô tả chế độ snapshot so sánh cấu hình theo chu kỳ 5–15 phút, thể hiện khác biệt ròng và có thể bỏ qua trạng thái trung gian. Tính năng này đang ở Preview. [Resource Changes](https://docs.datadoghq.com/infrastructure/resource_catalog/resource_changes/).

Hệ quả khi lập timeline:

- Không dùng mốc snapshot như một bằng chứng chính xác đến giây về lúc cấu hình có hiệu lực.
- Một thay đổi rồi hoàn nguyên giữa hai snapshot có thể không hiện thành khác biệt.
- Cần nguồn bổ sung nếu câu hỏi đòi hỏi biết ai thực hiện và chuỗi thao tác chi tiết.

Đây là suy luận từ cơ chế snapshot, không phải lý do loại bỏ dữ liệu. Hãy dùng diff để xác định trường nào cần kiểm tra, rồi tìm timestamp và quá trình áp dụng từ nguồn phù hợp.

Tương tự, khi schema mới được phát hiện lúc 14:07, hãy hỏi migration tác động đến bảng nào và đường request lỗi có sử dụng bảng đó không. Một diff không nằm trên đường thực thi cần bằng chứng bổ sung trước khi được ưu tiên.

## 15. Đối chiếu feature flag theo hành vi thực tế

Datadog có thể ghi nhận thay đổi flag và liên kết dữ liệu flag với service khi đã có nguồn, cấu hình và instrumentation tương ứng. Thông tin thay đổi có thể gồm giá trị trước/sau, rollout, môi trường và người thực hiện. [Feature Flag Changes](https://docs.datadoghq.com/change_tracking/change_types/feature_flags/).

Trong điều tra, phân biệt:

```text
Cấu hình flag:
Tại thời điểm T, chính sách rollout được điều chỉnh.

Hành vi của request:
Tại thời điểm T', request R thực sự nhận giá trị bật.
```

Một event về chính sách rollout không thay thế bằng chứng về giá trị đã áp dụng cho từng request. Cache cục bộ, cách phân nhóm hoặc thời điểm refresh có thể làm hai mốc không trùng nhau.

Nếu chưa có thuộc tính flag trên telemetry, vẫn có thể điều tra bằng cách đối chiếu đường thực thi hoặc cohort đã được nguồn ứng dụng xác nhận. Hãy nói rõ đây là phép suy ra, nêu giới hạn của nó và tránh gán nhãn chắc chắn cho từng request.

Trong ví dụ, bảng hai chiều chỉ hợp lệ khi cột “flag được áp dụng” phản ánh một quan sát đáng tin cậy. Nếu cột đó được đoán từ thời gian sau 14:02 thì bảng không còn tách được nhóm bật và tắt như mong muốn.

## 16. Ghi ma trận bằng chứng thay cho danh sách phỏng đoán

Một bảng ngắn giúp cả nhóm nhìn thấy vì sao một giả thuyết được ưu tiên.

| Giả thuyết | Bằng chứng hỗ trợ trong ví dụ | Bằng chứng làm yếu đi hoặc còn thiếu | Bước phân biệt tiếp |
| --- | --- | --- | --- |
| V42 tự gây lỗi | Version mới xuất hiện gần triệu chứng | Cả v41 và v42 đều lỗi cao ở nhóm bật flag | So cùng loại request và trạng thái flag |
| Đường xử lý do flag mở ra có vấn đề | Lỗi tập trung ở nhóm bật; có span khóa bổ sung | Chưa loại hết khác biệt khách hàng | Kiểm tra cohort phù hợp và dữ liệu chờ khóa |
| Schema gây lỗi | Có diff schema trong cửa sổ rộng | Chưa rõ giờ hiệu lực và bảng bị tác động | Đối chiếu migration cùng đường truy vấn |
| Tăng tải gây quá tải | Có thể phù hợp nếu retry hoặc traffic tăng | Chưa chứng minh thứ tự diễn biến | So tổng request, retry và tài nguyên theo thời gian |

Mỗi ô cần chỉ ra dữ liệu đang có, không chỉ ghi “có thể”. Nếu chưa có dữ liệu, dùng “chưa xác nhận” và nêu cách xác nhận.

Có thể ghi mức độ kết luận theo ba cấp:

- **Quan sát:** lỗi tập trung ở nhóm bật flag trong cửa sổ và phạm vi đã nêu.
- **Giả thuyết được ưu tiên:** đường xử lý do flag mở ra có liên quan đến lock contention.
- **Kết luận đã được củng cố:** sau khi đối chiếu cơ chế, nhóm đối chứng và kết quả can thiệp, bằng chứng nhất quán với chuỗi tác động được mô tả.

Các cấp này giúp người đọc phân biệt dữ liệu với cách giải thích. Không cần gán phần trăm độ tin cậy nếu không có phương pháp để tính nó.

## 17. Chọn hành động giảm tác động và đo kết quả

Khi tác động đang tiếp diễn, đội vận hành có thể cần giảm thiểu trước khi hoàn tất phân tích nguyên nhân gốc. Hành động nên phù hợp phạm vi ảnh hưởng, khả năng hoàn tác và quyền vận hành đã được xác định của đội.

Với tình huống giả định, nếu runbook và quyền vận hành cho phép giảm rollout của flag, đó là một phương án cần cân nhắc dựa trên bằng chứng hiện có. Ghi lại thời điểm, phạm vi, người thực hiện và trạng thái trước/sau để kết quả có thể được đối chiếu.

Không nên gọi mọi hành động hoàn tác là tương đương:

| Hành động | Câu hỏi phải giải quyết trong ca này |
| --- | --- |
| Giảm rollout flag | Có loại bỏ đúng đường xử lý đang lỗi không? |
| Rollback ứng dụng | Phiên bản trước còn tương thích với schema và dữ liệu hiện tại không? |
| Hoàn nguyên cấu hình | Giá trị nào đã thực sự được nạp, cần bao lâu để áp dụng? |
| Điều chỉnh database | Có xử lý cơ chế chờ khóa đã xác nhận không? |

Sau can thiệp, quan sát các tín hiệu đã dùng để xác định triệu chứng:

1. Lượng yêu cầu vẫn đủ để đánh giá.
2. Tỷ lệ lỗi của endpoint và cohort liên quan giảm.
3. Độ trễ cải thiện trong cùng phạm vi.
4. Thời gian chờ ở dependency phù hợp với giả thuyết.
5. Không xuất hiện tác động mới ở luồng nghiệp vụ liên quan.

Nếu lỗi giảm vì traffic rơi về gần không, chưa thể gọi đó là khôi phục. Nếu ứng dụng hết timeout nhưng số đơn hàng thành công giảm mạnh, cần tiếp tục xem ảnh hưởng nghiệp vụ.

Kết quả sau can thiệp là bằng chứng mạnh hơn sự gần nhau trên timeline, nhưng vẫn cần xem có thay đổi đồng thời khác hay không. Đừng quy toàn bộ cải thiện cho một hành động nếu nhiều hành động được thực hiện cùng lúc và chưa thể phân tách.

## 18. Mẫu ghi nhận một kết quả điều tra có thể kiểm tra lại

Mẫu dưới đây ghi nhận kết quả giả định của tình huống, không mô tả một sự cố có thật:

```text
Phạm vi
- checkout-api / prod / region-a / tạo đơn hàng.
- Cửa sổ điều tra: 13:45–14:30 UTC.
- Triệu chứng bắt đầu trong dữ liệu khoảng 14:03.
- Monitor chuyển ALERT lúc 14:06.

Thay đổi được đối chiếu
- Rollout v42 bắt đầu 14:00; trace đầu tiên 14:01.
- Chính sách flag thay đổi 14:02.
- Schema diff được phát hiện 14:07; chưa xác định giờ DDL.

Bằng chứng chính
- Cả v41 và v42 đều có lỗi cao ở nhóm thực sự bật flag.
- Nhóm tắt flag có tỷ lệ lỗi thấp hơn trong cùng phạm vi.
- Trace lỗi có thao tác khóa bổ sung và thời gian chờ database dài.
- Chưa xác nhận schema diff tác động đến truy vấn này.

Giả thuyết được ưu tiên
- Đường xử lý mới mở qua flag làm tăng tranh chấp khóa.

Hành động và kết quả
- Ghi rõ hành động đã được phép, thời điểm và phạm vi thực hiện.
- Ghi lượng request, tỷ lệ lỗi, độ trễ và thời gian chờ sau hành động.
- Ghi các thay đổi khác diễn ra đồng thời nếu có.

Còn cần xác nhận
- Cơ chế tạo tranh chấp khóa ở mức truy vấn.
- Ảnh hưởng của loại khách hàng và kích thước giỏ hàng.
- Thời điểm thực thi và liên quan thực tế của schema diff.

Bằng chứng đính kèm
- Liên kết monitor đã chọn group và time range.
- Liên kết thay đổi và nguồn triển khai/flag.
- Liên kết biểu đồ cohort cùng mẫu số.
- Trace đại diện, log liên quan và dữ liệu database phù hợp.
```

Khi lưu liên kết, bảo đảm bộ lọc và thời gian trong liên kết tương ứng với nội dung ghi nhận. Người đọc sau đó cần tái hiện được phạm vi, kể cả khi dữ liệu chi tiết đã có giới hạn lưu giữ.

Không đưa payload khách hàng hoặc bí mật cấu hình vào ghi chú chỉ để tăng độ chi tiết. Chỉ chọn thuộc tính và định danh phục vụ câu hỏi điều tra.

## 19. Các bẫy suy luận và cách sửa

| Cách diễn giải dễ sai | Vì sao chưa đủ | Cách diễn đạt hoặc kiểm tra phù hợp |
| --- | --- | --- |
| “Deployment nằm ngay trước lỗi, vậy deployment gây lỗi” | Có thể có thay đổi đồng thời | So version và kiểm tra cơ chế trong trace |
| “Version cũ có nhiều lỗi hơn” | Khác lượng request | So tỷ lệ cùng mẫu số và cơ cấu công việc |
| “Không thấy event nên không có thay đổi” | Nguồn thu có thể chưa bao phủ | Xác nhận nguồn, thời gian hoạt động và định danh |
| “Schema đổi lúc mốc phát hiện” | Có thể là kết quả thu định kỳ | Ghi khoảng thời gian và đối chiếu migration |
| “Monitor ALERT là lúc lỗi bắt đầu” | Có cửa sổ và điều kiện đánh giá | Tìm điểm bắt đầu ở dữ liệu triệu chứng |
| “Flag rollout 20% nghĩa là 20% request” | Đơn vị chọn nhóm có thể khác request | Đo phân bố traffic thực tế |
| “Một trace đủ đại diện cho toàn service” | Trace là một quan sát cụ thể | Kết hợp số liệu tổng hợp và nhiều mẫu phù hợp |
| “Biểu đồ xanh sau rollback là đã khôi phục” | Có thể traffic giảm hoặc đổi phạm vi | Kiểm tra request, nghiệp vụ và cohort sau can thiệp |

Các bẫy này có cùng một điểm chung: bỏ mất điều kiện mà bằng chứng phụ thuộc vào. Cách sửa là giữ phạm vi và nguồn dữ liệu đi cùng mọi kết luận.

## 20. Thực hành trên một môi trường học tập

Chọn một service thử nghiệm có telemetry và một cơ chế thay đổi mà bạn có quyền sử dụng. Mục tiêu là xây dựng một hồ sơ đối chiếu có thể tái hiện.

### Bước 1: Ghi phạm vi

Chọn service, môi trường, endpoint và cửa sổ thời gian. Ghi những nguồn thay đổi đã được thu thập. Nếu chưa có nguồn thay đổi, dùng dữ liệu có sẵn để mô tả khoảng trống trước khi kỳ vọng timeline đầy đủ.

### Bước 2: Chọn một triệu chứng cụ thể

Dùng một biến động đã biết hoặc một tình huống mô phỏng có kiểm soát trong môi trường học tập. Ghi lượng request, tỷ lệ lỗi và độ trễ trước khi đối chiếu với thay đổi.

### Bước 3: Lập timeline có nhãn thời gian

Đưa vào timeline thời điểm thao tác, thời điểm có hiệu lực nếu biết, dấu mốc quan sát đầu tiên, điểm bắt đầu triệu chứng và chuyển trạng thái monitor. Chỗ nào chưa rõ thì ghi khoảng hoặc “chưa xác nhận”.

### Bước 4: Đặt ít nhất hai giả thuyết cạnh tranh

Ví dụ, “version mới làm tăng thời gian xử lý” và “cơ cấu request đổi sau rollout”. Với mỗi giả thuyết, ghi một quan sát có thể phân biệt nó với giả thuyết còn lại.

### Bước 5: Tạo một so sánh có mẫu số

So hai cohort hoặc hai khoảng thời gian phù hợp. Ghi số request, số lỗi, tỷ lệ lỗi và giới hạn của phép so sánh. Nếu dùng trace được lưu, ghi rõ phạm vi đó thay cho toàn bộ traffic.

### Bước 6: Nối đến cơ chế

Chọn trace hoặc log liên quan để kiểm tra đường thực thi. Nếu không có bằng chứng đủ chi tiết, kết quả hợp lệ là chỉ ra instrumentation còn thiếu và câu hỏi chưa thể trả lời.

### Bước 7: Ghi kết quả theo mức độ chắc chắn

Tách quan sát, giả thuyết ưu tiên và điều còn chưa xác nhận. Nếu có hành động đã được phép trong môi trường học tập, ghi kết quả sau hành động với cùng phạm vi đo.

Sản phẩm của bài thực hành là một hồ sơ gồm timeline, bảng so sánh, bằng chứng và giới hạn kết luận. Một timeline nhiều dấu mốc nhưng không giải thích được vì sao ưu tiên một giả thuyết vẫn chưa giúp giảm thời gian điều tra.

## 21. Quy trình áp dụng khi trực vận hành

Có thể dùng trình tự sau cho một ca điều tra thực tế:

```mermaid
flowchart TD
    A[Xác định triệu chứng và phạm vi] --> B[Kiểm tra danh tính và thời gian]
    B --> C[Xem thay đổi của service]
    C --> D[Đối chiếu dependency có liên quan]
    D --> E[Lập giả thuyết cạnh tranh]
    E --> F[So cohort và kiểm tra trace hoặc log]
    F --> G{Đủ bằng chứng cho bước tiếp?}
    G -->|Chưa| H[Ghi khoảng trống và tìm dữ liệu phân biệt]
    H --> E
    G -->|Đủ| I[Thực hiện hành động theo quyền và runbook]
    I --> J[Đo lại tác động trong cùng phạm vi]
    J --> K[Ghi kết luận cùng giới hạn]
```

Thứ tự này giữ Change Tracking gắn với câu hỏi vận hành: thay đổi nào có thể giải thích triệu chứng, bằng cơ chế nào, và phép kiểm tra nào giúp chọn bước tiếp theo.

Khi làm tốt, người điều tra có thể trả lời rõ ba điều: điều gì đã thay đổi, điều gì đã bất thường và bằng chứng nào nối hai việc đó. Phần chưa biết cũng được ghi rõ để người tiếp nhận tiếp tục công việc mà không phải dựng lại toàn bộ ngữ cảnh.
