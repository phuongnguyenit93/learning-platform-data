# Tránh kết luận từ nhiễu, lưu lượng quá ít hoặc thay đổi tải

Sau một lần triển khai, dashboard có thể cho thấy latency tăng, tỷ lệ lỗi dao động hoặc conversion giảm. Những thay đổi này chưa chắc do phiên bản mới gây ra. Traffic có thể vừa bước vào giờ cao điểm, một chiến dịch marketing làm thay đổi cơ cấu người dùng, một dependency bên ngoài đang chậm hoặc số request trong nhóm canary quá ít khiến chỉ một vài lỗi làm tỷ lệ nhảy mạnh.

Quan sát thay đổi cần tách **tín hiệu do release tạo ra** khỏi **nhiễu tự nhiên và các yếu tố gây nhiễu**. Muốn làm được điều đó, phải so sánh đúng nhóm, đúng khoảng thời gian, đúng loại tải và đủ lượng dữ liệu. Một con số đơn lẻ hoặc một biểu đồ tổng hợp không đủ để kết luận candidate tốt hơn hay xấu hơn.

Bài học này tập trung vào cách đọc tín hiệu sau triển khai khi traffic thấp hoặc biến động: xây dựng baseline, kiểm tra mẫu số, phân tầng cohort, điều chỉnh theo tải, nhận diện sai lệch thống kê và đưa ra quyết định promote, hold hoặc stop dựa trên bằng chứng.

## 1. Phân biệt tín hiệu, nhiễu và yếu tố gây nhiễu

**Tín hiệu (signal)** là thay đổi có liên quan đến phiên bản hoặc cấu hình vừa phát hành. **Nhiễu (noise)** là biến động tự nhiên của hệ thống hoặc phép đo. **Yếu tố gây nhiễu (confounder)** là một thay đổi khác có thể giải thích mối liên hệ quan sát được giữa release và kết quả.

Ví dụ, sau khi mở canary, p95 latency tăng từ 180 ms lên 220 ms. Có ít nhất ba khả năng:

- Candidate thực sự xử lý chậm hơn.
- Traffic chuyển sang giờ cao điểm và tỷ lệ request đọc database tăng.
- Một dependency dùng chung bị chậm, ảnh hưởng cả candidate lẫn stable.

Nếu chỉ so sánh số liệu trước và sau release, chưa thể phân biệt ba trường hợp này. Cần xem nhóm stable trong cùng thời gian, phân tầng theo endpoint và loại request, đồng thời kiểm tra dependency và tải.

Các nguồn nhiễu thường gặp:

- Dao động traffic theo giờ, ngày trong tuần, mùa vụ hoặc chiến dịch.
- Thay đổi tỷ lệ request đọc/ghi, kích thước payload hoặc độ phức tạp giao dịch.
- Cache warm-up, cache eviction và background refresh.
- Autoscaling, node placement, CPU throttling hoặc noisy neighbor.
- Dependency bên ngoài, DNS, network và database.
- Sample nhỏ, sampling bias hoặc metric bị thiếu.
- Scrape interval, aggregation window và độ trễ ingest.
- Một số ít outlier kéo trung bình hoặc percentile thay đổi.
- Thay đổi đồng thời ở config, feature flag, schema hoặc routing.

Không nên gán nguyên nhân cho release chỉ vì biến động xảy ra sau release. Thứ tự thời gian là điều kiện cần để điều tra, không phải bằng chứng nhân quả.

## 2. Vì sao lưu lượng ít làm số liệu dao động mạnh?

Khi mẫu số nhỏ, một vài sự kiện có thể làm tỷ lệ thay đổi đáng kể. Giả sử nhóm canary có 20 request và 2 request lỗi, error rate là 10%. Nếu chỉ có thêm 10 request thành công, tỷ lệ giảm xuống khoảng 6,7% dù không có thay đổi code hay điều kiện vận hành nào.

Tỷ lệ cần được đọc cùng số đếm:

| Số request | Số lỗi | Error rate |
|---:|---:|---:|
| 20 | 2 | 10% |
| 100 | 2 | 2% |
| 1.000 | 2 | 0,2% |
| 10.000 | 20 | 0,2% |

