# Xác định điểm bắt đầu đo ảnh hưởng và kết thúc phục hồi

Một thử nghiệm độ tin cậy cần xác định chính xác khi nào tác động bắt đầu và khi nào hệ thống thực sự phục hồi. Thời điểm bắt đầu tạo fault, thời điểm hệ thống phát hiện fault, thời điểm người dùng chịu ảnh hưởng và thời điểm bỏ fault là những mốc khác nhau. Nếu gộp chúng thành một khoảng thời gian duy nhất, nhóm có thể tính sai mức ảnh hưởng, đánh giá thấp thời gian gián đoạn hoặc kết luận phục hồi quá sớm.

Ví dụ, một thử nghiệm làm dịch vụ thanh toán phản hồi chậm bắt đầu lúc 10:00. Checkout có thể chưa bị ảnh hưởng ngay vì còn connection pool và timeout dự phòng. Đến 10:02, request đầu tiên vượt ngưỡng SLI; lúc 10:03, cảnh báo được kích hoạt; 10:05, nhóm giảm tải; 10:07, fault được gỡ. Tuy nhiên, queue có thể còn backlog đến 10:12 và một số giao dịch cần đối soát đến 10:15. Nếu chỉ dùng thời điểm gỡ fault làm điểm kết thúc, báo cáo sẽ bỏ qua thời gian hệ thống cần để trở lại trạng thái nghiệp vụ bình thường.

Trong kiểm thử độ tin cậy, cần phân biệt **cửa sổ thử nghiệm**, **khoảng thời gian chịu ảnh hưởng** và **khoảng thời gian phục hồi**. Bài học này hướng dẫn cách đặt mốc thời gian, xác định tiêu chí bắt đầu/kết thúc, đo thời gian phát hiện và khôi phục, kiểm tra dữ liệu sau sự cố, và lưu timeline đủ rõ để tái hiện kết quả.

## 1. Phân biệt các mốc thời gian

Một kịch bản có thể có nhiều mốc độc lập:

| Mốc | Ký hiệu gợi ý | Ý nghĩa |
|---|---|---|
| Bắt đầu thu baseline | T0 | Bắt đầu ghi dữ liệu nền trước khi tạo fault |
| Bắt đầu tạo fault | T_fault | Fault injection thực sự được áp dụng |
| Tác động đầu tiên | T_impact | Sự kiện đầu tiên vi phạm tiêu chí chất lượng ở ranh giới đo |
| Phát hiện | T_detect | Hệ thống cảnh báo hoặc người vận hành nhận biết vấn đề |
| Bắt đầu giảm thiểu | T_mitigate | Bắt đầu hành động hạn chế ảnh hưởng |
| Kết thúc fault | T_fault_end | Fault injection được gỡ hoặc nguồn lỗi đã ngừng |
| Chức năng phục hồi | T_service | Chức năng cốt lõi trở lại mức chất lượng đã định nghĩa |
| Backlog được xử lý hết | T_backlog | Công việc tồn đọng đã được xử lý trong giới hạn |
| Dữ liệu được xác minh | T_data | Đối soát và bất biến dữ liệu đạt tiêu chí |
| Kết thúc phục hồi | T_recovery | Tất cả điều kiện phục hồi của thử nghiệm đã đạt |
| Kết thúc cửa sổ hậu kiểm | T_end | Kết thúc thu thập dữ liệu và quan sát ổn định sau thử nghiệm |

Không phải kịch bản nào cũng cần tất cả các mốc. Tuy nhiên, cần lưu ít nhất thời điểm tạo fault, tác động đầu tiên, phát hiện, gỡ fault, phục hồi chức năng và kết thúc hậu kiểm. Với hệ thống bất đồng bộ hoặc có dữ liệu quan trọng, cần thêm mốc backlog và xác minh dữ liệu.

~~~mermaid
flowchart LR
    A[T0: Baseline] --> B[T_fault: Tạo fault]
    B --> C[T_impact: Tác động đầu tiên]
    C --> D[T_detect: Phát hiện]
    D --> E[T_mitigate: Giảm thiểu]
    E --> F[T_fault_end: Gỡ fault]
    F --> G[T_service: Chức năng phục hồi]
    G --> H[T_backlog: Xử lý hết tồn đọng]
    H --> I[T_data: Đối soát dữ liệu]
    I --> J[T_recovery: Hoàn tất phục hồi]
    J --> K[T_end: Hậu kiểm]
~~~

