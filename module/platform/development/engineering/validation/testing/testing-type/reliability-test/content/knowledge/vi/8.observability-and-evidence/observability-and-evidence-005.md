# Kiểm tra cảnh báo có phản ánh đúng sự cố đang xảy ra

## Mục tiêu

Một hệ thống giám sát có thể tạo rất nhiều cảnh báo nhưng vẫn bỏ sót sự cố quan trọng. Cảnh báo có thể phát ra khi người dùng chưa bị ảnh hưởng, không phát ra khi hành trình nghiệp vụ đã thất bại, gửi lặp liên tục cho cùng một vấn đề hoặc tiếp tục ở trạng thái firing sau khi dịch vụ đã phục hồi. Vì vậy, kiểm thử độ tin cậy cần xác minh rằng cảnh báo phản ánh đúng tình trạng thực tế, xuất hiện đủ sớm, đến đúng người và kết thúc khi điều kiện sự cố không còn.

Bài học này thuộc chương **Quan sát và bằng chứng** của mô-đun **VALIDATION_TESTING_TYPE_RELIABILITY_TEST**. Nội dung tập trung vào cách kiểm tra chất lượng cảnh báo trong các tình huống lỗi phụ thuộc, quá tải, chạy dài hạn, fault injection và failover. Người học sẽ biết cách nối cảnh báo với SLI/SLO, xác minh đường đi của tín hiệu, đánh giá false positive và false negative, đồng thời thu thập bằng chứng cho thấy cảnh báo hỗ trợ phát hiện sự cố thật.

## 1. Cảnh báo tốt phải phản ánh tác động có ý nghĩa

Cảnh báo (alert) là tín hiệu cho biết một điều kiện cần được chú ý hoặc xử lý đã xảy ra. Nó thường được tạo từ metric, log, trace, sự kiện hoặc phép kiểm tra tổng hợp. Một cảnh báo không tự chứng minh rằng toàn bộ dịch vụ đang gặp sự cố; nó cho biết một quy tắc đã thỏa điều kiện đã cấu hình.

Cần phân biệt:

- **Metric bất thường:** một số đo vượt khỏi dải thường thấy, ví dụ CPU tăng hoặc số kết nối đang dùng cao.
- **Cảnh báo (alert):** hệ thống đánh giá điều kiện đã vượt ngưỡng hoặc vi phạm quy tắc trong thời gian xác định.
- **Sự cố (incident):** một tình huống thực tế ảnh hưởng tới dịch vụ, người dùng, dữ liệu hoặc hoạt động vận hành và cần được xử lý.
- **Thông báo (notification):** việc chuyển cảnh báo tới người hoặc kênh tiếp nhận, ví dụ on-call, ticket hoặc kênh vận hành.

CPU cao có thể là cảnh báo hữu ích nếu nó làm giảm capacity hoặc gây latency; nhưng CPU cao trong lúc tải tăng mà throughput, latency và error ratio vẫn đáp ứng mục tiêu có thể chưa cần đánh thức người trực. Ngược lại, CPU thấp không có nghĩa dịch vụ khỏe nếu request đang timeout vì database hoặc network.

Một cảnh báo có chất lượng cần trả lời được:

1. **Điều gì đang sai?** Chỉ rõ triệu chứng hoặc điều kiện bị vi phạm.
2. **Ai hoặc điều gì bị ảnh hưởng?** Dịch vụ, hành trình, tenant, vùng hay dependency nào?
3. **Mức độ khẩn cấp ra sao?** Có cần đánh thức người trực ngay hay chỉ cần theo dõi?
4. **Cần làm gì tiếp theo?** Có runbook, bước kiểm tra hoặc owner rõ ràng không?
5. **Bằng chứng ở đâu?** Có metric, log, trace hoặc liên kết tới dashboard để xác minh không?

Mục tiêu không phải tối đa số lượng cảnh báo. Mục tiêu là phát hiện vấn đề có ý nghĩa với độ trễ phù hợp và giúp người nhận quyết định đúng.

## 2. Nối cảnh báo với SLI, SLO và hành trình người dùng

**SLI (Service Level Indicator)** là chỉ số đo chất lượng dịch vụ. **SLO (Service Level Objective)** là mục tiêu đặt cho SLI trong phạm vi và cửa sổ đo xác định. Cảnh báo nên phản ánh việc dịch vụ đang hoặc có nguy cơ không đáp ứng mục tiêu, thay vì chỉ dựa vào một metric hạ tầng rời rạc.

Ví dụ với hành trình đặt hàng:

- SLI request: tỷ lệ request tạo đơn hợp lệ hoàn thành đúng.
- SLI task: tỷ lệ tác vụ xác nhận thanh toán hoàn tất trong deadline.
- SLI journey: tỷ lệ người mua nhận được xác nhận đơn trong thời hạn.
- SLO: mục tiêu tỷ lệ thành công hoặc latency trong cửa sổ đã thống nhất.

Nếu API trả HTTP 202 nhưng task thanh toán bị kẹt, cảnh báo chỉ theo dõi tỷ lệ 2xx có thể không phát hiện tác động. Cần có tín hiệu ở cấp task hoặc journey để xác định công việc đã thực sự hoàn tất chưa.

### Chọn tín hiệu theo tác động

