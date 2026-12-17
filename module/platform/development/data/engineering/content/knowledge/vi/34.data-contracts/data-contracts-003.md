# Thống nhất độ tươi, mức sẵn sàng và lịch thay đổi

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao **hợp đồng dữ liệu (data contract)** cần cam kết về thời gian, khả năng sử dụng và thay đổi, bên cạnh schema và quy tắc chất lượng.
2. Phân biệt **độ tươi (freshness)**, **tính đúng hạn khi công bố (delivery timeliness)**, **mức sẵn sàng (availability)** và **độ đầy đủ (completeness)**.
3. Viết các chỉ số đo lường (SLI), mục tiêu (SLO) và điều kiện vận hành có cách tính, khoảng đo, lịch, múi giờ, ngoại lệ rõ ràng.
4. Thống nhất lịch xuất bản dữ liệu, chính sách xử lý dữ liệu đến muộn, lịch bảo trì và vòng đời thay đổi với bên cung cấp và bên tiêu thụ.
5. Chuyển thỏa thuận thành cấu hình, kiểm thử, cảnh báo và quy trình phát hành cho hệ thống batch/streaming, lakehouse, dbt, Spark và DataOps.

## 1. Vì sao hợp đồng dữ liệu cần yếu tố thời gian?

Một bảng phân tích có thể **đúng cấu trúc và đúng công thức** nhưng vẫn không dùng được nếu cập nhật sau giờ ra quyết định. Ngược lại, có thể truy vấn được bảng cũ trong lúc pipeline hằng ngày đã ngừng chạy. Vì thế, trong chương **Hợp đồng dữ liệu** của Data Engineering, hai bên cần thỏa thuận rõ **khi nào dữ liệu mới phải xuất hiện**, **khi nào người dùng có thể truy cập**, và **thay đổi nào được phép xảy ra vào thời điểm nào**.

Một hợp đồng dữ liệu nên kết nối:

- **Provider (bên cung cấp):** nhóm sở hữu nguồn và/hoặc pipeline xuất bản tập dữ liệu, có trách nhiệm theo dõi, giải quyết sự cố và thông báo thay đổi.
- **Consumer (bên tiêu thụ):** dashboard, ứng dụng, nhóm phân tích, mô hình máy học hay các hệ thống đọc dữ liệu, có yêu cầu về thời điểm và mức độ ổn định.
- **Data owner/steward:** người phê duyệt định nghĩa và chất lượng nghiệp vụ; vai trò này có thể nằm ở provider hoặc một nhóm khác.
- **Đầu ra được ký hợp đồng:** tập dữ liệu hoặc sản phẩm dữ liệu có tên, phiên bản, grain, định nghĩa, điều kiện truy cập, chất lượng và thời gian phục vụ cụ thể.

Mục đích của thỏa thuận là chuyển câu nói mơ hồ như “bảng được cập nhật mỗi sáng, ít khi lỗi” thành điều kiện có thể đo: **“vào 08:30 theo giờ Việt Nam, phiên bản hợp lệ cho ngày kinh doanh hôm trước phải sẵn sàng; chỉ số đạt ít nhất 98% ngày trong 90 ngày lăn.”**

Điều khoản thời gian là một phần của data contract; nó không thay thế các điều khoản schema, ý nghĩa trường, quyền truy cập, bảo mật hay chất lượng dữ liệu.

## 2. Tách bốn khái niệm dễ bị nhầm

| Khái niệm | Câu hỏi chính | Ví dụ |
|---|---|---|
| **Freshness – độ tươi** | Dữ liệu phản ánh được đến mốc thời gian nào? | Snapshot đã bao phủ ngày kinh doanh 10/12 hay mới tới 09/12? |
| **Delivery timeliness – tính đúng hạn** | Dữ liệu đủ điều kiện đã được công bố trước hạn chưa? | Snapshot ngày 10/12 phải được phát hành trước 08:30 ngày 11/12 |
| **Availability – mức sẵn sàng** | Trong thời gian đã hứa, người dùng có thể đọc bản dữ liệu hợp lệ không? | Truy vấn kiểm tra trả kết quả trong tối đa 5 giây |
| **Completeness – độ đầy đủ** | Có đủ bản ghi/phạm vi dự kiến theo quy tắc đã công bố không? | Đã nhận đủ phân vùng nguồn cần thiết trước khi xuất bản |

Các chỉ số này liên quan nhưng **không đồng nghĩa**.

- Bảng ngày 09/12 vẫn truy vấn được vào sáng 11/12: **availability có thể đạt**, nhưng **freshness/timeliness trượt** nếu người dùng cần ngày 10/12.
- Pipeline phát hành đúng 08:10 nhưng thiếu một phân vùng giao dịch: **timeliness của thao tác phát hành có thể đạt**, nhưng **quality gate/completeness trượt**. Nếu hợp đồng yêu cầu dữ liệu hợp lệ, lần xuất bản đó **không được tính là đạt SLO công bố**.
- Bảng mới nhất có mặt nhưng quyền truy cập cho consumer bị lỗi: **freshness có thể đạt**, **availability trượt**.
- Luồng Kafka không có sự kiện mới vì khách hàng thực sự không giao dịch: lấy “thời gian hiện tại trừ event_time mới nhất” có thể cho cảnh báo freshness giả. Cần phân biệt **nguồn im lặng hợp lệ** với **hệ thống ngừng nhận dữ liệu** bằng heartbeat, tình trạng connector, watermark/offset hoặc lịch phát sinh dữ liệu đã biết.

