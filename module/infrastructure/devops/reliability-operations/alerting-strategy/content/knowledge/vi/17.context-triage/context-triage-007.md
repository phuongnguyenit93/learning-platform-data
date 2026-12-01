# Chuyển từ cảnh báo sang sự cố có người phụ trách

Một cảnh báo cho biết hệ thống vừa phát hiện một tín hiệu cần chú ý. Một sự cố là tình huống đã cần con người phối hợp để bảo vệ người dùng, khôi phục dịch vụ hoặc hạn chế thiệt hại. Hai khái niệm liên quan chặt chẽ nhưng không đồng nhất: không phải cảnh báo nào cũng cần mở sự cố, và một sự cố có thể được phát hiện từ nhiều cảnh báo khác nhau.

Trong chiến lược cảnh báo vận hành, mục tiêu không dừng ở việc phát hiện chỉ số vượt ngưỡng. Cảnh báo cần phản ánh sức khỏe dịch vụ, mức tiêu thụ ngân sách lỗi SLO và ảnh hưởng tới hành trình người dùng; sau đó phải đến đúng đội trực, có người xác nhận trách nhiệm, có runbook để hành động và có cách kiểm chứng rằng dịch vụ đã phục hồi. Bài học này trình bày cách chuyển tín hiệu thành một quy trình xử lý sự cố có chủ sở hữu rõ ràng.

## 1. Phân biệt tín hiệu, cảnh báo và sự cố

Một tín hiệu là dữ liệu quan sát được, chẳng hạn tỷ lệ lỗi HTTP 5xx, độ trễ p95, số phiên đăng nhập thất bại hoặc mức sử dụng kết nối cơ sở dữ liệu. Một quy tắc cảnh báo đánh giá tín hiệu đó theo điều kiện đã định nghĩa. Sự cố bắt đầu khi mức ảnh hưởng và tính khẩn cấp đòi hỏi một người hoặc một nhóm phải điều phối công việc ngay.

| Đối tượng | Câu hỏi cần trả lời | Cách xử lý thường gặp |
| --- | --- | --- |
| Tín hiệu | Điều gì đang thay đổi trong hệ thống? | Theo dõi trên dashboard, truy vấn log hoặc trace |
| Cảnh báo | Có điều kiện nào cần người chú ý hoặc hành động? | Gửi page, tạo ticket hoặc ghi nhận để phân tích |
| Sự cố | Người dùng hoặc hoạt động kinh doanh đang bị ảnh hưởng đến mức nào, ai điều phối việc khắc phục? | Mở hồ sơ sự cố, chỉ định người phụ trách, phối hợp giảm thiểu và cập nhật trạng thái |

Không nên tuyên bố sự cố chỉ vì CPU vượt 90% nếu dịch vụ vẫn đáp ứng SLO và chưa có hành động khẩn cấp cần thực hiện. Ngược lại, không nên chờ tìm ra nguyên nhân gốc mới mở sự cố khi người dùng đang không thể thanh toán hoặc đăng nhập. Trong tình huống đó, ảnh hưởng đã đủ rõ để bắt đầu điều phối; nguyên nhân có thể được xác định trong quá trình xử lý.

Một cảnh báo nên được gửi tới người trực khi đồng thời có ba đặc điểm:

1. **Có ý nghĩa đối với người dùng hoặc độ tin cậy:** biểu hiện lỗi, độ trễ, gián đoạn hành trình quan trọng, hoặc rủi ro rõ ràng khiến dịch vụ sắp vi phạm SLO.
2. **Cần hành động trong một khoảng thời gian xác định:** chờ đến phiên làm việc kế tiếp có thể làm ảnh hưởng lan rộng hoặc tiêu hao đáng kể error budget.
3. **Có người nhận và bước tiếp theo:** xác định được đội sở hữu dịch vụ, đường dẫn runbook hoặc cách điều tra ban đầu.

Nếu chỉ có xu hướng cần theo dõi, hãy tạo ticket có mức ưu tiên phù hợp. Nếu tín hiệu không đòi hỏi hành động, giữ nó trên dashboard hoặc trong báo cáo. Gửi page cho mọi bất thường sẽ làm người trực quen với tiếng ồn và dễ bỏ lỡ tín hiệu thực sự quan trọng.

## 2. Dùng sức khỏe dịch vụ và SLO để quyết định mức khẩn cấp