Thứ tự thực tế có thể khác. Chẳng hạn, nhóm có thể giảm thiểu bằng cách chuyển sang dependency dự phòng trước khi gỡ fault ở nguồn chính. Một phần backlog có thể được xử lý trước khi toàn bộ traffic trở lại. Hãy ghi mốc theo sự kiện thực tế, không ép mọi thử nghiệm theo một trình tự giả định.

## 2. Xác định cửa sổ thử nghiệm

Cửa sổ thử nghiệm là khoảng thời gian thu thập dữ liệu để đánh giá một giả thuyết. Nó thường dài hơn khoảng thời gian tạo fault vì cần có dữ liệu nền trước thử nghiệm và dữ liệu hậu kiểm sau khi fault kết thúc.

Một cấu trúc thường dùng:

1. **Baseline:** hệ thống chạy ở điều kiện bình thường để xác định SLI, tải và tài nguyên nền.
2. **Fault injection:** áp dụng fault đã định nghĩa và ghi nhận cường độ, phạm vi, thời lượng.
3. **Impact:** quan sát tác động ở ranh giới người dùng và thành phần liên quan.
4. **Mitigation:** ghi nhận hành động giảm thiểu và sự thay đổi của SLI.
5. **Recovery:** bỏ fault, chuyển dự phòng hoặc khôi phục chức năng.
6. **Stabilization:** quan sát đủ lâu để xác nhận hệ thống không tái suy giảm.
7. **Post-check:** đối soát dữ liệu, backlog, trạng thái phụ thuộc và cấu hình thử nghiệm.

Ví dụ một thử nghiệm kéo dài 30 phút có thể dùng 5 phút baseline, 5 phút tạo fault, 5 phút giảm thiểu và phục hồi, 10 phút xử lý backlog và 5 phút hậu kiểm. Các khoảng này chỉ minh họa; thời lượng thực tế phải dựa trên thời gian phản ứng của hệ thống, tốc độ xử lý backlog và yêu cầu nghiệp vụ.

Không kết thúc cửa sổ ngay khi fault injection dừng. Nếu hệ thống có queue, cache, replica hoặc worker, tác động có thể tiếp tục sau đó. Cũng không nên kéo dài cửa sổ một cách tùy tiện đến khi mọi chỉ số trông đẹp; tiêu chí kết thúc phải được đặt trước.

## 3. Xác định thời điểm bắt đầu đo ảnh hưởng

Thời điểm bắt đầu đo ảnh hưởng là mốc đầu tiên mà điều kiện chất lượng đã định nghĩa bị vi phạm tại ranh giới đo. Mốc này không nhất thiết trùng với thời điểm tạo fault hoặc thời điểm cảnh báo được kích hoạt.

### 3.1. Đo ở ranh giới người dùng

Nếu giả thuyết liên quan đến khả năng hoàn tất nghiệp vụ, hãy dùng tín hiệu phản ánh kết quả của người dùng. Ví dụ:

- Request hợp lệ đầu tiên timeout.
- Giao dịch đầu tiên vượt ngưỡng latency đã công bố.
- Đơn hàng đầu tiên không được tạo đúng trạng thái.
- Người dùng đầu tiên không thể hoàn tất thao tác cốt lõi.
- Sự kiện đầu tiên vượt thời hạn xử lý đã cam kết.

Một health check nội bộ chuyển sang đỏ có thể xảy ra trước khi người dùng bị ảnh hưởng. Ngược lại, một endpoint health check vẫn xanh dù giao dịch thực tế đã lỗi. Vì vậy, health check là tín hiệu chẩn đoán, không tự động là điểm bắt đầu impact.

### 3.2. Đo theo SLI

Với SLI dạng request, cần xác định sự kiện xấu đầu tiên theo định nghĩa SLI. Nếu SLI chỉ được tính theo cửa sổ một phút, không nên giả vờ biết chính xác mili giây đầu tiên của vi phạm từ một giá trị tổng hợp theo phút. Hãy lưu timestamp của từng sự kiện hoặc ghi rõ độ phân giải thời gian của phép đo.

Với SLI dạng tỷ lệ, một lỗi đơn lẻ không nhất thiết có nghĩa SLO đã vi phạm. Có thể dùng hai mốc riêng:

- **Impact onset:** sự kiện đầu tiên cho thấy người dùng đã bị ảnh hưởng.
- **SLO breach:** thời điểm chỉ số tổng hợp vượt ngưỡng vi phạm theo quy tắc đã công bố.