### 2.1. Ba thời điểm phải ghi rõ

Với một bản ghi giao dịch, cần phân biệt:

1. **Event time:** lúc sự kiện nghiệp vụ xảy ra, ví dụ đơn được thanh toán vào 23:58.
2. **Ingestion/processing time:** lúc hệ thống thu thập hoặc xử lý bản ghi, ví dụ Kafka/Spark nhận vào 00:07 ngày hôm sau.
3. **Publication time:** lúc snapshot hoặc bảng đầu ra đã qua kiểm thử và thực sự được công bố cho consumer.

Độ trễ sự kiện đến xử lý có thể tính là **processing_time − event_time**; độ trễ xuất bản có thể tính bằng **publication_time − mốc kết thúc kỳ dữ liệu**. Hai phép đo phục vụ mục đích khác nhau. Đối với dữ liệu batch theo ngày, **đúng hạn công bố một phân vùng đã được xác nhận** thường có ý nghĩa nghiệp vụ rõ ràng hơn việc lấy MAX(timestamp) của toàn bảng.

### 2.2. SLI, SLO và SLA/OLA

| Thuật ngữ | Vai trò | Minh họa |
|---|---|---|
| **SLI (Service Level Indicator)** | Giá trị đo thực tế | 89 trên 90 ngày có snapshot hợp lệ trước hạn |
| **SLO (Service Level Objective)** | Mục tiêu định lượng của SLI | Ít nhất 98% ngày đúng hạn trong cửa sổ 90 ngày |
| **SLA (Service Level Agreement)** | Cam kết dịch vụ chính thức giữa các bên, có thể quy định trách nhiệm/biện pháp xử lý khi vi phạm | Cam kết mức phục vụ được phê duyệt, kênh báo sự cố và thời gian phản hồi |
| **OLA (Operational Level Agreement)** | Thỏa thuận vận hành nội bộ hỗ trợ thực hiện SLO/SLA | Đội ingest bảo đảm kiểm tra đầu vào trước 07:30; đội biến đổi có ngân sách xử lý tới 08:15 |

Không nên tự gọi mọi con số trong dashboard là SLA. Nếu tổ chức mới thống nhất mục tiêu kỹ thuật mà chưa có cam kết dịch vụ chính thức, hãy gọi đó là **SLO**. Cần ghi rõ **mẫu số**, **khoảng đo**, **lịch ngày nào được tính**, **cách làm tròn**, **cách nhận biết bản dữ liệu hợp lệ** và **nguồn log dùng tính toán**.

## 3. Tình huống xuyên suốt: báo cáo GMV mỗi sáng

Giả sử một nền tảng bán hàng sử dụng:

- PostgreSQL lưu **orders** và **order_items**.
- Kafka lưu các sự kiện thanh toán có **event_time**.
- Spark hoặc pipeline ingest theo lô/streaming đưa dữ liệu vào lớp **Bronze/Silver** của lakehouse.
- dbt hoặc SQL/Spark biến đổi thành sản phẩm dữ liệu **gold.daily_paid_order_gmv**.
- Dashboard Tài chính đọc bảng tổng hợp lúc **09:00 mỗi ngày**, bao gồm cả cuối tuần.

**Định nghĩa minh họa:** bảng Gold có grain **một dòng cho mỗi business_date**, cột **gmv_vnd** là tổng **quantity × unit_price_vnd** của các đơn được xác định đã thanh toán thành công; tất cả giá trị dùng VND. Đây là định nghĩa tập dữ liệu giả định để minh họa việc đàm phán thời gian, không được mặc nhiên xem là doanh thu kế toán. Quy tắc hoàn tiền, hoàn một phần hoặc ghi nhận doanh thu thật phải được owner nghiệp vụ phê duyệt riêng.

Hai bên cùng thống nhất:

| Điều khoản | Giá trị minh họa đã thống nhất | Ý nghĩa kiểm chứng |
|---|---|---|
| **Múi giờ hợp đồng** | **Asia/Ho_Chi_Minh (UTC+07:00)** | Mọi mốc ngày và giờ của hợp đồng dùng cùng múi giờ |
| **Ngày dữ liệu D** | 00:00 đến trước 00:00 ngày kế tiếp theo giờ hợp đồng, dựa trên ngày đặt đơn | Không nhầm ngày UTC với ngày kinh doanh |
| **Phạm vi bản công bố đầu** | Bản ghi từ nguồn đã nhận qua thời điểm **07:30 ngày D+1**, áp dụng quy tắc thanh toán và quality gate | Nêu rõ cutoff; không hứa mọi sự kiện đến muộn trong tương lai đều đã xuất hiện |
| **Hạn công bố** | Trước hoặc đúng **08:30 ngày D+1** | Consumer có khoảng đệm 30 phút trước khi dùng lúc 09:00 |
| **Mục tiêu đúng hạn** | Ít nhất **98% ngày lịch được lên lịch**, đo trên **90 ngày lăn** | Gắn SLO với các ngày và phép tính cụ thể |
| **Khả dụng để đọc** | Ít nhất **99,9% lượt kiểm tra 5 phút/lần**, từ **06:00 đến trước 22:00 hằng ngày**, truy vấn hợp lệ hoàn tất trong **5 giây** | Có cơ sở quan sát cả khi không có dữ liệu mới |
| **Dữ liệu đến muộn** | Cho phép cập nhật lại ngày D trong **7 ngày tiếp theo**; mỗi bản sửa có phiên bản và thời gian công bố | Người đọc biết số liệu lịch sử có thể được điều chỉnh |
| **Sử dụng của consumer** | Dashboard bắt đầu tải sau 09:00; chỉ đọc snapshot **quality_status = PASS** đã được công bố | Không đọc bảng đang ghi dở |