Hai dòng cuối có cùng tỷ lệ nhưng số lỗi tuyệt đối khác nhau. Tỷ lệ cho biết mức độ thường xuyên; số đếm giúp hiểu quy mô tác động. Với lỗi nghiệp vụ nghiêm trọng, một lỗi được xác nhận vẫn có thể là hard stop dù tỷ lệ tổng thể rất thấp.

Khi traffic thấp, dashboard có thể hiển thị phần trăm tăng giảm rất lớn chỉ vì mẫu số thay đổi. Không so sánh phần trăm khi chưa xem số request, số người dùng đủ điều kiện hoặc số giao dịch thực tế.

Cần xác định rõ mẫu số của từng metric. Error rate có thể tính trên request, session, transaction hoặc operation; conversion có thể tính trên người dùng, phiên hoặc lượt bắt đầu workflow. Dùng mẫu số khác nhau giữa candidate và baseline sẽ tạo ra kết luận sai.

## 3. Đọc tỷ lệ cùng khoảng bất định

Một tỷ lệ 2% trên 50 request không có độ chắc chắn giống tỷ lệ 2% trên 50.000 request. Khi sample nhỏ, khoảng bất định rộng hơn và quan sát có thể thay đổi nhiều khi thêm dữ liệu.

Với một metric tỷ lệ, nên xem:

- Số thành công và số thất bại.
- Tổng mẫu đủ điều kiện.
- Tỷ lệ ước lượng.
- Khoảng tin cậy hoặc khoảng bất định phù hợp.
- Khác biệt giữa candidate và baseline.
- Mức thay đổi có ý nghĩa đối với người dùng hoặc nghiệp vụ.

Khoảng tin cậy không loại bỏ mọi sai lệch. Nó thường giả định mẫu được thu thập theo một mô hình nhất định; nếu cohort bị chọn lệch hoặc request không độc lập, khoảng tính toán có thể tạo cảm giác chắc chắn quá mức. Với dữ liệu theo user/tenant, nhiều request từ cùng một người dùng không nhất thiết là các mẫu độc lập.

Không nên đặt một ngưỡng phần trăm cứng mà bỏ qua sample size. Ví dụ, “conversion giảm 5%” có thể là tín hiệu đáng điều tra nhưng chưa đủ kết luận nếu chỉ có vài giao dịch. Ngược lại, một sai lệch nhỏ nhưng ổn định trên lượng giao dịch lớn có thể đáng quan tâm.

Với thay đổi có rủi ro cao, nhóm dữ liệu hoặc chủ sở hữu metric có thể cần xác định thiết kế thống kê, mức thay đổi tối thiểu cần phát hiện và cách tính khoảng bất định trước khi mở canary.

## 4. Xác định metric và mẫu số trước khi rollout

Mỗi metric phải có định nghĩa ổn định trước khi bắt đầu đo. Cần ghi rõ:

- Tên metric và đơn vị.
- Điều kiện đưa một sự kiện vào tử số.
- Điều kiện đưa một sự kiện vào mẫu số.
- Cách loại trừ request bị hủy, bot hoặc test traffic.
- Phạm vi version, cohort, endpoint và môi trường.
- Cửa sổ thời gian và cách tổng hợp.
- Nguồn dữ liệu và độ trễ cập nhật.
- Cách xử lý duplicate, retry và event đến trễ.

Ví dụ, conversion của checkout có thể được định nghĩa là số checkout hoàn tất chia cho số checkout bắt đầu đủ điều kiện trong cùng cohort và cùng cửa sổ. Không nên chia số đơn hoàn tất trong hôm nay cho số phiên bắt đầu hôm nay nếu nhiều phiên chỉ hoàn tất vào ngày sau.

Với latency, cần quyết định có tính request bị timeout vào phân phối hay không. Nếu chỉ đo các request thành công, candidate có nhiều timeout có thể trông nhanh hơn vì những request chậm nhất đã bị loại khỏi mẫu. Cần theo dõi latency và timeout/error song song.

Định nghĩa metric phải nhất quán giữa stable và canary. Nếu pipeline telemetry thay đổi cách gắn nhãn hoặc cách lấy mẫu cùng lúc với release, cần xác minh phép đo trước khi so sánh.