Ưu tiên các chỉ số thể hiện điều người dùng trải nghiệm. Với dịch vụ HTTP, có thể bắt đầu từ bốn nhóm tín hiệu:

- **Traffic:** lưu lượng yêu cầu hoặc số giao dịch thành công.
- **Errors:** tỷ lệ lỗi, lỗi theo mã trạng thái hoặc theo hành trình nghiệp vụ.
- **Duration:** độ trễ p50, p95, p99 và thời gian hoàn thành giao dịch.
- **Saturation:** mức cạn tài nguyên như connection pool, hàng đợi, worker, CPU hoặc bộ nhớ.

Saturation thường giúp dự báo nguy cơ, nhưng một ngưỡng tài nguyên đơn lẻ chưa chắc là lý do để đánh thức người trực. Hãy liên hệ nó với triệu chứng hoặc rủi ro cụ thể: hàng đợi tăng liên tục làm chậm xử lý đơn hàng, connection pool cạn khiến yêu cầu thất bại, hoặc CPU bị bão hòa đồng thời làm độ trễ vượt mục tiêu. Đối với hệ thống ít lưu lượng, dùng thêm synthetic check hoặc tín hiệu theo hành trình để tránh tỷ lệ lỗi dao động mạnh chỉ vì một vài yêu cầu.

### Tính tốc độ tiêu thụ error budget

Với SLO dựa trên tỷ lệ sự kiện tốt, tốc độ tiêu thụ ngân sách lỗi (burn rate) được tính như sau:

\[
\text{Burn rate} = \frac{\text{Tỷ lệ sự kiện lỗi quan sát được}}{\text{Tỷ lệ lỗi tối đa cho phép theo SLO}}
\]

Ví dụ, SLO khả dụng 99,9% cho phép tỷ lệ lỗi 0,1% trong cửa sổ đánh giá. Nếu tỷ lệ lỗi quan sát được là 1,44%, burn rate bằng 14,4 lần. Nếu mức này kéo dài, dịch vụ sẽ tiêu hao error budget nhanh hơn nhiều so với kế hoạch.

Không nên chỉ đánh giá burn rate trong một cửa sổ ngắn. Cửa sổ ngắn phản ứng nhanh nhưng dễ bị ảnh hưởng bởi dao động nhất thời; cửa sổ dài xác nhận vấn đề có kéo dài hay không nhưng có thể phát hiện muộn. Một mẫu cảnh báo multi-window thường yêu cầu cả cửa sổ ngắn và dài cùng vượt ngưỡng. Ví dụ minh họa cho SLO 30 ngày:

| Mức burn rate tham khảo | Cửa sổ dài và ngắn | Ý nghĩa |
| --- | --- | --- |
| 14,4 lần | 1 giờ và 5 phút | Tiêu thụ khoảng 2% ngân sách tháng trong một giờ; thường phù hợp với page khẩn cấp nếu cả hai cửa sổ cùng vượt ngưỡng |
| 6 lần | 6 giờ và 30 phút | Tiêu thụ khoảng 5% ngân sách tháng trong sáu giờ; có thể cần page tùy mức ảnh hưởng và chính sách trực |
| 3 lần | 1 ngày và 2 giờ | Tiêu thụ khoảng 10% ngân sách tháng trong một ngày; cần điều tra ưu tiên và đánh giá xu hướng |
| 1 lần | 3 ngày và 6 giờ | Ngân sách đang bị tiêu thụ nhanh hơn hoặc bằng tốc độ cho phép; thường cần theo dõi và lập kế hoạch xử lý |

Đây là điểm khởi đầu để thiết kế chính sách, không phải ngưỡng bắt buộc cho mọi dịch vụ. Cần hiệu chỉnh theo SLO, cửa sổ đánh giá, lưu lượng, mức độ quan trọng của hành trình và thời gian đội trực có thể phản ứng. Với lưu lượng thấp, bổ sung điều kiện số yêu cầu tối thiểu hoặc dùng phép đo tổng hợp để tỷ lệ lỗi không bị chi phối bởi mẫu quá nhỏ.

Có thể dùng bảng quyết định sau để thống nhất loại thông báo:

| Tình huống | Kênh phù hợp | Kỳ vọng |
| --- | --- | --- |
| Người dùng đang bị ảnh hưởng nghiêm trọng hoặc burn rate tăng rất nhanh, cần xử lý ngay | Page tới đội trực | Có người xác nhận, mở hoặc cập nhật sự cố và bắt đầu giảm thiểu |
| Có suy giảm đáng kể nhưng còn workaround, hoặc xu hướng có thể làm cạn ngân sách trong thời gian tới | Ticket ưu tiên cao, kèm thông báo cho đội sở hữu | Có người nhận việc và thời hạn xử lý rõ ràng |
| Chỉ số biến động ngắn, chưa ảnh hưởng và chưa cần hành động | Dashboard hoặc báo cáo | Theo dõi xu hướng, không đánh thức người trực |

## 3. Quy trình chuyển cảnh báo thành sự cố

Quy trình nên có các trạng thái và điểm bàn giao rõ ràng. Tên trạng thái có thể khác nhau giữa các công cụ, nhưng trách nhiệm ở mỗi bước phải giữ nguyên.

```mermaid
flowchart TD
    A[Quy tắc cảnh báo kích hoạt] --> B[Kiểm tra tín hiệu và phạm vi ảnh hưởng]
    B --> C{Có ảnh hưởng hoặc rủi ro cần hành động ngay?}
    C -- Không --> D[Tạo ticket hoặc tiếp tục theo dõi]
    C -- Có --> E[Khai báo sự cố và đặt mức độ nghiêm trọng]
    E --> F[Chỉ định người điều phối và đội xử lý]
    F --> G[Điều tra, giảm thiểu và cập nhật]
    G --> H[Kiểm chứng phục hồi]
    H --> I[Đóng sự cố và ghi nhận bài học]
```

### Bước 1: Xác nhận tín hiệu và xác định phạm vi

Người trực cần kiểm tra nhanh:

- Cảnh báo bắt đầu lúc nào, còn đang kích hoạt hay đã tự hết?
- Tín hiệu có xuất hiện trên nhiều vùng, cụm hoặc phiên bản không?
- Hành trình nào bị ảnh hưởng: đăng nhập, tìm kiếm, thanh toán, tạo đơn hay xử lý nền?
- Tỷ lệ lỗi và độ trễ thay đổi thế nào so với đường cơ sở? Có đủ lưu lượng để kết luận không?
- Có triển khai, thay đổi cấu hình, sự cố phụ thuộc hoặc bảo trì nào trùng thời điểm không?
- Có cảnh báo liên quan nào cùng service, region hoặc dependency đang kích hoạt không?

Mục tiêu là xác nhận mức ảnh hưởng, không phải tìm ngay nguyên nhân cuối cùng. Nếu đã có bằng chứng người dùng bị ảnh hưởng nghiêm trọng, hãy khai báo sự cố và điều tra song song. Nếu chưa đủ bằng chứng, ghi lại giả thuyết và khoảng thời gian cần quan sát; đừng để một trạng thái “đang xem” kéo dài mà không có người chịu trách nhiệm.

### Bước 2: Khai báo sự cố với thông tin tối thiểu

Hồ sơ sự cố ban đầu nên có các trường sau:

| Trường | Nội dung cần ghi |
| --- | --- |
| Mã và tiêu đề | Mã duy nhất, tên dịch vụ và triệu chứng chính |
| Thời điểm | Thời điểm bắt đầu ước tính, thời điểm phát hiện và thời điểm khai báo |
| Phạm vi | Dịch vụ, môi trường, vùng, nhóm người dùng hoặc hành trình bị ảnh hưởng |
| Ảnh hưởng | Người dùng không thể làm gì, tỷ lệ hoặc quy mô ảnh hưởng, workaround hiện có |
| SLO | SLO liên quan, burn rate, mức error budget đã tiêu thụ nếu có |
| Mức độ | Severity cùng lý do chọn mức đó |
| Người phụ trách | Incident Commander và đội/người trực kỹ thuật nhận xử lý |
| Điều phối | Kênh trao đổi, runbook, dashboard và thời điểm cập nhật tiếp theo |

Không cần chờ mọi trường được điền đầy đủ mới mở sự cố. Hãy ghi rõ phần nào đã xác nhận, phần nào còn là giả thuyết và cập nhật khi có bằng chứng mới. Một tiêu đề như “Checkout: tỷ lệ thanh toán thất bại tăng tại khu vực APAC” hữu ích hơn “Production đỏ”.

### Bước 3: Chọn severity theo tác động và thời gian phản ứng

Severity nên dựa trên mức ảnh hưởng tới người dùng, phạm vi, mức độ quan trọng của hành trình, rủi ro dữ liệu và thời gian có thể chờ. Một mô hình tham khảo:

| Mức | Dấu hiệu điển hình | Cách điều phối |
| --- | --- | --- |
| SEV1 | Dịch vụ trọng yếu ngừng hoạt động trên diện rộng, giao dịch cốt lõi thất bại, có nguy cơ mất hoặc sai lệch dữ liệu nghiêm trọng | Page ngay, chỉ định Incident Commander, huy động các đội phụ thuộc và cập nhật thường xuyên |
| SEV2 | Suy giảm đáng kể ở một phần người dùng hoặc khu vực, burn rate cao, workaround hạn chế | Page đội sở hữu và điều phối xử lý tập trung |
| SEV3 | Ảnh hưởng nhỏ, có workaround rõ ràng, chưa có nguy cơ lan rộng tức thời | Tạo ticket ưu tiên, giao chủ sở hữu và thời hạn |
| SEV4 | Bất thường ít tác động hoặc cơ hội cải thiện độ tin cậy | Theo dõi và đưa vào backlog |

Đội vận hành cần định nghĩa tiêu chí cụ thể cho sản phẩm của mình. Không dùng severity như thước đo thành tích của đội; cũng không hạ mức chỉ để giảm số sự cố. Khi phạm vi ảnh hưởng thay đổi, cập nhật severity và giải thích lý do trong timeline.

### Bước 4: Giao trách nhiệm rõ ràng

Một sự cố cần một người điều phối chính có tên cụ thể ở từng thời điểm. “Đội nền tảng đang xem” chưa đủ rõ vì không cho biết ai chịu trách nhiệm đưa công việc tới bước tiếp theo.

- **Incident Commander (IC):** điều phối tổng thể, đặt ưu tiên, phân công, quản lý thời điểm cập nhật và quyết định khi nào cần mở rộng phạm vi huy động. IC không nhất thiết là người trực tiếp sửa lỗi.
- **Technical/Ops Lead:** dẫn dắt điều tra kỹ thuật và các thao tác giảm thiểu, ghi lại giả thuyết cùng bằng chứng.
- **Communications Lead:** truyền đạt tác động, trạng thái và thời điểm cập nhật tiếp theo tới các bên liên quan. Trong sự cố nhỏ, vai trò này có thể do IC đảm nhiệm.
- **Scribe:** ghi timeline, quyết định, người thực hiện và kết quả. Vai trò này có thể được kết hợp nếu nhóm ít người.
- **Service Owner hoặc đội phụ thuộc:** cung cấp kiến thức về dịch vụ, xác nhận ranh giới trách nhiệm và hỗ trợ xử lý dependency.

Với sự cố nhỏ, một người có thể đảm nhiệm nhiều vai trò, nhưng phải nói rõ vai trò nào đang được nhận. Người trực chỉ được xem là đã nhận sự cố khi họ xác nhận tiếp nhận; việc hệ thống gửi thông báo thành công chưa chứng minh đã có người phụ trách.

### Bước 5: Xác nhận, leo thang và bàn giao

Mỗi page cần có thời hạn xác nhận (acknowledgement timeout). Nếu không có xác nhận trong thời hạn, hệ thống phải chuyển tới người trực dự phòng hoặc cấp leo thang tiếp theo. Thời hạn cần phù hợp với severity và khả năng phản ứng của đội; phải kiểm thử để tránh chính sách chỉ tồn tại trên giấy.

Khi bàn giao ca trực hoặc chuyển trách nhiệm giữa các đội, người bàn giao cần nêu:

1. Mức độ sự cố và tác động đã xác nhận.
2. Điều đã thử, kết quả và giả thuyết hiện tại.
3. Rủi ro hoặc thao tác đang diễn ra, bao gồm thao tác cần tránh lặp lại.
4. Người đang giữ từng đầu việc và thời điểm cập nhật kế tiếp.
5. Điều kiện cần đạt để giảm severity hoặc đóng sự cố.

Người nhận phải xác nhận đã hiểu và nhận trách nhiệm. Không bàn giao chỉ bằng cách chuyển tiếp một chuỗi tin nhắn hoặc đổi tên người được gắn thẻ.

## 4. Giảm nhiễu bằng grouping, deduplication và inhibition

Một nguyên nhân có thể làm hàng chục hoặc hàng trăm quy tắc cảnh báo cùng kích hoạt. Nếu mỗi cảnh báo tạo một page riêng, người trực phải xử lý số lượng thông báo thay vì xử lý sự cố. Cần thiết kế ba cơ chế khác nhau:

- **Deduplication:** nhận diện các lần phát cùng một cảnh báo dựa trên fingerprint để tránh tạo nhiều bản ghi giống hệt.
- **Grouping:** gom nhiều cảnh báo có liên quan thành một nhóm thông báo, thường dựa trên service, environment, region hoặc khóa sự cố.
- **Inhibition:** tạm ngăn thông báo của cảnh báo thứ cấp khi một cảnh báo cấp cao hơn đã giải thích cùng phạm vi ảnh hưởng.

Ví dụ, một dịch vụ có 30 pod cùng gặp lỗi kết nối cơ sở dữ liệu. Thay vì gửi 30 page theo từng pod, nhóm cảnh báo theo `service`, `environment`, `region` và `alertname`; thông báo sẽ cho biết nhiều instance cùng gặp một triệu chứng. Các nhãn như `pod`, `instance` hoặc `container_id` có thể giữ trong chi tiết để điều tra, nhưng thường không nên dùng làm khóa nhóm vì sẽ tách một sự cố thành quá nhiều nhóm.

Các nhãn hữu ích cho định tuyến và nhóm có thể gồm:

```yaml
labels:
  service: checkout
  team: commerce
  environment: production
  region: ap-southeast-1
  severity: page
  slo: checkout-availability
```

Nhãn cần ổn định, có quy ước thống nhất và được gắn từ lúc tạo cảnh báo. Tránh đưa `user_id`, `request_id` hoặc dữ liệu có cardinality rất cao vào nhãn nhóm. Những thông tin này phù hợp hơn trong log, trace hoặc liên kết điều tra.

### Chọn thời gian gom nhóm

Trong các hệ thống có cấu hình tương tự Alertmanager, ba khoảng thời gian thường cần điều chỉnh:

- `group_wait`: chờ một khoảng ngắn sau cảnh báo đầu tiên để gom các cảnh báo liên quan vừa xuất hiện. Thời gian quá dài làm chậm page đầu tiên.
- `group_interval`: khoảng cách tối thiểu trước khi gửi cập nhật cho một nhóm đã tồn tại khi có thay đổi mới.
- `repeat_interval`: khoảng cách gửi nhắc lại khi cảnh báo vẫn chưa được xử lý. Nhắc quá dày tạo nhiễu; nhắc quá thưa có thể khiến sự cố bị quên.

Ví dụ, có thể bắt đầu thử nghiệm với `group_wait` 30 giây, `group_interval` 5 phút và `repeat_interval` 4 giờ cho thông báo không khẩn cấp. Page khẩn cấp có thể cần `group_wait` ngắn hơn và chính sách nhắc lại phù hợp với quy trình trực. Đây chỉ là giá trị minh họa; phải đo thời gian phát hiện và phản ứng thực tế trước khi chốt.

### Dùng inhibition có điều kiện

Giả sử cảnh báo `DatabaseUnavailable` đã kích hoạt cho một cụm. Cùng lúc đó, nhiều cảnh báo `DatabaseConnectionErrors` và `DatabaseLatencyHigh` cũng xuất hiện. Có thể inhibition các cảnh báo thứ cấp khi cảnh báo gốc đang hoạt động và các nhãn phạm vi như `environment`, `region`, `cluster` khớp nhau.

```yaml
inhibit_rules:
  - source_matchers:
      - alertname="DatabaseUnavailable"
    target_matchers:
      - alertname=~"DatabaseConnectionErrors|DatabaseLatencyHigh"
    equal:
      - environment
      - region
      - cluster
```

Quy tắc này chỉ là ví dụ về logic. Cần xác nhận nhãn nguồn và đích thực sự cùng mô tả một phạm vi phụ thuộc trong hệ thống. Nếu điều kiện `equal` quá rộng hoặc thiếu nhãn cần thiết, một sự cố ở cụm này có thể vô tình che mất cảnh báo ở cụm khác. Inhibition chỉ giảm thông báo thứ cấp; dữ liệu và trạng thái cảnh báo vẫn cần quan sát được trên dashboard để phục vụ điều tra.

Không dùng inhibition để che mọi cảnh báo có severity thấp khi một cảnh báo severity cao xuất hiện. Cảnh báo thứ cấp có thể chỉ ra một tác động độc lập. Cũng không dùng silence dài hạn thay cho việc sửa quy tắc nhiễu. Silence nên có người tạo, lý do, phạm vi và thời điểm hết hạn rõ ràng, đặc biệt khi dùng cho bảo trì đã lên lịch.