Các số trong bảng là **thỏa thuận mẫu để luyện tập**, không phải ngưỡng chuẩn cho mọi doanh nghiệp. Consumer cần dữ liệu mỗi 5 phút cho phát hiện gian lận sẽ phải dùng **một sản phẩm/contract khác** với SLI về độ trễ sự kiện và độ sẵn sàng phù hợp; không thể suy SLO 5 phút từ một bảng tổng hợp mỗi ngày.

### 3.1. Lịch thực thi hỗ trợ cam kết

~~~mermaid
flowchart LR
    A["PostgreSQL + Kafka"] --> B["Bronze: ingest, CDC, offsets"]
    B --> C["Silver: chuẩn hóa và khử trùng lặp"]
    C --> D["Gold: tính GMV ngày D"]
    D --> E{"Quality gate PASS?"}
    E -- "Có" --> F["Publish snapshot bất biến"]
    E -- "Không" --> G["Chặn publish, cảnh báo và xử lý"]
    F --> H["Catalog/manifest + publication log"]
    H --> I["Dashboard 09:00"]
~~~

| Mốc giờ của ngày D+1 | Hành động vận hành | Vì sao cần |
|---|---|---|
| 07:30 | Chốt phạm vi dữ liệu đã nhận cho bản đầu, lưu checkpoint/offset và trạng thái nguồn | Có mốc đầu vào tái lập được |
| 07:30–08:05 | Xử lý Silver/Gold, kiểm tra khóa, trùng lặp, điều kiện thanh toán và tổng hợp | Cấp dữ liệu đạt chuẩn |
| 08:05–08:15 | Chạy kiểm thử dbt/Spark và so sánh thống kê nguồn/đích | Phát hiện kết quả thiếu hoặc lệch |
| 08:15 | Cảnh báo nếu rủi ro trễ hạn, kích hoạt người trực và thông báo consumer theo mức nghiêm trọng | Tạo thời gian phản ứng |
| **08:30** | Kiểm tra điểm cam kết; phải có snapshot hợp lệ cho ngày D | Mốc xác định SLI đúng hạn |
| 09:00 | Dashboard đọc bản đã công bố, hiển thị **data_as_of** và phiên bản | Người dùng thấy dữ liệu nào đang được sử dụng |

Đây là **lịch vận hành dự kiến** để đạt SLO, không phải bằng chứng SLO đã đạt. Nếu job 08:05 hoàn tất nhưng kiểm thử thất bại, hệ thống phải giữ lại snapshot hợp lệ trước đó và báo rằng **bản ngày D chưa sẵn sàng**. Không được gắn cờ thành công chỉ vì job chạy xong.

### 3.2. Tính SLI đúng hạn và khả dụng

Định nghĩa cho từng ngày D:

**On-time(D) = 1** khi tồn tại ít nhất một bản **gold.daily_paid_order_gmv** cho ngày D có **quality_status = PASS**, đã được công bố cho consumer **không muộn hơn 08:30 ngày D+1**; ngược lại là **0**.

Với N ngày đủ điều kiện trong cửa sổ 90 ngày:

**SLI đúng hạn = 100% × SUM(On-time(D)) / N**.

Nếu đủ 90 ngày, **89/90 = 98,89%**, đạt mục tiêu 98%; **88/90 = 97,78%**, không đạt. Ngày cuối tuần vẫn tính nếu hợp đồng quy định lịch hằng ngày. Ngày không chạy do nguồn ngừng hoặc job lỗi vẫn tính là trễ; ngoại lệ chỉ được áp dụng nếu đã được quy định và hai bên phê duyệt trước, đồng thời hiển thị riêng để không che giấu sự cố.

Một **probe khả dụng** là truy vấn đọc có xác thực theo quyền của consumer, từ endpoint thực tế, trả bản snapshot hợp lệ gần nhất trong tối đa 5 giây. Kết quả được lưu cùng timestamp, môi trường, phiên bản và trạng thái. Chỉ các probe trong khoảng đo **06:00 ≤ t < 22:00** được đưa vào mẫu số:

**SLI khả dụng = 100% × số probe đạt / số probe hợp lệ trong cửa sổ đo**.

Ví dụ, **999/1.000 probe đạt = 99,9%**, vừa bằng ngưỡng SLO. Probe truy vấn bản cũ thành công vẫn được tính **khả dụng**, nhưng không làm ngày D trở thành **đúng hạn**. Probe bị bỏ qua do lỗi chính công cụ giám sát cần xử lý theo chính sách “missing data” đã định nghĩa; không mặc nhiên tính là thành công.

Một câu SQL kiểm chứng **lần công bố hợp lệ đầu tiên** cho một ngày (cú pháp PostgreSQL, bảng log minh họa):

~~~sql
SELECT
    MIN(published_at) AS first_valid_publish_at,
    MIN(published_at) <= TIMESTAMPTZ '2026-12-11 08:30:00+07:00'
        AS met_deadline
FROM ops.publication_log
WHERE dataset_name = 'gold.daily_paid_order_gmv'
  AND business_date = DATE '2026-12-10'
  AND quality_status = 'PASS'
  AND visible_to_consumer = TRUE;