Hai mốc này trả lời hai câu hỏi khác nhau. Impact onset cho biết sự cố bắt đầu ảnh hưởng người dùng; SLO breach cho biết mục tiêu dịch vụ đã bị vượt ngưỡng trong cửa sổ đo.

### 3.3. Chọn tín hiệu có thể tái hiện

Để xác định T_impact, nên kết hợp:

- Event hoặc transaction ID duy nhất.
- Timestamp tại client hoặc gateway và timestamp xử lý ở service.
- Kết quả nghiệp vụ cuối cùng.
- Trace xuyên các dependency.
- Metric SLI ở cùng ranh giới.

Nếu nhiều nguồn telemetry có độ trễ khác nhau, dùng event time của sự kiện nghiệp vụ theo quy tắc đã chọn. Không lấy thời điểm log đến collector làm thời điểm impact nếu pipeline có thể trì hoãn log.

## 4. Phân biệt tác động đầu tiên, phát hiện và bắt đầu giảm thiểu

Ba mốc này thường bị nhầm lẫn:

- **T_impact:** người dùng hoặc nghiệp vụ bắt đầu chịu ảnh hưởng.
- **T_detect:** hệ thống cảnh báo hoặc người vận hành phát hiện vấn đề.
- **T_mitigate:** hành động giảm thiểu bắt đầu có hiệu lực.

Từ đó có thể tính:

\[
\text{Thời gian phát hiện} = T_{detect} - T_{impact}
\]

\[
\text{Thời gian bắt đầu giảm thiểu} = T_{mitigate} - T_{detect}
\]

Ví dụ, nếu giao dịch đầu tiên lỗi lúc 10:02, cảnh báo đến lúc 10:03 và nhóm bắt đầu chuyển traffic lúc 10:05, thời gian phát hiện là 1 phút và thời gian từ phát hiện đến giảm thiểu là 2 phút.

Nếu chỉ tính từ lúc alert đến lúc phục hồi, báo cáo sẽ bỏ qua thời gian người dùng đã bị ảnh hưởng trước khi hệ thống phát hiện. Ngược lại, nếu lấy lúc fault được tạo làm T_impact dù chưa có request nào bị ảnh hưởng, thời gian impact có thể bị tính dài hơn thực tế. Có thể báo cáo thêm thời gian từ T_fault đến T_impact để đánh giá độ trễ trước khi fault tạo tác động.

## 5. Xác định thời điểm kết thúc phục hồi

Thời điểm kết thúc phục hồi không phải lúc fault được gỡ, tiến trình khởi động lại hoặc health check chuyển xanh. Đó là thời điểm tất cả điều kiện phục hồi đã định nghĩa được thỏa mãn.

Tùy loại thử nghiệm, điều kiện có thể gồm:

- Chức năng cốt lõi hoàn tất giao dịch theo SLI/SLO.
- Tỷ lệ lỗi và latency trở lại vùng mục tiêu.
- Dependency đã ổn định và cơ chế dự phòng hoạt động đúng.
- Queue backlog được xử lý hoặc nằm dưới giới hạn tuổi và số lượng.
- Cache và replica đã hội tụ trong stale limit.
- Các transaction chưa rõ kết quả đã được xác minh.
- Không còn side effect trùng, bản ghi thiếu hoặc bất biến bị vi phạm.
- Tài nguyên như thread pool, connection pool, CPU và bộ nhớ trở lại vùng ổn định.
- Cấu hình fault injection và các giới hạn thử nghiệm tạm thời đã được gỡ.

Nên tách ba khái niệm:

| Mốc | Ý nghĩa | Dùng để đánh giá |
|---|---|---|
| Fault removed | Ngừng tạo lỗi hoặc nguồn lỗi đã được xử lý | Thời điểm kết thúc thao tác gây lỗi |
| Service restored | Chức năng người dùng trở lại tiêu chí chất lượng | Thời gian gián đoạn dịch vụ |
| Recovery complete | Chức năng, backlog, dữ liệu và trạng thái đều đạt điều kiện hậu kiểm | Thời gian phục hồi toàn diện |

Nếu nghiệp vụ có tác vụ bất đồng bộ, T_service có thể sớm hơn T_backlog. Nếu dữ liệu cần đối soát thủ công, T_data có thể là mốc cuối. Hãy ghi rõ mốc nào được dùng cho RTO hoặc tiêu chí phục hồi của bài thử.

## 6. Đặt tiêu chí phục hồi trước khi chạy thử

