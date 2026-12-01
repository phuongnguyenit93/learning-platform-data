# Tránh thiên kiến xác nhận, neo vào thay đổi gần nhất và kết luận sớm

## Mục tiêu học tập

Sau khi hoàn thành bài học, người học có thể:

- Nhận diện **thiên kiến xác nhận** (*confirmation bias*), **hiệu ứng neo** (*anchoring*), khuynh hướng ưu tiên sự kiện vừa xảy ra (*recency bias*) và **kết luận sớm** (*premature closure*) trong chẩn đoán sự cố hệ thống.
- Phân biệt **quan sát**, **diễn giải**, **giả thuyết**, **quyết định giảm thiểu** và **kết luận đã kiểm chứng**; không biến một mốc deploy hoặc một log lỗi thành chứng minh nhân quả.
- Viết ít nhất hai giả thuyết cạnh tranh với **dự đoán phân biệt** và **bằng chứng có thể bác bỏ**, dùng baseline, cohort đối chứng, metrics/logs/traces và cấu hình có hiệu lực để kiểm tra.
- Đánh giá giới hạn của **timeline, sampling, nhãn version, thiếu dữ liệu, cấu hình bị lan truyền trễ và yếu tố gây nhiễu** trước khi diễn giải kết quả trước–sau hoặc sau rollback.
- Dùng quy trình Incident Command để **tách người điều tra khỏi người phê duyệt thao tác**, ghi mức chắc chắn, điều kiện dừng, tác dụng phụ và kết quả người dùng sau giảm thiểu.
- Chuyển cách phân tích dựa trên bằng chứng thành truyền thông minh bạch, postmortem không đổ lỗi, runbook và diễn tập phản biện giả thuyết.

## 1. Tình huống mở đầu: gần thời điểm không đồng nghĩa gây ra sự cố

Một phiên bản `checkout-api` mới được triển khai lúc 14:00. Bốn phút sau, tỷ lệ checkout hoàn tất đúng hạn bắt đầu giảm. Người trực nhìn lịch sử deployment và nói: “Chắc chắn do bản vừa deploy; rollback ngay là xong.” Trên dashboard, một vài traces lỗi đi qua service mới. Nhận định ấy nghe có lý, nhất là khi đội đang chịu áp lực thời gian.

Nhưng cần phân biệt ba điều:

1. **Có thay đổi gần T0:** deployment là sự kiện đã quan sát trên timeline.
2. **Có lỗi sau thay đổi:** một số checkout bắt đầu thất bại sau đó.
3. **Thay đổi gây ra lỗi:** đây là **giả thuyết nhân quả**, không phải hệ quả logic tự động của hai quan sát trên.

Ví dụ, cùng lúc có một tác vụ làm nóng cache chiếm hầu hết kết nối Redis tại region A. Nếu nhóm đang chạy **phiên bản cũ** cũng thất bại tương tự phiên bản mới, còn region B không suy giảm, giả thuyết “mã mới là nguyên nhân chính” sẽ yếu đi. Một thao tác rollback vội có thể thêm rủi ro trong khi điểm nghẽn chung vẫn tồn tại.

Ngược lại, cũng không được mắc lỗi đối xứng: **không phải deployment nào cũng vô can**. Bản mới có thể thay đổi cách dùng Redis, tăng số kết nối và cùng góp phần với batch job. Chẩn đoán tốt **không bảo vệ hay buộc tội một giả thuyết**, mà tìm phép kiểm tra an toàn có khả năng phân biệt chúng.

Trong **DEVOPS_INCIDENT_MANAGEMENT**, đội vẫn phải ưu tiên tác động người dùng, phân cấp mức độ sự cố, tổ chức Incident Command, giảm thiểu và xác nhận phục hồi. Phương pháp chống thiên kiến hỗ trợ quyết định **đúng và có thể giải thích**, không được biến thành lý do trì hoãn biện pháp khẩn cấp đã được đánh giá an toàn.

> **Nguyên tắc:** “Thay đổi gần nhất” là **một manh mối cần xét**, không phải kết luận. **Thiếu phản chứng** không đồng nghĩa đã xác minh nguyên nhân. Hãy hỏi: *Nếu giả thuyết của tôi sai, tôi kỳ vọng nhìn thấy điều gì?*

## 2. Bốn bẫy suy luận và tác động đối với on-call

### 2.1. Thiên kiến xác nhận – chỉ tìm điều ủng hộ điều đã tin

**Thiên kiến xác nhận** xuất hiện khi đội chọn truy vấn, traces hoặc lời giải thích chủ yếu vì chúng củng cố giả thuyết đầu tiên, trong khi ít tìm dấu hiệu làm yếu nó.

Ví dụ: một investigator tin release mới gây timeout, nên chỉ lấy traces trên pod version mới, bỏ qua nhiều lỗi tương tự ở pod stable. Họ coi 10 traces lỗi của canary là bằng chứng mạnh, nhưng **chưa xem tỷ lệ lỗi theo tổng số requests và phiên bản**.

Cách giảm thiểu:

- Ghi rõ **dự đoán nếu đúng** và **dấu hiệu nếu sai** trước khi truy vấn.
- Chủ động tìm **một nhóm không nhận thay đổi** nhưng cùng workload, cùng thời gian hoặc một nhánh nghiệp vụ không dùng phụ thuộc nghi ngờ.
- Ghi cả kết quả “không hỗ trợ giả thuyết” vào nhật ký; không chỉ lưu ảnh dashboard đẹp nhất.
- Nhờ một người khác kiểm tra mô hình giải thích hoặc đóng vai **người phản biện** nếu quy mô incident cho phép.

Không có ai miễn nhiễm hoàn toàn với thiên kiến; **quy trình phân công và mẫu ghi bằng chứng** giúp phát hiện vấn đề sớm hơn việc nhắc mọi người “hãy khách quan”.

### 2.2. Neo vào thay đổi gần nhất – deploy không phải bằng chứng cuối cùng

**Anchoring** là việc bám quá chặt vào thông tin đầu tiên hoặc nổi bật nhất. Trong vận hành, đó thường là deployment, thay đổi cấu hình, một cảnh báo đầu tiên hoặc lời nhận định của chuyên gia có uy tín.

Một thay đổi thật sự liên quan phải trả lời ít nhất:

- **Phạm vi:** request bị lỗi có **đi qua version/flag/config đã thay đổi** không?
- **Thời gian hiệu lực:** rollout bắt đầu, kết thúc và **traffic thực sự nhận thay đổi** vào khi nào?
- **Cơ chế:** thay đổi nào có thể gây đúng lỗi, tại dependency nào, với chỉ số gì?
- **Đối chứng:** cohort chưa đổi có suy giảm tương tự không?
- **Dấu hiệu khác:** có failover, quota, certificate, traffic, batch job hoặc provider event cùng lúc không?

Không phải mọi lỗi xảy ra ngay sau deploy đều do deploy. Cũng không phải mọi lỗi sau **một giờ** đều không liên quan: thay đổi có thể phát tác khi cache hết TTL, traffic đạt ngưỡng hoặc worker xử lý job cũ theo schema mới.

### 2.3. Kết luận sớm – dừng tìm khi đã có lời giải thích nghe hợp lý

**Premature closure** xảy ra khi đội ngừng kiểm tra các giả thuyết hợp lý ngay khi thấy một lời giải thích đầu tiên, nhất là khi muốn đóng sự cố nhanh.

Ví dụ: “Restart pods xong p95 giảm, vậy memory leak là nguyên nhân gốc.” Thao tác restart có thể đồng thời xóa cache, giảm lưu lượng in-flight, làm connection pool được tạo lại hoặc chỉ chuyển traffic sang pod khác. **Cải thiện sau restart** là quan sát về hiệu quả biện pháp, chưa tách được các cơ chế đó.

Hãy đặt **tiêu chí kết luận** từ trước: có liên hệ rõ với kết quả người dùng, có chuỗi bằng chứng phù hợp timeline/cơ chế, đã kiểm tra giả thuyết cạnh tranh quan trọng và còn ghi những khoảng không chắc chắn. Incident có thể **đóng về mặt phục hồi** khi đạt chính sách dù chưa xác định đầy đủ nguyên nhân; các câu hỏi còn lại chuyển thành việc postmortem có owner.