~~~

Nếu không tồn tại bản hợp lệ, **first_valid_publish_at** và biểu thức so sánh sẽ là **NULL**: hệ thống đo phải quy đổi thành **không đạt**, không được bỏ ngày đó khỏi mẫu số. Log cần ghi **thời điểm bản dữ liệu thực sự đọc được**, không chỉ thời điểm tác vụ tạo bảng hoặc gửi lệnh publish.

## 4. Cách thống nhất độ tươi cho batch và streaming

### 4.1. Với dữ liệu batch

Với bảng theo ngày, nên có ba trường hoặc metadata tương đương:

- **business_date:** ngày nghiệp vụ mà dữ liệu mô tả.
- **data_cutoff_at:** thời điểm cuối cùng của dữ liệu nguồn được chấp nhận cho bản công bố này.
- **published_at:** thời điểm bản đã qua quality gate và trở thành phiên bản có thể đọc.

Không nên chỉ kiểm tra rằng **published_at** mới, vì pipeline có thể vừa xuất bản lại dữ liệu ngày cũ. Kiểm tra đầy đủ phải bao gồm cả **business_date** cần có, **cutoff** theo quy tắc và **quality_status**.

### 4.2. Với dữ liệu streaming

Consumer có thể cần độ trễ gần thời gian thực, ví dụ **99% sự kiện hợp lệ xuất hiện ở bảng Silver trong tối đa 120 giây kể từ khi connector nhận chúng, đo trên 24 giờ lăn**. Khi đó:

- SLI nên đo từ **mốc bắt đầu có thể quan sát đáng tin cậy** (ví dụ connector nhận sự kiện) đến lúc dữ liệu thật sự dùng được. Nếu muốn tính từ **event time**, phải nêu điều kiện đồng hồ nguồn và cách xử lý thiết bị gửi muộn.
- Theo dõi **watermark**, độ trễ xử lý, backlog, checkpoint và heartbeat của hệ thống. Không kết luận pipeline trễ chỉ vì không có sự kiện trong một khoảng ít giao dịch.
- Xác định cách xử lý **late/out-of-order events**: cho sửa kết quả đến khi nào, có gửi correction/retraction hay chỉ phát phiên bản kế tiếp.
- Nêu cách tính khi **không phát sinh sự kiện**: chỉ số latency theo event có thể không có mẫu; bổ sung availability của endpoint/connector để biết hệ thống còn hoạt động.

Với lakehouse, cập nhật theo micro-batch của Spark và công bố bảng Delta/Iceberg/Hudi còn cần chính sách snapshot, commit và checkpoint. Chỉ nên cấp quyền đọc phiên bản đã commit thành công. Các công nghệ này không tự định nghĩa SLO thay cho nhu cầu của consumer.

## 5. Mức sẵn sàng: xác định cụ thể “đọc được” là gì

Có ít nhất ba tầng cần hỏi:

1. **Hạ tầng hoạt động:** cluster hoặc dịch vụ query trả lời, nhưng bảng có thể hỏng hoặc người dùng không có quyền.
2. **Tài sản truy cập được:** catalog và bảng tồn tại, query trả dữ liệu trong ngưỡng thời gian, nhưng bản mới có thể chưa được phát hành.
3. **Dữ liệu phù hợp để dùng:** đúng ngày, đúng schema, qua quality gate và đáp ứng định nghĩa nghiệp vụ.

Đối với availability, nên dùng probe phản ánh **đường truy cập thực của consumer**, ví dụ với role đọc của dashboard. Không nên xem một request “healthcheck HTTP 200” của cluster là bằng chứng bảng dữ liệu có thể dùng.

Để tách lỗi, dashboard giám sát có thể có hai trạng thái độc lập:

| Tình huống lúc 08:35 ngày 11/12 | Snapshot gần nhất truy vấn được | Snapshot hợp lệ ngày 10/12 | Trạng thái |
|---|---|---|---|
| A | Có, trong 2 giây | Có, xuất bản 08:17 | **Availability PASS; Timeliness PASS** |
| B | Có, trong 2 giây (ngày 09/12) | Chưa có; sẽ xuất bản 08:42 | **Availability PASS; Timeliness FAIL** |
| C | Không truy vấn được do permission lỗi | Đã xuất bản 08:17 | **Availability FAIL; Timeliness PASS** theo log xuất bản nếu bản đã từng đọc được trước hạn |
| D | Có bảng mới nhưng quality gate FAIL | Chưa có bản hợp lệ cho 10/12 | **Timeliness FAIL**; availability của bản hợp lệ cũ được đo riêng |

Trường hợp C cần chứng cứ bản ngày 10/12 **đã từng visible_to_consumer trước hạn**; nếu từ đầu quyền truy cập đã lỗi, cả mục tiêu công bố hợp lệ lẫn khả dụng có thể không đạt tùy định nghĩa hợp đồng. Việc tách chỉ số giúp xác định đội chịu trách nhiệm và phản ứng phù hợp.

**Mẫu số của availability** phải ghi thời gian và tần suất rõ ràng. Nếu đo 5 phút/lần trong 16 giờ/ngày, một ngày chuẩn có 192 thời điểm probe được lên lịch. Nếu probe hỏng hoặc hệ thống đo mất tín hiệu, cần gắn cờ **unknown/monitoring gap** và xử lý theo chính sách đã thỏa thuận; tự loại hết probe lỗi khỏi mẫu số sẽ làm mức sẵn sàng bị thổi phồng.