Một tiêu chí như “hệ thống hoạt động bình thường trở lại” quá mơ hồ. Cần biến nó thành điều kiện định lượng hoặc kiểm chứng được.

| Thuộc tính | Tiêu chí phục hồi ví dụ |
|---|---|
| Tỷ lệ thành công | Tối thiểu 99,9% giao dịch hợp lệ trong các cửa sổ quan sát liên tiếp |
| Latency | p95 không vượt ngưỡng đã chọn trong khoảng ổn định |
| Queue | Tuổi message cũ nhất dưới thời hạn và backlog dưới giới hạn |
| Cache | Dữ liệu không vượt stale limit và version không lùi |
| Database | Primary/replica ở trạng thái đúng; giao dịch đã xác nhận còn tồn tại |
| Tính toàn vẹn | Không còn bản ghi thiếu/trùng chưa giải thích |
| Tài nguyên | Pool, CPU và bộ nhớ trở lại vùng vận hành đã định nghĩa |
| Quan sát | Metrics, logs và traces hoạt động đầy đủ trở lại |

Đối với SLI có lưu lượng thấp, một khoảng ngắn không có lỗi chưa đủ để kết luận phục hồi. Có thể dùng một khoảng thời gian ổn định tối thiểu, một số lượng giao dịch thử tối thiểu hoặc synthetic probe có kiểm soát. Cách chọn cần được công bố trước.

### 6.1. Cửa sổ ổn định liên tiếp

Một mẫu đơn giản là yêu cầu chỉ số đạt điều kiện trong nhiều cửa sổ liên tiếp. Ví dụ, p95 và tỷ lệ thành công phải đạt ngưỡng trong 5 cửa sổ một phút liên tiếp, đồng thời không có lỗi dữ liệu mới. Khoảng này chỉ là ví dụ; hệ thống có chu kỳ tải dài hoặc xử lý batch cần thời gian quan sát phù hợp hơn.

Hysteresis giúp tránh đánh dấu phục hồi rồi lại suy giảm liên tục khi metric dao động quanh ngưỡng. Có thể dùng ngưỡng phục hồi nghiêm ngặt hơn hoặc yêu cầu thời gian ổn định trước khi chuyển trạng thái về healthy.

### 6.2. Điều kiện dữ liệu

Với dữ liệu bất đồng bộ, cần kiểm tra cả trạng thái cuối và thời gian hội tụ. Một projection có thể cập nhật chậm nhưng vẫn nằm trong giới hạn eventual consistency. Nếu quá thời hạn đó, phục hồi chưa hoàn tất dù API đã hoạt động.

Với transaction chưa rõ kết quả, cần tra cứu bằng transaction ID hoặc idempotency key. Không kết thúc phục hồi chỉ vì client đã nhận được một response mới; phải đối soát những giao dịch phát sinh trong khoảng lỗi.

## 7. Đo thời gian phục hồi và liên hệ với RTO/RPO

RTO và RPO là mục tiêu phục hồi được đặt ra cho dịch vụ hoặc dữ liệu:

- **RTO (Recovery Time Objective):** khoảng thời gian tối đa cho phép để khôi phục chức năng theo phạm vi đã định.
- **RPO (Recovery Point Objective):** khoảng lùi dữ liệu tối đa có thể chấp nhận sau khôi phục.

Một phép đo thời gian phục hồi có thể được tính:

\[
\text{Recovery duration} = T_{service} - T_{impact}
\]

hoặc, nếu mục tiêu yêu cầu phục hồi toàn diện:

\[
\text{Full recovery duration} = T_{recovery} - T_{impact}
\]

Hai công thức có ý nghĩa khác nhau. Báo cáo cần nêu rõ RTO đang kết thúc ở thời điểm chức năng cốt lõi phục hồi hay khi toàn bộ backlog và đối soát hoàn tất. Không thay đổi mốc kết thúc sau khi đã thấy kết quả.

Để đo RPO, ghi lại các giao dịch hoặc sự kiện đã được xác nhận trước sự cố, sau đó xác định điểm dữ liệu mới nhất còn tồn tại và nhất quán sau khôi phục. Không chỉ dựa vào thời điểm backup gần nhất; cần đối chiếu transaction ID, sequence hoặc commit timestamp.