### 2.4. Các thiên kiến liên quan dễ đi cùng

| Bẫy | Biểu hiện trong incident | Phản ứng thực hành |
| --- | --- | --- |
| **Availability bias** | Nhớ lần outage gần nhất do Redis rồi kết luận outage này cũng do Redis | So tín hiệu cụ thể, không dùng ký ức thay metrics |
| **Authority bias** | Một người có kinh nghiệm nói “do DB” nên nhóm ngừng tìm phản chứng | Yêu cầu dự đoán và nguồn bằng chứng, tách chức danh khỏi mức tin cậy |
| **Action bias** | Muốn đổi config liên tục để thấy mình đang xử lý | Ưu tiên phép kiểm tra an toàn có giá trị thông tin; IC điều phối thay đổi |
| **Sunk-cost effect** | Đã theo giả thuyết A 40 phút nên tiếp tục dù dữ liệu làm yếu nó | Cập nhật độ tin cậy và chuyển hướng không quy trách nhiệm |
| **Outcome bias** | Rollback thành công nên mặc định cách suy luận trước rollback chắc chắn đúng | Phân biệt quyết định hợp lý với may mắn hoặc nhiều yếu tố đồng thời |
| **Narrative fallacy** | Viết chuỗi “deploy → lỗi → rollback → khỏi” bỏ qua những sự kiện khác | Giữ timeline đầy đủ, phản chứng và các điểm không biết |
| **Base-rate neglect** | Thấy có deploy gần lỗi nhưng không xét dịch vụ deploy thường xuyên như thế nào | So tần suất deploy, tỷ lệ rollback và phân bố outage thực có căn cứ |

Những thuật ngữ là **công cụ kiểm tra quyết định**, không dùng để gắn nhãn cá nhân “bị thiên kiến”. Mục tiêu là sửa cách thu thập và diễn giải bằng chứng.

## 3. Tách năm loại phát biểu trong một cuộc điều tra

Một câu trong incident channel có thể trộn kết quả đo và suy đoán. Hãy gắn nhãn cho nó.

| Loại | Ví dụ | Cần kèm gì? |
| --- | --- | --- |
| **Quan sát (observation)** | “Từ 14:04, checkout completion region A giảm còn khoảng 91%.” | Metric, cohort, cửa sổ, tử số/mẫu số, thời gian và chất lượng nguồn |
| **Diễn giải (interpretation)** | “Tác động có vẻ nằm ở một phụ thuộc chung cho canary và stable.” | Chuỗi suy luận, giả định, yếu tố gây nhiễu |
| **Giả thuyết (hypothesis)** | “Pool kết nối Redis vùng A bị chiếm hết bởi cache warm-up batch.” | Dự đoán nếu đúng, dấu hiệu bác bỏ, phép kiểm tra |
| **Quyết định (decision)** | “IC phê duyệt tạm dừng batch không thiết yếu theo runbook.” | Chủ sở hữu, lý do, an toàn, rủi ro, rollback, guardrails |
| **Kết luận đã xác minh (finding)** | “Batch sử dụng nhiều kết nối đồng thời, pool wait tăng theo, giảm sau khi tạm dừng.” | Nguồn đo, phạm vi khẳng định, phản chứng còn lại, mức tin cậy |

**Quan sát đúng không tự làm cho diễn giải đúng.** Ví dụ một trace có `connection acquire timeout` là bằng chứng timeout tại một lần gọi; nó chưa chứng minh nguyên nhân của tất cả những request lỗi.

### 3.1. Cách diễn đạt không vượt bằng chứng

| Câu dễ gây hiểu nhầm | Câu có mức chắc chắn thích hợp |
| --- | --- |
| “Bản mới làm hệ thống sập.” | “Có rollout trước T0; hiện chưa đủ bằng chứng gán nguyên nhân cho rollout.” |
| “Không thấy Redis error nên Redis khỏe.” | “Chưa tìm thấy error trong nguồn logs đang truy vấn; đang kiểm tra metrics pool và độ phủ logs.” |
| “Stable cũng lỗi nên deploy vô can.” | “Lỗi ở stable làm yếu giả thuyết **chỉ canary** gây ra; vẫn kiểm tra tác động gián tiếp qua phụ thuộc chung.” |
| “Rollback xong là root cause đã rõ.” | “Chỉ số phục hồi sau rollback; còn kiểm tra các thay đổi và điều kiện đồng thời.” |
| “Đã hết sự cố vì 5xx = 0.” | “5xx đã giảm; cần xác nhận business completion, pending và trạng thái dữ liệu cuối.” |

Sự thận trọng không đồng nghĩa nói mơ hồ. Nêu **đúng dữ kiện đã kiểm tra** và chỉ rõ điều chưa đủ bằng chứng.

## 4. Vì sao timeline có thể đánh lừa?

### 4.1. Năm mốc khác nhau cần ghi riêng

- **T_change:** thời điểm bắt đầu thay đổi hoặc sự kiện môi trường.
- **T_effective:** thời điểm một phiên bản/config/batch **thực sự ảnh hưởng** tới request hoặc tài nguyên.
- **T0:** thời điểm user SLI hoặc kết quả nghiệp vụ bắt đầu lệch baseline, đôi khi chỉ ước lượng theo khoảng.
- **T_detect/T_ack:** thời điểm hệ thống hoặc con người phát hiện và tiếp nhận incident.
- **T_mitigate/T_recover:** thời điểm biện pháp có hiệu lực và thời điểm thỏa tiêu chí khôi phục.

Một alert rule có cửa sổ 5 phút có thể bắn sau T0; logs có event time khác ingest time; worker cũ có thể xử lý job trong thời gian rollout. **Không đặt tất cả các mốc này lên cùng một nhãn “giờ sự cố”.**

### 4.2. Sơ đồ chuỗi sự kiện chỉ là bước đầu

```mermaid
flowchart LR
    A[14:00 rollout canary] --> B[14:02 cache warm-up batch]
    B --> C[14:03 Redis pool wait tăng]
    C --> D[14:04 business SLI giảm]
    D --> E[14:09 alert]
    E --> F[14:18 tạm dừng batch]
    F --> G[14:22 pool wait giảm]
```

**Mũi tên trong timeline không tự chứng minh quan hệ nhân quả.** Đây là chuỗi thời gian giả định; phải có traces/metrics, cấu hình và đối chứng mới gắn được các cạnh nguyên nhân. Mốc xảy ra trước là điều kiện cần của một quan hệ nhân quả theo chiều thời gian, nhưng **không đủ** để xác nhận quan hệ đó.

Một thay đổi gây lỗi có thể bị che bởi cache cho tới khi dữ liệu hết hạn; một dependency lỗi có thể gây hệ quả trễ tại worker/queue; và số liệu dashboard có thể chỉ xuất hiện sau ingest lag. Vì vậy cần so theo **thời gian có hiệu lực và đường xử lý liên quan**, không chỉ thời điểm bấm nút triển khai.

### 4.3. Chọn điểm khởi phát hợp lý

Nếu Redis pool wait tăng từ 14:03 và checkout completion bắt đầu giảm khoảng 14:04, có thể mô tả:

- **Khởi phát triệu chứng kỹ thuật được quan sát:** từ khoảng 14:03.
- **T0 tác động người dùng:** từ khoảng 14:04.
- **Sự kiện nghi ngờ:** rollout từ 14:00 và batch từ 14:02.
- **Độ chắc chắn:** phụ thuộc độ phân giải metrics, clock skew và khả năng phân nhóm.

Không ghi “T0 = 14:00 vì lúc đó có deploy” khi user SLI chưa thay đổi. Điều này gây sai MTTD/MTTR và dẫn đến neo nguyên nhân.

## 5. Viết giả thuyết cạnh tranh có thể bác bỏ

### 5.1. Mỗi giả thuyết cần một dấu hiệu khác biệt

Đừng chỉ ghi:

> H1: Do deploy. H2: Do Redis. H3: Do traffic.