## 6. Lịch thay đổi cũng là điều khoản hợp đồng

Thay đổi không chỉ là sửa tên cột. Với consumer, những điều sau đều có thể làm đứt quy trình:

- Đổi giờ xuất bản từ 08:30 thành 09:15.
- Chuyển **business_date** từ giờ Việt Nam sang UTC.
- Đổi cách nhận biết đơn thanh toán hoặc công thức **gmv_vnd**.
- Xóa/đổi kiểu/đổi tên cột, đổi grain hoặc partition.
- Chuyển endpoint, quyền truy cập, đường dẫn catalog hoặc format lưu trữ.
- Tạm dừng dữ liệu để bảo trì, chạy bù hoặc sửa lịch sử.

Vì vậy, một data contract cần **change calendar** và **change policy** theo mức độ ảnh hưởng, kèm owner quyết định, thời gian báo trước, cách thử nghiệm và phương án khôi phục.

### 6.1. Phân loại và thời hạn báo trước

| Loại thay đổi | Minh họa | Cách thực hiện đề xuất cho tình huống |
|---|---|---|
| **Tương thích (compatible)** | Thêm cột tùy chọn có giá trị mặc định rõ ràng; thêm mô tả | Báo trước ít nhất **7 ngày**, kiểm tra consumer dùng SELECT *, schema registry/catalog và test tự động |
| **Phá vỡ tương thích (breaking)** | Đổi tên trường, kiểu dữ liệu, grain, định nghĩa metric, múi giờ, deadline | Báo trước ít nhất **30 ngày**; có phiên bản hợp đồng/tập dữ liệu mới, consumer kiểm thử và xác nhận chuyển đổi |
| **Vận hành không gián đoạn** | Nâng cấp Spark, tối ưu dbt, chuyển partition mà không đổi dữ liệu công bố | Thực hiện trong cửa sổ phát hành, kiểm chứng trước/sau, theo dõi sát SLO |
| **Bảo trì có nguy cơ gián đoạn** | Chuyển endpoint hoặc cập nhật kho truy vấn | Chọn giờ ngoài thời gian sử dụng ưu tiên, công bố tác động và kế hoạch khôi phục; không âm thầm loại thời gian lỗi khỏi SLI |
| **Khẩn cấp** | Bản vá bảo mật hoặc sửa số liệu sai nghiêm trọng | Kích hoạt quy trình incident/change khẩn cấp, thông báo ngay khi có thể, lưu dấu quyết định và đánh giá sau sự cố |

Các mốc 7 và 30 ngày **là chính sách ví dụ**, không mặc định áp dụng ở mọi tổ chức. Một thay đổi “thêm cột” vẫn có thể gây lỗi cho consumer dùng SELECT * hoặc ánh xạ schema cứng; phân loại phải dựa trên **hợp đồng thực tế và thử nghiệm consumer**.

### 6.2. Ví dụ lịch phát hành có thể kiểm chứng

Giả sử provider muốn đổi **gold.daily_paid_order_gmv.gmv_vnd** thành tên có ý nghĩa rõ hơn **paid_item_gmv_vnd**, đồng thời chuẩn hóa mô tả chỉ số:

1. **05/01/2027:** tạo đề xuất thay đổi, gửi mô tả, danh sách consumer, đường dẫn bản thử nghiệm, kế hoạch migration và rollback.
2. **04/02/2027:** phát hành **v2** ở cửa sổ thứ Năm 14:00–16:00 giờ Việt Nam, giữ v1 hoạt động song song.
3. **04/02–08/03/2027:** consumer chuyển sang v2, kiểm tra kết quả hai phiên bản trên cùng bộ dữ liệu mẫu và phản hồi hoàn tất.
4. **09/03/2027:** chỉ ngừng v1 nếu consumer đã xác nhận, qua tối thiểu 30 ngày hỗ trợ song song, đã qua kiểm tra SLO và ngày dừng đúng lịch đã thông báo. Nếu còn bên phụ thuộc, đàm phán gia hạn thay vì ngắt đột ngột.

Ngày tháng là ví dụ cho lịch thay đổi **có thể kiểm tra bằng lịch**, không phải lịch phát hành có thật của một hệ thống. Đổi định nghĩa kinh doanh có thể đòi hỏi tạo **metric mới** hoặc giữ hai định nghĩa có tên khác nhau, thay vì chỉ đổi tên cột.

### 6.3. Những gì phải có trong thông báo thay đổi

Một thông báo đủ để consumer đánh giá nên nêu:

1. **Cái gì thay đổi:** tài sản, cột, API, lịch, định nghĩa chỉ số; sự khác nhau trước/sau và phiên bản.
2. **Ai bị ảnh hưởng:** danh sách downstream từ lineage, dashboard, báo cáo, ứng dụng, nhóm phụ trách.
3. **Khi nào:** mốc thông báo, môi trường staging, ngày sản xuất, giờ bắt đầu/kết thúc, múi giờ, ngày hết hỗ trợ.
4. **Consumer phải làm gì:** migration guide, test case, thời hạn xác nhận, điểm liên hệ hỗ trợ.
5. **Rủi ro và khôi phục:** cách so sánh số liệu, phương án rollback, giới hạn của chạy bù dữ liệu, đường dẫn incident/status.

**Lineage** giúp xác định consumer phụ thuộc bảng/metric, còn **versioning và CI contract tests** giúp phát hiện thay đổi phá vỡ cấu trúc hoặc hành vi. Một công cụ catalog không tự thay thế việc consumer chấp thuận mốc thay đổi.