| Tín hiệu | Có thể chỉ ra điều gì | Câu hỏi cần xác minh |
|---|---|---|
| Request error ratio | API không hoàn thành yêu cầu hợp lệ | Lỗi có ảnh hưởng người dùng hay chỉ là input không hợp lệ? |
| p95/p99 latency | Một phần request chậm | Percentile và số mẫu có đủ tin cậy không? |
| Journey success ratio | Người dùng không đạt mục tiêu | Kết quả cuối đã được ghi nhận đúng chưa? |
| Task completion/age | Công việc nền không hoàn tất đúng hạn | Task còn pending hay đã thất bại? |
| Queue backlog | Tốc độ xử lý không theo kịp đầu vào | Queue depth hay tuổi message mới là tín hiệu quan trọng? |
| Dependency timeout | Phụ thuộc chậm hoặc không khả dụng | Có triệu chứng ở hành trình gọi dependency không? |
| Replication lag | Dữ liệu có thể chưa đủ mới | Độ trễ có vượt giới hạn nghiệp vụ không? |
| Data invariant violation | Dữ liệu hoặc tác dụng nghiệp vụ sai | Sai lệch đã được xác minh hay chỉ là tín hiệu nghi ngờ? |

Không phải mọi SLI đều cần một cảnh báo riêng. Có thể kết hợp nhiều tín hiệu để tạo cảnh báo có ý nghĩa hơn. Ví dụ, CPU cao cùng p99 latency tăng và success ratio giảm là bằng chứng mạnh hơn CPU cao đơn lẻ.

### Cảnh báo theo triệu chứng và theo nguyên nhân

- **Symptom-based alert:** phát hiện điều người dùng hoặc nghiệp vụ đang trải nghiệm, như tỷ lệ journey thất bại tăng.
- **Cause-oriented alert:** phát hiện nguyên nhân kỹ thuật tiềm tàng, như database connection pool gần cạn hoặc một dependency timeout.

Cảnh báo theo triệu chứng thường phù hợp để đánh thức người trực vì nó gắn với tác động. Cảnh báo theo nguyên nhân giúp chẩn đoán sớm và có thể được gửi tới nhóm sở hữu thành phần. Cần liên kết hai loại để người nhận biết tác động và nơi điều tra, tránh tạo nhiều thông báo riêng cho cùng một sự cố.

## 3. Các thuộc tính cần kiểm tra của một cảnh báo

Một quy tắc cảnh báo không chỉ gồm metric và ngưỡng. Cần kiểm tra toàn bộ thuộc tính sau:

| Thuộc tính | Nội dung cần xác định |
|---|---|
| Tên và mô tả | Nêu triệu chứng, dịch vụ và điều kiện bị vi phạm |
| Nguồn tín hiệu | Metric, log, trace, event hoặc synthetic check nào được dùng |
| Phạm vi | Service, endpoint, region, tenant hoặc dependency |
| Điều kiện kích hoạt | Biểu thức, ngưỡng và cách xử lý mẫu số |
| Evaluation interval | Tần suất hệ thống đánh giá quy tắc |
| Pending/for duration | Điều kiện phải kéo dài bao lâu trước khi chuyển firing |
| Severity | Mức độ ảnh hưởng và thời gian phản ứng mong đợi |
| Owner/route | Nhóm hoặc người chịu trách nhiệm |
| Runbook | Các bước xác minh và xử lý ban đầu |
| Dashboard/evidence | Nguồn metric, log và trace liên quan |
| Grouping/dedup | Cách gom nhiều sự kiện cùng nguyên nhân |
| Recovery/resolution | Điều kiện cảnh báo trở về resolved |
| No-data behavior | Cách xử lý khi tín hiệu bị mất hoặc không có mẫu |
| Maintenance/silence | Quy tắc tạm ngừng thông báo có kiểm soát |

Một cảnh báo firing nhưng không có owner hoặc không chỉ ra hành động tiếp theo thường tạo thêm công việc mà không giúp xử lý sự cố. Ngược lại, một cảnh báo có nội dung rõ, severity đúng và runbook phù hợp có thể rút ngắn thời gian phát hiện và chẩn đoán.

### Severity cần dựa trên tác động

Có thể phân loại theo mức ảnh hưởng:

- **Critical:** chức năng trọng yếu bị gián đoạn trên diện rộng, dữ liệu có nguy cơ mất/sai hoặc SLO đang bị vi phạm nghiêm trọng; cần đánh thức người trực.
- **High:** một hành trình quan trọng suy giảm đáng kể hoặc ngân sách lỗi bị tiêu thụ nhanh; cần phản ứng sớm theo quy trình.
- **Warning:** có dấu hiệu bất thường nhưng chưa có bằng chứng tác động lớn; cần theo dõi hoặc tạo công việc.
- **Info:** sự kiện cung cấp ngữ cảnh, không yêu cầu hành động khẩn cấp.

Tên severity cụ thể tùy tổ chức. Điều quan trọng là phải có tiêu chí, owner và thời gian phản ứng tương ứng. Không nên gán Critical cho mọi cảnh báo chỉ để bảo đảm chúng được chú ý.

## 4. Xác định ngưỡng và thời gian kích hoạt hợp lý