Ba câu quá rộng, khó kiểm chứng. Viết thành dự đoán cụ thể:

| Giả thuyết | Nếu đúng, kỳ vọng thấy | Dấu hiệu làm yếu hoặc bác bỏ |
| --- | --- | --- |
| **H1: Mã mới gây timeout chỉ tại canary** | Sau khi version v3.8 có hiệu lực, canary lỗi tăng hơn stable trong cùng region, route, workload; trace canary có nhánh mới chậm | Stable lỗi tương đương trong cohort đủ giống, canary error không phân kỳ, không có nhánh đặc thù |
| **H2: Batch làm nóng cache dùng hết kết nối Redis A** | Batch connection count tăng trước pool wait; cả canary/stable dùng Redis A bị chậm; region khác ít ảnh hưởng | Batch không dùng Redis A hoặc pool wait đã tăng trước khi batch chạy |
| **H3: Provider thanh toán chung chậm** | Provider RTT/error tăng ở các cohort dùng cùng provider, dù version khác | Provider RTT bình thường, lỗi tập trung **trước** bước gọi provider |
| **H4: Traffic người dùng tăng** | New logical checkout rate tăng trước saturation, không chỉ total retry attempts | Logical arrival ổn định, chỉ outbound attempts tăng |
| **H5: Chỉ telemetry bị sai** | Business state và synthetic checks khỏe, chỉ metric/log/trace bị thiếu hoặc đổi nhãn | Business completion từ nguồn độc lập suy giảm rõ |

Những giả thuyết **không nhất thiết loại trừ nhau**. Chẳng hạn, H2 có thể gây timeout ban đầu, trong khi retry từ checkout khiến Redis càng bão hòa. Mục tiêu không phải chọn “một thủ phạm”, mà dựng **chuỗi cơ chế phù hợp với bằng chứng**.

### 5.2. Đặt “câu hỏi phản chứng” trước mỗi phép kiểm tra

Ví dụ đội muốn đọc trace canary để xác nhận H1. Một câu hỏi tốt hơn là:

> “Nếu H1 chỉ liên quan mã canary, tại cùng thời điểm và cùng vùng, stable có tỷ lệ lỗi **thấp rõ rệt** không? Nếu stable cũng lỗi, các span chậm của hai nhóm có nằm ở **phụ thuộc chung** không?”

Câu hỏi này làm rõ **điều gì có thể thay đổi quyết định**, chứ không chỉ tạo thêm màn hình dashboard.

### 5.3. Phân biệt cơ chế và khả năng quy trách nhiệm

Khi log cho thấy `pool_acquire_timeout`, hãy truy ngược:

1. Pool nào, trên client hay server, phiên bản và region nào?
2. Active/pending connections có chạm trần không?
3. Kết nối đang làm việc hữu ích hay bị giữ vì lock/slow operation?
4. Arrival rate/logical traffic và retry attempts có đổi không?
5. Có batch, failover, leak, quota hoặc autoscaling liên quan không?
6. Một phép giảm tải an toàn có làm pool wait và business SLI cải thiện không?

“Người X bật batch” không phải cơ chế kỹ thuật đầy đủ. Cần mô tả **hệ thống đã cho phép tác vụ không thiết yếu cạnh tranh nguồn lực với checkout quan trọng như thế nào**, và guardrails/capacity kế hoạch ở đâu.

## 6. Một quy trình kiểm tra giả thuyết chống thiên kiến

### Bước 1. Viết tác động theo kết quả người dùng

Ghi rõ hành trình lỗi, tỷ lệ hoàn tất, số operations, độ trễ đầu-cuối, nhóm bị ảnh hưởng, mức nghiêm trọng theo chính sách và mốc T0. Không dùng riêng CPU, 5xx hay queue depth làm định nghĩa incident.

### Bước 2. Tạo bảng ứng viên, không “chốt root cause”

Trong vài phút đầu, liệt kê ít nhất **hai cơ chế hợp lý**, gồm giả thuyết được nhắc nhiều nhất và một giả thuyết cạnh tranh. Với sự cố nghiêm trọng, có thể chỉ ghi ngắn gọn để không làm chậm giảm thiểu.

Một nguồn gợi ý có thể là lịch sử thay đổi, dependency status, traffic, resource limits, recent incidents và nhóm đối chứng. **Danh sách phải có thể cập nhật**, không coi mọi mục đều ngang xác suất khi đã có bằng chứng phân biệt.

### Bước 3. Định nghĩa phép đo đủ chất lượng

Tối thiểu cho một tỷ lệ:

- **Tử số và mẫu số** đúng định nghĩa nghiệp vụ.
- **Số mẫu** theo cohort, route, region, version và khoảng thời gian.
- **Timestamp:** event time, ingest time, T_effective của thay đổi.
- **Nguồn:** metrics/logs/traces, sampling và missingness.
- **Đơn vị logic:** request HTTP khác một checkout/order; retry có thể nhân request count.

Đừng so 10 traces lỗi của version mới với 2 traces lỗi của stable khi số traces được lấy mẫu khác nhau hoặc traffic hai nhóm khác 5 lần.

### Bước 4. Chọn phép kiểm tra có giá trị phân biệt và rủi ro thấp

Một bảng ưu tiên minh họa:

| Phép kiểm tra | Giúp phân biệt gì? | Rủi ro |
| --- | --- | --- |
| Đọc business SLI theo cohort canary/stable cùng region | H1 đặc thù version so với lỗi chung | Thấp nếu dữ liệu hiện hữu |
| Đọc Redis pool wait, client connections, batch schedule | H2 và điểm nghẽn chung | Thấp khi dùng dashboard sẵn |
| Traces mẫu **cả lỗi và khỏe** cùng route/version | Nơi latency bắt đầu phân kỳ | Thấp, nhưng có sampling bias |
| Đối chiếu provider RTT và error theo phương thức | H3 so với pool chờ trước provider | Thấp nếu metric hiện hữu |
| Kiểm tra new logical RPS so với retry attempts | H4 vs retry amplification | Thấp |
| Full DB scan, restart toàn cụm, fault injection vào production | Có thể tạo tín hiệu nhưng làm sự cố nặng hơn | Cao; không làm để “thử đoán” |

Ưu tiên phép **đọc có phạm vi** và một câu hỏi cụ thể. Truy vấn toàn bảng lớn hay bật debug logging 100% cũng có thể gây tải, không mặc nhiên “read-only nên vô hại”.

### Bước 5. Chủ động tìm dữ kiện trái giả thuyết dẫn đầu

Nếu giả thuyết H1 cho rằng deploy gây lỗi, **tìm stable cohort** cùng region, route và phương thức; so kết quả người dùng, không chỉ status code. Nếu cả A/B cùng suy giảm, H1 “chỉ canary bị ảnh hưởng” yếu đi. Nhưng H1 “canary làm quá tải Redis dùng chung rồi gây spillover tới stable” vẫn có thể đúng; cần xét dependency shared load để phân biệt.

### Bước 6. Ghi kết quả và cập nhật mức chắc chắn

Có thể dùng nhãn:

- **Chưa kiểm tra:** mới dựa trên ngữ cảnh/timeline.
- **Được ủng hộ một phần:** một số dự đoán khớp, còn yếu tố gây nhiễu.
- **Bị làm yếu:** phép đo đáng tin trái với dự đoán quan trọng.
- **Được ủng hộ mạnh:** có cơ chế, timeline, đối chứng và nhiều nguồn phù hợp.
- **Chưa thể phân biệt:** không đủ dữ liệu hoặc các giả thuyết tạo dự đoán giống nhau.

Không cần gán một con số 87% tin cậy khi đội không có phương pháp hiệu chỉnh xác suất. Ngôn ngữ định tính kèm **nguồn và giới hạn** hữu ích hơn “độ chính xác giả”.

### Bước 7. Giảm thiểu có guardrails, không cần chờ hoàn toàn chắc chắn

Nếu người dùng đang chịu tác động lớn, IC có thể quyết định rollback hoặc giảm tải theo runbook **trước khi** xác minh nguyên nhân sâu. Quyết định dựa trên **lợi ích kỳ vọng, rủi ro, khả năng hoàn tác, blast radius và thông tin hiện có**.