## 7. Mẫu thỏa thuận dữ liệu có thể quản lý bằng mã nguồn

Ví dụ YAML dưới đây là **schema nội bộ minh họa** để hiểu các trường cần thỏa thuận; nó **không phải định dạng bắt buộc của Open Data Contract Standard hay công cụ cụ thể**. Khi triển khai, ánh xạ các trường sang schema được đội ngũ lựa chọn và kiểm tra hợp lệ bằng CI.

~~~yaml
contract_id: "de.sales.daily_paid_order_gmv"
contract_version: "1.2.0"
state: "active"

provider:
  team: "data-platform"
  owner_role: "data-product-owner"
consumer:
  name: "finance-dashboard"
  owner_role: "finance-analytics-owner"

dataset:
  asset_id: "prod/lakehouse/gold/daily_paid_order_gmv"
  grain: "one row per business_date"
  currency: "VND"
  business_timezone: "Asia/Ho_Chi_Minh"
  business_date_definition: "date(ordered_at in Asia/Ho_Chi_Minh)"
  first_publication_cutoff: "07:30 on D+1"
  correction_window_days_after_D: 7
  publication_mode: "validated_atomic_snapshot"

freshness_slo:
  indicator: "eligible business_date has validated snapshot visible by deadline"
  deadline: "08:30 on D+1, Asia/Ho_Chi_Minh"
  target_percent: 98.0
  rolling_window_days: 90
  eligible_days: "every calendar day including weekends"
  required_quality_status: "PASS"

availability_slo:
  indicator: "consumer-role synthetic query succeeds within 5 seconds"
  target_percent: 99.9
  measurement_window: "06:00-22:00 daily, Asia/Ho_Chi_Minh"
  probe_every_minutes: 5
  query_timeout_seconds: 5
  readable_version: "latest validated published snapshot"

change_policy:
  compatible_notice_days: 7
  breaking_notice_days: 30
  minimum_parallel_support_days: 30
  regular_release_window: "Tue/Thu 14:00-16:00, Asia/Ho_Chi_Minh"
  maintenance_window: "Sun 22:30-23:30, Asia/Ho_Chi_Minh"
  exception_policy: "jointly approved and separately reported"

incident_policy:
  at_risk_alert: "08:15 on D+1, Asia/Ho_Chi_Minh"
  missed_deadline_alert: "08:30 on D+1, Asia/Ho_Chi_Minh"
  fallback: "keep last validated snapshot visible and show its business_date"
  recovery: "republish corrected version with audit log; notify consumer"
~~~

**Lưu ý về version:** một phiên bản hợp đồng không đồng nghĩa một phiên bản snapshot dữ liệu. **contract_version** mô tả giao diện và thỏa thuận; **snapshot_id / published_at / revision** mô tả lần công bố thực tế. Nếu công bố lại ngày D vì sự kiện đến muộn nhưng không đổi schema hay quy tắc, không cần tự động nâng major version của contract; vẫn cần ghi revision của dữ liệu.

Để hợp đồng dùng được, nhóm vận hành bổ sung địa chỉ liên hệ, kênh cảnh báo, chính sách phân quyền, chất lượng, retention, lineage, quyền phê duyệt thay đổi và đường dẫn schema thực tế. Đừng ghi tên nhóm giả định trong ví dụ vào môi trường production nếu chưa có owner xác nhận.

## 8. Gắn hợp đồng với hệ thống điều phối, dbt, Spark và DataOps

### 8.1. Biến deadline thành điều kiện phát hành

Một DAG Airflow, Dagster hoặc bộ điều phối khác có thể tổ chức:

~~~text
wait_for_inputs_and_cutoff(D+1 07:30)
    -> materialize_silver(D)
    -> build_gold_snapshot(D)
    -> run_quality_checks(D)
    -> publish_atomically(D, snapshot_id)
    -> record_publication(D, snapshot_id, quality_status, published_at)
    -> notify_catalog_and_consumers(D, snapshot_id)
~~~

Đây là **pseudocode**, không phải DAG có thể chạy ngay. Deadline **08:30** cần được đánh giá bằng monitor độc lập với DAG; nếu DAG chết trước bước ghi log, monitor vẫn phải phát hiện **thiếu snapshot**. Hệ thống cũng phải giữ bản trước đang phục vụ cho tới khi bản mới đã commit và vượt qua quality gate.

### 8.2. Đưa quality gate vào điều kiện “sẵn sàng”

Ví dụ kiểm thử nên bao gồm:

- **schema:** các cột bắt buộc và kiểu dữ liệu không đổi trái hợp đồng;
- **uniqueness:** mỗi **business_date** chỉ có một bản logic trong một snapshot;
- **not-null:** khóa ngày và chỉ số cần thiết đầy đủ;
- **referential integrity:** các khóa đơn và thanh toán được nối đúng, không nhân bản giao dịch;
- **business rules:** chỉ cộng các đơn hợp lệ, đúng đơn vị tiền, đúng timezone;
- **completeness/freshness:** input checkpoint đạt ngưỡng cutoff, tài sản nguồn quan trọng không thiếu phân vùng;
- **reconciliation:** tổng theo các lớp Silver/Gold và nguồn được đối chiếu trong dung sai đã được chấp thuận.