## 5. Định tuyến tới đúng đội trực

Định tuyến phải dựa trên quyền sở hữu dịch vụ và lịch trực đã được duy trì. Một cây định tuyến thường xét các thuộc tính theo thứ tự:

1. Môi trường: cảnh báo production có thể cần page, trong khi development thường chỉ cần ticket hoặc dashboard.
2. Dịch vụ và đội sở hữu: `service` hoặc `team` xác định nơi nhận đầu tiên.
3. Severity: page khẩn cấp, ticket ưu tiên hoặc kênh thông tin.
4. Phạm vi vận hành: region, cluster hoặc dependency nếu cần một đội chuyên trách.
5. Quy tắc dự phòng: cảnh báo không khớp route cụ thể phải tới một hàng đợi có người theo dõi, không được rơi vào khoảng trống.

Ví dụ logic định tuyến:

```yaml
route:
  receiver: default-triage
  group_by: [service, environment, region, alertname]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - severity="page"
        - environment="production"
      receiver: oncall-router
      group_wait: 10s
      repeat_interval: 30m
```

Tên receiver trong ví dụ cần được ánh xạ tới tích hợp thực tế như hệ thống paging, ticket hoặc kênh thông báo. `oncall-router` nên tra lịch trực hiện hành và có đường leo thang khi người chính không xác nhận. `default-triage` cần là nơi có người hoặc quy trình định kỳ kiểm tra; không nên để route mặc định trỏ tới một hộp thư không ai sở hữu.

Mỗi route cần xác định rõ:

- Ai nhận page đầu tiên và ai là người dự phòng?
- Sau bao lâu không xác nhận thì leo thang, và leo thang tới ai?
- Nếu hệ thống paging hoặc tích hợp chat lỗi, kênh dự phòng là gì?
- Ai cập nhật lịch trực, danh sách service owner và thông tin liên hệ?
- Ai chịu trách nhiệm với cảnh báo thiếu nhãn hoặc không khớp route?

Đừng định tuyến production tới một cá nhân cố định. Dùng lịch trực theo đội để người nhận thay đổi theo ca và không phụ thuộc một người. Khi một dịch vụ chuyển đội sở hữu, cần cập nhật metadata và kiểm thử route như một phần của quy trình thay đổi dịch vụ.

## 6. Runbook giúp người trực hành động

Một cảnh báo có thể định tuyến chính xác nhưng vẫn không hữu ích nếu người nhận không biết bắt đầu từ đâu. Runbook là hướng dẫn xử lý theo triệu chứng, giúp người trực kiểm tra, giảm thiểu và xác minh phục hồi trong điều kiện áp lực.

Runbook cho một cảnh báo nên có:

1. **Ý nghĩa cảnh báo:** điều kiện kích hoạt, SLO hoặc hành trình liên quan và điều gì khiến cảnh báo cần hành động.
2. **Đánh giá tác động:** dashboard, truy vấn, synthetic check và cách xác định vùng hoặc nhóm người dùng bị ảnh hưởng.
3. **Kiểm tra ban đầu:** log, trace, thay đổi triển khai gần nhất, dependency và các cảnh báo liên quan.
4. **Biện pháp giảm thiểu:** thao tác an toàn có thể thực hiện, điều kiện áp dụng, quyền cần có và cách hoàn tác.
5. **Leo thang:** đội phụ thuộc, service owner, chuyên gia cần gọi và điều kiện cần huy động họ.
6. **Giao tiếp:** nội dung cập nhật tối thiểu, đối tượng nhận và chu kỳ cập nhật.
7. **Xác minh và kết thúc:** chỉ số cần phục hồi, khoảng thời gian cần ổn định, điều kiện giảm severity và liên kết tới quy trình hậu kiểm.

Runbook phải phân biệt thao tác đọc dữ liệu với thao tác thay đổi hệ thống. Lệnh có thể gây mất dữ liệu, gián đoạn hoặc thay đổi diện rộng cần nêu rõ điều kiện, quyền phê duyệt và bước hoàn tác. Không yêu cầu người trực chạy một lệnh phá hủy chỉ vì cảnh báo đã kích hoạt. Nếu runbook không còn đúng với phiên bản dịch vụ, hãy ghi rõ chủ sở hữu và ngày rà soát để có người cập nhật.