Điều bắt buộc là ghi đúng: “Chúng tôi rollback để giảm rủi ro từ một thay đổi nghi ngờ” khác với “Đã chứng minh bản release gây outage”. Khi nhiều biện pháp diễn ra đồng thời, ghi timeline và **không chia phần trăm hiệu quả cho mỗi biện pháp** nếu không có thiết kế đánh giá phù hợp.

### Bước 8. Xác nhận khôi phục và giữ các câu hỏi chưa giải đáp

Sau hành động, đo business completion SLI, error, latency, retry, backlog, DLQ, order/payment unknown outcome và độ ổn định theo thời gian. Chỉ xác nhận recovered khi đạt tiêu chí của incident và các tác động tồn có phương án xử lý có owner.

Nếu cơ chế chưa đủ bằng chứng, ghi vào **postmortem hypothesis ledger**. Không tái khởi động thao tác rủi ro trên production chỉ để hoàn tất câu chuyện nhân quả.

```mermaid
flowchart TD
    A[User SLI suy giảm] --> B[Ghi quan sát, phạm vi, T0]
    B --> C[Liệt kê ít nhất hai giả thuyết và dự đoán phân biệt]
    C --> D[Đánh giá chất lượng dữ liệu và nguồn]
    D --> E[Chọn phép kiểm tra an toàn có khả năng phản chứng]
    E --> F{Kết quả làm yếu giả thuyết dẫn đầu?}
    F -- Có --> G[Cập nhật hoặc chuyển hướng giả thuyết]
    F -- Chưa --> H[Giữ giả thuyết, chưa vội kết luận]
    G --> I[IC chọn giảm thiểu theo tác động]
    H --> I
    I --> J[Theo dõi business outcome và tác dụng phụ]
    J --> K{Đủ tiêu chí phục hồi?}
    K -- Chưa --> C
    K -- Rồi --> L[Postmortem không đổ lỗi, thử nghiệm an toàn]
```

Trong sơ đồ, **ít nhất hai giả thuyết** là một lời nhắc về cách tránh neo vào giải thích đầu tiên, **không phải** yêu cầu cố viết ra hai nguyên nhân vô lý khi dữ liệu đã phân biệt rõ.

## 7. Số liệu, nhóm đối chứng và nền tảng suy luận

### 7.1. Tỷ lệ phải có mẫu số

Giả sử canary có 90 checkout lỗi trên 1.000, stable có 352 checkout lỗi trên 4.000 trong cùng 10 phút:

```text
Canary failure rate = 90 / 1.000 = 9,0%
Stable failure rate = 352 / 4.000 = 8,8%
```

Mặc dù số lỗi canary ít hơn, **tỷ lệ lỗi gần như tương đương**. Không thể kết luận “canary là nguyên nhân” chỉ vì 90 logs lỗi mang nhãn v3.8. Mặt khác, khác biệt 0,2 điểm phần trăm cũng chưa đủ để chứng minh hai nhóm hoàn toàn giống nhau; cần số mẫu, baseline, request mix và độ biến động.

Phải đảm bảo các nhóm được định nghĩa bằng **assignment/exposure** độc lập với kết quả, không định nghĩa nhóm “bị ảnh hưởng” bằng việc đã gặp lỗi. Sử dụng cùng metric về **logical checkout completion** nếu mục tiêu là tác động người dùng; HTTP 5xx có thể bỏ sót timeout client hoặc những order pending sau HTTP 202.

### 7.2. So trước–sau theo nhóm

Dữ liệu **giả định**:

| Cohort và vùng | Trước 13:40–13:50 | Trong incident 14:05–14:15 | Thay đổi |
| --- | ---: | ---: | ---: |
| Region A, canary-eligible A | 992/1.000 = **99,2%** | 910/1.000 = **91,0%** | **−8,2 điểm %** |
| Region A, stable B | 3.972/4.000 = **99,3%** | 3.648/4.000 = **91,2%** | **−8,1 điểm %** |
| Region B, stable | 4.960/5.000 = **99,2%** | 4.955/5.000 = **99,1%** | **−0,1 điểm %** |

Trước rollout, **A là cohort được đánh dấu canary-eligible bằng assignment ổn định nhưng vẫn chạy bản stable**; sau rollout A nhận v3.8. Nếu chỉ định nghĩa A là “các request chạy v3.8”, ta không có nhóm A nhất quán ở cửa sổ trước.

Trong region A, phần thay đổi của A so với B (*difference-in-differences*) là:

```text
DiD = (91,0 - 99,2) - (91,2 - 99,3)
    = -8,2 - (-8,1)
    = -0,1 điểm phần trăm
```

DiD gần 0 **làm yếu giả thuyết rằng chỉ canary suy giảm mạnh do code mới**, nhưng không chứng minh release không có ảnh hưởng gián tiếp vì hai nhóm có thể **dùng chung Redis**. So region B hữu ích để xác định phạm vi, nhưng vùng B có thể khác tải, routing và dependency nên **không tự động là đối chứng nhân quả hoàn hảo**.

DiD chỉ có diễn giải nhân quả khi các giả định như xu hướng song song nếu không can thiệp, không có spillover, cohort ổn định và không có yếu tố khác chỉ tác động một nhóm là hợp lý. Không cố áp một kết luận định lượng nhân quả từ bảng trong lúc outage.

### 7.3. Mẫu nhỏ, base rate và lựa chọn bằng chứng

Một số nguyên tắc:

- **50% lỗi trên 2 requests** có độ bất định lớn hơn 5% trên 20.000 requests.
- Một trace đã được chọn vì có lỗi không thể dùng để suy **tỷ lệ** lỗi trên toàn hệ thống.
- Version canary chỉ nhận 20% traffic nên **số lỗi thô** thấp hơn stable là điều dễ xảy ra ngay cả khi tỷ lệ lỗi tương đương.
- Nếu trong tháng có nhiều deploy bình thường, việc “có deploy trong vòng 10 phút trước outage” sẽ không hiếm một cách tuyệt đối; cần xem **tần suất nền và cơ chế cụ thể**, không chỉ sự trùng thời điểm.
- Khi telemetry sampling hoặc collector drops thay đổi đúng lúc incident, sự vắng mặt của dấu hiệu phản bác **không có giá trị phủ định cao**.

Điều quan trọng không phải một thuật toán điểm số cố định, mà là **phép đo phân biệt giả thuyết với rủi ro thấp** và kết quả nghiệp vụ đủ tin cậy.

## 8. Case study giả định: rollout trùng lúc Redis bị nghẽn kết nối

> **Mọi phiên bản, thời điểm, tên dịch vụ, số liệu và cơ chế trong case này là hư cấu để luyện suy luận.** Không xem các thao tác minh họa là lệnh thay đổi production được mặc định cho phép.

### 8.1. Kiến trúc, sự kiện và triệu chứng

Một hệ thống checkout tại **region A** có canary `checkout-api v3.8` và stable `v3.7`. Cả hai dùng Redis cùng vùng để lấy thông tin promotion cache trước khi tạo đơn. Một batch **cache warm-up không thiết yếu** cũng sử dụng chính cụm Redis này.

```mermaid
flowchart LR
    U[Người dùng checkout] --> R{Traffic assignment}
    R -->|20% A| C[Checkout v3.8 canary]
    R -->|80% B| S[Checkout v3.7 stable]
    C --> RC[(Redis region A)]
    S --> RC
    J[Promotion warm-up batch] --> RC
    C --> O[(Order state)]
    S --> O
```

**Business SLI:** logical checkout hoàn tất đúng hạn (ví dụ trong 2 phút kể từ khi bắt đầu) trên tập operations **đã đủ thời gian đánh giá**. Một request HTTP 202 không được tính thành công nếu order chưa đạt trạng thái cuối đúng hạn.

Timeline giả định:

| Mốc | Dữ liệu/sự kiện | Điều có thể và chưa thể suy ra |
| --- | --- | --- |
| 13:40–13:50 | Baseline completion region A khoảng 99,2%–99,3% | Cơ sở so trước incident |
| 14:00 | Rollout v3.8 tới cohort A bắt đầu có hiệu lực | Ứng viên cần điều tra, chưa là root cause |
| 14:02 | Promotion warm-up batch mới bắt đầu tải cache vào Redis A | Ứng viên sự kiện kích hoạt thứ hai |
| 14:03 | Redis active/pending connections và client acquire wait tăng | Triệu chứng kỹ thuật đi trước user SLI |
| 14:04 | Checkout completion SLI region A bắt đầu giảm | T0 tác động người dùng |
| 14:09 | Alert tổng phát; incident bridge mở | T_detect, muộn hơn T0 |
| 14:11 | Điều tra viên đề xuất rollback ngay vì “vừa deploy” | Giả thuyết H1, chưa được chứng minh |
| 14:13 | Tách metrics theo version và các operations đã đủ hạn đánh giá: stable và canary cùng suy giảm | Dấu hiệu làm yếu nguyên nhân riêng của canary |
| 14:16 | Client connection pool wait cao ở cả hai nhóm; batch connection count lớn | H2 được ủng hộ; còn kiểm tra tác động gián tiếp |
| 14:18 | IC phê duyệt tạm dừng batch không thiết yếu qua runbook | Giảm thiểu phạm vi xác định |
| 14:22 | Pool wait và Redis connection pressure giảm | Dấu hiệu cơ chế phù hợp với biện pháp |
| 14:25–14:35 | Cohort checkout mới hoàn tất gần baseline | Tỷ lệ được đánh giá sau khi đủ 2 phút |
| 14:43 | Tồn đọng đã được đối soát, business SLI ổn định | Mốc xác nhận phục hồi giả định |

Các timestamps dùng một timezone chung; nếu triển khai thực tế phải ghi timezone, event/ingest time, độ phân giải và source links. **Không lấy giờ alert làm T0.**

### 8.2. Bốn nguồn bằng chứng và các giả thuyết

Investigator không chỉ tìm log của v3.8. Đội dùng:

- **Business state:** tỷ lệ logical checkout hoàn tất theo cohort A/B và region B, không chỉ HTTP status.
- **Metrics Redis/client:** số connections active/pending, acquire wait, timeouts, request rate theo client/role khi instrumentation hỗ trợ.
- **Traces và logs mẫu:** cùng route, client type, thời gian, có cả request lỗi lẫn thành công; so span chậm tại Redis.
- **Change/event timeline:** rollout effective time, batch schedule, retry/traffic, giới hạn kết nối, các thay đổi cạnh tranh.

Giả thuyết H1 nói “v3.8 chứa bug gây lỗi trực tiếp riêng canary”. Nó dự đoán canary lỗi nhiều hơn stable, có span/đường xử lý mới khác biệt. **Bảng A/B ở phần 7** cho thấy hai nhóm region A suy giảm gần như giống nhau, nên H1 dạng **riêng canary** yếu đi.

Giả thuyết H2 nói batch warm-up sử dụng nhiều kết nối, đẩy Redis A tới giới hạn, làm request checkout ở cả v3.8/v3.7 chờ. Nó dự đoán batch active connections tăng trước queue wait, pool wait ở hai phiên bản tăng tương tự, còn region B không suy giảm đáng kể. Các nguồn minh họa khớp dự đoán. Tuy nhiên, **H1 dạng “canary làm tăng tải trên Redis chung”** chưa bị loại trừ chỉ bằng chênh lệch A/B; cần kiểm tra Redis calls/checkout và connections theo client version.

### 8.3. Kiểm tra một tình huống gây nhiễu

Nếu trong lúc batch chạy, phiên bản v3.8 cũng tăng số Redis calls/checkouts từ 1 lên 3, canary có thể góp phần làm nghẽn Redis và kéo stable cùng lỗi. Trong case giả định, đội đối chiếu metrics calls/logical checkout của A và B theo version, thấy **cùng khoảng một lời gọi**, và canary không giữ connections lâu hơn khi cùng request mix. Điều đó làm yếu giả thuyết canary gây tăng tải Redis, nhưng **không chứng minh tất cả ảnh hưởng của release bằng 0**.

Đội cũng kiểm tra logical checkout traffic gần baseline ở cả A/B, không có surge từ người dùng. Retry attempts tăng **sau** khi Redis wait tăng, do timeout; có thể là **yếu tố khuếch đại**, không mặc nhiên là trigger khởi phát.

### 8.4. Giảm thiểu và kết quả cần ghi

IC không cần chờ xác định tận cùng mọi nguyên nhân. Sau khi xác minh cache warm-up batch là tác vụ **có thể tạm dừng an toàn**, người có quyền thực hiện pause theo runbook, với guardrails về Redis, business success, job backlog và tính đúng dữ liệu cache. Đội tạm dừng **mở rộng canary rollout** để tránh thêm biến thay đổi, nhưng **không coi việc dừng rollout là bằng chứng bản mới gây lỗi**.

Giả định sau 14:18, Redis connections giảm, acquire p95 giảm và business completion của **cả canary lẫn stable** phục hồi. Bảng quan sát một cohort mới sau phục hồi:

| Nhóm | Baseline thành công | Incident thành công | Sau giảm thiểu thành công |
| --- | ---: | ---: | ---: |
| A canary-eligible, 1.000 operations | 992 (99,2%) | 910 (91,0%) | 991 (99,1%) |
| B stable, 4.000 operations | 3.972 (99,3%) | 3.648 (91,2%) | 3.968 (99,2%) |
| Region B stable, 5.000 operations | 4.960 (99,2%) | 4.955 (99,1%) | 4.958 (99,16%) |

Các tỷ lệ tính từ những cohorts đã **đủ hạn hoàn tất**; các dòng không phải cùng một tập operations trước/sau. Nếu một số order còn pending, chưa thể xóa khỏi mẫu số tùy tiện. Phải kiểm tra tồn đọng, trạng thái cuối và sự ổn định sau biện pháp.

### 8.5. Kết luận ở mức bằng chứng cho phép

Một kết luận có căn cứ:

> Dữ liệu phân nhóm cho thấy cả canary v3.8 và stable v3.7 tại region A suy giảm tương tự. Thời điểm và metrics hỗ trợ cơ chế nghẽn kết nối Redis khi cache warm-up batch cùng sử dụng cụm này; sau khi tạm dừng batch theo runbook, pool wait giảm và business SLI ở cả hai nhóm phục hồi. Giả thuyết bug chỉ ở canary hiện bị làm yếu. Đội sẽ xác minh thêm capacity policy, cách giới hạn batch, retry amplification và alert coverage trong postmortem.

**Không nói:** “Đã chứng minh 100% batch là nguyên nhân duy nhất”, vì có thể còn các điều kiện góp phần: giới hạn kết nối, pool sizing, thiếu isolation, retry, capacity headroom và tác động đồng thời khác.

**Không nói:** “Không có lỗi gì ở version mới”, vì cohort so sánh và dữ liệu hiện tại chỉ làm yếu một **giả thuyết cụ thể** chứ không thể chứng minh phiên bản hoàn toàn không lỗi.

### 8.6. Nếu đội đã rollback trước khi lấy đủ bằng chứng?

Điều đó vẫn có thể là **quyết định giảm thiểu hợp lý** nếu IC đánh giá rollback ít rủi ro và mức tác động lớn. Nhưng sau đó:

1. Ghi **T_apply/T_effective** của rollback và mọi thay đổi khác.
2. Kiểm tra cả business SLI lẫn Redis wait thay vì chỉ nhìn 5xx.
3. Nếu rollback và batch pause diễn ra gần nhau, **không được tự tách riêng đóng góp** nếu thiếu đối chứng.
4. Chuyển việc kiểm định cơ chế sang môi trường an toàn khi sự cố đã được khống chế.
5. Postmortem tập trung vào hệ thống phòng vệ và khả năng ra quyết định, không phán xét hành động chỉ dựa trên kết quả.

## 9. Metrics, logs và traces: cách hỏi để không bị dashboard dẫn dắt