Trong **dbt**, có thể dùng model tests, source freshness và metadata để hỗ trợ; với **Spark**, kiểm tra số bản ghi, loại trùng, watermark và kết quả ghi snapshot. Nhưng **test pass** tại lúc chạy vẫn chưa chứng minh consumer truy cập được; cần probe ở đường đọc thực tế.

### 8.3. Luồng chứng cứ để đo SLO

Một bản ghi **publication_log** có thể chứa:

| Trường | Ý nghĩa |
|---|---|
| **dataset_name, business_date** | Định danh sản phẩm và ngày dữ liệu |
| **input_snapshot_ids / offsets** | Bằng chứng nguồn đầu vào dùng để tạo bản |
| **code_version, contract_version** | Phiên bản logic và thỏa thuận áp dụng |
| **snapshot_id, revision** | Phiên bản dữ liệu công bố |
| **quality_status** | Kết quả kiểm thử, lý do nếu FAIL |
| **published_at, visible_to_consumer** | Thời điểm và trạng thái có thể đọc thật sự |
| **run_id, pipeline_status** | Liên kết log điều phối |

Thêm **probe log** với thời gian đo, consumer role, latency, trạng thái truy vấn và snapshot nhìn thấy. Kết hợp hai bảng log sẽ tính được SLI freshness/timeliness và availability độc lập; liên kết với lineage sẽ cho biết consumer nào chịu tác động khi một lần công bố trễ.

## 9. Xử lý trễ hạn, dữ liệu đến muộn và chạy bù

### 9.1. Nếu 08:30 chưa có bản hợp lệ

Quy trình tối thiểu:

1. **08:15:** cảnh báo rủi ro, kiểm tra nguồn thiếu, lỗi transform, quality gate và backlog; gửi tình trạng ban đầu cho owner của consumer.
2. **08:30:** đánh dấu **missed deadline** nếu chưa có bản hợp lệ; giữ snapshot cũ cho consumer nếu vẫn có thể đọc, nhưng hiển thị ngày dữ liệu và trạng thái trễ.
3. **Khi khôi phục:** công bố bản hợp lệ, lưu **published_at** thực và thông báo thời điểm consumer có thể dùng. **Không sửa ngược timestamp** để biến lần trễ thành đạt SLO.
4. **Sau sự cố:** xác định root cause, phạm vi consumer bị ảnh hưởng qua lineage, thời gian khắc phục và cách giảm tái diễn; cập nhật error budget/SLO report.

Nếu bản ngày 10/12 được công bố lúc **08:42 ngày 11/12**, nó đã **trễ 12 phút** so với hạn 08:30, dù dashboard vẫn mở được bảng cũ và sau đó đã thấy bảng mới. Consumer cần biết đây là lần bỏ lỡ cam kết, không chỉ thấy trạng thái cuối “đã thành công”.

### 9.2. Nếu có sự kiện thanh toán đến muộn

Ví dụ một sự kiện phát sinh ngày 10/12 nhưng chỉ vào pipeline lúc **10:05 ngày 11/12**, tức sau cutoff 07:30 và deadline 08:30:

- Bản đầu ngày 10/12 không thể chứa sự kiện chưa nhận; điều này không tự động là lỗi nếu hợp đồng đã công bố **cutoff rõ ràng**.
- Nếu sự kiện đáp ứng định nghĩa nghiệp vụ và còn trong cửa sổ **7 ngày chỉnh sửa**, pipeline cập nhật đúng phân vùng lịch sử, chạy lại các quality checks liên quan và phát hành **revision mới**.
- Lưu **revision**, **published_at**, nguyên nhân và chênh lệch chỉ số; consumer có thể quyết định sử dụng bản cố định ban đầu hoặc bản số liệu đã điều chỉnh.
- Nếu sự kiện đến sau thời hạn 7 ngày, thực hiện chính sách ngoại lệ/chạy bù có phê duyệt thay vì âm thầm sửa lịch sử.

Cần thống nhất trước liệu người tiêu thụ yêu cầu số liệu **bất biến sau giờ khóa sổ** hay cho phép **restatement**. Cùng một cơ chế sửa dữ liệu phù hợp với dashboard phân tích có thể không phù hợp với báo cáo đối soát đã khóa.

## 10. Quy trình thương lượng giữa producer và consumer

Một cuộc họp chốt data contract nên đi từ **quyết định nghiệp vụ** đến **khả năng của pipeline**:

1. **Consumer nêu quyết định và thời gian cần dùng:** “dashboard Tài chính cần số ngày D khi bắt đầu 09:00 ngày D+1”. Ghi thời gian xem báo cáo, tác động nếu trễ và mức độ quan trọng.
2. **Provider nêu ràng buộc nguồn:** CDC có khi gián đoạn, thanh toán đến muộn, thời gian Spark/dbt, quality gate, bảo trì hệ thống và khả năng chạy lại.
3. **Hai bên định nghĩa SLI trước khi chọn SLO:** thế nào là bản hợp lệ, cutoff, cách tính ngày được đo, role dùng để kiểm tra availability, giờ hợp đồng và số lần chạy.
4. **Đặt mục tiêu và ngân sách lỗi:** thống nhất 98% ngày đúng hạn trong 90 ngày, 99,9% probe khả dụng, báo động sớm, người nhận cảnh báo và ngưỡng khôi phục.
5. **Ký lịch thay đổi và hỗ trợ song song:** thời gian báo trước, ngày phát hành, yêu cầu consumer kiểm thử, lịch ngừng phiên bản cũ, kênh liên hệ và quy trình khẩn cấp.
6. **Đưa vào mã nguồn và vận hành:** lưu contract cùng phiên bản, chạy CI kiểm schema/change, gắn hợp đồng vào DAG, phát hành sau quality gate, theo dõi SLI và đối soát định kỳ.