## 5. Xây dựng baseline có thể so sánh

Baseline là mốc dùng để đánh giá candidate. Một baseline tốt phản ánh điều kiện vận hành tương đương, không chỉ là một con số trung bình từ quá khứ.

Có thể sử dụng:

- **Concurrent control:** nhóm stable tiếp tục chạy trong cùng khoảng thời gian.
- **Historical baseline:** dữ liệu của các khoảng trước đó có cùng giờ, ngày hoặc điều kiện tải.
- **Pre-release baseline:** số liệu ngay trước triển khai, nếu không có biến động đặc biệt.
- **Matched cohort:** nhóm người dùng hoặc request có đặc tính gần giống nhau.
- **Service objective:** SLO hoặc ngưỡng nghiệp vụ được định nghĩa trước, dùng như guardrail bổ sung.

Concurrent control thường hữu ích vì candidate và stable chịu cùng biến động thời gian hoặc dependency. Tuy nhiên, cần bảo đảm nhóm có cơ cấu traffic đủ tương đồng và routing không tạo ra khác biệt có hệ thống.

Historical baseline có thể cần điều chỉnh theo mùa vụ, chiến dịch, ngày nghỉ, traffic mix và thay đổi capacity. Không so sánh giờ cao điểm của candidate với giờ thấp điểm của stable rồi kết luận từ chênh lệch thô.

Lưu lại baseline trước khi rollout. Nếu thay đổi baseline sau khi nhìn thấy kết quả để candidate dễ đạt, quyết định sẽ mất tính khách quan.

## 6. So sánh candidate và stable trong cùng thời gian

Khi có thể, duy trì một nhóm stable làm đối chứng trong lúc canary chạy. So sánh đồng thời giúp giảm ảnh hưởng của yếu tố bên ngoài tác động đến toàn dịch vụ.

Một cách đọc đơn giản:

| Nhóm | Cùng thời điểm | Ý nghĩa cần kiểm tra |
|---|---|---|
| Stable | Latency tăng cùng candidate | Có thể do tải hoặc dependency chung |
| Candidate | Latency tăng rõ hơn stable | Có thể có regression riêng của release |
| Stable | Error rate ổn định | Baseline trong cửa sổ hiện tại có thể đáng tin hơn |
| Candidate | Error rate tăng nhưng sample rất ít | Cần xem số lỗi, khoảng bất định và loại request |
| Cả hai | Queue lag tăng cùng lúc | Kiểm tra consumer capacity hoặc broker |
| Chỉ candidate | Lỗi tập trung ở một endpoint mới | Kiểm tra logic hoặc dependency của endpoint |

Không phải lúc nào cũng có thể tạo đối chứng hoàn hảo. Nếu candidate nhận traffic theo tenant hoặc region riêng, nhóm đó có thể khác stable về hành vi. Khi không thể cân bằng, ghi rõ giới hạn và phân tích các biến liên quan.

Nếu release ảnh hưởng đến dependency dùng chung hoặc database schema, stable có thể cũng chịu tác động gián tiếp. Khi đó, so sánh hai nhóm có thể đánh giá thấp tác động toàn hệ thống; cần thêm baseline lịch sử và kiểm tra ở lớp dependency.

## 7. Phân tầng traffic để tránh cơ cấu request che lấp kết quả

Traffic mix là tỷ lệ các loại request hoặc người dùng trong tổng traffic. Khi cơ cấu thay đổi, metric tổng hợp có thể thay đổi dù hiệu năng của từng nhóm không đổi.

Ví dụ, candidate nhận nhiều request báo cáo nặng hơn stable. Latency tổng thể của candidate cao hơn không nhất thiết do code chậm. Cần tách theo endpoint, operation type, payload size hoặc loại giao dịch.

Các chiều phân tầng hữu ích:

- Endpoint và HTTP method.
- Loại nghiệp vụ: đọc, ghi, thanh toán, tìm kiếm, báo cáo.
- Kích thước payload hoặc số bản ghi.
- Tenant, gói dịch vụ hoặc nhóm quyền.
- Region, zone, network path.
- Client version, thiết bị hoặc hệ điều hành.
- Cache hit/miss và trạng thái cache.
- Dependency/provider hoặc phương thức thanh toán.
- Synchronous request và background job.