### 9.1. Nhìn tử số/mẫu số thay vì “số log lỗi”

Các truy vấn PromQL dưới đây là **minh họa**. Tên metric và labels khác nhau giữa hệ thống; phải kiểm tra semantics/counter reset, sampling và số mẫu thực tế.

```promql
# Tỷ lệ HTTP 5xx theo region và version: quan sát kỹ thuật,
# KHÔNG tự thay cho logical checkout business SLI
sum by (region, version) (
  rate(http_server_requests_total{
    service="checkout-api",
    route="/checkout",
    status_code=~"5.."
  }[5m])
)
/
clamp_min(
  sum by (region, version) (
    rate(http_server_requests_total{
      service="checkout-api",
      route="/checkout"
    }[5m])
  ),
  1e-6
)
```

Nếu không có chuỗi 5xx cho một version, phép chia có thể **không trả series** thay vì trả 0. Kiểm tra denominator và no-data alert; nếu tracing chỉ sample một phần, **trace counts không phải HTTP request counts**.

```promql
# Giả định có histogram pool-acquire duration, đơn vị giây
histogram_quantile(
  0.95,
  sum by (le, region, client_role) (
    rate(redis_pool_acquire_seconds_bucket[5m])
  )
)
```

So p95 theo cùng thời gian, nhãn `client_role` như `checkout` hoặc `warmup_batch` nếu được instrument. Cần count tương ứng; một p95 tăng không tự nói **nguyên nhân** là Redis server, vì chờ có thể nằm trong client pool.

```promql
# Giả định counter kết nối đang mở theo vai trò client
sum by (region, client_role) (
  redis_client_connections_active{cluster="checkout-cache"}
)
```

Metric cuối là **gauge** giả định theo ứng dụng, không phải metric Redis chuẩn bắt buộc; nếu exporter không ghi role, không thể suy vai trò client bằng truy vấn này. Hệ thống thật có thể cần metric app pool riêng và Redis-side client count. **Không gắn correlation ID làm label metrics** vì cardinality quá lớn.

### 9.2. Trace so đối chứng đúng loại

Một trace canary timeout ở Redis hữu ích, nhưng phải có đối chứng:

- Một trace stable lỗi **cùng route, cùng region, cùng window**.
- Một trace canary thành công cùng loại.
- Một trace hoặc metric region B không chịu Redis A.
- Định danh logical checkout để không đếm nhiều retries thành nhiều người dùng.

Ghi nơi bắt đầu thời gian chờ: pool acquire, connect, command round trip hay caller deadline. Trong tracing, một span cha dài có thể chủ yếu **đang chờ span con**; các spans song song không được cộng tất cả thành latency tổng. Sampling và mất propagation có thể khiến một nhánh không xuất hiện.

### 9.3. “Không thấy” chỉ phản bác khi có khả năng thấy

Nếu không có log `redis_pool_exhausted`, chưa thể nói pool không nghẽn khi:

- Service chỉ log cảnh báo cho một số đường lỗi, không phải tất cả.
- Logger bị drop lúc quá tải hoặc collector ingest muộn.
- Log filter đang tìm sai nhãn version/pod.
- Client timeout trước khi có handler phát log.
- Trace sampling bỏ qua phần lớn các requests.

Một **phản chứng mạnh** phải đến từ nguồn **có độ phủ đúng và chất lượng đủ**. Ví dụ nếu metrics pool-acquire liên tục, cùng đơn vị, theo đúng cohort và số mẫu lớn cho thấy wait không đổi, giả thuyết nghẽn pool bị làm yếu hơn nhiều so với việc “không tìm thấy chuỗi chữ pool trong logs”.

## 10. Sổ giả thuyết và quyết định: giúp cả đội chống neo

### 10.1. Tạo một sổ giả thuyết nhỏ

Mẫu YAML chỉ để minh họa **nhật ký sự cố**, không phải cấu hình runtime:

```yaml
incident_id: INC-EXAMPLE-512
question: "Vì sao checkout completion giảm ở region A?"
as_of_utc: "2026-12-01T07:16:00Z"
hypotheses:
  - id: H1
    claim: "Bug chỉ ảnh hưởng canary v3.8"
    predicts:
      - "Canary lỗi cao hơn stable cùng route/region/time"
      - "Trace có nhánh chậm riêng v3.8"
    evidence_for: "Rollout v3.8 có hiệu lực trước T0"
    evidence_against: "Stable cũng giảm completion tương tự"
    status: "Bị làm yếu; chưa loại hết tác động gián tiếp"
  - id: H2
    claim: "Warm-up batch chiếm nhiều kết nối Redis A"
    predicts:
      - "Batch connections tăng trước pool wait"
      - "Canary và stable cùng phụ thuộc Redis đều chậm"
    evidence_for: "Connection count/pool wait và timeline phù hợp"
    evidence_against: "Chưa có phản chứng mạnh; còn kiểm tra client pool"
    status: "Được ủng hộ; chưa kết luận duy nhất"
next_safe_check: "Đối chiếu active/pending by client_role và business SLI"
decision_owner: "Incident Commander"
remediation: "Tạm dừng batch đã xác minh là không thiết yếu"
guardrails: "Checkout completion, Redis error, job backlog, cache correctness"
open_questions:
  - "Retry có khuếch đại áp lực Redis không?"
  - "Capacity guardrails nào cho phép batch tranh tài nguyên?"
```

Mục đích là thấy **bằng chứng ủng hộ, phản bác và điều chưa biết** trên cùng trang. Nếu giả thuyết H1 bị làm yếu, không xóa nó khỏi timeline; ghi vì sao đội đổi hướng. Nếu H2 được ủng hộ mạnh, vẫn ghi giới hạn trước khi tuyên bố root cause.

### 10.2. Nhật ký quyết định tách biệt nhật ký bằng chứng

Một bản ghi quyết định nên nêu:

| Trường | Nội dung |
| --- | --- |
| Quyết định | Tạm dừng warm-up batch theo runbook |
| Lý do | Redis connections và acquire wait tăng; business SLI giảm; H2 có bằng chứng phù hợp |
| Người có quyền | IC phê duyệt, remediation lead thực hiện |
| Phạm vi | Region A, chỉ batch không thiết yếu |
| Đánh giá rủi ro | Cache freshness, dữ liệu nghiệp vụ, jobs in-flight, rollback |
| Guardrails | Checkout success, Redis pool wait, error rate, backlog và cache correctness |
| Mốc thời gian | T_decide, T_apply, T_effective, T_evaluate |
| Kết quả và giới hạn | SLI cải thiện; chưa cô lập mọi yếu tố khác |
| Việc còn lại | Đối soát pending, capacity limits và điều tra sau sự cố |

Lợi ích lớn nhất của bảng là buộc đội phân biệt **“chúng tôi tin gì”** và **“chúng tôi quyết định làm gì trong điều kiện bất định”**. Quyết định khẩn có thể đúng khi chưa chắc nguyên nhân, miễn là rủi ro được quản lý.

## 11. Incident Command và cách phản biện không gây xung đột

### 11.1. Phân vai giúp chống thiên kiến tập thể

| Vai trò | Trách nhiệm |
| --- | --- |
| **Incident Commander** | Chọn mức severity theo impact, ưu tiên giảm thiểu, quyết định có guardrails, không khóa đội vào giả thuyết đầu |
| **Investigator / SME** | Thu thập số liệu, so A/B, đặt giả thuyết có thể phản bác và cập nhật bằng chứng |
| **Investigator phản biện (nếu đủ người)** | Tìm dấu hiệu làm yếu giải thích dẫn đầu; kiểm tra yếu tố nhiễu, blind spots |
| **Operations / Remediation lead** | Thực hiện thay đổi đã duyệt, ghi mốc hiệu lực, theo dõi tác dụng phụ và rollback |
| **Communications lead** | Tách sự thật, giả thuyết và hành động trong các cập nhật stakeholder |
| **Scribe** | Duy trì timeline, sổ giả thuyết, thay đổi đồng thời, kết luận giới hạn và đối soát |