Ngưỡng cảnh báo cần được chọn từ SLO, baseline, phân phối metric và mức độ ảnh hưởng. Một ngưỡng quá nhạy gây false positive; ngưỡng quá rộng hoặc yêu cầu kéo dài quá lâu gây false negative hoặc phát hiện muộn.

### Ngưỡng tĩnh và ngưỡng động

- **Ngưỡng tĩnh:** một giá trị cố định, ví dụ queue age vượt 60 giây.
- **Ngưỡng động:** so sánh với baseline, mùa vụ hoặc mô hình hành vi theo thời gian.
- **Ngưỡng theo SLO:** phát hiện tỷ lệ lỗi hoặc tốc độ tiêu thụ error budget vượt giới hạn.
- **Ngưỡng kết hợp:** cần đồng thời thỏa nhiều điều kiện, ví dụ latency tăng và success ratio giảm.

Ngưỡng tĩnh dễ hiểu và dễ kiểm thử nhưng có thể không phù hợp khi tải biến động theo giờ. Ngưỡng động có thể thích ứng nhưng phụ thuộc chất lượng baseline và dễ bị lệch nếu dữ liệu huấn luyện chứa cả sự cố kéo dài. Cần kiểm tra cả hai loại với workload bình thường và bất thường.

### Pending duration và evaluation interval

Một quy tắc có thể được đánh giá mỗi 30 giây và chỉ firing nếu điều kiện tồn tại liên tục trong 2 phút. Điều này giúp bỏ qua spike ngắn, nhưng cũng làm tăng thời gian phát hiện.

Thời gian phát hiện tổng thể có thể gồm:

\[
T_{\text{detect}} =
T_{\text{data}} + T_{\text{evaluation}} + T_{\text{pending}} + T_{\text{routing}}
\]

Trong đó:

- \(T_{\text{data}}\): thời gian metric/event xuất hiện trong hệ thống quan sát.
- \(T_{\text{evaluation}}\): độ trễ chờ tới lần đánh giá quy tắc.
- \(T_{\text{pending}}\): thời gian điều kiện phải duy trì.
- \(T_{\text{routing}}\): thời gian chuyển notification tới người nhận.

Đây là cách phân rã để phân tích, không phải công thức đảm bảo mọi hệ thống có cùng hành vi. Cần đo các mốc thực tế từ lúc sự cố bắt đầu tới lúc người trực nhận được thông báo.

### Chọn ngưỡng theo rủi ro

Ví dụ minh họa:

- p99 latency vượt 2 giây trong 3 phút và success ratio giảm dưới mục tiêu: cảnh báo High.
- Queue age của tác vụ thanh toán vượt deadline nghiệp vụ: cảnh báo High hoặc Critical tùy tác động.
- CPU trên 85% trong 10 phút nhưng SLI vẫn đạt: có thể là Warning để theo dõi capacity.
- Có giao dịch đã xác nhận nhưng vi phạm invariant dữ liệu: cần cảnh báo theo quy trình dữ liệu, không chờ đủ một cửa sổ dài nếu tác động nghiêm trọng.

Các ngưỡng phải được xác nhận với owner dịch vụ. Không dùng các con số ví dụ làm mặc định cho production.

## 5. Kiểm tra độ chính xác: false positive và false negative

Hai lỗi chất lượng quan trọng của cảnh báo là báo sai và bỏ sót.

### False positive

False positive xảy ra khi cảnh báo kích hoạt nhưng điều kiện sự cố hoặc tác động mà cảnh báo mô tả không thực sự xảy ra.

Ví dụ:

- CPU tăng trong lúc batch được lên lịch nhưng latency và SLI vẫn bình thường.
- Một metric reset khi instance khởi động lại làm error rate bị tính sai.
- Một tenant có ít request khiến tỷ lệ lỗi dao động mạnh chỉ vì một request.
- Dashboard nhận dữ liệu trễ và cảnh báo vẫn firing sau khi dịch vụ đã phục hồi.
- Một nhánh tùy chọn timeout nhưng cảnh báo lại coi toàn bộ journey thất bại.

Tác động: người trực mất thời gian điều tra, alert fatigue tăng và cảnh báo quan trọng có thể bị bỏ qua.

### False negative

False negative xảy ra khi sự cố thật tồn tại nhưng cảnh báo không kích hoạt, kích hoạt quá muộn hoặc gửi sai người.

Ví dụ:

- API trả 2xx nhưng task nền không hoàn tất.
- Một nhóm tenant bị ảnh hưởng nhưng metric tổng hợp toàn hệ thống che khuất lỗi.
- Error ratio thấp vì traffic nhỏ, trong khi mọi giao dịch trọng yếu đều thất bại.
- Telemetry pipeline bị mất dữ liệu và hệ thống coi “không có mẫu” là “không có lỗi”.
- Queue age tăng nhưng cảnh báo chỉ theo dõi queue depth.
- Alert route sai team hoặc notification bị lỗi nên không ai nhận.

Tác động: sự cố kéo dài, người dùng bị ảnh hưởng lâu hơn và SLO bị tiêu thụ mà không có phản ứng kịp thời.

### Bảng đánh giá

| Thực tế | Cảnh báo | Kết quả |
|---|---|---|
| Có sự cố | Có kích hoạt đúng | True positive |
| Không có sự cố | Không kích hoạt | True negative |
| Không có sự cố | Có kích hoạt | False positive |
| Có sự cố | Không kích hoạt hoặc quá muộn | False negative |