Ví dụ: hệ thống đặt RTO 30 phút và RPO 5 phút. Nếu impact bắt đầu 10:02 và chức năng phục hồi lúc 10:20, thời gian phục hồi chức năng là 18 phút. Nếu phục hồi toàn diện chỉ hoàn tất lúc 10:35 do backlog và đối soát, full recovery duration là 33 phút. Kết quả đạt RTO 30 phút nếu RTO chỉ áp dụng cho chức năng cốt lõi; không đạt nếu cam kết bao gồm toàn bộ phục hồi nghiệp vụ đến T_recovery. Phạm vi RTO phải được xác định trước khi thử nghiệm.

## 8. Xác định mốc trong các loại kiến trúc khác nhau

### 8.1. API đồng bộ

Với API đồng bộ, impact thường bắt đầu khi request hợp lệ đầu tiên timeout, trả lỗi ngoài hợp đồng hoặc vượt ngưỡng latency. Service restored khi request thử nghiệm trở lại đạt tiêu chí đã đặt trong cửa sổ ổn định.

Hãy đo cả phía client và server. Client có thể timeout trong khi server vẫn xử lý; server có thể commit xong nhưng response bị mất. Dùng correlation ID để nối hai phía và kiểm tra trạng thái transaction trước khi kết luận.

### 8.2. Hệ thống queue và worker

Với queue, impact có thể bắt đầu khi tuổi message cũ nhất vượt SLA xử lý hoặc khi một message quan trọng không được xử lý đúng hạn. Việc producer vẫn nhận message không chứng minh nghiệp vụ hoàn tất.

Service restored có thể là lúc consumer tiếp tục xử lý message mới; recovery complete có thể cần chờ backlog cũ được xả, dead-letter được phân loại và dữ liệu được đối soát. Nên ghi riêng thời điểm consumer hoạt động lại và thời điểm queue đạt tuổi/backlog mục tiêu.

### 8.3. Cache và read replica

Impact có thể bắt đầu khi dữ liệu trả về vượt stale limit hoặc thao tác cần dữ liệu mới nhận giá trị cũ. Việc cache server hoạt động lại chưa đủ. Cần kiểm tra invalidation, version, replica lag và thời gian dữ liệu hội tụ.

Service restored khi đường đọc tuân thủ hợp đồng độ mới. Nếu có dữ liệu được phép stale trong một khoảng, ghi nhận mốc bắt đầu và kết thúc của khoảng vượt giới hạn.

### 8.4. Database failover

Impact có thể bắt đầu từ request ghi/đọc đầu tiên bị ảnh hưởng hoặc từ thời điểm giao dịch cốt lõi không thể hoàn tất. Ghi các mốc phát hiện primary lỗi, bắt đầu bầu chọn, primary mới sẵn sàng, ghi được xác nhận trở lại và dữ liệu được đối soát.

Không kết thúc RTO ở thời điểm node mới nhận vai trò primary nếu ứng dụng chưa thể ghi an toàn hoặc replica chưa đáp ứng yêu cầu. Cần kiểm tra split-brain, giao dịch commit không rõ và dữ liệu nằm trong RPO.

## 9. Đồng bộ thời gian và độ phân giải phép đo

Timeline chỉ đáng tin cậy khi timestamp từ các nguồn có thể so sánh. Trước thử nghiệm, cần:

- Đồng bộ đồng hồ máy chủ bằng cơ chế thời gian được tổ chức sử dụng.
- Lưu timestamp theo UTC; hiển thị múi giờ địa phương khi báo cáo nếu cần.
- Ghi rõ event time, ingestion time và processing time.
- Ghi độ lệch đồng hồ hoặc sai số ước tính giữa các nguồn.
- Dùng timestamp đơn điệu (monotonic clock) cho đo duration trong cùng tiến trình nếu phù hợp.
- Tránh dùng timestamp do client không tin cậy cung cấp làm nguồn duy nhất.

Độ phân giải của metric phải đủ nhỏ so với thời gian cần đo. Nếu fault kéo dài 20 giây nhưng dashboard chỉ tổng hợp mỗi 5 phút, không thể xác định chính xác impact onset và recovery onset từ dashboard đó. Hãy lưu event hoặc histogram ở độ phân giải phù hợp, đồng thời ghi rõ sai số đo.

Nếu hai mốc được lấy từ hai máy có clock skew, duration tính bằng phép trừ timestamp có thể sai. Khi cần đo thời gian xuyên hệ thống, ưu tiên trace có đồng bộ thời gian hoặc mốc được ghi bởi cùng một nguồn điều phối đáng tin cậy.

## 10. Thiết kế timeline và nhật ký sự kiện