Trong đội nhỏ, một người có thể kiêm nhiều vai trò; vẫn phải **phân biệt trách nhiệm ra quyết định** và **nguồn bằng chứng**. Một người được quyền phê duyệt không tự động có giả thuyết chính xác hơn.

### 11.2. Năm câu hỏi ngắn cho một “bias check”

Khi ai đó nói “đã biết nguyên nhân”, IC có thể hỏi nhanh:

1. **Dữ kiện nào đã đo trực tiếp?** Metric/log/trace nào, trong cửa sổ nào?
2. **Đối chứng nào chưa chịu thay đổi?** Nó có thật sự cùng workload và phụ thuộc không?
3. **Nếu giả thuyết sai, chúng ta sẽ thấy gì?** Có phép kiểm tra phản chứng an toàn không?
4. **Điều gì khác xảy ra gần T0?** Change, traffic, dependency, quota, clock/ingest delay?
5. **Đâu là hành động an toàn dù nguyên nhân còn chưa rõ?** Có owner, guardrails và rollback không?

Đây là câu hỏi hỗ trợ phối hợp, không phải buổi “tranh luận học thuật” kéo dài trong outage nghiêm trọng. Nếu rủi ro lớn, IC có thể ra quyết định ngay và yêu cầu ghi **mức chắc chắn** sau.

### 11.3. Không dùng bias check để phủ nhận tri thức chuyên môn

Người am hiểu hệ thống có thể nhận ra một pattern thực sự. Thông tin này là **ưu thế để chọn phép kiểm tra**, không phải bằng chứng duy nhất. Đề nghị họ nêu “tôi kỳ vọng metric X tăng trước Y” hoặc “nếu stable khỏe thì rollback ưu tiên hơn”. Nhờ vậy kiến thức chuyên môn trở thành **giả thuyết có khả năng kiểm chứng**, không bị gạt bỏ hay thần thánh hóa.

## 12. Truyền thông khi nguyên nhân chưa chắc nhưng người dùng cần thông tin

Truyền thông tốt gồm **tác động đã xác minh**, **hành động đã làm**, **điều đang kiểm tra**, **rủi ro tồn đọng** và thời điểm/cách cập nhật theo quy định của tổ chức. Tránh công bố một nguyên nhân cụ thể khi chưa có cơ sở đủ mạnh.

**Ví dụ cập nhật lúc 14:12 (minh họa):**

> Một phần checkout tại region A bắt đầu hoàn tất chậm hoặc không đúng hạn từ khoảng 14:04. Đội ghi nhận một rollout trước thời điểm suy giảm và đang kiểm tra đồng thời các phụ thuộc dùng chung. Hiện chưa có bằng chứng xác định một nguyên nhân duy nhất. Incident Commander đang điều phối giảm thiểu và theo dõi trạng thái các đơn còn chờ.

**Ví dụ cập nhật lúc 14:24 (minh họa):**

> Việc tạm dừng cache warm-up batch không thiết yếu đã được thực hiện theo quy trình. Sau thay đổi, thời gian chờ kết nối Redis giảm và tỷ lệ hoàn tất checkout đang cải thiện ở cả hai phiên bản. Đội tiếp tục theo dõi giao dịch pending và xác nhận kết quả người dùng; chưa công bố khôi phục hoàn toàn.

**Ví dụ cập nhật khi xác nhận phục hồi (minh họa):**

> Kết quả checkout đã trở về phạm vi phục vụ theo tiêu chí incident, không còn dấu hiệu backlog bất thường và các giao dịch tồn đã được xử lý hoặc chuyển sang quy trình đối soát có chủ sở hữu. Dữ liệu hiện ủng hộ việc tranh chấp kết nối Redis liên quan đến cache warm-up, nhưng đội sẽ hoàn tất phân tích các yếu tố góp phần trong postmortem.

Không gửi log chứa thông tin khách hàng, payment reference nhạy cảm hoặc các định danh nội bộ vào kênh công khai. Việc “chúng tôi chưa kết luận nguyên nhân” **không phải thiếu năng lực** nếu đội đã nêu rõ tác động và biện pháp.

## 13. Postmortem không đổ lỗi: viết điều đã xảy ra, không viết câu chuyện đẹp nhất

Một postmortem không đổ lỗi phải chống lại **hindsight bias**: sau khi đã biết kết quả, mọi sự kiện có vẻ hiển nhiên. Người viết cần mô tả **dữ liệu mà đội có tại từng thời điểm**, những lựa chọn hợp lý lúc đó, sự thiếu hụt thông tin và các cơ chế phòng vệ cần cải tiến.

### 13.1. Mẫu phân tích

```text
Hành trình người dùng và impact:
T0 / T_detect / T_mitigate / T_recover:
Nguồn bằng chứng, sampling và các blind spots:
Các sự kiện gần T0; mốc thực sự có hiệu lực:
Các giả thuyết ban đầu và tại sao hợp lý lúc đó:
Dự đoán phân biệt và bằng chứng ủng hộ / làm yếu:
Những thay đổi hoặc yếu tố gây nhiễu đồng thời:
Quyết định giảm thiểu, owner, guardrails, rollback:
Hiệu quả quan sát được và giới hạn suy luận nhân quả:
Tác động còn tồn, đối soát và tiêu chí phục hồi:
Thiếu sót trong cảnh báo, quy trình, capacity và phối hợp:
Các cải tiến có owner, hạn kiểm chứng và game day:
```

**Không viết:** “Người trực đã mất 10 phút vì nghĩ sai là do deploy.” Viết thay:

> “Lịch sử rollout hiện rõ trên dashboard trong khi Redis client role metrics chưa có sẵn trong incident view, khiến giả thuyết release được ưu tiên ban đầu. Sau khi so phiên bản stable/canary và kiểm tra Redis pool, đội chuyển hướng điều tra. Chúng tôi sẽ bổ sung dashboard theo phụ thuộc chung và bước phản chứng bắt buộc trong runbook.”

Cách viết này vẫn trung thực với diễn tiến và trách nhiệm hệ thống, nhưng không biến cá nhân thành “nguyên nhân”.

### 13.2. Hành động cải tiến có thể đo

| Vấn đề đã thấy | Cải tiến | Cách xác minh |
| --- | --- | --- |
| Dashboard mặc định chỉ cho phiên bản vừa deploy | Tạo view **canary–stable–region**, hiện count/denominator và user SLI | Game day phát lỗi ở dependency chung, đo thời gian phân biệt |
| Không có dấu hiệu phụ thuộc dùng chung | Redis/client pool metrics theo service/role; inventory DB/provider dashboards | Kiểm tra đường truy vết từ checkout lỗi đến resource wait |
| Team chốt nguyên nhân từ một trace | Mẫu sổ giả thuyết có phản chứng và evidence quality | Diễn tập với trace lỗi “đánh lừa” |
| Alert quá chậm hoặc chỉ theo 5xx | Business completion SLI, queue/pending và no-data alerts | Inject suy giảm worker trong môi trường an toàn |
| Nhiều thay đổi đồng thời không ghi | Timeline bắt buộc có T_apply/T_effective, owner, guardrails | Diễn tập multi-team rollback, so khả năng tái dựng |
| Cache batch tranh tài nguyên checkout | Limit/concurrency isolation cho workload không thiết yếu, capacity budget | Load test batch + checkout và xem SLI trong giới hạn |
| Chưa có quy trình đối soát order pending | Runbook theo logical operation/idempotency với tốc độ và quyền hạn | Game day xử lý tồn không gây lặp side effect |

Không cần đợi định nghĩa “root cause duy nhất” để thực hiện cải tiến rõ ràng về **giới hạn tài nguyên và khả năng quan sát** nếu có bằng chứng cho các lỗ hổng đó.

## 14. Checklist chống kết luận sớm trong một incident