Không thể đánh giá false positive/negative chỉ từ số lượng alert. Cần có ground truth: thời điểm fault được tạo, hành trình kiểm thử có thất bại không, dữ liệu có sai lệch không và người vận hành xác nhận tác động ra sao.

## 6. Kiểm tra toàn bộ đường đi từ tín hiệu tới người nhận

Cảnh báo có thể được định nghĩa đúng nhưng vẫn không đến được người xử lý. Vì vậy, phải kiểm tra pipeline end-to-end:

~~~text
Sự cố / điều kiện bất thường
          |
          v
Metric, log, trace hoặc event
          |
          v
Collection và ingestion
          |
          v
Evaluation rule
          |
          v
Alert state: pending / firing
          |
          v
Grouping, dedup, inhibition
          |
          v
Routing theo severity và owner
          |
          v
Notification channel
          |
          v
Người trực nhận và xác nhận
          |
          v
Điều tra / xử lý / resolved
~~~

Các điểm cần kiểm tra:

1. Sự cố tạo ra tín hiệu đúng ở nguồn.
2. Collector hoặc agent thu thập tín hiệu đầy đủ.
3. Pipeline ingestion không drop hoặc làm trễ dữ liệu quá mức.
4. Rule đánh giá đúng metric, nhãn và cửa sổ.
5. Trạng thái pending/firing/resolved chuyển đúng.
6. Grouping và dedup không gộp nhầm sự cố độc lập.
7. Inhibition không chặn cảnh báo quan trọng.
8. Routing chọn đúng team, severity và kênh.
9. Notification được gửi, nhận và xác nhận.
10. Runbook và liên kết bằng chứng có thể truy cập.

Nếu alert firing trong dashboard nhưng notification không tới on-call, bài kiểm thử chưa đạt mục tiêu cảnh báo end-to-end. Nếu notification tới đúng người nhưng không có dữ liệu đủ để xác định service hoặc vùng bị ảnh hưởng, chất lượng cảnh báo vẫn chưa đạt.

## 7. Grouping, deduplication, inhibition và flapping

Một sự cố có thể tạo ra hàng trăm alert từ nhiều instance hoặc dependency. Hệ thống cần gom các tín hiệu liên quan mà không che giấu vấn đề độc lập.

### Grouping

Grouping gom nhiều alert có cùng đặc tính, ví dụ cùng service, region hoặc incident. Cần kiểm tra:

- Các instance cùng một sự cố có được gom hợp lý không?
- Hai tenant hoặc hai vùng có sự cố độc lập có bị gom thành một alert không?
- Thông tin chi tiết từng instance có còn truy cập được không?
- Grouping key có quá rộng hoặc quá chi tiết không?

### Deduplication

Deduplication tránh gửi lặp thông báo cho cùng một alert trong một khoảng thời gian. Cần xác minh:

- Alert cùng fingerprint được cập nhật thay vì tạo thông báo mới liên tục.
- Một sự cố mới có fingerprint khác vẫn được gửi.
- Thay đổi severity hoặc phạm vi ảnh hưởng được thông báo đúng.
- Thông tin cập nhật không bị mất do dedup quá rộng.

### Inhibition

Inhibition tạm ngăn một cảnh báo cấp thấp khi một cảnh báo nguyên nhân hoặc cấp cao hơn đã firing. Ví dụ, nếu toàn bộ region mất kết nối, có thể không cần gửi hàng trăm cảnh báo instance không thể truy cập.

Kiểm thử cần xác minh:

- Alert cấp cao thực sự tồn tại trước khi chặn alert phụ.
- Khi alert cấp cao resolved, cảnh báo còn tồn tại được hiển thị lại nếu điều kiện vẫn đúng.
- Không chặn một triệu chứng độc lập chỉ vì cùng nhãn service.
- Không làm mất cảnh báo dữ liệu hoặc bảo mật có ý nghĩa riêng.

### Flapping

Flapping xảy ra khi điều kiện liên tục vượt rồi lại xuống ngưỡng, làm alert chuyển pending/firing/resolved liên tục. Có thể dùng hysteresis, pending duration hoặc ngưỡng vào/ra khác nhau để giảm dao động.

Tuy nhiên, không nên làm mượt quá mức khiến cảnh báo đến muộn. Kiểm thử bằng chuỗi tín hiệu dao động quanh ngưỡng và đo số lần chuyển trạng thái, độ trễ phát hiện cùng thời điểm resolved.

## 8. Kiểm tra cảnh báo khi mất telemetry hoặc dữ liệu đo không đầy đủ

Không có dữ liệu không đồng nghĩa không có sự cố. Một exporter dừng, collector mất kết nối, scrape bị lỗi hoặc log pipeline bị nghẽn có thể làm dashboard trông yên tĩnh trong khi hệ thống không còn được quan sát.

Cần phân biệt:

- **Giá trị bằng 0:** nguồn đo có dữ liệu và kết quả thực sự bằng không.
- **No data:** không có mẫu trong cửa sổ.
- **Stale data:** dữ liệu cuối cùng quá cũ.
- **Collection failure:** collector hoặc exporter không lấy được dữ liệu.
- **Pipeline delay:** dữ liệu có nhưng đến muộn.
- **Partial telemetry:** chỉ một số instance hoặc vùng được quan sát.