Mỗi thử nghiệm nên có một nhật ký sự kiện với mã thử nghiệm duy nhất. Có thể dùng cấu trúc:

| Trường | Nội dung |
|---|---|
| experiment_id | Mã duy nhất của lần thử |
| event_name | baseline_started, fault_applied, first_impact, alert_fired, mitigation_started, fault_removed, service_restored, backlog_cleared, data_verified, recovery_complete |
| event_time | Thời điểm sự kiện xảy ra theo UTC |
| observed_at | Thời điểm hệ thống đo ghi nhận |
| source | Thành phần hoặc công cụ tạo mốc |
| correlation_id | Request, transaction hoặc trace liên quan |
| scope | Dịch vụ, vùng, tenant hoặc nhóm request |
| evidence_ref | Liên kết đến metric, log, trace hoặc báo cáo đối soát |
| notes | Giải thích hoặc sai số thời gian đã biết |

Ví dụ timeline:

| Thời điểm | Sự kiện | Bằng chứng |
|---|---|---|
| 09:55:00 | Baseline bắt đầu | SLI và tài nguyên ổn định |
| 10:00:00 | Fault được áp dụng | Nhật ký công cụ thử nghiệm |
| 10:01:12 | Giao dịch đầu tiên vượt ngưỡng | Transaction ID và trace |
| 10:02:00 | Cảnh báo được kích hoạt | Alert event |
| 10:04:30 | Bắt đầu giảm tải | Nhật ký thao tác và traffic |
| 10:06:00 | Fault được gỡ | Nhật ký công cụ thử nghiệm |
| 10:08:00 | SLI đầu cuối đạt ngưỡng | Metrics và giao dịch thử |
| 10:11:00 | Backlog dưới giới hạn | Queue metrics |
| 10:13:00 | Đối soát dữ liệu hoàn tất | Báo cáo transaction |
| 10:15:00 | Phục hồi hoàn tất | Checklist hậu kiểm |

Các thời điểm trên chỉ minh họa cách ghi. Trong thử nghiệm thật, mỗi mốc cần lấy từ nguồn bằng chứng thực tế. Không điền thời gian ước lượng như thể đó là timestamp đã đo.

## 11. Cách phân tích khoảng thời gian chịu ảnh hưởng

Sau khi có timeline, xác định khoảng impact theo ranh giới đã chọn:

\[
\text{Impact duration} = T_{service} - T_{impact}
\]

Nếu cần đo khoảng người dùng bị ảnh hưởng đến khi bắt đầu giảm thiểu:

\[
\text{Unmitigated impact} = T_{mitigate} - T_{impact}
\]

Nếu cần đo thời gian hệ thống phục hồi hoàn toàn:

\[
\text{Full recovery duration} = T_{recovery} - T_{impact}
\]

Ngoài duration, nên đo mức độ ảnh hưởng:

- Số request hoặc giao dịch đủ điều kiện bị ảnh hưởng.
- Tỷ lệ sự kiện xấu trong từng giai đoạn.
- Số người dùng, tenant hoặc khu vực bị ảnh hưởng.
- Mức suy giảm latency và throughput.
- Số transaction có trạng thái chưa xác định.
- Số message tồn đọng, tuổi lớn nhất và số dead-letter.
- Số bản ghi thiếu, trùng hoặc sai trạng thái.

Đối với SLI dạng tỷ lệ, hãy tính theo tổng số sự kiện tốt chia tổng số sự kiện đủ điều kiện trong từng giai đoạn. Không lấy trung bình không trọng số của các tỷ lệ theo phút nếu lưu lượng thay đổi đáng kể.

Nên báo cáo cả tổng thể và các lát cắt quan trọng. Một tỷ lệ chung có thể vẫn cao dù một tenant hoặc vùng nhỏ bị ảnh hưởng nghiêm trọng. Lát cắt theo dependency, vùng, phiên bản hoặc loại giao dịch giúp xác định phạm vi impact.

## 12. Tránh kết luận phục hồi quá sớm

Các dấu hiệu sau không đủ để kết luận phục hồi:

- Fault injection đã dừng.
- Health check trả xanh một lần.
- Tiến trình hoặc node đã khởi động.
- Một request thử nghiệm thành công.
- Queue depth giảm nhưng message cũ vẫn bị kẹt.
- Database có primary mới nhưng giao dịch chưa đối soát.
- Cache trả dữ liệu nhưng version vẫn cũ.
- Dashboard không còn báo lỗi vì telemetry bị mất.

Để tránh kết luận sớm, cần kiểm tra nhiều lớp:

1. **Chức năng:** giao dịch cốt lõi thực hiện đúng theo hợp đồng.
2. **Chất lượng:** SLI đạt trong cửa sổ ổn định.
3. **Tồn đọng:** backlog và retry được xử lý theo giới hạn.
4. **Dữ liệu:** bản ghi, sự kiện và side effect được đối soát.
5. **Tài nguyên:** hệ thống không còn bão hòa hoặc tăng trưởng bất thường.
6. **Quan sát:** telemetry hoạt động và đủ dữ liệu để kết luận.
7. **Cấu hình:** không còn fault rule hoặc giới hạn thử nghiệm tạm thời.

Nếu một lớp chưa đạt, ghi rõ trạng thái là service restored nhưng recovery chưa complete, hoặc chưa đủ bằng chứng. Cách ghi này giúp nhóm không đánh đồng khả năng nhận request mới với khả năng hoàn tất mọi công việc cũ.

## 13. Ví dụ hoàn chỉnh: fault ở cổng thanh toán và phục hồi checkout

Giả sử checkout gọi cổng thanh toán đồng bộ. Thử nghiệm làm phản hồi của provider chậm vượt timeout, trong khi provider có thể đã xử lý giao dịch.

**Giả thuyết:** checkout phải phát hiện timeout, không tạo khoản thu trùng, giữ giao dịch ở trạng thái cần xác minh, rồi trở lại tỷ lệ hoàn tất mục tiêu sau khi provider phục hồi và giao dịch được đối soát.

**Mốc cần ghi:**

| Mốc | Sự kiện cần xác nhận |
|---|---|
| T0 | Baseline checkout và payment provider ổn định |
| T_fault | Độ trễ được áp dụng lên endpoint thử nghiệm |
| T_impact | Giao dịch đầu tiên vượt ngưỡng hoặc không xác định được trạng thái |
| T_detect | Alert hoặc người vận hành nhận biết |
| T_mitigate | Checkout chuyển sang trạng thái chờ xác minh hoặc giảm traffic |
| T_fault_end | Độ trễ thử nghiệm được gỡ |
| T_service | Giao dịch mới hoàn tất theo SLI |
| T_backlog | Giao dịch chờ tra cứu và retry được xử lý |
| T_data | Đối soát xác nhận không có khoản thu trùng hoặc giao dịch mất |
| T_recovery | Chức năng, backlog và dữ liệu đều đạt tiêu chí |

**Bằng chứng cần thu thập:**

- Transaction ID và idempotency key cho từng giao dịch.
- Timestamp gửi request, provider nhận, provider xử lý và response đến checkout.
- Timeout và retry count ở client.
- Trạng thái thanh toán tại provider và trạng thái đơn hàng trong database.
- SLI checkout trong baseline, impact, mitigation và recovery.
- Thời gian backlog được xử lý và số giao dịch còn pending.
- Báo cáo đối soát cuối cùng.

Nếu checkout bắt đầu hoàn tất giao dịch mới lúc 10:08 nhưng giao dịch pending cũ chỉ được đối soát lúc 10:15, có thể ghi T_service = 10:08 và T_recovery = 10:15 nếu tiêu chí phục hồi yêu cầu đối soát toàn bộ. Báo cáo phải trình bày cả hai mốc để người đọc hiểu chức năng đã trở lại trước khi công việc cũ được xử lý hết.

## 14. Mẫu tiêu chí bắt đầu và kết thúc

Trước mỗi thử nghiệm, hãy điền các trường sau:

| Trường | Câu hỏi cần chốt |
|---|---|
| Ranh giới đo | Người dùng, API, giao dịch, queue hay dữ liệu nào được đánh giá? |
| Baseline duration | Cần quan sát bao lâu để có đường nền đủ tin cậy? |
| Fault start | Nguồn nào xác nhận fault đã được áp dụng? |
| Impact start | Sự kiện hoặc điều kiện đầu tiên nào xác định người dùng bắt đầu bị ảnh hưởng? |
| Detection | Alert hoặc người vận hành nào ghi nhận phát hiện? |
| Mitigation | Hành động nào được xem là bắt đầu giảm thiểu? |
| Fault end | Nguồn nào xác nhận fault đã được gỡ? |
| Service restored | SLI/SLO và cửa sổ ổn định nào phải đạt? |
| Backlog complete | Queue age, depth và retry phải nằm trong giới hạn nào? |
| Data verified | Bất biến, transaction và đối soát nào phải đạt? |
| Recovery complete | Điều kiện nào đánh dấu kết thúc phục hồi toàn diện? |
| Post-check | Cần quan sát thêm bao lâu và kiểm tra cấu hình gì? |
| Clock accuracy | Nguồn timestamp, UTC và sai số đồng hồ là gì? |
| RTO/RPO | Mốc bắt đầu/kết thúc và cách kiểm tra dữ liệu được định nghĩa ra sao? |