Thông tin liên kết tới runbook và dashboard nên nằm ngay trong annotation của cảnh báo, thay vì chỉ có trong tài liệu nội bộ khó tìm. Ví dụ phần mô tả có thể chứa:

```yaml
annotations:
  summary: "Checkout đang tiêu thụ error budget nhanh"
  description: "Tỷ lệ lỗi tăng trên hành trình thanh toán; kiểm tra vùng và phiên bản bị ảnh hưởng."
  runbook_url: "https://runbooks.example.invalid/checkout/availability"
  dashboard_url: "https://monitoring.example.invalid/d/checkout-health"
```

Các URL `.example.invalid` chỉ là địa chỉ giữ chỗ trong ví dụ; khi triển khai phải thay bằng tài liệu và dashboard thực tế. Nội dung cảnh báo nên trả lời nhanh: điều gì xảy ra, ở đâu, tác động nào có thể xảy ra và người trực nên mở liên kết nào trước.

## 7. Kiểm thử toàn bộ đường truyền cảnh báo

Một quy tắc chạy đúng trong trình đánh giá chưa chứng minh quy trình trực hoạt động. Cần kiểm thử từ lúc tín hiệu phát sinh đến khi có người nhận và xác nhận.

| Phần cần kiểm thử | Cách kiểm tra | Kết quả mong đợi |
| --- | --- | --- |
| Quy tắc và ngưỡng | Phát dữ liệu thử vượt ngưỡng, dưới ngưỡng và dao động quanh ngưỡng | Chỉ điều kiện dự kiến kích hoạt; không page vì một mẫu nhiễu ngắn |
| Multi-window | Kiểm tra riêng cửa sổ ngắn, dài và trường hợp chỉ một cửa sổ vượt ngưỡng | Hành vi khớp chính sách SLO đã công bố |
| Grouping và dedup | Phát nhiều instance cùng triệu chứng, sau đó phát một cảnh báo khác phạm vi | Cảnh báo liên quan được gom; sự cố độc lập vẫn có nhóm riêng |
| Inhibition | Kích hoạt cảnh báo nguồn, cảnh báo đích cùng phạm vi và cảnh báo đích ở phạm vi khác | Chỉ thông báo thứ cấp cùng phạm vi bị ức chế |
| Routing | Phát page theo từng service, severity và environment | Đúng đội trực nhận; route mặc định có người theo dõi |
| Acknowledgement và escalation | Để một page không được xác nhận, sau đó thử xác nhận đúng hạn | Hệ thống leo thang đúng người khi quá hạn và dừng leo thang khi đã nhận |
| Runbook và liên kết | Mở link từ thông báo trên thiết bị người trực | Tài liệu truy cập được, đúng dịch vụ và có bước xử lý hiện hành |
| Khôi phục và đóng | Gỡ điều kiện thử nghiệm, quan sát cảnh báo hồi phục và cập nhật sự cố | Có bằng chứng dịch vụ ổn định, thông báo được đóng đúng cách |

Nên dùng môi trường thử nghiệm hoặc cơ chế phát cảnh báo kiểm thử có gắn nhãn rõ ràng để tránh đánh thức đội production ngoài ý muốn. Kiểm tra cả trường hợp tích hợp paging, webhook hoặc chat bị lỗi; xác nhận có kênh dự phòng. Thử nghiệm cần được lặp lại sau khi thay đổi route, lịch trực, receiver, nhãn hoặc quy tắc inhibition.

Theo dõi chất lượng vận hành bằng các chỉ số như thời gian từ phát hiện đến xác nhận (MTTA), thời gian đến khi giảm thiểu hoặc khôi phục (MTTR), tỷ lệ page có hành động hữu ích, số page không có người nhận, số lần leo thang thất bại và số cảnh báo bị lặp. Số lượng page giảm không tự động chứng minh hệ thống tốt hơn; phải kiểm tra đồng thời rằng sự cố thực tế vẫn được phát hiện kịp thời.

## 8. Ví dụ xuyên suốt: thanh toán bắt đầu thất bại

Giả sử dịch vụ `checkout` có SLO khả dụng 99,9% trong 30 ngày. Trong production, tỷ lệ yêu cầu thanh toán lỗi tăng lên 1,44% trên cả cửa sổ 5 phút và 1 giờ. Với error budget 0,1%, burn rate là 14,4 lần. Dashboard cho thấy lỗi tập trung ở một vùng và bắt đầu ngay sau một lần triển khai.

Quy trình có thể diễn ra như sau:

1. **Phát hiện:** quy tắc multi-window kích hoạt page `CheckoutHighErrorBudgetBurn`. Cảnh báo mang nhãn `service=checkout`, `team=commerce`, `environment=production`, `region=ap-southeast-1` và có liên kết dashboard/runbook.
2. **Gom nhóm:** các cảnh báo lỗi 5xx từ nhiều pod của cùng dịch vụ được gom theo service, environment, region và loại cảnh báo. Người trực nhận một nhóm có thông tin về số instance bị ảnh hưởng thay vì một page cho từng pod.
3. **Xác nhận tác động:** người trực kiểm tra tỷ lệ giao dịch thất bại và synthetic check, xác nhận người dùng tại vùng đó không thể hoàn tất thanh toán. Đây là đủ căn cứ để khai báo sự cố, dù nguyên nhân gốc chưa được chứng minh.
4. **Nhận trách nhiệm:** người trực commerce xác nhận page, mở hồ sơ SEV2 và chỉ định một IC. Một kỹ sư làm Technical Lead kiểm tra triển khai; một người khác phụ trách cập nhật cho bộ phận hỗ trợ và các bên liên quan.
5. **Giảm thiểu:** nhóm phát hiện phiên bản mới có thay đổi làm lỗi kết nối tới dependency. Theo runbook, nhóm rollback phiên bản hoặc tắt feature flag theo điều kiện đã được phê duyệt. Mọi thao tác và kết quả được ghi vào timeline.
6. **Kiểm chứng:** tỷ lệ lỗi giảm, synthetic check thành công và burn rate trở về vùng bình thường trên cả cửa sổ ngắn lẫn dài. Nhóm tiếp tục quan sát trong khoảng thời gian đã thống nhất để chắc chắn lỗi không tái xuất hiện.
7. **Kết thúc:** IC thông báo dịch vụ đã phục hồi, ghi thời điểm ảnh hưởng kết thúc, đóng sự cố và tạo các đầu việc hậu kiểm như bổ sung kiểm thử triển khai hoặc cải thiện cảnh báo dependency.

Nếu trong cùng thời điểm có hàng loạt cảnh báo lỗi kết nối cơ sở dữ liệu, inhibition chỉ nên áp dụng khi cảnh báo nguồn xác nhận đúng dependency và đúng phạm vi. Nếu cảnh báo lỗi thanh toán xuất hiện ở vùng khác, không được ức chế nó chỉ vì một database alert tại vùng hiện tại đang hoạt động.

## 9. Checklist trước khi coi một cảnh báo là sẵn sàng trực

- [ ] Cảnh báo phản ánh ảnh hưởng tới người dùng, SLO hoặc một rủi ro cần hành động trong thời gian xác định.
- [ ] Ngưỡng và cửa sổ đánh giá đã được kiểm tra với dữ liệu bình thường, dữ liệu lỗi và trường hợp lưu lượng thấp.
- [ ] Nhãn `service`, `team`, `environment`, `region` và `severity` đầy đủ, nhất quán.
- [ ] Grouping, deduplication và inhibition đã được thử với cả cảnh báo liên quan lẫn cảnh báo độc lập.
- [ ] Route production trỏ tới lịch trực có người nhận, có timeout xác nhận và có đường leo thang.
- [ ] Thông báo có tiêu đề dễ hiểu, tác động dự kiến, dashboard và runbook đúng dịch vụ.
- [ ] Runbook nêu rõ kiểm tra, biện pháp giảm thiểu, rủi ro, hoàn tác, leo thang và cách xác minh phục hồi.
- [ ] Đã thử toàn bộ luồng từ kích hoạt đến xác nhận, xử lý, hồi phục và đóng thông báo.
- [ ] Có người sở hữu việc rà soát ngưỡng, route, lịch trực và nội dung runbook khi dịch vụ thay đổi.

Chuyển từ cảnh báo sang sự cố có người phụ trách là một quy trình vận hành, không phải thao tác đổi trạng thái trong một công cụ. Quy trình đạt yêu cầu khi tín hiệu có ý nghĩa được phát hiện đúng lúc, người phù hợp xác nhận trách nhiệm, cả nhóm hiểu tác động và bước tiếp theo, còn việc phục hồi được xác minh bằng dữ liệu. Khi những điều kiện đó được kiểm thử thường xuyên, cảnh báo trở thành điểm khởi đầu đáng tin cậy cho việc bảo vệ trải nghiệm người dùng và duy trì SLO.