Không phân tầng quá mức đến mức mỗi nhóm chỉ còn vài mẫu. Chọn các chiều có giả thuyết kỹ thuật hoặc nghiệp vụ rõ ràng. Khi cần nhiều chiều, dùng truy vấn phân tích có kiểm soát và đánh dấu nhóm chưa đủ mẫu.

Một hiện tượng tổng hợp có thể đảo chiều khi phân tầng theo nhóm; đây là dạng nghịch lý Simpson. Ví dụ, candidate có latency tổng thể cao hơn do nhận tỷ lệ request nặng lớn hơn, nhưng trong từng nhóm request tương đương lại nhanh hơn. Vì vậy, cần xem cả số liệu tổng và các phân tầng quan trọng.

## 8. Điều chỉnh theo tải và điều kiện hạ tầng

Tải hệ thống ảnh hưởng trực tiếp đến latency, error rate và resource utilization. So sánh candidate ở tải thấp với stable ở tải cao không cho biết chính xác tác động của release.

Cần ghi nhận điều kiện tải cùng metric:

- Request rate và concurrency.
- Tỷ lệ request đọc/ghi.
- Payload size và độ phức tạp truy vấn.
- CPU, memory, throttling và network.
- Connection pool, thread pool và worker concurrency.
- Database QPS, lock wait và replication lag.
- Queue depth, backlog age và consumer throughput.
- Autoscaling event, số replica và node placement.
- Cache hit ratio và cache warm-up state.

Có thể phân tích latency theo các dải tải hoặc so sánh ở những khoảng có request rate tương đương. Nếu candidate chỉ chậm khi concurrency vượt một ngưỡng, đây có thể là regression về capacity hoặc contention dù latency ở tải thấp không đổi.

Không chỉ chuẩn hóa theo CPU hoặc request count rồi xem như đã loại bỏ mọi khác biệt. Tải là một phần của hành vi hệ thống; nếu release làm tăng CPU cho mỗi request, đó chính là tác động cần đo. Hãy dùng các biến tải để giải thích điều kiện so sánh, đồng thời giữ lại các metric tài nguyên để phát hiện chi phí mới do candidate tạo ra.

## 9. Phân biệt thay đổi do tải chung và regression riêng của candidate

Một cách chẩn đoán là so sánh biến động của candidate với stable trong cùng cửa sổ:

- Nếu cả hai cùng xấu đi gần tương đương, điều tra tải hoặc dependency chung.
- Nếu candidate xấu đi nhiều hơn stable trong cùng loại request và điều kiện tải, nghi ngờ regression riêng.
- Nếu stable xấu đi sau khi candidate được mở rộng, kiểm tra tác động cạnh tranh tài nguyên hoặc thay đổi dữ liệu dùng chung.
- Nếu lỗi chỉ xuất hiện ở một region hoặc tenant, kiểm tra cấu hình, routing và cohort.
- Nếu metric tổng ổn nhưng một phân tầng quan trọng xấu đi, không để tổng hợp che khuất lỗi đó.

Có thể dùng chênh lệch thay đổi giữa hai nhóm (difference-in-differences) như một cách tư duy: so sánh mức thay đổi của candidate trước/sau với mức thay đổi của stable trong cùng khoảng. Phương pháp này chỉ hữu ích khi hai nhóm có xu hướng nền đủ tương đồng và không có một can thiệp khác chỉ tác động đến một nhóm.

Không cần áp dụng mô hình thống kê phức tạp cho mọi release. Nhưng với thay đổi lớn, traffic biến động mạnh hoặc metric nghiệp vụ quan trọng, phân tích có kiểm soát sẽ đáng tin hơn so sánh hai con số trung bình.

## 10. Cẩn trọng khi đọc trung bình và percentile

Average latency có thể bị kéo bởi một số request rất chậm; median có thể che khuất đuôi phân phối; p99 có thể dao động mạnh khi sample nhỏ.

Nên xem nhiều góc:

- **Count:** có bao nhiêu request được đo.
- **Median/p50:** trải nghiệm của điểm giữa.
- **p90/p95:** vùng request chậm hơn nhưng thường có đủ mẫu hơn p99.
- **p99:** đuôi phân phối, cần đủ dữ liệu để ước lượng ổn định.
- **Max:** hữu ích để tìm outlier nhưng không nên dùng đơn độc làm metric tổng quát.
- **Timeout/error count:** tránh việc request thất bại bị loại khỏi latency distribution.

Không nên lấy trung bình các p95 từ nhiều instance hoặc nhiều khoảng thời gian để suy ra p95 toàn hệ thống. Percentile không có tính cộng tuyến tính; cần tổng hợp histogram hoặc dữ liệu phù hợp theo phương pháp được công cụ hỗ trợ.

Với traffic thấp, p99 có thể gần như chỉ phản ánh một hoặc hai request. Hãy ghi sample count và chọn percentile phù hợp. Nếu dữ liệu không đủ để ước lượng đuôi phân phối, trạng thái đúng là chưa đủ bằng chứng.

## 11. Nhận diện outlier và dữ liệu bất thường

Outlier có thể là một sự kiện hợp lệ nhưng hiếm, hoặc lỗi đo lường. Không nên tự động xóa outlier chỉ vì nó làm metric xấu đi.

Hãy kiểm tra:

- Request có thực sự thuộc cohort và version đang phân tích không?
- Có retry hoặc duplicate event khiến cùng giao dịch được đếm nhiều lần không?
- Timestamp có sai do clock skew không?
- Có scrape gap, reset counter hoặc label cardinality change không?
- Request có bị client hủy hoặc timeout không?
- Có một tenant hoặc dependency riêng tạo ra outlier không?
- Outlier có phản ánh lỗi nghiêm trọng dù hiếm không?

Nếu loại bỏ dữ liệu, cần định nghĩa quy tắc trước, ghi lý do và giữ số liệu thô để truy vết. Không loại các điểm xấu chỉ để làm candidate đạt guardrail.

Với lỗi hiếm có tác động nghiêm trọng như charge trùng, mất dữ liệu hoặc truy cập trái phép, một trường hợp được xác minh có thể đủ để dừng rollout. Không dùng thống kê trung bình để làm giảm mức độ của một lỗi hard stop.

## 12. Quan sát tuần tự và tránh “nhìn dashboard đến khi pass”

Trong canary, đội ngũ thường xem metric liên tục. Nếu kiểm tra quá nhiều lần và dừng ngay khi một khoảng thời gian tình cờ cho kết quả tốt, xác suất kết luận sai có thể tăng. Đây là vấn đề của việc nhìn dữ liệu tuần tự mà không xác định trước quy tắc quyết định.

Một quy trình tốt cần đặt trước:

- Checkpoint hoặc khoảng đánh giá.
- Minimum duration và minimum sample.
- Guardrail tuyệt đối và chênh lệch so với baseline.
- Số lần vượt ngưỡng cần thiết đối với metric nhiễu.
- Hard stop không cần chờ checkpoint.
- Cách xử lý metric thiếu hoặc telemetry trễ.
- Điều kiện promote, hold, extend và stop.

Với metric có nhiễu cao, có thể yêu cầu ngưỡng bị vi phạm trong nhiều cửa sổ liên tiếp trước khi kích hoạt cảnh báo thông thường. Tuy nhiên, không áp dụng trì hoãn đó cho lỗi dữ liệu, bảo mật hoặc tác động tài chính nghiêm trọng.

Nếu dùng sequential testing hoặc phương pháp thống kê thích ứng, cần chọn phương pháp và điều kiện dừng phù hợp trước khi xem kết quả. Không tự ý thay đổi ngưỡng sau mỗi lần quan sát.

## 13. Xử lý canary có traffic quá ít

Một canary nhỏ giúp giới hạn blast radius nhưng có thể không tạo đủ dữ liệu để đánh giá. Khi đó, có một số lựa chọn:

- **Giữ tỷ lệ và kéo dài thời gian:** phù hợp khi rủi ro thấp và không có tín hiệu xấu.
- **Mở rộng cohort có kiểm soát:** chỉ khi guardrail hiện tại đạt và mức rủi ro cho phép; không tăng chỉ để làm đẹp sample count.
- **Chọn cohort đại diện hơn:** bổ sung tenant, endpoint hoặc loại giao dịch còn thiếu.
- **Dùng synthetic transaction:** kiểm tra hành trình được chọn trong môi trường hoặc tài khoản cô lập.
- **Replay dữ liệu đã bảo vệ:** kiểm tra logic với payload đại diện mà không tạo side effect thật.
- **Dùng staging/load test:** bổ sung bằng chứng hiệu năng hoặc compatibility trong điều kiện kiểm soát.
- **Giữ release ở trạng thái observing:** chưa promote khi chưa có đủ bằng chứng thực tế.

Synthetic traffic và replay không thay thế hoàn toàn traffic thật. Chúng không nhất thiết phản ánh hành vi người dùng, cache, network hoặc dependency production. Ghi rõ loại bằng chứng nào đến từ traffic thật, loại nào đến từ test có kiểm soát.

Không mở canary trên nhóm người dùng có rủi ro cao hoặc giao dịch giá trị lớn chỉ để tăng lượng mẫu. Cần chọn cohort dựa trên tính đại diện và khả năng giới hạn tác động.

## 14. Thiết kế guardrail cho dữ liệu nhiễu

Một guardrail tốt kết hợp ngưỡng tuyệt đối, mức chênh lệch tương đối, sample adequacy và mức độ nghiêm trọng.

Ví dụ cấu trúc:

| Thành phần | Câu hỏi |
|---|---|
| Metric | Đang đo error rate, latency, conversion hay duplicate? |
| Absolute threshold | Mức nào không được vượt theo SLO hoặc nghiệp vụ? |
| Relative threshold | Candidate được phép lệch bao nhiêu so với stable? |
| Sample minimum | Cần bao nhiêu request hoặc giao dịch? |
| Observation window | Đánh giá trên khoảng nào? |
| Segmentation | Có cohort/endpoint nào phải kiểm tra riêng? |
| Severity | Lỗi nào là hard stop ngay cả khi sample nhỏ? |
| Action | Promote, hold, extend, stop hay reconcile? |
| Owner | Ai xác nhận và chịu trách nhiệm? |

Ví dụ minh họa: error rate candidate không được vượt ngưỡng tuyệt đối của dịch vụ, đồng thời không được cao hơn stable quá mức chênh lệch đã định trong các cửa sổ đủ mẫu. Nếu sample chưa đủ, hold thay vì pass. Nếu có lỗi mất dữ liệu được xác nhận, hard stop ngay.

Không dùng cùng một ngưỡng cho mọi metric. Latency thường có nhiễu theo tải; lỗi phân quyền hoặc duplicate payment có mức độ nghiêm trọng khác và có thể cần phản ứng tức thì.

## 15. Kiểm tra chất lượng telemetry trước khi kết luận

Một dashboard có thể trông ổn vì telemetry bị thiếu hoặc nhãn version sai. Trước khi kết luận, kiểm tra chất lượng dữ liệu đo.

Các điểm cần xác minh:

- Tỷ lệ event/metric được thu thập có đầy đủ không?
- Label release ID, version, digest và cohort có đúng không?
- Có instance mới nào chưa xuất metric không?
- Counter có reset khi Pod restart không?
- Histogram bucket có giống nhau giữa candidate và stable không?
- Có sampling khác nhau giữa hai nhóm không?
- Log hoặc trace có bị drop khi tải cao không?
- Event đến trễ hoặc sai thứ tự có được xử lý không?
- Dashboard có đang tổng hợp cả traffic không thuộc release không?

Nếu telemetry degraded, không kết luận candidate an toàn chỉ vì không thấy lỗi. Có thể cần hold rollout, khôi phục nguồn đo hoặc dùng nguồn dữ liệu độc lập để xác minh.

Cần phân biệt “không có lỗi được quan sát” với “đã quan sát đầy đủ và không có lỗi”. Đây là hai kết quả khác nhau.

## 16. Ví dụ: p95 tăng trong canary nhưng traffic cũng thay đổi

Giả sử Orders API mở canary 5%. Dashboard cho thấy p95 của candidate tăng từ 200 ms lên 250 ms. Trong cùng thời gian, tổng traffic tăng mạnh do chiến dịch bán hàng và tỷ lệ request tìm kiếm tăng.