Không để trống tiêu chí bắt đầu impact hoặc kết thúc recovery nếu đó là mục tiêu chính của thử nghiệm. Nếu chưa thể đo một mốc, hãy ghi rõ nguồn dữ liệu còn thiếu và giới hạn kết luận.

## 15. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Dùng T_fault làm T_impact | Tính cả thời gian chưa có ảnh hưởng người dùng | Đo sự kiện xấu đầu tiên ở ranh giới đã chọn |
| Dùng T_fault_end làm T_recovery | Bỏ qua backlog và dữ liệu chưa đối soát | Đặt tiêu chí phục hồi toàn diện |
| Dùng thời điểm alert làm impact start | Bỏ qua khoảng phát hiện trễ | Ghi riêng impact và detection |
| Chỉ kiểm tra health check | Có thể bỏ sót lỗi nghiệp vụ | Kiểm tra giao dịch đầu cuối |
| Chỉ dùng một request thành công | Kết luận dựa trên mẫu quá nhỏ | Dùng cửa sổ ổn định và số lượng sự kiện tối thiểu |
| Không đồng bộ đồng hồ | Duration và thứ tự sự kiện sai | Chuẩn hóa timestamp và ghi sai số |
| Gộp tất cả giai đoạn thành một SLI | Không thấy tác động và phục hồi ở từng giai đoạn | Báo cáo baseline, impact, mitigation, recovery riêng |
| Không kiểm tra dữ liệu | API hoạt động nhưng giao dịch vẫn mất hoặc trùng | Đối soát transaction, event và bất biến |
| Không ghi độ phân giải metric | Không thể xác định mốc chính xác | Lưu event timestamp và nêu giới hạn phép đo |
| Đổi tiêu chí kết thúc sau thử nghiệm | Kết quả không còn khách quan | Định nghĩa trước và phiên bản hóa tiêu chí |

## 16. Checklist trước khi công bố kết quả thử nghiệm

- [ ] Cửa sổ thử nghiệm bao gồm baseline, fault, impact, recovery và hậu kiểm.
- [ ] T_fault, T_impact, T_detect, T_mitigate và T_fault_end được phân biệt.
- [ ] Điểm bắt đầu impact dựa trên tín hiệu ở ranh giới đo đã công bố.
- [ ] T_service và T_recovery có định nghĩa riêng khi backlog hoặc đối soát còn tồn tại.
- [ ] Tiêu chí phục hồi định lượng được và được đặt trước khi thử nghiệm.
- [ ] Có cửa sổ ổn định hoặc số lượng giao dịch tối thiểu để tránh kết luận sớm.
- [ ] Timestamp dùng UTC hoặc có quy tắc múi giờ rõ ràng; sai số đồng hồ được xem xét.
- [ ] Độ phân giải metric đủ để xác định các mốc cần đo.
- [ ] SLI được phân tích riêng theo baseline, impact, mitigation và recovery.
- [ ] Backlog, cache, replica, transaction pending và dead-letter được kiểm tra.
- [ ] Dữ liệu sau sự cố được đối soát theo ID, version hoặc sequence.
- [ ] RTO/RPO dùng đúng mốc và được xác minh bằng dữ liệu thực tế.
- [ ] Timeline có nguồn bằng chứng, correlation ID và sai số đã biết.
- [ ] Cấu hình fault injection và giới hạn tạm thời đã được gỡ sau thử nghiệm.

Xác định đúng điểm bắt đầu đo ảnh hưởng và điểm kết thúc phục hồi giúp kết quả kiểm thử phản ánh đúng trải nghiệm người dùng và trạng thái nghiệp vụ. Fault được tạo không đồng nghĩa tác động bắt đầu; fault được gỡ không đồng nghĩa phục hồi hoàn tất. Một timeline đáng tin cậy phải tách impact, detection, mitigation, service restoration, backlog clearance và data verification, rồi dùng các mốc đã định nghĩa trước để đánh giá thời gian phục hồi, RTO/RPO và tính toàn vẹn dữ liệu.