- [ ] Đã mô tả lỗi từ **business outcome** và nhóm người dùng, không chỉ alert kỹ thuật.
- [ ] Đã ghi **T_change, T_effective, T0, T_detect** riêng và so đồng hồ/ingest lag.
- [ ] Đã tách **quan sát, giả thuyết, quyết định và kết luận** trong incident notes.
- [ ] Có ít nhất một giả thuyết cạnh tranh có cơ chế hợp lý với giả thuyết dẫn đầu.
- [ ] Với mỗi giả thuyết có **dự đoán nếu đúng** và **dấu hiệu làm yếu nếu sai**.
- [ ] Đã tìm bằng chứng bất lợi cho giả thuyết được ưa chuộng, không chỉ ảnh dashboard ủng hộ.
- [ ] Đã so cohort canary/stable, region, route, workload hoặc một negative control có ý nghĩa khi có thể.
- [ ] Đã kiểm tra **tử số, mẫu số, số mẫu, sampling, missing data** và đơn vị logical operations.
- [ ] Đã xem shared dependencies và nguy cơ **spillover** trước khi nói “stable cũng lỗi nên release vô can”.
- [ ] Đã so inbound traffic, retry attempts, capacity và các thay đổi khác gần T0.
- [ ] Chỉ lựa chọn phép kiểm tra/giảm thiểu **an toàn, có quyền hạn, owner, guardrails và rollback**.
- [ ] Đã ghi tác dụng của **từng thay đổi có hiệu lực**, không chia hiệu quả khi nhiều thay đổi đồng thời.
- [ ] Đã cập nhật mức tin cậy cùng phản chứng, kể cả khi giả thuyết ban đầu bị làm yếu.
- [ ] Sau biện pháp đã xác nhận **user SLI, queue/pending, dữ liệu nhất quán và thời gian ổn định**.
- [ ] Khi đóng incident, đã ghi những điểm chưa giải thích và việc cải tiến trong postmortem/runbook.

## 15. Bài tập tự kiểm tra và gợi ý

**Bài 1 – Deploy có phải nguyên nhân không?** Có deploy lúc 09:00, alert 5xx lúc 09:07. Một kỹ sư khẳng định “do deploy”. Cần ít nhất ba thông tin gì trước khi ủng hộ kết luận đó?

**Gợi ý:** Version/flag có hiệu lực trên request lỗi không; T0 theo business SLI có trùng chuỗi thay đổi không; stable cohort có lỗi tương tự không; còn dependency/traffic/config nào đổi; trace cho thấy cơ chế gì. Alert time không thay cho T0.

**Bài 2 – Câu hỏi phản chứng.** Bạn nghi Redis pool chậm là nguyên nhân. Hãy viết một dấu hiệu làm yếu giả thuyết.

**Gợi ý:** Với metric pool-acquire có độ phủ đủ và cùng cohort/time, wait không đổi trong khi checkout timeout tăng; hoặc request lỗi không đi qua Redis mà chậm ở provider trước đó. “Không thấy log Redis” không đủ khi logs bị drop.

**Bài 3 – Sai mẫu số.** Canary có 60 lỗi, stable có 240 lỗi. Có thể kết luận stable xấu hơn không nếu chưa biết traffic?

**Gợi ý:** Không. Cần tổng logical operations/requests đúng định nghĩa và time window. Ví dụ canary 60/600=10%, stable 240/4.000=6% thì canary có tỷ lệ lỗi cao hơn dù số lỗi thấp hơn.

**Bài 4 – DiD quan sát.** Trong region A, canary success từ 99,2% xuống 91,0%, stable từ 99,3% xuống 91,2%. Tính chênh lệch thay đổi.

**Gợi ý:** Canary −8,2 điểm %, stable −8,1 điểm %, DiD = **−0,1 điểm phần trăm**. Đây là tín hiệu suy giảm gần như chung, chưa tự chứng minh bất kỳ nguyên nhân nào.

**Bài 5 – Stable cũng lỗi.** Cả canary và stable chậm. Có thể kết luận version mới hoàn toàn vô can không?

**Gợi ý:** Chưa. Version mới có thể gây tải cho Redis/DB chung, làm stable bị spillover. Kiểm tra calls/operation, connection counts, version-specific load và các yếu tố cùng lúc.

**Bài 6 – Rollback cải thiện.** Sau rollback, tỷ lệ thành công tăng từ 82% lên 96%, nhưng cùng lúc traffic giảm một nửa và DB failover kết thúc. Điều gì có thể kết luận?

**Gợi ý:** Có cải thiện sau các sự kiện, nhưng không tách được phần đóng góp của rollback. Ghi các mốc, xem cơ chế, đối chứng nếu có, và kiểm định phần còn lại sau incident trong môi trường được phép.

**Bài 7 – Lỗi sampling.** Trong 20 traces được chọn vì timeout, 18 trace có lỗi inventory. Có thể nói 90% tổng checkout lỗi tại inventory không?

**Gợi ý:** Không. Đây là mẫu được chọn **theo outcome và điều kiện timeout**, không đại diện tổng request. Chỉ nói 18/20 trace timeout trong mẫu có dấu hiệu tại inventory; cần business SLI, metric tổng và sampling policy.

**Bài 8 – Không đủ dữ liệu.** Một phiên bản log bị mất đúng lúc outage, stable logs đầy đủ. Sự vắng mặt của log lỗi trong canary là phản chứng mạnh không?

**Gợi ý:** Không, vì không có khả năng quan sát đường lỗi. Phải kiểm tra drops, trace coverage, proxy metrics và nguồn business state; nêu “không đủ dữ liệu” thay vì “không lỗi”.

**Bài 9 – Phải giảm thiểu ngay.** Khách hàng không thể checkout, IC có một rollback được đánh giá an toàn nhưng chưa biết chính xác nguyên nhân. Có nên hoãn mọi thao tác để đủ hai giả thuyết?

**Gợi ý:** Không. IC có thể rollback vì giảm rủi ro và tác động, đồng thời điều tra. Ghi lý do, owner, guardrails và hạn chế suy luận. Sự an toàn của người dùng cao hơn tính “sạch” của thử nghiệm.

**Bài 10 – Viết lại bản cập nhật.** Sửa câu “Do bản deploy vừa rồi, chúng tôi đã xác định root cause là đội release và đang rollback”.

**Gợi ý:** “Có một rollout gần thời điểm sự cố; đội đang kiểm tra mối liên hệ cùng các phụ thuộc khác. Chúng tôi đang triển khai biện pháp giảm thiểu đã được phê duyệt và theo dõi kết quả người dùng; chưa có kết luận cuối về nguyên nhân.”

**Bài 11 – Chỉ số xanh nhưng đơn pending.** Sau khi Redis pool wait giảm và 5xx về gần 0, 700 orders vẫn chưa xác nhận. Có thể nói incident đã phục hồi hoàn toàn không?

**Gợi ý:** Chưa. Cần kiểm tra completion SLI, backlog, trạng thái cuối, idempotency, giao dịch chưa rõ và kế hoạch đối soát; khôi phục hạ tầng không đồng nghĩa đã hoàn tất nghĩa vụ nghiệp vụ.

**Bài 12 – Postmortem có câu chuyện quá gọn.** Bản nháp viết “Deploy gây lỗi, rollback chữa lỗi” nhưng không nhắc batch job, nhóm stable hay shared Redis. Bạn sẽ yêu cầu bổ sung gì?

**Gợi ý:** Timeline đầy đủ, mốc hiệu lực, cohort A/B, metrics Redis/client role, phản chứng cho giả thuyết deploy, các hành động đồng thời, giới hạn sampling và phần không thể kết luận. Hành động cải tiến nên hướng tới isolation/capacity, coverage và runbook, không đổ lỗi cá nhân.

---

**Ghi nhớ:** Tránh thiên kiến không có nghĩa nghi ngờ mọi thứ mãi mãi. Hãy **quan sát đúng**, **viết giả thuyết có khả năng bác bỏ**, **tìm đối chứng và bằng chứng trái ý**, **đánh giá chất lượng dữ liệu**, rồi ra quyết định giảm thiểu với mức chắc chắn được nói rõ. Một sự kiện gần T0, một trace lỗi hay một rollback thành công đều là **manh mối**, không tự động là nguyên nhân duy nhất. Trong Incident Command, bảo vệ người dùng và xác nhận khôi phục là ưu tiên; những bất định còn lại trở thành đầu vào cho postmortem không đổ lỗi, runbook và diễn tập cải tiến.