Một quy tắc như “không có lỗi trong 5 phút” không được coi là đạt nếu metric nguồn đã ngừng cập nhật. Nên có cảnh báo về telemetry health hoặc freshness riêng cho các tín hiệu trọng yếu.

### Kịch bản cần thử

- Dừng exporter nhưng giữ service hoạt động.
- Chặn đường collector tới một instance.
- Làm trễ ingestion.
- Làm mất log nhưng metric vẫn còn.
- Mất metric của một region.
- Gửi counter reset hoặc timestamp lệch.
- Giảm sampling trace trong khi fault chỉ ảnh hưởng một nhóm request.

Đạt khi pipeline phát hiện được khoảng trống quan sát, cảnh báo không diễn giải no-data thành success và báo cáo cho biết phạm vi nào không còn đủ bằng chứng.

## 9. Thiết kế kịch bản kiểm thử cảnh báo theo loại sự cố

Một kịch bản nên nêu giả thuyết, điều kiện trước, cách tạo fault, tín hiệu dự kiến, thời gian phát hiện, notification và tiêu chí resolved.

### Kịch bản A: dependency fail-slow

**Giả thuyết:** khi database hoặc dịch vụ thanh toán chậm, cảnh báo phát hiện tác động lên hành trình trước khi người dùng bị ảnh hưởng kéo dài.

- Ghi baseline của dependency latency, API p99, error ratio và journey success.
- Thêm latency có kiểm soát cho một tỷ lệ request.
- Theo dõi thời điểm dependency metric vượt ngưỡng.
- Xác minh cảnh báo triệu chứng có kích hoạt khi SLI bị ảnh hưởng.
- Kiểm tra notification tới đúng owner và runbook.
- Gỡ fault, xác minh alert resolved sau khi tín hiệu phục hồi.

**Bằng chứng:** fault marker, latency histogram, journey event, alert state timeline và notification receipt.

### Kịch bản B: quá tải và queue backlog

**Giả thuyết:** cảnh báo phát hiện backlog và deadline task bị đe dọa trước khi tác vụ quá hạn trên diện rộng.

- Tăng enqueue rate vượt completion rate có kiểm soát.
- Theo dõi queue depth, queue age, worker saturation và task completion.
- Xác minh cảnh báo không chỉ dựa vào số message mà còn xét tuổi và deadline.
- Giảm tải, theo dõi backlog drain.
- Xác minh cảnh báo không resolved chỉ vì enqueue rate giảm nếu task cũ vẫn còn quá hạn.

**Bằng chứng:** enqueue/completion rate, queue age, task ID, alert timeline và kết quả xử lý.

### Kịch bản C: fail-stop và failover

**Giả thuyết:** khi một instance hoặc node dừng, cảnh báo phát hiện mất capacity, chuyển đúng owner và kết thúc sau khi dịch vụ phục hồi.

- Dừng một instance trong phạm vi thử.
- Xác minh alert về instance và alert tác động dịch vụ có quan hệ phù hợp.
- Kiểm tra grouping không gửi thông báo lặp cho cùng sự cố.
- Thực hiện failover hoặc khởi động instance thay thế theo kịch bản.
- Kiểm tra alert resolved sau khi health, SLI và hành trình nghiệp vụ đáp ứng tiêu chí.

**Bằng chứng:** instance event, health status, traffic distribution, service SLI và notification receipt.

### Kịch bản D: dữ liệu sai nhưng response thành công

**Giả thuyết:** cảnh báo phản ánh vi phạm bất biến dữ liệu dù API vẫn trả mã thành công.

- Tạo dữ liệu kiểm thử vi phạm một invariant đã định nghĩa.
- Xác minh validation hoặc reconciliation phát hiện sai lệch.
- Kiểm tra cảnh báo có nêu loại dữ liệu, phạm vi và nguồn bằng chứng.
- Xác nhận dữ liệu bị cách ly hoặc chuyển sang quy trình xử lý phù hợp.
- Khôi phục dữ liệu thử và kiểm tra alert resolved theo điều kiện rõ ràng.

**Bằng chứng:** record ID thử, invariant check, audit log, reconciliation result và alert state.

### Kịch bản E: telemetry bị mất

**Giả thuyết:** hệ thống phân biệt được “không có lỗi” với “không có dữ liệu quan sát”.

- Dừng exporter hoặc làm gián đoạn collection trong môi trường thử.
- Giữ workload nghiệp vụ hoạt động.
- Xác minh cảnh báo telemetry freshness/collection failure phát ra.
- Kiểm tra cảnh báo dịch vụ không tự resolved chỉ vì metric không còn mẫu.
- Khôi phục collector và xác minh dữ liệu mới được thu thập.

**Bằng chứng:** collector log, scrape status, timestamp mẫu cuối, alert state và notification.

## 10. Đánh giá thời gian phát hiện và chất lượng phản ứng

Cảnh báo đúng nhưng đến quá muộn vẫn có thể không đáp ứng yêu cầu. Nên đo các mốc:

- **T0:** sự cố hoặc fault bắt đầu.
- **T1:** tín hiệu đầu tiên xuất hiện ở nguồn.
- **T2:** dữ liệu được ingest và có thể truy vấn.
- **T3:** rule chuyển sang pending.
- **T4:** alert chuyển firing.
- **T5:** notification được gửi.
- **T6:** người trực nhận và xác nhận.
- **T7:** bắt đầu hành động xử lý.
- **T8:** dịch vụ phục hồi theo tiêu chí nghiệp vụ.
- **T9:** alert resolved và incident được đóng theo quy trình.

Từ các mốc có thể đo:

\[
MTTD = T_4 - T_0
\]

MTTD (Mean Time To Detect) là thời gian từ lúc sự cố bắt đầu tới khi hệ thống phát hiện theo định nghĩa đã chọn. Có thể đo thêm notification delay \(T_5 - T_4\), acknowledgement delay \(T_6 - T_5\) và thời gian tới phục hồi \(T_8 - T_0\).

Phải định nghĩa chính xác mốc nào dùng cho báo cáo. Có tổ chức coi phát hiện là lúc alert firing; tổ chức khác coi là lúc người trực nhận notification. Không nên so sánh MTTD giữa các nhóm nếu cách định nghĩa khác nhau.

### Cảnh báo phải đến trước khi tác động vượt giới hạn

Một cảnh báo có thể kích hoạt sau khi SLO đã bị vi phạm. Điều này vẫn có giá trị cho incident response, nhưng có thể chưa đủ cho cảnh báo dự báo hoặc cảnh báo sớm.

Ví dụ, queue age tăng dần có thể cho thấy task sẽ quá deadline trong vài phút. Nếu cảnh báo chỉ phát ra sau khi task đã quá hạn, nhóm cần xem xét thêm tín hiệu tốc độ tăng backlog hoặc ước lượng thời gian drain. Cảnh báo sớm phải được kiểm tra bằng workload có xu hướng tăng và điều kiện phục hồi, tránh chỉ tạo dự báo quá nhạy.

## 11. Kiểm tra routing, ownership và runbook

Cảnh báo phải tới đúng người có khả năng xử lý. Routing sai có thể làm chậm phản ứng dù rule chính xác.

Cần kiểm tra:

- Service/region/team label có đúng không?
- Severity có chọn đúng kênh và lịch on-call không?
- Owner hiện tại có còn chịu trách nhiệm cho dependency đó không?
- Kênh notification có nhận được thông báo thử không?
- Escalation có hoạt động nếu không có acknowledgement?
- Runbook có truy cập được trong lúc hệ thống đang suy giảm không?
- Runbook có nêu cách xác minh triệu chứng và bước giảm thiểu an toàn không?
- Liên kết dashboard có giữ đúng filter theo service, region và alert fingerprint không?

Không đưa secret hoặc thông tin nhạy cảm vào payload cảnh báo. Thông tin nên đủ để điều tra ban đầu nhưng không làm lộ dữ liệu người dùng.

### Nội dung tối thiểu của notification

Một notification hữu ích thường có:

- Tên cảnh báo và trạng thái firing/resolved.
- Severity và thời điểm bắt đầu.
- Service, môi trường, region hoặc thành phần bị ảnh hưởng.
- Triệu chứng và ngưỡng hiện tại.
- SLI/SLO liên quan nếu có.
- Link dashboard, log/trace query và runbook.
- Alert fingerprint hoặc incident correlation ID.

Thông báo không nên chứa quá nhiều metric không liên quan. Người nhận cần thấy tác động, phạm vi và bước đầu tiên để xác minh.

## 12. Kiểm tra điều kiện resolved và vòng đời cảnh báo

Một cảnh báo không chỉ cần kích hoạt đúng mà còn phải kết thúc đúng. Alert có thể tiếp tục firing sau phục hồi do cửa sổ tổng hợp dài, dữ liệu stale hoặc rule không xử lý no-data đúng cách.

Cần xác định:

- Điều kiện nào làm alert chuyển resolved?
- Có cần tín hiệu tốt liên tiếp trong một số cửa sổ không?
- Khi dữ liệu biến mất, trạng thái là resolved, no-data hay unknown?
- Nếu sự cố quay lại ngay sau khi resolved, alert được tạo lại hay cập nhật cùng incident?
- Notification resolved có gửi cho cùng nhóm đã nhận firing không?
- Có lưu lịch sử chuyển trạng thái và thời lượng firing không?

Không nên resolved chỉ vì metric không còn được thu thập. Nếu nguồn dữ liệu bị mất, trạng thái đúng có thể là unknown hoặc telemetry failure.

### Hysteresis và recovery threshold

Có thể dùng ngưỡng kích hoạt và ngưỡng phục hồi khác nhau để tránh alert flapping. Ví dụ, cảnh báo mở khi queue age vượt 60 giây nhưng chỉ resolved khi queue age xuống dưới 30 giây trong một khoảng thời gian đủ dài.

Ngưỡng và thời gian phục hồi cần phù hợp với hành vi nghiệp vụ. Nếu đặt quá cao, cảnh báo sẽ kéo dài dù tác động đã hết; nếu đặt quá thấp, nó có thể resolved sớm trong khi backlog hoặc task quá hạn vẫn còn.

### Xác minh trạng thái sau phục hồi

Đối với cảnh báo liên quan tới dịch vụ, nên kết hợp:

- Metric trở lại ngưỡng.
- Tỷ lệ request/task/journey đáp ứng SLI.
- Backlog và task age đã được xử lý.
- Dữ liệu được đối soát.
- Dependency và instance hoạt động đúng.
- Telemetry đang cập nhật mới.

Một alert CPU có thể resolved khi CPU giảm, nhưng incident nghiệp vụ chưa chắc đã kết thúc. Cần phân biệt trạng thái của từng cảnh báo với trạng thái incident tổng thể.

## 13. Quản lý alert fatigue và cảnh báo không hành động được

Alert fatigue xảy ra khi người trực nhận quá nhiều cảnh báo ít giá trị, lặp lại hoặc không yêu cầu hành động. Hậu quả là cảnh báo quan trọng dễ bị bỏ qua.

Dấu hiệu:

- Nhiều alert cùng mô tả một sự cố.
- Alert firing thường xuyên nhưng không có hành động.
- Severity quá cao so với tác động.
- Alert tự resolved rồi firing liên tục.
- Alert không có owner hoặc runbook.
- Người trực thường xuyên silence một quy tắc vì nhiễu.
- Notification được gửi tới nhiều nhóm không liên quan.

Cách cải thiện:

1. Ưu tiên cảnh báo theo tác động người dùng và SLO.
2. Gộp tín hiệu có cùng nguyên nhân nhưng vẫn giữ chi tiết từng thành phần.
3. Phân biệt alert cần đánh thức người trực với alert chỉ cần tạo ticket.
4. Loại bỏ quy tắc trùng lặp hoặc không có hành động.
5. Điều chỉnh threshold, pending duration và hysteresis dựa trên dữ liệu.
6. Theo dõi tỷ lệ false positive, acknowledgement và hành động sau alert.
7. Đánh giá định kỳ cảnh báo đã không kích hoạt hoặc không còn owner.

Silence và maintenance window cần có phạm vi, owner, lý do và thời hạn. Không dùng silence dài hạn để che giấu một cảnh báo chưa được sửa. Khi hết maintenance window, xác minh các quy tắc được bật lại và dữ liệu quan sát hoạt động.

## 14. Thiết kế bộ kiểm thử cảnh báo có thể lặp lại

Một test case cho alert nên có cấu trúc rõ:

~~~text
ID: OBS-ALERT-01
Mục tiêu: Xác minh alert phát hiện journey đặt hàng suy giảm.
Tiền điều kiện:
  - Metric pipeline hoạt động.
  - Workload và baseline đã được ghi nhận.
  - Alert rule, route và runbook đã được cấu hình.
Fault:
  - Tạo lỗi có kiểm soát ở dependency thanh toán.
Tín hiệu dự kiến:
  - Dependency latency/timeout tăng.
  - Journey success ratio giảm.
Kỳ vọng:
  - Alert pending rồi firing trong giới hạn phát hiện.
  - Severity và owner đúng.
  - Notification đến đúng kênh.
  - Dashboard và runbook truy cập được.
Recovery:
  - Gỡ fault và xác minh SLI phục hồi.
  - Alert resolved theo điều kiện đã định.
Bằng chứng:
  - Fault marker, metric, alert timeline, notification receipt.
~~~

### Ma trận kiểm thử

| Trường hợp | Trạng thái thực tế | Kỳ vọng alert | Mục tiêu đánh giá |
|---|---|---|---|
| Tải bình thường | SLI đạt, không có fault | Không firing | False positive |
| Spike ngắn | Có dao động nhưng không ảnh hưởng SLO | Không đánh thức hoặc chỉ warning theo thiết kế | Pending/hysteresis |
| Dependency fail-slow | Latency và journey suy giảm | Alert đúng thời điểm | Detection delay |
| Dependency fail-stop | Request/task thất bại | Alert và route đúng | Coverage và severity |
| Queue tăng | Task age tiến gần deadline | Alert sớm theo rủi ro | Tính hữu ích dự báo |
| Dữ liệu sai | Invariant bị vi phạm | Alert dữ liệu | False negative ở API 2xx |
| Telemetry mất | Không còn mẫu mới | Alert observability | No-data handling |
| Fault đã gỡ | SLI và dữ liệu phục hồi | Alert resolved | Recovery logic |
| Sự cố lặp lại | Điều kiện firing lại | Grouping/dedup đúng | Flapping và duplicate |
| Hai sự cố độc lập | Hai service/vùng cùng lỗi riêng | Hai alert/incident phù hợp | Grouping không che giấu |

Không chỉ chạy các trường hợp có alert. Phải chạy cả trường hợp bình thường và biến động không đáng kể để kiểm tra cảnh báo có quá nhạy hay không.

## 15. Thu thập bằng chứng và tiêu chí đạt/rớt

Một kết luận về chất lượng cảnh báo phải có thể truy nguyên từ sự cố thử nghiệm tới notification thực tế.

### Bằng chứng cần lưu