Phân tích:

1. Kiểm tra sample count và phân phối request của candidate/stable.
2. So sánh candidate với stable trong cùng khoảng thời gian.
3. Phân tầng theo endpoint, method và loại payload.
4. Kiểm tra request rate, concurrency, CPU throttling, database QPS và cache hit ratio.
5. So sánh p95 ở các dải tải tương đương.
6. Xem timeout/error count để bảo đảm request thất bại không bị loại khỏi latency.
7. Kiểm tra một số trace chậm để xác định thời gian nằm ở ứng dụng hay dependency.

Có thể thấy p95 của cả hai nhóm cùng tăng vì database đang chịu tải cao. Trong endpoint tìm kiếm, candidate có thể chậm hơn stable thêm 20 ms; các endpoint khác không có khác biệt. Khi đó, cần điều tra phần thay đổi truy vấn tìm kiếm và giới hạn rollout nếu guardrail của endpoint này bị vi phạm.

Nếu candidate có sample quá ít, kết luận nên là hold/extend. Nếu stable cũng tăng tương tự và candidate không có regression riêng sau khi phân tầng, có thể tiếp tục quan sát theo kế hoạch, nhưng vẫn phải theo dõi saturation và business outcome.

Không nên kết luận candidate tốt chỉ vì p95 trở lại bình thường khi traffic giảm. Cần đánh giá lại ở tải tương đương và xác định nguyên nhân biến động.

## 17. Ví dụ: conversion giảm do sample nhỏ và cohort không cân bằng

Giả sử canary checkout được mở cho một số tenant. Trong cửa sổ đầu, candidate có 30 checkout bắt đầu và 3 checkout hoàn tất; stable có 1.000 checkout bắt đầu và 850 hoàn tất. Tỷ lệ thô lần lượt là 10% và 85%, chênh lệch rất lớn.

Trước khi kết luận, cần kiểm tra:

- Ba mươi checkout có phải cùng định nghĩa và cùng cửa sổ với stable không?
- Candidate có bao gồm nhiều tenant mới hoặc phương thức thanh toán khó hơn không?
- Các checkout chưa hoàn tất có còn đang chờ provider hoặc webhook không?
- Có lỗi thật trong candidate hay event completion đến trễ?
- Sample có đủ đại diện và độc lập không?
- Có thể so sánh cùng tenant, region, client version và payment method không?

Nếu các giao dịch candidate còn pending, metric conversion có thể chưa hoàn chỉnh. Nếu cohort candidate chủ yếu là tenant mới, so sánh trực tiếp với stable có thể sai lệch. Cần giữ trạng thái observing, chờ outcome cuối và phân tầng theo nhóm tương đương.

Nếu phát hiện một giao dịch bị charge trùng hoặc mất trạng thái, xử lý như hard stop ngay; không chờ sample lớn hơn. Sample nhỏ làm giảm độ chắc chắn của tỷ lệ, nhưng không làm một lỗi nghiêm trọng trở nên chấp nhận được.

## 18. Quy trình ra quyết định khi số liệu không ổn định

Một quy trình ngắn có thể giúp tránh quyết định vội:

1. **Kiểm tra dữ liệu đo:** label, sample count, denominator, ingest delay và sampling.
2. **Xác định thay đổi:** ghi rõ metric nào biến động, bắt đầu khi nào và thuộc version/cohort nào.
3. **Kiểm tra baseline đồng thời:** so sánh stable trong cùng khoảng thời gian.
4. **Phân tầng traffic:** endpoint, tenant, region, loại giao dịch và tải.
5. **Kiểm tra dependency/hạ tầng:** database, network, cache, queue và autoscaling.
6. **Đánh giá độ bất định:** sample size, khoảng tin cậy và mức thay đổi có ý nghĩa.
7. **Kiểm tra lỗi nghiêm trọng:** dữ liệu, security, duplicate side effect và business correctness.
8. **Chọn hành động:** promote, hold, extend, stop hoặc needs reconciliation.
9. **Ghi bằng chứng:** lưu truy vấn, thời gian, sample count, quyết định và owner.
10. **Đánh giá lại tại checkpoint:** dùng quy tắc đã xác định trước, không đổi ngưỡng chỉ để đạt pass.