Nếu provider chưa thể bảo đảm deadline 08:30, hai bên phải quyết định **giảm phạm vi dữ liệu của bản đầu**, **tăng hạ tầng**, **đổi thời điểm sử dụng của consumer** hoặc **tách sản phẩm dữ liệu theo mục đích**. Không nên đồng ý một con số mà không có phương án triển khai và đo đạc.

### Câu hỏi kiểm tra trước khi chấp thuận hợp đồng

| Câu hỏi | Dấu hiệu câu trả lời đủ rõ |
|---|---|
| “Tươi” nghĩa là gì? | Đã có ngày dữ liệu/event-time coverage, cutoff và hạn công bố |
| Bảng “sẵn sàng” ở đâu? | Có endpoint/role đọc, timeout, quality gate và phép đo probe |
| 98% tính trên những ngày nào? | Có lịch ngày đủ điều kiện, cửa sổ 90 ngày, công thức mẫu số và ngoại lệ |
| Trễ deadline xử lý ra sao? | Có cảnh báo, owner, giao tiếp với consumer, snapshot dự phòng và lưu sự cố |
| Đơn đến muộn được xử lý thế nào? | Có thời gian sửa, revision, lịch chạy bù và quy tắc số liệu khóa sổ |
| Ai được đổi schema/lịch? | Có người phê duyệt, kênh thông báo, thời gian báo trước và lịch chuyển đổi |
| Consumer cũ được bảo vệ ra sao? | Có version mới, kiểm thử, thời gian chạy song song, rollback và ngày kết thúc hỗ trợ |

## 11. Bài thực hành

Cho hợp đồng mẫu ở mục 3 và 7. Giả sử trong 90 ngày liên tục đã có **88 ngày** được phát hành hợp lệ trước 08:30, **2 ngày** phát hành trễ; trong khoảng thời gian khả dụng được đo đã có **10.000 probe hợp lệ**, trong đó **9.986 probe thành công**. Dashboard truy vấn lúc 09:00 mỗi ngày. Ngày 10/12, sự kiện thanh toán cuối cùng cần bổ sung đến lúc 10:05 ngày 11/12.

**Yêu cầu:**

1. Tính SLI đúng hạn và SLI khả dụng. Mỗi chỉ số có đạt SLO tương ứng không?
2. Nếu ngày 10/12 được công bố đúng 08:17 nhưng sự kiện đến muộn chưa có trong bản đầu, có mặc nhiên kết luận vi phạm hợp đồng không? Consumer cần xem metadata gì?
3. Đội platform dự định chuyển deadline công bố sang **09:15** và chỉ báo trước **2 ngày**. Điều này tác động thế nào tới consumer 09:00 và lịch thay đổi đang thỏa thuận?
4. Đề xuất cách giám sát độc lập để phát hiện trường hợp job ghi trạng thái thành công nhưng bảng chưa thể truy cập bằng quyền của dashboard.

### Gợi ý tự đối chiếu

1. **Đúng hạn:** 88/90 × 100% = **97,78%**, thấp hơn 98% nên **không đạt**. **Khả dụng:** 9.986/10.000 × 100% = **99,86%**, thấp hơn 99,9% nên **không đạt**. Hai kết quả được tính độc lập.
2. **Không mặc nhiên.** Nếu bản đầu chỉ cam kết nguồn đã nhận đến 07:30, sự kiện 10:05 nằm ngoài cutoff. Cần kiểm **business_date**, **data_cutoff_at**, **published_at**, **quality_status**, **snapshot_id/revision**, rồi xử lý sự kiện trong cửa sổ chỉnh sửa 7 ngày và thông báo khi bản số liệu được sửa.
3. Deadline 09:15 **muộn hơn thời điểm tiêu thụ 09:00** và đổi một điều khoản ảnh hưởng nghiệp vụ. Đây là thay đổi phá vỡ cam kết hiện tại, cần thương lượng phương án với consumer, thông báo theo chính sách breaking change và chỉ triển khai khi có chấp thuận/phương án tương thích; thông báo trước 2 ngày không đáp ứng chính sách mẫu 30 ngày.
4. Chạy **synthetic query** bằng role của dashboard từ đường kết nối thực tế theo chu kỳ, đo thời gian và trạng thái snapshot. Đối chiếu với **publication_log** và quality gate; báo lỗi nếu job thành công mà probe không đọc được hoặc nếu snapshot cần dùng chưa hiện diện.

## Ghi nhớ

Một hợp đồng dữ liệu có thể vận hành phải biến nhu cầu “số liệu mới và luôn xem được” thành **mốc dữ liệu rõ ràng, SLI có công thức, SLO có khoảng đo, chính sách sự kiện đến muộn và lịch thay đổi có người chịu trách nhiệm**. Với hệ thống lakehouse và luồng batch/streaming, hãy **công bố bản đã kiểm thử**, giữ lịch sử phiên bản và đo cả **thời điểm dữ liệu có ích cho consumer** lẫn **khả năng truy vấn thực tế**. Khi thay đổi giờ, schema hoặc nghĩa nghiệp vụ, cần dùng versioning, lineage, kiểm thử và thông báo trước để consumer chủ động chuyển đổi.