- Experiment ID, fault ID và thời gian bắt đầu/kết thúc.
- Baseline và workload.
- Metric, log, trace hoặc event dùng làm ground truth.
- Phiên bản alert rule và cấu hình routing.
- Alert state transition: inactive, pending, firing, resolved hoặc trạng thái tương đương.
- Timestamp từng bước collection, evaluation và notification.
- Severity, owner, grouping key và fingerprint.
- Bằng chứng notification được gửi và nhận.
- Acknowledgement hoặc hành động xử lý nếu phạm vi thử có bao gồm.
- Kết quả phục hồi và lý do resolved.
- Các false positive, false negative hoặc khoảng trống telemetry.

### Tiêu chí đạt mẫu

Một kịch bản có thể đạt khi:

1. Tín hiệu nguồn phản ánh đúng sự kiện được tạo.
2. Quy tắc cảnh báo phân loại đúng điều kiện và phạm vi.
3. Thời gian từ fault tới firing nằm trong giới hạn đã định.
4. Severity, owner và routing đúng.
5. Notification đến được kênh và người nhận dự kiến.
6. Cảnh báo có đủ ngữ cảnh, dashboard và runbook.
7. Grouping/dedup không che giấu sự cố độc lập hoặc tạo thông báo lặp không cần thiết.
8. Mất telemetry được phân biệt với trạng thái khỏe mạnh.
9. Alert chỉ resolved khi điều kiện phục hồi đã được xác minh.
10. Các trường hợp bình thường không tạo false positive vượt mức chấp nhận.

Nếu alert firing đúng nhưng notification không tới người trực, kiểm thử end-to-end chưa đạt. Nếu notification đến đúng người nhưng cảnh báo không có bằng chứng hoặc owner, chất lượng cũng chưa đạt. Báo cáo nên ghi từng tiêu chí thay vì chỉ một kết quả PASS tổng quát.

## 16. Những sai lầm thường gặp

**Chỉ cảnh báo CPU hoặc memory cao.** Metric tài nguyên không luôn phản ánh tác động người dùng. Liên kết chúng với SLI, latency và saturation.

**Chỉ dựa vào HTTP status.** API có thể trả 2xx trong khi task hoặc journey thất bại. Theo dõi kết quả cuối.

**Đặt ngưỡng mà không xét mẫu số.** Một lỗi trong 5 request tạo tỷ lệ 20%, nhưng một lỗi trong 100.000 request có ý nghĩa khác. Xem cả số mẫu, mức tác động và loại giao dịch.

**Coi no-data là zero.** Mất telemetry có thể che giấu sự cố. Có quy tắc freshness và collection health riêng.

**Pending duration quá dài.** Alert có thể phát hiện sau khi SLO đã bị vi phạm nghiêm trọng. Đo detection delay theo kịch bản.

**Grouping quá rộng.** Hai sự cố độc lập có thể bị gộp và mất owner hoặc phạm vi riêng. Kiểm tra grouping key với nhiều vùng/tenant.

**Dedup che giấu cập nhật quan trọng.** Severity hoặc phạm vi ảnh hưởng có thể thay đổi nhưng notification không được gửi. Kiểm thử cập nhật alert đang firing.

**Resolved khi metric biến mất.** Dữ liệu không còn không chứng minh dịch vụ đã phục hồi. Phân biệt resolved và unknown/no-data.

**Không kiểm tra routing và acknowledgement.** Dashboard firing không đảm bảo người trực nhận được thông báo. Kiểm tra toàn bộ pipeline.

**Không có runbook hoặc owner.** Cảnh báo không có hành động tiếp theo làm tăng thời gian xử lý. Gắn trách nhiệm và hướng dẫn cụ thể.

**Chỉ kiểm thử khi có fault.** Không kiểm tra trạng thái bình thường sẽ không phát hiện false positive và flapping.

## 17. Checklist kiểm tra cảnh báo

- [ ] Cảnh báo gắn với tác động nghiệp vụ hoặc SLI/SLO có ý nghĩa.
- [ ] Phân biệt tín hiệu bất thường, alert và incident.
- [ ] Nguồn metric/log/trace/event và phạm vi được xác định.
- [ ] Ngưỡng, evaluation interval và pending duration được giải thích.
- [ ] Có tiêu chí severity, owner, routing và runbook.
- [ ] Kiểm tra false positive và false negative bằng ground truth.
- [ ] Kiểm tra grouping, deduplication, inhibition và flapping.
- [ ] No-data, stale data và collection failure được phân biệt.
- [ ] Notification tới đúng kênh và có đủ ngữ cảnh.
- [ ] Alert resolved dựa trên bằng chứng phục hồi.
- [ ] Detection delay và notification delay được đo.
- [ ] Có kịch bản bình thường, lỗi phụ thuộc, quá tải, fail-stop, dữ liệu sai và mất telemetry.
- [ ] Bằng chứng bao gồm fault marker, alert timeline, notification và SLI.
- [ ] Cảnh báo không hành động được được xem xét loại bỏ hoặc điều chỉnh.
- [ ] Silence/maintenance có owner, lý do và thời hạn.

Kiểm tra cảnh báo có phản ánh đúng sự cố đang xảy ra giúp nhóm xác nhận toàn bộ chuỗi từ tín hiệu tới người xử lý. Khi cảnh báo gắn với tác động, được đo thời gian phát hiện, phân biệt no-data với trạng thái khỏe mạnh và chỉ resolved sau khi phục hồi được xác minh, hệ thống quan sát trở thành bằng chứng hữu ích cho vận hành và kiểm thử độ tin cậy.