Khi nguyên nhân chưa rõ và rủi ro đáng kể, hold là một quyết định hợp lệ. Không cần ép mọi lần quan sát thành pass hoặc fail khi dữ liệu chưa đủ.

## 19. Lỗi thường gặp khi đọc số liệu sau release

| Kết luận vội | Vì sao không đáng tin | Cách kiểm tra |
|---|---|---|
| Error rate tăng nên candidate lỗi | Mẫu số nhỏ hoặc traffic mix đổi | Xem count, denominator, stable và cohort |
| p95 tăng nên code chậm | Tải hoặc dependency chung tăng | So sánh cùng tải, endpoint và trace |
| Không thấy lỗi nên candidate an toàn | Telemetry thiếu hoặc sample quá ít | Kiểm tra coverage và nguồn đo |
| Conversion giảm ngay sau release | Outcome chưa hoàn tất hoặc cohort lệch | Chờ event cuối và matched cohort |
| Một spike chứng minh regression | Outlier hoặc sự kiện hạ tầng tạm thời | Xem cửa sổ liên tiếp và nguyên nhân |
| Metric tổng ổn nên không có vấn đề | Một phân khúc quan trọng bị che khuất | Phân tầng theo tenant/region/operation |
| Tỷ lệ lỗi thấp nên có thể bỏ qua | Một lỗi có thể có mức độ nghiêm trọng cao | Áp dụng hard stop theo severity |
| Candidate nhanh hơn nên nên promote | Timeout hoặc request lỗi bị loại khỏi mẫu | Xem latency cùng error/timeout |
| Tăng canary để có thêm mẫu | Làm tăng blast radius trước khi đủ bằng chứng | Chọn synthetic/replay hoặc kéo dài có kiểm soát |
| Đổi baseline sau khi xem kết quả | Tạo thiên lệch xác nhận | Khóa định nghĩa và ngưỡng trước rollout |

## 20. Checklist tránh kết luận sai từ nhiễu và traffic thấp

Trước khi promote hoặc kết thúc canary, hãy xác nhận:

- [ ] Metric, đơn vị, tử số và mẫu số được định nghĩa trước rollout.
- [ ] Có số đếm tuyệt đối cùng tỷ lệ phần trăm.
- [ ] Sample size và khoảng bất định được xem xét.
- [ ] Baseline được lưu trước khi triển khai.
- [ ] Có nhóm stable hoặc baseline lịch sử phù hợp để so sánh.
- [ ] Candidate và stable được so sánh trong cùng cửa sổ thời gian.
- [ ] Traffic mix được phân tầng theo endpoint, tenant, region và loại giao dịch khi cần.
- [ ] Request rate, concurrency, resource saturation và dependency latency được kiểm tra.
- [ ] Percentile được đọc cùng sample count; không lấy trung bình các percentile riêng lẻ.
- [ ] Timeout và request thất bại không bị loại khỏi đánh giá latency.
- [ ] Outlier và dữ liệu thiếu được điều tra, không xóa tùy tiện.
- [ ] Quy tắc checkpoint và điều kiện dừng được xác định trước.
- [ ] Thiếu mẫu hoặc telemetry degraded dẫn đến hold/extend.
- [ ] Lỗi dữ liệu, bảo mật hoặc side effect nghiêm trọng kích hoạt hard stop.
- [ ] Synthetic test/replay được phân biệt với traffic thật.
- [ ] Quyết định promote/hold/stop có bằng chứng và owner.

Số liệu sau triển khai chỉ có ý nghĩa khi biết nó được tạo ra từ nhóm nào, trong điều kiện tải nào và với bao nhiêu mẫu. So sánh candidate với stable cùng thời điểm, phân tầng traffic, đọc tỷ lệ cùng số đếm và kiểm tra chất lượng telemetry giúp tách regression khỏi biến động tự nhiên. Khi lưu lượng quá ít hoặc dữ liệu chưa hoàn chỉnh, giữ trạng thái hold và thu thập thêm bằng chứng; khi có lỗi nghiêm trọng đã xác nhận, dừng và giới hạn tác động ngay cả khi tỷ lệ tổng thể còn thấp.

